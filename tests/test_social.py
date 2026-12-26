from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from f1_telemetry_charts import social

REPLIES = json.loads(
    (Path(__file__).parent / "fixtures" / "social_replies.json").read_text(encoding="utf-8")
)
START = datetime(2026, 8, 23, 13, 0, tzinfo=timezone.utc)


class SocialSearchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.asked: list[str] = []

    def fetch(self, url: str):
        self.asked.append(url)
        return REPLIES["bluesky" if "bsky" in url else "mastodon"]

    def search(self, words: str | None = None, starts_at: datetime | None = START, fetch=None):
        return social.search(
            2026, "Dutch Grand Prix", starts_at, words, fetch=fetch or self.fetch
        )

    def test_posts_with_media_of_the_right_days_are_found(self) -> None:
        found = self.search()
        self.assertEqual(found.words, "DutchGP")
        self.assertEqual(found.messages, [])
        self.assertEqual(
            [(post.network, post.kind, post.text) for post in found.posts],
            [
                ("Bluesky", "image", "Grandstand view"),
                ("Mastodon", "image", "Orange everywhere\nTurn 3 & more"),
                ("Bluesky", "video", "Start from the banking"),
                ("Bluesky", "image", "Look at this"),
            ],
        )
        first = found.posts[0]
        self.assertEqual(first.author, "Fan One (@fan.example)")
        self.assertEqual(first.link, "https://bsky.app/profile/fan.example/post/aaa")
        self.assertTrue(first.preview.startswith("https://"))

    def test_the_networks_are_asked_for_the_event_and_the_days(self) -> None:
        self.search("#DutchGP")
        asked = {urlsplit(url).hostname: urlsplit(url) for url in self.asked}
        self.assertEqual(set(asked), {"api.bsky.app", "mastodon.social"})
        query = parse_qs(asked["api.bsky.app"].query)
        self.assertEqual(query["q"], ["DutchGP"])
        self.assertEqual(query["since"], ["2026-08-23T00:00:00Z"])
        self.assertEqual(query["until"], ["2026-08-25T00:00:00Z"])
        self.assertTrue(asked["mastodon.social"].path.endswith("/tag/DutchGP"))

    def test_the_other_networks_get_links_only(self) -> None:
        links = dict(self.search("onboard").links)
        self.assertEqual(list(links), ["Reddit", "X", "Instagram", "TikTok", "YouTube"])
        for link in links.values():
            self.assertIn("Dutch%20Grand%20Prix%202026%20onboard", link)
        self.assertEqual(len(self.asked), 2)

    def test_one_silent_network_does_not_hide_the_other(self) -> None:
        def fetch(url: str):
            if "bsky" in url:
                raise OSError("no network")
            return REPLIES["mastodon"]

        found = self.search(fetch=fetch)
        self.assertEqual({post.network for post in found.posts}, {"Mastodon"})
        self.assertEqual(found.messages, ["Bluesky did not answer. Try again later."])

    def test_an_unknown_date_is_said(self) -> None:
        found = self.search(starts_at=None)
        self.assertIn("unknown", found.messages[0])
        self.assertNotIn("since", "".join(self.asked))

    def test_hashtags(self) -> None:
        for event, tag in (
            ("São Paulo Grand Prix", "SaoPauloGP"),
            ("United States Grand Prix", "USGP"),
            ("Bahrain Grand Prix", "BahrainGP"),
        ):
            self.assertEqual(social.hashtag(event), tag)


if __name__ == "__main__":
    unittest.main()
