# FBQ-604: Mixed-Effects GBDT (Player/Team/Coach/Ref Random Effects + Non-Linear Tree Residual over logit(B1_market_close))

Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | seed=6042026 | B=2000 gid/ET-date clustered bootstrap | runtime=362.5s

## 1. Hypothesis & method
- **Hypothesis:** ordinary GBDTs overfit high-cardinality player/coach/referee IDs. A leak-free alternating empirical-Bayes random-effects shrinkage step (player, team, opponent, coach, referee crew) plus a LightGBM residual tree over `logit(B1_market_close)` should improve calibration over the market on F1/F2 and beat Kalshi mid / real asks on F3.
- **Model:** `logit(p) = logit(p_market) + u_player + u_team + u_opp + u_coach + u_ref + GBDT_residual(x)`. Random effects are EB-shrunk group residual means (`n_g/(n_g+kappa)`, kappa from method-of-moments variance components), fit on training rows only; unknown test IDs get 0. LightGBM binary trees are trained with `init_score = logit(p_market) + random_effects` and alternate for 2 outer passes.
- **Models compared:** `BASE_GBDT` (trees only), `ME_ONLY` (random effects only), `ME_GBDT` (alternating random effects + tree), `ME_GBDT_CREATIVE` (+ invented causal PBP/context features).
- **Folds:** NBA/NHL/NFL F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26); NCAAB F2 only (2024-25 -> 2025-26; no 2023-24 NCAAB book_game_contract odds locally); F3 = full Dec-2026 real Kalshi asks (15+ ET slate dates); NFL also has extended 2020/2021-2025 expanding chronological outcome-only diagnostic with causal pseudo-line (no pre-2023 NFL prop odds exist locally).
- **Baselines:** historical F1/F2 vs B1_market_close (real-vig consensus_main NBA fair!=ask; book_contract NHL+NFL; book_game_contract NCAAB); F3 vs real Kalshi mid for calibration and real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded for player props) for taker ROI.
- **Guardrails:** zero translated_main_fair rows; ET slate_date joins (UTC -> America/New_York); Nov 28-29 excluded; full quote_time_log + results.jsonl coverage; maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; zero live wiring.

## 2. Data & guardrail audit
| Audit | Value |
|---|---|
| NBA historical consensus_main YES legs | 73,943 |
| NBA translated_main_fair rows available (BANNED, unused) | 631,421 |
| NBA consensus_main fair==ask rate after filter | 0.000000 |
| NHL book_contract YES legs | 10,151 |
| NHL fair==ask rate | 0.000000 |
| NFL book_contract YES legs | 41,038 |
| NFL fair==ask rate | 0.000000 |
| NCAAB book_game_contract YES legs | 34,143 |
| NCAAB fair==ask rate | 0.000000 |
| NBA ref-crew coverage hist / F3 | 0.994 / 0.481 |
| NHL ref coverage hist / F3 | 1.000 / 0.000 |
| NFL coach / ref coverage | 1.000 / 1.000 |
| NCAAB ref coverage (none locally) / coach proxy | 0.000 / team_id |
| F3 quote_time_log unique legs / ET dates | 65,583 / 24 |
| F3 combined featured tickers / ET dates / games | 25,491 / 17 / 751 |
| F3 coverage gate (15+ ET dates, 23k+ legs) | True |
| translated_main_fair rows used | 0 |
| Nov 28-29 excluded | Yes |

## 3. Formal multiplicity & gates
- Formal tests=288, with p=288, BH q<=0.05=3, Holm q<=0.05=0.
- Hist F1 pass=False, F2 pass=True, matched F1&F2 specs=0.
- F3 Kalshi-mid score pass=False (0 cells); F3 real-ask taker ROI pass=False (0 arms).
- Maker shadow dates=10 (<15 => diagnostic only); maker |Delta_AS| pass=False.
- Gate definition: EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close (real-vig consensus_main NBA / book_contract NHL+NFL / book_game_contract NCAAB; clustered gid+date 95% CI <0; BH q<=0.05) AND F3 model beats Kalshi mid on Brier+LogLoss (clustered CI<0, BH q<=0.05) AND positive net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (both gid+date 95% CI>0, BH q<=0.05) with full F3 coverage gate. DEPLOYABLE_FIX = matched F1&F2 B1 pass AND (F3 Kalshi-mid score pass OR maker |Delta_AS| reduction with BH q<=0.05) and coverage gate. Maker shadow cache covers 10 ET dates (<15) so maker is diagnostic only. Historical Kalshi mid is not available locally; F1/F2 use real-vig closing B1_market_close, F3 uses real Kalshi mid and real asks.

## 4. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)
| Sport | Fold | Best model/market | n | dBrier | dLogLoss | q_BH |
|---|---|---|---|---|---|---|
| NBA | F1 | tpm/ME_ONLY | 5926 | -0.0003 | -0.0007 | 0.2159 |
| NBA | F2 | tpm/ME_GBDT | 5581 | -0.0006 | -0.0012 | 0.8125 |
| NHL | F1 | player_points/ME_ONLY | 1510 | -0.0002 | -0.0003 | 1.0000 |
| NHL | F2 | POOLED/ME_GBDT_CREATIVE | 3093 | -0.0009 | -0.0018 | 0.8060 |
| NFL | F1 | player_receptions/ME_ONLY | 3658 | 0.0002 | 0.0003 | 1.0000 |
| NFL | F2 | player_reception_yds/BASE_GBDT | 7824 | 0.0001 | 0.0002 | 1.0000 |
| NCAAB | F2 | total/ME_GBDT_CREATIVE | 5734 | -0.0039 | -0.0078 | 0.0480 |

Top formal hist score cells (by BH q then p):
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| HIST_SCORE|NCAAB|total|F2|ME_GBDT_CREATIVE | 5734 | -0.0039 | -0.0078 | [-0.0052, -0.0026] | [-0.0051, -0.0026] | 0.0480 |
| HIST_SCORE|NCAAB|total|F2|BASE_GBDT | 5734 | -0.0038 | -0.0077 | [-0.0049, -0.0027] | [-0.0050, -0.0026] | 0.0480 |
| HIST_SCORE|NCAAB|total|F2|ME_GBDT | 5734 | -0.0036 | -0.0073 | [-0.0048, -0.0025] | [-0.0048, -0.0024] | 0.0480 |
| HIST_SCORE|NBA|tpm|F1|ME_ONLY | 5926 | -0.0003 | -0.0007 | [-0.0005, -0.0001] | [-0.0005, -0.0001] | 0.2159 |
| HIST_SCORE|NBA|tpm|F2|ME_ONLY | 5581 | -0.0004 | -0.0007 | [-0.0006, -0.0001] | [-0.0006, -0.0001] | 0.2591 |
| HIST_SCORE|NCAAB|POOLED|F2|BASE_GBDT | 16972 | -0.0006 | -0.0013 | [-0.0011, -0.0001] | [-0.0011, -0.0001] | 0.4650 |
| HIST_SCORE|NBA|POOLED|F2|ME_ONLY | 23975 | -0.0002 | -0.0004 | [-0.0004, -0.0000] | [-0.0003, -0.0000] | 0.4650 |
| HIST_SCORE|NBA|ast|F2|ME_ONLY | 5746 | -0.0002 | -0.0004 | [-0.0004, -0.0000] | [-0.0004, -0.0000] | 0.4650 |
| HIST_SCORE|NHL|POOLED|F2|ME_ONLY | 3093 | -0.0006 | -0.0012 | [-0.0011, -0.0001] | [-0.0011, -0.0000] | 0.4650 |
| HIST_SCORE|NCAAB|POOLED|F2|ME_GBDT | 16972 | -0.0006 | -0.0013 | [-0.0011, -0.0001] | [-0.0011, -0.0000] | 0.4650 |
| HIST_SCORE|NBA|reb|F2|ME_ONLY | 6251 | -0.0002 | -0.0004 | [-0.0004, 0.0000] | [-0.0004, -0.0000] | 0.5949 |
| HIST_SCORE|NCAAB|POOLED|F2|ME_GBDT_CREATIVE | 16972 | -0.0005 | -0.0010 | [-0.0010, 0.0000] | [-0.0010, 0.0000] | 0.5949 |

## 5. F3 Dec-2026 real Kalshi (Kalshi mid score / real-ask taker ROI)
Top F3 Kalshi-mid score cells:
| id | n | dBrier | dLL | CI_gid_B | CI_date_B | q_BH |
|---|---|---|---|---|---|---|
| F3_SCORE|NBA|reb|BASE_GBDT|yes_35_70 | 265 | -0.0032 | -0.0070 | [-0.0066, 0.0004] | [-0.0067, -0.0002] | 0.6773 |
| F3_SCORE|NCAAB|POOLED|ME_GBDT_CREATIVE|yes_35_70 | 1271 | -0.0025 | -0.0056 | [-0.0056, 0.0006] | [-0.0048, -0.0001] | 0.8060 |
| F3_SCORE|NCAAB|POOLED|BASE_GBDT|yes_35_70 | 1271 | -0.0025 | -0.0054 | [-0.0057, 0.0006] | [-0.0047, -0.0000] | 0.8060 |
| F3_SCORE|NCAAB|POOLED|ME_GBDT|yes_35_70 | 1271 | -0.0025 | -0.0056 | [-0.0056, 0.0008] | [-0.0046, -0.0003] | 0.8060 |
| F3_SCORE|NCAAB|POOLED|ME_GBDT|all_yes | 10038 | -0.0006 | -0.0021 | [-0.0014, 0.0001] | [-0.0012, 0.0002] | 0.8125 |
| F3_SCORE|NCAAB|POOLED|ME_GBDT_CREATIVE|all_yes | 10038 | -0.0006 | -0.0018 | [-0.0013, 0.0001] | [-0.0011, 0.0002] | 0.8125 |
| F3_SCORE|NBA|ast|ME_ONLY|yes_35_70 | 211 | -0.0006 | -0.0014 | [-0.0014, 0.0001] | [-0.0014, 0.0002] | 0.8125 |
| F3_SCORE|NCAAB|POOLED|BASE_GBDT|all_yes | 10038 | -0.0006 | -0.0017 | [-0.0013, 0.0002] | [-0.0011, 0.0002] | 0.8125 |
| F3_SCORE|NCAAB|total|BASE_GBDT|yes_35_70 | 612 | -0.0052 | -0.0117 | [-0.0150, 0.0041] | [-0.0116, 0.0006] | 0.9105 |
| F3_SCORE|NCAAB|total|ME_GBDT|yes_35_70 | 612 | -0.0048 | -0.0105 | [-0.0138, 0.0043] | [-0.0100, 0.0007] | 0.9105 |

Top F3 real-ask taker ROI arms:
| id | n | dates | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|
| F3_ROI|NBA|POOLED|ME_GBDT|ask_35_70 | 54 | 11 | 0.6296 | 13.56% | [-8.17%, 35.53%] | [-7.68%, 34.41%] | 0.9105 |
| F3_ROI|NBA|ast|ME_GBDT_CREATIVE|all | 68 | 14 | 0.7206 | 13.11% | [-1.30%, 27.19%] | [4.23%, 21.63%] | 0.6773 |
| F3_ROI|NCAAB|total|ME_GBDT|ask_35_70 | 405 | 17 | 0.6543 | 12.51% | [0.65%, 23.33%] | [5.51%, 19.51%] | 0.4650 |
| F3_ROI|NCAAB|total|BASE_GBDT|ask_35_70 | 487 | 17 | 0.6489 | 11.85% | [1.17%, 21.69%] | [5.26%, 18.38%] | 0.4650 |
| F3_ROI|NBA|POOLED|ME_GBDT_CREATIVE|ask_35_70 | 44 | 12 | 0.6591 | 10.10% | [-15.26%, 32.38%] | [-15.78%, 33.47%] | 1.0000 |
| F3_ROI|NBA|tpm|BASE_GBDT|ask_35_70 | 30 | 10 | 0.6333 | 9.45% | [-19.50%, 36.90%] | [-7.08%, 22.84%] | 1.0000 |
| F3_ROI|NCAAB|POOLED|ME_GBDT_CREATIVE|ask_35_70 | 395 | 17 | 0.6228 | 8.99% | [-2.81%, 21.23%] | [0.91%, 17.37%] | 0.8060 |
| F3_ROI|NBA|ast|ME_GBDT|all | 59 | 14 | 0.6949 | 8.93% | [-5.39%, 24.25%] | [-3.28%, 22.20%] | 0.9105 |
| F3_ROI|NCAAB|total|ME_GBDT_CREATIVE|ask_35_70 | 473 | 17 | 0.6342 | 8.87% | [-1.34%, 19.11%] | [1.25%, 15.31%] | 0.7436 |
| F3_ROI|NBA|POOLED|ME_GBDT_CREATIVE|all | 219 | 16 | 0.7900 | 7.28% | [0.29%, 14.62%] | [0.40%, 13.12%] | 0.4650 |

## 6. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)
- shadow_cache_rows=9,989, shadow_dates=10 (<15 diagnostic only).
| arm | matched | n_fill_bid | y_fill_bid | adverse_bid | roi_fill_bid |
|---|---|---|---|---|---|
| F3_ROI|NBA|pts|ME_GBDT|all | 60 | 7 | 0.5714 | 0.1881 | 60.00% |
| F3_ROI|NCAAB|spread|BASE_GBDT|ask_35_70 | 76 | 24 | 0.7917 | 0.2785 | 49.49% |
| F3_ROI|NBA|pts|ME_GBDT_CREATIVE|all | 41 | 6 | 0.5000 | 0.1098 | 47.06% |
| F3_ROI|NBA|pts|BASE_GBDT|all | 47 | 9 | 0.5556 | 0.0449 | 46.63% |
| F3_ROI|NCAAB|spread|BASE_GBDT|all | 111 | 31 | 0.7419 | 0.2554 | 44.47% |

## 7. NFL extended 2020-2025 chronological diagnostic & creative features
- NFL extended outcome-only diagnostic: diagnostic_only (rows=61,496); note=No real NFL prop odds exist before 2023-09 locally; pseudo-line = causal prior expanding mean rounded to market tick + 0.5, baseline p0 = causal normal survival from prior mean/sd. Outcome-only diagnostic, never gate-eligible.
| fold | model | n | dBrier | dLL |
|---|---|---|---|---|
| T2021 | ME_GBDT | 10710 | -0.0087 | -0.0176 |
| T2022 | ME_GBDT | 11092 | -0.0172 | -0.0360 |
| T2023 | ME_GBDT | 10965 | -0.0216 | -0.0460 |
| T2024 | ME_GBDT | 11119 | -0.0210 | -0.0449 |
| T2025 | ME_GBDT | 11401 | -0.0254 | -0.0546 |
- Creative causal feature sets invented for this study: NBA/NFL FBQ-588 creative cross-family interactions; NHL `home_x_pp`, `b2b_x_toi`, `line_vs_rate`, `soft_opp_x_rate`, `pp_x_rate`, `rest_x_pp`, `crew_pim_x_b2b`, `travel_x_toi`, `linez_x_rate`, `backup_x_opp`; NCAAB `home_x_pace`, `line_x_pace`, `rest_x_strength`, `b2b_x_strength`, `conf_x_strength`, `early_x_strength`, `off_x_def`, `pace_x_off`, `neutral_x_strength`, `line_x_strength`.

## 8. Why it missed / next hypothesis
- **Why it missed:** Only NCAAB total F2 (2024-25 -> 2025-26) cleared BH q<=0.05 (dBrier=-0.0038, dLL=-0.0077, q=0.048) and it has no F1 fold because NCAAB book_game_contract odds start in 2024-25; NBA/NHL/NFL fold cells did not clear BH (best NBA tpm F1 ME_ONLY q=0.216; NHL/NFL q>=0.806), 0/288 formal cells passed the F3 Kalshi-mid score gate (best F3 score q=0.677 NBA reb 35-70 BASE_GBDT) and 0 F3 real-ask taker ROI arms passed BH q<=0.05 with both gid and date CI>0 (best NCAAB total ask_35_70 q=0.465; best NBA ast arm date CI>0 but gid CI includes 0). Random effects gave only tiny gains (about +/-0.0001-0.0009 Brier) over tree-only and did not change the market-beat result.
- **Next hypothesis:** Focus on NCAAB total line mean reversion (the only F2 BH-positive cell) and build matched F1&F2 folds with a longer NCAAB odds history (read-only odds_hist backfill) before retesting; test player-season random slopes plus referee-crew interactions with an explicit hierarchical Bayes model, and on F3 pre-register the 35-70 ask subset with 20+ ET dates instead of multiple masks.

## 9. Limitations
- Historical Kalshi mid does not exist in local allowed inputs; F1/F2 calibration gates use real-vig closing B1_market_close (NBA consensus_main fair!=ask; NHL/NFL book_contract; NCAAB book_game_contract) while F3 uses Kalshi mid and real Kalshi asks.
- No local NCAAB referee table exists; referee random effect is 0 for NCAAB. No local coach-id table exists; franchise team is the coach proxy for NBA/NHL/NCAAB (NFL uses nfl_games.csv home_coach/away_coach).
- NCAAB historical book_game_contract odds start in 2024-25, so NCAAB has F2 only (no F1); NCAAB game-level markets have no player random effect.
- NFL F3 settled results are absent in local results.jsonl; NFL is evaluated on F1/F2 real-vig book_contract folds plus an extended 2020-2025 chronological outcome-only pseudo-line diagnostic.
- NHL F3 feature mapping uses nhl_box JSONs and fs_nhl_dataset 2026-27 rows; dates after dataset coverage are dropped and reported as unmatched.
- Maker shadow cache covers 10 ET dates (<15), so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.
- F3 panel drops ticker sides whose game/player is not in local box/feature tables (counts reported).

## 10. Artifacts
- Script: `fbq604_ml_gpboost_mixed_effects_player_team_random_effects.py`
- Metrics JSON: `fbq604_ml_gpboost_mixed_effects_player_team_random_effects.json`
- Report: `fbq604_ml_gpboost_mixed_effects_player_team_random_effects.md`
- Summary appended to `MASTER_FINDINGS.md`.