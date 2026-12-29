# FBQ-547: NFL Two-High / Cover-2 Shell Defense Funnel -> Underneath Slot-WR & TE Receptions/Yards YES Hidden Locks (35-70c)

Generated: 2026-12-25T14:07:28Z (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.

## Bottom line
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- F1/F2 OOS beat B1_market_close pass: False. F3 real-ask taker ROI pass: False. Maker ROI pass: False; maker |Delta_AS| pass: False.
- Formal tests=94 (BH q<=0.05: 0; Holm q<=0.05: 0); B=2000 game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.

## 1. Data, fixed split, and guardrails
- Historical panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, markets=player_receptions + player_reception_yds, WR/TE, real-vig book rows 2023-2025. Rows loaded=23,988; after real-vig/spread filter=23,386; in 35-70c band=21,503 (under_role slot-WR proxy + TE=14,109); games=561; ET dates=145; players=350.
- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0; DNP excluded.
- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap; strict chronological date order asserted.
- Historical band by market (35-70c): {'player_reception_yds': 15553, 'player_receptions': 5950}; under_role by market: {'player_reception_yds': 10131, 'player_receptions': 3978}.
- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): quote_time_log rows=2,951,200, unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl settled binary=30,423; Nov 28-29 excluded rows=0; full coverage gate=True.
- NFL prop limitation (honest): quote_time_log has 0 NFL player-prop legs (series: [{'series': 'KXNFLSPREAD', 'rows': 64118, 'legs': 948}, {'series': 'KXNFLTOTAL', 'rows': 47424, 'legs': 703}, {'series': 'KXNFLGAME', 'rows': 4992, 'legs': 74}]); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL receptions/rec-yards real Kalshi asks are therefore taken from the derived 2026 week-16 rows (16 games, 5 ET dates, 476 rows in 35-70c band after spread<=0.05; settled rows=44 in 1 game(s)).

## 2. Causal two-high shell / depth-allowed / slot-TE funnel features (t2735u)
- Clean strictly-lagged role features: ADOT, short/deep target share, target share, targets, WOPR, route participation, snap share, receiving yards/receptions, prior contested/YAC rates, slot-WR proxy (prior ADOT<=10.5 or short-target-share>=0.40) and TE role, spread line context.
- New opponent two-high shell features from FTN participation 2023-2025 (strictly prior-5 team games): COVER_2, COVER_4, COVER_6, two-high rate (C2+C4+C6), two-high incl 2-Man, COVER_1, COVER_3, man/zone rate, light-box (<=6) and stacked-box (>=8) rates, avg box, avg pass rushers.
- New opponent depth-of-target-allowed and slot/TE target-funnel features: PBP 2023-2026 strictly prior-5 team games (allowed ADOT, short<=10 target rate, middle target rate, short-middle rate, deep>=20 allowed rate, completion rate, YAC per completion, EPA/pass, TE target rate, underneath and WR-underneath target rate); weekly nflverse 2020-2026 strictly prior-5 team games (TE target share, TE rec rate, TE/WR ADOT and yards/target, underneath target share allowed).
- Creative player PBP priors (2023-2026, strictly prior-5 own games): targets per game, short/middle/short-middle/deep target share, ADOT, YAC per reception, target share; plus shell x underneath interactions.
- Variants: PLATT, UNDER, SHELL, T2735U, FULL, FULL_T2735U. All use logit(B1_market_close) offset + L2 logistic; L2 selected by train-only chronological last-20%-date validation log-loss; fit fold-train only.

## 3. F1/F2 OOS vs B1_market_close (real-vig consensus_main)
| panel | market | fold | variant | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---:|---:|---|---|---:|---|
| all | player_reception_yds | F1 | FULL_T2735U | brier | 4993 | 0.00901 | [0.00377, 0.01469] | [0.00348, 0.01432] | 1.000 | False |
| all | player_reception_yds | F2 | FULL_T2735U | brier | 6098 | -0.00065 | [-0.00241, 0.00108] | [-0.00251, 0.00125] | 0.973 | False |
| all | player_reception_yds | F1 | FULL | brier | 4993 | 0.01057 | [0.00486, 0.01661] | [0.00416, 0.01695] | 1.000 | False |
| all | player_reception_yds | F2 | FULL | brier | 6098 | -0.00056 | [-0.00225, 0.00117] | [-0.00233, 0.00136] | 0.973 | False |
| all | player_reception_yds | F1 | PLATT | brier | 4993 | 0.00124 | [-0.00089, 0.00340] | [-0.00101, 0.00335] | 1.000 | False |
| all | player_reception_yds | F2 | PLATT | brier | 6098 | 0.00031 | [-0.00050, 0.00117] | [-0.00038, 0.00108] | 1.000 | False |
| all | player_reception_yds | F1 | SHELL | brier | 4993 | 0.00186 | [-0.00024, 0.00399] | [0.00004, 0.00379] | 1.000 | False |
| all | player_reception_yds | F2 | SHELL | brier | 6098 | 0.00042 | [-0.00109, 0.00187] | [-0.00111, 0.00195] | 1.000 | False |
| all | player_reception_yds | F1 | T2735U | brier | 4993 | 0.00251 | [-0.00005, 0.00512] | [-0.00014, 0.00512] | 1.000 | False |
| all | player_reception_yds | F2 | T2735U | brier | 6098 | -0.00162 | [-0.00314, -0.00012] | [-0.00284, -0.00036] | 0.310 | True |
| all | player_reception_yds | F1 | UNDER | brier | 4993 | 0.00664 | [0.00208, 0.01101] | [0.00241, 0.01072] | 1.000 | False |
| all | player_reception_yds | F2 | UNDER | brier | 6098 | 0.00026 | [-0.00125, 0.00168] | [-0.00114, 0.00167] | 1.000 | False |
| all | player_receptions | F1 | FULL_T2735U | brier | 2042 | 0.00421 | [0.00099, 0.00733] | [0.00087, 0.00750] | 1.000 | False |
| all | player_receptions | F2 | FULL_T2735U | brier | 2179 | 0.00004 | [-0.00150, 0.00165] | [-0.00135, 0.00146] | 1.000 | False |
| all | player_receptions | F1 | FULL | brier | 2042 | 0.00396 | [0.00092, 0.00701] | [0.00087, 0.00695] | 1.000 | False |
| all | player_receptions | F2 | FULL | brier | 2179 | 0.00020 | [-0.00128, 0.00170] | [-0.00116, 0.00157] | 1.000 | False |
| all | player_receptions | F1 | PLATT | brier | 2042 | 0.00201 | [0.00018, 0.00373] | [0.00038, 0.00377] | 1.000 | False |
| all | player_receptions | F2 | PLATT | brier | 2179 | 0.00063 | [-0.00003, 0.00134] | [-0.00001, 0.00121] | 1.000 | False |
| all | player_receptions | F1 | SHELL | brier | 2042 | 0.00462 | [0.00220, 0.00710] | [0.00186, 0.00727] | 1.000 | False |
| all | player_receptions | F2 | SHELL | brier | 2179 | 0.00132 | [0.00019, 0.00248] | [0.00008, 0.00251] | 1.000 | False |
| all | player_receptions | F1 | T2735U | brier | 2042 | 0.00414 | [0.00093, 0.00737] | [0.00070, 0.00759] | 1.000 | False |
| all | player_receptions | F2 | T2735U | brier | 2179 | -0.00087 | [-0.00193, 0.00025] | [-0.00193, 0.00024] | 0.577 | False |
| all | player_receptions | F1 | UNDER | brier | 2042 | 0.00461 | [0.00129, 0.00790] | [0.00161, 0.00765] | 1.000 | False |
| all | player_receptions | F2 | UNDER | brier | 2179 | -0.00025 | [-0.00136, 0.00082] | [-0.00114, 0.00064] | 0.973 | False |
| under_role | player_reception_yds | F1 | FULL_T2735U | brier | 3283 | 0.01970 | [0.01204, 0.02740] | [0.01125, 0.02812] | 1.000 | False |
| under_role | player_reception_yds | F2 | FULL_T2735U | brier | 3999 | 0.00022 | [-0.00223, 0.00260] | [-0.00237, 0.00282] | 1.000 | False |
| under_role | player_receptions | F1 | FULL_T2735U | brier | 1376 | 0.01012 | [0.00474, 0.01545] | [0.00476, 0.01609] | 1.000 | False |
| under_role | player_receptions | F2 | FULL_T2735U | brier | 1467 | 0.00114 | [-0.00112, 0.00343] | [-0.00088, 0.00326] | 1.000 | False |

- Best estimable hist cell: HIST|all|F2|player_reception_yds|T2735U|35_70|logloss n=6098 delta=-0.00326 q_BH=0.310.
- Creative t2735u univariate WF cells: 38; BH q<=0.05 among all formal tests=0, Holm=0.

## 4. F3 Dec-2026 real Kalshi ask diagnostics
- Band 35-70c (player_reception_yds): n=311 games=16 ET dates=5 mean_ask=0.5220 mean_model_p=0.5214 mean_edge=-0.0006 mean_ev_post_fee=-0.0206 ev_positive_rows=105 games=14 dates=4.
- Band 35-70c (player_receptions): n=165 games=14 ET dates=4 mean_ask=0.5136 mean_model_p=0.4818 mean_edge=-0.0318 mean_ev_post_fee=-0.0518 ev_positive_rows=6 games=3 dates=3.
- Band 35-70c (ALL): n=476 games=16 ET dates=5 mean_ask=0.5191 mean_model_p=0.5077 mean_edge=-0.0114 mean_ev_post_fee=-0.0314 ev_positive_rows=111 games=15 dates=4.
- Settled subset diagnostic (n=44, 1 game, 1 ET date): Brier model=0.22978 vs real ask=0.22631, log-loss model=0.65153 vs ask=0.64475, hit rate=0.4091, taker ROI post fee (all YES)=-29.02%.
- F3 real-ask taker ROI gate on 15+ ET dates: pass=False (quote_time_log and results.jsonl contain zero settled KXNFL player-prop legs over 15+ ET dates; derived week-16 real-ask panel has only 5 ET dates (Dec 24-28) and 1 settled game (HOU_PHI), below the 15-date gate).

## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)
- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: ok=True, shadow rows=9989, ET dates=10 (<15 => diagnostic only), sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0 => no maker claim made.
- Diagnostic cells: {"ALL_35_70_bid": {"n": 2246, "n_fill": 435, "fill_rate": 0.19367764915405164, "adverse_vs_all": -0.010735816419483957, "roi_fill_ceil": -0.010551201786261559, "n_dates": 10, "ci_gid_roi": [-0.12261755532375145, 0.10590048413776568], "ci_date_roi": [-0.11106881732587981, 0.08273487645641933]}, "ALL_35_70_bid1c": {"n": 2246, "n_fill": 648, "fill_rate": 0.28851291184327693, "adverse_vs_all": -0.02255999692182531, "roi_fill_ceil": -0.03411426222770242, "n_dates": 10, "ci_gid_roi": [-0.11397548449954194, 0.04429883005815681], "ci_date_roi": [-0.09706671351867215, 0.021894409453815232]}}

## 6. Frozen evaluator & blind recompute (F2 FULL_T2735U primary 35-70c OOS)
- frozen_evaluator: n=8277, brier_model=0.24686, brier_market=0.24733, brier_skill_vs_market=0.00191, log_loss=0.68679, ece_10bin=0.03485, roi_post_fee=-0.08874.
- blind_recompute result=PROMOTE_OK (n_recomputed=8277); temp prediction dumps deleted.

## 7. Why it missed / Next hypothesis
- Why it missed: the real-vig closing/consensus_main line already prices the defensive shell, depth-of-target allowed and slot/TE target funnel; the causal two-high shell / funnel features did not deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both folds. The Dec-2026 NFL prop real-ask panel has only 5 ET dates (not 15+) and 1 settled game (HOU_PHI), so the F3 real-ask ROI gate is structurally untestable here.
- Next hypothesis: build a pregame alignment/slot-formation feed (true slot snap share from player tracking) and test only on settled multi-date real Kalshi NFL prop asks once 15+ ET dates accumulate; test alt-ladder relative pricing vs Kalshi main line rather than beating consensus closing main lines.

## Guardrails & artifacts
- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.
- Artifacts: `fbq547_nfl_slot_wr_te_middle_field_open_cover2_shell_receptions.py`, `fbq547_nfl_slot_wr_te_middle_field_open_cover2_shell_receptions.json`, `fbq547_nfl_slot_wr_te_middle_field_open_cover2_shell_receptions.md`; temp prediction dumps deleted.
