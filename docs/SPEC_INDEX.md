# Specification Index

This is the catalog of all specifications in this repository. It is **derived**
documentation: it summarizes specs but does not introduce requirements. If this
index conflicts with a spec, the spec wins.

Specs live under `docs/specs/` and move between lifecycle folders as their
status changes:

- `docs/specs/active/` — Draft and In Review specs being worked on.
- `docs/specs/approved/` — Approved specs, ready to implement.
- `docs/specs/implemented/` — Implemented specs.
- `docs/specs/archived/` — Archived, Superseded, or Rejected specs.

## How to add a spec

1. Copy `docs/specs/SPEC_TEMPLATE.md` to
   `docs/specs/active/SPEC-XXX-short-slug.md`.
2. Pick the next unused `SPEC-XXX` id.
3. Fill in the frontmatter and requirements.
4. Add a row to the table below.

## Spec statuses

`Draft` → `In Review` → `Approved` → `In Implementation` → `Implemented`.
Terminal alternatives: `Superseded`, `Archived`, `Rejected`.

## Index

| Spec ID | Title | Status | Owner | Related issue | Related PRs | Delivery ref | Location |
| ------- | ----- | ------ | ----- | ------------- | ----------- | ------------ | -------- |
| SPEC-001 | F1 Data Analysis Charting Framework | Implemented | Nelson Jeanrenaud | | [] | `d070f5e` | `docs/specs/implemented/SPEC-001-f1-analysis-framework.md` |
| SPEC-002 | V2 Plugin, Preview, and Configuration Workbench | Implemented | Nelson Jeanrenaud | | [] | `d070f5e` | `docs/specs/implemented/SPEC-002-v2-plugin-preview-workbench.md` |
| SPEC-003 | V2 Tailwind UI System and Application Rebuild | Implemented | Nelson Jeanrenaud | | [] | `d070f5e` | `docs/specs/implemented/SPEC-003-v2-tailwind-ui-system.md` |
| SPEC-004 | V2 Analysis Workbench and Staged Run Pipeline | Implemented | Nelson Jeanrenaud | | [] | `d070f5e` | `docs/specs/implemented/SPEC-004-v2-analysis-workbench-pipeline.md` |
| SPEC-005 | V2 Chart Templates and Parameter Presets | Implemented | Nelson Jeanrenaud | | [] | `d070f5e` | `docs/specs/implemented/SPEC-005-v2-chart-templates-and-presets.md` |
| SPEC-006 | Analyst-Grade Chart Parameters and Renderer Semantics | Implemented | Nelson Jeanrenaud | | [] | `d070f5e` | `docs/specs/implemented/SPEC-006-analyst-grade-chart-parameters.md` |
| SPEC-007 | Visual Track Map Range Selection and Race Playback Explorer | Implemented | Nelson Jeanrenaud | | [] | `d070f5e` | `docs/specs/implemented/SPEC-007-track-map-range-and-race-playback.md` |
| SPEC-008 | Race Strategy and Pace Chart Templates | Implemented | Nelson Jeanrenaud | | [] | `a186caa` | `docs/specs/implemented/SPEC-008-race-strategy-chart-templates.md` |
| SPEC-009 | Evidence-Driven Report Synthesis and Review | Implemented | Nelson Jeanrenaud | | [] | | `docs/specs/implemented/SPEC-009-evidence-driven-report-synthesis-review.md` |
| SPEC-010 | Publication-Ready Race Session Reports | Implemented | Nelson Jeanrenaud | | [] | `63f2fc5` | `docs/specs/implemented/SPEC-010-publication-ready-race-session-reports.md` |
| SPEC-011 | Publication-Ready Qualifying Session Reports | Implemented | Nelson Jeanrenaud | | [] | `027d5b2` | `docs/specs/implemented/SPEC-011-publication-ready-qualifying-session-reports.md` |
| SPEC-012 | Practice and Long-Run Reports | Implemented | Nelson Jeanrenaud | | [] | `027d5b2` | `docs/specs/implemented/SPEC-012-practice-and-long-run-reports.md` |
| SPEC-013 | Standard Weekend Synthesis | In Implementation | Nelson Jeanrenaud | | [] | | `docs/specs/approved/SPEC-013-standard-weekend-synthesis.md` |
| SPEC-014 | Question-Led Analysis Product and Workflow Contract | Approved | Nelson Jeanrenaud | | [] | | `docs/specs/approved/SPEC-014-question-led-analysis-product-workflow.md` |
| SPEC-015 | Investigation Records and Persistence | In Implementation | Nelson Jeanrenaud | | [] | | `docs/specs/approved/SPEC-015-investigation-records-persistence.md` |
| SPEC-016 | Deterministic Capability Registry, Feasibility, and Planner | Implemented | Nelson Jeanrenaud | | [] | | `docs/specs/implemented/SPEC-016-deterministic-capability-registry-planner.md` |
| SPEC-017 | Deterministic Investigation Execution and Result Reuse | Implemented | Nelson Jeanrenaud | | [] | | `docs/specs/implemented/SPEC-017-deterministic-investigation-execution-result-reuse.md` |
| SPEC-018 | Investigation Evidence Graph, Evaluation, and Human Review | Implemented | Nelson Jeanrenaud | | [] | | `docs/specs/implemented/SPEC-018-investigation-evidence-evaluation-human-review.md` |
| SPEC-019 | F1 Question Catalogue and Initial Analytical Coverage | Implemented | Nelson Jeanrenaud | | [] | | `docs/specs/implemented/SPEC-019-f1-question-catalogue-initial-coverage.md` |
| SPEC-020 | Investigation Workbench UX | Implemented | Nelson Jeanrenaud | | [] | | `docs/specs/implemented/SPEC-020-investigation-workbench-ux.md` |
| SPEC-021 | Publication Integration, Migration, and Rollout | Approved | Nelson Jeanrenaud | | [] | | `docs/specs/approved/SPEC-021-publication-integration-migration-rollout.md` |

## Specification programmes

Programme indexes are non-authoritative planning and status material. They do
not introduce requirements; the individual files under `docs/specs/` remain
authoritative.

- [Question-Led Analysis Rework Specification Index](reports/QUESTION_LED_ANALYSIS_SPEC_INDEX.md)
  — the eight-spec deterministic sequence, SPEC-014 through SPEC-021, is
  approved; first-slice selection and implementation planning remain separate.

Requirement-level implementation and verification evidence was reconciled on
2026-08-10. `chatbot` is the canonical delivery branch, so a PR or separate
direct-delivery reference is not required there. Commit `d070f5e` remains
recorded as traceability for all seven implemented specs.

> Keep this table in sync with the frontmatter of each spec. `/spec-report` and
> `scripts/validate_drift.py` help detect drift between this index and the
> actual spec files.
