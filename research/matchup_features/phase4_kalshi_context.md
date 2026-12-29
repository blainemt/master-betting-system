# Phase 4 add-on: context factors against Kalshi prices (logged Kalshi combo legs)

Generated 2026-12-10 09:12 PST (PT). Scripts: `p4_kalshi_legs.py` (parse + map legs), `p4_kalshi_feat.py` (features, subject side), `p4_kalshi_refs.py` (NHL referee index), `p4_kalshi_run.py`, `p4_kalshi_report.py`. Full detail in `phase4_kalshi_context.json`.

## Result
**Nothing passes** (0 PASS, 1 LEAD, 15 no edge, 0 significantly worse, 67 untestable, of 83 tests). The file has usable rows, but only for NBA and NHL player props; the game-market and NCAAB groups are too small once restricted to informative prices.

## Data
- `data/real_kalshi_combos.jsonl` read directly. One row per unique (market_ticker, side); y = 1 if the leg's side hit; baseline = the Kalshi side ask. 504 legs have slightly different asks across duplicate tickets (first non-null used).
- Legs are our own placed parlay legs, so they are **selected** (mostly high-priced favourites: median ask about 0.85). Only 0.10-0.90 asks are used ("informative").
- Ticker → game mapping by team codes: NBA 2122/2122, NHL 898/898, NCAAB 391/504 by exact abbreviation, plus 34 NCAAB totals by unique final-total match.
- Coverage (legs / games / informative legs): nba prop 1728/144/1016; nba side 112/52/102; nba team_total 165/51/125; nba total 93/51/75; ncaab side 246/98/140; ncaab total 253/95/154; nhl prop 765/105/594; nhl side 51/40/41; nhl total 82/60/66
- Referee crew indices: 339 of 701 NHL legs have the NHL crew index (history stops 2026-11-28). NBA referee crew index not available for this period (assignment history ends 2026-10-20). NCAAB has no referee index.

## Method
Same as phase 4: B1 = logistic recalibration of logit(Kalshi ask) on earlier legs; factor model adds signed factor columns. Fixed split (train ≤ Nov 30, test Dec 1-7) only exists where there are test legs; expanding daily walk-forward from the 5th distinct date; forward = Dec 8-9. Game-clustered bootstrap; one-sided improvement p; Holm over all 83 tests. Verdict rules as in `p4_report.py` (PASS needs WF CI < 0, Holm < 0.05, fixed improves, ≥ 8 evaluable nights with ≥ 60% won, ≥ 100 non-zero rows).

## Only lead: NHL props, travel
NHL props travel: WF dBrier −0.00320 [−0.00585, −0.00072], fixed −0.00443, one-sided p 0.019, but **Holm 1.00**, only 2/5 evaluable nights won, and the forward check (Dec 8-9, n=66) is **+0.0190 (worse)**. Treat as noise; not a candidate.

## NCAAB altitude-host totals vs Kalshi asks (descriptive, for the pre-registered watch)
Altitude-host total legs: 16 legs in 6 games (all asks): over hit 0.938 vs mean OVER ask 0.801, difference +0.136, game-clustered 95% CI [-0.032, +0.222]. Informative asks only: 12 legs, difference +0.158 [-0.058, +0.253]. Non-altitude total legs: -0.094. Same direction as the discovery lead, but 6 games is far too few, and these are ladder rungs from our tickets, not the closing main line. It does not satisfy the prereg's "beats our Kalshi prices" condition.

## Caveats
- Selection: legs come from tickets we chose to place, mostly overs/unders at high asks; results describe that slice, not the full Kalshi board.
- Fixed split is missing for NBA/NHL game markets and NCAAB (no Dec 1-7 legs), so those tests rest on walk-forward only and are mostly untestable.
- Ladder rungs within a game are correlated; bootstrap is clustered by game.

## All tests
| test | legs | non-zero WF rows | fixed dB | WF dBrier vs B1 [95% CI] | nights won/eval | one-sided p | Holm p | forward dB (n) | verdict |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| nba / prop / dens_3in4 | 1016 | 304 | +0.00140 | +0.00067 [-0.00073, +0.00218] | 2/5 | 0.817 | 1.00 | +0.00043 (17) | none |
| nba / prop / dens_4in6 | 1016 | 348 | -0.00102 | -0.00017 [-0.00094, +0.00068] | 2/5 | 0.340 | 1.00 | +0.00036 (17) | none |
| nba / prop / dens_5in8 | 1016 | 234 | -0.00124 | -0.00010 [-0.00079, +0.00065] | 2/5 | 0.399 | 1.00 | +0.00018 (17) | none |
| nba / prop / rest_diff | 1016 | 394 | -0.00037 | -0.00069 [-0.00229, +0.00056] | 5/8 | 0.182 | 1.00 | -0.00288 (17) | none |
| nba / prop / long_rest | 1016 | 86 | +0.00063 | +0.00082 [-0.00041, +0.00209] | 0/2 | 0.912 | 1.00 | -0.00436 (17) | untestable |
| nba / prop / travel | 1016 | 824 | -0.00041 | +0.00086 [-0.00112, +0.00306] | 3/8 | 0.790 | 1.00 | +0.00112 (17) | none |
| nba / prop / tz_cross | 1016 | 420 | -0.00031 | +0.00092 [-0.00030, +0.00245] | 4/8 | 0.935 | 1.00 | -0.00342 (17) | none |
| nba / prop / altitude | 1016 | 45 | +0.00005 | -0.00004 [-0.00086, +0.00093] | 3/5 | 0.465 | 1.00 | -0.00002 (17) | untestable |
| nba / prop / road_trip | 1016 | 824 | +0.00020 | +0.00080 [-0.00076, +0.00252] | 4/8 | 0.830 | 1.00 | +0.00333 (17) | none |
| nhl / prop / dens_3in4 | 594 | 156 | +0.00211 | +0.00007 [-0.00406, +0.00442] | 2/3 | 0.511 | 1.00 | +0.00044 (66) | none |
| nhl / prop / dens_4in6 | 594 | 117 | +0.00381 | +0.00186 [-0.00147, +0.00568] | 2/3 | 0.845 | 1.00 | +0.00758 (66) | none |
| nhl / prop / dens_5in8 | 594 | 162 | +0.00828 | +0.00324 [-0.00139, +0.00870] | 1/3 | 0.896 | 1.00 | +0.00600 (66) | none |
| nhl / prop / rest_diff | 594 | 169 | +0.00013 | +0.00109 [-0.00070, +0.00293] | 2/5 | 0.892 | 1.00 | -0.00018 (66) | none |
| nhl / prop / long_rest | 594 | 28 | -0.00026 | -0.00022 [-0.00264, +0.00183] | 1/2 | 0.420 | 1.00 | -0.00011 (66) | untestable |
| nhl / prop / travel | 594 | 415 | -0.00443 | -0.00320 [-0.00585, -0.00072] | 2/5 | 0.019 | 1.00 | +0.01898 (66) | LEAD |
| nhl / prop / tz_cross | 594 | 191 | -0.00346 | -0.00156 [-0.00458, +0.00105] | 2/5 | 0.208 | 1.00 | +0.02260 (66) | none |
| nhl / prop / altitude | 594 | 32 | -0.00021 | +0.00114 [-0.00028, +0.00321] | 0/2 | 0.900 | 1.00 | -0.00036 (66) | untestable |
| nhl / prop / road_trip | 594 | 423 | +0.00065 | +0.00031 [-0.00186, +0.00279] | 2/5 | 0.603 | 1.00 | -0.00389 (66) | none |
| nhl / prop / ref_pp_opp | 594 | 135 | +0.00002 | +0.00003 [-0.00023, +0.00032] | 1/3 | 0.586 | 1.00 | +0.00007 (66) | none |
| nhl / prop / ref_pim | 594 | 135 | -0.00003 | -0.00001 [-0.00023, +0.00018] | 2/3 | 0.424 | 1.00 | -0.00007 (66) | none |
| nba / side / dens_3in4 | 102 | 11 | - | +0.00353 [-0.00802, +0.01721] | 0/0 | 0.708 | 1.00 | -0.00492 (3) | untestable |
| nba / side / dens_4in6 | 102 | 23 | - | +0.00322 [-0.02164, +0.02842] | 0/0 | 0.599 | 1.00 | -0.00204 (3) | untestable |
| nba / side / dens_5in8 | 102 | 29 | - | +0.01246 [-0.01949, +0.04250] | 0/0 | 0.785 | 1.00 | +0.00010 (3) | untestable |
| nba / side / rest_diff | 102 | 25 | - | +0.05316 [+0.01923, +0.09582] | 0/0 | 0.997 | 1.00 | -0.01092 (3) | untestable |
| nba / side / long_rest | 102 | 5 | - | +0.00035 [-0.00011, +0.00081] | 0/0 | 0.926 | 1.00 | +0.00026 (3) | untestable |
| nba / side / travel | 102 | 51 | - | +0.01175 [-0.00140, +0.02960] | 0/0 | 0.931 | 1.00 | -0.00419 (3) | untestable |
| nba / side / tz_cross | 102 | 26 | - | -0.00017 [-0.00156, +0.00107] | 0/0 | 0.400 | 1.00 | +0.01411 (3) | untestable |
| nba / side / altitude | 102 | 5 | - | +0.00574 [-0.00026, +0.01843] | 0/0 | 0.886 | 1.00 | +0.00070 (3) | untestable |
| nba / side / road_trip | 102 | 51 | - | +0.00112 [-0.00916, +0.01521] | 0/0 | 0.571 | 1.00 | -0.01875 (3) | untestable |
| nba / total / dens_3in4 | 75 | 7 | - | +0.00566 [-0.00344, +0.01479] | 0/0 | 0.916 | 1.00 | -0.00167 (1) | untestable |
| nba / total / dens_4in6 | 75 | 17 | - | -0.00350 [-0.01154, +0.00363] | 0/0 | 0.252 | 1.00 | -0.00240 (1) | untestable |
| nba / total / dens_5in8 | 75 | 13 | - | +0.00172 [-0.00484, +0.00913] | 0/0 | 0.845 | 1.00 | -0.00083 (1) | untestable |
| nba / total / rest_level | 75 | 23 | - | -0.00171 [-0.00800, +0.00498] | 0/0 | 0.432 | 1.00 | +0.00733 (1) | untestable |
| nba / total / long_rest | 75 | 4 | - | +0.00433 [+0.00008, +0.01011] | 0/0 | 0.976 | 1.00 | -0.00328 (1) | untestable |
| nba / total / travel | 75 | 31 | - | +0.00238 [-0.00347, +0.01007] | 0/0 | 0.839 | 1.00 | +0.00144 (1) | untestable |
| nba / total / tz_cross | 75 | 19 | - | +0.00759 [-0.00856, +0.02396] | 0/0 | 0.904 | 1.00 | -0.00030 (1) | untestable |
| nba / total / altitude | 75 | 4 | - | +0.00138 [-0.00013, +0.00315] | 0/0 | 0.950 | 1.00 | -0.00019 (1) | untestable |
| nba / total / road_trip | 75 | 31 | - | +0.00586 [+0.00213, +0.01007] | 0/0 | 0.998 | 1.00 | -0.00027 (1) | untestable |
| nba / team_total / dens_3in4 | 125 | 17 | - | +0.00880 [+0.00097, +0.01844] | 0/0 | 0.976 | 1.00 | -0.00131 (2) | untestable |
| nba / team_total / dens_4in6 | 125 | 21 | - | -0.00266 [-0.00859, +0.00269] | 0/0 | 0.178 | 1.00 | +0.00928 (2) | untestable |
| nba / team_total / dens_5in8 | 125 | 30 | - | -0.00090 [-0.01113, +0.01034] | 0/0 | 0.540 | 1.00 | +0.01243 (2) | untestable |
| nba / team_total / rest_diff | 125 | 19 | - | +0.00361 [-0.00130, +0.00896] | 0/0 | 0.916 | 1.00 | +0.00270 (2) | untestable |
| nba / team_total / long_rest | 125 | 4 | - | +0.00005 [-0.00020, +0.00038] | 0/0 | 0.695 | 1.00 | -0.02568 (2) | untestable |
| nba / team_total / travel | 125 | 47 | - | +0.00898 [-0.00180, +0.02137] | 0/0 | 0.936 | 1.00 | +0.09205 (2) | untestable |
| nba / team_total / tz_cross | 125 | 26 | - | -0.00054 [-0.00935, +0.00695] | 0/0 | 0.448 | 1.00 | +0.06220 (2) | untestable |
| nba / team_total / altitude | 125 | 2 | - | -0.00009 [-0.00058, +0.00032] | 0/0 | 0.348 | 1.00 | +0.00107 (2) | untestable |
| nba / team_total / road_trip | 125 | 47 | - | +0.00059 [-0.00601, +0.00862] | 0/0 | 0.595 | 1.00 | +0.00589 (2) | untestable |
| nhl / side / dens_3in4 | 41 | 2 | - | +0.00354 [-0.01615, +0.02690] | 0/0 | 0.626 | 1.00 | +0.00035 (1) | untestable |
| nhl / side / dens_4in6 | 41 | 3 | - | +0.01930 [+0.00103, +0.03950] | 0/0 | 0.975 | 1.00 | -0.00149 (1) | untestable |
| nhl / side / dens_5in8 | 41 | 5 | - | +0.00298 [-0.00010, +0.00889] | 0/0 | 0.903 | 1.00 | -0.00126 (1) | untestable |
| nhl / side / rest_diff | 41 | 0 | - | +0.00073 [-0.00039, +0.00137] | 0/0 | 0.948 | 1.00 | +0.00033 (1) | untestable |
| nhl / side / long_rest | 41 | 0 | - | +0.00176 [-0.00118, +0.00336] | 0/0 | 0.936 | 1.00 | +0.00163 (1) | untestable |
| nhl / side / travel | 41 | 6 | - | -0.01076 [-0.05955, +0.03413] | 0/0 | 0.326 | 1.00 | -0.06547 (1) | untestable |
| nhl / side / tz_cross | 41 | 3 | - | -0.01303 [-0.04070, +0.00571] | 0/0 | 0.135 | 1.00 | -0.06936 (1) | untestable |
| nhl / side / altitude | 41 | 0 | - | +0.00066 [-0.00033, +0.00119] | 0/0 | 0.956 | 1.00 | +0.00076 (1) | untestable |
| nhl / side / road_trip | 41 | 7 | - | -0.01649 [-0.02145, -0.01280] | 0/0 | 0.000 | 0.00 | +0.01380 (1) | untestable |
| nhl / side / ref_pp_opp | 41 | 3 | - | +0.00009 [-0.00016, +0.00035] | 0/0 | 0.755 | 1.00 | -0.00003 (1) | untestable |
| nhl / side / ref_pim | 41 | 3 | - | -0.01047 [-0.03272, +0.00882] | 0/0 | 0.162 | 1.00 | -0.00562 (1) | untestable |
| nhl / total / dens_3in4 | 66 | 11 | - | +0.01750 [-0.02936, +0.07435] | 0/0 | 0.800 | 1.00 | +0.02027 (3) | untestable |
| nhl / total / dens_4in6 | 66 | 7 | - | +0.00544 [-0.00826, +0.02343] | 0/0 | 0.779 | 1.00 | +0.03316 (3) | untestable |
| nhl / total / dens_5in8 | 66 | 9 | - | -0.00489 [-0.03219, +0.02307] | 0/0 | 0.443 | 1.00 | +0.03804 (3) | untestable |
| nhl / total / rest_level | 66 | 20 | - | +0.01492 [-0.02342, +0.05928] | 0/0 | 0.776 | 1.00 | +0.01977 (3) | untestable |
| nhl / total / long_rest | 66 | 1 | - | +0.00155 [-0.00211, +0.00548] | 0/0 | 0.788 | 1.00 | -0.00096 (3) | untestable |
| nhl / total / travel | 66 | 24 | - | -0.00057 [-0.01307, +0.01194] | 0/0 | 0.468 | 1.00 | +0.00662 (3) | untestable |
| nhl / total / tz_cross | 66 | 11 | - | -0.00072 [-0.00394, +0.00228] | 0/0 | 0.348 | 1.00 | +0.00292 (3) | untestable |
| nhl / total / altitude | 66 | 1 | - | +0.00275 [-0.00004, +0.00732] | 0/0 | 0.928 | 1.00 | -0.00047 (3) | untestable |
| nhl / total / road_trip | 66 | 24 | - | +0.00225 [-0.00443, +0.00875] | 0/0 | 0.757 | 1.00 | +0.01680 (3) | untestable |
| nhl / total / ref_pp_opp | 66 | 24 | - | -0.00207 [-0.00459, -0.00011] | 0/0 | 0.038 | 1.00 | +0.00018 (3) | untestable |
| nhl / total / ref_pim | 66 | 24 | - | +0.00781 [-0.00742, +0.02430] | 0/0 | 0.854 | 1.00 | +0.00145 (3) | untestable |
| ncaab / side / dens_3in4 | 98 | 0 | - | +0.00000 [+0.00000, +0.00000] | 0/0 | 0.500 | 1.00 | +0.00000 (34) | untestable |
| ncaab / side / dens_4in6 | 98 | 0 | - | +0.00000 [+0.00000, +0.00000] | 0/0 | 0.500 | 1.00 | +0.00000 (34) | untestable |
| ncaab / side / dens_5in8 | 98 | 0 | - | +0.00000 [+0.00000, +0.00000] | 0/0 | 0.500 | 1.00 | +0.00000 (34) | untestable |
| ncaab / side / rest_diff | 98 | 8 | - | +0.00110 [-0.00452, +0.00639] | 0/0 | 0.654 | 1.00 | -0.00010 (34) | untestable |
| ncaab / side / long_rest | 98 | 4 | - | +0.03149 [+0.00222, +0.06208] | 0/0 | 0.980 | 1.00 | -0.00334 (34) | untestable |
| ncaab / side / altitude | 98 | 0 | - | -0.00023 [-0.00198, +0.00167] | 0/0 | 0.398 | 1.00 | +0.01026 (34) | untestable |
| ncaab / side / road_trip | 98 | 12 | - | -0.00769 [-0.02214, +0.00162] | 0/0 | 0.102 | 1.00 | +0.00652 (34) | untestable |
| ncaab / total / dens_3in4 | 135 | 0 | - | +0.00000 [+0.00000, +0.00000] | 0/0 | 0.500 | 1.00 | +0.00000 (54) | untestable |
| ncaab / total / dens_4in6 | 135 | 0 | - | +0.00000 [+0.00000, +0.00000] | 0/0 | 0.500 | 1.00 | +0.00000 (54) | untestable |
| ncaab / total / dens_5in8 | 135 | 0 | - | +0.00000 [+0.00000, +0.00000] | 0/0 | 0.500 | 1.00 | +0.00000 (54) | untestable |
| ncaab / total / rest_level | 135 | 9 | - | +0.00627 [-0.13569, +0.14058] | 0/0 | 0.636 | 1.00 | +0.16328 (54) | untestable |
| ncaab / total / long_rest | 135 | 8 | - | +0.00191 [-0.13714, +0.14612] | 0/0 | 0.555 | 1.00 | +0.13835 (54) | untestable |
| ncaab / total / altitude | 135 | 0 | - | -0.00517 [-0.01705, +0.00369] | 0/0 | 0.166 | 1.00 | -0.00358 (54) | untestable |
| ncaab / total / road_trip | 135 | 10 | - | +0.00086 [-0.00071, +0.00261] | 0/0 | 0.852 | 1.00 | +0.00012 (54) | untestable |
