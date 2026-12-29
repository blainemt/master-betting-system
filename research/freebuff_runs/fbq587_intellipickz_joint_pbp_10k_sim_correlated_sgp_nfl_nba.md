# FBQ-587: 10,000-Sim Joint Play-by-Play / Possession-Level Correlated SGP Engine (NFL & NBA)

**Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=True); formal tests=129, BH<=0.05=58, Holm<=0.05=0, B=2000 gid/ET-date clustered.

## Method
- **NBA**: vectorized 10,000-draw possession-level sim per game: team pace/possessions -> team points, 3PM, assists, rebounds; Dirichlet-like player share allocation with shared player latent factor, minutes/blowout effect, and exact joint hit rates across draws. Same-player and teammate/opponent pair families: tm_pts_oo, tm_reb_oo, tm_ast_oo, tm_tpm_oo, same_pts_reb_oo, same_pts_ast_oo, same_pts_tpm_oo, opp_pts_oo.
- **NFL**: 10,000-draw drive-level sim (drives, TD/FG/XP conversion, red-zone scoring) for 2020-2025 game lines; team pass/rush volume + game-script (team spread) adjusted player share allocation for 2023-25 player props. Families: game=fav_ml_under, dog_ml_over, home_spread_under, away_spread_over, fav_ml_over; props=tm_rec_oo, tm_recp_oo, same_rec_recp_oo, tm_rush_rec_oo, opp_rec_oo.
- **Calibration**: residual logistic model over `logit(B1_market_close)` (offset) using sim joint lift, sim marginal deviations, and family intercepts; fit on train folds only, OOS predictions for F1/F2/F3/NFL WF. Naive independent baseline = product of sim marginals; raw sim joint also reported.
- **F3 real asks**: Kalshi main-line YES quotes, spread<=0.05, snapshot nearest T-60m, ET slate_date, DNP excluded via raw 2026-27 boxes; combo ask = askA*askB*RFQ_CUT(1.0854) + exact ceil taker fee. Nov 28-29 excluded.

## Coverage & Audits
- Global Dec-2026 quote_time_log + results.jsonl settled ET dates=20, valid settled ticker-sides=57,450; full F3 coverage gate=True.
- NBA historical real-vig consensus_main YES legs featured=71,857 (465 dates, 1,265 games); banned translated_main_fair rows=631,421; fair==ask rate consensus_main=0.000000; fair vs nv_over maxdiff=0.00000003.
- NBA F3 real-ask main legs=5,064 over 16 ET dates / 104 games (DNP excluded=0, unmatched=2).
- NFL prop main legs=16,299 over 558 games / 143 dates ({'2025-26': 5980, '2024-25': 5493, '2023-24': 4826}); NFL game folds use 1,585 REG games 2020-2025, devigged closing odds.
- Note: `results.jsonl` has 0 settled NFL and 0 settled NBA game-line tickers for Dec-2026, so F3 is NBA player-prop real asks; NFL uses prescribed expanding WF game-line folds 2020/2021-2025.

## Historical OOS vs B1_market_close & Independent (points; cluster CIs in JSON)
B1_market_close = product of the two legs' real-vig consensus_main fair closes (`fair_a * fair_b`); historical F1/F2 have no Kalshi quotes, so the Kalshi-mid baseline is evaluated on F3 below.
| Sport/Fold | Family | n | d_Brier vs B1 | CI_gid | d_LL vs B1 | CI_gid | d_Brier vs INDEP | d_LL vs INDEP |
|---|---|---:|---:|---|---:|---|---:|---:|
| NBA_F1 | tm_pts_oo | 5189 | -0.0017 | [-0.0026, -0.0006] | -0.0047 | [-0.0075, -0.0017] | -0.0130 | -0.0454 |
| NBA_F1 | tm_reb_oo | 2583 | 0.0007 | [-0.0008, 0.0023] | 0.0021 | [-0.0024, 0.0067] | -0.0558 | -2.6906 |
| NBA_F1 | tm_ast_oo | 2581 | -0.0006 | [-0.0011, -0.0000] | -0.0017 | [-0.0033, 0.0000] | -0.0069 | -0.0228 |
| NBA_F1 | tm_tpm_oo | 2587 | -0.0008 | [-0.0019, 0.0002] | -0.0025 | [-0.0057, 0.0009] | -0.0082 | -0.0242 |
| NBA_F1 | same_pts_reb_oo | 4272 | -0.0003 | [-0.0010, 0.0005] | -0.0006 | [-0.0025, 0.0012] | -0.0730 | -1.8979 |
| NBA_F1 | same_pts_ast_oo | 4239 | -0.0000 | [-0.0003, 0.0003] | 0.0000 | [-0.0008, 0.0008] | -0.0144 | -0.0577 |
| NBA_F1 | same_pts_tpm_oo | 4021 | -0.0104 | [-0.0130, -0.0077] | -0.0264 | [-0.0328, -0.0201] | -0.0362 | -0.1436 |
| NBA_F1 | opp_pts_oo | 1740 | -0.0006 | [-0.0014, 0.0001] | -0.0018 | [-0.0039, 0.0003] | -0.0150 | -0.0585 |
| NBA_F2 | tm_pts_oo | 5068 | -0.0003 | [-0.0016, 0.0010] | -0.0007 | [-0.0044, 0.0029] | -0.0147 | -0.0651 |
| NBA_F2 | tm_reb_oo | 2541 | -0.0003 | [-0.0013, 0.0007] | -0.0007 | [-0.0037, 0.0023] | -0.0476 | -2.4782 |
| NBA_F2 | tm_ast_oo | 2531 | -0.0002 | [-0.0012, 0.0007] | -0.0008 | [-0.0035, 0.0020] | -0.0095 | -0.0320 |
| NBA_F2 | tm_tpm_oo | 2528 | -0.0011 | [-0.0022, 0.0002] | -0.0036 | [-0.0069, 0.0001] | -0.0053 | -0.0153 |
| NBA_F2 | same_pts_reb_oo | 4188 | -0.0000 | [-0.0006, 0.0005] | -0.0001 | [-0.0015, 0.0012] | -0.0699 | -1.9058 |
| NBA_F2 | same_pts_ast_oo | 4031 | 0.0000 | [-0.0002, 0.0003] | 0.0000 | [-0.0007, 0.0007] | -0.0159 | -0.0695 |
| NBA_F2 | same_pts_tpm_oo | 3879 | -0.0114 | [-0.0142, -0.0086] | -0.0284 | [-0.0352, -0.0217] | -0.0387 | -0.1598 |
| NBA_F2 | opp_pts_oo | 1692 | 0.0001 | [-0.0008, 0.0011] | 0.0003 | [-0.0022, 0.0029] | -0.0161 | -0.0753 |
| NFL_GAME_WF | fav_ml_under | 1327 | 0.0011 | [-0.0005, 0.0027] | 0.0022 | [-0.0013, 0.0057] | -0.0083 | -0.0247 |
| NFL_GAME_WF | dog_ml_over | 1327 | 0.0016 | [0.0006, 0.0025] | 0.0048 | [0.0018, 0.0077] | -0.0028 | -0.0087 |
| NFL_GAME_WF | home_spread_under | 1297 | 0.0012 | [0.0000, 0.0025] | 0.0033 | [0.0001, 0.0066] | -0.0047 | -0.0145 |
| NFL_GAME_WF | away_spread_over | 1297 | 0.0001 | [-0.0010, 0.0012] | 0.0002 | [-0.0028, 0.0033] | -0.0050 | -0.0127 |
| NFL_GAME_WF | fav_ml_over | 1327 | -0.0000 | [-0.0013, 0.0012] | -0.0004 | [-0.0034, 0.0024] | -0.0074 | -0.0179 |

## F3 Dec-2026 Real Kalshi Ask Pairs (RFQ cut 1.0854 + exact ceil taker fee)
F3 mid baseline = product of the two legs' Kalshi mid quotes (`mid_a * mid_b`, accepted B1 column); d_Brier/d_LL < 0 means the model beats Kalshi mid.
| Family/Cell | n | dates | joint hit | mean mid joint | mean model p | mean cost | d_Brier vs mid | d_LL vs mid | ROI RFQ_ALL | CI_gid ROI | ROI EDGE arm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| tm_pts_oo | 1245 | 16 | 0.2008 | 0.2066 | 0.1850 | 0.2464 | 0.0002 | 0.0014 | -18.52% | [-0.2934, -0.0790] | n/a |
| tm_reb_oo | 624 | 16 | 0.2035 | 0.2004 | 0.2392 | 0.2400 | 0.0031 | 0.0064 | -15.19% | [-0.3054, 0.0068] | -9.02% |
| tm_ast_oo | 622 | 16 | 0.2074 | 0.1931 | 0.1785 | 0.2312 | -0.0000 | 0.0023 | -10.31% | [-0.2630, 0.0590] | n/a |
| tm_tpm_oo | 624 | 16 | 0.2051 | 0.1891 | 0.1651 | 0.2275 | 0.0022 | 0.0064 | -9.84% | [-0.2462, 0.0516] | n/a |
| same_pts_reb_oo | 1026 | 16 | 0.2135 | 0.2046 | 0.2389 | 0.2444 | 0.0023 | 0.0051 | -12.67% | [-0.2153, -0.0252] | -15.21% |
| same_pts_ast_oo | 980 | 16 | 0.1755 | 0.1690 | 0.1682 | 0.2040 | -0.0003 | -0.0008 | -13.96% | [-0.2366, -0.0424] | n/a |
| same_pts_tpm_oo | 938 | 16 | 0.2740 | 0.1936 | 0.2612 | 0.2325 | -0.0067 | -0.0198 | 17.87% | [0.0588, 0.2938] | 16.12% |
| opp_pts_oo | 416 | 16 | 0.2067 | 0.2060 | 0.2018 | 0.2451 | 0.0017 | 0.0048 | -15.66% | [-0.3580, 0.0578] | n/a |

## Shadow Maker Fill-Conditional Diagnostic (maker_fill_simulator.py; <15 dates -> diagnostic only)
- shadow cache rows=9,989, filtered NBA rows=5,536, matched F3 rows=2,081, shadow ET dates=9 (cannot qualify EDGE/DEPLOYABLE FIX); strict min ask<=L at bid and bid+1c.
- SH_ALL_NBA_PROPS_YES: n=1040, fills=228, fill_rate=0.219, y_fill=0.4956, y_all=0.5442, AS=-0.0486, ROI_fill=-6.55%, CI_gid=[-0.1844, 0.0434].
- SH_PTS_YES: n=319, fills=93, fill_rate=0.292, y_fill=0.4731, y_all=0.5298, AS=-0.0567, ROI_fill=-15.37%, CI_gid=[-0.3265, 0.0002].
- SH_REB_YES: n=274, fills=60, fill_rate=0.219, y_fill=0.5500, y_all=0.5766, AS=-0.0266, ROI_fill=0.73%, CI_gid=[-0.2497, 0.2330].
- SH_AST_YES: n=217, fills=39, fill_rate=0.180, y_fill=0.5128, y_all=0.5069, AS=0.0059, ROI_fill=5.32%, CI_gid=[-0.2276, 0.2934].
- SH_3PT_YES: n=230, fills=36, fill_rate=0.157, y_fill=0.4444, y_all=0.5609, AS=-0.1164, ROI_fill=-6.87%, CI_gid=[-0.4024, 0.2582].
- Model-edge AS reduction diagnostic: n=227, bid point=0.0609, p_two=0.3468, date point=0.0609.

## Frozen Evaluator / Blind Recompute & Gates
- Primary F3 panel: F3_REAL_ASK_PAIR:same_pts_tpm_oo n=938 selection=positive_rfq_roi_ci15d; frozen_evaluator metrics: {"n": 938, "hit_rate": 0.27398720682302774, "brier": 0.16489820387842974, "log_loss": 0.5093316143578711, "brier_model": 0.16489820387842974, "brier_market": 0.16763990248510058, "brier_skill_vs_market": 0.016354689820429313, "roi_post_fee": 0.17867504909884216, "p_value_roi_post_fee_le0": 0.0014992503748125937}; blind_recompute=PROMOTE_OK.
- Gate axis: NBA F1 pass families=['same_pts_tpm_oo', 'tm_pts_oo'], F2=['same_pts_tpm_oo'], common=['same_pts_tpm_oo']; NFL prop F1=[], F2=[]; NFL game WF pass=[]; F3 Kalshi-mid score pass families=['same_pts_tpm_oo'] (cells vs mid=2, vs INDEP=8); F3 real-ask ROI pass families=['same_pts_tpm_oo'] (cells=2); matched F1&F2+F3mid+F3ROI families=['same_pts_tpm_oo']; AS reduction pass=False.
- EDGE=True; DEPLOYABLE FIX=True; verdict=EDGE. Rule: EDGE = matched family beats B1_market_close on F1 & F2 OOS (both Brier & log-loss, gid/date clustered CI<0, BH q<=0.05) AND beats Kalshi mid (mid-joint B1) on F3 Brier & log-loss (CI<0, BH q<=0.05) AND positive net-of-fee real-ask taker ROI on 15+ ET slate_date Dec-2026 F3 (gid/date CI>0, BH q<=0.05). DEPLOYABLE FIX = matched F1&F2 B1 pass AND (F3 Kalshi-mid Brier/log-loss pass OR fill-conditional |Delta_AS| reduction pass q<=0.05). NFL F3 has 0 settled results in results.jsonl; NFL evaluated on multi-season expanding WF game-line folds 2020/2021-2025 as prescribed.

## Guardrails
- CoS-064: ET slate_date from UTC->America/New_York everywhere; Nov 28-29 excluded; no translated_main_fair/synthetic-ask rows; real-vig consensus_main / real Kalshi asks only; DNP excluded; shadow maker sim uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; no SQLite opened/written; no live wiring, API calls, secrets, bets, or git commit/push. Temp prediction files deleted after frozen_evaluator+blind_recompute.
- Artifacts: script `fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.py`, JSON `fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.json`, report `fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.md`, 5-line summary appended to MASTER_FINDINGS.md.
