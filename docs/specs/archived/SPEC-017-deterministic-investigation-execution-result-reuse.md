---
doc_type: spec
spec_id: SPEC-017
title: Deterministic Investigation Execution and Result Reuse
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - investigation_executor
  - run_persistence
  - analytical_result_store
  - result_reuse
  - freshness_and_recovery
affected_interfaces:
  - local execution API
  - Investigation authority references
  - Analysis snapshot store
  - analytical provider adapters
supersedes: []
superseded_by: SPEC-022
depends_on:
  - SPEC-004
  - SPEC-008
  - SPEC-009
  - SPEC-010
  - SPEC-011
  - SPEC-012
  - SPEC-014
  - SPEC-015
  - SPEC-016
conflicts_with: []
last_verified_at: 2026-09-07
---

# SPEC-017: Deterministic Investigation Execution and Result Reuse

## Summary

This spec defines how an approved immutable Analysis Plan is executed against
its exact local snapshots and provider versions. Execution creates a durable
Run with append-only task attempts and immutable typed results. Exact results
may be reused through an Analysis-local content-addressed store; fuzzy matches,
time-based freshness, and failed-attempt caching are prohibited. The initial
executor runs tasks sequentially in stable plan order, continues independent
branches after a failure, supports cooperative cancellation, and performs no
automatic retries. Operational success remains separate from analytical result
status, evidence evaluation, human review, and publication authority.

## Context

SPEC-004 owns Analysis sessions, snapshot loading, deterministic snapshot
hashes, chart generation, and the current staged Workbench. Its batch
orchestrator can preserve successful chart artifacts when another recipe fails,
but that manifest is chart-oriented and does not represent a plan DAG,
dependency results, retry lineage, cache validation, or Investigation-owned
runs.

SPEC-008 and SPEC-010 through SPEC-012 define deterministic Race, Qualifying,
and Practice calculations with typed status, provenance, quality, and
limitations. SPEC-009 makes `AnalyticalResultRecord` authoritative for
measurements and separately owns report assessment and review. SPEC-015 defines
Investigation persistence and typed references. SPEC-016 defines immutable
plans, exact task fingerprints, provider and policy versions, metadata-only
feasibility, plan currency, and the boundary at which planning becomes
executable.

This specification begins only with a structurally valid SPEC-016 Plan whose
outcome is `ready` or `degraded`. It owns execution admission, scheduling,
attempt and run state, content-addressed result storage, exact reuse, result
currency, cancellation, retry lineage, concurrent-run coordination, partial
failure, interruption recovery, and bounded cleanup. SPEC-018 owns evidence
relationships, hypothesis evaluation, readiness, and next-analysis proposals.

## Problem statement

A deterministic plan is not enough to guarantee deterministic execution.
Providers may fail, users may cancel, the application may stop mid-run, two
runs may request the same task, and cached material may be incomplete or belong
to a different snapshot or provider version. Without explicit contracts, the
executor could silently recompute with current code, reuse an approximately
matching result, overwrite a prior outcome, discard successful independent
branches, or confuse a provider exception with evidence that does not support a
hypothesis.

Execution therefore needs durable identities and state transitions, exact
dependency checks, an auditable reuse key, safe single-flight coordination,
and explicit terminal outcomes. It must preserve every valid measurement and
failure without dynamically expanding the plan or acquiring different data.

## Goals

- Execute only exact immutable SPEC-016 Plans under explicit admission rules.
- Keep Run, Task Attempt, and Analytical Result identities and states distinct.
- Invoke each analytical provider with only the plan's canonical parameters,
  exact snapshots, and exact dependency results.
- Store valid typed results immutably and share exact reusable results across
  Investigations inside one Analysis.
- Detect cache corruption, semantic mismatches, and nondeterministic provider
  output instead of selecting one result silently.
- Define identity-based result currency without TTLs or timestamp heuristics.
- Continue independent DAG branches after failure while blocking descendants
  of failed dependencies.
- Support bounded stable progress, cooperative cancellation, explicit retries,
  and interruption recovery.
- Coordinate concurrent requests for the same result without duplicate writes.
- Preserve existing chart, report, and batch behavior until separately
  integrated.
- Operate locally with no LLM or API-account dependency.

## Non-goals

- Constructing or modifying an Analysis Plan; SPEC-016 owns planning.
- Loading, reloading, replacing, or fetching session snapshots; SPEC-004 owns
  data acquisition.
- Changing Race, Qualifying, or Practice calculations, exclusions, quality
  rules, reportability, or causal limitations.
- Defining evidence roles, hypothesis dispositions, confidence, contradiction,
  confounding, readiness, promotion, or gap-resolution proposals; SPEC-018 owns
  them.
- Defining the initial F1 question catalogue; SPEC-019 owns it.
- Defining detailed progress UI, mobile behavior, or Workbench navigation;
  SPEC-020 owns them.
- Rendering charts or selecting chart recipes as part of analytical execution.
- Automatically changing question scope, parameters, intervals, capabilities,
  providers, snapshots, or plan dependencies after a failure.
- Automatic retry loops, speculative execution, remote workers, distributed
  queues, or parallel task execution within one Run in the initial programme.
- Reusing approximate, compatible, newest, fastest, or result-value-favourable
  cache entries.
- Treating operational completion as evidence support or publication approval.
- LLM analysis, provider execution, result interpretation, or error recovery.

## Users or actors

- **Motorsport analyst:** starts or cancels a Run, explicitly retries through a
  new Run, confirms historical replay, and requests safe cleanup.
- **Execution service:** validates admission, schedules plan nodes, invokes
  providers, records progress, and finalizes terminal outcomes.
- **Analytical provider adapter:** consumes an exact typed task input and
  returns a validated `AnalyticalResultRecord` or an operational failure.
- **Result store:** owns immutable content-addressed result envelopes and exact
  reuse lookup inside one Analysis.
- **Run store:** owns active Run coordination state and immutable terminal Run
  and Task Attempt records inside one Investigation.
- **Concurrent executor:** waits for or reuses an identical in-flight result
  without overwriting it.
- **Evidence service:** later consumes exact result references but cannot alter
  execution records or measurements.
- **Bounded read-only consumer:** inspects Run progress, attempts, failures,
  results, and currency without mutation authority.

## Authoritative concepts

### Execution admission

Normal execution accepts only an attached SPEC-016 Plan that:

- belongs to the same Analysis and Investigation;
- has outcome `ready` or `degraded`;
- validates against its stored fingerprint and DAG;
- is `current` under the SPEC-016 comparison contract at admission time; and
- resolves every required snapshot, capability, provider, method, policy, and
  result-schema validator by exact identity and version.

An outdated Plan is never executed silently. The analyst may replan, or may
explicitly request `historical_replay`. Historical replay requires the exact
stored snapshots and executable provider versions, records the outdated
reasons and confirmation, and never changes the current Plan or Question. It
does not make a Run or result current for a newer Plan.

Admission revalidates snapshot IDs and dataset hashes but does not fetch,
reload, repair, or substitute data. Failure before a Run is admitted returns a
typed admission diagnostic and creates no Run. Once admitted, the Run retains
the exact Plan and execution-policy identities even if current configuration or
navigation changes.

### Run, task, attempt, and result separation

An `InvestigationRun` is one explicit attempt to execute one Plan. Its opaque
stable `run_id` is unique even when the same Plan is run again. It records
execution mode `normal` or `historical_replay`, exact Plan reference, policy
version, lifecycle, task states, attempt and result references, progress,
failure summaries, retry lineage, cancellation audit, and record revision.

Run lifecycle is `queued`, `running`, `cancelling`, then one terminal state:

- `succeeded` — every requested goal has a valid result and no required task
  ended operationally failed, cancelled, or blocked;
- `partially_succeeded` — at least one requested goal has a valid result and at
  least one other requested goal is blocked by an operational failure;
- `failed` — no requested goal has a valid result because of operational
  failure or blocked dependencies; or
- `cancelled` — explicit cancellation stopped normal completion, whether or not
  some valid results were already produced or reused.

A plan task has coordination state `pending`, `ready`, `waiting_for_result`,
`running`, `reused`, `succeeded`, `failed`, `blocked`, or `cancelled`.
`reused`, `succeeded`, `failed`, `blocked`, and `cancelled` are terminal for
that task in the Run. A `TaskAttemptRecord` is an immutable account of one
provider invocation; reuse does not create a provider attempt.

Operational status and analytical status are different. A provider invocation
is operationally `succeeded` when it returns a schema-valid, identity-valid
typed result, even if that result's governed analytical status is partial,
unavailable, or otherwise limited. The executor preserves that status and its
limitations without interpreting whether it supports a hypothesis.

### Execution policy and stable scheduling

`investigation-execution-policy` version 1 executes one provider task at a time
per Run. Among dependency-ready tasks, it selects the next node by the stable
topological ordering already stored in the Plan. Completion order, filesystem
order, cache layout, and result magnitude cannot change scheduling.

When a task fails operationally, each descendant requiring its result becomes
`blocked` with the failed dependency identity. Independent branches continue.
No task outside the Plan may be created, and no provider may request dynamic
follow-up execution. The Run stops when every task is terminal or cancellation
has prevented further starts.

Sequential execution is a v1 reliability boundary, not a claim that providers
can never run concurrently in the future. Separate Runs may be active at the
same time and coordinate identical tasks through the single-flight contract.
Changing within-Run parallelism requires a new execution-policy version and an
approved behavioral amendment.

### Provider invocation contract

For a task that is not reused, the executor constructs an immutable invocation
containing:

- task and Plan IDs and fingerprints;
- exact capability, analysis-provider, method, policy, and result-schema
  identities;
- exact session, snapshot ID, and dataset hash;
- canonical parameters and their units;
- exact dependency result IDs and fingerprints; and
- execution-contract and application-build identities.

The adapter receives no mutable Investigation, hypothesis, evidence, report,
chart, or UI state. It cannot request network data or different parameters.
Before invocation, the executor rechecks snapshot and dependency identities.
After invocation, it validates result type, schema, source identities,
provenance, subjects, boundaries, measurement category, analytical status,
limitations, and recomputed fingerprint before committing the result.

### Exact result-reuse key

A `ResultReuseKey` is the SHA-256 fingerprint of:

- execution-contract version;
- exact task fingerprint;
- capability and analysis-provider IDs and versions;
- method and policy IDs and versions;
- result type and schema version;
- session, snapshot ID, and dataset hash;
- canonical parameters and units; and
- ordered dependency result fingerprints.

The key excludes Run ID, Investigation ID, timestamps, display text, chart
choices, report state, evidence evaluation, and UI state. This permits exact
reuse across Plans and Investigations within the same Analysis while preserving
one measurement authority. Cross-Analysis reuse is outside the initial
programme even when hashes match.

Only a validated immutable result envelope from a successful provider attempt
or earlier exact reuse may satisfy the key. Operational failures, interrupted
attempts, cancellations, malformed results, and admission errors are never
negative-cached as results. A governed analytical `unavailable` result may be
reused when it is a valid deterministic result of the exact same inputs; its
analytical status remains visible.

### Shared immutable result store

Reusable results live in an Analysis-local content-addressed store:

```text
<analysis-root>/
  investigation-results/
    <result-reuse-key>/
      result.json
```

`result.json` is a strict `TaskResultEnvelope` containing the reuse key,
execution identities, source and dependency identities, result fingerprint,
and the authoritative `AnalyticalResultRecord`. It is written atomically and
never overwritten with different semantic content. Each Run references the
exact store entry; it does not copy the result payload.

If recomputation for the same reuse key returns a different semantic result
fingerprint, the executor records `determinism_violation`, commits neither as
the preferred entry, quarantines the conflicting candidate, and fails the
task. It never selects the newest, strongest, or already-present result.

### Reuse lookup and validation

Before provider invocation, the executor computes the exact reuse key and
checks the shared store. A hit is reusable only when:

- the directory name and stored key match the recomputed full key;
- the envelope and nested result schemas are supported;
- every source, provider, method, policy, parameter, dependency, and result
  identity matches;
- the result fingerprint recomputes exactly;
- the file is complete, contained, and not quarantined; and
- the selected capability permits deterministic reuse.

Any mismatch is `invalid_cache_entry`. The entry is preserved for inspection,
excluded from use, and does not cause fallback to an approximate entry. The
task may execute normally only when the exact provider remains available and
the invalid entry is not an identity collision; a collision or conflicting
valid semantic result is an integrity failure requiring explicit repair.

There is no age-based expiry. Force recompute is an explicit Run option that
bypasses a valid hit for provider invocation but keeps the same reuse key and
applies the determinism check before any result reference changes.

### Result currency and freshness

Result currency is a derived comparison, not a mutable flag. A result is:

- `current` for one exact task when the reuse key and all governed identities
  still match;
- `outdated` when a question/plan task, snapshot hash, canonical parameter,
  dependency result, capability, provider, method, policy, execution contract,
  or result schema differs;
- `missing` when the referenced store entry is absent; or
- `invalid` when containment, schema, identity, or fingerprint validation
  fails.

Current for a historical Plan does not mean current for the Investigation's
newer Plan. Timestamps, chart regeneration, prose edits, review decisions, and
display changes do not affect result currency. SPEC-018 owns freshness of
evidence edges and evaluations that depend on results.

### Concurrent Run coordination

Separate Runs requesting the same reuse key use one Analysis-local exclusive
single-flight lease. The first owner records Run, task, and attempt identities
before provider invocation. Another Run sets its task to
`waiting_for_result`; it does not invoke the provider. When the owner commits a
valid result, waiters validate and mark it `reused`. When the owner terminates
without a result, waiters deterministically compete for a new lease in stable
Run-ID order.

An abandoned lease is never stolen solely because a wall-clock timeout elapsed.
On application restart, an owner Run left `running` or `cancelling` is exposed
as interrupted. Explicit recovery verifies that no local executor still owns
the lease, finalizes the interrupted attempt and Run, then releases the lease.
No automatic restart or provider retry occurs.

### Cancellation

Cancellation is explicit and cooperative. A cancellation request atomically
changes a queued or running Run to `cancelling`, records who requested it and
when, and prevents any new task or provider attempt from starting. A waiting
task stops waiting. A provider that declares cancellation checkpoints receives
the cancellation signal; a non-interruptible provider may finish its current
call before the Run becomes terminal.

Every valid result committed before cancellation is retained and reusable.
Tasks never started become `cancelled`; descendants do not become evidence
failures. The terminal Run outcome is `cancelled`, not partial success, and the
Run summary separately lists retained goal results.

### Retry and recovery

There is one provider attempt per task per Run and no automatic retry. An
analyst retry creates a new Run with `retry_of_run_id`, the same immutable Plan,
and an explicit retry reason. Exact successful results from the prior Run are
reused; failed, blocked, cancelled, or interrupted tasks are reconsidered under
normal admission and reuse rules. The prior Run and attempts remain immutable.

An interrupted active Run is never resumed in place. Explicit recovery
finalizes it as `failed` with `interrupted` unless a cancellation request was
already recorded, in which case it finalizes as `cancelled`. A later retry is a
new Run. Recovery never fabricates a Task Attempt, result, or successful state
from a partial file.

### Run persistence

Run state is contained beneath its owning Investigation:

```text
<analysis-root>/
  investigations/
    <investigation-id>/
      runs/
        <run-id>/
          run.json
          attempts/
            <attempt-id>.json
          quarantine/
            <candidate-id>.json
```

`run.json` is stale-write protected with a monotonic record revision while the
Run is active. Each Task Attempt and quarantined candidate is immutable and
atomically written before its reference is added to the Run. Terminal
finalization validates all task accounting, calculates a terminal Run
fingerprint, and makes `run.json` immutable. Attaching the exact Run reference
to the Investigation is a separate SPEC-015 mutation.

### Cleanup and retention

Opening an Analysis, planning, execution, cancellation, or recovery never
deletes a Run, attempt, result, quarantine record, or lease silently. Cleanup is
an explicit maintenance operation that first produces a bounded preview.
Referenced results, results owned by active leases, all Run and Attempt records,
and quarantine evidence are protected in the initial programme. Only
unreferenced result-store entries may be selected, and deletion requires human
confirmation of the exact full reuse keys. Age alone is not sufficient.

## Functional requirements

### REQ-001: Admit only valid executable plans

- **Statement:** Normal execution must accept only an attached, current,
  fingerprint-valid SPEC-016 Plan with outcome `ready` or `degraded` and exact
  resolvable dependencies.
- **Rationale:** Execution must not reinterpret a blocked or outdated Plan.
- **Acceptance criteria:** Non-executable outcomes, ownership mismatch, invalid
  DAG, missing versions, and currency mismatches return typed admission errors
  and create no Run; no replan, data load, or substitution occurs.
- **Verification method:** Admission truth-table and boundary tests.
- **Evidence location:** To be filled during implementation.

### REQ-002: Support explicit historical replay

- **Statement:** An outdated Plan may run only in `historical_replay` mode after
  explicit analyst confirmation and exact dependency validation.
- **Rationale:** Reproducibility is useful, but an old Plan must not masquerade
  as current work.
- **Acceptance criteria:** Replay records outdated reasons and confirmation;
  uses only exact stored snapshots and provider versions; never changes the
  current Plan or Question; and is visibly marked on all Run summaries.
- **Verification method:** Historical-replay admission and provenance tests.
- **Evidence location:** To be filled during implementation.

### REQ-003: Separate operational and analytical status

- **Statement:** Run and task operational state must remain independent of the
  governed analytical status, measurement category, quality, and limitations
  inside a valid result.
- **Rationale:** A valid result can be analytically limited without being a
  software failure, and execution success cannot imply evidential support.
- **Acceptance criteria:** Typed partial or unavailable results can be
  operationally successful; provider exceptions cannot create analytical
  conclusions; evidence or report dispositions do not appear in execution
  state.
- **Verification method:** Cross-state truth-table and schema tests.
- **Evidence location:** To be filled during implementation.

### REQ-004: Invoke providers with exact immutable inputs

- **Statement:** Every provider invocation must contain only the exact Plan
  task, snapshot, canonical parameter, dependency-result, provider, method,
  policy, schema, contract, and build identities defined here.
- **Rationale:** Mutable workspace state would make execution irreproducible.
- **Acceptance criteria:** Pre-invocation hashes are revalidated; the adapter
  cannot access mutable Investigation, evidence, report, chart, or UI state;
  changed or missing inputs fail before provider execution.
- **Verification method:** Invocation contract, dependency-spy, and mutation
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-005: Validate every provider result before commit

- **Statement:** The executor must strictly validate result schema, semantic
  identities, provenance, boundaries, categories, status, limitations, and
  recomputed fingerprint before recording success.
- **Rationale:** A provider return value is not authoritative until it satisfies
  the declared result contract.
- **Acceptance criteria:** Malformed, mismatched, non-finite, or incorrectly
  fingerprinted results fail the task and are quarantined; no valid cache entry
  or prior result is overwritten.
- **Verification method:** Provider-contract and adversarial result tests.
- **Evidence location:** To be filled during implementation.

### REQ-006: Schedule tasks sequentially in stable plan order

- **Statement:** Execution-policy v1 must start at most one provider task per
  Run at a time and choose dependency-ready tasks using the Plan's stable
  topological order.
- **Rationale:** Initial sequential execution makes progress, cancellation, and
  failure behavior reproducible while provider thread safety remains unknown.
- **Acceptance criteria:** Independent tasks start in the same order across
  runs; completion timing and cache directory ordering cannot change schedule;
  reuse lookup occurs at each task's scheduled position.
- **Verification method:** Scheduler permutation and timing tests.
- **Evidence location:** To be filled during implementation.

### REQ-007: Continue independent branches after failure

- **Statement:** An operational task failure must block only its required
  descendants while other dependency-independent tasks continue.
- **Rationale:** One failed calculation should not discard other requested
  measurements.
- **Acceptance criteria:** Descendants record the failed dependency and become
  `blocked`; independent branches reach their natural terminal states; no
  replacement task or dependency is invented.
- **Verification method:** Branched-DAG partial-failure tests.
- **Evidence location:** To be filled during implementation.

### REQ-008: Derive terminal Run outcomes deterministically

- **Statement:** Terminal Run status must follow the goal-result, failure, and
  cancellation definitions in this specification.
- **Rationale:** A stable summary is required without conflating retained work
  and normal completion.
- **Acceptance criteria:** All-goal success yields `succeeded`; mixed goal
  success and failure yields `partially_succeeded`; no-goal operational success
  yields `failed`; any accepted cancellation yields `cancelled`; result
  analytical status does not rewrite these rules.
- **Verification method:** Run outcome truth-table tests.
- **Evidence location:** To be filled during implementation.

### REQ-009: Use exact content-addressed reuse keys

- **Statement:** Result lookup must use the complete full SHA-256
  `ResultReuseKey` defined here and no subset, approximation, timestamp, or
  output-derived ranking.
- **Rationale:** Fuzzy reuse can apply measurements to the wrong snapshot,
  interval, provider, or method.
- **Acceptance criteria:** Mutation of every included identity changes the key;
  excluded display or Run fields do not; prefix-only and nearest-match lookup
  are rejected.
- **Verification method:** Reuse-key mutation matrix and collision tests.
- **Evidence location:** To be filled during implementation.

### REQ-010: Reuse only fully validated immutable results

- **Statement:** A cache hit may satisfy a task only after full envelope,
  result, ownership, containment, dependency, and fingerprint validation.
- **Rationale:** Existence at a path is insufficient evidence of a valid result.
- **Acceptance criteria:** Valid exact hits become `reused`; malformed,
  incomplete, quarantined, foreign, or mismatched entries are excluded with
  `invalid_cache_entry`; operational failures are never reused.
- **Verification method:** Cache-hit validation and corruption tests.
- **Evidence location:** To be filled during implementation.

### REQ-011: Detect nondeterministic recomputation

- **Statement:** Two valid semantic results for the same reuse key must have
  the same result fingerprint; otherwise execution must record a determinism
  violation and select neither candidate silently.
- **Rationale:** Silent last-write-wins would hide provider drift and may favour
  one measurement.
- **Acceptance criteria:** Force recompute with identical output confirms the
  existing entry; different output is quarantined, task failure is recorded,
  and the prior result is not overwritten or newly preferred.
- **Verification method:** Determinism-breach and force-recompute tests.
- **Evidence location:** To be filled during implementation.

### REQ-012: Derive result currency from exact identities

- **Statement:** Result currency must be computed as `current`, `outdated`,
  `missing`, or `invalid` from exact task and result authorities without a TTL
  or mutable freshness flag.
- **Rationale:** Age does not determine whether a deterministic measurement
  still matches its inputs.
- **Acceptance criteria:** Every governed semantic change is reported as
  outdated; missing and invalid remain distinct; timestamps, chart changes,
  prose, review, and display fields do not change currency.
- **Verification method:** Currency mutation and exclusion tests.
- **Evidence location:** To be filled during implementation.

### REQ-013: Coordinate identical concurrent tasks once

- **Statement:** Concurrent Runs requesting the same reuse key must use one
  exclusive Analysis-local single-flight lease so only one provider invocation
  can commit that key at a time.
- **Rationale:** Duplicate concurrent calculations risk conflicting writes and
  waste resources.
- **Acceptance criteria:** One owner runs while other tasks wait; successful
  completion is validated and reused; owner failure passes lease eligibility in
  stable Run-ID order; leases record exact owner identities.
- **Verification method:** Multi-Run concurrency and race tests.
- **Evidence location:** To be filled during implementation.

### REQ-014: Never steal or restart an abandoned lease automatically

- **Statement:** A lease owned by an interrupted Run must require explicit
  recovery and proof that no local executor remains before release.
- **Rationale:** Timeout-only takeover can create two writers for one result.
- **Acceptance criteria:** Wall-clock age alone never releases a lease; restart
  exposes interruption; confirmed recovery finalizes the owner before release;
  no provider is restarted automatically.
- **Verification method:** Crash, restart, lease, and recovery tests.
- **Evidence location:** To be filled during implementation.

### REQ-015: Support cooperative cancellation

- **Statement:** Cancellation must prevent new task starts, stop waiting tasks,
  signal declared provider checkpoints, and retain every valid result committed
  before terminal cancellation.
- **Rationale:** Cancellation should be responsive without corrupting results or
  pretending completed work did not happen.
- **Acceptance criteria:** State changes atomically to `cancelling`; a
  non-interruptible current call may finish; unstarted tasks become `cancelled`;
  final status is `cancelled`; retained result references remain inspectable and
  reusable.
- **Verification method:** Cancellation timing and provider-checkpoint tests.
- **Evidence location:** To be filled during implementation.

### REQ-016: Retry only through a new explicit Run

- **Statement:** The executor must perform at most one provider attempt per task
  per Run and must represent analyst-requested retry as a new Run linked by
  `retry_of_run_id`.
- **Rationale:** Automatic or in-place retries obscure cost, timing, and failure
  history.
- **Acceptance criteria:** No automatic retry occurs; prior successful exact
  results are reused; prior failure, blocked, cancellation, and interruption
  records remain immutable; retry reason and lineage are stored.
- **Verification method:** Retry lineage and attempt-count tests.
- **Evidence location:** To be filled during implementation.

### REQ-017: Recover interrupted Runs explicitly

- **Statement:** An active Run found without a live local executor must be
  finalized only through explicit recovery and must never resume in place.
- **Rationale:** Process state and provider side effects cannot be reconstructed
  safely from a partial manifest.
- **Acceptance criteria:** Recovery yields `failed/interrupted` or `cancelled`
  according to recorded intent; partial files do not become results or
  attempts; a later retry receives a new Run ID.
- **Verification method:** Process-crash and recovery tests.
- **Evidence location:** To be filled during implementation.

### REQ-018: Persist active state safely and terminal state immutably

- **Statement:** Active Run mutations must be atomic and stale-write protected;
  Task Attempts, results, quarantine records, and terminal Runs must be
  immutable.
- **Rationale:** Progress needs durable updates without making completed history
  editable.
- **Acceptance criteria:** Active record revision increments on mutation;
  mismatched expected revision rejects writes; referenced child records are
  written first; terminal finalization validates accounting and prevents later
  mutation.
- **Verification method:** Persistence, concurrency, and fault-injection tests.
- **Evidence location:** To be filled during implementation.

### REQ-019: Attach exact Run references separately

- **Statement:** Creating or finalizing a Run must not silently mutate the
  Investigation; exact Run references must be attached through a separate
  SPEC-015 stale-write-safe operation.
- **Rationale:** Executor authority and analyst-owned Investigation mutation
  have different concurrency boundaries.
- **Acceptance criteria:** A stale attachment leaves a recoverable Run orphan;
  no Run payload is copied into `investigation.json`; detachment never deletes
  the Run or results.
- **Verification method:** Reference attachment and stale-write tests.
- **Evidence location:** To be filled during implementation.

### REQ-020: Clean up only confirmed unreferenced results

- **Statement:** Cleanup must be an explicit preview-and-confirm operation that
  may delete only exact unreferenced result-store entries in the initial
  programme.
- **Rationale:** Automatic or age-based deletion can destroy reproducibility and
  active shared work.
- **Acceptance criteria:** Runs, Attempts, quarantines, referenced results, and
  leased results are protected; preview is bounded and identifies full keys;
  changed references invalidate confirmation; age alone never selects entries.
- **Verification method:** Reference-graph, cleanup, and concurrency tests.
- **Evidence location:** To be filled during implementation.

## Non-functional requirements

### NFR-001: Deterministic execution accounting

- **Statement:** Given identical Plan, provider versions, snapshot bytes,
  dependency results, execution policy, and reuse-store state, scheduling,
  invocation inputs, terminal accounting, and semantic result identities must
  be deterministic.
- **Rationale:** Reproducible measurements require more than deterministic
  planning.
- **Acceptance criteria:** Repeated fixtures preserve task order, reuse
  decisions, status accounting, fingerprints, and diagnostics; timestamps and
  duration may differ but are excluded from semantic identities.
- **Verification method:** Repeated-run, randomized-timing, and golden tests.
- **Evidence location:** To be filled during implementation.

### NFR-002: Bounded execution and inspection

- **Statement:** A Run may execute only the Plan's bounded nodes, and Run,
  Attempt, result, failure, progress, lease, and cleanup inspection must be
  paginated or bounded.
- **Rationale:** Failure detail, concurrent history, and large payloads must not
  create an unbounded local service response.
- **Acceptance criteria:** No dynamic task expansion occurs; one response
  returns at most 100 list or diagnostic items with total and continuation;
  provider output and error fields enforce declared size limits.
- **Verification method:** Scale, payload, and dynamic-expansion tests.
- **Evidence location:** To be filled during implementation.

### NFR-003: Backward-compatible local operation

- **Statement:** Execution adoption must not rewrite existing Analysis,
  snapshot, chart, report, review, weekend, batch-run, or export records unless
  SPEC-021 later authorizes integration.
- **Rationale:** The existing publication workflow must remain usable during
  staged delivery.
- **Acceptance criteria:** Feature-off and legacy fixtures remain readable and
  byte-equivalent after inspection; current batch and chart execution retain
  their behavior; unsupported new Run schemas never block legacy Analysis open.
- **Verification method:** Compatibility and regression tests.
- **Evidence location:** To be filled during implementation.

### NFR-004: Explicit resource use

- **Statement:** Provider invocation, waiting, cancellation, retry, retention,
  and cleanup must expose bounded resource and storage behavior without hidden
  background work.
- **Rationale:** Deterministic analysis must not create uncontrolled CPU, disk,
  or repeated provider cost.
- **Acceptance criteria:** One task per Run executes at a time; no automatic
  retry or cleanup runs; waiting tasks do not busy-spin; implementation budgets
  are fixed in the implementation plan and verified before delivery.
- **Verification method:** Instrumented concurrency, resource, and storage
  tests.
- **Evidence location:** To be filled during implementation.

## Security and privacy considerations

### SEC-001: Execute only registered trusted providers

- **Statement:** The executor must invoke only the exact registered provider
  implementation authorized by the validated Plan and enabled configuration;
  Run, Plan, parameter, or result data cannot supply import paths or code.
- **Rationale:** Execution is a trusted-code boundary and must not turn
  persisted analyst content into executable instructions.
- **Acceptance criteria:** Unknown or disabled providers fail admission;
  request-provided imports, commands, templates, and dynamic entry points are
  rejected; extension identity and trust source remain visible.
- **Verification method:** Provider allow-list, injection, and import-boundary
  tests.
- **Evidence location:** To be filled during implementation.

### SEC-002: Contain execution files and provider access

- **Statement:** Run, lease, result, quarantine, and snapshot paths must remain
  within their owning Analysis, and providers must receive read-only declared
  inputs with no network authority from this workflow.
- **Rationale:** A provider or malformed record must not access unrelated local
  work or remote data silently.
- **Acceptance criteria:** Traversal, absolute foreign paths, escaping symlinks,
  cross-Analysis references, undeclared files, and network calls are rejected;
  atomic writes use validated contained destinations.
- **Verification method:** Path, symlink, ownership, read-only, and network-spy
  tests.
- **Evidence location:** To be filled during implementation.

## Data model impact

### DATA-001: Define a versioned InvestigationRun

- **Statement:** A strict `InvestigationRun` model must represent identity,
  mode, Plan and policy authorities, lifecycle, task accounting, progress,
  result and attempt references, failures, retry/cancellation/recovery audit,
  record revision, and terminal fingerprint.
- **Rationale:** Run state needs one durable coordination authority.
- **Acceptance criteria:** State transitions and terminal accounting validate;
  active revisions are monotonic; terminal content is immutable; unknown fields
  and cross-owner references are rejected.
- **Verification method:** Model, transition, and round-trip tests.
- **Evidence location:** To be filled during implementation.

### DATA-002: Define immutable TaskAttemptRecord entries

- **Statement:** Each provider invocation must create one immutable
  `TaskAttemptRecord` with exact task and invocation identities, terminal
  operational status, bounded diagnostics, and optional exact result reference.
- **Rationale:** Provider attempts must remain auditable independently of Run
  summaries and reusable result objects.
- **Acceptance criteria:** Reuse creates no attempt; one task has at most one
  attempt per Run; only a succeeded attempt may reference a committed result;
  timestamps are audit fields, not semantic identity.
- **Verification method:** Attempt model and accounting tests.
- **Evidence location:** To be filled during implementation.

### DATA-003: Define immutable TaskResultEnvelope entries

- **Statement:** A strict `TaskResultEnvelope` must bind one full reuse key and
  all exact execution authorities to one validated authoritative
  `AnalyticalResultRecord`.
- **Rationale:** Shared result reuse requires a self-validating content-addressed
  object.
- **Acceptance criteria:** Directory key, stored key, nested result fingerprint,
  input identities, dependency fingerprints, and ownership recompute and match;
  the envelope is immutable after atomic commit.
- **Verification method:** Envelope, fingerprint, and corruption tests.
- **Evidence location:** To be filled during implementation.

### DATA-004: Define task coordination and failure models

- **Statement:** Strict task-state, admission-diagnostic, operational-failure,
  cancellation, recovery, and progress records must use stable reason codes and
  bounded inert details.
- **Rationale:** Execution control cannot depend on free-form exception strings.
- **Acceptance criteria:** Invalid state/reason combinations fail validation;
  provider stack traces are bounded technical detail; analytical dispositions
  and evidence verdicts are rejected.
- **Verification method:** State and diagnostic schema tests.
- **Evidence location:** To be filled during implementation.

### DATA-005: Define a versioned single-flight lease

- **Statement:** A strict contained lease record must bind one reuse key to the
  owning Run, task, attempt, executor instance, record revision, and recovery
  state.
- **Rationale:** Concurrent executors need inspectable exclusive ownership
  without time-based silent takeover.
- **Acceptance criteria:** Lease acquisition is atomic; owner identity is exact;
  non-owner mutation is rejected; release follows result commit or explicit
  recovery.
- **Verification method:** Lease model and race tests.
- **Evidence location:** To be filled during implementation.

### DATA-006: Preserve exact lineage and currency identities

- **Statement:** Run, Attempt, result, retry, replay, reuse, cancellation, and
  recovery records must preserve every exact identity required to reconstruct
  lineage and derive currency.
- **Rationale:** Reopen-time current state cannot replace historical execution
  authority.
- **Acceptance criteria:** Missing Plan, task, provider, snapshot, dependency,
  result, prior-Run, or confirmation identities fail the relevant schema;
  lineage remains valid after Analysis relocation.
- **Verification method:** Required-identity, relocation, and lineage tests.
- **Evidence location:** To be filled during implementation.

## API impact

### API-001: Start an admitted Run explicitly

- **Statement:** The local API must validate admission, execution mode,
  optional force-recompute choice, and expected Investigation authority before
  creating a queued Run.
- **Rationale:** Starting execution is a consequential explicit action.
- **Acceptance criteria:** Invalid admission creates no Run; valid creation is
  idempotent only under a client-supplied request token while the returned Run
  ID remains unique; starting performs no hidden replan or data load.
- **Verification method:** Start API, idempotency, and admission tests.
- **Evidence location:** To be filled during implementation.

### API-002: Inspect bounded Run progress and results

- **Statement:** The local API must expose bounded Run, task, attempt, lease,
  failure, retained-result, and currency views with record revision and terminal
  identity.
- **Rationale:** Analysts need trustworthy progress and recovery information
  without direct file access.
- **Acceptance criteria:** Stable pagination and counts are present; reused and
  executed results are distinguishable; operational and analytical statuses are
  separate; inspection performs no mutation.
- **Verification method:** Read API and pagination tests.
- **Evidence location:** To be filled during implementation.

### API-003: Cancel, retry, and recover with stale-write protection

- **Statement:** Cancellation, retry creation, and interruption recovery must
  be separate explicit local operations requiring expected Run revision and
  exact lineage or recovery confirmation.
- **Rationale:** These actions have different effects and must not be combined
  into a generic rerun endpoint.
- **Acceptance criteria:** Stale requests preserve current state; retry creates
  a new Run; recovery never resumes in place; cancellation is idempotent once
  recorded.
- **Verification method:** Mutation API, concurrency, and recovery tests.
- **Evidence location:** To be filled during implementation.

### API-004: Preview and confirm result cleanup

- **Statement:** The local API must separate bounded cleanup preview from
  confirmed deletion and bind confirmation to the exact reference-state
  fingerprint and full reuse keys.
- **Rationale:** Cleanup must not race with new references or active leases.
- **Acceptance criteria:** Changed reference state rejects confirmation;
  protected entries are never offered; deletion results list exact removed and
  retained keys; no Run or Attempt deletion endpoint is introduced.
- **Verification method:** Cleanup API and reference-race tests.
- **Evidence location:** To be filled during implementation.

## UI or UX impact

Detailed Workbench design belongs to SPEC-020. These requirements constrain any
execution consumer.

### UX-001: Keep execution state and analytical meaning distinct

- **Statement:** Consumers must show task progress, reuse, operational failure,
  cancellation, and retained outputs separately from analytical result status
  and limitations.
- **Rationale:** “Succeeded” must not be read as “hypothesis supported.”
- **Acceptance criteria:** Reused versus calculated is visible; partial Run
  success identifies available and blocked goals; analytical limitations remain
  beside their result and are not converted into execution errors.
- **Verification method:** SPEC-020 component and accessibility tests.
- **Evidence location:** To be filled during implementation.

### UX-002: Make replay, retry, and cancellation explicit

- **Statement:** Consumers must require clear confirmation for historical
  replay, present retry as a new Run, and show cancellation pending while a
  non-interruptible provider finishes.
- **Rationale:** These operations must not look like an in-place refresh.
- **Acceptance criteria:** Replay reasons and mode are visible; retry lineage is
  navigable; cancelling prevents new-task progress; retained results remain
  inspectable after cancellation.
- **Verification method:** SPEC-020 workflow and browser tests.
- **Evidence location:** To be filled during implementation.

### UX-003: Expose exact reuse and recovery state

- **Statement:** Consumers must show whether each result was reused or newly
  calculated, whether it is current/outdated/missing/invalid, and whether a Run
  or lease requires explicit recovery.
- **Rationale:** Hidden cache and crash behavior undermines analyst trust.
- **Acceptance criteria:** Exact reason codes are inspectable; invalid entries
  are never presented as results; interrupted state offers recovery rather than
  automatic resume; cleanup requires a preview.
- **Verification method:** SPEC-020 state, recovery, and accessibility tests.
- **Evidence location:** To be filled during implementation.

## Configuration impact

- Execution-policy v1 is a versioned application asset and runs one provider
  task per Run at a time.
- Multiple Runs may exist concurrently, subject to exact result single-flight
  leases; no user-configurable within-Run worker count is introduced initially.
- Result reuse is enabled for capabilities that declare deterministic reuse.
  Force recompute is an explicit per-Run choice, not a global freshness mode.
- No automatic retry count, timeout-based lease stealing, TTL eviction,
  background cleanup, remote worker, LLM, or API-account setting is introduced.
- Provider-specific resource limits must remain in versioned capability or
  provider policy, not mutable hidden executor defaults.

## Error handling

- Invalid, non-executable, foreign, or normally outdated Plans fail admission
  before Run creation.
- Missing or changed snapshots, providers, methods, policies, dependency
  results, schemas, and hashes fail with exact identity diagnostics; no fallback
  is attempted.
- Provider exceptions produce bounded operational failures and immutable failed
  Attempts, not analytical results.
- Invalid returned results are quarantined and never committed or reused.
- A reuse-key collision or different valid result for the same key is a
  determinism/integrity violation requiring explicit repair.
- Failed tasks block only required descendants; independent branches continue.
- Cancellation prevents new work and may remain pending until the current
  non-interruptible provider returns.
- Process interruption leaves active state visible; explicit recovery finalizes
  it and releases verified abandoned leases.
- Atomic write failure leaves the prior active Run revision current and no
  partially committed result authoritative.
- Unsupported newer Run or result schemas remain inspectable but cannot be
  executed, reused, recovered, or rewritten by older code.

## Edge cases

- A Plan becomes outdated between admission preview and Run creation.
- A normal Run is requested for a historical Plan.
- Historical replay has its exact snapshot but the exact provider version is
  unavailable.
- A provider succeeds operationally with a typed analytical unavailable result.
- Two independent goals share one dependency result.
- One branch fails while another succeeds and a third reuses a result.
- Cancellation arrives before the first task, while waiting for a lease, during
  a checkpoint-aware provider, or during a non-interruptible provider.
- Two Runs request the same absent reuse key simultaneously.
- A lease owner fails before writing an Attempt, after writing an Attempt, or
  after committing a result but before updating its Run.
- A valid cache file is moved, truncated, edited, or placed under the wrong key.
- Force recompute produces byte-different display metadata but identical
  semantic result content.
- Force recompute produces a different measurement under the same semantic key.
- An extension provider is disabled after a Plan was created.
- An Analysis is copied or relocated while no Run is active.
- A cleanup preview becomes stale because another Run references an entry.
- A result is current for an old task but outdated for the current Plan.
- A Run has all tasks reused and no provider Attempt records.
- An application restart finds a Run in `cancelling` with no live executor.

## Acceptance criteria

SPEC-017 is satisfied when:

1. Only exact executable Plans are admitted normally, with explicit controlled
   historical replay for outdated Plans.
2. Run, task, Attempt, result, operational status, and analytical status remain
   distinct and reconstructible.
3. Providers receive only exact immutable inputs and every return is validated
   before commit.
4. Execution-policy v1 schedules sequentially in stable DAG order and continues
   independent branches after failure.
5. Exact Analysis-local result reuse is content-addressed, fully validated,
   collision-safe, and independent of timestamps or result magnitude.
6. Result currency detects exact semantic mismatch without mutating results.
7. Concurrent Runs single-flight identical work without timeout-based lease
   theft.
8. Cancellation, retry, and interruption recovery preserve valid work and
   immutable history without automatic loops or in-place restart.
9. Run persistence, cleanup, compatibility, containment, and no-LLM operation
   satisfy the approved boundaries.
10. Repository governance, specification, and drift validators pass.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 through REQ-005 | Exact admission and provider contracts | Automated/inspection | Execution admission, replay, unavailable-result, and provider validation tests | `tests/test_investigation_execution.py`; execution models/providers/adapters | |
| REQ-006 through REQ-008 | Stable scheduling and exact outcomes | Automated | Successful, failed, blocked, independent-branch, and cancellation tests | `tests/test_investigation_execution.py` | |
| REQ-009 through REQ-012 | Exact reuse, integrity, and currency | Automated | Semantic key, corruption, force-recompute, and four-state currency tests | `tests/test_investigation_execution.py` | |
| REQ-013 through REQ-014 | Single-flight ownership and explicit recovery | Automated | Concurrent provider-spy, waiter cancellation, and active-owner recovery tests | `tests/test_investigation_execution.py` | |
| REQ-015 through REQ-017 | Cancellation, new-Run retry, and recovery | Automated | Cancellation, retry lineage, reuse, and interrupted-owner tests | `tests/test_investigation_execution.py` | |
| REQ-018 through REQ-020 | Immutable persistence, attachment, and cleanup | Automated | Revision, terminal attachment, reference retention, preview integrity, and cleanup tests | `tests/test_investigation_execution.py`; `tests/test_investigation_persistence.py` | |
| NFR-001 through NFR-004 | Deterministic bounded additive execution | Automated/inspection | Focused repeatability/concurrency checks and full repository discovery | `tests/test_investigation_execution.py`; full `unittest` suite | |
| SEC-001 through SEC-002 | Trusted registry and contained local files | Automated/inspection | Provider allow-list, corrupt-entry containment, dependency boundaries, and full regression suite | `tests/test_investigation_execution.py`; `tests/test_dependency_boundaries.py` | |
| DATA-001 through DATA-006 | Strict immutable execution records and lineage | Automated | Model validation, fingerprints, timestamps, cache, lease, replay, retry, and recovery tests | `tests/test_investigation_execution.py` | |
| API-001 through API-004 | Explicit idempotent start, bounded read/control, and cleanup | Automated | Local API start-token idempotency, list/read/attach, currency, and cleanup tests | `tests/test_investigation_execution.py` | |
| UX-001 through UX-003 | Status, controls, reuse, currency, and recovery presentation | Deferred | SPEC-020 component, workflow, browser, and accessibility tests | SPEC-020 | |

## Test plan

Implementation verification must include:

- strict Run, task-state, Attempt, result-envelope, failure, cancellation,
  recovery, lease, and cleanup model tests;
- normal and historical-replay admission matrices including race conditions
  between preview and creation;
- exact invocation fixtures for current Race, Qualifying, and Practice
  providers, with immutable snapshots and dependency results;
- schema, non-finite value, provenance, boundary, category, limitation, and
  fingerprint adversarial provider returns;
- repeated scheduler runs with randomized provider duration and cache layout;
- branched DAGs covering success, reuse, operational failure, blocked
  descendants, independent continuation, and every terminal Run outcome;
- reuse-key mutation tests for every included and excluded field;
- exact hits, analytical unavailable hits, corrupt entries, foreign ownership,
  collisions, force recompute, and determinism violations;
- current, outdated, missing, and invalid result-currency fixtures;
- two and several concurrent Runs contending for the same and different keys;
- cancellation at every coordination boundary and with checkpoint-aware and
  non-interruptible providers;
- process interruption at every atomic persistence boundary, explicit recovery,
  lease release, and new-Run retry lineage;
- cleanup preview/confirmation with reference and lease races;
- contained paths, relocation, traversal, symlink, provider allow-list,
  no-network, no-LLM, and bounded-payload tests;
- existing batch orchestrator, Analysis Workbench, chart, report, weekend, and
  export regression tests;
- governance, specification, and drift validation.

## Rollback plan

The Investigation executor, Run store, and shared result store remain behind
the question-led workflow. Disabling them leaves current Analysis snapshot
loading, chart generation, batch orchestration, report review, Preview, Export,
and weekend synthesis unchanged. Existing `runs/` and
`investigation-results/` content remains in place and read-only.

Rollback never rewrites terminal Runs, Attempts, or results into legacy chart
manifests, deletes leases without recovery, chooses a conflicting cache result,
or removes referenced files. If an execution or result schema is no longer
supported, its records remain inspectable as unsupported. Re-enabling the exact
compatible version can recover or reuse them under the same validation rules.

## Open questions

None. Evidence meaning, question coverage, detailed UX, publication migration,
and any later parallel or remote executor are explicitly deferred.

## Human decisions required

- [x] Approve normal execution of current Plans plus explicitly confirmed
      exact historical replay, rather than silently running outdated Plans or
      forbidding reproducibility entirely.
- [x] Approve distinct active Run coordination with immutable terminal Runs,
      append-only Attempts, and immutable shared results.
- [x] Approve an Analysis-local shared content-addressed result store for exact
      reuse across Investigations, with no initial cross-Analysis reuse.
- [x] Approve full exact reuse keys, identity-based currency, no TTL, no fuzzy
      match, and determinism violation on conflicting recomputation.
- [x] Approve sequential stable within-Run scheduling for execution-policy v1,
      while allowing concurrent Runs to coordinate through single-flight
      leases.
- [x] Approve continuing independent branches after task failure and blocking
      only required descendants.
- [x] Approve cooperative cancellation that retains committed results and
      waits for a non-interruptible current provider call.
- [x] Approve no automatic or in-place retry: every retry is a new linked Run
      with prior exact successful results reused.
- [x] Approve explicit interruption recovery and no timeout-only lease stealing
      or in-place Run resume.
- [x] Approve preview-and-confirm cleanup of unreferenced shared results only,
      with Runs, Attempts, quarantines, referenced results, and leases retained.
- [x] Approve SPEC-017 as written before implementation or SPEC-018 drafting.

Approved by Nelson Jeanrenaud in Codex on 2026-09-03, including every
recommended decision above.

## Conflict check

- **SPEC-004:** This spec reuses exact local snapshots and preserves the current
  staged chart and batch execution behavior. It adds contained Run files and an
  Analysis-level immutable result store. A targeted SPEC-004 amendment is
  required before implementation for Analysis copy/removal, storage health,
  local API ownership, and coexistence; its snapshot and chart-cache semantics
  are not reinterpreted.
- **SPEC-008 and SPEC-010 through SPEC-012:** Existing arithmetic, provider
  output schemas, quality gates, limitations, and session-specific semantics
  remain authoritative. Execution adapters cannot generalize Sprint support,
  infer hidden state, or reinterpret typed unavailable/partial results.
- **SPEC-009:** `AnalyticalResultRecord` remains the measurement authority.
  Existing finding-provider, report disposition, review, freshness, and
  publication logic is not executed or changed here.
- **SPEC-015:** Runs are contained by one Investigation and attached through
  typed stale-safe references. Shared results remain Analysis-owned immutable
  authorities and are referenced rather than copied into Investigation state.
- **SPEC-016:** Plan DAG, task identity, provider selection, parameters,
  feasibility, and Plan currency remain immutable planner authority. The
  executor cannot add, remove, reorder semantically, or repair Plan nodes.
- **SPEC-018:** This spec exposes exact result and failure references only. It
  does not create evidence edges, evaluate hypotheses, assign confidence,
  propose follow-up analysis, or promote material to publication.
- No blocking conflict or supersession is identified in this specification.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-005 | Admission, replay, status separation, invocation, and validation | `execution.py`, `execution_models.py`, `execution_providers.py`, `investigation_execution_adapters.py` | Admission, replay, unavailable-result, and provider-contract suites | Implemented and verified (non-UX slice) |
| REQ-006 through REQ-008 | Scheduling, branch failure, and Run outcome | `execution.py` | Scheduler, branch, blocking, cancellation, and outcome suites | Implemented and verified (non-UX slice) |
| REQ-009 through REQ-014 | Exact reuse, currency, determinism, concurrency, and leases | `execution_models.py`, `execution_persistence.py`, `execution.py` | Key, corruption, currency, force-recompute, race, and recovery suites | Implemented and verified (non-UX slice) |
| REQ-015 through REQ-020 | Cancellation, retry, recovery, persistence, references, and cleanup | `execution.py`, `execution_persistence.py` | Cancellation, retry, recovery, attachment, and cleanup suites | Implemented and verified (non-UX slice) |
| NFR-001 through NFR-004 | Determinism, boundedness, compatibility, and resources | Additive execution package and service/API integration | Focused execution suite plus full repository discovery | Implemented and verified (non-UX slice) |
| SEC-001 through SEC-002 | Trusted execution and local containment | Exact-version registry, dataset adapters outside core, contained stores | Registry, dependency-boundary, corruption, and regression suites | Implemented and verified (non-UX slice) |
| DATA-001 through DATA-006 | Run, Attempt, result, coordination, lease, and lineage models | `execution_models.py`, `execution_persistence.py` | Strict model, fingerprint, timestamp, identity, and race suites | Implemented and verified (non-UX slice) |
| API-001 through API-004 | Run start/read/control and cleanup APIs | `analysis/workspace.py`, `ui/server.py` | Request-token start, list/read, mutation, currency, and cleanup API suites | Implemented and verified (non-UX slice) |
| UX-001 through UX-003 | Status separation, explicit control, reuse, and recovery | Deferred to SPEC-020 | Component, workflow, browser, and accessibility suites | Contract implemented; presentation remains owned by SPEC-020 |

## Implementation notes

Implementation began on 2026-09-07 after Nelson Jeanrenaud validated and
closed SPEC-016. The approved implementation plan is:

1. Add strict frozen execution, invocation, result-envelope, attempt, lease,
   cleanup, and bounded inspection models with complete semantic identities.
2. Add an exact-version provider registry plus built-in Race, Qualifying, and
   Practice adapters that receive only immutable invocation input and exact
   snapshot data.
3. Add contained atomic Run, Attempt, quarantine, shared-result, and lease
   persistence with validation, content-addressed reuse, determinism checks,
   and explicit interruption recovery.
4. Add the sequential stable DAG executor, admission and historical replay,
   independent-branch failure handling, cooperative cancellation, explicit
   retry, Run attachment, result currency, and preview/confirm cleanup.
5. Expose bounded local service and API operations without changing the legacy
   staged chart workflow, then add focused concurrency, corruption, lifecycle,
   security, and regression tests.
6. Run focused and full tests plus governance, specification, drift, compile,
   and whitespace validation; update the verification matrix and traceability.

SPEC-018 evidence evaluation, SPEC-019 catalogue behavior, SPEC-020 UI, and
SPEC-021 rollout remain excluded.

The non-UX implementation checkpoint completed on 2026-09-07. It adds strict
execution records, exact-version provider admission, immutable Run/Attempt and
shared-result persistence, stable sequential DAG scheduling, exact reuse and
four-state currency, collision quarantine, single-flight coordination,
cooperative cancellation, explicit retry/recovery, request-token idempotency,
Run attachment, cleanup preview/confirmation, and bounded local APIs. Concrete
dataset adapters cover the registered Race session-spine, Qualifying, and
Practice providers; an exact capability/provider version without a registered
adapter is rejected with a typed admission diagnostic and is never silently
substituted.

Focused execution verification passes 13 tests. Final full repository
discovery passes 261 tests with the existing privileged Windows symlink fixture
skipped. Python compilation, governance, specification, drift, and whitespace
validation pass. Existing FastF1 cached-file ResourceWarnings and NumPy/Pandas
timedelta deprecation warnings remain non-failing. The separately governed UI
evidence remains assigned to SPEC-020.

Nelson Jeanrenaud validated the SPEC-017 implementation in Codex on 2026-09-07
and authorized lifecycle closeout. The implementation is therefore marked
Implemented; SPEC-020 retains ownership of the deferred presentation,
browser, and accessibility evidence without reopening this execution
authority.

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
