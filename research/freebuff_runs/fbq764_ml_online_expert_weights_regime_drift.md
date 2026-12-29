# FBQ-764: Regime-aware online model averaging

**Date:** 2026-12-26  |  **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective
Test four conditional hypotheses separately: H1 persistent strong market prior + updates only after settled games; H2 change-point weight reset after lineup shocks; H3 opportunity-residual arbitration between model and market; H4 two-sided fee-aware abstention. New PBP/box/DuckDB candidates are walk-forward tested with BH/Holm.

## 2. Data & Guardrails
- Historical rows=112,089; seasons={'2023-24': 26810, '2024-25': 43463, '2025-26': 41816}; sports={'NBA': 73146, 'NCAAB': 33666, 'NHL': 5277}; date range=['2023-10-10', '2026-04-16']. NBA `fs_nba_base.parquet` real-vig `nv_over`; NHL/NCAAB `fs_parlay_legs.parquet` real-vig `book_contract`/`book_game_contract`. `translated_main_fair` used=0; Nov 28-29 excluded; F1/F2 gid overlap={'F1': 0, 'F2': 0}.
- F3 rows=28,514, tickers=28,514, games=853, ET dates=18 (2026-12-03..2026-12-25), paired YES/NO Kalshi quotes, spread<=0.05, exact ceil fees. Global settled coverage=30,952 tickers / 20 ET dates; coverage gate=True.
- Guardrails: ET slate_date from game_start_utc via America/New_York; odds_hist read-only URI (`{'opened_read_only': True, 'prop_lines_rows': 689912, 'events_rows': 7275, 'snapshot_min': '2023-09-08T00:10:41Z', 'snapshot_max': '2026-10-21T01:00:36Z', 'overlap_with_dec2026_f3': False}`); no translated_main_fair; no maker-ROI claim; no live/API/secrets/bets.
- Feature audits: box={'box_rows': 90951, 'team_games': 8292, 'seasons': {'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 11846}, 'date_min': '2023-10-24', 'date_max': '2026-12-23', 'shock_mean': 0.040279787747226244, 'shock_nonzero_frac': 0.17510853835021709, 'player_feat_rows': 90949, 'player_names_mapped': 0.9687517179957998}; pbp={'team_games': 3162, 'games': 1579, 'by_season': {'2025-26': 2474, '2026-27': 688}, 'date_min': '2025-10-21', 'date_max': '2026-12-25', 'rim_share_mean': 0.1772641361571278, 'shot_dist_mean': 18.503524946181432, 'parse_note': 'summary JSON plays; rolling prior-5 lagged features within season'}; odds_hist={'source': 'data/odds_hist.db prop_lines read-only URI ?mode=ro', 'raw_valid_rows': 475244, 'consensus_rows': 88139, 'dates': 476, 'date_min': '2023-10-24', 'date_max': '2026-04-12', 'move_abs_mean': 0.0003427503109076752, 'file_time_reason': 'closing snapshot per book; real-vig devig fair; >=2 books; no writes'}.

## 3. Core OOS Metrics
Clustered B=2000 bootstrap by gid and ET date; negative delta = model beats benchmark.

| Fold | Model | Brier | LogLoss | ECE |
|---|---|---|---|---|
| F1 | parent_bma | 0.237889 | 0.665817 | 0.020286 |
| F1 | h1 | 0.237234 | 0.664540 | 0.008462 |
| F1 | h1_leg_update | 0.237464 | 0.665001 | 0.010360 |
| F1 | h2 | 0.238364 | 0.666767 | 0.025064 |
| F1 | primary | 0.237293 | 0.664640 | 0.009909 |
| F1 | h3 | 0.244851 | 0.681457 | 0.043040 |
| F1 | market | 0.237243 | 0.664594 | 0.009772 |
| F2 | parent_bma | 0.237619 | 0.665431 | 0.008961 |
| F2 | h1 | 0.237690 | 0.665625 | 0.012814 |
| F2 | h2 | 0.237619 | 0.665431 | 0.008961 |
| F2 | primary | 0.237632 | 0.665475 | 0.011323 |
| F2 | h3 | 0.237628 | 0.665414 | 0.008992 |
| F2 | market | 0.237747 | 0.665762 | 0.014207 |
| F3 | parent_bma | 0.128310 | 0.413425 | 0.006756 |
| F3 | h1 | 0.127958 | 0.411928 | 0.006053 |
| F3 | h2 | 0.128310 | 0.413425 | 0.006756 |
| F3 | primary | 0.127807 | 0.411279 | 0.004697 |
| F3 | h3 | 0.128175 | 0.413086 | 0.007667 |
| F3 | market | 0.127763 | 0.411017 | 0.004832 |

### Formal comparisons (global BH/Holm over all model + feature tests)
| Fold | Comparison | Metric | Delta | CI_gid | CI_date | p_raw | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|
| F1 | parent_bma_vs_market | brier | 0.000647 | [0.000341, 0.000965] | [0.000319, 0.000967] | 0.0010 | 0.0049 | 0.0880 |
| F1 | parent_bma_vs_market | logloss | 0.001223 | [0.000609, 0.001852] | [0.000526, 0.001944] | 0.0030 | 0.0098 | 1.0000 |
| F1 | h1_vs_parent_bma | brier | -0.000655 | [-0.000848, -0.000442] | [-0.000873, -0.000421] | 0.0010 | 0.0049 | 0.1919 |
| F1 | h1_vs_parent_bma | logloss | -0.001277 | [-0.001744, -0.000872] | [-0.001730, -0.000816] | 0.0010 | 0.0049 | 0.0880 |
| F1 | h1_vs_market | brier | -0.000008 | [-0.000106, 0.000094] | [-0.000119, 0.000099] | 0.9015 | 0.9917 | 1.0000 |
| F1 | h1_vs_market | logloss | -0.000054 | [-0.000253, 0.000145] | [-0.000285, 0.000171] | 0.6507 | 0.8472 | 1.0000 |
| F1 | h2_vs_parent_bma | brier | 0.000474 | [0.000385, 0.000562] | [0.000373, 0.000573] | 0.0010 | 0.0049 | 1.0000 |
| F1 | h2_vs_parent_bma | logloss | 0.000950 | [0.000770, 0.001134] | [0.000754, 0.001152] | 0.0010 | 0.0049 | 0.0880 |
| F1 | h2_vs_market | brier | 0.001121 | [0.000755, 0.001494] | [0.000728, 0.001525] | 0.0010 | 0.0049 | 0.0880 |
| F1 | h2_vs_market | logloss | 0.002174 | [0.001429, 0.002948] | [0.001331, 0.003063] | 0.0010 | 0.0049 | 0.0880 |
| F1 | primary_vs_parent_bma | brier | -0.000596 | [-0.000763, -0.000433] | [-0.000781, -0.000402] | 0.0010 | 0.0049 | 1.0000 |
| F1 | primary_vs_parent_bma | logloss | -0.001177 | [-0.001539, -0.000826] | [-0.001578, -0.000786] | 0.0010 | 0.0049 | 0.0880 |
| F1 | primary_vs_market | brier | 0.000050 | [-0.000094, 0.000189] | [-0.000108, 0.000193] | 0.5087 | 0.7854 | 1.0000 |
| F1 | primary_vs_market | logloss | 0.000046 | [-0.000231, 0.000330] | [-0.000257, 0.000367] | 0.7736 | 0.9326 | 1.0000 |
| F1 | h3_vs_parent_bma | brier | 0.006961 | [0.006253, 0.007702] | [0.006004, 0.007935] | 0.0010 | 0.0049 | 0.0880 |
| F1 | h3_vs_parent_bma | logloss | 0.015639 | [0.014158, 0.017278] | [0.013442, 0.017820] | 0.0010 | 0.0049 | 0.0880 |
| F1 | h3_vs_market | brier | 0.007608 | [0.006765, 0.008553] | [0.006430, 0.008781] | 0.0010 | 0.0049 | 0.0880 |
| F1 | h3_vs_market | logloss | 0.016863 | [0.014862, 0.018995] | [0.014422, 0.019396] | 0.0010 | 0.0049 | 0.0880 |
| F2 | parent_bma_vs_market | brier | -0.000128 | [-0.000248, -0.000016] | [-0.000255, -0.000007] | 0.0450 | 0.1099 | 1.0000 |
| F2 | parent_bma_vs_market | logloss | -0.000331 | [-0.000594, -0.000079] | [-0.000601, -0.000070] | 0.0150 | 0.0455 | 1.0000 |
| F2 | h1_vs_parent_bma | brier | 0.000071 | [-0.000020, 0.000165] | [-0.000022, 0.000168] | 0.1409 | 0.3025 | 1.0000 |
| F2 | h1_vs_parent_bma | logloss | 0.000195 | [-0.000002, 0.000399] | [-0.000018, 0.000398] | 0.0730 | 0.1735 | 0.3658 |
| F2 | h1_vs_market | brier | -0.000057 | [-0.000088, -0.000028] | [-0.000088, -0.000027] | 0.0010 | 0.0049 | 1.0000 |
| F2 | h1_vs_market | logloss | -0.000137 | [-0.000198, -0.000075] | [-0.000199, -0.000074] | 0.0010 | 0.0049 | 1.0000 |
| F2 | h2_vs_parent_bma | brier | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | h2_vs_parent_bma | logloss | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | 1.0000 | 1.0000 | 1.0000 |
| F2 | h2_vs_market | brier | -0.000128 | [-0.000254, -0.000011] | [-0.000259, -0.000006] | 0.0430 | 0.1099 | 1.0000 |
| F2 | h2_vs_market | logloss | -0.000331 | [-0.000590, -0.000077] | [-0.000618, -0.000056] | 0.0200 | 0.0567 | 0.1399 |
| F2 | primary_vs_parent_bma | brier | 0.000013 | [-0.000054, 0.000079] | [-0.000055, 0.000081] | 0.7456 | 0.9242 | 1.0000 |
| F2 | primary_vs_parent_bma | logloss | 0.000045 | [-0.000096, 0.000195] | [-0.000099, 0.000191] | 0.5617 | 0.8312 | 1.0000 |
| F2 | primary_vs_market | brier | -0.000115 | [-0.000184, -0.000045] | [-0.000185, -0.000044] | 0.0020 | 0.0073 | 1.0000 |
| F2 | primary_vs_market | logloss | -0.000287 | [-0.000438, -0.000127] | [-0.000436, -0.000130] | 0.0020 | 0.0073 | 0.0880 |
| F2 | h3_vs_parent_bma | brier | 0.000009 | [-0.000108, 0.000122] | [-0.000115, 0.000128] | 0.8976 | 0.9917 | 1.0000 |
| F2 | h3_vs_parent_bma | logloss | -0.000017 | [-0.000285, 0.000273] | [-0.000330, 0.000290] | 0.9295 | 1.0000 | 1.0000 |
| F2 | h3_vs_market | brier | -0.000119 | [-0.000296, 0.000059] | [-0.000297, 0.000066] | 0.2089 | 0.3996 | 0.1919 |
| F2 | h3_vs_market | logloss | -0.000348 | [-0.000745, 0.000073] | [-0.000771, 0.000088] | 0.1299 | 0.2859 | 0.0880 |
| F3 | parent_bma_vs_market | brier | 0.000547 | [0.000310, 0.000813] | [0.000112, 0.001122] | 0.0060 | 0.0188 | 1.0000 |
| F3 | parent_bma_vs_market | logloss | 0.002408 | [0.001228, 0.003595] | [0.000588, 0.004798] | 0.0020 | 0.0073 | 0.0880 |
| F3 | h1_vs_parent_bma | brier | -0.000352 | [-0.000474, -0.000241] | [-0.000708, -0.000091] | 0.0020 | 0.0073 | 1.0000 |
| F3 | h1_vs_parent_bma | logloss | -0.001497 | [-0.001998, -0.001034] | [-0.002724, -0.000539] | 0.0010 | 0.0049 | 0.0880 |
| F3 | h1_vs_market | brier | 0.000195 | [0.000061, 0.000333] | [0.000015, 0.000441] | 0.0260 | 0.0693 | 1.0000 |
| F3 | h1_vs_market | logloss | 0.000911 | [0.000160, 0.001613] | [0.000105, 0.001977] | 0.0190 | 0.0557 | 1.0000 |
| F3 | h2_vs_parent_bma | brier | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | 1.0000 | 1.0000 | 1.0000 |
| F3 | h2_vs_parent_bma | logloss | 0.000000 | [0.000000, 0.000000] | [0.000000, 0.000000] | 1.0000 | 1.0000 | 1.0000 |
| F3 | h2_vs_market | brier | 0.000547 | [0.000298, 0.000809] | [0.000121, 0.001116] | 0.0020 | 0.0073 | 0.8996 |
| F3 | h2_vs_market | logloss | 0.002408 | [0.001262, 0.003582] | [0.000558, 0.004725] | 0.0030 | 0.0098 | 1.0000 |
| F3 | primary_vs_parent_bma | brier | -0.000503 | [-0.000712, -0.000321] | [-0.001004, -0.000119] | 0.0010 | 0.0049 | 0.0880 |
| F3 | primary_vs_parent_bma | logloss | -0.002147 | [-0.002964, -0.001302] | [-0.004134, -0.000652] | 0.0030 | 0.0098 | 1.0000 |
| F3 | primary_vs_market | brier | 0.000044 | [-0.000018, 0.000111] | [-0.000028, 0.000140] | 0.2649 | 0.4570 | 1.0000 |
| F3 | primary_vs_market | logloss | 0.000262 | [-0.000109, 0.000606] | [-0.000098, 0.000730] | 0.1849 | 0.3616 | 0.1399 |
| F3 | h3_vs_parent_bma | brier | -0.000135 | [-0.000394, 0.000120] | [-0.000651, 0.000249] | 0.5847 | 0.8435 | 1.0000 |
| F3 | h3_vs_parent_bma | logloss | -0.000339 | [-0.001408, 0.000740] | [-0.002603, 0.001396] | 0.7586 | 0.9272 | 1.0000 |
| F3 | h3_vs_market | brier | 0.000412 | [0.000170, 0.000657] | [0.000175, 0.000628] | 0.0020 | 0.0073 | 1.0000 |
| F3 | h3_vs_market | logloss | 0.002069 | [0.000998, 0.003165] | [0.000854, 0.003174] | 0.0010 | 0.0049 | 0.0880 |

## 4. Hypotheses & Parameters
- **h1**: persistent strong market prior + updates only after settled dates; params={'F1_default': {'gamma': 0.95, 'tau': 2.0, 'market_prior': 1.0, 'reset_alpha': 0.0, 'update_mode': 'settled_date'}, 'F2_tuned_on_F1': {'market_prior': 0.5, 'gamma': 0.99, 'tau': 4.0, 'logloss': 0.664542655779665}, 'F3_tuned_on_F1_F2': {'market_prior': 0.25, 'gamma': 0.99, 'tau': 4.0, 'logloss': 0.6650259229556964}}; weights={'F1': {'mean_weights': {'gbdt': 0.061834792587193065, 'ridge': 0.05876633216549079, 'param': 0.10283609840535266, 'market': 0.7765627768419636}, 'last_date_weights': {'gbdt': 0.06289571941378477, 'ridge': 0.08407457107035704, 'param': 0.10207763701485217, 'market': 0.750952072501006}, 'last_date': '2025-04-17'}}.
- **h2**: change-point reset after prior-game lineup shocks; params={'F1_default': {'gamma': 0.95, 'tau': 2.0, 'market_prior': 0.0, 'reset_alpha': 1.0, 'shock_thr': 0.4, 'shock_frac': 0.05}, 'F2_tuned_on_F1': {'reset_alpha': 0.0, 'shock_thr': 0.2, 'shock_frac': 0.05, 'gamma': 0.99, 'tau': 4.0, 'logloss': 0.6647460947573458}, 'F3_tuned_on_F1_F2': {'reset_alpha': 0.0, 'shock_thr': 0.2, 'shock_frac': 0.05, 'gamma': 0.99, 'tau': 4.0, 'logloss': 0.6650818228739951}}; weights={'F1': {'mean_weights': {'gbdt': 0.23350841062545258, 'ridge': 0.22687261702078565, 'param': 0.26874318297263045, 'market': 0.2708757893811313}, 'last_date_weights': {'gbdt': 0.2460939873418277, 'ridge': 0.2606615036583964, 'param': 0.2497890433159756, 'market': 0.2434554656838003}, 'last_date': '2025-04-17'}}.
- **primary**: combined H1 strong market prior + H2 change-point reset; params={'F1_default': {'gamma': 0.95, 'tau': 2.0, 'market_prior': 1.0, 'reset_alpha': 1.0, 'shock_thr': 0.4, 'shock_frac': 0.05}, 'F2_tuned_on_F1': {'market_prior': 0.5, 'reset_alpha': 0.5, 'shock_thr': 0.6, 'shock_frac': 0.05, 'gamma': 0.99, 'tau': 4.0, 'logloss': 0.6644359004711979}, 'F3_tuned_on_F1_F2': {'market_prior': 0.5, 'reset_alpha': 0.5, 'shock_thr': 0.4, 'shock_frac': 0.05, 'gamma': 0.99, 'tau': 4.0, 'logloss': 0.664944691066404}}; weights={'F1': {'mean_weights': {'gbdt': 0.0859728959852468, 'ridge': 0.0838176137863381, 'param': 0.09832837249946814, 'market': 0.7318811177289469}, 'last_date_weights': {'gbdt': 0.09630160123631477, 'ridge': 0.10200216776569161, 'param': 0.09774755207327686, 'market': 0.7039486789247167}, 'last_date': '2025-04-17'}}.
- **h1 leg-update counterfactual**: F1 Brier=0.237464 LogLoss=0.665001 (vs settled-date H1).
- **h2 shock stats**: {'F1_default': {'nba_dates': 161, 'shocked_dates': 22, 'shocked_date_frac': 0.13664596273291926, 'leg_shock_frac': 0.031060121522225776}, 'F2_tuned': {'nba_dates': 159, 'shocked_dates': 101, 'shocked_date_frac': 0.6352201257861635, 'leg_shock_frac': 0.1792933582469849}, 'F3_tuned': {'nba_dates': 17, 'shocked_dates': 12, 'shocked_date_frac': 0.7058823529411765, 'leg_shock_frac': 0.16987339961376152}}.
- **h3 diagnostics**: {'F1': {'fold': 'F1', 'n_train': 26810, 'n_test': 43463, 'missed_chance_train': 2848, 'unlucky_conversion_train': 9597, 'coef_top': {'edge': 0.2834740037482989, 'abs_edge': -0.11791892450530855, 'intercept': -0.049608624744606845, 'box_three_share5': -0.023323881755592874, 'box_oreb_rate5': 0.020839039895291508, 'box_lineup_shock': 0.020343519167623787, 'box_tov_rate5': -0.019449195283600222, 'box_player_stat_resid': 0.01900405197862558, 'box_player_min_drop': -0.018194091964708444, 'line_z': -0.01809536487618666}}, 'F2': {'fold': 'F2', 'n_train': 70273, 'n_test': 41816, 'missed_chance_train': 7361, 'unlucky_conversion_train': 25108, 'coef_top': {'edge': 0.35761837164964083, 'edge_x_box_player_stat_resid': 0.06539543887573819, 'abs_edge': -0.04423455257622527, 'logit_p': 0.04350916143485745, 'logit_sq': 0.03179791101831315, 'intercept': -0.020591394939425002, 'box_min_trend': -0.01918216859908486, 'box_player_min_drop': -0.01570823674870431, 'market_width': -0.014843744445060394, 'box_oreb_rate5': 0.014281344545443008}}, 'F3': {'fold': 'F3', 'n_train': 112089, 'n_test': 28514, 'missed_chance_train': 10139, 'unlucky_conversion_train': 41345, 'coef_top': {'edge': 0.35838532960164016, 'edge_x_box_player_stat_resid': 0.09612990114788433, 'abs_edge': -0.08382678595484791, 'logit_sq': 0.03693485556110872, 'logit_p': 0.03486392867791489, 'intercept': -0.017859897293069533, 'box_min_trend': -0.01762324407221556, 'line_abs': 0.014571802450288444, 'box_player_stat_resid': 0.011568801826413738, 'box_oreb_rate5': 0.01124199591708743}}}.

## 5. Fee-adjusted Taker ROI (real asks, exact ceil fees, spread<=0.05, DNP excluded)
- F1 primary: trades=0, ROI=na, CI_gid=na, CI_date=na, total_profit=0.000000; parent BMA: trades=232, ROI=-0.060530.
- F2 primary: trades=0, ROI=na, CI_gid=na, CI_date=na, total_profit=0.000000; parent BMA: trades=0, ROI=na.
- F3 primary: trades=9, ROI=-1.000000, CI_gid=[-1.000000, -1.000000], CI_date=na, total_profit=-0.900000; parent BMA: trades=3324, ROI=-0.135867.
- ROI gate pass=False; note: taker real asks, exact ceil(7*p*(1-p))/100 fee, spread<=0.05, DNP excluded; F1/F2 NBA two-sided, F3 all sports.

## 6. H4 Two-Sided Abstention
- F1 (n=24801, thr=0.0, gate_thr=0.5): always_yes trades=24801 profit=-1096.1658 ROI=-0.078085; always_max_ev trades=24801 profit=-1096.1658 ROI=-0.078085; abstain trades=0 profit=0.0000 ROI=na; gate trades=14941 profit=-670.0614 ROI=-0.074121.
- F1 abstention loss-reduction vs always_max_ev: total=1096.1658 CI_gid=[0.037745, 0.050397] CI_date=[0.037162, 0.050657].
- F2 (n=23286, thr=0.0, gate_thr=0.6): always_yes trades=23286 profit=-910.7530 ROI=-0.070210; always_max_ev trades=23286 profit=-910.7530 ROI=-0.070210; abstain trades=0 profit=0.0000 ROI=na; gate trades=2284 profit=-79.3136 ROI=-0.051660.
- F2 abstention loss-reduction vs always_max_ev: total=910.7530 CI_gid=[0.032114, 0.046475] CI_date=[0.031967, 0.046738].
- F3 (n=28514, thr=0.0, gate_thr=0.6): always_yes trades=28514 profit=-573.9600 ROI=-0.032519; always_max_ev trades=28514 profit=-573.9600 ROI=-0.032519; abstain trades=177 profit=-4.3400 ROI=-0.100138; gate trades=17598 profit=-323.8400 ROI=-0.021574.
- F3 abstention loss-reduction vs always_max_ev: total=569.6200 CI_gid=[0.014756, 0.025139] CI_date=[0.014513, 0.025647].
- F3_NBA (n=13981, thr=0.0, gate_thr=0.6): always_yes trades=13981 profit=-236.5200 ROI=-0.020211; always_max_ev trades=13981 profit=-236.5200 ROI=-0.020211; abstain trades=31 profit=-0.6200 ROI=-0.023291; gate trades=12931 profit=-240.8600 ROI=-0.021735.

## 7. New Candidate Feature Discovery (strict WF OOS, global BH/Holm)
| Fold/Feature | Test | Coef | dBrier | p_Brier | dLogLoss | p_LL | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|
| F1/box_oreb_rate5 |  | 0.0263 | 0.000012 | 0.7896 | 0.000018 | 0.8586 | 0.9754 | 1.0000 |
| F1/box_lineup_shock |  | 0.0156 | 0.000015 | 0.6447 | 0.000031 | 0.6547 | 0.8472 | 1.0000 |
| F1/box_player_stat_resid |  | 0.0222 | 0.000042 | 0.1779 | 0.000087 | 0.1809 | 0.3616 | 1.0000 |
| F1/odds_move_abs |  | -0.0335 | 0.000033 | 0.5667 | 0.000069 | 0.5647 | 0.8312 | 1.0000 |
| F1/odds_move_velocity |  | -0.0335 | 0.000002 | 0.8646 | 0.000004 | 0.8506 | 0.9754 | 1.0000 |
| F2/box_oreb_rate5 |  | 0.0170 | 0.000044 | 0.2409 | 0.000086 | 0.2569 | 0.4521 | 1.0000 |
| F2/box_lineup_shock |  | 0.0069 | 0.000001 | 0.9855 | 0.000003 | 0.9605 | 1.0000 | 1.0000 |
| F2/box_player_stat_resid |  | 0.0054 | -0.000010 | 0.2279 | -0.000020 | 0.2279 | 0.4178 | 0.0880 |
| F2/odds_move_abs |  | 0.0007 | 0.000001 | 0.2929 | 0.000002 | 0.3068 | 0.5000 | 0.0880 |
| F2/odds_move_velocity |  | -0.0162 | -0.000004 | 0.6357 | -0.000008 | 0.6347 | 0.8472 | 1.0000 |
| F3/box_oreb_rate5 |  | 0.0081 | -0.000025 | 0.0450 | -0.000091 | 0.0250 | 0.0687 | 0.1399 |
| F3/box_lineup_shock |  | 0.0053 | 0.000011 | 0.1579 | 0.000042 | 0.1069 | 0.2477 | 0.1399 |
| F3/box_player_stat_resid |  | 0.0105 | -0.000019 | 0.1289 | -0.000033 | 0.5037 | 0.7854 | 1.0000 |
| PB1_2025_26_chrono/pbp_rim_share5 |  | na | 0.000007 | 0.7286 | 0.000015 | 0.7156 | 0.9127 | 1.0000 |
| PB2_2025_26_to_F3/pbp_rim_share5 |  | na | 0.000000 | 0.9355 | 0.000000 | 0.8626 | 0.9754 | 1.0000 |
| PB1_2025_26_chrono/pbp_shot_dist5 |  | na | 0.000017 | 0.6347 | 0.000034 | 0.6417 | 0.8472 | 1.0000 |
| PB2_2025_26_to_F3/pbp_shot_dist5 |  | na | 0.000007 | 0.3008 | 0.000015 | 0.4868 | 0.7788 | 1.0000 |
- Feature tests=34; model tests=54; global BH<=0.05=29; global Holm<=0.05=0.

## 8. Strongest Counterargument & Gate Verdict
- **Counterargument tested head-on:** a persistent market prior and change-point resets may only shrink predictions toward Kalshi mid (the market baseline), while arbitration/abstention may fit outcome noise or reduce the sample to lucky few; the gate therefore requires beating BOTH parent BMA and market on clustered OOS Brier/log-loss in F1 and F2 with global BH q<=0.05 AND positive real-ask fee-adjusted ROI with both clustered CI lower bounds >0 and >=50 bets, plus all new feature candidates BH/Holm corrected.
- **Gate result:** verdict=NO EDGE, EDGE=False, DEPLOYABLE_FIX=False, metric_gates={'h1': False, 'h2': False, 'primary': False, 'h3': False}, roi_gate_pass=False, coverage_gate=True.
- **Limitations:** PBP summaries cover 2025-26 and 2026-27 (not 2023-24/24-25), so PBP candidates are tested on chronological 2025-26 and 2025-26->F3; odds_hist ends 2026-10-21 and cannot cover F3; H3 uses smooth ridge+param base predictions for training arbitration; H4 two-sided panels cover NBA F1/F2 and all-sport F3; F3 zero-refit base models.

## 9. Verification & Artifacts
- `frozen_evaluator.py`: ran=True, rc=0.
- `blind_recompute.py`: ran=True, rc=0, parsed={"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/_fbq764_tmp_preds.csv", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 28514, "checked": true, "corr": 0.6786187452170377, "brier": 0.12776315428386056, "brier_inverse": 0.6122078130479764, "std_p_mkt": 0.32729124718565.
- Maker diagnostic: {'maker_claim_made': False, 'shadow_sim_path': '/workspace/master-betting/research/freebuff_runs/fbq404_work/shadow_sim.parquet', 'note': 'diagnostic only; no maker-priced ROI/EDGE claim made', 'shadow_sim_rows': 9989, 'shadow_sim_et_dates': 10, 'maker_claim_allowed_15_dates': False}.
- Artifacts: `fbq764_ml_online_expert_weights_regime_drift.py`, `.json`, `.md`, `_preds.csv`; temp verification files deleted; read-only SQLite URI only; no intermediate dumps retained; no live wiring/API/secrets/bets; no git commit/push.
