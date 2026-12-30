# FBQ-FS-20261229-1749-0129 — Near-miss line inversion (NBA player props): fresh replication, F3 extended through 2026-12-26

**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).
**Date:** 2026-12-29. **Holdout max used for fitting:** 2026-12-26. Research only: no bets/orders, no trading APIs, no database opened, no live model edits, no git commit/push. This is a fresh independent run under study id FBQ-FS-20261229-1749-0129; the earlier near-miss studies (FBQ-FS-20261228-0809-0009 and FBQ-FS-20261228-1901-0033) are untouched.

**Strongest result first:** near-miss losses are common on half-point NBA player-prop lines — **36.92%** of all 2023-24..2025-26 legs (73,146) finish exactly 0.5 from the line (27,003 rows; 26,998 with a valid inverse ask), and **57.99%** of 3-pointers-made legs do. Conditional on a near-miss loss, the inverse side at the same line wins **100%** by construction and post-fee conditional ROI is **82.33%** (hist) / **131.20%** (Dec-2026 F3 main). That is a **post-game-selected mechanical diagnostic, not a tradable edge**. Every pregame-observable inversion rule tested (prior-game gap, tight-spread, last-2-game mean gap, repeat 2-game near-miss, ±1.5 gap, injury-flagged near-miss) shows some raw hit-rate tilt but the market ask premium and taker fees absorb it: primary canonical OOS slice n=19,677 gives hit rate **51.60%**, post-fee ROI **-8.49%** (game-cluster 95% CI [-9.72%, -7.20%], p=1.0); extended union OOS slice n=35,133 gives ROI **-8.09%** (CI [-9.03%, -7.13%], p=1.0). Blind recompute reproduces all claims exactly for HGB and GLM on both slices; HGB returns REPRO_OK_NO_EDGE, GLM's Brier is only +0.368%/+0.250% below the real ask (and only +0.061%/-0.033% vs no-vig fair), with ROI deeply negative. No strategy cell survives multiple testing (all strategy BH q ≥ 0.303).

## 1. Data, coverage, and fixed splits

- **Historical prop panel (`hist_panel.parquet`, 2023-24..2025-26):** 73,146 rows / 472 dates / 1,284 games; dates 2023-10-24..2026-04-12; seasons 2023-24 (24,582), 2024-25 (25,016), 2025-26 (23,548); markets pts 19,141, reb 18,938, ast 17,994, tpm 17,073; all half-point lines. Real-vig `consensus_main` prices: fair over `p_market = yes_ask/(yes_ask+no_ask)`; side prices used for betting are the real asks (`yes_ask` for over, `no_ask` for under). `y == (actual > line)` consistency **1.0000**; `fair_eq_ask_rate = 0.0` (no zero-vig synthetic-ask rows).
- **Dec-2026 F3 Kalshi prop panel (`f3_panel.parquet`):** 14,630 raw rows / 14,625 scored; **18 ET dates** 2026-12-03..2026-12-26; 117 games; real Kalshi bids/asks/mids and ET `slate_date`. Actuals joined from `batch19_box.parquet` (preferred, includes 2026-12-26) and 2026-27 `box_compact.parquet` fallback, matched on `gid+pid` with box date equal to the leg ET slate date; DNP/min≤0 excluded. Exclusions: unmatched box 0, date mismatch 0, DNP 0, **outcome mismatch 5** (over 0.03%, Kalshi settlement vs box score; excluded); ET `slate_date` mismatch vs `game_start_ts` **0**. Main-line subset (per game+player+market, line closest to 50c mid): **5,597 rows**; all-rungs sensitivity: **14,625 rows**.
- **F3 coverage audit (`coverage_audit.json`):** `results.jsonl` settled 35,005 (NBA prop 17,165); `quote_time_log` Dec-2026 F3 global coverage: 623 snapshots, **565,078 matched pregame leg rows**, **18 ET dates** 2026-12-03..2026-12-26 → gate 15+ dates / 23k+ legs **True**; NBA main prop series (`KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT`) 1,134,696 pregame-seen rows, 15,101 unique tickers, 117 games. Not a single-date `real_kalshi_combos.jsonl` slice.
- **Strictly-prior features:** last-5/10 game rolling stats, std, minutes, rest days, back-to-back, games-in-7-days, over rates at today's line, line gap/z-score, prior-minus-line, prior near-miss flags, starter rate, last-2-game mean gap, prior-2 gap, repeat 2-game near-miss, ±1.5 gap, minutes trend, team pace / opponent-allowed rolling 10-game means. All use only box games with ET date strictly before the leg's ET date (left `searchsorted`; **violations = 0**; 87,373 / 87,771 legs have a prior box row). Injury status is available only in F3.
- **Walk-forward splits (strictly chronological):** F1 train 2023-24 → test 2024-25; F2 train 2023-24+2024-25 → test 2025-26; F3 train 2023-24..2025-26 → test Dec-2026 F3 main with **zero refit** (max train date 2026-04-12 ≤ 2026-12-26).

## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)

Half-point lines have no pushes. Definitions: over-side near-miss loss = `actual = line − 0.5` (`y=0` → inverse under wins); under-side near-miss loss = `actual = line + 0.5` (`y=1` → inverse over wins). The inverse side at the same line wins **100%** of near-miss rows by construction; its conditional ROI is computed from the real inverse ask.

| Split | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Inverse cond. post-fee ROI |
|---|---:|---:|---:|---:|---:|---:|
| hist_all | 73,146 | 36.92% | 39.21% | 34.40% | 26,998 | 82.33% |
| hist_2023-24 | 24,582 | 37.35% | 39.87% | 34.58% | 9,180 | 82.31% |
| hist_2024-25 | 25,016 | 37.31% | 39.61% | 34.80% | 9,330 | 81.92% |
| hist_2025-26 | 23,548 | 36.05% | 38.10% | 33.80% | 8,488 | 82.80% |
| oos_hist | 48,564 | 36.70% | 38.88% | 34.31% | 17,818 | 82.34% |
| f3_main | 5,597 | 26.68% | 24.67% | 29.48% | 1,493 | 131.20% |
| f3_all | 14,625 | 20.36% | 18.14% | 23.74% | 2,976 | 181.06% |

- **By market (hist_all / f3_main near-miss share):** pts 13.95% / 9.32%; reb 33.08% / 26.36%; ast 45.39% / 27.49%; tpm 57.99% / 46.83%.
- **Highest near-miss lines (hist_all):** tpm 0.5 (n=4,652) 80.70%; ast 0.5 (n=1,803) 73.99%; ast 1.5 (n=5,279) 55.18%; tpm 1.5 (n=7,885) 53.63%.
- **Caveat:** these inverse-conditional numbers select rows after the final stat is known. They are diagnostics only, are excluded from EDGE claims and from multiplicity testing, and cannot be traded.

## 3. Pregame-observable inverse rules (R1 replication + extensions R1t/R2-R5)

All rules bet the inverse side at the same line at the real ask, price band 0.10–0.90, spread ≤ 0.05, flat-$1 exact Kalshi taker fee, cluster bootstrap by game (B=1500). Definitions: **R1** prior played-game stat = today's line − 0.5 → under, or + 0.5 → over; **R1t** same with spread ≤ 0.03; **R2** last-2-game mean stat = line ± 0.5; **R3** both of last two games at line ± 0.5 on the same side; **R4** prior stat = line ± 1.5; **R5** R1 × injury flag (F3 only).

| Strategy cell | Split | n | Hit | Mean ask | Post-fee ROI | p(ROI≤0) | BH q |
|---|---|---:|---:|---:|---:|---:|---:|
| R5_injury_nm_any_inverse_F3_all | F3_all | 40 | 67.50% | 0.5403 | 19.60% | 0.091 | 0.435 |
| R3_both_low_inverse_F3_main | F3_main | 168 | 70.24% | 0.6448 | 6.88% | 0.149 | 0.619 |
| R3_both_any_inverse_F3_main | F3_main | 271 | 65.68% | 0.6126 | 4.20% | 0.276 | 0.872 |
| R3_nmhigh_glm_edge0_F1 | F1 | 154 | 59.74% | 0.5518 | 3.16% | 0.286 | 0.872 |
| R1t_tight_low_inverse_F3_main | F3_main | 676 | 63.46% | 0.6044 | 2.10% | 0.280 | 0.872 |
| R3_nmhigh_glm_edge0_OOS_hist | OOS_hist | 158 | 58.86% | 0.5527 | 1.44% | 0.404 | 1.000 |
| R1_low_inverse_F3_main | F3_main | 767 | 62.84% | 0.6038 | 0.37% | 0.476 | 1.000 |
| R2_last2_high_inverse_F3_all | F3_all | 653 | 55.90% | 0.5380 | 0.26% | 0.472 | 1.000 |
| R2_last2_high_inverse_F3_main | F3_main | 371 | 54.18% | 0.5146 | 0.21% | 0.484 | 1.000 |
| R3_both_high_inverse_F3_main | F3_main | 103 | 58.25% | 0.5602 | -0.15% | 0.520 | 1.000 |

- Raw differential hit-rate tests show significant tilts (e.g. F3_main prior_nm_low under-hit +6.60pp; prior_nm_high over-hit +10.18pp), but these do not adjust for price and are mostly already in the ask. No strategy cell survives multiple testing (min strategy global BH q = 0.303); positive cells are tiny R5 injury cells and small F3_main cells without OOS_hist support. All OOS_hist simple-rule cells except a 5-row R1t_tight_high cell are negative post-fee. No EDGE.

## 4. Model OOS results and calibration

| Fold | Target | Model | n | Brier | Base Brier | ΔBrier vs base | p | Brier skill vs ask | ECE | Slope |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | side_hit_over | glm | 25,016 | 0.24507 | 0.24477 | +0.000308 | 0.1412 | 0.74% | 0.0123 | 0.880 |
| F1 | side_hit_over | hgb | 25,016 | 0.24530 | 0.24477 | +0.000536 | 0.0093 | 0.65% | 0.0042 | 1.038 |
| F2 | side_hit_over | glm | 23,548 | 0.24530 | 0.24538 | -0.000079 | 0.6329 | 0.93% | 0.0072 | 0.909 |
| F2 | side_hit_over | hgb | 23,548 | 0.24505 | 0.24538 | -0.000327 | 0.0426 | 1.03% | 0.0019 | 1.011 |
| F3 | side_hit_over | glm | 5,597 | 0.17817 | 0.17776 | +0.000409 | 0.0466 | -0.11% | 0.0173 | 1.097 |
| F3 | side_hit_over | hgb | 5,597 | 0.19069 | 0.17776 | +0.012924 | 0.0013 | -7.15% | 0.0951 | 1.767 |
| F3_all | side_hit_over | glm | 14,625 | 0.13603 | 0.13463 | +0.001396 | 0.0013 | -0.90% | 0.0302 | 1.191 |
| F3_all | side_hit_over | hgb | 14,625 | 0.16518 | 0.13463 | +0.030547 | 0.0013 | -22.52% | 0.1554 | 2.300 |

| Fold | Target | Model | n | Brier | Base Brier | ΔBrier vs base | p |
|---|---|---|---:|---:|---:|---:|---:|
| F1 | near_miss_any | glm | 25,016 | 0.20061 | 0.19572 | +0.004891 | 0.0013 |
| F1 | near_miss_any | hgb | 25,016 | 0.19528 | 0.19572 | -0.000438 | 0.0200 |
| F2 | near_miss_any | glm | 23,548 | 0.20033 | 0.19486 | +0.005471 | 0.0013 |
| F2 | near_miss_any | hgb | 23,548 | 0.19477 | 0.19486 | -0.000087 | 0.5650 |
| F3 | near_miss_any | glm | 5,597 | 0.17916 | 0.18132 | -0.002159 | 0.1825 |
| F3 | near_miss_any | hgb | 5,597 | 0.18006 | 0.18132 | -0.001253 | 0.0839 |
| F3_all | near_miss_any | glm | 14,625 | 0.15442 | 0.17596 | -0.021549 | 0.0013 |
| F3_all | near_miss_any | hgb | 14,625 | 0.16849 | 0.17596 | -0.007477 | 0.0013 |

- **Side hit:** no OOS Brier gain vs market fair. F1 GLM +0.00031 worse / HGB +0.00054 worse; F2 GLM -0.00008 p=0.63 / HGB -0.00033 p=0.04; F3 GLM +0.00041 p=0.05 / HGB +0.01292 worse (ECE 0.0951, slope 1.767 overfit).
- **Near-miss-any:** mixed tiny statistical signal only; GLM worse F1/F2 (+0.0049/+0.0055) but better F3_main (-0.00216 p=0.18) and F3_all (-0.02155, distribution shift); HGB F1 -0.00044 p=0.02, F2 -0.00009 p=0.57, F3_main -0.00125 p=0.08, F3_all -0.00748. No direction predictability.
- **Calibration (`calibration_summary.csv`):** F3 side-hit market fair ECE 0.0136, slope 1.038; GLM ECE 0.0173, slope 1.097; HGB ECE 0.0951, slope 1.767.

## 5. Frozen evaluator and blind recompute results

**Frozen evaluator canonical primary (R1 low/high inverse, OOS F1+F2+F3_main, real ask, taker fees, n=19,677 / 980 games):**

| Metric | HGB | GLM |
|---|---:|---:|
| Hit rate | 51.60% | 51.60% |
| Brier | 0.240452 | 0.239306 |
| Brier market (ask) | 0.240191 | 0.240191 |
| Brier skill vs ask | -0.108% | +0.368% |
| Brier skill vs no-vig fair (0.239453) | -0.417% | +0.061% |
| Log loss | 0.67367 | 0.67091 |
| ECE (10 bins) | 0.0089 | 0.0087 |
| ROI pre-fee | -5.09% | -5.09% |
| ROI post-fee | -8.49% | -8.49% |
| Cluster 95% CI post-fee | [-9.72%, -7.20%] | [-9.72%, -7.20%] |
| p(ROI≤0) | 1.0 | 1.0 |
| Label sanity | OK | OK |

**Frozen evaluator canonical extended (union R1/R2/R3/R4, one bet per leg, n=35,133 / 980 games):**

| Metric | HGB | GLM |
|---|---:|---:|
| Hit rate | 52.59% | 52.59% |
| Brier | 0.240650 | 0.239775 |
| Brier market (ask) | 0.240375 | 0.240375 |
| Brier skill vs ask | -0.114% | +0.250% |
| Brier skill vs no-vig fair (0.239695) | -0.398% | -0.033% |
| ROI pre-fee | -4.74% | -4.74% |
| ROI post-fee | -8.09% | -8.09% |
| Cluster 95% CI post-fee | [-9.03%, -7.13%] | [-9.03%, -7.13%] |
| p(ROI≤0) | 1.0 | 1.0 |

- **Blind recompute:** all 4 claims sets reproduce exactly (10/10 numeric claims each; split status CLEAN). HGB returns `REPRO_OK_NO_EDGE` on both slices (`promotion_edge FAIL`, Brier skill vs ask negative). GLM returns `PROMOTE_OK` because its Brier is slightly below the real ask Brier, but versus no-vig fair the skill is only +0.061% (primary) / -0.033% (extended), and post-fee ROI is -8.49% / -8.09% with cluster CI strictly below 0 and p=1.0. This is not an economic edge. Frozen evaluator appended four discard rows for this study id to `research/freebuff_runs/experiment_log.jsonl`.

## 6. Multiple testing, calibration, and leakage checks

- **Multiple-testing ledger (`FBQ-FS-20261229-1749-0129_near_m_variant_ledger.csv`):** 327 rows total = 286 hypothesis tests + 41 diagnostics. Families: feature_candidates 120, strategy_rules 120, model_oos 16, prior_gap_tests 24, prior_gap_subgroups 6, near_miss_diagnostic 41 (diagnostics excluded from multiplicity but listed). Global BH q≤0.05: 32 (mostly raw differential hit-rate tests and known worse model rows); global Holm q≤0.05: 15. Zero strategy-rule cells significant (min strategy global BH q = 0.303).
- **Calibration (`calibration_summary.csv`):** market fair is well calibrated on side hit in F3 (ECE 0.0136, slope 1.038); GLM ECE 0.0173, slope 1.097; HGB F3 ECE 0.0951, slope 1.767 (overfit). Side-hit model gains do not survive calibration and do not beat market fair.
- **Leakage checks:** all dates ≤ 2026-12-26 (hist max 2026-04-12, F3 max 2026-12-26); folds strictly chronological with zero train/test game-id overlap; prior-box violations 0/87,771 legs; team pace/opponent-allowed use only team games strictly before the leg date; F3 outcome mismatches excluded 5; F3 ET date mismatch vs `game_start_ts` 0; hist outcome consistency 1.0000; no synthetic/translated_main_fair rows (`fair_eq_ask_rate = 0.0`); no maker-priced claim so maker adverse-selection simulator is not applicable; no SQLite database opened.

## 7. Limitations

- Half-point NBA player-prop lines only; no whole-number/push lines or NBA team markets.
- F3 panel is 18 ET dates 2026-12-03..2026-12-26 (main 5,597 rows; all rungs 14,625); 5 outcome-mismatch rows excluded (0.03%).
- Near-miss rate shifts lower in Dec-2026 F3 main (26.7% vs 36.9% historical), causing the historical market x line baseline to overpredict; model near-miss gains partly reflect this distribution shift.
- Injury status is only available in F3 (mostly Not listed), so injury-conditional rules are tiny and not fitted in historical folds.
- Team pace / opponent-allowed features cover 99.5% of legs (box coverage ends 2026-12-23; some F3 late games lack opponent mapping) and are noisy proxies.
- No lineup/odds-movement/closing-line features; no closing-line value; no live execution.
- Post-game inverse-side conditional ROI is mechanically 100% hit by construction and cannot be traded.
- All variants (327 ledger rows; 286 hypothesis tests) counted; multiple testing leaves no positive fee-adjusted strategy result.

## 8. Artifacts and reproducibility

All new files are inside `research/freebuff_runs/`:

- Report: `FBQ-FS-20261229-1749-0129_near_m_line_inversion.md`
- Compact results: `FBQ-FS-20261229-1749-0129_near_m_line_inversion.json`
- Ledger: `FBQ-FS-20261229-1749-0129_near_m_variant_ledger.csv`
- Work dir: `fbq_fs_20261229_1749_0129_near_m_work/`
  - `prepare_inputs.py`, `run_all.py`, `coverage_audit.py`, `write_report.py`
  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `coverage_audit.json`, `input_audit.json`, `agent37_run_v2.log`
  - `evals/eval_hgb.json`, `evals/eval_glm.json`, `evals/eval_ext_hgb.json`, `evals/eval_ext_glm.json`
  - `evals/blind_claims_*.json`, `evals/blind_result_*.json`
  - `inputs/` snapshot copies of the 4 derived input parquets (`hist_panel.parquet`, `f3_panel.parquet`, `box_compact.parquet`, `batch19_box.parquet`)
- Commands:
  - Input prep: `python3 /workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/prepare_inputs.py`
  - Coverage audit: `python3 /workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/coverage_audit.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script /workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/run_all.py --input /workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir /workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/agent37_out_v2`
  - Frozen eval (primary HGB): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <canonical dump> --study-id FBQ-FS-20261229-1749-0129 --variant-id oos_canonical_r1_prior_nm_hgb --family nba_near_miss_line_inversion --status discard --liquidity taker --stake dollar --bootstrap 2000 --log research/freebuff_runs/experiment_log.jsonl --out /workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_1749_0129_near_m_work/evals/eval_hgb.json` (GLM adds `--col p_model=p_model_glm`; extended variants use `oos_canonical_extended_*` and `eval_ext_*`).
  - Blind: `python3 research/freebuff_runs/blind_recompute.py --preds <canonical dump> --claimed <claims.json> --json`
  - Raw canonical prediction dumps were deleted after frozen_evaluator and blind_recompute per disk hygiene; their SHA-256 values are recorded in the four discard rows of `research/freebuff_runs/experiment_log.jsonl`.

**Guardrails:** research only; no orders/bets/APIs; no SQLite opened; no live model code edits; no git commit/push; real-vig consensus_main / real Kalshi asks only (no synthetic translated_main_fair); ET slate dates and full F3 coverage gate TRUE; maker adverse-selection sim not applicable (no maker-priced ROI/EDGE claim); compute offloaded to Agent37 Tier 2; new files only under `research/freebuff_runs/`; prior reports untouched.
