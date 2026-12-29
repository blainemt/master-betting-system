# FBQ-530: MLB Custom Stat (Multi-Season Historical WF): Barrel-Rate x Park-Factor x Wind/Temp x Bullpen 3-Day Fatigue Index -> Alt-Totals & Total Bases

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 full-coverage gate=True | F3 MLB legs=0
- **Gates detail:** hist F1=False F2=True matched_spec=False (1 primary composite spec); alt-tail ECE (diagnostic only) pass=True (n=1); F3 real-ask ROI pass=False (0 MLB legs, MLB offseason)
- **Multiplicity:** formal tests=4 (with p=4); BH<=0.05=2; Holm<=0.05=2; family BH<=0.05=2
- **F3 coverage:** quote_time_log files=492, rows=2,951,200, unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled ET dates=22; MLB legs=0; Nov 28-29 excluded rows=0; real Kalshi asks only (none MLB); no synthetic fair/ask.
- **Guardrails:** translated_main_fair rows used=0 (fs_parlay_legs MLB rows=0); historical market baseline real SBR book closing totals; maker sim not claimed (shadow_sim rows=9989, MLB rows=0, arms matched=0); read-only parquet/JSON; no SQLite opened; no live/API/secrets/git push.

## 1. Data & Fixed Split
- **Read-only inputs:** `research/freebuff_runs/fbq530_work/games_panel.parquet` (SBR closing totals + weather + probable SP), `games_sched.parquet`, `sbr_venues_runs.parquet` (2021-2025 venue runs), `sc_team_bat_*.parquet`, `sc_pitcher_game_*.parquet`, `sc_batter_game_*.parquet` (Baseball Savant Statcast aggregates); Dec-2026 `quote_time_log` + `results.jsonl` (coverage audit only); `fbq404_work/shadow_sim.parquet` (maker audit). No SQLite DB was opened.
- **Seasons / folds:** MLB 2023, 2024, 2025 (2025 odds+statcast window through 2025-08-16 as present in local SBR cache). F1: train 2023 -> test 2024; F2: train 2023+2024 -> test 2025; strict chronological, zero game_pk overlap. Push games (integer closing line, total == line) excluded from scoring: 216.
- **Modeling rows:** {"2023": 2383, "2024": 2382, "2025": 1690}; statcast game coverage by season: {"2023": 2430, "2024": 2429, "2025": 1850}; odds coverage by season: {"2023": 2383, "2024": 2382, "2025": 1690}.
- **Batter TB/HR rungs note:** local Statcast batter-game table has 134,600 batter-game rows (TB/HR outcomes), but NO local read-only source has historical batter-prop market prices or Dec-2026 MLB Kalshi legs (quote_time_log parquets and results.jsonl MLB legs=0, fs_parlay_legs MLB rows=0). Formal scoring is therefore game-total alt rungs vs real-vig book closing lines; no batter-prop ROI claim is possible.

## 2. Pre-Registered Model & 4-Test Battery
- **B1_market_close baseline:** constant symmetric Student-t residual centered at the SBR consensus closing total (`mu=0`, fitted sigma/df on training fold), matching the repo closing-line baseline convention.
- **Primary BARREL_PARK_WIND_BPEN_SHIFT_T model:** `total_runs = close_line + beta * I + t(sigma, df)` where `I` is the equal-weight composite of 4 standardized causal domains: (a) offense Barrel%15 + HardHit%15 (both teams; shrunk to 8%/40% priors, strictly prior dates), (b) park factor (prior seasons only, shrunk venue runs), (c) weather temp_dev + wind_out_mph (dome neutral), (d) opposing bullpen 3-day relief pitch load (both teams, calendar days d-3..d-1). Scaler fitted on training fold only.
- **Alt-rung grid:** 8 rungs per game at `floor(close_line)+0.5+delta`, `delta in {-3,-2,-1,0,1,2,3,4}`; `y=1[total_runs > rung]`; 2023: 2,430 games, 2024: 2,429, 2025: 1,850 statcast; odds rows as above.
- **4 pre-registered formal tests:** F1 joint Brier+LogLoss IUT, F2 joint Brier+LogLoss IUT, pooled F1+F2 alt-tail ECE `delta>=+2 alt-OVER`, pooled alt-tail ECE `delta<=-2 alt-UNDER`. BH/Holm across all 4; B=2000 game- and ET-date-clustered bootstrap.

## 3. Final Model Parameters (per fold, fit on training seasons only)
| fold | n_train | n_test | B1_sigma | B1_df | beta | sigma | df |
|---|---|---|---|---|---|---|---|
| F1 | 2313 | 2299 | 4.051 | 7.58 | -0.0257 | 4.356 | 20.78 |
| F2 | 4612 | 1627 | 3.930 | 7.56 | -0.0339 | 4.175 | 15.88 |

## 4. Historical OOS Results vs B1_market_close (F1/F2)
| fold | n_rows | dBrier | CI_Brier_gid | CI_Brier_date | dLogLoss | CI_LL_gid | CI_LL_date | p_joint | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| F1 | 18392 | -0.00008 | [-0.00021, 0.00004] | [-0.00021, 0.00005] | -0.00024 | [-0.00059, 0.00009] | [-0.00058, 0.00007] | 0.1979 | 0.2639 |
| F2 | 13016 | -0.00028 | [-0.00043, -0.00013] | [-0.00041, -0.00015] | -0.00070 | [-0.00108, -0.00034] | [-0.00105, -0.00037] | 0.0020 | 0.0080 |

## 5. Alt-Tail ECE Tests (F1+F2 pooled OOS, diagnostic only)
| cell | n | ECE_model | ECE_B1 | dECE | CI_gid | CI_date | p | q_BH |
|---|---|---|---|---|---|---|---|---|
| delta>=+2 alt-OVER | 11778 | 0.01574 | 0.02302 | -0.00728 | [-0.00735, -0.00404] | [-0.00743, -0.00370] | 0.0080 | 0.0160 |
| delta<=-2 alt-UNDER | 7852 | 0.01083 | 0.01087 | -0.00004 | [-0.00744, 0.00442] | [-0.00746, 0.00433] | 0.9315 | 0.9315 |

## 6. Creative t2735u Candidate Sweep (diagnostic, excluded from 4-test battery)
- Candidates tested: 22; pass both F1 & F2 (p_joint<0.05, dBrier<0 & dLL<0): 0.
| candidate | F1_beta | F1_dBrier | F1_p | F2_beta | F2_dBrier | F2_p | pass_both |
|---|---|---|---|---|---|---|---|
| barrel15_home | 0.1220 | 0.00009 | 0.6067 | 0.0516 | -0.00029 | 0.0100 | False |
| barrel15_away | 0.0277 | -0.00012 | 0.0470 | 0.0831 | -0.00012 | 0.4028 | False |
| hardhit15_home | 0.1038 | -0.00003 | 0.7736 | 0.0771 | -0.00017 | 0.2629 | False |
| hardhit15_away | 0.0891 | -0.00009 | 0.4308 | 0.0691 | -0.00023 | 0.0950 | False |
| barrel10_both | 0.0202 | -0.00008 | 0.1709 | 0.0380 | -0.00028 | 0.0020 | False |
| tb_pa15_both | 0.0250 | -0.00010 | 0.0980 | 0.0723 | -0.00039 | 0.0050 | False |
| pitch_pa15_both | -0.1523 | 0.00009 | 0.8296 | -0.0597 | -0.00012 | 0.3178 | False |
| hr_pa15_both | 0.0415 | -0.00010 | 0.1559 | 0.0726 | -0.00047 | 0.0030 | False |
| park_factor | -0.0441 | -0.00018 | 0.0250 | -0.1321 | -0.00038 | 0.0630 | False |
| temp_dev | 0.0746 | -0.00020 | 0.0900 | 0.0815 | -0.00023 | 0.1219 | False |
| wind_out_mph | 0.0175 | -0.00008 | 0.2029 | 0.0155 | -0.00027 | 0.0010 | False |
| weather_comp | 0.0513 | -0.00011 | 0.1929 | 0.0524 | -0.00031 | 0.0050 | False |
| bpen3_home | -0.1263 | -0.00002 | 0.9065 | -0.0779 | -0.00031 | 0.0200 | False |
| bpen3_away | -0.1287 | 0.00020 | 0.2889 | -0.0051 | -0.00025 | 0.0010 | False |
| bpen3_both | -0.1569 | 0.00017 | 0.4888 | -0.0525 | -0.00030 | 0.0030 | False |
| bpen1_both | -0.0588 | 0.00001 | 0.9255 | 0.0086 | -0.00024 | 0.0010 | False |
| sp_barrel_allowed_both | -0.0990 | -0.00014 | 0.3428 | -0.0912 | -0.00008 | 0.5517 | False |
| bpen3_x_park | -0.0556 | -0.00018 | 0.0450 | -0.1268 | -0.00030 | 0.1069 | False |
| barrel_x_windout | 0.0093 | -0.00008 | 0.1639 | 0.0238 | -0.00028 | 0.0010 | False |
| barrel10_momentum_both | -0.1782 | -0.00004 | 0.8696 | -0.1034 | 0.00006 | 0.8756 | False |
| barrel_x_temp | 0.0732 | -0.00021 | 0.0560 | 0.0892 | -0.00023 | 0.1919 | False |
| bpen3_x_temp | 0.0310 | -0.00013 | 0.0690 | 0.0505 | -0.00026 | 0.0140 | False |

## 7. F3 Dec-2026 Real-Ask Coverage (MLB offseason)
- quote_time_log: files=492, rows=2,951,200, unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled ET dates=22.
- By sport: [{"sport": "NBA", "legs": 31467, "et_dates": 19}, {"sport": "NCAAB", "legs": 24655, "et_dates": 20}, {"sport": "NHL", "legs": 7351, "et_dates": 19}, {"sport": "NFL", "legs": 1725, "et_dates": 11}]. **MLB legs = 0** (MLB offseason in Dec-2026). Full Dec-2026 coverage gate is True for the multi-sport panel but MLB real-ask takers/makers are not testable. Per prompt, MLB uses full multi-season chronological expanding WF folds (F1/F2 above).

## 8. Maker Fill-Conditional Audit (no maker claim)
- shadow_sim.parquet rows=9,989, dates=10, sports={"NBA": 5536, "NCAAB": 3889, "NHL": 564}, MLB rows=0; arms matched=0. No maker-priced ROI/EDGE claim is made; `maker_fill_simulator.py` strict `min ask <= L` simulation is not applicable to zero MLB shadow quotes.

## 9. Frozen Evaluator + Blind Recompute (F2 2025 primary closing line)
- Variant `F2_MLB_SHIFT_T_OVER_close` rows=1627; frozen metrics: {"n": 1627, "brier": 0.24890338094468462, "brier_model": 0.24890338094468462, "brier_market": 0.2496568620806003, "brier_skill_vs_market": 0.003018066996582025, "log_loss": 0.6909495459421934, "ece_10bin": 0.009858830500447675, "roi_pre_fee": -0.057859841005460315, "roi_post_fee": -0.09409600096678883, "hit_rate": 0.471419791026429, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute result: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 1627, "split": {"status": "CLEAN", "checks": ["dates parseable (2025-03-18 .. 2025-08-16)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 1627, "claimed": 1627.0, "units": "count", "recomputed": 1627, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.24890338094468462, "claimed": 0.24890338094468462, "units": "fraction", "recomputed": 0.24890338094468462, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.6909495459421934, "claim. Temp prediction CSV/JSON deleted after evaluation.

## 10. Verdict Rationale & Limitations
- EDGE=False because MLB has zero Dec-2026 F3 real-ask legs; DEPLOYABLE_FIX=False. The primary composite did not beat B1_market_close on joint Brier+LogLoss with BH q<=0.05 in both F1 and F2. Closing totals already embed weather, park and probable starters; the barrel/park/wind/bullpen index shows limited residual edge beyond the market close. Historical 2025 odds/statcast cover through 2025-08-16 only; batter TB/HR market prices are absent locally; maker shadow cache has no MLB legs.
- No live wiring, no bets, no API calls, no SQLite writes, no secrets, no git push. All outputs under `research/freebuff_runs/`.
