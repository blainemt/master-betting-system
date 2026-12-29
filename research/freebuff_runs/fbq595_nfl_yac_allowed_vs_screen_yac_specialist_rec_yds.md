# FBQ-595: NFL YAC Mismatch — Opponent Missed-Tackle / YAC-Allowed Rate × High-YAC WR/RB Screen Specialists -> Rec-Yds YES (35-70c)

Generated: 2026-12-25T22:28:44Z (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.

## Bottom line
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- F1/F2 OOS beat B1_market_close (real-vig consensus_main): False. Mandatory dual baseline vs BOTH B1_market_close AND Kalshi mid on F1/F2: False (historical Kalshi-mid baseline available=False). F3 real-ask taker ROI pass on 15+ ET dates: False. Maker ROI pass: False; maker |Delta_AS| pass: False.
- Formal tests=120 (BH q<=0.05: 0; Holm q<=0.05: 0); B=2000 game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.

## 1. Data, fixed split, and guardrails
- Historical panel: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, market=player_reception_yds, WR/RB, real-vig book contract rows, 2023-2025. Rows loaded=16,500; after real-vig/invalid filter=16,320 (dropped=180); games=561; ET dates=145; players=381.
- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0.
- Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025; zero gid overlap; strict chronological date order asserted.
- Band (YES over ask): 35-70c. Historical available rows after spread<=0.05: 35-70c n=15541 ({'2023': 4589, '2024': 4960, '2025': 5992}).
- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): quote_time_log rows=2,985,974, unique legs=65,572, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl settled binary=30,425; Nov 28-29 excluded rows=0; full coverage gate=True.
- NFL prop limitation (honest): quote_time_log has 0 NFL player-prop legs (series: [{'series': 'KXNFLSPREAD', 'rows': 66922, 'legs': 1002}, {'series': 'KXNFLTOTAL', 'rows': 49476, 'legs': 741}, {'series': 'KXNFLGAME', 'rows': 5208, 'legs': 78}]); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL receiving-yards real Kalshi asks are taken from the derived 2026 week-16 rows (games=16, ET dates=5 (2026-12-24..2026-12-28), rows spread<=0.05=801, ET date mismatches vs clean date=0, settled rows=77 in 1 game(s); DNP excluded in settled games=20).

## 2. Causal YAC-mismatch features and creative t2735u variables
- Clean strictly-lagged features: target share, air-yards share, WOPR, ADOT, route participation, receiving yards, snap share, team pass rate, player YAC/reception prior, short/deep/contested target shares, opponent YAC allowed/ADOT allowed/deep allowed/stacked-box/pressure/blitz/sack, physicality YAC x soft-tackling and grabby-secondary, spread/implied-total/weather/rest context.
- Causal YAC-mismatch priors built strictly pre-tip (rolling prior-5/10 games, shifted by game; 2026 week-16 uses last-5 games through week 15): nflverse PBP 2023-2026 supplies player YAC per reception, YAC-over-expected (YAC - xyac_mean_yardage), short (air_yards<=5) / screen (air_yards<=0) / deep target shares, explosive-YAC rate and broken-tackle rate, plus opponent YAC allowed per reception/target, YAC-over-expected allowed, broken-tackle allowed rate, explosive-YAC allowed rate and YAC share of pass yards; nflverse weekly player stats 2020-2026 extend player YAC-per-reception and opponent YAC-allowed priors to 2020-2022 history.
- Missed-tackle / soft-tackling proxy: opponent YAC-over-expected per reception allowed and opponent broken-tackle rate (YAC-over-expected >= 4 yards) allowed. Screen-specialist proxy: player prior short/screen target share x prior YAC per reception.
- Interaction / creative t2735u features: player_yac x opp_yac_allowed, player_yacoe x opp_yacoe_allowed, player_yacoe x opp_broken_tackle, screen_share x opp_broken_tackle, short_share x opp_yac_allowed, RB_screen x opp_yac_allowed, weekly long-history mismatch, clean YAC x opp soft-tackling, RB screen specialist, YACOE x implied total, opp soft-tackling x underdog, screen share x implied total, plus team pass rate / plays / deep rate / trailing pass rate / pass_oe context.
- Variants: PLAYER_YAC, OPP_YAC, MISMATCH, FULL, T2735U, FULL_T2735U. All use logit(B1_market_close) offset + L2 logistic; L2 selected by train-only chronological last-20%-date validation log-loss, fit fold-train only.

## 3. F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main)
| fold | variant | band | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---|---|---|---|---|---|
| F1 | FULL_T2735U | 35_70 | brier | 4960 | 0.00548 | [-0.00068, 0.01112] | [-0.00070, 0.01141] | 1.000 | False |
| F1 | FULL_T2735U | 35_70 | logloss | 4960 | 0.01226 | [-0.00115, 0.02453] | [-0.00118, 0.02545] | 1.000 | False |
| F2 | FULL_T2735U | 35_70 | brier | 5992 | -0.00158 | [-0.00307, -0.00007] | [-0.00342, 0.00013] | 0.685 | False |
| F2 | FULL_T2735U | 35_70 | logloss | 5992 | -0.00321 | [-0.00621, -0.00016] | [-0.00692, 0.00022] | 0.685 | False |
| F1 | FULL | 35_70 | brier | 4960 | -0.00054 | [-0.00165, 0.00056] | [-0.00164, 0.00069] | 0.685 | False |
| F1 | FULL | 35_70 | logloss | 4960 | -0.00109 | [-0.00332, 0.00112] | [-0.00330, 0.00138] | 0.685 | False |
| F2 | FULL | 35_70 | brier | 5992 | -0.00022 | [-0.00140, 0.00096] | [-0.00132, 0.00092] | 0.935 | False |
| F2 | FULL | 35_70 | logloss | 5992 | -0.00044 | [-0.00280, 0.00194] | [-0.00266, 0.00185] | 0.935 | False |
| F1 | MISMATCH | 35_70 | brier | 4960 | 0.00419 | [-0.00156, 0.00970] | [-0.00206, 0.00926] | 1.000 | False |
| F1 | MISMATCH | 35_70 | logloss | 4960 | 0.00948 | [-0.00274, 0.02149] | [-0.00403, 0.02030] | 1.000 | False |
| F2 | MISMATCH | 35_70 | brier | 5992 | -0.00078 | [-0.00199, 0.00040] | [-0.00219, 0.00063] | 0.685 | False |
| F2 | MISMATCH | 35_70 | logloss | 5992 | -0.00160 | [-0.00403, 0.00077] | [-0.00444, 0.00123] | 0.685 | False |
| F1 | OPP_YAC | 35_70 | brier | 4960 | -0.00000 | [-0.00065, 0.00068] | [-0.00065, 0.00066] | 1.000 | False |
| F1 | OPP_YAC | 35_70 | logloss | 4960 | -0.00000 | [-0.00130, 0.00137] | [-0.00130, 0.00133] | 1.000 | False |
| F2 | OPP_YAC | 35_70 | brier | 5992 | 0.00047 | [-0.00016, 0.00109] | [-0.00007, 0.00101] | 1.000 | False |
| F2 | OPP_YAC | 35_70 | logloss | 5992 | 0.00094 | [-0.00032, 0.00219] | [-0.00013, 0.00203] | 1.000 | False |
| F1 | PLAYER_YAC | 35_70 | brier | 4960 | 0.00139 | [-0.00355, 0.00638] | [-0.00416, 0.00666] | 1.000 | False |
| F1 | PLAYER_YAC | 35_70 | logloss | 4960 | 0.00356 | [-0.00689, 0.01397] | [-0.00839, 0.01502] | 1.000 | False |
| F2 | PLAYER_YAC | 35_70 | brier | 5992 | -0.00170 | [-0.00457, 0.00111] | [-0.00498, 0.00136] | 0.685 | False |
| F2 | PLAYER_YAC | 35_70 | logloss | 5992 | -0.00388 | [-0.00970, 0.00183] | [-0.01070, 0.00243] | 0.685 | False |
| F1 | T2735U | 35_70 | brier | 4960 | -0.00121 | [-0.00364, 0.00133] | [-0.00365, 0.00120] | 0.685 | False |
| F1 | T2735U | 35_70 | logloss | 4960 | -0.00253 | [-0.00743, 0.00263] | [-0.00745, 0.00234] | 0.685 | False |
| F2 | T2735U | 35_70 | brier | 5992 | -0.00139 | [-0.00313, 0.00022] | [-0.00348, 0.00067] | 0.685 | False |
| F2 | T2735U | 35_70 | logloss | 5992 | -0.00289 | [-0.00640, 0.00036] | [-0.00713, 0.00128] | 0.685 | False |

- Best F1/F2 delta cell vs B1_market_close: HIST|F2|PLAYER_YAC|35_70|logloss n=5992, delta=-0.00388, q_BH=0.685.
- Hist score pass vs B1_market_close (both F1 & F2, Brier and log-loss, both clustered CIs < 0, BH q<=0.05): False.
- Creative t2735u univariate WF tests: 96 cells; best residual signal: CREATIVE|F1|pbp_screen_x_implied delta=0.0479.
- F2 35-70c descriptive split on yac_mismatch_player_x_opp: high n=2978 mean_resid=-0.0280 vs low n=2978 mean_resid=-0.0281 (diff=0.0001).

## 4. F3 Dec-2026 real Kalshi asks, Kalshi mid, and gate
- Derived week-16 real-ask panel (WR/RB, spread<=0.05): games=16, ET dates=5, rows=801; settled rows=77 (['2026_16_HOU_PHI'], 1 ET date).
- Pricing 35_70: n=302, games=15, dates=4, mean_ask=0.5174, mean_mid=0.5021, mean_model_p=0.4991, mean_edge_vs_ask=-0.0183, mean_edge_vs_mid=-0.0031, mean_EV_post_fee=-0.0383, EV>0 rows=83 across 14 games/4 dates.
- Settled subset diagnostic (n=77, 1 game, 1 ET date): Brier model=0.14174 vs Kalshi mid=0.13530 vs real ask=0.13695; log-loss model=0.43859 vs Kalshi mid=0.42331 vs ask=0.42886; hit rate=0.2208, taker ROI post fee (all YES)=-62.94%.
- Kalshi-mid baseline: historical F1/F2 Kalshi mid is unavailable (False); F3 settled Kalshi-mid scoring covers only 1 ET date (< 15-date gate) so f3_kalshi_mid_score_pass=False.
- F3 real-ask taker ROI gate on 15+ ET dates: pass=False (quote_time_log and results.jsonl contain zero settled KXNFL player-prop legs over 15+ ET dates; derived week-16 real-ask panel has only 1 settled game / 1 ET date, below the 15-ET-date gate). EDGE and DEPLOYABLE FIX cannot be certified without settled 15+ ET-date real asks and a Kalshi-mid OOS baseline.

## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)
- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: rows=9989, ET dates=10 (<15), sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL prop rows=0.
- Shadow diagnostic ALL_35_70_bid: n=2246, n_fill=435, fill_rate=0.1937, adverse_vs_all=-0.0107, ROI_fill_ceil=-1.06%.
- Shadow diagnostic ALL_35_70_bid1c: n=2246, n_fill=648, fill_rate=0.2885, adverse_vs_all=-0.0226, ROI_fill_ceil=-3.41%.
- No maker-ROI claim: shadow sim covers 10 ET dates (<15) and 0 NFL prop rows; quote_time_log has no NFL prop quotes.

## 6. Multiplicity, frozen evaluator, blind recompute
- Formal tests=120; BH q<=0.05=0; Holm q<=0.05=0; families={'creative_t2735u': 96, 'hist_score': 24}.
- frozen_evaluator on F2 FULL_T2735U primary 35-70c OOS: n=5992, brier_model=0.24778, brier_market=0.24936, brier_skill_vs_market=0.00634, log_loss=0.68866, ece_10bin=0.03323, roi_post_fee=-0.09298.
- blind_recompute result=PROMOTE_OK (n_recomputed=5992); temp prediction CSV/claims deleted after evaluation.

## 7. Why it missed / Next hypothesis
- Why it missed: the real-vig closing/consensus main line already embeds player role, YAC skill, opponent defense and game script; the causal YAC-over-expected and YAC-allowed / soft-tackling features did not deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both folds. The mandatory dual baseline cannot be certified: historical 2023-2025 book rows have no Kalshi mid and `quote_time_log` has zero NFL player-prop legs; Dec-2026 F3 derived real-ask rows cover only 5 ET dates with 1 settled game (HOU-PHI), far below the 15-ET-date gate. The targeted WR/RB 35-70c band has ample history but no certifiable F3 outcome panel.
- Next hypothesis: once Dec-2026/Jan-2027 Kalshi player-prop quotes settle over 15+ ET dates, re-test the YAC-mismatch interaction with real Kalshi mid baseline and fill-conditional maker simulation; also test player-tracking broken-tackle feeds instead of PBP YAC-over-expected proxies.

## Guardrails & artifacts
- All inputs read-only derived parquet/csv/play-by-play only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.
- Artifacts: `fbq595_nfl_yac_allowed_vs_screen_yac_specialist_rec_yds.py`, `fbq595_nfl_yac_allowed_vs_screen_yac_specialist_rec_yds.json`, `fbq595_nfl_yac_allowed_vs_screen_yac_specialist_rec_yds.md`; temp prediction dumps deleted.
