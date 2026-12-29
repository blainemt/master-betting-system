# FBQ-502: NFL 3-Way Same-Game Copula (QB Pass-Yards + WR1 Rec-Yards + Game-Total OVER) vs Kalshi RFQ Pricing Tax

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Research only; zero live wiring; zero bets; no API/secrets; no SQLite writes.

## 1. Executive Summary & Limits
- **Verdict:** NO EDGE (`EDGE=False`, `DEPLOYABLE_FIX=False`). No copula variant beat B1_market_close OOS on both F1 & F2 Brier/logloss with clustered 95% CI and BH q<=0.05, and F3 has no real NFL player-prop asks for a 3-way taker/maker ROI test; the 3-way hypothesis is NO EDGE under the stated gate.
- **Multiplicity:** tests=210 with_p=210, BH q<=0.05=0, Holm q<=0.05=0; B=2000 game- and ET-date-clustered bootstrap CIs.
- **Key data limit (QB leg):** no real QB passing-yards prop close exists in allowed local inputs for 2023-2025 (fs_nfl_contracts_features has no player_pass_yds rows before 2026; odds_hist.db prop_lines has no passing-yards market). The QB leg uses a causal train-fold ridge + empirical residual baseline at a pregame EWM-derived line. Composite B1_market_close = real-vig total close x real-vig WR1 close x flagged causal QB proxy. Zero translated_main_fair rows used.
- **Key data limit (F3 pricing):** Dec-2026 quote_time_log NFL series are only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL; there are zero NFL player-prop series/rows and zero settled KXNFL rows in results.jsonl. F3 outcomes use data/raw/nfl_games.csv scores. F3 ROI arms are single-leg KXNFLTOTAL diagnostics only, not 3-way claims.

## 2. Data & Fixed Walk-Forward Split
- Historical weekly player/game data: `data/raw/nfl_week_*.csv` REG 2020-2025 warmup + `data/raw/nfl_games.csv`; team-side panel n=1,085 rows over seasons {'2023': 334, '2024': 370, '2025': 381} (2020-2022 only feed causal prior windows; 2016-2019 player data is not present locally). Wind>=15 rows=67, QB1/WR1 match rate=0.303. WR real-vig modal contracts used=6,767.
- Folds: F1 train 2023 -> test 2024 (n=334/370); F2 train 2023-2024 -> test 2025 (n=704/381); zero gid overlap; Nov 28-29 excluded; ET slate_date joins.
- Causal features: prior EWM5 per-player attempts/passing yards/air yards/EPA/CPOE/targets/receiving yards/target share/WOPR; prior 8-game team plays/pass-rate/2-pt/pass-yards/pass-yards-allowed; pregame weather, rest, division, implied team total, closing lines.

## 3. Copula Model and H29 RFQ Tax
- Margin event probabilities: QB baseline `p_qb_b1` (causal proxy), WR1 `wr_mkt_p` (real-vig consensus at modal line), total `p_tot_mkt` (de-vig closing over/under). Wind>=15 outdoor games mirror all three legs to UNDER; otherwise all-OVER.
- Copulas fit on train-fold aligned standardized residuals via rank/Kendall tau: Gaussian, Student-t (nu by profile loglik), symmetric Gumbel, nested Gumbel, regime-specific Student-t, and creative t2735u conditional marginals + regime t. Joint upper-tail probability is compared strictly to the independent product B1_market_close.
- Creative t2735u candidates WF-tested in `COP_T_T2735U`: prior QB pass yards/attempts/air yards/EPA, WR1 targets/yards/target share/WOPR, team pass rate/pass yards/2-pt rate, league 2-pt rate, pace, implied total, opponent pass yards allowed, wind>=15 x pass rate, rest, division, home flag, lines.
- H29 all-in RFQ cut uses documented SLQ-028 7-variable surface (intercept/cut coefficients in JSON); sub-25x empirical median 1.0854x is the primary empirical hurdle sensitivity. The 7-variable surface floors at 1.0 for prop-heavy all-YES same-game stacks and rises for all-NO stacks; this is an extrapolation from mostly all-NO multi-leg fills and is disclosed as approximate. Cut is applied in probability units to the independent product to form the RFQ hurdle.

### H29 RFQ cut reference (prop_share=2/3, same-game, pregame)
| posted_M | cut_OVER | cut_UNDER | sub25_median_sens |
|---|---|---|---|
| 5 | 1.000 | 1.146 | 1.0854 |
| 10 | 1.000 | 1.458 | 1.0854 |
| 25 | 1.000 | 2.004 | 1.0854 |
| 50 | 1.054 | 2.549 | - |
| 100 | 1.340 | 3.242 | - |
| 250 | 1.842 | 4.455 | - |
| 500 | 2.343 | 5.667 | - |

## 4. F1/F2 OOS Scoring vs B1_market_close
- Hist matched cells (both folds, gid cluster, q_BH<=0.05): False (0); F1 pass=False, F2 pass=False.
| fold | cell | variant | n | games | hit | p_B1 | p_model | dBrier | dLL | med_cut | pass_H29_sub25 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | MIRROR | COP_GAUSS | 370 | 192 | 0.211 | 0.1512 | 0.2310 | -0.00309 | -0.01003 | 1.000 | 1.000 |
| F1 | MIRROR | COP_T | 370 | 192 | 0.211 | 0.1512 | 0.2273 | -0.00321 | -0.01042 | 1.000 | 1.000 |
| F1 | MIRROR | COP_GUMBEL | 370 | 192 | 0.211 | 0.1512 | 0.2405 | -0.00263 | -0.00858 | 1.000 | 1.000 |
| F1 | MIRROR | COP_HIER | 370 | 192 | 0.211 | 0.1512 | 0.2343 | -0.00285 | -0.00925 | 1.000 | 1.000 |
| F1 | MIRROR | COP_T_REGIME | 370 | 192 | 0.211 | 0.1512 | 0.2289 | -0.00315 | -0.01028 | 1.000 | 1.000 |
| F1 | MIRROR | COP_T_T2735U | 370 | 192 | 0.211 | 0.1512 | 0.2362 | 0.00193 | 0.00386 | 1.000 | 0.876 |
| F1 | OVER_ALL | COP_GAUSS | 370 | 192 | 0.211 | 0.1524 | 0.2307 | -0.00302 | -0.00917 | 1.000 | 1.000 |
| F1 | OVER_ALL | COP_T | 370 | 192 | 0.211 | 0.1524 | 0.2338 | -0.00292 | -0.00880 | 1.000 | 1.000 |
| F1 | OVER_ALL | COP_GUMBEL | 370 | 192 | 0.211 | 0.1524 | 0.2429 | -0.00245 | -0.00731 | 1.000 | 1.000 |
| F1 | OVER_ALL | COP_HIER | 370 | 192 | 0.211 | 0.1524 | 0.2369 | -0.00270 | -0.00804 | 1.000 | 1.000 |
| F1 | OVER_ALL | COP_T_REGIME | 370 | 192 | 0.211 | 0.1524 | 0.2360 | -0.00290 | -0.00876 | 1.000 | 1.000 |
| F1 | OVER_ALL | COP_T_T2735U | 370 | 192 | 0.211 | 0.1524 | 0.2266 | 0.00117 | 0.00169 | 1.000 | 0.835 |
| F1 | WIND15_UNDER | COP_GAUSS | 23 | 12 | 0.174 | 0.1151 | 0.1899 | -0.00280 | -0.02062 | 1.397 | 1.000 |
| F1 | WIND15_UNDER | COP_T | 23 | 12 | 0.174 | 0.1151 | 0.1909 | -0.00261 | -0.02019 | 1.397 | 1.000 |
| F1 | WIND15_UNDER | COP_GUMBEL | 23 | 12 | 0.174 | 0.1151 | 0.2033 | -0.00200 | -0.01916 | 1.397 | 1.000 |
| F1 | WIND15_UNDER | COP_HIER | 23 | 12 | 0.174 | 0.1151 | 0.1993 | -0.00249 | -0.02040 | 1.397 | 1.000 |
| F1 | WIND15_UNDER | COP_T_REGIME | 23 | 12 | 0.174 | 0.1151 | 0.1940 | -0.00264 | -0.02014 | 1.397 | 1.000 |
| F1 | WIND15_UNDER | COP_T_T2735U | 23 | 12 | 0.174 | 0.1151 | 0.2342 | 0.00432 | 0.01022 | 1.397 | 1.000 |
| F2 | MIRROR | COP_GAUSS | 381 | 194 | 0.205 | 0.1536 | 0.2226 | -0.00175 | -0.00755 | 1.000 | 1.000 |
| F2 | MIRROR | COP_T | 381 | 194 | 0.205 | 0.1536 | 0.2260 | -0.00157 | -0.00697 | 1.000 | 1.000 |
| F2 | MIRROR | COP_GUMBEL | 381 | 194 | 0.205 | 0.1536 | 0.2347 | -0.00123 | -0.00604 | 1.000 | 1.000 |
| F2 | MIRROR | COP_HIER | 381 | 194 | 0.205 | 0.1536 | 0.2299 | -0.00143 | -0.00661 | 1.000 | 1.000 |
| F2 | MIRROR | COP_T_REGIME | 381 | 194 | 0.205 | 0.1536 | 0.2221 | -0.00169 | -0.00745 | 1.000 | 0.997 |
| F2 | MIRROR | COP_T_T2735U | 381 | 194 | 0.205 | 0.1536 | 0.2434 | 0.00250 | 0.00379 | 1.000 | 0.963 |
| F2 | OVER_ALL | COP_GAUSS | 381 | 194 | 0.194 | 0.1535 | 0.2289 | 0.00012 | -0.00053 | 1.000 | 1.000 |
| F2 | OVER_ALL | COP_T | 381 | 194 | 0.194 | 0.1535 | 0.2251 | -0.00013 | -0.00126 | 1.000 | 1.000 |
| F2 | OVER_ALL | COP_GUMBEL | 381 | 194 | 0.194 | 0.1535 | 0.2350 | 0.00051 | 0.00062 | 1.000 | 1.000 |
| F2 | OVER_ALL | COP_HIER | 381 | 194 | 0.194 | 0.1535 | 0.2303 | 0.00024 | -0.00018 | 1.000 | 1.000 |
| F2 | OVER_ALL | COP_T_REGIME | 381 | 194 | 0.194 | 0.1535 | 0.2253 | -0.00022 | -0.00152 | 1.000 | 0.997 |
| F2 | OVER_ALL | COP_T_T2735U | 381 | 194 | 0.194 | 0.1535 | 0.2365 | 0.00350 | 0.00850 | 1.000 | 0.929 |
| F2 | WIND15_UNDER | COP_GAUSS | 30 | 15 | 0.267 | 0.1249 | 0.1803 | -0.01325 | -0.07003 | 1.306 | 0.967 |
| F2 | WIND15_UNDER | COP_T | 30 | 15 | 0.267 | 0.1249 | 0.1796 | -0.01300 | -0.06885 | 1.306 | 0.967 |
| F2 | WIND15_UNDER | COP_GUMBEL | 30 | 15 | 0.267 | 0.1249 | 0.1929 | -0.01374 | -0.07017 | 1.306 | 1.000 |
| F2 | WIND15_UNDER | COP_HIER | 30 | 15 | 0.267 | 0.1249 | 0.1849 | -0.01292 | -0.06733 | 1.306 | 1.000 |
| F2 | WIND15_UNDER | COP_T_REGIME | 30 | 15 | 0.267 | 0.1249 | 0.1818 | -0.01369 | -0.07179 | 1.306 | 1.000 |
| F2 | WIND15_UNDER | COP_T_T2735U | 30 | 15 | 0.267 | 0.1249 | 0.2425 | -0.01048 | -0.06330 | 1.306 | 1.000 |

### Top hist tests by q_BH
| id | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|
| HIST|COP_GAUSS|MIRROR|F1|brier|all|gid | 370 | -0.00309 | [-0.01070,0.00403] | 0.4218 | 0.9880 |
| HIST|COP_GAUSS|MIRROR|F1|brier|all|date | 370 | -0.00309 | [-0.01073,0.00378] | 0.4108 | 0.9880 |
| HIST|COP_GAUSS|MIRROR|F1|logloss|all|gid | 370 | -0.01003 | [-0.03675,0.01499] | 0.4538 | 0.9880 |
| HIST|COP_GAUSS|MIRROR|F1|logloss|all|date | 370 | -0.01003 | [-0.03574,0.01417] | 0.4098 | 0.9880 |
| HIST|COP_T|MIRROR|F1|brier|all|gid | 370 | -0.00321 | [-0.01071,0.00372] | 0.3898 | 0.9880 |
| HIST|COP_T|MIRROR|F1|brier|all|date | 370 | -0.00321 | [-0.01066,0.00377] | 0.3768 | 0.9880 |
| HIST|COP_T|MIRROR|F1|logloss|all|gid | 370 | -0.01042 | [-0.03492,0.01255] | 0.4238 | 0.9880 |
| HIST|COP_T|MIRROR|F1|logloss|all|date | 370 | -0.01042 | [-0.03633,0.01351] | 0.4168 | 0.9880 |
| HIST|COP_GUMBEL|MIRROR|F1|brier|all|gid | 370 | -0.00263 | [-0.01138,0.00569] | 0.5347 | 0.9880 |
| HIST|COP_GUMBEL|MIRROR|F1|brier|all|date | 370 | -0.00263 | [-0.01126,0.00507] | 0.5267 | 0.9880 |
| HIST|COP_GUMBEL|MIRROR|F1|logloss|all|gid | 370 | -0.00858 | [-0.03687,0.01692] | 0.5097 | 0.9880 |
| HIST|COP_GUMBEL|MIRROR|F1|logloss|all|date | 370 | -0.00858 | [-0.03711,0.01905] | 0.5697 | 0.9880 |
| HIST|COP_HIER|MIRROR|F1|brier|all|gid | 370 | -0.00285 | [-0.01093,0.00472] | 0.4968 | 0.9880 |
| HIST|COP_HIER|MIRROR|F1|brier|all|date | 370 | -0.00285 | [-0.01092,0.00465] | 0.4768 | 0.9880 |
| HIST|COP_HIER|MIRROR|F1|logloss|all|gid | 370 | -0.00925 | [-0.03586,0.01594] | 0.4818 | 0.9880 |

## 5. F3 Dec-2026 Coverage & Feasibility
- Full coverage gate=True: quote_time_log 2,951,200 rows / 65,198 legs / 23 ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl 30,799 rows / 22 dates.
- NFL series audit: [{"series": "KXNFLSPREAD", "rows": 64118, "tickers": 948, "player_rows": 0.0, "et_dates": 11}, {"series": "KXNFLTOTAL", "rows": 47424, "tickers": 703, "player_rows": 0.0, "et_dates": 11}, {"series": "KXNFLGAME", "rows": 4992, "tickers": 74, "player_rows": 0.0, "et_dates": 11}]; NFL player-prop rows/series={'n_rows': 0, 'n_series': 0}.
- KXNFLTOTAL mapping: tickers scanned=589, game keys mapped=29, scored=29, legs=551, alt legs=527, ET dates=8 (2026-12-03..2026-12-24), dropped unsettled=0.
- 3-way real-ask feasibility: **False** (no NFL QB pass-yards or WR1 rec-yards series in quote_time_log; F3 ROI below is single-leg total-only diagnostic and cannot satisfy the 3-way EDGE gate).

### F3 single-leg KXNFLTOTAL scoring & taker ROI (diagnostic only)
| id | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|
| F3SCORE|FULL|total|brier|all_alt|gid | 527 | -0.00119 | [-0.01643,0.01140] | 0.9555 | 0.9880 |
| F3SCORE|FULL|total|brier|all_alt|date | 527 | -0.00119 | [-0.01481,0.01303] | 0.9365 | 0.9880 |
| F3SCORE|FULL|total|logloss|all_alt|date | 527 | -0.00115 | [-0.03691,0.03146] | 0.9435 | 0.9880 |
| F3SCORE|FULL|total|brier|ya35_70|gid | 193 | -0.00041 | [-0.02180,0.01975] | 0.9525 | 0.9880 |
| F3SCORE|FULL|total|logloss|ya35_70|gid | 193 | -0.00224 | [-0.04993,0.03710] | 0.9075 | 0.9880 |
| F3SCORE|FULL|total|brier|ya75_90|gid | 72 | 0.00528 | [-0.00631,0.01596] | 0.3488 | 0.9880 |
| F3SCORE|FULL|total|logloss|ya75_90|gid | 72 | 0.01622 | [-0.02316,0.05413] | 0.3708 | 0.9880 |
| F3SCORE|FULL|total|brier|ya_le35|gid | 189 | -0.00441 | [-0.02525,0.01121] | 0.7426 | 0.9880 |
| F3SCORE|FULL|total|logloss|ya_le35|gid | 189 | -0.00715 | [-0.07492,0.04648] | 0.9285 | 0.9880 |
| F3SCORE|T2735U_CREATIVE|total|brier|all_alt|gid | 527 | -0.00477 | [-0.01944,0.00891] | 0.5587 | 0.9880 |
| F3SCORE|T2735U_CREATIVE|total|brier|all_alt|date | 527 | -0.00477 | [-0.00976,0.01655] | 0.4508 | 0.9880 |
| F3SCORE|T2735U_CREATIVE|total|logloss|all_alt|gid | 527 | -0.01188 | [-0.05204,0.02129] | 0.5337 | 0.9880 |
- F3 3-way real-ask ROI pass both=False; single-leg total diagnostic both-pass arms=0 (gid-only=0); roots=[].

## 6. Maker Simulation, Frozen Evaluator & Guardrails
- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: cache rows=9989, NFL rows=0, matched=0, maker tests=0; shadow dates=10. maker_fill_simulator.py + standardize_shadow_cache on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim has zero NFL rows (series are NCAAB/NBA/NHL), so no NFL maker ROI or |Delta_AS| claim is made.
- |Delta_AS| reduction pass=False (n=0).
- Frozen evaluator variant: F3_NFL_TOTAL_FULL_CREATIVE_alt; metrics={"n": 527, "brier": 0.16613810060217457, "brier_model": 0.16613810060217457, "brier_market": 0.16957514231499052, "brier_skill_vs_market": 0.020268546827645006, "log_loss": 0.5036598241750396, "ece_10bin": 0.05673220740526779, "roi_pre_fee": 0.1119822395369872, "roi_post_fee": 0.06868722574266842, "hit_rate": 0.5351043643263758, "p_value_roi_post_fee_le0": 0.3568215892053973}; blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 527, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-24)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 527, "claimed": 527.0, "units": "count", "recomputed": 527, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.16613810060217457, "claimed": 0.16613810060217457, "units": "fraction", "recomputed": 0.16613810060217457, "diff": 0.0, "status": "MAT.
- Guardrails: zero translated_main_fair rows used; real-vig consensus/real Kalshi asks only; ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; DNP/unsettled excluded; full multi-date quote_time_log + results.jsonl coverage gate; temp prediction dumps deleted after frozen eval; read-only derived inputs; no live wiring/bets/API/secrets/git push.

## 7. Artifacts
- Script: `fbq502_corr_nfl_qb_wr_total_3way_copula_rfq_audit.py`; Metrics: `fbq502_corr_nfl_qb_wr_total_3way_copula_rfq_audit.json`; Report: `fbq502_corr_nfl_qb_wr_total_3way_copula_rfq_audit.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
