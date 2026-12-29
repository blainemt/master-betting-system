# FBQ-590: Live In-Game NBA Q3-End Blowout Margin (>=16..>=22 pts) x Coach-Specific Garbage-Time Pull Rate -> Live Q4 Star-UNDER & Bench-OVER (35-70c)

- Study: `FBQ590` | generated: 2026-12-25T21:54:11Z | seed: 5902026 | B=2000 gid/ET-date clustered bootstrap
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests: 179 | BH q<=0.05: 15 | Holm<=0.05: 0 | coverage gate=True

## Strongest Counterargument
No real in-game NBA player-prop quotes exist locally (`quote_time_log` is 100% pregame, `live_game/capture` has game states only), so the requested Q3-end live entry cannot be priced against a true live ask. Historical F1/F2 compare a Q3-state model against pregame closing prop lines, which overstates tradability because pregame asks predate the Q3 state. The pregame market already prices pregame blowout risk; any residual may be small, eaten by fees/spread, and may not survive game/date clustered bootstrap and BH/Holm multiplicity. Coach identities are not in local JSON, so the coach pull rate is a team-coach regime proxy.

## Data, Structural Gaps & Guardrails
- Historical F1/F2 panel (`fs_nba_base.parquet`, real-vig consensus_main only): rows=73,146 (raw 73,943, Nov 28-29 excluded 797), seasons={'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}, games=1,284, Q3-margin match=1.0000, star-UNDER 35-70 rows=28,784, bench-OVER 35-70 rows=21,415.
- Banned synthetic rows: `translated_main_fair` NBA rows available=631,421; **used=0**. Real-vig `consensus_main` rows available=147,886; fair==ask rate after filter=0.000000.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): quote files=504, quote rows=2,984,314, unique legs=65,572, quote ET dates=24; results finalized binary=30,425; settled NBA Dec tickers=13,539, settled ET dates=17; paired entry tickers=13,400; matched box rows=13,398, DNP excluded=0, unmatched box=2; featured rows=13,398, tickers=13,398, main-line rows=5,062, ET dates=16 (2026-12-03..2026-12-23), games=104, Q3-margin match=1.000.
- ET slate-date audit: quote ET date vs box ET date mismatches=0; quote ET date vs PBP ET date mismatches=0; no UTC[:10] slicing on box/quote timestamps.
- **Structural live-quote gap:** `quote_time_log` NBA player-prop rows are 100% pregame (`minutes_to_tip>0`); zero live in-game NBA player-prop quotes exist locally. Live capture has scores only. F3 real Kalshi asks/mids are T-60m pregame proxy quotes; all F3 trigger ROI results are labeled pregame-ask proxies, never live-ask certification.
- **PBP/box coverage:** PBP parsed games=1688 ({'2025-26': 1237, '2026-27': 451}), Q3 score games=1688, starter games=853, player rows=34,738. Player-level Q3 stats/Q4 minutes exist only 2025-26 + 2026-27; 2023-24/2024-25 have team Q3 margin via `pbp_team.pkl` but no PBP player logs. No head-coach names exist in local JSON; coach pull rate is a team-coach regime proxy estimated only from training-season starters in |Q3 margin|>=16..22.

## Q3-End Blowout x Team-Coach Pull Mechanism (PBP 2025-26)
- **role_star by |Q3 margin| bucket (2025-26 PBP):**
| margin_bucket | n | q4_min | q3_pts | remaining_pts | total_pts |
|---|---|---|---|---|---|
| 0-8 | 1136 | 8.15 | 14.31 | 4.91 | 19.22 |
| 9-15 | 517 | 7.49 | 14.40 | 4.55 | 18.95 |
| 16-17 | 109 | 6.39 | 14.91 | 4.18 | 19.09 |
| 18-19 | 136 | 5.65 | 14.09 | 3.35 | 17.44 |
| 20-21 | 96 | 6.04 | 14.88 | 3.39 | 18.27 |
| 22+ | 303 | 2.91 | 14.42 | 1.91 | 16.33 |
- High-pull vs low-pull team-coach regime at |Q3 margin|>=16: q4_min: n_high=368, n_low=308, delta=-1.85 CI=[-2.68, -1.02]; remaining_pts: n_high=368, n_low=308, delta=-1.33 CI=[-1.90, -0.77]; actual: n_high=368, n_low=308, delta=-1.85 CI=[-3.08, -0.60]
- **role_bench_rot by |Q3 margin| bucket (2025-26 PBP):**
| margin_bucket | n | q4_min | q3_pts | remaining_pts | total_pts |
|---|---|---|---|---|---|
| 0-8 | 964 | 5.40 | 6.43 | 2.25 | 8.68 |
| 9-15 | 429 | 5.36 | 6.80 | 2.37 | 9.17 |
| 16-17 | 108 | 5.64 | 6.63 | 2.57 | 9.21 |
| 18-19 | 113 | 5.21 | 7.03 | 2.09 | 9.11 |
| 20-21 | 80 | 5.16 | 7.66 | 2.62 | 10.28 |
| 22+ | 279 | 5.22 | 6.93 | 2.36 | 9.29 |
- High-pull vs low-pull team-coach regime at |Q3 margin|>=16: q4_min: n_high=306, n_low=292, delta=-0.02 CI=[-0.61, 0.59]; remaining_pts: n_high=306, n_low=292, delta=-0.08 CI=[-0.56, 0.39]; actual: n_high=306, n_low=292, delta=-0.11 CI=[-1.08, 0.83]

## Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main, clustered gid+ET-date B=2000)
| fold | cell | model | n | dBrier | dLogLoss | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|
| F1 | STAR_UNDER_ALL | M_Q3 | 9979 | -0.00182 | -0.00381 | [-0.0073, -0.0004] | [-0.0072, -0.0004] | 0.0150 |
| F1 | STAR_UNDER_ALL | M_CORE | 9979 | -0.00108 | -0.00224 | [-0.0060, 0.0017] | [-0.0059, 0.0016] | 0.1269 |
| F1 | STAR_UNDER_ALL | M_CREATIVE | 9979 | -0.00118 | -0.00251 | [-0.0067, 0.0014] | [-0.0063, 0.0012] | 0.1194 |
| F1 | STAR_UNDER_PTS | M_Q3 | 2545 | -0.00254 | -0.00499 | [-0.0123, 0.0017] | [-0.0119, 0.0025] | 0.0845 |
| F1 | STAR_UNDER_PTS | M_CORE | 2545 | -0.00152 | -0.00281 | [-0.0102, 0.0044] | [-0.0107, 0.0054] | 0.2389 |
| F1 | STAR_UNDER_PTS | M_CREATIVE | 2545 | -0.00214 | -0.00422 | [-0.0122, 0.0034] | [-0.0123, 0.0035] | 0.1594 |
| F1 | BENCH_OVER_ALL | M_Q3 | 7732 | 0.00007 | 0.00016 | [-0.0027, 0.0030] | [-0.0030, 0.0032] | 0.5337 |
| F1 | BENCH_OVER_ALL | M_CORE | 7732 | 0.00056 | 0.00119 | [-0.0020, 0.0045] | [-0.0023, 0.0046] | 0.7571 |
| F1 | BENCH_OVER_ALL | M_CREATIVE | 7732 | 0.00059 | 0.00123 | [-0.0018, 0.0044] | [-0.0021, 0.0046] | 0.7906 |
| F1 | BENCH_OVER_PTS | M_Q3 | 2067 | 0.00047 | 0.00101 | [-0.0048, 0.0066] | [-0.0050, 0.0073] | 0.6422 |
| F1 | BENCH_OVER_PTS | M_CORE | 2067 | 0.00118 | 0.00254 | [-0.0033, 0.0088] | [-0.0037, 0.0088] | 0.7931 |
| F1 | BENCH_OVER_PTS | M_CREATIVE | 2067 | 0.00167 | 0.00380 | [-0.0030, 0.0108] | [-0.0033, 0.0105] | 0.8686 |
| F2 | STAR_UNDER_ALL | M_Q3 | 9383 | -0.00314 | -0.00652 | [-0.0100, -0.0031] | [-0.0098, -0.0034] | 0.0005 |
| F2 | STAR_UNDER_ALL | M_CORE | 9383 | -0.00288 | -0.00599 | [-0.0099, -0.0022] | [-0.0096, -0.0024] | 0.0030 |
| F2 | STAR_UNDER_ALL | M_CREATIVE | 9383 | -0.00354 | -0.00746 | [-0.0114, -0.0036] | [-0.0110, -0.0042] | 0.0005 |
| F2 | STAR_UNDER_PTS | M_Q3 | 2390 | -0.00381 | -0.00787 | [-0.0147, -0.0011] | [-0.0141, -0.0016] | 0.0095 |
| F2 | STAR_UNDER_PTS | M_CORE | 2390 | -0.00323 | -0.00672 | [-0.0139, 0.0005] | [-0.0138, 0.0002] | 0.0320 |
| F2 | STAR_UNDER_PTS | M_CREATIVE | 2390 | -0.00493 | -0.01021 | [-0.0176, -0.0029] | [-0.0173, -0.0028] | 0.0035 |
| F2 | BENCH_OVER_ALL | M_Q3 | 7270 | -0.00065 | -0.00129 | [-0.0041, 0.0014] | [-0.0040, 0.0013] | 0.1869 |
| F2 | BENCH_OVER_ALL | M_CORE | 7270 | -0.00035 | -0.00067 | [-0.0034, 0.0020] | [-0.0035, 0.0022] | 0.3248 |
| F2 | BENCH_OVER_ALL | M_CREATIVE | 7270 | -0.00029 | -0.00054 | [-0.0032, 0.0021] | [-0.0032, 0.0022] | 0.3433 |
| F2 | BENCH_OVER_PTS | M_Q3 | 2041 | -0.00136 | -0.00272 | [-0.0080, 0.0024] | [-0.0079, 0.0028] | 0.1639 |
| F2 | BENCH_OVER_PTS | M_CORE | 2041 | -0.00082 | -0.00160 | [-0.0069, 0.0039] | [-0.0071, 0.0039] | 0.2889 |
| F2 | BENCH_OVER_PTS | M_CREATIVE | 2041 | -0.00060 | -0.00116 | [-0.0070, 0.0044] | [-0.0071, 0.0046] | 0.3418 |

### t2735u creative candidate features (incremental over BASE+Q3, F1/F2)
| fold | cell | candidate | n | dBrier | dLogLoss | p_cons_LL |
|---|---|---|---|---|---|---|
| F2 | STAR_UNDER_ALL | garbage_x_pull | 9383 | -0.00390 | -0.00817 | 0.0005 |
| F2 | STAR_UNDER_ALL | margin_surprise | 9383 | -0.00314 | -0.00652 | 0.0005 |
| F2 | STAR_UNDER_ALL | blowout_surprise | 9383 | -0.00314 | -0.00652 | 0.0010 |
| F2 | STAR_UNDER_ALL | pace_x_lead_b16 | 9383 | -0.00314 | -0.00652 | 0.0005 |
| F2 | STAR_UNDER_ALL | lead_b16_x_pull | 9383 | -0.00313 | -0.00651 | 0.0005 |
| F2 | STAR_UNDER_ALL | pct_min24_x_lead_b16 | 9383 | -0.00314 | -0.00651 | 0.0005 |
| F2 | STAR_UNDER_ALL | star_min_sens_x_lead | 9383 | -0.00311 | -0.00646 | 0.0005 |
| F2 | STAR_UNDER_ALL | abs_b18_x_highpull | 9383 | -0.00301 | -0.00625 | 0.0015 |
| F1 | STAR_UNDER_ALL | garbage_x_pull | 9979 | -0.00214 | -0.00445 | 0.0065 |
| F1 | STAR_UNDER_ALL | lead_b16_x_pull | 9979 | -0.00184 | -0.00385 | 0.0165 |
| F1 | STAR_UNDER_ALL | abs_b18_x_highpull | 9979 | -0.00185 | -0.00385 | 0.0155 |
| F1 | STAR_UNDER_ALL | margin_surprise | 9979 | -0.00182 | -0.00381 | 0.0175 |
| F1 | STAR_UNDER_ALL | blowout_surprise | 9979 | -0.00182 | -0.00381 | 0.0105 |
| F1 | STAR_UNDER_ALL | pct_min24_x_lead_b16 | 9979 | -0.00178 | -0.00371 | 0.0140 |

## F3 Dec-2026 Real Kalshi (pregame T-60 ask proxy; no live in-game prop quotes locally)
| cell | model | n | dates | hit | mean_ask | dBrier_vs_mid | dLL_vs_mid | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|---|---|---|
| STAR_UNDER_ALL | M_Q3 | 494 | 16 | 0.619 | 0.622 | -0.00687 | -0.01530 | [-0.0315, -0.0005] | [-0.0290, -0.0017] | 0.0220 |
| STAR_UNDER_ALL | M_CORE | 494 | 16 | 0.619 | 0.622 | -0.00574 | -0.01275 | [-0.0288, 0.0020] | [-0.0251, 0.0015] | 0.0460 |
| STAR_UNDER_ALL | M_CREATIVE | 494 | 16 | 0.619 | 0.622 | 0.00008 | -0.00044 | [-0.0165, 0.0178] | [-0.0127, 0.0147] | 0.4673 |
| STAR_UNDER_PTS | M_Q3 | 164 | 15 | 0.640 | 0.630 | -0.00718 | -0.01469 | [-0.0490, 0.0166] | [-0.0390, 0.0214] | 0.1824 |
| STAR_UNDER_PTS | M_CORE | 164 | 15 | 0.640 | 0.630 | -0.00619 | -0.01152 | [-0.0466, 0.0226] | [-0.0407, 0.0288] | 0.2519 |
| STAR_UNDER_PTS | M_CREATIVE | 164 | 15 | 0.640 | 0.630 | -0.00070 | -0.00127 | [-0.0343, 0.0298] | [-0.0261, 0.0305] | 0.4898 |
| BENCH_OVER_ALL | M_Q3 | 254 | 15 | 0.520 | 0.528 | 0.00309 | 0.00681 | [-0.0080, 0.0216] | [-0.0090, 0.0204] | 0.8241 |
| BENCH_OVER_ALL | M_CORE | 254 | 15 | 0.520 | 0.528 | 0.00431 | 0.00951 | [-0.0041, 0.0233] | [-0.0051, 0.0234] | 0.9130 |
| BENCH_OVER_ALL | M_CREATIVE | 254 | 15 | 0.520 | 0.528 | 0.00559 | 0.01212 | [-0.0035, 0.0283] | [-0.0040, 0.0299] | 0.9415 |
| BENCH_OVER_PTS | M_Q3 | 75 | 14 | 0.480 | 0.503 | 0.00082 | 0.00368 | [-0.0315, 0.0412] | [-0.0368, 0.0372] | 0.5987 |
| BENCH_OVER_PTS | M_CORE | 75 | 14 | 0.480 | 0.503 | 0.00145 | 0.00544 | [-0.0303, 0.0432] | [-0.0386, 0.0432] | 0.6222 |
| BENCH_OVER_PTS | M_CREATIVE | 75 | 14 | 0.480 | 0.503 | 0.00531 | 0.01340 | [-0.0292, 0.0599] | [-0.0424, 0.0694] | 0.7251 |

### F3 trigger / model-edge taker ROI arms (pregame T-60 real ask + exact ceil fee)
| cell | arm | n | dates | hit | ROI | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|
| STAR_UNDER_ALL | M_CREATIVE|ALL_EDGE02 | 50 | 9 | 0.880 | 38.98% | [23.82%, 54.37%] | [23.23%, 54.35%] |
| STAR_UNDER_ALL | M_CORE|ALL_EDGE02 | 102 | 13 | 0.804 | 23.94% | [8.86%, 38.42%] | [7.56%, 33.36%] |
| STAR_UNDER_PTS | M_CREATIVE|ALL_EDGE02 | 33 | 10 | 0.788 | 20.37% | [-1.53%, 43.37%] | [0.20%, 36.70%] |
| BENCH_OVER_ALL | M_CORE|ABS_B20_HIGHPULL | 27 | 4 | 0.593 | 14.37% | [-32.02%, 60.12%] | [-30.68%, 65.29%] |
| BENCH_OVER_ALL | M_CREATIVE|ABS_B20_HIGHPULL | 27 | 4 | 0.593 | 14.37% | [-30.94%, 59.84%] | [-30.68%, 65.29%] |
| BENCH_OVER_ALL | M_CORE|ABS_B22_HIGHPULL | 20 | 4 | 0.550 | 9.02% | [-48.10%, 70.87%] | [-69.33%, 74.76%] |
| BENCH_OVER_ALL | M_CREATIVE|ABS_B22_HIGHPULL | 20 | 4 | 0.550 | 9.02% | [-52.66%, 76.31%] | [-69.33%, 74.76%] |
| STAR_UNDER_PTS | M_CORE|ALL_EDGE02 | 55 | 11 | 0.709 | 8.51% | [-9.98%, 29.22%] | [-14.03%, 28.48%] |
| BENCH_OVER_PTS | M_CORE|ABS_B16 | 26 | 8 | 0.538 | 1.30% | [-35.77%, 38.36%] | [-49.80%, 35.35%] |
| BENCH_OVER_PTS | M_CREATIVE|ABS_B16 | 26 | 8 | 0.538 | 1.30% | [-33.29%, 37.65%] | [-52.21%, 36.30%] |
| BENCH_OVER_ALL | M_CORE|ABS_B18_HIGHPULL | 37 | 7 | 0.514 | 1.17% | [-37.15%, 42.13%] | [-43.78%, 41.41%] |
| BENCH_OVER_ALL | M_CREATIVE|ABS_B18_HIGHPULL | 37 | 7 | 0.514 | 1.17% | [-35.21%, 39.83%] | [-45.39%, 45.61%] |
| BENCH_OVER_ALL | M_CORE|ABS_B16 | 84 | 9 | 0.536 | -2.26% | [-25.93%, 25.74%] | [-37.27%, 29.01%] |
| BENCH_OVER_ALL | M_CREATIVE|ABS_B16 | 84 | 9 | 0.536 | -2.26% | [-26.21%, 25.58%] | [-37.30%, 30.10%] |

## Maker Fill-Conditional Diagnostic (CoS-064 Guardrail 3)
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: shadow rows=5,536, NBA rows=5,536, matched F3 overlap rows=5,536, shadow ET dates=9 (<15 => diagnostic only).
| cell | n | dates | n_fill | fill_rate | y_all | y_fill | adverse_vs_all | ROI_fill | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|---|---|
| STAR_UNDER_MAIN_35_70 | 160 | 8 | 24 | 0.150 | 0.588 | 0.625 | 0.0375 | 5.34% | [-23.40%, 50.82%] | [-14.63%, 29.87%] |
| BENCH_OVER_MAIN_35_70 | 62 | 8 | 21 | 0.339 | 0.484 | 0.238 | -0.2458 | -47.26% | [-81.28%, -14.20%] | [-83.74%, -5.79%] |
| STAR_UNDER_LEAD_B16 | 54 | 5 | 4 | 0.074 | 0.537 | 0.250 | -0.2870 | -60.32% | [-100.00%, 26.58%] | [-100.00%, 26.58%] |
| BENCH_OVER_ABS_B16 | 70 | 6 | 15 | 0.214 | 0.471 | 0.400 | -0.0714 | -8.54% | [-63.66%, 41.52%] | [-75.49%, 42.86%] |
| ALL_NBA_PROPS_35_70 | 627 | 9 | 114 | 0.182 | 0.547 | 0.482 | -0.0646 | -9.88% | [-31.36%, 10.01%] | [-33.07%, 15.47%] |

## Supplementary PBP Q3-Stat Arm (train 2025-26 only -> F3; not gate-eligible)
| cell | n_train | n_f3 | dBrier_vs_mid | dLL_vs_mid | CI_gid_dLL | CI_date_dLL | p_cons_LL |
|---|---|---|---|---|---|---|---|
| STAR_UNDER_PTS | 2390 | 164 | -0.10788 | -0.26394 | [-0.3466, -0.1786] | [-0.3266, -0.2170] | 0.0005 |
| BENCH_OVER_PTS | 2039 | 75 | -0.07288 | -0.11011 | [-0.3068, 0.1084] | [-0.3152, 0.1040] | 0.1769 |

## Pass/Fail Gate
- `EDGE`: False | hist F1 pass=False, F2 pass=True, matched=False ([]); F3 Kalshi-mid score pass=False (0 tests); F3 taker ROI pass=True (2); live in-game prop quotes available=False.
- `DEPLOYABLE_FIX`: False | requires matched F1&F2 B1 pass AND F3 Kalshi-mid score pass; verdict=NO EDGE.
- Verdict note: EDGE requires live in-game prop ask quotes (absent locally) plus matched F1&F2 OOS Brier+LogLoss improvement vs B1_market_close, F3 Kalshi-mid score pass, and positive F3 real-ask taker ROI (clustered gid/date 95% CI >0, BH q<=0.05). Because no live in-game prop quote exists locally, F3 uses pregame T-60 real Kalshi asks/mids as a labeled proxy, so no live-entry EDGE can be certified. DEPLOYABLE_FIX = matched F1&F2 B1 pass AND F3 Kalshi-mid score pass (Blindspots Pass 178 requires beating both baselines).

## Verification & Artifacts
- frozen_evaluator variant=F3_MAIN_STAR_UNDER_BENCH_OVER_35_70_M_CORE, preds_rows=748, metrics={"n": 748, "hit_rate": 0.5855614973262032, "brier": 0.22321481501001952, "log_loss": 0.6381358478262872, "brier_model": 0.22321481501001952, "brier_market": 0.22554000668449198, "brier_skill_vs_market": 0.01030944225219066, "ece_10bin": 0.04821963873757355, "roi_pre_fee": 0.0033559737478094584, "roi_post_fee": -0.029889589031993735, "p_value_roi_post_fee_le0": 0.8530734632683659}; blind_recompute result=PROMOTE_OK; temp prediction dumps deleted.
- Guardrails: translated_main_fair rows used=0; real-vig consensus_main hist + real Kalshi asks F3; spread<=0.05; exact ceil taker fee; DNP excluded; ET slate_date joins; Nov 28-29 excluded; maker sim run on shadow_sim; no SQLite opened/written; no live wiring/API/secrets/bets/git push.
- Artifacts: `fbq590_live_nba_q3_end_blowout_coach_pull_star_under.py`, `fbq590_live_nba_q3_end_blowout_coach_pull_star_under.json`, `fbq590_live_nba_q3_end_blowout_coach_pull_star_under.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
- Runtime: 33.9s.
