# FBQ-521: NFL QB Rushing Yards YES & QB ATTD Hidden Locks vs High-Blitz / Man-Coverage Defenses

Generated: 2026-12-25T08:47:02Z (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.

## Bottom line
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- F1/F2 OOS beat B1_market_close (QB rushing yards YES) pass: False. F3 real-ask taker ROI pass: False. Maker ROI pass: False; maker |Delta_AS| pass: False.
- QB ATTD YES: no real-vig or real Kalshi ATTD market exists in the allowed inputs; ATTD is reported as an outcome-only diagnostic and is NOT gate-eligible (attd_gate_eligible=False, attd_b1_market_available=False).
- Formal tests=138 (BH q<=0.05: 0; Holm q<=0.05: 0); B=2000 game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.

## 1. Data, fixed split, and guardrails
- Historical QB rushing-yards panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, market=player_rush_yds, is_qb=1, real-vig book contract rows, 2023-2025. Rows loaded=3,038; after real-vig/invalid filter=3,020 (dropped=18); games=558; ET dates=145; players=87; modal main-line rows=1060.
- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0.
- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; strict chronological date order asserted.
- Bands (YES over ask 35-65c): all alt+main rows (`all_35_65`: 2,798 rows) and main modal line only (`modal_35_65`: 1,059 rows). High bands are absent (65-80c n=10; 75-89c n=0).
- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): quote_time_log rows=2,951,200, unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl settled binary=30,423; Nov 28-29 excluded rows=0; full coverage gate=True.
- NFL prop limitation (honest): quote_time_log has 0 NFL player-prop legs (series: [{'series': 'KXNFLSPREAD', 'rows': 64118, 'legs': 948}, {'series': 'KXNFLTOTAL', 'rows': 47424, 'legs': 703}, {'series': 'KXNFLGAME', 'rows': 4992, 'legs': 74}]); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL QB rushing-yards real Kalshi asks are therefore taken from derived 2026 week-16 rows (16 games, 5 ET dates, 158 rows after spread<=0.05; settled rows=12 in 1 game(s)).
- QB ATTD limitation: historical ATTD outcome panel rows=1987 QB-games (2023-2025 REG, DNP excluded, base rate=0.1399); real-vig ATTD market rows=0 in allowed derived panel and 0 settled/quote KXNFLTD rows in quote_time_log and results.jsonl. B1_market_close is not computable for ATTD.

## 2. Causal features and creative t2735u PBP variables
- Clean strictly-lagged features: QB carries/rushing yards/EPA (last/ewm5/ewm10/ma3), snap share, red-zone and inside-5 carries, team pass/dropback rates, opponent pressure/blitz/stacked-box/EPA, physicality trench/light-box matchups, spread/implied-total/weather/rest context.
- Creative PBP/DuckDB features (t2735u) built strictly pre-tip from local play-by-play 2023-2026 and participation 2023-2025 (prior-5 game rolling, shifted by game): QB scramble rate and scramble yards, QB designed-rush share/rate and designed yards, QB rush attempts/yards/ypc/TD/first-down/EPA, opponent man/zone/cover1/cover3/cover2 rates, opponent blitz/pressure rates from number_of_pass_rushers>=5 and was_pressure, opponent stacked/light box rates, opponent QB rushing yards/attempts/ypc/scramble/designed/TD allowed, team QB-rush share and trailing-script pass rate, and interactions (scramble x man, designed x blitz, rush x light box, scramble x QB-rush-allowed, mobile x implied total, designed x spread, scramble x pressure, underdog x QB rush, designed x man).
- Variants: QB, COV, SCRIPT, FULL, T2735U, FULL_T2735U. All use logit(B1_market_close) offset + L2 logistic (train-only chronological last-20%-date CV for L2), fit fold-train only.

## 3. F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main), QB rushing yards YES
| fold | variant | band | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---:|---:|---|---|---:|---|
| F1 | COV | all_35_65 | brier | 876 | -0.00130 | [-0.00466, 0.00193] | [-0.00371, 0.00121] | 1.000 | False |
| F1 | COV | all_35_65 | logloss | 876 | -0.00261 | [-0.00938, 0.00393] | [-0.00742, 0.00250] | 1.000 | False |
| F1 | COV | modal_35_65 | brier | 356 | -0.00169 | [-0.00458, 0.00116] | [-0.00385, 0.00027] | 1.000 | False |
| F1 | COV | modal_35_65 | logloss | 356 | -0.00338 | [-0.00918, 0.00233] | [-0.00771, 0.00054] | 1.000 | False |
| F1 | FULL | all_35_65 | brier | 876 | -0.00528 | [-0.01337, 0.00319] | [-0.01400, 0.00362] | 1.000 | False |
| F1 | FULL | all_35_65 | logloss | 876 | -0.01070 | [-0.02736, 0.00676] | [-0.02877, 0.00772] | 1.000 | False |
| F1 | FULL | modal_35_65 | brier | 356 | -0.00343 | [-0.01023, 0.00326] | [-0.01006, 0.00328] | 1.000 | False |
| F1 | FULL | modal_35_65 | logloss | 356 | -0.00696 | [-0.02089, 0.00673] | [-0.02069, 0.00694] | 1.000 | False |
| F1 | FULL_T2735U | all_35_65 | brier | 876 | 0.04864 | [0.02048, 0.07681] | [0.02513, 0.07483] | 1.000 | False |
| F1 | FULL_T2735U | all_35_65 | logloss | 876 | 0.14361 | [0.06952, 0.21934] | [0.08313, 0.20950] | 1.000 | False |
| F1 | FULL_T2735U | modal_35_65 | brier | 356 | 0.05477 | [0.02825, 0.08232] | [0.03115, 0.07957] | 1.000 | False |
| F1 | FULL_T2735U | modal_35_65 | logloss | 356 | 0.16253 | [0.09081, 0.23556] | [0.10231, 0.22540] | 1.000 | False |
| F1 | QB | all_35_65 | brier | 876 | 0.03815 | [0.01308, 0.06258] | [0.01445, 0.06317] | 1.000 | False |
| F1 | QB | all_35_65 | logloss | 876 | 0.13975 | [0.06343, 0.21984] | [0.06635, 0.21582] | 1.000 | False |
| F1 | QB | modal_35_65 | brier | 356 | 0.03958 | [0.01762, 0.06191] | [0.01999, 0.05970] | 1.000 | False |
| F1 | QB | modal_35_65 | logloss | 356 | 0.14741 | [0.07422, 0.22582] | [0.08183, 0.21564] | 1.000 | False |
| F1 | SCRIPT | all_35_65 | brier | 876 | 0.00783 | [-0.00704, 0.02257] | [-0.00924, 0.02401] | 1.000 | False |
| F1 | SCRIPT | all_35_65 | logloss | 876 | 0.01725 | [-0.01484, 0.04936] | [-0.02122, 0.05202] | 1.000 | False |
| F1 | SCRIPT | modal_35_65 | brier | 356 | 0.00686 | [-0.00785, 0.02193] | [-0.00950, 0.02263] | 1.000 | False |
| F1 | SCRIPT | modal_35_65 | logloss | 356 | 0.01645 | [-0.01570, 0.04964] | [-0.01994, 0.05067] | 1.000 | False |
| F1 | T2735U | all_35_65 | brier | 876 | 0.02156 | [0.00165, 0.04222] | [-0.00238, 0.04696] | 1.000 | False |
| F1 | T2735U | all_35_65 | logloss | 876 | 0.05453 | [0.00808, 0.10260] | [-0.00020, 0.11272] | 1.000 | False |
| F1 | T2735U | modal_35_65 | brier | 356 | 0.02529 | [0.00678, 0.04483] | [0.00228, 0.04879] | 1.000 | False |
| F1 | T2735U | modal_35_65 | logloss | 356 | 0.06433 | [0.02062, 0.11036] | [0.01091, 0.11751] | 1.000 | False |
| F2 | COV | all_35_65 | brier | 1090 | 0.00258 | [-0.00149, 0.00654] | [-0.00055, 0.00585] | 1.000 | False |
| F2 | COV | all_35_65 | logloss | 1090 | 0.00520 | [-0.00298, 0.01315] | [-0.00111, 0.01177] | 1.000 | False |
| F2 | COV | modal_35_65 | brier | 370 | 0.00222 | [-0.00096, 0.00558] | [-0.00019, 0.00485] | 1.000 | False |
| F2 | COV | modal_35_65 | logloss | 370 | 0.00445 | [-0.00193, 0.01117] | [-0.00041, 0.00971] | 1.000 | False |
| F2 | FULL | all_35_65 | brier | 1090 | 0.00289 | [-0.00229, 0.00816] | [-0.00209, 0.00807] | 1.000 | False |
| F2 | FULL | all_35_65 | logloss | 1090 | 0.00587 | [-0.00465, 0.01651] | [-0.00421, 0.01631] | 1.000 | False |
| F2 | FULL | modal_35_65 | brier | 370 | 0.00299 | [-0.00138, 0.00712] | [-0.00114, 0.00728] | 1.000 | False |
| F2 | FULL | modal_35_65 | logloss | 370 | 0.00603 | [-0.00275, 0.01438] | [-0.00231, 0.01468] | 1.000 | False |
| F2 | FULL_T2735U | all_35_65 | brier | 1090 | 0.00262 | [-0.00309, 0.00821] | [-0.00267, 0.00838] | 1.000 | False |
| F2 | FULL_T2735U | all_35_65 | logloss | 1090 | 0.00533 | [-0.00619, 0.01658] | [-0.00533, 0.01697] | 1.000 | False |
| F2 | FULL_T2735U | modal_35_65 | brier | 370 | 0.00248 | [-0.00213, 0.00706] | [-0.00186, 0.00693] | 1.000 | False |
| F2 | FULL_T2735U | modal_35_65 | logloss | 370 | 0.00502 | [-0.00430, 0.01430] | [-0.00369, 0.01399] | 1.000 | False |
| F2 | QB | all_35_65 | brier | 1090 | 0.00135 | [-0.00392, 0.00664] | [-0.00363, 0.00606] | 1.000 | False |
| F2 | QB | all_35_65 | logloss | 1090 | 0.00273 | [-0.00791, 0.01340] | [-0.00731, 0.01218] | 1.000 | False |
| F2 | QB | modal_35_65 | brier | 370 | 0.00156 | [-0.00260, 0.00589] | [-0.00207, 0.00534] | 1.000 | False |
| F2 | QB | modal_35_65 | logloss | 370 | 0.00312 | [-0.00527, 0.01185] | [-0.00421, 0.01075] | 1.000 | False |
| F2 | SCRIPT | all_35_65 | brier | 1090 | 0.00213 | [-0.00172, 0.00604] | [-0.00048, 0.00500] | 1.000 | False |
| F2 | SCRIPT | all_35_65 | logloss | 1090 | 0.00428 | [-0.00345, 0.01215] | [-0.00097, 0.01002] | 1.000 | False |
| F2 | SCRIPT | modal_35_65 | brier | 370 | 0.00227 | [-0.00090, 0.00545] | [0.00032, 0.00452] | 1.000 | False |
| F2 | SCRIPT | modal_35_65 | logloss | 370 | 0.00456 | [-0.00182, 0.01094] | [0.00063, 0.00906] | 1.000 | False |
| F2 | T2735U | all_35_65 | brier | 1090 | 0.00157 | [-0.00286, 0.00577] | [-0.00203, 0.00513] | 1.000 | False |
| F2 | T2735U | all_35_65 | logloss | 1090 | 0.00317 | [-0.00575, 0.01163] | [-0.00407, 0.01035] | 1.000 | False |
| F2 | T2735U | modal_35_65 | brier | 370 | 0.00141 | [-0.00250, 0.00515] | [-0.00134, 0.00413] | 1.000 | False |
| F2 | T2735U | modal_35_65 | logloss | 370 | 0.00282 | [-0.00502, 0.01034] | [-0.00270, 0.00829] | 1.000 | False |

- Best F1/F2 cell: HIST|F1|FULL|all_35_65|logloss (n=876, delta=-0.01070, q_BH=1.000).
- Hist score gate (both F1 & F2, Brier & log-loss, both clustered CIs < 0, BH q<=0.05): False.
- Creative t2735u univariate WF tests: 90 cells; best cell=CREATIVE|F2|pbp_qb_rush_epa_per_att_prior5 (n=466, mean_resid=0.07120, q_BH=1.000).

## 4. QB ATTD YES diagnostic (no market baseline available)
- F1 outcome-only model vs train base rate: n=664, games=272, hit_rate=0.1401, base_rate=0.1452, base_brier=0.1205, model_brier=0.1113, delta_brier=-0.00920 CI_gid=[-0.01812, -0.00039] CI_date=[-0.01822, -0.00036]; delta_logloss=-0.03372 CI_gid=[-0.05736, -0.01070].
- F2 outcome-only model vs train base rate: n=662, games=272, hit_rate=0.1344, base_rate=0.1426, base_brier=0.1164, model_brier=0.1137, delta_brier=-0.00278 CI_gid=[-0.00889, 0.00305] CI_date=[-0.00987, 0.00330]; delta_logloss=-0.00988 CI_gid=[-0.03260, 0.01316].
- QB ATTD outcome-only diagnostic vs train base rate; NOT a market-qualified EDGE/DEPLOYABLE cell because zero real-vig ATTD rows exist in allowed inputs.

## 5. F3 Dec-2026 real Kalshi asks and gate
- Derived week-16 QB rushing-yards real-ask panel: games=16, ET dates=5 (2026-12-24..2026-12-28), rows_spread_ok=158, settled_rows=12, settled_games=1, settled_et_dates=1.
- Pricing diagnostic all_35_65: n=46, games=15, ET dates=5, mean_ask=0.4954, mean_model_p=0.4854, mean_edge=-0.01008, mean_ev_post_fee=-0.03008, n_ev_positive=5 (games=5, dates=4).
- Pricing diagnostic modal_35_65: n=24, games=15, ET dates=5, mean_ask=0.5017, mean_model_p=0.4982, mean_edge=-0.00351, mean_ev_post_fee=-0.02351, n_ev_positive=5 (games=5, dates=4).
- Settled subset diagnostic (n=12, 1 game, 1 ET date): Brier model=0.08183 vs real ask=0.07973, log-loss model=0.30036 vs ask=0.29665, hit_rate=0.1667, taker ROI post fee (all YES)=-69.41%.
- F3 real-ask taker ROI gate on 15+ ET dates: pass=False (quote_time_log and results.jsonl contain zero settled KXNFL player-prop legs (KXNFLRSHYDS/KXNFLTD) over 15+ ET dates; quote_time_log has only KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME and results.jsonl has 0 settled KXNFL rows. Derived week-16 real-ask panel covers 16 games / 5 ET dates and only 1 settled game / 1 ET date, below the 15-date ROI gate.) EDGE cannot be certified without settled 15+ ET-date real asks.

## 6. Maker fill-conditional simulation (CoS-064 Guardrail 3)
- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: rows=9989, ET dates=10 (<15), sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL prop rows=0.
- Shadow diagnostic ALL_35_65_bid: n=1805, n_fill=361, fill_rate=0.2000, adverse_vs_all=-0.00443, ROI_fill_ceil=-1.77%.
- Shadow diagnostic ALL_35_65_bid1c: n=1805, n_fill=535, fill_rate=0.2964, adverse_vs_all=-0.01443, ROI_fill_ceil=-3.64%.
- No maker-ROI claim: shadow sim covers 10 ET dates (<15) and 0 NFL prop rows; quote_time_log has no NFL prop quotes.

## 7. Multiplicity, frozen evaluator, blind recompute
- Formal tests=138; BH q<=0.05=0; Holm q<=0.05=0; families={'creative_t2735u': 90, 'hist_score': 48}.
- frozen_evaluator on F2 FULL_T2735U primary 35-65c OOS: n=1090, brier_model=0.25210, brier_market=0.24949, brier_skill_vs_market=-0.01049, log_loss=0.69745, ece_10bin=0.05025, roi_post_fee=-0.0054.
- blind_recompute result=PROMOTE_OK (n_recomputed=1090); temp prediction CSV/claims deleted after evaluation.

## 8. Why it missed / Next hypothesis
- Why it missed: the real-vig closing/consensus main line already embeds QB mobility, designed rushing, game script and opponent coverage/blitz; the causal PBP scramble-rush and man/blitz features did not deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both folds. High-ask YES bands are absent in historical QB rushing-yards book rows (65-80c n=10, 75-89c n=0), and Dec-2026 NFL QB rushing-yards real Kalshi asks cover only 5 ET dates with 1 settled game (well below the 15-date gate). QB ATTD has no real-vig or real Kalshi ATTD market in the allowed inputs, so it cannot be tested vs B1_market_close.
- Next hypothesis: add pregame official injury/roster and coordinator/personnel news (timestamped before kickoff) that changes QB designed-run usage vs man/blitz looks, and re-test only on settled multi-date real Kalshi NFL QB rush/ATTD asks once 15+ ET dates accumulate.

## Guardrails & artifacts
- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.
- Artifacts: `fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage.py`, `fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage.json`, `fbq521_nfl_qb_scramble_rush_yds_attd_blitz_man_coverage.md`; temp prediction dumps deleted.
