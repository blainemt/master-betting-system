# FBQ-707 - FBQ-688 Child #1: Hierarchical LKJ(eta=3) cross-stat covariance and role-conditional teammate archetype cannibalization

- Generated: 2026-12-26T17:14:37.995829+00:00
- Verdict: **NO EDGE**; EDGE=False; DEPLOYABLE_FIX=False
- Winner model (chosen on historical F1/F2 target-cell mean dBrier): `M_LKJ_COV` (marg=`B1_MARKET`, pair=`LKJ_COV`)
- Scope: research only; read-only inputs; no bets/APIs/live wiring; no SQLite writes.

## Guardrails and data audit

- Historical legs audit (real-vig consensus_main only): `{"ast": {"alt_dist_nonzero_used": 0, "consensus_fair_eq_ask_rate": 0.0, "consensus_main_yes_main_rows": 18195, "nba_rows": 151915, "translated_fair_eq_ask_rate": 1.0, "translated_main_fair_rows_audited": 115525, "translated_rows_used": 0}, "pts": {"alt_dist_nonzero_used": 0, "consensus_fair_eq_ask_rate": 0.0, "consensus_main_yes_main_rows": 19347, "nba_rows": 298741, "translated_fair_eq_ask_rate": 1.0, "translated_main_fair_rows_audited": 260047, "translated_rows_used": 0}, "reb": {"alt_dist_nonzero_used": 0, "consensus_fair_eq_ask_rate": 0.0, "consensus_main_yes_main_rows": 19146, "nba_rows": 213610, "translated_fair_eq_ask_rate": 1.0, "translated_main_fair_rows_audited": 175318, "translated_rows_used": 0}, "tpm": {"alt_dist_nonzero_used": 0, "consensus_fair_eq_ask_rate": 0.0, "consensus_main_yes_main_rows": 17255, "nba_rows": 115041, "translated_fair_eq_ask_rate": 1.0, "translated_main_fair_rows_audited": 80531, "translated_rows_used": 0}}`
- Historical marginal panel: rows=71895, games=1266, dates=466, by_stat={'ast': 17685, 'pts': 18826, 'reb': 18612, 'tpm': 16772}, by_season={'2023-24': 23407, '2024-25': 24988, '2025-26': 23500}.
- Historical same-player cross-stat pairs: rows=103044, games=1265, by_pair={'ast_tpm': 15990, 'pts_ast': 17651, 'pts_reb': 18524, 'pts_tpm': 16700, 'reb_ast': 17590, 'reb_tpm': 16589}, by_season={'2023-24': 33699, '2024-25': 36074, '2025-26': 33271}.
- Box/PBP feature audit: `{"pbp": {"n_games": 1575, "n_intervals_keys": 33962, "n_overlap_pairs": 136685, "sample_gids": ["401809234", "401809235", "401809236"]}, "pbp_avail_by_season": {"2023-24": 0.0, "2024-25": 0.0, "2025-26": 0.9669271236267987, "2026-27": 0.9570680628272251}, "pgfeat_abs_top_creator_rate": 0.14618232083030716, "pgfeat_abs_top_rim_rate": 0.1524260244125296, "pgfeat_abs_top_wing_rate": 0.15644401752454137, "pgfeat_arch_groups": {"creator": 8926, "other": 53022, "rim": 18518, "wing": 4900}, "pgfeat_pbp_avail": 0.39988988590305274, "pgfeat_rows": 85366, "pgfeat_seasons": {"2023-24": 24295, "2024-25": 25669, "2025-26": 25852, "2026-27": 9550}}`
- F3 global coverage: quote_files=523, quote_total_rows=3032158, settled ET dates Dec-2026=20, valid settled ticker-sides=28240, multi-date >=15 gate=True, full F3 coverage gate=True.
- F3 marginal panel: rows=5396, games=109, dates=17, by_stat={'ast': 1278, 'pts': 1458, 'reb': 1412, 'tpm': 1248}; ET dates: 2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25.
- F3 same-player cross-stat pairs: rows=7545, games=109, dates=17, by_pair={'ast_tpm': 1135, 'pts_ast': 1275, 'pts_reb': 1409, 'pts_tpm': 1244, 'reb_ast': 1269, 'reb_tpm': 1213}.
- F3 per-stat audit: `{"ast": {"dates": 17, "dnp_excluded": 15, "games": 109, "main_players": 1397, "matched": 1278, "no_box_game": 44, "push_excluded": 0, "series_entries": 4867, "skipped_prior": 0, "unmatched": 60}, "pts": {"dates": 17, "dnp_excluded": 17, "games": 109, "main_players": 1584, "matched": 1458, "no_box_game": 45, "push_excluded": 0, "series_entries": 5737, "skipped_prior": 0, "unmatched": 64}, "reb": {"dates": 17, "dnp_excluded": 16, "games": 109, "main_players": 1535, "matched": 1412, "no_box_game": 45, "push_excluded": 0, "series_entries": 6255, "skipped_prior": 0, "unmatched": 62}, "tpm": {"dates": 17, "dnp_excluded": 17, "games": 109, "main_players": 1357, "matched": 1248, "no_box_game": 39, "push_excluded": 0, "series_entries": 6440, "skipped_prior": 0, "unmatched": 53}}`
- `translated_main_fair` rows are NEVER used. F1/F2 use real-vig `consensus_main` fair (B1_market_close); F3 uses Kalshi mid for probability eval and real single-leg Kalshi asks for ROI, exact ceil 0.07 taker fee, spread<=0.05, DNP/push excluded, 15+ ET slate dates. ET slate_date derived from game_start_utc -> America/New_York (no raw UTC [:10] slicing).
- Historical Kalshi mid is unavailable locally (quote archive starts Dec-2026); F3 has no real-vig consensus close. Each fold is benchmarked against its own market baseline (B1_market_close for F1/F2; Kalshi mid/ask for F3).

## Model and mechanism definition

- Six cross-stat residuals (PTS, REB, AST, 3PM, STL, BLK): z = (actual - causal prior-10 mean)/prior sd; causal residual-mean ridge models condition on missing teammate archetypes (top-primary-creator, top-rim-protector, top-high-usage-wing absence + role interactions) and t2735u creative variables.
- Hierarchical LKJ(eta=3) shrinkage on the standardized residual correlation matrix: global R_global -> role archetype (creator/rim/wing/other) R_group = corr(n*S + 3*R_global) -> player R_player = corr(n_p*S_p + 3*R_group); player used if n>=8 else group else global.
- Marginal model market-anchored: p_model = sigmoid(logit(p_market) + eta*(logit(p_resid)-logit(p_market))), eta fit on train. 2-leg model: Gaussian copula on market (or anchor) marginals with LKJ-shrunk player/role cross-stat rho. Baseline B1_market_close = consensus_main fair / Kalshi mid; B1 joint = independent product. LKJ(eta=3) is the hierarchical shrinkage pseudo-weight on the prior correlation.
- PBP stagger intervals: `{"n_games": 1575, "n_intervals_keys": 33962, "n_overlap_pairs": 136685, "sample_gids": ["401809234", "401809235", "401809236"]}`; pbp_avail over panel rows: all panel rows=0.39988988590305274; by season={'2023-24': 0.0, '2024-25': 0.0, '2025-26': 0.9669271236267987, '2026-27': 0.9570680628272251}.
  - pts: rows=18826, games=1266, dates=466, by_season={'2023-24': 6060, '2024-25': 6492, '2025-26': 6274}, pbp_avail=0.326.
  - reb: rows=18612, games=1264, dates=465, by_season={'2023-24': 6086, '2024-25': 6398, '2025-26': 6128}, pbp_avail=0.322.
  - ast: rows=17685, games=1264, dates=465, by_season={'2023-24': 5825, '2024-25': 6234, '2025-26': 5626}, pbp_avail=0.311.
  - tpm: rows=16772, games=1265, dates=465, by_season={'2023-24': 5436, '2024-25': 5864, '2025-26': 5472}, pbp_avail=0.319.

## Fitted dependence / anchors / mechanism coefficients

| fold | n_train_pg | eta_AR | eta_CRE | rho_pair_pooled | n_player_corr_AR |
|---|---:|---:|---:|---:|---:|
| F1 | 24295 | 0.0364 | 0.0364 | 0.3000 | 489 |
| F2 | 49964 | 0.0174 | 0.0174 | 0.3000 | 600 |
| F3 | 75816 | 0.0174 | - | 0.3000 | None |

- R_global (F2; stats order PTS,REB,AST,3PM,STL,BLK):
```
+1.000 +0.317 +0.184 +0.645 +0.165 +0.110
+0.317 +1.000 +0.214 +0.146 +0.103 +0.133
+0.184 +0.214 +1.000 +0.110 +0.134 +0.064
+0.645 +0.146 +0.110 +1.000 +0.087 +0.052
+0.165 +0.103 +0.134 +0.087 +1.000 +0.046
+0.110 +0.133 +0.064 +0.052 +0.046 +1.000
```
- F2 AR residual-mean coefficients (standardized z units):
```json
{"ast": {"abs_ast_sum": 0.06066604119534177, "abs_blk_sum": -0.013939615491759092, "abs_creator_x_secondary": 0.01461306425324302, "abs_reb_sum": -0.03083565417983428, "abs_rim_x_nonbig": -0.027943172170336775, "abs_top_creator": 0.004177087508751648, "abs_top_rim": 0.03782802805342913, "abs_top_wing": 0.0331563514058945, "abs_usg_sum": 0.0787060649476131, "abs_wing_x_secondary": -0.020996313839133734, "prior10_ast_share": -0.15410345770151876, "prior10_min": -0.025695478302846853, "prior10_reb_share": -0.025793576855422485, "prior10_usg_share": 0.14990835887531131}, "blk": {"abs_ast_sum": -0.007595965123546999, "abs_blk_sum": 0.0041895898898594835, "abs_creator_x_secondary": -0.0030626807841419037, "abs_reb_sum": 0.015083295965968555, "abs_rim_x_nonbig": -0.0282193809111912, "abs_top_creator": 0.007473996749228973, "abs_top_rim": 0.049798686262848994, "abs_top_wing": 0.014608859060198686, "abs_usg_sum": 0.027612316707302697, "abs_wing_x_secondary": -0.02625697662778775, "prior10_ast_share": 0.008333977686698737, "prior10_min": -0.03765107940177378, "prior10_reb_share": 0.010182003045373937, "prior10_usg_share": 0.01998626535440707}, "pts": {"abs_ast_sum": -0.0632011154720365, "abs_blk_sum": -0.01952781819431386, "abs_creator_x_secondary": -0.017279031147346458, "abs_reb_sum": -0.03439955201439564, "abs_rim_x_nonbig": -0.04988423663642362, "abs_top_creator": 0.025301661493463187, "abs_top_rim": 0.0799345050701443, "abs_top_wing": 0.05724823357294421, "abs_usg_sum": 0.29748549327493545, "abs_wing_x_secondary": -0.05801978031121474, "prior10_ast_share": 0.06941525386791528, "prior10_min": -0.07189840315072778, "prior10_reb_share": 0.006210701373670285, "prior10_usg_share": -0.06558545440510764}, "reb": {"abs_ast_sum": -0.0033762512555180115, "abs_blk_sum": -0.028733317115572275, "abs_creator_x_secondary": -0.027612228293450104, "abs_reb_sum": 0.09379500756121589, "abs_rim_x_nonbig": -0.10011765763348311, "abs_top_creator": 0.032179625028119316, "abs_top_rim": 0.10804621845637806, "abs_top_wing": 0.0557815493562511, "abs_usg_sum": 0.0669105137475052, "abs_wing_x_secondary": -0.052593623291991805, "prior10_ast_share": -0.016561353702857072, "prior10_min": -0.02708693957823469, "prior10_reb_share": -0.10564881957415614, "prior10_usg_share": 0.0733320207935728}, "stl": {"abs_ast_sum": 0.006824430283457861, "abs_blk_sum": 0.013411291173914252, "abs_creator_x_secondary": -0.0020044517200238604, "abs_reb_sum": -0.01723245139571373, "abs_rim_x_nonbig": -0.012040297073123075, "abs_top_creator": -0.0032856787142860914, "abs_top_rim": 0.016527104414171507, "abs_top_wing": 0.03871513894472424, "abs_usg_sum": 0.08022060266189787, "abs_wing_x_secondary": -0.03970103849089062, "prior10_ast_share": -0.00024291115074764777, "prior10_min": -0.04129004428029047, "prior10_reb_share": 0.0026615751817433775, "prior10_usg_share": 0.029023324590608156}, "tpm": {"abs_ast_sum": -0.025050198401268497, "abs_blk_sum": 0.00406852158318606, "abs_creator_x_secondary": -0.0024335782798536347, "abs_reb_sum": -0.054936567679259744, "abs_rim_x_nonbig": -0.008243609877163384, "abs_top_creator": 0.004050323658333559, "abs_top_rim": 0.017408355881895352, "abs_top_wing": 0.0017675968467136623, "abs_usg_sum": 0.1777221098618262, "abs_wing_x_secondary": -0.021906174062816135, "prior10_ast_share": 0.03545841551281104, "prior10_min": -0.0339661456675103, "prior10_reb_share": -0.0018252119583024506, "prior10_usg_share": -0.0207845492419528}}
```

## Historical OOS probability evaluation (F1/F2; baseline B1_market_close = real-vig consensus_main)

### F1 marginal (pooled ALL)
| model | n | hit | brier_base | brier_model | dBrier | CI_gid dBrier | CI_date dBrier |
|---|---:|---:|---:|---:|---:|---|---|
| B1_MARKET | 24988 | 0.4773 | 0.2448 | 0.2448 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| LKJ_AR_RAW | 24988 | 0.4773 | 0.2448 | 0.2652 | 0.0205 | [0.0183, 0.0226] | [0.0183, 0.0227] |
| LKJ_AR_ANCHOR | 24988 | 0.4773 | 0.2448 | 0.2449 | 0.0001 | [-0.0000, 0.0002] | [-0.0000, 0.0002] |
| LKJ_AR_CRE_RAW | 24988 | 0.4773 | 0.2448 | 0.2653 | 0.0205 | [0.0184, 0.0227] | [0.0184, 0.0227] |
| LKJ_AR_CRE_ANCHOR | 24988 | 0.4773 | 0.2448 | 0.2449 | 0.0001 | [-0.0000, 0.0002] | [-0.0000, 0.0002] |

F1 marginal by stat (dBrier / dlogloss for key models):
  - pts: n=6492; LKJ_AR_ANCHOR: dB=0.00026, dLL=0.00053; LKJ_AR_CRE_ANCHOR: dB=0.00027, dLL=0.00054
  - reb: n=6398; LKJ_AR_ANCHOR: dB=-0.00010, dLL=-0.00019; LKJ_AR_CRE_ANCHOR: dB=-0.00010, dLL=-0.00020
  - ast: n=6234; LKJ_AR_ANCHOR: dB=0.00008, dLL=0.00015; LKJ_AR_CRE_ANCHOR: dB=0.00008, dLL=0.00015
  - tpm: n=5864; LKJ_AR_ANCHOR: dB=0.00023, dLL=0.00048; LKJ_AR_CRE_ANCHOR: dB=0.00023, dLL=0.00049

### F1 same-player cross-stat 2-leg pairs (baseline B1_INDEP)
| cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid | CI_date |
|---|---|---:|---:|---:|---:|---:|---|---|
| Y1Y2 | B1_INDEP | 36074 | 0.2652 | 0.1931 | 0.1931 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| Y1Y2 | B1_GAUSS_PAIR | 36074 | 0.2652 | 0.1931 | 0.1916 | -0.0015 | [-0.0021, -0.0008] | [-0.0021, -0.0008] |
| Y1Y2 | LKJ_COV | 36074 | 0.2652 | 0.1931 | 0.1919 | -0.0012 | [-0.0019, -0.0005] | [-0.0019, -0.0005] |
| Y1Y2 | LKJ_AR_COPULA | 36074 | 0.2652 | 0.1931 | 0.1920 | -0.0011 | [-0.0018, -0.0004] | [-0.0018, -0.0004] |
| Y1Y2 | LKJ_AR_CRE_COPULA | 36074 | 0.2652 | 0.1931 | 0.1920 | -0.0011 | [-0.0019, -0.0004] | [-0.0018, -0.0004] |
| Y1N2 | B1_INDEP | 36074 | 0.2176 | 0.1689 | 0.1689 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| Y1N2 | B1_GAUSS_PAIR | 36074 | 0.2176 | 0.1689 | 0.1661 | -0.0028 | [-0.0033, -0.0024] | [-0.0033, -0.0024] |
| Y1N2 | LKJ_COV | 36074 | 0.2176 | 0.1689 | 0.1662 | -0.0027 | [-0.0032, -0.0022] | [-0.0033, -0.0022] |
| Y1N2 | LKJ_AR_COPULA | 36074 | 0.2176 | 0.1689 | 0.1662 | -0.0027 | [-0.0033, -0.0023] | [-0.0033, -0.0022] |
| Y1N2 | LKJ_AR_CRE_COPULA | 36074 | 0.2176 | 0.1689 | 0.1662 | -0.0028 | [-0.0032, -0.0022] | [-0.0033, -0.0022] |
| N1Y2 | B1_INDEP | 36074 | 0.2059 | 0.1624 | 0.1624 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| N1Y2 | B1_GAUSS_PAIR | 36074 | 0.2059 | 0.1624 | 0.1594 | -0.0030 | [-0.0034, -0.0025] | [-0.0034, -0.0025] |
| N1Y2 | LKJ_COV | 36074 | 0.2059 | 0.1624 | 0.1596 | -0.0027 | [-0.0032, -0.0023] | [-0.0032, -0.0023] |
| N1Y2 | LKJ_AR_COPULA | 36074 | 0.2059 | 0.1624 | 0.1596 | -0.0028 | [-0.0032, -0.0023] | [-0.0032, -0.0023] |
| N1Y2 | LKJ_AR_CRE_COPULA | 36074 | 0.2059 | 0.1624 | 0.1596 | -0.0028 | [-0.0032, -0.0023] | [-0.0032, -0.0023] |
| N1N2 | B1_INDEP | 36074 | 0.3114 | 0.2148 | 0.2148 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| N1N2 | B1_GAUSS_PAIR | 36074 | 0.3114 | 0.2148 | 0.2104 | -0.0043 | [-0.0050, -0.0037] | [-0.0050, -0.0037] |
| N1N2 | LKJ_COV | 36074 | 0.3114 | 0.2148 | 0.2105 | -0.0043 | [-0.0050, -0.0035] | [-0.0049, -0.0036] |
| N1N2 | LKJ_AR_COPULA | 36074 | 0.3114 | 0.2148 | 0.2107 | -0.0041 | [-0.0048, -0.0034] | [-0.0047, -0.0034] |
| N1N2 | LKJ_AR_CRE_COPULA | 36074 | 0.3114 | 0.2148 | 0.2107 | -0.0041 | [-0.0048, -0.0033] | [-0.0047, -0.0034] |

### F2 marginal (pooled ALL)
| model | n | hit | brier_base | brier_model | dBrier | CI_gid dBrier | CI_date dBrier |
|---|---:|---:|---:|---:|---:|---|---|
| B1_MARKET | 23500 | 0.4767 | 0.2454 | 0.2454 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| LKJ_AR_RAW | 23500 | 0.4767 | 0.2454 | 0.2639 | 0.0185 | [0.0162, 0.0208] | [0.0162, 0.0210] |
| LKJ_AR_ANCHOR | 23500 | 0.4767 | 0.2454 | 0.2454 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0000] |
| LKJ_AR_CRE_RAW | 23500 | 0.4767 | 0.2454 | 0.2639 | 0.0185 | [0.0164, 0.0208] | [0.0161, 0.0209] |
| LKJ_AR_CRE_ANCHOR | 23500 | 0.4767 | 0.2454 | 0.2454 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0000] |

F2 marginal by stat (dBrier / dlogloss for key models):
  - pts: n=6274; LKJ_AR_ANCHOR: dB=0.00001, dLL=0.00002; LKJ_AR_CRE_ANCHOR: dB=0.00001, dLL=0.00002
  - reb: n=6128; LKJ_AR_ANCHOR: dB=-0.00001, dLL=-0.00002; LKJ_AR_CRE_ANCHOR: dB=-0.00001, dLL=-0.00002
  - ast: n=5626; LKJ_AR_ANCHOR: dB=-0.00004, dLL=-0.00007; LKJ_AR_CRE_ANCHOR: dB=-0.00004, dLL=-0.00007
  - tpm: n=5472; LKJ_AR_ANCHOR: dB=0.00001, dLL=0.00002; LKJ_AR_CRE_ANCHOR: dB=0.00001, dLL=0.00002

### F2 same-player cross-stat 2-leg pairs (baseline B1_INDEP)
| cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid | CI_date |
|---|---|---:|---:|---:|---:|---:|---|---|
| Y1Y2 | B1_INDEP | 33271 | 0.2670 | 0.1941 | 0.1941 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| Y1Y2 | B1_GAUSS_PAIR | 33271 | 0.2670 | 0.1941 | 0.1923 | -0.0018 | [-0.0025, -0.0012] | [-0.0025, -0.0011] |
| Y1Y2 | LKJ_COV | 33271 | 0.2670 | 0.1941 | 0.1926 | -0.0016 | [-0.0023, -0.0008] | [-0.0023, -0.0008] |
| Y1Y2 | LKJ_AR_COPULA | 33271 | 0.2670 | 0.1941 | 0.1926 | -0.0016 | [-0.0023, -0.0008] | [-0.0023, -0.0008] |
| Y1Y2 | LKJ_AR_CRE_COPULA | 33271 | 0.2670 | 0.1941 | 0.1926 | -0.0016 | [-0.0023, -0.0008] | [-0.0023, -0.0008] |
| Y1N2 | B1_INDEP | 33271 | 0.2154 | 0.1683 | 0.1683 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| Y1N2 | B1_GAUSS_PAIR | 33271 | 0.2154 | 0.1683 | 0.1654 | -0.0029 | [-0.0034, -0.0024] | [-0.0035, -0.0024] |
| Y1N2 | LKJ_COV | 33271 | 0.2154 | 0.1683 | 0.1654 | -0.0029 | [-0.0035, -0.0024] | [-0.0034, -0.0024] |
| Y1N2 | LKJ_AR_COPULA | 33271 | 0.2154 | 0.1683 | 0.1654 | -0.0029 | [-0.0034, -0.0024] | [-0.0034, -0.0024] |
| Y1N2 | LKJ_AR_CRE_COPULA | 33271 | 0.2154 | 0.1683 | 0.1654 | -0.0029 | [-0.0035, -0.0024] | [-0.0034, -0.0024] |
| N1Y2 | B1_INDEP | 33271 | 0.2019 | 0.1608 | 0.1608 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| N1Y2 | B1_GAUSS_PAIR | 33271 | 0.2019 | 0.1608 | 0.1572 | -0.0036 | [-0.0041, -0.0032] | [-0.0040, -0.0032] |
| N1Y2 | LKJ_COV | 33271 | 0.2019 | 0.1608 | 0.1574 | -0.0034 | [-0.0039, -0.0029] | [-0.0039, -0.0029] |
| N1Y2 | LKJ_AR_COPULA | 33271 | 0.2019 | 0.1608 | 0.1574 | -0.0034 | [-0.0039, -0.0029] | [-0.0039, -0.0029] |
| N1Y2 | LKJ_AR_CRE_COPULA | 33271 | 0.2019 | 0.1608 | 0.1574 | -0.0034 | [-0.0039, -0.0029] | [-0.0039, -0.0029] |
| N1N2 | B1_INDEP | 33271 | 0.3157 | 0.2171 | 0.2171 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| N1N2 | B1_GAUSS_PAIR | 33271 | 0.3157 | 0.2171 | 0.2124 | -0.0047 | [-0.0055, -0.0039] | [-0.0055, -0.0040] |
| N1N2 | LKJ_COV | 33271 | 0.3157 | 0.2171 | 0.2124 | -0.0047 | [-0.0056, -0.0039] | [-0.0055, -0.0039] |
| N1N2 | LKJ_AR_COPULA | 33271 | 0.3157 | 0.2171 | 0.2124 | -0.0047 | [-0.0055, -0.0038] | [-0.0055, -0.0039] |
| N1N2 | LKJ_AR_CRE_COPULA | 33271 | 0.3157 | 0.2171 | 0.2124 | -0.0047 | [-0.0056, -0.0039] | [-0.0055, -0.0039] |

## F3 zero-refit OOS evaluation (Dec-2026 real Kalshi mid; 15+ ET dates gate)

- n_test_marg=5396, n_test_pairs=7545, eta_ar=0.0174, eta_cre=0.0174.
| panel | slice | model | n | hit | brier_base | brier_model | dBrier | CI_gid | CI_date |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| marg | ALL | B1_MARKET | 5396 | 0.4878 | 0.2375 | 0.2375 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| marg | ALL | LKJ_AR_RAW | 5396 | 0.4878 | 0.2375 | 0.2510 | 0.0135 | [0.0102, 0.0170] | [0.0106, 0.0167] |
| marg | ALL | LKJ_AR_ANCHOR | 5396 | 0.4878 | 0.2375 | 0.2375 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] |
| marg | ALL | LKJ_AR_CRE_RAW | 5396 | 0.4878 | 0.2375 | 0.2509 | 0.0134 | [0.0101, 0.0166] | [0.0105, 0.0168] |
| marg | ALL | LKJ_AR_CRE_ANCHOR | 5396 | 0.4878 | 0.2375 | 0.2375 | -0.0000 | [-0.0001, 0.0001] | [-0.0001, 0.0001] |
| pair | Y1Y2 | B1_INDEP | 7545 | 0.2717 | 0.1918 | 0.1918 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| pair | Y1Y2 | B1_GAUSS_PAIR | 7545 | 0.2717 | 0.1918 | 0.1899 | -0.0019 | [-0.0034, -0.0005] | [-0.0030, -0.0010] |
| pair | Y1Y2 | LKJ_COV | 7545 | 0.2717 | 0.1918 | 0.1895 | -0.0023 | [-0.0037, -0.0009] | [-0.0036, -0.0013] |
| pair | Y1Y2 | LKJ_AR_COPULA | 7545 | 0.2717 | 0.1918 | 0.1895 | -0.0024 | [-0.0038, -0.0009] | [-0.0035, -0.0013] |
| pair | Y1Y2 | LKJ_AR_CRE_COPULA | 7545 | 0.2717 | 0.1918 | 0.1895 | -0.0024 | [-0.0037, -0.0010] | [-0.0035, -0.0013] |
| pair | Y1N2 | B1_INDEP | 7545 | 0.2091 | 0.1614 | 0.1614 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| pair | Y1N2 | B1_GAUSS_PAIR | 7545 | 0.2091 | 0.1614 | 0.1584 | -0.0030 | [-0.0039, -0.0021] | [-0.0040, -0.0021] |
| pair | Y1N2 | LKJ_COV | 7545 | 0.2091 | 0.1614 | 0.1586 | -0.0028 | [-0.0037, -0.0020] | [-0.0038, -0.0020] |
| pair | Y1N2 | LKJ_AR_COPULA | 7545 | 0.2091 | 0.1614 | 0.1586 | -0.0028 | [-0.0037, -0.0020] | [-0.0037, -0.0020] |
| pair | Y1N2 | LKJ_AR_CRE_COPULA | 7545 | 0.2091 | 0.1614 | 0.1586 | -0.0028 | [-0.0037, -0.0020] | [-0.0038, -0.0020] |
| pair | N1Y2 | B1_INDEP | 7545 | 0.2215 | 0.1669 | 0.1669 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| pair | N1Y2 | B1_GAUSS_PAIR | 7545 | 0.2215 | 0.1669 | 0.1651 | -0.0018 | [-0.0028, -0.0008] | [-0.0028, -0.0009] |
| pair | N1Y2 | LKJ_COV | 7545 | 0.2215 | 0.1669 | 0.1651 | -0.0019 | [-0.0028, -0.0009] | [-0.0029, -0.0010] |
| pair | N1Y2 | LKJ_AR_COPULA | 7545 | 0.2215 | 0.1669 | 0.1650 | -0.0019 | [-0.0028, -0.0009] | [-0.0029, -0.0009] |
| pair | N1Y2 | LKJ_AR_CRE_COPULA | 7545 | 0.2215 | 0.1669 | 0.1650 | -0.0019 | [-0.0028, -0.0009] | [-0.0029, -0.0010] |
| pair | N1N2 | B1_INDEP | 7545 | 0.2977 | 0.2041 | 0.2041 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] |
| pair | N1N2 | B1_GAUSS_PAIR | 7545 | 0.2977 | 0.2041 | 0.2012 | -0.0029 | [-0.0044, -0.0015] | [-0.0042, -0.0018] |
| pair | N1N2 | LKJ_COV | 7545 | 0.2977 | 0.2041 | 0.2018 | -0.0024 | [-0.0037, -0.0010] | [-0.0037, -0.0012] |
| pair | N1N2 | LKJ_AR_COPULA | 7545 | 0.2977 | 0.2041 | 0.2017 | -0.0024 | [-0.0038, -0.0010] | [-0.0038, -0.0013] |
| pair | N1N2 | LKJ_AR_CRE_COPULA | 7545 | 0.2977 | 0.2041 | 0.2017 | -0.0024 | [-0.0037, -0.0010] | [-0.0038, -0.0013] |

## t2735u creative variable walk-forward scan (incremental vs AR anchor base)

| var | fold | coef | n_test | nonzero_rate | dBrier vs anchor | CI_gid | dBrier vs market |
|---|---|---:|---:|---:|---:|---|---:|
| c_creator_overlap_x_abs | F3 | 0.0093 | 5396 | 0.0841 | 0.0001 | [-0.0001, 0.0002] | 0.0000 |
| c_rim_overlap_x_abs_nonbig | F3 | 0.0080 | 5396 | 0.0775 | 0.0001 | [-0.0001, 0.0002] | 0.0000 |
| prior_arch_abs_shift | F3 | -0.0022 | 5396 | 0.0875 | -0.0000 | [-0.0000, 0.0000] | -0.0000 |

## F3 real-ask ROI (single-leg actual Kalshi asks, exact ceil 0.07 taker fee, 15+ ET dates)

| arm | n | dates | hit | mean_ask | mean_fee | ROI_net | CI_gid | CI_date | claimable |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| SINGLE_LEG_ALL_PREF | 5396 | 17 | 0.4696 | 0.4817 | 0.0199 | -0.0638 | [-0.0932, -0.0337] | [-0.0957, -0.0325] | True |
| SINGLE_LEG_ALL_YES_BENCH | 5396 | 17 | 0.4878 | 0.5009 | 0.0199 | -0.0636 | [-0.0893, -0.0372] | [-0.0823, -0.0423] | True |
| SINGLE_LEG_EDGE_ONLY | 0 | 0 | - | - | - | - | - | - | False |

2-leg fair-correlation markup diagnostic (not a real combo ask; claimable=False):
  - N1N2: n=7545, dates=17, ROI_net=-0.0722, CI_gid=[-0.1205, -0.0209], CI_date=[-0.1133, -0.0323]
  - N1Y2: n=7545, dates=17, ROI_net=-0.0433, CI_gid=[-0.0881, 0.0008], CI_date=[-0.0814, -0.0059]
  - Y1N2: n=7545, dates=17, ROI_net=-0.1147, CI_gid=[-0.1571, -0.0731], CI_date=[-0.1559, -0.0762]
  - Y1Y2: n=7545, dates=17, ROI_net=-0.1235, CI_gid=[-0.1733, -0.0735], CI_date=[-0.1539, -0.0890]

## Maker fill-conditional diagnostic (CoS-064 Guardrail 3; no maker claim)

- shadow_cache_rows=9989, filtered_nba_prop_rows=5536, dates=9 (<15 -> diagnostic only, maker_claim_allowed=False).
  - KXNBA3PT_ALL: n=1383, bid_fill_rate=0.0839, y_fill=0.5000, adverse_vs_all=-0.0004, roi_fill_ceil=-0.0704
  - KXNBA3PT_NO: n=692, bid_fill_rate=0.0520, y_fill=0.4167, adverse_vs_all=-0.0385, roi_fill_ceil=-0.0920
  - KXNBA3PT_YES: n=691, bid_fill_rate=0.1158, y_fill=0.5375, adverse_vs_all=-0.0081, roi_fill_ceil=-0.0626
  - KXNBAAST_ALL: n=980, bid_fill_rate=0.1214, y_fill=0.5294, adverse_vs_all=0.0284, roi_fill_ceil=0.0161
  - KXNBAAST_NO: n=490, bid_fill_rate=0.0857, y_fill=0.3571, adverse_vs_all=-0.0510, roi_fill_ceil=-0.1304
  - KXNBAAST_YES: n=490, bid_fill_rate=0.1571, y_fill=0.6234, adverse_vs_all=0.0295, roi_fill_ceil=0.0726
  - KXNBAPTS_ALL: n=1480, bid_fill_rate=0.1622, y_fill=0.5458, adverse_vs_all=0.0458, roi_fill_ceil=-0.0548
  - KXNBAPTS_NO: n=740, bid_fill_rate=0.0824, y_fill=0.4918, adverse_vs_all=0.0175, roi_fill_ceil=-0.0257
  - KXNBAPTS_YES: n=740, bid_fill_rate=0.2419, y_fill=0.5642, adverse_vs_all=0.0386, roi_fill_ceil=-0.0632
  - KXNBAREB_ALL: n=1693, bid_fill_rate=0.1193, y_fill=0.5495, adverse_vs_all=0.0492, roi_fill_ceil=-0.0231
  - KXNBAREB_NO: n=847, bid_fill_rate=0.0732, y_fill=0.3548, adverse_vs_all=-0.0607, roi_fill_ceil=-0.1453
  - KXNBAREB_YES: n=846, bid_fill_rate=0.1655, y_fill=0.6357, adverse_vs_all=0.0506, roi_fill_ceil=0.0127

## Gate, multiplicity, frozen evaluation, verdict

- Formal tests=229, BH<=0.05=100, Holm<=0.05=0, by_family={'CREATIVE_UNI': 6, 'PROB_MARG': 120, 'PROB_PAIR': 96, 'ROI': 3, 'ROI_DIAG': 4}.
- frozen_evaluator: variant=FBQ707_PRIMARY_F3_SINGLE_LEG_REAL_ASK, preds_rows=5396, metrics={"brier": 0.23748463676797624, "brier_market": 0.23760189028910303, "brier_model": 0.23748463676797624, "brier_skill_vs_market": 0.0004934873244658577, "hit_rate": 0.4696071163825056, "log_loss": 0.6673241706497578, "n": 5396, "p_value_roi_post_fee_le0": 1.0, "roi_post_fee": -0.06380809174237359}, error=None.
- blind_recompute: {"blocks": [], "brier_skill_vs_market": 0.0004934873244658577, "comparisons": [{"claim_path": "n", "claimed": 5396.0, "claimed_raw": 5396, "diff": 0.0, "metric": "n", "recomputed": 5396, "status": "MATCH", "units": "count"}, {"claim_path": "hit_rate", "claimed": 0.4696071163825056, "claimed_raw": 0.4696071163825056, "diff": 0.0, "metric": "hit_rate", "recomputed": 0.4696071163825056, "status": "MATCH", "units": "fraction"}, {"claim_path": "brier_model", "claimed": 0.23748463676797624, "claimed_raw": 0.23748463676797624, "diff": 0.0, "metric": "brier_model", "recomputed": 0.23748463676797624, "status": "MATCH", "units": "fraction"}, {"claim_path": "roi_post_fee", "claimed": -0.06380809174237359, "claimed_raw": -0.06380809174237359, "diff": 0.0, "metric": "roi_post_fee", "recomputed": -0.06380809174237359, "status": "MATCH", "units": "fraction"}, {"claim_path": "log_loss", "claimed": 0.6673241706497578, "claimed_raw": 0.6673241706497578, "diff": 0.0, "metric": "log_loss", "recomputed": 0.6673241706497578, "status": "MATCH", "units": "fraction"}], "edge_notes": [], "n_recomputed": 5396, "notes": [], "promotion_edge": "PASS", "reproduction_ok": true, "result": "PROMOTE_OK", "split": {"checks": ["dates parseable (2026-12-03 .. 2026-12-25)"], "status": "CLEAN"}, "tol": 0.01}
- Gates: f3_coverage_gate=True, prob_pass_hist=False, prob_pass_f3=False, roi_pass_f3=False, winner_scores={"M_AR": -0.0023117951478940934, "M_AR_CRE": -0.002311601527733999, "M_LKJ_COV": -0.002347530379291475}.
- Strongest counterargument: a market-anchored residual model can only improve OOS Brier/log-loss if teammate-archetype absence and PBP role-shift features carry information beyond the closing line/mid; in F1/F2 the real-vig consensus_main close already absorbs public injury/lineup news, and in F3 the Kalshi mid is efficient at the 60-minute pregame snapshot. If fitted eta_AR is small or residual deltas' 95% CIs cross 0 (or marginally negative but BH q>0.05), the mechanism does not clear the promotion bar. Result: prob_pass_hist=False, prob_pass_f3=False, roi_pass_f3=False.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); fail-closed to NO EDGE if CIs cross 0 or F3 coverage gate fails.

## Artifacts

- Script: `research/freebuff_runs/fbq707_fbq688_c1_hierarchical_lkj_cross_stat_teammate_archetype_cannibalization.py`
- Metrics JSON: `research/freebuff_runs/fbq707_fbq688_c1_hierarchical_lkj_cross_stat_teammate_archetype_cannibalization.json`
- OOS predictions CSV: `research/freebuff_runs/fbq707_fbq688_c1_hierarchical_lkj_cross_stat_teammate_archetype_cannibalization_preds.csv`
- Report: `research/freebuff_runs/fbq707_fbq688_c1_hierarchical_lkj_cross_stat_teammate_archetype_cannibalization.md`
- All intermediate/temp prediction dumps were deleted after frozen_evaluator/blind_recompute; no SQLite databases were modified; no live processes/recorders/APIs touched.
