---
doc_type: spec
spec_id: SPEC-014
title: Question-Led Analysis Product and Workflow Contract
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - analysis_workspace
  - investigation_workflow
  - analytical_capability_contracts
  - evidence_and_review
  - report_synthesis
  - publication_workflow
affected_interfaces:
  - Analysis Workbench UI
  - Analysis directory format
  - local Analysis API
  - bounded agent inspection contract
  - publication Preview and Export
supersedes: []
superseded_by: SPEC-022
depends_on:
  - SPEC-004
  - SPEC-009
  - SPEC-010
  - SPEC-011
  - SPEC-012
  - SPEC-013
conflicts_with: []
last_verified_at: 2026-09-03
---

# SPEC-014: Question-Led Analysis Product and Workflow Contract

## Summary

This spec defines the product and authority contract for adding a question-led
investigation loop before the existing controlled publication funnel. The
application remains one deterministic, local-first Analysis Workbench in which
Python providers calculate measurements, typed analytical results remain
authoritative, evidence relationships and limitations remain explicit, and
humans decide what the evidence supports and what may be published. The
complete workflow is `Question → Explore → Compare → Explain → Scope → Findings
→ Story → Preview → Export`. New LLM functionality is outside this programme,
and no stage may imply that public timing data identifies strategy intent,
setup, fuel, damage, tyre state, or another unmeasured cause.

## Context

SPEC-004 made `Analysis` the durable top-level workspace containing sessions,
snapshots, charts, review state, and exports. SPEC-009 made typed analytical
results authoritative for findings, evidence, review, freshness, and report
synthesis. SPEC-010 through SPEC-012 added session-specific Race, Qualifying,
and Practice reporting semantics. SPEC-013 added standard-weekend synthesis
from accepted current session evidence without recomputation.

Those specifications provide a strong evidence-governance and publication
system, but the primary workflow begins after the analyst has largely decided
what to calculate and which charts to generate. The approved programme adds an
explicit investigation layer while preserving the existing analytical and
publication authorities. Detailed investigation models, planning, execution,
evidence semantics, F1 catalogue content, UX, and migration are governed by
SPEC-015 through SPEC-021 respectively.

The programme direction was approved by Nelson Jeanrenaud in Codex on
2026-09-03 after independent specification, technical-architecture, and F1
analyst reviews. Nelson Jeanrenaud subsequently approved this specification as
written in Codex on 2026-09-03.

## Problem statement

The current Analysis Workbench can load sessions, configure and generate
charts, produce typed results and findings, review evidence, and export a
publication. It does not yet make the analyst's question, candidate
explanations, comparisons, disconfirming evidence, or unresolved gaps the
organizing structure of the work. Users therefore have to conduct the
investigation outside the system and then translate it into chart and
publication scope.

The rework needs a coherent product contract that introduces question-led
investigation without creating a second analytical authority, weakening
determinism, treating chart presence as evidence truth, automating unsupported
causal conclusions, or making an LLM or external account necessary.

## Goals

- Establish the hybrid investigation-and-publication product identity.
- Define the meaning and authority boundary of every workflow stage.
- Make questions, assumptions, comparisons, hypotheses, limitations, and
  unresolved outcomes explicit.
- Separate reusable analytical capabilities from user-facing question
  templates.
- Preserve deterministic provider calculations and typed-result authority.
- Require explicit human promotion from investigation evidence into
  publication scope.
- Preserve the existing reviewed publication funnel and its freshness rules.
- Keep the complete workflow usable without an LLM or external API account.
- Preserve shared competitive-session architecture where semantics genuinely
  match while requiring separate validation before claiming Sprint support.

## Non-goals

- Defining persisted Question, Hypothesis, Plan, Run, or Evidence Graph fields;
  those belong to SPEC-015 and SPEC-018.
- Defining capability descriptor schemas, planner algorithms, tie-breaks,
  execution scheduling, caching, retries, or concurrency; those belong to
  SPEC-016 and SPEC-017.
- Freezing the initial F1 question catalogue, provider mappings, priority, or
  fixtures; those belong to SPEC-019.
- Defining detailed desktop components or any additional mobile investigation
  or review surface; those belong to SPEC-020.
- Defining legacy navigation retirement, concrete file migration, feature
  flags, rollout, or rollback; those belong to SPEC-021.
- Adding LLM assistance, model policy, prompts, cost governance, or remote
  inference.
- Adding counterfactual strategy simulation, setup attribution, fuel
  correction, causal tyre degradation, damage inference, deployment-mode
  analysis, or deterministic Race prediction.
- Claiming Sprint analytical or publication support in the initial catalogue.
- Changing the calculations or session-specific policies approved in
  SPEC-008 and SPEC-010 through SPEC-013.

## Users or actors

- **Motorsport analyst:** owns the investigation question, assumptions,
  hypotheses, comparison choices, evidence evaluation, and publication review.
- **Deterministic planner:** maps a structured question onto registered
  analytical capabilities without calculating measurements or interpreting
  evidence.
- **Analytical provider:** calculates one typed result from declared inputs and
  owns its measurement method, limitations, version, and quality contract.
- **Execution service:** runs an approved deterministic plan and records
  outcomes without deciding what the evidence means.
- **Finding provider and publication system:** retain the result-owned finding,
  review, freshness, Story, Preview, and Export authority established by
  SPEC-009 through SPEC-013.
- **Bounded read-only consumer:** may inspect approved, size-limited state but
  does not acquire calculation, evaluation, review, or publication authority.

## Authoritative concepts

### Hybrid product

`Analysis` remains the durable top-level workspace. A question-led
investigation is an analyst-owned context within that workspace, not a second
top-level product or independent report store. Exact cardinality and storage
belong to SPEC-015.

The product contains two connected layers:

1. **Investigation:** establishes what recorded evidence can answer about a
   declared question and what remains unresolved or not identifiable.
2. **Publication:** selects reviewed evidence and produces the controlled
   Findings, Story, Preview, and Export governed by existing specifications.

### Recorded-evidence promise

The product promise is traceable investigation of recorded evidence. It does
not promise causal explanation merely because the workflow contains an
`Explain` stage. A valid outcome may be factual, descriptive, evaluative,
unresolved, or not identifiable from currently available evidence.

`Not identifiable from currently available evidence` means the declared data,
methods, and scope cannot distinguish the proposed explanation. It does not
claim that the question is universally unknowable or can never be supported by
future evidence.

### Analytical primitives and catalogue questions

User-facing questions map onto reusable motorsport analytical capabilities.
Question wording is not a provider identity. Initial capabilities should be
organized around reusable primitives such as chronology, interval/delta
analysis, stint and pace analysis, pit-cycle analysis, session comparison, lap
decomposition, and context or comparability filtering where approved and
supported.

One question may require several capabilities, and one capability may support
several catalogue questions. Capability availability never establishes that a
question is answerable, comparable, reportable, or publication-ready.

### Authority layers

Authority remains separated:

1. Source snapshots own the recorded input and provenance.
2. Python analytical providers own every measurement and derived value.
3. Typed analytical results own values, boundaries, method versions, quality,
   availability, warnings, limitations, and fingerprints.
4. Evidence relationships connect results to analyst-owned hypotheses without
   changing result semantics.
5. Humans own hypothesis framing, evidence evaluation, publication promotion,
   editorial framing, and final review.
6. Finding providers and the existing publication authority determine
   reportability, freshness, Story readiness, Preview, and Export.

An authority at one layer cannot silently override or impersonate another.

### Explicit evidence promotion

Computed or inspected investigation evidence does not enter publication scope
automatically. The analyst must explicitly promote selected current evidence
into Scope. Promotion records the selected result/evidence identity and does
not change its value, limitations, quality, or disposition.

A chart may render promoted evidence but is not the promotion authority and is
not required to define evidence identity. This direction changes the generated-
chart narrative-scope proxy established by SPEC-009 AMEND-001 for question-led
investigations. SPEC-009 AMEND-002 records the approved compatibility rule:
legacy analyses retain their current scope until migrated, while an implemented
question-led investigation uses explicit reviewed evidence promotion.

### Workflow stages

- **Question:** declares the measurable question, requested answer kind,
  subjects, scope, assumptions, unknowns, and intended use.
- **Explore:** inspects available recorded context and candidate evidence
  without making it publication-eligible.
- **Compare:** applies an explicit basis, interval, eligibility policy, and
  comparability constraints before presenting an outcome.
- **Explain:** evaluates provisional hypotheses against supporting,
  challenging, contextual, confounding, incomplete, and unavailable evidence.
  It does not generate causal truth.
- **Scope:** records the analyst's explicit selection of current reviewed
  evidence for publication consideration.
- **Findings:** applies existing result-owned finding and human-review
  authority to the promoted scope.
- **Story:** selects and orders reviewed publishable material with explicit
  human framing.
- **Preview:** renders the exact current reviewed publication state.
- **Export:** writes the current portable publication package under existing
  readiness, freshness, traceability, and containment rules.

## Functional requirements

### REQ-001: Use one hybrid workflow

- **Statement:** The application must present question-led investigation and
  controlled publication as connected layers of one Analysis workflow rather
  than as independent products or authorities.
- **Rationale:** Analysts need to move from a question to a defensible output
  without duplicating workspace, evidence, review, or publication state.
- **Acceptance criteria:** The approved downstream specifications map every
  stage to the existing Analysis and publication authorities; no second
  top-level report store, measurement authority, or review authority is
  introduced.
- **Verification method:** Specification inspection and cross-spec authority
  mapping.
- **Evidence location:** To be filled during programme verification.

### REQ-002: Preserve the canonical stage sequence and iteration

- **Statement:** The workflow must expose `Question → Explore → Compare →
  Explain → Scope → Findings → Story → Preview → Export` while allowing the
  analyst to return from a later stage to an earlier investigation stage.
- **Rationale:** Investigation is iterative, while publication still needs a
  visible controlled progression.
- **Acceptance criteria:** Every stage has a distinct responsibility matching
  this spec; navigation back to investigation preserves the prior question and
  review history and marks only affected dependent state for refresh or review.
- **Verification method:** Downstream specification inspection, state-transition
  tests, and UX workflow tests.
- **Evidence location:** To be filled during implementation.

### REQ-003: Require a bounded measurable question

- **Statement:** An investigation must begin from an analyst-owned question
  that declares a bounded subject and scope and requests a factual,
  descriptive, evaluative, unresolved, or not-identifiable answer rather than
  an unrestricted causal explanation.
- **Rationale:** Public timing data can support strong measurements without
  identifying many causes, intentions, or hidden car states.
- **Acceptance criteria:** A question that lacks the minimum scope required by
  its catalogue template cannot be planned; causally worded input is either
  reframed into a measurable contract with analyst confirmation or marked not
  identifiable.
- **Verification method:** Question-contract tests and adversarial wording
  fixtures in SPEC-015, SPEC-016, and SPEC-019.
- **Evidence location:** To be filled during implementation.

### REQ-004: Preserve scope and interval provenance

- **Statement:** Every analyst-selected subject, comparison, interval,
  exclusion, assumption, and question revision must remain attributable to its
  origin and must not be silently replaced by a planner, provider, or UI.
- **Rationale:** Hidden scope changes and favourable interval selection create
  confirmation bias even when the underlying calculation is deterministic.
- **Acceptance criteria:** Downstream records distinguish analyst selections,
  catalogue defaults, deterministic derivations, and unavailable inputs;
  changing a selection creates auditable revised state and never rewrites the
  prior basis silently.
- **Verification method:** Model inspection, revision-history tests, and plan
  fingerprint tests.
- **Evidence location:** To be filled during implementation.

### REQ-005: Separate reusable capabilities from question templates

- **Statement:** User-facing catalogue questions must map to reusable,
  versioned analytical capabilities rather than causing one provider to be
  designed or identified by one display question.
- **Rationale:** Chronology, delta analysis, stint comparison, pit-cycle
  analysis, lap decomposition, and comparability filtering can support many
  credible investigations.
- **Acceptance criteria:** Capability identifiers remain stable when question
  wording changes; one capability can support multiple question templates and
  one template can compose multiple capabilities; mappings are explicit and
  testable.
- **Verification method:** Capability/catalogue contract inspection and mapping
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-006: Keep planning and execution deterministic and separate

- **Statement:** Question interpretation and plan construction must be separate
  from task execution, and both must operate through explicit deterministic
  contracts.
- **Rationale:** Provider selection is a reproducibility concern, while
  scheduling, caching, cancellation, retry, concurrency, and partial failure
  form a separate operational lifecycle.
- **Acceptance criteria:** A plan can be inspected and fingerprinted before it
  runs; the executor cannot add undeclared analytical tasks or change canonical
  parameters; repeated equivalent inputs select the same capability plan.
- **Verification method:** Planner and executor contract tests under SPEC-016
  and SPEC-017.
- **Evidence location:** To be filled during implementation.

### REQ-007: Keep hypothesis evaluation separate from measurements

- **Statement:** Hypotheses must remain provisional analyst-owned candidate
  explanations, and evidence relationships or evaluations must not alter the
  typed measurements they reference.
- **Rationale:** A measured association can inform an explanation without
  proving cause.
- **Acceptance criteria:** Supporting, challenging, contextual, confounding,
  incomplete, stale, and unavailable evidence can remain visible together;
  hypothesis evaluation is categorical, carries explicit reasons, and never
  creates an aggregate evidence score.
- **Verification method:** Evidence-graph invariants, review tests, and schema
  inspection under SPEC-018.
- **Evidence location:** To be filled during implementation.

### REQ-008: Require explicit human evidence promotion

- **Statement:** Investigation evidence must enter publication Scope only
  through an explicit human promotion action; computation, planner selection,
  evidence linkage, or chart generation alone must not promote it.
- **Rationale:** Publication scope is an editorial and analytical commitment,
  not a side effect of availability or rendering.
- **Acceptance criteria:** Promoted scope references current typed result or
  evidence identities and records the human action; unpromoted evidence cannot
  create publication Findings or Story claims; promotion cannot override
  reportability, freshness, or review blockers.
- **Verification method:** Scope-boundary integration tests and SPEC-009
  amendment verification.
- **Evidence location:** To be filled during implementation.

### REQ-009: Preserve publication authority

- **Statement:** Findings, Story, Preview, and Export must remain governed by
  the result-owned finding, human-review, freshness, readiness, provenance, and
  package-integrity contracts in SPEC-009 through SPEC-013.
- **Rationale:** Adding investigation must not weaken the system's strongest
  evidence-governance and publication controls.
- **Acceptance criteria:** Investigation evaluation cannot directly create a
  publishable claim, mark report review accepted, clear freshness blockers, or
  bypass Preview/Export readiness; session-specific policies remain in force.
- **Verification method:** Cross-spec inspection and publication regression
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-010: Bound next-analysis proposals

- **Statement:** A gap-resolution mechanism may propose only a finite,
  inspectable set of registered analyses intended to discriminate between
  declared alternatives, and the analyst must explicitly approve execution.
- **Rationale:** An automatic search loop can consume resources, select
  favourable evidence, and obscure why an analysis was run.
- **Acceptance criteria:** Every proposal declares its target gap, prerequisites,
  expected discriminating value, and stop state; no proposal runs automatically
  or recursively expands its budget without another explicit human action.
- **Verification method:** Evidence-gap and execution-authorization tests under
  SPEC-018.
- **Evidence location:** To be filled during implementation.

### REQ-011: Report non-identifiability explicitly

- **Statement:** When current recorded evidence cannot distinguish a requested
  cause, intention, hidden state, prediction, or counterfactual, the workflow
  must return `not identifiable from currently available evidence` with the
  material missing evidence or confounders.
- **Rationale:** `Unavailable` can incorrectly imply that the underlying
  question is universally unanswerable rather than unsupported by the current
  evidence.
- **Acceptance criteria:** The workflow does not convert missing fuel, setup,
  damage, deployment, tyre-preparation, programme, intent, or causal evidence
  into a negative factual claim; future-capability wording does not imply
  present support.
- **Verification method:** Adversarial F1 question fixtures and output-language
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-012: Preserve complete no-LLM operation

- **Statement:** Creating, planning, executing, inspecting, evaluating, saving,
  reopening, promoting, reviewing, previewing, and exporting an investigation
  must require no LLM, model account, or remote inference service.
- **Rationale:** Deterministic analytical operation, privacy, availability, and
  cost must not depend on probabilistic language services.
- **Acceptance criteria:** All workflow acceptance tests run with no model
  credentials and no LLM calls; existing bounded agent inspection and parameter
  editing may remain compatible but gain no new programme authority.
- **Verification method:** Dependency-boundary tests and credential-free
  end-to-end tests.
- **Evidence location:** To be filled during implementation.

### REQ-013: Allow competitive-session reuse without claiming Sprint support

- **Statement:** Shared analytical contracts must avoid duplicating Race and
  Sprint behavior where their recorded evidence and semantics genuinely match,
  while every capability and catalogue question retains explicit validated
  session eligibility.
- **Rationale:** Hard-coding Race-only primitives can create later duplication,
  but registry support alone does not prove Sprint analytical validity.
- **Acceptance criteria:** Reusable competitive-session capabilities can
  declare session-specific constraints; the initial catalogue does not expose
  Sprint questions without separate fixtures, semantic review, and approval;
  Race-only rules are not silently applied to Sprint sessions.
- **Verification method:** Capability-schema inspection and unsupported-session
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-014: Preserve unresolved and disconfirming evidence

- **Statement:** Reframing, comparing, evaluating, or publishing an
  investigation must not silently discard prior question revisions,
  alternative hypotheses, challenging evidence, confounders, or unresolved
  gaps.
- **Rationale:** A question-led tool must resist confirmation bias rather than
  preserve only the evidence used in the final story.
- **Acceptance criteria:** Prior and current investigation state remains
  auditable; publication may omit unselected material from reader prose but the
  analyst view retains its identity and disposition; destructive replacement
  is not the default revision behavior.
- **Verification method:** Persistence, evidence-history, and publication-scope
  tests.
- **Evidence location:** To be filled during implementation.

## Non-functional requirements

### NFR-001: Reproducible analytical behavior

- **Statement:** Equivalent source snapshots, question revision, capability and
  method versions, canonical parameters, and dependency results must produce
  equivalent plans, typed results, and freshness identities.
- **Rationale:** Investigation and review cannot be audited if hidden state or
  nondeterministic selection changes the evidence.
- **Acceptance criteria:** Repeated-run fixtures produce identical semantic
  fingerprints and task outcomes, excluding explicitly non-semantic timestamps
  and paths; tie-break behavior is versioned and deterministic.
- **Verification method:** Repeated-run and canonical-fingerprint tests.
- **Evidence location:** To be filled during implementation.

### NFR-002: Backward-compatible staged adoption

- **Statement:** Existing Analysis files, charts, reviewed reports, exports,
  bounded agent contracts, and standard-weekend records must not become
  unreadable or silently change meaning when investigation support is added.
- **Rationale:** The repository already contains implemented analytical and
  publication contracts with user-owned persisted state.
- **Acceptance criteria:** Legacy state follows an explicit compatible,
  migratable, or unsupported-with-reason path; no automatic migration discards
  history or treats a changed method as equivalent; legacy navigation policy is
  decided in SPEC-021.
- **Verification method:** Compatibility matrix, migration fixtures, and full
  regression tests.
- **Evidence location:** To be filled during implementation.

### NFR-003: Transparent degraded and partial outcomes

- **Statement:** Missing data, non-identifiability, incompatible scope, stale
  inputs, blocked dependencies, partial execution, cancellation, and provider
  failure must remain distinguishable and inspectable.
- **Rationale:** A single generic failure or confidence label would hide whether
  the question, data, execution, or interpretation is at issue.
- **Acceptance criteria:** Downstream specifications define non-overlapping
  state taxonomies and reason codes; partial success never replaces last-known
  current reviewed evidence or presents blocked nodes as negative results.
- **Verification method:** Failure truth tables, partial-run tests, and state
  taxonomy inspection.
- **Evidence location:** To be filled during implementation.

## Security and privacy considerations

### SEC-001: Keep investigation local by default

- **Statement:** Question text, hypotheses, analytical plans, source data,
  evidence, review state, and publication material must remain local unless a
  future separately approved specification defines an explicit external
  operation.
- **Rationale:** Investigations may contain unpublished analysis and local data
  paths, and this programme adds no remote-service requirement.
- **Acceptance criteria:** The deterministic programme performs no evidence or
  prompt transmission, needs no external credentials, and retains existing
  path-containment and local-API protections.
- **Verification method:** Dependency inspection, network-boundary tests, and
  export containment tests.
- **Evidence location:** To be filled during implementation.

## Data model impact

SPEC-014 establishes ownership and compatibility constraints only. Exact
persisted fields and migrations belong to SPEC-015, execution records to
SPEC-017, and evidence graph records to SPEC-018.

### DATA-001: Preserve linked authority identities

- **Statement:** Downstream models must reference rather than copy or
  reinterpret the identities and versions of source snapshots, analytical
  results, evidence, reviews, and publication claims.
- **Rationale:** Traceability requires stable connections across investigation
  and publication layers.
- **Acceptance criteria:** A promoted publication item resolves transitively to
  the current investigation evidence, typed result, provider/method version,
  source snapshot, and human action; copied prose is not an identity mechanism.
- **Verification method:** Referential-integrity and transitive-provenance
  tests.
- **Evidence location:** To be filled during implementation.

### DATA-002: Version every new authority-bearing record

- **Statement:** Every new persisted question, plan, execution, evidence, or
  promotion record must carry an explicit schema or policy version appropriate
  to its authority.
- **Rationale:** Reuse, migration, freshness, and review invalidation depend on
  knowing whether semantics changed.
- **Acceptance criteria:** Unknown incompatible versions fail explicitly;
  method or policy changes cannot reuse an older semantic identity silently;
  exact fields and migration rules are specified downstream.
- **Verification method:** Schema-version and migration tests.
- **Evidence location:** To be filled during implementation.

## API impact

SPEC-014 introduces no endpoint or payload schema. SPEC-015 through SPEC-021
must apply the same authority and transition rules to local UI and bounded
agent interfaces.

### API-001: Keep mutating authority explicit

- **Statement:** Future APIs must distinguish inspection, deterministic
  planning, execution authorization, evidence evaluation, promotion, report
  review, and publication operations rather than exposing one ambiguous
  generate-or-approve action.
- **Rationale:** Different actors own each transition and stale writes must not
  bypass human authority.
- **Acceptance criteria:** Read-only operations cannot mutate state; execution,
  evaluation, promotion, and publication mutations are independently
  authorized and protected by the relevant current version or fingerprint.
- **Verification method:** API contract inspection, authorization tests, and
  stale-write tests.
- **Evidence location:** To be filled during implementation.

## UI or UX impact

### UX-001: Make full investigation desktop-first

- **Statement:** The first full Question through Scope investigation workflow
  must target desktop use and must not claim mobile investigation parity.
- **Rationale:** Evidence comparison, synchronized charts and tables, and
  hypothesis evaluation require a dense professional workspace.
- **Acceptance criteria:** SPEC-020 defines and validates the desktop workflow;
  no new mobile investigation requirement is inferred from this spec; existing
  mobile publication/review behavior is not removed without explicit approval.
- **Verification method:** SPEC-020 inspection and responsive regression tests.
- **Evidence location:** To be filled during implementation.

### UX-002: Show basis before interpretation

- **Statement:** Comparison and explanation surfaces must present the selected
  scope, interval, eligibility basis, comparability, quality, limitations, and
  material missing evidence before or alongside an interpreted outcome.
- **Rationale:** Analysts need to judge whether a numerical difference supports
  the question before reading a conclusion.
- **Acceptance criteria:** No comparison result is presented without accessible
  basis and limitation detail; possible confounders and omitted or challenging
  evidence remain reachable from the outcome.
- **Verification method:** Component tests, accessibility checks, and analyst
  review fixtures.
- **Evidence location:** To be filled during implementation.

### UX-003: Avoid false precision and causal UI labels

- **Statement:** The UI must not present aggregate evidence scores, fabricated
  confidence percentages, causal verdicts, or intent labels unless a future
  approved analytical contract gives those values an authoritative meaning.
- **Rationale:** A polished label can overstate certainty even when the stored
  evidence remains qualified.
- **Acceptance criteria:** Evaluation uses approved categorical states and
  explicit reason codes; observed net effects, correlations, chronology, and
  sector contributions are not labelled as causal strategy success, driver
  intent, or hidden car state.
- **Verification method:** UI-copy inspection and adversarial rendering tests.
- **Evidence location:** To be filled during implementation.

## Configuration impact

No configuration keys are introduced by this product contract. Feature flags,
legacy-mode controls, capability policy, and any later rollout defaults belong
to their governing downstream specifications.

## Error handling

- An underspecified question remains unplanned and identifies the missing
  decision; the system does not guess a driver, interval, comparison, or target.
- Unsupported session scope returns an explicit eligibility reason.
- Missing or incompatible data produces a degraded, unavailable, or not-
  identifiable outcome appropriate to the affected layer.
- A partial or failed execution remains distinct from evidence that challenges
  a hypothesis.
- Stale investigation evidence cannot be promoted or published as current.
- A failed refresh does not overwrite last-known reviewed evidence.
- A conflict with an existing publication rule blocks the transition rather
  than silently selecting the more permissive behavior.

## Edge cases

- A question is revised after some tasks, evidence evaluations, or publication
  reviews exist.
- Two question templates map to the same capability with different display
  wording.
- One plan contains independent tasks and one dependency branch fails.
- A selected interval omits a material pit, neutralisation, restart, or gap
  discontinuity.
- Evidence supports one part of a hypothesis and challenges another.
- A result is current but its human evaluation or publication review is stale.
- A chart is removed after its underlying result was explicitly promoted.
- A legacy chart-scoped Analysis is opened before or after migration.
- A shared competitive-session primitive supports Race evidence but has not
  been validated for Sprint semantics.
- Additional future evidence could make a currently non-identifiable question
  partially answerable.

## Acceptance criteria

SPEC-014 is satisfied when:

1. The hybrid workflow and every stage boundary are unambiguous.
2. Analytical, investigation, human-review, and publication authority remain
   separate and traceable.
3. Questions map to reusable capabilities rather than question-specific
   providers.
4. Evidence enters publication only through an explicit reviewed promotion.
5. Existing publication freshness, readiness, and session semantics remain in
   force.
6. Non-identifiable causal or hidden-state questions remain explicit.
7. The full programme remains deterministic and usable without an LLM.
8. Desktop-first and competitive-session extensibility boundaries are clear
   without claiming mobile parity or Sprint support.
9. The SPEC-009 scope conflict is resolved by AMEND-002, and downstream specs
   identify the exact compatible SPEC-004 extensions before implementation.
10. Repository governance, specification, and drift validators pass.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | One Analysis connects investigation and publication without duplicate authority | Inspection/integration | Cross-spec authority map and end-to-end workflow | TBD | |
| REQ-002 | Canonical stages and safe backward iteration exist | Automated/manual | State-transition and UX workflow tests | TBD | |
| REQ-003 | Questions are bounded and causal wording cannot bypass scope | Automated | Question and adversarial wording fixtures | TBD | |
| REQ-004 | Selections and revisions retain origin and history | Automated | Revision, provenance, and fingerprint tests | TBD | |
| REQ-005 | Questions map many-to-many onto reusable capabilities | Automated/inspection | Capability/catalogue mapping tests | TBD | |
| REQ-006 | Plans are inspectable before separate deterministic execution | Automated | Planner/executor contract tests | TBD | |
| REQ-007 | Hypothesis evaluation does not mutate results or create scores | Automated/inspection | Evidence invariants and schema checks | TBD | |
| REQ-008 | Only explicit human action promotes current evidence | Automated | Scope promotion and publication-boundary tests | TBD | |
| REQ-009 | Existing publication authority cannot be bypassed | Automated | SPEC-009 through SPEC-013 regression suite | TBD | |
| REQ-010 | Gap proposals are finite, inspectable, and require approval | Automated | Proposal budget and authorization tests | TBD | |
| REQ-011 | Unsupported hidden-state or causal questions are non-identifiable | Automated/manual | F1 limitation and language fixtures | TBD | |
| REQ-012 | Full workflow operates with no LLM or model credentials | Automated/inspection | Credential-free end-to-end and dependency tests | TBD | |
| REQ-013 | Shared primitives allow extension but reject unvalidated Sprint use | Automated/inspection | Session-eligibility and Sprint rejection tests | TBD | |
| REQ-014 | Revisions retain challenging and unresolved evidence | Automated | Persistence and evidence-history tests | TBD | |
| NFR-001 | Equivalent semantic inputs produce equivalent identities and outcomes | Automated | Repeated-run fingerprint tests | TBD | |
| NFR-002 | Legacy state remains readable or explicitly migratable | Automated/manual | Compatibility matrix and migration fixtures | TBD | |
| NFR-003 | Missing, blocked, failed, partial, stale, and contradictory remain distinct | Automated | Cross-layer state truth tables | TBD | |
| SEC-001 | Investigation remains local with no new transmission dependency | Automated/inspection | Network-boundary and containment tests | TBD | |
| DATA-001 | Promotion resolves transitively to source and human authority | Automated | Referential-integrity tests | TBD | |
| DATA-002 | New authority-bearing records are explicitly versioned | Automated | Schema-version and migration tests | TBD | |
| API-001 | Inspection and each mutation authority remain separate and stale-safe | Automated/inspection | API contract and concurrency tests | TBD | |
| UX-001 | Full investigation is desktop-first without mobile-parity claim | Manual/automated | SPEC-020 review and responsive regressions | TBD | |
| UX-002 | Basis and limitations accompany interpreted outcomes | Manual/automated | Analyst fixtures and accessibility checks | TBD | |
| UX-003 | UI contains no unjustified score, precision, causality, or intent label | Automated/manual | Copy-policy and adversarial rendering tests | TBD | |

## Test plan

This product contract is verified primarily through downstream traceability.
Each later specification must map its requirements back to the relevant
SPEC-014 requirement and provide:

- deterministic model, planner, executor, freshness, and migration fixtures;
- adversarial causal, intent, hidden-state, interval-selection, and
  confirmation-bias cases;
- Race, Qualifying, and Practice question fixtures using current typed results;
- explicit unavailable and non-identifiable cases;
- partial-failure, retry, cancellation, and stale-write cases;
- evidence-promotion and publication-regression tests;
- desktop analyst acceptance and preservation of existing responsive
  publication behavior;
- governance, specification, and drift validation.

## Rollback plan

SPEC-014 introduces no implementation. Later implementation must remain
feature-flagged until SPEC-021 acceptance. Rollback must disable question-led
entry points and new mutations while preserving existing Analysis files,
snapshots, charts, reports, reviews, weekend records, and exports. A rollback
must not delete investigation data or rewrite it into legacy chart scope.

## Open questions

- [x] Exact persisted investigation fields and cardinality are deferred to
      SPEC-015.
- [x] Exact planner and execution policies are deferred separately to SPEC-016
      and SPEC-017.
- [x] Exact evidence-edge roles and categorical dispositions are deferred to
      SPEC-018; no aggregate score is permitted.
- [x] The six-family catalogue, analytical primitive mappings, priority, and
      fixtures remain provisional until SPEC-019 review.
- [x] Any additional mobile inspection or review behavior is deferred to
      SPEC-020; full mobile investigation parity is not promised.
- [x] Legacy navigation coexistence and retirement are deferred to SPEC-021.
- [x] New optional LLM functionality is deferred outside this programme.

## Human decisions required

- [x] Adopt the hybrid question-led investigation plus controlled publication
      product direction. Approved by Nelson Jeanrenaud in Codex on 2026-09-03.
- [x] Use eight deterministic specifications and separate planning from
      execution. Approved by Nelson Jeanrenaud in Codex on 2026-09-03.
- [x] Replace generated-chart promotion with explicit human evidence promotion,
      subject to an approved SPEC-009 amendment. Approved by Nelson Jeanrenaud
      in Codex on 2026-09-03.
- [x] Use categorical evidence evaluation and reason codes without an aggregate
      evidence score. Approved by Nelson Jeanrenaud in Codex on 2026-09-03.
- [x] Defer new optional LLM functionality. Approved by Nelson Jeanrenaud in
      Codex on 2026-09-03.
- [x] Make full investigation desktop-first and do not promise mobile parity in
      this spec. Approved by Nelson Jeanrenaud in Codex on 2026-09-03.
- [x] Keep reusable competitive-session architecture where semantics match but
      require separate validation before Sprint support. Approved by Nelson
      Jeanrenaud in Codex on 2026-09-03.
- [x] Approve SPEC-014 as written before it moves beyond Draft. Approved by
      Nelson Jeanrenaud in Codex on 2026-09-03.

## Conflict check

- **SPEC-004:** SPEC-004 owns the current Analysis object, persisted workspace,
  staged chart execution, and Workbench run model. SPEC-014 adds investigation
  stages and requires planning to be separated from execution. SPEC-015,
  SPEC-017, SPEC-020, and SPEC-021 must define compatible extensions and the
  exact SPEC-004 amendments before implementation. No second Analysis store,
  snapshot authority, or executor is permitted. This is a declared dependency
  and future extension boundary rather than an unresolved contradiction.
- **SPEC-009:** SPEC-009 AMEND-001 makes generated chart instances the current
  narrative-evidence scope. SPEC-014 REQ-008 instead makes explicit human
  promotion of typed result/evidence identity authoritative and treats charts
  as optional renderings for question-led investigations. SPEC-009 AMEND-002,
  approved with this spec on 2026-09-03, resolves the authority boundary while
  preserving legacy chart-scoped behavior until migration.
- **SPEC-010 through SPEC-012:** Their Race, Qualifying, and Practice
  measurement, comparability, reportability, and causal-language policies
  remain authoritative. Investigation questions expose or compose their typed
  results without generalizing those policies.
- **SPEC-013:** Standard-weekend synthesis remains an accepted-evidence
  publication composer and may not recompute investigation analytics. Exact
  workflow integration is deferred to SPEC-021.
- No existing specification is superseded by this draft.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-014 | Question-led workflow and authority contracts | Deferred to SPEC-015 through SPEC-021 | Downstream traceability and workflow suites | Draft |
| NFR-001 through NFR-003 | Determinism, compatibility, and transparent outcomes | Deferred to SPEC-015 through SPEC-021 | Repeated-run, migration, and state tests | Draft |
| SEC-001 | Local-first investigation | Deferred | Network-boundary and containment tests | Draft |
| DATA-001 through DATA-002 | Linked and versioned authority records | Deferred to SPEC-015, SPEC-017, and SPEC-018 | Referential-integrity and migration tests | Draft |
| API-001 | Separated typed operations | Deferred to downstream API contracts | API and concurrency tests | Draft |
| UX-001 through UX-003 | Desktop-first evidence-led interaction | Deferred to SPEC-020 | UX, accessibility, and copy-policy tests | Draft |

## Implementation notes

No implementation plan or product code is authorized by this specification.
SPEC-015 may now be drafted and reviewed; downstream implementation remains
blocked until the required first-slice specifications satisfy the Definition
of Ready.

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
- [x] Human approval recorded before status set to Approved (Nelson Jeanrenaud,
      Codex, 2026-09-03).
