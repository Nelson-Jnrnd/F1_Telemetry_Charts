---
doc_type: spec
spec_id: SPEC-022
title: One-Step Session Reports
status: Implemented
owner: Nelson Jeanrenaud
related_issue:
related_prs: [1]
delivery_refs: [02c4ba5]
affected_components:
  - session_report
  - data_ingestion
  - analysis_workspace
  - local_ui
  - cli
affected_interfaces:
  - "CLI: report and app commands"
  - Local reports API
  - Reports page
  - LLM contract 2.0
supersedes: [SPEC-009, SPEC-010, SPEC-011, SPEC-012, SPEC-013, SPEC-014, SPEC-015, SPEC-016, SPEC-017, SPEC-018, SPEC-019, SPEC-020, SPEC-021]
superseded_by:
depends_on: [SPEC-001, SPEC-004, SPEC-007, SPEC-008]
conflicts_with: []
last_verified_at: 2026-12-26
---

# SPEC-022: One-Step Session Reports

## Summary

Choose a session, get a complete report, then explore it and add your own
takeaways. One action loads every driver, draws the charts and writes one
readable page. The application helps the analyst find and check a conclusion, and
the analyst writes it. This replaces the investigation, evidence, claim review, publication and weekend
workflow, which was too long to use and could not finish a practice report.

## Context

The owner asked for the assessment and proof mechanism to be reworked
completely, because it does not work and is too complicated for this use, and
for complete sessions to be analysed quickly with useful charts and reports.

The previous workflow had nine stages. An analyst had to pick charts, accept
claims one by one and write the headline, captions and alternative text before
anything could be exported. Reports for practice could never be exported,
because the race control messages needed to classify the session were not
loaded.

## Problem statement

Getting from "I want to look at this session" to a readable analysis takes too
many steps, and the approval steps do not make the analysis more correct.

## Goals

- A complete report for a race, sprint, qualifying or practice session from one
  command or one button.
- Exploration that lets the analyst reach their own takeaways, with the numbers,
  the reliability and the pitfalls of each comparison.
- Takeaways added to the report in one action, with their chart and a visible
  basis, without a separate review process.

## Non-goals

- Weekend synthesis across sessions.
- Editing the charts, tables or method notes of a report inside the application.
- Measuring fuel load, engine modes, tyre state or strategy intent, which public
  timing data does not contain.
- Changing the custom chart templates or race playback.
- Hosting the application for remote users.

## Users or actors

A Formula 1 analyst or fan who works on a local machine.

## Functional requirements

### REQ-001: One action per report

- **Statement:** The system must build a complete report from a season, an event
  and a session, with no other required input.
- **Rationale:** Speed is the main need.
- **Acceptance criteria:** The command and the application each produce a report
  from those three values.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_cli.py`, `tests/test_workbench_api.py`

### REQ-002: Session coverage

- **Statement:** The system must support races, sprints, qualifying, sprint
  qualifying and practice.
- **Rationale:** The owner needs to analyse complete sessions.
- **Acceptance criteria:** Each type produces takeaways, charts and tables.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

### REQ-003: Race content

- **Statement:** A race report must cover the result, places gained, race pace
  corrected for fuel, neutralisations, strategies, pit stops, tyre wear and
  places changed through pit stops. When the data exists, its charts must also
  show the start, the race against the winner's average, every lap against the
  field, the pace of each stint and sector, traffic, pit-lane times and top speed.
- **Rationale:** These answer how and why the race was won.
- **Acceptance criteria:** Known values placed in a synthetic race are found.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

### REQ-004: Qualifying content

- **Statement:** A qualifying report must cover pole and its margin, the sector
  and track zones where the time came from, the cut-off margins, teammate gaps
  and ideal laps. When the data exists, its charts must also show pedals and
  gears, every quick lap, and straight-line against corner speed.
- **Rationale:** These answer where the lap time came from.
- **Acceptance criteria:** Known values placed in a synthetic session are found.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

### REQ-005: Practice content

- **Statement:** A practice report must cover the best laps, long runs by
  compound and the run plan, and must say that fuel loads are unknown. When the
  data exists, it must have the same best-lap charts as qualifying.
- **Rationale:** Practice pace is easy to over-read.
- **Acceptance criteria:** Long-run differences under 0.3 s per lap are marked
  as close.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

### REQ-006: Basis and strength

- **Statement:** Every takeaway and every lead must state its basis in one line.
  One that compares pace must be marked when the difference is smaller than twice its
  standard error, or when fewer than five clean laps support it.
- **Rationale:** This replaces the proof and review mechanism.
- **Acceptance criteria:** No lead or takeaway has an empty basis, and a small gap
  is marked as close. When two drivers share most laps, the error comes from their
  lap-by-lap differences.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

### REQ-007: Clean laps

- **Statement:** Pace measures must leave out lap 1, in and out laps, safety car,
  virtual safety car and red-flag laps, deleted and unreliable laps, and laps
  more than 5% slower than the median of their stint.
- **Rationale:** These laps do not show car pace.
- **Acceptance criteria:** Each excluded case has a test.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

### REQ-008: Retired workflow

- **Statement:** The investigation, evidence, claim review, publication and
  weekend features must be removed. Analyses saved with them must still open
  with their sessions and charts.
- **Rationale:** Two ways to make a report would be confusing.
- **Acceptance criteria:** A saved analysis with the old fields opens.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_analysis_workspace.py`

### REQ-009: Exploration

- **Statement:** For a written report, the application must let the analyst
  compare drivers they choose over a range they choose. Races offer pace and the
  gap between two cars. Practice offers long runs. Every session with telemetry
  offers two best laps, corner by corner. Each answer must give the numbers for
  the range, a suggested sentence, its strength, and what could mislead, such as
  different tyres, traffic, pit stops or a safety car.
- **Rationale:** The owner finds automatic takeaways uninteresting and wants to
  reach conclusions with the help of the application.
- **Acceptance criteria:** Changing the range changes the numbers. Known gaps,
  stops and sector times in synthetic sessions are found.
- **Verification method:** Automated test and browser check.
- **Evidence location:** `tests/test_exploration.py`

### REQ-010: Takeaways of the analyst

- **Statement:** The analyst must be able to add a takeaway in their own words to
  the report in one action, and to edit, reorder and delete it. The report shows
  it first, with the chart of its view and its basis. There is no approval step.
  Building the same report again must keep the takeaways.
- **Rationale:** The conclusions belong to the analyst.
- **Acceptance criteria:** The words appear unchanged and escaped. The report
  contains no takeaway that the analyst did not add.
- **Verification method:** Automated test and browser check.
- **Evidence location:** `tests/test_exploration.py`

### REQ-011: Leads

- **Statement:** Automatic observations must be offered only as leads in the
  exploration. Selecting one opens the view that shows it.
- **Rationale:** They help to start, but they are not conclusions.
- **Acceptance criteria:** Every lead opens a view, and no lead appears in the
  report page.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_exploration.py`

## Non-functional requirements

### NFR-001: Speed

- **Statement:** Building a report from loaded data must take less than 30 s.
- **Rationale:** The report must be quick to use.
- **Acceptance criteria:** A full synthetic race is built within the limit.
- **Verification method:** Command run.
- **Evidence location:** Implementation notes

### NFR-002: Safe output

- **Statement:** A failed build must keep the previous report, and the system
  must not overwrite a folder that is not a report.
- **Rationale:** A new attempt must not lose work.
- **Acceptance criteria:** Both cases have a test.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

## Security and privacy considerations

### SEC-001: Local files

- **Statement:** The reports API must serve only files inside a report folder,
  and text from the timing source must be escaped in the page.
- **Rationale:** A local server must not expose other files.
- **Acceptance criteria:** Path traversal returns 404 and markup is escaped.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_workbench_api.py`, `tests/test_session_report.py`

## Data model impact

### DATA-001: Complete session data

- **Statement:** The FastF1 gateway must load race control messages for every
  session, segment results for sprint qualifying, cut-offs for the real number of
  cars, and unreduced telemetry for each driver's reference laps.
- **Rationale:** Without them, practice has no classification and speed traces
  miss braking points.
- **Acceptance criteria:** Each case has a gateway test.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_fastf1_gateway.py`

### DATA-002: Portable report

- **Statement:** A report must be a folder with one self-contained HTML page, a
  Markdown version, PNG charts, CSV tables and a JSON summary.
- **Rationale:** The report must be easy to share and reuse.
- **Acceptance criteria:** The page needs no other file and no network.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_session_report.py`

## API impact

### API-001: Reports API

- **Statement:** The local API must start a report, return its progress, list the
  reports, serve their files and download one as a ZIP file.
- **Rationale:** The application needs it.
- **Acceptance criteria:** Every operation has a test.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_workbench_api.py`

### API-003: Exploration API

- **Statement:** The local API must return the views and leads of a report, answer
  a view, and replace the takeaways of a report. A view that cannot be answered
  must return a plain message.
- **Rationale:** The application needs it.
- **Acceptance criteria:** Every operation has a test.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_workbench_api.py`

### API-002: LLM contract version

- **Statement:** The LLM contract must be version 2.0 and must not return
  observation, review or publication fields.
- **Rationale:** These fields no longer exist.
- **Acceptance criteria:** Version 2.0 is accepted and other versions are refused.
- **Verification method:** Automated test.
- **Evidence location:** `tests/test_llm_contract.py`

## UI or UX impact

### UX-001: Reports page

- **Statement:** The application must open on a Reports page with the season,
  event and session, a button that builds the report, and the result below it.
  It must be usable on a phone.
- **Rationale:** The first screen must do the main job.
- **Acceptance criteria:** A report can be built on a 390 px wide screen without
  horizontal scrolling of the page.
- **Verification method:** Browser check.
- **Evidence location:** Implementation notes

### UX-002: Readable charts

- **Statement:** Report charts must tell teammates apart without colour alone and
  must be available in a dark and a light theme. On a phone, the report must show
  a narrow version of each chart, with text that can be read without zooming.
- **Rationale:** Teammates share a team colour.
- **Acceptance criteria:** The second driver of a team uses a dashed line.
- **Verification method:** Inspection of generated reports.
- **Evidence location:** `src/f1_telemetry_charts/session_report/style.py`

## Configuration impact

New commands: `f1tc report` and `f1tc app`. The `preview` command is removed.
Reports are written to `reports/`, which Git ignores.

## Error handling

A session that cannot be loaded gives one plain message. When a command names
several sessions, the others are still built and the exit code is 1.

## Edge cases

- Very short sessions, missing telemetry and missing official results give a
  smaller report, not a failure.
- Tyre wear is not reported for wet races.
- Drivers who stopped early are left out of the best race pace comparison.

## Acceptance criteria

All requirements above pass their verification, and the owner accepts this
specification by merging its pull request.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | Report from three values | Automated test | `tests.test_cli`, `tests.test_workbench_api` | `tests/` | |
| REQ-002 | All session types | Automated test | `tests.test_session_report` | `tests/` | |
| REQ-003 | Known race values found | Automated test | `RaceReportTests`, `RaceChartTests` | `tests/test_session_report.py`, `tests/test_report_charts.py` | |
| REQ-004 | Known qualifying values found | Automated test | `QualifyingReportTests`, `BestLapChartTests` | `tests/test_session_report.py`, `tests/test_report_charts.py` | |
| REQ-005 | Close long runs marked, charts present | Automated test | `PracticeReportTests`, `BestLapChartTests` | `tests/test_session_report.py`, `tests/test_report_charts.py` | |
| REQ-006 | Basis and strength present | Automated test | `test_every_lead_has_a_basis` | `tests/test_session_report.py` | |
| REQ-007 | Exclusions applied | Automated test | `MetricTests` | `tests/test_session_report.py` | |
| REQ-008 | Old analyses open | Automated test | `test_analysis_saved_with_retired_review_fields_still_opens` | `tests/test_analysis_workspace.py` | |
| REQ-009 | Range decides the numbers | Automated test, browser | `RaceExplorationTests`, `LapExplorationTests` | `tests/test_exploration.py` | |
| REQ-010 | Own words, kept and escaped | Automated test, browser | `TakeawayTests` | `tests/test_exploration.py` | |
| REQ-011 | Leads open a view | Automated test | `test_every_session_has_views_and_leads_that_open` | `tests/test_exploration.py` | |
| NFR-001 | Under 30 s | Command run | `f1tc report --file` | Implementation notes | |
| NFR-002 | Old output kept | Automated test | `WrittenReportTests` | `tests/test_session_report.py` | |
| SEC-001 | Traversal refused, text escaped | Automated test | `test_files_outside_a_report_are_not_served`, `test_source_text_is_escaped` | `tests/` | |
| DATA-001 | Complete data loaded | Automated test | `tests.test_fastf1_gateway` | `tests/test_fastf1_gateway.py` | |
| DATA-002 | Page is self-contained | Automated test | `test_every_session_type_writes_a_self_contained_report` | `tests/test_session_report.py` | |
| API-001 | Operations work | Automated test | `tests.test_workbench_api` | `tests/test_workbench_api.py` | |
| API-003 | Operations work | Automated test | `test_a_takeaway_goes_from_a_view_into_the_report` | `tests/test_workbench_api.py` | |
| API-002 | Version 2.0 only | Automated test | `tests.test_llm_contract` | `tests/test_llm_contract.py` | |
| UX-001 | Usable on desktop and phone | Browser check | Chromium at 1440 px and 390 px | Implementation notes | |
| UX-002 | Teammates, themes and phone charts readable | Inspection, automated test | `test_phones_get_narrow_charts_and_folded_long_tables` | Implementation notes | |

## Test plan

Unit tests use full-size synthetic sessions with known answers, so a wrong
measure fails. Gateway tests use FastF1-shaped objects. The application is
checked in a browser with a synthetic session source.

## Rollback plan

Revert the pull request. Saved analyses are not rewritten when they are opened,
so older versions can still read analyses that were not saved again.

## Open questions

None.

## Human decisions required

- [x] Approve this specification and the removal of the earlier report workflow,
      by merging the pull request. Approved on 2026-12-26: PR 1 merged as `02c4ba5`.

## Conflict check

This specification replaces SPEC-009 to SPEC-021. It also removes the package
preview, run history, observation, review and export parts of SPEC-001 to
SPEC-004. Each of those four specifications has an amendment that points here.
The practice and qualifying chart templates introduced by SPEC-011 and SPEC-012
stay available as custom charts.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 | CLI, API | `cli.py`, `ui/reports.py` | `test_cli.py`, `test_workbench_api.py` | Implemented |
| REQ-002 | Report service | `session_report/service.py` | `test_session_report.py` | Implemented |
| REQ-003 | Race | `session_report/race.py`, `race_charts.py` | `test_session_report.py` | Implemented |
| REQ-004 | Qualifying | `session_report/qualifying.py`, `field_charts.py`, `traces.py` | `test_session_report.py` | Implemented |
| REQ-005 | Practice | `session_report/practice.py`, `field_charts.py` | `test_session_report.py` | Implemented |
| REQ-006 | Takeaways | `session_report/models.py`, `metrics.compare` | `test_session_report.py` | Implemented |
| REQ-007 | Lap selection | `metrics.clean_laps` | `test_session_report.py` | Implemented |
| REQ-008 | Workspace | `analysis/workspace.py` | `test_analysis_workspace.py` | Implemented |
| REQ-009 | Exploration | `session_report/explore.py`, `ExplorePanel.tsx`, `RangeChart.tsx` | `test_exploration.py`, `exploration.test.mjs` | Implemented |
| REQ-010 | Takeaways | `service.save_takeaways`, `page.py` | `test_exploration.py` | Implemented |
| REQ-011 | Leads | `Explorer.leads` | `test_exploration.py` | Implemented |
| NFR-001 | Report service | `session_report/service.py` | Command run | Implemented |
| NFR-002 | Report service | `service.write_report` | `test_session_report.py` | Implemented |
| SEC-001 | API, page | `ui/reports.py`, `session_report/page.py` | `test_workbench_api.py` | Implemented |
| DATA-001 | Gateway | `data/gateways/fastf1.py` | `test_fastf1_gateway.py` | Implemented |
| DATA-002 | Report service | `service.py`, `page.py` | `test_session_report.py` | Implemented |
| API-001 | API | `ui/reports.py` | `test_workbench_api.py` | Implemented |
| API-003 | API | `ui/reports.py` | `test_workbench_api.py` | Implemented |
| API-002 | LLM contract | `llm/contract.py` | `test_llm_contract.py` | Implemented |
| UX-001 | Reports page | `frontend/src/pages/ReportsPage.tsx` | `reportSelection.test.mjs`, browser | Implemented |
| UX-002 | Chart style | `session_report/style.py` | Inspection | Implemented |

## Implementation notes

- **Order of work:** the owner asked directly for this change, so the
  specification and the implementation arrive in the same pull request.
- **Assumption, "external level":** read as good enough for people outside the
  project to use, not as hosting.
- **Assumption, fuel:** 100 kg burned over 305 km until 2025, 70 kg from 2026, and
  0.03 s per lap for each kilogram. The report states this.
- **Assumption, traffic:** a lap that starts less than 2 s behind another car is
  in traffic.
- **Speed:** full-size synthetic sessions take 1 to 2 s to turn into reports.
- **Real sessions:** checked on 2026-12-26 with FastF1: Bahrain 2022 (FP1, FP2,
  qualifying, race), São Paulo 2022 (sprint, race), Belgium 2021 (qualifying,
  three-lap race) and Turkey 2021 (wet race). Winners, margins, pole times and
  safety car laps matched. This check fixed the time gap between two laps, a
  crash without lap data, and strategy text without tyre data. Seasons from 2023
  need a Formula 1 account, so they were not checked.
- **Addition, sign-in:** `f1tc login` hands over to the FastF1 sign-in, because
  REQ-001 cannot work for recent seasons without it. The application stores no
  password. The sign-in itself was not tested with an account.
- **Change before approval, 2026-12-26:** the owner reviewed the automatic
  takeaways and asked for their own instead. REQ-009, REQ-010, REQ-011 and API-003
  were added, and automatic takeaways left the report.
- **Assumption, language:** suggested sentences are in English, like the rest of
  the report. The analyst can write in any language.
- **Exploration check:** on Bahrain 2022, each answer took under 0.1 s once the
  session was loaded, and adding a takeaway took about a second. Checked in
  Chromium at 1440 px and 390 px.
- **Playtest, 2026-12-26:** a full run on São Paulo 2022 at 390 px, from an empty
  folder to a report with three takeaways. It led to narrow charts for phones,
  folded long tables, a takeaway chart that shows the chosen part large, and a
  form that folds away once a report exists.
- **More charts, 2026-12-26:** the owner asked for more charts. The choice of
  charts is an assumption: the questions a race analyst asks first.
- **Browser check:** a report was built and read at 1440 px and at 390 px, with no
  horizontal overflow and no page errors.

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
