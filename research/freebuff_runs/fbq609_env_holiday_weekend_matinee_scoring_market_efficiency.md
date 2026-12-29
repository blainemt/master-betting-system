# FBQ-609: Holiday & Weekend Early-Matinee Slate Regime (NBA/NFL/NHL) — Scoring/Pace Shift & Retail-Flow Mispricing Audit (35-70c)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) — formal tests=174, BH q<=0.05=4, Holm q<=0.05=0; B=2000 game- and ET-date-clustered.

## 1. Data & fixed walk-forward splits
- Historical real-vig F1/F2 rows (NBA consensus_main; NFL/NHL book_contract; `translated_main_fair` used=0): 247,956 with tip time; 35-70c band rows=236,359; seasons 2023-24, 2024-25, 2025-26.
- Fixed WF: F1 train 2023-24 -> OOS 2024-25; F2 train 2023-24+2024-25 -> OOS 2025-26; zero gid overlap={'F1': {'train_gids': 698, 'oos_gids': 720, 'overlap': 0}, 'F2': {'train_gids': 1418, 'oos_gids': 714, 'overlap': 0}}; Nov 28-29 excluded.
- Regime counts (all historical rows): hw_matinee=81,554, matinee=83,406, weekend_holiday=117,616, primetime=138,892, holiday=4,092.
- F3 quote_time_log + results.jsonl Dec-2026 coverage (ET slate_date): legs=57,432, games=933, dates=20 (2026-12-03 00:00:00..2026-12-25 00:00:00); gate=True (>=15 dates, >=23k legs); by_sport=[{"sport": "NBA", "legs": 26821, "dates": 17}, {"sport": "NCAAB", "legs": 26369, "dates": 19}, {"sport": "NHL", "legs": 4242, "dates": 14}].
- F3 target panel (NBA props + NHL points, 35-70c, real Kalshi asks, spread<=0.05): rows=2,457, tickers=1,621, dates=17, games=193, train_dates=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09'], oos_dates=['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23'].
- NFL F3: no settled results in forward_tracker results.jsonl for KXNFL series -> F3 covers NBA/NHL only.

## 2. Scoring/pace shift (descriptive, ex-post outcomes; clustered bootstrap CI)
| sport | metric | contrast | n_arm | n_comp | mean_arm | mean_comp | diff | 95% CI |
|---|---|---|---|---|---|---|---|---|
| NBA | total | HW_MATINEE_vs_PRIMETIME | 199 | 3239 | 228.181 | 229.337 | -1.157 | [-4.030, 1.780] |
| NBA | total | MATINEE_vs_PRIMETIME | 211 | 3239 | 227.853 | 229.337 | -1.484 | [-4.342, 1.458] |
| NBA | pace | HW_MATINEE_vs_PRIMETIME | 199 | 3239 | 99.760 | 100.734 | -0.974 | [-1.598, -0.343] |
| NBA | pace | MATINEE_vs_PRIMETIME | 211 | 3239 | 99.934 | 100.734 | -0.800 | [-1.486, -0.157] |
| NFL | total | HW_MATINEE_vs_PRIMETIME | 427 | 189 | 44.787 | 45.259 | -0.472 | [-2.961, 1.809] |
| NFL | total | MATINEE_vs_PRIMETIME | 430 | 189 | 44.758 | 45.259 | -0.501 | [-2.977, 1.879] |
| NFL | total_line | HW_MATINEE_vs_PRIMETIME | 427 | 189 | 43.315 | 45.648 | -2.333 | [-3.039, -1.595] |
| NFL | total_line | MATINEE_vs_PRIMETIME | 430 | 189 | 43.305 | 45.648 | -2.343 | [-3.097, -1.581] |
| NHL | total | HW_MATINEE_vs_PRIMETIME | 287 | 3302 | 6.272 | 6.097 | 0.175 | [-0.128, 0.477] |
| NHL | total | MATINEE_vs_PRIMETIME | 331 | 3302 | 6.314 | 6.097 | 0.218 | [-0.052, 0.497] |

## 3. F1/F2 OOS vs B1_market_close (real-vig closing consensus)
- Pass cells vs B1_market_close: F1=0, F2=0; cells passing both F1 & F2=0.
Best F2 OOS Brier deltas (model - B1_market_close; negative = better):
| arm | group | regime | n | delta | CI gid | CI date | p | q_bh |
|---|---|---|---|---|---|---|---|---|
| REGIME_CONTEXT | NBA | HW_MATINEE | 6132 | -0.00000 | [-0.00000, 0.00000] | [-0.00000, 0.00000] | 0.0860 | 1.0000 |
| REGIME | NBA | HW_MATINEE | 6132 | -0.00000 | [-0.00000, 0.00000] | [-0.00000, 0.00000] | 0.1389 | 1.0000 |
| REGIME_CONTEXT | NBA | WEEKEND_HOLIDAY | 13538 | -0.00000 | [-0.00000, 0.00000] | [-0.00000, 0.00000] | 0.2079 | 1.0000 |
| REGIME | NBA | MATINEE | 6953 | -0.00000 | [-0.00000, 0.00000] | [-0.00000, 0.00000] | 0.3483 | 1.0000 |
| REGIME | NBA | WEEKEND_HOLIDAY | 13538 | -0.00000 | [-0.00000, 0.00000] | [-0.00000, 0.00000] | 0.4188 | 1.0000 |

## 4. F3 OOS vs Kalshi mid (real Kalshi asks, 35-70c, exact ceil fees)
- Score pass cells vs Kalshi mid: 0; taker ROI pass cells: 0; real-vig B1_market_close for F3: unavailable locally (odds_hist ends pre-Dec-2026; forward legs fair is banned synthetic).
Best F3 OOS Brier deltas vs Kalshi mid (negative = better):
| arm | group | regime | n | delta | CI gid | CI date | p | q_bh | clusters |
|---|---|---|---|---|---|---|---|---|---|
| REGIME | POOLED | HW_MATINEE | 57 | -0.00124 | [-0.00237, -0.00058] | [-0.00174, -0.00111] | 0.0005 | 0.0435 | 5g/2d under-clustered |
| REGIME | POOLED | MATINEE | 57 | -0.00124 | [-0.00223, -0.00064] | [-0.00174, -0.00111] | 0.0010 | 0.0435 | 5g/2d under-clustered |
| REGIME | NHL | PRIMETIME | 192 | 0.00028 | [-0.00049, 0.00126] | [-0.00016, 0.00080] | 0.7031 | 1.0000 | 39g/7d ok |
| REGIME | POOLED | PRIMETIME | 1703 | 0.00142 | [0.00057, 0.00233] | [0.00062, 0.00260] | 1.0000 | 1.0000 | 118g/10d ok |
| REGIME | NBA | PRIMETIME | 1511 | 0.00157 | [0.00065, 0.00264] | [0.00073, 0.00291] | 1.0000 | 1.0000 | 79g/10d ok |
- Cells with <5 game clusters or <5 ET-date clusters are marked under-clustered and do not count as passes.
Best F3 OOS post-fee taker ROI arms:
| arm | group | regime | n | ROI | CI gid | CI date | p | q_bh |
|---|---|---|---|---|---|---|---|---|
| REGIME_MICRO | NBA | ALL | 199 | -0.0246 | [-0.1238, 0.0761] | [-0.0973, 0.1820] | 0.7006 | 1.0000 |
| REGIME | POOLED | ALL | 168 | -0.0639 | [-0.1547, 0.0202] | [-0.0665, -0.0538] | 1.0000 | 1.0000 |
| REGIME | NBA | ALL | 168 | -0.0639 | [-0.1500, 0.0247] | [-0.0665, -0.0538] | 1.0000 | 1.0000 |
| REGIME_MICRO | POOLED | ALL | 280 | -0.0692 | [-0.1542, 0.0178] | [-0.1849, -0.0041] | 0.9795 | 1.0000 |
| REGIME_MICRO | POOLED | HW_MATINEE | 32 | -0.1592 | [-0.4037, 0.0110] | [-0.2453, -0.1453] | 1.0000 | 1.0000 |

## 5. Maker fill-conditional simulation (shadow_sim.parquet)
- shadow dates=10, band rows=2246, diagnostic_only=True (10 ET dates < 15 → no maker-priced claim allowed).
| variant | regime | n | fill_rate | y_fill | adv_vs_unfilled | ROI_fill | CI gid | CI date |
|---|---|---|---|---|---|---|---|---|
| bid | ALL | 2246 | 0.194 | 0.520 | -0.0133 | -0.0106 | [-0.1232, 0.1024] | [-0.1119, 0.0815] |
| bid | HW_MATINEE | 308 | 0.227 | 0.500 | -0.0210 | -0.0569 | [-0.3453, 0.1970] | [-0.1033, 0.0226] |
| bid | MATINEE | 353 | 0.246 | 0.506 | -0.0130 | -0.0196 | [-0.2517, 0.2252] | [-0.1505, 0.3525] |
| bid1c | ALL | 2246 | 0.289 | 0.508 | -0.0317 | -0.0341 | [-0.1123, 0.0493] | [-0.0916, 0.0194] |
| bid1c | HW_MATINEE | 308 | 0.279 | 0.477 | -0.0548 | -0.0929 | [-0.3350, 0.1375] | [-0.1159, -0.0500] |
| bid1c | MATINEE | 353 | 0.295 | 0.481 | -0.0494 | -0.0679 | [-0.2822, 0.1450] | [-0.1961, 0.1830] |

## 6. Frozen evaluator + blind recompute
- frozen_evaluator variant=F3_OOS_REGIME_POOLED_BAND35_70 rows=1824 metrics={"n": 1824, "brier": 0.22676970367402036, "brier_model": 0.22676970367402036, "brier_market": 0.22550603070175437, "brier_skill_vs_market": -0.0056037214097270915, "log_loss": 0.6458687694596341, "log_loss_market": 0.6430472594495147, "ece_10bin": 0.02631318591731772, "roi_pre_fee": -0.013684023730354685, "roi_post_fee": -0.04864526701541858, "roi_one_contract_post_fee": -0.04001807024808946, "hit_rate": 0.5592105263157895, "p_value_roi_post_fee_le0": 1.0}; blind_recompute=PROMOTE_OK.

## 7. Gate decision
- EDGE requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 Brier/log-loss with BH q<=0.05 AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 with clustered 95% CI>0 and BH q<=0.05.
- Dual-baseline availability: F1/F2 Kalshi mid = unavailable historically (Kalshi quote log begins Dec-2026); F3 B1_market_close = unavailable locally (odds_hist ends pre-Dec-2026; forward legs fair is banned synthetic) -> strict dual-baseline gate=False (dual_baseline_available_F1F2=False, dual_baseline_available_F3=False).
- Conclusion: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Matinee/weekend regime residuals do not clear the dual-baseline, multiplicity-controlled, fee-adjusted gate; scoring/pace shifts are small and do not translate into net-of-fee edge.

## 8. Guardrails & artifacts
- Inputs: derived read-only files only; zero SQLite opened, zero live wiring/API/secrets/bets, no git push.
- CoS-064: translated_main_fair rows used=0; ET slate_date from UTC via America/New_York; Nov 28-29 excluded; DNP/unsettled excluded; exact ceil taker fees; spread<=0.05; maker sim run on shadow_sim.parquet and labeled diagnostic only.
- Artifacts: `fbq609_env_holiday_weekend_matinee_scoring_market_efficiency.py`, `fbq609_env_holiday_weekend_matinee_scoring_market_efficiency.json`, `fbq609_env_holiday_weekend_matinee_scoring_market_efficiency.md`, 5-line summary appended to `MASTER_FINDINGS.md`; temporary prediction CSVs deleted.
