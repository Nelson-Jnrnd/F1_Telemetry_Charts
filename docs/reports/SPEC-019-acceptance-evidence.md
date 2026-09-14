# SPEC-019 Acceptance Evidence

Generated on 2026-09-07 from fixed local snapshots. Network access was denied
for the catalogue acceptance run; the Race session was loaded through the
FastF1 cache-only path and the Qualifying and Practice cases were read from the
existing immutable review packages.

## Selection authority

Nelson Jeanrenaud confirmed the neutral source-order policy on 2026-09-07.
Selections were fixed before the catalogue acceptance calculations and were
not revised from effect size, pace, result quality, publication selection, or
favourable outcome.

- 2023 Bahrain Race: VER against PER, laps 1–10, VER Stop 1 at pit-in lap 14,
  three-lap post-stop window, and VER/PER first stints.
- 2024 Bahrain FP2: HUL Run 3 against PIA Run 3.
- 2023 Netherlands FP2: GAS Run 3 against OCO Run 3, the first confirmed
  chronology-ordered eligible pair intersecting the recorded boundary.
- 2022 Japan FP2: STR Run 3 against PER Run 5, the first confirmed
  chronology-ordered eligible pair requiring qualification.
- Qualifying: the official Q3 pole and P2 best laps use the governed
  deterministic source-owned derivation.

## Results for analytical review

| Case | Observed catalogue outcome | Automated verdict | Human verdict |
| --- | --- | --- | --- |
| 2023 Bahrain Race | All six chronology results available. VER gained 6.688 seconds relative to PER over the declared laps 1–10 direct-gap interval. The VER Stop 1 comparison remains measured but confounded because PER stopped inside its window. First-stint pace and observed evolution remain independent. | Passed | Accepted |
| 2024 Bahrain Qualifying | VER pole margin over LEC: 0.228 seconds. S1 contributed 0.227 seconds; the reconciled other sectors combined to +0.001 seconds. | Passed | Accepted |
| 2022 Austria Qualifying | Official margins remain available. The three-record deleted-lap integrity conflict remains `source_conflict` and is not hidden by otherwise available margin or sector results. | Passed | Accepted |
| 2021 Belgium Qualifying | VER pole margin over RUS: 0.321 seconds. Wet/interrupted context and opposite sector directions remain explicit: RUS gained 0.257 seconds in S1; VER recovered 0.269 in S2 and 0.309 in S3. | Passed | Accepted |
| 2024 Bahrain FP2 | HUL Run 3 versus PIA Run 3 is comparable across eight shared SOFT tyre ages. HUL was 0.920 seconds slower by the paired median; fuel, mode, setup, tyre preparation, programme, and other hidden states remain unknown. | Passed | Accepted |
| 2023 Netherlands FP2 | GAS Run 3 versus OCO Run 3 intersects the recorded boundary and is `confounded`; no scalar ranking is exposed. | Passed | Accepted |
| 2022 Japan FP2 | STR Run 3 versus PER Run 5 has only seven paired tyre ages and remains `unknown`; no scalar ranking is exposed. | Passed | Accepted |

## Identity and reproducibility

The seven manifests under `review-packages/SPEC-019-acceptance/` retain:

- exact source snapshot and source-artifact hashes;
- catalogue, template, capability-registry, capability, provider, method,
  policy, planner, result, and relationship-rule versions and fingerprints;
- confirmed selection values and source-only rationales;
- expected adverse and complete outcomes; and
- separate automated and human analytical verdicts.

`python scripts/generate_spec019_acceptance.py --verify` regenerates every case
from local data and rejects source, catalogue, capability, rule, result, or
manifest drift.

## Human analytical review

- [x] Confirm that the seven outcomes above are analytically correct, useful,
  non-causal, and preserve their stated limitations.

Accepted by Nelson Jeanrenaud in Codex on 2026-09-07.
