# FBQ-622: Cross-Sport Arithmetic-Containment SGP Audit vs Empirical Kalshi RFQ Multipliers

**Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=False; generated 2026-12-26T00:55:03.315488+00:00)

## Executive summary
- RFQ audit: 183 pregame priced combos parsed from `data/real_kalshi_combos.jsonl`; containment combos n=50, empirical containment pair cut OO=1.0273, UU=1.0335, non-containment=1.0339, canonical constant=1.0854. Empirical tax is not above 1.0854; 1.0854 is the conservative cut.
- F3 coverage gate: True (Dec settled ET dates=20, valid ticker-sides=58,148, matched F3 legs=26818, dates=16); F3 real-vig book B1 is unavailable by data and explicitly marked; Kalshi mid and two-sided devig fair are evaluated separately.
- NBA historical F1/F2 real-vig consensus_main cells=8; NFL/NHL cells=4; formal tests=160 (BH<=0.05=73, Holm<=0.05=0).
- Primary F3 cell for frozen evaluation: `same_pts_tpm_oo_HIGH3PA`; fused frozen metrics={"n": 510, "hit_rate": 0.31176470588235294, "brier": 0.15968165877152848, "log_loss": 0.49178357727082794, "brier_model": 0.15968165877152848, "brier_market": 0.16888426628105493, "brier_skill_vs_market": 0.05449061485817508, "roi_post_fee": 0.3177805499357383, "p_value_roi_post_fee_le0": 0.0004997501249375312}; blind_recompute=PROMOTE_OK.

## Data & fixed split
- Historical F1/F2 NBA: `fs_parlay_legs.parquet` real-vig `consensus_main` only, joined to `fs_nba_base.parquet`; F1 train 2023-24 -> test 2024-25; F2 train <=2024-25 -> test 2025-26; main lines only; Nov 28-29 excluded; translated_main_fair rows used=0.
- Historical NFL/NHL: `book_contract` only (`fair != ask`), main `alt_dist==0`; F1/F2 same folds; available markets NFL Rec+Rec Yds, NHL SOG+Points.
- F3 Dec-2026: `quote_time_log` nearest T-60 entry + `results.jsonl`; UTC -> America/New_York ET `slate_date`; pregame/ask_valid/spread<=0.05/0<bid<ask<1; Nov 28-29 excluded; DNP excluded via raw boxes; main line by |mid-0.5| per player/series; alt-line ladder = pairs with at least one non-main leg; asks in [0.05,0.95], product<0.98.

## RFQ multiplier audit
| subset | n | median n_legs | raw cut median | per-leg cut median | pair2 cut estimate | pair2 CI95 |
|---|---|---|---|---|---|---|
| containment_all | 50 | 43.5 | +2.044 | +1.0166 | +1.0335 | [1.026, 1.044] |
| containment_YES_YES | 18 | 43.0 | +1.917 | +1.0136 | +1.0273 | [1.013, 1.047] |
| containment_NO_NO | 18 | 37.5 | +1.820 | +1.0166 | +1.0335 | [1.021, 1.060] |
| containment_MIXED | 14 | 52.5 | +3.463 | +1.0208 | +1.0421 | [1.030, 1.071] |
| noncontainment_all | 133 | 28.0 | +1.532 | +1.0168 | +1.0339 | [1.025, 1.042] |
| noncontainment_YES_YES | 11 | 15.0 | +1.214 | +1.0117 | +1.0235 | [1.004, 1.081] |
| noncontainment_NO_NO | 8 | 19.5 | +1.403 | +1.0205 | +1.0415 | [1.003, 1.074] |
| noncontainment_MIXED | 108 | 30.0 | +1.585 | +1.0173 | +1.0349 | [1.025, 1.043] |
| all_pregame | 183 | 34.0 | +1.630 | +1.0168 | +1.0338 | [1.027, 1.041] |


- Direct 2-leg priced pregame rows: 1 (containment 2-leg priced quotes are nearly absent; see JSON detail).
- OLS log-cut linear_n predicted n=2: {"beta": [-0.20938939951747457, 0.02738996571488088, -0.0634962002360523, 0.3588530711375225, -0.07377718184193874], "n": 183, "pred_n2_noncont_MIXED": 0.8567497002572456, "pred_n2_noncont_NO_NO": 1.2265969198150892, "pred_n2_noncont_YES_YES": 0.7958164979482846, "pred_n2_cont_MIXED": 0.8040404755682335, "pred_n2_cont_NO_NO": 1.1511338380889198, "pred_n2_cont_YES_YES": 0.746856024908161}

## NBA historical F1/F2 walk-forward (real-vig B1)
| fold | cell | n | dBrier vs B1 | dLL vs B1 | dBrier gid CI95 |
|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo_ALL | 5842 | -0.01055 | -0.02672 | [-0.0132, -0.0078] |
| F1 | same_pts_tpm_oo_HIGH3PA | 2525 | -0.01296 | -0.03334 | [-0.0186, -0.0078] |
| F1 | same_pts_tpm_oo_LOW3PA | 1014 | +0.00368 | +0.00786 | [-0.0025, 0.0099] |
| F1 | same_pts_tpm_uu_ALL | 5842 | -0.02046 | -0.04915 | [-0.0235, -0.0176] |
| F1 | same_pts_tpm_uu_HIGH3PA | 2525 | -0.02734 | -0.06604 | [-0.0337, -0.0209] |
| F1 | same_pts_tpm_uu_LOW3PA | 1014 | -0.00708 | -0.01700 | [-0.0119, -0.0025] |
| F1 | same_pts_reb_oo_ALL | 6377 | +0.00097 | +0.00224 | [-0.0001, 0.0020] |
| F1 | same_pts_ast_oo_ALL | 6227 | +0.00087 | +0.00203 | [-0.0000, 0.0018] |
| F2 | same_pts_tpm_oo_ALL | 5476 | -0.01321 | -0.03318 | [-0.0155, -0.0107] |
| F2 | same_pts_tpm_oo_HIGH3PA | 2118 | -0.02023 | -0.05008 | [-0.0255, -0.0148] |
| F2 | same_pts_tpm_oo_LOW3PA | 1057 | -0.00262 | -0.00738 | [-0.0067, 0.0013] |
| F2 | same_pts_tpm_uu_ALL | 5476 | -0.02234 | -0.05344 | [-0.0258, -0.0187] |
| F2 | same_pts_tpm_uu_HIGH3PA | 2118 | -0.02824 | -0.06682 | [-0.0354, -0.0213] |
| F2 | same_pts_tpm_uu_LOW3PA | 1057 | -0.01496 | -0.03566 | [-0.0205, -0.0093] |
| F2 | same_pts_reb_oo_ALL | 6117 | -0.00056 | -0.00155 | [-0.0013, 0.0003] |
| F2 | same_pts_ast_oo_ALL | 5634 | +0.00032 | +0.00075 | [-0.0002, 0.0009] |


### Creative variables WF-tested
| variable | fold | n | dBrier vs B1 | dLL vs B1 | logit weight |
|---|---|---|---|---|---|
| contain_ratio | F1 | 5842 | -0.01181 | -0.02952 | +0.112 |
| contain_ratio | F2 | 5476 | -0.01306 | -0.03282 | +0.123 |
| tpm_implies_pts | F1 | 5842 | -0.01078 | -0.02717 | +0.094 |
| tpm_implies_pts | F2 | 5476 | -0.01246 | -0.03147 | +0.061 |
| teammate_abs_shock | F1 | 5842 | -0.01099 | -0.02764 | +0.025 |
| teammate_abs_shock | F2 | 5476 | -0.01213 | -0.03077 | +0.023 |
| prior_tpa_share_sd_pace | F1 | 5842 | -0.01106 | -0.02783 | +0.027 |
| prior_tpa_share_sd_pace | F2 | 5476 | -0.01235 | -0.03122 | +0.041 |
| opp_corner3_share | F1 | 5842 | -0.01061 | -0.02685 | +0.093 |
| opp_corner3_share | F2 | 5476 | -0.01234 | -0.03120 | +0.052 |
| pullup_proxy_box | F1 | 5842 | -0.01099 | -0.02764 | +0.005 |
| pullup_proxy_box | F2 | 5476 | -0.01229 | -0.03109 | +0.031 |
| prior_min_cv | F1 | 5842 | -0.01113 | -0.02796 | +0.030 |
| prior_min_cv | F2 | 5476 | -0.01206 | -0.03065 | +0.050 |
| prior_fta_rate | F1 | 5842 | -0.01112 | -0.02791 | -0.119 |
| prior_fta_rate | F2 | 5476 | -0.01211 | -0.03067 | -0.094 |


## Cross-sport historical F1/F2 (real-vig B1)
| sport | fold | cell | n | dBrier vs B1 | dLL vs B1 |
|---|---|---|---|---|---|
| NFL | F1 | same_rec_recp_oo | 2116 | -0.01761 | -0.04383 |
| NFL | F1 | same_rec_recp_uu | 2116 | -0.02280 | -0.05507 |
| NFL | F2 | same_rec_recp_oo | 2355 | -0.01904 | -0.04665 |
| NFL | F2 | same_rec_recp_uu | 2355 | -0.03097 | -0.07319 |
| NHL | F1 | same_sog_pts_oo | 1147 | +0.00387 | +0.00981 |
| NHL | F1 | same_sog_pts_uu | 1147 | +0.00418 | +0.00842 |
| NHL | F2 | same_sog_pts_oo | 1151 | +0.00193 | +0.00520 |
| NHL | F2 | same_sog_pts_uu | 1151 | -0.00237 | -0.00711 |


## F3 Dec-2026 real Kalshi asks (main + archetype + UU + alt + controls)
| cell | n | dates | dBrier mid | dLL mid | dBrier devig | dLL devig | ROI emp RFQ | ROI const 1.0854 |
|---|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo_HIGH3PA | 510 | 16 | -0.01263 | -0.03513 | -0.01263 | -0.03513 | +31.78% | +24.93% |
| same_pts_tpm_oo_ALL | 1172 | 16 | -0.00460 | -0.01713 | -0.00460 | -0.01713 | +22.89% | +16.57% |
| same_pts_tpm_uu_HIGH3PA | 509 | 16 | -0.00312 | -0.01184 | -0.00312 | -0.01184 | +14.73% | +9.45% |
| same_pts_tpm_oo_ALT | 7896 | 16 | -0.00035 | -0.00874 | -0.00035 | -0.00874 | +13.45% | +7.76% |
| same_pts_tpm_uu_ALL | 1171 | 16 | -0.00095 | -0.00588 | -0.00095 | -0.00588 | +9.68% | +4.63% |
| same_pts_tpm_uu_LOW3PA | 180 | 16 | -0.00646 | -0.01118 | -0.00646 | -0.01118 | +7.93% | +2.94% |
| same_pts_tpm_oo_LOW3PA | 180 | 16 | -0.00037 | -0.00222 | -0.00037 | -0.00222 | +3.37% | -1.85% |
| same_pts_tpm_uu_ALT | 7342 | 16 | +0.00426 | +0.00822 | +0.00426 | +0.00822 | +1.23% | -3.35% |
| same_pts_reb_oo_ALL | 1333 | 16 | +0.00047 | +0.00082 | +0.00047 | +0.00082 | -3.69% | -8.64% |
| same_pts_ast_oo_ALL | 1185 | 16 | -0.00018 | -0.00016 | -0.00018 | -0.00016 | -8.20% | -12.95% |


### F3 ROI clustered CIs (empirical RFQ arm)
| cell | arm | cut | n | dates | ROI | gid CI95 | date CI95 |
|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo_HIGH3PA | RFQ_EMP_ALL | 1.0273 | 510 | 16 | +31.78% | [0.160, 0.477] | [0.166, 0.463] |
| same_pts_tpm_oo_HIGH3PA | RFQ_EMP_EDGE | 1.0273 | 510 | 16 | -7.69% | [-0.191, 0.032] | [-0.191, 0.023] |
| same_pts_tpm_oo_HIGH3PA | RFQ_CONST_ALL | 1.0854 | 510 | 16 | +24.93% | [0.104, 0.398] | [0.110, 0.389] |
| same_pts_tpm_oo_ALL | RFQ_EMP_ALL | 1.0273 | 1172 | 16 | +22.89% | [0.119, 0.335] | [0.137, 0.333] |
| same_pts_tpm_oo_ALL | RFQ_EMP_EDGE | 1.0273 | 1172 | 16 | -11.54% | [-0.196, -0.040] | [-0.187, -0.041] |
| same_pts_tpm_oo_ALL | RFQ_CONST_ALL | 1.0854 | 1172 | 16 | +16.57% | [0.062, 0.269] | [0.074, 0.267] |
| same_pts_tpm_uu_HIGH3PA | RFQ_EMP_ALL | 1.0335 | 509 | 16 | +14.73% | [0.050, 0.260] | [0.016, 0.292] |
| same_pts_tpm_uu_HIGH3PA | RFQ_EMP_EDGE | 1.0335 | 509 | 16 | -18.77% | [-0.262, -0.109] | [-0.282, -0.073] |
| same_pts_tpm_uu_HIGH3PA | RFQ_CONST_ALL | 1.0854 | 509 | 16 | +9.45% | [0.000, 0.196] | [-0.030, 0.232] |
| same_pts_tpm_oo_ALT | RFQ_EMP_ALL | 1.0273 | 7896 | 16 | +13.45% | [0.051, 0.221] | [0.053, 0.237] |
| same_pts_tpm_oo_ALT | RFQ_EMP_EDGE | 1.0273 | 7896 | 16 | -14.27% | [-0.205, -0.078] | [-0.203, -0.070] |
| same_pts_tpm_oo_ALT | RFQ_CONST_ALL | 1.0854 | 7896 | 16 | +7.76% | [-0.003, 0.158] | [0.000, 0.169] |
| same_pts_tpm_uu_ALL | RFQ_EMP_ALL | 1.0335 | 1171 | 16 | +9.68% | [0.038, 0.157] | [0.037, 0.162] |
| same_pts_tpm_uu_ALL | RFQ_EMP_EDGE | 1.0335 | 1171 | 16 | -18.71% | [-0.233, -0.142] | [-0.233, -0.134] |
| same_pts_tpm_uu_ALL | RFQ_CONST_ALL | 1.0854 | 1171 | 16 | +4.63% | [-0.012, 0.105] | [-0.013, 0.109] |
| same_pts_tpm_uu_LOW3PA | RFQ_EMP_ALL | 1.0335 | 180 | 16 | +7.93% | [-0.060, 0.234] | [-0.087, 0.276] |
| same_pts_tpm_uu_LOW3PA | RFQ_EMP_EDGE | 1.0335 | 180 | 16 | -12.72% | [-0.246, -0.007] | [-0.252, 0.034] |
| same_pts_tpm_uu_LOW3PA | RFQ_CONST_ALL | 1.0854 | 180 | 16 | +2.94% | [-0.103, 0.170] | [-0.124, 0.218] |
| same_pts_tpm_oo_LOW3PA | RFQ_EMP_ALL | 1.0273 | 180 | 16 | +3.37% | [-0.265, 0.324] | [-0.216, 0.304] |
| same_pts_tpm_oo_LOW3PA | RFQ_EMP_EDGE | 1.0273 | 180 | 16 | -15.75% | [-0.392, 0.086] | [-0.367, 0.060] |
| same_pts_tpm_oo_LOW3PA | RFQ_CONST_ALL | 1.0854 | 180 | 16 | -1.85% | [-0.293, 0.260] | [-0.257, 0.250] |
| same_pts_tpm_uu_ALT | RFQ_EMP_ALL | 1.0335 | 7342 | 16 | +1.23% | [-0.030, 0.055] | [-0.024, 0.049] |
| same_pts_tpm_uu_ALT | RFQ_EMP_EDGE | 1.0335 | 7342 | 16 | -19.16% | [-0.225, -0.155] | [-0.220, -0.160] |
| same_pts_tpm_uu_ALT | RFQ_CONST_ALL | 1.0854 | 7342 | 16 | -3.35% | [-0.076, 0.009] | [-0.067, 0.005] |
| same_pts_reb_oo_ALL | RFQ_EMP_ALL | 1.0273 | 1333 | 16 | -3.69% | [-0.124, 0.052] | [-0.112, 0.070] |
| same_pts_reb_oo_ALL | RFQ_EMP_EDGE | 1.0273 | 1333 | 16 | -10.49% | [-0.187, -0.022] | [-0.175, -0.008] |
| same_pts_reb_oo_ALL | RFQ_CONST_ALL | 1.0854 | 1333 | 16 | -8.64% | [-0.167, -0.003] | [-0.160, 0.012] |
| same_pts_ast_oo_ALL | RFQ_EMP_ALL | 1.0273 | 1185 | 16 | -8.20% | [-0.181, 0.021] | [-0.154, -0.004] |
| same_pts_ast_oo_ALL | RFQ_EMP_EDGE | 1.0273 | 1185 | 16 | -11.51% | [-0.212, -0.017] | [-0.180, -0.036] |
| same_pts_ast_oo_ALL | RFQ_CONST_ALL | 1.0854 | 1185 | 16 | -12.95% | [-0.226, -0.038] | [-0.201, -0.050] |


## Gate checks
| cell | F1 B1 | F2 B1 | F3 mid | F3 devig | F3 emp ROI | EDGE pass |
|---|---|---|---|---|---|---|
| same_pts_tpm_oo_ALL | True | True | False | False | True | False |
| same_pts_tpm_oo_HIGH3PA | True | True | True | True | True | True |
| same_pts_tpm_oo_LOW3PA | False | False | False | False | False | False |
| same_pts_tpm_uu_ALL | True | True | False | False | True | False |
| same_pts_tpm_uu_HIGH3PA | True | True | False | False | True | False |
| same_pts_tpm_uu_LOW3PA | True | True | False | False | False | False |
| same_pts_tpm_oo_ALT | False | False | False | False | True | False |
| same_pts_tpm_uu_ALT | False | False | False | False | False | False |
| same_pts_reb_oo_ALL | False | False | False | False | False | False |
| same_pts_ast_oo_ALL | False | False | False | False | False | False |


## Hypothesis checks
{
  "parent_F3_same_pts_tpm_oo_ALL_emp_ROI": 0.2289288197872024,
  "archetype_and_side_ROI_deltas_vs_parent": {
    "same_pts_tpm_oo_HIGH3PA": 0.08885173014853567,
    "same_pts_tpm_oo_LOW3PA": -0.19526724657910144,
    "same_pts_tpm_uu_ALL": -0.13217305152089837,
    "same_pts_tpm_oo_ALT": -0.09444786550677148
  },
  "hypothesis_1_any_cell_improves_4pp": true,
  "hypothesis_2_rfq_cut_gt_10854": false,
  "hypothesis_3_cross_sport_descriptive_only": true
}

## Cross-sport descriptive containment (no-odds pair families)
NFL PBP co-hit lift (descriptive only, no odds rows): {"available": true, "nfl_pbp_files": ["nfl_play_by_play_2025.parquet", "nfl_play_by_play_2026.parquet"], "qb_pass_yds_pass_td": {"n_player_games": 1111, "thresholds": [{"n_player_games": 1111, "line_a": 225, "line_b": 2, "p_a": 0.40414041404140416, "p_b": 0.36543654365436545, "p_joint": 0.252025202520252, "indep_product": 0.1476876760583349, "lift_joint_over_product": 1.7064741571307886}, {"n_player_games": 1111, "line_a": 250, "line_b": 2, "p_a": 0.3096309630963096, "p_b": 0.36543654365436545, "p_joint": 0.2007200720072007, "indep_product": 0.11315046896228777, "lift_joint_over_product": 1.7739216977889791}, {"n_player_games": 1111, "line_a": 200, "line_b": 1, "p_a": 0.5139513951395139, "p_b": 0.6687668766876688, "p_joint": 0.45724572457245727, "indep_product": 0.34371366929672265, "lift_joint_over_product": 1.330309980129781}, {"n_player_games": 1111, "line_a": 275, "line_b": 2, "p_a": 0.20432043204320433, "p_b": 0.36543654365436545, "p_joint": 0.1467146714671467, "indep_product": 0.07466615248383525, "lift_joint_over_product": 1.964942167053666}]}, "wr_rec_rec_yds": {"n_player_games": 7384, "thresholds": [{"n_player_games": 7384, "line_a": 4, "line_b": 50, "p_a": 0.2673347778981582, "p_b": 0.19312026002166846, "p_joint": 0.15763813651137595, "indep_product": 0.05162776182052729, "lift_joint_over_product": 3.0533598775668547}, {"n_player_games": 7384, "line_a": 5, "line_b": 60, "p_a": 0.17172264355362946, "p_b": 0.1416576381365114, "p_joint": 0.10278981581798483, "indep_product": 0.02432582410036517, "lift_joint_over_product": 4.2255430029374335}, {"n_player_games": 7384, "line_a": 3, "line_b": 40, "p_a": 0.41075297941495126, "p_b": 0.26435536294691225, "p_joint": 0.23564463705308775, "indep_product": 0.10858475295476502, "lift_joint_over_product": 2.1701448006356308}, {"n_player_games": 7384, "line_a": 6, "line_b": 70, "p_a": 0.1049566630552546, "p_b": 0.10143553629469122, "p_joint": 0.06473456121343445, "indep_product": 0.010646335404710956, "lift_joint_over_product": 6.080454799948318}]}, "rb_rush_yds_rush_td": {"n_player_games": 3791, "thresholds": [{"n_player_games": 3791, "line_a": 50, "line_b": 1, "p_a": 0.20205750461619626, "p_b": 0.1867581113162754, "p_joint": 0.0965444473753627, "indep_product": 0.03773587793940041, "lift_joint_over_product": 2.5584258972429965}, {"n_player_games": 3791, "line_a": 60, "line_b": 1, "p_a": 0.15141123714059615, "p_b": 0.1867581113162754, "p_joint": 0.0801899235030335, "indep_product": 0.02827727668043843, "lift_joint_over_product": 2.8358432252603394}, {"n_player_games": 3791, "line_a": 70, "line_b": 1, "p_a": 0.10946979688736481, "p_b": 0.1867581113162754, "p_joint": 0.06278026905829596, "indep_product": 0.020444372512860538, "lift_joint_over_product": 3.070784834252263}, {"n_player_games": 3791, "line_a": 80, "line_b": 1, "p_a": 0.07992614085993141, "p_b": 0.1867581113162754, "p_joint": 0.05011870218939594, "indep_product": 0.014926855111799378, "lift_joint_over_product": 3.3576196602711117}]}, "note": "Descriptive PBP containment co-hit lift only; no historical/F3 odds rows exist for QB Pass Yds+Pass TD, RB Rush Yds+ATTD in derived market scans."}

NHL box co-hit lift (descriptive only, no settled SOG quotes): {"available": true, "source": "nhl_player_box_2026-10-07_2026-11-30.parquet", "n_player_games": 15320, "date_min": "2026-10-07", "date_max": "2026-11-30", "sog_points": [{"n_player_games": 15320, "line_a": 2, "line_b": 1, "p_a": 0.37898172323759793, "p_b": 0.3164490861618799, "p_joint": 0.18922976501305483, "indep_product": 0.11992841999059235, "lift_joint_over_product": 1.57785589960994}, {"n_player_games": 15320, "line_a": 3, "line_b": 1, "p_a": 0.19073107049608354, "p_b": 0.3164490861618799, "p_joint": 0.10835509138381201, "indep_product": 0.060356672961162726, "lift_joint_over_product": 1.7952462597389105}, {"n_player_games": 15320, "line_a": 3, "line_b": 2, "p_a": 0.19073107049608354, "p_b": 0.08244125326370758, "p_joint": 0.03981723237597911, "indep_product": 0.015724108488025686, "lift_joint_over_product": 2.532241011075506}, {"n_player_games": 15320, "line_a": 4, "line_b": 2, "p_a": 0.08622715404699739, "p_b": 0.08244125326370758, "p_joint": 0.023237597911227155, "indep_product": 0.007108674644997239, "lift_joint_over_product": 3.268907225565699}], "sog_goals": [{"n_player_games": 15320, "line_a": 2, "line_b": 1, "p_a": 0.37898172323759793, "p_b": 0.1370757180156658, "p_joint": 0.10881201044386422, "indep_product": 0.05194919182760807, "lift_joint_over_product": 2.094585240227679}, {"n_player_games": 15320, "line_a": 3, "line_b": 1, "p_a": 0.19073107049608354, "p_b": 0.1370757180156658, "p_joint": 0.06684073107049608, "indep_product": 0.02614459843614722, "lift_joint_over_product": 2.5565789902545553}, {"n_player_games": 15320, "line_a": 3, "line_b": 2, "p_a": 0.19073107049608354, "p_b": 0.01703655352480418, "p_joint": 0.013838120104438642, "indep_product": 0.0032494000913497263, "lift_joint_over_product": 4.258669205210309}], "note": "Descriptive 2026-27 NHL player box co-hit lift (through Nov 30); KXNHLSOG has no settled quote_time_log tickers, KXNHLPTS is quote-log only and no historical odds rows for SOG+Points exist."}

NBA 2026-27 PBP 3PA text parse: {"available": true, "pbp_rows": 148026, "three_point_text_rows": 19026, "parsed_name_match_rate": 0.9884149825964985, "pid_match_rate": 0.8917796699253653, "distinct_pids": 346, "pullup_proxy_share": 0.22017239566908442, "assisted_proxy_share": 0.2938610322716283, "date_min": "2026-10-21", "date_max": "2026-12-01"}

## Frozen evaluator / blind recompute / maker diagnostic
{
  "frozen_evaluator": {
    "preds_rows": 510,
    "variant": "FBQ622_PRIMARY_F3_OOS",
    "panel": "same_pts_tpm_oo_HIGH3PA",
    "metrics": {
      "n": 510,
      "hit_rate": 0.31176470588235294,
      "brier": 0.15968165877152848,
      "log_loss": 0.49178357727082794,
      "brier_model": 0.15968165877152848,
      "brier_market": 0.16888426628105493,
      "brier_skill_vs_market": 0.05449061485817508,
      "roi_post_fee": 0.3177805499357383,
      "p_value_roi_post_fee_le0": 0.0004997501249375312
    }
  },
  "blind_recompute": {
    "result": "PROMOTE_OK",
    "tol": 0.01,
    "n_recomputed": 510,
    "split": {
      "status": "CLEAN",
      "checks": [
        "dates parseable (2026-12-03 .. 2026-12-23)"
      ]
    },
    "comparisons": [
      {
        "claim_path": "n",
        "metric": "n",
        "claimed_raw": 510,
        "claimed": 510.0,
        "units": "count",
        "recomputed": 510,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "hit_rate",
        "metric": "hit_rate",
        "claimed_raw": 0.31176470588235294,
        "claimed": 0.31176470588235294,
        "units": "fraction",
        "recomputed": 0.31176470588235294,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "brier_model",
        "metric": "brier_model",
        "claimed_raw": 0.15968165877152848,
        "claimed": 0.15968165877152848,
        "units": "fraction",
        "recomputed": 0.15968165877152848,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "roi_post_fee",
        "metric": "roi_post_fee",
        "claimed_raw": 0.3177805499357383,
        "claimed": 0.3177805499357383,
        "units": "fraction",
        "recomputed": 0.3177805499357383,
        "diff": 0.0,
        "status": "MATCH"
      },
      {
        "claim_path": "log_loss",
        "metric": "log_loss",
        "claimed_raw": 0.49178357727082794,
        "claimed": 0.49178357727082794,
        "units": "fraction",
        "recomputed": 0.49178357727082794,
        "diff": 0.0,
        "status": "MATCH"
      }
    ],
    "blocks": [],
    "notes": [
      "split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"
    ]
  }
}
Shadow maker diagnostic (diagnostic only, no maker ROI claim): {"available": true, "shadow_cache_rows": 9989, "shadow_dates": ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"], "shadow_n_dates": 10, "diagnostic_only_lt15_dates": true, "schema_columns": ["ticker", "tid", "gid", "slate_date", "series", "sport", "side", "entry_ts", "tip_ts", "minutes_to_tip", "L", "ask", "bid", "spread", "hit", "model_p", "min_side_ask_pretip", "fill_at_L", "fill_at_L_plus_1c"], "rows_where_ask_le_bid_pretip": 0, "fill_conditional_hit_rate": null, "note": "No maker ROI/EDGE claim; shadow cache has fewer than 15 ET dates and no SGP pair fill labels. Maker ROI gate not claimed."}

## Guardrails
- Research only; no SQLite opened/written; no bets/APIs/secrets; no live processes touched; all writes under `research/freebuff_runs/`.
- `translated_main_fair` (fair==ask) rows strictly banned and used=0; F3 asks are real Kalshi quotes from quote_time_log; exact ceil taker fees.
- ET slate dates from UTC->America/New_York everywhere; Nov 28-29 excluded; DNP excluded; full F3 coverage gate reported.
- Maker ROI/EDGE not claimed; shadow diagnostic only (dates<15). Temp prediction dumps deleted after frozen evaluator/blind recompute; final predictions parquet kept.

## Artifacts
- Script: `fbq622_containment_sgp_vs_rfq.py`
- Metrics JSON: `fbq622_containment_sgp_vs_rfq.json`
- Report MD: `fbq622_containment_sgp_vs_rfq.md`
- Per-row F3 OOS predictions: `fbq622_containment_sgp_vs_rfq_preds.parquet`
