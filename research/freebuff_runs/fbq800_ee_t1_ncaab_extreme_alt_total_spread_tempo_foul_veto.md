# FBQ-800 — NCAAB Extreme Alternate Totals & Spreads: Tempo / Efficiency / Foul / OT-Risk Vetoes

## Strongest counterargument first
NCAAB closing lines are efficient, and the parent studies FBQ-484 and FBQ-577 already found no edge from overtime-mixture and endgame-foul models. Extreme alternate-ladder asks carry large sportsbook vig (about 7-9 cents at 85-98c), and Kalshi takers pay a fee and a bid-ask spread. Any booster must beat the quoted ask after costs; the default expectation is NO EDGE. Paid-feed snapshots (KenPom, Cleaning the Glass, Basketball Index) are single 2026-12-26 captures and were not used on any pre-capture game.

**Verdict: INCONCLUSIVE.** The fixed multi-season split requires F1, F2 and F3 coverage. F2 (2025-26) has no alternate-ladder real prices in any local source, and the F1 alternate-ladder history covers only Nov 4-Dec 28 2024, so the full fixed-split coverage gate fails and the verdict is INCONCLUSIVE. The available F1 and F3 panels were fully evaluated under the dual-baseline, clustered-CI and BH/Holm rules; gate outcomes are listed below (ROI positive-CI+CI+q<=0.05 pass=False, dual-baseline model pass=False [B1 F1=True, Kalshi mid F3=False], BH-significant=93, Holm-significant=41).

## Data and method
- F1 history: Odds API `close_alts` `alternate_totals`/`alternate_spreads` (Nov 4-Dec 28 2024, 2024-25 season). American odds are converted to implied probability and de-vigged within bookmaker/market/line (or paired team lines). The event is mapped to a game by ET `slate_date` (UTC converted to America/New_York) plus unordered team pair; Nov 28-29 are excluded from fitting and scoring.
- F3 (Dec 2026): Kalshi `KXNCAAMBTOTAL` and `KXNCAAMBSPREAD` quotes from `quote_time_log` (pregame, `ask_valid`, nearest snapshot to 30 minutes before tip within 5-240 minutes), joined by ticker to settled `results.jsonl`. Real-vig book alt ladders (`kind=close`, Dec 15-24 2026) are a zero-refit secondary check. Side bid-ask width must be <= 0.06 and side ask 0.85-0.98.
- Main lines: historical/alt-ladder main line is the line whose median de-vigged probability is closest to 0.50. Kalshi main line is the `main_line_rank == 1` line at the selected snapshot. Rung distance is |line - main line| for totals and cushion distance from the main spread for spreads.
- Strictly prior features come from local `data/cbb/team_box_*.parquet` (2022-23 through 2026-27) and `games.parquet`: score-adjusted pace, offensive/defensive points per possession, net-efficiency volatility, fouls per 100 possessions, FTA rate, 3PA/FGA shot diet, prior close-game share (margin <= 8), tempo volatility, rest/back-to-back, and projected margin/OT risk. Each is a rolling prior-game average with prior-season shrinkage (k=4). Same-game box/PBP stats are never used.
- Model: heteroscedastic Gaussian survival model around the decision-time main line, fitted on training-season main-line residuals (`total - close_total`, `home_margin + close_home_spread`). The mean total and both scales depend on standardized prior features. F1 trains on 2023-24 only; F3 uses a frozen fit on 2023-24 through 2025-26 (zero refit on 2026-27).
- Vetoes: thresholds are training-season quantiles (q75 or q25; back-to-back = 1). Each cell is evaluated unvetoed, with the veto kept, with the vetoed-out group, and against a price-matched placebo drawn from the same cell with the same 1-cent ask-bin distribution (150 draws). p-values use game-clustered bootstrap/Welch tests; BH q and Holm p are computed across every cell/feature/model/ROI test reported.

## Coverage and fixed split
- F1 (train 2023-24 -> test 2024-25): 36916 booster rows, 1605 games, 51 ET dates; real-vig book alternate ladder (partial season Nov 4-Dec 28 2024).
- F2 (train 2023-24 + 2024-25 -> test 2025-26): INCONCLUSIVE. No 2025-26 alternate-ladder prices exist; `fs_parlay_legs` NCAAB has only main lines (price_source book_game_contract).
- F3 Kalshi (frozen prior fit): 7217 booster rows, 641 games, 17 ET dates (2026-12-03 to 2026-12-23); date gate PASS.
- F3 real-vig book alt ladders (secondary): 6209 booster rows, 363 games, 9 ET dates (2026-12-15 to 2026-12-23); fewer than 15 dates, secondary only.

## Hit vs price by rung distance and price band (booster panel)
### F1 real-vig alt ladder
| market | rung | price band | n | games | dates | hit | mean ask | hit-ask | ROI/$1 | loss share |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| spread | r0_10 | 85_90 | 424 | 413 | 47 | 0.8184 | 0.8570 | -0.0386 | -0.0450 | 0.1816 |
| spread | r0_10 | 90_95 | 1 | 1 | 1 | 1.0000 | 0.9055 | 0.0945 | 0.1044 | 0.0000 |
| spread | r10_15 | 85_90 | 4997 | 1169 | 49 | 0.8521 | 0.8769 | -0.0248 | -0.0284 | 0.1479 |
| spread | r10_15 | 90_95 | 4499 | 1157 | 49 | 0.8818 | 0.9167 | -0.0350 | -0.0382 | 0.1182 |
| spread | r10_15 | 95_98 | 9 | 9 | 6 | 0.8889 | 0.9526 | -0.0637 | -0.0668 | 0.1111 |
| spread | r15plus | 85_90 | 11 | 11 | 9 | 0.9091 | 0.8955 | 0.0136 | 0.0152 | 0.0909 |
| spread | r15plus | 90_95 | 1316 | 561 | 45 | 0.9050 | 0.9324 | -0.0274 | -0.0293 | 0.0950 |
| spread | r15plus | 95_98 | 2156 | 400 | 15 | 0.9337 | 0.9648 | -0.0311 | -0.0322 | 0.0663 |
| total | r0_15 | 85_90 | 4458 | 1534 | 49 | 0.8360 | 0.8646 | -0.0286 | -0.0330 | 0.1640 |
| total | r0_15 | 90_95 | 5 | 5 | 4 | 1.0000 | 0.9035 | 0.0965 | 0.1068 | 0.0000 |
| total | r15_20 | 85_90 | 5340 | 1530 | 49 | 0.8517 | 0.8842 | -0.0325 | -0.0367 | 0.1483 |
| total | r15_20 | 90_95 | 8635 | 1544 | 49 | 0.8873 | 0.9164 | -0.0291 | -0.0317 | 0.1127 |
| total | r15_20 | 95_98 | 26 | 23 | 11 | 0.8846 | 0.9533 | -0.0686 | -0.0721 | 0.1154 |
| total | r20plus | 90_95 | 1672 | 769 | 45 | 0.9001 | 0.9377 | -0.0376 | -0.0401 | 0.0999 |
| total | r20plus | 95_98 | 3367 | 471 | 15 | 0.9234 | 0.9649 | -0.0415 | -0.0430 | 0.0766 |

### F3 Kalshi
| market | rung | price band | n | games | dates | hit | mean ask | hit-ask | ROI/$1 | loss share |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| spread | r0_10 | 85_90 | 47 | 47 | 13 | 0.7447 | 0.8581 | -0.1134 | -0.1428 | 0.2553 |
| spread | r0_10 | 90_95 | 6 | 5 | 4 | 1.0000 | 0.9367 | 0.0633 | 0.0565 | 0.0000 |
| spread | r0_10 | 95_98 | 3 | 3 | 3 | 1.0000 | 0.9800 | 0.0200 | 0.0101 | 0.0000 |
| spread | r10_15 | 85_90 | 782 | 540 | 17 | 0.8632 | 0.8730 | -0.0099 | -0.0226 | 0.1368 |
| spread | r10_15 | 90_95 | 226 | 201 | 17 | 0.9204 | 0.9214 | -0.0010 | -0.0116 | 0.0796 |
| spread | r10_15 | 95_98 | 7 | 5 | 3 | 1.0000 | 0.9771 | 0.0229 | 0.0131 | 0.0000 |
| spread | r15plus | 85_90 | 40 | 38 | 13 | 0.8250 | 0.8918 | -0.0668 | -0.0841 | 0.1750 |
| spread | r15plus | 90_95 | 803 | 512 | 17 | 0.9215 | 0.9375 | -0.0160 | -0.0274 | 0.0785 |
| spread | r15plus | 95_98 | 1313 | 572 | 17 | 0.9703 | 0.9729 | -0.0026 | -0.0129 | 0.0297 |
| total | r0_15 | 85_90 | 121 | 115 | 17 | 0.8512 | 0.8549 | -0.0036 | -0.0158 | 0.1488 |
| total | r15_20 | 85_90 | 1364 | 614 | 17 | 0.8556 | 0.8744 | -0.0188 | -0.0329 | 0.1444 |
| total | r15_20 | 90_95 | 290 | 227 | 17 | 0.8828 | 0.9186 | -0.0358 | -0.0497 | 0.1172 |
| total | r20plus | 85_90 | 197 | 169 | 17 | 0.8934 | 0.8952 | -0.0018 | -0.0124 | 0.1066 |
| total | r20plus | 90_95 | 1493 | 617 | 17 | 0.9190 | 0.9302 | -0.0112 | -0.0225 | 0.0810 |
| total | r20plus | 95_98 | 525 | 338 | 17 | 0.9524 | 0.9689 | -0.0165 | -0.0270 | 0.0476 |

Calibration tables over all real-vig alt rows are in the JSON (`calibration_tables`).

## Booster accounting (unvetoed cells and veto cells)
Per-$1-staked ROI uses the exact real ask/cost; Kalshi rows use `ceil(7*p*(1-p))/100` (0.01 for 85-98c) and sportsbook rows carry no exchange fee. Full cell/veto/placebo records are in the JSON.
### F1 unvetoed cells
| cell | n | games | dates | hit | ask | hit-ask | fee | ROI/$1 | ROI CI(game) | stake$ | P/L$ | blowup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| spread|85_90|r0_10 | 424 | 413 | 47 | 0.8184 | 0.8570 | -0.0386 | 0.0000 | -0.0450 | [-0.0892,-0.0027] | 363.35 | -16.35 | 0.1816 |
| spread|85_90|r10_15 | 4997 | 1169 | 49 | 0.8521 | 0.8769 | -0.0248 | 0.0000 | -0.0284 | [-0.0439,-0.0139] | 4382.04 | -124.04 | 0.1479 |
| spread|85_90|r15plus | 11 | 11 | 9 | 0.9091 | 0.8955 | 0.0136 | 0.0000 | 0.0152 | [-0.1885,+0.1179] | 9.85 | +0.15 | 0.0909 |
| spread|90_95|r0_10 | 1 | 1 | 1 | 1.0000 | 0.9055 | 0.0945 | 0.0000 | 0.1044 | NA | 0.91 | +0.09 | 0.0000 |
| spread|90_95|r10_15 | 4499 | 1157 | 49 | 0.8818 | 0.9167 | -0.0350 | 0.0000 | -0.0382 | [-0.0528,-0.0247] | 4124.34 | -157.34 | 0.1182 |
| spread|90_95|r15plus | 1316 | 561 | 45 | 0.9050 | 0.9324 | -0.0274 | 0.0000 | -0.0293 | [-0.0545,-0.0063] | 1227.01 | -36.01 | 0.0950 |
| spread|95_98|r10_15 | 9 | 9 | 6 | 0.8889 | 0.9526 | -0.0637 | 0.0000 | -0.0668 | [-0.3001,+0.0498] | 8.57 | -0.57 | 0.1111 |
| spread|95_98|r15plus | 2156 | 400 | 15 | 0.9337 | 0.9648 | -0.0311 | 0.0000 | -0.0322 | [-0.0495,-0.0160] | 2080.03 | -67.03 | 0.0663 |
| total|85_90|r0_15 | 4458 | 1534 | 49 | 0.8360 | 0.8646 | -0.0286 | 0.0000 | -0.0330 | [-0.0472,-0.0184] | 3854.42 | -127.42 | 0.1640 |
| total|85_90|r15_20 | 5340 | 1530 | 49 | 0.8517 | 0.8842 | -0.0325 | 0.0000 | -0.0367 | [-0.0501,-0.0222] | 4721.57 | -173.57 | 0.1483 |
| total|90_95|r0_15 | 5 | 5 | 4 | 1.0000 | 0.9035 | 0.0965 | 0.0000 | 0.1068 | [+0.1024,+0.1101] | 4.52 | +0.48 | 0.0000 |
| total|90_95|r15_20 | 8635 | 1544 | 49 | 0.8873 | 0.9164 | -0.0291 | 0.0000 | -0.0317 | [-0.0436,-0.0206] | 7913.39 | -251.39 | 0.1127 |
| total|90_95|r20plus | 1672 | 769 | 45 | 0.9001 | 0.9377 | -0.0376 | 0.0000 | -0.0401 | [-0.0619,-0.0201] | 1567.87 | -62.87 | 0.0999 |
| total|95_98|r15_20 | 26 | 23 | 11 | 0.8846 | 0.9533 | -0.0686 | 0.0000 | -0.0721 | [-0.2043,+0.0488] | 24.78 | -1.78 | 0.1154 |
| total|95_98|r20plus | 3367 | 471 | 15 | 0.9234 | 0.9649 | -0.0415 | 0.0000 | -0.0430 | [-0.0594,-0.0261] | 3248.81 | -139.81 | 0.0766 |

### F1 top veto kept-cells by ROI (n>=50)
| cell | veto | n | hit | ask | ROI/$1 | ROI CI(game) | blowup | unvetoed blowup | vetoed-out hit | placebo hit (CI) | p_hit |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|
| spread|85_90|r10_15 | close_proj_margin | 3808 | 0.8616 | 0.8769 | -0.0175 | [-0.0347,-0.0001] | 0.1384 | 0.1479 | 0.8217 | 0.8522 [+0.8416,+0.8622] | 0.0107 |
| spread|95_98|r15plus | unstable_efficiency | 1493 | 0.9457 | 0.9646 | -0.0195 | [-0.0387,-0.0014] | 0.0543 | 0.0663 | 0.9065 | 0.9324 [+0.9199,+0.9444] | 0.0424 |
| spread|90_95|r15plus | close_proj_margin | 1115 | 0.9121 | 0.9314 | -0.0207 | [-0.0465,+0.0044] | 0.0879 | 0.0950 | 0.8657 | 0.9053 [+0.8897,+0.9213] | 0.1084 |
| spread|95_98|r15plus | close_proj_margin | 1641 | 0.9445 | 0.9648 | -0.0210 | [-0.0394,-0.0026] | 0.0555 | 0.0663 | 0.8990 | 0.9344 [+0.9200,+0.9452] | 0.0320 |
| spread|90_95|r15plus | unstable_efficiency | 863 | 0.9119 | 0.9330 | -0.0226 | [-0.0519,+0.0065] | 0.0881 | 0.0950 | 0.8918 | 0.9040 [+0.8823,+0.9204] | 0.4068 |
| spread|85_90|r10_15 | high_three_rate | 3363 | 0.8570 | 0.8769 | -0.0228 | [-0.0424,-0.0056] | 0.1430 | 0.1479 | 0.8421 | 0.8522 [+0.8410,+0.8641] | 0.4080 |
| spread|95_98|r15plus | high_three_rate | 1482 | 0.9426 | 0.9648 | -0.0229 | [-0.0420,-0.0052] | 0.0574 | 0.0663 | 0.9139 | 0.9334 [+0.9211,+0.9460] | 0.1465 |
| spread|95_98|r15plus | small_efficiency_gap | 1618 | 0.9425 | 0.9648 | -0.0230 | [-0.0421,-0.0042] | 0.0575 | 0.0663 | 0.9071 | 0.9338 [+0.9209,+0.9438] | 0.1216 |

### F3 Kalshi unvetoed cells
| cell | n | games | dates | hit | ask | hit-ask | fee | ROI/$1 | ROI CI(game) | stake$ | P/L$ | blowup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| spread|85_90|r0_10 | 47 | 47 | 13 | 0.7447 | 0.8581 | -0.1134 | 0.0100 | -0.1428 | [-0.2926,+0.0032] | 40.80 | -5.80 | 0.2553 |
| spread|85_90|r10_15 | 782 | 540 | 17 | 0.8632 | 0.8730 | -0.0099 | 0.0100 | -0.0226 | [-0.0506,+0.0036] | 690.53 | -15.53 | 0.1368 |
| spread|85_90|r15plus | 40 | 38 | 13 | 0.8250 | 0.8918 | -0.0668 | 0.0100 | -0.0841 | [-0.2125,+0.0299] | 36.07 | -3.07 | 0.1750 |
| spread|90_95|r0_10 | 6 | 5 | 4 | 1.0000 | 0.9367 | 0.0633 | 0.0100 | 0.0565 | [+0.0480,+0.0684] | 5.68 | +0.32 | 0.0000 |
| spread|90_95|r10_15 | 226 | 201 | 17 | 0.9204 | 0.9214 | -0.0010 | 0.0100 | -0.0116 | [-0.0511,+0.0220] | 210.49 | -2.49 | 0.0796 |
| spread|90_95|r15plus | 803 | 512 | 17 | 0.9215 | 0.9375 | -0.0160 | 0.0100 | -0.0274 | [-0.0485,-0.0083] | 760.87 | -20.87 | 0.0785 |
| spread|95_98|r0_10 | 3 | 3 | 3 | 1.0000 | 0.9800 | 0.0200 | 0.0100 | 0.0101 | [+0.0101,+0.0101] | 2.97 | +0.03 | 0.0000 |
| spread|95_98|r10_15 | 7 | 5 | 3 | 1.0000 | 0.9771 | 0.0229 | 0.0100 | 0.0131 | [+0.0101,+0.0179] | 6.91 | +0.09 | 0.0000 |
| spread|95_98|r15plus | 1313 | 572 | 17 | 0.9703 | 0.9729 | -0.0026 | 0.0100 | -0.0129 | [-0.0238,-0.0025] | 1290.57 | -16.57 | 0.0297 |
| total|85_90|r0_15 | 121 | 115 | 17 | 0.8512 | 0.8549 | -0.0036 | 0.0100 | -0.0158 | [-0.0875,+0.0512] | 104.65 | -1.65 | 0.1488 |
| total|85_90|r15_20 | 1364 | 614 | 17 | 0.8556 | 0.8744 | -0.0188 | 0.0100 | -0.0329 | [-0.0608,-0.0067] | 1206.27 | -39.27 | 0.1444 |
| total|85_90|r20plus | 197 | 169 | 17 | 0.8934 | 0.8952 | -0.0018 | 0.0100 | -0.0124 | [-0.0618,+0.0333] | 178.32 | -2.32 | 0.1066 |
| total|90_95|r15_20 | 290 | 227 | 17 | 0.8828 | 0.9186 | -0.0358 | 0.0100 | -0.0497 | [-0.0970,-0.0091] | 269.28 | -13.28 | 0.1172 |
| total|90_95|r20plus | 1493 | 617 | 17 | 0.9190 | 0.9302 | -0.0112 | 0.0100 | -0.0225 | [-0.0416,-0.0055] | 1403.66 | -31.66 | 0.0810 |
| total|95_98|r20plus | 525 | 338 | 17 | 0.9524 | 0.9689 | -0.0165 | 0.0100 | -0.0270 | [-0.0514,-0.0057] | 513.90 | -13.90 | 0.0476 |

### F3 Kalshi top veto kept-cells by ROI (n>=50)
| cell | veto | n | hit | ask | ROI/$1 | ROI CI(game) | blowup | unvetoed blowup | vetoed-out hit | placebo hit (CI) | p_hit |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|
| spread|90_95|r10_15 | high_three_rate | 132 | 0.9470 | 0.9211 | 0.0172 | [-0.0290,+0.0559] | 0.0530 | 0.0796 | 0.8876 | 0.9246 [+0.8767,+0.9697] | 0.0951 |
| total|85_90|r0_15 | high_three_rate | 65 | 0.8769 | 0.8562 | 0.0125 | [-0.0896,+0.1000] | 0.1231 | 0.1488 | 0.8182 | 0.8477 [+0.7692,+0.9385] | 0.4800 |
| total|85_90|r20plus | unstable_efficiency | 89 | 0.9101 | 0.8957 | 0.0052 | [-0.0621,+0.0661] | 0.0899 | 0.1066 | 0.8700 | 0.8882 [+0.8315,+0.9357] | 0.2703 |
| total|85_90|r20plus | small_efficiency_gap | 157 | 0.9045 | 0.8955 | -0.0006 | [-0.0549,+0.0476] | 0.0955 | 0.1066 | 0.8125 | 0.8905 [+0.8390,+0.9363] | 0.2755 |
| total|85_90|r0_15 | high_pace_vol | 88 | 0.8636 | 0.8543 | -0.0009 | [-0.0778,+0.0787] | 0.1364 | 0.1488 | 0.8125 | 0.8461 [+0.7727,+0.9091] | 0.3993 |
| spread|90_95|r10_15 | high_tempo | 162 | 0.9259 | 0.9218 | -0.0059 | [-0.0499,+0.0340] | 0.0741 | 0.0796 | 0.9153 | 0.9202 [+0.8872,+0.9630] | 0.7051 |
| total|85_90|r20plus | close_proj_margin | 159 | 0.8994 | 0.8956 | -0.0063 | [-0.0608,+0.0428] | 0.1006 | 0.1066 | 0.8333 | 0.8890 [+0.8410,+0.9263] | 0.3742 |
| total|85_90|r0_15 | high_close_share | 106 | 0.8585 | 0.8551 | -0.0078 | [-0.0893,+0.0611] | 0.1415 | 0.1488 | 0.7857 | 0.8543 [+0.7830,+0.9151] | 0.5606 |

### F3 book unvetoed cells
| cell | n | games | dates | hit | ask | hit-ask | fee | ROI/$1 | ROI CI(game) | stake$ | P/L$ | blowup |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| spread|85_90|r0_10 | 32 | 32 | 8 | 0.9062 | 0.8575 | 0.0488 | 0.0000 | 0.0565 | [-0.0560,+0.1657] | 27.44 | +1.56 | 0.0938 |
| spread|85_90|r10_15 | 1814 | 362 | 9 | 0.8517 | 0.8792 | -0.0275 | 0.0000 | -0.0313 | [-0.0592,-0.0040] | 1594.93 | -49.93 | 0.1483 |
| spread|85_90|r15plus | 74 | 53 | 8 | 0.8649 | 0.8965 | -0.0316 | 0.0000 | -0.0352 | [-0.1371,+0.0531] | 66.34 | -2.34 | 0.1351 |
| spread|90_95|r10_15 | 569 | 317 | 9 | 0.8787 | 0.9130 | -0.0343 | 0.0000 | -0.0375 | [-0.0672,-0.0075] | 519.49 | -19.49 | 0.1213 |
| spread|90_95|r15plus | 198 | 129 | 9 | 0.8636 | 0.9145 | -0.0509 | 0.0000 | -0.0556 | [-0.1237,+0.0013] | 181.08 | -10.08 | 0.1364 |
| total|85_90|r0_15 | 594 | 288 | 9 | 0.8131 | 0.8635 | -0.0503 | 0.0000 | -0.0583 | [-0.0997,-0.0184] | 512.90 | -29.90 | 0.1869 |
| total|85_90|r15_20 | 1934 | 330 | 9 | 0.8444 | 0.8858 | -0.0414 | 0.0000 | -0.0467 | [-0.0769,-0.0197] | 1713.04 | -80.04 | 0.1556 |
| total|85_90|r20plus | 7 | 7 | 3 | 1.0000 | 0.9000 | 0.1000 | 0.0000 | 0.1111 | [+0.1111,+0.1111] | 6.30 | +0.70 | 0.0000 |
| total|90_95|r15_20 | 857 | 327 | 9 | 0.8798 | 0.9135 | -0.0337 | 0.0000 | -0.0369 | [-0.0669,-0.0097] | 782.85 | -28.85 | 0.1202 |
| total|90_95|r20plus | 130 | 97 | 9 | 0.9231 | 0.9179 | 0.0052 | 0.0000 | 0.0058 | [-0.0554,+0.0579] | 119.33 | +0.67 | 0.0769 |

### F3 book top veto kept-cells by ROI (n>=50)
| cell | veto | n | hit | ask | ROI/$1 | ROI CI(game) | blowup | unvetoed blowup | vetoed-out hit | placebo hit (CI) | p_hit |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|
| total|90_95|r20plus | high_pace_vol | 82 | 0.9634 | 0.9173 | 0.0504 | [+0.0022,+0.0900] | 0.0366 | 0.0769 | 0.8542 | 0.9233 [+0.8659,+0.9756] | 0.1627 |
| total|90_95|r20plus | close_proj_margin | 98 | 0.9592 | 0.9179 | 0.0451 | [-0.0048,+0.0794] | 0.0408 | 0.0769 | 0.8125 | 0.9205 [+0.8543,+0.9694] | 0.2649 |
| total|90_95|r20plus | unstable_efficiency | 60 | 0.9333 | 0.9172 | 0.0178 | [-0.0652,+0.0750] | 0.0667 | 0.0769 | 0.9143 | 0.9259 [+0.8500,+0.9833] | 0.6123 |
| total|90_95|r20plus | high_tempo | 52 | 0.9231 | 0.9193 | 0.0042 | [-0.0834,+0.0679] | 0.0769 | 0.0769 | 0.9231 | 0.9169 [+0.8409,+0.9808] | 0.9233 |
| total|90_95|r20plus | high_close_share | 116 | 0.9138 | 0.9180 | -0.0045 | [-0.0770,+0.0523] | 0.0862 | 0.0769 | 1.0000 | 0.9214 [+0.8793,+0.9655] | 0.0034 |
| total|90_95|r20plus | small_efficiency_gap | 93 | 0.9032 | 0.9187 | -0.0167 | [-0.0961,+0.0547] | 0.0968 | 0.0769 | 0.9730 | 0.9213 [+0.8680,+0.9677] | 0.2001 |
| spread|90_95|r10_15 | small_efficiency_gap | 436 | 0.8945 | 0.9129 | -0.0203 | [-0.0521,+0.0098] | 0.1055 | 0.1213 | 0.8271 | 0.8773 [+0.8486,+0.9043] | 0.1495 |
| spread|85_90|r10_15 | small_efficiency_gap | 1471 | 0.8600 | 0.8792 | -0.0218 | [-0.0505,+0.0068] | 0.1400 | 0.1483 | 0.8163 | 0.8519 [+0.8319,+0.8703] | 0.1501 |

## Feature discovery and multiplicity
New strictly-prior candidate variables tested walk-forward: three_rate, close_share, pace_vol, b2b_any (shot-diet 3PA/FGA, prior close-game share, tempo volatility, back-to-back). Feature-level and cell-level tests are pooled in `multiplicity.tests` (581 tests): BH q<=0.05 significant = 93, Holm significant = 41. 93 test(s) have BH q<=0.05; check multiplicity.tests, dual-baseline and ROI gates before any claim.

### F1 feature tests
| feature | high n | low n | high hit | low hit | delta hit | p_raw |
|---|---:|---:|---:|---:|---:|---:|
| tempo | 11548 | 25368 | 0.8826 | 0.8744 | 0.0082 | 0.4057 |
| foul_rate | 9937 | 26979 | 0.8844 | 0.8742 | 0.0101 | 0.1539 |
| proj_margin_abs | 9152 | 27764 | 0.8708 | 0.8790 | -0.0081 | 0.7733 |
| eff_vol | 14672 | 22244 | 0.8701 | 0.8815 | -0.0114 | 0.3665 |
| eff_gap | 9047 | 27869 | 0.8783 | 0.8765 | 0.0018 | 0.6566 |
| three_rate | 12091 | 24825 | 0.8731 | 0.8788 | -0.0057 | 0.7573 |
| close_share | 7109 | 29807 | 0.8695 | 0.8788 | -0.0093 | 0.1498 |
| pace_vol | 8474 | 28442 | 0.8757 | 0.8773 | -0.0016 | 0.6198 |
| b2b_any | 2915 | 34001 | 0.8429 | 0.8799 | -0.0370 | 0.0333 |

### F3 Kalshi feature tests
| feature | high n | low n | high hit | low hit | delta hit | p_raw |
|---|---:|---:|---:|---:|---:|---:|
| tempo | 1902 | 5098 | 0.9075 | 0.9082 | -0.0007 | 0.8372 |
| foul_rate | 2684 | 4316 | 0.9113 | 0.9059 | 0.0054 | 0.7854 |
| proj_margin_abs | 1308 | 5692 | 0.9029 | 0.9092 | -0.0063 | 0.8417 |
| eff_vol | 3647 | 3353 | 0.9169 | 0.8983 | 0.0186 | 0.0898 |
| eff_gap | 1540 | 5460 | 0.8955 | 0.9115 | -0.0161 | 0.3207 |
| three_rate | 2981 | 4019 | 0.9101 | 0.9064 | 0.0037 | 0.6159 |
| close_share | 897 | 6103 | 0.9130 | 0.9073 | 0.0058 | 0.7224 |
| pace_vol | 2232 | 4768 | 0.9050 | 0.9094 | -0.0044 | 0.3619 |
| b2b_any | 128 | 6872 | 0.9141 | 0.9079 | 0.0062 | 0.7505 |

### F3 book feature tests
| feature | high n | low n | high hit | low hit | delta hit | p_raw |
|---|---:|---:|---:|---:|---:|---:|
| tempo | 1615 | 4594 | 0.8632 | 0.8515 | 0.0116 | 0.5240 |
| foul_rate | 2258 | 3951 | 0.8499 | 0.8573 | -0.0074 | 0.6869 |
| proj_margin_abs | 1216 | 4993 | 0.8520 | 0.8552 | -0.0032 | 0.8384 |
| eff_vol | 3442 | 2767 | 0.8594 | 0.8486 | 0.0108 | 0.4298 |
| eff_gap | 1167 | 5042 | 0.8320 | 0.8598 | -0.0277 | 0.1311 |
| three_rate | 2750 | 3459 | 0.8571 | 0.8526 | 0.0045 | 0.9816 |
| close_share | 684 | 5525 | 0.8670 | 0.8530 | 0.0139 | 0.4533 |
| pace_vol | 2085 | 4124 | 0.8523 | 0.8557 | -0.0034 | 0.8562 |
| b2b_any | 54 | 6155 | 0.8889 | 0.8543 | 0.0346 | 0.7278 |

## Dual-baseline Brier / log-loss comparison
| fold | label | n | dBrier (model-baseline) | CI(game) | dBrier CI(date) | dLogLoss | p_Brier |
|---|---|---:|---:|---|---|---:|---:|
| F1 | F1:all_booster_rows | 36916 | -0.0017 | [-0.0023,-0.0010] | [-0.0023,-0.0011] | -0.0064 | 0.0000 |
| F1 | F1:cell:spread|85_90|r0_10 | 424 | -0.0013 | [-0.0035,+0.0009] | [-0.0039,+0.0012] | -0.0040 | 0.2691 |
| F1 | F1:cell:spread|85_90|r10_15 | 4997 | -0.0025 | [-0.0042,-0.0010] | [-0.0037,-0.0013] | -0.0085 | 0.0019 |
| F1 | F1:cell:spread|90_95|r10_15 | 4499 | -0.0019 | [-0.0032,-0.0004] | [-0.0033,-0.0003] | -0.0076 | 0.0076 |
| F1 | F1:cell:spread|90_95|r15plus | 1316 | -0.0020 | [-0.0055,+0.0020] | [-0.0065,+0.0026] | -0.0068 | 0.2960 |
| F1 | F1:cell:spread|95_98|r15plus | 2156 | -0.0023 | [-0.0046,-0.0000] | [-0.0043,-0.0001] | -0.0110 | 0.0306 |
| F1 | F1:cell:total|85_90|r0_15 | 4458 | -0.0007 | [-0.0016,+0.0001] | [-0.0016,+0.0001] | -0.0023 | 0.0804 |
| F1 | F1:cell:total|85_90|r15_20 | 5340 | -0.0014 | [-0.0021,-0.0006] | [-0.0021,-0.0007] | -0.0047 | 0.0005 |
| F1 | F1:cell:total|90_95|r15_20 | 8635 | -0.0016 | [-0.0023,-0.0009] | [-0.0023,-0.0010] | -0.0063 | 0.0000 |
| F1 | F1:cell:total|90_95|r20plus | 1672 | -0.0016 | [-0.0031,-0.0001] | [-0.0030,-0.0002] | -0.0070 | 0.0481 |
| F1 | F1:cell:total|95_98|r20plus | 3367 | -0.0013 | [-0.0027,-0.0000] | [-0.0024,-0.0001] | -0.0068 | 0.0524 |
| F3 | F3:all_booster_rows | 7000 | 0.0008 | [+0.0002,+0.0016] | [+0.0005,+0.0013] | 0.0033 | 0.0159 |
| F3_book | F3_book:all_booster_rows | 6209 | -0.0001 | [-0.0012,+0.0012] | [-0.0019,+0.0020] | 0.0004 | 0.9277 |

## Gate checks
- Coverage gate (F2 alt ladder + F3 >=15 ET dates): FAIL (F2 alt ladder available=False, F3 Kalshi dates=17).
- Positive fee-adjusted taker ROI with game-clustered CI lower bound > 0 and BH q<=0.05: FAIL (raw CI pass=True; best secondary F3_book cell ROI q_bh=0.1053).
- Model beats BOTH baselines on Brier with clustered CI: FAIL (B1_market_close F1 pass=True; Kalshi mid F3 pass=False).
- Multiplicity: 93 BH-significant tests, 41 Holm-significant tests across 581 tests.
- Best F1 veto cell by ROI: spread|85_90|r10_15 / close_proj_margin n=3808 hit=0.8616 ask=0.8769 ROI=-0.0175 CI=[-0.0347,-0.0001] blowup=0.1384.
- Best F3 veto cell by ROI: spread|90_95|r10_15 / high_three_rate n=132 hit=0.9470 ask=0.9211 ROI=0.0172 CI=[-0.0290,+0.0559] blowup=0.0530.
- Best F3_book veto cell by ROI: total|90_95|r20plus / high_pace_vol n=82 hit=0.9634 ask=0.9173 ROI=0.0504 CI=[+0.0022,+0.0900] blowup=0.0366.

## Financials (dollars)
- F1 booster panel: stake $33531.47, P/L $-1157.47, ROI per $1 staked -0.0344.
- F3 Kalshi booster panel: stake $6720.97, P/L $-165.97, ROI per $1 staked -0.0250.
- F3 book secondary booster panel: stake $5523.70, P/L $-217.70, ROI per $1 staked -0.0394.

## Guardrails and hygiene
- No `translated_main_fair` zero-vig rows; no synthetic-ask ROI claim. Real-vig book alternate ladders and real Kalshi asks only.
- ET slate-date conversion applied before all joins; Nov 28-29 excluded; F3 Kalshi uses multi-date quote_time_log + settled results.jsonl.
- No maker-ROI claim and no maker simulation (no maker-priced ROI/EDGE).
- No SQLite opened, no bets/Trading APIs/RFQs, no live files/processes modified, no git commit/push; paid-feed snapshots not used.
- Raw prediction CSV written during collect then removed per disk hygiene because the verdict is INCONCLUSIVE (not EDGE/DEPLOYABLE FIX); compact metrics JSON retains all evaluation results.
