# FBQ-580: NFL Hidden Box-Score Luck (Unrealized Air-Yards, Drop/Catch-Rate Over-Expected Regression, RZ-TD Conversion Luck) on WR/TE Receiving Yards & Receptions

Generated: 2026-12-25T18:51:45Z (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.

## Bottom line
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- F1/F2 OOS beat B1_market_close pass: False. F3 real-ask taker ROI pass: False. Maker ROI pass: False; maker |Delta_AS| pass: False.
- Formal tests=104 (BH q<=0.05: 0; Holm q<=0.05: 0); B=2000 game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.

## 1. Data, fixed split, and guardrails
- Historical panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, markets=player_receptions + player_reception_yds, WR/TE, real-vig book rows 2023-2025. Rows loaded=23,988; after real-vig/spread filter=23,386; in 35-70c band=21,503; games=561; dates=145; players=350.
- Historical band by market: {'player_reception_yds': 15553, 'player_receptions': 5950}; by position: {'TE': 6131, 'WR': 15372}; seasons: {'2023': 6191, '2024': 7035, '2025': 8277}.
- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0; DNP excluded.
- Expanding walk-forward: F1 train 2023->test 2024; F2 train 2023-24->test 2025; zero gid overlap; strict chronological date order asserted. Local prop odds only cover 2023-2025; no 2018-2022 NFL prop market prices exist locally.
- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): quote_time_log rows=2,969,682, unique legs=65,534, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl settled binary=30,425; Nov 28-29 excluded rows=0; full coverage gate=True.
- NFL prop limitation: quote_time_log has 0 NFL player-prop legs (series: [{'series': 'KXNFLSPREAD', 'rows': 65566, 'legs': 1002}, {'series': 'KXNFLTOTAL', 'rows': 48488, 'legs': 741}, {'series': 'KXNFLGAME', 'rows': 5104, 'legs': 78}]); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL prop real Kalshi asks are taken from derived 2026 week-16 rows (16 games, 5 ET dates, 476 rows in 35-70c band after spread<=0.05, settled rows=0).

## 2. Causal hidden box-score luck features (t2735u)
- Unrealized air-yards: PBP air_yards summed minus receiving yards on pass targets, per game and per target, empirical-Bayes shrunk (k=4) toward position-season prior mean; ratio over rec yards.
- Catch-rate over expected: complete_pass minus prior-season depth-bin expected completion rate per target, shrunk; recent-3 minus prior-8 difference captures mean reversion.
- YAC over expected and receiving-yards over expected per target from prior-season depth-bin YAC rates.
- RZ-target-to-TD luck: red-zone (yardline_100<=20) targets, TD over expected RZ TD rate, RZ TD residual per RZ target, shrunk; RZ target share.
- All PBP windows are strictly prior-5 player games (shift 1, chronological by season/week/game). Variants: PLATT, ROLE, LUCK, LUCK_X, FULL anchored on logit(B1_market_close) with train-only chronological L2 selection.

## 3. F1/F2 OOS vs B1_market_close (real-vig consensus_main)
| panel | market | fold | variant | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---:|---:|---|---|---:|---|
| TE | player_reception_yds | F1 | FULL | brier | 1392 | 0.01880 | [0.00551, 0.03226] | [0.00606, 0.03157] | 1.000 | False |
| TE | player_reception_yds | F2 | FULL | brier | 1785 | -0.00230 | [-0.00577, 0.00150] | [-0.00503, 0.00067] | 1.000 | False |
| TE | player_receptions | F1 | FULL | brier | 587 | 0.00647 | [-0.00156, 0.01442] | [-0.00036, 0.01342] | 1.000 | False |
| TE | player_receptions | F2 | FULL | brier | 693 | -0.00047 | [-0.00315, 0.00207] | [-0.00314, 0.00212] | 1.000 | False |
| WR | player_reception_yds | F1 | FULL | brier | 3601 | 0.00085 | [-0.00199, 0.00382] | [-0.00194, 0.00361] | 1.000 | False |
| WR | player_reception_yds | F2 | FULL | brier | 4313 | 0.00074 | [-0.00132, 0.00281] | [-0.00124, 0.00283] | 1.000 | False |
| WR | player_receptions | F1 | FULL | brier | 1455 | 0.00150 | [-0.00094, 0.00401] | [-0.00051, 0.00350] | 1.000 | False |
| WR | player_receptions | F2 | FULL | brier | 1486 | -0.00094 | [-0.00314, 0.00120] | [-0.00289, 0.00101] | 1.000 | False |
| all | player_reception_yds | F1 | FULL | brier | 4993 | 0.01118 | [0.00524, 0.01664] | [0.00570, 0.01673] | 1.000 | False |
| all | player_reception_yds | F2 | FULL | brier | 6098 | 0.00009 | [-0.00162, 0.00192] | [-0.00144, 0.00157] | 1.000 | False |
| all | player_reception_yds | F1 | LUCK_X | brier | 4993 | 0.00012 | [-0.00133, 0.00164] | [-0.00162, 0.00177] | 1.000 | False |
| all | player_reception_yds | F2 | LUCK_X | brier | 6098 | 0.00015 | [-0.00130, 0.00152] | [-0.00089, 0.00120] | 1.000 | False |
| all | player_reception_yds | F1 | LUCK | brier | 4993 | 0.00035 | [-0.00141, 0.00214] | [-0.00159, 0.00218] | 1.000 | False |
| all | player_reception_yds | F2 | LUCK | brier | 6098 | -0.00051 | [-0.00217, 0.00112] | [-0.00182, 0.00091] | 1.000 | False |
| all | player_reception_yds | F1 | PLATT | brier | 4993 | 0.00124 | [-0.00081, 0.00338] | [-0.00113, 0.00317] | 1.000 | False |
| all | player_reception_yds | F2 | PLATT | brier | 6098 | 0.00031 | [-0.00052, 0.00113] | [-0.00043, 0.00108] | 1.000 | False |
| all | player_reception_yds | F1 | ROLE | brier | 4993 | 0.00664 | [0.00226, 0.01097] | [0.00241, 0.01069] | 1.000 | False |
| all | player_reception_yds | F2 | ROLE | brier | 6098 | 0.00026 | [-0.00115, 0.00167] | [-0.00117, 0.00169] | 1.000 | False |
| all | player_receptions | F1 | FULL | brier | 2042 | 0.00815 | [0.00322, 0.01326] | [0.00324, 0.01310] | 1.000 | False |
| all | player_receptions | F2 | FULL | brier | 2179 | -0.00058 | [-0.00191, 0.00074] | [-0.00184, 0.00060] | 1.000 | False |
| all | player_receptions | F1 | LUCK_X | brier | 2042 | 0.00179 | [-0.00057, 0.00422] | [-0.00021, 0.00383] | 1.000 | False |
| all | player_receptions | F2 | LUCK_X | brier | 2179 | 0.00080 | [-0.00156, 0.00330] | [-0.00157, 0.00316] | 1.000 | False |
| all | player_receptions | F1 | LUCK | brier | 2042 | 0.00185 | [-0.00042, 0.00402] | [0.00013, 0.00361] | 1.000 | False |
| all | player_receptions | F2 | LUCK | brier | 2179 | -0.00034 | [-0.00143, 0.00077] | [-0.00132, 0.00067] | 1.000 | False |
| all | player_receptions | F1 | PLATT | brier | 2042 | 0.00201 | [0.00028, 0.00383] | [0.00032, 0.00374] | 1.000 | False |
| all | player_receptions | F2 | PLATT | brier | 2179 | 0.00063 | [-0.00004, 0.00134] | [0.00000, 0.00124] | 1.000 | False |
| all | player_receptions | F1 | ROLE | brier | 2042 | 0.00461 | [0.00112, 0.00786] | [0.00133, 0.00788] | 1.000 | False |
| all | player_receptions | F2 | ROLE | brier | 2179 | -0.00025 | [-0.00131, 0.00084] | [-0.00119, 0.00062] | 1.000 | False |

- Best estimable hist cell: HIST|TE|F2|player_reception_yds|FULL|35_70|logloss n=1785 delta=-0.00465 q_BH=1.000.
- Creative t2735u univariate WF cells: 48; BH q<=0.05 among all formal tests=0, Holm=0.

## 4. F3 Dec-2026 real Kalshi ask diagnostics + ATTD diagnostic
- Band 35-70c (player_reception_yds): n=311 games=16 ET dates=5 mean_ask=0.5220 mean_model_p=0.5557 mean_edge=0.0337 mean_ev_post_fee=0.0137 ev_positive_rows=205 games=15 dates=4.
- Band 35-70c (player_receptions): n=165 games=14 ET dates=4 mean_ask=0.5136 mean_model_p=0.4977 mean_edge=-0.0158 mean_ev_post_fee=-0.0358 ev_positive_rows=21 games=10 dates=4.
- Band 35-70c (ALL): n=476 games=16 ET dates=5 mean_ask=0.5191 mean_model_p=0.5356 mean_edge=0.0165 mean_ev_post_fee=-0.0035 ev_positive_rows=226 games=15 dates=4.
- F3 real-ask taker ROI gate on 15+ ET dates: pass=False (Dec-2026 derived Kalshi NFL prop panel (5 ET dates, Dec 24-28) contains 0 settled outcomes (week-16 games not final in local weekly file); quote_time_log has 0 NFL player-prop legs and results.jsonl has 0 settled KXNFL rows, so the 15+ ET-date real-ask taker ROI gate is structurally untestable here).
- ATTD calibration diagnostic (F1, no market prices, not gate-eligible): n_test=3180, hit=0.1969, base=0.1818, Brier model=0.15074 vs base=0.15833 (skill=0.00760), log-loss model=0.47253 vs base=0.49676 (skill=0.02423).
- ATTD calibration diagnostic (F2, no market prices, not gate-eligible): n_test=3208, hit=0.1923, base=0.1892, Brier model=0.14805 vs base=0.15535 (skill=0.00730), log-loss model=0.46661 vs base=0.48962 (skill=0.02301).
- ATTD market prices do not exist in local allowed inputs: clean parquet and odds_hist NFL props are only receptions/receiving yards/rush yards; quote_time_log NFL series are only KXNFLGAME/KXNFLSPREAD/KXNFLTOTAL; results.jsonl has 0 KXNFL rows. ATTD is calibration diagnostic only, never a B1_market_close claim.

## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)
- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: ok=True, shadow rows=9989, ET dates=10 (<15 => diagnostic only), sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0 => no maker claim made.
- Diagnostic cells: {"ALL_35_70_bid": {"n": 2246, "n_fill": 435, "fill_rate": 0.19367764915405164, "adverse_vs_all": -0.010735816419483957, "roi_fill_ceil": -0.010551201786261559, "n_dates": 10, "ci_gid_roi": [-0.11962523855708608, 0.09982452286076339], "ci_date_roi": [-0.11063126897877465, 0.08359683512409782]}, "ALL_35_70_bid1c": {"n": 2246, "n_fill": 648, "fill_rate": 0.28851291184327693, "adverse_vs_all": -0.02255999692182531, "roi_fill_ceil": -0.03411426222770242, "n_dates": 10, "ci_gid_roi": [-0.11350273065161012, 0.04291105091920053], "ci_date_roi": [-0.09942007890981634, 0.019985311626289044]}}

## 6. Frozen evaluator & blind recompute (F2 FULL primary 35-70c OOS)
- frozen_evaluator: n=8277, brier_model=0.24724, brier_market=0.24733, brier_skill_vs_market=0.00034, log_loss=0.68756, ece_10bin=0.04109, roi_post_fee=-0.08874.
- blind_recompute result=PROMOTE_OK (n_recomputed=8277); temp prediction dumps deleted.

## 7. Why it missed / Next hypothesis
- Why it missed: the real-vig closing/consensus_main line already prices air-yards volume, catch-rate and RZ usage; empirical-Bayes shrunk hidden-luck residuals did not deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both F1 and F2. The Dec-2026 NFL prop real-ask panel has only 5 ET dates and 0 settled outcomes, and no ATTD market prices exist, so F3 ROI gates are structurally untestable here.
- Next hypothesis: test hidden-luck residuals only on settled multi-date real Kalshi NFL prop asks once 15+ ET dates accumulate, and compare alternative prop ladders or ATTD once real ATTD asks exist.

## Guardrails & artifacts
- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.
- Artifacts: `fbq580_feat_nfl_hidden_luck_air_yards_catchable_target_regression.py`, `fbq580_feat_nfl_hidden_luck_air_yards_catchable_target_regression.json`, `fbq580_feat_nfl_hidden_luck_air_yards_catchable_target_regression.md`; temp prediction dumps deleted.
