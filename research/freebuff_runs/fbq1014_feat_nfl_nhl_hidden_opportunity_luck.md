# FBQ-1014: NFL and NHL hidden opportunity quality versus realized production

**Verdict: NO EDGE** | Confidence: moderate for NHL priced arms and NFL historical proxy; NFL PBP primary arm INCONCLUSIVE due to missing historical PBP and 2026-27 NFL prop prices. | Generated: 2026-12-31T07:05:55.659268+00:00. Research only; read-only inputs; no bets, no DB writes, no live wiring, no git commit/push.

## Strongest counterargument first
- The market already prices lagged opportunity quality (targets/air yards, route and snap share, TOI, team xG/high-danger shots) and production; after exact taker fees and real-vig spreads, any opportunity-vs-production residual must beat consensus closes and Kalshi mids on Brier/log-loss and survive game/ET-date cluster bootstrap and BH/Holm across all tested cells. In addition, NFL PBP opportunity data cover only the 2026 season and Dec-2026 quote logs contain no NFL player-prop asks, so the NFL PBP primary cannot be priced historically or in F3.

## What was tested (primary first, then branches)
- **Preregistration (written before scoring):** `research/freebuff_runs/fbq1014_feat_nfl_nhl_hidden_opportunity_luck_prereg.json`. Primary hypothesis: lagged production-minus-opportunity gaps predict regression in next-game player props; preregistered sign is fade over-production (negative gap coefficient on over probability). Fitted sign is learned inside each training fold.

- **NHL points primary (priced):** prior-5 production gap = lag5 points minus opportunity-implied points (train-only ridge residual on prior-5 SOG, TOI, shifts, PP goals, team prior-5 high-danger shots, rebounds, xG, goals-xG); logistic model on YES over outcome with offset logit(real-vig consensus fair) and standardized gap. Walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen model trained on 2023-24..2025-26 -> Dec-2026 real Kalshi KXNHLPTS asks.

- **NHL SOG secondary (priced):** same structure with gap = lag5 SOG minus opportunity-implied SOG (TOI, shifts, team xG/high-danger shots/rebounds/goals-xG). No F3 SOG series exists; F3 is INCONCLUSIVE for this arm.

- **NFL PBP primary (preregistered):** lagged air yards, red-zone opportunities, route participation proxy and neutral-script pass tendency from nfl_opportunity/nfl_plays, separating targets from conversion. **INCONCLUSIVE for priced/EDGE testing** because nfl_opportunity and nfl_plays cover only 2026-09-09..2026-12-26 (1 season) and 2026-27 NFL player-prop prices are absent (0 KXNFL player-prop series in quote_time_log; fs_parlay_legs ends 2026-01-04). The 2026 unpriced diagnostic is reported below.

- **NFL historical proxy primary (explicitly secondary, real-vig priced):** fs_parlay_legs book_contract 2023-24..2025-26; gap = f_ewm5_stat minus opportunity-implied production (target share, route, snap, WOPR, usage; train-only residual); same F1/F2 season walk-forward; logistic offset on logit(fair). This uses pregame features, not raw PBP, and does not replace the NFL PBP primary.

- **H3 role change after teammate injury known pregame:** NHL flags from prior team rosters: high-TOI teammate absent from the team's most recent prior game (known before target game) and TOI jump (lag3-lag8 > 0); tested as gap x role interaction in NHL points and SOG. NFL teammate-level pregame injury absence is unavailable in verified inputs -> INCONCLUSIVE.

- **Additional candidate variables (all logged, BH/Holm across everything):** NHL 7 candidates per priced market (team_goals_minus_xg5, team_high_danger_shots5, team_rebounds5, player_toi_trend, player_sog_rate_per20_5, player_shooting_luck5, team_xga5); NFL fs-proxy 5 candidates (f_target_share, f_route, f_snap, f_wopr, f_ewm5_usage); NFL 2026 PBP 6 candidates (team_neutral_pass5, team_pass_oe5, air_yards_per_target5, red_zone_share5, route_participation5, air_yards_share5) plus the primary gap diagnostic.

## Data census and coverage
- **NFL PBP coverage:** nfl_opportunity 8534 player-games, 230 games, dates 2026-09-09..2026-12-26, seasons=1. nfl_plays 40025 rows, 230 games, same window. Historical 2023-2025 NFL PBP opportunity is absent locally.

- **NFL 2026 diagnostic panel:** 8534 player-game rows, 52 dates (2026-09-09..2026-12-26); feature non-null rates targets/air-yards 78.03%, route 44.57%, neutral-script pass 61.51%, pass OE 74.87%.

- **NHL panel:** player_box seasons 2022-2027 (56020 to 25000 rows per season), lag panel built for 304,659 player-games, 1,772 players; moneypuck team-level rows seasons 2022-2026 loaded. Real-vig fs_parlay_legs book_contract: NHL 10,151 paired legs (points 5,331; SOG 4,820), 100% box join coverage; NFL 41,038 paired legs across reception_yds, receptions, rush_yds. Synthetic fair==ask rows filtered = 0; avg ask-fair ~3.2c (real vig verified).

- **Prop lines (schema/census):** [{'sport': 'americanfootball_nfl', 'n': 144692, 'dates': 145, 'mn': '2023-09-07', 'mx': '2026-01-04'}, {'sport': 'basketball_nba', 'n': 480392, 'dates': 476, 'mn': '2023-10-24', 'mx': '2026-04-12'}, {'sport': 'icehockey_nhl', 'n': 64828, 'dates': 305, 'mn': '2023-10-10', 'mx': '2026-10-20'}]. Used for coverage check; historical pricing used real-vig fs_parlay_legs book_contract only.

- **F3 coverage gate (mandatory):** 656 quote_time_log files scanned; 37534 settled ticker-legs over 24 ET dates (2026-12-03 00:00:00..2026-12-29 00:00:00); date gate >=15 = True, leg gate >=23k = True, passed = True. All UTC timestamps converted to America/New_York ET before joins; no UTC date-string slicing.

- **F3 NHL points frame:** 3,026 paired KXNHLPTS tickers over 18 ET dates; feature join coverage 3006/3026 = 99.34%. KXNHLPTS is player_points only; 0 NFL player-prop series and 0 F3 SOG series exist. Paid feeds PIT cover only 2026-12-26..2026-12-30 and were not used for multi-season history.

## Historical and F3 out-of-sample results (fee-adjusted, real prices)
Selection rule: for each leg choose the side with positive pre-fee EV (p_model_side - ask_side > 0); post-fee ROI uses exact ceil taker fee ceil(0.07*p*(1-p)*100)/100 per contract, flat $1 stake. Bootstrap B=1500, game- and ET-date-clustered; p_used is the conservative max of the two cluster two-sided p-values. Negative Brier/log-loss delta = model better than market baseline.

| Arm | Scope | n calibration rows | Brier delta | CI game | CI date | Log-loss delta | ROI post fee | ROI CI game | ROI CI date | n bets | dates | p_used (Brier) | q_BH | Holm |
|---|---|---:|---:|---|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| NHL points primary | F1 | 1509 | 0.00087 | [-0.00145, 0.00310] | [-0.00123, 0.00304] | 0.00177 | -6.32% | [-0.15511, 0.03105] | [-0.15229, 0.03918] | 672 | 96 | 0.4624 | 0.7990 | 1.0000 |
| NHL points primary | F2 | 1566 | -0.00124 | [-0.00272, 0.00019] | [-0.00265, 0.00019] | -0.00267 | 7.72% | [-0.06021, 0.22991] | [-0.06771, 0.22505] | 276 | 88 | 0.0906 | 0.3476 | 1.0000 |
| NHL points primary | pooled | 3075 | -0.00021 | [-0.00153, 0.00116] | [-0.00161, 0.00109] | -0.00049 | -2.24% | [-0.10356, 0.05565] | [-0.10310, 0.06327] | 948 | 184 | 0.7955 | 0.9690 | 1.0000 |
| NHL points primary | F3 | 3005 | 0.00028 | [-0.00025, 0.00086] | [-0.00032, 0.00089] | 0.00028 | -2.60% | [-0.04950, -0.00342] | [-0.04722, -0.00268] | 2268 | 18 | 0.3424 | 0.7432 | 1.0000 |
| NHL SOG secondary | F1 | 1524 | -0.00045 | [-0.00214, 0.00128] | [-0.00204, 0.00129] | -0.00086 | -3.31% | [-0.10769, 0.04706] | [-0.11705, 0.05052] | 573 | 96 | 0.5969 | 0.8925 | 1.0000 |
| NHL SOG secondary | F2 | 1527 | -0.00019 | [-0.00152, 0.00113] | [-0.00154, 0.00119] | -0.00042 | -8.65% | [-0.21767, 0.05291] | [-0.22655, 0.05128] | 309 | 89 | 0.7728 | 0.9690 | 1.0000 |
| NHL SOG secondary | pooled | 3051 | -0.00032 | [-0.00139, 0.00072] | [-0.00145, 0.00078] | -0.00064 | -5.18% | [-0.12576, 0.01958] | [-0.12353, 0.02015] | 882 | 185 | 0.5823 | 0.8925 | 1.0000 |
| NFL historical proxy primary | F1 | 13825 | 0.00017 | [-0.00060, 0.00093] | [-0.00087, 0.00106] | 0.00028 | -3.95% | [-0.10677, 0.03057] | [-0.12565, 0.05537] | 2172 | 51 | 0.7648 | 0.9690 | 1.0000 |
| NFL historical proxy primary | F2 | 14584 | 0.00034 | [-0.00017, 0.00086] | [-0.00025, 0.00093] | 0.00068 | -16.98% | [-0.31483, -0.03280] | [-0.31446, -0.02878] | 510 | 34 | 0.2545 | 0.6521 | 1.0000 |
| NFL historical proxy primary | pooled | 28409 | 0.00026 | [-0.00023, 0.00073] | [-0.00027, 0.00081] | 0.00049 | -6.42% | [-0.12479, -0.00332] | [-0.13936, 0.01945] | 2682 | 85 | 0.3398 | 0.7432 | 1.0000 |

Key readings: NHL points historical pooled calibration has a very small negative delta (model marginally better than real-vig fair on Brier/log-loss) but the pooled ROI is -2.24% with both cluster 95% CIs spanning zero, and F3 does not beat Kalshi mid on Brier or log-loss and has negative ROI. NHL SOG historical pooled ROI is -5.18% with CIs spanning zero and no F3 SOG series. NFL historical proxy does not beat B1_market_close on Brier or log-loss and has negative pooled ROI. No primary arm passes the EDGE gate.

## H3 role-change results (NHL; NFL INCONCLUSIVE)
| Cell | Metric | n | Effect (model - market) | CI game | CI date | p_used | q_BH | Holm |
|---|---|---:|---:|---|---|---:|---:|---:|
| NHL_player_points_H3_tm_absent_known | brier | 3075 | 0.000019 | [-0.001392, 0.001481] | [-0.001436, 0.001464] | 0.9580 | 0.9980 | 1.0000 |
| NHL_player_points_H3_tm_absent_known | logloss | 3075 | 0.000027 | [-0.002844, 0.002950] | [-0.002935, 0.002950] | 0.9700 | 0.9980 | 1.0000 |
| NHL_player_points_H3_toi_jump | brier | 3075 | -0.000011 | [-0.001429, 0.001482] | [-0.001448, 0.001359] | 0.9913 | 0.9980 | 1.0000 |
| NHL_player_points_H3_toi_jump | logloss | 3075 | -0.000089 | [-0.003009, 0.002871] | [-0.003049, 0.002849] | 0.9980 | 0.9980 | 1.0000 |
| NHL_player_shots_on_goal_H3_tm_absent_known | brier | 3051 | -0.000176 | [-0.001445, 0.000960] | [-0.001438, 0.001127] | 0.8115 | 0.9690 | 1.0000 |
| NHL_player_shots_on_goal_H3_tm_absent_known | logloss | 3051 | -0.000335 | [-0.002999, 0.002188] | [-0.003041, 0.002171] | 0.7861 | 0.9690 | 1.0000 |
| NHL_player_shots_on_goal_H3_toi_jump | brier | 3051 | -0.000298 | [-0.001665, 0.001099] | [-0.001690, 0.001113] | 0.7315 | 0.9690 | 1.0000 |
| NHL_player_shots_on_goal_H3_toi_jump | logloss | 3051 | -0.000597 | [-0.003348, 0.002175] | [-0.003590, 0.002280] | 0.6862 | 0.9690 | 1.0000 |

No H3 interaction cell is significant after BH/Holm (min p_used across H3 cells > 0.68); role-change amplification is not supported.

## Additional candidates (all tested cells are in metrics JSON; discarded candidates are retained there)
| Candidate cell | Metric | n | Effect | CI game | CI date | p_used | q_BH | Holm |
|---|---|---:|---:|---|---|---:|---:|---:|
| NHL_player_points_cand_t_gmxg5 | brier | 3076 | -0.000075 | [-0.001458, 0.001325] | [-0.001436, 0.001279] | 0.9514 | 0.9980 | 1.0000 |
| NHL_player_points_cand_t_hd5 | brier | 3076 | -0.000182 | [-0.001443, 0.001135] | [-0.001473, 0.001027] | 0.7981 | 0.9690 | 1.0000 |
| NHL_player_points_cand_t_reb5 | brier | 3076 | 0.000170 | [-0.001092, 0.001418] | [-0.001077, 0.001293] | 0.7742 | 0.9690 | 1.0000 |
| NHL_player_points_cand_toi_trend | brier | 3076 | 0.000060 | [-0.001188, 0.001378] | [-0.001280, 0.001303] | 0.9154 | 0.9980 | 1.0000 |
| NHL_player_points_cand_sog_rate5 | brier | 3076 | 0.000071 | [-0.001215, 0.001407] | [-0.001255, 0.001363] | 0.9154 | 0.9980 | 1.0000 |
| NHL_player_points_cand_shoot_luck5 | brier | 3076 | -0.000126 | [-0.001330, 0.001158] | [-0.001360, 0.001085] | 0.8701 | 0.9980 | 1.0000 |
| NHL_player_points_cand_t_xga5 | brier | 3076 | -0.000133 | [-0.001325, 0.001121] | [-0.001347, 0.001069] | 0.8728 | 0.9980 | 1.0000 |
| NHL_player_points_F3_cand_t_gmxg5 | brier | 3005 | 0.000225 | [-0.000266, 0.000709] | [-0.000257, 0.000711] | 0.3971 | 0.7631 | 1.0000 |
| NHL_player_points_F3_cand_t_hd5 | brier | 3005 | 0.000231 | [-0.000426, 0.000902] | [-0.000410, 0.000893] | 0.5210 | 0.8429 | 1.0000 |
| NHL_player_points_F3_cand_t_reb5 | brier | 3005 | 0.000172 | [-0.000339, 0.000674] | [-0.000347, 0.000687] | 0.5276 | 0.8429 | 1.0000 |
| NHL_player_points_F3_cand_toi_trend | brier | 3005 | 0.000145 | [-0.000358, 0.000646] | [-0.000368, 0.000646] | 0.5983 | 0.8925 | 1.0000 |
| NHL_player_points_F3_cand_sog_rate5 | brier | 3005 | 0.000242 | [-0.000252, 0.000745] | [-0.000250, 0.000755] | 0.3504 | 0.7432 | 1.0000 |
| NHL_player_points_F3_cand_shoot_luck5 | brier | 3005 | 0.000206 | [-0.000314, 0.000730] | [-0.000319, 0.000731] | 0.4677 | 0.7990 | 1.0000 |
| NHL_player_points_F3_cand_t_xga5 | brier | 3005 | 0.000167 | [-0.000341, 0.000668] | [-0.000346, 0.000680] | 0.5396 | 0.8510 | 1.0000 |
| NHL_player_shots_on_goal_cand_t_gmxg5 | brier | 3052 | -0.000445 | [-0.001542, 0.000579] | [-0.001541, 0.000664] | 0.4277 | 0.7852 | 1.0000 |
| NHL_player_shots_on_goal_cand_t_hd5 | brier | 3052 | -0.000514 | [-0.001476, 0.000447] | [-0.001527, 0.000505] | 0.3344 | 0.7432 | 1.0000 |
| NHL_player_shots_on_goal_cand_t_reb5 | brier | 3052 | -0.000526 | [-0.001552, 0.000480] | [-0.001588, 0.000512] | 0.3478 | 0.7432 | 1.0000 |
| NHL_player_shots_on_goal_cand_toi_trend | brier | 3052 | -0.000398 | [-0.001497, 0.000718] | [-0.001510, 0.000772] | 0.4943 | 0.8107 | 1.0000 |
| NHL_player_shots_on_goal_cand_sog_rate5 | brier | 3052 | -0.000439 | [-0.001469, 0.000584] | [-0.001507, 0.000587] | 0.4424 | 0.7886 | 1.0000 |
| NHL_player_shots_on_goal_cand_shoot_luck5 | brier | 3052 | -0.000513 | [-0.001461, 0.000432] | [-0.001498, 0.000498] | 0.3371 | 0.7432 | 1.0000 |
| NHL_player_shots_on_goal_cand_t_xga5 | brier | 3052 | -0.000619 | [-0.001928, 0.000704] | [-0.001959, 0.000721] | 0.3757 | 0.7570 | 1.0000 |
| NFL_proxy_cand_f_target_share | brier | 28409 | 0.000330 | [-0.000044, 0.000695] | [-0.000038, 0.000741] | 0.0893 | 0.3476 | 1.0000 |
| NFL_proxy_cand_f_route | brier | 28409 | -0.003044 | [-0.004276, -0.001841] | [-0.004153, -0.001931] | 0.0013 | 0.0234 | 0.1639 |
| NFL_proxy_cand_f_snap | brier | 28409 | 0.000271 | [-0.000134, 0.000692] | [-0.000187, 0.000745] | 0.2545 | 0.6521 | 1.0000 |
| NFL_proxy_cand_f_wopr | brier | 28409 | 0.000317 | [-0.000051, 0.000680] | [-0.000047, 0.000711] | 0.0999 | 0.3615 | 1.0000 |
| NFL_proxy_cand_f_ewm5_usage | brier | 28409 | 0.000454 | [0.000076, 0.000844] | [0.000042, 0.000884] | 0.0266 | 0.1490 | 1.0000 |
| NFL_PBP2026_cand_team_neutral_pass5 | mae_delta | 2487 | -0.305626 | [-0.337464, -0.274294] | [-0.342602, -0.279670] | 0.0013 | 0.0234 | 0.1639 |
| NFL_PBP2026_cand_team_pass_oe5 | mae_delta | 2496 | -0.107412 | [-0.122358, -0.091720] | [-0.119898, -0.093699] | 0.0013 | 0.0234 | 0.1639 |
| NFL_PBP2026_cand_air_yards_per_target5 | mae_delta | 2499 | -0.078808 | [-0.142335, -0.015866] | [-0.128330, 0.007126] | 0.0600 | 0.2732 | 1.0000 |
| NFL_PBP2026_cand_red_zone_share5 | mae_delta | 1457 | 0.163169 | [0.110730, 0.212900] | [0.079607, 0.253318] | 0.0013 | 0.0234 | 0.1639 |
| NFL_PBP2026_cand_route_participation5 | mae_delta | 1460 | -0.007183 | [-0.156016, 0.130330] | [-0.115244, 0.126470] | 0.9527 | 0.9980 | 1.0000 |
| NFL_PBP2026_cand_air_yards_share5 | mae_delta | 1460 | 0.257348 | [0.056765, 0.459342] | [0.086280, 0.474185] | 0.0093 | 0.0717 | 1.0000 |

Multiplicity summary: 123 cells tested across primary, H3, candidate and diagnostic arms; BH q<=0.05 survivors = 7; Holm survivors = 0. No candidate survives Holm; all BH-only survivors are either unpriced NFL PBP diagnostic MAE cells, a calibration-only NFL f_route candidate (q=0.0234, Holm=0.1639, no positive ROI), or a negative-ROI NFL f_ewm5_usage candidate cell. Candidate ROI cells that are positive are not significant and have CIs spanning zero. All candidate ROI cells are logged in the metrics JSON.

## NFL 2026 PBP unpriced diagnostic (NO ROI/EDGE claim)
- Train dates <=2026-11-15 (excluding Nov 28-29 fitting): n=3808; test 2026-11-16..2026-12-26: n=2499 rows, 21 dates; baseline MAE 9.6646 receiving yards. Primary gap model worsens OOS MAE by 0.1803 (CI game [0.1039, 0.2575], date [0.1157, 0.2811], p=0.0013). Candidate MAE deltas: team_neutral_pass5 -0.3056 (improves), team_pass_oe5 -0.1074 (improves), air_yards_per_target5 -0.0788, route_participation5 -0.0072, red_zone_share5 0.1632, air_yards_share5 0.2573. These are unpriced diagnostics, not executable ROI.
- Price-matched placebo checks on primary priced arms: NHL points historical placebo mean -5.07% (placebo p 0.1181); NHL points F3 placebo mean -3.38% (placebo p 0.2146); NFL proxy historical placebo mean -10.13% (placebo p 0.0216). The model-selected ROIs are negative; placebo p-values do not create positive edge.

## Gate evaluation and verdict
- Gate results (full booleans in metrics JSON):

  - NHL_points_primary: EDGE=False, deployable-fix=False, historical beats B1 Brier/logloss=True/True, F3 beats Kalshi mid Brier/logloss=False/False, ROI positive CIs (hist/F3)=False/False, n>=50 bets & >=15 ET dates=True, ROI q/Holm=False, placebo p<0.05=False, F3 available=True. 
  - NHL_sog_primary: EDGE=False, deployable-fix=False, historical beats B1 Brier/logloss=True/True, F3 beats Kalshi mid Brier/logloss=False/False, ROI positive CIs (hist/F3)=False/False, n>=50 bets & >=15 ET dates=True, ROI q/Holm=False, placebo p<0.05=False, F3 available=False. 
  - NFL_proxy_primary: EDGE=False, deployable-fix=False, historical beats B1 Brier/logloss=False/False, F3 beats Kalshi mid Brier/logloss=False/False, ROI positive CIs (hist/F3)=False/False, n>=50 bets & >=15 ET dates=True, ROI q/Holm=False, placebo p<0.05=True, F3 available=False. 
  - NFL_pbp_primary: INCONCLUSIVE — nfl_opportunity/nfl_plays cover only 2026-09-09..2026-12-26 (1 season) and 2026-27 NFL player-prop prices are absent (0 KXNFL player-prop series in quote_time_log; fs_parlay/prop_lines end Jan/Apr 2026). 
- **Verdict: NO EDGE** overall. NHL priced arms (points and SOG) are adequately evaluated and fail the EDGE gate (negative OOS ROI, CIs crossing zero, no F3 beat vs Kalshi mid, no BH/Holm pass on primary ROI); NFL historical proxy also fails gate. The preregistered NFL PBP primary is INCONCLUSIVE because historical 2023-2025 PBP opportunity and 2026-27 NFL player-prop prices are missing. No deployable-fix calibration replication passes BH/Holm: pooled NHL deltas are tiny and non-significant, and F3 fails versus Kalshi mid. No maker-ROI claim is made (taker-only; documented shadow_sim.parquet path missing).

## Why no edge, and next branches
- The market already absorbs lagged opportunity quality and production: after exact taker fees and real-vig spreads, the residual gap models either fail to beat consensus/Kalshi mid on calibration or produce negative/zero ROI with wide cluster CIs. The sign of the fitted gap coefficient is negative in most historical folds (consistent with the fade prior) but the effect is too small to overcome vig/fees, and it does not replicate against Kalshi mid in F3. NFL PBP primary cannot be priced with local data (single 2026 PBP season; zero NFL player-prop series in Dec-2026 quote logs).

- **Next branch 1:** backfill multi-season NFL PBP opportunity (2023-2025 air yards, route participation, red-zone targets) and Dec-2026 NFL player-prop Kalshi asks/results, then rerun the preregistered NFL PBP gap model with the same F1/F2/F3 split.

- **Next branch 2:** extend NHL F3 pricing to shots-on-goal series (currently only KXNHLPTS points exists), and test point-in-time injury/lineup feeds with full historical coverage (current paid feeds PIT only cover Dec 26-30, 2026) for the role-change H3 branch before making any deployable calibration claim.

## Artifacts and hygiene
- Report: `research/freebuff_runs/fbq1014_feat_nfl_nhl_hidden_opportunity_luck.md`
- Metrics JSON: `research/freebuff_runs/fbq1014_feat_nfl_nhl_hidden_opportunity_luck.json`
- Script: `research/freebuff_runs/fbq1014_feat_nfl_nhl_hidden_opportunity_luck.py` (prep helper: `research/freebuff_runs/fbq1014_prep_inputs.py`)
- Prereg JSON: `research/freebuff_runs/fbq1014_feat_nfl_nhl_hidden_opportunity_luck_prereg.json`
- Frozen evaluator supplemental JSON: `research/freebuff_runs/fbq1014_feat_nfl_nhl_hidden_opportunity_luck_frozen_eval.json` (evaluated OOS YES rows with ask as price; all-row flat-bet ROI negative; not a selected-strategy ROI)
- OOS predictions CSV was written and evaluated by frozen_evaluator, then deleted per disk-hygiene rule because verdict is not EDGE or deployable-fix (no non-winner raw prediction dump retained). Intermediate work directories were also removed. All computation was offloaded to Agent37 with compact exported research inputs; local prep used streaming DuckDB with low memory.

## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)
- OOS metric: NHL points primary historical pooled Brier delta -0.000208 (95% CI game [-0.001527, 0.001156] / date [-0.001607, 0.001086]), fee-adjusted OOS ROI -2.24% (95% CI game [-10.36%, +5.56%] / date [-10.31%, +6.33%]); F3 Brier delta vs Kalshi mid 0.000280 and ROI -2.60% (95% CI game [-4.95%, -0.34%] / date [-4.72%, -0.27%]).
- n: 948 OOS bets over 184 ET dates for pooled historical ROI (calibration n=3075); F3 n=3005 calibration rows / 2268 bets over 18 ET dates; NFL proxy n=28409 calibration rows / 2682 bets over 99 dates.
- Verdict: NO EDGE (NHL priced arms + NFL proxy adequately evaluated and fail gate; NFL PBP primary INCONCLUSIVE due to missing historical PBP and 2026-27 NFL prop prices; no Holm survivors across 123 cells).
- Artifact paths: research/freebuff_runs/fbq1014_feat_nfl_nhl_hidden_opportunity_luck.md; fbq1014_feat_nfl_nhl_hidden_opportunity_luck.json; fbq1014_feat_nfl_nhl_hidden_opportunity_luck.py; fbq1014_feat_nfl_nhl_hidden_opportunity_luck_prereg.json; fbq1014_feat_nfl_nhl_hidden_opportunity_luck_frozen_eval.json.
- Holdout/Nov28-29 rule respected: no fitting on Nov 28-29, 2026; zero train/test game overlap; real-vig prices only; exact ceil taker fee; ET date conversion used.
