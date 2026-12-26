---
doc_type: spec
spec_id: SPEC-023
title: Media in Session Reports
status: Implemented
owner: Nelson Jeanrenaud
related_issue:
related_prs: [2, 3]
delivery_refs: []
affected_components:
  - session_report
  - data_ingestion
  - local_ui
affected_interfaces:
  - Local reports API
  - Explore tab
  - Session report page
supersedes: []
superseded_by:
depends_on: [SPEC-022]
conflicts_with: []
last_verified_at: 2026-12-26
---

# SPEC-023: Media in Session Reports

## Summary

A takeaway can hold a video or an image, inside the report file. The application
accepts the analyst's own files, and searches social networks for posts about the
session. The analyst chooses and adds the files.

## Context

The owner asked for onboards and other media in reports, found by the
application and embedded directly, not in iframes. The owner then asked to use
the images that people share on social networks.

Checked on 2026-12-26:

| Source | What its rules allow | Use here |
| ------ | -------------------- | -------- |
| [F1 TV](https://www.formula1.com/en/information/f1-tv-subscription-terms.384sQqjslhQ2Rhm1LdKgfD) | No copy, recording or download (9.2) | None |
| [F1 guidelines](https://www.formula1.com/en/toolbar/guidelines.html) | No copy of official video or sound, or of F1 posts outside their platform. Fan photos and videos are generally acceptable for non-commercial use | Fan media through the analyst's files |
| [YouTube](https://developers.google.com/youtube/terms/developer-policies) | No download or stored copy without written approval | Search link |
| [Bluesky](https://bsky.social/about/support/tos) | Authors keep their rights. The terms give other users no right to copy | Search |
| [Mastodon](https://docs.joinmastodon.org/methods/timelines/) | Public hashtag timelines, unless a server closes them | Search |
| [Reddit](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy) | Approval needed before any access | Search link |
| [X](https://docs.x.com/x-api/getting-started/pricing) | Paid, 0.005 USD per post read. Stored content must follow later deletions | Search link |
| [Instagram](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-facebook-login/hashtag-search) | Business or creator account and app review | Search link |
| [TikTok](https://developers.tiktok.com/docs/en/research-api-faq) | Approved research projects only | Search link |

Both searches were tried on 2026-12-26 and answered without a sign-in. For the
Dutch Grand Prix of 2026 they gave images and videos, including two video
posts whose text names an onboard. Many posts repeat official F1 content, which
stays protected.

## Problem statement

A report explains a moment only with charts and words. Showing the moment today
needs other tools, and official footage may not be copied.

## Goals

- Show the moment of a takeaway in the report itself.
- Make it quick to find and add media that people share.

## Non-goals

- Downloading from F1 TV, YouTube or a social network, or going around their
  protections.
- Reading team radio.
- Deciding whether the analyst may use a file.
- Media outside takeaways.
- An onboard view rebuilt from telemetry. The owner left it out of this version on
  2026-12-26. It can come later with its own specification. REQ-001, REQ-002 and
  NFR-002 described it and are not used.

## Users or actors

The analyst described in SPEC-022.

## Functional requirements

### REQ-003: The analyst's own files

- **Statement:** The analyst must be able to add one image (JPEG, PNG or WebP)
  or one video (MP4, MOV or WebM) to any takeaway, from the computer or the
  phone that has the application open, and to replace or remove it.
- **Rationale:** Real images need a file, and the analyst chooses it.
- **Acceptance criteria:** Each format is accepted, shown under the takeaway and
  removed again. Other file types are refused with a plain message.
- **Verification method:** Automated test and browser check
- **Evidence location:** `tests/test_media.py`, `tests/test_workbench_api.py`

### REQ-004: Cut to the right moment

- **Statement:** The analyst must be able to choose the start and end of a
  video. For a best-lap view, the analyst can instead mark the moment the car
  crosses the start line and say which of the two drivers it shows, and the
  system must work out the start and end from the telemetry of that lap.
- **Rationale:** A clip must show the moment that the takeaway describes.
- **Acceptance criteria:** With a marked start line, the cut starts and ends
  within 0.1 s of the times given by the telemetry.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_media.py`

### REQ-005: Search on social networks

- **Statement:** The system must search public posts with images or videos
  through the official interface of Bluesky and Mastodon, with the hashtags of
  the event and the dates of the session. Each result shows its preview, author,
  time, text and link. The analyst can change the words.
- **Rationale:** The owner asked the application to find the media that people
  share.
- **Acceptance criteria:** A recorded reply of each network gives the expected
  results, posts without media are left out, and results outside the dates are
  left out.
- **Verification method:** Automated test with recorded replies
- **Evidence location:** `tests/test_social.py`

### REQ-006: Links for the other networks

- **Statement:** For Reddit, X, Instagram, TikTok and YouTube, the system must
  offer a link that opens a ready search on that site in the browser. It must
  not read those sites itself.
- **Rationale:** Their interfaces need an approval, a payment, a business
  account or a research project, and scraping is not allowed.
- **Acceptance criteria:** Each link holds the event and season, and the
  application sends no request to those sites.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_social.py`

### REQ-007: No download from a network

- **Statement:** The system must not download a post's image or video into a
  report. The analyst saves the file, then adds it as in REQ-003. Choosing a
  search result first must fill in the source. The form must remind
  the analyst that official footage stays protected when someone reposts it.
- **Rationale:** A repost does not make an image free to use, so a person
  decides and adds each file.
- **Acceptance criteria:** Choosing a result stores its author and link, and no
  media file is written.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_social.py`, Implementation notes

### REQ-008: Source under the media

- **Statement:** An added file must have a source: "My own", or an author and an
  optional link. The report must show the source under the media.
- **Rationale:** The reader and the author must know where it comes from.
- **Acceptance criteria:** A file without a source is refused, and the source
  appears in the HTML and Markdown reports.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_media.py`

### REQ-009: Media is kept

- **Statement:** Building the same report again must keep the media of its
  takeaways, with their cut and source.
- **Rationale:** New data must not lose the analyst's work.
- **Acceptance criteria:** A rebuilt report has the same media under the same
  takeaways.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_media.py`

## Non-functional requirements

### NFR-001: Small files

- **Statement:** A video in a report must be at most 720 pixels high, 30 seconds
  long and 8 MB. An image must be at most 1600 pixels wide. Before saving, the
  application must show the size that the media adds.
- **Rationale:** The owner reads reports on a phone, and embedding adds a third
  to the size of a file.
- **Acceptance criteria:** Larger input is reduced to these limits, and a longer
  range is refused with a plain message.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_media.py`

## Security and privacy considerations

### SEC-001: Safe files

- **Statement:** The system must check the real type of an added file, encode it
  again, and remove its metadata, including the place where it was taken. An
  upload over 500 MB is refused.
- **Rationale:** Files from the internet can be harmful, and phone files hold
  the place.
- **Acceptance criteria:** A renamed text file is refused, and the result holds
  no location.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_media.py`, `tests/test_workbench_api.py`

### SEC-002: Safe search results

- **Statement:** Text and links from a network must be escaped, and only https
  links are kept. A sign-in for a network, if one is needed, must stay out of
  reports, logs and the repository.
- **Rationale:** Anyone can write a post.
- **Acceptance criteria:** Markup in a post is shown as text, and no report file
  holds a sign-in.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_social.py`, `tests/test_media.py`

## Data model impact

### DATA-001: Portable media

- **Statement:** Media must be inside the HTML page, with no iframe and no
  network request, and also saved as files next to the Markdown version.
- **Rationale:** The owner asked for direct embedding.
- **Acceptance criteria:** The page plays its video offline and holds no iframe.
- **Verification method:** Automated test and browser check
- **Evidence location:** `tests/test_media.py`

### DATA-002: Session date

- **Statement:** A loaded session must hold its start date and time when the
  source gives it.
- **Rationale:** The search needs the dates, and the current data model has none.
- **Acceptance criteria:** The gateway fills the date, and older files without
  it still open.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_fastf1_gateway.py`

## API impact

### API-001: Media operations

- **Statement:** The local API must receive a file, cut it, remove it and
  search the networks. Each problem returns a plain message.
- **Rationale:** The application needs it.
- **Acceptance criteria:** Every operation has a test.
- **Verification method:** Automated test
- **Evidence location:** `tests/test_workbench_api.py`

## UI or UX impact

### UX-001: Add media in Explore

- **Statement:** The takeaway form in Explore must offer "My file" and
  "Search networks". It must work on a screen 390 px wide, and show
  the media before the takeaway is saved.
- **Rationale:** The analyst writes takeaways there, often on a phone.
- **Acceptance criteria:** Both ways work at 390 px and 1440 px without
  horizontal scrolling of the page.
- **Verification method:** Browser check
- **Evidence location:** Implementation notes

## Configuration impact

- One new dependency that brings ffmpeg, so the analyst installs nothing by hand.
- An optional Mastodon server name, `F1TC_MASTODON_SERVER`. The default is
  `mastodon.social`.

## Error handling

- When a network does not answer, the other results are still shown with one
  plain message.
- When making a video fails, the takeaway stays without it, and the earlier
  report is kept.

## Edge cases

- A video turned by a phone is shown the right way up.
- A clip that ends before the range is cut at its end, with a message.
- An older session can have no posts, because these networks are recent.

## Acceptance criteria

All requirements above pass their verification.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-003 | The analyst's own files | Automated test and browser check | `FileTests`, `test_a_file_goes_from_the_analyst_into_the_report`, browser | `tests/test_media.py`, `tests/test_workbench_api.py` | 3 |
| REQ-004 | Cut to the right moment | Automated test | `StartLineTests` | `tests/test_media.py` | 3 |
| REQ-005 | Search on social networks | Automated test with recorded replies | `SocialSearchTests` | `tests/test_social.py` | 3 |
| REQ-006 | Links for the other networks | Automated test | `test_the_other_networks_get_links_only` | `tests/test_social.py` | 3 |
| REQ-007 | No download from a network | Automated test | `test_the_other_networks_get_links_only`, browser | `tests/test_social.py`, Implementation notes | 3 |
| REQ-008 | Source under the media | Automated test | `test_a_source_is_needed_and_links_are_safe` | `tests/test_media.py` | 3 |
| REQ-009 | Media is kept | Automated test | `test_media_is_kept_until_the_takeaway_goes` | `tests/test_media.py` | 3 |
| NFR-001 | Small files | Automated test | `test_large_videos_are_reduced`, `test_a_noisy_video_of_full_length_stays_under_the_limit` | `tests/test_media.py` | 3 |
| SEC-001 | Safe files | Automated test | `FileTests`, `test_media_problems_get_a_message` | `tests/test_media.py`, `tests/test_workbench_api.py` | 3 |
| SEC-002 | Safe search results | Automated test | `SocialSearchTests`, `test_a_source_is_needed_and_links_are_safe` | `tests/test_social.py`, `tests/test_media.py` | 3 |
| DATA-001 | Portable media | Automated test and browser check | `test_media_is_inside_the_page_and_next_to_the_markdown`, browser | `tests/test_media.py` | 3 |
| DATA-002 | Session date | Automated test | Gateway test of the session date | `tests/test_fastf1_gateway.py` | 3 |
| API-001 | Media operations | Automated test | Media tests of `ReportApiTests` | `tests/test_workbench_api.py` | 3 |
| UX-001 | Add media in Explore | Browser check | Chromium at 1440 px and 390 px | Implementation notes | 3 |

## Test plan

Unit tests use synthetic sessions with a known gap, small files made by the tests
and recorded network replies. A browser check covers a phone and a desktop size.
The owner checks playback on a real phone.

## Rollback plan

Revert the pull request. Reports already written keep their media, because it is
inside the page. An older version drops the media when it saves a report again.

## Open questions

None.

## Human decisions required

- [x] Approve this specification. Approved by the owner on 2026-12-26 in the project
      chat, without the rebuilt onboard. Pull request 2 records it.

## Conflict check

No conflict. SPEC-022 stays valid: a takeaway keeps its text, basis and chart, and
the page stays self-contained. This specification adds media to it.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-003 | session_report/media.py | `session_report/media.py`, `MediaEditor.tsx` | `tests/test_media.py`, `tests/test_workbench_api.py` | Implemented |
| REQ-004 | Explorer.lap_moments | `Explorer.lap_moments`, `media.cut` | `tests/test_media.py` | Implemented |
| REQ-005 | social.py | `social.py` | `tests/test_social.py` | Implemented |
| REQ-006 | social.search_links | `social.search_links` | `tests/test_social.py` | Implemented |
| REQ-007 | social.py | `social.py`, `MediaEditor.tsx` | `tests/test_social.py`, Implementation notes | Implemented |
| REQ-008 | media.check_source | `media.check_source`, `page.py` | `tests/test_media.py` | Implemented |
| REQ-009 | service.write_report | `service.write_report` | `tests/test_media.py` | Implemented |
| NFR-001 | session_report/media.py | `session_report/media.py` | `tests/test_media.py` | Implemented |
| SEC-001 | media.receive | `media.receive`, `ui/reports.py` | `tests/test_media.py`, `tests/test_workbench_api.py` | Implemented |
| SEC-002 | social.py | `social.py`, `media.is_web_link` | `tests/test_social.py`, `tests/test_media.py` | Implemented |
| DATA-001 | page.py | `page.py`, `media.collect` | `tests/test_media.py` | Implemented |
| DATA-002 | data/models.py | `data/models.py`, `data/gateways/fastf1.py` | `tests/test_fastf1_gateway.py` | Implemented |
| API-001 | ui/reports.py | `ui/reports.py` | `tests/test_workbench_api.py` | Implemented |
| UX-001 | MediaEditor.tsx | `MediaEditor.tsx` | Implementation notes | Implemented |

## Implementation notes

- **Assumption, social networks:** the owner wrote that images reposted by users
  are the same case and to do it. This is read as search in the application, then
  a file that the owner adds.
- **Assumption, one media item:** a takeaway holds one image or one video, to keep
  reports short and light.
- **Assumption, limits:** the values in NFR-001 are chosen for reading on a phone.
- **Assumption, dates:** the search covers the day of the session and the next day,
  in UTC. Without a date in the source, posts of any date are shown.
- **Assumption, labelled posts:** posts marked as sensitive are left out.
- **Uploads:** an original waits up to a day in `reports/.media`, so it can be cut
  again. Only the prepared copy goes into a report.
- **HDR:** phones film in HDR, so such a video is converted to normal colours.
- **Browser check, 2026-12-26:** on Bahrain 2022 qualifying, at 390 px and 1440 px:
  search, choice of a post, a cut from the start line, saving, editing and
  playback in the report. No page error, no horizontal overflow, no iframe and no
  network request from the report. Previews of posts were replaced by a test image.
- **Real search, 2026-12-26:** 80 posts for the Dutch Grand Prix of 2026, 14 of them
  videos. Older sessions have few.
- **Not tested:** playback of an embedded video on a real iPhone.

## Spec amendments

None.

## Review checklist

- [x] spec_id is unique and follows the SPEC-XXX format.
- [x] Every requirement has an ID, statement, rationale, acceptance criteria,
      verification method, and evidence location.
- [x] Non-goals are listed.
- [x] Open questions are resolved or explicitly deferred.
- [x] Verification matrix covers every requirement.
- [x] Conflict check completed.
- [x] Human approval recorded before status set to Approved.
