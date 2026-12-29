# NCAAB leg-selection grid RESULTS

Generated 2026-12-28T07:22:51.660920-08:00 (PT). Script: `research/ncaab/leg_grid/ncaab_leg_grid.py --refresh`. Paper only. No cell is promoted here.

**Cells tried: 592 (cell x dataset); 380 had n>0; 379 of them have a bootstrap p and form the multiple-comparison family.** Bonferroni threshold p<0.00013; Benjamini-Hochberg q<0.10 used for the label. Expect ~19 false "significant" cells at 5% by chance alone.

Strategy Lab files `research/strategy_lab/leg_selection_grid.py` and `LEG_SELECTION_LEADERBOARD.md` did NOT exist when this was written; cell definitions and the n_days>=14 / TOO SHORT rule follow the relayed request and EXPERIMENT_LOG IDEA-56, the promotion rule was NOT applied (report only).

## Datasets

| dataset | legs | games | n_days | dates (PT) | note |
|---|---|---|---|---|---|
| FWD | 38412 | 971 | 23 | 2026-12-01..2026-12-23 | own capture, last quote before tip, real yes ask and no ask (no_ask = 1 - yes_bid on every row) |
| LIVE | 37269 | 1187 | 27 | 2026-11-01..2026-11-27 | candles tier=live horizon=last, Nov 1-27; GAME/SPREAD/TOTAL only; NO ask = 1 - yes_bid |
| BARRED | 602 | 20 | 1 | 2026-11-28..2026-11-28 | Nov 28+ from the same file; barred from the main score, shown separately |
| HIST | 11861 | 4983 | 143 | 2025-11-03..2026-04-04 | 2025-26 retrospective candles; supplementary, not forward evidence |

## Headline counts (label by dataset, cells with data)

| dataset | cells with data | TOO SHORT | NEGATIVE | NULL | POSITIVE-CANDIDATE | BH q<0.10 | Bonferroni p<0.05 |
|---|---|---|---|---|---|---|---|
| FWD | 148 | 17 | 67 | 64 | 0 | 61 | 13 |
| LIVE | 78 | 2 | 52 | 24 | 0 | 47 | 20 |
| BARRED | 78 | 78 | 0 | 0 | 0 | 15 | 11 |
| HIST | 76 | 2 | 63 | 11 | 0 | 60 | 40 |

Caveats: GAME legs come in mirror pairs (both teams of one game), SPREAD/TOTAL ladders put many correlated rungs in one game, so n legs overstates information; CIs cluster on game_id. FWD (our capture) is 2 Pacific dates, so every FWD cell is TOO SHORT. LIVE/HIST carry candle quotes (last candle before tip), not our own capture. pace/def features need >=4 prior finals per team, so those cells skew to later dates (early/late split is lopsided there). Everything is paper only.

## NOT AVAILABLE for NCAAB

- **best_threshold_per_player**: no player-prop Kalshi NCAAB markets are listed/captured; team-level analog scored above
- **by_minutes_role**: needs player-level Kalshi legs; data/cbb/participation.parquet has minutes but no NCAAB player market exists to price
- **second_half_lines**: Kalshi lists no 2H series (capture covers KXNCAAMB 1H, 1HSPREAD, 1HTOTAL only)
- **YES/NO mix as parlay**: no ticket/payout structure for NCAAB here; pooled single-leg mix scored instead (not a combo return)

Missing real NO bid legs: 0 (any NO/mix cell drops them and reports n_missing_bid in cells.csv; nothing is approximated). Legs with yes ask or no ask outside 0.01-0.99 are not scorable for that side and are excluded.

Columns: cell | dataset | n legs | n games | n_days | hit vs mean ask | fee-adj r (cents per $1 contract = $ per 100 contracts) | 90% game-clustered CI | early / late r (n) split at dataset median date | label

## moneyline

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| base|GAME|YES | FWD | 1810 | 971 | 23 | 46.4% vs 47.1% | -1.83 | [-1.9, -1.8] | -1.8 (843) / -1.9 (967) | NEGATIVE (CI<0) |
| base|GAME|NO | FWD | 1812 | 971 | 23 | 46.4% vs 47.1% | -1.74 | [-1.8, -1.7] | -1.6 (843) / -1.8 (969) | NEGATIVE (CI<0) |
| base|GAME|YES | LIVE | 2218 | 1185 | 27 | 46.6% vs 47.2% | -1.56 | [-1.6, -1.5] | -1.4 (1011) / -1.7 (1207) | NEGATIVE (CI<0) |
| base|GAME|NO | LIVE | 2219 | 1185 | 27 | 46.6% vs 47.1% | -1.51 | [-1.6, -1.4] | -1.3 (1012) / -1.7 (1207) | NEGATIVE (CI<0) |
| base|GAME|YES | BARRED | 39 | 20 | 1 | 48.7% vs 49.2% | -1.61 | [-1.8, -1.4] | +nan (0) / -1.6 (39) | TOO SHORT (n_days<14; cannot promote) |
| base|GAME|NO | BARRED | 39 | 20 | 1 | 48.7% vs 49.3% | -1.66 | [-1.9, -1.4] | +nan (0) / -1.7 (39) | TOO SHORT (n_days<14; cannot promote) |
| base|GAME|YES | HIST | 9704 | 4970 | 143 | 48.7% vs 49.6% | -2.03 | [-2.1, -2.0] | -2.0 (4382) / -2.1 (5322) | NEGATIVE (CI<0) |
| base|GAME|NO | HIST | 9739 | 4970 | 143 | 48.9% vs 49.4% | -1.68 | [-1.7, -1.7] | -1.6 (4418) / -1.8 (5321) | NEGATIVE (CI<0) |

## alt_spread

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| base|SPREAD|YES | FWD | 11688 | 874 | 21 | 29.7% vs 30.7% | -1.98 | [-3.0, -0.9] | -2.0 (5907) / -2.0 (5781) | NEGATIVE (CI<0) |
| base|SPREAD|NO | FWD | 10868 | 874 | 21 | 67.4% vs 69.2% | -2.77 | [-3.9, -1.7] | -2.5 (5256) / -3.0 (5612) | NEGATIVE (CI<0) |
| base|SPREAD|YES | LIVE | 15690 | 1146 | 27 | 29.9% vs 32.3% | -3.37 | [-4.3, -2.4] | -4.0 (7304) / -2.8 (8386) | NEGATIVE (CI<0) |
| base|SPREAD|NO | LIVE | 14551 | 1146 | 27 | 67.6% vs 68.7% | -2.07 | [-3.1, -1.0] | -2.7 (7007) / -1.5 (7544) | NEGATIVE (CI<0) |
| base|SPREAD|YES | BARRED | 254 | 20 | 1 | 26.4% vs 28.5% | -3.04 | [-9.8, +4.1] | +nan (0) / -3.0 (254) | TOO SHORT (n_days<14; cannot promote) |
| base|SPREAD|NO | BARRED | 219 | 20 | 1 | 69.4% vs 69.9% | -1.47 | [-9.5, +6.3] | +nan (0) / -1.5 (219) | TOO SHORT (n_days<14; cannot promote) |
| base|SPREAD|YES | HIST | 957 | 957 | 45 | 38.9% vs 55.7% | -18.05 | [-20.6, -15.5] | -18.1 (957) / +nan (0) | NEGATIVE (CI<0) |
| base|SPREAD|NO | HIST | 956 | 956 | 45 | 61.1% vs 70.3% | -10.26 | [-12.6, -7.8] | -10.3 (956) / +nan (0) | NEGATIVE (CI<0) |

## game_total

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| base|TOTAL|YES | FWD | 14544 | 887 | 21 | 48.5% vs 50.7% | -3.33 | [-5.0, -1.7] | -4.9 (7306) / -1.7 (7238) | NEGATIVE (CI<0) |
| base|TOTAL|NO | FWD | 14550 | 887 | 21 | 51.2% vs 52.4% | -2.29 | [-3.9, -0.7] | -0.2 (7302) / -4.4 (7248) | NEGATIVE (CI<0) |
| base|TOTAL|YES | LIVE | 19105 | 1146 | 27 | 48.9% vs 51.3% | -3.51 | [-5.0, -2.0] | -6.0 (8837) / -1.3 (10268) | NEGATIVE (CI<0) |
| base|TOTAL|NO | LIVE | 19077 | 1146 | 27 | 50.7% vs 51.8% | -2.26 | [-3.7, -0.8] | -1.2 (8844) / -3.2 (10233) | NEGATIVE (CI<0) |
| base|TOTAL|YES | BARRED | 308 | 19 | 1 | 55.2% vs 49.3% | +4.84 | [-6.2, +16.2] | +nan (0) / +4.8 (308) | TOO SHORT (n_days<14; cannot promote) |
| base|TOTAL|NO | BARRED | 308 | 19 | 1 | 44.8% vs 53.1% | -9.44 | [-20.8, +1.3] | +nan (0) / -9.4 (308) | TOO SHORT (n_days<14; cannot promote) |
| base|TOTAL|YES | HIST | 956 | 956 | 45 | 48.2% vs 63.8% | -16.81 | [-19.3, -14.2] | -16.8 (956) / +nan (0) | NEGATIVE (CI<0) |
| base|TOTAL|NO | HIST | 956 | 956 | 45 | 51.8% vs 63.9% | -13.34 | [-16.0, -10.8] | -13.3 (956) / +nan (0) | NEGATIVE (CI<0) |

## team_total

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| base|TEAMTOTAL|YES | FWD | 2657 | 91 | 14 | 50.2% vs 55.1% | -5.89 | [-9.3, -2.6] | -6.8 (1777) / -4.1 (880) | NEGATIVE (CI<0) [thin: n_games<100] |
| base|TEAMTOTAL|NO | FWD | 2608 | 90 | 14 | 46.8% vs 47.8% | -2.13 | [-5.4, +1.3] | -0.8 (1708) / -4.7 (900) | NULL (CI includes 0) [thin: n_games<100] |

## first_half

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| base|1H|YES | FWD | 1350 | 451 | 23 | 33.2% vs 34.5% | -2.09 | [-2.4, -1.8] | -1.4 (549) / -2.6 (801) | NEGATIVE (CI<0) |
| base|1H|NO | FWD | 1254 | 451 | 23 | 64.0% vs 66.0% | -2.81 | [-3.1, -2.5] | -2.1 (488) / -3.3 (766) | NEGATIVE (CI<0) |
| base|1HSPREAD|YES | FWD | 3003 | 231 | 19 | 22.5% vs 25.0% | -3.47 | [-5.2, -1.7] | -4.1 (1235) / -3.0 (1768) | NEGATIVE (CI<0) |
| base|1HSPREAD|NO | FWD | 2657 | 231 | 19 | 75.1% vs 76.5% | -2.29 | [-4.2, -0.4] | -1.7 (939) / -2.6 (1718) | NEGATIVE (CI<0) |
| base|1HTOTAL|YES | FWD | 2987 | 231 | 19 | 49.1% vs 53.6% | -5.59 | [-8.6, -2.6] | -6.4 (1226) / -5.1 (1761) | NEGATIVE (CI<0) |
| base|1HTOTAL|NO | FWD | 2944 | 230 | 19 | 49.9% vs 49.6% | -0.80 | [-3.8, +2.3] | +0.5 (1176) / -1.6 (1768) | NULL (CI includes 0) |

## no_high_alt

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| NO_high_alt|SPREAD|yesask 0.15-0.35 | FWD | 2632 | 850 | 21 | 77.9% vs 78.1% | -1.34 | [-3.0, +0.2] | -0.3 (1319) / -2.4 (1313) | NULL (CI includes 0) |
| NO_high_alt|SPREAD|yesask<0.15 | FWD | 3894 | 841 | 21 | 93.7% vs 95.3% | -1.85 | [-2.7, -1.0] | -1.6 (1826) / -2.0 (2068) | NEGATIVE (CI<0) |
| NO_high_alt|TOTAL|yesask 0.15-0.35 | FWD | 3087 | 869 | 21 | 78.1% vs 79.0% | -2.06 | [-4.1, -0.0] | +1.4 (1529) / -5.4 (1558) | NEGATIVE (CI<0) |
| NO_high_alt|TOTAL|yesask<0.15 | FWD | 2111 | 806 | 21 | 92.2% vs 93.1% | -1.34 | [-3.1, +0.3] | -0.5 (1121) / -2.3 (990) | NULL (CI includes 0) |
| NO_high_alt|TEAMTOTAL|yesask 0.15-0.35 | FWD | 450 | 89 | 14 | 82.0% vs 81.5% | -0.48 | [-4.3, +3.4] | -0.3 (285) / -0.9 (165) | NULL (CI includes 0) [thin: n_games<100] |
| NO_high_alt|TEAMTOTAL|yesask<0.15 | FWD | 332 | 79 | 14 | 95.2% vs 95.9% | -0.96 | [-4.0, +1.6] | -2.7 (214) / +2.1 (118) | NULL (CI includes 0) [thin: n_games<100] |
| NO_high_alt|1HSPREAD|yesask 0.15-0.35 | FWD | 793 | 228 | 19 | 78.8% vs 80.0% | -2.27 | [-5.0, +0.6] | -0.1 (341) / -3.9 (452) | NULL (CI includes 0) |
| NO_high_alt|1HSPREAD|yesask<0.15 | FWD | 1078 | 229 | 19 | 95.5% vs 96.2% | -0.99 | [-2.2, +0.2] | -0.9 (321) / -1.0 (757) | NULL (CI includes 0) |
| NO_high_alt|1HTOTAL|yesask 0.15-0.35 | FWD | 579 | 226 | 19 | 79.1% vs 78.9% | -0.90 | [-5.0, +3.1] | +2.1 (244) / -3.1 (335) | NULL (CI includes 0) |
| NO_high_alt|1HTOTAL|yesask<0.15 | FWD | 382 | 209 | 19 | 92.1% vs 95.0% | -3.18 | [-6.1, -0.2] | -0.5 (141) / -4.8 (241) | NEGATIVE (CI<0) |
| NO_high_alt|SPREAD|yesask 0.15-0.35 | LIVE | 3759 | 1144 | 27 | 78.1% vs 79.4% | -2.41 | [-3.7, -1.0] | -2.2 (1775) / -2.6 (1984) | NEGATIVE (CI<0) |
| NO_high_alt|SPREAD|yesask<0.15 | LIVE | 4827 | 1110 | 27 | 93.5% vs 95.8% | -2.55 | [-3.4, -1.7] | -1.3 (2096) / -3.5 (2731) | NEGATIVE (CI<0) |
| NO_high_alt|TOTAL|yesask 0.15-0.35 | LIVE | 4360 | 1143 | 27 | 78.4% vs 79.7% | -2.40 | [-4.3, -0.6] | -1.6 (2133) / -3.1 (2227) | NEGATIVE (CI<0) |
| NO_high_alt|TOTAL|yesask<0.15 | LIVE | 2351 | 1025 | 27 | 91.5% vs 93.0% | -1.98 | [-3.5, -0.7] | -1.5 (856) / -2.3 (1495) | NEGATIVE (CI<0) |
| NO_high_alt|SPREAD|yesask 0.15-0.35 | BARRED | 58 | 20 | 1 | 77.6% vs 77.4% | -1.00 | [-12.4, +9.8] | +nan (0) / -1.0 (58) | TOO SHORT (n_days<14; cannot promote) |
| NO_high_alt|SPREAD|yesask<0.15 | BARRED | 80 | 20 | 1 | 91.2% vs 95.1% | -4.17 | [-11.8, +2.1] | +nan (0) / -4.2 (80) | TOO SHORT (n_days<14; cannot promote) |
| NO_high_alt|TOTAL|yesask 0.15-0.35 | BARRED | 70 | 19 | 1 | 68.6% vs 77.7% | -10.31 | [-27.4, +3.8] | +nan (0) / -10.3 (70) | TOO SHORT (n_days<14; cannot promote) |
| NO_high_alt|TOTAL|yesask<0.15 | BARRED | 54 | 19 | 1 | 81.5% vs 93.9% | -12.84 | [-28.9, -0.2] | +nan (0) / -12.8 (54) | TOO SHORT (n_days<14; cannot promote) |
| NO_high_alt|SPREAD|yesask 0.15-0.35 | HIST | 230 | 230 | 41 | 82.2% vs 85.3% | -3.95 | [-8.1, +0.1] | -3.9 (230) / +nan (0) | NULL (CI includes 0) |
| NO_high_alt|SPREAD|yesask<0.15 | HIST | 23 | 23 | 10 | 87.0% vs 95.3% | -8.70 | [-21.8, +0.7] | -8.7 (23) / +nan (0) | TOO SHORT (n_days<14; cannot promote) |
| NO_high_alt|TOTAL|yesask 0.15-0.35 | HIST | 123 | 123 | 36 | 78.0% vs 80.4% | -3.42 | [-9.4, +2.4] | -3.4 (123) / +nan (0) | NULL (CI includes 0) |
| NO_high_alt|TOTAL|yesask<0.15 | HIST | 1 | 1 | 1 | 100.0% vs 97.0% | +2.80 | n/a | +2.8 (1) / +nan (0) | TOO SHORT (n_days<14; cannot promote) |

## flip_coinflip

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| flip_NO_next_higher_rung|SPREAD | FWD | 818 | 767 | 21 | 63.7% vs 62.6% | -0.50 | [-3.2, +2.2] | +0.8 (414) / -1.8 (404) | NULL (CI includes 0) |
| flip_control_YES_coinflip_rung|SPREAD | FWD | 824 | 773 | 21 | 47.9% vs 49.6% | -3.38 | [-6.1, -0.7] | -5.2 (415) / -1.5 (409) | NEGATIVE (CI<0) |
| flip_NO_next_higher_rung|TOTAL | FWD | 867 | 867 | 21 | 58.9% vs 59.3% | -2.02 | [-4.7, +0.7] | +2.4 (430) / -6.4 (437) | NULL (CI includes 0) |
| flip_control_YES_coinflip_rung|TOTAL | FWD | 872 | 872 | 21 | 47.7% vs 49.7% | -3.77 | [-6.5, -0.9] | -6.5 (430) / -1.1 (442) | NEGATIVE (CI<0) |
| flip_NO_next_higher_rung|TEAMTOTAL | FWD | 177 | 90 | 14 | 61.0% vs 60.7% | -1.30 | [-8.2, +5.4] | +1.1 (118) / -6.1 (59) | NULL (CI includes 0) [thin: n_games<100] |
| flip_control_YES_coinflip_rung|TEAMTOTAL | FWD | 179 | 90 | 14 | 47.5% vs 50.0% | -4.31 | [-11.1, +2.3] | -4.9 (120) / -3.0 (59) | NULL (CI includes 0) [thin: n_games<100] |
| flip_NO_next_higher_rung|1HSPREAD | FWD | 190 | 184 | 19 | 63.2% vs 66.1% | -4.46 | [-9.9, +1.4] | -3.1 (71) / -5.3 (119) | NULL (CI includes 0) |
| flip_control_YES_coinflip_rung|1HSPREAD | FWD | 192 | 186 | 19 | 50.0% vs 50.2% | -1.94 | [-8.0, +4.1] | +2.6 (71) / -4.6 (121) | NULL (CI includes 0) |
| flip_NO_next_higher_rung|1HTOTAL | FWD | 223 | 223 | 19 | 63.7% vs 61.3% | +0.72 | [-4.5, +5.7] | +3.1 (93) / -1.0 (130) | NULL (CI includes 0) |
| flip_control_YES_coinflip_rung|1HTOTAL | FWD | 224 | 224 | 19 | 43.3% vs 50.0% | -8.40 | [-13.6, -3.0] | -10.8 (93) / -6.7 (131) | NEGATIVE (CI<0) |
| flip_NO_next_higher_rung|SPREAD | LIVE | 1067 | 1012 | 27 | 63.7% vs 62.2% | -0.13 | [-2.5, +2.3] | -1.0 (488) / +0.6 (579) | NULL (CI includes 0) |
| flip_control_YES_coinflip_rung|SPREAD | LIVE | 1069 | 1013 | 27 | 45.9% vs 49.8% | -5.56 | [-8.0, -3.2] | -4.5 (488) / -6.5 (581) | NEGATIVE (CI<0) |
| flip_NO_next_higher_rung|TOTAL | LIVE | 1131 | 1131 | 27 | 58.7% vs 58.1% | -1.05 | [-3.5, +1.4] | +0.1 (527) / -2.1 (604) | NULL (CI includes 0) |
| flip_control_YES_coinflip_rung|TOTAL | LIVE | 1132 | 1132 | 27 | 48.7% vs 50.0% | -3.05 | [-5.5, -0.6] | -5.9 (527) / -0.6 (605) | NEGATIVE (CI<0) |
| flip_NO_next_higher_rung|SPREAD | BARRED | 15 | 15 | 1 | 66.7% vs 63.1% | +1.98 | [-17.9, +21.3] | +nan (0) / +2.0 (15) | TOO SHORT (n_days<14; cannot promote) |
| flip_control_YES_coinflip_rung|SPREAD | BARRED | 15 | 15 | 1 | 53.3% vs 48.9% | +2.72 | [-17.1, +22.9] | +nan (0) / +2.7 (15) | TOO SHORT (n_days<14; cannot promote) |
| flip_NO_next_higher_rung|TOTAL | BARRED | 18 | 18 | 1 | 50.0% vs 58.3% | -10.03 | [-27.9, +8.2] | +nan (0) / -10.0 (18) | TOO SHORT (n_days<14; cannot promote) |
| flip_control_YES_coinflip_rung|TOTAL | BARRED | 18 | 18 | 1 | 55.6% vs 50.4% | +3.42 | [-17.5, +20.5] | +nan (0) / +3.4 (18) | TOO SHORT (n_days<14; cannot promote) |
| flip_control_YES_coinflip_rung|SPREAD | HIST | 177 | 177 | 37 | 29.4% vs 49.9% | -22.23 | [-27.9, -16.4] | -22.2 (177) / +nan (0) | NEGATIVE (CI<0) |
| flip_control_YES_coinflip_rung|TOTAL | HIST | 191 | 191 | 39 | 40.3% vs 49.7% | -11.18 | [-17.2, -5.2] | -11.2 (191) / +nan (0) | NEGATIVE (CI<0) |

## low_floor

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| floor_ya_0.75-0.90|GAME|YES | FWD | 221 | 221 | 23 | 83.7% vs 82.5% | +0.25 | [-3.9, +4.3] | -3.0 (109) / +3.4 (112) | NULL (CI includes 0) |
| floor_ya_>=0.90|GAME|YES | FWD | 185 | 185 | 22 | 97.3% vs 96.3% | +0.79 | [-1.2, +2.5] | +2.1 (76) / -0.1 (109) | NULL (CI includes 0) |
| floor_na_0.75-0.90|GAME|NO | FWD | 225 | 225 | 23 | 83.1% vs 82.4% | -0.29 | [-4.5, +3.8] | -4.2 (111) / +3.5 (114) | NULL (CI includes 0) |
| floor_na_>=0.90|GAME|NO | FWD | 185 | 185 | 22 | 97.3% vs 96.3% | +0.74 | [-1.4, +2.5] | +2.1 (76) / -0.2 (109) | NULL (CI includes 0) |
| floor_ya_0.75-0.90|SPREAD|YES | FWD | 552 | 384 | 21 | 85.3% vs 82.2% | +2.08 | [-0.9, +5.0] | +2.2 (256) / +2.0 (296) | NULL (CI includes 0) |
| floor_ya_>=0.90|SPREAD|YES | FWD | 583 | 236 | 21 | 95.4% vs 96.4% | -1.27 | [-3.5, +0.8] | +0.9 (231) / -2.7 (352) | NULL (CI includes 0) |
| floor_na_0.75-0.90|SPREAD|NO | FWD | 2220 | 851 | 21 | 81.9% vs 83.2% | -2.24 | [-3.9, -0.6] | -1.1 (1161) / -3.5 (1059) | NEGATIVE (CI<0) |
| floor_na_>=0.90|SPREAD|NO | FWD | 3435 | 848 | 21 | 94.6% vs 96.3% | -1.89 | [-2.7, -1.1] | -2.1 (1520) / -1.7 (1915) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|TOTAL|YES | FWD | 2203 | 879 | 21 | 80.0% vs 83.2% | -4.18 | [-6.3, -2.0] | -4.5 (1106) / -3.9 (1097) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|TOTAL|YES | FWD | 1790 | 848 | 21 | 91.7% vs 94.2% | -2.84 | [-4.6, -1.2] | -4.2 (883) / -1.5 (907) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|TOTAL|NO | FWD | 2530 | 876 | 21 | 82.4% vs 83.5% | -2.06 | [-4.1, +0.0] | +0.4 (1272) / -4.5 (1258) | NULL (CI includes 0) |
| floor_na_>=0.90|TOTAL|NO | FWD | 1797 | 786 | 21 | 92.0% vs 94.5% | -2.78 | [-4.6, -0.9] | -2.4 (911) / -3.1 (886) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|TEAMTOTAL|YES | FWD | 350 | 90 | 14 | 78.3% vs 82.8% | -5.54 | [-10.7, -0.6] | -7.6 (231) / -1.5 (119) | NEGATIVE (CI<0) [thin: n_games<100] |
| floor_ya_>=0.90|TEAMTOTAL|YES | FWD | 603 | 91 | 14 | 91.7% vs 96.8% | -5.27 | [-9.2, -1.6] | -6.9 (403) / -1.9 (200) | NEGATIVE (CI<0) [thin: n_games<100] |
| floor_na_0.75-0.90|TEAMTOTAL|NO | FWD | 321 | 89 | 14 | 83.8% vs 82.4% | +0.39 | [-4.0, +4.5] | +0.9 (209) / -0.5 (112) | NULL (CI includes 0) [thin: n_games<100] |
| floor_na_>=0.90|TEAMTOTAL|NO | FWD | 373 | 85 | 14 | 94.9% vs 96.1% | -1.50 | [-4.6, +1.1] | -2.6 (224) / +0.1 (149) | NULL (CI includes 0) [thin: n_games<100] |
| floor_ya_0.75-0.90|1H|YES | FWD | 79 | 79 | 20 | 83.5% vs 81.9% | +0.57 | [-6.6, +7.1] | +14.4 (34) / -9.9 (45) | NULL (CI includes 0) [thin: n_games<100] |
| floor_ya_>=0.90|1H|YES | FWD | 155 | 151 | 22 | 92.9% vs 95.7% | -3.10 | [-7.0, +0.7] | +2.4 (55) / -6.1 (100) | NULL (CI includes 0) |
| floor_na_0.75-0.90|1H|NO | FWD | 100 | 100 | 19 | 84.0% vs 82.0% | +0.95 | [-5.4, +6.7] | +12.6 (45) / -8.6 (55) | NULL (CI includes 0) |
| floor_na_>=0.90|1H|NO | FWD | 523 | 434 | 23 | 94.8% vs 97.5% | -2.86 | [-4.5, -1.3] | -1.2 (180) / -3.8 (343) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|1HSPREAD|YES | FWD | 115 | 67 | 14 | 73.9% vs 81.3% | -8.39 | [-17.7, +0.5] | -10.8 (28) / -7.6 (87) | NULL (CI includes 0) [thin: n_games<100] |
| floor_ya_>=0.90|1HSPREAD|YES | FWD | 57 | 32 | 7 | 86.0% vs 94.8% | -9.16 | [-19.5, +1.3] | -10.3 (15) / -8.7 (42) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_0.75-0.90|1HSPREAD|NO | FWD | 691 | 228 | 19 | 81.9% vs 82.8% | -1.83 | [-4.7, +0.9] | -1.2 (294) / -2.3 (397) | NULL (CI includes 0) |
| floor_na_>=0.90|1HSPREAD|NO | FWD | 1019 | 230 | 19 | 95.9% vs 96.8% | -1.15 | [-2.4, -0.0] | -0.1 (279) / -1.6 (740) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|1HTOTAL|YES | FWD | 455 | 229 | 19 | 78.2% vs 82.4% | -5.18 | [-9.3, -1.1] | -3.9 (184) / -6.1 (271) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|1HTOTAL|YES | FWD | 521 | 228 | 18 | 89.4% vs 96.2% | -7.05 | [-11.9, -2.9] | -5.9 (195) / -7.7 (326) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|1HTOTAL|NO | FWD | 415 | 223 | 19 | 83.1% vs 82.5% | -0.37 | [-4.3, +3.2] | +2.5 (179) / -2.5 (236) | NULL (CI includes 0) |
| floor_na_>=0.90|1HTOTAL|NO | FWD | 388 | 212 | 19 | 91.8% vs 95.7% | -4.20 | [-7.5, -1.3] | -0.1 (128) / -6.2 (260) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|ALL|YES | FWD | 3975 | 900 | 23 | 80.5% vs 82.8% | -3.32 | [-5.2, -1.6] | -3.6 (1948) / -3.1 (2027) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|ALL|YES | FWD | 3894 | 891 | 23 | 92.2% vs 95.4% | -3.48 | [-5.2, -2.0] | -3.9 (1858) / -3.0 (2036) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|ALL|NO | FWD | 6502 | 901 | 23 | 82.3% vs 83.1% | -1.76 | [-3.0, -0.6] | -0.1 (3271) / -3.4 (3231) | NEGATIVE (CI<0) |
| floor_na_>=0.90|ALL|NO | FWD | 7720 | 906 | 23 | 94.1% vs 96.0% | -2.10 | [-2.8, -1.4] | -1.8 (3318) / -2.3 (4402) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|GAME|YES | LIVE | 238 | 238 | 27 | 76.9% vs 82.7% | -6.82 | [-11.3, -2.5] | -5.4 (107) / -8.0 (131) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|GAME|YES | LIVE | 306 | 306 | 25 | 97.7% vs 96.4% | +1.08 | [-0.4, +2.4] | +1.1 (189) / +1.1 (117) | NULL (CI includes 0) |
| floor_na_0.75-0.90|GAME|NO | LIVE | 237 | 237 | 27 | 76.4% vs 82.6% | -7.26 | [-12.0, -3.0] | -6.8 (108) / -7.7 (129) | NEGATIVE (CI<0) |
| floor_na_>=0.90|GAME|NO | LIVE | 308 | 308 | 25 | 97.7% vs 96.3% | +1.19 | [-0.2, +2.5] | +1.2 (191) / +1.1 (117) | NULL (CI includes 0) |
| floor_ya_0.75-0.90|SPREAD|YES | LIVE | 808 | 559 | 27 | 79.5% vs 82.3% | -3.84 | [-6.8, -1.0] | -2.0 (490) / -6.7 (318) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|SPREAD|YES | LIVE | 900 | 382 | 25 | 93.6% vs 95.7% | -2.44 | [-4.4, -0.6] | -1.8 (569) / -3.6 (331) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|SPREAD|NO | LIVE | 2776 | 1140 | 27 | 81.1% vs 83.0% | -2.87 | [-4.3, -1.5] | -1.9 (1155) / -3.6 (1621) | NEGATIVE (CI<0) |
| floor_na_>=0.90|SPREAD|NO | LIVE | 4662 | 1139 | 27 | 94.1% vs 96.6% | -2.73 | [-3.5, -1.9] | -2.1 (2265) / -3.4 (2397) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|TOTAL|YES | LIVE | 2801 | 1143 | 27 | 80.3% vs 82.9% | -3.62 | [-5.5, -1.7] | -6.1 (1277) / -1.5 (1524) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|TOTAL|YES | LIVE | 2482 | 1127 | 27 | 91.1% vs 94.6% | -3.79 | [-5.3, -2.3] | -5.3 (1158) / -2.4 (1324) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|TOTAL|NO | LIVE | 3150 | 1145 | 27 | 81.4% vs 83.2% | -2.76 | [-4.7, -1.0] | -1.5 (1347) / -3.7 (1803) | NEGATIVE (CI<0) |
| floor_na_>=0.90|TOTAL|NO | LIVE | 2265 | 1079 | 27 | 91.1% vs 94.5% | -3.69 | [-5.4, -2.0] | -5.4 (1132) / -1.9 (1133) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|ALL|YES | LIVE | 3847 | 1145 | 27 | 79.9% vs 82.8% | -3.86 | [-5.4, -2.3] | -5.0 (1874) / -2.8 (1973) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|ALL|YES | LIVE | 3688 | 1144 | 27 | 92.3% vs 95.0% | -3.05 | [-4.2, -2.0] | -3.6 (1916) / -2.4 (1772) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|ALL|NO | LIVE | 6163 | 1146 | 27 | 81.1% vs 83.1% | -2.99 | [-4.1, -1.8] | -1.9 (2610) / -3.8 (3553) | NEGATIVE (CI<0) |
| floor_na_>=0.90|ALL|NO | LIVE | 7235 | 1156 | 27 | 93.3% vs 95.9% | -2.86 | [-3.6, -2.1] | -3.0 (3588) / -2.8 (3647) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|GAME|YES | BARRED | 3 | 3 | 1 | 100.0% vs 81.3% | +17.61 | [+14.7, +20.5] | +nan (0) / +17.6 (3) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_>=0.90|GAME|YES | BARRED | 6 | 6 | 1 | 83.3% vs 96.0% | -12.93 | [-44.1, +3.7] | +nan (0) / -12.9 (6) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_0.75-0.90|GAME|NO | BARRED | 3 | 3 | 1 | 100.0% vs 81.3% | +17.61 | [+14.7, +20.5] | +nan (0) / +17.6 (3) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_>=0.90|GAME|NO | BARRED | 6 | 6 | 1 | 83.3% vs 95.8% | -12.77 | [-43.9, +4.0] | +nan (0) / -12.8 (6) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_0.75-0.90|SPREAD|YES | BARRED | 11 | 8 | 1 | 63.6% vs 81.5% | -18.86 | [-46.4, +8.5] | +nan (0) / -18.9 (11) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_>=0.90|SPREAD|YES | BARRED | 13 | 5 | 1 | 92.3% vs 96.2% | -4.10 | [-20.3, +4.5] | +nan (0) / -4.1 (13) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_0.75-0.90|SPREAD|NO | BARRED | 48 | 20 | 1 | 83.3% vs 83.2% | -0.88 | [-10.2, +8.0] | +nan (0) / -0.9 (48) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_>=0.90|SPREAD|NO | BARRED | 69 | 20 | 1 | 91.3% vs 96.1% | -5.08 | [-12.2, +0.7] | +nan (0) / -5.1 (69) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_0.75-0.90|TOTAL|YES | BARRED | 43 | 19 | 1 | 81.4% vs 83.0% | -2.58 | [-20.2, +11.8] | +nan (0) / -2.6 (43) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_>=0.90|TOTAL|YES | BARRED | 43 | 18 | 1 | 100.0% vs 93.7% | +5.89 | [+5.3, +6.4] | +nan (0) / +5.9 (43) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_0.75-0.90|TOTAL|NO | BARRED | 56 | 19 | 1 | 66.1% vs 83.3% | -18.16 | [-36.8, -0.9] | +nan (0) / -18.2 (56) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_>=0.90|TOTAL|NO | BARRED | 43 | 19 | 1 | 90.7% vs 95.1% | -4.74 | [-15.8, +2.5] | +nan (0) / -4.7 (43) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_0.75-0.90|ALL|YES | BARRED | 57 | 19 | 1 | 78.9% vs 82.6% | -4.66 | [-18.8, +7.6] | +nan (0) / -4.7 (57) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_>=0.90|ALL|YES | BARRED | 62 | 18 | 1 | 96.8% vs 94.4% | +1.98 | [-1.9, +5.4] | +nan (0) / +2.0 (62) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_0.75-0.90|ALL|NO | BARRED | 107 | 20 | 1 | 74.8% vs 83.2% | -9.40 | [-19.8, -0.5] | +nan (0) / -9.4 (107) | TOO SHORT (n_days<14; cannot promote) |
| floor_na_>=0.90|ALL|NO | BARRED | 118 | 20 | 1 | 90.7% vs 95.7% | -5.35 | [-11.3, +0.1] | +nan (0) / -5.3 (118) | TOO SHORT (n_days<14; cannot promote) |
| floor_ya_0.75-0.90|GAME|YES | HIST | 1314 | 1314 | 137 | 80.6% vs 82.0% | -2.47 | [-4.2, -0.6] | -3.2 (534) / -2.0 (780) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|GAME|YES | HIST | 842 | 840 | 123 | 96.1% vs 95.5% | +0.29 | [-0.8, +1.3] | -0.0 (606) / +1.1 (236) | NULL (CI includes 0) |
| floor_na_0.75-0.90|GAME|NO | HIST | 1323 | 1322 | 136 | 81.0% vs 82.1% | -2.05 | [-3.9, -0.3] | -3.2 (556) / -1.2 (767) | NEGATIVE (CI<0) |
| floor_na_>=0.90|GAME|NO | HIST | 833 | 832 | 123 | 96.6% vs 95.5% | +0.85 | [-0.3, +1.8] | +0.6 (609) / +1.6 (224) | NULL (CI includes 0) |
| floor_ya_0.75-0.90|SPREAD|YES | HIST | 112 | 112 | 34 | 71.4% vs 82.2% | -11.79 | [-18.7, -4.8] | -11.8 (112) / +nan (0) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|SPREAD|YES | HIST | 163 | 163 | 34 | 49.1% vs 96.6% | -47.77 | [-54.0, -41.0] | -47.8 (163) / +nan (0) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|SPREAD|NO | HIST | 245 | 245 | 41 | 80.0% vs 83.8% | -4.74 | [-9.1, -0.6] | -4.7 (245) / +nan (0) | NEGATIVE (CI<0) |
| floor_na_>=0.90|SPREAD|NO | HIST | 250 | 250 | 40 | 74.8% vs 96.3% | -21.75 | [-26.3, -17.4] | -21.8 (250) / +nan (0) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|TOTAL|YES | HIST | 147 | 147 | 37 | 76.2% vs 80.7% | -5.56 | [-11.3, +0.1] | -5.6 (147) / +nan (0) | NULL (CI includes 0) |
| floor_ya_>=0.90|TOTAL|YES | HIST | 206 | 206 | 33 | 48.5% vs 98.3% | -49.86 | [-55.7, -44.1] | -49.9 (206) / +nan (0) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|TOTAL|NO | HIST | 159 | 159 | 37 | 81.8% vs 81.5% | -0.78 | [-6.1, +4.4] | -0.8 (159) / +nan (0) | NULL (CI includes 0) |
| floor_na_>=0.90|TOTAL|NO | HIST | 193 | 193 | 35 | 59.6% vs 98.2% | -38.72 | [-44.6, -32.9] | -38.7 (193) / +nan (0) | NEGATIVE (CI<0) |
| floor_ya_0.75-0.90|ALL|YES | HIST | 1573 | 1495 | 140 | 79.5% vs 81.9% | -3.42 | [-5.1, -1.7] | -4.8 (793) / -2.0 (780) | NEGATIVE (CI<0) |
| floor_ya_>=0.90|ALL|YES | HIST | 1211 | 1014 | 124 | 81.7% vs 96.1% | -14.71 | [-16.7, -12.8] | -18.5 (975) / +1.1 (236) | NEGATIVE (CI<0) |
| floor_na_0.75-0.90|ALL|NO | HIST | 1727 | 1600 | 139 | 80.9% vs 82.3% | -2.32 | [-3.9, -0.8] | -3.2 (960) / -1.2 (767) | NEGATIVE (CI<0) |
| floor_na_>=0.90|ALL|NO | HIST | 1276 | 1068 | 124 | 86.8% vs 96.1% | -9.56 | [-11.2, -7.9] | -11.9 (1052) / +1.6 (224) | NEGATIVE (CI<0) |

## yes_no_mix

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| mix|ALL|floor>=0.75 either side (YES+NO pooled) | FWD | 22091 | 934 | 23 | 87.9% vs 89.7% | -2.46 | [-3.2, -1.8] | -2.0 (10395) / -2.9 (11696) | NEGATIVE (CI<0) |
| mix|ALL|floor>=0.90 either side (YES+NO pooled) | FWD | 12394 | 922 | 23 | 93.2% vs 95.4% | -2.47 | [-3.2, -1.8] | -2.4 (5570) / -2.5 (6824) | NEGATIVE (CI<0) |
| mix|ALL|floor>=0.75 either side (YES+NO pooled) | LIVE | 20933 | 1156 | 27 | 87.0% vs 89.5% | -3.12 | [-3.8, -2.5] | -3.2 (9988) / -3.1 (10945) | NEGATIVE (CI<0) |
| mix|ALL|floor>=0.90 either side (YES+NO pooled) | LIVE | 11708 | 1156 | 27 | 92.6% vs 95.2% | -2.93 | [-3.6, -2.3] | -3.1 (5845) / -2.7 (5863) | NEGATIVE (CI<0) |
| mix|ALL|floor>=0.75 either side (YES+NO pooled) | BARRED | 344 | 20 | 1 | 84.9% vs 89.4% | -5.17 | [-10.2, -0.3] | +nan (0) / -5.2 (344) | TOO SHORT (n_days<14; cannot promote) |
| mix|ALL|floor>=0.90 either side (YES+NO pooled) | BARRED | 196 | 20 | 1 | 91.3% vs 94.9% | -3.87 | [-8.9, +0.7] | +nan (0) / -3.9 (196) | TOO SHORT (n_days<14; cannot promote) |
| mix|ALL|floor>=0.75 either side (YES+NO pooled) | HIST | 5787 | 2528 | 142 | 82.0% vs 88.1% | -6.81 | [-7.8, -5.8] | -9.9 (3780) / -0.9 (2007) | NEGATIVE (CI<0) |
| mix|ALL|floor>=0.90 either side (YES+NO pooled) | HIST | 2662 | 1224 | 126 | 84.6% vs 95.7% | -11.41 | [-12.7, -10.2] | -14.6 (2146) / +1.8 (516) | NEGATIVE (CI<0) |

## best_threshold

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| best_threshold_analog|TOTAL|YES safest rung ya 0.75-0.90 per ladder | FWD | 879 | 879 | 21 | 84.3% vs 87.2% | -3.72 | [-5.8, -1.7] | -4.6 (437) / -2.9 (442) | NEGATIVE (CI<0) |
| best_threshold_analog|SPREAD|YES safest rung ya 0.75-0.90 per ladder | FWD | 384 | 384 | 21 | 85.9% vs 83.9% | +1.11 | [-1.9, +3.9] | +0.2 (174) / +1.9 (210) | NULL (CI includes 0) |
| best_threshold_analog|TEAMTOTAL|YES safest rung ya 0.75-0.90 per ladder | FWD | 179 | 90 | 14 | 82.1% vs 87.0% | -5.64 | [-10.3, -1.2] | -7.1 (119) / -2.7 (60) | NEGATIVE (CI<0) [thin: n_games<100] |
| best_threshold_analog|1HTOTAL|YES safest rung ya 0.75-0.90 per ladder | FWD | 229 | 229 | 19 | 84.7% vs 86.2% | -2.30 | [-6.3, +1.4] | +0.0 (94) / -3.9 (135) | NULL (CI includes 0) |
| best_threshold_analog|TOTAL|YES safest rung ya 0.75-0.90 per ladder | LIVE | 1143 | 1143 | 27 | 84.4% vs 87.3% | -3.62 | [-5.4, -1.9] | -6.3 (531) / -1.3 (612) | NEGATIVE (CI<0) |
| best_threshold_analog|SPREAD|YES safest rung ya 0.75-0.90 per ladder | LIVE | 559 | 559 | 27 | 81.9% vs 84.0% | -3.00 | [-5.6, -0.5] | -1.3 (324) / -5.3 (235) | NEGATIVE (CI<0) |
| best_threshold_analog|TOTAL|YES safest rung ya 0.75-0.90 per ladder | BARRED | 19 | 19 | 1 | 84.2% vs 86.8% | -3.38 | [-18.8, +8.1] | +nan (0) / -3.4 (19) | TOO SHORT (n_days<14; cannot promote) |
| best_threshold_analog|SPREAD|YES safest rung ya 0.75-0.90 per ladder | BARRED | 8 | 8 | 1 | 75.0% vs 82.9% | -8.86 | [-35.4, +17.1] | +nan (0) / -8.9 (8) | TOO SHORT (n_days<14; cannot promote) |
| best_threshold_analog|TOTAL|YES safest rung ya 0.75-0.90 per ladder | HIST | 147 | 147 | 37 | 76.2% vs 80.7% | -5.56 | [-11.5, +0.2] | -5.6 (147) / +nan (0) | NULL (CI includes 0) |
| best_threshold_analog|SPREAD|YES safest rung ya 0.75-0.90 per ladder | HIST | 112 | 112 | 34 | 71.4% vs 82.2% | -11.79 | [-18.8, -4.9] | -11.8 (112) / +nan (0) | NEGATIVE (CI<0) |

## blowout_risk

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| blowout|GAME|YES|blowout_risk_hi | FWD | 638 | 385 | 23 | 39.7% vs 40.3% | -1.03 | [-1.1, -1.0] | -1.0 (263) / -1.1 (375) | NEGATIVE (CI<0) |
| blowout|GAME|YES|blowout_risk_lo | FWD | 1172 | 586 | 23 | 50.0% vs 50.8% | -2.27 | [-2.3, -2.2] | -2.1 (580) / -2.4 (592) | NEGATIVE (CI<0) |
| blowout|GAME|NO|blowout_risk_hi | FWD | 640 | 385 | 23 | 39.8% vs 40.5% | -0.97 | [-1.0, -0.9] | -0.9 (263) / -1.0 (377) | NEGATIVE (CI<0) |
| blowout|GAME|NO|blowout_risk_lo | FWD | 1172 | 586 | 23 | 50.0% vs 50.7% | -2.17 | [-2.2, -2.1] | -1.9 (580) / -2.4 (592) | NEGATIVE (CI<0) |
| blowout|SPREAD|YES|blowout_risk_hi | FWD | 4330 | 334 | 21 | 42.7% vs 43.6% | -1.83 | [-3.8, +0.1] | -1.5 (1969) / -2.1 (2361) | NULL (CI includes 0) |
| blowout|SPREAD|YES|blowout_risk_lo | FWD | 7358 | 540 | 21 | 22.0% vs 23.1% | -2.07 | [-3.3, -0.9] | -2.2 (3938) / -2.0 (3420) | NEGATIVE (CI<0) |
| blowout|SPREAD|NO|blowout_risk_hi | FWD | 4259 | 334 | 21 | 54.3% vs 56.9% | -3.52 | [-5.6, -1.4] | -3.8 (1902) / -3.3 (2357) | NEGATIVE (CI<0) |
| blowout|SPREAD|NO|blowout_risk_lo | FWD | 6609 | 540 | 21 | 75.8% vs 77.1% | -2.29 | [-3.6, -1.0] | -1.7 (3354) / -2.9 (3255) | NEGATIVE (CI<0) |
| blowout|TOTAL|YES|blowout_risk_hi | FWD | 5367 | 335 | 21 | 48.9% vs 51.2% | -3.40 | [-6.0, -0.8] | -7.2 (2416) / -0.3 (2951) | NEGATIVE (CI<0) |
| blowout|TOTAL|YES|blowout_risk_lo | FWD | 9177 | 552 | 21 | 48.3% vs 50.4% | -3.29 | [-5.4, -1.2] | -3.8 (4890) / -2.7 (4287) | NEGATIVE (CI<0) |
| blowout|TOTAL|NO|blowout_risk_hi | FWD | 5373 | 335 | 21 | 50.7% vs 52.5% | -2.92 | [-5.4, -0.4] | +0.4 (2414) / -5.7 (2959) | NEGATIVE (CI<0) |
| blowout|TOTAL|NO|blowout_risk_lo | FWD | 9177 | 552 | 21 | 51.5% vs 52.3% | -1.92 | [-3.9, +0.2] | -0.5 (4888) / -3.5 (4289) | NULL (CI includes 0) |
| blowout|TEAMTOTAL|YES|blowout_risk_hi | FWD | 729 | 25 | 8 | 50.1% vs 55.4% | -6.26 | [-11.8, -1.1] | -9.6 (519) / +2.1 (210) | TOO SHORT (n_days<14; cannot promote) |
| blowout|TEAMTOTAL|YES|blowout_risk_lo | FWD | 1928 | 66 | 14 | 50.3% vs 55.0% | -5.75 | [-9.8, -1.6] | -5.6 (1258) / -6.1 (670) | NEGATIVE (CI<0) [thin: n_games<100] |
| blowout|TEAMTOTAL|NO|blowout_risk_hi | FWD | 696 | 24 | 8 | 47.1% vs 48.2% | -2.15 | [-7.6, +3.1] | +0.8 (486) / -9.0 (210) | TOO SHORT (n_days<14; cannot promote) |
| blowout|TEAMTOTAL|NO|blowout_risk_lo | FWD | 1912 | 66 | 14 | 46.7% vs 47.7% | -2.12 | [-6.2, +2.2] | -1.4 (1222) / -3.4 (690) | NULL (CI includes 0) [thin: n_games<100] |
| blowout|1HTOTAL|YES|blowout_risk_hi | FWD | 1072 | 83 | 15 | 50.5% vs 55.5% | -6.07 | [-11.1, -0.9] | -11.5 (348) / -3.5 (724) | NEGATIVE (CI<0) [thin: n_games<100] |
| blowout|1HTOTAL|YES|blowout_risk_lo | FWD | 1915 | 148 | 19 | 48.3% vs 52.5% | -5.32 | [-9.0, -1.5] | -4.3 (878) / -6.2 (1037) | NEGATIVE (CI<0) |
| blowout|1HTOTAL|NO|blowout_risk_hi | FWD | 1055 | 82 | 15 | 48.6% vs 48.7% | -1.13 | [-6.2, +3.8] | +4.4 (327) / -3.6 (728) | NULL (CI includes 0) [thin: n_games<100] |
| blowout|1HTOTAL|NO|blowout_risk_lo | FWD | 1889 | 148 | 19 | 50.6% vs 50.1% | -0.61 | [-4.3, +3.0] | -1.0 (849) / -0.3 (1040) | NULL (CI includes 0) |
| blowout|GAME|YES|blowout_risk_hi | LIVE | 938 | 545 | 26 | 42.0% vs 42.5% | -0.87 | [-1.0, -0.7] | -0.8 (549) / -1.0 (389) | NEGATIVE (CI<0) |
| blowout|GAME|YES|blowout_risk_lo | LIVE | 1280 | 640 | 27 | 50.0% vs 50.5% | -2.07 | [-2.1, -2.0] | -2.1 (462) / -2.1 (818) | NEGATIVE (CI<0) |
| blowout|GAME|NO|blowout_risk_hi | LIVE | 939 | 545 | 26 | 42.1% vs 42.5% | -0.81 | [-0.9, -0.6] | -0.7 (550) / -0.9 (389) | NEGATIVE (CI<0) |
| blowout|GAME|NO|blowout_risk_lo | LIVE | 1280 | 640 | 27 | 50.0% vs 50.5% | -2.03 | [-2.1, -2.0] | -2.0 (462) / -2.1 (818) | NEGATIVE (CI<0) |
| blowout|SPREAD|YES|blowout_risk_hi | LIVE | 6846 | 506 | 26 | 42.1% vs 43.6% | -2.50 | [-4.2, -0.7] | -3.1 (4145) / -1.6 (2701) | NEGATIVE (CI<0) |
| blowout|SPREAD|YES|blowout_risk_lo | LIVE | 8820 | 638 | 27 | 20.5% vs 23.5% | -4.02 | [-5.0, -3.0] | -5.2 (3159) / -3.4 (5661) | NEGATIVE (CI<0) |
| blowout|SPREAD|NO|blowout_risk_hi | LIVE | 6618 | 506 | 26 | 55.9% vs 58.4% | -3.52 | [-5.3, -1.8] | -4.0 (4045) / -2.8 (2573) | NEGATIVE (CI<0) |
| blowout|SPREAD|NO|blowout_risk_lo | LIVE | 7912 | 638 | 27 | 77.4% vs 77.3% | -0.89 | [-2.0, +0.2] | -0.8 (2962) / -0.9 (4950) | NULL (CI includes 0) |
| blowout|TOTAL|YES|blowout_risk_hi | LIVE | 8198 | 506 | 26 | 48.0% vs 51.7% | -4.95 | [-7.1, -2.8] | -6.2 (4955) / -3.1 (3243) | NEGATIVE (CI<0) |
| blowout|TOTAL|YES|blowout_risk_lo | LIVE | 10877 | 638 | 27 | 49.6% vs 50.9% | -2.41 | [-4.3, -0.4] | -5.8 (3882) / -0.5 (6995) | NEGATIVE (CI<0) |
| blowout|TOTAL|NO|blowout_risk_hi | LIVE | 8188 | 506 | 26 | 51.7% vs 51.8% | -1.29 | [-3.4, +0.8] | -1.3 (4956) / -1.2 (3232) | NULL (CI includes 0) |
| blowout|TOTAL|NO|blowout_risk_lo | LIVE | 10859 | 638 | 27 | 50.0% vs 51.8% | -3.00 | [-4.9, -1.0] | -1.0 (3888) / -4.1 (6971) | NEGATIVE (CI<0) |
| blowout|GAME|YES|blowout_risk_hi | BARRED | 13 | 7 | 1 | 46.2% vs 46.8% | -0.90 | [-1.1, -0.7] | +nan (0) / -0.9 (13) | TOO SHORT (n_days<14; cannot promote) |
| blowout|GAME|YES|blowout_risk_lo | BARRED | 26 | 13 | 1 | 50.0% vs 50.4% | -1.96 | [-2.1, -1.8] | +nan (0) / -2.0 (26) | TOO SHORT (n_days<14; cannot promote) |
| blowout|GAME|NO|blowout_risk_hi | BARRED | 13 | 7 | 1 | 46.2% vs 46.6% | -0.74 | [-0.9, -0.6] | +nan (0) / -0.7 (13) | TOO SHORT (n_days<14; cannot promote) |
| blowout|GAME|NO|blowout_risk_lo | BARRED | 26 | 13 | 1 | 50.0% vs 50.6% | -2.12 | [-2.3, -1.9] | +nan (0) / -2.1 (26) | TOO SHORT (n_days<14; cannot promote) |
| blowout|SPREAD|YES|blowout_risk_hi | BARRED | 91 | 7 | 1 | 34.1% vs 42.6% | -9.48 | [-22.2, +3.3] | +nan (0) / -9.5 (91) | TOO SHORT (n_days<14; cannot promote) |
| blowout|SPREAD|YES|blowout_risk_lo | BARRED | 163 | 13 | 1 | 22.1% vs 20.6% | +0.55 | [-6.7, +8.0] | +nan (0) / +0.6 (163) | TOO SHORT (n_days<14; cannot promote) |
| blowout|SPREAD|NO|blowout_risk_hi | BARRED | 85 | 7 | 1 | 63.5% vs 57.5% | +5.13 | [-8.7, +19.2] | +nan (0) / +5.1 (85) | TOO SHORT (n_days<14; cannot promote) |
| blowout|SPREAD|NO|blowout_risk_lo | BARRED | 134 | 13 | 1 | 73.1% vs 77.8% | -5.67 | [-14.7, +3.7] | +nan (0) / -5.7 (134) | TOO SHORT (n_days<14; cannot promote) |
| blowout|TOTAL|YES|blowout_risk_hi | BARRED | 114 | 7 | 1 | 71.9% vs 49.5% | +21.30 | [+3.8, +38.3] | +nan (0) / +21.3 (114) | TOO SHORT (n_days<14; cannot promote) |
| blowout|TOTAL|YES|blowout_risk_lo | BARRED | 194 | 12 | 1 | 45.4% vs 49.1% | -4.84 | [-17.1, +7.6] | +nan (0) / -4.8 (194) | TOO SHORT (n_days<14; cannot promote) |
| blowout|TOTAL|NO|blowout_risk_hi | BARRED | 114 | 7 | 1 | 28.1% vs 52.9% | -25.92 | [-43.7, -7.1] | +nan (0) / -25.9 (114) | TOO SHORT (n_days<14; cannot promote) |
| blowout|TOTAL|NO|blowout_risk_lo | BARRED | 194 | 12 | 1 | 54.6% vs 53.3% | +0.24 | [-12.2, +12.9] | +nan (0) / +0.2 (194) | TOO SHORT (n_days<14; cannot promote) |
| blowout|GAME|YES|blowout_risk_hi | HIST | 2660 | 1451 | 135 | 45.4% vs 46.3% | -1.32 | [-1.3, -1.3] | -1.3 (1776) / -1.3 (884) | NEGATIVE (CI<0) |
| blowout|GAME|YES|blowout_risk_lo | HIST | 7044 | 3519 | 141 | 50.0% vs 50.8% | -2.30 | [-2.3, -2.3] | -2.4 (2606) / -2.2 (4438) | NEGATIVE (CI<0) |
| blowout|GAME|NO|blowout_risk_hi | HIST | 2695 | 1451 | 135 | 46.1% vs 46.6% | -0.91 | [-0.9, -0.9] | -0.9 (1812) / -0.9 (883) | NEGATIVE (CI<0) |
| blowout|GAME|NO|blowout_risk_lo | HIST | 7044 | 3519 | 141 | 50.0% vs 50.5% | -1.97 | [-2.0, -2.0] | -2.0 (2606) / -1.9 (4438) | NEGATIVE (CI<0) |
| blowout|SPREAD|YES|blowout_risk_hi | HIST | 534 | 534 | 45 | 46.4% vs 62.7% | -17.40 | [-20.7, -14.0] | -17.4 (534) / +nan (0) | NEGATIVE (CI<0) |
| blowout|SPREAD|YES|blowout_risk_lo | HIST | 410 | 410 | 42 | 28.8% vs 46.5% | -19.11 | [-22.9, -15.0] | -19.1 (410) / +nan (0) | NEGATIVE (CI<0) |
| blowout|SPREAD|NO|blowout_risk_hi | HIST | 533 | 533 | 45 | 53.5% vs 64.4% | -12.08 | [-15.5, -8.8] | -12.1 (533) / +nan (0) | NEGATIVE (CI<0) |
| blowout|SPREAD|NO|blowout_risk_lo | HIST | 410 | 410 | 42 | 71.2% vs 78.5% | -8.22 | [-11.5, -4.9] | -8.2 (410) / +nan (0) | NEGATIVE (CI<0) |
| blowout|TOTAL|YES|blowout_risk_hi | HIST | 533 | 533 | 44 | 49.2% vs 64.6% | -16.65 | [-19.9, -13.1] | -16.7 (533) / +nan (0) | NEGATIVE (CI<0) |
| blowout|TOTAL|YES|blowout_risk_lo | HIST | 410 | 410 | 42 | 46.3% vs 63.1% | -17.97 | [-22.0, -13.8] | -18.0 (410) / +nan (0) | NEGATIVE (CI<0) |
| blowout|TOTAL|NO|blowout_risk_hi | HIST | 533 | 533 | 44 | 50.8% vs 64.7% | -15.02 | [-18.3, -11.6] | -15.0 (533) / +nan (0) | NEGATIVE (CI<0) |
| blowout|TOTAL|NO|blowout_risk_lo | HIST | 410 | 410 | 42 | 53.7% vs 62.9% | -10.51 | [-14.4, -6.6] | -10.5 (410) / +nan (0) | NEGATIVE (CI<0) |

## pace

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| pace|TOTAL|YES|pair_pace_high_tercile | FWD | 5769 | 351 | 21 | 50.1% vs 53.2% | -4.30 | [-6.8, -1.9] | -6.3 (3104) / -2.0 (2665) | NEGATIVE (CI<0) |
| pace|TOTAL|YES|pair_pace_low_tercile | FWD | 3907 | 232 | 20 | 44.3% vs 47.1% | -3.90 | [-6.8, -0.8] | -4.2 (2068) / -3.6 (1839) | NEGATIVE (CI<0) |
| pace|TOTAL|NO|pair_pace_high_tercile | FWD | 5803 | 351 | 21 | 49.6% vs 49.2% | -0.79 | [-3.4, +1.7] | +1.9 (3115) / -3.9 (2688) | NULL (CI includes 0) |
| pace|TOTAL|NO|pair_pace_low_tercile | FWD | 3880 | 232 | 20 | 55.5% vs 55.2% | -0.84 | [-4.0, +2.3] | +0.1 (2054) / -1.9 (1826) | NULL (CI includes 0) |
| pace|TEAMTOTAL|YES|pair_pace_high_tercile | FWD | 1030 | 36 | 10 | 54.5% vs 56.4% | -2.92 | [-7.9, +2.3] | -3.0 (593) / -2.9 (437) | TOO SHORT (n_days<14; cannot promote) |
| pace|TEAMTOTAL|YES|pair_pace_low_tercile | FWD | 651 | 22 | 9 | 44.2% vs 52.4% | -9.13 | [-15.2, -2.8] | -8.8 (622) / -15.6 (29) | TOO SHORT (n_days<14; cannot promote) |
| pace|TEAMTOTAL|NO|pair_pace_high_tercile | FWD | 1056 | 36 | 10 | 42.1% vs 45.8% | -4.72 | [-9.6, +0.3] | -3.8 (606) / -5.9 (450) | TOO SHORT (n_days<14; cannot promote) |
| pace|TEAMTOTAL|NO|pair_pace_low_tercile | FWD | 615 | 22 | 9 | 51.7% vs 48.7% | +1.97 | [-4.6, +8.2] | +2.0 (585) / +1.2 (30) | TOO SHORT (n_days<14; cannot promote) |
| pace|1HTOTAL|YES|pair_pace_high_tercile | FWD | 1233 | 96 | 18 | 52.1% vs 57.6% | -6.52 | [-11.1, -1.9] | -6.1 (524) / -6.8 (709) | NEGATIVE (CI<0) [thin: n_games<100] |
| pace|1HTOTAL|YES|pair_pace_low_tercile | FWD | 715 | 55 | 15 | 45.5% vs 48.2% | -3.81 | [-10.8, +3.3] | -7.9 (299) / -0.9 (416) | NULL (CI includes 0) [thin: n_games<100] |
| pace|1HTOTAL|NO|pair_pace_high_tercile | FWD | 1239 | 96 | 18 | 46.9% vs 45.8% | -0.04 | [-4.5, +4.5] | +0.8 (524) / -0.6 (715) | NULL (CI includes 0) [thin: n_games<100] |
| pace|1HTOTAL|NO|pair_pace_low_tercile | FWD | 689 | 55 | 15 | 52.8% vs 53.7% | -2.01 | [-9.5, +5.2] | +2.5 (273) / -5.0 (416) | NULL (CI includes 0) [thin: n_games<100] |
| pace|TOTAL|YES|pair_pace_high_tercile | LIVE | 4651 | 276 | 14 | 55.0% vs 52.8% | +1.08 | [-1.7, +3.9] | -45.9 (16) / +1.2 (4635) | NULL (CI includes 0) |
| pace|TOTAL|YES|pair_pace_low_tercile | LIVE | 1699 | 98 | 13 | 47.0% vs 46.2% | -0.33 | [-4.7, +4.1] | +nan (0) / -0.3 (1699) | TOO SHORT (n_days<14; cannot promote) |
| pace|TOTAL|NO|pair_pace_high_tercile | LIVE | 4674 | 276 | 14 | 44.7% vs 49.2% | -5.66 | [-8.3, -2.9] | +41.8 (16) / -5.8 (4658) | NEGATIVE (CI<0) |
| pace|TOTAL|NO|pair_pace_low_tercile | LIVE | 1662 | 98 | 13 | 51.9% vs 55.1% | -4.27 | [-8.7, +0.4] | +nan (0) / -4.3 (1662) | TOO SHORT (n_days<14; cannot promote) |
| pace|TOTAL|YES|pair_pace_high_tercile | BARRED | 124 | 8 | 1 | 72.6% vs 52.8% | +18.66 | [+3.2, +33.1] | +nan (0) / +18.7 (124) | TOO SHORT (n_days<14; cannot promote) |
| pace|TOTAL|YES|pair_pace_low_tercile | BARRED | 116 | 7 | 1 | 35.3% vs 46.0% | -11.68 | [-25.8, +3.8] | +nan (0) / -11.7 (116) | TOO SHORT (n_days<14; cannot promote) |
| pace|TOTAL|NO|pair_pace_high_tercile | BARRED | 124 | 8 | 1 | 27.4% vs 49.5% | -23.22 | [-38.1, -8.1] | +nan (0) / -23.2 (124) | TOO SHORT (n_days<14; cannot promote) |
| pace|TOTAL|NO|pair_pace_low_tercile | BARRED | 116 | 7 | 1 | 64.7% vs 56.4% | +7.22 | [-8.3, +21.4] | +nan (0) / +7.2 (116) | TOO SHORT (n_days<14; cannot promote) |
| pace|TOTAL|YES|pair_pace_high_tercile | HIST | 322 | 322 | 30 | 49.7% vs 61.0% | -12.55 | [-17.2, -8.0] | -12.6 (322) / +nan (0) | NEGATIVE (CI<0) |
| pace|TOTAL|YES|pair_pace_low_tercile | HIST | 97 | 97 | 27 | 44.3% vs 57.4% | -14.39 | [-22.2, -6.9] | -14.4 (97) / +nan (0) | NEGATIVE (CI<0) [thin: n_games<100] |
| pace|TOTAL|NO|pair_pace_high_tercile | HIST | 322 | 322 | 30 | 50.3% vs 61.9% | -12.82 | [-17.0, -8.5] | -12.8 (322) / +nan (0) | NEGATIVE (CI<0) |
| pace|TOTAL|NO|pair_pace_low_tercile | HIST | 97 | 97 | 27 | 55.7% vs 61.3% | -6.91 | [-13.9, +0.3] | -6.9 (97) / +nan (0) | NULL (CI includes 0) [thin: n_games<100] |

## home_away

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| home_away|GAME|YES|home | FWD | 749 | 749 | 23 | 68.1% vs 69.2% | -2.24 | [-4.7, +0.2] | -3.5 (378) / -1.0 (371) | NULL (CI includes 0) |
| home_away|GAME|YES|away | FWD | 879 | 879 | 23 | 27.2% vs 27.6% | -1.43 | [-3.5, +0.7] | -0.2 (417) / -2.6 (462) | NULL (CI includes 0) |
| home_away|GAME|NO|home | FWD | 879 | 879 | 23 | 27.2% vs 27.5% | -1.33 | [-3.5, +0.7] | -0.0 (417) / -2.5 (462) | NULL (CI includes 0) |
| home_away|GAME|NO|away | FWD | 751 | 751 | 23 | 68.2% vs 69.2% | -2.15 | [-4.6, +0.4] | -3.4 (378) / -0.9 (373) | NULL (CI includes 0) |
| home_away|SPREAD|YES|home | FWD | 7164 | 791 | 21 | 36.2% vs 37.0% | -1.77 | [-3.4, -0.2] | -2.7 (3682) / -0.8 (3482) | NEGATIVE (CI<0) |
| home_away|SPREAD|YES|away | FWD | 3191 | 633 | 21 | 17.5% vs 18.4% | -1.83 | [-3.6, -0.0] | -1.3 (1844) / -2.5 (1347) | NEGATIVE (CI<0) |
| home_away|SPREAD|NO|home | FWD | 6836 | 790 | 21 | 60.8% vs 63.0% | -3.18 | [-4.8, -1.5] | -2.0 (3393) / -4.4 (3443) | NEGATIVE (CI<0) |
| home_away|SPREAD|NO|away | FWD | 2785 | 620 | 21 | 80.1% vs 81.8% | -2.45 | [-4.6, -0.5] | -2.9 (1525) / -1.9 (1260) | NEGATIVE (CI<0) |
| home_away|TEAMTOTAL|YES|home | FWD | 1013 | 69 | 12 | 49.6% vs 54.4% | -5.81 | [-10.8, -0.6] | -8.4 (791) / +3.6 (222) | TOO SHORT (n_days<14; cannot promote) |
| home_away|TEAMTOTAL|YES|away | FWD | 1013 | 69 | 12 | 47.3% vs 53.6% | -7.30 | [-12.3, -2.3] | -6.6 (794) / -9.7 (219) | TOO SHORT (n_days<14; cannot promote) |
| home_away|TEAMTOTAL|NO|home | FWD | 979 | 68 | 12 | 48.0% vs 48.1% | -1.20 | [-6.4, +4.0] | +1.6 (754) / -10.5 (225) | TOO SHORT (n_days<14; cannot promote) |
| home_away|TEAMTOTAL|NO|away | FWD | 974 | 68 | 12 | 48.9% vs 48.6% | -0.77 | [-5.9, +4.1] | -1.8 (749) / +2.7 (225) | TOO SHORT (n_days<14; cannot promote) |
| home_away|1HSPREAD|YES|home | FWD | 1518 | 183 | 19 | 30.1% vs 31.3% | -2.21 | [-5.5, +1.1] | -3.4 (655) / -1.3 (863) | NULL (CI includes 0) |
| home_away|1HSPREAD|YES|away | FWD | 861 | 183 | 19 | 13.1% vs 16.2% | -3.88 | [-6.6, -1.0] | -7.0 (437) / -0.6 (424) | NEGATIVE (CI<0) |
| home_away|1HSPREAD|NO|home | FWD | 1358 | 183 | 19 | 67.2% vs 69.6% | -3.41 | [-7.1, +0.1] | -2.7 (505) / -3.8 (853) | NULL (CI includes 0) |
| home_away|1HSPREAD|NO|away | FWD | 725 | 180 | 19 | 84.6% vs 85.4% | -1.52 | [-4.6, +1.6] | +1.8 (324) / -4.2 (401) | NULL (CI includes 0) |
| home_away|GAME|YES|home | LIVE | 796 | 796 | 26 | 74.1% vs 75.4% | -2.19 | [-4.5, +0.0] | -0.9 (421) / -3.7 (375) | NULL (CI includes 0) |
| home_away|GAME|YES|away | LIVE | 943 | 943 | 26 | 22.0% vs 21.9% | -0.80 | [-2.7, +1.1] | -1.7 (509) / +0.3 (434) | NULL (CI includes 0) |
| home_away|GAME|NO|home | LIVE | 947 | 947 | 26 | 21.9% vs 21.8% | -0.77 | [-2.6, +1.1] | -1.7 (511) / +0.3 (436) | NULL (CI includes 0) |
| home_away|GAME|NO|away | LIVE | 795 | 795 | 26 | 74.1% vs 75.3% | -2.13 | [-4.3, +0.0] | -0.8 (421) / -3.7 (374) | NULL (CI includes 0) |
| home_away|SPREAD|YES|home | LIVE | 8877 | 909 | 26 | 38.1% vs 40.4% | -3.39 | [-4.9, -1.8] | -3.9 (5151) / -2.8 (3726) | NEGATIVE (CI<0) |
| home_away|SPREAD|YES|away | LIVE | 2993 | 683 | 26 | 16.8% vs 17.9% | -2.02 | [-4.0, -0.1] | -4.0 (1445) / -0.1 (1548) | NEGATIVE (CI<0) |
| home_away|SPREAD|NO|home | LIVE | 8524 | 909 | 26 | 59.9% vs 61.3% | -2.39 | [-4.0, -0.8] | -2.9 (5001) / -1.7 (3523) | NEGATIVE (CI<0) |
| home_away|SPREAD|NO|away | LIVE | 2667 | 668 | 26 | 81.7% vs 83.9% | -2.96 | [-5.1, -0.9] | -1.5 (1332) / -4.4 (1335) | NEGATIVE (CI<0) |
| home_away|GAME|YES|home | BARRED | 15 | 15 | 1 | 80.0% vs 76.6% | +2.38 | [-14.5, +17.3] | +nan (0) / +2.4 (15) | TOO SHORT (n_days<14; cannot promote) |
| home_away|GAME|YES|away | BARRED | 16 | 16 | 1 | 18.8% vs 23.0% | -5.25 | [-19.5, +11.1] | +nan (0) / -5.3 (16) | TOO SHORT (n_days<14; cannot promote) |
| home_away|GAME|NO|home | BARRED | 16 | 16 | 1 | 18.8% vs 22.9% | -5.19 | [-19.4, +11.0] | +nan (0) / -5.2 (16) | TOO SHORT (n_days<14; cannot promote) |
| home_away|GAME|NO|away | BARRED | 15 | 15 | 1 | 80.0% vs 76.5% | +2.44 | [-15.0, +18.0] | +nan (0) / +2.4 (15) | TOO SHORT (n_days<14; cannot promote) |
| home_away|SPREAD|YES|home | BARRED | 147 | 16 | 1 | 35.4% vs 36.3% | -1.97 | [-13.1, +9.4] | +nan (0) / -2.0 (147) | TOO SHORT (n_days<14; cannot promote) |
| home_away|SPREAD|YES|away | BARRED | 55 | 13 | 1 | 12.7% vs 14.3% | -2.35 | [-13.2, +13.2] | +nan (0) / -2.4 (55) | TOO SHORT (n_days<14; cannot promote) |
| home_away|SPREAD|NO|home | BARRED | 133 | 16 | 1 | 60.9% vs 62.6% | -2.70 | [-15.4, +9.7] | +nan (0) / -2.7 (133) | TOO SHORT (n_days<14; cannot promote) |
| home_away|SPREAD|NO|away | BARRED | 45 | 12 | 1 | 84.4% vs 86.0% | -2.29 | [-20.5, +11.4] | +nan (0) / -2.3 (45) | TOO SHORT (n_days<14; cannot promote) |
| home_away|GAME|YES|home | HIST | 4194 | 4190 | 130 | 63.4% vs 64.3% | -2.10 | [-3.2, -1.0] | -2.1 (1848) / -2.1 (2346) | NEGATIVE (CI<0) |
| home_away|GAME|YES|away | HIST | 4417 | 4413 | 130 | 34.8% vs 35.5% | -1.92 | [-2.9, -0.9] | -1.8 (2069) / -2.0 (2348) | NEGATIVE (CI<0) |
| home_away|GAME|NO|home | HIST | 4434 | 4430 | 130 | 34.6% vs 35.0% | -1.59 | [-2.6, -0.6] | -1.4 (2087) / -1.7 (2347) | NEGATIVE (CI<0) |
| home_away|GAME|NO|away | HIST | 4220 | 4216 | 130 | 63.6% vs 64.1% | -1.74 | [-2.8, -0.7] | -1.6 (1874) / -1.9 (2346) | NEGATIVE (CI<0) |
| home_away|SPREAD|YES|home | HIST | 641 | 641 | 45 | 45.2% vs 59.1% | -15.10 | [-18.1, -12.1] | -15.1 (641) / +nan (0) | NEGATIVE (CI<0) |
| home_away|SPREAD|YES|away | HIST | 125 | 125 | 33 | 24.8% vs 46.5% | -22.96 | [-30.0, -15.9] | -23.0 (125) / +nan (0) | NEGATIVE (CI<0) |
| home_away|SPREAD|NO|home | HIST | 641 | 641 | 45 | 54.8% vs 65.2% | -11.58 | [-14.6, -8.5] | -11.6 (641) / +nan (0) | NEGATIVE (CI<0) |
| home_away|SPREAD|NO|away | HIST | 125 | 125 | 33 | 75.2% vs 82.8% | -8.34 | [-14.1, -2.9] | -8.3 (125) / +nan (0) | NEGATIVE (CI<0) |

## rest

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| rest|GAME|YES|team_rest_edge>=+2d | FWD | 376 | 376 | 23 | 44.4% vs 45.6% | -2.21 | [-5.5, +1.1] | -4.2 (137) / -1.1 (239) | NULL (CI includes 0) |
| rest|GAME|YES|team_rest_edge<=-2d | FWD | 363 | 363 | 23 | 46.8% vs 47.2% | -1.40 | [-4.7, +1.9] | +0.8 (139) / -2.8 (224) | NULL (CI includes 0) |
| rest|GAME|NO|team_rest_edge>=+2d | FWD | 364 | 364 | 23 | 47.0% vs 47.2% | -1.32 | [-4.7, +1.9] | +1.0 (139) / -2.7 (225) | NULL (CI includes 0) |
| rest|GAME|NO|team_rest_edge<=-2d | FWD | 376 | 376 | 23 | 44.4% vs 45.5% | -2.14 | [-5.5, +1.1] | -4.1 (137) / -1.0 (239) | NULL (CI includes 0) |
| rest|SPREAD|YES|team_rest_edge>=+2d | FWD | 2296 | 307 | 21 | 30.5% vs 30.4% | -0.85 | [-3.5, +1.8] | -0.5 (1070) / -1.2 (1226) | NULL (CI includes 0) |
| rest|SPREAD|YES|team_rest_edge<=-2d | FWD | 2381 | 317 | 21 | 29.6% vs 32.4% | -3.74 | [-6.4, -1.1] | -4.3 (946) / -3.4 (1435) | NEGATIVE (CI<0) |
| rest|SPREAD|NO|team_rest_edge>=+2d | FWD | 2139 | 305 | 21 | 66.4% vs 69.3% | -3.87 | [-6.7, -1.1] | -3.8 (976) / -3.9 (1163) | NEGATIVE (CI<0) |
| rest|SPREAD|NO|team_rest_edge<=-2d | FWD | 2257 | 313 | 21 | 67.3% vs 68.0% | -1.65 | [-4.3, +1.1] | -1.2 (863) / -1.9 (1394) | NULL (CI includes 0) |
| rest|TOTAL|YES|min_rest<=2d | FWD | 2603 | 164 | 21 | 50.8% vs 50.6% | -0.92 | [-4.6, +2.8] | -1.1 (1249) / -0.7 (1354) | NULL (CI includes 0) |
| rest|TOTAL|YES|min_rest>=4d | FWD | 5860 | 349 | 21 | 49.9% vs 50.7% | -2.04 | [-4.6, +0.5] | -5.2 (2796) / +0.8 (3064) | NULL (CI includes 0) |
| rest|TOTAL|NO|min_rest<=2d | FWD | 2598 | 164 | 21 | 48.9% vs 53.1% | -5.31 | [-8.9, -1.8] | -5.3 (1244) / -5.3 (1354) | NEGATIVE (CI<0) |
| rest|TOTAL|NO|min_rest>=4d | FWD | 5865 | 349 | 21 | 49.9% vs 52.4% | -3.63 | [-6.2, -1.1] | +0.3 (2794) / -7.2 (3071) | NEGATIVE (CI<0) |
| rest|TEAMTOTAL|YES|min_rest<=2d | FWD | 234 | 8 | 4 | 51.7% vs 59.5% | -8.69 | [-18.1, +0.4] | -8.9 (204) / -7.2 (30) | TOO SHORT (n_days<14; cannot promote) |
| rest|TEAMTOTAL|YES|min_rest>=4d | FWD | 1593 | 55 | 12 | 51.0% vs 55.8% | -5.73 | [-10.3, -1.4] | -8.0 (953) / -2.4 (640) | TOO SHORT (n_days<14; cannot promote) |
| rest|TEAMTOTAL|NO|min_rest<=2d | FWD | 195 | 7 | 4 | 44.1% vs 48.1% | -5.10 | [-13.2, +3.4] | -5.2 (165) / -4.7 (30) | TOO SHORT (n_days<14; cannot promote) |
| rest|TEAMTOTAL|NO|min_rest>=4d | FWD | 1603 | 55 | 12 | 45.8% vs 46.8% | -2.12 | [-6.9, +2.5] | +1.0 (943) / -6.5 (660) | TOO SHORT (n_days<14; cannot promote) |
| rest|GAME|YES|team_rest_edge>=+2d | LIVE | 260 | 260 | 22 | 51.5% vs 54.0% | -3.49 | [-7.8, +0.6] | -5.9 (87) / -2.3 (173) | NULL (CI includes 0) |
| rest|GAME|YES|team_rest_edge<=-2d | LIVE | 266 | 266 | 22 | 42.1% vs 40.9% | +0.21 | [-3.9, +4.2] | +2.6 (93) / -1.1 (173) | NULL (CI includes 0) |
| rest|GAME|NO|team_rest_edge>=+2d | LIVE | 266 | 266 | 22 | 42.1% vs 40.8% | +0.23 | [-3.8, +4.3] | +2.6 (93) / -1.0 (173) | NULL (CI includes 0) |
| rest|GAME|NO|team_rest_edge<=-2d | LIVE | 261 | 261 | 22 | 51.7% vs 54.1% | -3.42 | [-7.6, +0.8] | -5.7 (88) / -2.2 (173) | NULL (CI includes 0) |
| rest|SPREAD|YES|team_rest_edge>=+2d | LIVE | 2025 | 256 | 22 | 29.4% vs 33.5% | -5.10 | [-8.3, -1.8] | -8.4 (727) / -3.2 (1298) | NEGATIVE (CI<0) |
| rest|SPREAD|YES|team_rest_edge<=-2d | LIVE | 1604 | 244 | 22 | 27.6% vs 28.8% | -2.14 | [-5.3, +1.2] | -1.2 (493) / -2.6 (1111) | NULL (CI includes 0) |
| rest|SPREAD|NO|team_rest_edge>=+2d | LIVE | 1859 | 255 | 22 | 67.8% vs 66.5% | +0.36 | [-2.9, +3.7] | +2.5 (681) / -0.9 (1178) | NULL (CI includes 0) |
| rest|SPREAD|NO|team_rest_edge<=-2d | LIVE | 1448 | 240 | 22 | 69.8% vs 71.1% | -2.25 | [-5.7, +1.2] | -4.3 (450) / -1.3 (998) | NULL (CI includes 0) |
| rest|TOTAL|YES|min_rest<=2d | LIVE | 4449 | 268 | 25 | 51.5% vs 51.0% | -0.65 | [-3.6, +2.2] | -1.1 (1211) / -0.5 (3238) | NULL (CI includes 0) |
| rest|TOTAL|YES|min_rest>=4d | LIVE | 5289 | 318 | 22 | 50.3% vs 50.9% | -1.81 | [-4.4, +1.1] | -5.3 (2179) / +0.6 (3110) | NULL (CI includes 0) |
| rest|TOTAL|NO|min_rest<=2d | LIVE | 4440 | 268 | 25 | 48.1% vs 51.2% | -4.22 | [-7.2, -1.2] | -4.6 (1211) / -4.1 (3229) | NEGATIVE (CI<0) |
| rest|TOTAL|NO|min_rest>=4d | LIVE | 5276 | 318 | 22 | 49.4% vs 51.4% | -3.15 | [-5.9, -0.5] | -0.4 (2179) / -5.1 (3097) | NEGATIVE (CI<0) |
| rest|GAME|YES|team_rest_edge>=+2d | BARRED | 3 | 3 | 1 | 33.3% vs 53.3% | -21.42 | [-41.7, -1.2] | +nan (0) / -21.4 (3) | TOO SHORT (n_days<14; cannot promote) |
| rest|GAME|YES|team_rest_edge<=-2d | BARRED | 3 | 3 | 1 | 66.7% vs 47.7% | +17.57 | [-2.2, +37.3] | +nan (0) / +17.6 (3) | TOO SHORT (n_days<14; cannot promote) |
| rest|GAME|NO|team_rest_edge>=+2d | BARRED | 3 | 3 | 1 | 66.7% vs 47.7% | +17.57 | [-2.2, +37.3] | +nan (0) / +17.6 (3) | TOO SHORT (n_days<14; cannot promote) |
| rest|GAME|NO|team_rest_edge<=-2d | BARRED | 3 | 3 | 1 | 33.3% vs 53.3% | -21.42 | [-41.7, -1.2] | +nan (0) / -21.4 (3) | TOO SHORT (n_days<14; cannot promote) |
| rest|SPREAD|YES|team_rest_edge>=+2d | BARRED | 20 | 3 | 1 | 5.0% vs 23.3% | -19.22 | [-21.6, -15.2] | +nan (0) / -19.2 (20) | TOO SHORT (n_days<14; cannot promote) |
| rest|SPREAD|YES|team_rest_edge<=-2d | BARRED | 17 | 3 | 1 | 29.4% vs 21.2% | +7.23 | [-8.8, +23.2] | +nan (0) / +7.2 (17) | TOO SHORT (n_days<14; cannot promote) |
| rest|SPREAD|NO|team_rest_edge>=+2d | BARRED | 16 | 3 | 1 | 93.8% vs 73.8% | +19.00 | [+14.0, +22.0] | +nan (0) / +19.0 (16) | TOO SHORT (n_days<14; cannot promote) |
| rest|SPREAD|NO|team_rest_edge<=-2d | BARRED | 14 | 3 | 1 | 64.3% vs 77.1% | -13.85 | [-33.2, +5.5] | +nan (0) / -13.8 (14) | TOO SHORT (n_days<14; cannot promote) |
| rest|TOTAL|YES|min_rest<=2d | BARRED | 67 | 4 | 1 | 47.8% vs 47.6% | -0.87 | [-27.3, +25.4] | +nan (0) / -0.9 (67) | TOO SHORT (n_days<14; cannot promote) |
| rest|TOTAL|YES|min_rest>=4d | BARRED | 86 | 5 | 1 | 67.4% vs 51.5% | +14.91 | [-5.6, +33.4] | +nan (0) / +14.9 (86) | TOO SHORT (n_days<14; cannot promote) |
| rest|TOTAL|NO|min_rest<=2d | BARRED | 67 | 4 | 1 | 52.2% vs 54.8% | -3.63 | [-29.5, +22.5] | +nan (0) / -3.6 (67) | TOO SHORT (n_days<14; cannot promote) |
| rest|TOTAL|NO|min_rest>=4d | BARRED | 86 | 5 | 1 | 32.6% vs 51.1% | -19.63 | [-38.1, +1.1] | +nan (0) / -19.6 (86) | TOO SHORT (n_days<14; cannot promote) |
| rest|GAME|YES|team_rest_edge>=+2d | HIST | 1176 | 1176 | 122 | 49.7% vs 49.8% | -1.25 | [-3.2, +0.6] | -1.1 (649) / -1.5 (527) | NULL (CI includes 0) |
| rest|GAME|YES|team_rest_edge<=-2d | HIST | 1136 | 1136 | 124 | 46.3% vs 47.8% | -2.64 | [-4.7, -0.7] | -2.8 (609) / -2.5 (527) | NEGATIVE (CI<0) |
| rest|GAME|NO|team_rest_edge>=+2d | HIST | 1142 | 1142 | 124 | 46.5% vs 47.7% | -2.28 | [-4.3, -0.4] | -2.3 (615) / -2.2 (527) | NEGATIVE (CI<0) |
| rest|GAME|NO|team_rest_edge<=-2d | HIST | 1183 | 1183 | 122 | 49.5% vs 49.4% | -0.94 | [-2.9, +0.9] | -0.7 (657) / -1.3 (526) | NULL (CI includes 0) |
| rest|SPREAD|YES|team_rest_edge>=+2d | HIST | 150 | 150 | 35 | 40.7% vs 52.7% | -13.42 | [-20.1, -6.9] | -13.4 (150) / +nan (0) | NEGATIVE (CI<0) |
| rest|SPREAD|YES|team_rest_edge<=-2d | HIST | 128 | 128 | 34 | 32.8% vs 48.4% | -16.93 | [-22.5, -10.9] | -16.9 (128) / +nan (0) | NEGATIVE (CI<0) |
| rest|SPREAD|NO|team_rest_edge>=+2d | HIST | 150 | 150 | 35 | 59.3% vs 68.0% | -9.84 | [-16.2, -3.4] | -9.8 (150) / +nan (0) | NEGATIVE (CI<0) |
| rest|SPREAD|NO|team_rest_edge<=-2d | HIST | 128 | 128 | 34 | 67.2% vs 68.2% | -2.13 | [-7.1, +2.8] | -2.1 (128) / +nan (0) | NULL (CI includes 0) |
| rest|TOTAL|YES|min_rest<=2d | HIST | 170 | 170 | 34 | 50.0% vs 68.5% | -19.63 | [-26.0, -13.2] | -19.6 (170) / +nan (0) | NEGATIVE (CI<0) |
| rest|TOTAL|YES|min_rest>=4d | HIST | 397 | 397 | 41 | 45.3% vs 59.5% | -15.47 | [-19.5, -11.2] | -15.5 (397) / +nan (0) | NEGATIVE (CI<0) |
| rest|TOTAL|NO|min_rest<=2d | HIST | 170 | 170 | 34 | 50.0% vs 64.5% | -15.66 | [-21.7, -9.4] | -15.7 (170) / +nan (0) | NEGATIVE (CI<0) |
| rest|TOTAL|NO|min_rest>=4d | HIST | 397 | 397 | 41 | 54.7% vs 61.5% | -8.13 | [-12.0, -4.4] | -8.1 (397) / +nan (0) | NEGATIVE (CI<0) |

## opp_defense

| cell | dataset | n legs | n games | n_days | hit vs mean ask | r | 90% CI | early / late r (n) | label |
|---|---|---|---|---|---|---|---|---|---|
| opp_defense|SPREAD|YES|opp_weak_def | FWD | 5160 | 529 | 21 | 30.4% vs 32.2% | -2.70 | [-4.4, -1.0] | -3.4 (2553) / -2.1 (2607) | NEGATIVE (CI<0) |
| opp_defense|SPREAD|YES|opp_strong_def | FWD | 2969 | 355 | 21 | 23.9% vs 25.2% | -2.25 | [-4.5, +0.0] | -1.0 (1596) / -3.7 (1373) | NULL (CI includes 0) |
| opp_defense|SPREAD|NO|opp_weak_def | FWD | 4846 | 527 | 21 | 66.7% vs 67.4% | -1.62 | [-3.4, +0.1] | -0.6 (2301) / -2.5 (2545) | NULL (CI includes 0) |
| opp_defense|SPREAD|NO|opp_strong_def | FWD | 2685 | 352 | 21 | 73.7% vs 74.8% | -1.98 | [-4.4, +0.3] | -2.8 (1382) / -1.1 (1303) | NULL (CI includes 0) |
| opp_defense|TEAMTOTAL|YES|opp_weak_def | FWD | 527 | 33 | 10 | 53.3% vs 58.1% | -5.72 | [-12.7, +1.1] | -7.3 (285) / -3.9 (242) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|TEAMTOTAL|YES|opp_strong_def | FWD | 1352 | 69 | 14 | 49.4% vs 53.6% | -5.23 | [-9.8, -0.9] | -4.1 (967) / -8.1 (385) | NEGATIVE (CI<0) [thin: n_games<100] |
| opp_defense|TEAMTOTAL|NO|opp_weak_def | FWD | 528 | 32 | 10 | 42.0% vs 45.6% | -4.63 | [-10.9, +1.3] | -4.4 (273) / -4.9 (255) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|TEAMTOTAL|NO|opp_strong_def | FWD | 1322 | 69 | 14 | 47.4% vs 48.5% | -2.12 | [-6.6, +2.5] | -2.7 (932) / -0.8 (390) | NULL (CI includes 0) [thin: n_games<100] |
| opp_defense|TOTAL|YES|combined_weak_def | FWD | 5593 | 353 | 21 | 50.3% vs 52.3% | -3.14 | [-5.7, -0.6] | -4.1 (2865) / -2.1 (2728) | NEGATIVE (CI<0) |
| opp_defense|TOTAL|YES|combined_strong_def | FWD | 4186 | 235 | 21 | 45.1% vs 48.2% | -4.29 | [-7.4, -1.4] | -4.6 (2244) / -3.9 (1942) | NEGATIVE (CI<0) |
| opp_defense|TOTAL|NO|combined_weak_def | FWD | 5615 | 353 | 21 | 49.5% vs 50.3% | -1.93 | [-4.4, +0.5] | -0.3 (2874) / -3.7 (2741) | NULL (CI includes 0) |
| opp_defense|TOTAL|NO|combined_strong_def | FWD | 4167 | 235 | 21 | 54.7% vs 54.2% | -0.59 | [-3.6, +2.4] | +0.4 (2234) / -1.8 (1933) | NULL (CI includes 0) |
| opp_defense|SPREAD|YES|opp_weak_def | LIVE | 3296 | 346 | 17 | 30.6% vs 32.7% | -3.03 | [-5.5, -0.6] | -8.4 (153) / -2.8 (3143) | NEGATIVE (CI<0) |
| opp_defense|SPREAD|YES|opp_strong_def | LIVE | 2531 | 274 | 15 | 23.1% vs 24.5% | -2.38 | [-4.6, -0.0] | -7.0 (26) / -2.3 (2505) | NEGATIVE (CI<0) |
| opp_defense|SPREAD|NO|opp_weak_def | LIVE | 3035 | 346 | 17 | 66.5% vs 67.0% | -1.47 | [-4.0, +1.0] | +3.5 (152) / -1.7 (2883) | NULL (CI includes 0) |
| opp_defense|SPREAD|NO|opp_strong_def | LIVE | 2222 | 270 | 15 | 73.9% vs 74.8% | -1.85 | [-4.3, +0.6] | +2.6 (23) / -1.9 (2199) | NULL (CI includes 0) |
| opp_defense|TOTAL|YES|combined_weak_def | LIVE | 3015 | 188 | 15 | 51.6% vs 51.8% | -1.32 | [-4.6, +1.8] | -45.9 (16) / -1.1 (2999) | NULL (CI includes 0) |
| opp_defense|TOTAL|YES|combined_strong_def | LIVE | 3283 | 182 | 14 | 50.0% vs 49.0% | -0.20 | [-3.7, +3.3] | +nan (0) / -0.2 (3283) | NULL (CI includes 0) |
| opp_defense|TOTAL|NO|combined_weak_def | LIVE | 3019 | 188 | 15 | 48.0% vs 50.1% | -3.27 | [-6.5, -0.1] | +41.8 (16) / -3.5 (3003) | NEGATIVE (CI<0) |
| opp_defense|TOTAL|NO|combined_strong_def | LIVE | 3256 | 182 | 14 | 49.4% vs 52.6% | -4.38 | [-7.8, -1.0] | +nan (0) / -4.4 (3256) | NEGATIVE (CI<0) |
| opp_defense|SPREAD|YES|opp_weak_def | BARRED | 127 | 13 | 1 | 26.0% vs 30.3% | -5.28 | [-15.0, +5.1] | +nan (0) / -5.3 (127) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|SPREAD|YES|opp_strong_def | BARRED | 72 | 11 | 1 | 23.6% vs 29.2% | -6.49 | [-21.6, +9.5] | +nan (0) / -6.5 (72) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|SPREAD|NO|opp_weak_def | BARRED | 111 | 13 | 1 | 70.3% vs 68.3% | +1.03 | [-10.9, +12.6] | +nan (0) / +1.0 (111) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|SPREAD|NO|opp_strong_def | BARRED | 61 | 11 | 1 | 72.1% vs 68.6% | +2.65 | [-15.9, +20.4] | +nan (0) / +2.6 (61) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|TOTAL|YES|combined_weak_def | BARRED | 127 | 8 | 1 | 62.2% vs 52.8% | +8.25 | [-7.5, +22.9] | +nan (0) / +8.3 (127) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|TOTAL|YES|combined_strong_def | BARRED | 80 | 5 | 1 | 58.8% vs 45.8% | +11.83 | [-15.3, +40.9] | +nan (0) / +11.8 (80) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|TOTAL|NO|combined_weak_def | BARRED | 127 | 8 | 1 | 37.8% vs 49.6% | -12.94 | [-27.6, +3.1] | +nan (0) / -12.9 (127) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|TOTAL|NO|combined_strong_def | BARRED | 80 | 5 | 1 | 41.2% vs 56.2% | -16.03 | [-45.7, +11.3] | +nan (0) / -16.0 (80) | TOO SHORT (n_days<14; cannot promote) |
| opp_defense|SPREAD|YES|opp_weak_def | HIST | 280 | 280 | 34 | 41.1% vs 53.1% | -13.31 | [-18.0, -8.8] | -13.3 (280) / +nan (0) | NEGATIVE (CI<0) |
| opp_defense|SPREAD|YES|opp_strong_def | HIST | 180 | 180 | 30 | 35.6% vs 48.9% | -14.69 | [-20.4, -8.7] | -14.7 (180) / +nan (0) | NEGATIVE (CI<0) |
| opp_defense|SPREAD|NO|opp_weak_def | HIST | 280 | 280 | 34 | 58.9% vs 66.2% | -8.40 | [-12.9, -4.0] | -8.4 (280) / +nan (0) | NEGATIVE (CI<0) |
| opp_defense|SPREAD|NO|opp_strong_def | HIST | 179 | 179 | 30 | 64.2% vs 73.7% | -10.46 | [-15.6, -5.4] | -10.5 (179) / +nan (0) | NEGATIVE (CI<0) |
| opp_defense|TOTAL|YES|combined_weak_def | HIST | 218 | 218 | 30 | 48.6% vs 60.9% | -13.54 | [-19.0, -7.8] | -13.5 (218) / +nan (0) | NEGATIVE (CI<0) |
| opp_defense|TOTAL|YES|combined_strong_def | HIST | 191 | 191 | 27 | 47.1% vs 58.0% | -12.23 | [-17.7, -6.7] | -12.2 (191) / +nan (0) | NEGATIVE (CI<0) |
| opp_defense|TOTAL|NO|combined_weak_def | HIST | 218 | 218 | 30 | 51.4% vs 62.9% | -12.78 | [-18.2, -7.3] | -12.8 (218) / +nan (0) | NEGATIVE (CI<0) |
| opp_defense|TOTAL|NO|combined_strong_def | HIST | 191 | 191 | 27 | 52.9% vs 58.6% | -7.08 | [-12.0, -2.1] | -7.1 (191) / +nan (0) | NEGATIVE (CI<0) |
