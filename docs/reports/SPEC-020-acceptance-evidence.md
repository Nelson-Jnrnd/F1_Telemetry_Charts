# SPEC-020 acceptance evidence

Date: 2026-09-14

## Outcome

The final cross-cutting pass and review correction found and fixed six
acceptance defects:

- Explain exposed bounded server cursors without UI controls to advance the
  Evidence Item or relationship-history pages.
- externally controlled dialogs trapped focus but returned it to the document
  body instead of the action that opened them;
- shared transitions and loading animation did not honor reduced motion.
- viewport authority was sampled rather than reactive, allowing loaded desktop
  permissions to survive a resize into bounded review;
- server-owned cursors beyond Evidence Items, relationship history, and analyst
  notes had no reachable UI controls;
- initial stage-read failures survived only as transient toasts rather than
  durable local errors with recovery actions.

The fixes keep presentation state local, preserve the existing authority
boundaries, and introduce no new workflow or persistence model.

## Automated evidence

- `tests/test_investigation_workbench.py` exhaustively maps every declared
  Workbench mutation action through the bounded-review middleware. Only Run
  cancellation and relationship review pass the boundary; every other action
  returns `unsupported_mode` before endpoint validation.
- The fixed-scale Explain fixture contains 10 active Hypotheses, 200 Evidence
  Items, and 200 current relationship rows. Default pages remain bounded at 25
  Evidence Items and 50 relationship revisions, and cursor traversal returns
  every identity exactly once.
- Existing planner coverage exercises a 32-task Plan, while the existing
  SPEC-002/003/004 closeout fixture exercises 20 charts and 50 publication
  observations.
- Frontend route tests cover typed Compare-result and Explain-relationship
  items, direct restoration, safe invalid input, query preservation, and stage
  clearing.
- Frontend mode tests cover a live desktop-to-bounded transition, listener
  cleanup, and the dirty-draft keep/discard decision. Every mutation now sends
  the live viewport mode, while only relationship review and Run cancellation
  remain available in bounded review.
- Question history, Plans, Runs, Hypotheses, Evidence Items, relationship
  history, gaps, proposal sets, Scope candidates/history, note targets, and
  note history all expose cursor-driven load controls with identity de-duplication.
- Question, Explore, Compare, Explain, Scope, and analyst-note initial read
  failures retain the exact failure beside a local Retry action until a
  successful reload clears it.
- Backend model and route tests retain authored content as bounded inert data;
  the frontend uses ordinary React text rendering and validated typed IDs for
  route state.

## Rendered browser evidence

A deterministic local Analysis containing 10 Investigations, one loaded
Bahrain session, a two-task Plan, a succeeded attached Run, two normalized
Evidence Items, a confirmed Hypothesis target, and immutable relationship
history was exercised in the production build.

- At 1440×900 and 1280×720, Question, Explore, Compare, Explain, and Scope all
  rendered in desktop-authoring mode without page-level horizontal overflow or
  viewport-clipped controls.
- At 768×1024 and 390×844, the same five stages rendered in bounded-review mode
  without page-level horizontal overflow. Wide rails remained inside their
  labelled horizontal scroll regions, and Investigation authoring controls
  were absent.
- The populated Evidence matrix exposed scoped column and row headers plus the
  linear assistive relationship list. Scope exposed no narrow-screen creation
  action.
- Keyboard activation changed stages. The Question dirty-draft guard blocked
  navigation and retained the draft. The template path required explicit
  analytical-choice confirmation before `Use as draft` became available.
- Dialog focus stayed trapped through repeated Tab cycles and Escape restored
  focus to the opening `Activate` button after the shared-dialog fix.
- Selecting the populated Compare result wrote the typed result identity to
  the URL, and table selection retained that deep-link identity.
- The browser reported no console warnings or errors during the matrix and
  interaction checks.

## Remaining qualification

The canonical `chatbot` delivery was authorized after approved human review.
The acceptance evidence is deterministic and automated where practical; a
future human review may still repeat the walkthrough with a preferred screen
reader. The production build retains its pre-existing large-chunk warning.

## Review-correction verification

- Full backend suite: 309 passed, 1 skipped.
- Frontend: 12 tests passed, including executable target-then-note paging with
  independent cursor preservation and stable identity de-duplication; typecheck
  and production build passed.
- Round-2 focused Workbench revalidation: 29 passed. Governance,
  specification, and drift validation passed after traceability reconciliation.
- The production build retains the pre-existing large-chunk warning; backend
  dependencies emit non-failing upstream deprecation warnings.
