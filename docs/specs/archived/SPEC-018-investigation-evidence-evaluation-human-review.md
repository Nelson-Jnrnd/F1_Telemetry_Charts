---
doc_type: spec
spec_id: SPEC-018
title: Investigation Evidence Graph, Evaluation, and Human Review
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - investigation_evidence_graph
  - evidence_relationship_rules
  - hypothesis_evaluation
  - human_review
  - evidence_scope
  - gap_resolution
affected_interfaces:
  - local evidence API
  - Investigation authority references
  - analytical result inspection
  - publication Scope handoff
supersedes: []
superseded_by: SPEC-022
depends_on:
  - SPEC-009
  - SPEC-010
  - SPEC-011
  - SPEC-012
  - SPEC-014
  - SPEC-015
  - SPEC-016
  - SPEC-017
conflicts_with: []
last_verified_at: 2026-09-04
---

# SPEC-018: Investigation Evidence Graph, Evaluation, and Human Review

## Summary

This spec defines how exact analytical results and explicit absence records are
connected to analyst-owned hypotheses, reviewed, evaluated, and selected for
publication Scope. Evidence relationships use six categorical roles:
`supports`, `challenges`, `contradicts`, `contextualizes`, `confounds`, and
`insufficient`. Hypothesis evaluations use explicit categorical dispositions
and reason codes without an aggregate score, probability, vote count, or
automatic verdict. Deterministic rules may propose relationships and bounded
next analyses, but humans remain authoritative for accepting relationships,
choosing a valid disposition, and promoting current reviewed evidence. No
proposal executes automatically and no chart or LLM becomes evidence authority.

## Context

SPEC-009 makes typed analytical results authoritative for measurements and
governs result-owned report findings, review, freshness, and publication. Its
AMEND-002 requires question-led investigations to use explicit human promotion
of current typed result or evidence identity rather than generated-chart
presence as publication Scope. Legacy Analyses remain chart-scoped until
SPEC-021 defines migration.

SPEC-014 separates measurements, evidence relationships, human evaluation, and
publication authority. It requires supporting, challenging, contextual,
confounding, incomplete, stale, and unavailable material to remain visible
together, prohibits aggregate evidence scoring, and requires bounded
human-approved next-analysis proposals. SPEC-015 owns immutable Question and
Hypothesis revisions plus annotations. SPEC-016 owns feasibility and immutable
Plans. SPEC-017 owns exact Runs, typed results, operational failures, result
reuse, and result currency.

This specification begins from those exact authorities. It owns evidence-item
normalization, relationship proposals and review, hypothesis evaluation targets
and dispositions, graph and evaluation freshness, evidence-review readiness,
immutable Scope revisions, explicit promotion eligibility, and bounded
gap-resolution proposals. SPEC-019 owns the initial F1 question templates and
relationship-rule coverage. SPEC-020 owns detailed interaction design.
SPEC-021 owns the concrete handoff from a current Scope revision into the
existing publication system.

## Problem statement

A collection of valid results does not explain how those results bear on a
hypothesis. A pace difference may be consistent with one explanation while
traffic, safety-car timing, sample mismatch, or missing hidden-state data makes
that explanation non-identifiable. Counting supporting results, hiding
challenging material, treating a provider failure as disproof, or interpreting
correlation as causality would make a question-led workflow less trustworthy
than the existing publication system.

The system therefore needs an explicit reviewable graph. It must preserve the
exact source and scope of every evidence item, distinguish directional evidence
from context and insufficiency, retain rejected and retired proposals, require
human evaluation, and invalidate only dependent review when an authority
changes. It must also help the analyst identify the next discriminating
analysis without creating an autonomous search loop.

## Goals

- Normalize exact results, availability records, and operational records into
  typed evidence items without changing their source meaning.
- Connect evidence to exact Hypothesis revisions through explicit categorical
  relationships and comparison bases.
- Distinguish support, challenge, direct contradiction, context, confounding,
  and insufficiency.
- Require human acceptance or rejection of every material relationship proposal.
- Permit analyst-authored relationships while preserving the same compatibility
  and causal-support safeguards.
- Evaluate hypotheses through categorical dispositions and stable reason codes
  with no aggregate score.
- Preserve alternative hypotheses independently and prevent support for one
  from silently rejecting another.
- Derive evidence, relationship, evaluation, and Scope freshness from exact
  dependency fingerprints.
- Make explicit current human-reviewed Scope revisions the sole investigation
  promotion authority consumed later by publication integration.
- Generate only bounded inspectable next-analysis proposals with visible stop
  states and separate human-approved planning.
- Keep all evidence and review behavior local and fully usable without an LLM.

## Non-goals

- Recalculating, correcting, merging, or overriding an analytical result.
- Treating a chart, rendered table, report sentence, annotation, or LLM output
  as measurement authority.
- Defining report disposition, report Finding text, Story structure, Preview,
  Export, or legacy migration; SPEC-009 and SPEC-021 own them.
- Defining F1 catalogue wording, initial template mapping, or complete
  relationship-rule coverage; SPEC-019 owns them.
- Automatically proving causality, strategy intent, setup effect, damage,
  deployment mode, fuel correction, or counterfactual outcomes.
- Assigning numeric evidence weights, probabilities, confidence percentages,
  aggregate scores, vote totals, rankings, or thresholded score bands.
- Automatically accepting a relationship, selecting a hypothesis disposition,
  promoting evidence, creating publication Findings, or executing a follow-up
  Plan.
- Using edge count as evidence strength or majority vote.
- Deleting rejected, retired, superseded, stale, unavailable, contradictory, or
  confounding history.
- Treating an operational execution failure as evidence that a hypothesis is
  false.
- Letting new evidence rewrite a prior reviewed evaluation or Scope revision in
  place.
- Unbounded recursive gap search or capability discovery outside the approved
  SPEC-016 registry.

## Users or actors

- **Motorsport analyst:** frames evaluation targets, reviews relationships,
  selects categorical dispositions, records rationale, resolves gaps, and
  promotes reviewed evidence into Scope.
- **Evidence normalization service:** creates exact immutable evidence items
  from validated source authorities without interpretation.
- **Relationship-rule catalogue:** deterministically proposes typed edges from
  compatible evidence and structured evaluation targets.
- **Evidence validator:** enforces scope, source, claim-kind, causal, freshness,
  and disposition invariants without choosing the analyst's verdict.
- **Gap-resolution service:** proposes a bounded set of registered analytical
  goals that may discriminate between declared alternatives.
- **Planner and executor:** receive only separately confirmed requests; they do
  not accept evidence or evaluate hypotheses.
- **Publication integration:** later consumes one exact current Scope revision
  and retains SPEC-009 reportability and review authority.
- **Bounded read-only consumer:** inspects graph, review, freshness, evaluation,
  Scope, and gap state without mutation authority.

## Authoritative concepts

### Evidence graph and source authority

An `InvestigationEvidenceGraph` belongs to one SPEC-015 Investigation and one
exact current or historical Question revision. Its nodes are:

- exact Hypothesis revisions owned by SPEC-015;
- immutable `EvidenceItem` records that reference source authorities;
- immutable reviewed relationship revisions;
- immutable Hypothesis Evaluation revisions;
- immutable Evidence Scope revisions; and
- immutable Evidence Gap and Proposal Set records.

The graph does not copy analytical result payloads or turn them into editable
facts. It stores exact source IDs, fingerprints, schemas, scopes, limitations,
and normalized availability needed to validate relationships. Charts and tables
may render an Evidence Item but are not graph nodes and do not affect evidence
identity.

### Evidence items

An Evidence Item has deterministic identity from its item schema, normalization
policy, exact source type, source ID and fingerprint, Question scope, and
comparison basis. Its `item_kind` is:

- `analytical_result` — a validated SPEC-017 result envelope and authoritative
  `AnalyticalResultRecord`;
- `availability_record` — a validated SPEC-016 feasibility or non-identifiable
  record explaining why requested evidence cannot currently be produced; or
- `operational_record` — a validated SPEC-017 failure, cancellation,
  interruption, missing-result, or invalid-result record.

Availability is normalized as `available`, `partial`, `unavailable`,
`not_identifiable`, or `operationally_missing`, while the exact source status
and reasons remain unchanged. Only an `analytical_result` may take a directional
role. Availability and operational records may only `contextualize` or be
`insufficient`; an operational failure can never support, challenge, or
contradict a hypothesis.

An Evidence Item is not automatically material, accepted, or publication-
eligible merely because it exists. Duplicate exact source and basis identities
deduplicate to one item; a changed result fingerprint, scope, normalization
policy, or source status creates a new item.

### Structured hypothesis evaluation target

Before directional relationships are proposed, the analyst confirms an
immutable `HypothesisEvaluationTarget` for one exact Hypothesis revision. It
records:

- claim kind `factual`, `descriptive`, `comparative`, `causal`, `intent`,
  `counterfactual`, or `prediction`;
- exact Question, session, subjects, comparator, interval, and exclusions;
- zero or more explicit expected-observation predicates;
- declared alternative Hypothesis revision IDs;
- assumptions, known unknowns, and conditions under which the hypothesis is
  being evaluated; and
- analyst identity, confirmation time, and target fingerprint.

The target structures evaluation; it does not rewrite the Hypothesis text or
assert that the claim is identifiable. Changing claim kind, expected
observation, scope, alternatives, assumptions, or conditions creates a new
target and makes dependent relationship and evaluation revisions stale.

Initial capabilities do not declare causal-identification support. Therefore an
analytical association may contextualize, challenge, or confound a causal,
intent, counterfactual, or hidden-state hypothesis, but cannot support or
contradict that claim as causal truth. A future directional causal edge requires
a separately approved capability whose result contract explicitly declares the
supported claim kind, identification assumptions, and falsifiable observation.

### Evidence relationship roles

An `EvidenceRelationshipRevision` connects one exact Evidence Item to one exact
Hypothesis Evaluation Target through one role:

- `supports` — the current compatible observation is consistent with a declared
  expected observation and materially favours the hypothesis within the stated
  non-causal or separately supported claim boundary;
- `challenges` — the observation materially weighs against the hypothesis but
  is not a direct mutually incompatible observation;
- `contradicts` — under the same compatible basis, the observation is directly
  incompatible with an explicit expected-observation predicate;
- `contextualizes` — the item is relevant to interpretation but has no valid
  directional bearing by itself;
- `confounds` — the item establishes a material comparability problem or
  plausible alternative basis that prevents the proposed simple interpretation;
  or
- `insufficient` — the item, missing evidence, coverage, quality, or scope
  cannot discriminate the hypothesis as requested.

Every relationship records exact source and target fingerprints, comparison
basis, compatibility outcome, measurement category, limitations, materiality
`material` or `supplementary`, origin, rule identity when proposed
deterministically, analyst rationale when authored manually, and revision
fingerprint. Materiality is categorical review context, not a weight or score.

`Contradicts` requires an explicit expected-observation predicate, compatible
scope and direction, and a versioned relationship rule that can validate direct
incompatibility. Absence of an expected result, absence of statistical power,
provider failure, or lack of supporting evidence is not contradiction.

### Proposal and human review lifecycle

A relationship revision has review status `proposed`, `accepted`, `rejected`,
or `retired`. Deterministic rules create only `proposed` revisions. An analyst
may create a manual proposal, but it follows the same compatibility, claim-kind,
and source-role validation. Only the analyst may accept, reject, or retire a
relationship, and every decision records the exact expected graph revision,
reviewer, rationale reason codes, time, and dependency fingerprint.

Accepted current relationships participate in evaluation. Rejected and retired
relationships remain visible in review history and cannot be silently recreated
as accepted. A materially changed source, target, rule, basis, role, or
rationale creates a new revision and requires new review. Editing display copy
does not.

Relationship proposal rules are named, versioned, deterministic, finite, and
registered. They may inspect only typed source fields, declared comparison
bases, limitations, and structured target predicates. They cannot inspect chart
pixels, unrestricted prose, report emphasis, prior disposition, or favourable
output ranking. An LLM cannot propose or review a relationship in this
programme.

### Candidate-set completeness

For each Evaluation Target and exact set of attached Runs, a deterministic
candidate policy identifies every Evidence Item and relationship rule eligible
for review. It records a `candidate_set_fingerprint`, including accepted,
rejected, retired, unresolved proposed, unavailable, and operationally missing
material.

An evaluation cannot be current while a material proposal remains unreviewed.
A newly attached current result, changed source fingerprint, newly applicable
rule version, or changed Evaluation Target changes the candidate-set fingerprint
and makes dependent evaluation and Scope revisions stale. An unrelated result
outside the confirmed Question and target scope does not.

### Hypothesis evaluation dispositions

A `HypothesisEvaluationRevision` is an immutable human review of one exact
Evaluation Target and candidate set. It has one disposition:

- `unresolved` — evidence is absent, mixed, too weak, or still under review;
- `supported` — accepted current evidence materially supports the hypothesis
  within its declared claim kind and scope, with no unaddressed material
  contradiction or confounder;
- `conditionally_supported` — support is present only under explicit retained
  conditions, limitations, or qualified comparability;
- `weakened` — accepted current evidence materially challenges but does not
  directly contradict the hypothesis;
- `contradicted` — accepted current evidence is directly incompatible with an
  explicit expected observation on a compatible basis;
- `confounded` — an accepted material confounder prevents the simple proposed
  interpretation;
- `unavailable` — required evidence could in principle address the target but
  is not available or did not complete for the current scope; or
- `not_identifiable` — the current declared evidence and methods cannot
  distinguish the claim, even if all currently available inputs are loaded.

The evaluation records reviewer, reason codes, rationale, all accepted
relationship revisions, all rejected or retired material proposals considered,
unresolved supplementary proposals, conditions, limitations, alternative
hypotheses, and the complete dependency fingerprint. It has no numeric
confidence, probability, weight, score, percentage, vote, or rank.

`unresolved` is always a valid conservative human choice. Stronger dispositions
must satisfy structural eligibility:

- `supported` requires accepted material support, identifiable claim kind,
  complete material review, and no accepted material contradiction or
  unaddressed confounder;
- `conditionally_supported` requires accepted support plus explicit conditions
  and retained limitations;
- `weakened`, `contradicted`, and `confounded` require an accepted current
  material relationship of the corresponding kind;
- `unavailable` requires a current availability or operationally missing record
  for required evidence; and
- `not_identifiable` requires a current non-identifiable source record or an
  approved claim-kind rule establishing the boundary.

The system validates eligibility but never chooses the disposition. If a chosen
disposition is not eligible, the review is rejected without mutation and
`unresolved` remains available.

### Alternative hypotheses

Each Hypothesis is evaluated independently against its own target and complete
candidate set. Support for one hypothesis does not weaken, contradict, retire,
or reject another automatically. A result may bear on several alternatives
through separate reviewed relationships. A comparative discriminating result
must name every target and role explicitly.

Retiring a Hypothesis under SPEC-015 preserves its graph, evaluation, and Scope
history. It cannot be newly promoted until restored and reviewed against current
evidence.

### Freshness and review authority

Freshness is derived by exact identity:

- an Evidence Item is `current`, `outdated`, `missing`, or `invalid` according
  to its source authority and normalization policy;
- a relationship is `current` only when its item, target, basis, rule, and
  review-dependency fingerprints still match;
- an evaluation is `current` only when its target, candidate set, relationship
  decisions, source items, policy, and alternatives still match; and
- a Scope revision is `current` only when every selected item, relationship,
  evaluation, and review decision remains current.

Refreshing the graph creates new items, proposals, or revisions and marks only
dependent material stale. It never changes a prior review decision. A stale
relationship cannot support a current evaluation, and a stale evaluation or
item cannot enter a current Scope revision.

### Evidence review readiness

Graph readiness is `needs_review`, `ready_for_scope`, or `stale`. It is not
publication readiness and does not require a positive hypothesis disposition.
An Investigation is `ready_for_scope` when:

- every selected Evidence Item is valid and current;
- every material relationship proposal in each selected target's candidate set
  is accepted, rejected, or retired by a human;
- every selected Hypothesis has a current human Evaluation revision, including
  unresolved, unavailable, confounded, or not-identifiable outcomes;
- all mandatory conditions and limitations are retained; and
- no stale review dependency is presented as current.

Unresolved and negative outcomes may be ready for Scope when review accounting
is complete. Readiness never promotes evidence or makes it reportable.

### Evidence Scope revisions and promotion

An `EvidenceScopeRevision` is the Investigation's explicit human promotion
decision. It references one exact Question revision and selects exact current
reviewed Evidence Items, relationship revisions, and optional Hypothesis
Evaluation revisions, with analyst rationale, inclusion role
`candidate_finding`, `context`, or `limitation`, and complete dependency
fingerprint.

Creating a Scope revision requires `ready_for_scope` for every selected target
and explicit analyst confirmation. Computation, attachment, graph refresh,
relationship acceptance, evaluation, or rendering never creates it
automatically. Promotion cannot change measurements, limitations, relationship
roles, evaluations, SPEC-009 report disposition, Finding review, or publication
readiness.

SPEC-021 will define how one current Evidence Scope revision is applied to the
question-led publication path. Until then, Scope revisions are inspectable
Investigation records and do not alter legacy chart-scoped publication.

### Evidence gaps and bounded next-analysis proposals

A current Evaluation may identify an `EvidenceGap` of kind
`missing_measurement`, `insufficient_coverage`, `scope_mismatch`,
`unresolved_confounder`, `alternative_not_discriminated`, or
`not_identifiable`. A gap references exact target, evaluation, relationships,
and reason codes. It never implies that more analysis will resolve the issue.

A deterministic `GapProposalSet` may contain registered analytical goals that
could produce a discriminating observation. Each proposal records target gap,
affected alternatives, exact capability goal contract, required inputs,
expected observation and how each possible direction would bear on the targets,
resource expectation, limitations, and proposal-rule version. It cannot select
an interval, provider, or parameter by result magnitude.

Gap-policy v1 permits at most five active gaps per Evaluation, at most three
proposals per gap, and at most eight proposals across one Evaluation. Excess
eligible material is deterministically truncated by stable gap kind and
identity, with total count and `proposal_limit_reached` retained. A proposal
never creates a Plan or Run. Analyst acceptance creates a separate confirmed
SPEC-016 PlanningRequest; execution requires the normal SPEC-017 action.

Every gap has one stop state: `awaiting_human`, `resolved`,
`no_registered_capability`, `not_identifiable`, `analyst_stopped`, or
`proposal_limit_reached`. Proposal generation never recurses from its own output
and is rerun only after a new current Evaluation or explicit analyst request.

### Persistence

Evidence records are contained beneath the owning Investigation:

```text
<analysis-root>/
  investigations/
    <investigation-id>/
      evidence/
        graph.json
        items/
          <evidence-item-id>.json
        targets/
          <target-id>.json
        relationships/
          <relationship-id>/
            <revision-id>.json
        evaluations/
          <evaluation-id>.json
        scopes/
          <scope-revision-id>.json
        gaps/
          <gap-id>/
            <proposal-set-id>.json
```

Immutable child records are atomically written before `graph.json` references
them. `graph.json` is the sole mutable index of current target, relationship,
evaluation, Scope, gap, and candidate-set pointers. It uses monotonic record
revision, deterministic fingerprint, and stale-write rejection. Historical
records are never rewritten or deleted by graph refresh.

## Functional requirements

### REQ-001: Normalize exact source authorities into Evidence Items

- **Statement:** The system must create immutable Evidence Items only from
  validated exact analytical-result, availability, or operational source
  authorities and must retain their source identities and meaning.
- **Rationale:** Evidence review needs a common reference without copying or
  reinterpreting measurements and failures.
- **Acceptance criteria:** Result payload remains in its authoritative store;
  source ID, fingerprint, schema, scope, status, reasons, limitations, and
  normalization policy are exact; changed source meaning creates a new item.
- **Verification method:** Normalization, source-parity, and mutation tests.
- **Evidence location:** To be filled during implementation.

### REQ-002: Deduplicate Evidence Items by complete semantic identity

- **Statement:** Equivalent source and comparison-basis identities must yield
  one deterministic Evidence Item ID, while distinct scope or source semantics
  remain distinct.
- **Rationale:** Reused results or several renderings must not multiply evidence
  weight implicitly.
- **Acceptance criteria:** Reused result references deduplicate; charts and
  tables do not create items; source, basis, scope, or normalization changes
  alter identity; item counts are never used as scores.
- **Verification method:** Deduplication and identity-mutation tests.
- **Evidence location:** To be filled during implementation.

### REQ-003: Require an analyst-confirmed Evaluation Target

- **Statement:** Directional relationship proposal must require an immutable
  analyst-confirmed target containing claim kind, exact scope, expected
  observations, alternatives, assumptions, unknowns, and conditions.
- **Rationale:** Free-form Hypothesis text alone cannot establish compatibility
  or direct contradiction deterministically.
- **Acceptance criteria:** Missing or stale target blocks directional proposal;
  changes create a new target; the source Hypothesis revision remains unchanged;
  alternatives are explicit rather than inferred.
- **Verification method:** Target model, confirmation, and revision tests.
- **Evidence location:** To be filled during implementation.

### REQ-004: Use exactly six evidence relationship roles

- **Statement:** Every relationship must use exactly one of `supports`,
  `challenges`, `contradicts`, `contextualizes`, `confounds`, or `insufficient`
  under the meanings in this specification.
- **Rationale:** Direction, context, comparability, and insufficiency must not be
  collapsed into positive or negative evidence.
- **Acceptance criteria:** Roles are mutually exclusive per revision; exact
  source and target are present; reason codes and comparison basis are required;
  role semantics validate against item kind and claim kind.
- **Verification method:** Relationship schema and role truth-table tests.
- **Evidence location:** To be filled during implementation.

### REQ-005: Restrict non-result evidence to non-directional roles

- **Statement:** Availability and operational Evidence Items may only
  `contextualize` or be `insufficient` and may never support, challenge, or
  contradict a Hypothesis.
- **Rationale:** Missing data and software failure are not observations about
  whether a proposition is true.
- **Acceptance criteria:** Invalid directional combinations are rejected;
  unavailable and not-identifiable reasons remain visible; provider failure
  cannot produce a negative evaluation automatically.
- **Verification method:** Item-kind/role validation tests.
- **Evidence location:** To be filled during implementation.

### REQ-006: Enforce contradiction and causal safeguards

- **Statement:** `contradicts` must require a compatible explicit expected
  observation and versioned rule, while directional causal, intent,
  counterfactual, or hidden-state relationships require an approved
  identification-capable result contract.
- **Rationale:** Correlation, absence, and operational failure cannot become
  causal proof or disproof.
- **Acceptance criteria:** Scope or sign mismatch blocks contradiction;
  correlational results cannot support causal truth; initial unsupported causal
  targets remain contextual, confounded, insufficient, unresolved, or not
  identifiable.
- **Verification method:** Causal-language, contradiction, and compatibility
  tests.
- **Evidence location:** To be filled during implementation.

### REQ-007: Propose relationships deterministically and finitely

- **Statement:** Automated relationship proposals must come only from a named,
  versioned, finite rule catalogue over typed fields and structured targets.
- **Rationale:** Evidence linkage must be reproducible and cannot search for
  favourable interpretations.
- **Acceptance criteria:** Identical inputs yield identical proposals and order;
  pixels, prose, prior dispositions, and LLM output are not inputs; unsupported
  combinations create no directional proposal.
- **Verification method:** Rule-catalogue, determinism, and dependency tests.
- **Evidence location:** To be filled during implementation.

### REQ-008: Keep relationship decisions human-authoritative

- **Statement:** Deterministic and manual proposals must remain `proposed`
  until a human explicitly accepts, rejects, or retires them with stale-safe
  rationale.
- **Rationale:** Relationship meaning is an analytical judgment, not a side
  effect of result generation.
- **Acceptance criteria:** No service auto-accepts; reviewer and exact dependency
  fingerprint are recorded; rejected and retired revisions remain inspectable;
  material changes require new review.
- **Verification method:** Review lifecycle and concurrency tests.
- **Evidence location:** To be filled during implementation.

### REQ-009: Account for the complete deterministic candidate set

- **Statement:** Every Evaluation Target must retain a fingerprinted candidate
  set covering eligible current, unavailable, operational, proposed, accepted,
  rejected, and retired material.
- **Rationale:** An analyst must not receive only supportive evidence while
  challenging or missing material is silently omitted.
- **Acceptance criteria:** Material unreviewed proposals block current
  evaluation; new in-scope results or rules change the set; unrelated out-of-
  scope results do not; all omissions have typed reasons.
- **Verification method:** Candidate accounting and scope-isolation tests.
- **Evidence location:** To be filled during implementation.

### REQ-010: Use categorical human Hypothesis dispositions

- **Statement:** A reviewed Hypothesis must receive exactly one of
  `unresolved`, `supported`, `conditionally_supported`, `weakened`,
  `contradicted`, `confounded`, `unavailable`, or `not_identifiable` from a
  human reviewer.
- **Rationale:** Explicit categories communicate analytical state without false
  numerical precision.
- **Acceptance criteria:** Each state follows the definition here; reviewer,
  reasons, rationale, dependencies, conditions, and limitations are retained;
  the system never selects a disposition automatically.
- **Verification method:** Evaluation model and disposition truth-table tests.
- **Evidence location:** To be filled during implementation.

### REQ-011: Validate stronger dispositions structurally

- **Statement:** The system must reject a chosen non-`unresolved` disposition
  unless its required current accepted relationships, availability records,
  conditions, review completeness, and claim-kind support are present.
- **Rationale:** Human authority does not authorize contradiction of source
  limitations or unsupported causal claims.
- **Acceptance criteria:** Each eligibility rule in this specification is
  enforced; `unresolved` remains available; rejection writes no evaluation and
  returns missing eligibility reasons.
- **Verification method:** Disposition eligibility and adversarial review tests.
- **Evidence location:** To be filled during implementation.

### REQ-012: Prohibit aggregate evidence scoring

- **Statement:** Evidence Items, relationships, candidates, and evaluations
  must not calculate or store a combined score, probability, confidence
  percentage, weight, vote total, rank, or score-derived category.
- **Rationale:** Heterogeneous motorsport evidence cannot be made rigorous by an
  arbitrary arithmetic aggregate.
- **Acceptance criteria:** Schemas reject aggregate fields; UI/API contracts do
  not rank hypotheses by edge counts; materiality remains categorical and
  cannot be summed; evaluation is reason-based human review.
- **Verification method:** Schema, API, UI-contract, and code-inspection tests.
- **Evidence location:** To be filled during implementation.

### REQ-013: Evaluate alternative Hypotheses independently

- **Statement:** Every alternative Hypothesis must have its own target,
  relationships, candidate set, and evaluation, and one disposition must not
  mutate another automatically.
- **Rationale:** Several explanations may remain compatible with the same
  observational evidence.
- **Acceptance criteria:** Shared results use separate edges; support for one
  does not retire or contradict another; discriminating evidence names each
  role explicitly; retirement preserves history.
- **Verification method:** Multi-hypothesis and shared-evidence tests.
- **Evidence location:** To be filled during implementation.

### REQ-014: Derive layered graph freshness exactly

- **Statement:** Evidence Item, relationship, evaluation, and Scope currency
  must be derived independently from their exact dependency fingerprints and
  must never be refreshed by rewriting history.
- **Rationale:** New measurements or changed scope should invalidate only the
  review that depended on them.
- **Acceptance criteria:** Each governed dependency can make only downstream
  layers stale; presentation changes do not; stale relationships cannot support
  current evaluations; stale evaluations or items cannot enter current Scope.
- **Verification method:** Layered freshness and isolation tests.
- **Evidence location:** To be filled during implementation.

### REQ-015: Derive evidence review readiness without requiring positivity

- **Statement:** The graph must expose `needs_review`, `ready_for_scope`, or
  `stale` from completeness and currency, not from whether a Hypothesis was
  supported.
- **Rationale:** A professionally reviewed unresolved or confounded outcome may
  be ready to communicate.
- **Acceptance criteria:** All material proposals are reviewed, selected
  evidence and evaluations are current, and limitations are retained before
  readiness; no disposition automatically promotes evidence or asserts
  publication readiness.
- **Verification method:** Readiness truth-table tests.
- **Evidence location:** To be filled during implementation.

### REQ-016: Promote evidence only through an explicit Scope revision

- **Statement:** Investigation evidence must become publication-scope input only
  through an immutable human-confirmed Evidence Scope revision selecting exact
  current reviewed identities.
- **Rationale:** Computation, graph linkage, evaluation, or rendering must not
  make material publication-eligible automatically.
- **Acceptance criteria:** Selected items, relationships, evaluations, roles,
  rationale, reviewer, and dependency fingerprint are exact; only current
  `ready_for_scope` material is accepted; unselected evidence remains outside
  Scope.
- **Verification method:** Scope creation, freshness, and human-authority tests.
- **Evidence location:** To be filled during implementation.

### REQ-017: Preserve publication authority after promotion

- **Statement:** A Scope revision must not change measurements, limitations,
  relationship roles, evaluations, report disposition, Finding review, or
  publication readiness.
- **Rationale:** Promotion is selection, not an override of analytical or
  publication governance.
- **Acceptance criteria:** SPEC-009 finding providers can still return
  context-only, not-reportable, unsupported, or unavailable; no Finding or Story
  is created by this spec; legacy publication remains unchanged until SPEC-021.
- **Verification method:** Authority-boundary and legacy regression tests.
- **Evidence location:** To be filled during implementation.

### REQ-018: Record explicit Evidence Gaps

- **Statement:** A current Evaluation may record only the six typed gap kinds
  defined here with exact target, dependency, and reason identities.
- **Rationale:** Missing discrimination should be visible without assuming that
  more analysis will solve it.
- **Acceptance criteria:** Gaps distinguish missing measurement, coverage,
  scope, confounder, alternatives, and non-identifiability; execution failures
  retain operational provenance; gaps never alter the disposition automatically.
- **Verification method:** Gap schema and evaluation tests.
- **Evidence location:** To be filled during implementation.

### REQ-019: Bound next-analysis proposals and stop states

- **Statement:** Gap-policy v1 must enforce at most five active gaps, three
  proposals per gap, and eight proposals per Evaluation, with deterministic
  truncation accounting and one explicit stop state per gap.
- **Rationale:** Gap resolution must remain finite, inspectable, and under human
  control.
- **Acceptance criteria:** Limits and stable ordering are exact; total eligible
  counts and truncation are visible; stop states follow this specification; no
  recursive proposal generation occurs.
- **Verification method:** Boundary, ordering, and recursion-resistance tests.
- **Evidence location:** To be filled during implementation.

### REQ-020: Require separate human planning and execution actions

- **Statement:** Accepting a next-analysis proposal must create a separately
  confirmed SPEC-016 PlanningRequest and must never create or execute a Plan or
  Run automatically.
- **Rationale:** Evidence gaps must not become an autonomous resource-consuming
  search loop.
- **Acceptance criteria:** Proposal acceptance records goal and origin; normal
  planner ambiguity and defaults still apply; SPEC-017 execution requires its
  own action; rejected and stopped proposals remain history.
- **Verification method:** Cross-service authorization tests.
- **Evidence location:** To be filled during implementation.

## Non-functional requirements

### NFR-001: Deterministic evidence derivation

- **Statement:** Evidence normalization, deduplication, candidate discovery,
  relationship proposal, compatibility, freshness, readiness, gap proposal,
  ordering, and fingerprints must be deterministic for identical authorities
  and policy versions.
- **Rationale:** Human review must see the same complete evidence basis on
  repeat inspection.
- **Acceptance criteria:** Cross-process and randomized-order fixtures preserve
  identities, proposals, omissions, reasons, readiness, and gap limits; human
  rationale and timestamps do not alter source-derived identities.
- **Verification method:** Repeatability, permutation, and golden tests.
- **Evidence location:** To be filled during implementation.

### NFR-002: Bounded graph and inspection

- **Statement:** Graph refresh, proposal generation, history, evidence,
  relationship, evaluation, Scope, and gap inspection must be bounded or
  paginated without dropping material accounting silently.
- **Rationale:** Long-running Investigations and extensions must not create
  unbounded responses or review surfaces.
- **Acceptance criteria:** One response returns at most 100 list or diagnostic
  entries with stable continuation and total count; configured graph-size
  budgets are fixed in implementation planning; truncation never implies review
  completeness.
- **Verification method:** Scale, pagination, and truncation tests.
- **Evidence location:** To be filled during implementation.

### NFR-003: Backward-compatible additive adoption

- **Statement:** Evidence graph creation or inspection must not rewrite legacy
  `analysis.json`, chart scope, results, report findings, reviews, drafts,
  weekend synthesis, Preview, or Export state.
- **Rationale:** SPEC-009 AMEND-002 preserves legacy behavior until approved
  migration.
- **Acceptance criteria:** Legacy fixtures remain byte-equivalent; feature-off
  behavior is unchanged; unsupported new evidence schemas never block legacy
  Analysis open; Scope revisions have no publication side effect before
  SPEC-021.
- **Verification method:** Compatibility and byte-equivalence tests.
- **Evidence location:** To be filled during implementation.

### NFR-004: Transparent human authority

- **Statement:** Every accepted/rejected relationship, evaluation, Scope
  revision, gap stop, and proposal acceptance must retain explicit human
  identity, exact dependencies, rationale or reason codes, and immutable history.
- **Rationale:** Human authority must be auditable rather than a hidden override.
- **Acceptance criteria:** No automatic review identity exists; stale writes are
  rejected; prior decisions remain inspectable after revision; current pointers
  never erase history.
- **Verification method:** Audit, concurrency, and history tests.
- **Evidence location:** To be filled during implementation.

## Security and privacy considerations

### SEC-001: Treat evidence and rationale as inert bounded data

- **Statement:** Hypothesis text, rationale, reason details, rules, annotations,
  and proposal descriptions must remain bounded inert data and cannot provide
  commands, imports, templates, code, or unsafe rendered markup.
- **Rationale:** Human-authored analytical context must not become an execution
  or injection path.
- **Acceptance criteria:** Unknown executable fields are rejected; display
  consumers escape content; Markdown/HTML/path-like text cannot execute or
  leave the Analysis root; planners receive typed goals only.
- **Verification method:** Schema, injection, rendering, and import-boundary
  tests.
- **Evidence location:** To be filled during implementation.

### SEC-002: Enforce source ownership and contained persistence

- **Statement:** Every graph source, target, Run, result, Plan, Question,
  Hypothesis, record, and path must resolve to the owning Analysis and
  Investigation under exact fingerprints before read or mutation.
- **Rationale:** Cross-Analysis evidence could disclose unrelated work or attach
  the wrong measurement to a hypothesis.
- **Acceptance criteria:** Foreign IDs, traversal, absolute child paths,
  escaping symlinks, mismatched fingerprints, and cross-owner Scope selections
  are rejected; evidence work performs no network request.
- **Verification method:** Ownership, traversal, symlink, and network-spy tests.
- **Evidence location:** To be filled during implementation.

## Data model impact

### DATA-001: Define immutable EvidenceItem and EvaluationTarget models

- **Statement:** Strict versioned models must represent exact source-normalized
  Evidence Items and analyst-confirmed structured Hypothesis Evaluation Targets.
- **Rationale:** Relationship rules require typed immutable sources and targets.
- **Acceptance criteria:** IDs and fingerprints recompute; source and target
  ownership validates; claim kind, scope, alternatives, assumptions, unknowns,
  conditions, and predicates round-trip; unknown fields are rejected.
- **Verification method:** Model, round-trip, and fingerprint tests.
- **Evidence location:** To be filled during implementation.

### DATA-002: Define revisioned EvidenceRelationship records

- **Statement:** A strict relationship model must preserve stable identity,
  immutable revisions, role, materiality, origin, rule or analyst rationale,
  comparison basis, compatibility, review status, and exact dependencies.
- **Rationale:** Relationship meaning and review must remain attributable across
  changes.
- **Acceptance criteria:** Role/source/claim combinations validate; revisions
  never overwrite; accepted/rejected/retired decisions retain reviewer and
  dependency fingerprint; display changes remain non-semantic.
- **Verification method:** Relationship model and lifecycle tests.
- **Evidence location:** To be filled during implementation.

### DATA-003: Define immutable HypothesisEvaluationRevision records

- **Statement:** A strict Evaluation model must bind one human disposition to
  one exact target, candidate set, complete reviewed relationship set,
  alternatives, conditions, limitations, reasons, and dependency fingerprint.
- **Rationale:** A categorical verdict is trustworthy only with complete
  retained reasoning and evidence identity.
- **Acceptance criteria:** Eligibility and completeness validate; aggregate
  numeric fields are rejected; prior evaluations remain immutable; current
  status is derived rather than stored as mutable truth.
- **Verification method:** Evaluation schema, eligibility, and history tests.
- **Evidence location:** To be filled during implementation.

### DATA-004: Define immutable EvidenceScopeRevision records

- **Statement:** A strict Scope model must store exact selected reviewed
  evidence, relationship, optional evaluation, inclusion role, analyst
  rationale, confirmation, and dependency fingerprint.
- **Rationale:** Explicit promotion needs an auditable authority that does not
  duplicate result or publication data.
- **Acceptance criteria:** Only current ready material is selectable; records
  are immutable; changed selection creates a new revision; no report Finding or
  review fields are embedded.
- **Verification method:** Scope model, authority, and freshness tests.
- **Evidence location:** To be filled during implementation.

### DATA-005: Define EvidenceGap and GapProposalSet records

- **Statement:** Strict immutable models must represent gap kind, stop state,
  exact evaluation dependencies, bounded versioned proposals, discriminating
  observations, resource expectations, and human decisions.
- **Rationale:** Follow-up analysis must be traceable and finite.
- **Acceptance criteria:** Limits and stop-state combinations validate;
  proposals reference registered goal contracts rather than provider code;
  acceptance records a separate PlanningRequest reference when created.
- **Verification method:** Gap/proposal model and limit tests.
- **Evidence location:** To be filled during implementation.

### DATA-006: Define a stale-safe graph index

- **Statement:** `graph.json` must be a strict versioned index containing owning
  identities, current pointers, candidate-set fingerprints, record revision,
  graph fingerprint, integrity state, and bounded summaries without copying
  child authority content.
- **Rationale:** The graph needs one current-state authority while retaining
  immutable history separately.
- **Acceptance criteria:** All pointers and fingerprints resolve; stale expected
  revision rejects mutation; orphans and missing children remain explicit;
  deterministic reconciliation requires confirmation.
- **Verification method:** Index, concurrency, fault, and recovery tests.
- **Evidence location:** To be filled during implementation.

## API impact

### API-001: Refresh and inspect evidence without review mutation

- **Statement:** The local API must separately support deterministic graph
  refresh and bounded read-only inspection of items, targets, candidates,
  relationships, evaluations, Scope, gaps, freshness, and integrity.
- **Rationale:** Discovering changed evidence must not make review decisions.
- **Acceptance criteria:** Refresh creates only source-derived items and
  proposals; no acceptance, evaluation, promotion, Plan, or Run is created;
  inspection is paginated and non-mutating.
- **Verification method:** API separation, pagination, and dependency tests.
- **Evidence location:** To be filled during implementation.

### API-002: Review relationships and evaluate Hypotheses stale-safely

- **Statement:** Relationship decisions and Hypothesis Evaluation creation must
  be separate explicit local operations requiring exact expected graph and
  dependency fingerprints.
- **Rationale:** Review actions must not overwrite concurrent evidence changes.
- **Acceptance criteria:** Stale writes preserve the analyst draft and return
  refresh identities; eligibility failures create no Evaluation; every accepted
  action records human audit; no combined auto-review endpoint exists.
- **Verification method:** Review API, concurrency, and eligibility tests.
- **Evidence location:** To be filled during implementation.

### API-003: Create Scope revisions explicitly

- **Statement:** The local API must create an immutable Evidence Scope revision
  only from exact current reviewed selections and explicit human confirmation.
- **Rationale:** Promotion is a separate consequential action after review.
- **Acceptance criteria:** Readiness, ownership, currency, selection roles, and
  expected graph revision validate; creation has no publication side effect;
  stale or unreviewed evidence is rejected.
- **Verification method:** Scope API and authority-boundary tests.
- **Evidence location:** To be filled during implementation.

### API-004: Propose, stop, and accept gap work separately

- **Statement:** Gap proposal generation, human stop-state mutation, and
  proposal acceptance must be separate bounded local operations, with
  acceptance producing only a confirmed PlanningRequest handoff.
- **Rationale:** Gap discovery, analyst decision, planning, and execution have
  distinct authority.
- **Acceptance criteria:** Generation obeys fixed limits and does not recurse;
  stopping creates no Plan; acceptance records exact proposal and target but
  does not plan or execute automatically.
- **Verification method:** Gap API, authorization, and recursion tests.
- **Evidence location:** To be filled during implementation.

## UI or UX impact

Detailed layouts and responsive behavior belong to SPEC-020. These requirements
constrain any evidence-review consumer.

### UX-001: Show support and challenge together

- **Statement:** Consumers must present accepted, rejected, proposed, stale,
  supporting, challenging, contradictory, contextual, confounding, insufficient,
  unavailable, and not-identifiable material without hiding it behind a positive
  summary.
- **Rationale:** Credible review requires visibility of alternative and adverse
  evidence.
- **Acceptance criteria:** Role, materiality, source, scope, status, limitations,
  rationale, and freshness are inspectable; no score or edge-count ranking is
  displayed; unreviewed material remains visible.
- **Verification method:** SPEC-020 component, accessibility, and browser tests.
- **Evidence location:** To be filled during implementation.

### UX-002: Make human review and categorical meaning explicit

- **Statement:** Consumers must distinguish rule proposals, analyst-authored
  proposals, human relationship decisions, and human Hypothesis dispositions,
  with definitions and eligibility blockers available in context.
- **Rationale:** Users must know which judgments are automated and which are
  human authority.
- **Acceptance criteria:** No proposed edge looks accepted; unavailable and
  not-identifiable remain distinct; stronger invalid dispositions explain the
  missing structure; `unresolved` is always offered.
- **Verification method:** SPEC-020 state, copy, and accessibility tests.
- **Evidence location:** To be filled during implementation.

### UX-003: Make Scope promotion a separate confirmed action

- **Statement:** Consumers must show evidence review readiness and require a
  separate confirmation that identifies the exact material promoted into one
  immutable Scope revision.
- **Rationale:** Review completion must not silently change publication scope.
- **Acceptance criteria:** Selection roles and limitations are visible before
  confirmation; stale material blocks promotion; creating a Scope revision does
  not navigate to or mutate publication automatically.
- **Verification method:** SPEC-020 promotion workflow tests.
- **Evidence location:** To be filled during implementation.

### UX-004: Keep gap resolution bounded and stoppable

- **Statement:** Consumers must expose the gap, expected discriminating value,
  limitations, resource expectation, proposal count, and stop state before an
  analyst accepts follow-up planning.
- **Rationale:** “Run more analysis” is not useful or safe without a bounded
  reason and stop decision.
- **Acceptance criteria:** Truncation and no-capability states are visible;
  analysts can stop without planning; acceptance clearly leads to planning, not
  execution; no recursive progress presentation is used.
- **Verification method:** SPEC-020 gap-workflow and accessibility tests.
- **Evidence location:** To be filled during implementation.

## Configuration impact

- Evidence normalization, candidate, relationship, evaluation-eligibility, and
  gap policies are named versioned application assets.
- Relationship-rule coverage is finite and expanded only through approved
  specifications or amendments; extensions are disabled for evidence proposal
  by default and cannot auto-accept relationships.
- Gap-policy v1 fixes five active gaps, three proposals per gap, and eight total
  proposals per Evaluation.
- No aggregate-scoring weights, confidence thresholds, automated review,
  autonomous-run budget, LLM, model, or API-account setting is introduced.
- Human review and Scope promotion cannot be disabled or converted into an
  automatic default by configuration.

## Error handling

- Invalid, missing, stale, unsupported, foreign, or fingerprint-mismatched
  source authorities create explicit integrity or freshness diagnostics and are
  never linked as current evidence.
- Missing Evaluation Targets block directional proposals; invalid claim-kind or
  item-kind role combinations are rejected.
- Incompatible scope, interval, subjects, direction, units, or method basis
  cannot produce support or contradiction.
- Material unreviewed proposals keep readiness at `needs_review` and prevent a
  current Evaluation.
- Ineligible human dispositions reject without writing and preserve the review
  draft plus exact missing reasons.
- Stale Evaluation or Evidence Item references prevent Scope creation.
- Policy-limit truncation remains explicit and cannot be treated as complete
  review.
- A failed graph-index write leaves the prior index current; a written child not
  yet indexed remains an inspectable orphan requiring confirmed reconciliation.
- Unsupported newer graph records remain inspectable as unsupported and do not
  block legacy Analysis open.

## Edge cases

- One exact result is reused by several Runs and rendered by several charts.
- One result supports one Hypothesis and challenges another through separate
  compatible relationships.
- A causal Hypothesis has strong correlational but no identification-capable
  evidence.
- An expected observation is absent because the provider failed.
- A result is analytically unavailable but execution succeeded operationally.
- A result covers only part of the Hypothesis interval.
- A direct sign comparison uses opposite reference direction.
- An accepted support edge becomes stale after a snapshot hash changes.
- A newly attached result introduces a material challenge after evaluation.
- A relationship rule version changes while source results do not.
- A reviewer rejects a material challenge and records rationale.
- Supporting and contradicting material are both accepted.
- Two alternatives remain conditionally supported by the same observation.
- A retired Hypothesis appears in an older Scope revision.
- An unresolved or not-identifiable Evaluation is selected as a limitation.
- A Scope revision becomes stale without changing the underlying result value.
- More than five gaps or eight total proposals are eligible.
- No registered capability could discriminate an alternative.
- A proposed follow-up requires an unconfirmed interval choice.
- Two tabs review the same relationship against the same graph revision.

## Acceptance criteria

SPEC-018 is satisfied when:

1. Exact source authorities normalize into immutable deduplicated Evidence Items
   without changing measurements or status.
2. Analyst-confirmed structured targets and six relationship roles preserve
   source, scope, comparison, causal, and insufficiency boundaries.
3. Deterministic services propose finite relationships while humans exclusively
   accept, reject, retire, evaluate, and promote.
4. The complete material candidate set exposes support, challenge,
   contradiction, context, confounding, insufficiency, and unavailable material.
5. Eight categorical Hypothesis dispositions have explicit structural
   eligibility and no aggregate evidence score.
6. Alternatives remain independent and all graph layers derive freshness from
   exact dependencies.
7. Review completeness can make unresolved or negative work ready for Scope
   without making it publication-ready.
8. Only an explicit immutable current Evidence Scope revision promotes
   investigation evidence, while SPEC-009 publication authority remains intact.
9. Gap proposals and stop states are deterministic, bounded, human-controlled,
   and separate from planning and execution.
10. Repository governance, specification, and drift validators pass.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | Evidence Items retain exact source authority | Automated | Normalization/source-parity tests | `evidence.py`; `tests/test_investigation_evidence.py` | |
| REQ-002 | Complete identity deduplicates reused/rendered evidence | Automated | Deduplication tests | `evidence_models.py`; `tests/test_investigation_evidence.py` | |
| REQ-003 | Directional review uses confirmed structured targets | Automated | Target model/revision tests | `evidence_models.py`; `evidence.py`; focused evidence suite | |
| REQ-004 | Relationships use exactly six valid roles | Automated | Role truth table | `evidence_models.py`; focused evidence suite | |
| REQ-005 | Availability and operational records are non-directional | Automated | Item-kind/role tests | `evidence.py`; focused unavailable-source tests | |
| REQ-006 | Contradiction and causal safeguards are enforced | Automated/manual | Adversarial causal tests | `evidence.py`; focused causal tests | |
| REQ-007 | Rule proposals are finite and deterministic | Automated | Rule-catalogue tests | `RelationshipRuleRegistry`; focused evidence suite | |
| REQ-008 | Only humans decide relationship review | Automated | Review lifecycle tests | `EvidenceService.review_relationship`; API tests | |
| REQ-009 | Candidate-set accounting includes adverse/missing material | Automated | Completeness tests | `CandidateSet`; `EvidenceService.refresh_candidates` | |
| REQ-010 | Humans choose one of eight categorical dispositions | Automated | Evaluation truth table | `HypothesisEvaluationRevision`; focused evidence suite | |
| REQ-011 | Stronger dispositions require exact eligible structure | Automated | Eligibility tests | `_evaluation_eligibility`; focused eligibility tests | |
| REQ-012 | No aggregate score, weight, probability, or vote exists | Automated/inspection | Schema/API/UI checks | strict evidence schemas; schema rejection test | |
| REQ-013 | Alternative Hypotheses remain independent | Automated | Multi-hypothesis tests | target-scoped records and service mutations | |
| REQ-014 | Four graph layers derive freshness independently | Automated | Freshness isolation tests | evidence freshness methods; source-change test | |
| REQ-015 | Readiness reflects review completeness, not positivity | Automated | Readiness truth table | `EvidenceService.readiness`; unresolved API flow | |
| REQ-016 | Scope promotion is explicit, human, exact, and immutable | Automated | Scope authority tests | `EvidenceService.create_scope`; API flow | |
| REQ-017 | Promotion preserves SPEC-009 publication authority | Automated/inspection | Boundary/regression tests | additive sidecar plus full regression suite | |
| REQ-018 | Six gap kinds retain exact evaluation context | Automated | Gap model tests | `EvidenceGap`; focused gap tests | |
| REQ-019 | Gap and proposal bounds and stop states are exact | Automated | Boundary/ordering tests | gap-policy constants; five/eight-bound tests | |
| REQ-020 | Follow-up acceptance plans separately and never executes | Automated | Cross-service authorization tests | `accept_gap_proposal`; no-Plan test | |
| NFR-001 | Evidence derivation is deterministic | Automated | Repeatability/permutation tests | content-addressed models and sorted registries | |
| NFR-002 | Graph and inspection stay bounded | Automated | Scale/pagination tests | 100-entry evidence page and diagnostics bounds | |
| NFR-003 | Legacy publication behavior remains unchanged | Automated | Compatibility/byte-equivalence tests | full 266-test regression suite | |
| NFR-004 | Human authority and history remain explicit | Automated/inspection | Audit/concurrency tests | immutable revisions and stale API test | |
| SEC-001 | Authored evidence content remains inert and bounded | Automated | Injection/rendering tests | strict bounded Pydantic contracts | |
| SEC-002 | Sources and files remain locally contained | Automated | Ownership/path/network tests | `EvidenceStore`; source fingerprint validation | |
| DATA-001 | Evidence Item and Evaluation Target models validate | Automated | Model/fingerprint tests | `evidence_models.py`; focused model tests | |
| DATA-002 | Relationship revisions preserve role and review history | Automated | Relationship lifecycle tests | immutable relationship children; review tests | |
| DATA-003 | Evaluation revisions preserve complete categorical review | Automated | Evaluation/history tests | immutable evaluation children; focused tests | |
| DATA-004 | Scope revisions retain exact promotion selection | Automated | Scope model tests | immutable Scope children; API flow | |
| DATA-005 | Gap and Proposal Set records enforce limits | Automated | Gap/proposal model tests | strict gap models; boundary tests | |
| DATA-006 | Graph index is stale-safe and referentially complete | Automated | Index/fault/recovery tests | `evidence_persistence.py`; stale API test | |
| API-001 | Refresh and inspection do not mutate review | Automated | Read/refresh API tests | local evidence refresh/read endpoints | |
| API-002 | Relationship and Evaluation review are separate stale-safe actions | Automated | Review API tests | separate review/evaluation endpoints; 409 test | |
| API-003 | Scope creation is explicit and publication-neutral | Automated | Scope API tests | explicit Scope endpoint; no publication mutation | |
| API-004 | Gap generation, stop, and acceptance are separate | Automated | Gap API tests | separate gap local endpoints | |
| UX-001 | Supporting and adverse evidence remain jointly visible | Manual/automated | SPEC-020 evidence tests | Deferred to SPEC-020 | |
| UX-002 | Proposals, human decisions, and dispositions are distinct | Manual/automated | SPEC-020 state tests | Deferred to SPEC-020 | |
| UX-003 | Scope promotion is a separate confirmed action | Manual/automated | SPEC-020 promotion tests | Deferred to SPEC-020 | |
| UX-004 | Gap work is bounded, explained, and stoppable | Manual/automated | SPEC-020 gap tests | Deferred to SPEC-020 | |

## Test plan

Implementation verification must include:

- strict Evidence Item, Evaluation Target, Relationship, Evaluation, Scope,
  Gap, Proposal Set, and graph-index model tests;
- exact result, unavailable feasibility, non-identifiable, provider-failure,
  cancellation, interruption, missing-result, and invalid-result normalization;
- reused-result and multi-render deduplication without evidence counting;
- factual, descriptive, comparative, causal, intent, counterfactual, and
  prediction target fixtures;
- six-role truth tables across every item kind, claim kind, materiality, scope,
  sign direction, coverage, quality, and limitation boundary;
- deterministic and manual proposals, acceptance, rejection, retirement,
  revision, concurrency, and full history;
- complete candidate-set accounting with new results, rule changes, unrelated
  results, adverse material, omissions, and material unreviewed blockers;
- all eight disposition eligibility and conservative unresolved cases;
- schema and code scans proving no aggregate score, weight, probability,
  confidence percentage, vote, ranking, or edge-count ordering;
- several alternative Hypotheses sharing, differing, and being discriminated by
  exact evidence;
- layered item, relationship, evaluation, and Scope freshness isolation;
- readiness for supported, unresolved, contradicted, confounded, unavailable,
  and not-identifiable evaluations;
- explicit Scope selection, stale rejection, inclusion roles, no automatic
  promotion, and no pre-SPEC-021 publication mutation;
- five-gap, three-per-gap, eight-total boundaries and one-over-limit stable
  truncation; all stop states and no recursive proposal behavior;
- proposal acceptance into confirmed PlanningRequest followed by separate Plan
  and Run authorization checks;
- atomic child/index writes, stale clients, orphans, missing records,
  relocation, ownership, traversal, symlink, injection, and no-network cases;
- existing SPEC-009 Race, Qualifying, Practice, standard-weekend, Preview, and
  Export regression tests;
- governance, specification, and drift validation.

## Rollback plan

The evidence graph remains behind the question-led workflow. Disabling it leaves
SPEC-009 legacy chart-scoped findings, review, Story, Preview, Export, and
standard-weekend behavior unchanged. Existing `evidence/` records remain in
place and read-only; no result, Run, Plan, Question, Hypothesis, report, or
publication file is rewritten.

Rollback never converts Evidence Items into annotations, drops challenging or
rejected history, recalculates dispositions, removes Scope revisions, or treats
an old Scope as current. Unsupported newer records remain inspectable as
unsupported. Re-enabling a compatible version rebuilds derived freshness from
the same immutable authorities.

## Open questions

None. Exact initial F1 relationship-rule coverage, detailed Workbench UX, and
publication migration/application are explicitly deferred to SPEC-019 through
SPEC-021.

## Human decisions required

- [x] Approve immutable source-normalized Evidence Items and six exclusive
      relationship roles: support, challenge, contradiction, context,
      confounding, and insufficiency.
- [x] Approve an analyst-confirmed structured Evaluation Target with claim kind,
      expected observations, exact scope, alternatives, assumptions, unknowns,
      and conditions.
- [x] Approve deterministic finite relationship proposals with human-only
      accept/reject/retire decisions, including the same validation for manual
      proposals.
- [x] Approve the eight categorical dispositions and mandatory reason codes,
      with no aggregate score, numeric confidence, probability, weight, vote,
      or ranking.
- [x] Approve structural eligibility for stronger dispositions while retaining
      `unresolved` as the always-available conservative human decision.
- [x] Approve independent evaluation of alternative Hypotheses rather than
      automatic exclusivity or winner selection.
- [x] Approve candidate-set completeness and exact layered freshness, including
      invalidation when new in-scope material becomes eligible for review.
- [x] Approve immutable human-confirmed Evidence Scope revisions as the sole
      investigation promotion authority, with publication application deferred
      to SPEC-021.
- [x] Approve gap-policy-v1 bounds of five active gaps, three proposals per gap,
      eight total proposals, explicit stop states, and no automatic Plan or Run.
- [x] Approve one stale-safe graph index over immutable retained child records
      with no automatic history deletion or repair.
- [x] Approve SPEC-018 as written before implementation or SPEC-019 drafting.

Approved by Nelson Jeanrenaud in Codex on 2026-09-04, including every
recommended decision above.

## Conflict check

- **SPEC-009:** Typed results, report disposition, Findings, publication review,
  freshness, and readiness remain authoritative. This spec implements the
  investigation-side reviewed evidence promotion required by AMEND-002 but does
  not apply it to publication; SPEC-021 owns that integration. Legacy chart
  scope is unchanged.
- **SPEC-010 through SPEC-012:** Race, Qualifying, and Practice result meaning,
  quality, limitations, comparability, and causal restraint remain source
  authority. Relationship rules cannot upgrade or generalize them.
- **SPEC-014:** The six edge roles cover supporting, challenging, contextual,
  confounding, incomplete, and unavailable material while distinguishing direct
  contradiction. Eight reason-based dispositions implement categorical human
  evaluation without an aggregate score.
- **SPEC-015:** Question and Hypothesis revisions remain analyst-owned;
  Evaluation Targets and graph records reference rather than rewrite them.
  Annotations remain human context, not evidence.
- **SPEC-016 and SPEC-017:** Plans, Runs, results, operational failures, and
  currency remain their own authorities. Gap acceptance creates a new confirmed
  PlanningRequest and never bypasses normal Plan or Run authorization.
- **SPEC-019:** This spec defines generic roles, validation, and bounds but no
  initial F1 template or relationship-rule inventory. SPEC-019 must map only
  capabilities and rules that respect these boundaries.
- No blocking conflict or supersession is identified in this specification.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-006 | Evidence items, targets, roles, source and causal safeguards | `analysis/investigations/evidence_models.py`; `evidence.py` | `tests/test_investigation_evidence.py` | Implemented |
| REQ-007 through REQ-013 | Proposals, review, candidate completeness, dispositions, scoring prohibition, alternatives | `analysis/investigations/evidence.py` | Rule, review, evaluation, strict-schema, and API tests | Implemented |
| REQ-014 through REQ-017 | Freshness, readiness, Scope promotion, and publication boundary | `evidence.py`; additive Analysis service | Freshness, readiness, Scope, and full regression suites | Implemented |
| REQ-018 through REQ-020 | Gaps, proposal bounds, stop states, and authorization | `evidence_models.py`; `evidence.py` | Five-gap, eight-proposal, and no-Plan tests | Implemented |
| NFR-001 through NFR-004 | Determinism, boundedness, compatibility, and human audit | Sorted registries, bounded pages, immutable records | Focused suite plus full regression | Implemented |
| SEC-001 through SEC-002 | Inert content and local ownership | Strict models and `evidence_persistence.py` | Schema, source fingerprint, containment, and regression tests | Implemented |
| DATA-001 through DATA-006 | Item, target, relationship, evaluation, Scope, gap, and graph models | `evidence_models.py`; `evidence_persistence.py` | Model, fingerprint, lifecycle, and stale-index tests | Implemented |
| API-001 through API-004 | Refresh/read, review, Scope, and gap APIs | `ui/server.py`; `AnalysisService.evidence` | Local API separation and stale-write tests | Implemented |
| UX-001 through UX-004 | Joint evidence, human meaning, promotion, and bounded gaps | Deferred to SPEC-020 | Component, browser, and accessibility suites | Approved |

## Implementation notes

Implemented on 2026-09-07 after explicit human authorization. The delivery is
an additive local sidecar: strict content-addressed evidence records, immutable
human-review history, a stale-safe graph index, deterministic finite rule
registries, layered freshness and readiness, explicit Scope revisions, bounded
gap handoff, and separate local API actions. Detailed Workbench presentation
remains owned by SPEC-020 and publication application remains owned by
SPEC-021.

Nelson Jeanrenaud explicitly validated the SPEC-018 implementation on
2026-09-07 and authorized SPEC-019 implementation to proceed.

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
