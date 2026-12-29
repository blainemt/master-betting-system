# FBQ-128 — starter_pf same-game leakage audit

## Hypothesis
`starter_pf` may encode the current game's starting role. Replacing it with a strictly prior-only role flag should remove that information and could change calibration/pricing headlines in studies using the feature.

## Preregistered method
- Lagged flag: Within each player, sort unique player-games by date_et then gid. Use the mean of starter_pf on the preceding five player-games (strict shift by one); classify as starter when mean >= 0.5. If fewer than three preceding flags exist, use the row's prior-only pct_min24 >= 0.5. No current-game actuals enter the replacement feature.
- The bins/thresholds, model variants, headline metrics, folds, fee rule, bootstrap count and correction family are frozen in the code's `PREREG` block before this run reads outcome columns.
- F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. Pooled means stacked OOS only. All parent folds assert zero gid overlap through their recipes.
- Excluded 2026-11-28/29 from any fitting/evaluation. No rows from those dates are present in the NBA main-line panel.

## Data and leakage evidence
- Read-only derived input: `fs_nba_base.parquet` (73,943 rows; seasons 2023-24, 2024-25, 2025-26). No SQLite was opened; no database or live process was touched.
- At unique player-game level (n=19498), same-game `starter_pf` agrees with `min_actual >= 24` at 78.911%; the lagged flag agrees at 72.146%.
- AUC for `min_actual >= 24`: current `starter_pf` 0.7731; lagged flag 0.7104.
- `min_actual >= 24` is a minutes/role proxy, not official starter status. AUC/agreement do not by themselves prove data-pipeline leakage, but they test whether the original flag tracks current-game usage more closely than a prior-only signal.

## Folds
| Fold | Train | Test | Zero gid overlap |
|---|---|---|---:|
| F1 | 2023-24 | 2024-25 | 0 |
| F2 | 2023-24, 2024-25 | 2025-26 | 0 |
| pooled | F1 + F2 OOS predictions | both test seasons | 0 by construction |

## Results per season + pooled
Metric CIs are 95% game-clustered / date-clustered bootstrap, 1,000 draws each. Fee ROI uses the exact Kalshi taker fee on the sportsbook ask proxy; no historical proxy ROI can earn EDGE.

### FBQ-092 NBA headline: `surv_weighted` dBrier vs `baseline_ew`
| Slice | Original dBrier | Lagged dBrier | Lagged − original dBrier (95% game/date CI) | Original ROI | Lagged ROI |
|---|---:|---:|---:|---:|---:|
| 2024-25 | +0.000123 | +0.000036 | -0.000086 [-0.000142, -0.000032] / [-0.000150, -0.000032] | -9.907% | -9.907% |
| 2025-26 | -0.000015 | -0.000060 | -0.000045 [-0.000100, +0.000011] / [-0.000094, +0.000013] | -10.201% | -10.201% |
| pooled | +0.000056 | -0.000010 | -0.000066 [-0.000105, -0.000023] / [-0.000108, -0.000026] | -10.050% | -10.050% |
- Paired ROI delta is exactly 0.000% with game/date CI [0.000%, 0.000%] in every fold: both variants use the same prop rows and best-over prices.
- Pooled paired calibration contrast p=0.001882, BH q=0.004174, Holm p=0.05472; dBrier sign changes from slightly worse to slightly better, while corrected `surv_weighted` alone does not beat EW (CI spans zero).

### FBQ-096 headline: meta-logit selected-slice fee-adjusted ROI
| Variant | n pooled | ROI | Game 95% CI | Date 95% CI | F1 n / ROI | F2 n / ROI |
|---|---:|---:|---:|---:|---:|---:|
| original_starter_pf | 19161 | -3.544% | [-4.737%, -2.394%] | [-4.734%, -2.417%] | 14205 / -4.066% | 4956 / -2.150% |
| strict_lagged_starter | 11697 | -3.212% | [-4.630%, -1.774%] | [-4.765%, -1.682%] | 6694 / -3.314% | 5003 / -3.076% |
- Paired selected-ROI delta (lagged − original): +0.332%, game CI [-1.134%, +2.408%], date CI [-1.336%, +2.521%].

### FBQ-105 headline: starter/bench market-offset dBrier vs `nv_over`
| Slice | Original dBrier | Lagged dBrier | Lagged − original (95% game/date CI) | Original ROI | Lagged ROI |
|---|---:|---:|---:|---:|---:|
| 2024-25 | -0.000151 | -0.000165 | -0.000015 [-0.000054, +0.000021] / [-0.000055, +0.000026] | -9.907% | -9.907% |
| 2025-26 | -0.000331 | -0.000256 | +0.000075 [-0.000001, +0.000148] / [-0.000010, +0.000154] | -10.201% | -10.201% |
| pooled | -0.000238 | -0.000209 | +0.000029 [-0.000018, +0.000075] / [-0.000013, +0.000070] | -10.050% | -10.050% |
- Paired ROI delta is exactly 0.000% with game/date CI [0.000%, 0.000%]: the market-offset calibration fit changes probabilities, not the all-row stake set or prices.
- Pooled corrected starter dBrier has BH q=0.05107 (original q=0.02365); both improve the market point estimate, but corrected narrowly misses q≤0.05.

#### FBQ-105 bench-bin under/NO proxy ROI
| Fold | Starter flag | n | ROI | Game 95% CI | Date 95% CI |
|---|---|---:|---:|---:|---:|
| 2024-25 | original_starter_pf bench | 9004 | -2.401% | [-4.749%, -0.134%] | [-4.534%, -0.368%] |
| 2024-25 | strict_lagged_starter bench | 9471 | -4.215% | [-6.339%, -2.085%] | [-6.012%, -2.509%] |
| 2025-26 | original_starter_pf bench | 8381 | -2.258% | [-4.445%, +0.074%] | [-4.343%, -0.325%] |
| 2025-26 | strict_lagged_starter bench | 8678 | -3.388% | [-5.484%, -1.252%] | [-5.339%, -1.328%] |

## Dec 2026 forward sanity check
- Dec 1-16 NBA Kalshi-ask YES contracts were deduplicated to one row per `(gid, player_key, market, line)` and evaluated zero-refit using the stored `f_p_model`; this is not a corrected-feature test because no lagged-refit prediction is supplied.
- Scored n=2575 (eligible YES prop-lines=2580, stored model coverage=99.8%); ask ROI -2.312%, game CI [-4.164%, -0.296%], date CI [-4.636%, -0.539%].

## Multiplicity
- Registered tests: 51 (with p-values 51); BH q≤0.05: 26; Holm p≤0.05: 21; minimum q=0.0.
- Conservative p-values use the larger game/date cluster-bootstrap-normal p-value; corrections include all run variants, fold/pool slices, paired comparisons, the Dec forward checks, and all six frozen-evaluator ROI tests.

## Verdict and verdict changes
- Audit verdict: **DEPLOYABLE FIX**. Correct feature definition: `Within each player, sort unique player-games by date_et then gid. Use the mean of starter_pf on the preceding five player-games (strict shift by one); classify as starter when mean >= 0.5. If fewer than three preceding flags exist, use the row's prior-only pct_min24 >= 0.5. No current-game actuals enter the replacement feature.`
- FBQ-092 NBA sub-result: compare the corrected `surv_weighted` dBrier with the original. The overall FBQ-092 report verdict also includes NHL results, which this NBA-only audit does not alter.
- FBQ-096: parent verdict NO EDGE; meta-logit remains a sportsbook-proxy selected ROI claim. FBQ-105: parent verdict NO EDGE; market-offset proxy calibration does not establish an executable edge.
- Study verdict flips among FBQ-092/096/105: none. FBQ-092's overall DEPLOYABLE FIX remains NHL-driven; FBQ-096 and FBQ-105 remain NO EDGE. Calibration evidence changes: FBQ-092's paired pooled sign shift is BH-significant but misses Holm; FBQ-105's corrected pooled dBrier moves just outside BH q≤0.05.
- FBQ-114 already documented replacing `starter_pf` with a previous-game starter flag (`starter_prev`) for its hazard variants; its verdict was NO EDGE. No re-run is required to correct that definition.

## Why the signal worked or failed
- Same-game role information can make `starter_pf` a potent separator for current minutes while remaining invalid as a pregame feature. The strictly lagged version tests whether recent role persistence retains any independent calibration or selection value.
- Parent effects may persist because `pct_min24`, `min_sd`, and player history already encode role; any shrinkage in the lagged comparisons is consistent with the original starter signal adding same-game information rather than a durable pregame edge.

## Limitations and remaining audit queue
- `min_actual >= 24` is an imperfect starter proxy; official starting lineup labels are not included in the audited derived panel.
- The lagged feature carries forward previous `starter_pf` values, which are known only after those prior games; its fallback uses only the supplied prior-history `pct_min24`.
- NBA main-line data has no 2026-27 YTD season. The Dec forward file has stored model scores but no corrected-feature model, so it is only a zero-refit execution sanity check.
- Other studies listed in the prompt that used `starter_pf` remain queued for specific headline re-runs: FBQ-015/023/035/053/054/055/065/067/071/072/074/078/090/093/106 (and any unlisted code consumers). FBQ-092/096/105 were prioritized; FBQ-114 had already switched to lagged starter_prev.
- Historical sportsbook probabilities are proxies. No standalone EDGE or live execution conclusion is supported by this audit.
- Evaluator results and blind recomputation status are recorded in the JSON; no parent artifacts were modified.

## 5-line summary
1. OOS metric: FBQ-092 NBA lagged `surv_weighted` dBrier vs EW=-0.000010; FBQ-096 lagged meta-logit ROI=-3.212% (n=11697); FBQ-105 lagged starter dBrier=-0.000209.
2. 95% CI: FBQ-092 pooled game/date [-0.000112668208347689, 8.767069394786038e-05] / [-0.00011282356985567838, 8.412338682650118e-05]; FBQ-096 ROI game/date [-0.04630320513428001, -0.01773708406150853] / [-0.04765310577367143, -0.016823206157582482].
3. Mechanism: the current starter flag tracks current-game minutes/role; the corrected feature uses only prior player-game flags, with a prior-only minutes-history fallback.
4. Verdict: DEPLOYABLE FIX; study-level verdicts changed: [].
5. Artifacts: fbq128_starter_pf_same_game_leak_audit.py, .json, .md, _preds.csv; frozen evaluator PASS; blind recompute PROMOTE_OK.
