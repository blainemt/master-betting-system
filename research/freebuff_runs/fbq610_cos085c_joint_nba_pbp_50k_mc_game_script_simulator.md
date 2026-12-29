# FBQ-610: Quarter-by-Quarter NBA Joint Game-Script / PBP 50k-Draw Monte Carlo Simulator

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); formal tests=345, BH<=0.05=130, Holm<=0.05=0, B=2000 gid/ET-date clustered.

## Method
- **Game-script MC (50,000 draws/game):** Q1-Q4 quarter score paths with shared pace shock, team pace noise, common and individual quarter scoring noise, integer quarter scores and OT; team points/reb/ast/tpm totals scale with pace and realized points; per-player shared usage latent; Q1-Q3 Poisson foul draws with minute truncation; team/coach-specific Q3/Q4 blowout starter-pull loss calibrated on 2023-26 boxes; teammate/opponent and residual-bench share reallocation; negative-binomial stat counts.
- **Marginal anchoring:** every leg's simulated CDF is mapped by rank-uniform copula to the pre-tip market/fair probability (`B1_market_close` / Kalshi mid), isolating pure joint game-script correlation. Residual logistic model over `logit(B1)` uses sim joint lift and independent-product lift; fit train folds only; OOS F1/F2/F3.
- **Baselines:** (a) `INDEP` = product of raw simulator marginal hit rates; (b) `B1` = product of real-vig `consensus_main` fair closes (historical) or Kalshi mid joint (F3). Co-bust tail: `P(>=2 legs miss)` on all 80-94c YES legs in a game.
- **F3 real asks:** Kalshi main-line YES, spread<=0.05, snapshot nearest T-60m, ET slate_date, DNP excluded; combo ask = prod(asks) * RFQ_CUT^(n-1) + exact ceil taker fee; Nov 28-29 excluded.

## Coverage & Audits
- Global Dec-2026 quote_time_log + results.jsonl settled ET dates=20, valid settled ticker-sides=57,450; full F3 coverage gate=True.
- NBA historical real-vig consensus_main YES legs=71,857 (465 dates, 1,265 games); banned translated_main_fair rows=631,421; fair==ask rate=0.000000.
- NBA F3 real-ask main legs=5,064 over 16 ET dates / 104 games (DNP excluded=0, unmatched=2).
- Simulator calibration audit: empirical PBP Q3 margin sd=14.86 vs simulated 13.97; empirical |Q3 margin| mean=11.79 vs simulated 11.69; simulated OT/tie rate=0.0232. Team pull coefs: 30 teams, range [0.81, 1.20], league starter blowout minutes lost=4.07.
- Combo families (17): cross2x2_oo, cross3x3_oo, opp_pts_oo, same_3stat_oo, same_4stat_oo, same_pts_ast_oo, same_pts_reb_oo, same_pts_tpm_oo, tm2_oo, tm3_oo, tm4_oo, tm5_oo, tm6_oo, tm_ast_oo, tm_pts_oo, tm_reb_oo, tm_tpm_oo; historical OOS combo rows=50,640, tail rows=428; F3 primary combos=770, F3 tail rows=104.
- Tail sources: historical 80-94c legs are alt-ladder probabilities derived from real-vig main nv_over in fs_nba_base (diagnostic tail calibration only, never ROI): selected=18535 over 1265 games; F3 80-94c legs are real Kalshi asks: raw=2738, selected=1213 over 104 games.

## Historical OOS Joint Hit vs B1 & Independent (Brier vs B1, cluster CI; full cells in JSON)
| Fold | Family | n | legs | d_Brier B1 | CI_gid | d_LL B1 | CI_gid | d_ECE B1 | d_Brier INDEP | d_Brier INDEP CI |
|---|---|---:|---:|---:|---|---:|---|---:|---:|---|
| F1 | cross2x2_oo | 435 | cross2x2_oo | -0.0001 | [-0.0005, 0.0002] | -0.0012 | [-0.0044, 0.0022] | -0.0087 | -0.0011 | [-0.0027, 0.0002] |
| F1 | cross3x3_oo | 432 | cross3x3_oo | 0.0000 | [-0.0001, 0.0002] | 0.0009 | [-0.0039, 0.0068] | 0.0028 | -0.0001 | [-0.0002, 0.0000] |
| F1 | opp_pts_oo | 435 | opp_pts_oo | -0.0001 | [-0.0019, 0.0018] | -0.0004 | [-0.0054, 0.0049] | -0.0027 | -0.0080 | [-0.0153, -0.0009] |
| F1 | same_3stat_oo | 3393 | same_3stat_oo | -0.0003 | [-0.0009, 0.0002] | -0.0016 | [-0.0041, 0.0007] | -0.0152 | -0.0199 | [-0.0234, -0.0163] |
| F1 | same_4stat_oo | 3177 | same_4stat_oo | -0.0013 | [-0.0023, -0.0003] | -0.0098 | [-0.0162, -0.0036] | -0.0314 | -0.0092 | [-0.0117, -0.0070] |
| F1 | same_pts_ast_oo | 3409 | same_pts_ast_oo | 0.0000 | [-0.0000, 0.0001] | 0.0000 | [-0.0001, 0.0001] | -0.0020 | -0.0129 | [-0.0163, -0.0097] |
| F1 | same_pts_reb_oo | 3422 | same_pts_reb_oo | -0.0005 | [-0.0009, 0.0000] | -0.0011 | [-0.0023, 0.0001] | -0.0159 | -0.0716 | [-0.0790, -0.0643] |
| F1 | same_pts_tpm_oo | 3223 | same_pts_tpm_oo | -0.0089 | [-0.0115, -0.0063] | -0.0222 | [-0.0288, -0.0158] | -0.0830 | -0.0359 | [-0.0416, -0.0300] |
| F1 | tm2_oo | 870 | tm2_oo | -0.0003 | [-0.0024, 0.0017] | -0.0009 | [-0.0069, 0.0049] | -0.0105 | -0.0137 | [-0.0191, -0.0083] |
| F1 | tm3_oo | 865 | tm3_oo | -0.0010 | [-0.0027, 0.0006] | -0.0052 | [-0.0139, 0.0036] | -0.0239 | -0.0024 | [-0.0040, -0.0009] |
| F1 | tm4_oo | 863 | tm4_oo | -0.0012 | [-0.0018, -0.0005] | -0.0123 | [-0.0187, -0.0053] | -0.0295 | -0.0008 | [-0.0012, -0.0004] |
| F1 | tm5_oo | 859 | tm5_oo | -0.0004 | [-0.0006, -0.0001] | -0.0082 | [-0.0142, -0.0019] | -0.0179 | -0.0003 | [-0.0004, -0.0001] |
| F1 | tm6_oo | 835 | tm6_oo | -0.0001 | [-0.0002, 0.0001] | -0.0032 | [-0.0105, 0.0058] | -0.0071 | -0.0001 | [-0.0001, -0.0001] |
| F1 | tm_ast_oo | 863 | tm_ast_oo | -0.0002 | [-0.0006, 0.0002] | -0.0006 | [-0.0017, 0.0006] | -0.0072 | -0.0075 | [-0.0131, -0.0020] |
| F1 | tm_pts_oo | 870 | tm_pts_oo | -0.0003 | [-0.0024, 0.0018] | -0.0009 | [-0.0068, 0.0051] | -0.0116 | -0.0138 | [-0.0191, -0.0088] |
| F1 | tm_reb_oo | 865 | tm_reb_oo | 0.0007 | [-0.0016, 0.0031] | 0.0020 | [-0.0048, 0.0088] | 0.0097 | -0.0542 | [-0.0663, -0.0423] |
| F1 | tm_tpm_oo | 867 | tm_tpm_oo | 0.0000 | [-0.0015, 0.0016] | -0.0001 | [-0.0045, 0.0043] | 0.0028 | -0.0048 | [-0.0086, -0.0011] |
| F2 | cross2x2_oo | 423 | cross2x2_oo | 0.0004 | [-0.0001, 0.0010] | 0.0038 | [-0.0010, 0.0089] | 0.0112 | -0.0026 | [-0.0043, -0.0011] |
| F2 | cross3x3_oo | 422 | cross3x3_oo | 0.0001 | [-0.0000, 0.0002] | 0.0038 | [-0.0013, 0.0096] | 0.0047 | -0.0003 | [-0.0005, -0.0000] |
| F2 | opp_pts_oo | 425 | opp_pts_oo | 0.0005 | [-0.0010, 0.0022] | 0.0014 | [-0.0030, 0.0058] | 0.0202 | -0.0126 | [-0.0208, -0.0048] |
| F2 | same_3stat_oo | 3249 | same_3stat_oo | -0.0005 | [-0.0011, 0.0000] | -0.0023 | [-0.0046, -0.0000] | -0.0204 | -0.0210 | [-0.0245, -0.0173] |
| F2 | same_4stat_oo | 3078 | same_4stat_oo | -0.0016 | [-0.0025, -0.0008] | -0.0118 | [-0.0174, -0.0066] | -0.0377 | -0.0100 | [-0.0123, -0.0081] |
| F2 | same_pts_ast_oo | 3261 | same_pts_ast_oo | 0.0001 | [-0.0000, 0.0002] | 0.0003 | [-0.0001, 0.0007] | 0.0035 | -0.0126 | [-0.0158, -0.0094] |
| F2 | same_pts_reb_oo | 3360 | same_pts_reb_oo | -0.0003 | [-0.0009, 0.0002] | -0.0008 | [-0.0023, 0.0006] | -0.0103 | -0.0675 | [-0.0754, -0.0598] |
| F2 | same_pts_tpm_oo | 3170 | same_pts_tpm_oo | -0.0105 | [-0.0131, -0.0077] | -0.0265 | [-0.0330, -0.0196] | -0.0879 | -0.0346 | [-0.0407, -0.0287] |
| F2 | tm2_oo | 851 | tm2_oo | 0.0007 | [-0.0012, 0.0026] | 0.0018 | [-0.0035, 0.0071] | 0.0291 | -0.0126 | [-0.0183, -0.0072] |
| F2 | tm3_oo | 849 | tm3_oo | 0.0002 | [-0.0014, 0.0020] | 0.0015 | [-0.0075, 0.0107] | 0.0054 | -0.0029 | [-0.0048, -0.0010] |
| F2 | tm4_oo | 841 | tm4_oo | 0.0001 | [-0.0009, 0.0011] | 0.0020 | [-0.0091, 0.0140] | 0.0011 | -0.0005 | [-0.0010, -0.0000] |
| F2 | tm5_oo | 836 | tm5_oo | -0.0000 | [-0.0004, 0.0004] | 0.0007 | [-0.0091, 0.0118] | -0.0020 | 0.0000 | [-0.0002, 0.0003] |
| F2 | tm6_oo | 799 | tm6_oo | 0.0000 | [-0.0001, 0.0002] | 0.0024 | [-0.0065, 0.0146] | 0.0006 | 0.0001 | [-0.0001, 0.0002] |
| F2 | tm_ast_oo | 847 | tm_ast_oo | -0.0005 | [-0.0012, 0.0003] | -0.0015 | [-0.0037, 0.0006] | -0.0188 | -0.0051 | [-0.0099, -0.0006] |
| F2 | tm_pts_oo | 849 | tm_pts_oo | 0.0006 | [-0.0012, 0.0026] | 0.0016 | [-0.0035, 0.0070] | 0.0252 | -0.0122 | [-0.0172, -0.0074] |
| F2 | tm_reb_oo | 849 | tm_reb_oo | -0.0012 | [-0.0028, 0.0005] | -0.0032 | [-0.0078, 0.0016] | -0.0291 | -0.0453 | [-0.0576, -0.0334] |
| F2 | tm_tpm_oo | 848 | tm_tpm_oo | -0.0004 | [-0.0017, 0.0009] | -0.0014 | [-0.0052, 0.0023] | -0.0145 | -0.0025 | [-0.0063, 0.0010] |

## Simultaneous 80-94c Co-Bust Tail Calibration P(>=2 legs miss)
| Fold | n_games | n_legs_mean | event rate | model ECE | B1 ECE | INDEP ECE | d_Brier B1 | d_Brier INDEP | d_LL B1 | d_LL INDEP | d_ECE B1 CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| F1 | 435 | 14.79 | 0.563 | 0.0377 | 0.0429 | 0.4316 | 0.0006 | -0.1843 | 0.0003 | -4.0478 | [-0.0298, 0.0148] |
| F2 | 428 | 14.44 | 0.537 | 0.0557 | 0.0685 | 0.4552 | -0.0010 | -0.2070 | -0.0035 | -4.0539 | [-0.0337, 0.0064] |
| F3 | 104 | 13.62 | 0.538 | 0.0707 | 0.0937 | 0.3394 | -0.0056 | -0.1065 | -0.0121 | -0.3514 | [-0.0976, 0.0571] |

## F3 Dec-2026 Real Kalshi Ask 2-6 Leg Combos (RFQ_CUT^(n-1) + exact ceil taker fee)
| Family | n | dates | legs | hit | mean mid joint | model p | mean cost | d_Brier mid | d_LL mid | ROI RFQ_ALL | CI_gid ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| cross2x2_oo | 104 | 16 | 4.0 | 0.048 | 0.048 | 0.045 | 0.076 | 0.0003 | 0.0025 | -37.07% | [-0.8741, 0.2677] |
| cross3x3_oo | 104 | 16 | 6.0 | 0.010 | 0.010 | 0.008 | 0.030 | -0.0000 | 0.0008 | -67.78% | [-1.0000, 0.0775] |
| opp_pts_oo | 104 | 16 | 2.0 | 0.231 | 0.221 | 0.210 | 0.261 | 0.0008 | 0.0043 | -11.74% | [-0.3948, 0.1933] |
| same_3stat_oo | 795 | 16 | 3.0 | 0.082 | 0.081 | 0.088 | 0.112 | 0.0004 | 0.0008 | -27.11% | [-0.4298, -0.1038] |
| same_4stat_oo | 745 | 16 | 4.0 | 0.050 | 0.034 | 0.050 | 0.058 | 0.0011 | -0.0022 | -14.07% | [-0.3837, 0.1170] |
| same_pts_ast_oo | 798 | 16 | 2.0 | 0.178 | 0.175 | 0.172 | 0.210 | -0.0002 | -0.0008 | -15.44% | [-0.2732, -0.0340] |
| same_pts_reb_oo | 822 | 16 | 2.0 | 0.218 | 0.207 | 0.209 | 0.247 | 0.0002 | 0.0007 | -11.87% | [-0.2225, -0.0140] |
| same_pts_tpm_oo | 770 | 16 | 2.0 | 0.266 | 0.187 | 0.248 | 0.225 | -0.0070 | -0.0204 | 18.13% | [0.0562, 0.3091] |
| tm2_oo | 208 | 16 | 2.0 | 0.226 | 0.208 | 0.189 | 0.247 | 0.0007 | 0.0042 | -8.59% | [-0.2888, 0.1279] |
| tm3_oo | 208 | 16 | 3.0 | 0.096 | 0.094 | 0.071 | 0.128 | 0.0009 | 0.0042 | -24.95% | [-0.5290, 0.0547] |
| tm4_oo | 207 | 16 | 4.0 | 0.029 | 0.044 | 0.024 | 0.072 | 0.0004 | -0.0037 | -59.58% | [-0.8603, -0.2941] |
| tm5_oo | 202 | 16 | 5.0 | 0.005 | 0.018 | 0.007 | 0.040 | -0.0001 | -0.0071 | -87.48% | [-1.0000, -0.6084] |
| tm6_oo | 181 | 16 | 6.0 | 0.006 | 0.009 | 0.002 | 0.028 | 0.0005 | 0.0013 | -80.51% | [-1.0000, -0.4017] |
| tm_ast_oo | 208 | 16 | 2.0 | 0.183 | 0.197 | 0.183 | 0.236 | -0.0006 | -0.0027 | -22.44% | [-0.4254, -0.0219] |
| tm_pts_oo | 208 | 16 | 2.0 | 0.226 | 0.207 | 0.188 | 0.247 | 0.0008 | 0.0043 | -8.47% | [-0.2804, 0.1244] |
| tm_reb_oo | 208 | 16 | 2.0 | 0.221 | 0.207 | 0.171 | 0.248 | 0.0029 | 0.0102 | -10.67% | [-0.3186, 0.1301] |
| tm_tpm_oo | 208 | 16 | 2.0 | 0.207 | 0.184 | 0.165 | 0.222 | 0.0019 | 0.0046 | -6.68% | [-0.2927, 0.1796] |
| ALL | 6080 | 16 | 2.8 | 0.149 | 0.134 | 0.139 | 0.168 | n/a | n/a | -10.99% | [-0.2007, -0.0222] |

## Shadow Maker Fill-Conditional Diagnostic (maker_fill_simulator.py; <15 dates -> diagnostic only)
- shadow cache rows=9,989, filtered NBA rows=5,536, matched F3 rows=2,081, shadow ET dates=9; strict min ask<=L at bid and bid+1c.
- SH_ALL_NBA_PROPS_YES: n=1040, fills=228, fill_rate=0.219, y_fill=0.4956, AS=-0.0486, ROI_fill=-6.55%, CI_gid=[-0.1850, 0.0396].
- SH_PTS_YES: n=319, fills=93, fill_rate=0.292, y_fill=0.4731, AS=-0.0567, ROI_fill=-15.37%, CI_gid=[-0.3352, -0.0013].
- SH_REB_YES: n=274, fills=60, fill_rate=0.219, y_fill=0.5500, AS=-0.0266, ROI_fill=0.73%, CI_gid=[-0.2453, 0.2337].
- SH_AST_YES: n=217, fills=39, fill_rate=0.180, y_fill=0.5128, AS=0.0059, ROI_fill=5.32%, CI_gid=[-0.2176, 0.2733].
- SH_3PT_YES: n=230, fills=36, fill_rate=0.157, y_fill=0.4444, AS=-0.1164, ROI_fill=-6.87%, CI_gid=[-0.3926, 0.2479].
- Model-edge AS diagnostic: n=71, bid={"ci": [0.026106474317637254, 0.5683191954190087], "p_two": 0.02798600699650175, "point": 0.27698392865728144, "arm_as": -0.32560066280033134, "base_as": -0.0486167341430499}, date_bid={"ci": [0.06533809137379742, 0.523235806183485], "p_two": 0.008995502248875561, "point": 0.27698392865728144, "arm_as": -0.32560066280033134, "base_as": -0.0486167341430499}.

## Frozen Evaluator / Blind Recompute & Gates
- Primary F3 panel: F3_REAL_ASK_COMBO:same_pts_tpm_oo n=770 selection=positive_rfq_roi_ci15d; frozen_evaluator metrics={"n": 770, "hit_rate": 0.2662337662337662, "brier": 0.16336083002163687, "log_loss": 0.5019887362737766, "brier_model": 0.16336083002163687, "brier_market": 0.16668973732218217, "brier_skill_vs_market": 0.019970679383285006, "roi_post_fee": 0.18126048432208622, "p_value_roi_post_fee_le0": 0.0024987506246876563}; blind_recompute=PROMOTE_OK.
- Gate axis: F1 pass vs B1=['same_4stat_oo', 'same_pts_tpm_oo', 'tm4_oo', 'tm5_oo'], vs INDEP=['opp_pts_oo', 'same_3stat_oo', 'same_4stat_oo', 'same_pts_ast_oo', 'same_pts_reb_oo', 'same_pts_tpm_oo', 'tm2_oo', 'tm3_oo', 'tm4_oo', 'tm5_oo', 'tm6_oo', 'tm_ast_oo', 'tm_pts_oo', 'tm_reb_oo', 'tm_tpm_oo']; F2 vs B1=['same_4stat_oo', 'same_pts_tpm_oo'], vs INDEP=['cross2x2_oo', 'cross3x3_oo', 'opp_pts_oo', 'same_3stat_oo', 'same_4stat_oo', 'same_pts_ast_oo', 'same_pts_reb_oo', 'same_pts_tpm_oo', 'tm2_oo', 'tm3_oo', 'tm_ast_oo', 'tm_pts_oo', 'tm_reb_oo']; common both=['same_4stat_oo', 'same_pts_tpm_oo']; F3 mid pass=['same_pts_tpm_oo']; F3 INDEP pass=['same_pts_ast_oo', 'same_pts_tpm_oo']; F3 ROI pass=['ALL', 'same_pts_tpm_oo']; matched edge families=['same_pts_tpm_oo']; tail pass={'F1_vs_B1': False, 'F1_vs_INDEP': True, 'F2_vs_B1': False, 'F2_vs_INDEP': True, 'F3_vs_B1': False, 'F3_vs_INDEP': False, 'all': False}.
- **EDGE=False; DEPLOYABLE_FIX=False; verdict=NO EDGE.** The simulator's anchored marginals equal the market marginals by construction, so any OOS edge is pure joint game-script correlation; nothing is wired live.

## Guardrails
- CoS-064: ET slate_date from UTC->America/New_York; Nov 28-29 excluded; zero translated_main_fair/synthetic-ask rows; real-vig consensus_main / real Kalshi asks only (historical tail diagnostic uses alt-ladder probabilities derived from real-vig main nv_over, never ROI); DNP excluded; shadow maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; no SQLite written (only read-only odds_hist.db schema probe; no rows used); no live wiring, API calls, secrets, bets, or git commit/push. Temp prediction files deleted after frozen_evaluator+blind_recompute.
- Artifacts: script `fbq610_cos085c_joint_nba_pbp_50k_mc_game_script_simulator.py`, JSON `fbq610_cos085c_joint_nba_pbp_50k_mc_game_script_simulator.json`, report `fbq610_cos085c_joint_nba_pbp_50k_mc_game_script_simulator.md`; 5-line summary appended to MASTER_FINDINGS.md.
