---
doc_type: spec
spec_id: SPEC-015
title: Investigation Records and Persistence
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - analysis_workspace
  - analysis_persistence
  - investigation_domain
  - investigation_history
  - compatibility_and_migration
affected_interfaces:
  - Analysis directory format
  - local Analysis API
  - Analysis Workbench investigation selector
  - bounded investigation inspection
supersedes: []
superseded_by: SPEC-022
depends_on:
  - SPEC-004
  - SPEC-014
conflicts_with: []
last_verified_at: 2026-09-04
---

# SPEC-015: Investigation Records and Persistence

## Summary

This spec defines the durable analyst-owned records for question-led
investigation inside an existing Analysis. One Analysis may contain multiple
investigations that reuse its sessions and snapshots. Each investigation keeps
immutable, branchable question revisions; revisioned hypotheses and
annotations; explicit assumptions, unknowns, exclusions, and selected scope;
and typed references to later plans, runs, evidence graphs, and publication
promotions. Stable opaque IDs identify user-owned objects, while deterministic
fingerprints identify semantic content and protect concurrent edits. Storage is
an additive `investigations/` sidecar inside the Analysis directory, so legacy
`analysis.json` files remain unchanged, opening old Analyses performs no write,
and disabling the new workflow does not make existing charts or reports
unreadable.

## Context

SPEC-004 owns the durable Analysis directory, `analysis.json`, session
snapshots, charts, presets, review state, and export state. Its current Pydantic
workspace schema rejects unknown fields, and its JSON writes are atomic, but it
has no investigation records, immutable revision history, or generic
concurrency token.

SPEC-014 approves a hybrid workflow in which an investigation is an
analyst-owned context inside Analysis. It requires provenance for question and
interval changes, preservation of alternative and challenging material,
separate planner/executor/evidence authorities, explicit human evidence
promotion, complete no-LLM operation, and backward-compatible adoption.

This specification owns investigation identity, records, lifecycle, revision
history, reference integrity, storage layout, and generic version compatibility.
SPEC-016 owns capability and plan semantics; SPEC-017 owns execution records,
cache identity, and task outcomes; SPEC-018 owns evidence-edge meaning and
evaluation; SPEC-021 owns concrete legacy navigation, feature flags, and
rollout.

## Problem statement

Question-led work cannot be reconstructed reliably from mutable labels, chart
configuration, report prose, or the latest saved UI state. The application
needs to retain exactly which question revision was investigated, which
assumptions and intervals were selected, which alternative hypotheses existed,
and which later authority records were connected to that state.

Adding those records directly to the current `analysis.json` would make older
application versions reject the file and would couple investigation growth to
every existing Analysis save. A parallel top-level project store would instead
duplicate SPEC-004's ownership. The persistence contract must therefore extend
the Analysis directory additively, preserve immutable history, detect stale
writes, and leave planner, executor, evidence, and publication semantics to
their governing specifications.

## Goals

- Allow one Analysis to own multiple investigations over shared sessions and
  snapshots.
- Preserve one focused investigation without making it the only durable one.
- Store bounded measurable question contracts as immutable branchable
  revisions.
- Store analyst-owned hypotheses and annotations with revision history.
- Preserve assumptions, unknowns, exclusions, intervals, and selection origins.
- Use stable identities separately from deterministic semantic fingerprints.
- Link to later authority records without copying or interpreting them.
- Detect concurrent or stale writes before replacing investigation state.
- Add persistence without changing legacy `analysis.json` semantics.
- Preserve missing and broken references rather than cascading deletion.
- Support archive, restore, and reopen while avoiding hard deletion in the
  initial programme.

## Non-goals

- Defining analytical capability descriptors or planner behavior; SPEC-016
  owns them.
- Defining planned-task execution, caching, retry, cancellation, progress, or
  partial failure; SPEC-017 owns them.
- Defining evidence-edge roles, hypothesis dispositions, review semantics,
  freshness propagation, or gap proposals; SPEC-018 owns them.
- Freezing catalogue question templates or F1 provider coverage; SPEC-019 owns
  them.
- Defining detailed investigation UI, mobile behavior, legacy navigation, or
  feature-flag rollout; SPEC-020 and SPEC-021 own them.
- Persisting raw telemetry, duplicating session snapshots, or creating another
  data cache.
- Replacing `Analysis` as the top-level workspace.
- Storing LLM prompts, responses, model choices, budgets, or remote account
  details.
- Hard-deleting investigations, question revisions, hypotheses, annotations,
  or authority references in the initial programme.
- Treating an audit event log as a second source of current state.

## Users or actors

- **Motorsport analyst:** creates, revises, focuses, completes, archives, and
  restores investigations; authors questions, hypotheses, and annotations.
- **Analysis service:** owns contained paths, atomic persistence, schema
  validation, index consistency, and stale-write rejection.
- **Deterministic planner:** reads one exact current question revision and later
  returns a separately governed plan reference.
- **Execution and evidence services:** attach typed authority references without
  rewriting investigation-owned content.
- **Publication service:** later records explicit promotion references while
  retaining its independent review and readiness authority.
- **Bounded read-only consumer:** inspects size-limited investigation summaries
  without mutation authority.

## Authoritative concepts

### Analysis ownership and cardinality

`Analysis` remains the top-level user object and owns its loaded sessions,
snapshots, charts, investigations, reporting, and export state. One Analysis may
contain zero or more investigations so an analyst can reuse the same recorded
session evidence for different questions without duplicating the Analysis or
snapshot cache.

At most one investigation is the current Workbench focus. Focus is navigation
state, not analytical priority or lifecycle: several investigations may remain
`active` while only one is focused.

### Investigation record

An Investigation record owns:

- stable investigation identity, title, lifecycle, creation and update audit;
- the current question revision and complete retained revision graph;
- analyst-owned hypothesis records and their retained revisions;
- analyst annotations and their retained revisions;
- typed references to exact planner, execution, evidence, and promotion
  authority records created under later specifications;
- an append-only audit history of investigation mutations; and
- record revision and deterministic content fingerprints used for integrity and
  concurrency.

The record does not embed source datasets, analytical results, charts, plans,
runs, evidence graphs, report findings, or publication packages.

### Question revision

A Question revision is an immutable statement of one investigative brief. It
contains:

- stable revision identity, revision number, optional parent revision, author,
  creation time, and revision reason;
- analyst-facing question text and requested answer mode;
- target event/session references and intended competitive-session type;
- focal subjects, comparison subjects or set, and requested output use;
- temporal scope or declared intervals, including selection origin;
- explicit assumptions, known unknowns, exclusions, and constraints; and
- optional catalogue-template identity and version without making the template
  the question's authority.

`requested_answer_mode` is one of `factual`, `descriptive`, or `evaluative`.
`unresolved` and `not_identifiable` are possible later outcomes, not requested
answer modes.

Changing any semantic field creates a new revision. The prior revision remains
immutable. A new revision names one parent, so an analyst may reframe from an
earlier revision and create a branch. One `current_question_revision_id`
selects the active branch head. Selecting an older revision for inspection does
not make it current; reverting creates a new revision derived from it.

### Scope selection provenance

Every session, subject, comparator, interval, exclusion, assumption, and
constraint records one origin:

- `analyst` — explicitly supplied or confirmed by the human;
- `catalogue_default` — proposed by a versioned question template and accepted
  by the analyst; or
- `deterministic_derivation` — calculated from declared source evidence under a
  versioned rule.

No planner, UI, or provider may persist an unconfirmed catalogue default as an
analyst choice. Derived selections retain their rule ID, rule version, and
source fingerprints. LLM origin is not part of this programme.

### Hypothesis and annotation ownership

A Hypothesis is an analyst-owned provisional proposition associated with one or
more exact question revisions. It has stable identity, retained immutable text
revisions, and lifecycle `active` or `retired`. This spec does not give a
hypothesis an evidence disposition, confidence score, or truth state; SPEC-018
owns evaluation.

An Annotation is human-authored context attached to an investigation, question
revision, hypothesis, scope selection, or later authority reference. It is not
evidence and cannot change a measurement or review status. Editing annotation
text creates a retained revision. Removing it from the current view archives
the annotation instead of deleting history.

### Lifecycle and audit

Investigation lifecycle is `draft`, `active`, `completed`, or `archived`:

- `draft` may lack a plan-ready current question;
- `active` has a current question eligible for downstream validation;
- `completed` records a human stop decision but remains inspectable and may be
  explicitly reopened as `active`; and
- `archived` is read-only and hidden from the default list until restored.

Lifecycle changes, focus changes, question revisions, hypothesis revisions,
annotation revisions, and authority-reference attachment or detachment append
an audit entry. The Investigation record is authoritative for current state;
the audit list explains how it changed and is not replayed as an event-sourced
state store.

### Identity, revision, and fingerprint

Human-owned Investigation, Question revision, Hypothesis, Annotation, and audit
event IDs are opaque stable identifiers assigned once. They are not derived
from mutable names, text, ordering, filesystem paths, or timestamps.

Each Investigation record has an integer `record_revision` increased by one on
every successful mutation and a deterministic `record_fingerprint` over its
complete persisted semantic and audit content. Each question revision also has
a `question_fingerprint` over the fields that can affect planning. Timestamps,
display paths, formatting, and record-revision counters do not enter the
question semantic fingerprint.

Downstream plans, runs, evidence, and promotions reference exact IDs, schema or
policy versions, and semantic fingerprints. Updating an object never reuses an
old fingerprint for changed meaning.

### Additive Analysis-directory storage

Legacy `analysis.json` remains unchanged by this specification. Investigation
state is stored below the existing Analysis root:

```text
<analysis-root>/
  analysis.json
  investigations/
    index.json
    <investigation-id>/
      investigation.json
```

`investigations/index.json` contains its schema version, the owning
`analysis_id`, an index revision and fingerprint, the optional focused
investigation ID, and entries containing each Investigation ID, contained
relative record path, record schema version, record revision, and record
fingerprint. It does not duplicate question text, hypotheses, annotations, or
later authority content.

Each `investigation.json` contains one versioned Investigation record. Later
specifications may add contained files beneath the same Investigation directory
but may not copy their authority into `investigation.json`.

An Analysis with no `investigations/index.json` is a valid legacy Analysis with
zero investigations. Opening it performs no migration and writes no new file.
The sidecar is created only by an explicit Create Investigation operation.

### Consistency and recovery

Every JSON file uses deterministic UTF-8 serialization and atomic replacement
within its destination directory. Investigation creation writes and validates
the contained record before atomically adding its index entry. A record found
without an index entry is a recoverable orphan and is never adopted, deleted,
or made current silently. An index entry whose file is missing or whose stored
fingerprint disagrees is an explicit integrity error.

Archive and restore update the record before its index metadata. If the second
write fails, reconciliation reports the mismatch and offers a deterministic
repair that requires analyst confirmation. Recovery never selects between two
different semantic versions by timestamp alone.

## Functional requirements

### REQ-001: Store multiple investigations inside one Analysis

- **Statement:** One existing Analysis must own zero or more separately
  identified investigations that reuse its sessions and snapshots without
  copying them.
- **Rationale:** Analysts need to pursue distinct questions over the same event
  evidence without duplicating the durable workspace or cache.
- **Acceptance criteria:** Creating two investigations yields two independent
  records under one Analysis root; both reference existing Analysis session
  identities; deleting or copying session data is not part of creation.
- **Verification method:** Persistence and workspace integration tests.
- **Evidence location:** To be filled during implementation.

### REQ-002: Maintain one focused investigation

- **Statement:** The investigation index must store zero or one focused
  investigation ID independently of Investigation lifecycle.
- **Rationale:** Workbench navigation needs a current context without making
  other active investigations unavailable or lower authority.
- **Acceptance criteria:** Focus can switch among non-archived investigations;
  it survives reopen; archiving the focused investigation clears focus or
  requires another explicit selection; focus never changes evidence or review
  state.
- **Verification method:** Index model and focus-transition tests.
- **Evidence location:** To be filled during implementation.

### REQ-003: Persist immutable branchable question revisions

- **Statement:** Every semantic change to a question brief must create an
  immutable revision with one optional parent, while the Investigation stores
  one explicit current revision.
- **Rationale:** Plans and evidence must remain attributable to the exact brief
  that produced them, including reframing from earlier work.
- **Acceptance criteria:** Editing cannot mutate a referenced revision; branches
  may share a parent; switching inspection does not change current state;
  reverting produces a new child revision; every revision number is unique
  within the Investigation.
- **Verification method:** Revision-graph, immutability, branch, and revert
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-004: Persist the complete bounded question contract

- **Statement:** A Question revision must store requested answer mode, exact
  session/event scope, subjects and comparison set, temporal scope, intended
  use, assumptions, unknowns, exclusions, constraints, and each selection's
  origin.
- **Rationale:** Question text alone cannot reproduce or audit an F1 comparison.
- **Acceptance criteria:** Missing fields required by the selected catalogue
  template remain explicit; no subject, comparator, interval, exclusion, or
  assumption is inferred without a recorded origin and required confirmation;
  references resolve to the owning Analysis.
- **Verification method:** Model validation and representative Race,
  Qualifying, and Practice question fixtures.
- **Evidence location:** To be filled during implementation.

### REQ-005: Distinguish requested mode from analytical outcome

- **Statement:** Question persistence must distinguish the requested answer mode
  `factual`, `descriptive`, or `evaluative` from later outcomes such as
  unresolved or not identifiable.
- **Rationale:** An analyst may request evaluation even when available evidence
  cannot support a conclusion.
- **Acceptance criteria:** Question records contain no precomputed truth,
  support, confidence, or availability disposition; outcome references are
  owned by later evidence records.
- **Verification method:** Schema inspection and invalid-state tests.
- **Evidence location:** To be filled during implementation.

### REQ-006: Preserve scope-selection origin

- **Statement:** Every stored selection must distinguish analyst choice,
  accepted catalogue default, and deterministic derivation with its governing
  provenance.
- **Rationale:** Silent default or interval substitution creates confirmation
  bias and prevents reproducibility.
- **Acceptance criteria:** Unconfirmed defaults cannot appear as analyst-owned;
  derived selections include rule ID, version, and source fingerprints; changing
  origin or value creates a new question revision.
- **Verification method:** Selection-origin and question-revision tests.
- **Evidence location:** To be filled during implementation.

### REQ-007: Persist analyst-owned hypotheses without evaluation

- **Statement:** An Investigation must store stable Hypothesis identities,
  immutable text revisions, linked question revisions, and active or retired
  lifecycle without storing an evidence verdict under this contract.
- **Rationale:** Candidate explanations need durable authorship and history but
  must not impersonate analytical results or SPEC-018 evaluation.
- **Acceptance criteria:** Creating, revising, retiring, and restoring a
  Hypothesis preserves all prior revisions; a planner or provider cannot author
  one; no score, support state, or result value is embedded.
- **Verification method:** Hypothesis lifecycle, ownership, and schema tests.
- **Evidence location:** To be filled during implementation.

### REQ-008: Persist revisioned human annotations separately from evidence

- **Statement:** Human annotations must be attachable to typed Investigation
  targets, retain immutable text revisions, and remain explicitly distinct from
  evidence and editorial review.
- **Rationale:** Analyst context is useful but cannot become measurement or
  proof through persistence.
- **Acceptance criteria:** Each annotation records author, target kind and ID,
  revision history, and active or archived status; invalid targets are rejected;
  annotation text cannot alter result, evaluation, promotion, or review state.
- **Verification method:** Annotation target, revision, and authority-boundary
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-009: Attach typed references without copying authority

- **Statement:** An Investigation record must attach and detach typed references
  to exact plan, run, evidence, and promotion records without embedding or
  reinterpreting their content.
- **Rationale:** Investigation history needs navigation and traceability while
  later specifications retain semantic ownership.
- **Acceptance criteria:** Each reference records authority kind, stable ID,
  schema or policy version, semantic fingerprint, owning question revision, and
  contained relative path where applicable; detachment preserves an audit event
  and does not delete the target record.
- **Verification method:** Reference-schema and referential-integrity tests.
- **Evidence location:** To be filled during implementation.

### REQ-010: Preserve broken references explicitly

- **Statement:** Removing or changing an Analysis session, chart, or later
  authority record must not silently delete or retarget Investigation references.
- **Rationale:** Cascading deletion would erase why prior plans, evidence, or
  conclusions became unavailable.
- **Acceptance criteria:** Missing targets remain stored with a deterministic
  integrity reason; affected downstream freshness is handled by its owning
  spec; destructive Analysis operations warn about dependent investigations;
  no nearest or same-name target is substituted.
- **Verification method:** Session/chart removal, missing-target, and reopen
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-011: Use explicit investigation lifecycle

- **Statement:** Investigation lifecycle must be limited to `draft`, `active`,
  `completed`, and `archived`, with human-authorized transitions and retained
  history.
- **Rationale:** Lifecycle should describe analyst work state without conflating
  task execution, evidence evaluation, or publication readiness.
- **Acceptance criteria:** Only declared transitions succeed; completed may be
  explicitly reopened; archived is read-only until restored; execution or
  publication status cannot change Investigation lifecycle automatically.
- **Verification method:** Lifecycle truth-table and authorization tests.
- **Evidence location:** To be filled during implementation.

### REQ-012: Append bounded audit entries for every mutation

- **Statement:** Every successful Investigation-owned mutation must append an
  immutable audit entry containing event ID, event kind, actor, timestamp,
  affected object identity, and before/after record fingerprints.
- **Rationale:** Current state needs an inspectable history without relying on
  prose notes or filesystem timestamps.
- **Acceptance criteria:** Failed or rejected writes do not create success
  events; audit events cannot be edited; pagination keeps inspection bounded;
  current state remains stored directly and is not reconstructed by replay.
- **Verification method:** Mutation, failure, audit-integrity, and pagination
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-013: Reject stale investigation writes

- **Statement:** Every Investigation and index mutation must require the
  caller's expected record or index revision and fingerprint and must reject a
  mismatch without writing.
- **Rationale:** Multiple UI tabs, long operations, or agent inspection can
  otherwise overwrite newer human work.
- **Acceptance criteria:** A current write increments the revision exactly once
  and produces the canonical fingerprint; a stale write returns current
  identity and a refresh action; no last-write-wins fallback exists.
- **Verification method:** Concurrency, stale-write, and atomicity tests.
- **Evidence location:** To be filled during implementation.

### REQ-014: Create the sidecar only through explicit user action

- **Statement:** Opening an Analysis without investigation storage must treat it
  as a valid zero-investigation legacy Analysis and must not create, migrate, or
  rewrite files until the user explicitly creates an Investigation.
- **Rationale:** Read operations and application upgrades must not mutate
  user-owned legacy work.
- **Acceptance criteria:** Open, inspect, preview, and export preserve byte-
  equivalent legacy `analysis.json`; Create Investigation writes the validated
  sidecar without changing existing session, chart, report, or export content.
- **Verification method:** Legacy fixture, no-write-on-open, and explicit-create
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-015: Archive instead of hard-delete

- **Statement:** The initial programme must archive and restore Investigations,
  Hypotheses, and Annotations and must not expose a hard-delete operation for
  their persisted history.
- **Rationale:** Evidence governance and question revision history are difficult
  to recover after deletion and may remain referenced by later records.
- **Acceptance criteria:** Archive hides items from default active lists but
  retains identity, revisions, references, and audit; restore returns the same
  identity; filesystem records are not removed.
- **Verification method:** Archive/restore, list-filter, and filesystem tests.
- **Evidence location:** To be filled during implementation.

### REQ-016: Reconcile partial multi-file writes safely

- **Statement:** Index and record persistence must detect and expose orphan,
  missing, revision-mismatched, and fingerprint-mismatched records and must not
  repair them silently.
- **Rationale:** Atomic replacement protects one file but cannot make a
  multi-file update transactional by itself.
- **Acceptance criteria:** Creation writes the valid record before its index
  entry; mismatches block mutation; deterministic repair choices are previewed
  and require analyst confirmation; recovery never deletes a candidate or
  selects one solely by modification time.
- **Verification method:** Fault-injection and recovery tests for failure after
  each write boundary.
- **Evidence location:** To be filled during implementation.

## Non-functional requirements

### NFR-001: Deterministic semantic serialization

- **Statement:** Investigation JSON and semantic fingerprints must use
  deterministic UTF-8 serialization, stable key ordering, canonical numeric
  representation, and explicit schema versions.
- **Rationale:** Fingerprints, stale-write checks, and later plan reuse require
  stable semantic identity.
- **Acceptance criteria:** Equivalent records created in different operation
  orders produce the same semantic fingerprints; timestamps, path separators,
  formatting whitespace, and index ordering do not change question fingerprints;
  non-finite numbers are rejected.
- **Verification method:** Canonical serialization and cross-platform fixture
  tests.
- **Evidence location:** To be filled during implementation.

### NFR-002: Additive backward compatibility

- **Statement:** Investigation persistence must remain additive to the existing
  Analysis directory and must not require changing `analysis.json` to open or
  preserve legacy work.
- **Rationale:** Current workspace models reject unknown fields, and rollback
  must leave charts and publication state usable.
- **Acceptance criteria:** Existing applications that ignore the contained
  `investigations/` directory can still read unchanged `analysis.json`; moving
  or copying the whole Analysis retains relative references; unknown sidecar
  versions fail locally without corrupting legacy state.
- **Verification method:** Legacy-version compatibility, relocation, and
  unknown-version tests.
- **Evidence location:** To be filled during implementation.

### NFR-003: Bounded persistence and inspection

- **Statement:** Investigation summaries, audit inspection, and authority
  reference lists must support deterministic pagination and must not embed raw
  datasets or unbounded later-authority payloads.
- **Rationale:** Long investigations should not make basic Analysis open or
  bounded agent inspection scale with raw telemetry or complete execution logs.
- **Acceptance criteria:** Index open does not load raw snapshots, plans, runs,
  or evidence graphs; list and audit APIs accept enforced limits and stable
  cursors; payload-size tests cover many investigations and revisions.
- **Verification method:** Scale, payload-bound, and dependency-spy tests.
- **Evidence location:** To be filled during implementation.

### NFR-004: Atomic contained writes

- **Statement:** Every investigation-sidecar write must validate before atomic
  replacement and remain contained beneath the owning Analysis root.
- **Rationale:** Partial JSON and path escape can corrupt or expose local work.
- **Acceptance criteria:** Interrupted writes leave the last valid file or a
  recoverable unindexed record; absolute paths, traversal, symlink escape, and
  cross-Analysis references are rejected; temporary files are cleaned safely.
- **Verification method:** Fault-injection, containment, and platform-path
  tests.
- **Evidence location:** To be filled during implementation.

## Security and privacy considerations

### SEC-001: Treat authored investigation content as local untrusted data

- **Statement:** Question, hypothesis, annotation, title, and revision-reason
  text must remain local, be size-limited, and be rendered and serialized as
  data rather than executable markup, paths, or instructions.
- **Rationale:** Human-authored content may contain private analysis, unsafe
  markup, or strings resembling file paths and commands.
- **Acceptance criteria:** No investigation operation transmits content or
  requires credentials; rendering escapes unsafe content; text cannot choose a
  persistence path; field and total-record bounds are enforced with explicit
  errors.
- **Verification method:** Injection, size-bound, path, and network-dependency
  tests.
- **Evidence location:** To be filled during implementation.

### SEC-002: Enforce cross-record ownership

- **Statement:** Every Investigation index, record, and contained authority
  reference must prove ownership by the current Analysis and remain beneath its
  resolved root.
- **Rationale:** Stable IDs alone must not permit reading or mutating another
  local Analysis.
- **Acceptance criteria:** Mismatched `analysis_id`, external relative paths,
  traversal, absolute paths, and symlink escapes fail validation; mutation APIs
  resolve ownership server-side rather than trusting client paths.
- **Verification method:** Ownership and path-containment tests.
- **Evidence location:** To be filled during implementation.

## Data model impact

### DATA-001: Add InvestigationIndex

- **Statement:** Add a versioned `InvestigationIndex` containing owning
  Analysis ID, index revision, index fingerprint, optional focused
  Investigation ID, and contained entries for each Investigation record.
- **Rationale:** Analysis needs discovery and focus without embedding the full
  investigation domain in `analysis.json`.
- **Acceptance criteria:** Entry identity, relative path, record schema version,
  revision, and fingerprint match the referenced record; duplicate IDs/paths and
  a focused missing or archived record are rejected.
- **Verification method:** Model validation and index consistency tests.
- **Evidence location:** To be filled during implementation.

### DATA-002: Add InvestigationRecord

- **Statement:** Add a versioned `InvestigationRecord` containing identity,
  ownership, title, lifecycle, current question revision, retained questions,
  hypotheses, annotations, authority references, audit entries, record
  revision, and record fingerprint.
- **Rationale:** Current investigation state needs one durable authority with
  explicit links and retained history.
- **Acceptance criteria:** Referential integrity is complete within the record;
  current IDs resolve; archived objects cannot become current implicitly;
  embedded later-authority payloads are rejected.
- **Verification method:** Schema, referential-integrity, and round-trip tests.
- **Evidence location:** To be filled during implementation.

### DATA-003: Add immutable QuestionRevision and scope records

- **Statement:** Add a versioned immutable `QuestionRevision` and typed scope
  selections carrying the complete contract and selection provenance defined
  in this spec.
- **Rationale:** Text plus latest UI state cannot reproduce plan inputs.
- **Acceptance criteria:** Parent graphs are acyclic and contained; revision
  numbers and IDs are unique; session and subject references validate against
  the Analysis; question fingerprints cover every planning-semantic field.
- **Verification method:** Graph, model, provenance, and fingerprint tests.
- **Evidence location:** To be filled during implementation.

### DATA-004: Add revisioned Hypothesis and Annotation records

- **Statement:** Add stable Hypothesis and Annotation records whose text edits
  append immutable revisions and whose current lifecycle is explicit.
- **Rationale:** Analyst reasoning and context must remain attributable without
  becoming evidence or measurement.
- **Acceptance criteria:** Revision graphs are contained and acyclic; target
  references resolve; no evidence disposition, report review, or measurement
  field is accepted by these schemas.
- **Verification method:** Model validation and authority-boundary tests.
- **Evidence location:** To be filled during implementation.

### DATA-005: Add typed AuthorityReference

- **Statement:** Add a versioned `AuthorityReference` for plan, run, evidence,
  and promotion records containing authority kind, record ID, governing
  version, semantic fingerprint, owning question revision, relative path where
  applicable, attachment state, and integrity status.
- **Rationale:** Investigation state must navigate to later records without
  copying their content or deciding their semantics.
- **Acceptance criteria:** Unsupported authority kinds, absolute/external paths,
  duplicate active references, fingerprint mismatch, and missing question
  ownership are rejected or exposed as explicit integrity states as applicable.
- **Verification method:** Reference-schema and cross-file integrity tests.
- **Evidence location:** To be filled during implementation.

### DATA-006: Add append-only InvestigationAuditEntry

- **Statement:** Add a versioned immutable audit entry with stable ID, event
  kind, actor kind and ID, timestamp, target identity, before and after record
  fingerprints, and bounded reason metadata.
- **Rationale:** Persistence changes need durable authorship and chronology.
- **Acceptance criteria:** Events validate against the resulting record revision;
  arbitrary payloads and raw authority content are rejected; event order is
  deterministic by record revision and stable ID, not timestamp alone.
- **Verification method:** Audit model, tamper, and ordering tests.
- **Evidence location:** To be filled during implementation.

## API impact

### API-001: Add typed investigation lifecycle operations

- **Statement:** The local Analysis API must support list, inspect, create,
  focus, revise question, select current revision, create/revise/retire
  Hypothesis, create/revise/archive Annotation, complete/reopen, archive/restore,
  and bounded audit inspection operations.
- **Rationale:** The Workbench and bounded consumers need explicit operations
  rather than replacement of a raw JSON document.
- **Acceptance criteria:** Mutations accept stable object IDs plus expected
  revision/fingerprint; responses return updated identities and next safe
  action; no operation executes a plan, evaluates evidence, promotes
  publication scope, or hard-deletes state.
- **Verification method:** API model and lifecycle tests.
- **Evidence location:** To be filled during implementation.

### API-002: Separate reference attachment from authority mutation

- **Statement:** Later services must attach or detach an AuthorityReference
  through a narrow stale-safe operation and must mutate the referenced plan,
  run, evidence, or promotion through its own governing API.
- **Rationale:** One generic update endpoint would allow persistence to bypass
  planner, execution, evidence, or publication authority.
- **Acceptance criteria:** Reference attachment validates ownership, version,
  fingerprint, and question revision; it cannot submit embedded authority
  content or change target status; detachment creates audit without deleting the
  target.
- **Verification method:** Contract, authorization-boundary, and stale-write
  tests.
- **Evidence location:** To be filled during implementation.

### API-003: Provide bounded read-only summaries

- **Statement:** Read-only consumers must be able to list Investigation
  identities, lifecycle, current question summary, integrity, and available
  authority-reference counts through deterministic bounded responses.
- **Rationale:** Inspection should be useful without returning complete private
  reasoning, raw telemetry, or unbounded audit history.
- **Acceptance criteria:** Default responses omit full Hypothesis/Annotation
  history and external authority payloads; requested detail is identifier-based,
  paginated, size-limited, and non-mutating.
- **Verification method:** Bounded-contract and payload-size tests.
- **Evidence location:** To be filled during implementation.

## UI or UX impact

### UX-001: Make Investigation selection explicit

- **Statement:** The desktop Workbench must let the analyst create, identify,
  focus, complete, archive, restore, and reopen Investigations without
  presenting focus as priority or publication readiness.
- **Rationale:** Multiple questions can coexist over one Analysis and need clear
  durable boundaries.
- **Acceptance criteria:** Investigation title, lifecycle, current question
  summary, integrity state, and unsaved/stale-write conflict are distinguishable;
  archived items are hidden by default but recoverable; no Investigation is
  selected implicitly on creation/open when several are available.
- **Verification method:** Component, interaction, keyboard, and browser tests
  under SPEC-020.
- **Evidence location:** To be filled during implementation.

### UX-002: Make revision and origin visible

- **Statement:** The Workbench must expose the current question revision,
  parent/revision history, and origin of material scopes, intervals, defaults,
  and derivations before planning.
- **Rationale:** Analysts must be able to recognize reframing and hidden default
  risk before calculations run.
- **Acceptance criteria:** Reframe and branch actions describe that prior work
  remains attached to its original revision; unconfirmed defaults remain visibly
  proposed; viewing an older revision cannot silently make it current.
- **Verification method:** UX state and analyst workflow tests under SPEC-020.
- **Evidence location:** To be filled during implementation.

### UX-003: Surface persistence conflicts without destructive recovery

- **Statement:** Stale writes, broken references, missing records, or orphan
  files must produce a concise conflict state with inspect, refresh, and safe
  repair choices rather than silent overwrite or deletion.
- **Rationale:** Recovery is an analyst decision when two persisted versions may
  represent different investigative intent.
- **Acceptance criteria:** The UI preserves the user's unsaved draft separately,
  identifies the current persisted revision, previews any repair, and requires
  confirmation before changing index membership or focus.
- **Verification method:** Fault-injection and conflict-resolution UX tests.
- **Evidence location:** To be filled during implementation.

## Configuration impact

No new global configuration is required. Investigation storage is contained in
the Analysis directory and uses fixed versioned filenames. Feature flags and
legacy navigation defaults belong to SPEC-021. Limits for text, page size, and
record size must be safe built-in policy values rather than user-authored paths
or executable configuration; exact limits are selected during implementation
planning and verified against the NFRs.

## Error handling

- A missing `investigations/index.json` means zero investigations, not error.
- An unsupported newer index or record schema opens legacy Analysis state but
  blocks investigation mutation with a version-specific reason.
- A malformed sidecar never causes `analysis.json` or existing report state to
  be rewritten.
- A stale expected revision/fingerprint rejects the mutation without writing
  and returns the current identity required to refresh.
- An orphan, missing record, path mismatch, ownership mismatch, or fingerprint
  mismatch is an explicit integrity state and is never repaired automatically.
- Invalid Question revision graphs, unresolved current IDs, duplicate stable
  IDs, and cross-Analysis references fail validation.
- Missing session or chart targets remain visible as broken references with no
  name-based substitution.
- A failed index update after a valid record write leaves a recoverable orphan.
- A failed record update leaves the prior atomic file current.
- Archived Investigations reject mutation until restored.

## Edge cases

- An Analysis contains no investigations and is opened by new and old code.
- Several active investigations reference the same session snapshot.
- A question branches from a non-current historical revision.
- A revert is requested after plans and evidence exist for newer revisions.
- Two tabs revise the same question from the same expected record revision.
- A user renames an Investigation after external records reference it.
- A session or chart referenced by historical work is removed from Analysis.
- A record write succeeds and the following index write fails.
- An index entry exists but its record is missing or moved.
- A sidecar was created by a newer unsupported schema version.
- The Analysis directory is copied or moved to a different absolute path.
- An archived Investigation remains referenced by a current publication.
- An annotation contains Markdown, HTML, path-like text, or command-like text.
- Thousands of audit entries and revisions require bounded inspection.

## Acceptance criteria

SPEC-015 is satisfied when:

1. One Analysis can contain multiple independently identified Investigations
   and one explicit focus without copying session data.
2. Questions, hypotheses, annotations, lifecycle, and audit history satisfy the
   immutable revision and ownership contracts.
3. Every planning-relevant selection retains source and confirmation provenance.
4. Stable IDs remain separate from deterministic semantic fingerprints.
5. Later authority records are linked by typed exact references and never
   embedded or reinterpreted.
6. Stale writes and multi-file inconsistencies are detected before overwrite.
7. Legacy `analysis.json` remains unchanged and no sidecar is written on open.
8. Archive/restore preserves all history and no initial hard-delete path exists.
9. Persistence remains local, contained, atomic per file, bounded, relocatable,
   and schema-versioned.
10. Repository governance, specification, and drift validators pass.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | Multiple investigations reuse one Analysis and its sessions | Automated | Workspace persistence tests | `tests/test_investigation_persistence.py` | |
| REQ-002 | Zero or one focus survives reopen without changing lifecycle | Automated | Index/focus tests | `tests/test_investigation_persistence.py` | |
| REQ-003 | Question revisions are immutable, branchable, and revert by new revision | Automated | Revision-graph tests | `tests/test_investigation_persistence.py` | |
| REQ-004 | Complete bounded question contract and origins persist | Automated | Race/Qualifying/Practice model fixtures | `tests/test_investigation_models.py`; `tests/test_investigation_persistence.py` | |
| REQ-005 | Requested answer mode is not an analytical outcome | Automated/inspection | Invalid-state and schema tests | `tests/test_investigation_models.py` | |
| REQ-006 | Analyst/default/derived origins remain explicit | Automated | Selection-provenance tests | `tests/test_investigation_models.py` | |
| REQ-007 | Hypotheses retain revisions without evaluation fields | Automated | Hypothesis lifecycle and schema tests | `tests/test_investigation_persistence.py` | |
| REQ-008 | Annotations are revisioned human context, not evidence | Automated | Annotation authority tests | `tests/test_investigation_persistence.py` | |
| REQ-009 | Typed references link without embedding later authority | Automated | Reference and integrity tests | `tests/test_investigation_persistence.py` | |
| REQ-010 | Broken dependencies remain explicit without cascade or retarget | Automated | Removal and missing-target tests | `tests/test_investigation_persistence.py`; `tests/test_analysis_workspace.py` | |
| REQ-011 | Draft/active/completed/archived lifecycle is human-controlled | Automated | Lifecycle truth table | `tests/test_investigation_persistence.py`; `tests/test_investigation_api.py` | |
| REQ-012 | Every successful mutation appends bounded immutable audit | Automated | Audit mutation/pagination tests | `tests/test_investigation_persistence.py`; `tests/test_investigation_api.py` | |
| REQ-013 | Revision/fingerprint mismatch rejects every stale write | Automated | Concurrency tests | `tests/test_investigation_persistence.py`; `tests/test_investigation_api.py` | |
| REQ-014 | Legacy open is read-only; explicit create adds sidecar | Automated | Byte-equivalence legacy fixture | `tests/test_investigation_persistence.py` | |
| REQ-015 | Archive/restore retains identity and filesystem history | Automated | Archive/restore tests | `tests/test_investigation_persistence.py` | |
| REQ-016 | Partial writes are detected and repaired only with confirmation | Automated/manual | Fault-injection/recovery tests | `tests/test_investigation_persistence.py` | |
| NFR-001 | Serialization and fingerprints are deterministic | Automated | Canonical cross-platform fixtures | `tests/test_investigation_models.py`; `tests/test_investigation_persistence.py` | |
| NFR-002 | Sidecar is additive and legacy analysis remains readable | Automated | Old/new version and relocation tests | `tests/test_investigation_persistence.py` | |
| NFR-003 | Index, lists, audit, and inspection stay bounded | Automated | Scale and payload tests | `tests/test_investigation_persistence.py`; `tests/test_investigation_api.py` | |
| NFR-004 | Writes are validated, atomic per file, and contained | Automated | Fault/path-containment tests | `tests/test_investigation_persistence.py` | |
| SEC-001 | Authored content remains local, bounded, and inert | Automated/inspection | Injection, size, and network tests | `tests/test_investigation_models.py`; `tests/test_dependency_boundaries.py` | |
| SEC-002 | Cross-record ownership and root containment are enforced | Automated | Ownership/traversal/symlink tests | `tests/test_investigation_persistence.py` | |
| DATA-001 | InvestigationIndex validates ownership and record identities | Automated | Index model tests | `tests/test_investigation_persistence.py` | |
| DATA-002 | InvestigationRecord owns current state and retained history | Automated | Round-trip/referential-integrity tests | `tests/test_investigation_persistence.py` | |
| DATA-003 | QuestionRevision graph and semantic fingerprint are valid | Automated | Graph/fingerprint tests | `tests/test_investigation_models.py`; `tests/test_investigation_persistence.py` | |
| DATA-004 | Hypothesis and Annotation revisions reject authority leakage | Automated | Schema-boundary tests | `tests/test_investigation_persistence.py` | |
| DATA-005 | AuthorityReference is typed, contained, and exact | Automated | Reference model tests | `tests/test_investigation_persistence.py` | |
| DATA-006 | Audit entries are immutable and deterministically ordered | Automated | Audit/tamper tests | `tests/test_investigation_persistence.py` | |
| API-001 | Explicit investigation lifecycle operations are stale-safe | Automated | Local API tests | `tests/test_investigation_api.py`; `tests/test_investigation_persistence.py` | |
| API-002 | Reference attachment cannot mutate target authority | Automated | API boundary tests | `tests/test_investigation_persistence.py`; `tests/test_investigation_api.py` | |
| API-003 | Read-only summaries are bounded and non-mutating | Automated | Contract/payload tests | `tests/test_investigation_api.py` | |
| UX-001 | Investigation focus/lifecycle is explicit and accessible | Manual/automated | SPEC-020 browser/component tests | TBD | |
| UX-002 | Question revision and origin are visible before planning | Manual/automated | SPEC-020 workflow tests | TBD | |
| UX-003 | Conflicts preserve drafts and require safe repair choice | Manual/automated | Fault-recovery UX tests | TBD | |

## Test plan

Implementation verification must include:

- model validation and round-trip tests for every new record;
- deterministic ID/fingerprint separation and canonical serialization fixtures;
- immutable linear and branched question revisions, revert, and current-head
  behavior;
- Hypothesis and Annotation revision, archive, restore, and authority-boundary
  tests;
- Analysis ownership, contained relative paths, relocation, traversal, and
  symlink cases;
- zero, one, and many Investigation index fixtures;
- byte-equivalent legacy `analysis.json` before and after read operations;
- stale writes from two clients and concurrent index/record changes;
- fault injection before and after each atomic record/index replacement;
- orphan, missing, mismatch, unsupported-version, and deterministic repair
  cases;
- broken session/chart references with no cascading deletion or retargeting;
- bounded list, audit, and inspection scale tests;
- injection, record-size, and no-network dependency checks;
- full SPEC-004 Analysis and SPEC-009 through SPEC-014 regression checks;
- governance, specification, and drift validation.

## Rollback plan

The additive `investigations/` sidecar is ignored by legacy behavior and does
not alter `analysis.json`. Disabling the question-led feature therefore returns
the product to its existing Analysis, chart, report, Preview, and Export paths
without deleting or rewriting Investigation files. Re-enabling the feature
reopens the same validated sidecar.

If persistence implementation is rolled back, keep every sidecar in place and
read-only. Do not remove directories, downgrade schemas in place, or copy
question content into notes or report prose. An incompatible newer sidecar must
remain inspectable as unsupported metadata and must never block legacy Analysis
open.

## Open questions

None. Planner, execution, evidence, catalogue, detailed UX, and rollout choices
are explicitly deferred to their governing specifications.

## Human decisions required

- [x] Approve multiple Investigations per Analysis with zero or one focused
      Investigation, rather than one Investigation per Analysis.
- [x] Approve additive `investigations/index.json` plus one
      `investigations/<id>/investigation.json` sidecar per Investigation, leaving
      legacy `analysis.json` unchanged.
- [x] Approve immutable, single-parent, branchable Question revisions with one
      current branch head and revert-by-new-revision behavior.
- [x] Approve stable opaque user-object IDs separately from deterministic
      semantic fingerprints and monotonic stale-write revisions.
- [x] Approve revisioned analyst-owned Hypotheses and Annotations without
      evidence dispositions in this spec.
- [x] Approve `draft`, `active`, `completed`, and `archived` Investigation
      lifecycle with archive/restore and no initial hard-delete operation.
- [x] Approve explicit broken-reference preservation and confirmation-based
      recovery instead of cascading deletion or timestamp-based repair.
- [x] Approve SPEC-015 as written before implementation or SPEC-016 drafting.

Approved by Nelson Jeanrenaud in Codex on 2026-09-03, including every
recommended decision above.

## Conflict check

- **SPEC-004:** This spec preserves `Analysis` as the top-level owner and leaves
  its `analysis.json`, snapshots, charts, presets, report state, and exports
  unchanged. It adds contained sidecar persistence that SPEC-004-aware services
  will need to discover and copy. A targeted SPEC-004 amendment is required
  before implementation for Analysis open/save-as/removal warnings and the new
  local API, but no existing field or batch behavior is reinterpreted.
- **SPEC-014:** Investigation ownership, question provenance, deterministic
  identity, no-LLM operation, explicit promotion references, desktop-first
  scope, and preservation of unresolved history are implemented as data
  boundaries without defining later authority semantics.
- **SPEC-009:** This spec may store a typed promotion reference but cannot
  promote evidence, create Findings, or change report review. SPEC-009
  AMEND-002 and later SPEC-018/SPEC-021 remain authoritative for that action.
- No blocking conflict or supersession is identified in this specification.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-016 | Investigation ownership, revisions, lifecycle, references, audit, persistence, recovery | `analysis/investigations/`; `analysis/workspace.py` | Investigation model, persistence, API, and workspace suites | Implemented in persistence slice |
| NFR-001 through NFR-004 | Determinism, compatibility, boundedness, atomic containment | `analysis/investigations/serialization.py`; `analysis/investigations/persistence.py` | Canonical, legacy, pagination, fault, relocation, and path tests | Implemented in persistence slice; privileged symlink execution unavailable locally |
| SEC-001 through SEC-002 | Local inert content and Analysis ownership | Strict models, contained store, dependency boundary | Model, dependency, ownership, traversal, and symlink-path tests | Persistence implemented; UI escaping remains with SPEC-020 |
| DATA-001 through DATA-006 | Index, Investigation, Question, Hypothesis, Annotation, reference, and audit models | `analysis/investigations/models.py` | Model and referential-integrity suites | Implemented in persistence slice |
| API-001 through API-003 | Explicit stale-safe operations and bounded inspection | `analysis/investigations/service.py`; `ui/server.py` | Local API and contract tests | Implemented in persistence slice; real authority adapters await owning specs |
| UX-001 through UX-003 | Selection, revision provenance, and safe conflict recovery | Deferred to SPEC-020 | Component and browser tests | Approved |

## Implementation notes

### Approved first implementation slice: persistence foundation

Nelson Jeanrenaud selected the persistence-foundation slice on 2026-09-04.
He approved continuation with the proposed plan and recommended fingerprint
correction on 2026-09-04. This plan organizes approved behavior and does not
add a second requirements source.

#### Slice boundary

- Implement SPEC-015 REQ-001 through REQ-016, NFR-001 through NFR-004,
  SEC-001 through SEC-002, DATA-001 through DATA-006, and API-001 through
  API-003.
- Apply the compatible SPEC-014 invariants for bounded questions, provenance,
  separate authorities, no-LLM operation, unresolved-history preservation,
  backward compatibility, and explicit mutations.
- Apply only the persistence portion of SPEC-004 AMEND-005: the additive
  `investigations/` sidecar, unchanged legacy `analysis.json`, no write on
  legacy open, contained local APIs, and non-destructive rollback.
- Defer SPEC-015 UX-001 through UX-003 to SPEC-020. This slice provides the
  typed states and APIs those views will later consume but adds no Workbench
  navigation or controls.
- Exclude capability registration, feasibility, planning, task execution,
  result reuse, evidence relationships or evaluation, catalogue behavior,
  publication-source application, feature flags, and all new LLM behavior.
- SPEC-015 will remain `In Implementation` after this slice because its three
  UX requirements are verified only with SPEC-020.

#### Approved specification correction

The approved text currently requires `record_fingerprint` to cover complete
audit content while every audit entry contains its own resulting
`after_record_fingerprint`. A cryptographic digest cannot generally include
itself. AMEND-001 defines the record
fingerprint over the canonical record with the top-level fingerprint and every
audit entry's before/after fingerprint link omitted. Audit event identity,
kind, actor, timestamp, target, reason metadata, record revision, and all
current domain state remain covered; model validation separately enforces the
before/after fingerprint chain. Creation uses `null` for the absent before
fingerprint.

#### Proposed implementation structure

1. Add a dependency-light `analysis/investigations/` package:
   `models.py` for strict versioned Pydantic records and enums,
   `serialization.py` for canonical UTF-8 JSON and SHA-256 fingerprints,
   `persistence.py` for contained paths, index/record loading, atomic writes,
   integrity inspection, and repair previews, and `service.py` for stale-safe
   domain mutations and audit creation. Export only the public domain/service
   surface from the package `__init__.py`.
2. Use opaque type-prefixed UUIDv4 identifiers (for example `inv_` and `qrev_`)
   containing only path-safe ASCII. IDs never derive from analyst content,
   ordering, timestamps, or filesystem paths.
3. Represent a missing sidecar as a read-only virtual empty index with revision
   zero and a deterministic fingerprint derived from its owning Analysis ID.
   The first explicit create operation must present that token; inspection
   alone creates no directory or file.
4. Centralize fixed policy bounds in the investigation package: title 200
   characters, authored text 10,000 characters, revision/audit reasons 2,000
   characters, serialized Investigation record 32 MiB, default page size 50,
   and maximum page size 200. Retained history is never truncated; a mutation
   that would exceed the record bound fails before writing.
5. Keep `AnalysisWorkspace` and `AnalysisView` unchanged. Add a narrow
   `InvestigationService` rooted by `AnalysisService`, and make session/chart
   removal inspect dependent Investigation references before mutation.
   Confirmed removal leaves typed broken references in place; it never deletes
   or retargets Investigation history.
6. Add explicit `/api/analysis/investigations` list/create/inspect routes and
   identifier-based action routes for focus; question revision/current-head;
   Hypothesis create/revise/retire/restore; Annotation
   create/revise/archive/restore; Investigation complete/reopen/archive/restore;
   reference attach/detach; bounded audit inspection; integrity inspection;
   and repair preview/confirm. Do not add a generic document-replacement route.
7. Return current revision/fingerprint tokens and a bounded next-safe-action
   value from every mutation. Map invalid input to 422, missing owned records to
   404, stale/integrity conflicts to 409, and unsupported newer sidecar schemas
   to a local investigation-only 409 without blocking legacy Analysis APIs.
8. Validate authority attachments through an injected resolver boundary. Until
   SPEC-016 through SPEC-018 and SPEC-021 provide real authority stores, the
   production resolver has no attachable targets; fixture resolvers verify the
   contract without fabricating plan, run, evidence, or promotion records.

#### Execution order

1. After plan and fingerprint-correction approval, record the narrow amendment,
   change SPEC-015 to `In Implementation`, and update `docs/SPEC_INDEX.md`.
2. Implement and test strict domain records, referential validation, lifecycle
   truth tables, immutable revision graphs, canonical serialization, IDs,
   fingerprints, and policy bounds.
3. Implement the virtual empty index, contained path resolution, version gates,
   atomic record/index writes, stale tokens, integrity reporting, orphan
   handling, and confirmation-based repair.
4. Implement stale-safe lifecycle, question, Hypothesis, Annotation, focus,
   audit, and authority-reference service operations. Inject write failures at
   each record/index boundary in tests rather than adding a production
   fault-control surface.
5. Integrate dependent-reference warnings with existing Analysis session and
   chart removal while preserving legacy behavior when no sidecar exists.
6. Add bounded local API models/routes and deterministic cursor pagination.
   The frontend remains untouched.
7. Run targeted and full regression verification, then fill only the
   implemented rows of the SPEC-015 verification matrix and traceability table.
   Leave UX-001 through UX-003 explicitly deferred and keep the spec in
   `In Implementation`.

#### Planned files

- Add `src/f1_telemetry_charts/analysis/investigations/__init__.py`.
- Add `src/f1_telemetry_charts/analysis/investigations/models.py`.
- Add `src/f1_telemetry_charts/analysis/investigations/serialization.py`.
- Add `src/f1_telemetry_charts/analysis/investigations/persistence.py`.
- Add `src/f1_telemetry_charts/analysis/investigations/service.py`.
- Update `src/f1_telemetry_charts/analysis/workspace.py` only for service
  composition and dependent-reference warnings.
- Update `src/f1_telemetry_charts/analysis/__init__.py` for the bounded public
  API.
- Update `src/f1_telemetry_charts/ui/server.py` for local request/response
  models, routes, and domain-error mapping; do not change static frontend
  assets.
- Add `tests/test_investigation_models.py`,
  `tests/test_investigation_persistence.py`, and
  `tests/test_investigation_api.py`.
- Update `tests/test_analysis_workspace.py` and
  `tests/test_dependency_boundaries.py` for legacy no-write, dependent-removal,
  and dependency-isolation regressions.
- Update this specification and `docs/SPEC_INDEX.md` only for lifecycle and
  requirement-level evidence as implementation progresses.

#### Verification approach

- Run the three new investigation test modules first, including representative
  Race, Qualifying, and Practice question fixtures.
- Run `tests/test_analysis_workspace.py`, `tests/test_workbench_api.py`, and
  `tests/test_dependency_boundaries.py` for compatibility and API regressions.
- Run full unittest discovery with
  `.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"`.
- Run `.venv\Scripts\python.exe scripts\validate_governance.py`,
  `.venv\Scripts\python.exe scripts\validate_specs.py`,
  `.venv\Scripts\python.exe scripts\validate_drift.py`, and
  `git diff --check`.
- Verify byte-equivalent `analysis.json` before and after legacy open,
  investigation inspection, and explicit Investigation creation; verify that
  no network or LLM module is imported or called by the new package.

#### Rollback for this slice

Remove the new API/service wiring while leaving every `investigations/`
sidecar untouched and read-only. Because this slice does not alter
`analysis.json`, legacy Analysis, chart, report, Preview, and Export behavior
remains available. Do not delete, rewrite, or downgrade sidecars during
rollback.

#### Persistence-slice human review

Nelson Jeanrenaud approved the implemented and verified persistence-foundation
slice in Codex on 2026-09-04. SPEC-015 remains `In Implementation` because
UX-001 through UX-003 are explicitly deferred to SPEC-020; this approval does
not authorize a later implementation slice.

## Spec amendments

> Required for any behavioral change after the spec is Approved.

### AMEND-001: Remove the audit-fingerprint self-reference

- **Date:** 2026-09-04
- **Reason:** The original record-fingerprint wording required the digest to
  include an audit entry that itself stored the resulting digest, which is not
  a computable cryptographic contract.
- **Changed requirements:** REQ-012, REQ-013, NFR-001, DATA-002, DATA-006.
- **Behavioral impact:** `record_fingerprint` is calculated over the canonical
  Investigation record with the top-level fingerprint and every audit entry's
  `before_record_fingerprint` and `after_record_fingerprint` link omitted. All
  other current state and audit fields remain covered. The audit chain is
  validated separately: each non-creation event's before fingerprint matches
  its predecessor's after fingerprint, the latest event's after fingerprint
  matches the current record fingerprint, and creation alone uses `null` for
  the absent before fingerprint.
- **Test impact:** Add canonical fingerprint, audit-chain, creation, mutation,
  and tamper tests proving that semantic or audit-event changes invalidate the
  digest while link fields do not create a self-reference.
- **Human approval reference:** Nelson Jeanrenaud instructed Codex to continue
  on 2026-09-04 after the proposed persistence plan and recommended correction
  were presented.

## Review checklist

- [x] spec_id is unique and follows the SPEC-XXX format.
- [x] Every requirement has an ID, statement, rationale, acceptance criteria,
      verification method, and evidence location.
- [x] Non-goals are listed.
- [x] Open questions are resolved or explicitly deferred.
- [x] Verification matrix covers every requirement.
- [x] Conflict check completed.
- [x] Human approval recorded before status set to Approved.
