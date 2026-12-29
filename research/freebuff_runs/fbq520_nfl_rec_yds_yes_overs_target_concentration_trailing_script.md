# FBQ-520: NFL Receiving Yards YES Overs — Target-Share Concentration × Trailing-Script Pass Volume × Man-vs-Zone Coverage

Generated: 2026-12-25T08:34:59Z (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.

## Bottom line
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- F1/F2 OOS beat B1_market_close pass: False. F3 real-ask taker ROI pass: False. Maker ROI pass: False; maker |Delta_AS| pass: False.
- Formal tests=70 (BH q<=0.05: 0; Holm q<=0.05: 0); B=2000 game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.

## 1. Data, fixed split, and guardrails
- Historical panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, market=player_reception_yds, WR/TE, real-vig book contract rows, 2023-2025. Rows loaded=16,473; after real-vig/invalid filter=16,254 (dropped=219); games=561; ET dates=145; players=349.
- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0.
- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; strict chronological date order asserted.
- Bands (YES over ask): 35-65c and 75-89c. Historical available rows after spread<=0.05: 35-65c n=15454 ({'2023': 4404, '2024': 4953, '2025': 6097}); 75-89c n=0 (raw WR/TE book rows in 75-89c before spread filter=163; alt-line vig proxy >0.05 excludes them), so 75-89c is not estimable in F1/F2.
- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): quote_time_log rows=2,951,200, unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl settled binary=30,423; Nov 28-29 excluded rows=0; full coverage gate=True.
- NFL prop limitation (honest): quote_time_log has 0 NFL player-prop legs (series: [{'series': 'KXNFLSPREAD', 'rows': 64118, 'legs': 948}, {'series': 'KXNFLTOTAL', 'rows': 47424, 'legs': 703}, {'series': 'KXNFLGAME', 'rows': 4992, 'legs': 74}]); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL receiving-yards real Kalshi asks are therefore taken from the derived 2026 week-16 rows (16 games, 5 ET dates, 1032 rows after spread<=0.05; settled rows=108 in 1 game(s)).

## 2. Causal features and creative t2735u PBP variables
- Clean strictly-lagged features: target share, air-yards share, WOPR, ADOT, route participation, receiving yards, snap share, team pass rate, red-zone/neutral target shares, vacated target share, WR1-out prior game, deep/contested/YAC rates, opponent pressure/blitz/stacked-box/ADOT-allowed/deep-allowed/YAC-allowed, physicality WR-vs-CB / grabby-secondary, spread/implied-total/weather/rest context.
- Creative PBP/DuckDB features (t2735u) built strictly pre-tip from local play-by-play 2023-2026 and participation 2023-2025 (prior-5 game rolling, shifted by game): player target share/concentration, ADOT, deep-target share, YAC per reception, yards-per-route-run proxy; team top-2 WR/TE target share, target HHI, WR1 share, teammate-out cascade proxy; team trailing-script (score diff <= -7) pass rate, pass rate, plays; underdog(spread>=+4.5) x trailing pass rate; opponent man/zone/cover1/cover3 rates, yards per pass allowed vs man/zone, deep allowed vs man, opponent-man x ADOT and opponent-zone x YPRR interactions.
- Variants: TC, SCRIPT, COV, FULL, T2735U, FULL_T2735U. All use logit(B1_market_close) offset + L2 logistic; L2 selected by train-only chronological last-20%-date validation log-loss over [1000.0, 5000.0], fit fold-train only.

## 3. F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main)
| fold | variant | band | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---:|---:|---|---|---:|---|
| F1 | COV | 35_65 | brier | 4953 | 0.00046 | [-0.00117, 0.00212] | [-0.00121, 0.00220] | 0.994 | False |
| F1 | COV | 35_65 | logloss | 4953 | 0.00094 | [-0.00234, 0.00425] | [-0.00243, 0.00443] | 0.994 | False |
| F2 | COV | 35_65 | brier | 6097 | 0.00068 | [-0.00029, 0.00182] | [-0.00028, 0.00180] | 0.994 | False |
| F2 | COV | 35_65 | logloss | 6097 | 0.00136 | [-0.00060, 0.00364] | [-0.00057, 0.00360] | 0.994 | False |
| F1 | FULL_T2735U | 35_65 | brier | 4953 | -0.00017 | [-0.00242, 0.00207] | [-0.00240, 0.00199] | 0.994 | False |
| F1 | FULL_T2735U | 35_65 | logloss | 4953 | -0.00035 | [-0.00491, 0.00420] | [-0.00484, 0.00402] | 0.994 | False |
| F2 | FULL_T2735U | 35_65 | brier | 6097 | 0.00038 | [-0.00147, 0.00222] | [-0.00139, 0.00244] | 0.994 | False |
| F2 | FULL_T2735U | 35_65 | logloss | 6097 | 0.00078 | [-0.00296, 0.00447] | [-0.00279, 0.00492] | 0.994 | False |
| F1 | FULL | 35_65 | brier | 4953 | -0.00006 | [-0.00226, 0.00218] | [-0.00224, 0.00192] | 0.994 | False |
| F1 | FULL | 35_65 | logloss | 4953 | -0.00012 | [-0.00455, 0.00439] | [-0.00452, 0.00390] | 0.994 | False |
| F2 | FULL | 35_65 | brier | 6097 | 0.00054 | [-0.00118, 0.00235] | [-0.00138, 0.00277] | 0.994 | False |
| F2 | FULL | 35_65 | logloss | 6097 | 0.00110 | [-0.00237, 0.00473] | [-0.00277, 0.00557] | 0.994 | False |
| F1 | SCRIPT | 35_65 | brier | 4953 | 0.00046 | [-0.00122, 0.00211] | [-0.00119, 0.00215] | 0.994 | False |
| F1 | SCRIPT | 35_65 | logloss | 4953 | 0.00093 | [-0.00246, 0.00423] | [-0.00240, 0.00434] | 0.994 | False |
| F2 | SCRIPT | 35_65 | brier | 6097 | 0.00032 | [-0.00065, 0.00126] | [-0.00055, 0.00118] | 0.994 | False |
| F2 | SCRIPT | 35_65 | logloss | 6097 | 0.00064 | [-0.00131, 0.00251] | [-0.00111, 0.00237] | 0.994 | False |
| F1 | T2735U | 35_65 | brier | 4953 | 0.00067 | [-0.00174, 0.00296] | [-0.00188, 0.00312] | 0.994 | False |
| F1 | T2735U | 35_65 | logloss | 4953 | 0.00134 | [-0.00354, 0.00604] | [-0.00378, 0.00632] | 0.994 | False |
| F2 | T2735U | 35_65 | brier | 6097 | 0.00024 | [-0.00092, 0.00137] | [-0.00070, 0.00121] | 0.994 | False |
| F2 | T2735U | 35_65 | logloss | 6097 | 0.00048 | [-0.00185, 0.00274] | [-0.00142, 0.00242] | 0.994 | False |
| F1 | TC | 35_65 | brier | 4953 | -0.00023 | [-0.00198, 0.00149] | [-0.00215, 0.00176] | 0.994 | False |
| F1 | TC | 35_65 | logloss | 4953 | -0.00046 | [-0.00398, 0.00300] | [-0.00433, 0.00354] | 0.994 | False |
| F2 | TC | 35_65 | brier | 6097 | 0.00166 | [0.00015, 0.00318] | [0.00035, 0.00309] | 0.994 | False |
| F2 | TC | 35_65 | logloss | 6097 | 0.00332 | [0.00031, 0.00638] | [0.00069, 0.00621] | 0.994 | False |

- Best F1/F2 delta cell: HIST|F1|TC|35_65|logloss n=4953, delta=-0.00046, q_BH=0.994.
- Hist score pass (both F1 & F2, Brier and log-loss, both clustered CIs < 0, BH q<=0.05): False.
- Creative t2735u univariate WF tests: 46 cells; best residual signal: CREATIVE|F1|pbp_underdog_x_trailpass delta=0.0517.

## 4. F3 Dec-2026 real Kalshi asks and gate
- Derived week-16 real-ask panel: games=16, ET dates=5 (2026-12-24..2026-12-28), rows spread<=0.05=1032, settled rows=108 (['2026_16_HOU_PHI']).
- Pricing 35_65: n=343, games=16, dates=5, mean_ask=0.4981, mean_model_p=0.4976, mean_edge=-0.0005, mean_EV_post_fee=-0.0205, EV>0 rows=101 across 14 games/4 dates.
- Pricing 75_89: n=115, games=14, dates=4, mean_ask=0.8136, mean_model_p=0.8001, mean_edge=-0.0135, mean_EV_post_fee=-0.0296, EV>0 rows=10 across 6 games/2 dates.
- Settled subset diagnostic (n=108, 1 game, 1 ET date): Brier model=0.14382 vs real ask=0.14121, log-loss model=0.44394 vs ask=0.43741, hit rate=0.2222, taker ROI post fee (all YES)=-57.70%.
- F3 real-ask taker ROI gate on 15+ ET dates: pass=False (quote_time_log and results.jsonl contain zero settled KXNFL player-prop legs over 15+ ET dates; derived week-16 real-ask panel has only 1 settled game / 1 ET date, below the 15-date gate). EDGE cannot be certified without settled 15+ ET-date real asks.

## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)
- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: rows=9989, ET dates=10 (<15), sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL prop rows=0.
- Shadow diagnostic ALL_35_65_bid: n=1805, n_fill=361, fill_rate=0.2000, adverse_vs_all=-0.0044, ROI_fill_ceil=-1.77%.
- Shadow diagnostic ALL_35_65_bid1c: n=1805, n_fill=535, fill_rate=0.2964, adverse_vs_all=-0.0144, ROI_fill_ceil=-3.64%.
- No maker-ROI claim: shadow sim covers 10 ET dates (<15) and 0 NFL prop rows; quote_time_log has no NFL prop quotes.

## 6. Multiplicity, frozen evaluator, blind recompute
- Formal tests=70; BH q<=0.05=0; Holm q<=0.05=0; families={'creative_t2735u': 46, 'hist_score': 24}.
- frozen_evaluator on F2 FULL_T2735U primary 35-65c OOS: n=6097, brier_model=0.24992, brier_market=0.24954, brier_skill_vs_market=-0.00153, log_loss=0.69301, ece_10bin=0.04340, roi_post_fee=-0.08707.
- blind_recompute result=PROMOTE_OK (n_recomputed=6097); temp prediction CSV/claims deleted after evaluation.

## 7. Why it missed / Next hypothesis
- Why it missed: the real-vig closing/consensus main line already embeds target share, role, game script and opponent coverage; the causal PBP concentration/script/man-zone features did not deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both folds. The targeted 75-89c band has 0 rows after the real-vig spread<=0.05 filter across 2023-2025 (163 raw WR/TE rows before the filter), and Dec-2026 NFL receiving-yards real Kalshi prop quotes are unavailable in quote_time_log and results.jsonl with only 1 settled week-16 game, so the F3 15-ET-date ROI gate is structurally untestable here.
- Next hypothesis: build a pregame injury-report/active-roster cascade feed (official WR1/WR2 OUT status before kickoff) and test it only on settled multi-date real Kalshi NFL prop asks once 15+ ET dates accumulate; meanwhile focus on alt-ladder relative pricing vs Kalshi main line rather than beating consensus closing main lines.

## Guardrails & artifacts
- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.
- Artifacts: `fbq520_nfl_rec_yds_yes_overs_target_concentration_trailing_script.py`, `fbq520_nfl_rec_yds_yes_overs_target_concentration_trailing_script.json`, `fbq520_nfl_rec_yds_yes_overs_target_concentration_trailing_script.md`; temp prediction dumps deleted.
