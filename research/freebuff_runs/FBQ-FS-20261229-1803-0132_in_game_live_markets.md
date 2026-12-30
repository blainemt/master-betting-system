# FBQ-FS-20261229-1803-0132 - In-game live markets: walk-forward new variants (focus sport ALL)

**Verdict: NO EDGE / NOT DEPLOYABLE** (research only; data cutoff 2026-12-26; no bets/orders; no DB touched; no git commit/push)

## 1. Summary
- Hypothesis family: `in_game_live_markets` (32 untested audit rows; prior study FBQ-FS-20261229-1455-0084 had no edge). This study proposes and tests new live variants walk-forward and checks near-miss lines plus their inverse side.
- Real-ask live panel: NBA Kalshi 5-min candle-grid forward rows (SPREAD/TOTAL/ML, both YES/NO sides), 15 ET dates 2026-12-11..2026-12-26, 111 games, 407,542 rows; base-filtered 248,961 rows; causal 5-min lag available on 245,603 base rows. Early v1 (2026-12-01..07, 7 ET dates, 33 games, 8,959 rows) is training/calibration only.
- **Primary pre-registered variant `V01_mom_fade_drop08`**: buy the side whose live mid fell >= 0.08 over the previous 5-min quote (live overreaction fade). Pooled OOS n=25,172, 111 games, 15 dates; hit rate 0.3780 vs mean ask 0.3928; **ROI post-fee -12.58%** (game-cluster 95% CI -16.60% to -8.62%, one-sided p=1.000, BH q=1.0). No edge; in fact strongly negative after fees.
- **Multiplicity**: 18 variants proposed (14 formal, 4 capture-state diagnostics); 72 ledger cells (56 formal cells attempted, 56 with n>0). All formal cells fail BH (min q=1.0) and Holm (min adjusted p=1.0).
- **Calibration**: frozen `clock_emp_v1` model p is worse than real ask: pooled Brier 0.1958 vs 0.1558, log loss 0.5799 vs 0.4768, ECE(10-bin) 0.0540.
- **Near-miss + inverse side**: near-miss rung rank 2-5 NO/YES variants (late and early split) and main-line near-50 sides are all negative after taker fees. Ex-post near-miss loss share 1.79% of settled legs (TOTAL 1.55%, SPREAD 2.01%); conditional inverse hit rate 100% by construction (ex-post ROI +215% all rows), tautological and excluded from formal tests.
- **Guardrails**: no synthetic/zero-vig ask used (all real Kalshi asks); ET slate-date join verified (0 mismatches); F3 Dec-2026 coverage gate PASS; causal lag checks pass (min gap 300s, 0 nonpositive, 0 prev after current); maker claim NOT allowed (shadow cache has zero target NBA game-line rows).

## 2. Pre-registered walk-forward design
- Base filters: real ask in [0.05, 0.95], ticker spread <= 0.06, non-anticipating state (play_wallclock <= quote timestamp), both sides paired; ET slate dates from `start_utc` -> America/New_York (never UTC `[:10]`).
- Causal lag rule: previous quote of the same ticker strictly earlier (lag gap 300s; accepted 60-900s); side probability change = side_mid_t - side_mid_prev, where side_mid = ticker_mid for YES and 1 - ticker_mid for NO.
- Folds (expanding, zero event overlap, strictly chronological):
  - OOS_A: test rows=61100, games=28, dates=5.
  - OOS_B: test rows=124466, games=55, dates=7.
  - OOS_C: test rows=63395, games=28, dates=3.
- Ledger: every variant x split counted; formal = V01..V14; diagnostics formal=false = D01..D04 (capture-state join covers 13/15 ET dates, below 15-date gate).

## 3. Formal walk-forward results (pooled OOS; exact Kalshi taker fees, flat $1 stake)
| Variant | n | Games | Dates | Hit | Mean ask | ROI pre-fee | ROI post-fee | Cluster 95% CI | one-sided p | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| V01_mom_fade_drop08 | 25172 | 111 | 15 | 0.3780 | 0.3928 | -8.42% | -12.58% | [-16.60%, -8.62%] | 1.0000 | 1.0000 |
| V02_mom_follow_rise08 | 24705 | 111 | 15 | 0.6109 | 0.6105 | -0.76% | -3.86% | [-6.65%, -0.83%] | 0.9925 | 1.0000 |
| V03_mom_fade_drop12 | 12903 | 111 | 15 | 0.3499 | 0.3762 | -11.29% | -15.42% | [-20.67%, -9.87%] | 1.0000 | 1.0000 |
| V04_mom_follow_rise12 | 12764 | 111 | 15 | 0.6532 | 0.6390 | 2.04% | -0.95% | [-3.87%, 2.46%] | 0.7191 | 1.0000 |
| V05_nm_rank25_late_NO | 11048 | 111 | 15 | 0.5193 | 0.5157 | -0.63% | -4.34% | [-11.85%, 3.51%] | 0.8626 | 1.0000 |
| V06_nm_rank25_late_YES | 11086 | 111 | 15 | 0.4777 | 0.4952 | -5.31% | -8.97% | [-16.54%, -1.80%] | 0.9935 | 1.0000 |
| V07_nm_rank25_early_NO | 12885 | 111 | 15 | 0.5131 | 0.5111 | 0.61% | -3.17% | [-12.87%, 6.89%] | 0.7231 | 1.0000 |
| V08_nm_rank25_early_YES | 12885 | 111 | 15 | 0.4869 | 0.5009 | -2.53% | -6.25% | [-16.83%, 4.19%] | 0.8821 | 1.0000 |
| V09_nm_mainline_below50_NO | 2848 | 111 | 15 | 0.5379 | 0.5280 | 1.84% | -2.04% | [-10.50%, 5.81%] | 0.6842 | 1.0000 |
| V10_nm_mainline_above50_YES | 3074 | 111 | 15 | 0.5081 | 0.5283 | -3.92% | -7.59% | [-15.41%, 0.77%] | 0.9580 | 1.0000 |
| V11_deep_fav_90_95_side | 27295 | 111 | 15 | 0.9355 | 0.9272 | 0.89% | -0.11% | [-1.88%, 1.55%] | 0.5357 | 1.0000 |
| V12_deep_fav_90_95_inverse | 27295 | 111 | 15 | 0.0645 | 0.0856 | -25.09% | -29.99% | [-46.42%, -11.57%] | 0.9985 | 1.0000 |
| V13_q4_close_total_NO | 664 | 108 | 14 | 0.5467 | 0.5138 | 6.26% | 2.25% | [-12.53%, 17.43%] | 0.3793 | 1.0000 |
| V14_q4_close_total_YES | 664 | 108 | 14 | 0.4533 | 0.5065 | -11.24% | -14.62% | [-29.02%, -0.32%] | 0.9780 | 1.0000 |

Primary V01_mom_fade_drop08 by fold:
| Split | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| OOS_A | 6152 | 28 | 5 | 0.3874 | 0.3927 | -12.07% | [-19.48%, -5.24%] | 0.9990 |
| OOS_B | 12317 | 55 | 7 | 0.3782 | 0.3918 | -11.74% | [-17.80%, -5.37%] | 1.0000 |
| OOS_C | 6703 | 28 | 3 | 0.3691 | 0.3946 | -14.57% | [-21.83%, -6.27%] | 0.9995 |
| OOS_POOLED | 25172 | 111 | 15 | 0.3780 | 0.3928 | -12.58% | [-16.60%, -8.62%] | 1.0000 |

Diagnostic state-join variants (formal=false, not promotion candidates):
| Variant | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| D01_state_final2m_total_under | 44 | 30 | 9 | 0.2955 | 0.2925 | -9.45% | [-61.74%, 51.37%] | 0.6492 |
| D02_state_final2m_total_over | 41 | 29 | 9 | 0.6829 | 0.7146 | -6.11% | [-30.97%, 20.29%] | 0.6832 |
| D03_state_final2m_spread_no | 371 | 58 | 11 | 0.5040 | 0.4918 | -1.17% | [-29.12%, 30.48%] | 0.5487 |
| D04_state_final2m_spread_yes | 373 | 59 | 12 | 0.4638 | 0.4968 | -16.33% | [-38.08%, 10.80%] | 0.9050 |

**Multiplicity**: 56 formal cells attempted (14 variants x A/B/C/pooled), 56 with p-values; BH q<=0.05 count=0, Holm<=0.05 count=0, min BH q=1.0.

## 4. Calibration (base-filtered OOS rows, both sides)
| Split | Rows | Games | Dates | Hit | Mean ask | Mean model | Brier model | Brier ask | LogLoss model | LogLoss ask | ECE model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OOS_A | 61100 | 28 | 5 | 0.4833 | 0.4906 | 0.4877 | 0.1927 | 0.1466 | 0.5732 | 0.4533 | 0.0533 |
| OOS_B | 124466 | 55 | 7 | 0.4843 | 0.4914 | 0.4884 | 0.1915 | 0.1542 | 0.5668 | 0.4716 | 0.0448 |
| OOS_C | 63395 | 28 | 3 | 0.4874 | 0.4929 | 0.4898 | 0.2072 | 0.1680 | 0.6119 | 0.5098 | 0.0727 |
| OOS_POOLED | 248961 | 111 | 15 | 0.4848 | 0.4916 | 0.4886 | 0.1958 | 0.1558 | 0.5799 | 0.4768 | 0.0540 |

## 5. Leakage checks
- Leakage all_pass = **True**; label sanity 0 mismatches / 407542 rows; paired y complement mismatches 0; paired model complement max abs err 0.0.
- ET slate-date mismatches: 0 across 22 ET dates (UTC->America/New_York).
- Future-state rows excluded: play_wallclock after quote = 10548 live rows (+235 v1 rows).
- Causal lag checks: lag_gap_min_s=300.0, lag_gap_max_5m_valid_s=300.0, nonpositive=0, prev_after_current=0, 5m_nonnull_rows=392902.
- Fold chronology/overlap: all folds chronological=True, zero event overlap=True; has translated_main_fair column=False; ticker spread negative rows=0.
- F3 coverage audit: quote_time_log <=2026-12-26 rows=3,087,642, legs=68,254, gids=1,094, ET dates=24; results.jsonl rows=35,508, dates=24; full_f3_coverage_gate=True.

## 6. Near-miss lines and inverse side
- Ex-post near-miss loss share: ALL 1.79% (n=398038); TOTAL 1.55%; SPREAD 2.01%. Near-miss either direction share: 3.58%.
- Conditional on near-miss loss (post-game selected, not tradable): inverse side hit rate = 1.000 (n=7134), ex-post inverse ROI post-fee = +215.2% (TOTAL +243.7%, SPREAD +195.6%). This is tautological settlement, excluded from formal tests.
- Tradeable near-miss variants: late-half NO/YES and early-half NO/YES (rank 2-5) and main-line below/above-50 sides are all negative after taker fees (best post-fee V09 -2.04%, p=0.684). No near-miss/inverse edge after fees.

## 7. Cross-sport coverage and data gap
- Capture state rows through 2026-12-26 (no price fields): NCAAB 70,251 rows/594 events/15 dates; NHL 14,606/90/15; NBA 15,348/109/15; NFL 4,760/23/10; 24 malformed lines skipped.
- Derived live Kalshi quote rows (real asks) exist only for NBA game SPREAD/TOTAL/ML; non-NBA live-price testing **fails closed** as a data gap. No non-NBA ROI claim is made despite focus sport ALL.

## 8. Maker adverse-selection check (CoS-064)
- Ran `fbq732_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (n=9989; sports {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}).
- Overlap with target panel tickers: 0; **maker_claim_allowed = False**. No NBA game-line/spread/total/ML rows in shadow cache -> maker ROI/EDGE claims disallowed; only taker-fee results reported. NBA-prop fill diagnostic (not target panel): fill_rate 12.2%, adverse y_fill-y_all +3.58pp, roi_fill_ceil -3.6%.

## 9. Canonical evaluator and blind recompute
- `frozen_evaluator.py` primary OOS: n=25172, hit=0.3780, ROI pre-fee -8.4167%, ROI post-fee -12.58%, row-bootstrap 95% CI [-14.44%, -10.73%], game-cluster CI [-16.56%, -8.35%], p_cluster=1.000; Brier model 0.2175 vs market 0.1856, skill -17.2%; label_sanity=OK.
- `blind_recompute.py`: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, label_sanity=OK. Numbers reproduce; promotion blocked by negative Brier skill vs market and negative post-fee ROI.

## 10. Limitations
- Live Kalshi quote rows exist only for NBA game SPREAD/TOTAL/ML in derived files through 2026-12-26; NCAAB/NHL/NFL capture is state-only -> focus sport ALL fails closed outside NBA.
- Forward quote panel covers 15 ET dates / 111 games (Dec 11-26); early v1 covers 7 ET dates / 33 games. Results are short-window.
- Capture-state join covers 13 of 15 OOS ET dates (268,688 rows) and is below the 15-date gate; D01-D04 are diagnostics only.
- No NBA game-line/spread/total/ML rows exist in shadow_sim.parquet; maker fill adverse-selection cannot be evaluated on target panel; only taker fees are reported.
- Frozen clock_emp_v1 model p is miscalibrated vs real ask (pooled Brier 0.1958 vs 0.1558, ECE 5.4%); primary rule's evaluator p_model uses this frozen model p (rule selection itself uses only causal quote changes).
- V13_q4_close_total_NO has n=664 and only 14 ET dates, below the 15-date gate.

## 11. Artifacts
- work_dir: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work`
- preregistration: `research/freebuff_runs/FBQ-FS-20261229-1803-0132_in_game_live_markets_preregistration.json`
- eval_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/evals/eval_primary.json`
- blind_result: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/evals/blind_result.json`
- results_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/results.json`
- calibration_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/calibration.json`
- maker_sim_json: `research/freebuff_runs/fbq_fs_20261229_1803_0132_work/maker_sim.json`
- Disk hygiene: raw intermediate prediction dump `primary_preds.csv` and panel parquets removed after frozen_evaluator/blind_recompute; compact eval JSONs, ledger CSVs, scripts, and report remain.
