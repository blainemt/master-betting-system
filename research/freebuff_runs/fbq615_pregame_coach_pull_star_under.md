# FBQ-615: 100% Pregame Coach-Specific Garbage-Time Pull Propensity x Blowout Spread -> Star UNDER & High-Alt STAR NO

- Study: `FBQ615` | generated: 2026-12-26T00:05:44Z | seed: 6152026 | B=2000 gid/ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 361 | BH q<=0.05: 0 | Holm<=0.05: 0 | coverage gate=True

## Strongest Counterargument
The pregame market already prices closing spread, favorite status, rest/B2B and star role. Any historical box-derived coach-pull proxy is noisy (no head-coach names locally; franchise regime proxy) and may be collinear with the spread. Historical high-prob 65-90c under rows are main-line proxies because pre-2026-27 alt-line consensus quotes are absent locally; F3 alt-line NO rows are real Kalshi asks. Multi-test BH/Holm and game/date-clustered bootstrap may absorb the residual.

## Data, Structural Gaps & Guardrails
- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main only): rows=73,146 (raw 73,943, Nov 28-29 excluded 797), seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1,284, dates=472 (2023-10-24..2026-04-12), star-UNDER 35-70 rows=28,890, star-NO 65-90 main-line proxy rows=960.
- Banned synthetic rows: `translated_main_fair` NBA rows available=631421; **used=0**. Real-vig `consensus_main` NBA rows available=147886; fair==ask rate after filter=0.000000.
- Box / coach coverage: box player rows=89,048 over 4,146 games, seasons={'2025-26': 26565, '2023-24': 26309, '2024-25': 26231, '2026-27': 9943}, star player-games=23,423. Coach identity = franchise team-coach regime proxy (no head-coach names in local JSON).
- PBP coverage: games parsed=1690 ({'2025-26': 1235, '2026-27': 455}), starter-games=1684, player rows=36,645; seasons/dates={'2025-26': ['2025-10-21', '2026-04-12', 1235], '2026-27': ['2026-10-20', '2026-12-25', 455]}. PBP exact Q4 star-exit features exist only 2025-26 + 2026-27 (supplementary arm).
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=508, quote rows=2,991,000, unique legs=65,583, quote ET dates=24; results finalized binary=30,425; settled NBA Dec tickers=13,539, settled ET dates=17; paired entry tickers=13,400; matched box rows=13,398, DNP excluded=0, unmatched box=2; featured rows=13,398, tickers=13,398, main-line rows=5,062, alt-line rows=8,336, ET dates=16 (2026-12-03..2026-12-23), games=104.
- ET slate-date audit: quote ET date vs box ET date mismatches=0; no UTC[:10] slicing on box/quote timestamps. F3 NBA player-prop live rows in quote_time_log=0 (all pregame T-60 proxy).
- Read-only DB audit (`data/odds_hist.db?mode=ro`): {"nba_prop_lines_rows": 480392, "nba_events": 1298, "nba_books": 13, "date_range": ["2023-10-24T23:30:00Z", "2026-04-12T22:10:00Z"], "access": "read_only_uri_mode_ro"}; historical panel uses the derived real-vig `consensus_main` close from `fs_nba_base.parquet`. `slq037_pools.parquet` NBA prop rows=169414, consensus_main rows=146292, historical alt-line rows=0 (alt lines exist only 2026-27-Dec).

## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered gid+ET-date B=2000)
| fold | cell | model | n | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|
| F1 | STAR_UNDER_MAIN_35_70 | M_BASE | 9979 | 0.00062 | 0.00127 | [0.0000, 0.0026] | [0.0000, 0.0026] | 0.9795 |
| F1 | STAR_UNDER_MAIN_35_70 | M_PULL | 9979 | 0.00220 | 0.00467 | [0.0018, 0.0084] | [0.0013, 0.0093] | 1.0000 |
| F1 | STAR_UNDER_MAIN_35_70 | M_INTERACT | 9979 | 0.00441 | 0.00949 | [0.0054, 0.0140] | [0.0048, 0.0165] | 1.0000 |
| F1 | STAR_UNDER_MAIN_35_70 | M_CREATIVE | 9979 | 0.00452 | 0.00973 | [0.0055, 0.0145] | [0.0048, 0.0166] | 1.0000 |
| F1 | STAR_NO_HIGH_65_90 | M_BASE | 318 | -0.00162 | -0.00370 | [-0.0098, 0.0020] | [-0.0089, 0.0016] | 0.1084 |
| F1 | STAR_NO_HIGH_65_90 | M_PULL | 318 | 0.00011 | -0.00003 | [-0.0106, 0.0119] | [-0.0114, 0.0141] | 0.4813 |
| F1 | STAR_NO_HIGH_65_90 | M_INTERACT | 318 | 0.00042 | 0.00062 | [-0.0138, 0.0168] | [-0.0157, 0.0211] | 0.5167 |
| F1 | STAR_NO_HIGH_65_90 | M_CREATIVE | 318 | 0.00009 | -0.00008 | [-0.0143, 0.0162] | [-0.0174, 0.0196] | 0.4758 |
| F2 | STAR_UNDER_MAIN_35_70 | M_BASE | 9383 | 0.00040 | 0.00079 | [-0.0003, 0.0019] | [-0.0002, 0.0018] | 0.9400 |
| F2 | STAR_UNDER_MAIN_35_70 | M_PULL | 9383 | 0.00067 | 0.00136 | [0.0001, 0.0026] | [0.0002, 0.0026] | 0.9890 |
| F2 | STAR_UNDER_MAIN_35_70 | M_INTERACT | 9383 | 0.00103 | 0.00208 | [0.0006, 0.0037] | [0.0006, 0.0036] | 0.9970 |
| F2 | STAR_UNDER_MAIN_35_70 | M_CREATIVE | 9383 | 0.00101 | 0.00204 | [0.0005, 0.0036] | [0.0005, 0.0036] | 0.9975 |
| F2 | STAR_NO_HIGH_65_90 | M_BASE | 342 | -0.00004 | 0.00035 | [-0.0052, 0.0058] | [-0.0053, 0.0081] | 0.5412 |
| F2 | STAR_NO_HIGH_65_90 | M_PULL | 342 | -0.00044 | -0.00055 | [-0.0065, 0.0063] | [-0.0074, 0.0075] | 0.4293 |
| F2 | STAR_NO_HIGH_65_90 | M_INTERACT | 342 | -0.00017 | 0.00002 | [-0.0073, 0.0078] | [-0.0079, 0.0092] | 0.5052 |
| F2 | STAR_NO_HIGH_65_90 | M_CREATIVE | 342 | -0.00016 | 0.00002 | [-0.0069, 0.0072] | [-0.0078, 0.0090] | 0.5022 |

### t2735u creative candidate features (incremental over BASE+PULL, F1/F2)
| fold | cell | candidate | n | dBrier | dLogLoss | p_cons_LL |
|---|---|---|---|---|---|---|
| F2 | STAR_NO_HIGH_65_90 | min_mean_x_pull | 342 | -0.00069 | -0.00108 | 0.3853 |
| F1 | STAR_NO_HIGH_65_90 | dog_x_pull | 318 | -0.00037 | -0.00104 | 0.4263 |
| F1 | STAR_NO_HIGH_65_90 | coach_pull_x_dog | 318 | -0.00037 | -0.00104 | 0.4028 |
| F1 | STAR_NO_HIGH_65_90 | fav_x_pull | 318 | -0.00034 | -0.00096 | 0.4208 |
| F1 | STAR_NO_HIGH_65_90 | coach_pull_x_fav | 318 | -0.00034 | -0.00096 | 0.4213 |
| F2 | STAR_NO_HIGH_65_90 | pct_min24_x_pull | 342 | -0.00053 | -0.00072 | 0.4158 |
| F2 | STAR_NO_HIGH_65_90 | coach_pull_x_pace | 342 | -0.00047 | -0.00060 | 0.4043 |
| F2 | STAR_NO_HIGH_65_90 | coach_pull_x_opp_pace | 342 | -0.00047 | -0.00060 | 0.4253 |
| F2 | STAR_NO_HIGH_65_90 | fav_x_pull | 342 | -0.00046 | -0.00058 | 0.4363 |
| F2 | STAR_NO_HIGH_65_90 | coach_pull_x_fav | 342 | -0.00046 | -0.00058 | 0.4358 |
| F2 | STAR_NO_HIGH_65_90 | dog_x_pull | 342 | -0.00045 | -0.00055 | 0.4393 |
| F2 | STAR_NO_HIGH_65_90 | coach_pull_x_dog | 342 | -0.00045 | -0.00055 | 0.4383 |
| F2 | STAR_NO_HIGH_65_90 | coach_pull_x_age30 | 342 | -0.00044 | -0.00055 | 0.4328 |
| F2 | STAR_NO_HIGH_65_90 | coach_pull_margin_minus_spread | 342 | -0.00044 | -0.00054 | 0.4233 |
| F2 | STAR_NO_HIGH_65_90 | coach_pull_x_rotation | 342 | -0.00044 | -0.00054 | 0.4363 |
| F1 | STAR_NO_HIGH_65_90 | garbage_pull_index | 318 | -0.00012 | -0.00053 | 0.4718 |
| F1 | STAR_NO_HIGH_65_90 | b2b_x_pull | 318 | -0.00012 | -0.00052 | 0.4723 |
| F2 | STAR_NO_HIGH_65_90 | pull_x_abs_ge85 | 342 | -0.00038 | -0.00040 | 0.4438 |

## F3 Dec-2026 Real Kalshi (pregame T-60 real asks/mids, ET dates)
| cell | model | n | dates | hit | mean_ask | dBrier_vs_mid | dLL_vs_mid | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|---|---|
| STAR_UNDER_MAIN_35_70 | M_BASE | 432 | 16 | 0.620 | 0.628 | 0.00002 | 0.00045 | [-0.0064, 0.0077] | [-0.0109, 0.0098] | 0.5462 |
| STAR_UNDER_MAIN_35_70 | M_PULL | 432 | 16 | 0.620 | 0.628 | -0.00039 | -0.00043 | [-0.0070, 0.0061] | [-0.0108, 0.0085] | 0.4618 |
| STAR_UNDER_MAIN_35_70 | M_INTERACT | 432 | 16 | 0.620 | 0.628 | 0.00181 | 0.00463 | [-0.0060, 0.0146] | [-0.0105, 0.0193] | 0.8111 |
| STAR_UNDER_MAIN_35_70 | M_CREATIVE | 432 | 16 | 0.620 | 0.628 | 0.00294 | 0.00749 | [-0.0058, 0.0199] | [-0.0118, 0.0272] | 0.8756 |
| STAR_UNDER_MAIN_35_70 | M_PBP_SUPP | 432 | 16 | 0.620 | 0.628 | 0.00334 | 0.00772 | [-0.0005, 0.0168] | [-0.0015, 0.0194] | 0.9670 |
| STAR_NO_HIGH_65_90 | M_BASE | 1444 | 16 | 0.836 | 0.842 | 0.00003 | 0.00002 | [-0.0026, 0.0026] | [-0.0024, 0.0018] | 0.5047 |
| STAR_NO_HIGH_65_90 | M_PULL | 1444 | 16 | 0.836 | 0.842 | -0.00001 | -0.00015 | [-0.0027, 0.0024] | [-0.0023, 0.0015] | 0.4683 |
| STAR_NO_HIGH_65_90 | M_INTERACT | 1444 | 16 | 0.836 | 0.842 | 0.00060 | 0.00187 | [-0.0014, 0.0051] | [-0.0009, 0.0040] | 0.9180 |
| STAR_NO_HIGH_65_90 | M_CREATIVE | 1444 | 16 | 0.836 | 0.842 | 0.00094 | 0.00331 | [-0.0008, 0.0078] | [0.0006, 0.0060] | 0.9895 |
| STAR_NO_HIGH_65_90 | M_PBP_SUPP | 1444 | 16 | 0.836 | 0.842 | 0.00023 | 0.00093 | [-0.0033, 0.0051] | [-0.0023, 0.0048] | 0.6867 |
| STAR_NO_HIGH_65_90_ANY | M_BASE | 2616 | 16 | 0.806 | 0.806 | 0.00073 | 0.00185 | [-0.0007, 0.0042] | [-0.0001, 0.0039] | 0.9670 |
| STAR_NO_HIGH_65_90_ANY | M_PULL | 2616 | 16 | 0.806 | 0.806 | 0.00061 | 0.00147 | [-0.0010, 0.0039] | [-0.0003, 0.0036] | 0.9550 |
| STAR_NO_HIGH_65_90_ANY | M_INTERACT | 2616 | 16 | 0.806 | 0.806 | 0.00116 | 0.00328 | [0.0002, 0.0065] | [0.0006, 0.0062] | 0.9915 |
| STAR_NO_HIGH_65_90_ANY | M_CREATIVE | 2616 | 16 | 0.806 | 0.806 | 0.00145 | 0.00449 | [0.0004, 0.0086] | [0.0017, 0.0087] | 1.0000 |
| STAR_NO_HIGH_65_90_ANY | M_PBP_SUPP | 2616 | 16 | 0.806 | 0.806 | 0.00118 | 0.00313 | [-0.0003, 0.0068] | [0.0001, 0.0068] | 0.9800 |
| STAR_NO_MAIN_65_90 | M_BASE | 1172 | 16 | 0.769 | 0.762 | 0.00160 | 0.00410 | [0.0007, 0.0077] | [0.0015, 0.0073] | 1.0000 |
| STAR_NO_MAIN_65_90 | M_PULL | 1172 | 16 | 0.769 | 0.762 | 0.00136 | 0.00346 | [0.0000, 0.0067] | [0.0012, 0.0068] | 1.0000 |
| STAR_NO_MAIN_65_90 | M_INTERACT | 1172 | 16 | 0.769 | 0.762 | 0.00186 | 0.00502 | [0.0003, 0.0101] | [0.0009, 0.0104] | 0.9960 |
| STAR_NO_MAIN_65_90 | M_CREATIVE | 1172 | 16 | 0.769 | 0.762 | 0.00208 | 0.00595 | [-0.0003, 0.0131] | [0.0005, 0.0136] | 0.9880 |
| STAR_NO_MAIN_65_90 | M_PBP_SUPP | 1172 | 16 | 0.769 | 0.762 | 0.00234 | 0.00585 | [0.0018, 0.0097] | [0.0013, 0.0112] | 0.9975 |

### F3 real-ask taker ROI arms (pregame T-60 real Kalshi NO ask + exact ceil fee)
| cell | arm | n | dates | hit | ROI | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|
| STAR_NO_HIGH_65_90 | M_INTERACT|HIGH_PULL_FAV_EDGE02 | 13 | 2 | 0.923 | 7.62% | [-41.86%, 16.69%] | [6.90%, 16.28%] |
| STAR_NO_HIGH_65_90_ANY | M_INTERACT|HIGH_PULL_FAV_EDGE02 | 40 | 7 | 0.825 | 4.96% | [-7.15%, 32.77%] | [-7.05%, 35.02%] |
| STAR_NO_HIGH_65_90_ANY | M_CREATIVE|HIGH_PULL_DOG_EDGE02 | 121 | 10 | 0.818 | 4.68% | [-5.34%, 14.28%] | [-3.83%, 16.11%] |
| STAR_NO_MAIN_65_90 | M_CREATIVE|HIGH_PULL_DOG_EDGE02 | 83 | 10 | 0.783 | 4.22% | [-7.14%, 16.32%] | [-9.11%, 19.20%] |
| STAR_NO_HIGH_65_90 | M_INTERACT|HIGH_PULL_EDGE02 | 36 | 7 | 0.861 | 3.89% | [-14.16%, 16.66%] | [-11.59%, 17.98%] |
| STAR_NO_HIGH_65_90 | M_INTERACT|HIGH_PULL_SPREAD_GE85_EDGE02 | 36 | 7 | 0.861 | 3.89% | [-13.57%, 17.27%] | [-11.61%, 18.18%] |
| STAR_NO_HIGH_65_90 | M_INTERACT|HIGH_PULL_SPREAD_GE105_EDGE02 | 36 | 7 | 0.861 | 3.89% | [-14.11%, 16.82%] | [-12.08%, 18.17%] |
| STAR_NO_HIGH_65_90 | M_INTERACT|HIGH_PULL_SPREAD_GE125_EDGE02 | 36 | 7 | 0.861 | 3.89% | [-13.80%, 17.08%] | [-12.03%, 18.26%] |
| STAR_NO_HIGH_65_90 | M_CREATIVE|HIGH_PULL_DOG_EDGE02 | 48 | 7 | 0.854 | 3.40% | [-9.76%, 14.14%] | [-6.74%, 14.04%] |
| STAR_UNDER_MAIN_35_70 | M_INTERACT|HIGH_PULL_DOG_EDGE02 | 28 | 8 | 0.643 | 2.86% | [-33.20%, 35.50%] | [-25.63%, 44.93%] |
| STAR_UNDER_MAIN_35_70 | M_CREATIVE|HIGH_PULL_DOG_EDGE02 | 46 | 9 | 0.652 | 2.42% | [-19.40%, 25.38%] | [-20.45%, 27.39%] |
| STAR_NO_MAIN_65_90 | M_INTERACT|HIGH_PULL_FAV_EDGE02 | 26 | 7 | 0.769 | 2.35% | [-18.29%, 34.30%] | [-17.77%, 36.59%] |
| STAR_NO_HIGH_65_90_ANY | M_INTERACT|HIGH_PULL_EDGE02 | 105 | 12 | 0.790 | 2.04% | [-7.23%, 12.39%] | [-8.56%, 15.26%] |
| STAR_NO_HIGH_65_90_ANY | M_INTERACT|HIGH_PULL_SPREAD_GE85_EDGE02 | 105 | 12 | 0.790 | 2.04% | [-7.27%, 13.30%] | [-8.80%, 14.59%] |
| STAR_NO_HIGH_65_90_ANY | M_INTERACT|HIGH_PULL_SPREAD_GE105_EDGE02 | 105 | 12 | 0.790 | 2.04% | [-7.11%, 13.84%] | [-8.42%, 15.20%] |
| STAR_NO_HIGH_65_90_ANY | M_INTERACT|HIGH_PULL_SPREAD_GE125_EDGE02 | 105 | 12 | 0.790 | 2.04% | [-6.78%, 12.89%] | [-8.55%, 14.75%] |

## Maker Fill-Conditional Diagnostic (CoS-064 Guardrail 3)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: shadow rows=5,536, NBA rows=5,536, matched F3 overlap rows=2,769, shadow ET dates=9 (<15 => diagnostic only).
| cell | n | dates | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | ROI_fill | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|---|---|
| STAR_UNDER_MAIN_35_70 | 129 | 8 | 17 | 0.132 | 0.597 | 0.529 | -0.0675 | -12.54% | [-49.69%, 37.18%] | [-54.02%, 12.50%] |
| STAR_NO_HIGH_65_90 | 160 | 9 | 7 | 0.044 | 0.863 | 0.714 | -0.1482 | -16.81% | [-60.34%, 12.87%] | [-70.25%, 13.27%] |
| STAR_NO_HIGH_65_90_ANY | 315 | 9 | 25 | 0.079 | 0.781 | 0.520 | -0.2610 | -31.40% | [-55.95%, -8.63%] | [-58.44%, -12.11%] |
| ALL_NBA_PROPS | 868 | 9 | 80 | 0.092 | 0.749 | 0.662 | -0.0863 | -4.37% | [-16.71%, 7.73%] | [-15.30%, 2.93%] |

## Pass/Fail Gate
- `EDGE`: False | hist F1 pass=False, F2 pass=False, matched F1/F2 specs=[]; F3 Kalshi-mid score pass=False (0 tests); F3 taker ROI pass=False (0); matched F1/F2/F3 specs=[].
- `DEPLOYABLE_FIX`: False | requires dual-baseline Brier/LL beat on F1/F2 (B1_market_close) & F3 (Kalshi mid) with BH q<=0.05 and clustered CIs <0; both target cells passing=[]; verdict=NO EDGE.
- Verdict note: EDGE requires dual-baseline Brier+LogLoss beat on F1/F2 (vs real-vig B1_market_close) AND F3 (vs Kalshi mid) with BH q<=0.05 and gid/ET-date clustered 95% CIs < 0, plus positive post-fee F3 taker ROI with clustered CI > 0 and q<=0.05. DEPLOYABLE_FIX requires the matched F1/F2/F3 score gate only. No synthetic translated_main_fair rows used.

## Verification & Artifacts
- frozen_evaluator variant=F3_STAR_UNDER_MAIN_AND_HIGH_ALT_M_INTERACT, preds_rows=1876, metrics={"n": 1876, "hit_rate": 0.7862473347547975, "brier": 0.15747947157026151, "log_loss": 0.4893230983544875, "brier_model": 0.15747947157026151, "brier_market": 0.15660051972281452, "brier_skill_vs_market": -0.005612700704970441, "ece_10bin": 0.018776574482348325, "roi_pre_fee": 0.0002814351156427117, "roi_post_fee": -0.01860655437751378, "p_value_roi_post_fee_le0": 0.9230384807596201}; blind_recompute result=PROMOTE_OK; temp prediction dumps deleted.
- Guardrails: translated_main_fair rows used=0; real-vig consensus_main hist + real Kalshi asks F3; spread<=0.05; exact ceil taker fee; DNP excluded; ET slate_date joins; Nov 28-29 excluded; strictly prior-game coach features (zero same-game PBP leakage); maker sim run on shadow_sim; read-only odds_hist; no SQLite writes; no live wiring/API/secrets/bets/git push.
- Artifacts: `fbq615_pregame_coach_pull_star_under.py`, `fbq615_pregame_coach_pull_star_under.json`, `fbq615_pregame_coach_pull_star_under.md`, `fbq615_pregame_coach_pull_star_under_preds.parquet`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
- Runtime: 34.0s.
