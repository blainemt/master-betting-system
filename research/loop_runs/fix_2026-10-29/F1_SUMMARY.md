# F1 — Dabble Best 20 / Less accuracy, 2026-10-29

**No promotion.** None of the predeclared candidates clears both paired loss CIs against the chronological replay of current Honest %. Best 20 and plan list B remain unchanged. No existing list was regenerated.

Current live formula is replayed with calibration and Honest cohort evidence restricted to strictly earlier PT dates and grades available before the earliest test capture. The literal current calibration file includes test outcomes and cannot serve as an OOS comparator. This is chronological OOS on reused Oct22/28 dates, not fresh blind confirmation. Oct21 is training only; all Oct29/future rows are excluded. Parameters and candidate families were fixed in F1_PROTOCOL.md before F1 scoring. Seed Honest uses the defined raw/average fallback; fitted candidate weights use only earlier cross-fitted forecasts.

Coverage: 2,284 graded model-bearing Dabble PROP contracts / 31 games on test dates; 1,271 / 31 have explicit saved no-vig and enter paired shrink/cap tests. The other 1,013 lack both usable no-vig and fallback book input and cannot enter a faithful book-dependent Best20 candidate board. All-contract Honest diagnostic Brier 0.240602, log-loss 0.673981; stated 59.35%, actual 56.83%. Explicit-NV cohort Brier 0.247969, log-loss 0.689429; stated 58.09%, actual 53.74%.

Read pick_log plus all official graded snapshot versions selected by the existing official-list policy, exact-contract deduplication and first pregame capture; later exact-contract grades may settle that saved forecast. Forecasters with missing models are not backfilled. 4,026 graded pregame forecast rows were inventoried: forecasts lack Dabble venue/saved selection and include parallel model versions and NFL study rows, so cannot be counted as additional independent Dabble selections. snapshots.db contains public snapshots, not Dabble grades; odds_hist.db contains archived lines, not the current live saved model. Read-only inventory only.

5000 paired whole-game bootstrap draws, seed 102901; positive gain = lower candidate loss. CIs are marginal, conditional on fitted parameters, with no multiple-test adjustment. No candidate passes even these unadjusted gates.

| Candidate / affected cohort | n / games | Brier gain [95% CI] | Log-loss gain [95% CI] |
|---|---:|---|---|
| half_all | 1271 / 31 | +0.002360 [-0.000041, +0.004883] | +0.005124 [+0.000068, +0.010399] |
| half_under8 | 242 / 28 | +0.002696 [-0.005008, +0.010433] | +0.006453 [-0.010281, +0.023358] |
| half_under15 | 110 / 21 | +0.004408 [-0.005103, +0.014067] | +0.010513 [-0.010783, +0.031326] |
| fit_all | 1271 / 31 | +0.002377 [-0.000440, +0.005317] | +0.005176 [-0.000696, +0.011275] |
| fit_under8 | 242 / 28 | +0.002190 [-0.003798, +0.008195] | +0.005115 [-0.008189, +0.018144] |
| fit_under15 | 110 / 21 | +0.000770 [-0.011411, +0.011410] | +0.002410 [-0.025018, +0.025182] |
| cap8 | 242 / 28 | -0.000766 [-0.008028, +0.005986] | -0.002175 [-0.018260, +0.012530] |
| cap15 | 110 / 21 | -0.007063 [-0.020651, +0.004070] | -0.015959 [-0.045478, +0.007685] |

The broad fixed 50/50 blend has a positive log-loss CI, but its Brier interval crosses zero. Under-gap blends and fitted caps fail both-CI gates. Broad earlier-date cal_blend shrink (W38), B2 fixed +5/+10pp caps and W34 line/TOI/PP intersections were measured dead ends and were not retuned. F1 fitted shrink differs from W38: it fits alpha against earlier cross-fitted **Honest**.

NHL feature branch: prior W34 tested 1,502 fixed line × prior TOI × location × gap / PP intersections; zero qualified. Prior NHL TOI/PP/opponent model comparisons were within approximately .001 log-loss of the Poisson GLM. W57 found previous-game EV/PP shift/PBP unavailable for its qualifying saved contract; saved source labels often mean “Last Game.” No new provenance-complete feature cohort was established here. Expected TOI, position, PP unit and opponent adjustments were therefore **skipped/blocked**, not assigned invented new gains. No current-game TOI or Oct29 result entered fitting.

OOS hit rate on the affected paired probability cohort is unchanged by relabeling probabilities: all 53.74%; under gap≥8pp 61.57%; under gap≥15pp 61.82%. Rankings do change, as below.

| Policy | Best20 before → after | Δ hit pp [95% game CI] | 14-leg Less before → after | 20-leg Less before → after |
|---|---|---|---|---|
| half_all | 77.50% → 72.50% | -5.00 [-15.826625, +6.071670] | 75.00% → 67.86% | 77.50% → 75.00% |
| half_under8 | 77.50% → 72.50% | -5.00 [-15.071235, +6.620016] | 75.00% → 82.14% | 77.50% → 77.50% |
| half_under15 | 77.50% → 75.00% | -2.50 [-11.111111, +5.555776] | 75.00% → 75.00% | 77.50% → 77.50% |
| fit_all | 77.50% → 72.50% | -5.00 [-15.983159, +6.667411] | 75.00% → 71.43% | 77.50% → 75.00% |
| fit_under8 | 77.50% → 75.00% | -2.50 [-13.187425, +9.929476] | 75.00% → 75.00% | 77.50% → 82.50% |
| fit_under15 | 77.50% → 72.50% | -5.00 [-11.363636, +1.544402] | 75.00% → 75.00% | 77.50% → 75.00% |
| cap8 | 77.50% → 72.50% | -5.00 [-14.379856, +6.578947] | 75.00% → 75.00% | 77.50% → 75.00% |
| cap15 | 77.50% → 72.50% | -5.00 [-10.582818, -0.900843] | 75.00% → 75.00% | 77.50% → 75.00% |
| book_agree | 77.50% → 77.50% | +0.00 [+0.000000, +0.000000] | 75.00% → 75.00% | 77.50% → 77.50% |
| diversify | 77.50% → 67.50% | -10.00 [-24.310527, +2.334220] | 75.00% → 78.57% | 77.50% → 67.50% |
| min65 | 77.50% → 77.50% | +0.00 [+0.000000, +0.000000] | 75.00% → 75.00% | 77.50% → 77.50% |
| drop_bad | 77.50% → 77.50% | +0.00 [+0.000000, +0.000000] | 75.00% → 75.00% | 77.50% → 77.50% |

Best20 totals above are 40 legs across two dates; Less simulations are 28 / 40 legs. These are reconstructed saved candidate pools with the incumbent minimum .60, 4/game, 2/player and event/player/stat deduplication. The old live Dabble board, injury state and payout tiers cannot be certified from first captures; these are simulations, not regenerated official lists or execution claims. Hit CIs condition on fixed selected boards and resample their union of whole events; only two test dates do not establish policy stability. Full selected-board paired Brier/log-loss gains and CIs, and 14/20 Less hit CIs, are in F1_results.json and F1_TABLES.md. These are marginal leg-hit rates, not calibrated joint combo probabilities. All-leg slip hit rates are 0/2 before and 0/2 after for every policy except diversified 14-leg Less, which goes from 0/2 to 1/2. This two-date isolated result does not overcome its Best20 losses or establish calibrated joint accuracy.

Book side agreement ≥.50, min Honest .65 and dropping cohorts whose earlier hit trails earlier Honest by >5pp all select the same top boards here, so forecast and hit gains are exactly zero. Max4 per sport/stat reduces Best20 hit from 77.5% to 67.5%, Δ −10pp [−24.310527,+2.334220]. It does not clear selection gates. No policy is promoted from a favorable subcell.

| Test PT date | Incumbent Best20 | 50/50 all Best20 | Fitted under-gap8 Best20 | Diversified Best20 |
|---|---|---|---|
| 2026-10-22 | 90.00% | 80.00% | 75.00% | 80.00% |
| 2026-10-28 | 65.00% | 65.00% | 75.00% | 55.00% |

Reliability, explicit-NV cohort (candidate-defined bands; changing band membership is descriptive):

| Method | Band | n / games | Stated | Hit | Hit−stated pp [95% game CI] |
|---|---|---:|---:|---:|---|
| honest | 60%-70% | 468 / 31 | 63.80% | 58.76% | [-9.081248, -1.034626] |
| honest | 70%-80% | 89 / 24 | 73.73% | 70.79% | [-11.442407, +4.829135] |
| honest | 80%-90% | 1 / 1 | 82.27% | 0.00% | NA |
| half_all | 60%-70% | 280 / 31 | 63.47% | 61.79% | [-7.210239, +3.298517] |
| half_all | 70%-80% | 18 / 13 | 71.82% | 61.11% | [-32.109998, +10.652213] |
| half_all | 80%-90% | 0 / 0 | NA | NA | NA |
| fit_all | 60%-70% | 262 / 31 | 63.35% | 62.98% | [-6.152950, +4.524052] |
| fit_all | 70%-80% | 13 / 11 | 71.98% | 69.23% | [-22.550420, +19.631671] |
| fit_all | 80%-90% | 0 / 0 | NA | NA | NA |
| cap8 | 60%-70% | 129 / 21 | 63.90% | 66.67% | [-8.550196, +13.824732] |
| cap8 | 70%-80% | 35 / 10 | 73.52% | 62.86% | [-27.716035, -0.028738] |
| cap8 | 80%-90% | 1 / 1 | 82.27% | 0.00% | NA |
| cap15 | 60%-70% | 47 / 16 | 64.95% | 59.57% | [-12.870113, +4.890786] |
| cap15 | 70%-80% | 32 / 8 | 73.95% | 62.50% | [-35.279921, +1.081746] |
| cap15 | 80%-90% | 1 / 1 | 82.27% | 0.00% | NA |

Still being tested: **nothing remains running under F1**. NHL context needs new saved pregame feature/quote/probability receipts and new completed PT dates. Reusing these dates or including unfinished Oct29 would not supply fresh confirmation. No collector, routine or cron was installed.

Validation: required full suite **1500 passed, 1 skipped, 58 subtests passed in 82.02s** (`python3 -m pytest -q tests/ -p no:cacheprovider`; F1_pytest.log). Four dedicated evaluator tests cover PT/grade embargoes, holdout-label invariance of fitted parameters, whole-event bootstrap and selection caps.

Exact F1 files created/changed (all preexisting unrelated changes preserved):

- `research/NEGATIVE_RESULTS.md`
- `tests/test_f1_evaluate.py`
- `research/loop_runs/fix_2026-10-29/F1_PROTOCOL.md`
- `research/loop_runs/fix_2026-10-29/F1_prior.txt`
- `research/loop_runs/fix_2026-10-29/f1_evaluate.py`
- `research/loop_runs/fix_2026-10-29/f1_report.py`
- `research/loop_runs/fix_2026-10-29/F1_results.json`
- `research/loop_runs/fix_2026-10-29/F1_predictions.json`
- `research/loop_runs/fix_2026-10-29/F1_run.log`
- `research/loop_runs/fix_2026-10-29/F1_pytest.log`
- `research/loop_runs/fix_2026-10-29/F1_TABLES.md`
- `research/loop_runs/fix_2026-10-29/F1_SUMMARY.md`

No engine/runtime/parameter, frozen-list, real-bet, DB row, routine or cron edits. No network requests, orders, RFQs, authenticated Kalshi calls, paid Odds API calls, process changes, commits or pushes. No PROMOTED changelog line because nothing passed.
