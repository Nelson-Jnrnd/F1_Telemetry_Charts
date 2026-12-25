---
doc_type: spec
spec_id: SPEC-020
title: Investigation Workbench UX
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - analysis_workbench
  - investigation_navigation
  - question_authoring
  - explore_planning_execution
  - comparison_workspace
  - evidence_matrix
  - scope_promotion
  - responsive_investigation_review
affected_interfaces:
  - Analysis Workbench routes and outline
  - investigation read and mutation APIs
  - plan and run progress views
  - evidence review and Scope promotion views
  - existing Findings, Story, Preview, and Export navigation
supersedes: []
superseded_by: SPEC-022
depends_on:
  - SPEC-003
  - SPEC-004
  - SPEC-009
  - SPEC-010
  - SPEC-011
  - SPEC-012
  - SPEC-013
  - SPEC-014
  - SPEC-015
  - SPEC-016
  - SPEC-017
  - SPEC-018
  - SPEC-019
conflicts_with: []
last_verified_at: 2026-09-14
---

# SPEC-020: Investigation Workbench UX

## Summary

This spec defines the desktop-first Workbench for the approved question-led
workflow. It extends the existing Analysis shell with an explicit Investigation
selector and the ordered stages `Question → Explore → Compare → Explain →
Scope`, followed by the existing `Findings → Story → Preview → Export`
publication funnel. Question authors the brief; Explore owns feasibility,
planning, and explicit Run control; Compare presents typed results with their
basis and limitations; Explain exposes hypotheses, supporting and adverse
evidence, human relationship review, categorical evaluation, and bounded gaps;
and Scope performs a separate confirmed promotion. The full authoring workflow
is desktop-only. Narrow and phone layouts provide inspection, one-relationship-
at-a-time review, safe Run cancellation, and existing publication review, but
do not claim full investigation parity.

## Context

SPEC-003 and SPEC-004 implement one local, outline-driven Analysis Workbench
with accessible components, responsive navigation, sessions, chart instances,
and the existing Scope/Findings/Story/Preview/Export surfaces. SPEC-009 through
SPEC-013 govern typed findings and publication behavior. That Workbench is
artifact-led: sessions and charts dominate navigation, while investigative
intent, analytical choices, hypotheses, adverse evidence, and next-analysis
decisions are not first-class surfaces.

SPEC-014 approves one hybrid product and fixes the end-to-end stage sequence.
SPEC-015 through SPEC-019 define the Investigation records, Question revisions,
Hypotheses, annotations, capabilities, feasibility, plans, Runs, typed results,
evidence graph, evaluations, Scope revisions, bounded gaps, six initial F1
templates, and finite relationship rules. Those specifications deliberately
defer detailed presentation and interaction to this spec.

This specification does not decide whether legacy artifact-led navigation
remains visible during migration or when the new path becomes the default.
SPEC-021 owns that rollout decision and the concrete handoff from an Evidence
Scope revision into the existing publication authority. Until then, the new
Scope surface creates and inspects investigation promotion records without
changing Findings or publication state.

## Problem statement

The approved authority model is safe only if the interface preserves its
boundaries. A single “analyse” action would hide the separation between
question confirmation, plan creation, execution, result status, relationship
review, hypothesis evaluation, and publication promotion. A chart-first page
would encourage analysts to treat a rendering as the question or evidence
authority. A positive-only summary or numerical evidence score would conceal
contradictions, confounders, and unresolved alternatives.

The Workbench therefore needs a coherent investigation workspace where the
current question remains visible, consequential choices are confirmed before
calculation, results are inspectable beside their basis, all material evidence
is reviewable, history and stale states remain available, and every mutation
has one explicit scope. It must remain usable without an LLM and must not imply
full phone authoring where the evidence density and review decisions require a
desktop surface.

## Goals

- Extend the existing Analysis Workbench rather than create a second product.
- Make the current Investigation and Question revision unambiguous.
- Present the nine approved stages in a stable sequence without turning them
  into a progress percentage or automatic wizard.
- Assign feasibility, planning, Run control, results, evidence review,
  evaluation, gaps, and promotion to clear stages.
- Keep source, basis, scope, quality, limitations, freshness, and history
  inspectable beside every governed item.
- Make plan creation, Run authorization, relationship review, evaluation, gap
  acceptance, and Scope creation visibly separate human actions.
- Present supporting, challenging, contradictory, contextual, confounding,
  insufficient, unavailable, and non-identifiable material together.
- Support the six approved catalogue templates plus bounded custom questions
  using explicit analyst-selected capability goals and no language inference.
- Reuse tables and charts as synchronized renderings of typed results rather
  than separate evidence authority.
- Provide desktop authoring and a deliberately bounded narrow/mobile review
  experience.
- Preserve accessible keyboard use, stable layouts, responsive inspection, and
  concise non-technical labels.
- Leave legacy coexistence, publication application, feature flags, and rollout
  to SPEC-021.

## Non-goals

- Changing any persisted Investigation, Question, Hypothesis, Plan, Run,
  result, evidence, Evaluation, Scope, finding, or publication schema or
  semantics.
- Introducing new analytical capabilities, question templates, relationship
  rules, evidence roles, dispositions, scores, or publication policies.
- Inferring goals or parameters from unrestricted natural language.
- Calculating measurements, ranking evidence, selecting favourable intervals,
  or interpreting charts independently of typed results.
- Automatically creating a Plan, starting a Run, accepting a relationship,
  evaluating a Hypothesis, accepting a gap proposal, promoting Scope, or
  advancing to publication.
- Full mobile or narrow-screen investigation authoring parity.
- Mobile Question or Hypothesis editing, planning, Run creation or retry,
  categorical Evaluation, gap-resolution actions, Scope promotion, recovery,
  cleanup, or archive/restore operations.
- Deciding whether existing Sessions, Charts, Scope, or publication navigation
  remains visible after migration; SPEC-021 owns coexistence and retirement.
- Applying an Evidence Scope revision to Findings, Story, Preview, Export, or
  standard-weekend synthesis; SPEC-021 owns that integration.
- LLM assistants, prompts, generated prose, model settings, API accounts, or
  network services.
- Replacing the established visual design system or chart renderers.

## Users or actors

- **Motorsport analyst:** authors and revises questions and hypotheses,
  confirms analytical choices, creates Plans and Runs, reviews results and
  evidence, records evaluations, and promotes Scope on desktop.
- **Mobile reviewer:** inspects an existing investigation, reviews one existing
  relationship proposal at a time, may cancel an active Run, and uses existing
  publication review where supported.
- **Publication author or editor:** continues from a promoted Scope into the
  existing governed publication surfaces once SPEC-021 enables the handoff.
- **Analysis Workbench:** renders exact lower-layer authority state and invokes
  one explicit local operation per user action.
- **Screen-reader and keyboard user:** receives the same data, status,
  relationships, confirmation, and recovery access without relying on color,
  pointer precision, or visual charts.

## Authoritative concepts

### One Analysis shell and explicit Investigation focus

`Analysis` remains the top-level workspace. The existing shell, top-level
Analysis context, loaded sessions, snapshot health, chart artifacts, save/open
behavior, and publication surfaces are reused. An Investigation is selected
inside the current Analysis; it is not a new application, browser root, report,
or data-loading authority.

The desktop header shows the Analysis identity, current Investigation title,
lifecycle, integrity state, current Question summary, and unsaved or stale-
write state. An Investigation switcher lists title, lifecycle, current Question
summary, updated time, and integrity state without ranking by analytical result,
publication readiness, or effect size. When several Investigations exist, none
is silently selected on Analysis open. Creating an Investigation does not
automatically make it active or plan-ready; the analyst explicitly focuses it.

Create, complete, reopen, archive, restore, branch, and repair actions use
focused dialogs or sheets with exact consequences. Archive hides rather than
deletes. Switching Investigation never changes lifecycle, evidence,
evaluation, Scope, or publication state.

### Stage navigation is derived presentation

The focused Investigation exposes this fixed stage rail:

`Question → Explore → Compare → Explain → Scope → Findings → Story → Preview → Export`

The rail is navigation, not a persisted workflow state machine. It does not
store an overall completion percentage, evidence score, current truth, or
publication readiness. Each stage shows only a concise summary derived from its
own underlying authority: Question revision state; Plan feasibility and Run
status; result availability and freshness; evidence review and Evaluation
state; Scope currency; then the existing Findings, Story, Preview, and Export
states.

Every stage with retained material remains inspectable even when an upstream
authority is now stale. Actions are gated by exact prerequisites, while
inspection is not hidden. Moving backward never deletes later history. A
semantic Question change creates a revision and makes dependent Plans, Runs,
relationships, Evaluations, and Scope visibly historical or outdated under
their governing specifications. The interface never rewrites them in place.

Navigation does not automatically run an operation or advance to the next
stage. After a successful operation, the current stage displays the new state
and a separately invoked next-stage action. Browser back/forward and a copied
local deep link restore the selected Investigation, stage, and inspectable item
without mutating analytical authority.

### Desktop workspace composition

Full authoring is designed for a desktop viewport. The stable composition is:

```text
+--------------------------------------------------------------------------+
| Analysis context | Investigation selector | lifecycle / integrity / save |
+------------------+-------------------------------------+-----------------+
| Stage rail       | Primary stage workspace             | Context         |
| Question         | brief, plan, results, matrix, Scope | inspector       |
| Explore          |                                     | source / basis  |
| Compare          |                                     | limits / history|
| Explain          |                                     |                 |
| Scope            |                                     |                 |
| Findings ...     |                                     |                 |
+------------------+-------------------------------------+-----------------+
```

The stage rail and context inspector are independently collapsible. The center
workspace remains the only primary editing surface. The inspector is selection-
sensitive and shows exact identity, provenance, basis, parameters, coverage,
quality, limitations, freshness, review history, and linked authorities. It
never calculates or summarizes a new measurement.

The primary workspace may use tabs or disclosures inside one stage only where
they separate peer views of the same authority. A modal is reserved for focused
creation, confirmation, conflict resolution, or large chart inspection; it is
not the main investigation workspace. One context-dependent primary action is
visually strongest at a time. Secondary, destructive, historical, and advanced
actions remain visually distinct.

### Question stage

Question is the only stage that authors the current investigative brief. It
contains:

- current Question text, requested answer mode, session, subjects, comparison,
  interval or other scope, assumptions, unknowns, exclusions, intended use,
  origin, revision, and parent;
- the six SPEC-019 templates in approved order, with session scope, required
  choices, answer boundary, and material limitations visible before selection;
- a secondary `Custom question` path that requires the analyst to select one or
  more registered semantic goals and every required typed parameter explicitly;
- proposed catalogue defaults and deterministic derivations labeled by origin;
- the proposed structured Evaluation Target and its claim kind, expected
  observations, alternatives, assumptions, unknowns, and conditions; and
- revision history, branch, reframe, and current-revision controls.

Template selection populates a draft only. Custom question text never maps to a
goal through text interpretation. Saving a semantically changed draft creates a
new immutable revision after confirmation. Leaving with an unsaved semantic
draft offers `Keep editing`, `Save new revision`, and `Discard draft`; it never
auto-saves authority or overwrites a revision. Viewing an old revision is
clearly historical, and `Reframe from this revision` creates a new child rather
than making the old revision current.

### Explore stage

Explore owns feasibility, analytical choices, immutable Plan creation, and
explicit Run control. Its ordered sections are:

1. source and snapshot coverage for the current Question;
2. requested goals and parameter bindings with origin;
3. capability feasibility and ambiguity;
4. an ordered Plan preview grouped by requested goal, with dependencies nested
   or disclosed rather than shown only as an unlabeled graph;
5. Plan identity, policy, limitations, diagnostics, and currency;
6. Run authorization options; and
7. current and historical Run progress and results summary.

`Create plan` and `Run analysis` are separate actions. A ready or degraded Plan
may be run only after its exact identity, source snapshot, goals, consequential
bindings, and limitations are visible. Replan creates a new Plan. Historical
replay, force recompute, retry as a new Run, cancellation, interrupted-Run
recovery, and cleanup preview are separately labeled advanced operations with
the confirmations required by SPEC-017.

Run progress shows stable task order, current task, completed, reused, failed,
blocked, cancelled, and retained-result counts. It does not call operational
success evidence support. Cancellation may show `cancelling` until the current
provider stops. Independent branch success and partial failure remain visible.
No success automatically opens Compare.

### Compare stage

Compare presents typed analytical results in requested-goal and stable Plan
order, never by effect magnitude, apparent support, reportability, or chart
availability. It contains:

- the exact comparison brief and current Plan/Run identity;
- result summary cards with analytical availability, measurement category,
  quality, coverage, current/outdated state, and limitations;
- a data table as the accessible canonical presentation of displayed values;
- zero or more approved charts as synchronized renderings of the same result;
- explicit comparator, interval, sample, exclusion, compound, tyre-age, lap,
  method, sign, units, and confounder basis as applicable; and
- historical and alternative Run results available only through explicit
  selection and visibly separated from current results.

Selecting a result, table row, chart series, interval, lap, stint, stop, run, or
sector synchronizes the other visible renderings and the context inspector when
the underlying identities match. Presentation selection is ephemeral and does
not change the Question, Plan, result, evidence role, or Scope. Charts never
replace the result table, hide excluded samples, infer a finding, or become the
evidence identity.

Compare offers `Review evidence` when current normalized evidence exists. It
does not let the analyst cherry-pick which completed current results enter the
SPEC-018 candidate accounting, and it does not promote or publish a selected
chart. Missing, partial, unavailable, confounded, and non-identifiable results
remain in stable position with their exact next action or limitation.

### Explain stage

Explain is organized around analyst-owned Hypotheses and the complete material
candidate set. Its primary desktop views are:

- a peer Hypothesis list in creation order then stable ID, with lifecycle,
  target, latest disposition, freshness, and review readiness;
- an evidence matrix whose rows are Evidence Items and whose columns are active
  Hypotheses, with each populated cell showing relationship role, proposal or
  review state, materiality, and freshness;
- a review queue separating rule proposals, analyst-authored proposals,
  accepted, rejected, retired, stale, and unreviewed relationships;
- a categorical Evaluation editor with reason codes, conditions, limitations,
  supplementary proposals, structural eligibility, and `unresolved` always
  available; and
- the bounded Evidence Gap and next-analysis proposal surface.

Filters alter presentation only and always show the filtered count beside the
complete candidate count. They cannot change candidate completeness,
readiness, Evaluation eligibility, or proposal order. Support and adverse roles
remain available together; no default filter hides challenge, contradiction,
confounding, insufficiency, unavailability, or non-identifiability. No score,
percentage, weight, vote, edge count, winner, confidence meter, or ranked
Hypothesis treatment appears.

Relationship acceptance, rejection, retirement, and manual proposal are
separate stale-write-safe actions. A focused review shows the exact target,
source result, scope, basis, role definition, materiality, rationale,
limitations, proposal origin, and freshness before the decision. Recording an
Evaluation is a later separate confirmation and cannot auto-review
relationships.

Gap proposals show the gap kind, expected discriminating observation,
alternatives affected, required inputs, resource expectation, limitations,
proposal counts, policy limits, and stop state. `Use proposal` creates a
confirmed PlanningRequest and returns to Explore; it never creates a Plan or
Run. `Stop investigation` records the human stop decision without hiding the
unresolved Evaluation.

### Scope stage

Scope presents all current material eligible or ineligible for promotion. The
analyst selects exact Evidence Items, relationship revisions, and optional
Evaluation revisions and assigns one approved inclusion role:
`candidate_finding`, `context`, or `limitation`. Ineligible and stale material
remains visible with reasons and cannot be selected.

The confirmation summary shows the exact Question revision, selected items,
relationships, Evaluations, roles, rationale, limitations, and dependency
fingerprint. It also shows every current accepted challenging, contradictory,
or confounding item related to a selected candidate that is not included. The
analyst must acknowledge each displayed omission but is not forced to promote
it. This acknowledgement is interaction audit, not a new evidence role,
Evaluation input, or publication disposition.

`Create Scope revision` is a separate confirmed action. It does not navigate to
Findings, apply the Scope to publication, change reportability, or mutate a
prior revision. Scope history remains inspectable with current/outdated state
and exact selection differences. Until SPEC-021 is implemented, Findings may
be visited for existing legacy material but the new Scope has no publication
side effect.

### Annotations and context inspection

On desktop, an analyst may add, revise, archive, and inspect human Annotations
from any investigation stage against the exact supported target types in
SPEC-015. Annotation controls are visually labeled `Analyst note`; they are
never placed inside measured-value fields or represented as evidence. Editing
creates a retained revision and never changes review state.

The context inspector uses one consistent field order across stages: identity
and status; source and provenance; scope and comparison basis; method and
parameters; coverage and quality; limitations and reasons; freshness and
dependencies; then history and linked records. Empty optional groups are
omitted. Technical hashes and full IDs use progressive disclosure while short
stable labels and copy controls remain available.

### Desktop, narrow, and phone boundary

Full Question-through-Scope authoring must work at 1440×900 and 1280×720 CSS
pixels with no page-level horizontal overflow. At constrained widths, the
three-pane layout becomes one primary column: stage navigation becomes a
labelled stage menu, and the context inspector becomes a full-width sheet or
inline disclosure. Wide tables and the evidence matrix may scroll inside their
own labelled region, but the page and primary actions must not require
horizontal scrolling.

At 768×1024 and 390×844, the investigation is a bounded review surface. It may:

- select and inspect an existing Investigation and retained revisions;
- navigate and inspect every stage, result table, chart, evidence relationship,
  Evaluation, Scope revision, diagnostic, limitation, and history item;
- accept, reject, or retire one existing relationship proposal at a time after
  showing its complete focused-review context and collecting required rationale;
- request confirmed cancellation of an active Run; and
- preserve all existing mobile publication inspection and review behavior.

It may not create, revise, branch, complete, archive, restore, or repair an
Investigation; edit a Question, target, Hypothesis, or Annotation; create or
replan a Plan; start, retry, replay, recover, or force-recompute a Run; author a
manual relationship; record a Hypothesis Evaluation; generate, accept, or stop
a gap proposal; create a Scope revision; or perform cleanup. A direct link to a
desktop-only action opens its current context read-only with the concise status
`Desktop action`; it performs no mutation.

Mobile relationship review never uses swipe-only gestures or hides source,
scope, role, limitations, freshness, and rationale behind a chart. Mobile Run
cancellation retains the same confirmation and exact stale-write protection as
desktop. This boundary does not remove any existing mobile publication action;
SPEC-021 must reconcile overlaps during rollout.

### State, feedback, and recovery

The interface uses canonical lower-layer status terms and concise human labels.
Operational state, analytical availability, evidence review, Evaluation,
Scope, and publication readiness are visually and semantically separate. Color
is never the sole distinction. Hover-only detail is duplicated through focus
or disclosure.

Every mutation exposes pending state, blocks duplicate submission, and returns
focus to the changed item or actionable error. Success does not erase warnings.
Field errors remain beside the field; cross-record errors remain in the stage;
global filesystem or integrity failures use a persistent alert. Toasts may
confirm success but are never the only location of a failure, limitation,
stale state, or next action.

Stale writes preserve the unsaved draft separately and offer `Inspect current`,
`Refresh`, and the governing safe recovery operation. Broken references,
orphans, interrupted Runs, invalid results, and unsupported versions never
silently repair, resume, adopt, delete, or overwrite. Destructive or historical
actions show exact targets and consequences before confirmation.

## Functional requirements

### REQ-001: Extend the existing Analysis Workbench

- **Statement:** The question-led UX must operate inside the existing Analysis
  shell and reuse its Analysis, session, snapshot, chart, save/open, and
  publication context.
- **Rationale:** A separate application would duplicate authority and confuse
  navigation.
- **Acceptance criteria:** One Analysis can expose legacy resources and
  Investigations without copying snapshots or reports; opening an Investigation
  retains the same Analysis identity; no parallel top-level workspace or
  publication store is introduced.
- **Verification method:** Architecture inspection, component integration, and
  Analysis regression tests.
- **Evidence location:** `frontend/src/pages/AnalysisWorkbenchPage.tsx` keeps
  manual proposal and accepted/rejected/retired review in separate focused
  confirmations with exact source, target, scope, basis, role definition,
  rationale, limitations, origin, compatibility, and freshness. `frontend/src/api.ts`
  invokes one existing evidence operation per action, and
  `tests/test_investigation_workbench.py` verifies desktop-only proposal,
  bounded-review decision access, stale-write atomicity, immutable review
  history, and no Evaluation side effect. Categorical Evaluation remains a
  later slice.

### REQ-002: Make Investigation focus explicit

- **Statement:** Desktop users must explicitly create, focus, complete, reopen,
  archive, and restore Investigations using the SPEC-015 lifecycle.
- **Rationale:** Multiple questions can coexist without one becoming an
  implicit priority.
- **Acceptance criteria:** The switcher exposes title, lifecycle, Question
  summary, integrity, and update time; several Investigations produce no
  implicit focus; switching changes no authority other than explicit focus;
  archived records are hidden by default and recoverable.
- **Verification method:** Component, lifecycle, ordering, and keyboard tests.
- **Evidence location:** `EvidenceService.preview_scope` derives the exact
  selected authority, dependency fingerprint, and every current accepted
  omitted `challenges`, `contradicts`, or `confounds` relationship without
  writing. `ScopeConfirmationView` and the desktop confirmation render those
  identities and require an exact per-relationship acknowledgement set;
  `EvidenceService.create_scope` rejects a missing, additional, duplicate, or
  stale acknowledgement set. `tests/test_investigation_workbench.py` proves
  preview byte parity, omission visibility, bounded-review denial, rejection
  without acknowledgement, and retained acknowledgement audit.

### REQ-003: Present the canonical stage rail

- **Statement:** The focused Investigation must present all nine approved stages
  in fixed order and derive each stage summary from its governing authority.
- **Rationale:** Users need one coherent path without a false overall score.
- **Acceptance criteria:** Every stage is navigable; no progress percentage,
  combined readiness, or evidence score appears; stage badges preserve lower-
  layer terms and link to reasons; navigation performs no analytical mutation.
- **Verification method:** Navigation, state-mapping, and copy tests.
- **Evidence location:** The Scope confirmation states that publication effect
  is `None`; successful creation refreshes Scope in place and does not change
  stage navigation. `tests/test_investigation_workbench.py` proves every file
  outside the Investigation evidence directory remains byte-equivalent after
  creation while the new immutable Scope revision and history become
  inspectable.

### REQ-004: Preserve backward iteration and history

- **Statement:** Returning to an earlier stage and revising semantic intent must
  preserve all later immutable history and expose derived outdated state.
- **Rationale:** Investigation is iterative, but audit cannot be rewritten.
- **Acceptance criteria:** Older Plans, Runs, results, relationships,
  Evaluations, and Scope revisions remain inspectable; a new Question revision
  never edits them; actions on stale state are blocked with exact reasons;
  inspection remains available.
- **Verification method:** Cross-stage transition, revision, and freshness
  tests.
- **Evidence location:** The Question workspace preserves every retained
  revision and offers separate historical `Reframe` drafting and confirmed
  `Use unchanged` restoration. Both create a new immutable child revision;
  neither rewrites history. Cross-stage currency coverage in
  `tests/test_investigation_workbench.py` proves retained Plans and Runs become
  derived outdated state after a semantic Question revision.

### REQ-005: Support catalogue and bounded custom questions

- **Statement:** Question must offer the six SPEC-019 templates and a secondary
  custom path requiring explicit registered goals and typed parameters.
- **Rationale:** The initial catalogue should be approachable without removing
  expert use of approved reusable capabilities.
- **Acceptance criteria:** Templates retain fixed order and limitations; custom
  text alone produces no mapping; missing explicit goals or parameters remains
  draft or needs input; no template is selected from text similarity.
- **Verification method:** Catalogue, custom-goal, no-inference, and accessibility
  tests.
- **Evidence location:** The Question stage presents all six SPEC-019 templates
  in fixed order with session scope, answer boundary, and limitations in
  `frontend/src/pages/AnalysisWorkbenchPage.tsx`. Template entry requires an
  exact ready catalogue proposal after explicit session, claim, typed-choice,
  and confirmation input. The custom path reads registered capabilities and
  requires explicit goals, subjects, and typed parameters before creating a
  local Question draft; text alone never selects a goal. Saving the initial or
  revised Question remains a later separate confirmation and creates no Plan or
  Run.

### REQ-006: Make Question revision and origin visible

- **Statement:** Question must expose current and historical revisions and the
  origin of every material scope, binding, default, and derivation before
  planning.
- **Rationale:** Analysts must see reframing and hidden-default risk.
- **Acceptance criteria:** Analyst, catalogue, and deterministic origins are
  distinguishable; template selection is a draft; semantic save creates a new
  revision; old revisions are labelled historical; branch/reframe preserves
  parentage.
- **Verification method:** Revision, origin, draft, and branch interaction tests.
- **Evidence location:** Exact current and historical revisions, template or
  custom origin, scope and statement provenance, immutable new-revision save,
  and historical `Reframe from this revision` parentage are implemented in
  `frontend/src/pages/AnalysisWorkbenchPage.tsx`, `frontend/src/api.ts`, and
  covered by `tests/test_investigation_workbench.py`.

### REQ-007: Guard unsaved semantic drafts

- **Statement:** Leaving Question with an unsaved semantic draft must require an
  explicit keep, save-new-revision, or discard decision.
- **Rationale:** Silent auto-save or loss could change analytical intent.
- **Acceptance criteria:** Browser, stage, and Investigation navigation all
  invoke the guard; save validates and confirms the new revision; discard
  changes no authority; stale conflicts preserve the draft.
- **Verification method:** Navigation-guard, stale-write, and reload tests.
- **Evidence location:** The Workbench keeps semantic edits local and guards
  stage, Investigation, browser Back, and page-unload navigation with explicit
  keep, save-new-revision, and discard choices. Exact-token and stale-write
  atomicity are covered by `tests/test_investigation_workbench.py`; automated
  browser interaction coverage remains pending.

### REQ-008: Present feasibility and choices before planning

- **Statement:** Explore must show exact snapshot coverage, goals, parameter
  origins, capability eligibility, ambiguity, defaults, limitations, and
  diagnostics before Plan creation.
- **Rationale:** Deterministic planning is unsafe when consequential choices are
  visually hidden.
- **Acceptance criteria:** Ready, degraded, needs-input, unavailable, and not-
  identifiable remain distinct; missing choices are actionable; ambiguity
  exposes alternatives without auto-selection; planning performs no execution.
- **Verification method:** State-matrix, ambiguity, choice, and accessibility
  tests.
- **Evidence location:** Persisted Explore Plan views expose exact source
  snapshot coverage, requested goals, typed parameter values and origins,
  outcome, limitations, and diagnostics in
  `src/f1_telemetry_charts/analysis/investigations/workbench.py` and
  `frontend/src/pages/AnalysisWorkbenchPage.tsx`; current-Question preflight
  presents the five outcomes and exact choices before the separate Plan write.

### REQ-009: Preview immutable Plans clearly

- **Statement:** Explore must present a Plan grouped by goal with stable task
  order, disclosed dependencies, exact identity, currency, policies,
  limitations, and diagnostics.
- **Rationale:** A node graph alone does not explain what will run or why.
- **Acceptance criteria:** Shared dependencies are not duplicated; historical
  and current Plans are distinct; outdated reasons are inspectable; replan is a
  new action and Plan; blocked attempts remain inspectable.
- **Verification method:** Plan-order, dependency, history, and currency tests.
- **Evidence location:** Paged persisted Plans, explicit selection, stable task
  grouping with shared dependencies, exact references, policy, limitations,
  diagnostics, and derived currency are covered by
  `tests/test_investigation_workbench.py` and rendered in
  `frontend/src/pages/AnalysisWorkbenchPage.tsx`.

### REQ-010: Separate Plan creation from Run authorization

- **Statement:** `Create plan` and `Run analysis` must be separate explicit
  actions with no automatic chaining or stage advance.
- **Rationale:** Agreeing to a calculation plan is distinct from spending
  resources to execute it.
- **Acceptance criteria:** Run confirmation names the exact Plan, snapshot,
  goals, consequential bindings, and limitations; only ready or degraded
  current Plans are normally runnable; success stays in Explore until the user
  navigates.
- **Verification method:** Authorization-boundary and navigation tests.
- **Evidence location:** The Explore stage is side-effect free and exposes Plan
  and Run as separate exact authorities; its read path creates neither. Plan
  creation and stale-safe attachment are separate desktop actions, create no
  Run, and remain unavailable in bounded review. `Run analysis` adds a later
  confirmation over the exact actively attached current Plan, discloses its
  Question, snapshots, goals, bindings, tasks, and limitations, and submits one
  idempotent normal Run request without advancing stages. The server rejects
  inadmissible or bounded-review requests; coverage is in
  `tests/test_investigation_workbench.py` and the Explore workspace.

### REQ-011: Expose exact execution and recovery behavior

- **Statement:** Explore must expose stable task progress, reused versus
  calculated results, partial branches, cancellation, retry lineage, replay,
  force recompute, interrupted recovery, and cleanup without conflating them
  with analytical meaning.
- **Rationale:** Hidden cache, failure, or recovery behavior undermines trust.
- **Acceptance criteria:** Operational and analytical states use separate
  fields; cancellation pending is visible; retry creates a new Run; replay and
  recompute require their approved confirmations; recovery and cleanup never
  occur automatically.
- **Verification method:** Run lifecycle, partial-failure, reuse, recovery, and
  accessibility tests.
- **Evidence location:** Paged Run history exposes exact lifecycle, retry
  lineage, current task, calculated, reused, pending, failed, blocked,
  cancelled, and retained-result counts with operational state separate from
  derived currency in `src/f1_telemetry_charts/analysis/investigations/workbench.py`
  and `tests/test_investigation_workbench.py`. Explore now exposes separately
  confirmed historical replay, force recompute, cancellation, new-Run retry,
  interruption recovery, terminal Run attachment, and preview-before-confirm
  cleanup through the existing SPEC-017 operations. Exact executor-owned replay
  reasons and Run attachment state are included in the read contract.

### REQ-012: Order Compare by requested analytical intent

- **Statement:** Compare must order results by requested goal and stable Plan
  order rather than effect, support, reportability, or chart availability.
- **Rationale:** Output ordering must not steer the analyst toward a favourable
  conclusion.
- **Acceptance criteria:** Value and status permutations do not reorder goal
  groups; current and historical Runs are visibly separate; missing and adverse
  states retain their position and reasons.
- **Verification method:** Adversarial ordering and history tests.
- **Evidence location:** `CompareStageView` composes the exact selected Run and
  immutable Plan in PlanningRequest goal order and Plan-node order, while each
  task retains its operational/result status in place. Adversarial reverse-goal
  and explicit historical-selection coverage is in
  `tests/test_investigation_workbench.py`.

### REQ-013: Present basis and limitations beside results

- **Statement:** Every result presentation must expose its exact subjects,
  scope, comparator, interval, samples, exclusions, method, sign, units,
  coverage, quality, limitations, provenance, and freshness as applicable.
- **Rationale:** A scalar or chart without its basis invites false comparison.
- **Acceptance criteria:** Required fields appear in the result card, table, or
  adjacent inspector; progressive technical detail remains reachable;
  unavailable and confounded results retain their underlying observations and
  reasons.
- **Verification method:** Result-kind view-model, copy, and browser tests.
- **Evidence location:** Each Compare result carries its exact immutable result
  envelope and typed `AnalyticalResultRecord`, including subjects, boundaries,
  parameters and origins, analytical basis, provenance, coverage, quality,
  warnings, limitations, method, policy, snapshot, and fingerprints. The
  table-first UI and context inspector render this contract.

### REQ-014: Synchronize tables, charts, and inspection

- **Statement:** Matching selections in result tables, charts, and the context
  inspector must synchronize through exact result and sample identities without
  mutating authority.
- **Rationale:** Analysts need to move between overview and evidence detail
  without losing context.
- **Acceptance criteria:** Table-first access exists for every displayed chart
  value; keyboard and pointer selection produce the same focused item; excluded
  samples remain inspectable; removing a renderer does not remove the result.
- **Verification method:** Component synchronization, keyboard, and renderer-
  absence tests.
- **Evidence location:** `frontend/src/pages/AnalysisWorkbenchPage.tsx` derives
  inert result/JSON-pointer selection IDs, renders every typed payload leaf in
  an accessible table, and synchronizes result cards, table rows, optional
  chart renderings, and the context inspector without a mutation. The table
  remains present when no chart renderer exists.

### REQ-015: Preserve complete candidate accounting

- **Statement:** Compare and Explain must expose every current normalized
  candidate required by SPEC-018, regardless of current visual filters or
  apparent support.
- **Rationale:** Manual chart or row selection must not silently narrow evidence
  review.
- **Acceptance criteria:** Filters show visible and total counts; candidate
  readiness uses the complete set; no default hides adverse or unavailable
  material; `Review evidence` does not promote or publish selected renderings.
- **Verification method:** Candidate-completeness, filter, and bias tests.
- **Evidence location:** Compare reports visible normalized items beside the
  complete expected task-outcome count by reading the current evidence graph
  without refreshing it. The attached terminal-Run fingerprint join is covered
  by the Compare/evidence tests; `Review evidence` remains gated off until the
  later Explain handoff action slice.

### REQ-016: Present Hypotheses as independent peers

- **Statement:** Explain must list active and retired Hypotheses without winner,
  rank, score, or mutual-exclusion treatment and must preserve revision history.
- **Rationale:** Alternatives may coexist and require independent evaluation.
- **Acceptance criteria:** Stable creation order then ID is used; editing creates
  a revision; retirement preserves history; one disposition does not reorder or
  alter another Hypothesis.
- **Verification method:** Multi-hypothesis, ordering, revision, and lifecycle
  tests.
- **Evidence location:** `frontend/src/pages/AnalysisWorkbenchPage.tsx` exposes
  separately confirmed create, immutable revise, retire, and restore actions
  with complete revision history while preserving creation order and peer
  presentation. `frontend/src/api.ts` calls the existing Investigation
  authority operations, and `tests/test_investigation_workbench.py` verifies
  immutable history plus the desktop-only mutation boundary.

### REQ-017: Provide an accessible evidence matrix

- **Statement:** Explain must provide a desktop evidence matrix with Evidence
  Items as rows, active Hypotheses as columns, and current relationship role,
  review state, materiality, and freshness in cells.
- **Rationale:** The relationship between several observations and alternatives
  is easier to audit as a matrix than isolated positive summaries.
- **Acceptance criteria:** Row and column headers remain associated during
  keyboard navigation and internal scrolling; empty cells mean no relationship,
  not insufficiency; all six roles and all review states are distinguishable
  without color; a linear accessible alternative exposes identical content.
- **Verification method:** Matrix semantics, screen-reader, keyboard, and
  responsive tests.
- **Evidence location:** `frontend/src/pages/AnalysisWorkbenchPage.tsx` renders
  semantic row/column headers, categorical cell text, a linear screen-reader
  equivalent, and bounded cursor paging; `tests/test_investigation_workbench.py`
  verifies complete candidate accounting and stable paging.

### REQ-018: Separate relationship review from Evaluation

- **Statement:** Proposal inspection, relationship decision, and categorical
  Hypothesis Evaluation must be separate focused actions.
- **Rationale:** Reviewing an edge is not deciding the overall evidence state.
- **Acceptance criteria:** Proposed never looks accepted; each decision shows
  target, source, basis, role, rationale, limitations, origin, and freshness;
  Evaluation lists structural blockers and always permits `unresolved`; no
  action auto-performs another.
- **Verification method:** Review, stale-write, Evaluation, and authorization
  tests.
- **Evidence location:** `frontend/src/pages/AnalysisWorkbenchPage.tsx`,
  `frontend/src/api.ts`, and `tests/test_investigation_workbench.py` cover
  separate proposal, review, and Evaluation confirmations, exact context,
  structural blockers, stale-write atomicity, and bounded-review authorization.

### REQ-019: Keep all adverse evidence visible

- **Statement:** Explain must keep challenging, contradictory, confounding,
  insufficient, unavailable, and non-identifiable material visible alongside
  support and context.
- **Rationale:** A positive-only interface creates confirmation bias.
- **Acceptance criteria:** No positive-only default exists; filters are explicit
  and reversible; role, materiality, source, scope, rationale, limitations, and
  freshness remain inspectable; no aggregate evidence score or count ranking is
  rendered.
- **Verification method:** Default-state, filter, role, and forbidden-score
  tests.
- **Evidence location:** The unfiltered Explain matrix and relationship history
  in `frontend/src/pages/AnalysisWorkbenchPage.tsx` render all categorical roles,
  materiality, rationale, limitations, and freshness without scores or ranking;
  the schema and read assertions are in `tests/test_investigation_workbench.py`.

### REQ-020: Provide bounded gap-resolution controls

- **Statement:** Explain must display the exact SPEC-018 gap and proposal bounds,
  rationale, expected discrimination, resource expectation, limitations, and
  stop states before a user acts.
- **Rationale:** “More analysis” must be finite, explained, and optional.
- **Acceptance criteria:** Five-gap, three-per-gap, and eight-total limits and
  truncation are visible; use creates a confirmed PlanningRequest and returns to
  Explore; it creates no Plan or Run; stopping preserves the unresolved state.
- **Verification method:** Gap-boundary, navigation, stop, and authorization
  tests.
- **Evidence location:** `ExplainStageView` exposes independently bounded exact
  gap and proposal-set history, per-Evaluation active counts, fixed policy
  limits, stop states, freshness, and proposal detail. The Explain workspace
  provides separate confirmed create, generate, stop, and use actions; use
  returns the exact PlanningRequest to Explore without creating a Plan or Run.
  Authorization, paging, byte-parity, stale-stop, and authority-separation
  coverage is in `tests/test_investigation_workbench.py`.

### REQ-021: Keep Annotations visibly human and non-evidential

- **Statement:** Desktop stages must support SPEC-015 Annotation lifecycle with
  consistent `Analyst note` labeling and exact attachment context.
- **Rationale:** Human working notes must not masquerade as measurements or
  reviewed evidence.
- **Acceptance criteria:** Create/edit makes revisions; archive preserves
  history; notes are visually separate from results and relationships; changing
  a note changes no measurement, role, Evaluation, or readiness.
- **Verification method:** Annotation lifecycle, presentation, and boundary
  tests.
- **Evidence location:** `AnalystNotePanelView` supplies independently bounded
  exact target and retained-note pages; the shared `Analyst notes` panel
  exposes create, immutable revision, archive, restore, attachment context, and
  history from every stage while bounded review remains inspect-only.
  `tests/test_investigation_workbench.py` proves exact attachment, revision
  history, paging, read byte parity, and no-write mobile authorization.

### REQ-022: Make Scope selection exact and complete

- **Statement:** Scope must let the analyst select only current
  `ready_for_scope` Evidence Items, relationships, and optional Evaluations and
  assign `candidate_finding`, `context`, or `limitation` roles.
- **Rationale:** Promotion needs exact reviewed authority, not visible charts or
  unchecked rows.
- **Acceptance criteria:** Ineligible material remains visible but disabled with
  reasons; selection exposes exact identities and limitations; charts are not
  promotion targets; no prior Scope revision is mutated.
- **Verification method:** Eligibility, selection, role, and history tests.
- **Evidence location:** `ScopeStageView` projects exact current Evidence Item,
  relationship, target, optional Evaluation, freshness, readiness, approved
  role, and retained Scope history authority without writing. The Scope stage
  presents eligible and ineligible material with exact reasons and limitations;
  `tests/test_investigation_workbench.py` proves identity, role order, history,
  bounded paging, and complete read byte parity. Interactive selection remains
  deferred to the confirmation slice.

### REQ-023: Confirm Scope and expose omitted adverse material

- **Statement:** Creating a Scope revision must use a separate confirmation that
  shows the complete selected authority and requires acknowledgement of related
  accepted adverse material omitted from the selection.
- **Rationale:** Explicit promotion should not make selective omission
  invisible.
- **Acceptance criteria:** Confirmation shows Question, items, relationships,
  Evaluations, roles, rationale, limitations, dependency fingerprint, and each
  omitted accepted challenge, contradiction, or confounder; acknowledgement
  does not force inclusion or change evidence meaning; stale material blocks
  creation.
- **Verification method:** Confirmation, adverse-omission, stale, and audit
  tests.
- **Evidence location:** `ScopeConfirmationView`, the separate Scope confirmation
  dialog in `frontend/src/pages/AnalysisWorkbenchPage.tsx`, and
  `tests/test_investigation_workbench.py` verify complete selected authority,
  per-item adverse acknowledgement, audit retention, and stale-token rejection.

### REQ-024: Keep Scope separate from publication

- **Statement:** A successful Scope creation must remain on Scope and must not
  apply publication state, navigate automatically, or change reportability.
- **Rationale:** SPEC-021 and existing publication authority own the next
  boundary.
- **Acceptance criteria:** Findings, Story, Preview, Export, and weekend state
  are byte-equivalent after Scope creation; the new revision and history are
  inspectable; a separately invoked navigation action has no publication side
  effect before SPEC-021.
- **Verification method:** Boundary, navigation, and publication regression
  tests.
- **Evidence location:** `frontend/src/pages/AnalysisWorkbenchPage.tsx` refreshes
  Scope in place after creation; `tests/test_investigation_workbench.py` verifies
  immutable Scope history and byte parity outside Investigation evidence authority.

### REQ-025: Preserve deep-link and browser navigation safely

- **Statement:** Local routes must restore Analysis, focused Investigation,
  stage, and selected inspectable item without embedding authored content,
  filesystem paths, or authority mutations in navigation.
- **Rationale:** Review and recovery require stable return paths.
- **Acceptance criteria:** Reload and browser back/forward restore view state;
  missing or archived targets show a recoverable state; links do not change
  lifecycle or current revisions; IDs are validated before inspection.
- **Verification method:** Router, reload, back/forward, and invalid-ID tests.
- **Evidence location:** `frontend/src/lib/investigationNavigation.mjs`,
  `frontend/tests/investigationNavigation.test.mjs`, and the Workbench popstate
  guard cover validated typed IDs, reload/back restoration, and inert routes.

### REQ-026: Enforce the narrow/mobile action boundary

- **Statement:** At constrained widths, the Workbench must permit only the
  inspection, one-relationship review, Run cancellation, and existing
  publication actions defined in this spec.
- **Rationale:** Mobile review is useful, but dense authoring decisions need the
  complete desktop context.
- **Acceptance criteria:** Every prohibited mutation is absent or read-only and
  rejected by the UI contract; direct links show `Desktop action`; allowed
  relationship review and cancellation retain complete context, confirmation,
  and stale-write protection; no phone parity claim appears.
- **Verification method:** Action-matrix, API-spy, 768×1024, and 390×844 browser
  tests.
- **Evidence location:** Reactive viewport authority and live-mode mutation calls
  are implemented in `frontend/src/pages/AnalysisWorkbenchPage.tsx` and
  `frontend/src/lib/workbenchMode.mjs`; `frontend/tests/workbenchMode.test.mjs`
  covers resize/dirty-draft transitions and `tests/test_investigation_workbench.py`
  exhaustively verifies the bounded-review mutation matrix without writes.

## Non-functional requirements

### NFR-001: Responsive containment and layout stability

- **Statement:** The desktop and bounded review layouts must remain contained,
  readable, and stable at the four acceptance viewports in this spec.
- **Rationale:** Dense analytical content must not make navigation or actions
  unreachable.
- **Acceptance criteria:** 1440×900 and 1280×720 support full authoring;
  768×1024 and 390×844 support bounded review; no page-level horizontal
  overflow, clipped primary action, overlapping panel, or layout jump occurs;
  wide content scrolls only in labelled internal regions.
- **Verification method:** Automated viewport assertions and visual browser
  review.
- **Evidence location:** Responsive containment, internal table scrolling, and
  one-column bounded review are implemented in
  `frontend/src/pages/AnalysisWorkbenchPage.tsx` and `frontend/src/styles.css`;
  rendered viewport evidence is catalogued in
  `docs/reports/SPEC-020-acceptance-evidence.md`.

### NFR-002: Keyboard and assistive-technology equivalence

- **Statement:** Every permitted operation and every displayed analytical fact
  must be available by keyboard and assistive technology without relying on
  chart pixels, hover, color, or pointer-only gestures.
- **Rationale:** Accessibility is required for trustworthy review, not merely
  navigation.
- **Acceptance criteria:** Focus order follows stage then workspace then
  inspector; dialogs and sheets trap and restore focus; matrix headers and cells
  are announced correctly; charts have equivalent tables and descriptive alt
  text; live progress does not steal focus; reduced-motion preference is
  respected.
- **Verification method:** Automated accessibility checks, keyboard walkthrough,
  screen-reader inspection, and reduced-motion tests.
- **Evidence location:** Semantic tables, keyboard buttons, linear matrix content,
  explicit dialog focus restoration in `frontend/src/components/ui/Dialog.tsx`,
  and reduced-motion rules in `frontend/src/styles.css`; verification is recorded
  in `docs/reports/SPEC-020-acceptance-evidence.md`.

### NFR-003: Bounded rendering and interaction performance

- **Statement:** The Workbench must remain responsive at all existing policy
  maxima and a review fixture containing 10 Investigations, 10 active
  Hypotheses, 200 Evidence Items, 200 relationship rows, 32 Plan tasks, 100
  diagnostics, 20 charts, and 50 publication observations.
- **Rationale:** Evidence review becomes unusable if ordinary filtering,
  selection, or navigation stalls.
- **Acceptance criteria:** Initial stage change and local filter/selection
  feedback occur within 100 ms at the 95th percentile after data is loaded;
  long lists and matrices use bounded pagination or virtualization without
  losing stable order, focus, or candidate counts; background refresh keeps
  the current selection stable.
- **Verification method:** Component performance benchmark and browser profiling
  on the fixed scale fixture.
- **Evidence location:** Cursor-bounded Question, Plan, Run, Hypothesis, Evidence,
  relationship, gap, proposal-set, Scope, note-target, and note-history controls
  are in `frontend/src/api.ts` and `frontend/src/pages/AnalysisWorkbenchPage.tsx`;
  the fixed 10/200/200 scale fixture is in `tests/test_investigation_workbench.py`.

### NFR-004: Preserve concise and non-technical working copy

- **Statement:** Primary UI copy must use concise labels, exact values, statuses,
  and actions, with methods and technical identity in progressive disclosure.
- **Rationale:** The analyst should not have to read documentation paragraphs
  inside the working interface.
- **Acceptance criteria:** Stage headers contain no tutorial prose; status and
  limitation text remains specific and actionable; internal class names, raw
  hashes, policy payloads, and storage paths stay out of primary labels while
  remaining inspectable; motorsport terms follow governing specs.
- **Verification method:** Copy inventory, leakage tests, and human UX review.
- **Evidence location:** Primary copy and progressive disclosure are implemented
  in `frontend/src/pages/AnalysisWorkbenchPage.tsx`; the reviewed copy inventory
  and rendered evidence are recorded in
  `docs/reports/SPEC-020-acceptance-evidence.md`.

### NFR-005: Backward-compatible presentation

- **Statement:** The new surfaces must not change existing Analysis, chart,
  publication, package, or standard-weekend behavior before SPEC-021 rollout.
- **Rationale:** A UX draft cannot reinterpret implemented publication
  authority.
- **Acceptance criteria:** Existing routes and accepted package workflows remain
  usable; Scope creation has no publication effect; legacy data with no
  Investigations opens normally; unsupported newer investigation state does not
  block legacy inspection.
- **Verification method:** Full frontend/backend regression, legacy Analysis
  fixtures, and package parity tests.
- **Evidence location:** Full backend regression coverage under `tests/`, frontend
  typecheck/tests/build, publication byte-parity assertions in
  `tests/test_investigation_workbench.py`, and the results ledger in
  `docs/reports/SPEC-020-acceptance-evidence.md`.

## Security and privacy considerations

### SEC-001: Keep authored and diagnostic content inert

- **Statement:** Question, Hypothesis, Annotation, rationale, limitation,
  diagnostic, source label, and imported historical text must render as inert,
  bounded content in every stage, matrix, inspector, dialog, sheet, and link.
- **Rationale:** Investigation text crosses many dense UI surfaces and cannot
  become markup or navigation authority.
- **Acceptance criteria:** HTML, Markdown, script, command, path, bidi, and
  oversized-content fixtures remain inert and legible; copy controls copy data
  only; routes use validated IDs rather than authored text or paths.
- **Verification method:** Injection, rendering, size, bidi, and route tests.
- **Evidence location:** React text rendering, validated ID-only routing in
  `frontend/src/lib/investigationNavigation.mjs`, bounded input limits, and route
  regression coverage in `frontend/tests/investigationNavigation.test.mjs`.

### SEC-002: Preserve local no-LLM operation

- **Statement:** Every desktop and mobile action in this spec must use local
  approved APIs and remain fully usable without an LLM, API account, analytics
  service, or new network request.
- **Rationale:** Investigation UX must not make optional assistance a hidden
  dependency or leak authored analysis.
- **Acceptance criteria:** Denied-network tests pass after source acquisition;
  no UI control invokes or advertises an LLM; telemetry or product analytics do
  not transmit investigation content; missing local data produces governed
  state rather than remote fallback.
- **Verification method:** Dependency inspection, request spying, and denied-
  network browser tests.
- **Evidence location:** Local API calls in `frontend/src/api.ts`, local authority
  services under `src/f1_telemetry_charts/analysis/investigations/`, dependency
  boundary tests, and the no-LLM inspection recorded in the acceptance report.

## Data model impact

### DATA-001: Use typed stage view models with exact references

- **Statement:** Each stage view model must reference exact lower-layer IDs,
  versions, revisions, fingerprints, statuses, permissions, and pagination
  cursors without copying or redefining authority semantics.
- **Rationale:** Presentation joins must not become another source of truth.
- **Acceptance criteria:** View-model schemas reject dangling or mismatched
  identities; aliases map explicitly to canonical states; omitted detail is
  fetchable by validated ID; changing presentation preferences changes no
  authority fingerprint.
- **Verification method:** Schema, join, alias, and identity tests.
- **Evidence location:** Exact view contracts in `frontend/src/types.ts` and
  `src/f1_telemetry_charts/analysis/investigations/workbench.py`, with identity,
  join, paging, alias, and fingerprint assertions in
  `tests/test_investigation_workbench.py`.

### DATA-002: Keep view selection and drafts non-authoritative

- **Statement:** Selected stage, inspector item, table row, chart mark, filters,
  panel widths, disclosures, and unsaved form drafts must remain presentation
  state separate from immutable analytical records.
- **Rationale:** Exploring a view must never alter evidence or analysis.
- **Acceptance criteria:** Reload may restore safe navigation preferences but
  cannot commit a draft; filter and selection permutations leave all authority
  bytes unchanged; stale conflicts preserve drafts outside current persisted
  records; no view state enters result or evidence fingerprints.
- **Verification method:** State-isolation, reload, and fingerprint tests.
- **Evidence location:** Local React selection/draft state and guarded navigation
  in `frontend/src/pages/AnalysisWorkbenchPage.tsx`; read byte-parity, stale-write,
  and state-isolation coverage in `tests/test_investigation_workbench.py`.

## API impact

### API-001: Compose bounded stage reads without mutation

- **Statement:** Local read APIs must supply bounded Question, Explore, Compare,
  Explain, and Scope view data by exact Investigation and authority identities
  without mutation or complete raw-data expansion.
- **Rationale:** The Workbench needs coherent stage views without loading every
  retained record or raw telemetry row.
- **Acceptance criteria:** Reads paginate large lists, preserve stable order and
  total counts, distinguish current and historical data, and create no focus,
  review, Evaluation, or Scope mutation; missing detail is fetched by ID.
- **Verification method:** API schema, pagination, ordering, payload, and side-
  effect tests.
- **Evidence location:** Cursor-aware clients in `frontend/src/api.ts`, stage
  composition in `src/f1_telemetry_charts/analysis/investigations/workbench.py`,
  and stable-order/total/byte-parity tests in
  `tests/test_investigation_workbench.py`.

### API-002: Invoke one stale-safe mutation per action

- **Statement:** Every Workbench mutation must call exactly one governing local
  operation with expected revision and fingerprint and must not chain a later
  authority transition.
- **Rationale:** UI convenience must not collapse human authorization gates.
- **Acceptance criteria:** Save Question, create Plan, start Run, cancel Run,
  relationship decision, Evaluation, gap use/stop, and Scope creation are
  separate requests; stale writes fail atomically; duplicate pending submission
  is blocked; responses return current state and exact errors.
- **Verification method:** API-spy, concurrency, duplicate-submit, and
  authorization tests.
- **Evidence location:** Separate mutation calls and pending guards in
  `frontend/src/api.ts` and `frontend/src/pages/AnalysisWorkbenchPage.tsx`, with
  stale-token atomicity, idempotency, and authority-separation assertions in
  `tests/test_investigation_workbench.py`.

### API-003: Enforce mobile permissions beyond presentation

- **Statement:** The local Workbench API boundary must reject mobile-origin
  investigation mutations outside the approved narrow action matrix when the
  client declares bounded-review mode.
- **Rationale:** Hiding buttons alone does not verify the promised product
  boundary.
- **Acceptance criteria:** Inspection, individual relationship decision, Run
  cancellation, and existing publication actions remain available; every other
  investigation mutation returns an explicit unsupported-mode response without
  writing; desktop permissions still require their normal authority checks.
- **Verification method:** Permission-matrix and no-write API tests.
- **Evidence location:** `workbench_permissions` and server mode enforcement under
  `src/f1_telemetry_charts/analysis/investigations/`, live viewport mode in the
  frontend, and exhaustive no-write bounded-review tests in
  `tests/test_investigation_workbench.py`.

## UI or UX impact

### UX-001: Keep the analytical brief visible

- **Statement:** Question summary, session/scope, subjects, current revision,
  and material limitations must remain available in the stage header or context
  inspector throughout Question to Scope.
- **Rationale:** Analysts should not interpret results after losing the question
  they answer.
- **Acceptance criteria:** The brief survives stage navigation and item focus;
  historical state names its Question revision; compact view never substitutes
  a report headline for the analytical brief.
- **Verification method:** Cross-stage component and responsive tests.
- **Evidence location:** Persistent Investigation/Question headers and exact
  selected-item context in `frontend/src/pages/AnalysisWorkbenchPage.tsx`, with
  rendered cross-stage evidence in `docs/reports/SPEC-020-acceptance-evidence.md`.

### UX-002: Show one clear primary action and exact consequence

- **Statement:** Each state must emphasize at most one next in-stage action and
  label its exact authority effect.
- **Rationale:** Several equally prominent actions make the approval boundaries
  look interchangeable.
- **Acceptance criteria:** Create Plan, Run, relationship decision, Evaluation,
  use gap proposal, and create Scope are never combined; destructive,
  historical, and advanced actions are secondary; disabled actions expose the
  prerequisite reason through focus and pointer access.
- **Verification method:** Action hierarchy, copy, focus, and state tests.
- **Evidence location:** Separate primary confirmations and consequence copy in
  `frontend/src/pages/AnalysisWorkbenchPage.tsx`; operation separation and
  no-write preflight tests in `tests/test_investigation_workbench.py`.

### UX-003: Use the context inspector consistently

- **Statement:** The context inspector must expose source, basis, limitations,
  freshness, dependencies, and history in one consistent order for every
  selected authority.
- **Rationale:** Repeated field placement reduces review errors across complex
  result types.
- **Acceptance criteria:** Applicable fields occupy the approved order; empty
  groups disappear; IDs and hashes use disclosure; closing and reopening the
  inspector preserves stage and selected item; inspector actions obey the same
  authorization gates.
- **Verification method:** Cross-kind snapshots, keyboard, and responsive tests.
- **Evidence location:** Shared Compare/Explain context renderers and stable
  route-backed selection in `frontend/src/pages/AnalysisWorkbenchPage.tsx`, with
  route restoration tests in `frontend/tests/investigationNavigation.test.mjs`.

### UX-004: Make feedback durable and local to the work

- **Statement:** Pending, error, warning, stale, conflict, and recovery state
  must remain visible in the affected stage or item until resolved.
- **Rationale:** A transient toast is insufficient for analytical limitations
  or failed authority writes.
- **Acceptance criteria:** Pending controls cannot resubmit; field, item, stage,
  and global errors use the narrowest durable location; success preserves
  warnings; focus moves to the changed item or actionable error; status changes
  do not cause layout jumps.
- **Verification method:** Async, error-mapping, focus, and layout tests.
- **Evidence location:** Retained stage-read errors with local Retry actions,
  item/form errors, stable pending controls, and stale-draft recovery in
  `frontend/src/pages/AnalysisWorkbenchPage.tsx`; stale and failure coverage is
  in `tests/test_investigation_workbench.py`.

### UX-005: Provide bounded mobile review without parity claims

- **Statement:** Narrow layouts must use one-column navigation and the exact
  allowed-action matrix in this spec, with all other investigation actions
  clearly read-only.
- **Rationale:** Phones are useful for inspection and focused review but unsafe
  for the complete evidence-dense authoring workflow.
- **Acceptance criteria:** Stage menu and inspector sheet remain reachable at
  390×844; one relationship can be fully reviewed without hidden context;
  active Run cancellation is confirmed; desktop-only links show `Desktop
  action`; no horizontal page overflow or parity wording appears.
- **Verification method:** 768×1024 and 390×844 browser, keyboard, touch-target,
  and API-spy tests.
- **Evidence location:** Reactive one-column bounded review in
  `frontend/src/pages/AnalysisWorkbenchPage.tsx`, resize regression tests in
  `frontend/tests/workbenchMode.test.mjs`, exhaustive server authorization in
  `tests/test_investigation_workbench.py`, and rendered viewport evidence in the
  acceptance report.

## Configuration impact

- The nine-stage order, desktop stage ownership, inspector field order, and
  narrow/mobile action matrix are fixed product contracts, not mutable user
  configuration.
- Panel collapse, inspector width, table density, and last selected stage may be
  local presentation preferences and carry no analytical authority.
- Existing SPEC-003 design tokens and accessible primitives remain in use.
- Existing policy limits from SPEC-016 through SPEC-019 are displayed, not
  duplicated in frontend configuration.
- No LLM, API key, model, scoring, ranking, automatic-advance, auto-run,
  auto-review, or auto-promotion setting is introduced.
- Feature flags, default entry route, legacy navigation visibility, and rollout
  cohorts belong exclusively to SPEC-021.

## Error handling

- No Analysis or no focused Investigation produces an explicit empty selection
  surface, not an implicit first choice.
- Unsupported or corrupt Investigation records leave existing Analysis and
  publication surfaces usable and expose read-only diagnostics.
- Missing Question choices stay in Question; planning errors stay in Explore;
  execution failures stay in Run history; analytical unavailability stays in
  Compare; review blockers stay in Explain; promotion blockers stay in Scope.
- A stale mutation preserves the unsaved user draft and current persisted
  record separately.
- A missing linked item remains visible as a broken reference with its exact ID
  and safe governing recovery action.
- A failed chart render preserves the typed result and table.
- A failed or cancelled Run preserves valid retained results and never presents
  operational completion as analytical support.
- A relationship proposal changed during review rejects the decision and
  reloads focused context without accepting a different revision.
- A Scope candidate becoming stale prevents confirmation and preserves the
  proposed selection as a non-authoritative draft.
- An unsupported mobile mutation performs no write and identifies the action as
  desktop-only.
- Offline operation never attempts a remote fallback.

## Edge cases

- An Analysis contains zero, one, ten, archived, broken, or unsupported-version
  Investigations.
- No Investigation is focused after open, or the previously focused one was
  archived externally.
- A Question is edited while another tab saves a new revision.
- An old Question branch has a current historical Run but is not the current
  branch.
- A Plan has 32 tasks, shared dependencies, 100 diagnostics, or is non-
  executable but inspectable.
- A Run is all reused, partly failed, cancelling, interrupted, replayed, or
  superseded by a later Run.
- A result has no compatible chart, a chart render fails, or several charts
  render the same result.
- Table and chart samples have missing, excluded, partial, or incompatible
  points.
- Ten Hypotheses and 200 Evidence Items create a wide, sparse evidence matrix.
- One Evidence Item supports one Hypothesis and challenges another.
- A filter would otherwise hide the only contradiction or confounder.
- A user reviews a relationship moments after its source becomes stale.
- An Evaluation is unresolved but ready for Scope.
- A proposed Scope omits accepted contradictory or confounding material.
- Scope creation succeeds while publication integration is unavailable.
- A 390×844 deep link targets Question edit, Run retry, Evaluation, gap use, or
  Scope creation.
- A screen reader enters the evidence matrix or a chart with hundreds of points.
- Authored text contains long unbroken content, Markdown, bidi controls, or
  malicious HTML.

## Acceptance criteria

SPEC-020 is satisfied when:

1. The existing Analysis shell exposes explicit Investigation focus and all
   nine stages without creating parallel authority.
2. Question supports the six templates and explicit-goal custom questions with
   immutable revision, origin, and unsaved-draft safeguards.
3. Explore separates feasibility, Plan creation, Run authorization, progress,
   retry/replay/recovery, cancellation, and cleanup exactly as governed.
4. Compare orders typed results by requested intent and synchronizes accessible
   tables, charts, and exact context without changing evidence authority.
5. Explain exposes independent Hypotheses, complete supporting and adverse
   evidence, human relationship review, categorical Evaluation, and bounded
   gap actions without a score.
6. Scope selects exact current reviewed authority, exposes omitted accepted
   adverse material, requires separate confirmation, and has no publication
   side effect.
7. Desktop supports the complete authoring workflow at 1440×900 and 1280×720;
   768×1024 and 390×844 enforce the bounded review action matrix without page
   overflow.
8. Keyboard, screen-reader, focus, reduced-motion, error, stale-write, and
   recovery behavior provides equivalent safe access.
9. The fixed scale fixture meets interaction performance and stable pagination
   or virtualization requirements.
10. Existing Analysis, charts, publication, export, and standard-weekend
    behavior remains unchanged pending SPEC-021, and repository governance,
    specification, and drift validators pass.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | One Analysis shell owns the new investigation surfaces | Automated/inspection | Architecture and Analysis regression tests | `frontend/src/pages/AnalysisWorkbenchPage.tsx`; full backend suite; frontend typecheck/tests/build | `docs/reports/SPEC-020-acceptance-evidence.md` |
| REQ-002 | Investigation focus and lifecycle are explicit | Automated/manual | Switcher, lifecycle, ordering, and keyboard tests | Focus/lifecycle tests and exact consequence dialogs; historical restoration, integrity repair, archived grouping, and recovery states verified | `tests/test_investigation_workbench.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| REQ-003 | Nine stages remain navigation without aggregate status | Automated/manual | Stage-order, state-mapping, and copy tests | Fixed rail, state mapping, and browser navigation verified across the acceptance viewport matrix | `frontend/src/pages/AnalysisWorkbenchPage.tsx`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| REQ-004 | Backward iteration preserves immutable history | Automated | Transition, revision, and freshness tests | Historical `Reframe` and confirmed `Use unchanged` both create a new immutable child while retaining every prior revision; `tests/test_investigation_workbench.py` also proves a semantic revision keeps retained Plans and Runs inspectable as outdated | |
| REQ-005 | Templates and explicit-goal custom questions coexist safely | Automated/manual | Catalogue, custom, and no-inference tests | Six approved templates, ready-proposal drafts, registered-capability custom drafts, and proposal/initial-custom separation verified | `tests/test_investigation_workbench.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| REQ-006 | Question revision and origin remain visible | Automated/manual | Revision, branch, and origin tests | Exact current/history authority, material provenance, confirmed immutable save, historical reframe lineage, and exact unchanged historical restoration as a new child revision in `tests/test_investigation_workbench.py` and the Question workspace | |
| REQ-007 | Unsaved semantic drafts cannot disappear or auto-commit | Automated/manual | Navigation guard and stale-write tests | Local semantic draft, three-way navigation guard, reactive resize keep/discard choice, unload protection, stale atomicity, and retained history verified | `frontend/tests/workbenchMode.test.mjs`; `tests/test_investigation_workbench.py` |
| REQ-008 | Explore exposes feasibility and choices before planning | Automated/manual | Planning state and ambiguity tests | Side-effect-free current-Question preflight plus explicit goal, capability pin, typed value, source, all outcomes, limitations, and diagnostics verified | `tests/test_investigation_workbench.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| REQ-009 | Immutable Plan order, dependency, identity, and history are clear | Automated/manual | Plan presentation and currency tests | Exact Plan identity, attachment, task/dependency grouping, history, and current/outdated tests plus 2026-09-08 narrow visual check | |
| REQ-010 | Plan and Run remain separately authorized | Automated | API-spy and workflow tests | Explore GET and Investigation-scoped preflight are byte-proven side-effect-free; desktop Plan creation and attachment remain separate from a confirmed normal Run action; the confirmation names the exact Plan, Question, snapshot, goals, choices, task count, and limitations; bounded review rejects Run creation; `tests/test_investigation_workbench.py` proves admission, separation, byte parity, and request-token idempotency; 2026-09-09 desktop interaction stayed in Explore | |
| REQ-011 | Run state, reuse, failure, and recovery remain distinct | Automated/manual | Execution lifecycle and accessibility tests | Exact Run lifecycle, lineage, current task, calculated/reused/pending/failure/cancellation/retention counts and currency tests; separately confirmed replay, recompute, cancellation, retry, recovery, attachment, and cleanup controls; 1280×720 desktop and 390×844 bounded-review browser checks | |
| REQ-012 | Compare ordering cannot be biased by outputs | Automated | Adversarial permutation tests | Goal/Plan-order and explicit historical-Run tests in `tests/test_investigation_workbench.py`; 2026-09-09 browser inspection | |
| REQ-013 | Every result retains exact basis and limitations | Automated/manual | Result-kind snapshots and copy tests | Exact result/envelope contract assertions plus table/inspector browser inspection | |
| REQ-014 | Tables, charts, and inspector synchronize accessibly | Automated/manual | Selection, keyboard, and no-renderer tests | Table-first payload and renderer-optional UI; keyboard-addressable selection; 2026-09-09 table-to-inspector interaction | |
| REQ-015 | Filters never alter complete candidate accounting | Automated | Candidate and filter truth table | Exact 2-of-2 normalized accounting from the complete attached Run; no Compare filter or refresh mutation | |
| REQ-016 | Hypotheses remain independent, unranked peers | Automated/manual | Multi-hypothesis lifecycle and ordering tests | Creation-order peer reads, cursor traversal, immutable revisions, authoring, retire, and restore verified | `tests/test_investigation_workbench.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| REQ-017 | Evidence matrix preserves roles, headers, and linear access | Automated/manual | Matrix, screen-reader, and responsive tests | Exact rows/columns, categorical cells, explicit scopes, semantic headers, cursor paging, and linear assistive content verified | `tests/test_investigation_workbench.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| REQ-018 | Relationship review and Evaluation remain separate | Automated/manual | Review, Evaluation, and stale-write tests | Manual proposal and accepted/rejected/retired review remain separate from a desktop-only categorical Evaluation confirmation. Explain lists all eight dispositions and exact structural blockers, keeps `unresolved` available during incomplete material review, and stale or bounded-review attempts write nothing; `tests/test_investigation_workbench.py` | |
| REQ-019 | Adverse material stays visible and unscored | Automated/manual | Defaults, filters, roles, and schema scan | Unfiltered matrix/history render every categorical role without score, rank, weight, or winner fields | `tests/test_investigation_workbench.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| REQ-020 | Gap actions remain bounded and never auto-plan or run | Automated/manual | Limit, navigation, and authorization tests | Independent gap/proposal paging, exact policy display, confirmed actions, PlanningRequest-only handoff, stale-stop atomicity, and narrow suppression verified | `tests/test_investigation_workbench.py`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| REQ-021 | Analyst notes remain revisioned and non-evidential | Automated/manual | Annotation lifecycle and boundary tests | Independent note/target paging, exact attachment/history, lifecycle controls, non-evidential boundary, authorization, and rendered accessibility verified | `tests/test_investigation_workbench.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| REQ-022 | Scope selects only exact ready authority and approved roles | Automated/manual | Eligibility, role, and history tests | Bounded Scope API and presentation expose exact current Evidence Item, relationship, target, optional Evaluation, freshness, readiness, limitations, all three approved roles, ineligibility reasons, and retained revision history without writing; desktop selection builds only exact eligible authority and retains every required condition and limitation | |
| REQ-023 | Promotion confirmation exposes omitted adverse material | Automated/manual | Omission, acknowledgement, stale, and audit tests | Side-effect-free exact confirmation preview, complete accepted adverse omission derivation, explicit per-item acknowledgement, stale graph token, retained non-semantic interaction audit, and bounded-review denial in `EvidenceService`, `ScopeConfirmationView`, the Scope dialog, and `tests/test_investigation_workbench.py` | |
| REQ-024 | Scope creation has no publication side effect | Automated | Publication byte-parity and navigation tests | Scope creation refreshes Scope in place; `tests/test_investigation_workbench.py` proves all files outside Investigation evidence authority remain byte-equivalent while the new immutable Scope revision/history appears | |
| REQ-025 | Deep links restore view without authority mutation | Automated/manual | Router, reload, and history tests | Typed route tests plus populated rendered Compare-result selection and retained table-to-result URL identity on 2026-09-14; selection remains frontend-only | `frontend/tests/investigationNavigation.test.mjs`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| REQ-026 | Narrow screens enforce exactly the approved action matrix | Automated/manual | Permission, API-spy, tablet, and phone tests | Exhaustive declared-action middleware coverage permits only relationship review and Run cancellation; the 768×1024 and 390×844 rendered stages suppress Investigation, Hypothesis, and Scope authoring | `tests/test_investigation_workbench.py`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| NFR-001 | Four acceptance viewports remain contained and stable | Automated/manual | Viewport assertions and visual review | Question, Explore, Compare, Explain, and Scope pass at 1440×900, 1280×720, 768×1024, and 390×844 without page-level horizontal overflow; narrow wide rails remain internally scrollable | `docs/reports/SPEC-020-acceptance-evidence.md` |
| NFR-002 | Keyboard and assistive access is equivalent | Automated/manual | Accessibility, keyboard, screen-reader, and motion tests | Keyboard stage navigation, dirty-draft guard, modal focus trap/restore, scoped matrix headers, linear matrix alternative, and global reduced-motion handling pass | `frontend/src/components/ui/Dialog.tsx`; `frontend/src/styles.css`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| NFR-003 | Maximum and fixed scale fixtures remain responsive | Automated/manual | Component benchmark and browser profile | Fixed-scale Explain coverage proves stable bounded traversal of 10 active Hypotheses, 200 Evidence Items, and 200 relationship rows; existing evidence covers 32 Plan tasks and the 20-chart/50-observation package; Explain now exposes explicit UI paging controls | `tests/test_investigation_workbench.py`; `tests/test_capability_planning.py`; `docs/reports/SPEC-002-003-004-closeout-evidence.md`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| NFR-004 | Primary copy is concise and technically clean | Automated/manual | Copy inventory, leakage scan, and UX review | Concise labels/actions, progressive identity disclosure, and no storage-path leakage verified by source and rendered review | `frontend/src/pages/AnalysisWorkbenchPage.tsx`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| NFR-005 | Legacy Analysis and publication behavior remains unchanged | Automated/inspection | Full regression and package parity | 309 passed, 1 skipped; frontend tests/typecheck/build pass; publication byte parity passes | `tests/`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| SEC-001 | Authored and diagnostic content remains inert | Automated | Injection, bidi, size, and route tests | React text rendering, bounded inputs, and validated ID-only routes verified | `frontend/src/lib/investigationNavigation.mjs`; `frontend/tests/investigationNavigation.test.mjs` |
| SEC-002 | Every workflow remains local and no-LLM | Automated/inspection | Request spy, denied network, and dependency scan | Local API/service dependency inspection and dependency-boundary suite pass; no LLM control or remote fallback exists | `frontend/src/api.ts`; `tests/test_dependency_boundaries.py` |
| DATA-001 | Stage views reference rather than redefine authority | Automated | Schema, identity, alias, and join tests | Typed Question, Explore, Compare, Explain, and Scope views reuse exact Question, Hypothesis, Plan, Run, Evidence Item, target, candidate, relationship, Evaluation, Scope revision, snapshot, fingerprint, and permission identities | |
| DATA-002 | View selection and drafts never enter authority | Automated | State-isolation and fingerprint tests | Compare result/value and Explain relationship selection remain frontend-only; complete Analysis byte parity covers Explain reads | |
| API-001 | Bounded stage reads are ordered and side-effect free | Automated | API schema, pagination, payload, and mutation tests | Question, independently paged Plan/Run Explore, Compare, independently paged Hypothesis/Evidence/relationship Explain, and independently paged Scope candidate/history reads plus exact current-Question preflight and complete Analysis byte parity in `tests/test_investigation_workbench.py` | |
| API-002 | Each visible mutation invokes one governing operation | Automated | API-spy, concurrency, and duplicate-submit tests | Side-effect-free previews and separate stale-safe Question, repair, Plan, Run, cleanup, relationship, Evaluation, gap, note, and Scope operations verified | `tests/test_investigation_workbench.py`; `frontend/src/api.ts` |
| API-003 | Mobile permission enforcement rejects every disallowed write | Automated | Mode permission and no-write tests | Exhaustive route/action coverage proves that every declared mutation reaches the centralized boundary and only relationship review and Run cancellation pass bounded review | `tests/test_investigation_workbench.py` |
| UX-001 | The analytical brief remains visible through Scope | Automated/manual | Cross-stage and responsive tests | Current Question revision and Investigation brief persist across Question through Scope at all acceptance viewports | `frontend/src/pages/AnalysisWorkbenchPage.tsx`; `docs/reports/SPEC-020-acceptance-evidence.md` |
| UX-002 | Each state has one clearly bounded primary action | Automated/manual | Hierarchy, copy, focus, and state tests | Separate primary confirmations, secondary destructive/history controls, and exact consequence copy verified | `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| UX-003 | Context inspector uses one predictable field order | Automated/manual | Cross-kind snapshots and interaction tests | Shared result/relationship context renderers and route-backed selection preserve consistent source, basis, limitations, freshness, dependencies, and history | `frontend/src/pages/AnalysisWorkbenchPage.tsx`; `frontend/tests/investigationNavigation.test.mjs` |
| UX-004 | Feedback is durable, local, stable, and actionable | Automated/manual | Async, mapping, focus, and layout tests | Every initial stage read retains its exact error beside a Retry action; field/item errors and stale drafts remain local until resolved | `frontend/src/pages/AnalysisWorkbenchPage.tsx` |
| UX-005 | Mobile review is useful without implying authoring parity | Automated/manual | 768×1024 and 390×844 workflow review | Reactive viewport authority, dirty-draft transition, complete read access, approved narrow actions, and desktop-only suppression verified | `frontend/tests/workbenchMode.test.mjs`; `tests/test_investigation_workbench.py`; `docs/reports/SPEC-020-acceptance-evidence.md` |

## Test plan

Implementation verification must include:

- Analysis open/create/save behavior with zero, one, several, archived, broken,
  and unsupported-version Investigations;
- explicit Investigation focus, lifecycle operations, switcher ordering,
  no-result-based ranking, and unsaved/stale conflict handling;
- fixed nine-stage order, per-authority status mapping, no combined percentage,
  direct navigation, reload, deep link, browser back/forward, and historical
  inspection;
- six catalogue templates, explicit-goal custom questions, structured targets,
  origin labels, semantic revision/branch/reframe, no text inference, and draft
  navigation guards;
- all five feasibility outcomes, missing choices, ambiguity, capability
  alternatives, Plan grouping, shared dependencies, 32-node and 100-diagnostic
  boundaries, Plan history, and currency;
- separate Plan and Run actions, stable sequential progress, reuse, independent
  branch failure, cancellation pending, retry lineage, historical replay,
  recompute, interruption recovery, cleanup preview, and no automatic stage
  advance;
- every SPEC-019 Race, Qualifying, and Practice result view with table-first
  value access, exact basis, limitations, excluded samples, missing renderer,
  partial/unavailable/confounded state, historical Run selection, and output-
  permutation ordering;
- synchronized table/chart/inspector selection by mouse and keyboard without
  authority changes;
- several independent Hypotheses, revisions, retirement, stable peer ordering,
  all six relationship roles, every proposal/review/freshness state, complete
  candidate counts, filters, matrix keyboard/screen-reader behavior, and no
  score, winner, weight, vote, or positive-only default;
- relationship proposal, accept, reject, retire, manual proposal, categorical
  Evaluation, structural blocker, unresolved fallback, stale concurrency, and
  separate authorization cases;
- five gaps, three proposals per gap, eight total proposals, truncation, no-
  capability and non-identifiable stop states, use-proposal return to Explore,
  and stop-investigation behavior;
- Annotation creation, revision, archive, attachment, history, and explicit
  separation from evidence;
- Scope ready/ineligible/stale items, three inclusion roles, selected and
  omitted adverse material, acknowledgement, exact confirmation, immutable
  history, no auto-navigation, and publication byte parity;
- four viewports: full authoring at 1440×900 and 1280×720, bounded review at
  768×1024 and 390×844, with no page overflow, clipped actions, overlap, or
  hidden context;
- the complete mobile action matrix, including individual relationship review,
  active Run cancellation, existing publication review, every rejected desktop-
  only mutation, direct-link handling, touch targets, and no swipe-only action;
- focus restoration, live-region behavior, dialogs/sheets, reduced motion,
  color independence, chart alternatives, matrix semantics, and persistent
  error placement;
- fixed scale performance with 10 Investigations, 10 active Hypotheses, 200
  Evidence Items, 200 relationship rows, 32 tasks, 100 diagnostics, 20 charts,
  and 50 publication observations; and
- existing SPEC-003, SPEC-004, SPEC-009 through SPEC-013, package, API,
  frontend, accessibility, governance, specification, drift, and whitespace
  regression checks.

## Rollback plan

The investigation surfaces remain additive and separable from the existing
Analysis and publication views. Disabling them returns the Workbench to the
legacy navigation selected under SPEC-021 without deleting or rewriting any
Investigation, Question, Plan, Run, result, evidence, Evaluation, Scope,
annotation, chart, report, or package record.

Rollback preserves all new records read-only, removes no accepted relationship
or audit history, and never maps a new Scope onto legacy chart scope. Existing
publication mobile behavior remains available. Re-enabling a compatible
version reconstructs stage views from the same exact authorities; it does not
resume Runs, resolve conflicts, recalculate results, or advance workflow state.

## Open questions

None. Legacy/default navigation, feature flags, publication application,
standard-weekend integration, staged rollout, and retirement criteria are
explicitly deferred to SPEC-021.

## Human decisions required

- [x] Approve one existing Analysis shell with an explicit Investigation
      selector and the fixed nine-stage rail, rather than a separate
      investigation application or automatic wizard.
- [x] Approve stage ownership: Question authors the brief; Explore owns
      feasibility, Plan, and Run; Compare owns typed result inspection; Explain
      owns hypotheses, evidence review, Evaluation, and gaps; Scope owns
      promotion.
- [x] Approve fully inspectable historical stages, explicit action gates, and
      backward iteration that creates revisions and stale state without
      deleting later work.
- [x] Approve the desktop three-pane composition with a stage rail, one primary
      workspace, and a consistent collapsible context inspector.
- [x] Approve the six-template Question entry plus a secondary custom-question
      path that requires explicit registered goals and never infers intent from
      text.
- [x] Approve a table-first Compare surface with synchronized optional charts,
      stable requested-goal ordering, complete candidate accounting, and no
      chart-based promotion.
- [x] Approve the peer Hypothesis list, desktop evidence matrix, proposal review
      queue, categorical Evaluation editor, bounded gap surface, and complete
      adverse-evidence visibility without a score or winner.
- [x] Approve Scope confirmation that shows and requires acknowledgement of
      omitted accepted adverse material without forcing inclusion or changing
      evidence meaning.
- [x] Approve the narrow/mobile boundary: inspection, one existing relationship
      decision at a time, safe active-Run cancellation, and existing
      publication review only; all other investigation mutations are desktop-
      only.
- [x] Approve full-authoring acceptance at 1440×900 and 1280×720, bounded-review
      acceptance at 768×1024 and 390×844, and the fixed scale/performance and
      accessibility requirements.
- [x] Approve SPEC-020 as written before implementation or SPEC-021 drafting.

Recommended decisions: approve every item above. This arrangement keeps the
authority boundaries visible, supports expert flexibility without natural-
language inference, makes adverse evidence hard to overlook, and gives phones
a useful but deliberately bounded review role.

Approved by Nelson Jeanrenaud in Codex on 2026-09-04, including every
recommended decision above.

## Conflict check

- **SPEC-003:** Existing design tokens, accessible primitives, focus behavior,
  responsive containment, and work-focused copy remain authoritative. The new
  evidence matrix, stage menu, inspector, and narrow action boundary require a
  targeted amendment before implementation if they behaviorally alter the
  implemented shell or responsive contract.
- **SPEC-004:** Analysis, sessions, snapshots, chart instances, save/open, and
  outline-driven Workbench authority remain intact. The Investigation selector
  and stage rail extend the outline and require the targeted compatibility
  amendment already anticipated by SPEC-015 through SPEC-019 before
  implementation. This Draft does not decide legacy visibility or delete
  current navigation.
- **SPEC-009 through SPEC-013:** Findings, review, Story, Preview, Export, and
  standard-weekend semantics remain unchanged. New Scope has no publication
  side effect until SPEC-021.
- **SPEC-014:** The nine-stage hybrid sequence, recorded-evidence promise,
  desktop-first full investigation, human authority, and no-LLM operation are
  preserved.
- **SPEC-015:** Investigation focus, immutable revisions, lifecycle, audit,
  annotations, origins, stale writes, and recovery remain source authority; UI
  drafts and selections are non-authoritative.
- **SPEC-016:** Feasibility, capability resolution, parameter binding, Plan
  identity, diagnostics, and currency are rendered without reinterpretation.
- **SPEC-017:** Run admission, progress, reuse, partial failure, cancellation,
  retry, replay, recovery, and cleanup remain separate explicit operations and
  statuses.
- **SPEC-018:** Complete candidate accounting, six roles, human relationship
  review, eight dispositions, no score, independent alternatives, Scope roles,
  gap limits, and promotion authority remain unchanged. Omitted-adverse
  acknowledgement is a UX audit only and does not add an evidence semantic.
- **SPEC-019:** The six templates, fixed order, explicit choices, result
  mappings, limitations, relationship rules, and unsupported scope are
  presented without modification.
- **SPEC-021:** Default entry, legacy coexistence or retirement, publication
  application, feature flags, rollout, and rollback orchestration remain
  deferred.
- No blocking conflict or supersession is identified in this Draft. Targeted
  SPEC-003 and SPEC-004 amendments are required before implementation and must
  preserve existing behavior until SPEC-021 authorizes migration.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-007 | Analysis shell, Investigation focus, stages, Question, revisions, and drafts | `frontend/src/pages/AnalysisWorkbenchPage.tsx`; `frontend/src/api.ts`; `frontend/src/types.ts`; `src/f1_telemetry_charts/analysis/investigations/workbench.py`; investigation summary/page and integrity/repair models. Draft Investigation creation, focus, activate/complete/reopen/archive/restore, current/initial Question authoring, historical reframe and exact unchanged restoration, ready-proposal template selection, explicit-goal custom drafting, immutable revision, reactive viewport draft guard, and explicit repair preview/confirmation are implemented | `tests/test_investigation_api.py`; `tests/test_investigation_workbench.py`; `tests/test_investigation_persistence.py`; `frontend/tests/workbenchMode.test.mjs`; frontend typecheck/tests/build; creation, lifecycle, recovery, focus, narrow authorization, and four-viewport rendered evidence in `docs/reports/SPEC-020-acceptance-evidence.md` | Implemented |
| REQ-008 through REQ-011 | Explore feasibility, Plan, Run, progress, and recovery | `src/f1_telemetry_charts/analysis/investigations/workbench.py`; `plan_persistence.py`; `execution_persistence.py`; `src/f1_telemetry_charts/ui/server.py`; `frontend/src/pages/AnalysisWorkbenchPage.tsx`; `frontend/src/api.ts`; `frontend/src/types.ts` for current-Question preflight, explicit goal/capability/parameter choices, draft-only preview, separate immutable Plan creation/attachment, exact confirmed normal Run authorization, persisted Plan/Run presentation, cancellation, retry, replay, recompute, interruption recovery, terminal attachment, and cleanup | `tests/test_investigation_workbench.py`; `tests/test_capability_planning.py`; `tests/test_plan_persistence_api.py`; frontend typecheck/tests/build; desktop Plan/Run/advanced-action interactions, bounded-review enforcement, accessibility, fixed-scale, and four-viewport evidence in `docs/reports/SPEC-020-acceptance-evidence.md` | Implemented |
| REQ-012 through REQ-015 | Compare ordering, result context, synchronized renderings, and candidate completeness | `src/f1_telemetry_charts/analysis/investigations/workbench.py`; `src/f1_telemetry_charts/ui/server.py`; `frontend/src/types.ts`; `frontend/src/api.ts`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` for the bounded read, explicit Run selection, exact result envelope, table-first payload, optional charts, inspector selection, and normalized-evidence accounting | `tests/test_investigation_workbench.py`; `tests/test_investigation_evidence.py`; frontend checks/build; 1280×720 and 390×844 browser checks | Implemented |
| REQ-016 through REQ-021 | Hypotheses, matrix, relationship review, Evaluation, adverse evidence, gaps, and annotations | `src/f1_telemetry_charts/analysis/investigations/evidence.py`; `src/f1_telemetry_charts/analysis/investigations/workbench.py`; `src/f1_telemetry_charts/ui/server.py`; `frontend/src/types.ts`; `frontend/src/api.ts`; `frontend/src/pages/AnalysisWorkbenchPage.tsx` for the bounded Explain read, creation-ordered peer Hypotheses, immutable Hypothesis authoring/lifecycle/history, exact matrix, relationship history, manual proposal, human review, categorical Evaluation, bounded gap/PlanningRequest controls, and independently paged typed Analyst-note targets/history | `tests/test_investigation_workbench.py`; evidence and persistence suites; `frontend/tests/workbenchPaging.test.mjs`; frontend checks/build; Evaluation, gap, annotation cross-cursor paging, authorization, stale-write, byte-parity, fixed-scale, rendered accessibility, and target interaction evidence in `docs/reports/SPEC-020-acceptance-evidence.md` | Implemented |
| REQ-022 through REQ-026 | Scope, promotion confirmation, publication boundary, routing, and mobile permissions | Existing Scope authority plus typed item restoration, explicit Explain pagination, and centralized mobile permissions | Scope, routing, exhaustive permission, fixed-scale paging, and prescribed viewport evidence in `tests/test_investigation_workbench.py`, `frontend/tests/investigationNavigation.test.mjs`, and `docs/reports/SPEC-020-acceptance-evidence.md` | Implemented |
| NFR-001 through NFR-005 | Responsive layout, accessibility, scale, copy, and compatibility | Responsive layout, shared dialog focus restoration, reduced-motion handling, bounded Explain paging, concise labels, and unchanged legacy services | Four-viewport browser matrix, keyboard/assistive inspection, fixed-scale API fixture, frontend checks, and full regression evidence in `docs/reports/SPEC-020-acceptance-evidence.md` | Implemented |
| SEC-001 through SEC-002 | Inert local no-LLM UX | Bounded typed models, ordinary React text rendering, validated item routes, and local relative Workbench APIs | Model/injection/route tests, source inspection, and local browser inspection | Implemented |
| DATA-001 through DATA-002 | Exact stage view models and non-authoritative presentation state | `src/f1_telemetry_charts/analysis/investigations/workbench.py` for the Question, Explore, Compare, Explain, Scope, and shared Analyst-note contracts; selection and drafts stay ephemeral; independent cursor streams merge without replacing accumulated sibling authority | `tests/test_investigation_workbench.py`; `frontend/tests/investigationNavigation.test.mjs`; `frontend/tests/workbenchPaging.test.mjs`; schema, identity, isolation, reload, fingerprint, byte-parity, and cross-cursor state coverage | Implemented |
| API-001 through API-003 | Bounded reads, one-operation mutations, and mobile permission enforcement | Independently paged stage reads, separately governed mutations, and the centralized declared-mode boundary | `tests/test_investigation_workbench.py`, including the exhaustive action matrix and fixed-scale page traversal | Implemented |
| UX-001 through UX-005 | Brief, actions, inspector, durable feedback, and bounded mobile review | Shared brief, stage hierarchy, context inspector, local feedback, and inspect-only narrow review | Cross-stage four-viewport, keyboard, dialog, deep-link, and bounded-action evidence in `docs/reports/SPEC-020-acceptance-evidence.md` | Implemented |

## Implementation notes

Implementation began on 2026-09-07 after Nelson Jeanrenaud explicitly requested
that SPEC-020 begin. The Definition of Ready is satisfied, including the
approved SPEC-003 AMEND-009 and SPEC-004 AMEND-005 compatibility amendments.

Implementation plan:

1. Add bounded, side-effect-free stage view contracts and the exact desktop /
   narrow mutation-permission policy without redefining persisted authority.
2. Extend the existing Analysis shell with explicit Investigation focus, the
   fixed nine-stage rail, safe URL restoration, and the persistent analytical
   brief / context-inspector composition.
3. Implement Question and Explore authoring around the existing catalogue,
   persistence, planning, and execution operations, preserving separate human
   authorization and immutable history.
4. Implement table-first Compare plus Explain relationship review, Evaluation,
   gaps, and annotations with complete candidate accounting and synchronized
   ephemeral selection.
5. Implement exact Scope selection and confirmation without publication side
   effects, then complete responsive, accessibility, security, scale,
   regression, governance, traceability, and visual acceptance evidence.

Assumptions:

- Existing uncommitted SPEC-014 through SPEC-019 implementation is the approved
  dependency baseline and must be preserved.
- SPEC-021 remains out of scope: the default entry stays Overview, legacy
  navigation remains available, and no new Scope changes publication state.

2026-09-08 slice: added the first typed, bounded Question-stage read with exact
current-revision and history authorities, the six catalogue templates in
approved order, explicit focus and declared-mode permissions, plus centralized
server rejection of desktop-only Investigation mutations in bounded-review
mode. The read is byte-proven side-effect-free; later stage reads and the full
mobile action/browser matrix remain pending.

2026-09-08 Explore slice: added a typed, independently paged, side-effect-free
Explore read over persisted Plans and Runs. The Workbench now shows exact Plan
identity, attachment, source coverage, goals, typed binding origins, stable
task/dependency grouping, policy, limitations, diagnostics, and derived
currency; multiple Plans require explicit selection and unattached Plans remain
recoverable. Run history keeps lifecycle and retry lineage separate from
derived current/outdated state and exposes current-task, calculated, reused,
pending, failed, blocked, cancelled, and retained-result counts. No Plan or Run
authoring action was introduced in this slice.

2026-09-08 Question revision slice: added exact typed Question content in the
frontend, current-revision editing for Question text, answer mode, intended use,
assumptions, known unknowns, exclusions, and constraints, while keeping session,
subject, comparison, interval, and provenance context visible. Save requires an
explicit revision reason and confirmation, invokes one stale-write-safe immutable
revision operation, and does not plan or run analysis. Historical revisions can
seed a new child through `Reframe from this revision`. Unsaved semantic drafts
guard stage, Investigation, browser Back, and page-unload navigation with keep,
save-new-revision, and discard choices; stale conflicts refresh authority while
retaining the local draft. Initial template/custom Question creation remains for
a later slice.

2026-09-08 Question creation slice: added a focused catalogue/custom authoring
dialog inside the existing Question stage. Catalogue selection now requires an
exact supported session, fixed claim kind, every human-provided typed value,
explicit confirmation, and a `ready` side-effect-free proposal before it can
populate a local draft. The custom path reads the local capability registry and
requires explicit capability goals, subjects, and all declared parameter input;
question text never maps to a goal. Initial Questions use the existing nullable-
parent immutable revision operation, while revised Questions preserve their
parent. Proposal, draft creation, Question save, Plan creation, and Run start
remain separate; tests prove proposal byte parity and no Plan/Run side effect.
Frontend typecheck, tests, build, the full Python suite, and repository validators
pass. Current-slice browser interaction remains pending because Windows UI
automation was unavailable in this session.

2026-09-08 Explore preflight slice: added a strict Investigation-scoped,
side-effect-free preflight contract that composes the exact current Question,
Analysis, selected sessions, and local snapshot identities on the server. The
desktop Explore workspace now exposes registered goals in stable registry
order, required catalogue mappings, exact capability-version pins when several
candidates exist, typed parameter choices, explicit confirmation, all five
planner outcomes, exact diagnostics, and a draft-only task preview. The action
does not persist a Plan, attach authority, or start a Run; bounded review keeps
the authoring surface absent. Focused planning/workbench coverage passes 34
tests, and browser checks exercised a ready preflight plus 390×844 review-mode
containment with document width equal to viewport width.

2026-09-09 Explore Plan-authoring slice: added an explicit `Create plan` action
for the exact confirmed preflight request and a later separate `Attach plan`
action for the selected immutable Plan. Creation persists no Investigation
reference and starts no Run; attachment uses the existing stale-write token,
and a conflict keeps the Plan recoverable. Both actions are rejected in bounded
review. Focused API tests, frontend checks/build, a desktop end-to-end
interaction, and a narrow review/no-overflow check pass. Run authorization
remains a later slice.

2026-09-09 Explore Run-authorization slice: added a separate `Run analysis`
confirmation for an exact actively attached, current, ready or degraded
executable Plan. The confirmation exposes Plan and Question identity, source
snapshots, requested goals, consequential bindings, task count, and limitations
before one idempotent normal Run request. Admission still executes on the
server, the action neither changes Investigation authority nor advances to
Compare, and bounded review rejects it. Focused and full backend tests,
frontend checks/build, desktop execution, and 390×844 no-action/no-overflow
inspection pass. Historical replay, force recompute, retry, cancellation,
recovery, attachment, and cleanup remain later advanced-action slices.

2026-09-09 Explore advanced-Run slice: added separately labeled and confirmed
historical replay, force recompute, active-Run cancellation, terminal-Run retry,
interruption recovery, terminal Run attachment, and cleanup preview/confirmation.
The Explore read now carries exact executor-owned historical replay reasons and
the matching stale-safe Run authority reference. Bounded review exposes only
active cancellation and the server rejects retry, recovery, attachment, cleanup,
replay, and recompute there. Focused execution/API/Workbench tests, the full
296-test repository suite, frontend checks/build, governance/spec/drift checks,
and 1280×720 plus 390×844 browser containment/action checks pass.

2026-09-09 Compare read-slice plan: add one bounded, side-effect-free Compare
contract over the explicitly attached Run and its immutable Plan. Preserve the
PlanningRequest goal order and Plan node order regardless of result values or
status; retain missing, failed, blocked, cancelled, invalid, and unavailable
positions; expose exact result/envelope basis and a generic table-first payload
view; derive only ephemeral result/value selection identifiers for synchronized
inspection; expose complete current normalized-evidence accounting without
refreshing evidence; and keep historical Run selection explicit. Implement the
contract in the existing Workbench service and API, render it in the existing
Compare stage, cover ordering/history/basis/byte-parity/renderer-absence cases,
then run frontend, focused/full backend, and repository validation checks.

2026-09-09 Compare read slice: added the bounded Compare contract and existing-
shell presentation over an exact selected immutable Run/Plan pair. A sole
attached current Run is selected; historical or alternative Runs require exact
selection. Requested goals and task slots preserve PlanningRequest/Plan order
without regard to values, analytical status, availability, or renderers.
Successful slots carry the exact result envelope; missing, failed, blocked,
cancelled, and invalid slots retain their position and reason. Typed payload
leaves are table-first and keyboard-addressable, optional charts share the
result selection, and the inspector exposes exact basis, parameters, coverage,
quality, limitations, provenance, method, policy, snapshot, and selected value.
Normalized evidence is counted against every unique Run task without refreshing
authority. This slice also corrected the evidence refresh join to compare an
attached terminal Run with its terminal fingerprint. Focused 24-test coverage,
the full 297-test/212-subtest suite, frontend typecheck/tests/build, repository
validators, and 1280×720 plus 390×844 browser containment checks pass. The
initial Explain read is next; Compare deep-link item restoration, scale,
exhaustive keyboard/screen-reader cases, and `Review evidence` navigation remain
later acceptance work.

2026-09-09 initial Explain read slice: added a bounded, side-effect-free Explain
contract over exact Investigation, Hypothesis, and evidence-graph authority. The
read keeps active and retired Hypotheses as creation-ordered peers with immutable
revision history, current target, candidate set, latest current Evaluation,
freshness, and per-target readiness. Independently paged Evidence Item rows and
relationship history expose all categorical roles, review states, materiality,
origin, source, basis, limitations, current/history status, and freshness. The
desktop matrix uses scoped row and column headers and a linear assistive
alternative; relationship selection drives the existing context inspector and
does not mutate authority. A missing graph is reported without creating one.
Focused backend and frontend checks pass; responsive browser and screen-reader
acceptance with populated matrix fixtures remains pending. Desktop and 390×844
empty-state browser checks pass with no page-level horizontal overflow or
browser-console errors. Relationship authoring/review, Evaluation, gaps, and
Annotations are later slices.

2026-09-09 Explain Hypothesis-authoring slice: added separately confirmed
desktop actions to create, immutably revise, retire, and restore human-authored
Hypotheses through the existing SPEC-015 authority. Creation links only the
exact current Question revision; revision preserves the explicit linked
Question set and creates one immutable child; retirement and restoration retain
the complete visible revision history. None of these actions confirms a target,
reviews a relationship, or records an Evaluation. Stale failures retain the
local dialog values and refresh authority. Bounded review exposes no authoring
control and the centralized server boundary rejects direct mutation without a
write. Focused and full backend suites, frontend checks/build, repository
validators, a desktop dialog check, and 390×844 containment/permission checks
pass. Relationship proposal and review are next.

2026-09-10 Explain relationship-review slice: added a separately confirmed
desktop manual-proposal action from an exact empty Evidence Item/Hypothesis
matrix cell and focused accept, reject, or retire decisions for current
relationships. Each decision exposes the exact target, source, scope, basis,
role definition, materiality, proposal rationale, limitations, origin,
compatibility, and freshness before invoking one existing stale-safe evidence
operation. Bounded review permits the one-relationship decision but rejects
manual proposal; stale expectations leave graph authority unchanged, and no
action records an Evaluation. Focused and full backend suites, frontend
typecheck/tests/build, and all repository validators pass. Rendered populated-
matrix interaction remains pending because the local browser could not complete
the native Analysis directory picker in this session. Categorical Evaluation
is next.

2026-09-10 Explain categorical-Evaluation slice: added exact disposition
eligibility to the bounded Explain view and a separate desktop confirmation for
one human Evaluation. The editor exposes all eight categorical dispositions,
structural blockers, current target and candidate identities, accepted and
unresolved-supplementary relationship context, reasons, rationale, conditions,
and limitations without a score or automatic choice. `unresolved` remains the
conservative available choice while material review is incomplete; stronger
dispositions continue to use the existing SPEC-018 validator. Recording an
Evaluation does not review relationships, create a gap, or promote Scope.
Bounded review and stale expectations write nothing. Focused backend and
frontend checks plus the full 302-test/212-subtest suite pass; rendered dialog
and prescribed viewport acceptance remain pending. Bounded gaps are next.

2026-09-10 bounded Evidence Gap slice: added independently paged exact gap and
proposal-set history to Explain, including per-Evaluation active counts, the
fixed five/three/eight policy bounds, truncation, stop state, freshness,
expected observations, directional bearing, required inputs, resource
expectation, limitations, and acceptance audit. Desktop analysts now use
separate confirmed actions to record a gap, explicitly generate proposals,
stop a gap, or use one proposal. Use records the acceptance and hands the exact
PlanningRequest to Explore as a draft selection; it does not create a Plan or
Run. Bounded review rejects every gap mutation, stale stops write nothing, and
the Explain read remains byte-identical. Focused and full backend suites,
frontend checks/build, and repository validators pass. Annotations are next.

2026-09-10 Analyst-note slice: added a shared, independently paged Analyst-note
and exact-target read used from every Investigation stage. The desktop panel
labels all content `Analyst note`, shows exact attachment and retained immutable
history, and invokes separate confirmed create, revise, archive, and restore
actions through the existing SPEC-015 authority. Notes remain visually
separate from results and relationships; confirmation and success copy state
that measurements, evidence, review, Evaluation, and readiness are unchanged.
Bounded review exposes the complete note context without authoring controls and
the server rejects direct note mutations before any write. Focused 25-test
coverage, the full 306-test suite, frontend typecheck/tests/build, and 1280×720
plus 768×1024 rendered interaction checks pass. Scope is next.

2026-09-11 bounded Scope read slice: added independently paged, side-effect-free
promotion candidates and retained Scope history over the exact evidence graph.
Every current Evidence Item remains visible; its current relationship, target,
optional Evaluation, freshness, per-target readiness, limitations, approved
inclusion roles, and exact ineligibility reasons are projected without creating
a selection draft or Scope revision. Existing Scope revisions remain
inspectable with complete selections and current/outdated state. Focused and
full backend suites, frontend typecheck/tests/build, and all repository
validators pass. Exact selection, omitted-adverse acknowledgement, and the
separate confirmed Scope revision action are next.

2026-09-11 Scope confirmation slice: added exact desktop selection of current
eligible Evidence Item and relationship authority with an optional current
Evaluation and one of the three approved inclusion roles. A separate
side-effect-free confirmation preview shows the exact Question, source,
target, relationship, comparison basis, Evaluation, role, rationale,
conditions, limitations, and dependency fingerprint. It derives every omitted
current accepted challenge, contradiction, or confounder related to selected
targets and requires an exact per-relationship acknowledgement set before the
stale-safe immutable Scope write. Acknowledgements persist as interaction audit
and are fingerprint-protected when present; the historical empty/default field
is omitted from identity payloads to preserve legacy Scope fingerprints.
Acknowledgement remains non-semantic to evidence roles and publication.
Creation refreshes Scope in place and leaves all non-evidence
publication/weekend files byte-equivalent. Focused backend tests and frontend
typecheck/tests/build pass. Full discovery passes 307 tests with one
privileged-symlink skip, and governance, specification, and drift validators
pass. Rendered confirmation interaction and the remaining cross-cutting
acceptance matrix are next.

2026-09-11 focused-item routing slice: extended the existing non-authoritative
Workbench URL state from Investigation and stage to exact Compare-result and
Explain-relationship focus. Selecting either item now creates a browser-history
entry; Back, Forward, direct load, and reload restore the matching inspector
selection after the bounded stage authority loads. Stage changes and explicit
Run changes clear stale item focus, unrelated query state is preserved, and
invalid stages or oversized item values fail safely without persisting any
authority. Four focused route tests, all eight frontend tests, frontend
typecheck/build, the 306-test/212-subtest backend suite, and all repository
validators pass. The rendered shell loads cleanly; populated rendered
item-history acceptance remains pending because the available local Analysis
contained no Investigation records.

2026-09-11 Investigation lifecycle slice: added explicit desktop creation of
an empty draft Investigation plus confirmed activate, complete, reopen,
archive, and restore controls over the existing stale-write-safe SPEC-015
authority. Creation neither focuses the new record nor authors a Question,
Plan, or Run. Archive removes the record from the active selector list while
retaining it in an explicit Archived group for inspection and restore. Each
transition names the exact record, current lifecycle, Question, and history,
requires a reason and confirmation, and changes no downstream authority.
Bounded review renders none of these actions and direct create/lifecycle calls
are rejected before write with complete Analysis byte parity. Focused frontend
and backend checks pass; the full suite passes 307 tests and 212 subtests with
one privileged-symlink skip. Frontend typecheck, all eight frontend tests, the
production build, and all repository validators pass. Isolated 1280×720
interaction verified unfocused draft creation and activation, while 390×844
exposed no lifecycle/create actions and had document/body width below the
viewport. Historical Question restoration and repair remained later lifecycle
slices.

2026-09-11 lifecycle recovery slice: added a separate confirmed `Use unchanged`
action that copies an exact historical Question into a new immutable current
revision with the historical revision as parent. Reframe remains a distinct
editable draft action, all later history is retained, and a dirty semantic
draft blocks the restoration action. Investigation integrity is now loaded
independently from the list, exposed as a persistent alert, and inspectable as
exact issues with deterministic repair previews. Desktop repair requires an
explicit selected preview and confirmation; the backend revalidates index and
candidate fingerprints before applying only that index repair. Narrow review
can inspect issues and previews but exposes no repair control, while direct
historical-selection and repair requests are rejected before validation or
write. Focused Question/policy and persistence suites, all eight frontend
tests, typecheck, production build, the full 308-test suite with one privileged-
symlink skip, and all three repository validators pass. Rendered lifecycle-
recovery interaction remains in the final cross-cutting evidence pass.

2026-09-14 final cross-cutting acceptance slice: added explicit cursor-driven
Evidence and relationship-history paging, exact focus return for externally
controlled shared dialogs, and a global reduced-motion override. Added
exhaustive bounded-review middleware coverage for every declared mutation
action plus a fixed-scale Explain fixture with 10 active Hypotheses, 200
Evidence Items, and 200 current relationship rows. A populated production
build passed the prescribed four-viewport matrix, Question template and dirty-
guard checks, Compare deep-link selection, Explain/Scope assistive inspection,
and dialog keyboard checks without console errors. Evidence is recorded in
`docs/reports/SPEC-020-acceptance-evidence.md`. The spec remains In
Implementation pending its required PR and merge evidence.

## Spec amendments

> Required for any behavioral change after the spec is Approved.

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
