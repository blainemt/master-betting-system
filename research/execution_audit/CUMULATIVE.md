# Execution audit: cumulative

Generated Dec 28 2026 07:55 PM PT by research/execution_audit/execution_audit.py (read-only). fill/fair = all-in multiple / posted multiple (fair (a) = product of side-specific leg asks). Target 0.85. Rule start Dec 09 01:10 AM PT. CI = 95% bootstrap of the median, clustered by wave (slate date + placer source); iid CI beside it. Not-credible legacy rows excluded (see per-date files).

## pre-rule, all graded fills: n = 146

### by stake (all-in $)

| bucket | n | waves | median fill/fair | 95% CI (wave-clustered) | 95% CI (iid) | share >= 0.85 | median % of posted size filled (n known) | staked $ | settled | won | P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <$1.10 | 118 | 26 | 0.568 | [0.499, 0.669] | [0.517, 0.625] | 0.186 | 1.000 (66) | 118.97 | 118 | 1 | -117.08 |
| $1.10-$2.00 | 23 | 11 | 0.372 | [0.216, 0.82] | [0.262, 0.759] | 0.217 | 1.000 (1) | 33.02 | 23 | 2 | -20.3 |
| >=$2.00 | 5 | 3 | 0.799 | [0.435, 0.964] | [0.414, 0.964] | 0.4 | 1.000 (2) | 11.69 | 5 | 0 | -11.69 |
| ALL | 146 | 35 | 0.547 | [0.467, 0.669] | [0.513, 0.599] | 0.199 | 1.000 (69) | 163.67 | 146 | 3 | -149.06 |

### by posted payout multiple

| bucket | n | waves | median fill/fair | 95% CI (wave-clustered) | 95% CI (iid) | share >= 0.85 | median % of posted size filled (n known) | staked $ | settled | won | P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <25x | 19 | 12 | 0.964 | [0.799, 0.983] | [0.82, 0.983] | 0.684 | 1.000 (3) | 25.6 | 19 | 3 | -10.99 |
| 25-100x | 26 | 11 | 0.682 | [0.395, 0.877] | [0.409, 0.849] | 0.308 | 1.000 (17) | 30.7 | 26 | 0 | -30.7 |
| 100-300x | 37 | 13 | 0.587 | [0.518, 0.772] | [0.545, 0.669] | 0.162 | 1.000 (22) | 39.74 | 37 | 0 | -39.74 |
| 300-1000x | 26 | 14 | 0.615 | [0.435, 0.665] | [0.435, 0.686] | 0.077 | 1.000 (14) | 28.14 | 26 | 0 | -28.14 |
| >=1000x | 38 | 16 | 0.347 | [0.214, 0.476] | [0.214, 0.463] | 0.0 | 1.000 (13) | 39.48 | 38 | 0 | -39.48 |
| ALL | 146 | 35 | 0.547 | [0.467, 0.669] | [0.513, 0.599] | 0.199 | 1.000 (69) | 163.67 | 146 | 3 | -149.06 |

Expected value given up vs posted: $70.08 on $163.67 staked. Median quote age at fill 12.5 s (n 69). Execution slippage vs the maker quote: [(0.0, 69)] (dollars/contract: count).

## pre-rule, full-receipt fills only (legs logged, Dec 1+): n = 80

### by stake (all-in $)

| bucket | n | waves | median fill/fair | 95% CI (wave-clustered) | 95% CI (iid) | share >= 0.85 | median % of posted size filled (n known) | staked $ | settled | won | P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <$1.10 | 76 | 10 | 0.599 | [0.542, 0.869] | [0.556, 0.678] | 0.237 | 1.000 (66) | 79.45 | 76 | 1 | -77.56 |
| $1.10-$2.00 | 0 | | | | | | | | | | |
| >=$2.00 | 4 | 2 | 0.617 | n/a (<3 waves) | [0.414, 0.877] | 0.25 | 1.000 (1) | 9.19 | 4 | 0 | -9.19 |
| ALL | 80 | 10 | 0.599 | [0.53, 0.862] | [0.549, 0.678] | 0.237 | 1.000 (67) | 88.64 | 80 | 1 | -86.75 |

### by posted payout multiple

| bucket | n | waves | median fill/fair | 95% CI (wave-clustered) | 95% CI (iid) | share >= 0.85 | median % of posted size filled (n known) | staked $ | settled | won | P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <25x | 7 | 5 | 0.983 | [0.799, 1.083] | [0.917, 0.986] | 0.857 | 1.000 (2) | 8.51 | 7 | 1 | -6.62 |
| 25-100x | 19 | 6 | 0.686 | [0.414, 0.928] | [0.414, 0.877] | 0.368 | 1.000 (17) | 22.5 | 19 | 0 | -22.5 |
| 100-300x | 23 | 6 | 0.589 | [0.572, 0.868] | [0.572, 0.669] | 0.174 | 1.000 (21) | 24.15 | 23 | 0 | -24.15 |
| 300-1000x | 17 | 7 | 0.647 | [0.435, 0.696] | [0.435, 0.71] | 0.118 | 1.000 (14) | 18.93 | 17 | 0 | -18.93 |
| >=1000x | 14 | 4 | 0.488 | [0.442, 0.562] | [0.154, 0.517] | 0.0 | 1.000 (13) | 14.56 | 14 | 0 | -14.56 |
| ALL | 80 | 10 | 0.599 | [0.53, 0.862] | [0.549, 0.678] | 0.237 | 1.000 (67) | 88.64 | 80 | 1 | -86.75 |

Expected value given up vs posted: $32.76 on $88.64 staked. Median quote age at fill 12.4 s (n 67). Execution slippage vs the maker quote: [(0.0, 67)] (dollars/contract: count).

## post-rule (0.85 requote target): n = 245

### by stake (all-in $)

| bucket | n | waves | median fill/fair | 95% CI (wave-clustered) | 95% CI (iid) | share >= 0.85 | median % of posted size filled (n known) | staked $ | settled | won | P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <$1.10 | 69 | 22 | 0.613 | [0.485, 0.748] | [0.51, 0.696] | 0.232 | 1.000 (15) | 69.33 | 69 | 0 | -69.33 |
| $1.10-$2.00 | 56 | 13 | 0.604 | [0.374, 0.726] | [0.458, 0.689] | 0.196 | 1.000 (31) | 81.87 | 56 | 0 | -81.87 |
| >=$2.00 | 120 | 21 | 0.606 | [0.438, 0.811] | [0.531, 0.703] | 0.225 | 1.000 (117) | 481.03 | 109 | 8 | 417.04 |
| ALL | 245 | 51 | 0.605 | [0.51, 0.711] | [0.534, 0.653] | 0.22 | 1.000 (163) | 632.22 | 234 | 8 | 265.85 |

### by posted payout multiple

| bucket | n | waves | median fill/fair | 95% CI (wave-clustered) | 95% CI (iid) | share >= 0.85 | median % of posted size filled (n known) | staked $ | settled | won | P&L $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| <25x | 27 | 12 | 0.959 | [0.909, 0.977] | [0.934, 0.977] | 0.778 | 1.000 (22) | 68.29 | 27 | 2 | -51.18 |
| 25-100x | 45 | 17 | 0.737 | [0.628, 0.863] | [0.653, 0.787] | 0.289 | 1.000 (29) | 122.93 | 45 | 1 | -48.51 |
| 100-300x | 51 | 24 | 0.699 | [0.6, 0.801] | [0.611, 0.76] | 0.216 | 1.000 (36) | 145.35 | 47 | 4 | 364.14 |
| 300-1000x | 59 | 29 | 0.511 | [0.432, 0.619] | [0.445, 0.605] | 0.102 | 1.000 (44) | 162.37 | 54 | 1 | 124.79 |
| >=1000x | 63 | 27 | 0.252 | [0.187, 0.369] | [0.195, 0.364] | 0.048 | 1.000 (32) | 133.29 | 61 | 0 | -123.38 |
| ALL | 245 | 51 | 0.605 | [0.51, 0.711] | [0.534, 0.653] | 0.22 | 1.000 (163) | 632.22 | 234 | 8 | 265.85 |

Expected value given up vs posted: $266.18 on $632.22 staked. Median quote age at fill 10.8 s (n 175). Execution slippage vs the maker quote: [(0.0, 140)] (dollars/contract: count).

## Fair (b): devigged NCAAB closing book

Tickets with every leg a covered pregame NCAAB leg: n 6 (2026-12-03 QDa, 2026-12-04 ACa, 2026-12-04 AEa, 2026-12-08 DAa, 2026-12-08 QBa, 2026-12-09 DEC09A). Median fill/fair(b) 0.921 (iid CI [0.816, 1.127]), vs fill/fair(a) 1.004 on the same tickets.

Leg level (767 pregame NCAAB legs, books per leg: [(1, 767)]): Kalshi leg ask / devigged closing-book probability.

| market | side | n legs | median ask/book | IQR |
|---|---|---|---|---|
| TOTAL | yes | 376 | 1.022 | 1.008-1.033 |
| SPREAD | no | 281 | 0.996 | 0.980-1.009 |
| GAME | yes | 44 | 1.020 | 1.012-1.026 |
| SPREAD | yes | 43 | 0.997 | 0.972-1.018 |
| TOTAL | no | 14 | 1.032 | 0.996-1.034 |
| GAME | no | 9 | 1.022 | 1.018-1.031 |

GAME legs are an exact two-way devig (no score model). SPREAD/TOTAL legs at alt lines use the normal score model (see per-date note), so treat them as low confidence. Closing lines are later than the fills, so this is a closing-line benchmark, not the price available at fill time.

## Minimum fill/fair recommendation

No floor recommended. Post-rule fills: 245. A bucket qualifies only with n >= 147 post-rule fills (the n that puts a 95% CI half-width of 0.05 on the median, using the pre-rule full-receipt SD of fill/fair 0.246 and the median efficiency factor 1.2533) and at least 8 distinct waves. Pre-rule data cannot set the floor: it describes what was accepted with no floor in force, not what requoting toward 0.85 can achieve.

Unit note: if the legs are fair at their asks, EV per $1 staked = fill/fair - 1. A 0.85 fill is -15% before any model edge.

