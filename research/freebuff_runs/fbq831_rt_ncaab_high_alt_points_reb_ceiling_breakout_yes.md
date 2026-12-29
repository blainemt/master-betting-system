# FBQ-831: Right-tail ceiling YES T7 -- NCAAB high-alt player points, rebounds and assists ceilings

Research only. Zero live wiring; no bets/RFQs/API calls; no SQLite writes.
Generated: 2026-12-27T06:20:07.631206+00:00

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False)
- Strongest counterargument first: local NCAAB player-prop prices exist only for Dec 15-24 2026 (9 ET dates; mostly main lines), and Kalshi quote_time_log has no NCAAB player props. Without multi-season prop prices, market-relative tests are INCONCLUSIVE for F1/F2; the Dec-2026 book-close window is <15 ET dates and cannot support a deployable edge from book prices alone.
- Kalshi-mid OOS gate: INCONCLUSIVE / forward-shadow pending (>15 ET date gate not met; no NCAAB player-prop quotes locally)

## 1. Coverage and guardrails
- `quote_time_log`: rows=3125146, unique_legs=69693, NCAAB rows=1201126, NCAAB unique legs=24659, NCAAB ET dates=21; NCAAB series={'KXNCAAMBTOTAL': 606782, 'KXNCAAMBSPREAD': 490432, 'KXNCAAMBGAME': 103912}; NCAAB player-prop series=[] (0 rows).
- `results.jsonl`: total rows=31540, NCAAB rows=0.
- `fs_parlay_legs.parquet` NCAAB: {'rows_by_market_source': {'total|book_game_contract': 22992, 'spread|book_game_contract': 22952, 'moneyline|book_game_contract': 22342}, 'translated_main_fair_rows': 0, 'player_prop_rows': 0}.
- `odds_api` NCAAB close player props: {'rows_with_player': 3330, 'rows_by_market': {'player_points': 1691, 'player_assists': 603, 'player_rebounds': 1036}, 'window': 'Dec 15-24 2026 UTC close snapshots; 9 ET dates (Dec 15-23)'}.
- Dec-2026 priced legs coverage: {'consensus_legs_all_markets': 857, 'matched_played_legs_all': 832, 'matched_played_non_dnp': 830, 'et_dates': 9, 'events': 74, 'games': 74, 'players': 254, 'by_market': {'player_points': 404, 'player_rebounds': 268, 'player_assists': 158}, 'families': {'FAM_MAIN': 727, 'FAM_ALT_HIGH': 56, 'FAM_ALT_LOW': 47, 'FAM_HIGH': 46, 'FAM_EXT': 3}, 'spread_mean': 0.03257157590724604, 'spread_max': 0.04620598446024149, 'prior_n_ge_3': 830, 'matched_by_et_date': {'2026-12-15': 75, '2026-12-16': 55, '2026-12-17': 26, '2026-12-18': 72, '2026-12-19': 363, '2026-12-20': 102, '2026-12-21': 69, '2026-12-22': 36, '2026-12-23': 32}}.
- Panel: {'played_regular_rows': 555095, 'by_season_rows': {'2023': 122229, '2024': 122620, '2025': 124267, '2026': 124808, '2027': 61171}, 'prior_n_ge_3_rows': 489305, 'prior_n_ge_3_by_season': {'2023': 101015, '2024': 111438, '2025': 113538, '2026': 113750, '2027': 49564}, 'bad_nov2829_rows_excluded_from_fit_score': 10917, 'dnp_excluded': True, 'zero_minute_rows_excluded': True, 'postseason_excluded': True, 'translated_main_fair_used': 0, 'features_strictly_prior': True}.
- CoS-064 Guardrail 1: real-vig paired-book consensus (median devigged over probability as B1_MARKET_CLOSE; median implied over price as real ask) only in the Dec-2026 window; translated_main_fair used=0; spread<=0.05; DNP scalar settlements excluded; exact ceil taker fee ceil(7*p*(1-p))/100.
- CoS-064 Guardrail 2: box and odds UTC timestamps converted to America/New_York ET slate_date before joins; Nov 28-29 excluded from fitting and scoring; multi-date quote_time_log audited above (NCAAB game markets only, no player props; results.jsonl NCAAB=0).
- CoS-064 Guardrail 3: no maker-ROI claim; maker diagnostic below.
- Paid-feed lookahead ban: {'kenpom_snapshot_captured_pt': '2026-12-26 09:25 PT', 'used_for_features': False, 'reason': 'all scored NCAAB games end 2026-12-23, before the KenPom capture; using it would be lookahead. Tempo/efficiency/foul/FT/ORB features rebuilt from strictly prior team box rows.'}
- Maker diagnostic: {'ok': True, 'shadow_rows': 9989, 'ncaab_rows': 3889, 'maker_roi_claim': False}

## 2. Prior-only features and new candidate variables
- Team tempo (possessions/game), offensive/defensive efficiency (points per 100 poss), opponent defensive foul rate, FT rate, offensive-rebound rate and opponent ORB allowed rate are rebuilt from strictly prior team_box rows (expanding prior mean over 2023-2027 earlier games; no same-game stats).
- Player outcome distributions use strictly prior player games (expanding prior mean/sd, prior exceedance count/rate at each rung; rest days from prior game date; minutes/FTA/ORB/3PA rates per prior minute).
- New candidate variables tested walk-forward with BH/Holm:
  - `nv_pace_eff_mismatch`: pred_pace/100 x (own_prior_off_eff - opp_prior_def_eff) x prior_min/32
  - `nv_ft_ceiling`: opponent prior defensive foul rate (per 100 poss) x player prior FTA per minute x 36
  - `nv_orb_mismatch`: (0.5 x (own prior ORB rate + opp prior ORB allowed rate) - 0.28) x player prior ORB per minute x 36
  - `nv_rest_days`: days since player's previous game (clipped 0-14; fatigue/schedule physicality)
  - `nv_shot_geometry`: player prior 3PA per minute x predicted pace x prior minutes/32 (shot-diet geometry)

## 3. Outcome distributions and high-threshold exceedance rates (distribution-only)

| season | market | n | mean | sd | skew | primary rung | hit primary | exceedance by prior-mean quartile |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 2024 | player_points | 109236 | 7.58 | 6.82 | 0.9853301137572553 | 19.5 | 0.0650 | {'0': 0.0033454545454545456, '1': 0.016040414469560088, '2': 0.05592538405267008, '3': 0.1847343916119808} |
| 2024 | player_rebounds | 109236 | 3.32 | 2.92 | 1.2202814160356774 | 9.5 | 0.0412 | {'0': 0.002954910258281045, '1': 0.008559882439382807, '2': 0.02491298772668987, '3': 0.12841920246072724} |
| 2024 | player_assists | 109236 | 1.37 | 1.75 | 1.8818158401268106 | 5.5 | 0.0351 | {'0': 0.0005114902634174857, '1': 0.002825895478567234, '2': 0.015850935315005307, '3': 0.12113553113553113} |
| 2025 | player_points | 112034 | 7.55 | 6.76 | 0.9586090740788618 | 19.5 | 0.0641 | {'0': 0.004283419596644655, '1': 0.01889150774944647, '2': 0.06311806076184356, '3': 0.1701064057701921} |
| 2025 | player_rebounds | 112034 | 3.26 | 2.88 | 1.22200043438933 | 9.5 | 0.0385 | {'0': 0.0033203613124352886, '1': 0.009890031419594401, '2': 0.026070829915474873, '3': 0.1149474587175638} |
| 2025 | player_assists | 112034 | 1.40 | 1.77 | 1.8680310071250403 | 5.5 | 0.0362 | {'0': 0.0006775309346360946, '1': 0.0037892328590834346, '2': 0.017234072609125583, '3': 0.12411104292263817} |
| 2026 | player_points | 111399 | 7.75 | 6.91 | 0.9770363745813699 | 19.5 | 0.0691 | {'0': 0.005098560195325123, '1': 0.025249098246491197, '2': 0.06892443224898004, '3': 0.17755834829443448} |
| 2026 | player_rebounds | 111399 | 3.26 | 2.86 | 1.2145733651557533 | 9.5 | 0.0381 | {'0': 0.0035125448028673835, '1': 0.009855051613135274, '2': 0.027793737431772478, '3': 0.11139040505601838} |
| 2026 | player_assists | 111399 | 1.43 | 1.80 | 1.8981092830425002 | 5.5 | 0.0386 | {'0': 0.0011832622180788124, '1': 0.005020800459044614, '2': 0.019287513494062613, '3': 0.1288619054461848} |
| 2027 | player_points | 47095 | 7.37 | 6.61 | 1.0167281864611366 | 19.5 | 0.0565 | {'0': 0.0063532401524777635, '1': 0.025699940430601653, '2': 0.059602649006622516, '3': 0.13451237139699004} |
| 2027 | player_rebounds | 47095 | 3.14 | 2.76 | 1.2050369607932947 | 9.5 | 0.0317 | {'0': 0.0038200339558573855, '1': 0.014019882742798879, '2': 0.02619532044760936, '3': 0.0828936170212766} |
| 2027 | player_assists | 47095 | 1.42 | 1.80 | 1.8575675627421866 | 5.5 | 0.0395 | {'0': 0.0016799664006719867, '1': 0.006096513824489095, '2': 0.02194729260232184, '3': 0.12841692923443754} |

## 4. Walk-forward distribution-only tail calibration (F1/F2/F3)

F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 YTD frozen. No local prop prices in F1/F2, so market comparison is INCONCLUSIVE; table reports B0 prior exceedance baseline vs model.

| fold | market | rung | model | n | pg | games | dates | hit | mean pB0 | mean pModel | dBrier | dBrier gid 95% CI | qBH | dLogLoss | tail slope | calib ratio |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| F1 | player_points | 19.5 | M_TEAM | 112034 | 112034 | 6088 | 130 | 0.0641 | 0.0541 | 0.0616 | -0.00023 | [-0.00033,-0.00014] | 0.003979400749063671 | -0.00111 | 0.7124194548782761 | 1.0407788842973646 |
| F1 | player_points | 19.5 | M_FULL | 112034 | 112034 | 6088 | 130 | 0.0641 | 0.0541 | 0.0615 | -0.00039 | [-0.00055,-0.00024] | 0.003979400749063671 | -0.00833 | 0.6050997235817749 | 1.0421507431419434 |
| F1 | player_points | 24.5 | M_TEAM | 112034 | 112034 | 6088 | 130 | 0.0189 | 0.0162 | 0.0191 | -0.00001 | [-0.00002,+0.00001] | 0.46732846078324425 | -0.00043 | 0.6264958371349557 | 0.9898726234005771 |
| F1 | player_points | 24.5 | M_FULL | 112034 | 112034 | 6088 | 130 | 0.0189 | 0.0162 | 0.0193 | +0.00001 | [-0.00005,+0.00007] | 1.0 | -0.00519 | 0.4404866790931564 | 0.9824786024794885 |
| F1 | player_points | 29.5 | M_TEAM | 112034 | 112034 | 6088 | 130 | 0.0049 | 0.0044 | 0.0056 | -0.00001 | [-0.00002,-0.00001] | 0.003979400749063671 | -0.00061 | 0.7515761241846052 | 0.8660013544920102 |
| F1 | player_points | 29.5 | M_FULL | 112034 | 112034 | 6088 | 130 | 0.0049 | 0.0044 | 0.0053 | -0.00002 | [-0.00004,-0.00000] | 0.04021289178001183 | -0.00346 | 0.4198966563088262 | 0.9260725633590412 |
| F1 | player_rebounds | 9.5 | M_TEAM | 112034 | 112034 | 6088 | 130 | 0.0385 | 0.0355 | 0.0385 | -0.00007 | [-0.00014,+0.00001] | 0.10129383724889345 | -0.00071 | 0.8016383916077242 | 1.0008371998065488 |
| F1 | player_rebounds | 9.5 | M_FULL | 112034 | 112034 | 6088 | 130 | 0.0385 | 0.0355 | 0.0391 | -0.00026 | [-0.00040,-0.00012] | 0.003979400749063671 | -0.00619 | 0.6987392962852814 | 0.9860151575170266 |
| F1 | player_rebounds | 11.5 | M_TEAM | 112034 | 112034 | 6088 | 130 | 0.0147 | 0.0135 | 0.0152 | -0.00001 | [-0.00004,+0.00002] | 0.5329449299486753 | -0.00030 | 0.904710347039999 | 0.9680866132987025 |
| F1 | player_rebounds | 11.5 | M_FULL | 112034 | 112034 | 6088 | 130 | 0.0147 | 0.0135 | 0.0151 | +0.00000 | [-0.00008,+0.00008] | 0.9131268840778295 | -0.00427 | 0.6790613664845463 | 0.9735979257890166 |
| F1 | player_assists | 5.5 | M_TEAM | 112034 | 112034 | 6088 | 130 | 0.0362 | 0.0310 | 0.0331 | -0.00048 | [-0.00059,-0.00035] | 0.003979400749063671 | -0.00217 | 0.940282281145077 | 1.0927394872561875 |
| F1 | player_assists | 5.5 | M_FULL | 112034 | 112034 | 6088 | 130 | 0.0362 | 0.0310 | 0.0329 | -0.00044 | [-0.00062,-0.00026] | 0.003979400749063671 | -0.00653 | 0.798803979708215 | 1.1006783639229245 |
| F1 | player_assists | 7.5 | M_TEAM | 112034 | 112034 | 6088 | 130 | 0.0108 | 0.0091 | 0.0106 | -0.00011 | [-0.00015,-0.00006] | 0.003979400749063671 | -0.00084 | 1.0262632666540794 | 1.019945589444791 |
| F1 | player_assists | 7.5 | M_FULL | 112034 | 112034 | 6088 | 130 | 0.0108 | 0.0091 | 0.0106 | +0.00005 | [-0.00006,+0.00017] | 1.0 | -0.00359 | 0.6663189058322924 | 1.0192141905823775 |
| F2 | player_points | 19.5 | M_TEAM | 111399 | 111399 | 6070 | 128 | 0.0691 | 0.0530 | 0.0622 | -0.00055 | [-0.00064,-0.00046] | 0.003979400749063671 | -0.00215 | 0.9263098538477994 | 1.1125712201041906 |
| F2 | player_points | 19.5 | M_FULL | 111399 | 111399 | 6070 | 128 | 0.0691 | 0.0530 | 0.0630 | -0.00101 | [-0.00119,-0.00084] | 0.003979400749063671 | -0.01071 | 0.756005569170578 | 1.097472175513631 |
| F2 | player_points | 24.5 | M_TEAM | 111399 | 111399 | 6070 | 128 | 0.0221 | 0.0159 | 0.0199 | -0.00004 | [-0.00006,-0.00002] | 0.003979400749063671 | -0.00112 | 1.1702289569865931 | 1.111233679282619 |
| F2 | player_points | 24.5 | M_FULL | 111399 | 111399 | 6070 | 128 | 0.0221 | 0.0159 | 0.0198 | -0.00014 | [-0.00021,-0.00007] | 0.003979400749063671 | -0.00692 | 0.7510851170142141 | 1.115527502523015 |
| F2 | player_points | 29.5 | M_TEAM | 111399 | 111399 | 6070 | 128 | 0.0063 | 0.0041 | 0.0055 | +0.00001 | [+0.00000,+0.00002] | 1.0 | -0.00098 | 1.6027519046607488 | 1.133293477152904 |
| F2 | player_points | 29.5 | M_FULL | 111399 | 111399 | 6070 | 128 | 0.0063 | 0.0041 | 0.0054 | -0.00003 | [-0.00006,-0.00001] | 0.014348261855778869 | -0.00428 | 0.8054990752600341 | 1.1559801829953982 |
| F2 | player_rebounds | 9.5 | M_TEAM | 111399 | 111399 | 6070 | 128 | 0.0381 | 0.0335 | 0.0362 | -0.00020 | [-0.00026,-0.00013] | 0.003979400749063671 | -0.00115 | 0.9666498991233894 | 1.0525005760422215 |
| F2 | player_rebounds | 9.5 | M_FULL | 111399 | 111399 | 6070 | 128 | 0.0381 | 0.0335 | 0.0372 | -0.00049 | [-0.00064,-0.00035] | 0.003979400749063671 | -0.00699 | 0.7764364908821639 | 1.026098080532555 |
| F2 | player_rebounds | 11.5 | M_TEAM | 111399 | 111399 | 6070 | 128 | 0.0147 | 0.0125 | 0.0137 | -0.00002 | [-0.00004,+0.00000] | 0.16332844813548283 | -0.00049 | 1.095147739994995 | 1.0748622943955166 |
| F2 | player_rebounds | 11.5 | M_FULL | 111399 | 111399 | 6070 | 128 | 0.0147 | 0.0125 | 0.0139 | -0.00003 | [-0.00010,+0.00005] | 0.5329449299486753 | -0.00455 | 0.6912752114074279 | 1.05803224105573 |
| F2 | player_assists | 5.5 | M_TEAM | 111399 | 111399 | 6070 | 128 | 0.0386 | 0.0310 | 0.0348 | -0.00065 | [-0.00076,-0.00053] | 0.003979400749063671 | -0.00253 | 0.9684629560844228 | 1.10864876712037 |
| F2 | player_assists | 5.5 | M_FULL | 111399 | 111399 | 6070 | 128 | 0.0386 | 0.0310 | 0.0347 | -0.00078 | [-0.00096,-0.00060] | 0.003979400749063671 | -0.00737 | 0.8134576595785008 | 1.110460495222526 |
| F2 | player_assists | 7.5 | M_TEAM | 111399 | 111399 | 6070 | 128 | 0.0119 | 0.0090 | 0.0111 | -0.00012 | [-0.00017,-0.00007] | 0.003979400749063671 | -0.00101 | 1.0157079501471822 | 1.0744632896846515 |
| F2 | player_assists | 7.5 | M_FULL | 111399 | 111399 | 6070 | 128 | 0.0119 | 0.0090 | 0.0110 | -0.00011 | [-0.00021,-0.00000] | 0.050307486012854306 | -0.00490 | 0.7520167767331456 | 1.0780456991406395 |
| F3 | player_points | 19.5 | M_TEAM | 47095 | 47095 | 2631 | 51 | 0.0565 | 0.0525 | 0.0635 | +0.00021 | [+0.00009,+0.00034] | 1.0 | +0.00050 | 0.6227399395972036 | 0.8896035576543831 |
| F3 | player_points | 19.5 | M_FULL | 47095 | 47095 | 2631 | 51 | 0.0565 | 0.0525 | 0.0618 | +0.00019 | [-0.00011,+0.00048] | 1.0 | -0.00815 | 0.4932023467543299 | 0.9145802624721269 |
| F3 | player_points | 24.5 | M_TEAM | 47095 | 47095 | 2631 | 51 | 0.0181 | 0.0161 | 0.0207 | +0.00002 | [-0.00000,+0.00004] | 1.0 | -0.00046 | 0.7433630577692911 | 0.8727710098706049 |
| F3 | player_points | 24.5 | M_FULL | 47095 | 47095 | 2631 | 51 | 0.0181 | 0.0161 | 0.0203 | +0.00022 | [+0.00008,+0.00036] | 1.0 | -0.00557 | 0.37184269049309526 | 0.890999072947406 |
| F3 | player_points | 29.5 | M_TEAM | 47095 | 47095 | 2631 | 51 | 0.0052 | 0.0044 | 0.0058 | -0.00000 | [-0.00002,+0.00001] | 0.546407899216888 | -0.00070 | 1.255265858059949 | 0.8991705162809125 |
| F3 | player_points | 29.5 | M_FULL | 47095 | 47095 | 2631 | 51 | 0.0052 | 0.0044 | 0.0057 | +0.00007 | [+0.00002,+0.00011] | 1.0 | -0.00325 | 0.3183794965445681 | 0.9110476643477357 |
| F3 | player_rebounds | 9.5 | M_TEAM | 47095 | 47095 | 2631 | 51 | 0.0317 | 0.0314 | 0.0366 | +0.00011 | [+0.00001,+0.00022] | 1.0 | -0.00041 | 0.627502955334046 | 0.8665494397020478 |
| F3 | player_rebounds | 9.5 | M_FULL | 47095 | 47095 | 2631 | 51 | 0.0317 | 0.0314 | 0.0358 | +0.00015 | [-0.00007,+0.00036] | 1.0 | -0.00675 | 0.49347856259835465 | 0.8861423125452016 |
| F3 | player_rebounds | 11.5 | M_TEAM | 47095 | 47095 | 2631 | 51 | 0.0114 | 0.0115 | 0.0141 | +0.00002 | [-0.00002,+0.00006] | 1.0 | -0.00032 | 0.7267471359273572 | 0.8063476409917307 |
| F3 | player_rebounds | 11.5 | M_FULL | 47095 | 47095 | 2631 | 51 | 0.0114 | 0.0115 | 0.0135 | +0.00017 | [+0.00006,+0.00029] | 1.0 | -0.00403 | 0.42870354603800676 | 0.843844231996879 |
| F3 | player_assists | 5.5 | M_TEAM | 47095 | 47095 | 2631 | 51 | 0.0395 | 0.0315 | 0.0386 | -0.00062 | [-0.00087,-0.00038] | 0.003979400749063671 | -0.00303 | 0.8573519563721096 | 1.0221935360169712 |
| F3 | player_assists | 5.5 | M_FULL | 47095 | 47095 | 2631 | 51 | 0.0395 | 0.0315 | 0.0379 | -0.00041 | [-0.00081,-0.00005] | 0.047752808988764044 | -0.00888 | 0.644613250533401 | 1.0420681818829705 |
| F3 | player_assists | 7.5 | M_TEAM | 47095 | 47095 | 2631 | 51 | 0.0123 | 0.0094 | 0.0130 | -0.00018 | [-0.00028,-0.00008] | 0.007602437251942535 | -0.00142 | 1.0695863509077466 | 0.945520666392642 |
| F3 | player_assists | 7.5 | M_FULL | 47095 | 47095 | 2631 | 51 | 0.0123 | 0.0094 | 0.0130 | -0.00002 | [-0.00026,+0.00021] | 0.7533440342429107 | -0.00536 | 0.6564211344176363 | 0.9457691387821194 |

## 5. Dec-2026 real-vig book-close secondary check (F3, zero refit, 9 ET dates <15)

| market | family | n | pg | games | dates | hit | mean mkt B1 | mean ask | hit-ask | fee | ROI all [gid CI] | profit $ | staked $ | Brier mkt | Brier model | dBrier vs B1 | qBH | tail slope model/B1 | exceed ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| player_points | ALL | 404 | 319 | 74 | 9 | 0.5149 | 0.4962 | 0.5294 | -0.0146 | 0.0200 | -6.29% [-15.23%,+2.63%] | -13.97 | 221.97 | 0.24859 | 0.29208 | +0.04349 | 1.0 | 1.345248875564482/3.103328041844395 | 1.038 |
| player_points | FAM_MAIN | 319 | 319 | 74 | 9 | 0.5110 | 0.4964 | 0.5294 | -0.0184 | 0.0200 | -7.00% [-16.27%,+1.61%] | -12.26 | 175.26 | 0.24863 | 0.29523 | +0.04660 | 1.0 | 0.9480159920856337/1.386086397165304 | 1.029 |
| player_points | FAM_ALT_HIGH | 41 | 38 | 24 | 8 | 0.4390 | 0.4755 | 0.5081 | -0.0691 | 0.0200 | -16.87% [-47.60%,+18.11%] | -3.65 | 21.65 | 0.25333 | 0.25119 | -0.00214 | 0.8078835881377786 | None/None | 0.923 |
| player_points | FAM_ALT_LOW | 44 | 42 | 19 | 9 | 0.6136 | 0.5138 | 0.5494 | +0.0642 | 0.0200 | +7.77% [-19.52%,+32.91%] | +1.95 | 25.05 | 0.24393 | 0.30736 | +0.06344 | 1.0 | None/None | 1.194 |
| player_points | FAM_HIGH | 19 | 16 | 16 | 5 | 0.3684 | 0.4907 | 0.5232 | -0.1547 | 0.0200 | -32.17% [-75.10%,+12.92%] | -3.32 | 10.32 | 0.25172 | 0.27231 | +0.02060 | n/a | None/None | 0.751 |
| player_rebounds | ALL | 268 | 255 | 67 | 9 | 0.4925 | 0.4922 | 0.5246 | -0.0321 | 0.0200 | -9.56% [-20.20%,+0.52%] | -13.96 | 145.96 | 0.24418 | 0.26039 | +0.01622 | 1.0 | -0.22305718361265078/-1.1418922316874731 | 1.001 |
| player_rebounds | FAM_MAIN | 255 | 255 | 67 | 9 | 0.4941 | 0.4938 | 0.5262 | -0.0321 | 0.0200 | -9.54% [-19.72%,+0.12%] | -13.28 | 139.28 | 0.24386 | 0.25819 | +0.01433 | 1.0 | -0.32717593068336476/-1.1418922316874731 | 1.001 |
| player_rebounds | FAM_ALT_HIGH | 11 | 11 | 10 | 6 | 0.4545 | 0.4489 | 0.4813 | -0.0268 | 0.0200 | -9.33% [-63.79%,+45.15%] | -0.51 | 5.51 | 0.25223 | 0.33682 | +0.08459 | n/a | None/None | 1.013 |
| player_rebounds | FAM_ALT_LOW | 2 | 2 | 2 | 2 | 0.5000 | 0.5235 | 0.5600 | -0.0600 | 0.0200 | -13.79% [-100.00%,+68.22%] | -0.16 | 1.16 | 0.23951 | 0.12049 | -0.11902 | n/a | None/None | 0.955 |
| player_rebounds | FAM_HIGH | 3 | 3 | 3 | 3 | 0.6667 | 0.4673 | 0.5000 | +0.1667 | 0.0200 | +28.20% [-100.00%,+101.54%] | +0.44 | 1.56 | 0.27593 | 0.56689 | +0.29096 | n/a | None/None | 1.427 |
| player_assists | ALL | 158 | 154 | 54 | 9 | 0.5063 | 0.4789 | 0.5100 | -0.0037 | 0.0200 | -4.47% [-18.25%,+9.81%] | -3.75 | 83.75 | 0.24864 | 0.31550 | +0.06686 | 1.0 | 0.46633835264952617/-0.7535354953947982 | 1.057 |
| player_assists | FAM_MAIN | 153 | 153 | 54 | 9 | 0.5033 | 0.4797 | 0.5107 | -0.0074 | 0.0200 | -5.16% [-19.33%,+9.78%] | -4.19 | 81.19 | 0.24888 | 0.31136 | +0.06249 | 1.0 | 0.7489691143743354/-0.8055252450236795 | 1.049 |
| player_assists | FAM_ALT_HIGH | 4 | 4 | 4 | 4 | 0.5000 | 0.4284 | 0.4617 | +0.0383 | 0.0200 | +3.81% [-100.00%,+107.51%] | +0.07 | 1.93 | 0.25531 | 0.38823 | +0.13292 | n/a | None/None | 1.167 |
| player_assists | FAM_HIGH | 24 | 24 | 22 | 7 | 0.5000 | 0.4848 | 0.5175 | -0.0175 | 0.0200 | -6.97% [-40.25%,+28.21%] | -0.90 | 12.90 | 0.26827 | 0.42161 | +0.15334 | 1.0 | None/None | 1.031 |
| player_assists | FAM_EXT | 3 | 3 | 3 | 2 | 0.6667 | 0.4856 | 0.5185 | +0.1481 | 0.0200 | +23.79% [-100.00%,+101.54%] | +0.38 | 1.62 | 0.25004 | 0.62241 | +0.37237 | n/a | None/None | 1.373 |
| ALL | ALL | 830 | 333 | 74 | 9 | 0.5060 | 0.4916 | 0.5242 | -0.0182 | 0.0200 | -7.01% [-12.92%,-1.25%] | -31.67 | 451.67 | 0.24717 | 0.28631 | +0.03913 | 1.0 | 0.3736510861727535/0.5219657110513567 | 1.029 |

### Price-matched placebos (same market/ask band, excluding candidate state)

| market | candidate | target n | target hit | target ROI | placebo n | placebo hit | placebo ROI | target dBrier | placebo dBrier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| player_points | nv_pace_eff_mismatch | 331 | 0.5468 | -0.45% | 327 | 0.3945 | -28.33% | +0.05992 | -0.00929 |
| player_points | nv_ft_ceiling | 229 | 0.5153 | -6.23% | 229 | 0.4716 | -14.18% | +0.04694 | +0.02799 |
| player_points | nv_orb_mismatch | 181 | 0.4862 | -11.62% | 178 | 0.5449 | -0.76% | +0.05156 | +0.05172 |
| player_points | nv_rest_days | 166 | 0.4940 | -10.09% | 166 | 0.5241 | -4.09% | +0.02685 | +0.03900 |
| player_points | nv_shot_geometry | 249 | 0.5261 | -4.18% | 248 | 0.4919 | -10.83% | +0.02365 | +0.07481 |
| player_rebounds | nv_pace_eff_mismatch | 209 | 0.5167 | -5.13% | 208 | 0.4663 | -14.39% | +0.02906 | -0.02363 |
| player_rebounds | nv_ft_ceiling | 145 | 0.5103 | -5.85% | 144 | 0.4722 | -12.69% | +0.02101 | -0.00449 |
| player_rebounds | nv_orb_mismatch | 132 | 0.4773 | -12.68% | 129 | 0.5039 | -7.26% | +0.03129 | +0.01908 |
| player_rebounds | nv_rest_days | 115 | 0.4609 | -14.90% | 115 | 0.5043 | -6.64% | +0.01397 | +0.03660 |
| player_rebounds | nv_shot_geometry | 143 | 0.4685 | -14.00% | 143 | 0.4965 | -9.04% | +0.00052 | +0.02917 |
| player_assists | nv_pace_eff_mismatch | 125 | 0.5040 | -4.88% | 125 | 0.4400 | -17.27% | +0.05702 | +0.07438 |
| player_assists | nv_ft_ceiling | 84 | 0.4881 | -7.80% | 84 | 0.4643 | -12.59% | +0.04351 | +0.08224 |
| player_assists | nv_orb_mismatch | 80 | 0.4625 | -12.46% | 80 | 0.6375 | +19.96% | +0.02800 | +0.11563 |
| player_assists | nv_rest_days | 82 | 0.5000 | -6.10% | 82 | 0.5122 | -3.99% | +0.04461 | +0.05087 |
| player_assists | nv_shot_geometry | 96 | 0.5000 | -6.50% | 96 | 0.4896 | -7.99% | +0.06269 | +0.02971 |

### Empirical skewness / exceedance vs market-implied tail (descriptive)

- `player_points`: {'status': 'DESCRIPTIVE_CROSS_BOOK_LINES_ONLY', 'ladder_fits': 69, 'empirical_mean': 13.15987460815047, 'empirical_sd': 7.3805740096248345, 'empirical_skew': 0.6431266402111463, 'market_implied_skew': 1.0094778776918802, 'market_implied_mean': 18.172328500503443, 'market_implied_sd': 11.635545931583389, 'empirical_P_gt_high': 0.18181818181818182, 'market_implied_P_gt_high': 0.3351362810172378, 'exceedance_ratio_high': 0.5425201391693846, 'empirical_P_gt_ext': 0.07210031347962383, 'market_implied_P_gt_ext': 0.22645243747740523, 'exceedance_ratio_ext': 0.3183905383523098}
- `player_rebounds`: {'status': 'DESCRIPTIVE_CROSS_BOOK_LINES_ONLY', 'ladder_fits': 13, 'empirical_mean': 4.67843137254902, 'empirical_sd': 2.9609427304717344, 'empirical_skew': 1.1107247007613954, 'market_implied_skew': 1.0654703071572555, 'market_implied_mean': 8.547499495590785, 'market_implied_sd': 5.368987799257692, 'empirical_P_gt_high': 0.06274509803921569, 'market_implied_P_gt_high': 0.31967915043585005, 'exceedance_ratio_high': 0.1962752276889785, 'empirical_P_gt_ext': 0.023529411764705882, 'market_implied_P_gt_ext': 0.21786467116789068, 'exceedance_ratio_ext': 0.10800012520879838}
- `player_assists`: {'status': 'INCONCLUSIVE_TOO_FEW_MULTI_LINE_PLAYER_MARKETS', 'ladder_fits': 4}

## 6. Feature discovery: walk-forward candidate tests (primary high rung per market)

| fold | market | candidate | n | dBrier vs M_FULL | dBrier gid CI | dLogLoss vs M_FULL | coef |
|---|---|---|---:|---:|---|---:|---:|
| F1 | player_points | nv_pace_eff_mismatch | 112034 | -2.5911890484088396e-09 | [-0.00000,+0.00000] | -1.7559953412584994e-05 | 0.020724240419914698 |
| F1 | player_points | nv_ft_ceiling | 112034 | 1.4125553137175183e-06 | [+0.00000,+0.00000] | 8.12021911068548e-06 | -0.0322938957156974 |
| F1 | player_points | nv_orb_mismatch | 112034 | -3.6756025458362644e-06 | [-0.00001,-0.00000] | -9.28060946782669e-06 | 0.01832514893876475 |
| F1 | player_points | nv_rest_days | 112034 | -3.0022058194199446e-07 | [-0.00000,-0.00000] | 1.686866596603475e-07 | -0.0405476116982466 |
| F1 | player_points | nv_shot_geometry | 112034 | -1.0157421947249812e-05 | [-0.00003,+0.00001] | -6.366219150004793e-05 | -0.22428071099351532 |
| F1 | player_rebounds | nv_pace_eff_mismatch | 112034 | 2.812020234253658e-05 | [+0.00001,+0.00004] | 4.6561747743718015e-05 | 0.18251092472304528 |
| F1 | player_rebounds | nv_ft_ceiling | 112034 | 1.9131763050401456e-06 | [-0.00000,+0.00001] | 7.314912169190361e-07 | -0.10347889135686235 |
| F1 | player_rebounds | nv_orb_mismatch | 112034 | -9.716434794378703e-07 | [-0.00000,+0.00000] | -7.905995034740748e-06 | 0.012807491015477287 |
| F1 | player_rebounds | nv_rest_days | 112034 | -2.349481497106666e-07 | [-0.00000,-0.00000] | -4.772584186720976e-07 | -0.007885856656207602 |
| F1 | player_rebounds | nv_shot_geometry | 112034 | -7.11172126849234e-06 | [-0.00002,+0.00000] | -5.814657003113626e-05 | 0.2332837531310717 |
| F1 | player_assists | nv_pace_eff_mismatch | 112034 | 1.5364488288230567e-06 | [-0.00001,+0.00001] | -3.064945184316326e-06 | 0.11647689378079402 |
| F1 | player_assists | nv_ft_ceiling | 112034 | 1.4825789732387052e-06 | [-0.00000,+0.00000] | 1.855202204002006e-06 | -0.056674739587649965 |
| F1 | player_assists | nv_orb_mismatch | 112034 | -4.0961024867988203e-07 | [-0.00000,+0.00000] | -1.9724758846804156e-06 | 0.021605730400468686 |
| F1 | player_assists | nv_rest_days | 112034 | 3.433202654773645e-07 | [+0.00000,+0.00000] | 9.672538029514462e-07 | -0.03147947181020651 |
| F1 | player_assists | nv_shot_geometry | 112034 | 7.311575522990515e-07 | [-0.00000,+0.00000] | 7.005186884275167e-06 | 0.0362932207160478 |
| F2 | player_points | nv_pace_eff_mismatch | 111399 | 5.367704150248881e-07 | [-0.00000,+0.00000] | 9.992084000760212e-06 | -0.04102903124138305 |
| F2 | player_points | nv_ft_ceiling | 111399 | -3.268764116129835e-06 | [-0.00000,-0.00000] | -8.211757989937748e-06 | 0.03027914386830326 |
| F2 | player_points | nv_orb_mismatch | 111399 | -1.4817472979876103e-05 | [-0.00002,-0.00001] | -5.7465477098226634e-05 | 0.03967752850952741 |
| F2 | player_points | nv_rest_days | 111399 | 4.716511452863418e-08 | [-0.00000,+0.00000] | 1.2455266723915094e-06 | -0.043329104176460145 |
| F2 | player_points | nv_shot_geometry | 111399 | -4.95153891775898e-06 | [-0.00002,+0.00001] | -1.2175295702795047e-05 | -0.16763008057091358 |
| F2 | player_rebounds | nv_pace_eff_mismatch | 111399 | 2.39784263763866e-06 | [-0.00000,+0.00001] | -1.717028912789423e-05 | 0.0657843561927693 |
| F2 | player_rebounds | nv_ft_ceiling | 111399 | -5.530367655512288e-07 | [-0.00000,-0.00000] | -8.339967979481059e-07 | -0.0019279108809709664 |
| F2 | player_rebounds | nv_orb_mismatch | 111399 | -2.1260367081709035e-06 | [-0.00001,+0.00001] | -2.418429012404027e-05 | 0.04348009826016491 |
| F2 | player_rebounds | nv_rest_days | 111399 | 1.9932110312553096e-07 | [+0.00000,+0.00000] | 1.400630535287383e-06 | -0.01802778164601474 |
| F2 | player_rebounds | nv_shot_geometry | 111399 | -1.8038468322225796e-05 | [-0.00003,-0.00001] | -7.5627417693362e-05 | 0.35429379879875855 |
| F2 | player_assists | nv_pace_eff_mismatch | 111399 | 6.072615826968601e-06 | [-0.00000,+0.00001] | 1.9949216041988452e-05 | 0.08195025050442332 |
| F2 | player_assists | nv_ft_ceiling | 111399 | 3.977319498101719e-06 | [-0.00000,+0.00001] | 2.6160079765617376e-06 | 0.19017430152990433 |
| F2 | player_assists | nv_orb_mismatch | 111399 | 3.658505366165836e-07 | [-0.00000,+0.00000] | 1.88578683366847e-06 | -0.008518602809705563 |
| F2 | player_assists | nv_rest_days | 111399 | 3.4453925974734183e-07 | [+0.00000,+0.00000] | 1.1176419135007032e-06 | -0.018506144075273543 |
| F2 | player_assists | nv_shot_geometry | 111399 | -3.56089604404444e-07 | [-0.00000,+0.00000] | -2.312920898434733e-05 | -0.05686723049647186 |
| F3 | player_points | nv_pace_eff_mismatch | 47095 | -1.7088812209028766e-05 | [-0.00003,-0.00001] | -6.548714511031608e-05 | 0.04271664186620976 |
| F3 | player_points | nv_ft_ceiling | 47095 | -6.064886619083878e-06 | [-0.00003,+0.00002] | -2.008030552621934e-05 | 0.3437474451942892 |
| F3 | player_points | nv_orb_mismatch | 47095 | -4.798673924739384e-06 | [-0.00001,-0.00000] | -1.0706128309466968e-05 | 0.019494341773682998 |
| F3 | player_points | nv_rest_days | 47095 | 1.4253191896311875e-06 | [+0.00000,+0.00000] | 3.3305015456659827e-06 | -0.039173012660486416 |
| F3 | player_points | nv_shot_geometry | 47095 | -8.678519392577508e-06 | [-0.00005,+0.00003] | -7.0242229255433e-05 | -0.22232486327943876 |
| F3 | player_rebounds | nv_pace_eff_mismatch | 47095 | -1.0655761298836113e-05 | [-0.00002,+0.00000] | -5.9871039760572625e-05 | 0.06510103186380982 |
| F3 | player_rebounds | nv_ft_ceiling | 47095 | -2.1716777603104198e-05 | [-0.00004,-0.00000] | -5.084594956216975e-05 | 0.38481931264351193 |
| F3 | player_rebounds | nv_orb_mismatch | 47095 | 8.491486173860485e-06 | [-0.00001,+0.00002] | -2.9467030599542707e-05 | 0.045466221894352725 |
| F3 | player_rebounds | nv_rest_days | 47095 | -2.533154786069004e-07 | [-0.00000,-0.00000] | -6.025138745247881e-07 | -0.02299431238123968 |
| F3 | player_rebounds | nv_shot_geometry | 47095 | 2.742801303461806e-05 | [+0.00001,+0.00005] | 5.85620870615545e-05 | 0.27612705365978907 |
| F3 | player_assists | nv_pace_eff_mismatch | 47095 | -1.7817550650075304e-05 | [-0.00003,-0.00000] | -5.5267645318644144e-06 | 0.0698819705168751 |
| F3 | player_assists | nv_ft_ceiling | 47095 | 1.2329273897103379e-05 | [-0.00000,+0.00002] | 3.9634384126245454e-05 | 0.24280553350976222 |
| F3 | player_assists | nv_orb_mismatch | 47095 | -2.589096659892519e-06 | [-0.00001,+0.00000] | 5.1502322340258515e-06 | 0.03082130002056248 |
| F3 | player_assists | nv_rest_days | 47095 | 3.590362857746165e-07 | [-0.00000,+0.00000] | 1.162638002226357e-06 | -0.021602046096311375 |
| F3 | player_assists | nv_shot_geometry | 47095 | 6.417611151460219e-07 | [-0.00001,+0.00001] | -5.2107201481183396e-06 | -0.09071304283998587 |

## 7. Verdict, gates and artifacts

- Verdict: **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False).
- Kalshi-mid OOS gate: INCONCLUSIVE / forward-shadow pending (>15 ET date gate not met; no NCAAB player-prop quotes locally).
- F1/F2 market comparison: INCONCLUSIVE (no local real-vig NCAAB player-prop prices; distribution-only tail calibration reported).
- F3 book-close gate: SECONDARY DESCRIPTIVE ONLY (<15 ET dates; book prices only; never deployable edge from book prices alone) (9 ET dates).
- Multiplicity ledger: {'n_tests': 204, 'n_BH_q_le_005': 80, 'n_Holm_q_le_005': 0}; significant distribution cells BH=80; positive ROI priced cells gate=0.
- Reason: Coverage insufficient for the dual-baseline gate: no local real-vig NCAAB player-prop prices exist for F1/F2 (2023-24/2024-25/2025-26) so B1_market_close cannot be evaluated there; Kalshi has no NCAAB player-prop series (0 NCAAB results.jsonl rows) and the Dec-2026 odds_api player-prop close window has only 9 ET dates (<15). Distribution-only walk-forward tail calibration and the Dec-2026 real-vig book-close secondary check are reported; no deployable edge from book prices alone; maker-ROI claim made=False.
- Artifacts: script `research/freebuff_runs/fbq831_rt_ncaab_high_alt_points_reb_ceiling_breakout_yes.py`, JSON `research/freebuff_runs/fbq831_rt_ncaab_high_alt_points_reb_ceiling_breakout_yes.json`, MD `research/freebuff_runs/fbq831_rt_ncaab_high_alt_points_reb_ceiling_breakout_yes.md`, preds `research/freebuff_runs/fbq831_rt_ncaab_high_alt_points_reb_ceiling_breakout_yes_preds.csv` (deleted=True; FBQ-667 hygiene: non-EDGE/non-DEPLOYABLE_FIX verdict (INCONCLUSIVE); raw *_preds.csv deleted, compact eval JSON/MD retained).
- Research only: no bets/RFQs/API calls/secrets; no SQLite writes; no git commit/push.
