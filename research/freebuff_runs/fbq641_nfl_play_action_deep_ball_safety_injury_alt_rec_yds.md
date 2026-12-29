# FBQ-641 — NFL Play-Action Deep-Pass Rate x Opponent Deep-Zone / Safety-Injury Vulnerability -> WR Alt-Rec-Yards YES (35-70c)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Research only; zero live wiring, zero bets/API calls, zero credential reads, zero SQLite opened.

## 1. Data, split, guardrails
- Historical real-vig book contract panel 2023-2025: WR receiving-yards rows=11,691 after spread<=0.05 filter (seasons={'2023': 3548, '2024': 3830, '2025': 4313}, games=561, players=242); `translated_main_fair` rows used = 0.
- Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025; zero gid overlap; strict chronological date order asserted.
- Band (YES over ask): 35-70c. Historical available rows after spread<=0.05: 35-70c n=11188 ({'2023': 3274, '2024': 3601, '2025': 4313}).
- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): quote_time_log rows=3,005,612, unique legs=66,294, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl settled binary=30,425; Nov 28-29 excluded rows=0; full coverage gate=True.
- NFL prop limitation (honest): quote_time_log has 0 NFL player-prop legs (series: [{'series': 'KXNFLSPREAD', 'rows': 68518, 'legs': 1002}, {'series': 'KXNFLTOTAL', 'rows': 50616, 'legs': 741}, {'series': 'KXNFLGAME', 'rows': 5328, 'legs': 78}]); results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL receiving-yards real Kalshi asks are taken from the derived 2026 week-16 rows (games=16, ET dates=5 (2026-12-24..2026-12-28), rows spread<=0.05=605, ET date mismatches vs clean date=0, settled rows=63 in 1 game(s); DNP excluded in settled games=20).

## 2. Causal play-action / deep-zone / safety features (creative t2735u)
- Clean strictly-lagged features: target share, air-yards share, WOPR, ADOT, route participation, receiving yards, snap share, team pass rate, player aDOT / deep target share / NGS cushion-separation priors, opponent deep-allowed rate / ADOT allowed / pressure / blitz / sack / stacked-box, spread/implied-total/weather/rest context.
- Local data audit: nflverse PBP on disk covers 2023-2026 only; weekly player stats 2020-2026 and snap counts 2020-2026 supply long-history priors. FTN `is_play_action` charting is not on disk, so play-action deep-pass rate is a strictly causal PBP proxy: under-center dropback (shotgun==0 & qb_dropback==1) deep attempt (air_yards>=20), rolled prior-5/10 games.
- Opponent deep-zone vulnerability: 20+ yd pass EPA allowed per deep attempt, deep-completion allowed rate, deep-explosive allowed rate, deep-attempt rate allowed, pass EPA allowed per dropback, prior-5/10 games.
- Safety-injury vulnerability: expected starting safety (S/FS/SS, prior 4-game defense snap share >= 0.45) absent from current-game defensive snaps (T-90 inactive proxy, same logic as FBQ-542); 2026 week-16 uses pregame ESPN injuries snapshot 2026-12-24T11:02Z (Out/Doubtful/IR safeties on opponent).
- Interaction / creative t2735u features: PA-deep x opp deep EPA, PA-deep x opp safety absence, deep rate x opp deep EPA, player deep-target share x opp deep EPA, player aDOT x opp safety absence, PA-deep x player deep share, triple PA-deep x opp deep EPA x safety absence, plus team under-center rate / deep rate / deep EPA / pass rate / pass_oe.
- Variants: PLAYER_DEEP, OPP_DEEP, MISMATCH, FULL, T2735U, FULL_T2735U. All use logit(B1_market_close) offset + L2 logistic; L2 selected by train-only chronological last-20%-date validation log-loss, fit fold-train only.

## 3. F1/F2 OOS vs B1_market_close (real-vig closing/consensus_main)

| fold | variant | band | metric | n | delta | CI gid | CI date | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| F1 | FULL_T2735U | 35_70 | brier | 3601 | -0.00035 | [-0.0020, 0.0014] | [-0.0020, 0.0012] | 0.3398 | 0.9975 |
| F1 | FULL_T2735U | 35_70 | logloss | 3601 | -0.00070 | [-0.0040, 0.0028] | [-0.0039, 0.0025] | 0.3428 | 0.9975 |
| F2 | FULL_T2735U | 35_70 | brier | 4313 | 0.00081 | [-0.0011, 0.0027] | [-0.0009, 0.0025] | 0.8181 | 0.9975 |
| F2 | FULL_T2735U | 35_70 | logloss | 4313 | 0.00162 | [-0.0023, 0.0055] | [-0.0018, 0.0050] | 0.8171 | 0.9975 |
| F1 | FULL | 35_70 | brier | 3601 | -0.00039 | [-0.0020, 0.0012] | [-0.0019, 0.0012] | 0.3233 | 0.9975 |
| F1 | FULL | 35_70 | logloss | 3601 | -0.00077 | [-0.0041, 0.0024] | [-0.0038, 0.0025] | 0.3258 | 0.9975 |
| F2 | FULL | 35_70 | brier | 4313 | 0.00033 | [-0.0013, 0.0019] | [-0.0013, 0.0020] | 0.6432 | 0.9975 |
| F2 | FULL | 35_70 | logloss | 4313 | 0.00065 | [-0.0027, 0.0038] | [-0.0026, 0.0041] | 0.6407 | 0.9975 |
| F1 | MISMATCH | 35_70 | brier | 3601 | 0.00021 | [-0.0012, 0.0017] | [-0.0011, 0.0016] | 0.6177 | 0.9975 |
| F1 | MISMATCH | 35_70 | logloss | 3601 | 0.00042 | [-0.0024, 0.0035] | [-0.0023, 0.0033] | 0.6197 | 0.9975 |
| F2 | MISMATCH | 35_70 | brier | 4313 | 0.00161 | [0.0001, 0.0031] | [0.0003, 0.0030] | 0.9920 | 0.9975 |
| F2 | MISMATCH | 35_70 | logloss | 4313 | 0.00323 | [0.0003, 0.0063] | [0.0006, 0.0060] | 0.9915 | 0.9975 |
| F1 | OPP_DEEP | 35_70 | brier | 3601 | 0.00014 | [-0.0010, 0.0014] | [-0.0010, 0.0013] | 0.5927 | 0.9975 |
| F1 | OPP_DEEP | 35_70 | logloss | 3601 | 0.00029 | [-0.0021, 0.0027] | [-0.0019, 0.0026] | 0.6002 | 0.9975 |
| F2 | OPP_DEEP | 35_70 | brier | 4313 | 0.00137 | [0.0004, 0.0024] | [0.0003, 0.0024] | 0.9950 | 0.9975 |
| F2 | OPP_DEEP | 35_70 | logloss | 4313 | 0.00274 | [0.0007, 0.0048] | [0.0006, 0.0049] | 0.9950 | 0.9975 |
| F1 | PLAYER_DEEP | 35_70 | brier | 3601 | -0.00002 | [-0.0014, 0.0014] | [-0.0017, 0.0017] | 0.4853 | 0.9975 |
| F1 | PLAYER_DEEP | 35_70 | logloss | 3601 | -0.00003 | [-0.0028, 0.0029] | [-0.0034, 0.0035] | 0.4853 | 0.9975 |
| F2 | PLAYER_DEEP | 35_70 | brier | 4313 | 0.00113 | [-0.0003, 0.0025] | [-0.0001, 0.0024] | 0.9680 | 0.9975 |
| F2 | PLAYER_DEEP | 35_70 | logloss | 4313 | 0.00226 | [-0.0006, 0.0051] | [-0.0001, 0.0047] | 0.9675 | 0.9975 |
| F1 | T2735U | 35_70 | brier | 3601 | -0.00018 | [-0.0015, 0.0012] | [-0.0016, 0.0012] | 0.4088 | 0.9975 |
| F1 | T2735U | 35_70 | logloss | 3601 | -0.00035 | [-0.0029, 0.0024] | [-0.0033, 0.0025] | 0.4093 | 0.9975 |
| F2 | T2735U | 35_70 | brier | 4313 | 0.00143 | [0.0002, 0.0028] | [0.0003, 0.0025] | 0.9925 | 0.9975 |
| F2 | T2735U | 35_70 | logloss | 4313 | 0.00287 | [0.0003, 0.0056] | [0.0007, 0.0050] | 0.9925 | 0.9975 |

- Hist score pass vs B1_market_close (both folds, both metrics, clustered CI<0, BH q<=0.05): **False**. Historical Kalshi-mid baseline available: **False** (2023-2025 book panel has no yes_bid/yes_ask; quote_time_log has 0 NFL prop legs) -> mandatory dual-baseline gate cannot be certified.
- Creative t2735u univariate WF tests: 78 cells; best residual signal: CREATIVE|F1|pbp_player_adot_prior5 delta=0.0391.
- Descriptive F2 35-70c residual split on pa_deep_x_opp_deep_epa: high n=2148 mean_resid=-0.0236, low n=2165 mean_resid=-0.0363, diff=0.0127.

## 4. F3 Dec-2026 real Kalshi asks (pricing diagnostic, not an ROI claim)
- Band 35_70: n=225, games=15, ET dates=4, mean_ask=0.5201, mean_mid=0.5050, mean_model_p=0.5011, mean_edge_vs_ask=-0.0190, mean_edge_vs_mid=-0.0040, mean_EV_post_fee=-0.0390, n_ev_positive=9 (4 games, 3 dates).
- Settled subset: n=63, games=1, ET dates=1; brier_model=0.14942, brier_market_ask=0.15120, brier_kalshi_mid=0.14955, log_loss_model=0.45715, log_loss_kalshi_mid=0.45664, hit_rate=0.2540, roi_post_fee_all_yes=-0.57355.
- F3 taker ROI pass=False: quote_time_log and results.jsonl contain zero settled KXNFL player-prop legs over 15+ ET dates; derived week-16 real-ask panel has only 1 settled game / 1 ET date, below the 15-ET-date gate. F3 Kalshi-mid score pass=False.

## 5. Multiplicity, maker simulation
- Formal tests=102 ({'creative_t2735u': 78, 'hist_score': 24}); BH q<=0.05=0; Holm q<=0.05=0; B=2000 gid/ET-date clustered.
- Maker diagnostic: shadow_sim rows=9989, ET dates=10, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL prop rows=0; diagnostic_only=True -> no maker ROI/AS claim.

## 6. Frozen evaluator + blind recompute (F2 FULL_T2735U primary 35-70c)
- n=4313, brier_model=0.25028, brier_market=0.24947, brier_skill_vs_market=-0.00325, log_loss=0.69371, ece_10bin=0.04333, roi_post_fee=-0.09667.
- blind_recompute result=REPRO_OK_NO_EDGE (n_recomputed=4313); temp prediction CSV/claims deleted after evaluation.

## 7. Why it missed / Next hypothesis
- Why it missed: the real-vig closing/consensus main line already embeds receiver role, deep target share, opponent coverage tendencies and game script; the causal under-center play-action deep proxy and opponent deep-EPA / safety-absence features did not deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both folds. The mandatory dual baseline cannot be certified: historical 2023-2025 book rows have no Kalshi mid and `quote_time_log` has zero NFL player-prop legs; Dec-2026 F3 derived real-ask rows cover only 5 ET dates with 1 settled game (HOU-PHI), far below the 15-ET-date gate. FTN `is_play_action` is unavailable locally, forcing an under-center proxy.
- Next hypothesis: if FTN `is_play_action` charting is restored to disk and Dec-2026/Jan-2027 Kalshi player-prop quotes settle over 15+ ET dates, re-test the true play-action flag x safety injury with a real Kalshi mid baseline and fill-conditional maker simulation.

## Guardrails & artifacts
- All inputs read-only derived parquet/csv/play-by-play only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, DNP/void excluded, translated_main_fair used=0.
- Artifacts: `fbq641_nfl_play_action_deep_ball_safety_injury_alt_rec_yds.py`, `fbq641_nfl_play_action_deep_ball_safety_injury_alt_rec_yds.json`, `fbq641_nfl_play_action_deep_ball_safety_injury_alt_rec_yds.md`; temp prediction dumps deleted.
