# FBQ-440: Motivation/Seeding Cliffs + Sharp-vs-Soft Steam Velocity + Kalshi-vs-Consensus Divergence

**Verdict:** NO EDGE
**Verdict detail:** No candidate passed F1+F2 positive ROI with BH&Holm q<=0.05 and n>=100.
**Timestamp:** 2026-12-24T17:12:19.948221+00:00

## CoS-064 Guardrails
- G1: REAL-VIG ONLY. `translated_main_fair` (fair==ask) banned from ROI/EDGE. Prices use real-vig book implied probs (American odds vig-included: NBA `po`/`pu` from fs_nba_base; NHL/NFL close vig-included mean from odds_hist). Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`. DNP excluded (actual null/push excluded).
- G2: ET slate dates via `America/New_York` conversion from UTC commence_time/game_start_utc. No raw UTC `[:10]` slice for joins. Nov 28-29 excluded. F3 uses full available quote_time_log + results.jsonl Dec-2026 coverage (see counts).
- G3: No maker-ROI claim made. (Maker would require fill-conditional sim via `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet`; not invoked.)

## Data
- odds_hist: 683,382 prop rows (basketball_nba/icehockey_nhl/americanfootball_nfl).
- Steam feature rows: 181,424; with >=2 snapshots (actual steam observable): 181,424.
- NBA base rows (real-vig, DNP/push/Nov28-29 excluded): 73,141; steam-matched: 73,141.
- NHL matched rows: 0; NFL matched rows: 41,865.
- F3 real Kalshi: {'n_files': 466, 'n_rows_raw': 925266, 'n_rows_latest_per_ticker_side_day': 57595, 'n_dates': 19, 'dates': ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-22', '2026-12-23'], 'sports': {'NBA': 26817, 'NCAAB': 26536, 'NHL': 4242}, 'market_types': {'total': 13566, 'spread': 12118, 'prop_points': 11251, 'prop_rebounds': 7583, 'prop_threes': 7022, 'prop_assists': 5203, 'moneyline': 852}}
- F3 divergence join: {'matched': 0, 'total_props': 31059, 'match_rate': 0.0}

## Strongest Counterargument (lead)
STRONGEST COUNTERARGUMENT: (1) odds_hist has avg ~1.06 snapshots per event/player/line (max 4) so 'open->close steam' is mostly unobservable; most steam features are NaN/missing, making steam claims structurally underpowered. (2) Book prices are real-vig but still sportsbook consensus, not Kalshi executable; any positive ROI here is a BOOK-PRICE SIGNAL ONLY and may not transfer to Kalshi taker after Kalshi-specific slippage/selection. (3) Motivation/seeding features are coarse proxies (season progress/spread) not true clinch/elimination/injury state; they risk encoding schedule-strength confounds. (4) F3 Kalshi divergence join coverage is limited and Dec-2026 only (small N, regime-specific). (5) Multiple testing across many candidates/sports/folds inflates false positives; BH/Holm survivors (if any) still need out-of-sample confirmation.

## Candidate Results (real-vig book taker, game-cluster bootstrap B=2000)

| sport | fold | candidate | side | direction | n | n_games | roi | ci_lo | ci_hi | p_gt0 | bh_q | holm_p | mean_price | mean_fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | F1 | sharp_follow_seeding | OVER | combo_follow | 27 | 12 | 0.3652 | 0.0812 | 0.6455 | 0.0080 |  |  | 0.5226 | 0.0200 |
| NBA | F1 | steam_fade_under | OVER | fade_steam | 77 | 33 | 0.1031 | -0.0926 | 0.3321 | 0.1770 | 1.0000 | 1.0000 | 0.4980 | 0.0200 |
| NBA | F1 | longtravel_late_fade_over | UNDER | fatigue_fade | 187 | 9 | -0.0211 | -0.1345 | 0.0833 | 0.6500 | 1.0000 | 1.0000 | 0.5045 | 0.0200 |
| NBA | F1 | b2b_fade_over | UNDER | fatigue_fade | 2174 | 117 | -0.0548 | -0.0964 | -0.0127 | 0.9970 | 1.0000 | 1.0000 | 0.4983 | 0.0200 |
| NBA | F1 | b2b_follow_under | UNDER | fatigue_follow | 2174 | 117 | -0.0548 | -0.0971 | -0.0157 | 0.9970 | 1.0000 | 1.0000 | 0.4983 | 0.0200 |
| NBA | F1 | seeding_cliff_follow_over | OVER | motivation_follow | 409 | 15 | -0.0570 | -0.1382 | 0.0202 | 0.9130 | 1.0000 | 1.0000 | 0.4856 | 0.0200 |
| NBA | F1 | sharp_above_soft_fade | UNDER | fade_sharp | 1195 | 395 | -0.0832 | -0.1368 | -0.0272 | 0.9980 | 1.0000 | 1.0000 | 0.5331 | 0.0200 |
| NBA | F1 | tank_spot_fade_over | UNDER | motivation_fade | 1227 | 65 | -0.0842 | -0.1353 | -0.0319 | 0.9960 | 1.0000 | 1.0000 | 0.5077 | 0.0200 |
| NBA | F1 | sharp_below_soft_follow | UNDER | follow_sharp | 1538 | 398 | -0.0897 | -0.1359 | -0.0425 | 1.0000 | 1.0000 | 1.0000 | 0.5486 | 0.0200 |
| NBA | F1 | blowout_risk_fade_over | UNDER | motivation_fade | 4477 | 111 | -0.0908 | -0.1170 | -0.0620 | 1.0000 | 1.0000 | 1.0000 | 0.5087 | 0.0200 |
| NBA | F1 | steam_fade_over | UNDER | fade_steam | 70 | 29 | -0.0933 | -0.3027 | 0.1308 | 0.7920 | 1.0000 | 1.0000 | 0.5315 | 0.0200 |
| NBA | F1 | seeding_cliff_fade_under | UNDER | motivation_fade | 510 | 15 | -0.1000 | -0.1854 | -0.0178 | 0.9920 | 1.0000 | 1.0000 | 0.5268 | 0.0200 |
| NBA | F1 | steam_follow_over | OVER | follow_steam | 70 | 29 | -0.1015 | -0.3053 | 0.1186 | 0.8320 | 1.0000 | 1.0000 | 0.5365 | 0.0200 |
| NBA | F1 | sharp_below_soft_fade | OVER | fade_sharp | 1538 | 398 | -0.1056 | -0.1538 | -0.0578 | 1.0000 | 1.0000 | 1.0000 | 0.5194 | 0.0200 |
| NBA | F1 | sharp_above_soft_follow | OVER | follow_sharp | 1195 | 395 | -0.1110 | -0.1635 | -0.0554 | 1.0000 | 1.0000 | 1.0000 | 0.5344 | 0.0200 |
| NBA | F1 | high_dispersion_fade_over | UNDER | fade_dispersion | 723 | 338 | -0.1135 | -0.1874 | -0.0358 | 0.9960 | 1.0000 | 1.0000 | 0.4558 | 0.0200 |
| NBA | F1 | steam_follow_nontank | OVER | combo_follow | 63 | 27 | -0.1352 | -0.3719 | 0.0888 | 0.8750 | 1.0000 | 1.0000 | 0.5306 | 0.0200 |
| NBA | F1 | high_dispersion_fade_under | OVER | fade_dispersion | 1191 | 386 | -0.1604 | -0.2184 | -0.0966 | 1.0000 | 1.0000 | 1.0000 | 0.4500 | 0.0200 |
| NBA | F1 | tank_spot_follow_over | OVER | motivation_follow | 533 | 65 | -0.2157 | -0.3079 | -0.1194 | 1.0000 | 1.0000 | 1.0000 | 0.4512 | 0.0200 |
| NBA | F1 | steam_follow_under | UNDER | follow_steam | 77 | 33 | -0.2734 | -0.4809 | -0.0992 | 0.9990 | 1.0000 | 1.0000 | 0.5698 | 0.0200 |
| NBA | F2 | longtravel_late_fade_over | UNDER | fatigue_fade | 105 | 7 | 0.0847 | -0.1008 | 0.2239 | 0.1430 | 1.0000 | 1.0000 | 0.5156 | 0.0200 |
| NBA | F2 | steam_follow_under | UNDER | follow_steam | 123 | 42 | 0.0812 | -0.0824 | 0.2323 | 0.1490 | 1.0000 | 1.0000 | 0.5590 | 0.0200 |
| NBA | F2 | steam_follow_nontank | OVER | combo_follow | 118 | 37 | 0.0336 | -0.1192 | 0.1703 | 0.3500 | 1.0000 | 1.0000 | 0.5457 | 0.0200 |
| NBA | F2 | steam_follow_over | OVER | follow_steam | 131 | 39 | -0.0019 | -0.1336 | 0.1482 | 0.5120 | 1.0000 | 1.0000 | 0.5460 | 0.0200 |
| NBA | F2 | sharp_above_soft_fade | UNDER | fade_sharp | 694 | 333 | -0.0263 | -0.0914 | 0.0336 | 0.7970 | 1.0000 | 1.0000 | 0.5483 | 0.0200 |
| NBA | F2 | tank_spot_fade_over | UNDER | motivation_fade | 975 | 62 | -0.0299 | -0.0981 | 0.0391 | 0.7990 | 1.0000 | 1.0000 | 0.5097 | 0.0200 |
| NBA | F2 | sharp_below_soft_follow | UNDER | follow_sharp | 961 | 349 | -0.0439 | -0.1020 | 0.0123 | 0.9340 | 1.0000 | 1.0000 | 0.5568 | 0.0200 |
| NBA | F2 | b2b_fade_over | UNDER | fatigue_fade | 2003 | 111 | -0.0465 | -0.0932 | 0.0013 | 0.9720 | 1.0000 | 1.0000 | 0.4973 | 0.0200 |
| NBA | F2 | b2b_follow_under | UNDER | fatigue_follow | 2003 | 111 | -0.0465 | -0.0943 | -0.0036 | 0.9810 | 1.0000 | 1.0000 | 0.4973 | 0.0200 |
| NBA | F2 | seeding_cliff_fade_under | UNDER | motivation_fade | 499 | 16 | -0.0874 | -0.1824 | 0.0104 | 0.9590 | 1.0000 | 1.0000 | 0.5290 | 0.0200 |
| NBA | F2 | blowout_risk_fade_over | UNDER | motivation_fade | 4033 | 109 | -0.0910 | -0.1178 | -0.0621 | 1.0000 | 1.0000 | 1.0000 | 0.5098 | 0.0200 |
| NBA | F2 | high_dispersion_fade_over | UNDER | fade_dispersion | 546 | 304 | -0.1168 | -0.2002 | -0.0318 | 0.9970 | 1.0000 | 1.0000 | 0.4590 | 0.0200 |
| NBA | F2 | seeding_cliff_follow_over | OVER | motivation_follow | 374 | 16 | -0.1319 | -0.2517 | -0.0156 | 0.9890 | 1.0000 | 1.0000 | 0.4943 | 0.0200 |
| NBA | F2 | high_dispersion_fade_under | OVER | fade_dispersion | 1257 | 396 | -0.1434 | -0.2015 | -0.0885 | 1.0000 | 1.0000 | 1.0000 | 0.4453 | 0.0200 |
| NBA | F2 | sharp_below_soft_fade | OVER | fade_sharp | 961 | 349 | -0.1558 | -0.2163 | -0.0950 | 1.0000 | 1.0000 | 1.0000 | 0.5113 | 0.0200 |
| NBA | F2 | sharp_above_soft_follow | OVER | follow_sharp | 694 | 333 | -0.1725 | -0.2343 | -0.1043 | 1.0000 | 1.0000 | 1.0000 | 0.5198 | 0.0200 |
| NBA | F2 | steam_fade_over | UNDER | fade_steam | 131 | 39 | -0.1972 | -0.3448 | -0.0408 | 0.9920 | 1.0000 | 1.0000 | 0.5220 | 0.0200 |
| NBA | F2 | sharp_follow_seeding | OVER | combo_follow | 19 | 10 | -0.2200 | -0.6746 | 0.3559 | 0.7750 |  |  | 0.5198 | 0.0200 |
| NBA | F2 | tank_spot_follow_over | OVER | motivation_follow | 409 | 61 | -0.2375 | -0.3492 | -0.1348 | 1.0000 | 1.0000 | 1.0000 | 0.4514 | 0.0200 |
| NBA | F2 | steam_fade_under | OVER | fade_steam | 123 | 42 | -0.2925 | -0.4674 | -0.1206 | 1.0000 | 1.0000 | 1.0000 | 0.5086 | 0.0200 |
| NFL | F1 | sharp_below_soft_follow | UNDER | follow_sharp | 173 | 110 | 0.0048 | -0.1389 | 0.1475 | 0.4900 | 1.0000 | 1.0000 | 0.5495 | 0.0200 |
| NFL | F1 | steam_follow_under | UNDER | follow_steam | 106 | 49 | 0.0013 | -0.1678 | 0.1530 | 0.5100 | 1.0000 | 1.0000 | 0.5736 | 0.0200 |
| NFL | F1 | very_late_fade_over | UNDER | motivation_fade | 1662 | 36 | -0.0081 | -0.1056 | 0.0855 | 0.5760 | 1.0000 | 1.0000 | 0.5223 | 0.0200 |
| NFL | F1 | sharp_above_soft_fade | UNDER | fade_sharp | 368 | 155 | -0.0357 | -0.1267 | 0.0535 | 0.7640 | 1.0000 | 1.0000 | 0.5267 | 0.0200 |
| NFL | F1 | late_season_fade_over | UNDER | motivation_fade | 3652 | 69 | -0.0460 | -0.1123 | 0.0126 | 0.9430 | 1.0000 | 1.0000 | 0.5222 | 0.0200 |
| NFL | F1 | steam_fade_over | UNDER | fade_steam | 155 | 42 | -0.0696 | -0.2607 | 0.1322 | 0.7310 | 1.0000 | 1.0000 | 0.5278 | 0.0200 |
| NFL | F1 | steam_follow_nontank_nhl | OVER | combo_follow | 130 | 34 | -0.0959 | -0.2796 | 0.0971 | 0.8500 | 1.0000 | 1.0000 | 0.5501 | 0.0200 |
| NFL | F1 | high_dispersion_fade_over | UNDER | fade_dispersion | 197 | 132 | -0.1165 | -0.2601 | 0.0321 | 0.9500 | 1.0000 | 1.0000 | 0.4569 | 0.0200 |
| NFL | F1 | steam_follow_over | OVER | follow_steam | 155 | 42 | -0.1427 | -0.3399 | 0.0466 | 0.9330 | 1.0000 | 1.0000 | 0.5520 | 0.0200 |
| NFL | F1 | high_dispersion_fade_under | OVER | fade_dispersion | 326 | 153 | -0.1546 | -0.2679 | -0.0378 | 0.9980 | 1.0000 | 1.0000 | 0.4481 | 0.0200 |
| NFL | F1 | sharp_above_soft_follow | OVER | follow_sharp | 368 | 155 | -0.1555 | -0.2505 | -0.0610 | 1.0000 | 1.0000 | 1.0000 | 0.5399 | 0.0200 |
| NFL | F1 | steam_fade_under | OVER | fade_steam | 106 | 49 | -0.1897 | -0.3791 | 0.0316 | 0.9550 | 1.0000 | 1.0000 | 0.4806 | 0.0200 |
| NFL | F1 | late_season_follow_over | OVER | motivation_follow | 390 | 67 | -0.1912 | -0.2984 | -0.0801 | 0.9990 | 1.0000 | 1.0000 | 0.4302 | 0.0199 |
| NFL | F1 | sharp_below_soft_fade | OVER | fade_sharp | 173 | 110 | -0.2001 | -0.3487 | -0.0469 | 0.9920 | 1.0000 | 1.0000 | 0.5148 | 0.0200 |

## F3 Real Kalshi Taker Baseline (Dec-2026, real asks)

- NBA prop_assists: n=5203 games=104 ROI=-0.0452 CI95=[-0.0461,-0.0442] p(gt0)=1.0
- NBA prop_points: n=7009 games=104 ROI=-0.0466 CI95=[-0.0474,-0.0458] p(gt0)=1.0
- NBA prop_rebounds: n=7583 games=104 ROI=-0.0471 CI95=[-0.0481,-0.0460] p(gt0)=1.0
- NBA prop_threes: n=7022 games=104 ROI=-0.0472 CI95=[-0.0481,-0.0465] p(gt0)=1.0
- NCAAB moneyline: n=852 games=426 ROI=-0.0391 CI95=[-0.0401,-0.0381] p(gt0)=1.0
- NCAAB spread: n=12118 games=721 ROI=-0.0436 CI95=[-0.0448,-0.0424] p(gt0)=1.0
- NCAAB total: n=13566 games=712 ROI=-0.0484 CI95=[-0.0496,-0.0474] p(gt0)=1.0
- NHL prop_points: n=4242 games=99 ROI=-0.0458 CI95=[-0.0472,-0.0446] p(gt0)=1.0
- ALL ALL: n=57595 games=932 ROI=-0.0462 CI95=[-0.0467,-0.0458] p(gt0)=1.0

## F3 Kalshi-vs-Book Divergence (both directions)

- {'name': 'f3_follow_kalshi_yes_cheap', 'desc': 'Kalshi YES ask >3pp cheaper than book devig over => follow Kalshi YES', 'n': 0}
- {'name': 'f3_fade_kalshi_yes_expensive', 'desc': 'Kalshi YES ask >3pp more expensive than book devig over => fade Kalshi (bet NO)', 'n': 0}
- {'name': 'f3_follow_kalshi_no_cheap', 'desc': 'Kalshi NO ask cheaper than book-implied NO => follow Kalshi NO', 'n': 0}
- {'name': 'f3_fade_kalshi_no_expensive', 'desc': 'Kalshi NO ask expensive vs book => fade Kalshi NO (bet YES)', 'n': 0}

## Survivors / Gate
- Survivors (F1+F2 ROI>0, BH<=0.05, Holm<=0.05, n>=100 each): []
- Verdict: **NO EDGE**. No candidate passed F1+F2 positive ROI with BH&Holm q<=0.05 and n>=100.

## Confidence
LOW-MODERATE. Structural data limitation (sparse odds_hist snapshots) prevents strong steam conclusions; motivation proxies are coarse; F3 is short-window.
