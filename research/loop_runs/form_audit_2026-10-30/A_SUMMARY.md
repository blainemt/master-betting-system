# Wave A — gap audit and NHL zero-point Less test

**No live promotion.** Audit and research are complete; the missing split-TOI exposure defect is a concrete follow-up. The primary earlier-selected form model fails the ranked-incumbent joint score gate. Hot-form /70% /blanket exclusion selectors do not improve both same-cohort proper scores. Split-TOI repair shows promising marginal score gains but worsens Best-N and a daily-builder fix would affect untested More, other points strikes and SOG. No selective side-only probability patch was smuggled into the live path.

See GAP_AUDIT.md / GAP_AUDIT.json for 86 evidence-linked input classifications across NBA, NHL, NFL, CFB and generic More/Less. CFB has no live model or event cohort. NBA/NFL have audits, not newly calibrated models. No claim that merely having a feature validates its incremental value.

## Protocol and incumbent identity

A_PREREG.md freezes formulas before narrow scoring. The16:08 amendment adds separately labelled incumbent/historical/split-repair checks;16:21 records the existing copied-market-source exclusion after discovering misleading populated model_prob. Parameters were not retuned. These previously examined historical slates are chronological replay, not untouched blind evidence. All fits/weight selection require strictly earlier PT date and grade available before PT midnight. Features require native box date strictly before both capture and game PT dates. Frozen current NHL bundle trained throughOct19 is used only afterOct19.

Current top_lists distribution comes from saved P0/v3 daily PMF, not projection_v4 C1. NHL points has no fitted tail map; its proxy SOG book-strike fallback is effectively identity here. Ranked Less additionally uses cal_blend: we refit the same calibration recipe using only earlier-grade-valid NHL Under model-source records; today’s fitted live calibration would contaminate October evaluation. Captured forecast / pick_log / snapshot predictions remain separate from historical current-family OOF diagnostics.

5,000 paired whole-event bootstrap draws, seed 103001, percentile95% intervals. Gains = incumbent loss minus candidate loss; positive favors candidate. Same events receive common weights in before/after Best-N portfolios. Empty/one-event cohorts have no meaningful population inference. Frozen fitted weights are held fixed in bootstrap; no uncertainty claim for parameter search or only 4 PT dates.

## Source coverage

Raw saved sources: {'pick_log': 151, 'forecasts': 662, 'list_snapshots': 12}. Unique model-source target contracts before exclusions:700; exclusions:{'non_model_source': 27, 'ungraded': 262, 'missing_model': 12, 'less_than_5_histories': 2, 'unmatched_or_ambiguous_name': 7}. Evaluated saved cohort 417 / 22 / 4 rows/games/dates. Source probability disagreements are retained in A_results.json; earliest model-bearing pregame probability plus first terminal grade, not repeated-display pseudo-replication.

Native cache:4149 final games /149342 positive-TOI player-games. Historical NHL contracts:14298; points0.5:6578; projection_v4 scored points0.5:6404. These research probabilities are not the live incumbent. Current-family retained OOF joins are reported below;2023 has no earlier-trained retained current-family forecast and is training only.

The all-history sources reviewed include models/accuracy/audit.py and served_a2.py (explicit served-vs-C1 mismatch), models/pick_tracking.py (pregame/CLV/grades), iteration scorecards, final_2026-10-29_work boxes, and all retained historical points OOF arrays. Missing timestamped historical availability/role inputs are not manufactured. Postmortem ESPN JSONs lacking native NHL schema cannot silently replace native ID boxes.

## Parameters selected on earlier dates

| Test PT date | Timely earlier rows | Last training PT date | A1 form weight |
|---|---:|---|---:|
| 2026-10-21 | 0 | None | 0 |
| 2026-10-22 | 0 | None | 0 |
| 2026-10-28 | 68 | 2026-10-21 | 0.5 |
| 2026-10-29 | 212 | 2026-10-28 | 0.5 |

A1 mean=(.5 season rate+.3 last10 rate+.2 last5 rate)×last5 TOI×PP-trend ratio clipped.8–1.2. Rates shrink by150 TOI minutes; season anchors to previous season (.45/14 fallback). Probability blend weight chosen by earlier Brier from0/.25/.5 after20 timely rows; earlier dates choose0 when underpowered. Fixed.25 is a predeclared diagnostic, not a holdout-selected replacement for A1. A2 blocks>=3 scoring appearances in full last5; A3 requires Model>=.70; A4 fixed50/50 captured no-vig; A5 blanket zero-point Less exclusion; A6 fallback ES=total only on missing split record.

## Primary affected-cohort score results

| Feature | Status | Affected rows / games / dates | Brier gain [95%CI] | Log-loss gain [95%CI] | Reason |
|---|---|---:|---|---|---|
| A1 adaptive form | NOT PROMOTED | 331 / 11 / 2 | +0.00413336 [-0.00029498, +0.00922735] | +0.01025624 [+0.00000545, +0.02202138] | Primary ranked incumbent Brier CI crosses0; Best20 decreases |
| A1 fixed.25 diagnostic | NOT PROMOTED | 417 / 22 / 4 | +0.00289214 [+0.00086289, +0.00505388] | +0.00679773 [+0.00208009, +0.01189454] | Both marginal score CIs positive, but diagnostic was not earlier-selected primary; historical confirmation fails; Best20 decreases |
| A4 book50 | NOT PROMOTED | 237 / 22 / 4 | +0.00688850 [+0.00001159, +0.01472046] | +0.01436887 [-0.00058715, +0.03137624] | Ranked incumbent log-loss CI crosses0; Best20 decreases |
| A6 split-TOI, cal replay | NOT PROMOTED | 417 / 22 / 4 | +0.00832281 [+0.00043784, +0.01687659] | +0.01824012 [+0.00062668, +0.03690156] | Marginal score screen positive; unmatched saved-input replay and Best20 decrease; daily fix affects untested cohorts |
| A6 exact saved matching, affected only | NOT PROMOTED | 321 / 11 / 2 | +0.01969002 [+0.00404106, +0.03551992] | +0.04558751 [+0.01059545, +0.08137171] | Raw matching-cohort sensitivity only; no proof for untested More/other strikes/SOG or nonworsening selection |
| A2 last5>=3 gate | NOT PROMOTED | 290 / 18 / 4 retained | +0.00000000 [+0.00000000, +0.00000000] | +0.00000000 [+0.00000000, +0.00000000] | Unchanged probabilities have exactly zero paired score gain; do not compare losses on different membership |
| A3 Model>=70% | NOT PROMOTED | 246 / 13 / 3 retained | +0.00000000 [+0.00000000, +0.00000000] | +0.00000000 [+0.00000000, +0.00000000] | Unchanged probabilities have exactly zero paired score gain; do not compare losses on different membership |
| A5 blanket exclusion | NOT PROMOTED |0 retained target |unavailable (empty)|unavailable (empty)|Broad Best-N unchanged; no calibrated score gain; no evidence for blanket ban|

## Absolute proper scores and reliability

| Comparator / candidate | Rows / games / dates | Brier before → after | Log-loss before → after | ECE before → after |
|---|---:|---|---|---|
| A1 adaptive form | 331 / 11 / 2 | 0.22959744 → 0.22546408 | 0.65111983 → 0.64086359 | 11.51% → 9.55% |
| A1 fixed.25 diagnostic | 417 / 22 / 4 | 0.22282652 → 0.21993438 | 0.63653849 → 0.62974075 | 8.03% → 6.84% |
| A4 book50 | 237 / 22 / 4 | 0.23961244 → 0.23272395 | 0.67122847 → 0.65685960 | 10.08% → 6.21% |
| A6 split-TOI, cal replay | 417 / 22 / 4 | 0.22282652 → 0.21450372 | 0.63653849 → 0.61829837 | 8.03% → 4.83% |
| A6 exact saved matching, affected only | 321 / 11 / 2 | 0.23422266 → 0.21453264 | 0.66366375 → 0.61807623 | 13.94% → 5.17% |

### A1 adaptive form

ECE 11.51% → 9.55%; fixed-cohort hit 59.52% → 59.52% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 0 / — / — | 0 / — / — |
| 0.3–0.4 | 0 / — / — | 0 / — / — |
| 0.4–0.5 | 15 / 47.08% / 20.00% | 25 / 46.80% / 24.00% |
| 0.5–0.6 | 42 / 55.19% / 33.33% | 40 / 55.25% / 37.50% |
| 0.6–0.7 | 73 / 65.79% / 52.05% | 94 / 65.02% / 55.32% |
| 0.7–0.8 | 128 / 74.83% / 64.84% | 123 / 74.77% / 68.29% |
| 0.8–0.9 | 71 / 82.93% / 80.28% | 45 / 83.11% / 80.00% |
| 0.9–1.0 | 2 / 92.11% / 100.00% | 4 / 91.90% / 100.00% |

### A1 fixed.25 diagnostic

ECE 8.03% → 6.84%; fixed-cohort hit 61.63% → 61.63% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 0 / — / — | 0 / — / — |
| 0.3–0.4 | 5 / 36.01% / 60.00% | 5 / 36.06% / 40.00% |
| 0.4–0.5 | 29 / 46.53% / 34.48% | 31 / 46.14% / 38.71% |
| 0.5–0.6 | 65 / 54.72% / 40.00% | 69 / 54.98% / 39.13% |
| 0.6–0.7 | 90 / 65.86% / 58.89% | 103 / 65.89% / 60.19% |
| 0.7–0.8 | 144 / 74.80% / 66.67% | 137 / 74.93% / 68.61% |
| 0.8–0.9 | 81 / 83.30% / 82.72% | 66 / 83.20% / 83.33% |
| 0.9–1.0 | 3 / 91.76% / 66.67% | 6 / 91.44% / 83.33% |

### A4 book50

ECE 10.08% → 6.21%; fixed-cohort hit 54.43% → 54.43% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 0 / — / — | 0 / — / — |
| 0.3–0.4 | 5 / 36.01% / 60.00% | 6 / 37.33% / 33.33% |
| 0.4–0.5 | 29 / 46.53% / 34.48% | 41 / 45.78% / 31.71% |
| 0.5–0.6 | 60 / 54.88% / 41.67% | 69 / 55.30% / 47.83% |
| 0.6–0.7 | 78 / 65.58% / 58.97% | 79 / 64.88% / 63.29% |
| 0.7–0.8 | 53 / 73.67% / 64.15% | 36 / 72.86% / 69.44% |
| 0.8–0.9 | 12 / 82.75% / 91.67% | 6 / 82.21% / 100.00% |
| 0.9–1.0 | 0 / — / — | 0 / — / — |

### A6 split-TOI, cal replay

ECE 8.03% → 4.83%; fixed-cohort hit 61.63% → 61.63% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 0 / — / — | 0 / — / — |
| 0.3–0.4 | 5 / 36.01% / 60.00% | 13 / 36.72% / 30.77% |
| 0.4–0.5 | 29 / 46.53% / 34.48% | 49 / 44.84% / 38.78% |
| 0.5–0.6 | 65 / 54.72% / 40.00% | 81 / 55.12% / 45.68% |
| 0.6–0.7 | 90 / 65.86% / 58.89% | 128 / 65.43% / 67.97% |
| 0.7–0.8 | 144 / 74.80% / 66.67% | 111 / 74.75% / 72.07% |
| 0.8–0.9 | 81 / 83.30% / 82.72% | 34 / 83.50% / 88.24% |
| 0.9–1.0 | 3 / 91.76% / 66.67% | 1 / 91.07% / 0.00% |

### A6 exact saved matching, affected only

ECE 13.94% → 5.17%; fixed-cohort hit 60.12% → 60.12% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 0 / — / — | 1 / 29.95% / 0.00% |
| 0.3–0.4 | 0 / — / — | 17 / 37.89% / 35.29% |
| 0.4–0.5 | 6 / 48.47% / 33.33% | 40 / 45.44% / 30.00% |
| 0.5–0.6 | 40 / 55.59% / 32.50% | 55 / 55.44% / 50.91% |
| 0.6–0.7 | 63 / 65.75% / 44.44% | 71 / 65.34% / 61.97% |
| 0.7–0.8 | 94 / 75.39% / 62.77% | 91 / 75.13% / 70.33% |
| 0.8–0.9 | 106 / 84.28% / 77.36% | 46 / 83.84% / 84.78% |
| 0.9–1.0 | 12 / 91.51% / 75.00% | 0 / — / — |

### A2 hot-form selection membership (not paired forecast change)

ECE 10.45% → 9.11%; fixed-cohort hit 61.63% → 67.24% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 0 / — / — | 0 / — / — |
| 0.3–0.4 | 5 / 36.01% / 60.00% | 0 / — / — |
| 0.4–0.5 | 20 / 46.71% / 45.00% | 3 / 48.59% / 66.67% |
| 0.5–0.6 | 65 / 54.95% / 40.00% | 29 / 54.53% / 51.72% |
| 0.6–0.7 | 81 / 65.77% / 53.09% | 45 / 66.24% / 55.56% |
| 0.7–0.8 | 113 / 75.17% / 64.60% | 85 / 75.54% / 63.53% |
| 0.8–0.9 | 120 / 84.36% / 78.33% | 115 / 84.49% / 78.26% |
| 0.9–1.0 | 13 / 91.47% / 69.23% | 13 / 91.47% / 69.23% |

### A2 hot-form selection

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 75.00% | 20 / 80.00% | +5.00000000 [-1.47058824, +17.11631016] |
| 10 | 40 / 77.50% | 38 / 81.58% | +4.07894737 [-4.54571780, +16.80674043] |
| 20 | 78 / 79.49% | 68 / 82.35% | +2.86576169 [-1.21312894, +9.24422994] |

### A3 probability selection membership (not paired forecast change)

ECE 10.45% → 8.97%; fixed-cohort hit 61.63% → 71.54% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 0 / — / — | 0 / — / — |
| 0.3–0.4 | 5 / 36.01% / 60.00% | 0 / — / — |
| 0.4–0.5 | 20 / 46.71% / 45.00% | 0 / — / — |
| 0.5–0.6 | 65 / 54.95% / 40.00% | 0 / — / — |
| 0.6–0.7 | 81 / 65.77% / 53.09% | 0 / — / — |
| 0.7–0.8 | 113 / 75.17% / 64.60% | 113 / 75.17% / 64.60% |
| 0.8–0.9 | 120 / 84.36% / 78.33% | 120 / 84.36% / 78.33% |
| 0.9–1.0 | 13 / 91.47% / 69.23% | 13 / 91.47% / 69.23% |

### A3 probability selection

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 75.00% | 15 / 86.67% | +11.66666667 [+0.00000000, +33.33333333] |
| 10 | 40 / 77.50% | 30 / 86.67% | +9.16666667 [+0.18351307, +25.79222011] |
| 20 | 78 / 79.49% | 60 / 85.00% | +5.51282051 [+0.82739998, +14.10284281] |

### Ranked Less cal_blend adaptive

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 75.00% | 20 / 80.00% | +5.00000000 [-2.19800420, +12.50000000] |
| 10 | 40 / 77.50% | 40 / 80.00% | +2.50000000 [-4.33438276, +9.71667765] |
| 20 | 78 / 79.49% | 78 / 76.92% | -2.56410256 [-7.34579401, +1.85240964] |

### Ranked Less cal_blend fixed25

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 75.00% | 20 / 85.00% | +10.00000000 [-1.56888545, +26.66666667] |
| 10 | 40 / 77.50% | 40 / 80.00% | +2.50000000 [-4.88777352, +10.91264413] |
| 20 | 78 / 79.49% | 78 / 78.21% | -1.28205128 [-4.24884458, +1.31449039] |

### Ranked Less cal_blend book50

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 65.00% | 20 / 80.00% | +15.00000000 [+4.76190476, +26.19047619] |
| 10 | 40 / 67.50% | 40 / 67.50% | +0.00000000 [-10.54057383, +7.73456312] |
| 20 | 78 / 70.51% | 78 / 69.23% | -1.28205128 [-4.28009293, +0.73174308] |

### A6 cal replay

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 75.00% | 20 / 85.00% | +10.00000000 [+0.00000000, +25.00000000] |
| 10 | 40 / 77.50% | 40 / 80.00% | +2.50000000 [-1.37585991, +7.93376625] |
| 20 | 78 / 79.49% | 78 / 76.92% | -2.56410256 [-7.03842568, +1.61730995] |

### A5 broad captured Less exclusion

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 90.00% | 20 / 90.00% | +0.00000000 [+0.00000000, +0.00000000] |
| 10 | 40 / 87.50% | 40 / 87.50% | +0.00000000 [+0.00000000, +0.00000000] |
| 20 | 80 / 85.00% | 80 / 85.00% | +0.00000000 [+0.00000000, +0.00000000] |

### A5 captured NHL Less exclusion

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 20 / 65.00% | 20 / 65.00% | +0.00000000 [+0.00000000, +0.00000000] |
| 10 | 40 / 67.50% | 40 / 67.50% | +0.00000000 [+0.00000000, +0.00000000] |
| 20 | 80 / 71.25% | 80 / 71.25% | +0.00000000 [+0.00000000, +0.00000000] |

## Retained / removed hit rates

| Rule | Retained rows / games / dates | Hit retained | Removed rows / games / dates | Hit removed |
|---|---:|---:|---:|---:|
| gate_form | 290 / 18 / 4 | 67.24% | 127 / 18 / 4 | 48.82% |
| gate70 | 246 / 13 / 3 | 71.54% | 171 / 21 / 4 | 47.37% |

## Should NHL points Less0.5 simply be excluded?

Saved model-source target cohort hit61.63% versus Model71.51%, ECE10.45%; overconfidence is a concern, not a blanket selection proof. Broad model-source captured Less pool has3214 / 59 / 4; target subset in pick_log only32 (the larger target cohort also adds forecasts). Excluding this target changes no selected broad Best5/10/20 contracts, with hit delta0 and clusteredCI[0,0]. NHL captured Less likewise unchanged. The point-only target pool would be empty, which cannot validate improved hit rate. These are capture-pool sensitivities; historical exact eligibility and official frozen/slip replacement candidates are not fully retained.

| Saved Model bucket | N / games | Mean Model | Hit |
|---|---:|---:|---:|
| 0.3–0.4 | 5 /2 | 36.01% | 60.00% |
| 0.4–0.5 | 20 /10 | 46.71% | 45.00% |
| 0.5–0.6 | 65 /18 | 54.95% | 40.00% |
| 0.6–0.7 | 81 /12 | 65.77% | 53.09% |
| 0.7–0.8 | 113 /13 | 75.17% | 64.60% |
| 0.8–0.9 | 120 /12 | 84.36% | 78.33% |
| 0.9–1.0 | 13 /7 | 91.47% | 69.23% |

## Prior-season current-family diagnostics

Retained P0 v3_glm at exact0.5; CV2024 was used in prior family selection (descriptive), holdout2025 follows earlier-season fits but is historically exposed. No final2026 coefficients or contaminated current tail map applied to these prior outcomes. This is a raw-family comparator, not current served calibrated incumbent. All same-identity available contracts used; lack of a retained current-family2023 prediction is not filled with C1.

| Panel | Candidate | Rows / games / dates | Brier gain95%CI | Log-loss gain95%CI |
|---|---|---:|---|---|
| cv | fixed25 | 1434 / 96 / 96 | -0.00013889 [-0.00123780, +0.00101638] | -0.00035291 [-0.00263736, +0.00203893] |
| cv | book50 | 1434 / 96 / 96 | +0.00102546 [-0.00012839, +0.00217601] | +0.00237191 [-0.00009788, +0.00488365] |
| holdout | fixed25 | 1468 / 92 / 92 | +0.00018660 [-0.00101605, +0.00136598] | +0.00046008 [-0.00205959, +0.00292926] |
| holdout | book50 | 1468 / 92 / 92 | +0.00071574 [-0.00049568, +0.00189134] | +0.00164278 [-0.00095297, +0.00417376] |

### cv historical fixed25

ECE 3.57% → 3.00%; fixed-cohort hit 51.46% → 51.46% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 4 / 28.98% / 50.00% | 3 / 29.12% / 33.33% |
| 0.3–0.4 | 147 / 37.14% / 42.86% | 166 / 36.91% / 39.76% |
| 0.4–0.5 | 444 / 45.26% / 46.62% | 440 / 45.26% / 47.27% |
| 0.5–0.6 | 477 / 55.19% / 48.85% | 472 / 55.25% / 51.91% |
| 0.6–0.7 | 309 / 63.95% / 64.08% | 301 / 63.83% / 61.79% |
| 0.7–0.8 | 44 / 73.58% / 63.64% | 43 / 73.29% / 58.14% |
| 0.8–0.9 | 8 / 85.35% / 75.00% | 8 / 85.24% / 75.00% |
| 0.9–1.0 | 1 / 92.29% / 100.00% | 1 / 91.63% / 100.00% |

### cv historical book50

ECE 3.57% → 2.43%; fixed-cohort hit 51.46% → 51.46% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 4 / 28.98% / 50.00% | 0 / — / — |
| 0.3–0.4 | 147 / 37.14% / 42.86% | 150 / 37.00% / 39.33% |
| 0.4–0.5 | 444 / 45.26% / 46.62% | 452 / 45.04% / 46.68% |
| 0.5–0.6 | 477 / 55.19% / 48.85% | 493 / 55.21% / 51.93% |
| 0.6–0.7 | 309 / 63.95% / 64.08% | 308 / 63.65% / 61.36% |
| 0.7–0.8 | 44 / 73.58% / 63.64% | 22 / 72.20% / 72.73% |
| 0.8–0.9 | 8 / 85.35% / 75.00% | 9 / 84.09% / 77.78% |
| 0.9–1.0 | 1 / 92.29% / 100.00% | 0 / — / — |

### cv gate_form

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 480 / 58.13% | 471 / 56.26% | -1.86173036 [-4.74445786, +1.12277622] |
| 10 | 959 / 55.58% | 738 / 54.20% | -1.37818584 [-3.68396609, +0.93806034] |
| 20 | 1433 / 51.50% | 772 / 53.63% | +2.12659409 [-0.18722913, +4.37547617] |

### cv gate70

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 480 / 58.13% | 51 / 66.67% | +8.54166667 [-6.55794211, +21.64137133] |
| 10 | 959 / 55.58% | 53 / 66.04% | +10.45900801 [-4.64053746, +22.75104259] |
| 20 | 1433 / 51.50% | 53 / 66.04% | +14.53738693 [-1.21134572, +27.38079885] |

### holdout historical fixed25

ECE 4.80% → 5.03%; fixed-cohort hit 56.40% → 56.40% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 10 / 28.20% / 20.00% | 10 / 28.84% / 10.00% |
| 0.3–0.4 | 185 / 36.57% / 49.73% | 186 / 36.55% / 49.46% |
| 0.4–0.5 | 414 / 44.98% / 49.28% | 425 / 44.94% / 49.18% |
| 0.5–0.6 | 461 / 55.26% / 57.48% | 449 / 55.28% / 57.68% |
| 0.6–0.7 | 343 / 64.03% / 67.35% | 332 / 63.78% / 67.77% |
| 0.7–0.8 | 55 / 72.67% / 61.82% | 66 / 72.70% / 63.64% |
| 0.8–0.9 | 0 / — / — | 0 / — / — |
| 0.9–1.0 | 0 / — / — | 0 / — / — |

### holdout historical book50

ECE 4.80% → 4.23%; fixed-cohort hit 56.40% → 56.40% (same labels). Buckets reassign when forecasts change.

| Decile | Before N / pred / hit | After N / pred / hit |
|---|---|---|
| 0.0–0.1 | 0 / — / — | 0 / — / — |
| 0.1–0.2 | 0 / — / — | 0 / — / — |
| 0.2–0.3 | 10 / 28.20% / 20.00% | 0 / — / — |
| 0.3–0.4 | 185 / 36.57% / 49.73% | 193 / 36.76% / 46.63% |
| 0.4–0.5 | 414 / 44.98% / 49.28% | 413 / 44.81% / 51.09% |
| 0.5–0.6 | 461 / 55.26% / 57.48% | 454 / 55.24% / 55.51% |
| 0.6–0.7 | 343 / 64.03% / 67.35% | 377 / 63.46% / 67.37% |
| 0.7–0.8 | 55 / 72.67% / 61.82% | 31 / 71.44% / 67.74% |
| 0.8–0.9 | 0 / — / — | 0 / — / — |
| 0.9–1.0 | 0 / — / — | 0 / — / — |

### holdout gate_form

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 460 / 65.87% | 440 / 65.68% | -0.18774704 [-3.35013738, +3.07253298] |
| 10 | 920 / 59.89% | 687 / 61.43% | +1.53518765 [-1.12116977, +4.28479178] |
| 20 | 1463 / 56.53% | 740 / 60.27% | +3.74258743 [+0.96397942, +6.73253366] |

### holdout gate70

| Best N per PT date | Before selected / hit | After selected / hit | Hit delta pp [game-paired95% CI] |
|---:|---|---|---|
| 5 | 460 / 65.87% | 55 / 61.82% | -4.05138340 [-16.18947144, +6.93410113] |
| 10 | 920 / 59.89% | 55 / 61.82% | +1.92687747 [-10.40041477, +12.97448475] |
| 20 | 1463 / 56.53% | 55 / 61.82% | +5.29049897 [-6.89602506, +16.48845919] |

## Per-date primary A1 raw comparison

| PT date | N / games | Raw Brier → A1 | Raw log-loss → A1 | Brier gain95%CI | LL gain95%CI |
|---|---:|---|---|---|---|
| 2026-10-21 | 68 /2 | 0.18089709 →0.18089709 | 0.54699139 →0.54699139 | +0.00000000 [+0.00000000, +0.00000000] | +0.00000000 [+0.00000000, +0.00000000] |
| 2026-10-22 | 18 /9 | 0.25671697 →0.25671697 | 0.70669290 →0.70669290 | +0.00000000 [+0.00000000, +0.00000000] | +0.00000000 [+0.00000000, +0.00000000] |
| 2026-10-28 | 126 /4 | 0.22756127 →0.22118517 | 0.64556028 →0.62896398 | +0.00637611 [-0.00404146, +0.01817013] | +0.01659630 [-0.00833249, +0.04477834] |
| 2026-10-29 | 205 /7 | 0.24328018 →0.23581171 | 0.68617316 →0.66795581 | +0.00746848 [-0.00053913, +0.01535716] | +0.01821736 [-0.00047106, +0.03644307] |

## Mantha

The reported slip Model64.1% is user-provided. It cannot be recovered from the allowed frozen all100 file or list snapshots: the current all100 has Mantha only as unmodelled Goals1+. The active slip directory was not read, as instructed. Do not replace the user’s cited probability with a different saved forecast and call them identical.


Standalone recent-form P0=64.63%; on cited64.1%, earlier-selected50% probability blend=64.36%; hot-form gate rejects3/5. Separately saved75.36% is reproduced exactly, and split fallback gives63.47%. Detailed inputs, source distinction and in-progress point observation are in MANTHA_CASE.md/.json. No final-grade write.

## Prior measured dead ends and limits

W43 broad L5 beta posterior vs cal: n2512/43 games, Brier−.00801 [−.01160,−.00399], LL−.01657 [−.02428,−.00798]; pivoted to NHL0.5 exposure-aware mean, not a repeat broad posterior. W41 NBA form and W34 TOI/PP slices already failed; W34 had0 qualified slices among1502 tests. Split exposure missing-record fallback is a distinct implementation defect. All prechecks saved in A_prior_search.txt /A_split_toi_prior.txt. No broad recent-form, generic blowout or book-gap retuning was promoted.

A6 missing split stats: 2376 positive-TOI cached player-games (all postOct19). Saved vs raw replay agrees within1e-6 on334/417; mean absolute mismatch0.00056486, max0.08246902. Exact matching AND materially affected subgroup is separate. A cache can have later corrections/publication dates not archived at forecast time; raw data availability is not proven by a correct as-of stat date. Stats absence must not be interpreted as zero power-play role. Four dates/22 games and multiple diagnostics do not make blind confirmation.

## Validation and files

Initial full suite:1612 passed,1 skipped,58 subtests passed. Final full suite receipt: A_pytest_final.log; final count will be added after completion. No unit-test additions because no production behavior changed. Offline runners assert prior feature/training cutoffs and exact join identities.

No git commit/push, orders/RFQs/authenticated Kalshi/Odds API calls, DB writes, frozen-list/real-bet edits, process/routine/cron changes or active slip directory reads/writes. Public NHL403 and ESPN200 fetches cached only under data/raw. All data/*.db connections use mode=ro. NEGATIVE_RESULTS entries are appended once, never rewritten; CHANGELOG unchanged by Wave A because no promotion.

Exact Wave A created/modified paths (also A_FILES_CHANGED.txt):

```
data/raw/form_audit_2026-10-30/espn_nhl.json
data/raw/form_audit_2026-10-30/mantha_espn_summary.json
data/raw/form_audit_2026-10-30/receipts.json
research/NEGATIVE_RESULTS.md
research/loop_runs/form_audit_2026-10-30/A_FILES_CHANGED.txt
research/loop_runs/form_audit_2026-10-30/A_PREREG.md
research/loop_runs/form_audit_2026-10-30/A_SUMMARY.md
research/loop_runs/form_audit_2026-10-30/A_broad_less_predictions.json
research/loop_runs/form_audit_2026-10-30/A_broad_selection.json
research/loop_runs/form_audit_2026-10-30/A_broad_selection.log
research/loop_runs/form_audit_2026-10-30/A_extended_predictions.json
research/loop_runs/form_audit_2026-10-30/A_extensions.json
research/loop_runs/form_audit_2026-10-30/A_extensions.log
research/loop_runs/form_audit_2026-10-30/A_form.log
research/loop_runs/form_audit_2026-10-30/A_historical_cv_predictions.json
research/loop_runs/form_audit_2026-10-30/A_historical_holdout_predictions.json
research/loop_runs/form_audit_2026-10-30/A_negative_entries.txt
research/loop_runs/form_audit_2026-10-30/A_predictions.json
research/loop_runs/form_audit_2026-10-30/A_prior_search.txt
research/loop_runs/form_audit_2026-10-30/A_pytest_final.log
research/loop_runs/form_audit_2026-10-30/A_pytest_initial.log
research/loop_runs/form_audit_2026-10-30/A_results.json
research/loop_runs/form_audit_2026-10-30/A_split_toi_predictions.json
research/loop_runs/form_audit_2026-10-30/A_split_toi_prior.txt
research/loop_runs/form_audit_2026-10-30/A_validation.json
research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.json
research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md
research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.json
research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md
research/loop_runs/form_audit_2026-10-30/a_broad_selection.py
research/loop_runs/form_audit_2026-10-30/a_extensions.py
research/loop_runs/form_audit_2026-10-30/a_gap_audit.py
research/loop_runs/form_audit_2026-10-30/a_nhl_form.py
research/loop_runs/form_audit_2026-10-30/a_report.py
```

Final required suite: 1629 passed, 1 skipped, 58 subtests passed in 86.01s (0:01:26)

Research artifact checks: A_validation.json (11 assertions passed). Standalone formP0=1 occurs for six zero-point-history rows; blended probabilities remain interior. This is a weak prior behavior, reported without post-holdout retuning.
