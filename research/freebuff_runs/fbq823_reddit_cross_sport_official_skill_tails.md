# FBQ-823 — Cross-sport official-skill analogues of BUM: prior-only NBA/NFL/NHL crew tendencies as tail-total leg filters

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research only. Read-only derived inputs; no SQLite opened; no bets/RFQs/APIs/secrets/live wiring; all new files under `research/freebuff_runs/`.

## Strongest counterargument first
Strongest counterargument first: closing totals already include referee assignments when known, crew samples are small and tend to regress, and prior local studies (FBQ-085 crew common shock, FBQ-298 crew x player fouls) were NO EDGE on points props; tail totals at 85%+ also leave thin margin after spread/fee and any crew shift is likely small versus market noise.

## 1. Data, fixed split and guardrails
- **Historical total panel:** real-vig Odds API `close_alts` `alternate_totals` consensus, seasons 2024-25 (F1) and 2025-26 (F2); real best-book implied asks; alternate ask ladder starts 2024-25, so 2023-24 training rows use local closing main total line + realized over/under binary outcome (no synthetic alt prices/asks).
- **F3 panel:** Dec-2026 `quote_time_log` real Kalshi `KXNBATOTAL`/`KXNHLTOTAL`/`KXNFLTOTAL`, latest pregame snapshot 5–240 min pre-tip, both sides, spread <= 0.06, de-vig Kalshi mid baseline, real ask execution, ET `slate_date` = `game_start_utc` → America/New_York; Nov 28-29 excluded.
- **F3 coverage gate:** quote_time_log rows=3,125,146, tickers=69,693, ET dates=26 (2026-12-03 00:00:00..2026-12-28 00:00:00); results.jsonl rows=31,540, settled dates=24 -> gate=True.
- **Guardrails:** translated_main_fair rows used=0; fair==ask historical rows excluded from ROI counts=649, F3 fair==ask rows=0; no SQLite opened (derived files only); no paid feeds; no soft retail triggers; maker_fill_simulator standardization ran on `fbq404_work/shadow_sim.parquet` (rows=9989, study-series overlap={'KXNBATOTAL': 0, 'KXNHLTOTAL': 0, 'KXNFLTOTAL': 0}), no maker-ROI claim.
- **Fixed split:** F1 train 2023-24 → test 2024-25; F2 train 2023-24+2024-25 → test 2025-26; F3 frozen prior-season fit → Dec-2026 Kalshi. No gid overlap between train/test; features lag same-game stats; strictly prior-date EB crew features.

## 2. Crew feature stability (season-to-season, refs with >=10 games)
| Sport | Crew stat | Seasons | Refs | Corr (slope) |
|---|---|---|---|---|
| NBA | pts_resid | 2023-24→2024-25 | 67 | -0.017 (slope -0.016) |
| NBA | pts_resid | 2024-25→2025-26 | 66 | -0.096 (slope -0.102) |
| NBA | fouls48 | 2023-24→2024-25 | 67 | 0.274 (slope 0.273) |
| NBA | fouls48 | 2024-25→2025-26 | 66 | 0.075 (slope 0.056) |
| NBA | fta48 | 2023-24→2024-25 | 67 | 0.138 (slope 0.152) |
| NBA | fta48 | 2024-25→2025-26 | 66 | 0.126 (slope 0.091) |
| NBA | pace48 | 2023-24→2024-25 | 67 | 0.197 (slope 0.196) |
| NBA | pace48 | 2024-25→2025-26 | 66 | 0.009 (slope 0.008) |
| NBA | home_bias | 2023-24→2024-25 | 67 | -0.160 (slope -0.168) |
| NBA | home_bias | 2024-25→2025-26 | 66 | 0.279 (slope 0.361) |
| NFL | n_pen | 2023-24→2024-25 | 17 | 0.010 (slope 0.013) |
| NFL | n_pen | 2024-25→2025-26 | 16 | 0.203 (slope 0.191) |
| NFL | pen_yards | 2023-24→2024-25 | 17 | -0.178 (slope -0.273) |
| NFL | pen_yards | 2024-25→2025-26 | 16 | 0.231 (slope 0.212) |
| NFL | off_lean | 2023-24→2024-25 | 17 | 0.122 (slope 0.189) |
| NFL | off_lean | 2024-25→2025-26 | 16 | -0.245 (slope -0.207) |
| NFL | home_bias | 2023-24→2024-25 | 17 | -0.247 (slope -0.190) |
| NFL | home_bias | 2024-25→2025-26 | 16 | 0.142 (slope 0.256) |
| NHL | minors | 2023-24→2024-25 | 38 | 0.408 (slope 0.405) |
| NHL | minors | 2024-25→2025-26 | 40 | 0.292 (slope 0.327) |
| NHL | pp_opp | 2023-24→2024-25 | 38 | 0.512 (slope 0.430) |
| NHL | pp_opp | 2024-25→2025-26 | 40 | 0.217 (slope 0.230) |
| NHL | pim | 2023-24→2024-25 | 38 | 0.162 (slope 0.134) |
| NHL | pim | 2024-25→2025-26 | 40 | 0.082 (slope 0.092) |
| NHL | home_bias | 2023-24→2024-25 | 38 | 0.056 (slope 0.055) |
| NHL | home_bias | 2024-25→2025-26 | 40 | 0.160 (slope 0.185) |

## 3. Coverage
| Sport | Hist legs | Hist tail85 | Seasons | Primary crew feat | Crew nonnull frac |
|---|---|---|---|---|---|
| NBA | 384606 | 22667 | {'2025-26': 197264, '2024-25': 187342} | crew_fouls48 | 1.000 |
| NFL | 93418 | 11334 | {'2025-26': 49542, '2024-25': 43876} | crew_n_pen | 1.000 |
| NHL | 62713 | 9331 | {'2024-25': 32944, '2025-26': 29769} | crew_minors | 1.000 |

- F3 settled totals side legs=10,432; by sport={'NBA': 6780, 'NFL': 1368, 'NHL': 2284}; tail85 by sport={'NBA': 1317, 'NFL': 224, 'NHL': 502}; crew nonnull by sport={'NBA': 0.41061946902654867, 'NFL': None, 'NHL': 0.6751313485113836}.
- NFL F3: INCONCLUSIVE because Dec-2026 head-referee assignments are not present in `data/raw/nfl_games.csv` (referee populated only weeks 1-5 of 2026).

## 4. OOS calibration and feature-model results (tail85 / extreme)
| Sport | Fold | Set | n | Hit | Mkt mean p | Mkt Brier | Core Brier | Core LL | Creative Brier | Creative LL |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | tail85 | 13480 | 0.9033 | 0.8860 | 0.0873 | 0.0873 | 0.3169 | 0.0873 | 0.3170 |
| NBA | F1 | extreme_tail85 | 13480 | 0.9033 | 0.8860 | 0.0873 | 0.0873 | 0.3169 | 0.0873 | 0.3170 |
| NBA | F2 | tail85 | 9187 | 0.9159 | 0.8963 | 0.0769 | 0.0769 | 0.2874 | 0.0769 | 0.2873 |
| NBA | F2 | extreme_tail85 | 9187 | 0.9159 | 0.8963 | 0.0769 | 0.0769 | 0.2874 | 0.0769 | 0.2873 |
| NFL | F1 | tail85 | 4468 | 0.9308 | 0.9094 | 0.0644 | 0.0647 | 0.2526 | 0.0647 | 0.2523 |
| NFL | F1 | extreme_tail85 | 4468 | 0.9308 | 0.9094 | 0.0644 | 0.0647 | 0.2526 | 0.0647 | 0.2523 |
| NFL | F2 | tail85 | 6866 | 0.9278 | 0.8977 | 0.0676 | 0.0677 | 0.2621 | 0.0677 | 0.2621 |
| NFL | F2 | extreme_tail85 | 6866 | 0.9278 | 0.8977 | 0.0676 | 0.0677 | 0.2621 | 0.0677 | 0.2621 |
| NHL | F1 | tail85 | 3715 | 0.9268 | 0.8981 | 0.0678 | 0.0677 | 0.2605 | 0.0677 | 0.2605 |
| NHL | F1 | extreme_tail85 | 3715 | 0.9268 | 0.8981 | 0.0678 | 0.0677 | 0.2605 | 0.0677 | 0.2605 |
| NHL | F2 | tail85 | 5616 | 0.9469 | 0.9311 | 0.0495 | 0.0495 | 0.2004 | 0.0495 | 0.2005 |
| NHL | F2 | extreme_tail85 | 5616 | 0.9469 | 0.9311 | 0.0495 | 0.0495 | 0.2004 | 0.0495 | 0.2005 |
| NBA | F3 | tail85 | 538 | 0.9145 | 0.9095 | 0.0772 | 0.0772 | 0.2867 | 0.0772 | 0.2865 |
| NBA | F3 | extreme_tail85 | 538 | 0.9145 | 0.9095 | 0.0772 | 0.0772 | 0.2867 | 0.0772 | 0.2865 |
| NHL | F3 | tail85 | 342 | 0.9298 | 0.9342 | 0.0648 | 0.0648 | 0.2514 | 0.0648 | 0.2513 |
| NHL | F3 | extreme_tail85 | 342 | 0.9298 | 0.9342 | 0.0648 | 0.0648 | 0.2514 | 0.0648 | 0.2513 |

## 5. Strategy / ROI cells (flat $1 per leg at real ask + exact ceil fee; game- and date-clustered CIs; BH/Holm over all tests)
| Sport | Fold | Cell | Bets | Hit | Mean ask | Staked $ | Profit $ | ROI | CI gid | CI date | p(ROI<=0) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | tail85_all | 13480 | 0.9033 | 0.9367 | 12761.72 | -585.72 | -0.0459 | [-0.0582, -0.0339] | [-0.0596, -0.0342] | 1.0000 |
| NBA | F1 | extreme_tail85 | 13480 | 0.9033 | 0.9367 | 12761.72 | -585.72 | -0.0459 | [-0.0576, -0.0352] | [-0.0584, -0.0335] | 1.0000 |
| NBA | F1 | high_under_tail85 | 6537 | 0.9001 | 0.9352 | 6178.74 | -294.74 | -0.0477 | [-0.0667, -0.0300] | [-0.0649, -0.0304] | 1.0000 |
| NBA | F1 | model_confirm_core_p90 | 4074 | 0.9266 | 0.9628 | 3963.37 | -188.37 | -0.0475 | [-0.0627, -0.0340] | [-0.0620, -0.0323] | 1.0000 |
| NBA | F1 | model_confirm_creative_p90 | 4111 | 0.9273 | 0.9628 | 3999.04 | -187.04 | -0.0468 | [-0.0623, -0.0321] | [-0.0618, -0.0329] | 1.0000 |
| NBA | F1 | high_under_veto_highcrew | 6478 | 0.8998 | 0.9352 | 6122.97 | -293.97 | -0.0480 | [-0.0663, -0.0303] | [-0.0640, -0.0307] | 1.0000 |
| NBA | F2 | tail85_all | 9187 | 0.9159 | 0.9464 | 8786.50 | -372.50 | -0.0424 | [-0.0540, -0.0297] | [-0.0551, -0.0295] | 1.0000 |
| NBA | F2 | extreme_tail85 | 9187 | 0.9159 | 0.9464 | 8786.50 | -372.50 | -0.0424 | [-0.0555, -0.0298] | [-0.0547, -0.0300] | 1.0000 |
| NBA | F2 | high_under_tail85 | 3891 | 0.9106 | 0.9429 | 3707.84 | -164.84 | -0.0445 | [-0.0643, -0.0263] | [-0.0667, -0.0240] | 1.0000 |
| NBA | F2 | model_confirm_core_p90 | 4866 | 0.9334 | 0.9631 | 4735.33 | -193.33 | -0.0408 | [-0.0543, -0.0258] | [-0.0564, -0.0274] | 1.0000 |
| NBA | F2 | model_confirm_creative_p90 | 4776 | 0.9326 | 0.9629 | 4646.65 | -192.65 | -0.0415 | [-0.0575, -0.0283] | [-0.0569, -0.0276] | 1.0000 |
| NBA | F2 | high_under_veto_highcrew | 1066 | 0.9043 | 0.9440 | 1016.94 | -52.94 | -0.0521 | [-0.0909, -0.0142] | [-0.0924, -0.0149] | 0.9980 |
| NFL | F1 | tail85_all | 4468 | 0.9308 | 0.9620 | 4343.02 | -184.02 | -0.0424 | [-0.0622, -0.0248] | [-0.0636, -0.0252] | 1.0000 |
| NFL | F1 | extreme_tail85 | 4468 | 0.9308 | 0.9620 | 4343.02 | -184.02 | -0.0424 | [-0.0645, -0.0239] | [-0.0623, -0.0247] | 1.0000 |
| NFL | F1 | high_under_tail85 | 2501 | 0.9224 | 0.9623 | 2431.73 | -124.73 | -0.0513 | [-0.0838, -0.0225] | [-0.0817, -0.0227] | 1.0000 |
| NFL | F1 | model_confirm_core_p90 | 3112 | 0.9412 | 0.9750 | 3065.38 | -136.38 | -0.0445 | [-0.0651, -0.0257] | [-0.0656, -0.0272] | 1.0000 |
| NFL | F1 | model_confirm_creative_p90 | 3096 | 0.9415 | 0.9752 | 3050.14 | -135.14 | -0.0443 | [-0.0656, -0.0259] | [-0.0645, -0.0272] | 1.0000 |
| NFL | F1 | high_under_veto_highcrew | 2259 | 0.9199 | 0.9623 | 2196.37 | -118.37 | -0.0539 | [-0.0892, -0.0230] | [-0.0882, -0.0240] | 1.0000 |
| NFL | F2 | tail85_all | 6866 | 0.9278 | 0.9399 | 6522.13 | -152.13 | -0.0233 | [-0.0421, -0.0042] | [-0.0414, -0.0057] | 0.9930 |
| NFL | F2 | extreme_tail85 | 6866 | 0.9278 | 0.9399 | 6522.13 | -152.13 | -0.0233 | [-0.0449, -0.0049] | [-0.0430, -0.0033] | 0.9900 |
| NFL | F2 | high_under_tail85 | 3698 | 0.9186 | 0.9401 | 3513.42 | -116.42 | -0.0331 | [-0.0698, -0.0007] | [-0.0599, -0.0064] | 0.9760 |
| NFL | F2 | model_confirm_core_p90 | 3299 | 0.9445 | 0.9648 | 3215.86 | -99.86 | -0.0311 | [-0.0499, -0.0135] | [-0.0486, -0.0158] | 0.9990 |
| NFL | F2 | model_confirm_creative_p90 | 3309 | 0.9447 | 0.9646 | 3224.97 | -98.97 | -0.0307 | [-0.0513, -0.0146] | [-0.0477, -0.0142] | 1.0000 |
| NFL | F2 | high_under_veto_highcrew | 1129 | 0.8609 | 0.9401 | 1072.62 | -100.62 | -0.0938 | [-0.1748, -0.0196] | [-0.1683, -0.0231] | 0.9970 |
| NHL | F1 | tail85_all | 3715 | 0.9268 | 0.9445 | 3545.87 | -102.87 | -0.0290 | [-0.0409, -0.0181] | [-0.0416, -0.0178] | 1.0000 |
| NHL | F1 | extreme_tail85 | 3715 | 0.9268 | 0.9445 | 3545.87 | -102.87 | -0.0290 | [-0.0409, -0.0176] | [-0.0407, -0.0174] | 1.0000 |
| NHL | F1 | high_under_tail85 | 2520 | 0.9210 | 0.9393 | 2392.26 | -71.26 | -0.0298 | [-0.0452, -0.0147] | [-0.0465, -0.0141] | 0.9990 |
| NHL | F1 | model_confirm_core_p90 | 2120 | 0.9505 | 0.9640 | 2064.89 | -49.89 | -0.0242 | [-0.0348, -0.0131] | [-0.0342, -0.0140] | 1.0000 |
| NHL | F1 | model_confirm_creative_p90 | 2103 | 0.9491 | 0.9641 | 2048.64 | -52.64 | -0.0257 | [-0.0372, -0.0147] | [-0.0362, -0.0161] | 1.0000 |
| NHL | F1 | high_under_veto_highcrew | 2512 | 0.9208 | 0.9393 | 2384.74 | -71.74 | -0.0301 | [-0.0445, -0.0148] | [-0.0465, -0.0155] | 1.0000 |
| NHL | F2 | tail85_all | 5616 | 0.9469 | 0.9630 | 5464.64 | -146.64 | -0.0268 | [-0.0345, -0.0196] | [-0.0349, -0.0193] | 1.0000 |
| NHL | F2 | extreme_tail85 | 5616 | 0.9469 | 0.9630 | 5464.64 | -146.64 | -0.0268 | [-0.0348, -0.0195] | [-0.0351, -0.0188] | 1.0000 |
| NHL | F2 | high_under_tail85 | 3715 | 0.9494 | 0.9654 | 3623.48 | -96.48 | -0.0266 | [-0.0381, -0.0160] | [-0.0380, -0.0162] | 1.0000 |
| NHL | F2 | model_confirm_core_p90 | 4540 | 0.9599 | 0.9738 | 4466.59 | -108.59 | -0.0243 | [-0.0318, -0.0169] | [-0.0326, -0.0165] | 1.0000 |
| NHL | F2 | model_confirm_creative_p90 | 4500 | 0.9598 | 0.9741 | 4428.55 | -109.55 | -0.0247 | [-0.0319, -0.0177] | [-0.0326, -0.0169] | 1.0000 |
| NHL | F2 | high_under_veto_highcrew | 3368 | 0.9477 | 0.9655 | 3285.38 | -93.38 | -0.0284 | [-0.0405, -0.0170] | [-0.0400, -0.0173] | 1.0000 |
| NBA | F3 | tail85_all | 538 | 0.9145 | 0.9193 | 499.99 | -7.99 | -0.0160 | [-0.0760, 0.0327] | [-0.0984, 0.0377] | 0.6993 |
| NBA | F3 | extreme_tail85 | 538 | 0.9145 | 0.9193 | 499.99 | -7.99 | -0.0160 | [-0.0754, 0.0324] | [-0.1027, 0.0415] | 0.6883 |
| NBA | F3 | high_under_tail85 | 260 | 0.9154 | 0.9174 | 241.13 | -3.13 | -0.0130 | [-0.1018, 0.0565] | [-0.0935, 0.0555] | 0.5814 |
| NBA | F3 | model_confirm_core_p90 | 323 | 0.9350 | 0.9421 | 307.54 | -5.54 | -0.0180 | [-0.0839, 0.0284] | [-0.1047, 0.0339] | 0.7163 |
| NBA | F3 | model_confirm_creative_p90 | 323 | 0.9350 | 0.9421 | 307.54 | -5.54 | -0.0180 | [-0.0821, 0.0293] | [-0.1004, 0.0334] | 0.7203 |
| NBA | F3 | high_under_veto_highcrew | 84 | 0.9762 | 0.9221 | 78.30 | 3.70 | 0.0473 | [-0.0056, 0.0800] | [-0.0129, 0.0786] | 0.0490 |
| NHL | F3 | tail85_all | 342 | 0.9298 | 0.9398 | 324.82 | -6.82 | -0.0210 | [-0.0561, 0.0112] | [-0.0503, 0.0113] | 0.8771 |
| NHL | F3 | extreme_tail85 | 342 | 0.9298 | 0.9398 | 324.82 | -6.82 | -0.0210 | [-0.0577, 0.0108] | [-0.0481, 0.0090] | 0.8881 |
| NHL | F3 | high_under_tail85 | 93 | 0.9140 | 0.9147 | 86.00 | -1.00 | -0.0116 | [-0.0879, 0.0483] | [-0.0587, 0.0444] | 0.6024 |
| NHL | F3 | model_confirm_core_p90 | 242 | 0.9421 | 0.9644 | 235.81 | -7.81 | -0.0331 | [-0.0706, 0.0003] | [-0.0622, -0.0005] | 0.9720 |
| NHL | F3 | model_confirm_creative_p90 | 242 | 0.9421 | 0.9644 | 235.81 | -7.81 | -0.0331 | [-0.0729, -0.0023] | [-0.0613, -0.0010] | 0.9800 |
| NHL | F3 | high_under_veto_highcrew | 78 | 0.9103 | 0.9155 | 72.19 | -1.19 | -0.0165 | [-0.0975, 0.0537] | [-0.0681, 0.0426] | 0.6603 |

## 6. Bust-rate by crew tercile (85%+ tail legs; train-fold cutoffs)
| Sport | Fold | Crew tercile | n | Games | Bust rate | Mean ask | ROI |
|---|---|---|---|---|---|---|---|
| NBA | F1 | low | 8238 | 751 | 0.0829 | 0.9366 | -0.0311 |
| NBA | F1 | mid | 5137 | 456 | 0.1201 | 0.9370 | -0.0709 |
| NBA | F1 | high | 105 | 9 | 0.0381 | 0.9345 | 0.0184 |
| NBA | F1 | high-low bust diff | 8343 |  | -0.0448 CI_gid=[-0.09282220611039266, 0.03731026847340241] CI_date=[-0.09201633272616878, 0.035852670589706356] p=0.2138 |
| NBA | F2 | low | 768 | 99 | 0.1094 | 0.9436 | -0.0660 |
| NBA | F2 | mid | 1585 | 211 | 0.0852 | 0.9475 | -0.0445 |
| NBA | F2 | high | 6834 | 899 | 0.0811 | 0.9465 | -0.0393 |
| NBA | F2 | high-low bust diff | 7602 |  | -0.0283 CI_gid=[-0.0702117541317564, 0.01522406320547821] CI_date=[-0.06745854248190357, 0.017121751939430906] p=0.1918 |
| NFL | F1 | low | 3105 | 186 | 0.0638 | 0.9619 | -0.0367 |
| NFL | F1 | mid | 927 | 56 | 0.0895 | 0.9625 | -0.0638 |
| NFL | F1 | high | 436 | 26 | 0.0642 | 0.9620 | -0.0372 |
| NFL | F1 | high-low bust diff | 3541 |  | 0.0005 CI_gid=[-0.05103055200134428, 0.060025946461144564] CI_date=[-0.052324960021932675, 0.0699987636891708] p=0.9610 |
| NFL | F2 | low | 597 | 24 | 0.1089 | 0.9411 | -0.0631 |
| NFL | F2 | mid | 1500 | 60 | 0.0880 | 0.9395 | -0.0395 |
| NFL | F2 | high | 4769 | 188 | 0.0627 | 0.9399 | -0.0133 |
| NFL | F2 | high-low bust diff | 5366 |  | -0.0462 CI_gid=[-0.1330060748366593, 0.03187761539508943] CI_date=[-0.14376121429618696, 0.03769400635923677] p=0.2837 |
| NHL | F1 | low | 3294 | 1117 | 0.0729 | 0.9454 | -0.0296 |
| NHL | F1 | mid | 410 | 143 | 0.0780 | 0.9373 | -0.0267 |
| NHL | F1 | high | 11 | 4 | 0.0000 | 0.9358 | 0.0573 |
| NHL | F1 | high-low bust diff | 3305 |  | -0.0729 CI_gid=[-0.08444789034531393, -0.061830283077418294] CI_date=[-0.08567249606062216, -0.06122230065694334] p=0.0020 |
| NHL | F2 | low | 3525 | 804 | 0.0539 | 0.9630 | -0.0276 |
| NHL | F2 | mid | 1564 | 361 | 0.0563 | 0.9635 | -0.0306 |
| NHL | F2 | high | 527 | 117 | 0.0380 | 0.9622 | -0.0105 |
| NHL | F2 | high-low bust diff | 4052 |  | -0.0160 CI_gid=[-0.03727351200777469, 0.008123636321058614] CI_date=[-0.04026342674847974, 0.011391053991769415] p=0.1938 |
| NBA | F3 | low | 0 |  |  |  |  |
| NBA | F3 | mid | 168 | 15 | 0.1190 | 0.9210 | -0.0538 |
| NBA | F3 | high | 370 | 33 | 0.0703 | 0.9186 | 0.0012 |
| NHL | F3 | low | 89 | 23 | 0.0337 | 0.9411 | 0.0159 |
| NHL | F3 | mid | 198 | 50 | 0.0960 | 0.9393 | -0.0477 |
| NHL | F3 | high | 55 | 14 | 0.0364 | 0.9393 | 0.0151 |
| NHL | F3 | high-low bust diff | 144 |  | 0.0027 CI_gid=[-0.051253241698204346, 0.06173826173826173] CI_date=[-0.04040404040404041, 0.04408946974158934] p=0.9471 |

## 7. Feature discovery (walk-forward new candidates vs core crew model)
| Sport | Fold | Candidate | dBrier vs core | CI gid | p | Coef (train std) |
|---|---|---|---|---|---|---|
| NBA | F1 | crew_pace48 | 0.00000 | [-0.00001, 0.00001] | 0.8012 | 0.0024 |
| NBA | F1 | crew_x_team_fta | 0.00001 | [-0.00001, 0.00002] | 0.5375 | -0.0165 |
| NBA | F1 | crew_home_bias | 0.00001 | [-0.00001, 0.00002] | 0.2997 | 0.0066 |
| NBA | F2 | crew_pace48 | 0.00000 | [-0.00001, 0.00002] | 0.8671 | 0.0055 |
| NBA | F2 | crew_x_team_fta | -0.00001 | [-0.00004, 0.00003] | 0.7592 | 0.0080 |
| NBA | F2 | crew_home_bias | 0.00000 | [-0.00000, 0.00000] | 0.9451 | 0.0018 |
| NFL | F1 | crew_x_team_pen | -0.00005 | [-0.00014, 0.00004] | 0.2777 | -0.0189 |
| NFL | F1 | crew_home_bias | -0.00000 | [-0.00005, 0.00004] | 0.9431 | 0.0114 |
| NFL | F2 | crew_x_team_pen | 0.00001 | [-0.00004, 0.00005] | 0.8691 | 0.0074 |
| NFL | F2 | crew_home_bias | -0.00000 | [-0.00001, 0.00001] | 0.9810 | 0.0043 |
| NHL | F1 | crew_x_team_pen | 0.00000 | [-0.00000, 0.00001] | 0.4416 | 0.0041 |
| NHL | F1 | crew_x_goalie | -0.00000 | [-0.00003, 0.00002] | 0.8472 | -0.0199 |
| NHL | F1 | crew_home_bias | 0.00000 | [-0.00000, 0.00000] | 0.1179 | 0.0007 |
| NHL | F2 | crew_x_team_pen | 0.00001 | [-0.00000, 0.00002] | 0.1938 | -0.0136 |
| NHL | F2 | crew_x_goalie | 0.00000 | [0.00000, 0.00001] | 0.0220 | -0.0043 |
| NHL | F2 | crew_home_bias | -0.00000 | [-0.00001, 0.00001] | 0.8571 | -0.0103 |
| NBA | F3 | crew_pace48 | 0.00001 | [-0.00002, 0.00006] | 0.7273 | -0.0038 |
| NBA | F3 | crew_x_team_fta | -0.00004 | [-0.00011, 0.00002] | 0.1499 | 0.0068 |
| NBA | F3 | crew_home_bias | -0.00000 | [-0.00000, 0.00000] | 0.3137 | -0.0001 |
| NHL | F3 | crew_x_team_pen | -0.00001 | [-0.00003, 0.00001] | 0.4476 | -0.0054 |
| NHL | F3 | crew_x_goalie | 0.00000 | [-0.00000, 0.00000] | 0.1459 | 0.0007 |
| NHL | F3 | crew_home_bias | -0.00000 | [-0.00003, 0.00003] | 0.9970 | -0.0059 |

## 8. Frozen evaluator and blind recomputation
- `frozen_evaluator.py eval` (real ask as canonical price, taker fee; n=44212 crew-covered 85%+ tail legs across F1–F3): ROI post-fee=-0.03631849199426329, brier_model=0.0730581504460627, brier_ask=0.07326471135691362, p_ROI<=0=1.0.
- `frozen_evaluator.py eval` (baseline fair/mid as canonical price, non-executable baseline price): n=44212, brier_model=0.0730581504460627, brier_market=0.07302257269540678, brier_skill_vs_market=-0.00048721579290722516; the positive fair-price ROI (0.012141208081865789) is not an executable-ask ROI claim.
- `blind_recompute.py`: rc=0, result=REPRO_OK_NO_EDGE, promotion_edge=FAIL, blocks=[].

## 9. Benchmarks against FBQ-085 / FBQ-298 and baselines
- FBQ-085 (crew common shock on NBA points pairs) and FBQ-298 (crew x player fouls on same-player NO pairs) were NO EDGE; this study targets totals tails and 85%+ bust rates. Our tests find no surviving cell after BH/Holm, consistent with those nulls.
- Dual baseline: F1/F2 compared against real-vig `close_alts` consensus (B1_market_close); F3 compared against de-vig Kalshi mid. No sport passes both dual-baseline Brier/logloss improvement and positive fee-adjusted ROI criteria.
- Historical 2023-24 alt-total ladders are absent from local Odds API exports; F1/F2/F3 training uses 2023-24 closing main-line binary outcomes plus available prior alt legs (documented, no synthetic alt asks).

## 10. Limitations
- Crew feature history starts 2023-24; EB shrinkage K=30 regresses most refs strongly toward league mean, and season-to-season stability is modest.
- NFL head-referee only (not full crew); NFL F3 crew assignments missing (weeks 6+ of 2026 in `nfl_games.csv`), so NFL F3 is INCONCLUSIVE.
- NHL F3 crew join covers only the 10 Dec-2026 parsed referee-assignment snapshot dates; other Dec dates lack crew joins.
- NBA F3 crew join covers games through 2026-12-15 from `ppa003_officials`; later Dec-2026 games lack local referee assignments.
- Tail legs at 85%+ are few and clustered by game/date; clustered CIs are wide and no cell survives BH/Holm.
- Because 85%+ probability on these alt ladders implies a large distance from the main line, the predeclared `extreme_tail85` mask is nearly identical to `tail85` in every fold.

## Artifacts & hygiene
- Script: `research/freebuff_runs/fbq823_reddit_cross_sport_official_skill_tails.py`
- Metrics: `research/freebuff_runs/fbq823_reddit_cross_sport_official_skill_tails.json`
- Report: `research/freebuff_runs/fbq823_reddit_cross_sport_official_skill_tails.md`
- OOS `_preds.csv` was written for `frozen_evaluator.py`/`blind_recompute.py`, then deleted per disk hygiene because the verdict is not an EDGE winner; intermediate work dir deleted. Compact eval JSONs and this report remain.

## 5-line summary
1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument: closing totals already price referee assignments, crew samples regress, and FBQ-085/298 were NO EDGE.
2. Coverage: historical real-vig close_alts totals=540,737 legs across NBA/NFL/NHL 2024-25..2025-26; F3 Dec-2026 Kalshi totals=10,432 settled sides ({'NBA': 6780, 'NFL': 1368, 'NHL': 2284}); F3 global quote_time_log+results gate=True.
3. OOS vs dual baselines: 163 formal tests, BH q<=0.05=0, Holm q<=0.05=0; dual-baseline Brier pass=False; ROI-pass cells=0; bust-coverage pass=False.
4. Feature discovery: strictly prior crew interactions (crew x pace/team foul-drawing/home bias NBA; crew x team penalties/home bias NFL; crew x team penalties/goalie/home bias NHL) tested walk-forward with BH/Holm; no candidate passed.
5. Guardrails/artifacts: translated_main_fair used=0, fair==ask rows excluded, ET slate_date, Nov28-29 excluded, no SQLite/paid feeds/bets/API, maker simulator zero overlap; artifacts `fbq823_reddit_cross_sport_official_skill_tails.py/.md/.json`; OOS preds deleted per disk hygiene; no existing tracked report overwritten.
