# FBQ-FS-20261229-1455-0084 - In-game live markets: walk-forward new variants (focus sport ALL)

**Verdict: NO EDGE / NOT DEPLOYABLE** (research only; data cutoff 2026-12-26; no bets/orders; no DB touched; no git commit/push)

## 1. Summary
- Hypothesis family: `in_game_live_markets` (32 untested audit rows; no prior best variant). Propose/test new variants walk-forward, and check near-miss lines and their inverse side.
- Real-ask live panel: NBA Kalshi 5-min candle-grid forward rows (SPREAD/TOTAL/ML, both YES/NO sides), 15 ET dates 2026-12-11..2026-12-26, 111 games, 407,542 rows; base-filtered 248,961 rows. Early v1 (2026-12-01..07, 7 ET dates, 33 games, 8,959 rows) is training/calibration only.
- **Primary pre-registered variant `V07_nearmiss_adjacent_NO`**: near-miss rung (`main_line_rank` 2-5 by |mid-0.5|); buy **NO/inverse side** at real ask. Pooled OOS n=23,933, 111 games, 15 dates; hit rate 0.5159 vs mean ask 0.5132; **ROI post-fee -3.71%** (game-cluster 95% CI -11.99% to +5.07%, one-sided p=0.803, BH q=1.0). No edge.
- **Multiplicity**: 18 variants proposed (15 formal, 3 capture-state diagnostics); 72 ledger cells (60 formal attempted, 56 with n>0; V15 had n=0 all splits). All formal cells fail BH (min q=1.0) and Holm (min adjusted p=1.0).
- **Calibration**: frozen `clock_emp_v1` model p is worse than real ask: pooled Brier 0.1958 vs 0.1558 (skill -25.6%), log loss 0.5799 vs 0.4768, ECE(10-bin) 0.0540; model overconfident at high probabilities. Walk-forward Platt slopes b=0.58-0.73 (model) / 0.97-1.13 (ask) did not create a positive post-fee variant.
- **Near-miss + inverse side**: ex-post near-miss loss share 1.79% of settled legs (TOTAL 1.55%, SPREAD 2.01%); conditional inverse hit rate 100% by construction (ex-post ROI +215% all rows), tautological and excluded from formal tests. Live near-miss tradeable variants (NO/YES, below/above 50, inverse) are all negative after taker fees.
- **Guardrails**: no synthetic/zero-vig ask used (all real Kalshi asks); ET slate-date join verified (0 mismatches); F3 Dec-2026 coverage gate PASS; maker claim NOT allowed (shadow cache has zero target NBA game-line rows).

## 2. Pre-registered walk-forward design
- Base filters: real ask in [0.05, 0.95], ticker spread <= 0.06, non-anticipating state (play_wallclock <= quote timestamp), both sides paired; ET slate dates from `start_utc` -> America/New_York (never UTC `[:10]`).
- Folds (expanding, zero event overlap, strictly chronological):
  - OOS_A: test rows=61100, games=28, dates=5; train 2026-12-01..07 (v1).
  - OOS_B: test rows=124466, games=55, dates=7; train <=2026-12-15.
  - OOS_C: test rows=63395, games=28, dates=3; train <=2026-12-22.
- Ledger: every variant x split counted; formal = V01..V15; diagnostics formal=false = V16..V18 (capture-state join covers 13/15 ET dates, below 15-date gate).

## 3. Formal walk-forward results (pooled OOS; exact Kalshi taker fees, flat $1 stake)
| Variant | n | Games | Dates | Hit | Mean ask | ROI pre-fee | ROI post-fee | Cluster 95% CI | one-sided p | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| V01_model_edge_ge05_side | 84989 | 111 | 15 | 0.4095 | 0.3946 | -1.6398% | -6.0946% | [-14.9495%, 2.8096%] | 0.9060 | 1.0000 |
| V02_model_edge_ge10_side | 59369 | 111 | 15 | 0.3690 | 0.3559 | -3.0899% | -7.7224% | [-18.0633%, 2.5125%] | 0.9310 | 1.0000 |
| V03_model_fade_ge05_inverse | 89489 | 111 | 15 | 0.4359 | 0.4206 | -0.6426% | -4.9810% | [-13.5678%, 3.9970%] | 0.8576 | 1.0000 |
| V04_favorite_side_80_95 | 57240 | 111 | 15 | 0.8929 | 0.8856 | 0.8199% | -0.4667% | [-2.5935%, 1.5578%] | 0.6642 | 1.0000 |
| V05_longshot_side_05_20 | 61933 | 111 | 15 | 0.0926 | 0.1128 | -21.2106% | -26.1715% | [-40.4058%, -11.3519%] | 0.9995 | 1.0000 |
| V06_fade_heavy_favorite_no | 13668 | 111 | 15 | 0.0887 | 0.0963 | -6.1646% | -12.2282% | [-44.7678%, 23.6503%] | 0.7541 | 1.0000 |
| V07_nearmiss_adjacent_NO | 23933 | 111 | 15 | 0.5159 | 0.5132 | 0.0405% | -3.7142% | [-11.9866%, 5.0727%] | 0.8031 | 1.0000 |
| V08_nearmiss_adjacent_YES | 23971 | 111 | 15 | 0.4827 | 0.4983 | -3.8167% | -7.5081% | [-15.3682%, 0.8491%] | 0.9590 | 1.0000 |
| V09_nearmiss_below50_YES | 12914 | 111 | 15 | 0.3807 | 0.3980 | -4.9407% | -9.1738% | [-18.3605%, 1.1697%] | 0.9595 | 1.0000 |
| V10_nearmiss_below50_NO | 12857 | 111 | 15 | 0.6180 | 0.6135 | 0.7446% | -2.4099% | [-9.3894%, 4.1571%] | 0.7771 | 1.0000 |
| V11_nearmiss_above50_NO | 11076 | 111 | 15 | 0.3975 | 0.3968 | -0.7768% | -5.2073% | [-16.6842%, 5.9670%] | 0.8161 | 1.0000 |
| V12_nearmiss_above50_YES | 11057 | 111 | 15 | 0.6018 | 0.6154 | -2.5039% | -5.5352% | [-13.3394%, 2.3296%] | 0.9220 | 1.0000 |
| V13_model_edge_ge05_q3q4 | 28604 | 111 | 15 | 0.4191 | 0.4099 | -6.7764% | -10.9061% | [-19.1585%, -2.3138%] | 0.9905 | 1.0000 |
| V14_platt_model_cal_edge03 | 101933 | 111 | 15 | 0.2850 | 0.2809 | -6.7687% | -11.6687% | [-21.5782%, -1.3095%] | 0.9830 | 1.0000 |
| V15_platt_ask_cal_edge03 | 0 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

Primary V07 by fold:
| Split | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| OOS_A | 6048 | 28 | 5 | 0.4393 | 0.5113 | -19.4558% | [-36.0687%, -4.4641%] | 0.9925 |
| OOS_B | 11755 | 55 | 7 | 0.5424 | 0.5137 | 1.5626% | [-11.1031%, 13.6435%] | 0.3943 |
| OOS_C | 6130 | 28 | 3 | 0.5408 | 0.5141 | 1.7007% | [-13.7582%, 17.0754%] | 0.4093 |
| OOS_POOLED | 23933 | 111 | 15 | 0.5159 | 0.5132 | -3.7142% | [-11.9866%, 5.0727%] | 0.8031 |

Diagnostic state-join variants (formal=false, not promotion candidates):
| Variant | n | Games | Dates | Hit | Mean ask | ROI post-fee | Cluster 95% CI | p |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| V16_state_nearmiss_no | 995 | 76 | 12 | 0.5638 | 0.5141 | 6.6072% | [-10.8277%, 23.8558%] | 0.2389 |
| V17_state_run_fade_under | 2280 | 64 | 11 | 0.4846 | 0.4872 | -2.2018% | [-28.7481%, 32.5971%] | 0.5857 |
| V18_state_run_continue_over | 2264 | 64 | 11 | 0.4832 | 0.4947 | -16.5350% | [-34.8213%, 2.3370%] | 0.9570 |

**Multiplicity**: 60 formal cells attempted (15 variants x A/B/C/pooled), 56 with n>0/p-values; BH q<=0.05 count=0, Holm<=0.05 count=0, min BH q=1.0. V15 `platt_ask_cal_edge03` had n=0 in every split (calibrated ask never exceeded ask by +0.03 at the pre-registered threshold).

## 4. Calibration (base-filtered OOS rows, both sides)
| Split | Rows | Games | Dates | Hit | Mean ask | Mean model | Brier model | Brier ask | LogLoss model | LogLoss ask | ECE model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OOS_A | 61100 | 28 | 5 | 0.4833 | 0.4906 | 0.4877 | 0.1927 | 0.1466 | 0.5732 | 0.4533 | 0.0533 |
| OOS_B | 124466 | 55 | 7 | 0.4843 | 0.4914 | 0.4884 | 0.1915 | 0.1542 | 0.5668 | 0.4716 | 0.0448 |
| OOS_C | 63395 | 28 | 3 | 0.4874 | 0.4929 | 0.4898 | 0.2072 | 0.1680 | 0.6119 | 0.5098 | 0.0727 |
| OOS_POOLED | 248961 | 111 | 15 | 0.4848 | 0.4916 | 0.4886 | 0.1958 | 0.1558 | 0.5799 | 0.4768 | 0.0540 |

Pooled reliability bins (model p): [0.0,0.1) n=27754 pred=0.056 hit=0.105; [0.1,0.2) n=27763 pred=0.148 hit=0.213; [0.2,0.3) n=25053 pred=0.246 hit=0.319; [0.3,0.4) n=24774 pred=0.348 hit=0.389; [0.4,0.5) n=22598 pred=0.450 hit=0.460; [0.5,0.6) n=22541 pred=0.550 hit=0.525; [0.6,0.7) n=24577 pred=0.652 hit=0.600; [0.7,0.8) n=24514 pred=0.754 hit=0.673; [0.8,0.9) n=26402 pred=0.852 hit=0.779; [0.9,1.0) n=22985 pred=0.942 hit=0.880

## 5. Leakage checks
- Leakage all_pass = **True**; label sanity 0 mismatches / 407542 rows; paired y complement mismatches 0; paired model complement max abs err 0.0.
- ET slate-date mismatches: 0 across 22 ET dates (UTC->America/New_York).
- Future-state rows excluded: `play_wallclock` after quote = 10548 live rows (+235 v1 rows); capture-state join strict cap_epoch <= quote_epoch with max age 178.1s.
- Fold chronology/overlap: all folds chronological=True, zero event overlap=True; has translated_main_fair column=False; ticker spread negative rows=0.
- F3 coverage audit: quote_time_log <=2026-12-26 rows=3087642, legs=68254, gids=1094, ET dates=24; results.jsonl rows=35508, dates=24; full_f3_coverage_gate=True.

## 6. Near-miss lines and inverse side
- Ex-post near-miss loss share: ALL 1.79% (n=398038); TOTAL 1.55%; SPREAD 2.01%. Near-miss either direction share: 3.58%.
- Conditional on near-miss loss (post-game selected, not tradable): inverse side hit rate = 1.000 (n=7134), ex-post inverse ROI post-fee = +215.2% (TOTAL +243.7%, SPREAD +195.6%). This is tautological settlement, excluded from formal tests.
- Tradeable near-miss variants: V07 NO ROI post-fee -3.71% (p=0.803), V08 YES -7.51%, V09 below50 YES -9.17%, V10 below50 NO -2.41%, V11 above50 NO -5.21%, V12 above50 YES -5.54%. Model-fade inverse V03 -4.98%. No near-miss/inverse edge after fees.

## 7. Cross-sport coverage and data gap
- Capture state rows through 2026-12-26 (no price fields): NCAAB 70,251 rows/594 events/15 dates; NHL 14,606/90/15; NBA 15,348/109/15; NFL 4,760/23/10; 24 malformed lines skipped.
- Derived live Kalshi quote rows (real asks) exist only for NBA game SPREAD/TOTAL/ML; non-NBA live-price testing **fails closed** as a data gap. No non-NBA ROI claim is made despite focus sport ALL.

## 8. Maker adverse-selection check (CoS-064)
- Ran `fbq732_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (n=9989; sports {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}; NBA series {'KXNBAREB': 1693, 'KXNBAPTS': 1480, 'KXNBA3PT': 1383, 'KXNBAAST': 980}).
- Overlap with target panel tickers: 0; **maker_claim_allowed = False**. No NBA game-line/spread/total/ML rows in shadow cache -> maker ROI/EDGE claims disallowed; only taker-fee results reported. NBA-prop fill diagnostic (not target panel): fill_rate 12.2%, adverse y_fill-y_all +3.58pp, roi_fill_ceil -3.6%.

## 9. Canonical evaluator and blind recompute
- `frozen_evaluator.py` primary OOS: n=23933, hit=0.5159, ROI pre-fee 0.0405%, ROI post-fee -3.71%, row-bootstrap 95% CI [-4.95%, -2.40%], game-cluster CI [-12.05%, 4.61%], p_cluster=0.794; Brier model 0.2657 vs market 0.2315, skill -14.8%; label_sanity=OK.
- `blind_recompute.py`: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, label_sanity=OK. Numbers reproduce; promotion blocked by negative Brier skill vs market.

## 10. Limitations
- Live Kalshi quote rows exist only for NBA game SPREAD/TOTAL/ML in derived files through 2026-12-26; NCAAB/NHL/NFL capture is state-only -> focus sport ALL fails closed outside NBA.
- Forward quote panel covers 15 ET dates / 111 games (Dec 11-26); early v1 covers 7 ET dates / 33 games (Dec 1-7). Results are short-window.
- Capture-state join covers 13 of 15 OOS ET dates (268,688 rows) and is below the 15-date gate; V16-V18 are diagnostics only.
- No NBA game-line/spread/total/ML rows exist in shadow_sim.parquet; maker fill adverse-selection cannot be evaluated on target panel; only taker fees are reported.
- Frozen clock_emp_v1 model p is miscalibrated vs real ask (pooled Brier 0.1958 vs 0.1558, ECE 5.4%); model-edge variants are mostly negative post-fee.

## 11. Artifacts
- work_dir: `research/freebuff_runs/fbq_fs_20261229_1455_0084_work`
- preregistration: `research/freebuff_runs/FBQ-FS-20261229-1455-0084_in_game_live_markets_preregistration.json`
- eval_json: `research/freebuff_runs/fbq_fs_20261229_1455_0084_work/evals/eval_primary.json`
- blind_result: `research/freebuff_runs/fbq_fs_20261229_1455_0084_work/evals/blind_result.json`
- results_json: `research/freebuff_runs/fbq_fs_20261229_1455_0084_work/results.json`
- calibration_json: `research/freebuff_runs/fbq_fs_20261229_1455_0084_work/calibration.json`
- maker_sim_json: `research/freebuff_runs/fbq_fs_20261229_1455_0084_work/maker_sim.json`
- Disk hygiene: raw intermediate prediction dump `primary_preds.csv` and panel parquets removed after frozen_evaluator/blind_recompute; compact eval JSONs, ledger CSVs, scripts, and report remain.

