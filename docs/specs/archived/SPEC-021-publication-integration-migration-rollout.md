---
doc_type: spec
spec_id: SPEC-021
title: Publication Integration, Migration, and Rollout
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - publication_source_authority
  - question_led_publication_state
  - analysis_workbench_navigation
  - findings_story_preview_export
  - standard_weekend_synthesis
  - package_manifest_and_preview
  - rollout_configuration
affected_interfaces:
  - Analysis Workbench Scope through Export stages
  - investigation Evidence Scope APIs
  - report finding, review, freshness, and publication APIs
  - standard-weekend source inventory
  - portable package manifest and evidence sidecar
  - local application configuration
supersedes: []
superseded_by: SPEC-022
depends_on:
  - SPEC-002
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
  - SPEC-020
conflicts_with: []
last_verified_at: 2026-09-04
---

# SPEC-021: Publication Integration, Migration, and Rollout

## Summary

Integrate an explicitly promoted Investigation Scope with the existing
Findings, Story, Preview, Export, and Standard Weekend publication authority
without converting or weakening legacy Analyses. Existing chart-scoped and new
investigation-scoped publication remain separate compatible lanes, exactly one
lane is active for a session publication at a time, and switching lanes is an
explicit reversible human action. The initial release is local, opt-in, and
side-by-side: legacy navigation remains available, existing Analyses are never
silently migrated, review is not copied between lanes, and legacy retirement is
deferred. Rollout and rollback preserve all records, packages, authority,
freshness, and no-LLM operation.

## Context

SPEC-004 established one durable Analysis Workbench and an existing
Sessions/Charts/Review/Export lifecycle. SPEC-009 later made typed analytical
results authoritative for Findings while generated chart instances define the
legacy narrative scope. Its AMEND-002 already authorizes a different boundary
for an implemented question-led Investigation: explicit human promotion of
current typed evidence through Scope.

SPEC-015 keeps investigation persistence additive under `investigations/` and
requires a legacy Analysis with no sidecar to open without migration or writes.
SPEC-018 defines immutable `EvidenceScopeRevision` records and deliberately
leaves their publication application to this specification. SPEC-020 similarly
keeps `Create Scope revision` separate from publication.

Current publication state, reviews, freshness, draft paths, exports, and
Standard Weekend records are persisted through the existing Analysis and
package contracts. Earlier application versions strictly validate
`analysis.json`, so adding question-led fields there would make rollback and
older-reader compatibility unsafe. This specification therefore uses an
additive question-led publication sidecar and an adapter into the existing
result-owned publication semantics; it does not redefine measurements,
findings, review, readiness, or package integrity.

## Problem statement

An Evidence Scope cannot simply be treated as a list of publishable claims.
Doing so would let evidence selection bypass finding providers, human Finding
review, freshness, Story editing, and export readiness. Automatically replacing
chart scope would also strand existing work, while mixing chart-selected and
investigation-selected evidence would make it impossible to identify why a
claim was eligible.

The product needs one explicit, reversible bridge from an exact current Scope
revision into the existing publication funnel, a compatibility model for old
Analyses and packages, and rollout rules that can be disabled without deleting
or silently reinterpreting data.

## Goals

- Define two publication-source modes and require exactly one active source for
  each session publication.
- Apply an exact current Evidence Scope only through a separate confirmed human
  action.
- Adapt selected typed results into existing finding-provider authority without
  promoting hypotheses, annotations, relationships, or evaluations as claims.
- Preserve independent review, freshness, Story, Preview, Export, and history
  for legacy and investigation publication lanes.
- Keep legacy Analyses byte-compatible and free of read-time migration.
- Preserve current Race, Qualifying, Practice, package, batch, and Standard
  Weekend behavior.
- Define a local opt-in rollout, explicit verification gates, and a
  non-destructive rollback.

## Non-goals

- Recalculating, changing, or replacing any analytical measurement or provider.
- Treating a Hypothesis, Annotation, relationship, Evaluation, Scope rationale,
  or LLM output as a report Finding.
- Mixing legacy chart scope and Investigation Scope inside one publication
  source revision.
- Automatically applying a Scope, refreshing Findings, accepting review,
  generating Story text, exporting, or composing a weekend.
- Copying editorial review between publication lanes in the initial release.
- Bulk migration, automatic conversion, destructive cleanup, legacy retirement,
  or removal of the existing Sessions/Charts workflow.
- Cross-session Investigation Scope, direct raw-Investigation weekend synthesis,
  Sprint-weekend publication, cross-event synthesis, or new session analytics.
- New LLM assistance, model configuration, API accounts, remote telemetry, or
  network-dependent feature flags.
- Drafting the implementation plan or implementing product behavior.

## Users or actors

- **F1 analyst:** creates a Scope, explicitly applies it, reviews derived
  Findings, and shapes the publication.
- **Publication reviewer:** reviews Findings and Story against the exact active
  source and its provenance.
- **Legacy Analysis user:** continues to use Sessions, Charts, Scope, Findings,
  Story, Preview, and Export without conversion.
- **Standard Weekend editor:** composes only from current accepted session
  publications and their recorded source revisions.
- **Local application:** enforces source selection, freshness, compatibility,
  feature exposure, package integrity, and rollback behavior.
- **Existing read-only agent/LLM contract:** may inspect the effective
  publication state under its existing bounded contract but gains no new
  mutation or calculation authority.

## Authoritative concepts

### Two compatible publication lanes, one active source

Each target session publication has exactly one active `PublicationSourceRevision`
whose `source_mode` is:

- `legacy_chart_scope` — the existing generated-chart narrative scope and
  publication state governed by SPEC-004 and SPEC-009 through SPEC-012; or
- `investigation_scope` — one exact `EvidenceScopeRevision` governed by
  SPEC-015, SPEC-018, and this specification.

The two lanes retain separate histories and downstream state. They are never
unioned, intersected, or silently substituted. Switching the active source
changes which lane Findings through Export display and mutate; it does not
delete or rewrite either lane. The source mode is not a reportability state,
quality score, or preference ranking.

### Additive question-led publication sidecar

Legacy `analysis.json`, existing package directories, charts, review state, and
exports remain unchanged when an Analysis is opened, when the feature becomes
available, or when an Investigation is created. Question-led publication state
is stored under the existing additive Investigation boundary:

```text
investigations/
  publication/
    index.json
    sources/
      <publication-source-revision-id>.json
    state/
      <publication-source-revision-id>/
        report-content.json
        reviews.json
        freshness.json
        publication.json
        packages.json
```

The index contains the schema version, target-session entries, active source
pointer, retained source-revision IDs, and integrity fingerprint. A source
revision contains opaque identity; source mode; exact Analysis, session,
Investigation, Question, and Scope references where applicable; predecessor;
author; timestamp; rationale; dependency fingerprint; and currentness. It
references authority records rather than copying measurements or graph state.

An older application that ignores `investigations/` continues to read the
unchanged legacy Analysis. A current application overlays the active
question-led publication lane only in its effective view. The legacy lane
remains the recoverable behavior seen by an older application.

### Applying Scope is explicit and separate

`Apply to publication` is available only for the current, structurally valid,
fully `ready_for_scope` Evidence Scope revision. Its confirmation identifies
the exact Analysis, session, Investigation, Question revision, Scope revision,
candidate/context/limitation counts, selected adverse material, dependency
fingerprint, current active publication source, and downstream consequence.

Confirmation atomically creates a new `PublicationSourceRevision` and makes it
active. It does not refresh Findings, copy reviews, generate a Story, navigate
automatically, create a Preview, export, or compose a weekend. It marks the new
lane's downstream state as requiring `Refresh findings` and marks dependent
current Standard Weekend work stale. The Scope record itself remains immutable.

Creating or inspecting a Scope, accepting a relationship, recording an
Evaluation, generating a chart, or entering Findings never applies a source.

### Exact mapping into existing publication authority

The investigation publication adapter applies these rules:

1. Only selected Evidence Items assigned `candidate_finding` and backed by an
   exact current typed analytical result enter existing SPEC-009 result
   assessment and finding providers.
2. Selected `context` items remain inspectable foundational or contextual
   evidence and cannot independently create a positive Finding.
3. Selected `limitation` items must be represented in the publication evidence
   and reader-visible limitations/methods material, or publication readiness is
   blocked with the exact omission.
4. Selected relationship revisions and optional Evaluation revisions provide
   traceability and review context only. Their role, disposition, rationale, or
   wording never changes a measurement, provider report disposition, Finding,
   or causal status.
5. Hypothesis and Annotation text never becomes a Finding or Story claim through
   automatic adaptation. An analyst may separately author Story framing under
   existing review authority.
6. Required session identity, official classification, integrity, and essential
   provider context remain governed foundational evidence even when not selected
   as a candidate Finding.
7. Unselected Investigation material remains outside the publication lane.

Existing finding providers may still return `context_only`, `not_reportable`,
`unsupported`, or `unavailable`. Scope inclusion cannot override that decision.
Charts remain optional renderings and may be placed in Story only through the
existing publication-plan rules.

### Independent downstream history and review

`Refresh findings` operates against only the active source revision. The
investigation lane stores its own result assessments, Findings, reviews,
freshness layers, publication plan, editorial fields, draft, and export
history. The initial release never copies accepted or edited review from the
legacy lane, even when a result fingerprint matches; the new lane begins with
the review state required by SPEC-009 through SPEC-012.

Reapplying a newer Scope creates a new source revision and uses the normal
fingerprint rules to preserve only unchanged state inside the investigation
lane. It never reuses state across source modes. Prior source revisions,
reviews, drafts, and exports remain inspectable historical snapshots.

### Explicit source switching and recovery

The analyst may explicitly switch to a retained legacy or investigation source
revision from the desktop publication-source control. Confirmation shows the
source, revision, currentness, downstream state that will become effective, and
that no history is deleted. The switch updates only the active pointer
atomically with an expected current revision.

A missing, stale, corrupt, or unsupported source never triggers fallback to the
other lane. The application displays the failure and safe choices: inspect the
record, refresh its governing dependency where allowed, choose another retained
source explicitly, or disable investigation authoring. Existing exports remain
inspectable as historical packages.

### Legacy visibility and initial default

The initial release is side-by-side and opt-in. Existing and newly created
Analyses open at the existing Overview unless a valid deep link names another
allowed view. Sessions, Charts, Race Playback, and legacy publication remain
visible and usable. An explicit `Start investigation` action creates the first
Investigation; availability alone does not create records or change publication
source.

When an investigation source is active, the Workbench labels Findings through
Export with `Investigation scope` and the short revision identity. When legacy
is active, it labels them `Generated charts`. Legacy Scope stays inspectable
and is selectable as a source; the investigation Scope stage remains the only
place that creates or applies Evidence Scope revisions.

Legacy retirement, a question-led default for new Analyses, and removal of the
chart-led workflow require a later separately approved amendment. They are not
rollout phases in this specification.

### Local rollout control

One validated local setting, `question_led_analysis`, has two values:

- `off` — investigation stages and their publication mutations are unavailable;
  sidecars and packages are preserved; existing question-led publication state
  and exports remain inspectable read-only; legacy behavior is unchanged.
- `opt_in` — the full approved desktop and bounded mobile surfaces are available;
  the Analysis Overview remains the default and starting an Investigation is
  explicit.

The shipped initial value is `opt_in` after all rollout gates pass. The setting
is local application configuration, not stored in `analysis.json`, not fetched
remotely, and not controlled by LLM availability. Unsupported values fail
closed to `off` with a visible configuration error; they never rewrite Analysis
state.

### Standard Weekend integration

Standard Weekend synthesis continues to consume current accepted session
publication claims rather than raw session or Investigation data. Each source
session inventory entry additionally records its source mode, exact source
revision, evidence fingerprint, review fingerprint, and package identity.

A session may contribute from either lane, but each session has exactly one
active source. Changing that source, applying a new Scope, or changing dependent
review marks the affected weekend synthesis stale. Weekend synthesis does not
merge the two lanes for a session, run an Investigation, reinterpret an
Evaluation, or weaken any SPEC-013 eligibility, chronology, non-causality,
figure, readiness, or standard-weekend-only rule.

### Package provenance and compatibility

Legacy exports retain their current schema and files. An investigation-scoped
package keeps the compatible `manifest.json` shape and adds an optional
versioned `publication_source` block to the existing `evidence.json` sidecar.
The block contains the exact Question text, source and Scope identities,
selected Evidence Item metadata, selected relationship roles and review state,
selected Evaluation dispositions and reason codes, limitations, dependencies,
and fingerprints needed to audit the publication boundary.

The package excludes Annotations, unsaved drafts, raw telemetry, unselected or
retired graph material, absolute filesystem paths, credentials, prompts, and
LLM content. Preview shows the authored-content categories and counts before
export. Older compatible readers may ignore the optional source metadata while
continuing to open the unchanged structured report and legacy manifest fields.

### Rollout and rollback sequence

Rollout has three human-gated states rather than automatic percentages:

1. `verification` — the setting remains `off` outside test fixtures while all
   automated compatibility, authority, security, session, package, weekend,
   accessibility, responsive, and failure-injection checks run.
2. `pilot` — a human enables `opt_in` for bounded real-session acceptance and
   reviews legacy and investigation publications side by side.
3. `general opt-in` — the shipped default becomes `opt_in` only after every
   mandatory gate passes and the human records the promotion decision.

Rollback sets the configuration to `off`; it never deletes sidecars, changes an
active pointer, rewrites `analysis.json`, restores review, or substitutes the
legacy source. Previously exported packages and the last materialized
question-led publication remain inspectable. Re-enabling `opt_in` restores the
same records and requires normal freshness checks before mutation or export.

## Functional requirements

### REQ-001: Maintain two explicit publication-source modes

- **Statement:** Every session publication must identify its source as
  `legacy_chart_scope` or `investigation_scope`.
- **Rationale:** Eligibility cannot be audited if chart and Investigation
  selection are implicit.
- **Acceptance criteria:** Both modes validate with exact source identity;
  unknown modes are rejected; the mode never changes analytical meaning.
- **Verification method:** Schema, round-trip, and invalid-mode tests.
- **Evidence location:** To be filled during implementation.

### REQ-002: Use exactly one active source per session publication

- **Statement:** Findings through Export must read and mutate exactly one active
  `PublicationSourceRevision` for the target session.
- **Rationale:** Combining lanes would obscure why material became eligible.
- **Acceptance criteria:** Union, implicit fallback, and mixed-source writes are
  rejected; all displayed downstream state identifies one source revision.
- **Verification method:** Source truth-table, mutation-spy, and UI tests.
- **Evidence location:** To be filled during implementation.

### REQ-003: Apply Scope only through explicit confirmation

- **Statement:** Only the separate desktop `Apply to publication` operation may
  make an Evidence Scope the active publication source.
- **Rationale:** Scope creation and publication application are distinct human
  authority decisions.
- **Acceptance criteria:** The confirmation shows every field defined in
  Authoritative concepts; cancellation writes nothing; success creates one
  immutable source revision and audit entry.
- **Verification method:** Confirmation, API-spy, audit, and cancellation tests.
- **Evidence location:** To be filled during implementation.

### REQ-004: Admit only an exact current ready Scope

- **Statement:** Scope application must validate exact identity, currentness,
  readiness, dependency fingerprint, target session, and expected predecessor.
- **Rationale:** A stale or mismatched promotion cannot safely govern Findings.
- **Acceptance criteria:** Stale, partial, corrupt, cross-Analysis, cross-session,
  archived, or unsupported records are rejected without mutation and with the
  exact safe next action.
- **Verification method:** Admission matrix, stale-write, and integrity tests.
- **Evidence location:** To be filled during implementation.

### REQ-005: Keep application separate from downstream generation

- **Statement:** Applying or switching a source must not refresh Findings,
  transfer review, generate Story content, preview, export, or compose a weekend.
- **Rationale:** Each consequential publication stage needs its existing gate.
- **Acceptance criteria:** Success leaves the selected lane at `Refresh findings`
  or its retained exact state; no downstream artifact or review changes; no
  automatic navigation occurs.
- **Verification method:** Boundary, byte-parity, route, and API-spy tests.
- **Evidence location:** To be filled during implementation.

### REQ-006: Assess only candidate-finding typed results

- **Statement:** The investigation adapter must pass only exact current typed
  results selected as `candidate_finding` to existing finding providers.
- **Rationale:** Scope roles must constrain eligibility without creating claims.
- **Acceptance criteria:** Non-result items and other roles never enter provider
  assessment; result identity, value, units, method, quality, limitations, and
  provenance remain byte-equivalent to source authority.
- **Verification method:** Adapter contract, result-parity, and role tests.
- **Evidence location:** To be filled during implementation.

### REQ-007: Preserve context and limitations without promotion

- **Statement:** Selected `context` and `limitation` material must remain linked
  to publication evidence without independently producing a positive Finding.
- **Rationale:** Necessary qualification must survive handoff without becoming a
  claim.
- **Acceptance criteria:** Context remains inspectable; every selected material
  limitation is reader-visible in limitations/methods or blocks readiness;
  changing either stales only dependent downstream state.
- **Verification method:** Role, limitation-coverage, freshness, and rendering
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-008: Keep human investigation text non-authoritative for claims

- **Statement:** Hypothesis, Annotation, relationship, Evaluation, Question, and
  Scope-rationale text must never be converted automatically into a Finding or
  Story claim.
- **Rationale:** Human investigation language has not passed result-owned finding
  policy merely because it was recorded or selected.
- **Acceptance criteria:** Adversarial authored text remains inert context;
  generated claims resolve to provider-owned typed results; no text-to-claim or
  LLM path exists.
- **Verification method:** Dependency scan, injection fixtures, and provenance
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-009: Preserve finding-provider and session policy authority

- **Statement:** Existing SPEC-009 through SPEC-012 assessment, reportability,
  language, synthesis, and session-specific publication policies must govern
  investigation-scoped results unchanged.
- **Rationale:** Scope selection is not permission to weaken publication rules.
- **Acceptance criteria:** Providers may return all existing non-reportable
  dispositions; unsupported or unavailable material creates no filler;
  session-specific fixtures produce equivalent assessment for equal results.
- **Verification method:** Cross-lane parity and full publication regression
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-010: Start investigation-lane review independently

- **Statement:** The initial release must not copy Finding review or edited text
  from the legacy lane into an investigation lane.
- **Rationale:** Equal-looking claims may have different evidence selection and
  context.
- **Acceptance criteria:** First refresh uses the existing review-required rules;
  legacy reviews remain unchanged and recoverable; no cross-mode review reuse
  occurs even for matching result fingerprints.
- **Verification method:** Review-isolation and matching-fingerprint tests.
- **Evidence location:** To be filled during implementation.

### REQ-011: Apply the full publication freshness chain

- **Statement:** Source, Scope, result, relationship, Evaluation, limitation,
  review, selection, editorial, draft, and export dependencies must participate
  in existing layered freshness.
- **Rationale:** A current export must describe the exact promoted evidence.
- **Acceptance criteria:** Each material change stales only dependent layers with
  an exact cause and next action; stale or unreviewed included material blocks a
  new current export; older exports remain inspectable.
- **Verification method:** Freshness state-machine and dependency-isolation tests.
- **Evidence location:** To be filled during implementation.

### REQ-012: Retain independent lane histories

- **Statement:** Legacy and investigation source revisions, reviews, drafts, and
  exports must remain independently inspectable after source changes.
- **Rationale:** Reversibility requires more than retaining only the active view.
- **Acceptance criteria:** Switching never deletes or overwrites either lane;
  historical packages keep identity and status; bounded history navigation is
  deterministic.
- **Verification method:** Multi-switch, history, package, and retention tests.
- **Evidence location:** To be filled during implementation.

### REQ-013: Switch sources only through an atomic stale-safe action

- **Statement:** Changing the active publication source must require desktop
  confirmation and the expected current source revision.
- **Rationale:** Concurrent or accidental switches can redirect publication work.
- **Acceptance criteria:** Confirmation shows the selected source and effective
  downstream state; stale requests fail without changing the pointer; duplicate
  submission creates no second mutation.
- **Verification method:** Concurrency, confirmation, and idempotency tests.
- **Evidence location:** To be filled during implementation.

### REQ-014: Open legacy Analyses without migration or writes

- **Statement:** An Analysis without investigation publication state must open,
  inspect, review, preview, and export under existing behavior without creating
  or changing files.
- **Rationale:** Availability must not convert user-owned work.
- **Acceptance criteria:** `analysis.json`, charts, packages, timestamps, and
  hashes remain byte-equivalent on open; legacy scope is active by derivation;
  only an explicit mutation creates the sidecar.
- **Verification method:** No-write-on-open and legacy golden-fixture tests.
- **Evidence location:** To be filled during implementation.

### REQ-015: Retain the complete legacy workflow during initial rollout

- **Statement:** Sessions, Charts, Race Playback, legacy Scope, Findings, Story,
  Preview, Export, batch generation, and package opening must remain usable.
- **Rationale:** Opt-in rollout cannot strand established workflows.
- **Acceptance criteria:** Existing regression suites pass with the setting
  `off` and `opt_in`; investigation availability does not change legacy outputs;
  legacy source remains explicitly selectable.
- **Verification method:** Full regression, route, command, and parity tests.
- **Evidence location:** To be filled during implementation.

### REQ-016: Preserve Overview as the initial entry

- **Statement:** Existing and new Analyses must open at Overview unless a valid
  deep link selects an allowed stage.
- **Rationale:** The initial programme does not approve a question-led default or
  automatic record creation.
- **Acceptance criteria:** Open and Create Analysis create no Investigation;
  `Start investigation` is explicit; missing or prohibited deep links fall back
  to Overview without mutation.
- **Verification method:** Routing, create/open, deep-link, and API-spy tests.
- **Evidence location:** To be filled during implementation.

### REQ-017: Never fall back between publication lanes silently

- **Statement:** A failure in the active source must remain a visible blocking
  state until a human chooses a safe operation.
- **Rationale:** Silent fallback could publish a different evidence set.
- **Acceptance criteria:** Missing, stale, corrupt, unsupported, or disabled
  investigation state never activates legacy; failures identify exact source and
  choices; all source selection is audited.
- **Verification method:** Failure-injection and no-fallback tests.
- **Evidence location:** To be filled during implementation.

### REQ-018: Export exact investigation provenance

- **Statement:** Investigation-scoped packages must include the bounded
  provenance block defined in Authoritative concepts.
- **Rationale:** A portable report needs an auditable explanation of its evidence
  boundary.
- **Acceptance criteria:** IDs and fingerprints resolve within the package;
  included values match source authority; prohibited data categories are absent;
  relocation preserves verification.
- **Verification method:** Package schema, parity, privacy, and relocation tests.
- **Evidence location:** To be filled during implementation.

### REQ-019: Keep Preview and Export equivalent

- **Statement:** Preview must show the exact active-source report, limitations,
  source mode, provenance categories, and integrity outcome that Export writes.
- **Rationale:** The analyst must know what will leave the workspace.
- **Acceptance criteria:** Rendered and raw output match the exported package;
  historical exports are labelled; current export is blocked by any existing
  readiness or integrity blocker.
- **Verification method:** Preview/export golden, hash, and browser tests.
- **Evidence location:** To be filled during implementation.

### REQ-020: Compose weekends only from current session publications

- **Statement:** Standard Weekend synthesis must consume accepted current claims
  from each session's one active publication source, never raw Investigation
  records.
- **Rationale:** Weekend composition must remain downstream publication, not a
  second investigation engine.
- **Acceptance criteria:** Each source inventory entry records mode, revision,
  evidence/review fingerprints, and package; direct Scope, graph, planner, Run,
  or dataset access is absent; existing eligibility remains enforced.
- **Verification method:** Dependency-spy, inventory, eligibility, and
  traceability tests.
- **Evidence location:** To be filled during implementation.

### REQ-021: Stale dependent weekend work precisely

- **Statement:** Applying or switching a session source, or changing its
  dependent publication state, must stale affected weekend work without changing
  unrelated sessions or historical packages.
- **Rationale:** Weekend claims must remain traceable to current source claims.
- **Acceptance criteria:** Exact causes and affected claims are visible; a new
  weekend export is blocked; prior packages remain historical; no session
  analysis is recomputed.
- **Verification method:** Weekend freshness, isolation, and package tests.
- **Evidence location:** To be filled during implementation.

### REQ-022: Enforce human-gated rollout stages

- **Statement:** Movement from verification to pilot to general opt-in must
  require the complete gate evidence and an explicit recorded human decision.
- **Rationale:** Passing unit tests alone does not prove publication safety or
  analyst usability.
- **Acceptance criteria:** Missing automated, seven-session, legacy, weekend,
  responsive, accessibility, security, failure, or human comparison evidence
  blocks promotion; no date, usage count, or remote service promotes a stage.
- **Verification method:** Rollout checklist validator and recorded acceptance
  review.
- **Evidence location:** To be filled during implementation.

### REQ-023: Make rollback non-destructive

- **Statement:** Setting `question_led_analysis` to `off` must disable new
  investigation mutations without changing persisted authority or legacy work.
- **Rationale:** Rollback must be safe even after question-led publication use.
- **Acceptance criteria:** No sidecar, active pointer, review, package, or
  `analysis.json` change occurs; last question-led state is read-only and
  inspectable; re-enable restores it subject to freshness.
- **Verification method:** Off/on round-trip, hash, and mutation-denial tests.
- **Evidence location:** To be filled during implementation.

### REQ-024: Defer retirement and bulk migration

- **Statement:** The initial programme must provide no legacy removal, automatic
  conversion, bulk migration, or question-led-default mode.
- **Rationale:** Those actions need operational evidence and separate approval.
- **Acceptance criteria:** No configuration or API exposes them; documentation
  identifies a later amendment gate; legacy records remain usable after general
  opt-in.
- **Verification method:** Configuration, route, API, and dependency scans.
- **Evidence location:** To be filled during implementation.

### REQ-025: Preserve existing command and agent contracts

- **Statement:** Existing batch commands and bounded read-only publication
  consumers must retain their current behavior and gain no source mutation or
  analytical authority.
- **Rationale:** Rollout must not make investigation or LLM availability a hidden
  dependency.
- **Acceptance criteria:** Batch output remains legacy-compatible; read-only
  consumers see the effective source label and bounded current content; no new
  LLM call, prompt, account, network, apply, switch, review, or export authority
  is introduced.
- **Verification method:** CLI regression, contract, denied-network, and
  dependency tests.
- **Evidence location:** To be filled during implementation.

### REQ-026: Preserve the approved mobile boundary

- **Statement:** Mobile and narrow layouts may inspect active source and retain
  existing publication review, Preview, and Export behavior, but may not apply
  or switch publication source.
- **Rationale:** Source selection is an investigation authority decision needing
  full desktop context.
- **Acceptance criteria:** Apply/switch controls are read-only `Desktop action`;
  existing allowed publication actions remain; server-side mode enforcement
  rejects prohibited writes; no route bypass exists.
- **Verification method:** Action-matrix, API-spy, 768×1024, and 390×844 tests.
- **Evidence location:** To be filled during implementation.

## Non-functional requirements

### NFR-001: Preserve deterministic publication output

- **Statement:** Identical active source, authority records, policy versions,
  review, and editorial input must produce byte-equivalent publication content
  and package hashes.
- **Rationale:** Source integration must not introduce nondeterminism.
- **Acceptance criteria:** Repeated builds and relocated copies match; timestamps
  are excluded from semantic identity; source ordering is canonical.
- **Verification method:** Repeated-run hash and relocation tests.
- **Evidence location:** To be filled during implementation.

### NFR-002: Bound compatibility overhead

- **Statement:** Opening a legacy Analysis under `off` or `opt_in` must add no
  write and no more than 10% p95 latency over the pre-change legacy baseline on
  the fixed acceptance fixture.
- **Rationale:** An unused optional workflow must not materially degrade normal
  work.
- **Acceptance criteria:** A documented fixed-machine benchmark covers at least
  30 opens per mode; the same Analysis fixture and warmed filesystem state are
  used; failures do not alter the fixture.
- **Verification method:** Local benchmark and no-write assertions.
- **Evidence location:** To be filled during implementation.

### NFR-003: Bound publication-source scale

- **Statement:** Source inspection and selection must remain responsive with 50
  retained source revisions, 200 selected evidence entries, 200 relationships,
  20 Evaluations, and 20 historical packages.
- **Rationale:** Audit history must not make publication unusable.
- **Acceptance criteria:** After load, filtering or selecting source history
  gives visible feedback within 100 ms p95 and bounded APIs paginate detail;
  page-level layout remains stable.
- **Verification method:** Component benchmark and browser profile.
- **Evidence location:** To be filled during implementation.

### NFR-004: Preserve accessibility and responsive acceptance

- **Statement:** New source, confirmation, provenance, rollout, and error
  surfaces must satisfy SPEC-003 and SPEC-020 accessibility and viewport
  contracts.
- **Rationale:** Authority state must be understandable without color, hover, or
  a desktop pointer.
- **Acceptance criteria:** Keyboard and assistive flows are equivalent; focus is
  restored; source/status is textual; 1440×900, 1280×720, 768×1024, and 390×844
  remain contained under the approved action matrix.
- **Verification method:** Automated accessibility and manual viewport review.
- **Evidence location:** To be filled during implementation.

### NFR-005: Keep rollout evidence reproducible and local

- **Statement:** Every rollout promotion must reference versioned local fixtures,
  commands, package hashes, configuration, human verdict, and unresolved gaps.
- **Rationale:** A release gate should be auditable without external telemetry.
- **Acceptance criteria:** The rollout report can be regenerated from repository
  and accepted cached-session evidence; no account, network, usage analytics, or
  LLM is required.
- **Verification method:** Rollout-report reproduction and denied-network tests.
- **Evidence location:** To be filled during implementation.

## Security and privacy considerations

### SEC-001: Contain and validate all source and package references

- **Statement:** Publication source IDs, sidecar paths, package paths, authored
  text, and manifest fields must be validated, contained, length-bounded, and
  rendered inert.
- **Rationale:** Migration and export add references across several retained
  histories and include analyst-authored content.
- **Acceptance criteria:** Traversal, symlink escape, forged ID, HTML/script,
  control-character, bidi, oversized text, and malformed JSON fixtures fail
  locally without reading or writing outside the Analysis/package root.
- **Verification method:** Security, injection, containment, and fuzz tests.
- **Evidence location:** To be filled during implementation.

### SEC-002: Keep integration local and export disclosure explicit

- **Statement:** Applying, refreshing, reviewing, previewing, exporting,
  rolling out, and rolling back must require no remote service or LLM, and the
  user must be able to inspect every authored-content category exported.
- **Rationale:** Question-led publication can contain sensitive analyst framing
  even when measurements are public.
- **Acceptance criteria:** Denied-network operation succeeds; no secret or
  credential field exists; Preview lists provenance categories/counts;
  Annotations, unselected content, prompts, and LLM output are absent.
- **Verification method:** Request-spy, schema scan, secret scan, and package
  inspection.
- **Evidence location:** To be filled during implementation.

## Data model impact

Question-led publication records are additive under `investigations/publication/`.
They reference existing Analysis, Investigation, Scope, result, evidence, and
package authority. They do not embed telemetry or alter legacy `analysis.json`.

### DATA-001: Define immutable PublicationSourceRevision

- **Statement:** Persist the strict versioned source-revision fields and
  fingerprint defined in Authoritative concepts.
- **Rationale:** Publication eligibility needs one auditable reversible identity.
- **Acceptance criteria:** IDs are opaque; predecessor and target form valid
  chains; source-specific references are required and exclusive; records are
  immutable and content-addressed semantically.
- **Verification method:** Model, schema, chain, and fingerprint tests.
- **Evidence location:** To be filled during implementation.

### DATA-002: Separate lane state and active selection

- **Statement:** Persist the active pointer and each question-led lane's report
  content, reviews, freshness, editorial state, packages, and bounded history
  separately from legacy state.
- **Rationale:** Reversible coexistence must not overwrite the old publication.
- **Acceptance criteria:** One target has one active pointer; retained lanes do
  not alias mutable structures; switch and rollback preserve hashes; orphan or
  duplicate pointers are rejected.
- **Verification method:** Isolation, atomicity, corruption, and round-trip tests.
- **Evidence location:** To be filled during implementation.

### DATA-003: Version investigation package provenance

- **Statement:** Preserve the compatible manifest shape and extend the existing
  evidence sidecar with the bounded versioned `publication_source` contract.
- **Rationale:** Consumers need portable auditability without requiring the
  original Analysis directory.
- **Acceptance criteria:** Schema and policy versions are explicit; stable
  relative references verify; prohibited categories are absent; older readers
  ignore the additional evidence object and still validate the unchanged
  manifest and structured report.
- **Verification method:** Manifest, old-reader, relocation, privacy, and
  integrity tests.
- **Evidence location:** To be filled during implementation.

### DATA-004: Preserve additive version compatibility

- **Statement:** Absence of the publication sidecar must mean valid legacy state,
  while unsupported newer sidecar versions must fail only the question-led lane.
- **Rationale:** New metadata must not corrupt or block unrelated Analysis work.
- **Acceptance criteria:** Missing sidecar creates no file; supported older
  versions migrate only through explicit atomic version steps; newer versions
  remain untouched; legacy Sessions, Charts, publication, packages, and batch
  paths remain available.
- **Verification method:** Version matrix, no-write, migration, and rollback
  tests.
- **Evidence location:** To be filled during implementation.

## API impact

All mutations require the active Analysis, exact target session, expected
source revision, and governing operation's stale-write token. Reads are bounded
and never repair or select a source.

### API-001: Inspect publication sources without mutation

- **Statement:** Provide bounded reads for active source summary, retained source
  history, exact source detail, provenance, freshness, and downstream status.
- **Rationale:** Review and recovery need visibility before mutation.
- **Acceptance criteria:** Summary omits large evidence/history payloads; detail
  is ID-addressed and paginated; stable canonical ordering is used; reads write
  nothing and disclose no absolute path.
- **Verification method:** API schema, pagination, ordering, payload, and no-write
  tests.
- **Evidence location:** To be filled during implementation.

### API-002: Apply a Scope atomically

- **Statement:** Provide one typed stale-safe operation that validates and
  applies an exact Evidence Scope as a new source revision.
- **Rationale:** Multi-call application can leave authority partially changed.
- **Acceptance criteria:** All validation precedes one contained atomic commit;
  success returns new/previous source and downstream state; failure returns a
  stable reason and changes no byte; duplicate request is idempotent.
- **Verification method:** Transaction, failure-injection, concurrency, and API
  contract tests.
- **Evidence location:** To be filled during implementation.

### API-003: Switch the active source atomically

- **Statement:** Provide a separate typed stale-safe operation to select one
  retained source revision.
- **Rationale:** Reversion and comparison must not be conflated with Scope
  application.
- **Acceptance criteria:** It cannot create, delete, refresh, repair, or merge a
  source; expected-pointer mismatch fails; a successful switch records one audit
  event and returns exact effective state.
- **Verification method:** Source-switch, idempotency, stale-write, and audit tests.
- **Evidence location:** To be filled during implementation.

### API-004: Resolve publication only from the active source

- **Statement:** Findings, Story, Preview, Export, read-only consumer, and weekend
  operations must resolve the active source once and pass its exact identity
  through the operation.
- **Rationale:** Re-resolution or hidden fallback during a request creates race
  and authority ambiguity.
- **Acceptance criteria:** Mid-request pointer changes cause a stale-write result;
  response metadata names one source; unavailable source blocks; no endpoint
  unions or substitutes lanes.
- **Verification method:** Concurrency, routing, dependency-spy, and response
  contract tests.
- **Evidence location:** To be filled during implementation.

## UI or UX impact

The existing Analysis shell remains. SPEC-020's stage rail supplies the
investigation stages, and existing publication stages render the effective
source. New controls use concise labels and progressive disclosure rather than
instructional prose.

### UX-001: Keep publication source visible

- **Statement:** Scope through Export must show `Generated charts` or
  `Investigation scope`, short source revision, currentness, and exact next
  action in a consistent location.
- **Rationale:** Reviewers must not infer which evidence boundary is active.
- **Acceptance criteria:** Source remains visible on desktop and narrow layouts;
  status is textual; detail links to exact provenance; no chart, color, or route
  alone communicates mode.
- **Verification method:** Cross-stage component, responsive, and accessibility
  tests.
- **Evidence location:** To be filled during implementation.

### UX-002: Confirm application and switching precisely

- **Statement:** Apply and switch confirmations must show the exact source,
  consequences, downstream state, and retained-history guarantee before the
  single primary action.
- **Rationale:** These operations redirect the publication authority.
- **Acceptance criteria:** Cancel is non-mutating; pending blocks duplicates;
  focus returns to result/error; warnings remain visible; no automatic
  navigation or secondary mutation follows success.
- **Verification method:** Interaction, focus, failure, and API-spy tests.
- **Evidence location:** To be filled during implementation.

### UX-003: Preserve side-by-side legacy access

- **Statement:** In `opt_in`, the existing Sessions, Charts, Playback, legacy
  Scope, and publication history must remain discoverable beside Investigation.
- **Rationale:** Coexistence must be usable, not merely technically recoverable.
- **Acceptance criteria:** Overview is unchanged as the landing view; `Start
  investigation` is explicit; source history includes legacy; no screen labels
  legacy as deprecated or scheduled for removal.
- **Verification method:** Navigation, copy, desktop, tablet, and phone review.
- **Evidence location:** To be filled during implementation.

### UX-004: Expose rollout and disabled state honestly

- **Statement:** When the feature is `off`, hidden authoring must not make a
  retained question-led publication look deleted or current when stale.
- **Rationale:** Rollback should be understandable and recoverable.
- **Acceptance criteria:** Existing question-led state has a bounded read-only
  entry and source/freshness label; prohibited actions state `Feature off` or
  `Desktop action` as applicable; legacy actions remain unchanged.
- **Verification method:** Off/on, state-copy, routing, and responsive tests.
- **Evidence location:** To be filled during implementation.

### UX-005: Preserve mobile publication review without source mutation

- **Statement:** Narrow layouts must retain all previously approved publication
  inspection/review actions while showing source details read-only.
- **Rationale:** SPEC-020 allows mobile publication review but not this new
  authority change.
- **Acceptance criteria:** Apply/switch cannot be invoked through controls,
  deep links, keyboard, or direct API use in mobile mode; provenance remains
  inspectable; Preview/Export equivalence remains usable at 390×844.
- **Verification method:** Mobile action matrix, route, API-spy, and browser tests.
- **Evidence location:** To be filled during implementation.

## Configuration impact

- Add the strict local enum `question_led_analysis = "off" | "opt_in"`.
- The shipped initial default is `opt_in` only after recorded general-opt-in
  approval; verification and pilot environments may override it locally.
- The setting is application configuration and never part of `analysis.json`,
  an Investigation fingerprint, analytical identity, or export content.
- No environment variable, remote flag service, LLM setting, account state,
  date, or usage counter may change publication source or rollout stage.
- Unsupported or unreadable configuration fails closed to `off`, reports the
  error, and performs no workspace write.

## Error handling

- Invalid or stale Scope application changes nothing and identifies the exact
  failing identity, reason, and governing recovery action.
- A source-pointer conflict preserves both actors' work and requires refresh;
  last-write-wins is prohibited.
- A missing/corrupt source or sidecar blocks only the affected question-led lane
  and never triggers legacy fallback or repair.
- A failure while refreshing Findings, rendering Story, previewing, exporting,
  or composing a weekend preserves the last current/historical artifacts and
  marks only the attempted downstream state failed or stale.
- A partial filesystem write is cleaned up or quarantined before the atomic
  pointer changes; a recoverable prior state remains authoritative.
- An unsupported newer sidecar is untouched and read-only; legacy work remains
  available.
- A package integrity or provenance mismatch blocks current export and is shown
  in Preview; it never changes source evidence to make the package pass.
- Disabling the feature during an active operation lets the already admitted
  atomic operation finish or fail as one transaction, then denies new
  investigation mutations.

## Edge cases

- An Analysis has Investigations but no Scope or applied publication source.
- An Analysis has a Scope for a session different from the current report target.
- A Scope becomes stale after confirmation opens but before application commits.
- The same Scope is applied twice or two actors apply different Scopes
  concurrently.
- A selected candidate has no finding provider or returns a non-reportable
  disposition.
- A selected limitation has no valid reader-visible placement.
- A Scope contains only context or limitations and produces zero Findings.
- Candidate evidence has no chart rendering, or one chart renders several
  selected and unselected results.
- Legacy and investigation lanes contain claims with similar wording or matching
  result fingerprints but different context.
- The active source is historical, stale, corrupt, archived, or written by a
  newer schema.
- The feature is turned off while an investigation source is active.
- An older application edits legacy `analysis.json` while a question-led sidecar
  exists; re-enable detects dependent legacy/source changes without adopting
  them silently.
- A moved/copied Analysis retains only relative sidecar and package references.
- A Standard Weekend uses a mix of legacy and investigation lanes across its
  different sessions, then one session switches source.
- A legacy or older-reader package lacks all publication-source metadata.
- Export is requested with selected authored provenance but no annotations, raw
  telemetry, or unselected evidence should leave the workspace.

## Acceptance criteria

1. Exactly one explicit publication source governs each session publication;
   lanes are never mixed or silently substituted.
2. Scope application is separate, confirmed, atomic, current-only, and creates
   no downstream content automatically.
3. Only exact typed `candidate_finding` results reach existing finding providers;
   context and limitations remain qualifying evidence.
4. Human investigation text and categorical evaluation never become claims or
   override reportability, causality, review, freshness, or readiness.
5. Review and downstream histories remain isolated across source modes.
6. Legacy Analyses open without writes and all current workflows remain usable.
7. Overview and explicit opt-in remain the initial entry behavior; no legacy
   retirement, bulk migration, or question-led default exists.
8. Investigation packages are portable, exact, privacy-bounded, and compatible
   with older structured-report readers.
9. Standard Weekend synthesis consumes current accepted session publications
   only and tracks each exact source revision.
10. Rollout cannot advance without complete automated, real-session, legacy,
    weekend, responsive, accessibility, security, failure, and human evidence.
11. Rollback to `off` preserves every record and historical package and performs
    no fallback or source mutation.
12. The complete workflow operates locally with no LLM, API account, remote flag,
    network, or telemetry dependency.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | Two source modes are exact and versioned | Automated | Source schema and invalid-mode suite | TBD | |
| REQ-002 | One source governs every downstream operation | Automated/manual | Source truth table and Workbench review | TBD | |
| REQ-003 | Only confirmed Apply creates an investigation source | Automated/manual | Confirmation, audit, and API-spy suite | TBD | |
| REQ-004 | Only exact current ready Scope is admitted | Automated | Admission and stale-write matrix | TBD | |
| REQ-005 | Apply/switch has no downstream side effect | Automated | Byte-parity, route, and API-spy suite | TBD | |
| REQ-006 | Only candidate typed results enter assessment | Automated | Adapter role and result-parity suite | TBD | |
| REQ-007 | Context cannot promote and limitations cannot disappear | Automated/manual | Role, readiness, and reader rendering suite | TBD | |
| REQ-008 | Human text never becomes an automatic claim | Automated/inspection | Injection, provenance, and dependency scan | TBD | |
| REQ-009 | Existing finding/session policies remain authoritative | Automated/manual | Cross-lane provider and session regression | TBD | |
| REQ-010 | Review is isolated across modes | Automated | Matching-fingerprint review-isolation suite | TBD | |
| REQ-011 | Full freshness chain remains exact | Automated/manual | Layered state machine and next-action review | TBD | |
| REQ-012 | Both lane histories remain inspectable | Automated/manual | Multi-switch history and package suite | TBD | |
| REQ-013 | Source switching is atomic and stale-safe | Automated/manual | Concurrency, confirmation, and idempotency suite | TBD | |
| REQ-014 | Legacy open performs no migration or write | Automated | Legacy hashes and filesystem-write spy | TBD | |
| REQ-015 | Complete legacy workflow remains available | Automated/manual | Full suite, CLI, and navigation regression | TBD | |
| REQ-016 | Overview and explicit Start remain the entry | Automated/manual | Create/open/deep-link interaction suite | TBD | |
| REQ-017 | Source failure never falls back silently | Automated/manual | Failure injection and recovery review | TBD | |
| REQ-018 | Export contains exact bounded provenance | Automated/manual | Package schema, privacy, parity, relocation | TBD | |
| REQ-019 | Preview and Export are equivalent | Automated/manual | Golden/hash tests and browser review | TBD | |
| REQ-020 | Weekend consumes current session publications only | Automated/inspection | Dependency spy and source inventory suite | TBD | |
| REQ-021 | Weekend freshness follows exact source changes | Automated | Cross-session isolation and package suite | TBD | |
| REQ-022 | Rollout stages are human-gated | Automated/manual | Gate validator and recorded verdict | TBD | |
| REQ-023 | Off/on rollback preserves every record | Automated/manual | Round-trip hashes and disabled-state review | TBD | |
| REQ-024 | Retirement, bulk migration, and new default are absent | Automated/inspection | Config, API, route, and dependency scan | TBD | |
| REQ-025 | Existing command/agent contracts remain bounded | Automated/inspection | CLI, contract, request-spy, dependency tests | TBD | |
| REQ-026 | Mobile may review but not apply/switch | Automated/manual | Action matrix and 768×1024/390×844 review | TBD | |
| NFR-001 | Equal authoritative input gives equal output | Automated | Repeated hashes and relocation suite | TBD | |
| NFR-002 | Legacy open regression stays within 10% p95 | Automated | Fixed 30-open benchmark per mode | TBD | |
| NFR-003 | Fixed source-history scale remains responsive | Automated/manual | Component benchmark and browser profile | TBD | |
| NFR-004 | Accessibility and four viewports remain valid | Automated/manual | Accessibility suite and viewport review | TBD | |
| NFR-005 | Rollout evidence is locally reproducible | Automated/inspection | Report reproduction under denied network | TBD | |
| SEC-001 | All paths, IDs, and authored content remain contained/inert | Automated | Security, fuzz, injection, and symlink suite | TBD | |
| SEC-002 | No remote/LLM dependency and export disclosure is exact | Automated/manual | Request/secret spy and package inspection | TBD | |
| DATA-001 | Source revisions are immutable, strict, and linked | Automated | Model, chain, and fingerprint suite | TBD | |
| DATA-002 | Lane state and active pointer are isolated | Automated | Atomicity, alias, corruption, and round-trip suite | TBD | |
| DATA-003 | Optional package provenance is compatible and portable | Automated | Manifest, old-reader, relocation, privacy suite | TBD | |
| DATA-004 | Missing/newer sidecars preserve legacy operation | Automated | Full version and migration matrix | TBD | |
| API-001 | Source reads are bounded and side-effect free | Automated | Schema, pagination, payload, and no-write suite | TBD | |
| API-002 | Scope application is one atomic operation | Automated | Transaction, failure, concurrency, idempotency | TBD | |
| API-003 | Source switching is separate and atomic | Automated | Switch, stale-write, and audit suite | TBD | |
| API-004 | Every request resolves one stable active source | Automated | Mid-request race and response-contract suite | TBD | |
| UX-001 | Source identity stays visible through Export | Automated/manual | Cross-stage, responsive, accessibility review | TBD | |
| UX-002 | Apply/switch confirmations are precise and stable | Automated/manual | Interaction, focus, and failure review | TBD | |
| UX-003 | Legacy and Investigation remain discoverable together | Automated/manual | Navigation/copy review at four viewports | TBD | |
| UX-004 | Off state is read-only, honest, and recoverable | Automated/manual | Off/on state and routing review | TBD | |
| UX-005 | Mobile retains publication review without source mutation | Automated/manual | Mobile action/route/API/browser suite | TBD | |

## Test plan

### Unit and contract tests

- Validate source modes, source-revision chains, semantic fingerprints, active
  pointers, strict sidecar schemas, optional manifest fields, and provenance
  exclusions.
- Exercise the adapter truth table for all three Scope roles, every SPEC-009
  report disposition, no-provider results, selected/unselected material,
  relationships, Evaluations, Hypotheses, Annotations, and required limitations.
- Prove source application, switching, refresh, review, Story, Preview, Export,
  and weekend operations each resolve one exact source and never invoke an LLM.

### Persistence, concurrency, and failure tests

- Start from legacy Analyses with no sidecar, empty/partial sidecars, supported
  older sidecars, unsupported newer sidecars, moved directories, corrupt
  pointers, missing records, symlink escapes, and interrupted atomic writes.
- Race Apply/Apply, Apply/Switch, Switch/Switch, source change/refresh, source
  change/export, and feature disable/active operation using expected revisions.
- Inject failures before record write, before active-pointer commit, after
  staging, during finding refresh, draft rendering, package export, and weekend
  composition; verify the prior authority and packages remain recoverable.

### Legacy and cross-lane regression

- Run the existing Analysis, batch, chart, Race, Qualifying, Practice, report,
  package reader, Preview, Export, read-only contract, and Standard Weekend
  suites with `off` and `opt_in`.
- Compare equal typed results across lanes while proving different scopes do not
  share review, editorial state, or source eligibility.
- Open question-led sidecars with the feature off and legacy Analyses with an
  older compatible reader; verify no rewrite or invented migration.

### Real-session publication acceptance

Use the seven accepted SPEC-019 snapshots without changing their analytical
acceptance meaning:

- 2023 Bahrain Race for the four Race templates and chart-independent candidate
  publication;
- 2024 Bahrain Qualifying for complete comparable qualifying evidence;
- 2022 Austria Qualifying for the unresolved deletion blocker;
- 2021 Belgium Qualifying for wet/interruption/sector-direction qualification;
- 2024 Bahrain FP2 for one valid matched comparison with public-data limits;
- 2023 Netherlands FP2 for interruption/confounding behavior; and
- 2022 Japan FP2 for wet/mixed incompatibility.

For each applicable session, create and apply an exact Scope, refresh Findings,
review, prepare Story, Preview, export, relocate/read the package, switch to
legacy, switch back, and compare authority and output. Unsafe or unavailable
evidence must remain blocked rather than being made publishable to complete the
test.

### Standard Weekend acceptance

- Reuse the SPEC-013 dry, disrupted, and mixed-condition standard-weekend
  fixtures with all-legacy, mixed-lane-across-sessions, and all-applicable-
  investigation source inventories.
- Verify only accepted current session claims enter weekend synthesis, source
  changes stale exact dependent claims, packages remain historical, and no raw
  Investigation or analytical provider is invoked.
- Sprint weekends remain rejected.

### UX, accessibility, security, and performance

- Review Apply, switch, source status, failure, off state, history, provenance,
  Findings, Story, Preview, and Export at 1440×900, 1280×720, 768×1024, and
  390×844 with keyboard and assistive technology.
- Verify the SPEC-020 mobile action matrix, especially direct-route and direct-
  API attempts to apply or switch source.
- Run injection, traversal, symlink, bidi, oversized-content, secret, request-
  spy, denied-network, old-reader, relocation, and package-integrity tests.
- Run the 30-open compatibility benchmark and the fixed 50-source-revision scale
  benchmark on the documented machine/profile.

### Rollout evidence

The verification-to-pilot gate requires all automated checks plus complete
package and browser evidence. The pilot-to-general-opt-in gate additionally
requires a human side-by-side verdict covering at least one safe Race, one
Qualifying, one Practice, one adverse/unavailable session, one mixed-source
standard weekend, rollback, and recovery. Every failure and accepted gap is
recorded; a partial result cannot be presented as a passed gate.

## Rollback plan

- Set `question_led_analysis` to `off`; do not delete code, sidecars, records,
  packages, source pointers, or legacy state as part of operational rollback.
- Keep the last materialized question-led publication and all exports available
  read-only with exact source and freshness labels.
- Preserve legacy Sessions, Charts, Scope, Findings, Story, Preview, Export,
  batch, package-reader, and Standard Weekend behavior.
- Do not activate legacy as a substitute for a failed investigation source.
- Re-enable `opt_in` only after the defect is corrected; validate sidecar
  integrity and ordinary freshness before allowing new mutation or export.
- A later code rollback must retain readers for every sidecar/package schema
  written by the released version or first provide a separately approved,
  lossless, verified compatibility path.

## Open questions

None. A question-led default for new Analyses, bulk migration, legacy
deprecation/retirement, cross-session Investigation Scope, and any future LLM
assistance are explicitly deferred and require separate approval.

## Human decisions required

- [x] Approve two retained publication lanes with exactly one active source per
      session and no mixing or silent fallback.
- [x] Approve the additive `investigations/publication/` sidecar so legacy
      `analysis.json` and older-application behavior remain recoverable.
- [x] Approve separate confirmed `Apply to publication` and source-switch
      actions that never generate or navigate automatically.
- [x] Approve the role mapping: only typed `candidate_finding` results reach
      finding providers; context qualifies; selected limitations must render or
      block; human investigation text never becomes a claim automatically.
- [x] Approve independent review and downstream histories, with no review copy
      from legacy to investigation in the initial release.
- [x] Approve side-by-side legacy visibility, Overview as the default entry, and
      explicit `Start investigation` for existing and new Analyses.
- [x] Approve the local `off | opt_in` rollout setting and initial shipped
      `opt_in` default only after the human-gated rollout evidence passes.
- [x] Approve visible failure with explicit recovery instead of automatic
      fallback to the other publication lane.
- [x] Approve Standard Weekend integration only through current accepted
      session publications, with lane identity recorded per session and no raw
      Investigation access.
- [x] Approve the bounded exported investigation provenance block, including Question
      text and selected review metadata but excluding Annotations, raw telemetry,
      unselected material, prompts, credentials, and LLM content.
- [x] Approve verification, pilot, and general-opt-in gates while deferring
      legacy retirement, bulk migration, and a question-led default.
- [x] Approve targeted SPEC-003, SPEC-004, and SPEC-013 compatibility amendments
      after this specification is approved and before implementation planning.
- [x] Approve SPEC-021 as written and complete the specification programme before
      any implementation plan is drafted.

Recommended decisions: approve every item above. This is the smallest rollout
that makes Investigation Scope useful without overwriting legacy state,
transferring editorial authority, mixing evidence boundaries, or making
rollback destructive.

Approved by Nelson Jeanrenaud in Codex on 2026-09-04, including every
recommended decision above.

## Conflict check

- **SPEC-002:** Existing package Preview, containment, and older-package reading
  remain authoritative. Optional source metadata and provenance extend rather
  than replace the structured package and require compatibility coverage.
- **SPEC-003:** Existing shell, accessibility, responsive behavior, and concise
  copy remain authoritative. The stage rail, source control, disabled state,
  and mobile action boundary need the targeted amendment anticipated by
  SPEC-020 before implementation.
- **SPEC-004:** Existing Analysis, `analysis.json`, Sessions, Charts, save/open,
  Review/Export, batch compatibility, and rollback remain authoritative. A
  targeted amendment must add Investigation navigation and effective
  publication-source resolution while preserving the complete legacy outline
  and unchanged file behavior.
- **SPEC-009:** AMEND-001 remains the legacy chart-scope authority and AMEND-002
  already authorizes explicit reviewed Evidence Scope for question-led
  publication. This specification supplies AMEND-002's migration/application
  boundary without changing finding, review, freshness, or export semantics.
- **SPEC-010 through SPEC-012:** Race, Qualifying, and Practice result,
  reportability, language, publication, and acceptance semantics remain
  unchanged and are verified across both lanes.
- **SPEC-013:** Current AMEND-001 names chart-scoped source publications. A
  targeted amendment is required before implementation so Standard Weekend may
  consume a session's one active accepted publication lane while retaining all
  other weekend rules and never reading raw Investigation state.
- **SPEC-014 through SPEC-020:** Product, records, planning, execution, evidence,
  catalogue, Workbench, mobile, and explicit Scope authority are preserved.
  This specification owns only the downstream application, compatibility, and
  rollout boundary those specs defer.
- No blocking contradiction or supersession is identified in this Draft. The
  three targeted amendments must be approved and recorded before implementation
  planning; until then, current implemented behavior remains authoritative.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-005 | Publication source identity, active selection, Scope application, and stage boundary | Deferred | Source, admission, confirmation, and side-effect suites | Approved |
| REQ-006 through REQ-011 | Scope-role adapter, finding authority, review isolation, and freshness | Deferred | Adapter, provider parity, review, and state-machine suites | Approved |
| REQ-012 through REQ-017 | History, source switching, legacy behavior, entry, and failure | Deferred | Persistence, routing, regression, and failure suites | Approved |
| REQ-018 through REQ-021 | Package provenance, Preview/Export, and Standard Weekend | Deferred | Package, privacy, parity, dependency, and weekend suites | Approved |
| REQ-022 through REQ-026 | Rollout, rollback, retirement deferral, compatibility, and mobile | Deferred | Gate, off/on, scan, contract, and viewport suites | Approved |
| NFR-001 through NFR-005 | Determinism, compatibility latency, scale, accessibility, and local evidence | Deferred | Hash, benchmark, browser, accessibility, and reproduction suites | Approved |
| SEC-001 through SEC-002 | Containment, inert content, local operation, and export privacy | Deferred | Security, fuzz, request, secret, and package suites | Approved |
| DATA-001 through DATA-004 | Source revision, lane state, provenance, and version compatibility | Deferred | Model, isolation, manifest, old-reader, and version suites | Approved |
| API-001 through API-004 | Bounded source reads and atomic source mutations/resolution | Deferred | API, pagination, transaction, concurrency, and routing suites | Approved |
| UX-001 through UX-005 | Source visibility, confirmation, coexistence, off state, and mobile | Deferred | Component, interaction, responsive, and accessibility suites | Approved |

## Implementation notes

No implementation plan or product code is authorized by this approval alone.
The targeted SPEC-003, SPEC-004, and SPEC-013 amendments must be recorded and
the required first implementation slice must satisfy the Definition of Ready
before an implementation plan is drafted.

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
