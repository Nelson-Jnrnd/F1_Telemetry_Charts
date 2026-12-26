"""Find public posts about a session on social networks.

Only Bluesky and Mastodon are asked, through their public interfaces. The other
networks do not allow it, so they get a link that opens their own search. Nothing
is downloaded: the analyst decides what to add to a report.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from html import unescape
from typing import Any
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

BLUESKY = "https://api.bsky.app/xrpc/app.bsky.feed.searchPosts"
MASTODON_SERVER = "mastodon.social"
# Bluesky cannot leave out posts without media, so more are asked for.
BLUESKY_RESULTS = 100
MASTODON_RESULTS = 40
TIMEOUT_SECONDS = 10
MAX_REPLY_BYTES = 5_000_000
# Posts follow for a while after the session.
DAYS_AFTER = 2
# Events whose hashtag is not simply their name.
HASHTAGS = {
    "United States Grand Prix": "USGP",
    "Mexico City Grand Prix": "MexicoGP",
    "Emilia Romagna Grand Prix": "ImolaGP",
}

Fetch = Callable[[str], Any]


@dataclass(frozen=True)
class Post:
    network: str
    author: str
    link: str
    published_at: str
    text: str
    kind: str
    preview: str


@dataclass(frozen=True)
class Search:
    words: str
    posts: list[Post]
    messages: list[str]
    links: list[tuple[str, str]]


def hashtag(event: str) -> str:
    if event in HASHTAGS:
        return HASHTAGS[event]
    plain = unicodedata.normalize("NFKD", event).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]", "", plain.replace("Grand Prix", "GP"))


def search(
    season: int,
    event: str,
    starts_at: datetime | None,
    words: str | None = None,
    *,
    fetch: Fetch | None = None,
    server: str = MASTODON_SERVER,
) -> Search:
    """Posts with an image or a video, around the time of the session."""

    fetch = fetch or _fetch
    words = " ".join((words or hashtag(event)).split())
    messages = []
    window = None
    if starts_at is None:
        messages.append("The date of this session is unknown, so posts of any date are shown.")
    else:
        if starts_at.tzinfo is None:
            starts_at = starts_at.replace(tzinfo=timezone.utc)
        day = starts_at.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        window = (day, day + timedelta(days=DAYS_AFTER))
    sources = {
        "Bluesky": lambda: _bluesky(fetch, words, window),
        "Mastodon": lambda: _mastodon(fetch, words, window, server),
    }
    posts: list[Post] = []
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        running = {name: pool.submit(work) for name, work in sources.items()}
        for name, result in running.items():
            try:
                posts += result.result()
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                messages.append(f"{name} did not answer. Try again later.")
    if window:
        posts = [post for post in posts if window[0] <= _time(post.published_at) < window[1]]
    posts.sort(key=lambda post: _time(post.published_at))
    return Search(words, posts, messages, search_links(season, event, words))


def search_links(season: int, event: str, words: str) -> list[tuple[str, str]]:
    """Ready searches on the networks that the application may not read."""

    extra = "" if words == hashtag(event) else f" {words}"
    text = quote(f"{event} {season}{extra}", safe="")
    return [
        ("Reddit", f"https://www.reddit.com/search/?q={text}"),
        ("X", f"https://x.com/search?q={text}&f=media"),
        ("Instagram", f"https://www.instagram.com/explore/search/keyword/?q={text}"),
        ("TikTok", f"https://www.tiktok.com/search?q={text}"),
        ("YouTube", f"https://www.youtube.com/results?search_query={text}"),
    ]


def _bluesky(fetch: Fetch, words: str, window: tuple[datetime, datetime] | None) -> list[Post]:
    # The service refuses a "#" together with dates.
    query = {"q": words.replace("#", ""), "limit": BLUESKY_RESULTS, "sort": "top"}
    if window:
        query |= {"since": _stamp(window[0]), "until": _stamp(window[1])}
    posts = []
    for item in fetch(f"{BLUESKY}?{urlencode(query)}")["posts"]:
        shown = _bluesky_media(item.get("embed") or {})
        # A label marks adult or violent content.
        if not shown or item.get("labels"):
            continue
        handle = item["author"]["handle"]
        name = item["author"].get("displayName") or ""
        post = Post(
            "Bluesky",
            f"{name} (@{handle})" if name else f"@{handle}",
            f"https://bsky.app/profile/{quote(handle)}/post/{quote(item['uri'].rpartition('/')[2])}",
            item["record"]["createdAt"],
            item["record"].get("text", ""),
            *shown,
        )
        posts.append(post)
    return [post for post in posts if _usable(post)]


def _bluesky_media(embed: dict[str, Any]) -> tuple[str, str] | None:
    # A quote with media keeps the media one level down.
    embed = embed.get("media") or embed
    if embed.get("playlist") and embed.get("thumbnail"):
        return "video", embed["thumbnail"]
    if embed.get("images"):
        return "image", embed["images"][0]["thumb"]
    if embed.get("items"):
        return "image", embed["items"][0]["thumbnail"]
    return None


def _mastodon(
    fetch: Fetch, words: str, window: tuple[datetime, datetime] | None, server: str
) -> list[Post]:
    # Mastodon finds one hashtag, without signing in.
    tag = re.sub(r"\W", "", words)
    if not tag:
        return []
    query: dict[str, Any] = {"only_media": "true", "limit": MASTODON_RESULTS}
    if window:
        # A post number holds the time of the post.
        query |= {"since_id": _post_number(window[0]), "max_id": _post_number(window[1])}
    posts = []
    for item in fetch(f"https://{server}/api/v1/timelines/tag/{quote(tag)}?{urlencode(query)}"):
        media = [
            entry
            for entry in item["media_attachments"]
            if entry["type"] in ("image", "video", "gifv") and entry.get("preview_url")
        ]
        if not media or item.get("sensitive"):
            continue
        account = item["account"]
        name = account.get("display_name") or ""
        post = Post(
            "Mastodon",
            f"{name} (@{account['acct']})" if name else f"@{account['acct']}",
            item["url"],
            item["created_at"],
            _plain_text(item["content"]),
            "image" if media[0]["type"] == "image" else "video",
            media[0]["preview_url"],
        )
        posts.append(post)
    return [post for post in posts if _usable(post)]


def _usable(post: Post) -> bool:
    try:
        _time(post.published_at)
        return all(
            urlsplit(link).scheme == "https" and urlsplit(link).hostname
            for link in (post.link, post.preview)
        )
    except (TypeError, ValueError):
        return False


def _plain_text(html: str) -> str:
    text = re.sub(r"<br\s*/?>|</p>\s*<p>", "\n", html)
    return unescape(re.sub(r"<[^>]*>", "", text)).strip()


def _post_number(moment: datetime) -> int:
    return int(moment.timestamp() * 1000) << 16


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _time(value: str) -> datetime:
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _fetch(url: str) -> Any:
    request = Request(url, headers={"User-Agent": "f1-telemetry-charts", "Accept": "application/json"})
    with urlopen(request, timeout=TIMEOUT_SECONDS) as reply:
        body = reply.read(MAX_REPLY_BYTES + 1)
    if len(body) > MAX_REPLY_BYTES:
        raise ValueError("The reply is too long.")
    return json.loads(body)
