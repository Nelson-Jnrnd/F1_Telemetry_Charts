---
doc_type: spec
spec_id: SPEC-016
title: Deterministic Capability Registry, Feasibility, and Planner
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - analytical_capability_registry
  - feasibility_preflight
  - investigation_planner
  - analysis_plan_persistence
  - provider_adapters
affected_interfaces:
  - local capability inspection API
  - local planning API
  - Investigation authority references
  - Analysis snapshot metadata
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
conflicts_with: []
last_verified_at: 2026-09-07
---

# SPEC-016: Deterministic Capability Registry, Feasibility, and Planner

## Summary

This spec defines how the application declares reusable analytical
capabilities, checks whether a bounded analytical request can be answered from
exact loaded snapshots, and produces an immutable deterministic plan before
any provider runs. A plan is a versioned dependency graph of typed analytical
tasks, not a chart list and not an execution record. Free-form wording never
selects a provider by itself; a plan requires analyst-confirmed goals or a
versioned catalogue mapping. Ambiguous analytical choices remain visible,
unavailable and non-identifiable requests retain reason codes, and planning
performs no network access, measurement calculation, chart rendering, or LLM
operation.

## Context

SPEC-004 owns Analysis sessions, current local snapshot references, snapshot
hashes, dataset loading, the chart-oriented `RecipeRegistry`, and the existing
staged generation pipeline. SPEC-008 adds deterministic race-strategy recipes
and analytical methods. SPEC-009 owns typed analytical result authority,
report assessment, review, and publication evidence semantics. SPEC-010
through SPEC-012 add Race, Qualifying, and Practice result providers and
session-specific limitations.

Those contracts expose useful analytical operations, but the current
`RecipeRegistry` describes renderable chart templates and the current
SPEC-009 provider catalogue describes how completed result types become report
findings. Neither declares the complete data, parameter, result, limitation,
dependency, and implementation contract needed to determine whether an
investigative question is plan-ready.

SPEC-014 requires deterministic-first question-led analysis with no LLM
dependency. SPEC-015 provides exact immutable question revisions and contained
locations for later authority records. This specification owns capability
declarations, planning requests, metadata-only feasibility, deterministic
provider resolution, immutable plan construction, plan identity, and plan
currency comparison. SPEC-017 owns execution, result reuse, cache behavior,
freshness of executed results, progress, cancellation, retry, concurrency, and
partial failure.

## Problem statement

A question cannot safely become an ad hoc sequence of chart commands. The
system needs to know which typed analytical result is requested, which exact
provider and method version can produce it, what source coverage and parameters
are required, and which prerequisite results must exist first. Without a
separate registry and deterministic planner, UI order, plugin discovery order,
defaults, output values, or free-form language could silently choose analytical
scope and bias the investigation.

Planning must also fail usefully. Missing analyst choices, absent data,
insufficient coverage, unsupported session types, and claims that public data
cannot identify are different conditions. They must not be collapsed into an
execution failure or hidden by fetching different data, widening an interval,
or selecting another provider.

## Goals

- Declare analytical capabilities independently of chart recipes and report
  finding providers.
- Describe exact semantic result contracts, inputs, parameters, dependencies,
  methods, limitations, and version identities.
- Resolve analyst-confirmed goals into providers without inspecting calculated
  outputs or using discovery order.
- Preflight exact loaded snapshot metadata and declared coverage without
  loading or calculating analytical data.
- Preserve missing input, degraded coverage, unavailability, and
  non-identifiability as distinct typed planning outcomes.
- Build a bounded immutable directed acyclic graph with deterministic task and
  plan identities.
- Retain parameter origin and make consequential defaults require human
  confirmation.
- Support built-in capabilities and explicitly enabled extensions without
  allowing an extension to silently replace a built-in default.
- Make plan currency and replanning reasons reproducible from exact semantic
  identities.
- Keep execution, evidence evaluation, catalogue copy, rendering, and UI state
  outside the planner's authority.

## Non-goals

- Executing providers or calculating any analytical measurement.
- Defining task scheduling, result caching or reuse, retries, cancellation,
  concurrency, progress, partial execution, or result freshness; SPEC-017 owns
  them.
- Defining evidence-edge roles, hypothesis evaluation, confidence, promotion,
  or gap-resolution proposals; SPEC-018 owns them.
- Freezing question-template wording or initial Race, Qualifying, and Practice
  coverage; SPEC-019 owns the catalogue and its mappings.
- Defining the investigation UI or mobile behavior; SPEC-020 owns them.
- Defining publication migration, legacy navigation, feature flags, or rollout;
  SPEC-021 owns them.
- Replacing the chart `RecipeRegistry`, the SPEC-009 finding-provider registry,
  typed analytical result schemas, or session-specific analytical policy.
- Treating a rendering recipe, report disposition, evidence evaluation, or
  output magnitude as an analytical capability.
- Deriving analytical goals from unrestricted natural-language interpretation.
- Fetching FastF1 data, choosing a newer snapshot, or repairing missing source
  data during planning.
- Counterfactual strategy simulation, setup attribution, fuel correction,
  damage inference, deployment-mode analysis, or causal inference.
- LLM provider discovery, model selection, prompts, responses, or cost policy.

## Users or actors

- **Motorsport analyst:** confirms analytical goals and consequential choices,
  pins an eligible alternative when needed, and requests a plan.
- **Question catalogue:** later supplies versioned goal mappings and proposed
  analytical defaults for explicit analyst confirmation.
- **Capability contributor:** declares a validated built-in or explicitly
  enabled extension capability and its deterministic contracts.
- **Feasibility service:** inspects declarations and exact snapshot metadata
  without executing providers or loading remote data.
- **Deterministic planner:** resolves goals, canonicalizes parameters, expands
  dependencies, and writes one immutable plan.
- **Execution service:** later consumes only executable plan nodes and owns all
  run and result state.
- **Bounded read-only consumer:** lists capabilities and inspects feasibility or
  plan diagnostics without code-execution authority.

## Authoritative concepts

### Separate registries and authority

The `AnalyticalCapabilityRegistry` is separate from both the chart
`RecipeRegistry` and the SPEC-009 finding-provider catalogue. A capability
declares how a semantic typed analytical result can be produced. It may name
zero or more compatible rendering recipes, but a chart recipe cannot establish
capability identity, feasibility, analytical parameters, or result authority.

An analytical capability adapter may expose an implemented calculation from
SPEC-008 or SPEC-010 through SPEC-012. The adapter does not weaken or duplicate
the governing result schema, provider-owned quality rules, limitations,
reportability, or provenance. `analysis_provider_id` in this specification
identifies the measurement-producing implementation and is distinct from a
SPEC-009 finding `provider_id`.

### Capability descriptor

Every capability descriptor contains:

- stable `capability_id` and positive `capability_version`;
- descriptor schema version and source classification `built_in` or
  `extension`;
- stable `analysis_provider_id` and positive provider version;
- exact method and policy IDs and versions used by the provider;
- semantic result type and result-schema version;
- measurement category and supported competitive-session types;
- typed subject, comparator, scope, and parameter contracts;
- parameter units, bounds, allowed values, canonicalization rules, and default
  classification;
- required snapshot dataset fields, metadata, coverage predicates, and quality
  preconditions;
- zero or more dependency goal contracts with parameter projections;
- output contract, declared degraded modes, limitations, and
  non-identifiable claim classes;
- deterministic resource expectation class; and
- optional compatible rendering recipe IDs that carry no analytical authority.

Display names, descriptions, icons, UI ordering, and rendering choices are not
part of the semantic capability fingerprint. Every field that can change
provider resolution, feasibility, parameters, dependencies, measurements,
quality, limitations, or output meaning is semantic and versioned.

### Goal and planning request

A planning goal requests a semantic result type and schema version for an exact
scope. A `PlanningRequest` contains:

- the exact Investigation and Question revision IDs and question fingerprint;
- zero or more goal contracts and their origin, where zero is allowed only to
  produce a non-executable `needs_input` attempt;
- exact session, subject, comparator, interval, and other parameter bindings;
- confirmation records for catalogue proposals or analytical choices;
- an optional explicitly pinned capability ID and version per goal; and
- the exact Analysis session and current snapshot references being preflighted.

Goal origin is `analyst_selection` or `catalogue_mapping`. A catalogue mapping
must carry its template ID and version and must already have been confirmed by
the analyst as required by SPEC-015. Free-form question text alone never
produces a goal or provider choice. If neither an analyst-confirmed goal nor a
versioned catalogue mapping exists, the outcome is `needs_input`.

### Parameter binding and defaults

Every capability parameter classifies its default as `none`,
`safe_technical`, or `analytical_choice`:

- `none` requires a supplied or deterministically derived value;
- `safe_technical` may be applied automatically only when it cannot change the
  question's subjects, comparator, interval, evidence inclusion, measurement
  meaning, or conclusion direction; and
- `analytical_choice` is only a proposal and requires explicit analyst
  confirmation before the plan can be executable.

For each parameter the planner applies one value using this precedence:

1. explicit analyst selection;
2. analyst-confirmed catalogue proposal;
3. a deterministic derivation under a declared rule ID and version; then
4. a declared `safe_technical` capability default.

Conflicting values at the same precedence, unconfirmed analytical defaults,
out-of-range values, incompatible units, and failed derivations produce
`needs_input`. Canonical parameters retain value, unit, origin, confirmation or
derivation provenance, and canonicalization version. Planning never searches
intervals or parameter values for a favourable result.

### Capability selection and ambiguity

Eligibility is determined only from the requested goal contract, supported
session type, parameter contract, declared snapshot requirements, extension
enablement, and explicit pin. The registry may declare at most one enabled
built-in default for a given semantic result contract and supported scope.

If the analyst pins an eligible capability, that exact version is selected. If
there is no pin, one eligible declared built-in default may be selected. If
there are multiple eligible alternatives and no unique default, planning
returns `needs_input` with the candidate identities and material differences.
Discovery order, display order, capability ID sorting, plugin order, execution
speed, cached availability, and previously observed result values are never
tie-breakers.

An extension is disabled by default for planning. Enabling it makes it an
eligible alternative but never changes the declared built-in default or an
existing plan. In the initial programme, selecting an extension requires an
explicit exact capability pin in each PlanningRequest; there is no global
extension-default promotion.

### Feasibility preflight

Preflight reads only validated capability descriptors, the PlanningRequest,
SPEC-004 session and snapshot metadata, dataset hashes, declared field
inventory, coverage summaries, and quality metadata. It does not call FastF1,
open the network, load full lap or telemetry payloads, run analytical provider
code, render charts, or calculate a measurement.

Each candidate or planned node receives one feasibility state:

- `feasible` — all declared inputs and coverage predicates are satisfied;
- `degraded` — the provider declares a safe degraded mode and the exact
  limitation is retained;
- `needs_input` — an analyst choice, confirmation, unambiguous binding, or
  explicit snapshot selection is missing;
- `unavailable` — required recorded data or a supported provider is absent; or
- `not_identifiable` — the requested claim class cannot be identified from the
  declared evidence even if all available inputs are loaded.

Every non-feasible state contains stable reason codes, affected fields or
requirements, and bounded human-readable details. Core reason codes include
`missing_goal`, `unsupported_session_type`, `missing_required_parameter`,
`unconfirmed_analytical_choice`, `ambiguous_capability`, `missing_snapshot`,
`missing_dataset_field`, `insufficient_coverage`, `incompatible_scope`,
`policy_limit_exceeded`, and `non_identifiable_claim`. Session-specific specs
and SPEC-019 may add namespaced reason codes without changing these meanings.

### Immutable analysis plan

Every planning attempt produces one immutable `AnalysisPlan`, including
attempts that need input or cannot proceed. Plan outcome is `ready`,
`degraded`, `needs_input`, `unavailable`, or `not_identifiable`. Only `ready`
and `degraded` plans may be offered to SPEC-017 for execution.

Outcome aggregation retains every diagnostic and applies this deterministic
precedence across required goals and dependencies: `not_identifiable`, then
`needs_input`, then `unavailable`, then `degraded`, then `ready`. An optional
dependency may be absent only when the selected capability explicitly declares
the corresponding degraded mode; otherwise every requested goal and dependency
is required. A non-executable multi-goal request is not partially offered for
execution; the analyst may create a new narrower PlanningRequest.

An executable plan contains a directed acyclic graph of `AnalysisTaskNode`
records. Each node contains its exact capability, analysis provider, method,
policy, result-contract, snapshot, canonical parameter, dependency, feasibility,
limitation, and resource-expectation identities. Nodes with the same complete
semantic identity are deduplicated. Dependency order is a stable topological
order using task identity only after dependency constraints are satisfied.

The initial planner policy permits at most 32 unique task nodes and a maximum
dependency depth of 8. Exceeding either limit produces `unavailable` with
`policy_limit_exceeded`; the planner does not truncate the graph. Cycles,
missing dependency projections, incompatible result versions, or conflicting
canonical bindings make the plan invalid and prevent persistence.

### Deterministic identity and plan currency

The `planner_policy_id` and positive `planner_policy_version` govern
resolution, binding, graph expansion, limits, ordering, and fingerprints. A
task fingerprint is SHA-256 over its complete canonical semantic input; its
task ID is `task-` plus the full 64-character fingerprint. A plan fingerprint
is SHA-256 over the plan schema version, planning request, exact question and
snapshot identities, registry fingerprint, planner policy, canonical ordered
nodes and edges, outcome, and semantic diagnostics. Its plan ID is `plan-` plus
the full 64-character fingerprint.

Repeated planning from identical semantic inputs produces the same plan ID and
byte-equivalent semantic content. Timestamps and display-only text do not enter
fingerprints. Different question content, goals, confirmations, parameters,
snapshot dataset hashes, descriptor semantics, provider/method/policy versions,
dependencies, limits, or outcomes produce different identities.

Plan currency is derived without mutating the plan. It is `current` only when
the exact Question fingerprint, PlanningRequest, registry fingerprint, planner
policy, capability/provider/method/policy versions, snapshot IDs and dataset
hashes, canonical parameters, and dependencies still match. Otherwise it is
`outdated` with mismatch reason codes. SPEC-017 owns whether prior executed
results may be reused and how result freshness propagates.

### Contained persistence

Plans are stored additively beneath the owning SPEC-015 Investigation:

```text
<analysis-root>/
  investigations/
    <investigation-id>/
      plans/
        <plan-id>/
          plan.json
```

The content-addressed plan file is written atomically and never overwritten
with different bytes. The Investigation attaches or detaches the exact typed
plan reference through SPEC-015 stale-write-safe operations. A successfully
written plan that was not attached because of a stale Investigation write
remains a recoverable orphan; it is not silently adopted or deleted.

## Functional requirements

### REQ-001: Maintain a separate analytical capability registry

- **Statement:** The system must maintain an `AnalyticalCapabilityRegistry`
  whose entries describe measurement-producing capabilities independently of
  chart recipes and report finding providers.
- **Rationale:** A renderable artifact or publication adapter does not define
  whether a typed analytical result can be planned.
- **Acceptance criteria:** A capability may have zero or many rendering recipe
  references; removing a renderer does not remove the capability; the registry
  does not register SPEC-009 finding-provider callables as analytical
  providers; tests reject cross-registry identity substitution.
- **Verification method:** Registry schema, boundary, and integration tests.
- **Evidence location:** To be filled during implementation.

### REQ-002: Declare the complete capability contract

- **Statement:** Every capability must declare the versioned semantic result,
  scope, parameter, data, coverage, dependency, provider, method, policy,
  limitation, degraded-mode, non-identifiability, and resource contracts listed
  in this specification.
- **Rationale:** Feasibility and reproducibility require more than a provider
  name and required field list.
- **Acceptance criteria:** Missing semantic fields reject registration; display
  metadata is separable from the semantic fingerprint; adapters for existing
  Race, Qualifying, and Practice results retain their governing schema and
  policy versions.
- **Verification method:** Descriptor validation and adapter contract tests.
- **Evidence location:** To be filled during implementation.

### REQ-003: Version all semantic changes

- **Statement:** Any descriptor change that can alter eligibility, binding,
  dependencies, calculations, quality, limitations, or output meaning must
  increment the capability or referenced provider/method/policy version and
  change the registry fingerprint.
- **Rationale:** Reusing an identity for changed meaning makes plans and later
  results irreproducible.
- **Acceptance criteria:** Semantic mutation under an existing version is
  rejected; display-only changes preserve the semantic fingerprint; versioned
  fixture comparisons enumerate the changed field.
- **Verification method:** Registry-version and fingerprint tests.
- **Evidence location:** To be filled during implementation.

### REQ-004: Require an explicit planning goal

- **Statement:** Planning must require at least one analyst-selected goal or
  analyst-confirmed versioned catalogue mapping in addition to the exact
  Question revision.
- **Rationale:** Deterministic code cannot infer an analytical operation safely
  from unrestricted question wording.
- **Acceptance criteria:** Free-form text alone returns `needs_input` with
  `missing_goal`; catalogue origin includes template ID/version and confirmation;
  analyst origin is explicit; no LLM or heuristic text classifier is called.
- **Verification method:** Planning-request and no-goal tests.
- **Evidence location:** To be filled during implementation.

### REQ-005: Resolve capabilities without outcome-based selection

- **Statement:** The planner must resolve each goal by exact contract,
  eligibility, explicit pin, and unique declared default only, never by
  discovery order or calculated output.
- **Rationale:** Selecting whichever provider or interval produces the strongest
  result creates hidden confirmation bias.
- **Acceptance criteria:** An eligible pin wins; one unique built-in default is
  deterministic; unresolved alternatives return `ambiguous_capability`; registry
  order and prior result values do not affect selection.
- **Verification method:** Resolution permutation and adversarial selection
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-006: Keep extensions opt-in and non-preemptive

- **Statement:** Extension capabilities must be disabled for planning by
  default and must not replace a built-in default merely by being enabled or
  discovered.
- **Rationale:** Adding a plugin must not silently change an existing analytical
  plan.
- **Acceptance criteria:** Enabling an extension exposes it as an alternative;
  existing unpinned planning remains on the built-in default; extension default
  selection requires an exact per-request pin; disabling it leaves historical
  plans readable.
- **Verification method:** Extension enablement, ordering, and compatibility
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-007: Canonicalize parameters with provenance

- **Statement:** The planner must bind every parameter through the approved
  precedence and persist canonical value, unit, origin, and confirmation or
  derivation provenance.
- **Rationale:** Reproducibility requires knowing both the selected value and
  why it was selected.
- **Acceptance criteria:** Equivalent unit inputs canonicalize identically;
  precedence is stable; conflicting or invalid bindings return `needs_input`;
  derived values include rule and source fingerprints.
- **Verification method:** Parameter truth-table, unit, and provenance tests.
- **Evidence location:** To be filled during implementation.

### REQ-008: Require confirmation for analytical defaults

- **Statement:** A default that can affect subjects, comparator, interval,
  inclusion, measurement meaning, or conclusion direction must be classified
  `analytical_choice` and may not enter an executable plan without explicit
  analyst confirmation.
- **Rationale:** Silent analytical defaults can favour one interpretation.
- **Acceptance criteria:** Unconfirmed analytical choices produce
  `unconfirmed_analytical_choice`; safe technical defaults pass only the
  declared neutrality checks; interval search and result-maximizing defaults
  are prohibited.
- **Verification method:** Default-classification and confirmation tests.
- **Evidence location:** To be filled during implementation.

### REQ-009: Preflight exact local snapshot metadata only

- **Statement:** Feasibility preflight must inspect the exact referenced
  SPEC-004 snapshot metadata, hashes, field inventory, coverage, and quality
  summaries without fetching or calculating data.
- **Rationale:** Planning should reveal missing evidence rather than changing
  the data basis invisibly.
- **Acceptance criteria:** Missing snapshots and fields receive distinct reason
  codes; no network, FastF1 gateway, full dataset load, provider execution, or
  chart renderer is called; the plan records the exact snapshot ID and dataset
  hash.
- **Verification method:** Gateway-spy, I/O-boundary, and feasibility tests.
- **Evidence location:** To be filled during implementation.

### REQ-010: Preserve five feasibility states

- **Statement:** Every candidate and planned node must receive exactly one of
  `feasible`, `degraded`, `needs_input`, `unavailable`, or
  `not_identifiable`, with stable reason codes for any non-feasible state.
- **Rationale:** Missing human input, missing data, safe degradation, and
  epistemic impossibility require different responses.
- **Acceptance criteria:** State transitions follow deterministic truth tables;
  `degraded` names the retained limitation; `not_identifiable` cannot be
  represented as data absence; execution failure states do not appear.
- **Verification method:** Feasibility truth-table and schema tests.
- **Evidence location:** To be filled during implementation.

### REQ-011: Expand dependencies into a valid DAG

- **Statement:** The planner must recursively expand declared dependency goals,
  project canonical parameters, deduplicate identical semantic tasks, and
  produce an acyclic dependency graph.
- **Rationale:** Multi-result questions need reproducible dependency handling
  without duplicated computation or hidden ordering.
- **Acceptance criteria:** Identical nodes occur once; all references resolve;
  cycles, incompatible versions, and missing projections reject the plan; stable
  topological order is independent of registration order.
- **Verification method:** Graph, cycle, deduplication, and permutation tests.
- **Evidence location:** To be filled during implementation.

### REQ-012: Enforce bounded planning

- **Statement:** Planner policy v1 must reject graphs containing more than 32
  unique nodes or dependency depth greater than 8 without truncation.
- **Rationale:** Planning must remain inspectable and cannot become an
  unbounded autonomous analysis loop.
- **Acceptance criteria:** Boundary-size graphs succeed; one-over-limit graphs
  return `unavailable` and `policy_limit_exceeded`; no partial graph is offered
  for execution.
- **Verification method:** Planner limit and adversarial graph tests.
- **Evidence location:** To be filled during implementation.

### REQ-013: Produce an immutable plan for every valid attempt

- **Statement:** Every structurally valid planning attempt must produce and
  retain one immutable `AnalysisPlan`, including non-executable outcomes.
- **Rationale:** Missing and rejected paths are part of the investigation audit,
  not transient UI messages.
- **Acceptance criteria:** Outcomes are `ready`, `degraded`, `needs_input`,
  `unavailable`, or `not_identifiable`; only the first two are executable;
  changing an input creates a new plan rather than editing the prior plan.
- **Verification method:** Plan lifecycle and immutability tests.
- **Evidence location:** To be filled during implementation.

### REQ-014: Use complete deterministic task and plan identities

- **Statement:** Task and plan IDs and fingerprints must be derived from the
  complete canonical semantic inputs and version identities defined here.
- **Rationale:** Later execution and reuse require exact, collision-resistant
  plan identity.
- **Acceptance criteria:** Identical inputs produce the same full SHA-256-based
  IDs and byte-equivalent semantic content; every material change produces a
  new identity; timestamps and display text do not affect identity.
- **Verification method:** Golden fingerprint and semantic-mutation tests.
- **Evidence location:** To be filled during implementation.

### REQ-015: Derive plan currency without mutation

- **Statement:** The system must compare an immutable plan with current
  question, request, registry, policy, capability, provider, method, snapshot,
  parameter, and dependency identities and return `current` or `outdated` with
  exact mismatch reasons.
- **Rationale:** Analysts must know when replanning is required without
  rewriting history or conflating plan currency with result freshness.
- **Acceptance criteria:** Each governed identity can independently make a plan
  outdated; display-only changes do not; comparison never updates the plan or
  decides result reuse.
- **Verification method:** Currency reason-matrix tests.
- **Evidence location:** To be filled during implementation.

### REQ-016: Persist plans inside their Investigation

- **Statement:** Every plan must be atomically stored at the contained
  content-addressed location defined here and referenced through SPEC-015
  stale-write-safe operations.
- **Rationale:** Plans need durable exact authority without expanding legacy
  `analysis.json` or becoming a second workspace.
- **Acceptance criteria:** A plan file is never overwritten with different
  bytes; path containment and ownership are validated; stale attachment leaves
  a visible recoverable orphan; opening a legacy Analysis writes nothing.
- **Verification method:** Persistence, path, atomic-write, and stale-attach
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-017: Preserve unavailable and non-identifiable requests

- **Statement:** The planner must retain the original goals and exact reasons
  when a request is unavailable or not identifiable and must not substitute a
  different question, scope, provider, or claim.
- **Rationale:** Silent substitution hides evidential limits and can turn a
  descriptive result into unsupported causality.
- **Acceptance criteria:** The blocked plan remains inspectable; any suggested
  alternative is informational and requires a new confirmed PlanningRequest;
  counterfactual or hidden-state causal goals never become descriptive claims
  automatically.
- **Verification method:** Unsupported-goal and substitution-resistance tests.
- **Evidence location:** To be filled during implementation.

### REQ-018: Keep planning independent of LLM availability

- **Statement:** Capability discovery, preflight, parameter binding, provider
  resolution, graph construction, persistence, inspection, and currency checks
  must operate locally without an LLM or API account.
- **Rationale:** Optional AI cannot become an availability or correctness
  dependency of deterministic analysis.
- **Acceptance criteria:** The full planning test suite passes with no model
  configuration, credentials, or network; plan schemas contain no prompt,
  response, model, token, or cost fields.
- **Verification method:** Dependency, environment, and no-network tests.
- **Evidence location:** To be filled during implementation.

## Non-functional requirements

### NFR-001: Deterministic registry and planning

- **Statement:** Registry validation, fingerprints, feasibility, resolution,
  parameter binding, graph ordering, plan serialization, and currency checks
  must be deterministic for identical semantic inputs and versions.
- **Rationale:** Reproducibility is the basis for trustworthy result reuse and
  review.
- **Acceptance criteria:** Cross-process and cross-platform fixtures produce
  equivalent semantic fingerprints and ordering; locale, insertion order, and
  wall-clock time do not affect output.
- **Verification method:** Repeatability, randomized-order, locale, and
  cross-platform fixture tests.
- **Evidence location:** To be filled during implementation.

### NFR-002: Bounded inspection and diagnostics

- **Statement:** Capability lists, ambiguity candidates, preflight diagnostics,
  and plan inspection must be paginated or bounded; one response may return at
  most 100 diagnostic entries and must report truncation and total count.
- **Rationale:** Malformed or extension-heavy registries must not create
  unbounded memory or UI payloads.
- **Acceptance criteria:** Stable ordering and continuation preserve all items;
  truncation is explicit; planner node and depth limits remain separately
  enforced.
- **Verification method:** Scale, pagination, and payload-bound tests.
- **Evidence location:** To be filled during implementation.

### NFR-003: Backward-readable additive adoption

- **Statement:** Introducing the registry and plan store must not rewrite
  legacy `analysis.json`, snapshot datasets, charts, result records, findings,
  reports, or exports during read or planning.
- **Rationale:** Question-led planning must coexist with implemented workflows
  until SPEC-021 authorizes migration.
- **Acceptance criteria:** Legacy fixtures remain byte-equivalent after read and
  preflight; disabling the feature leaves existing workflows readable; newer
  unsupported plan schemas do not block Analysis open.
- **Verification method:** Compatibility, byte-equivalence, and feature-off
  tests.
- **Evidence location:** To be filled during implementation.

### NFR-004: Cheap metadata-only preflight

- **Statement:** Preflight must remain proportional to descriptor and snapshot
  metadata size rather than lap or telemetry row count.
- **Rationale:** Feasibility should be safe to repeat interactively before an
  expensive run.
- **Acceptance criteria:** Tests verify no full dataset parsing and stable
  response bounds across small and large snapshot payloads; performance budgets
  are fixed in the implementation plan before coding.
- **Verification method:** Instrumented I/O and performance tests.
- **Evidence location:** To be filled during implementation.

## Security and privacy considerations

### SEC-001: Treat descriptor and planning content as inert data

- **Statement:** Registry descriptors, question text, parameter labels,
  diagnostics, and extension metadata must be validated as bounded inert data
  and must not supply import paths, commands, templates, or executable code.
- **Rationale:** A registry inspection or planning request must not become a
  code-execution path.
- **Acceptance criteria:** Unknown fields and executable references are
  rejected; display content is escaped by consumers; planning never evaluates
  strings or dynamically imports a request-provided target.
- **Verification method:** Schema, injection, and dynamic-import boundary tests.
- **Evidence location:** To be filled during implementation.

### SEC-002: Enforce local ownership and contained paths

- **Statement:** Planning and plan persistence must validate Analysis,
  Investigation, Question, session, snapshot, capability-source, and file-path
  ownership before reading or writing.
- **Rationale:** Cross-Analysis references and path traversal could expose or
  corrupt unrelated local work.
- **Acceptance criteria:** Foreign IDs, absolute plan paths, traversal,
  symlinks escaping the Analysis root, and mismatched fingerprints are rejected;
  preflight performs no remote request.
- **Verification method:** Ownership, traversal, symlink, and network-spy tests.
- **Evidence location:** To be filled during implementation.

## Data model impact

### DATA-001: Define a versioned CapabilityDescriptor

- **Statement:** A strict `CapabilityDescriptor` model must represent the full
  declaration and semantic/display split defined in this specification.
- **Rationale:** Registry validation and fingerprints need a canonical typed
  input.
- **Acceptance criteria:** Unknown fields are rejected; all semantic nested
  contracts are versioned; round-trip and semantic-fingerprint fixtures pass.
- **Verification method:** Model, round-trip, and fingerprint tests.
- **Evidence location:** To be filled during implementation.

### DATA-002: Define a versioned PlanningRequest

- **Statement:** A strict `PlanningRequest` model must bind one exact Question
  revision to confirmed goals, parameters, pins, and exact session/snapshot
  references with origin provenance.
- **Rationale:** The planner needs an auditable input separate from free-form
  wording and UI state.
- **Acceptance criteria:** Missing question fingerprints, unconfirmed catalogue
  mappings, invalid pins, unresolved ownership, and ambiguous bindings fail or
  produce the specified `needs_input` outcome; the request round-trips.
- **Verification method:** Model and planning-input tests.
- **Evidence location:** To be filled during implementation.

### DATA-003: Define typed feasibility diagnostics

- **Statement:** A strict feasibility model must store state, stable reason
  code, affected contract path, bounded detail, and declared limitation or
  recovery input where applicable.
- **Rationale:** A string error cannot reliably distinguish evidential and
  operational planning boundaries.
- **Acceptance criteria:** Every non-feasible state has at least one diagnostic;
  reason/state combinations validate; catalogue-specific codes are namespaced;
  execution statuses are rejected.
- **Verification method:** Diagnostic schema and truth-table tests.
- **Evidence location:** To be filled during implementation.

### DATA-004: Define immutable AnalysisPlan and AnalysisTaskNode models

- **Statement:** Strict versioned models must represent plan identity, input
  authorities, outcome, canonical nodes and edges, feasibility, limitations,
  and deterministic ordering.
- **Rationale:** Execution requires a fully specified immutable contract rather
  than planner-internal objects.
- **Acceptance criteria:** IDs match recomputed fingerprints; references and DAG
  validate; non-executable outcomes cannot masquerade as executable; unknown
  fields and in-place mutation are rejected.
- **Verification method:** Schema, graph, fingerprint, and immutability tests.
- **Evidence location:** To be filled during implementation.

### DATA-005: Preserve exact version and provenance identity

- **Statement:** Registry, request, feasibility, task, and plan records must
  retain the exact schema, planner, capability, provider, method, policy,
  catalogue mapping, derivation rule, question, snapshot, and dataset versions
  or fingerprints relevant to their meaning.
- **Rationale:** Later execution cannot reconstruct authority from whatever is
  current at reopen time.
- **Acceptance criteria:** Removing any required identity fails validation;
  version changes affect the appropriate fingerprint; display-only fields do
  not.
- **Verification method:** Required-identity and mutation-matrix tests.
- **Evidence location:** To be filled during implementation.

## API impact

### API-001: Inspect capabilities and feasibility locally

- **Statement:** The local API must support bounded capability inspection and
  metadata-only feasibility for one validated PlanningRequest without running a
  provider.
- **Rationale:** Analysts and the Workbench need to resolve missing choices
  before creating an execution contract.
- **Acceptance criteria:** Responses use typed descriptors and diagnostics,
  stable ordering, and pagination; unsupported versions are explicit; gateway
  and provider spies remain unused.
- **Verification method:** Local API contract and dependency-spy tests.
- **Evidence location:** To be filled during implementation.

### API-002: Create or retrieve an immutable plan

- **Statement:** The local planning API must validate one request, return the
  deterministic plan, atomically create it if absent, and return the existing
  byte-equivalent plan when the same ID already exists.
- **Rationale:** Retried planning should be idempotent and must not create
  mutable duplicates.
- **Acceptance criteria:** Same request returns the same plan reference;
  collision or byte mismatch is an integrity error; no provider execution or
  Investigation mutation is hidden inside plan creation.
- **Verification method:** API idempotency, collision, and boundary tests.
- **Evidence location:** To be filled during implementation.

### API-003: Compare plan currency and attach references explicitly

- **Statement:** The local API must expose read-only plan-currency comparison
  and a separate SPEC-015 stale-safe operation for attaching the exact plan
  reference to its Investigation.
- **Rationale:** Currency inspection and user-owned record mutation have
  different authority and concurrency behavior.
- **Acceptance criteria:** Comparing never writes; attaching requires expected
  Investigation revision/fingerprint; stale attachment preserves the plan and
  returns the refresh identity.
- **Verification method:** API read/write separation and concurrency tests.
- **Evidence location:** To be filled during implementation.

## UI or UX impact

Detailed Workbench behavior belongs to SPEC-020. These requirements constrain
any consumer of the planning contracts.

### UX-001: Show analytical choices before planning

- **Statement:** A planning surface must expose goal origin, consequential
  parameter proposals, capability ambiguity, extension source, and required
  confirmation before producing an executable plan.
- **Rationale:** Deterministic internals do not help if material choices remain
  invisible to the analyst.
- **Acceptance criteria:** An analyst can distinguish explicit, catalogue,
  derived, and safe-default bindings; no ambiguous or unconfirmed choice is
  presented as ready.
- **Verification method:** SPEC-020 component and browser tests.
- **Evidence location:** To be filled during implementation.

### UX-002: Distinguish planning outcomes clearly

- **Statement:** Consumers must distinguish ready, degraded, needs-input,
  unavailable, and not-identifiable outcomes and expose their exact reasons
  without using execution-failure language.
- **Rationale:** The analyst needs an appropriate next action for each boundary.
- **Acceptance criteria:** Degraded limitations remain visible; missing input is
  actionable; unavailable data and non-identifiable claims are not conflated;
  blocked plans remain inspectable.
- **Verification method:** SPEC-020 state and accessibility tests.
- **Evidence location:** To be filled during implementation.

### UX-003: Preserve plan identity and currency

- **Statement:** Consumers must identify the exact plan and show when it is
  outdated before execution, without editing or replacing the historical plan.
- **Rationale:** Analysts must not unknowingly run a plan for an older question,
  snapshot, provider, or policy.
- **Acceptance criteria:** Currency reasons are inspectable; replan creates a
  new plan; historical plans and non-executable attempts remain accessible.
- **Verification method:** SPEC-020 workflow and history tests.
- **Evidence location:** To be filled during implementation.

## Configuration impact

- The built-in registry and planner policy are versioned application assets,
  not per-Analysis mutable settings.
- Capability extensions remain disabled for planning unless explicitly enabled
  through the existing extension configuration boundary.
- An enabled extension must be selected by an exact per-request pin; the initial
  programme has no global extension-default override.
- Planner policy v1 fixes 32 unique task nodes, dependency depth 8, and 100
  diagnostics per response. Changes require a planner-policy version change and,
  after approval, a Spec Amendment when behavior changes.
- No LLM key, account, model, budget, or network configuration is introduced.

## Error handling

- Duplicate capability ID/version pairs, duplicate built-in defaults for one
  semantic scope, invalid versions, unknown fields, and semantic descriptor
  mutation reject registry construction.
- A missing goal, unresolved analytical choice, conflicting binding, or
  capability ambiguity returns `needs_input` with exact diagnostics.
- Missing snapshots, fields, supported providers, or minimum coverage return
  `unavailable` unless the chosen capability declares a valid degraded mode.
- A claim class outside identifiable public evidence returns
  `not_identifiable`, not `unavailable`, `degraded`, or an alternative claim.
- Cycles, invalid dependency projections, incompatible result contracts, ID
  collisions, and content-address mismatches are integrity errors; no plan is
  persisted.
- Policy-limit overflow returns a persisted non-executable `unavailable` plan
  and does not truncate the graph.
- An unsupported newer registry, request, or plan schema is inspectable as
  unsupported and cannot be executed or rewritten.
- A failed atomic plan write leaves no current partial file. A successful plan
  write followed by stale reference attachment leaves a recoverable orphan.
- Missing optional rendering recipes never invalidate an analytical plan.

## Edge cases

- Free-form question text exists without a catalogue mapping or analyst goal.
- One goal has one built-in default and several enabled extension alternatives.
- Two eligible built-in capabilities exist but neither is the declared default.
- A historical plan names a disabled or removed extension capability.
- A safe technical default later becomes analytically consequential.
- Equivalent time values arrive in milliseconds and seconds.
- A catalogue proposal conflicts with an explicit analyst value.
- A deterministic derivation lacks one source fingerprint.
- Snapshot metadata exists but a required dataset file or coverage summary does
  not.
- A snapshot ID is unchanged but its dataset hash differs.
- A provider supports Race and Sprint structurally but Sprint has no approved
  catalogue validation.
- Two goals share one dependency with identical semantic parameters.
- Dependencies form a cycle across three capabilities.
- A graph contains exactly 32 nodes or depth 8, then one over either boundary.
- A non-identifiable causal goal also has all required lap data available.
- A plan is written successfully while its Investigation changes in another
  client.
- An existing plan ID resolves to different bytes.
- A rendering recipe is removed while the analytical capability remains.
- Registry display copy changes without semantic changes.

## Acceptance criteria

SPEC-016 is satisfied when:

1. Analytical capabilities are declared separately from chart and finding
   registries with complete semantic versioning.
2. Only analyst-confirmed or versioned catalogue goals can be planned; free
   text alone cannot choose a provider.
3. Capability resolution is explicit, order-independent, extension-safe, and
   never based on calculated outcomes.
4. Parameter binding follows the approved provenance and confirmation policy.
5. Metadata-only preflight distinguishes feasible, degraded, needs-input,
   unavailable, and not-identifiable conditions.
6. Valid attempts produce immutable bounded plans with deterministic DAG,
   task, and plan identities.
7. Plan currency detects every material authority change without mutating the
   plan or deciding result reuse.
8. Plans persist inside the owning Investigation without modifying legacy
   `analysis.json` or existing analytical and publication records.
9. Planning works locally without network, provider execution, rendering, LLM,
   or API-account dependencies.
10. Repository governance, specification, and drift validators pass.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | Capability registry is separate from recipes and finding providers | Automated/inspection | Registry-boundary tests | `tests/test_capability_planning.py`; `tests/test_dependency_boundaries.py` | |
| REQ-002 | Complete versioned capability contract validates | Automated | Descriptor and adapter tests | `CapabilityRegistryTests.test_descriptor_is_strict_and_semantic_display_split_is_deterministic`; built-in adapter coverage | |
| REQ-003 | Semantic changes require versions and fingerprint changes | Automated | Mutation matrix | `CapabilityRegistryTests.test_descriptor_is_strict_and_semantic_display_split_is_deterministic`; duplicate/mutation rejection | |
| REQ-004 | Confirmed goals are required; free text cannot resolve | Automated | Planning-request tests | Free-text/missing-goal and confirmed-catalogue tests | |
| REQ-005 | Provider resolution is explicit and order-independent | Automated | Resolution permutation tests | Built-in ambiguity and registration-order tests | |
| REQ-006 | Extensions are opt-in and cannot silently preempt | Automated | Extension registry tests | `CapabilityRegistryTests.test_extension_is_opt_in_non_default_and_requires_pin` | |
| REQ-007 | Canonical parameters retain origin and provenance | Automated | Binding and unit tests | Parameter precedence/unit/provenance test | |
| REQ-008 | Consequential defaults require confirmation | Automated | Default policy tests | Analytical-default confirmation test | |
| REQ-009 | Preflight uses exact local metadata without calculation | Automated | Gateway/provider/renderer spies | `PlanPersistenceTests.test_preflight_never_loads_dataset_or_executes_any_provider`; dependency boundary test | |
| REQ-010 | Five feasibility states and reasons remain distinct | Automated | State truth table | Five-state feasibility test | |
| REQ-011 | Dependencies form a deduplicated deterministic DAG | Automated | Graph and cycle tests | Dependency deduplication/order/cycle test | |
| REQ-012 | Node and depth limits reject without truncation | Automated | Boundary graph fixtures | Exact/over node/depth boundary test | |
| REQ-013 | Every valid attempt creates one immutable plan | Automated | Plan lifecycle tests | Missing-goal immutable-attempt and persistence tests | |
| REQ-014 | Complete semantic identity produces stable SHA-256 IDs | Automated | Golden fingerprint tests | Plan/task repeatability and semantic mutation tests | |
| REQ-015 | Currency comparison detects material mismatches only | Automated | Currency reason matrix | Currency matrix and read-only persistence tests | |
| REQ-016 | Plans persist atomically and attach stale-safely | Automated | Persistence/concurrency tests | Plan persistence, collision, atomic failure, stale attachment, and API tests | |
| REQ-017 | Blocked goals remain exact and are not substituted | Automated | Substitution-resistance tests | Missing/unsupported/non-identifiable outcome tests retain original request | |
| REQ-018 | Planning is fully local and no-LLM | Automated/inspection | Dependency and no-network tests | Provider/full-data spies and planning dependency boundary test | |
| NFR-001 | Registry and planner output is deterministic | Automated | Repeatability/order/locale fixtures | Registration-order/locale and plan repeatability tests | |
| NFR-002 | Inspection and diagnostics remain bounded | Automated | Pagination and scale tests | Capability pagination and 105-diagnostic bound tests | |
| NFR-003 | Legacy Analysis and current workflows remain unchanged | Automated | Compatibility and byte-equivalence tests | No-write preflight/legacy bytes test; full repository discovery | |
| NFR-004 | Preflight cost does not scale with raw data rows | Automated | Instrumented I/O/performance tests | Full-dataset-load spy; planner accepts metadata summaries only | |
| SEC-001 | Planning data cannot execute code | Automated/inspection | Injection/import-boundary tests | Strict unknown-field test and planning dependency boundary test | |
| SEC-002 | Ownership and contained paths are enforced | Automated | Traversal/symlink/network tests | Ownership, traversal, collision, existing privileged symlink, and dependency tests | |
| DATA-001 | CapabilityDescriptor is strict and versioned | Automated | Model and round-trip tests | Descriptor strictness/fingerprint tests | |
| DATA-002 | PlanningRequest records exact confirmed input | Automated | Input model tests | Catalogue confirmation, parameter provenance, ownership, and API round-trip tests | |
| DATA-003 | Feasibility diagnostics are typed and valid | Automated | Diagnostic schema tests | Five-state and bounded-diagnostic tests | |
| DATA-004 | Plan and task models enforce identity and DAG | Automated | Plan model tests | Immutability, fingerprint, DAG, edge, cycle, and persistence validation tests | |
| DATA-005 | All relevant versions and provenance are retained | Automated | Required-identity tests | Descriptor, parameter provenance, identity, currency, and attachment tests | |
| API-001 | Local inspection and preflight never execute providers | Automated | API contract and spy tests | Bounded planning API and no-execution spy tests | |
| API-002 | Plan creation is atomic and idempotent | Automated | API retry/collision tests | Content-addressed idempotency, collision, atomic failure, and API tests | |
| API-003 | Currency read and reference attachment are separate | Automated | API concurrency tests | Read-only currency, stale attachment/orphan, and API tests | |
| UX-001 | Material choices are visible before executable planning | Manual/automated | SPEC-020 browser tests | Deferred to SPEC-020 | |
| UX-002 | Planning outcomes and reasons are distinguishable | Manual/automated | SPEC-020 state/accessibility tests | Deferred to SPEC-020 | |
| UX-003 | Historical identity and outdated reasons remain visible | Manual/automated | SPEC-020 workflow tests | Deferred to SPEC-020 | |

## Test plan

Implementation verification must include:

- strict descriptor, PlanningRequest, feasibility, task, and plan model tests;
- built-in Race, Qualifying, and Practice adapter fixtures retaining current
  result schemas, policies, limitations, and provider ownership;
- duplicate, overlap, default, extension enablement, and registration-order
  permutations;
- free-text-only, analyst-goal, catalogue-mapped, pinned, ambiguous, and
  unconfirmed-choice planning requests;
- canonical units, parameter precedence, conflict, derivation, and provenance
  truth tables;
- exact snapshot, missing snapshot, missing field, insufficient coverage,
  degraded mode, and non-identifiable claim fixtures;
- provider, chart renderer, FastF1 gateway, full-dataset load, network, and LLM
  spies proving metadata-only planning;
- dependency expansion, shared-node deduplication, cycles, incompatible
  versions, and stable topological ordering;
- 32-node and depth-8 boundaries plus one-over-limit cases;
- cross-process, randomized-order, locale, and cross-platform fingerprint
  fixtures;
- plan currency mutation matrices for every included and excluded identity;
- content-addressed persistence, atomic failure, collision, orphan, ownership,
  traversal, symlink, and stale-attachment cases;
- legacy byte-equivalence and full SPEC-004 and SPEC-008 through SPEC-015
  regression checks;
- governance, specification, and drift validation.

## Rollback plan

The capability registry and planner remain behind the question-led workflow.
Disabling them leaves existing recipe discovery, chart generation, analytical
results, report review, Preview, Export, and legacy Analysis open unchanged.
Persisted `plans/` directories remain read-only and are not deleted or copied
into `analysis.json`.

If a planner or capability version is withdrawn, retain its descriptors when
needed for historical inspection or mark the exact version unsupported.
Historical plans remain immutable. Do not rewrite them to a current provider,
silently promote an extension, downgrade schemas, or reuse execution results
until SPEC-017's approved rules allow it.

## Open questions

None. Execution, result reuse, evidence evaluation, exact F1 catalogue mappings,
detailed UX, and migration are explicitly deferred to SPEC-017 through
SPEC-021.

## Human decisions required

- [x] Approve a separate analytical CapabilityRegistry rather than expanding
      the chart RecipeRegistry or SPEC-009 finding-provider registry.
- [x] Approve explicit analyst goals or confirmed catalogue mappings as the
      only deterministic bridge from a Question revision to capabilities.
- [x] Approve unique declared built-in defaults, explicit pins, and
      `needs_input` for unresolved alternatives rather than an ordering
      tie-break.
- [x] Approve `none`, `safe_technical`, and `analytical_choice` default classes
      with confirmation required for every consequential analytical choice.
- [x] Approve metadata-only preflight and the five feasibility states with
      distinct unavailable and not-identifiable outcomes.
- [x] Approve immutable plans for all valid attempts, full SHA-256 content
      identities, and replan-by-new-record rather than plan mutation.
- [x] Approve planner-policy-v1 bounds of 32 unique nodes, depth 8, and 100
      diagnostics per response.
- [x] Approve local no-network planning with no provider execution, full data
      load, chart rendering, LLM, or API-account dependency.
- [x] Approve SPEC-016 as written before implementation or SPEC-017 drafting.

Approved by Nelson Jeanrenaud in Codex on 2026-09-03, including every
recommended decision above.

## Conflict check

- **SPEC-004:** This spec reads exact current snapshot metadata and hashes but
  does not load, replace, fetch, or cache session data. It adds contained plan
  files and a local planning API. A targeted SPEC-004 amendment is required
  before implementation so Analysis copy/removal and API ownership recognize
  Investigation sidecars; no existing chart plan or RecipeRegistry meaning is
  reinterpreted.
- **SPEC-008:** Capability adapters may expose its approved calculations and
  chart-compatible parameters. The capability layer cannot change its
  arithmetic, default exclusions, supported scopes, measurement categories, or
  causal limits.
- **SPEC-009:** `AnalyticalResultRecord` remains authoritative for completed
  typed results and its finding-provider registry remains authoritative for
  report assessment. This planner does not generate a result, finding,
  disposition, evidence edge, or promotion.
- **SPEC-010 through SPEC-012:** Race, Qualifying, and Practice providers retain
  their session-specific result schemas, quality, reportability, comparison,
  and language policies. Registry declaration cannot generalize Race/Sprint or
  weaken Practice unknown-variable limits.
- **SPEC-014 and SPEC-015:** The exact approved Question revision and stored
  selection provenance remain authoritative. Plans are contained immutable
  machine records referenced by, but not embedded in or allowed to rewrite,
  the Investigation.
- **SPEC-017:** This spec ends at an immutable executable plan. It deliberately
  defines no scheduling, run, cache, retry, cancellation, concurrency, partial
  failure, progress, result persistence, or reuse behavior.
- No blocking conflict or supersession is identified in this specification.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-006 | Capability registry, versions, goal and provider resolution | `analysis/investigations/capabilities.py`, `planning_models.py`, `planner.py` | `tests/test_capability_planning.py` registry, adapter, goal, ambiguity, and extension suites | Implemented and verified (non-UX slice) |
| REQ-007 through REQ-010 | Parameter binding and metadata-only feasibility | `analysis/investigations/planner.py` | Binding, default, provider-spy, and five-state suites | Implemented and verified (non-UX slice) |
| REQ-011 through REQ-018 | DAG planning, bounds, identity, currency, persistence, epistemic and no-LLM boundaries | `planner.py`, `plan_persistence.py` | Graph, boundary, fingerprint, currency, persistence, and dependency suites | Implemented and verified (non-UX slice) |
| NFR-001 through NFR-004 | Determinism, boundedness, compatibility, and metadata performance | Planning package and additive service/API integration | Repeatability, locale, scale, legacy-byte, full-data-spy, and full regression suites | Implemented and verified (non-UX slice) |
| SEC-001 through SEC-002 | Inert data and local contained ownership | Strict planning models and `PlanStore` containment/ownership validation | Injection, import, ownership, traversal, collision, symlink, and no-network boundary suites | Implemented and verified (non-UX slice) |
| DATA-001 through DATA-005 | Descriptor, request, diagnostic, plan, task, and provenance models | `analysis/investigations/planning_models.py` | Model, graph, identity, provenance, and round-trip suites | Implemented and verified (non-UX slice) |
| API-001 through API-003 | Local inspection, plan creation, currency, and attachment | `analysis/investigations/plan_persistence.py`, `analysis/workspace.py`, `ui/server.py` | API contract, idempotency, collision, read/write separation, and stale concurrency suites | Implemented and verified (non-UX slice) |
| UX-001 through UX-003 | Visible choices, outcomes, plan identity, and currency | Deferred to SPEC-020 | Component, browser, and accessibility suites | Implemented contract; integration remains owned by SPEC-020 |

## Implementation notes

Implementation of the approved non-UX slice began on 2026-09-04. The slice
adds the separate strict registry, metadata-only feasibility, deterministic
bounded planner, immutable contained plan store, currency comparison, existing
Race/Qualifying/Practice adapters, and bounded local APIs. SPEC-017 execution,
SPEC-018 evidence, SPEC-019 catalogue behavior, SPEC-020 UX, SPEC-021 rollout,
and all LLM behavior remain excluded. Metadata-only preflight is bounded by
descriptor and snapshot-summary size; planner-policy-v1 fixes 32 nodes, depth
8, and 100 returned diagnostics.

The completed non-UX checkpoint is covered by
`tests/test_capability_planning.py`, `tests/test_plan_persistence_api.py`, and
the planning boundary assertions in `tests/test_dependency_boundaries.py`.
Focused discovery passed 26 tests; full repository discovery passed 248 tests
with one privileged Windows symlink fixture skipped. Python compilation and
governance, specification, drift, and whitespace validation passed. UX-001
through UX-003 remain deferred to SPEC-020. Nelson Jeanrenaud validated the
SPEC-016 implementation in Codex on 2026-09-07 and authorized lifecycle
closeout. The implementation is therefore marked Implemented; SPEC-020 retains
ownership of question-led Workbench integration and browser evidence without
reopening the completed planner authority.

During SPEC-017 adapter verification, the built-in Race descriptors for
`race_classification` and `position_change_interval` were aligned with their
governing `AnalyticalResultRecord` measurement categories and advanced to
capability version 2. Their immutable version-1 descriptors remain registered
for historical inspection and are not silently executed as version 2. This is
an implementation-contract correction under REQ-003, not a change to the
approved planner behavior.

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
