# Question-Led Analysis Rework Specification Index

Status: Programme decomposition, product direction, and SPEC-014 through
SPEC-021 are approved. First-slice selection and implementation planning remain
separate approval stages.

This is derived planning documentation. It introduces no requirements and does
not approve implementation. Requirements become authoritative only when they
are written in individual specifications under `docs/specs/` and approved
through the repository workflow.

## Objective

Plan the transition from an artifact-led reporting workflow to a question-led
analysis workflow without weakening the existing deterministic calculations,
typed evidence, human review, freshness, provenance, or publication safeguards.

The proposed product shape is a hybrid:

`Question → Explore → Compare → Explain → Scope → Findings → Story → Preview → Export`

The first five stages support investigation. The existing reporting stages
remain the controlled publication funnel.

## Things that need to be specified

The rework needs explicit decisions and verifiable requirements for each of the
following areas. This list is intentionally broader than any one specification.

1. **Product identity and boundaries** — whether the application is an
   investigation workbench, a publication workbench, or the proposed hybrid;
   who its primary users are; and where professional analysis ends.
2. **Workflow and terminology** — stage names, entry and exit conditions,
   navigation, iteration loops, and the distinction between a question,
   hypothesis, result, evidence edge, finding, conclusion, and story.
3. **Question contract** — session/event scope, subjects, comparison set,
   temporal scope, target outcome, requested answer type, assumptions,
   unknowns, and intended output.
4. **Hypotheses and falsification** — candidate explanations, supporting and
   challenging evidence, confounders, alternative explanations, and unresolved
   states without implying unsupported causality.
5. **Capability registry** — how an analytical provider declares the result it
   produces, required data, supported session types, parameters, limitations,
   quality gates, and version.
6. **Deterministic planning** — how questions resolve into a bounded dependency
   graph of analytical tasks; how ambiguity, missing parameters, duplication,
   and incompatible providers are handled.
7. **Data coverage and feasibility** — preflight checks, degraded modes,
   unavailable questions, missing data, public-data limitations, and safe
   alternatives.
8. **Execution and reuse** — task scheduling, dependency ordering, caching,
   cancellation, retries, partial failure, progress, result identity, and
   reproducibility.
9. **Evidence graph** — explicit supporting, challenging, contextual,
   confounding, insufficient, and contradictory relationships between results
   and hypotheses.
10. **Evaluation semantics** — evidence dispositions such as unresolved,
    supported, conditionally supported, weakened, contradicted, confounded, and
    unavailable; human authority; and avoidance of arbitrary scoring.
11. **Gap-resolution loop** — how the system identifies the next discriminating
    analysis, preserves context, prevents unbounded automation, and stops.
12. **Investigation workspace UX** — analytical brief, evidence matrix, inline
    charts and tables, synchronized selections, annotations, alternative
    explanations, comparison changes, and return-to-analysis behavior.
13. **F1 analytical coverage** — initial question families, required result
    providers, session-specific behavior, acceptance fixtures, and explicit
    FastF1/public-data boundaries.
14. **Story synthesis** — how reviewed evidence becomes a narrative; live
    evidence beside prose; claim and figure ordering; unresolved questions;
    and duplicate or unsupported transition detection.
15. **Optional LLM assistance** — allowed operations, deterministic fallback,
    model selection, prompt and response contracts, privacy, failure handling,
    observability, caching, and prohibition on LLM-authored measurements.
16. **Cost governance** — no-AI mode, explicit invocation, cost estimates,
    token and monetary budgets, usage records, model escalation, and hard
    limits on autonomous calls.
17. **Compatibility and migration** — existing Analysis files, results,
    reports, Scope/Findings/Story behavior, weekend synthesis, APIs, LLM
    contracts, plugins, and prior exports.
18. **Verification and rollout** — deterministic fixtures, adversarial causal
    language, responsive and accessibility review, performance budgets,
    migration tests, analyst acceptance, feature flags, and rollback.

## Specification sequence

The corresponding files under `docs/specs/` are authoritative. This table only
summarizes their boundaries, dependency order, and current review gates.

| Spec | Title | Primary responsibility | Depends on | Current gate |
| --- | --- | --- | --- | --- |
| SPEC-014 | Question-Led Analysis Product and Workflow Contract | Product identity, actors, terminology, complete workflow, boundaries, and invariants shared by the programme | Existing SPEC-004 and SPEC-009 through SPEC-013 | Approved on 2026-09-03 |
| SPEC-015 | Investigation Records and Persistence | Questions, immutable revisions, hypotheses, annotations, authority references, lifecycle, audit, additive Analysis-local persistence, concurrency, compatibility, and recovery; later authority meaning remains outside this spec | SPEC-014; existing SPEC-004 Analysis contract | Approved on 2026-09-03 |
| SPEC-016 | Deterministic Capability Registry, Feasibility, and Planner | Reusable analytical capability declarations, data preflight, canonical parameter binding, deterministic plan construction, ambiguity handling, and planner versioning; user-facing questions do not become provider identities | SPEC-015; existing recipe/result contracts | Implemented and human-validated on 2026-09-07 |
| SPEC-017 | Deterministic Investigation Execution and Result Reuse | Planned-task lifecycle, dependency execution, progress, immutable run outcomes, result reuse and cache identity, freshness, cancellation, retry, concurrency, partial failure, and stop behavior | SPEC-015 and SPEC-016; existing SPEC-004 snapshot and execution contracts | Implemented and human-validated on 2026-09-07 |
| SPEC-018 | Investigation Evidence Graph, Evaluation, and Human Review | Evidence roles, contradiction and confounding, hypothesis states, human dispositions, audit history, readiness semantics, and bounded next-analysis proposals with explicit stop states | SPEC-015 through SPEC-017; existing SPEC-009 evidence and review contract | Approved on 2026-09-04 |
| SPEC-019 | F1 Question Catalogue and Initial Analytical Coverage | Initial question templates mapped onto reusable motorsport capabilities, missing-provider boundaries, session behavior, public-data limitations, and real-session acceptance set | SPEC-016 through SPEC-018; existing session-specific analytical specs | Approved on 2026-09-04 |
| SPEC-020 | Investigation Workbench UX | Question, Explore, Compare, Explain, and Scope surfaces; evidence matrix; inline inspection; annotations; synchronized navigation; desktop-first interaction and bounded mobile review | SPEC-014 through SPEC-019 | Implemented 2026-09-14 |
| SPEC-021 | Publication Integration, Migration, and Rollout | Explicit reviewed-evidence handoff into Scope/Findings/Story, Preview/Export and weekend compatibility, legacy navigation migration, feature flags, rollout, and rollback; generic storage compatibility remains in SPEC-015 | SPEC-014 through SPEC-020 and existing SPEC-004/SPEC-009 through SPEC-013 | Approved on 2026-09-04 |

New analytical providers should not be hidden inside the programme specs. If
SPEC-019 identifies substantial missing capability, each coherent provider
family should receive its own later specification rather than expanding this
sequence without review.

## Dependency and review order

1. Review this index and adjust the decomposition.
2. Draft and approve SPEC-014 before defining storage or UI. It establishes the
   product boundary that every later decision relies on.
3. Draft SPEC-015 and SPEC-016 separately. The persisted investigation model
   must be stable before planner behavior is specified. Capabilities are
   reusable motorsport analytical primitives; catalogue wording is not their
   identity.
4. Draft SPEC-017 separately from SPEC-016. Execution, result reuse, caching,
   retry, cancellation, concurrency, and partial failure require their own
   approval boundary.
5. Draft SPEC-018 before detailed catalogue or UI behavior. Evidence states,
   bounded gap proposals, and human authority must not be invented by planner
   or interface components.
6. Draft SPEC-019 against the actual provider inventory and approved reusable
   capabilities. Freeze the provisional question catalogue only after
   real-session review.
7. Draft SPEC-020 using the approved workflow, execution, evidence, and
   catalogue contracts.
8. Draft SPEC-021 last, once the new and legacy workflows can be compared
   concretely. Migration and rollout do not depend on optional LLM support.
9. Produce one implementation plan only after the required specs for the first
   slice are approved and satisfy the Definition of Ready.

## Programme decisions recorded

These programme-level directions were approved on 2026-09-03. SPEC-014 through
SPEC-021 were then approved separately. Implementation remains unauthorized
until an approved first slice satisfies the Definition of Ready and receives an
implementation plan.

| Decision | Approved direction | Remaining later decision |
| --- | --- | --- |
| Product identity | Hybrid investigation and publication workbench | SPEC-021 Draft proposes side-by-side legacy coexistence and defers retirement |
| Investigation-to-publication boundary | Explicit reviewed evidence promotion; charts remain evidence renderings rather than promotion authority | SPEC-009 AMEND-002 is approved; exact application and migration behavior is under SPEC-021 review |
| Core dependency on AI | Complete deterministic no-AI workflow; new optional LLM functionality is deferred from this programme | Any later LLM proposal requires separate authorization |
| Planning and execution | Deterministic planner and separate execution specification | Exact approved behavior is authoritative in SPEC-016 and SPEC-017 |
| Evidence evaluation | Layered categorical states and reason codes with human authority and no aggregate score | Exact approved categories and edge semantics are authoritative in SPEC-018 |
| Initial analytical breadth | Six provider-backed question families over reusable motorsport analytical primitives | Exact approved catalogue, ordering, and fixtures are authoritative in SPEC-019 |
| Device scope | Desktop full investigation plus bounded narrow/mobile inspection, one-relationship review, Run cancellation, and existing publication review | Exact approved action boundary is authoritative in SPEC-020 |
| Competitive-session extensibility | Do not duplicate genuinely shared Race/Sprint primitives, but do not claim Sprint support without separate validation | Sprint catalogue and acceptance scope are deferred |

## Approved initial question catalogue summary

This summarizes the authoritative catalogue in SPEC-019 and introduces no
additional requirement:

- What recorded events accompanied a driver's grid-to-finish and position
  changes?
- During which declared intervals did the recorded direct gap between two
  drivers change?
- What was the measured focal-versus-rival change across a declared pit cycle,
  and was the comparison confounded?
- What do selected representative race-stint samples show about observed pace
  and pace evolution?
- What were the recorded Q1/Q2/Q3 margins and, when comparable, how did Q3
  sectors contribute to the pole-to-P2 gap?
- Which same-compound, shared-tyre-age Practice long-run samples are comparable,
  and what observed paired difference do they show?

The shortlist deliberately favors questions the current typed results can
substantially support. Practice is the lowest-priority initial family because
fuel, mode, setup, tyre preparation, cooling strategy, and programme remain
unobserved. Counterfactual strategy simulation, setup attribution, fuel
correction, damage inference, and deployment-mode analysis are not identifiable
from currently available evidence and remain outside the programme until
separately specified and supported by reliable data.

The catalogue sits above reusable analytical primitives. Provider and
capability design should anticipate chronology, delta or interval analysis,
stint and pace analysis, pit-cycle analysis, session comparison, lap
decomposition, and context or comparability filtering rather than encoding the
wording of today's six questions as provider identities. Tyre/stint, start and
restart, traffic or clean-air, and race-segment investigations are credible
future applications of those primitives, but this index does not add them to
the initial catalogue or claim that current public data supports causal answers.

## Existing specification compatibility points

These are constraints discovered by review, not new requirements:

- SPEC-004 already owns the durable Analysis, session snapshots, chart
  generation and reuse, and the staged Workbench. Investigation persistence or
  execution must extend that authority or receive an explicit amendment.
- SPEC-009 already owns typed-result authority, report dispositions, review,
  freshness, and publication evidence scope. Its AMEND-001 makes generated
  chart instances the current narrative scope. A different investigation-to-
  publication bridge requires an explicit human decision and amendment.
- SPEC-010 through SPEC-012 own session-specific Race, Qualifying, and Practice
  semantics. Catalogue entries may expose those results but may not generalize
  or weaken their reportability, comparability, or causality policies.
- SPEC-013 is In Implementation and already owns standard-weekend synthesis
  over accepted current session evidence. The new investigation stages must
  coexist with it until an approved integration and migration contract changes
  that behavior.

## Candidate cross-spec safeguards

These are proposed invariants to convert into requirements in the appropriate
specifications:

- No LLM is required to create, execute, inspect, review, save, reopen, or
  publish an analysis.
- No LLM calculates measurements or silently chooses a favourable analytical
  interval.
- A generated chart is a rendering of evidence, not the definition of the
  analytical question.
- Supporting and challenging evidence remain visible together.
- Editing prose cannot alter the underlying evidence disposition.
- Missing public data and non-identifiable causal claims remain explicit.
- Automated follow-up planning is bounded and requires a visible stop state.
- Existing typed result authority, provenance, freshness, and export integrity
  are preserved or migrated explicitly.

## First review outcome

The first review approved:

1. The hybrid workflow and explicit reviewed-evidence promotion into the
   existing publication authority.
2. Eight deterministic specifications with planning and execution separated.
3. Six provisional question families over broader reusable analytical
   primitives, with Practice at lower priority.
4. Deferral of new optional LLM functionality.
5. Desktop-first investigation without a mobile-parity promise.
6. Categorical evidence evaluation with reason codes and no aggregate score.
7. Race/Sprint architectural reuse where semantics genuinely match, without
   claiming Sprint support before separate validation.

SPEC-014 through SPEC-021 are approved. The approved initial rollout retains
legacy navigation and defers retirement. SPEC-003 AMEND-009, SPEC-004
AMEND-005, and SPEC-013 AMEND-002 record the required compatibility changes.
Select and approve the first implementation slice before drafting its plan.
