---
doc_type: spec
spec_id: SPEC-019
title: F1 Question Catalogue and Initial Analytical Coverage
status: Superseded
owner: Nelson Jeanrenaud
related_issue:
related_prs: []
delivery_refs: []
affected_components:
  - f1_question_catalogue
  - catalogue_goal_mappings
  - f1_relationship_rule_catalogue
  - catalogue_feasibility
  - acceptance_fixtures
affected_interfaces:
  - local question-catalogue inspection API
  - SPEC-015 Question revision creation
  - SPEC-016 PlanningRequest creation
  - SPEC-018 relationship proposal service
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
  - SPEC-017
  - SPEC-018
conflicts_with: []
last_verified_at: 2026-09-07
---

# SPEC-019: F1 Question Catalogue and Initial Analytical Coverage

## Summary

This spec defines the first six question templates for question-led F1
analysis and maps each one to existing authoritative Race, Qualifying, or
Practice result contracts. The catalogue is a versioned entry layer over
reusable analytical capabilities: it proposes precise wording, goals,
parameters, evaluation targets, limitations, and evidence-relationship rules,
but it does not calculate measurements, select favourable samples, or create a
new provider authority. The initial release covers recorded race chronology,
declared-interval direct-gap change, declared pit-cycle comparison, selected
race-stint pace and observed evolution, official qualifying margins with
conditional Q3 sector contribution, and same-compound shared-tyre-age Practice
long-run comparison. It excludes Sprint and multi-session questions and every
claim that would require fuel correction, setup or damage attribution,
deployment-mode inference, strategy simulation, causal inference, or race
prediction.

## Context

SPEC-010 through SPEC-012 already define authoritative session-specific result
semantics. SPEC-008 owns the shared representative-lap, stint, observed-
evolution, direct-gap, and pit-cycle calculations. SPEC-009 owns typed result
authority and publication findings. Those implementations expose enough
deterministic measurement coverage for a small credible investigation
catalogue, but they do not define which questions the product should offer or
how one selected question becomes confirmed SPEC-016 planning goals.

SPEC-014 establishes the question-led workflow and prohibits LLM-dependent or
unsupported causal analysis. SPEC-015 owns immutable Question revisions and
analyst confirmation. SPEC-016 owns capabilities, feasibility, parameter
binding, deterministic planning, and provider resolution. SPEC-017 owns
execution and result reuse. SPEC-018 owns evidence roles, relationship review,
hypothesis evaluation, Scope promotion, and gap proposals. This specification
owns only the initial F1 catalogue descriptors, their exact goal mappings,
their initial relationship-rule coverage, their ordering, and the acceptance
set that demonstrates honest complete, degraded, unavailable, confounded, and
non-identifiable behavior.

The existing accepted real-session packages provide useful fixed sources:
2023 Bahrain Race; 2024 Bahrain, 2022 Austria, and 2021 Belgium Qualifying;
and 2024 Bahrain FP2, 2023 Netherlands FP2, and 2022 Japan FP2. SPEC-019 may
reuse their exact source snapshots but does not reinterpret their existing
publication acceptance as question-catalogue acceptance.

## Problem statement

A generic text box would force the planner or an LLM to infer analytical intent
from wording. A chart list would expose renderings rather than questions. A
large motorsport catalogue would also overstate what public timing data can
identify and invite confirmation-biased interval, driver, stint, or run
selection.

The application needs a deliberately small catalogue whose questions are
useful to an F1 analyst, map exactly to governed calculations, require the
analyst to confirm consequential choices, preserve contrary and confounding
evidence, and fail honestly when source coverage or identifiability is absent.

## Goals

- Define six exact, versioned initial F1 question templates.
- Map every template to existing semantic result contracts without making
  question wording a provider identity.
- Record required subjects, comparisons, intervals, stints, stops, runs,
  parameters, confirmation points, limitations, and answer boundaries.
- Distinguish complete, conditionally answerable, needs-input, unavailable,
  confounded, and non-identifiable outcomes without inventing measurements.
- Prevent output-driven selection of drivers, intervals, stops, stints, runs,
  laps, or compounds.
- Provide finite deterministic relationship rules that remain proposals under
  SPEC-018 and never become automatic evidence judgments.
- Preserve exact Race, Qualifying, and Practice source authority,
  comparability, quality, and language restrictions.
- Validate the catalogue against fixed real-session snapshots and adversarial
  boundary fixtures.
- Keep Practice deliberately last in catalogue order because its hidden-state
  limitations are materially greater than those of the other families.

## Non-goals

- Creating new measurement providers or changing any existing calculation,
  threshold, result schema, quality grade, reportability rule, or source
  authority.
- Treating catalogue templates, wording, charts, findings, or evidence roles as
  analytical capability identities.
- Natural-language intent classification, unrestricted question-to-provider
  inference, semantic search, LLM prompts, model selection, or API accounts.
- Automatically selecting a driver, comparator, interval, stop, stint, run,
  lap pair, compound, or favourable result.
- Automatically creating or accepting evidence relationships, evaluating a
  Hypothesis, promoting Scope, or publishing a story.
- Counterfactual strategy simulation, setup attribution, fuel correction,
  damage inference, deployment or engine-mode analysis, causal tyre-
  degradation claims, programme-intent inference, or prediction.
- Sprint, Sprint Qualifying or Shootout, testing, live timing, cross-event,
  cross-season, cross-session, or full-weekend catalogue entries.
- Compound-offset estimation, theoretical-best qualifying laps, reconstructed
  official classification, or cross-segment qualifying time comparison.
- Detailed Workbench presentation or mobile behavior; SPEC-020 owns them.
- Publication application, navigation migration, feature flags, or rollout;
  SPEC-021 owns them.

## Users or actors

- **Motorsport analyst:** selects a template, supplies and confirms its exact
  analytical choices, reviews results and limitations, and may author or
  confirm Hypotheses.
- **F1 question catalogue:** exposes immutable template descriptors and creates
  proposed Question, Evaluation Target, and PlanningRequest material.
- **SPEC-016 planner:** consumes only confirmed catalogue goal mappings and
  parameter bindings, then resolves reusable capabilities.
- **Session-specific analytical providers:** remain the sole calculation and
  result-semantics authority.
- **SPEC-018 evidence service:** applies only the finite relationship rules
  allowed for a template and leaves every relationship decision to a human.
- **Bounded local consumer:** lists templates, descriptors, mappings, limits,
  and compatibility without executing analysis.

## Authoritative concepts

### Catalogue authority and identity

The initial catalogue is one immutable application asset with
`catalogue_id = f1-question-catalogue`, `catalogue_version = 1`, and a schema
version. It contains six `QuestionTemplateDescriptor` records in the fixed
order defined below. Every descriptor has a stable `template_id` and positive
`template_version`.

A template descriptor contains:

- parameterized question text and concise display metadata;
- supported session type and one-session scope;
- required and optional semantic goal contracts;
- typed subject, comparator, interval, stop, stint, run, lap-pair, and other
  parameter proposals;
- parameter origin, default class, derivation rule, and confirmation policy;
- proposed Evaluation Target shape and allowed claim kinds;
- required source, coverage, comparability, and quality conditions;
- answer fields, measurement categories, sign and unit conventions;
- allowed relationship-rule IDs;
- limitations, non-identifiable claim classes, and safe language; and
- acceptance-fixture references.

Any change to supported scope, required or optional goals, parameter meaning,
confirmation, derivation, result interpretation, relationship rules,
limitations, or answer contract increments the template version and changes
the catalogue semantic fingerprint. Pure spelling, translation, or display-
only ordering changes do not change semantic identity. Old Question revisions
retain their exact catalogue and template references and remain inspectable.

### Template selection and analyst confirmation

Selecting a template proposes a SPEC-015 Question revision, a structured
SPEC-018 Evaluation Target, and a SPEC-016 PlanningRequest. The analyst must
confirm the Question content, the Evaluation Target, every supplied subject or
comparison choice, and every `analytical_choice` proposal before the plan can
be executable. Selecting a template is not itself confirmation.

Free-form text never selects or changes a template, goal, provider, parameter,
or relationship rule. An analyst may edit question wording while retaining the
mapping only when the structured scope, target, goals, and parameters remain
semantically identical. A semantic change creates a new Question revision and
requires reconfirmation; a request outside an exact template may proceed only
through explicit analyst-selected goals under SPEC-016, not through guessed
catalogue matching.

The catalogue may derive only source-owned identities whose derivation is
fixed before calculation, such as the official Q3 pole and P2 best laps or the
recorded list of a focal driver's stops. A derived list is not a selected
choice. Output values, effect size, position gain, fastest pace, strongest
trend, best overlap, or previous publication selection are never used to
choose a template parameter.

### Initial catalogue and goal mappings

The fixed version 1 order is analytical breadth order, not evidence strength.
Templates 1 through 5 form the primary catalogue; Practice remains present but
last and carries an explicit hidden-state limitation.

| Order | Template ID and question | Required confirmed scope | Required goals | Optional or conditional goals | Safe answer boundary |
| --- | --- | --- | --- | --- | --- |
| 1 | `f1.race.recorded-chronology` — “What recorded events accompanied [driver]'s grid-to-finish and position changes in [Race]?” | One standard Race and one focal driver | `race_classification`, `grid_to_finish_movement`, `position_change_interval`, `pit_stop_sequence`, `neutralisation_periods`, `retirement_status` | None | Recorded official outcome and chronology; co-occurrence is not cause |
| 2 | `f1.race.direct-gap-interval` — “What was the measured direct-gap change between [focal] and [reference] over laps [start]-[end] in [Race]?” | One standard Race, exactly two drivers, and one analyst-confirmed inclusive lap interval | `measured_gap_change` | `pit_stop_sequence`, `neutralisation_periods`, and `position_change_interval` when coverage exists | Direct timing-stream change with exact sign, interval, gaps, and context; never cumulative pace substitution |
| 3 | `f1.race.pit-cycle-comparison` — “What was the measured direct-gap change between [focal] and [rival] across [focal stop], and was the window confounded?” | One standard Race, exactly two drivers, one focal stop, and one confirmed post-stop search window | `measured_pit_cycle_comparison`, `pit_stop_sequence`, `neutralisation_periods` | None | Measured pre/post gap, position crossing, window, and confounders; never an undercut verdict or no-stop estimate |
| 4 | `f1.race.stint-pace-evolution` — “What do [selected driver-stints] show about representative pace and observed pace evolution in [Race]?” | One standard Race and one or two exact analyst-confirmed driver-stints | `stint_pace` for each selected stint | `observed_pace_evolution` for each selected stint and `unrestricted_descriptive_distribution` when two selected stints need a joint non-scalar view | Independent representative-sample summaries and basis-compatible observed slopes; no fuel correction, pure degradation, or automatic ranking |
| 5 | `f1.qualifying.margins-sectors` — “What were the recorded Q1/Q2/Q3 margins and, when comparable, how did Q3 sectors contribute to the pole-to-P2 gap?” | One standard Qualifying session | `qualifying_segment_classification`, `qualifying_margin_comparison` | `qualifying_sector_contribution`, `qualifying_conditions`, `qualifying_interruptions`, and `qualifying_deleted_laps` | Official outcomes and within-segment margins; sector contribution only for the governed comparable Q3 lap pair |
| 6 | `f1.practice.matched-long-runs` — “Are [focal run] and [reference run] comparable on shared tyre age, and what observed paired difference do they show?” | One FP1, FP2, or FP3 session, exactly two drivers, and one exact analyst-confirmed run per driver | `practice_run_chronology`, `practice_long_run_pace`, `practice_long_run_comparison`, `practice_conditions`, `practice_interruptions` | `practice_observed_pace_evolution` and `practice_traffic_context` when supported | Paired observed difference only when SPEC-012 comparability passes; no programme, fuel, setup, mode, tyre-treatment, qualifying, or race-performance inference |

Each goal name in the table is the existing semantic result type. The catalogue
does not pin an implementation or duplicate its schema. SPEC-016 resolves the
current eligible capability adapter and preserves the exact result, provider,
method, and policy versions in the Plan.

### Race template contracts

`f1.race.recorded-chronology` supports a factual or descriptive Evaluation
Target only. Classification and grid-to-finish values use their official source
when available. Position intervals, stops, neutralisations, and retirement
records are ordered by recorded race chronology with exact coverage and may
contextualize one another. Their proximity may never be worded as causing a
position change. DNS, DNF, unclassified, pit-lane starts, penalties, missing
timing, partial track status, and source conflicts remain explicit.

`f1.race.direct-gap-interval` requires the analyst to choose the focal driver,
reference driver, start lap, and end lap without seeing result values. The
interval is inclusive, bounded by the exact snapshot, and uses the SPEC-008
direct-gap formula and sign convention. Positive change means the focal driver
lost time relative to the reference; negative means gained. Reliable direct
timing is mandatory. Lap-valued or mixed gaps, missing endpoints, and broken
coverage are unavailable or degraded with exact reasons. Pit and
neutralisation intersections remain visible context and may confound an
interpretation, but the system does not replace the measurement with summed
representative lap differences.

`f1.race.pit-cycle-comparison` derives the available focal-stop list from
recorded pit boundaries but requires the analyst to select one stop and one
rival. The existing three-race-lap post-stop search window is proposed as an
`analytical_choice`; it must be confirmed and may be changed only within the
existing maximum of five. Pre/post reference points, direct-gap sign, position
crossing, exact or lap-bounded pit interval, rival stop, and SC/VSC/red-flag
intersection follow SPEC-008. Confounded values remain inspectable. The answer
may describe recorded change across the cycle but may not state that a strategy
worked, failed, caused the change, or would have performed differently without
the stop.

`f1.race.stint-pace-evolution` requires exact stint identities and never chooses
the fastest, cleanest, longest, best-fitting, or most favourable stint. Each
stint retains the shared representative-lap exclusions and robust summary from
SPEC-008. An evolution result requires at least five representative samples and
five distinct x values; five-to-seven samples remain provisional. Tyre-age and
stint-progress fits remain different result types and cannot be ranked or
subtracted. With two stints, a joint view is descriptive unless an existing
governed comparison contract is separately selected. The catalogue does not
create a generic cross-driver pace delta.

### Qualifying template contract

`f1.qualifying.margins-sectors` uses the three distinct official concepts from
SPEC-011 and never reconstructs classification by sorting laps. It reports the
Q3 pole-to-P2 margin and Q1/Q2 advancement margins only within their own
segments and only when the official boundary was time-based. Ties, penalties,
no-time entries, withdrawals, missing official data, and deletion-integrity
conflicts retain their governed states.

The official Q3 pole lap and official Q3 P2 best lap are selected by the
existing deterministic source-owned derivation. The sector goal is optional:
missing sectors, unknown condition comparability, mismatch, an invalidating
track-status boundary, or failure to reconcile within 0.003 seconds cannot
block an otherwise sound official-margin answer. Only a `comparable` sector
result may quantify contributions. Sector directions are retained separately;
theoretical-best sectors and cross-segment comparisons are prohibited.

### Practice template contract

`f1.practice.matched-long-runs` derives an unbiased stable list of recorded run
identities and eligibility facts, then requires the analyst to choose exactly
one run for each of two drivers. The list is ordered by source chronology, then
driver identity and run ordinal; pace, effect size, quality, comparability, or
prior selection never orders or preselects candidates.

Both runs must satisfy SPEC-012 long-run status: at least eight representative
timed laps and eight distinct run-progress values on one recorded compound
class. A scalar comparison additionally requires the same recorded dry
compound or same wet compound class, an overlapping session-time window, no
material track-status boundary, compatible recorded wet/dry conditions,
reliable non-decreasing tyre age without unexplained reset, and at least eight
shared tyre-age values with one representative lap per run at every value. The
scalar is the type-7 median of paired lap-time differences at shared tyre ages.

Missing or insufficient tyre age produces `unknown` comparability and no
scalar. Known compound, condition, or track-status mismatch produces
`confounded`. Missing current official Practice classification does not prevent
the run comparison from being investigated, but it remains a visible
limitation and continues to block publication when SPEC-012 requires it. Even
a comparable result states that fuel load, engine or deployment mode, setup,
tyre preparation, cooling, traffic, programme, management, damage, and intent
are unknown; it cannot rank expected Qualifying or Race pace.

### Initial relationship-rule catalogue

The catalogue permits exactly these rule families at version 1. They generate
SPEC-018 proposals only after an analyst confirms an Evaluation Target. Every
proposal retains the exact template, rule, target, Evidence Item, scope,
comparison direction, method, and rule-version identities.

| Rule ID | Eligible use | Permitted proposal behavior |
| --- | --- | --- |
| `f1.authoritative-fact-match` | Official classification, recorded chronology, stops, interruptions, conditions, and retirement facts | Propose `supports` when an exact factual target matches; propose `contradicts` only when the same authoritative concept and scope records an incompatible value; otherwise no directional edge |
| `f1.bounded-delta-direction` | Direct-gap, pit-cycle, qualifying-margin, reconciled-sector, and comparable Practice paired-difference results | Against an explicit expected sign, range, or crossing, propose `supports`, `challenges`, or exact `contradicts` using the governed direction and tolerance; an open or causal target receives no directional proposal |
| `f1.descriptive-sample-alignment` | Race stint pace/evolution and individual Practice long-run/evolution results | Propose support or challenge only for a descriptive target with matching subjects, sample, interval, x basis, units, method, and limitations; never for causal, intent, counterfactual, or predictive wording |
| `f1.recorded-context-intersection` | Stops, neutralisations, interruptions, conditions, traffic tied to an exact lap, and deletion state | Propose `contextualizes` only when exact scope or interval intersects; co-occurrence never becomes support for cause |
| `f1.provider-confounder` | Any governed result explicitly marked confounded or carrying a named material comparison mismatch | Propose `confounds` against the affected comparison or interpretation while retaining the measured observation |
| `f1.required-evidence-insufficient` | Missing, unavailable, unknown-comparability, partial-coverage, source-conflict, or non-identifiable evidence | Propose `insufficient` only for the exact required observation or identification condition; absence is not contradiction |
| `f1.causal-restraint` | Causal, intent, counterfactual, or prediction targets using any initial catalogue result | Permit only context, confounding, or insufficiency proposals; initial catalogue evidence cannot support or contradict the claimed cause, intent, counterfactual, or prediction |

Rule ordering is the table order followed by rule ID. No rule counts edges,
ranks Hypotheses, calculates a score, chooses a result because of its value, or
accepts a relationship. A provider-owned confounder or insufficiency state
takes precedence over a directional proposal for the affected interpretation;
the underlying observation may still support a separate exact factual target.

### Availability, degradation, and non-identifiability

The catalogue summarizes, but does not replace, SPEC-016 feasibility and the
provider-owned analytical state. Missing analyst choices produce
`needs_input`. Unsupported session scope, absent required source data, failed
coverage, or no eligible capability produces `unavailable`. A safe optional
goal may be absent only where this spec explicitly permits it, and the answer
must identify the omission. Known comparison mismatch remains `confounded` in
the typed result or evidence graph rather than being relabelled as successful.

Requests for strategy intent or counterfactual success, pure tyre degradation,
fuel-corrected pace, setup or damage attribution, engine or deployment mode,
Practice programme intent, or race prediction are `not_identifiable` under the
initial catalogue when they depend only on the declared public data. The
system must not describe these claim classes as universally unknowable: a
future approved source and method could add a new capability and template.

### Acceptance set

Implementation must preserve immutable acceptance metadata for the exact
source snapshot, catalogue and template versions, capability registry,
planner, providers, methods, policies, results, relationship rules, and
expected outcome. Existing package hashes may identify reused source snapshots;
new network retrieval during acceptance is not permitted. Every Race subject,
comparator, interval, stop, and stint and every Practice run pair must be fixed
in the acceptance manifest before its first catalogue Plan or Run, with a
source-only selection rationale; result values cannot be used to revise the
selection.

The initial real-session set is:

| Session | Required catalogue evidence |
| --- | --- |
| 2023 Bahrain Grand Prix Race | Exercise all four Race templates with analyst-declared driver, comparator, lap interval, stop, and stint choices; prove official chronology, direct-gap and pit-cycle sign conventions, representative-sample accounting, and no output-driven selection |
| 2024 Bahrain Qualifying | Produce official Q1/Q2/Q3 outcomes and margins plus a reconciled comparable pole-to-P2 sector contribution |
| 2022 Austria Qualifying | Preserve the known deleted-lap integrity conflict as an explicit blocker or insufficiency instead of silently asserting a complete answer |
| 2021 Belgium Qualifying | Preserve wet, interruption, no-time, and sector-direction-reversal behavior without cross-condition or theoretical-best substitution |
| 2024 Bahrain FP2 | Produce at least one analyst-selected comparable same-compound, shared-tyre-age paired result while retaining unknown fuel and programme limitations |
| 2023 Netherlands FP2 | Exercise a recorded interruption and ensure affected run pairs are contextualized, confounded, or rejected under the exact window rules |
| 2022 Japan FP2 | Exercise wet or mixed-condition run matching and reject or qualify an incompatible comparison rather than mixing compound classes or conditions |

Deterministic constructed fixtures supplement, but do not replace, those seven
sessions for boundary values, missing endpoints, ties, absent official
classification, lap-valued gaps, interval reversal, minimum sample counts,
tyre-age resets, rule conflict, unsupported Sprint scope, and every
non-identifiable claim class.

## Functional requirements

### REQ-001: Maintain one versioned F1 question catalogue

- **Statement:** The system must maintain the versioned catalogue and six
  immutable descriptors defined in Authoritative concepts.
- **Rationale:** Question entry needs stable semantic authority and historical
  reproducibility.
- **Acceptance criteria:** Catalogue ID/version, schema version, descriptor
  identities, semantic fingerprint, and fixed order validate; old versions
  remain readable; exactly six version 1 templates are enabled.
- **Verification method:** Schema, fingerprint, ordering, and compatibility
  tests.
- **Evidence location:** Traceability table below.

### REQ-002: Keep templates separate from capabilities and renderers

- **Statement:** A template must map to semantic result goals without becoming
  a capability, provider, result, chart recipe, finding, or evidence authority.
- **Rationale:** User-facing wording and measurement implementation have
  different identities and lifecycles.
- **Acceptance criteria:** Changing display copy does not change provider
  resolution; removing a renderer does not remove a template's analytical
  goals; template selection creates no result or evidence edge; registry
  boundary tests reject identity substitution.
- **Verification method:** Architecture and cross-registry contract tests.
- **Evidence location:** Traceability table below.

### REQ-003: Create confirmed structured requests

- **Statement:** Template selection must propose a Question revision,
  Evaluation Target, goals, and parameter bindings and require the analyst
  confirmations defined in this spec before executable planning.
- **Rationale:** A displayed question is not sufficient analytical consent.
- **Acceptance criteria:** Unconfirmed subjects, comparison choices, intervals,
  stops, stints, runs, or analytical defaults produce `needs_input`; confirmed
  material carries exact template provenance; selecting or previewing a
  template performs no execution.
- **Verification method:** Creation, confirmation, and authorization tests.
- **Evidence location:** Traceability table below.

### REQ-004: Reject semantic drift in edited question text

- **Statement:** Edited wording may retain a catalogue mapping only while its
  structured target, goals, scope, and parameters remain semantically
  identical.
- **Rationale:** Free-form wording must not silently change measurement intent.
- **Acceptance criteria:** Display-only edits preserve mapping; scope, claim-
  kind, expected-observation, goal, or parameter changes create a new Question
  revision and require confirmation; unsupported free-form requests never
  resolve by guessed intent.
- **Verification method:** Revision and semantic-compatibility tests.
- **Evidence location:** Traceability table below.

### REQ-005: Prevent favourable parameter selection

- **Statement:** Catalogue derivation, proposal, ordering, and defaults must not
  inspect analytical output values or optimize for a conclusion.
- **Rationale:** Output-driven selection creates confirmation bias.
- **Acceptance criteria:** Permutation tests show identical source-owned lists
  and proposals regardless of result values; driver, comparator, interval,
  stop, stint, run, and lap-pair choices follow only the approved confirmation
  or derivation rules; effect size and publication selection are absent from
  selection inputs.
- **Verification method:** Adversarial value-permutation and audit tests.
- **Evidence location:** Traceability table below.

### REQ-006: Provide recorded Race chronology

- **Statement:** `f1.race.recorded-chronology` must request and compose the six
  Race session-spine result types for one selected driver under SPEC-010.
- **Rationale:** Analysts need a governed factual sequence before explanatory
  comparison.
- **Acceptance criteria:** Official outcome, movement, position intervals,
  stops, neutralisations, and retirement state retain source, coverage, order,
  and limitations; partial and exceptional status stays explicit; generated
  text never turns accompaniment into cause.
- **Verification method:** Mapping, chronology, source-authority, and language
  tests.
- **Evidence location:** Traceability table below.

### REQ-007: Measure only declared Race direct-gap intervals

- **Statement:** `f1.race.direct-gap-interval` must use one analyst-confirmed
  two-driver lap interval and the governed measured direct-gap contract.
- **Rationale:** Searching the race for a favourable interval would bias the
  answer and cumulative pace is a different estimand.
- **Acceptance criteria:** Interval, endpoints, timing coverage, units, formula,
  and sign persist; direct timing is never replaced by summed pace; pit and
  neutralisation context is retained; invalid or missing direct timing returns
  an exact degraded or unavailable state.
- **Verification method:** Sign, interval, missing-coverage, and substitution-
  prohibition tests.
- **Evidence location:** Traceability table below.

### REQ-008: Compare only one declared pit cycle

- **Statement:** `f1.race.pit-cycle-comparison` must apply the existing pit-
  cycle method to one analyst-selected focal stop, rival, and confirmed three-
  to-five-lap search window.
- **Rationale:** A stop comparison needs fixed pre/post references and visible
  confounders.
- **Acceptance criteria:** The default is proposed rather than silently
  applied; references and sign follow SPEC-008; rival stops and neutralisation
  mark confounding; missing timing remains partial or unavailable; no
  counterfactual or strategy-success field or phrase is emitted.
- **Verification method:** Choice, boundary, confounder, and language tests.
- **Evidence location:** Traceability table below.

### REQ-009: Preserve independent Race stint samples

- **Statement:** `f1.race.stint-pace-evolution` must request governed pace and
  observed-evolution results for one or two exact selected driver-stints and
  keep their identities and bases independent.
- **Rationale:** Pooling stints or comparing unlike evolution bases creates a
  false performance claim.
- **Acceptance criteria:** Representative and excluded laps, statistics,
  coverage, quality, x basis, slope units, and limitations persist; unavailable
  or provisional fits stay explicit; tyre-age and stint-progress slopes are
  not ranked together; no generic cross-driver scalar is created.
- **Verification method:** Sample-identity, minimum-count, basis, and language
  tests.
- **Evidence location:** Traceability table below.

### REQ-010: Preserve official Qualifying margins

- **Statement:** `f1.qualifying.margins-sectors` must use official segment,
  advancement, and session concepts and calculate only the governed within-
  segment margins.
- **Rationale:** Lap timing cannot recreate official advancement or validly
  compare across segments.
- **Acceptance criteria:** Q3 pole and Q1/Q2 boundary results retain official
  identities; ties and non-time outcomes expose no fabricated margin; missing
  or conflicting official data remains explicit; cross-segment timing is never
  used.
- **Verification method:** Official-source, margin, tie, penalty, and conflict
  tests.
- **Evidence location:** Traceability table below.

### REQ-011: Make Q3 sector contribution conditional

- **Statement:** The Qualifying template must treat sector contribution as an
  optional goal governed by the SPEC-011 lap-pair and reconciliation contract.
- **Rationale:** Official margins remain answerable when sector evidence is not
  comparable.
- **Acceptance criteria:** The deterministic default uses the official Q3 pole
  and P2 best laps; only valid same-segment, complete, condition-compatible,
  non-interrupted sectors reconciling within 0.003 seconds produce a comparable
  contribution; every other state is explicit and does not erase valid margin
  results.
- **Verification method:** Pair-derivation, reconciliation, optional-goal, and
  degraded-state tests.
- **Evidence location:** Traceability table below.

### REQ-012: Compare only selected compatible Practice long runs

- **Statement:** `f1.practice.matched-long-runs` must compare exactly two
  analyst-selected run identities only under the complete SPEC-012 long-run
  and comparability contract.
- **Rationale:** Unmatched Practice samples cannot support a credible scalar
  comparison.
- **Acceptance criteria:** Candidate order is value-independent; both runs have
  at least eight representative laps; same-compound, time-overlap, condition,
  track-status, reliable tyre-age, and eight-shared-age rules all pass before a
  paired median is exposed; unknown and confounded states expose no scalar.
- **Verification method:** Candidate-order, run-selection, sample, and
  comparability truth-table tests.
- **Evidence location:** Traceability table below.

### REQ-013: Preserve Practice hidden-state limitations

- **Statement:** Every Practice answer and Evaluation Target must retain the
  unknown fuel, setup, mode, tyre-treatment, programme, management, damage, and
  intent limitations and prohibit prediction or competitive ranking.
- **Rationale:** Public timing can compare observed samples but cannot identify
  the hidden operating states behind them.
- **Acceptance criteria:** Comparable, unavailable, and confounded outputs all
  preserve the limitation set; phrase-policy tests reject causal, predictive,
  qualifying-order, race-pace, and programme-intent claims; absent official
  classification remains visible without blocking unrelated investigation.
- **Verification method:** Limitation persistence and adversarial language
  tests.
- **Evidence location:** Traceability table below.

### REQ-014: Apply only the finite relationship rules

- **Statement:** Catalogue-origin investigations must permit only the seven
  version 1 relationship-rule families defined in this spec.
- **Rationale:** Evidence proposals need reviewable coverage rather than ad hoc
  inference.
- **Acceptance criteria:** Every proposal records exact rule and source
  identities; unsupported item, target, role, scope, basis, direction, or
  method combinations produce no proposal; no extension rule is active by
  default; all proposals remain human-reviewed under SPEC-018.
- **Verification method:** Rule-catalogue and six-role truth-table tests.
- **Evidence location:** Traceability table below.

### REQ-015: Prefer confounding and insufficiency safeguards

- **Statement:** A provider-owned material confounder or insufficiency must
  prevent a directional proposal for the affected interpretation without
  deleting the underlying observation.
- **Rationale:** Measured values can remain real while being unsafe evidence for
  a broader claim.
- **Acceptance criteria:** Confounded results propose `confounds`; missing,
  unknown, unavailable, partial, source-conflict, and non-identifiable material
  propose `insufficient` only where exact structure permits; the same
  observation may separately support an exact factual target; absence never
  becomes contradiction.
- **Verification method:** Precedence and multi-target relationship tests.
- **Evidence location:** Traceability table below.

### REQ-016: Preserve distinct analytical outcomes

- **Statement:** Catalogue status must faithfully expose SPEC-016 feasibility,
  SPEC-017 execution, provider result state, and SPEC-018 evaluation without
  collapsing them into one success or failure label.
- **Rationale:** A run may succeed while its evidence is unavailable,
  confounded, or non-identifying.
- **Acceptance criteria:** Needs-input, unavailable, execution failure,
  analytical unavailability, confounding, insufficiency, evaluation, and
  publication readiness remain separate; optional Qualifying evidence cannot
  block valid required goals; no template upgrades a lower-layer status.
- **Verification method:** Cross-layer state-matrix tests.
- **Evidence location:** Traceability table below.

### REQ-017: Reject unsupported session and question scope

- **Statement:** Version 1 must accept only the exact Race, standard
  Qualifying, and FP1/FP2/FP3 scopes declared by its templates and must return
  explicit diagnostics for every excluded scope and claim class.
- **Rationale:** Similar terminology does not make Sprint, weekend, or causal
  semantics equivalent.
- **Acceptance criteria:** Sprint, Sprint Qualifying/Shootout, testing, live,
  cross-session, cross-event, and cross-season targets are unsupported;
  counterfactual, attribution, correction, mode, intent, causal, and prediction
  targets are non-identifiable when they rely only on initial public data; no
  fallback template is guessed.
- **Verification method:** Scope and claim-class matrix tests.
- **Evidence location:** Traceability table below.

### REQ-018: Validate the fixed real-session set

- **Statement:** Catalogue acceptance must execute the seven real-session
  snapshot cases and their required evidence listed in Authoritative concepts.
- **Rationale:** Synthetic fixtures alone do not establish credible F1 behavior
  across ordinary, interrupted, wet, conflicting, and hidden-state conditions.
- **Acceptance criteria:** Every template is exercised; exact source and policy
  identities are retained; complete, degraded, unavailable, confounded, and
  non-identifiable outcomes appear where expected; no acceptance run requires
  the network; results receive recorded analyst review.
- **Verification method:** End-to-end fixture generation, manifest inspection,
  reproducibility comparison, and human analytical review.
- **Evidence location:** Traceability table below.

## Non-functional requirements

### NFR-001: Deterministic and reproducible catalogue behavior

- **Statement:** Identical catalogue, question, target, confirmation, snapshot,
  registry, planner, provider, method, policy, and rule inputs must produce
  byte-equivalent semantic proposals and mappings.
- **Rationale:** Catalogue behavior must be reviewable and cache-safe.
- **Acceptance criteria:** Repeated and permuted discovery runs preserve
  descriptors, mappings, candidate order, diagnostics, rule proposals, and
  fingerprints; timestamps and display-only text do not alter semantics.
- **Verification method:** Repeatability, permutation, and fingerprint tests.
- **Evidence location:** Traceability table below.

### NFR-002: Bounded catalogue and inspection

- **Statement:** Version 1 must expose exactly six enabled templates and seven
  rule families through bounded local inspection.
- **Rationale:** The initial product should be understandable and resistant to
  uncontrolled analytical expansion.
- **Acceptance criteria:** No dynamic network discovery or recursive question
  expansion occurs; payloads paginate or remain within documented limits;
  unsupported requests do not generate substitute templates.
- **Verification method:** Count, payload-bound, and no-network tests.
- **Evidence location:** Traceability table below.

### NFR-003: Analytical language safety

- **Statement:** Catalogue copy, answer labels, diagnostics, and generated
  relationship rationales must preserve measurement category, basis,
  limitations, and non-causal language.
- **Rationale:** Safe calculations can still be misrepresented by stronger
  wording.
- **Acceptance criteria:** Adversarial tests reject cause, intent,
  counterfactual success, pure degradation, fuel correction, setup or damage
  attribution, deployment-mode inference, and prediction; observed,
  descriptive, measured, paired, and unavailable terminology remains accurate.
- **Verification method:** Positive and negative phrase-policy tests plus human
  motorsport review.
- **Evidence location:** Traceability table below.

### NFR-004: Backward compatibility

- **Statement:** Adding or disabling the catalogue must not change existing
  result calculations, report selection, chart generation, Story, Preview,
  Export, or standard-weekend behavior.
- **Rationale:** This specification adds an investigation entry layer rather
  than reinterpreting implemented authority.
- **Acceptance criteria:** Legacy analyses and packages remain readable and
  byte-equivalent where inputs are unchanged; no existing provider or report
  policy version changes; catalogue records can be ignored by older readers.
- **Verification method:** Existing regression suite, package comparison, and
  compatibility inspection.
- **Evidence location:** Traceability table below.

## Security and privacy considerations

### SEC-001: Keep catalogue content inert and bounded

- **Statement:** Template copy, identifiers, parameter labels, limitations, and
  relationship rationales must be treated as inert bounded data in every local
  API and renderer.
- **Rationale:** Even built-in or persisted wording must not become executable
  code or unsafe markup.
- **Acceptance criteria:** Schema length limits apply; HTML, Markdown, path,
  command, and identifier injection fixtures remain inert; catalogue fields
  cannot select arbitrary providers or files.
- **Verification method:** Schema, rendering, injection, and allow-list tests.
- **Evidence location:** Traceability table below.

### SEC-002: Require no network or external account

- **Statement:** Listing, selecting, confirming, planning, executing,
  inspecting, reviewing, and accepting every initial template must work from
  local snapshots without an LLM, API account, or catalogue network service.
- **Rationale:** Deterministic analysis must remain fully usable offline after
  source acquisition.
- **Acceptance criteria:** No catalogue operation opens the network or invokes
  an LLM; offline acceptance passes against fixed snapshots; missing local
  source data returns explicit state rather than fetching data.
- **Verification method:** Dependency inspection and denied-network tests.
- **Evidence location:** Traceability table below.

## Data model impact

### DATA-001: Version question-template descriptors

- **Statement:** The system must validate and fingerprint the catalogue and
  template descriptor fields defined in Authoritative concepts.
- **Rationale:** Goal mapping, limitations, and confirmation semantics must be
  reproducible.
- **Acceptance criteria:** Semantic and display-only fields are distinguished;
  semantic changes require a new template version; references include exact
  catalogue and template identity; unknown newer descriptors remain
  inspectable as unsupported.
- **Verification method:** Model, migration, fingerprint, and forward-version
  tests.
- **Evidence location:** Traceability table below.

### DATA-002: Version relationship-rule descriptors

- **Statement:** Each initial relationship rule must have an immutable ID,
  positive version, eligible templates, result and target contracts, validation
  predicates, permitted roles, precedence, rationale template, and semantic
  fingerprint.
- **Rationale:** Evidence proposals require the same reproducibility as
  analytical mappings.
- **Acceptance criteria:** All seven rules validate; semantic rule changes
  create new identity and stale affected proposal sets under SPEC-018; display-
  only changes do not rewrite accepted history.
- **Verification method:** Rule model, fingerprint, and freshness tests.
- **Evidence location:** Traceability table below.

### DATA-003: Preserve acceptance-manifest authority

- **Statement:** Every real-session acceptance case must record the complete
  immutable identity chain and expected catalogue outcome defined in this spec.
- **Rationale:** Reusing a familiar event name without its exact snapshot and
  policy versions is not reproducible evidence.
- **Acceptance criteria:** Manifests retain source snapshot hashes, template,
  registry, plan, provider, result, method, policy, and rule versions plus
  human verdict; changed identity invalidates current acceptance rather than
  overwriting history.
- **Verification method:** Manifest schema, tamper, relocation, and freshness
  tests.
- **Evidence location:** Traceability table below.

## API impact

### API-001: Expose bounded catalogue inspection

- **Statement:** Local read APIs must list the catalogue in fixed order and
  return one complete descriptor, its mappings, limitations, and current
  compatibility diagnostics without executing analysis.
- **Rationale:** Consumers need to explain available questions before creating
  state.
- **Acceptance criteria:** Responses are typed, bounded, local, stable, and
  distinguish unsupported descriptor versions; reads create no Question, Plan,
  Run, result, relationship, or review record.
- **Verification method:** API schema, ordering, side-effect, and bound tests.
- **Evidence location:** Traceability table below.

### API-002: Separate proposal, confirmation, planning, and execution

- **Statement:** Local mutation APIs must keep template selection, Question and
  target confirmation, PlanningRequest creation, Plan creation, Run
  authorization, relationship review, and evaluation as separate stale-write-
  safe actions.
- **Rationale:** Catalogue convenience must not bypass human authority.
- **Acceptance criteria:** Every action checks exact expected revision and
  fingerprint; stale or unconfirmed writes fail atomically; no endpoint chains
  planning into execution or relationship proposal into acceptance.
- **Verification method:** API authorization, concurrency, atomicity, and
  separation tests.
- **Evidence location:** Traceability table below.

## UI or UX impact

### UX-001: Present a small ordered catalogue with boundaries

- **Statement:** SPEC-020 consumers must present the six templates in approved
  order with session scope, required analyst choices, answer type, and material
  limitations visible before selection.
- **Rationale:** Analysts should understand what a template can answer before
  committing to it.
- **Acceptance criteria:** Practice appears last and shows its hidden-state
  limitation; unsupported session and claim types are not advertised as
  answerable; the surface does not rank templates by effect or prior outcome.
- **Verification method:** Component, copy, ordering, and accessibility tests.
- **Evidence location:** Traceability table below.

### UX-002: Make analytical choices explicit

- **Statement:** Consumers must show every required subject, comparator,
  interval, stop, stint, run, lap pair, and analytical default before
  confirmation.
- **Rationale:** Hidden defaults and auto-selected samples undermine analyst
  control.
- **Acceptance criteria:** Source-derived candidate lists are neutrally
  ordered; no candidate is preselected from output values; the three-lap pit
  window is visibly proposed; confirmation identifies the exact resulting
  Question revision and PlanningRequest.
- **Verification method:** Interaction, ordering, confirmation, and
  accessibility tests.
- **Evidence location:** Traceability table below.

### UX-003: Keep limitations and adverse states beside answers

- **Statement:** Consumers must display basis, coverage, quality,
  comparability, confounders, insufficiency, and non-identifiability beside the
  affected answer or proposal.
- **Rationale:** A clean result view must not hide why a broader interpretation
  is unsafe.
- **Acceptance criteria:** Optional missing sectors do not look like complete
  sector evidence; measured confounded values remain visible; Practice unknowns
  stay attached to the comparison; unavailable and non-identifiable are
  distinguishable; no aggregate evidence score appears.
- **Verification method:** State, copy, responsive, and accessibility tests.
- **Evidence location:** Traceability table below.

## Configuration impact

- The built-in catalogue and relationship-rule catalogue are named versioned
  application assets, not editable runtime configuration.
- Version 1 enables exactly six templates and seven rule families.
- Templates cannot be reordered, widened to new sessions, or made optional by
  environment variable without a new approved specification or amendment.
- Extensions remain disabled for catalogue mapping and relationship proposal
  by default. Enabling an analytical capability under SPEC-016 does not add a
  question template.
- No LLM, model, API key, prompt, cost, confidence threshold, evidence weight,
  automated selection, or autonomous-run setting is introduced.

## Error handling

- Missing or unsupported catalogue versions remain inspectable and cannot
  create a new executable request.
- Invalid mappings, unknown result contracts, duplicate template IDs, invalid
  rule references, or fingerprint mismatches reject catalogue loading.
- Missing analyst choices and unconfirmed analytical defaults return
  `needs_input` with exact fields.
- Unsupported sessions and absent required capabilities or source coverage
  return explicit unavailable diagnostics; no fallback template or network
  fetch occurs.
- Non-identifiable claim classes return the exact limitation and do not plan a
  proxy measurement.
- Optional Qualifying sector failure preserves required official-margin goals
  and records the omission.
- Confounded or unknown Practice comparisons expose no scalar and preserve
  each underlying run observation.
- A stale catalogue, Question, target, PlanningRequest, rule set, or snapshot
  rejects mutation without overwriting the current record.
- Acceptance-manifest mismatch invalidates current acceptance without deleting
  older evidence.

## Edge cases

- A driver starts from the pit lane, retires, is unclassified, or has no
  complete position stream.
- Race position changes coincide with a pit stop or neutralisation.
- A declared direct-gap interval has a missing start or end point, a lap-valued
  gap, or a sign crossing.
- The focal or rival driver pits inside the pit-cycle comparison window.
- The analyst chooses a three-, four-, or five-lap post-stop window.
- A Race stint has fewer than five representative laps, non-monotonic tyre age,
  or only a stint-progress fit.
- Two Race stints use different evolution bases or compounds.
- Official Qualifying order conflicts with a faster deleted timing lap.
- A Q1/Q2 advancement result is tied or not time-based.
- A Q3 lap lacks one sector, crosses an interruption, uses a different wet/dry
  class, or fails 0.003-second reconciliation.
- Practice official classification is absent while run timing remains usable.
- A Practice run has seven representative laps, an unexplained tyre-age reset,
  only seven shared tyre ages, a compound mismatch, or a condition change.
- An analyst edits neutral question wording into a causal or predictive claim.
- A result factually supports one target but confounds another.
- A Sprint session resembles Race data but has no approved catalogue support.
- The exact real-session snapshot is missing locally during acceptance.

## Acceptance criteria

SPEC-019 is satisfied when:

1. One versioned catalogue exposes exactly the six approved templates in fixed
   order and old references remain reproducible.
2. Every template maps to existing semantic results without duplicating
   capability, provider, renderer, finding, or evidence authority.
3. All consequential subjects, intervals, stops, stints, runs, and analytical
   defaults require explicit confirmation and are never output-selected.
4. The four Race templates preserve chronology, direct-gap, pit-cycle,
   representative-sample, basis, and non-causal semantics.
5. The Qualifying template preserves official within-segment margins and makes
   sector contribution optional and strictly comparable.
6. The Practice template exposes a scalar only for selected same-compound,
   shared-tyre-age compatible long runs and always retains hidden-state limits.
7. Seven finite relationship rules propose only structurally eligible edges
   and preserve human-only review without scoring.
8. Unsupported scope, unavailable evidence, confounding, insufficiency, and
   non-identifiability remain distinct and visible.
9. Seven fixed real-session cases plus deterministic boundary fixtures pass
   reproducibility, analytical, and human review without network access.
10. Existing result, report, publication, export, and weekend behavior remains
    unchanged, and repository governance, specification, and drift validators
    pass.

## Verification matrix

| Requirement ID | Acceptance criterion | Verification method | Test / command / manual check | Evidence location | PR reference |
| -------------- | -------------------- | ------------------- | ----------------------------- | ----------------- | ------------ |
| REQ-001 | One catalogue exposes six ordered versioned templates | Automated | Catalogue schema, count, order, and compatibility tests | See traceability table | |
| REQ-002 | Templates do not become provider or rendering authority | Automated/inspection | Cross-registry boundary tests | See traceability table | |
| REQ-003 | Structured request material requires exact confirmation | Automated | Creation and authorization tests | See traceability table | |
| REQ-004 | Semantic edits revise and reconfirm mappings | Automated | Question revision compatibility tests | See traceability table | |
| REQ-005 | No analytical output selects a parameter | Automated | Adversarial value-permutation tests | See traceability table | |
| REQ-006 | Race chronology preserves six governed spine results | Automated/manual | Chronology and language tests | See traceability table | |
| REQ-007 | Race direct-gap uses only the declared interval and stream | Automated | Formula, sign, interval, and missing-data tests | See traceability table | |
| REQ-008 | Pit-cycle choice, window, and confounders remain exact | Automated | Pit-cycle boundary and phrase tests | See traceability table | |
| REQ-009 | Race stint pace/evolution retains independent samples and bases | Automated | Sample, threshold, basis, and language tests | See traceability table | |
| REQ-010 | Qualifying outcomes and margins retain official authority | Automated | Official, margin, tie, and conflict tests | See traceability table | |
| REQ-011 | Q3 sector contribution is optional and strictly comparable | Automated | Pair, reconciliation, and degraded tests | See traceability table | |
| REQ-012 | Practice scalar requires two selected compatible long runs | Automated | Run and comparability truth table | See traceability table | |
| REQ-013 | Practice answers retain all hidden-state limitations | Automated/manual | Phrase and limitation tests | See traceability table | |
| REQ-014 | Exactly seven finite rules produce proposals only | Automated | Rule inventory and role truth table | See traceability table | |
| REQ-015 | Confounding and insufficiency block unsafe direction | Automated | Precedence and multi-target tests | See traceability table | |
| REQ-016 | Planning, execution, analysis, evaluation, and publication states remain distinct | Automated | Cross-layer state matrix | See traceability table | |
| REQ-017 | Unsupported sessions and claim classes fail explicitly | Automated | Scope and identifiability matrix | See traceability table | |
| REQ-018 | Seven real-session snapshots cover all templates and adverse states | Automated/manual | End-to-end manifests and analyst review | See traceability table | |
| NFR-001 | Semantic catalogue behavior is deterministic | Automated | Repeatability, permutation, and fingerprint tests | See traceability table | |
| NFR-002 | Catalogue and inspection remain bounded and offline | Automated | Count, payload, recursion, and network tests | See traceability table | |
| NFR-003 | All wording preserves analytical limits | Automated/manual | Phrase policy and motorsport review | See traceability table | |
| NFR-004 | Existing behavior remains unchanged | Automated/inspection | Full regression and package comparison | See traceability table | |
| SEC-001 | Catalogue data remains inert and bounded | Automated | Injection, schema, and allow-list tests | See traceability table | |
| SEC-002 | No catalogue operation requires network, LLM, or account | Automated/inspection | Denied-network and dependency tests | See traceability table | |
| DATA-001 | Template descriptors validate, version, and fingerprint | Automated | Model and forward-version tests | See traceability table | |
| DATA-002 | Relationship rules validate, version, and stale correctly | Automated | Rule model and freshness tests | See traceability table | |
| DATA-003 | Acceptance manifests retain the complete identity chain | Automated | Manifest tamper and relocation tests | See traceability table | |
| API-001 | Read APIs are bounded, stable, and side-effect free | Automated | API schema and side-effect tests | See traceability table | |
| API-002 | Mutations preserve every human authorization boundary | Automated | API concurrency and separation tests | See traceability table | |
| UX-001 | Six templates expose scope and limits in approved order | Manual/automated | SPEC-020 component and accessibility tests | See traceability table | |
| UX-002 | Consequential choices and proposed defaults are explicit | Manual/automated | SPEC-020 interaction tests | See traceability table | |
| UX-003 | Basis, limitations, and adverse states remain beside answers | Manual/automated | SPEC-020 state and responsive tests | See traceability table | |

## Test plan

Implementation verification must include:

- strict catalogue, descriptor, relationship-rule, and acceptance-manifest
  schemas; semantic versus display fingerprint cases; old/new version reading;
- exactly six enabled templates, seven enabled rules, fixed order, bounded
  payloads, and no dynamic or network catalogue discovery;
- template selection, Question revision, Evaluation Target, goal mapping,
  analyst confirmation, PlanningRequest, Plan, Run, relationship review, and
  Evaluation authorization boundaries;
- free-form display edits, semantic edits, unsupported requests, and explicit
  analyst-selected goals outside catalogue matching;
- permutations of result magnitudes, source ordering, discovery ordering,
  prior selections, and renderer availability proving no favourable selection;
- complete and degraded Race chronology including DNF, unclassified, pit-lane
  start, partial timing, overlapping context, and source conflict;
- direct-gap formula, sign, interval bounds, missing endpoints, lap-valued gaps,
  broken coverage, pit/neutralisation context, and cumulative-pace rejection;
- pit-cycle stop selection, three/four/five-lap windows, exact and lap-bounded
  boundaries, rival stops, neutralisation, missing gap data, and no
  counterfactual language;
- representative Race stint samples, explicit exclusions, robust summaries,
  five-sample evolution boundary, provisional fits, tyre-age fallback,
  incompatible bases, and no generic cross-driver scalar;
- official Qualifying classification, advancement, ties, penalties, no-time
  entries, deleted-lap conflicts, same-segment margins, official pole/P2 lap
  derivation, sector completeness, 0.003-second reconciliation, condition and
  interruption comparability, and optional-sector degradation;
- Practice run chronology, neutral candidate ordering, exact run selection,
  seven/eight-lap boundary, coverage, same compound, time overlap, conditions,
  interruptions, reliable tyre age, seven/eight shared-age boundary, paired
  median arithmetic, unknown and confounded states, and missing official
  classification;
- every hidden-state and unsupported-claim phrase prohibition, including
  causal, intent, counterfactual, fuel-corrected, setup, damage, deployment,
  pure-degradation, qualifying/race ranking, and prediction wording;
- seven-rule role, direction, scope, target-kind, basis, method, confounder,
  insufficiency, causal-restraint, precedence, freshness, and human-review
  truth tables with no score or auto-acceptance;
- all seven fixed real-session snapshot cases with immutable manifests,
  repeated results, denied network, and recorded human motorsport review;
- existing SPEC-008 through SPEC-013 analytical, report, reader, package, API,
  frontend, and standard-weekend regressions; and
- governance, specification, drift, and whitespace validation.

## Rollback plan

The catalogue is additive and remains behind the question-led workflow.
Disabling it removes the six template entry points but does not remove or alter
existing capabilities, Plans, Runs, results, evidence, reports, charts,
packages, or legacy Workbench behavior. Existing catalogue-origin Question
revisions retain exact descriptors and remain inspectable; they do not remap to
a different template version.

Rollback never rewrites a Question into free text, changes a confirmed
parameter, substitutes a provider, deletes an adverse result, or re-evaluates a
Hypothesis. Unsupported newer descriptors remain read-only. Re-enabling a
compatible catalogue version restores entry points without fetching data or
changing historical authorities.

## Open questions

None. Detailed catalogue presentation belongs to SPEC-020. Publication
application, legacy coexistence, and rollout belong to SPEC-021. Any new
provider family, Sprint catalogue, multi-session question, or formerly non-
identifiable claim requires a separately approved specification or amendment.

## Human decisions required

- [x] Approve exactly six initial templates, with Practice included but ordered
      last because of its material hidden-state limitations.
- [x] Approve the four Race boundaries: factual chronology, analyst-declared
      direct-gap interval, one declared pit cycle, and one or two exact
      driver-stints without a generic cross-driver scalar.
- [x] Approve the three-lap pit-cycle window as a visible catalogue proposal
      requiring confirmation, with the implemented five-lap maximum retained.
- [x] Approve one combined Qualifying template whose official margins remain
      required and whose official pole-to-P2 Q3 sector contribution is optional
      and strictly governed by SPEC-011 comparability.
- [x] Approve one Practice template requiring analyst-selected same-compound,
      shared-tyre-age long runs and prohibiting fuel, programme, setup, mode,
      tyre-treatment, prediction, and competitive-ranking conclusions.
- [x] Approve exactly seven finite relationship-rule families, all proposal-
      only, with provider confounding or insufficiency blocking an unsafe
      directional proposal and no aggregate score.
- [x] Approve unsupported initial scope for Sprint, Sprint
      Qualifying/Shootout, testing, live, cross-session, cross-event,
      cross-season, causal, counterfactual, attribution, correction, mode,
      intent, and prediction questions.
- [x] Approve the seven-session acceptance set, reusing exact accepted source
      snapshots while requiring new catalogue-specific verification and human
      review.
- [x] Approve SPEC-019 as written before implementation or SPEC-020 drafting.
- [x] Accept the seven-case analytical results and their stated limitations.

Recommended decisions: approve every item above. This keeps the initial
catalogue small enough to understand, covers the strongest existing analytical
providers, makes every consequential comparison human-selected, and uses
adverse real sessions to prove that the product refuses unsafe answers.

Approved by Nelson Jeanrenaud in Codex on 2026-09-04, including every
recommended decision above.

The seven-case analytical acceptance evidence was accepted by Nelson
Jeanrenaud in Codex on 2026-09-07.

## Conflict check

- **SPEC-004:** Existing Analysis snapshots, generated charts, and staged
  Workbench remain authoritative. The catalogue references exact snapshots and
  creates investigation-side proposals; it adds no parallel data-loading or
  chart authority. A targeted SPEC-004 amendment remains required before
  implementation as already recorded by SPEC-015 through SPEC-018.
- **SPEC-008:** All representative-lap, summary, evolution, direct-gap, and pit-
  cycle calculations, sign conventions, thresholds, and confounders remain
  unchanged. The catalogue only maps questions to those semantic results.
- **SPEC-009:** Typed results, findings, report dispositions, review, and
  publication remain authoritative. Catalogue ordering is not report selection
  and relationship proposals are not findings.
- **SPEC-010:** Race classification and chronology remain source-governed. This
  spec narrows initial questions and never upgrades partial or substituted
  evidence.
- **SPEC-011:** Official Qualifying concepts, within-segment margins, Q3 lap-
  pair default, sector reconciliation, validity, condition, and integrity rules
  remain unchanged. Optional sector evidence cannot weaken an official-margin
  answer or bypass an integrity conflict.
- **SPEC-012:** Practice run, long-run, comparison, quality, unknown-state, and
  language policies remain unchanged. Investigation availability is distinct
  from publication readiness when official classification is absent.
- **SPEC-013:** No weekend or cross-session template is introduced. Standard-
  weekend synthesis remains unchanged until SPEC-021.
- **SPEC-014 through SPEC-018:** Catalogue descriptors provide the approved
  entry mappings only. Questions, confirmations, plans, runs, results,
  evidence, evaluations, Scope, and publication retain their separate
  authorities and version chains.
- No blocking conflict or supersession is identified in this specification.

## Traceability table

| Requirement ID | Design / component | Implementation (file/function) | Test | Status |
| -------------- | ------------------ | ------------------------------ | ---- | ------ |
| REQ-001 through REQ-005 | Catalogue identity, boundaries, request confirmation, and bias prevention | `analysis/investigations/catalogue.py`; bounded proposal API | `tests/test_question_catalogue.py` identity, mapping, fingerprint, confirmation, and scope cases | Implemented |
| REQ-006 through REQ-009 | Race question mappings | Six-template asset over existing Race result contracts | Catalogue mapping tests, strategy/session-spine regression suites, and accepted real-session evidence | Implemented |
| REQ-010 through REQ-011 | Qualifying question mapping | Qualifying descriptor and conditional goal mappings | Catalogue mapping tests, Qualifying regression, and accepted real-session evidence | Implemented |
| REQ-012 through REQ-013 | Practice question mapping and limitations | Practice descriptor, confirmation parameters, and complete hidden-state limitation | Catalogue limitation/scope tests, Practice regression, and accepted real-session evidence | Implemented |
| REQ-014 through REQ-015 | Relationship-rule catalogue and safeguards | `catalogue.py`; catalogue-aware registry activation in `evidence.py` | Seven-rule order, availability, expected-observation, and causal-restraint tests | Implemented |
| REQ-016 through REQ-018 | State separation, supported scope, and real-session acceptance | Proposal states, unchanged SPEC-016 through SPEC-018 authorities, and seven immutable acceptance manifests | Scope/state tests, `tests/test_spec019_acceptance.py`, offline manifest regeneration, full regression, and recorded human acceptance | Implemented |
| NFR-001 through NFR-004 | Determinism, boundedness, language, and compatibility | Immutable strict descriptors, semantic fingerprints, fixed local assets | Catalogue suite plus full repository regression | Implemented |
| SEC-001 through SEC-002 | Inert local catalogue operation | Strict bounded models and local read/proposal APIs | Length-bound, side-effect, dependency inspection, and full regression | Implemented |
| DATA-001 through DATA-003 | Template, rule, and acceptance-manifest models | Versioned template/rule descriptors and `CatalogueAcceptanceManifest` identity chain | Fingerprint, tamper, relocation, current-authority, source-hash, and offline-regeneration tests | Implemented |
| API-001 through API-002 | Catalogue inspection and separate mutations | `ui/server.py` catalogue reads/proposal plus existing separate Question, Plan, Run, and evidence actions | Catalogue API side-effect test plus existing investigation API authorization/concurrency suites | Implemented |
| UX-001 through UX-003 | Ordered catalogue, explicit choices, and visible limits | Deferred to SPEC-020 | Component, interaction, responsive, and accessibility suites | Approved |

## Implementation notes

Implementation began on 2026-09-07 after explicit human authorization. The
current slice adds the immutable six-template catalogue, seven versioned
relationship-rule descriptors, deterministic semantic fingerprints,
capability compatibility checks, explicit `ready`, `needs_input`,
`unavailable`, and `not_identifiable` proposal states, bounded side-effect-free
inspection/proposal APIs, and catalogue-aware activation of safe proposal
rules in the SPEC-018 evidence service. No analytical provider, result
calculation, renderer, publication policy, or legacy flow changed.

Automated implementation and regression verification is complete. Nelson
Jeanrenaud confirmed the neutral source-order acceptance selections on
2026-09-07. Seven content-addressed manifests now retain the full source,
catalogue, template, capability, provider, method, policy, planner, result, and
rule identity chain and reproduce offline. Nelson Jeanrenaud accepted the
seven-case analytical result summary and its stated limitations on 2026-09-07.
The acceptance manifests now record the accepted human verdict, completing
SPEC-019.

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



