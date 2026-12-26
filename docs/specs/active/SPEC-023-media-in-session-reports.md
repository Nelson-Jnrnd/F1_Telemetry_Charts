---
doc_type: spec
spec_id: SPEC-023
title: Media in Session Reports
status: In Review
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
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
makes an onboard view from telemetry, accepts the analyst's own files, and
searches social networks for posts about the session. The analyst chooses and
adds the files.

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
posts whose text names an onboard. Many posts repeat official F1 content, which stays protected.

A prototype of the rebuilt onboard was made from Bahrain 2022 qualifying. A
video of 10.6 s is 0.34 MB and adds 0.5 MB to the report.

## Problem statement

A report explains a moment only with charts and words. Showing the moment today
needs other tools, and official footage may not be copied.

## Goals

- Show the moment of a takeaway in the report itself.
- Give every best-lap comparison a video without outside footage.
- Make it quick to find and add media that people share.

## Non-goals

- Downloading from F1 TV, YouTube or a social network, or going around their
  protections.
- Reading team radio.
- Deciding whether the analyst may use a file.
- Media outside takeaways.
- A rebuilt onboard for race laps other than the best lap, or for more than two
  cars.

## Users or actors

The analyst described in SPEC-022.

## Functional requirements

### REQ-001: Rebuilt onboard

- **Statement:** For a takeaway that compares two best laps over a range, the
  system must be able to make a video of that range from telemetry. The view is
  from the slower car. Both cars start level at the start of the range, and the
  video shows both speeds, gears, throttle, brakes and the time between the
  cars.
- **Rationale:** It shows any moment, needs no outside footage, and shows a gap
  that a real onboard does not.
- **Acceptance criteria:** The time between the cars at the end of the video
  equals the gain given by the takeaway within 0.02 s, and the video lasts as
  long as the slower car needs for the range.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

### REQ-002: Rebuilt video is labelled

- **Statement:** A rebuilt video must say, in the picture and in its caption,
  that it was rebuilt from telemetry and is not TV footage. The caption must say
  that track width, racing line and scenery are not in the data.
- **Rationale:** A reader must not take a drawing for real footage.
- **Acceptance criteria:** Both texts are present in every rebuilt video and its
  caption.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

### REQ-003: The analyst's own files

- **Statement:** The analyst must be able to add one image (JPEG, PNG or WebP)
  or one video (MP4, MOV or WebM) to any takeaway, from the computer or the
  phone that has the application open, and to replace or remove it.
- **Rationale:** Real images need a file, and the analyst chooses it.
- **Acceptance criteria:** Each format is accepted, shown under the takeaway and
  removed again. Other file types are refused with a plain message.
- **Verification method:** Automated test and browser check
- **Evidence location:** Filled at implementation

### REQ-004: Cut to the right moment

- **Statement:** The analyst must be able to choose the start and end of a
  video. For a best-lap view, the analyst can instead mark the moment the car
  crosses the start line and say which of the two drivers it shows, and the
  system must work out the start and end from the telemetry of that lap.
- **Rationale:** A clip must show the moment that the takeaway describes.
- **Acceptance criteria:** With a marked start line, the cut starts and ends
  within 0.1 s of the times given by the telemetry.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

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
- **Evidence location:** Filled at implementation

### REQ-006: Links for the other networks

- **Statement:** For Reddit, X, Instagram, TikTok and YouTube, the system must
  offer a link that opens a ready search on that site in the browser. It must
  not read those sites itself.
- **Rationale:** Their interfaces need an approval, a payment, a business
  account or a research project, and scraping is not allowed.
- **Acceptance criteria:** Each link holds the event and season, and the
  application sends no request to those sites.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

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
- **Evidence location:** Filled at implementation

### REQ-008: Source under the media

- **Statement:** An added file must have a source: "My own", or an author and an
  optional link. The report must show the source under the media.
- **Rationale:** The reader and the author must know where it comes from.
- **Acceptance criteria:** A file without a source is refused, and the source
  appears in the HTML and Markdown reports.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

### REQ-009: Media is kept

- **Statement:** Building the same report again must keep the media of its
  takeaways, with their cut and source.
- **Rationale:** New data must not lose the analyst's work.
- **Acceptance criteria:** A rebuilt report has the same media under the same
  takeaways.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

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
- **Evidence location:** Filled at implementation

### NFR-002: Speed

- **Statement:** A rebuilt video of 10 seconds must be ready in less than 30 s
  on a machine with four cores.
- **Rationale:** Exploring must stay quick.
- **Acceptance criteria:** The measured time is under the limit.
- **Verification method:** Command run
- **Evidence location:** Filled at implementation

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
- **Evidence location:** Filled at implementation

### SEC-002: Safe search results

- **Statement:** Text and links from a network must be escaped, and only https
  links are kept. A sign-in for a network, if one is needed, must stay out of
  reports, logs and the repository.
- **Rationale:** Anyone can write a post.
- **Acceptance criteria:** Markup in a post is shown as text, and no report file
  holds a sign-in.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

## Data model impact

### DATA-001: Portable media

- **Statement:** Media must be inside the HTML page, with no iframe and no
  network request, and also saved as files next to the Markdown version.
- **Rationale:** The owner asked for direct embedding.
- **Acceptance criteria:** The page plays its video offline and holds no iframe.
- **Verification method:** Automated test and browser check
- **Evidence location:** Filled at implementation

### DATA-002: Session date

- **Statement:** A loaded session must hold its start date and time when the
  source gives it.
- **Rationale:** The search needs the dates, and the current data model has none.
- **Acceptance criteria:** The gateway fills the date, and older files without
  it still open.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

## API impact

### API-001: Media operations

- **Statement:** The local API must make a rebuilt video, receive a file, cut
  it, remove it and search the networks. Each problem returns a plain message.
- **Rationale:** The application needs it.
- **Acceptance criteria:** Every operation has a test.
- **Verification method:** Automated test
- **Evidence location:** Filled at implementation

## UI or UX impact

### UX-001: Add media in Explore

- **Statement:** The takeaway form in Explore must offer "Rebuilt onboard", "My
  file" and "Search networks". It must work on a screen 390 px wide, and show
  the media before the takeaway is saved.
- **Rationale:** The analyst writes takeaways there, often on a phone.
- **Acceptance criteria:** The three ways work at 390 px and 1440 px without
  horizontal scrolling of the page.
- **Verification method:** Browser check
- **Evidence location:** Filled at implementation

## Configuration impact

- One new dependency that brings ffmpeg, so the analyst installs nothing by hand.
- An optional Mastodon server name. The default is `mastodon.social`.

## Error handling

- When a network does not answer, the other results are still shown with one
  plain message.
- When making a video fails, the takeaway stays without it, and the earlier
  report is kept.

## Edge cases

- A lap without positions has no rebuilt onboard, and the choice says why.
- A video turned by a phone is shown the right way up.
- A clip that ends before the range is cut at its end, with a message.
- An older session can have no posts, because these networks are recent.

## Acceptance criteria

All requirements above pass their verification.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | Rebuilt onboard | Automated test | Filled at implementation | | |
| REQ-002 | Rebuilt video is labelled | Automated test | Filled at implementation | | |
| REQ-003 | The analyst's own files | Automated test and browser check | Filled at implementation | | |
| REQ-004 | Cut to the right moment | Automated test | Filled at implementation | | |
| REQ-005 | Search on social networks | Automated test with recorded replies | Filled at implementation | | |
| REQ-006 | Links for the other networks | Automated test | Filled at implementation | | |
| REQ-007 | No download from a network | Automated test | Filled at implementation | | |
| REQ-008 | Source under the media | Automated test | Filled at implementation | | |
| REQ-009 | Media is kept | Automated test | Filled at implementation | | |
| NFR-001 | Small files | Automated test | Filled at implementation | | |
| NFR-002 | Speed | Command run | Filled at implementation | | |
| SEC-001 | Safe files | Automated test | Filled at implementation | | |
| SEC-002 | Safe search results | Automated test | Filled at implementation | | |
| DATA-001 | Portable media | Automated test and browser check | Filled at implementation | | |
| DATA-002 | Session date | Automated test | Filled at implementation | | |
| API-001 | Media operations | Automated test | Filled at implementation | | |
| UX-001 | Add media in Explore | Browser check | Filled at implementation | | |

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

- [ ] Approve this specification by merging its pull request.

## Conflict check

No conflict. SPEC-022 stays valid: a takeaway keeps its text, basis and chart, and
the page stays self-contained. This specification adds media to it.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 | Filled at implementation | | | Not started |
| REQ-002 | Filled at implementation | | | Not started |
| REQ-003 | Filled at implementation | | | Not started |
| REQ-004 | Filled at implementation | | | Not started |
| REQ-005 | Filled at implementation | | | Not started |
| REQ-006 | Filled at implementation | | | Not started |
| REQ-007 | Filled at implementation | | | Not started |
| REQ-008 | Filled at implementation | | | Not started |
| REQ-009 | Filled at implementation | | | Not started |
| NFR-001 | Filled at implementation | | | Not started |
| NFR-002 | Filled at implementation | | | Not started |
| SEC-001 | Filled at implementation | | | Not started |
| SEC-002 | Filled at implementation | | | Not started |
| DATA-001 | Filled at implementation | | | Not started |
| DATA-002 | Filled at implementation | | | Not started |
| API-001 | Filled at implementation | | | Not started |
| UX-001 | Filled at implementation | | | Not started |

## Implementation notes

- **Assumption, social networks:** the owner wrote that images reposted by users
  are the same case and to do it. This is read as search in the application, then
  a file that the owner adds.
- **Assumption, one media item:** a takeaway holds one image or one video, to keep
  reports short and light.
- **Assumption, limits:** the values in NFR-001 are chosen for reading on a phone.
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
- [ ] Human approval recorded before status set to Approved.
