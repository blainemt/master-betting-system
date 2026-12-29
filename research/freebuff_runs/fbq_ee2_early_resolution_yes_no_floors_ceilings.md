# EE2 — Early-Resolution YES Floors & Extreme Early-NO Ceilings Across All 6 Sports

Research only. Generated: 2026-12-28T09:47:38.089139+00:00. Holdout `max_date <= 2026-12-26`; ET slate dates from UTC; Nov 28-29 excluded; no bets, no APIs, no live wiring, no DB writes, no git actions.

**Verdict: NO EDGE / INCONCLUSIVE_DATA_GATE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Certified t>=3.0 real-fee early-resolution templates: **0**. Nothing staged for Blaine's sign-off.

## 0. Strongest counterargument first

- **No early-resolution template passes the 6-gate real-ask wall. ** Across 38 formal Kalshi period cells (NBA 1Q/1H, NHL 1P; 80-95c; 48 ET dates; spread<=5c; exact taker fee), BH q<=0.05 winners=0, Holm=0, certified=0. The top cell by ROI is still fragile and fails the train/test, BH and 2c-slippage gates; strike-level winners are underpowered (many n<50 or single-tail).
- **Player early props are not real-vig executable.** The only real player early-period quote source is NBA 1Q Dabble first-quarter lines with median overround 0.9978 (near-zero vig, no sizes). After 4.5% vig stress and a 18-test BH ledger, certified templates=0. It is diagnostic calibration only, never a taker/maker ROI or EDGE claim.
- **Four of six sports cannot be tested on early periods with local data.** NFL/MLB have no local early-period outcomes or prices; NCAAB 1H has outcomes (27,818 games) but only 18 Kalshi 1H events (coverage gate fail) and no player 1H prices; NCAAF has team quarter linescores but no early prices; NHL 1P has real team markets but no 1P player SOG/goals/points outcomes and no 3.5-goal strike.

## 1. Data coverage, splits and guardrails

| Sport / period | Early-period prices | Early outcomes | Gate status |
|---|---|---|---|
| NBA 1Q player | Dabble 1Q lines: 2,698 paired markets / 35 dates / 205 games (near-zero vig, diagnostic only) | 2026-27 ESPN summaries (344 games, 49 dates) + player_q1 78,679 valid player-games (511 dates, 4 seasons); parse validation vs player_q1 1,597 overlap rows: 4,791/4,791 exact (100%) | Formal real-fee test: INCONCLUSIVE (no real-vig executable quotes). Diagnostic only. |
| NBA 1H player | None locally | 2026-27 summaries: 7,578 player-games / 344 games / 49 dates; 2,204 locked-starter player-games | DATA_GATE for trading; base rates + scaling diagnostic only. |
| NBA 1Q/1H team | Kalshi period panel: 29,185 primary rows / 48 ET dates / 663 games; 13,182 legs in 80-98c | Settled Kalshi results (mk_*.json) | Formal real-ask test: NO EDGE; 38 cells, 0 BH/Holm/certified. |
| NCAAB 1Q/1H | Kalshi KXNCAAMB1H: 60 files / 18 events / 180 markets, only 27 settled rows | games.parquet: 27,818 completed games with halftime scores (seasons 2023-2027, 27,818 H1 non-null) | DATA_GATE (n>=50/15-date gate fail); scaling diagnostic. |
| NFL 1Q/1H | None: event_odds NFL markets are full-game only (22 files, 8 dates; no _h1/_q1 markets) | nfl_games.csv final scores only (no quarter scores); pbp_teams CSVs are team-game aggregates | DATA_GATE (no early outcomes/prices). |
| NCAAF 1Q/1H | None: event_odds NCAAF markets full-game only (25 files, 13 dates); core_odds full-game | 314 ESPN summaries with quarter linescores (team Q1/H1/final) | DATA_GATE for trading; team scaling diagnostic only. |
| NHL 1P | Kalshi 1P TOTAL/SPREAD/WINNER: 3,040 primary rows / 48 dates; 1P total strikes 0.5/1.5/2.5 only | Settled Kalshi 1P results (335 games with 1P total ladder); 500 nhl_box full-game player boxes (no 1P player splits) | Team: formal real-ask test NO EDGE; 1P player SOG/goals/points: DATA_GATE; no 3.5 strike. |
| MLB F1/F3/F5 | None locally; only afl18_unseen MLB full-game sample odds files (1320) | No local MLB box/period outcomes (research/mlb_specialist/data empty) | DATA_GATE (no early outcomes/prices). |

- **Kalshi period panel guardrails:** real pregame top-of-book bid/ask, spread<=0.05, 48 ET dates 2026-11-06..2026-12-26, max_date<=2026-12-26, Nov 28-29 excluded; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; 1c and 2c slippage stress; chronological split date 2026-12-01 (23 train dates / 25 test dates); date-clustered t and date-cluster bootstrap CIs; BH + Holm over all formal cells. No `translated_main_fair` or synthetic asks used; no maker-ROI claim.
- **Dabble guardrail:** real first-quarter book decimal quotes but median overround 0.9978 (p10 0.9962, p90 1.0010), latest-pregame capture lag median 25.2 min, no depth. All Dabble results are labeled diagnostic; vig stress multiplies de-vig fair by 1.045 before ROI; BH over templates.
- **NBA parse validation:** {'overlap_rows': 1597, 'exact_checks': 4791, 'total_checks': 4791, 'exact_rate': 1.0, 'mae_pts_reb_ast': [0.0, 0.0, 0.0]}.

## 2. Axis 1 — Horizontal: Early-YES floors and Extreme-NO ceilings

### 2A. Formal real-ask Kalshi period cells (NBA 1Q/1H, NHL 1P; 80-95c; n>=50, >=15 dates)

| Cell | n | Dates | Price | Hit | Hit-Price pp | ROI post-fee | ROI slip2c | Cluster t | BH q | Train ROI | Test ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA|1Q|TOTAL|NO|80-85 | 250 | 46 | 0.823 | 0.864 | 4.10 | 3.11% | 1.08% | 1.85 | 0.659 | 6.8% | -0.5% |
| NHL|1P|TOTAL|YES|80-85 | 92 | 35 | 0.835 | 0.870 | 3.48 | 2.81% | 0.55% | -0.22 | 0.997 | -4.3% | 7.6% |
| NBA|1H|TEAMTOTAL|YES|85-90 | 305 | 34 | 0.871 | 0.905 | 3.44 | 2.77% | 0.48% | 1.09 | 0.772 | 6.9% | 2.0% |
| NBA|1H|TEAMTOTAL|YES|90-95 | 232 | 33 | 0.916 | 0.944 | 2.82 | 1.97% | -0.19% | -0.27 | 0.997 | 3.3% | 1.8% |
| pooled80-95|NBA|1Q|TOTAL|NO | 867 | 46 | 0.877 | 0.896 | 1.94 | 0.90% | -1.23% | 1.83 | 0.659 | 4.6% | -2.4% |
| NBA|1H|TOTAL|NO|85-90 | 368 | 47 | 0.871 | 0.889 | 1.77 | 0.87% | -1.37% | 0.76 | 0.934 | 1.8% | -0.1% |
| pooled80-95|NBA|1H|TEAMTOTAL|YES | 786 | 39 | 0.869 | 0.888 | 1.91 | 0.86% | -1.26% | -0.89 | 0.997 | 1.0% | 0.8% |
| NBA|1Q|TOTAL|NO|85-90 | 272 | 46 | 0.871 | 0.886 | 1.51 | 0.58% | -1.66% | 1.31 | 0.659 | 5.9% | -4.5% |
| NBA|1H|TOTAL|NO|80-85 | 329 | 47 | 0.820 | 0.836 | 1.57 | -0.00% | -1.92% | 0.57 | 0.988 | -0.1% | 0.1% |
| pooled80-95|NBA|1H|TOTAL|NO | 1180 | 47 | 0.877 | 0.886 | 0.94 | -0.25% | -2.33% | 0.48 | 0.997 | 0.4% | -0.9% |
| NBA|1Q|TOTAL|NO|90-95 | 345 | 46 | 0.920 | 0.928 | 0.71 | -0.31% | -2.41% | 1.41 | 0.659 | 1.9% | -2.0% |
| NBA|1H|TEAMTOTAL|NO|90-95 | 254 | 42 | 0.915 | 0.921 | 0.64 | -0.39% | -2.50% | 0.72 | 0.934 | 0.5% | -0.7% |
| NBA|1H|TOTAL|NO|90-95 | 483 | 47 | 0.921 | 0.919 | -0.13 | -1.21% | -3.29% | -0.26 | 0.997 | -0.3% | -2.0% |
| NBA|1Q|TOTAL|YES|85-90 | 260 | 45 | 0.870 | 0.869 | -0.12 | -1.28% | -3.47% | -1.48 | 0.997 | -3.3% | 0.7% |
| NBA|1H|SPREAD|NO|85-90 | 752 | 47 | 0.872 | 0.870 | -0.21 | -1.37% | -3.56% | -0.87 | 0.997 | -2.3% | -0.4% |

Formal cells=38; BH q<=0.05=0; Holm p<=0.05=0; certified (BH+Holm+n/dates+train/test+t>=3+2c slippage>0)=0. The 95-98c sensitivity cells all have negative or non-significant ROI; top sensitivity is NHL|1P|SPREAD|NO|95-98 ROI -0.26% (n=56).

**Strike-level extremes (descriptive; underpowered, not BH family):**
| Strike cell | n | Dates | Hit | ROI post-fee | Cluster t |
|---|---|---|---|---|---|
| NBA|1Q|TOTAL|NO|63.5 | 76 | 36 | 0.934 | 7.69% | 2.04 |
| NBA|1H|TEAMTOTAL|YES|42.5 | 32 | 13 | 0.969 | 6.06% | 5.16 |
| NBA|1H|TOTAL|NO|135.5 | 30 | 23 | 1.000 | 5.41% | 9.40 |
| NBA|1H|TEAMTOTAL|YES|45.5 | 71 | 29 | 0.930 | 4.40% | 2.10 |
| NBA|1Q|TOTAL|NO|69.5 | 77 | 38 | 0.961 | 3.89% | 1.91 |
| NBA|1Q|TOTAL|YES|51.5 | 43 | 25 | 0.884 | 3.88% | 1.23 |
| NBA|1H|TOTAL|NO|129.5 | 92 | 39 | 0.946 | 3.61% | 1.23 |
| NBA|1H|TEAMTOTAL|NO|66.5 | 104 | 34 | 0.923 | 3.58% | 0.94 |
| NBA|1H|TOTAL|NO|131.5 | 74 | 36 | 0.959 | 3.44% | 2.07 |
| NBA|1Q|TOTAL|NO|65.5 | 117 | 43 | 0.915 | 2.96% | 1.12 |
| NBA|1H|TOTAL|NO|125.5 | 113 | 43 | 0.920 | 2.63% | 2.32 |
| NBA|1Q|TOTAL|NO|71.5 | 36 | 22 | 0.972 | 2.61% | 1.24 |

Note: the NHL 1P total ladder only quotes strikes 0.5/1.5/2.5; the requested NO Over 3.5 1P goals market does not exist in the local snapshot set. Top strike rows with n<50 or single-tail perfect hit (e.g., n=30 all-hit) are not evidence and fail the n>=50/15-date gate.

**Extreme NO ceiling / large-spread NO descriptive cells (80-97c):**
| Ceiling cell | n | Dates | Price | Hit | Hit-Price pp | ROI post-fee | Cluster t |
|---|---|---|---|---|---|---|---|
| high_strike_NO|NBA|1Q|TOTAL | 646 | 46 | 0.915 | 0.926 | 1.10 | 0.10% | 1.60 |
| high_strike_NO|NBA|1H|TOTAL | 917 | 47 | 0.920 | 0.919 | -0.08 | -1.17% | -0.09 |
| high_strike_NO|NBA|1H|TEAMTOTAL | 574 | 43 | 0.881 | 0.876 | -0.50 | -1.78% | 0.90 |
| large_spread_NO|NBA|1Q | 648 | 46 | 0.927 | 0.909 | -1.84 | -3.03% | -1.37 |
| large_spread_NO|NBA|1H | 974 | 47 | 0.941 | 0.921 | -2.01 | -3.17% | -1.79 |
| large_spread_NO|NHL|1P | 651 | 44 | 0.908 | 0.874 | -3.38 | -4.79% | -2.66 |

### 2B. NBA 1Q player YES floors & NO ceilings (Dabble near-zero-vig diagnostic + outcomes)

Matched panel: 2698 paired markets / 35 dates / 205 games; locked-starter markets=1513; stats={'points': 1458, 'rebounds': 969, 'assists': 271}.

| Template | n | Dates | Hit | Fair | Hit-Fair pp | ROI raw* | ROI vig45 | Cluster t | BH q |
|---|---|---|---|---|---|---|---|---|---|
| CEILING|NO 9+ POINTS|locked_starter | 24 | 16 | 0.625 | 0.520 | 10.48 | 20.22% | 14.98% | 0.85 | 0.770 |
| CEILING|NO 9+ POINTS|all | 24 | 16 | 0.625 | 0.520 | 10.48 | 20.22% | 14.98% | 0.85 | 0.770 |
| CEILING|NO 3+ REBOUNDS|all | 121 | 32 | 0.612 | 0.514 | 9.80 | 19.39% | 13.96% | 2.04 | 0.451 |
| CEILING|NO 4+ REBOUNDS|locked_starter | 17 | 14 | 0.588 | 0.509 | 7.94 | 15.91% | 10.63% | 0.67 | 0.770 |
| CEILING|NO 4+ REBOUNDS|all | 17 | 14 | 0.588 | 0.509 | 7.94 | 15.91% | 10.63% | 0.67 | 0.770 |
| CEILING|NO 3+ REBOUNDS|locked_starter | 87 | 32 | 0.563 | 0.512 | 5.11 | 10.25% | 5.25% | 1.56 | 0.581 |
| CEILING|NO 2+ ASSISTS|locked_starter | 193 | 34 | 0.523 | 0.509 | 1.41 | 3.02% | -1.66% | -0.10 | 0.976 |
| CEILING|NO 2+ ASSISTS|all | 243 | 34 | 0.527 | 0.513 | 1.35 | 2.88% | -1.79% | -0.60 | 0.976 |
| FLOOR|2+ REB|all | 376 | 33 | 0.479 | 0.481 | -0.24 | -0.24% | -4.78% | -1.55 | 0.976 |
| FLOOR|1+ REB|all | 455 | 35 | 0.514 | 0.518 | -0.41 | -0.56% | -5.07% | -0.82 | 0.976 |
| FLOOR|4+ PTS|all | 332 | 34 | 0.488 | 0.497 | -0.93 | -1.74% | -6.09% | -1.01 | 0.976 |
| FLOOR|1+ REB|locked_starter | 117 | 33 | 0.513 | 0.538 | -2.48 | -4.37% | -8.72% | -1.28 | 0.976 |
| CEILING|NO 8+ POINTS|locked_starter | 57 | 29 | 0.474 | 0.505 | -3.11 | -6.09% | -10.21% | -1.39 | 0.976 |
| CEILING|NO 8+ POINTS|all | 57 | 29 | 0.474 | 0.505 | -3.11 | -6.09% | -10.21% | -1.39 | 0.976 |

*Raw ROI is on near-zero-vig Dabble quotes and is NOT an EDGE/executable ROI. BH q<=0.05 across 18 templates = 0. Representative early-YES floors (locked starters): 2+ REB / 1+ AST / 4+ PTS are close to 50/50 in 1Q, not high-hit floors; high-hit floors in 1Q are instead NO ceilings on high lines (e.g., under high points/rebounds), and they show only small residual edges with wide CIs.

**Historical Q1 base rates (player_q1 2023-24..2026-27; locked Q1 starters: starter=1 & q1_minutes>=4, n~36k):**
| Template | Stat | Line | n | Hit over | Hit under | Wilson95 over | Season hit over 23-24/24-25/25-26/26-27 |
|---|---|---|---|---|---|---|---|
| 2+ PTS | points | 1.5 | 36250 | 0.816 | 0.184 | [0.812,0.820] | 0.823 / 0.811 / 0.812 / 0.841 |
| 4+ PTS | points | 3.5 | 36250 | 0.533 | 0.467 | [0.528,0.538] | 0.541 / 0.530 / 0.529 / 0.524 |
| NO 10+ PTS (under 9.5) | points | 9.5 | 36250 | 0.082 | 0.918 | [0.079,0.085] | 0.086 / 0.079 / 0.083 / 0.062 |
| NO 20+ PTS (under 19.5) | points | 19.5 | 36250 | 0.001 | 0.999 | [0.001,0.002] | 0.001 / 0.001 / 0.002 / 0.000 |
| 2+ REB | rebounds | 1.5 | 36250 | 0.445 | 0.555 | [0.439,0.450] | 0.448 / 0.447 / 0.436 / 0.463 |
| NO 10+ REB (under 9.5) | rebounds | 9.5 | 36250 | 0.000 | 1.000 | [0.000,0.000] | 0.000 / 0.000 / 0.000 / 0.000 |
| 1+ AST | assists | 0.5 | 36250 | 0.607 | 0.393 | [0.602,0.612] | 0.616 / 0.603 / 0.603 / 0.599 |
| NO 4+ AST (under 3.5) | assists | 3.5 | 36250 | 0.043 | 0.957 | [0.041,0.045] | 0.046 / 0.043 / 0.040 / 0.043 |

**2026-27 NBA 1H player base rates (summaries; locked starters):**
| 1H template | Population | n | Dates | Hit over | Hit under | Wilson95 over |
|---|---|---|---|---|---|---|
| 4+ PTS | locked_starter | 2204 | 49 | 0.819 | 0.181 | [0.803,0.835] |
| 4+ PTS | all | 7578 | 49 | 0.542 | 0.458 | [0.530,0.553] |
| 10+ PTS | locked_starter | 2204 | 49 | 0.386 | 0.614 | [0.366,0.407] |
| 10+ PTS | all | 7578 | 49 | 0.179 | 0.821 | [0.171,0.188] |
| 20+ PTS | locked_starter | 2204 | 49 | 0.034 | 0.966 | [0.027,0.042] |
| 20+ PTS | all | 7578 | 49 | 0.012 | 0.988 | [0.010,0.015] |
| 2+ REB | locked_starter | 2204 | 49 | 0.715 | 0.285 | [0.696,0.734] |
| 2+ REB | all | 7578 | 49 | 0.517 | 0.483 | [0.506,0.528] |
| 10+ REB | locked_starter | 2204 | 49 | 0.010 | 0.990 | [0.007,0.015] |
| 10+ REB | all | 7578 | 49 | 0.004 | 0.996 | [0.003,0.005] |
| 1+ AST | locked_starter | 2204 | 49 | 0.778 | 0.222 | [0.760,0.795] |
| 1+ AST | all | 7578 | 49 | 0.567 | 0.433 | [0.555,0.578] |
| 3+ AST | locked_starter | 2204 | 49 | 0.338 | 0.662 | [0.319,0.358] |
| 5+ AST | locked_starter | 2204 | 49 | 0.105 | 0.895 | [0.093,0.118] |

## 3. Axis 2 — Vertical stack integration (parametric; no live cash-out quotes)

Model: 10-leg tickets targeting 50x/100x/200x/500x/1000x; early legs priced at 0.88 (fair 0.88), late legs priced at p_late so product of leg prices=1/M; cash-out at halftime when all early legs hit with 10% haircut. Scenario `observed_cell_residual` adds +2.6pp to early-leg win probability (illustrative from best uncertified period cell hit-ask-fee, not a certified edge).

| M | n_early | n_late | Scenario | p_late | P(alive half) | EV hold | Var hold | EV cashout | Var cashout | Cashout vs hold pp |
|---|---|---|---|---|---|---|---|---|---|---|
| 50 | 0 | 10 | fair | 0.676 | 1.000 | 1.012 | 49.6 | 0.900 | 0.00 | -11.25 |
| 50 | 0 | 10 | observed_cell_residual | 0.676 | 1.000 | 1.020 | 50.0 | 0.900 | 0.00 | -12.00 |
| 50 | 1 | 9 | fair | 0.657 | 0.877 | 0.927 | 45.5 | 0.897 | 0.11 | -3.08 |
| 50 | 1 | 9 | observed_cell_residual | 0.657 | 0.906 | 0.985 | 48.3 | 0.926 | 0.09 | -5.86 |
| 50 | 2 | 8 | fair | 0.633 | 0.775 | 0.948 | 46.5 | 0.900 | 0.24 | -4.72 |
| 50 | 2 | 8 | observed_cell_residual | 0.633 | 0.823 | 1.075 | 52.6 | 0.956 | 0.20 | -11.90 |
| 100 | 0 | 10 | fair | 0.631 | 1.000 | 1.000 | 99.0 | 0.900 | 0.00 | -10.00 |
| 100 | 0 | 10 | observed_cell_residual | 0.631 | 1.000 | 0.885 | 87.7 | 0.900 | 0.00 | 1.50 |
| 100 | 1 | 9 | fair | 0.608 | 0.883 | 0.955 | 94.6 | 0.903 | 0.11 | -5.21 |
| 100 | 1 | 9 | observed_cell_residual | 0.608 | 0.907 | 1.015 | 100.5 | 0.928 | 0.09 | -8.69 |
| 100 | 2 | 8 | fair | 0.581 | 0.768 | 1.095 | 108.3 | 0.893 | 0.24 | -20.22 |
| 100 | 2 | 8 | observed_cell_residual | 0.581 | 0.821 | 1.040 | 102.9 | 0.954 | 0.20 | -8.57 |
| 1000 | 0 | 10 | fair | 0.501 | 1.000 | 0.550 | 549.7 | 0.900 | 0.00 | 35.00 |
| 1000 | 0 | 10 | observed_cell_residual | 0.501 | 1.000 | 1.150 | 1148.7 | 0.900 | 0.00 | -25.00 |
| 1000 | 1 | 9 | fair | 0.471 | 0.879 | 1.100 | 1098.8 | 0.899 | 0.11 | -20.14 |
| 1000 | 1 | 9 | observed_cell_residual | 0.471 | 0.906 | 0.500 | 499.8 | 0.927 | 0.09 | 42.69 |
| 1000 | 2 | 8 | fair | 0.435 | 0.774 | 0.900 | 899.2 | 0.899 | 0.24 | -0.08 |
| 1000 | 2 | 8 | observed_cell_residual | 0.435 | 0.816 | 0.850 | 849.3 | 0.949 | 0.20 | 9.86 |

**5-ticket ladder portfolio variance (M=50,100,200,500,1000; independent tickets):**

| Portfolio scenario | Tickets | Mean P(alive) | Var hold | SD hold | Var cashout | SD cashout |
|---|---|---|---|---|---|---|
| n_early=0|fair | 5 | 1.000 | 1335.2 | 36.5 | 0.000 | 0.000 |
| n_early=0|observed_cell_residual | 5 | 1.000 | 2100.9 | 45.8 | 0.000 | 0.000 |
| n_early=2|fair | 5 | 0.772 | 1747.4 | 41.8 | 1.190 | 1.091 |
| n_early=2|observed_cell_residual | 5 | 0.820 | 1679.9 | 41.0 | 0.997 | 0.998 |

**Same-game early/late correlation sensitivity (Gaussian copula, M=200):**

| rho | n_early | M | P(alive) | P(joint) | P(late|early) | Cashout quote|alive | Uncond EV hold | Uncond EV cashout |
|---|---|---|---|---|---|---|---|---|
| 0.0 | 1 | 200.0 | 0.882 | 0.0053 | 0.006 | 1.082 | 1.060 | 0.954 |
| 0.0 | 2 | 200.0 | 0.771 | 0.0047 | 0.006 | 1.109 | 0.950 | 0.855 |
| 0.3 | 1 | 200.0 | 0.881 | 0.0044 | 0.005 | 0.909 | 0.890 | 0.801 |
| 0.3 | 2 | 200.0 | 0.776 | 0.0062 | 0.008 | 1.426 | 1.230 | 1.107 |

Interpretation: with fair pricing, cash-out at a 10% haircut costs 10% per ticket in expected value regardless of early-leg mix; early legs mainly raise the probability of being alive at halftime and change the conditional quote, while positive same-game correlation raises the conditional cash-out value only because the early result reveals information about late legs. No prior certified edge exists to monetize this.

## 4. Axis 3 — Mirror / Inverse: does the public overpay early fireworks?

**Kalshi period TOTAL/ TEAMTOTAL high-price legs: YES (over) vs NO (under) real asks:**

| Cell | n YES | n NO | Hit YES | Hit NO | ROI YES | ROI NO | Delta ROI NO-YES pp |
|---|---|---|---|---|---|---|---|
| NBA|1Q|TOTAL|80-85 | 228 | 250 | 0.794 | 0.864 | -5.20% | 3.11% | 8.31 |
| NBA|1Q|TOTAL|90-95 | 343 | 345 | 0.889 | 0.928 | -4.54% | -0.31% | 4.23 |
| NBA|1H|TOTAL|80-85 | 326 | 329 | 0.804 | 0.836 | -3.96% | -0.00% | 3.96 |
| NBA|1H|TOTAL|85-90 | 383 | 368 | 0.859 | 0.889 | -2.52% | 0.87% | 3.39 |
| NBA|1Q|TOTAL|85-90 | 260 | 272 | 0.869 | 0.886 | -1.28% | 0.58% | 1.85 |
| NBA|1H|TOTAL|90-95 | 436 | 483 | 0.917 | 0.919 | -1.53% | -1.21% | 0.32 |
| NBA|1H|TEAMTOTAL|80-85 | 249 | 276 | 0.815 | 0.804 | -2.75% | -3.79% | -1.05 |
| NBA|1H|TEAMTOTAL|90-95 | 232 | 254 | 0.944 | 0.921 | 1.97% | -0.39% | -2.36 |
| NBA|1H|TEAMTOTAL|85-90 | 305 | 369 | 0.905 | 0.851 | 2.77% | -3.38% | -6.15 |

Mirror reads: in NBA 1Q/1H TOTAL 80-90c, the under/NO side is better than the over/YES side by roughly +2 to +8pp ROI, consistent with public overbetting early overs; however none are BH-certified and all are single-season (Nov 6-Dec 26 2026).

**NBA 1Q Dabble player props: over vs under calibration (diagnostic near-zero vig):**

| Stat | n over | n under | Over hit-fair pp | Under hit-fair pp | Delta over-under pp (date-level) | Cluster t | Over ROI vig45 | Under ROI vig45 |
|---|---|---|---|---|---|---|---|---|
| ('assists',) | 271 | 271 | -0.85 | 0.85 | 4.37 | 0.45 | -5.98% | -2.74% |
| ('points',) | 1458 | 1458 | -1.72 | 1.72 | -0.60 | -0.15 | -7.63% | -1.04% |
| ('rebounds',) | 969 | 969 | -1.65 | 1.65 | -6.84 | -1.57 | -7.47% | -1.15% |

## 5. Axis 4 — Book shortcut reverse-engineering: linear 0.25x / 0.50x scaling vs true compressed-time distributions

### 5A. NBA 1Q player (player_q1 2023-24..2026-27; locked Q1 starters)

| Stat | n | Mean ratio Q1/FG | SD ratio Q1/FG | SD ratio vs 0.25x linear | SD ratio vs sqrt-t (0.5) | Zero-inflation err pp |
|---|---|---|---|---|---|---|
| points | 36250 | 0.274 | 0.391 | 1.56 | 0.78 | 11.5 |
| rebounds | 36250 | 0.284 | 0.402 | 1.61 | 0.80 | -6.9 |
| assists | 35494 | 0.291 | 0.402 | 1.61 | 0.80 | -17.2 |

**NBA Q1 points (locked starters) — tail error pp = empirical minus model:**

| Line (over) | Empirical P | 0.25x linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 0.5 | 0.828 | 0.961 | 0.780 | -13.3 | 4.8 |
| 1.5 | 0.816 | 0.851 | 0.708 | -3.5 | 10.8 |
| 3.5 | 0.533 | 0.507 | 0.539 | 2.6 | -0.7 |
| 7.5 | 0.169 | 0.066 | 0.212 | 10.3 | -4.3 |
| 9.5 | 0.082 | 0.014 | 0.106 | 6.8 | -2.4 |

**NBA Q1 rebounds (locked starters) — tail error pp = empirical minus model:**

| Line (over) | Empirical P | 0.25x linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 0.5 | 0.749 | 0.808 | 0.690 | -5.8 | 5.9 |
| 1.5 | 0.445 | 0.330 | 0.479 | 11.4 | -3.4 |
| 2.5 | 0.225 | 0.105 | 0.274 | 12.0 | -4.8 |
| 3.5 | 0.103 | 0.025 | 0.125 | 7.8 | -2.2 |
| 9.5 | 0.000 | 0.000 | 0.000 | 0.0 | 0.0 |

**NBA Q1 assists (locked starters) — tail error pp = empirical minus model:**

| Line (over) | Empirical P | 0.25x linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 0.5 | 0.607 | 0.580 | 0.613 | 2.7 | -0.6 |
| 1.5 | 0.283 | 0.160 | 0.346 | 12.3 | -6.3 |
| 2.5 | 0.117 | 0.031 | 0.141 | 8.6 | -2.4 |
| 3.5 | 0.043 | 0.004 | 0.039 | 3.9 | 0.4 |

### 5B. NBA 1H player (2026-27 summaries; locked starters)

| Stat | n | Mean ratio 1H/FG | SD ratio 1H/FG | Zero-inflation err pp |
|---|---|---|---|---|
| points | 2204 | 0.508 | 0.575 | 3.9 |
| rebounds | 2204 | 0.520 | 0.600 | 1.1 |
| assists | 2204 | 0.526 | 0.613 | -0.9 |

**NBA 1H points (locked starters) — tail error pp:**

| Line (over) | Empirical P | 0.50x linear P | sqrt-t normal P | Err linear pp |
|---|---|---|---|---|
| 3.5 | 0.819 | 0.831 | 0.768 | -1.1 |
| 4.5 | 0.742 | 0.760 | 0.720 | -1.9 |
| 9.5 | 0.386 | 0.358 | 0.430 | 2.9 |
| 19.5 | 0.034 | 0.018 | 0.045 | 1.6 |

**NBA 1H rebounds (locked starters) — tail error pp:**

| Line (over) | Empirical P | 0.50x linear P | sqrt-t normal P | Err linear pp |
|---|---|---|---|---|
| 1.5 | 0.715 | 0.686 | 0.696 | 2.9 |
| 2.5 | 0.508 | 0.431 | 0.551 | 7.7 |
| 9.5 | 0.010 | 0.002 | 0.005 | 0.8 |

**NBA 1H assists (locked starters) — tail error pp:**

| Line (over) | Empirical P | 0.50x linear P | sqrt-t normal P | Err linear pp |
|---|---|---|---|---|
| 0.5 | 0.778 | 0.770 | 0.755 | 0.9 |
| 1.5 | 0.543 | 0.474 | 0.585 | 6.9 |
| 4.5 | 0.105 | 0.054 | 0.112 | 5.1 |

### 5C. Team-period scaling across NCAAB / NCAAF / NBA / NHL

| Series | n | Mean ratio | SD ratio | SD ratio vs linear | SD ratio vs sqrt-t |
|---|---|---|---|---|---|
| NCAAB 1H total | 27688 | 0.471 | 0.585 | 1.17 | 0.83 |
| NCAAB 1H margin | 27688 | 0.540 | 0.656 | 1.31 | 0.93 |
| NCAAF 1Q total | 261 | 0.206 | 0.426 | 1.70 | 0.85 |
| NCAAF 1H total | 261 | 0.515 | 0.701 | 1.40 | 0.99 |
| NBA team 1Q total (player_q1 sums) | 3658 | 0.252 | 0.400 | 1.60 | 0.80 |
| NBA team 1H total (summaries) | 344 | 0.499 | 0.628 | 1.26 | 0.89 |

**NCAAB 1H total (0.50x) tail errors:**

| Line (over) | Empirical P | Linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 55.5 | 0.889 | 0.975 | 0.905 | -8.6 | -1.6 |
| 60.5 | 0.773 | 0.912 | 0.827 | -13.9 | -5.4 |
| 65.5 | 0.612 | 0.781 | 0.717 | -16.9 | -10.5 |
| 70.5 | 0.431 | 0.589 | 0.581 | -15.8 | -15.0 |
| 75.5 | 0.270 | 0.381 | 0.435 | -11.1 | -16.4 |
| 80.5 | 0.149 | 0.210 | 0.297 | -6.1 | -14.8 |

**NCAAF 1H total (0.50x) tail errors:**

| Line (over) | Empirical P | Linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 14.5 | 0.839 | 0.920 | 0.830 | -8.0 | 0.9 |
| 20.5 | 0.655 | 0.693 | 0.676 | -3.8 | -2.1 |
| 24.5 | 0.517 | 0.548 | 0.550 | -3.1 | -3.2 |
| 28.5 | 0.406 | 0.356 | 0.418 | 5.0 | -1.2 |
| 34.5 | 0.222 | 0.149 | 0.240 | 7.3 | -1.8 |

**NCAAF 1Q total (0.25x) tail errors:**

| Line (over) | Empirical P | Linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 3.5 | 0.812 | 1.000 | 0.868 | -18.8 | -5.5 |
| 7.5 | 0.571 | 0.897 | 0.741 | -32.6 | -17.0 |
| 10.5 | 0.395 | 0.674 | 0.615 | -28.0 | -22.1 |
| 14.5 | 0.211 | 0.337 | 0.430 | -12.6 | -21.9 |
| 17.5 | 0.153 | 0.146 | 0.299 | 0.8 | -14.5 |

**NBA team 1Q total (0.25x) tail errors:**

| Line (over) | Empirical P | Linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 39.5 | 0.985 | 0.998 | 0.952 | -1.3 | 3.4 |
| 44.5 | 0.941 | 0.994 | 0.883 | -5.3 | 5.8 |
| 49.5 | 0.830 | 0.937 | 0.764 | -10.7 | 6.5 |
| 54.5 | 0.636 | 0.685 | 0.599 | -4.9 | 3.7 |
| 59.5 | 0.405 | 0.303 | 0.413 | 10.2 | -0.8 |
| 64.5 | 0.206 | 0.072 | 0.245 | 13.4 | -3.9 |

**NBA team 1H total (0.50x) tail errors:**

| Line (over) | Empirical P | Linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|
| 89.5 | 0.985 | 0.994 | 0.965 | -0.9 | 2.1 |
| 99.5 | 0.881 | 0.927 | 0.851 | -4.7 | 3.0 |
| 109.5 | 0.613 | 0.648 | 0.608 | -3.5 | 0.6 |
| 119.5 | 0.288 | 0.221 | 0.311 | 6.7 | -2.3 |
| 129.5 | 0.067 | 0.035 | 0.104 | 3.2 | -3.7 |
| 139.5 | 0.015 | 0.003 | 0.021 | 1.2 | -0.7 |

**NCAAB 1H by season and tempo:** seasons={"2023": {"games": 6222, "mean_h1_total": 66.84104789456767, "mean_fg_total": 142.19382835101254, "sd_ratio": 0.5822988543854993, "mean_ratio": 0.4700699648480327}, "2024": {"games": 6243, "mean_h1_total": 68.65625500560628, "mean_fg_total": 145.91029953547974, "sd_ratio": 0.5853484365018072, "mean_ratio": 0.47053741390553266}, "2025": {"games": 6292, "mean_h1_total": 68.83661792752702, "mean_fg_total": 146.33566433566435, "sd_ratio": 0.5891464359782866, "mean_ratio": 0.470402196484582}, "2026": {"games": 6300, "mean_h1_total": 70.57126984126984, "mean_fg_total": 150.10476190476192, "sd_ratio": 0.5854208087750948, "mean_ratio": 0.470146775796798}, "2027": {"games": 2631, "mean_h1_total": 71.03952869631318, "mean_fg_total": 150.2310908399848, "sd_ratio": 0.6011909577008306, "mean_ratio": 0.47286835434070906}}; tempo quartiles={"Q1": {"n": 6929, "mean_ratio": 0.47222273317961333, "sd_ratio": 0.612090469479055, "tail_err_70p5_pp": -7.158320103911098}, "Q2": {"n": 6913, "mean_ratio": 0.4697560052194212, "sd_ratio": 0.61560338098332, "tail_err_70p5_pp": -15.593808766092865}, "Q3": {"n": 6920, "mean_ratio": 0.4692007246432912, "sd_ratio": 0.6288498751827578, "tail_err_70p5_pp": -20.80924855491329}, "Q4": {"n": 6909, "mean_ratio": 0.471092484397523, "sd_ratio": 0.6317099563029219, "tail_err_70p5_pp": -19.61210015921262}}.

**NHL 1P total ladder vs 1/3 linear scaling of 500 full-game totals:**

| Strike | Games | Empirical P(over) | 1/3 linear P | sqrt-t normal P | Err linear pp | Err sqrt-t pp |
|---|---|---|---|---|---|---|
| 0.5 | 335 | 0.827 | 0.984 | 0.882 | -15.7 | -5.5 |
| 1.5 | 335 | 0.582 | 0.804 | 0.674 | -22.2 | -9.2 |
| 2.5 | 335 | 0.301 | 0.260 | 0.389 | 4.1 | -8.7 |

**Dabble actual 1Q player quotes vs 0.25x full-game same-game outcome (diagnostic):**

| Stat | Side | n | Empirical hit | Market fair | 0.25x scaled P | Market-Scaled pp | Empirical-Market pp |
|---|---|---|---|---|---|---|---|
| points | over | 1438 | 0.485 | 0.496 | 0.471 | 2.5 | -1.1 |
| points | under | 1438 | 0.515 | 0.504 | 0.471 | 3.2 | 1.1 |
| rebounds | over | 957 | 0.489 | 0.499 | 0.469 | 3.0 | -1.0 |
| rebounds | under | 957 | 0.511 | 0.501 | 0.469 | 3.2 | 1.0 |
| assists | over | 263 | 0.490 | 0.484 | 0.354 | 13.1 | 0.6 |
| assists | under | 263 | 0.510 | 0.516 | 0.354 | 16.2 | -0.6 |

Key scaling finding: true 1Q NBA distributions are more over-dispersed than 0.25x linear scaling (SD ratio ~0.39-0.40 vs 0.25 linear and 0.50 sqrt-t; mean ratio ~0.27-0.29 for starters). Linear 0.25x scaling therefore overprices low-line early floors (e.g., 1+ point, 1+ rebound) and underprices upper tails (e.g., 4+ rebounds / 4+ assists / 8+ points), which is the opposite of a simple 'scaling shortcut' edge for NO ceilings: the linear-scaled ceiling probability is too high (tail under-estimated), so buying NO at a linearly-scaled price is usually overpaying. NCAAB/NCAAF/NBA team totals and NHL 1P show the same qualitative over-dispersion/discreteness tail errors against naive linear scaling.

## 6. Axis 5 — Automation / PAPER_TEST_READY staging

- Surviving real-fee templates with BH q<=0.05, Holm p<=0.05, n>=50, >=15 ET dates, positive train+test, cluster t>=3.0 and positive after 2c slippage: **0**.
- Because 0 templates survive, no entry is staged. The existing `research/freebuff_runs/PAPER_TEST_READY.md` was not modified (it is not git-tracked but is left untouched); `research/dreamer/PAPER_TEST_READY.md` does not exist locally and all new files were kept inside `research/freebuff_runs/` per the hard safety lock.
- Closest near-misses remain watchlist-only (NBA 1H TEAMTOTAL YES 85-90c, NBA 1Q TOTAL NO 80-85c, NBA 1H TOTAL NO 85-90c), all single-season, not BH-significant, and negative or fragile after 2c slippage.

## 7. Red-team notes and limitations

- Single 2026-27 Kalshi period season (Nov 6-Dec 26 2026) for all real-ask period tests; no cross-season replay exists for Kalshi period markets. Quotes are pregame top-of-book snapshots (T-2h grid) without sizes; fills at displayed asks are not proven for size.
- NBA 1Q Dabble quotes have near-zero overround (0.9978), no depth and no vig; they cannot support an ROI/EDGE claim. The 2026-27 outcome panel covers 35 of 46 Dabble ET dates (69% game match) because summaries are missing some dates; historical player_q1 adds only Q1, not 1H, pre-2026-27. 2026-27 1H player base rates are from one season (344 games) and have no early prices.
- NCAAB 1H scaling uses 27,818 games across 2023-2027; Kalshi NCAAB 1H quotes cover only 18 events and 27 settled markets. NCAAF scaling uses 314 summaries; NFL and MLB have no local early outcomes/prices.
- No maker-fill / adverse-selection claim is made; therefore FBQ-400 maker_fill_simulator.py was not invoked for an EDGE claim. No `translated_main_fair` or synthetic-ask rows used for ROI; real Kalshi asks only for ROI; all Dabble diagnostics flagged.
- Frozen evaluator canonical checks: [{"cell": "NBA|1H|TEAMTOTAL|YES|85-90", "n": 305, "roi_post_fee": 0.027416115236965254, "brier": 0.08766163934426228, "status": "discard"}, {"cell": "NBA|1Q|TOTAL|NO|80-85", "n": 250, "roi_post_fee": 0.029632252475802673, "brier": 0.1195376, "status": "discard"}, {"cell": "NHL|1P|TOTAL|YES|80-85", "n": 92, "roi_post_fee": 0.02228406988315361, "brier": 0.11604565217391306, "status": "discard"}].

## 8. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.py`
- Full results JSON: `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.json`
- Report: `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.md`
- Append summary: `research/freebuff_runs/MASTER_FINDINGS_fbq_ee2_early_resolution_yes_no_append.md`
- No SQLite DB was opened or written; inputs read from derived JSON/parquet/pickle/CSV only. No existing git-tracked study report was overwritten. Intermediate work files (`fbq_ee2_work/`) are removed after report generation; no prediction CSV/parquet dumps are kept (no EDGE winner).
