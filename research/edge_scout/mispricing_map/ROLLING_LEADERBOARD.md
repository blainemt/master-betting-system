# Mispricing map: rolling leaderboard

Generated 2026-12-26 09:16 PT by nightly_mispricing_map.py (zero AI credits). Live DB contact: none.

Latest graded night: **2026-12-25**. Graded date range: ['2026-10-20', '2026-12-25']. Graded nights: 61.

## Sources
- pick_log export scope: scripts/daily_dabble snapshot selects venue in (Dabble, Kalshi) AND player IS NOT NULL, so game lines (spread/total/ML) are absent; rows are player props. Repeated snapshots of the same leg are deduped to one row (latest pre-start shown_at).
- *PROT: zero rows in either safe source carry a ticker series ending in PROT, so the *PROT vs STD split cannot be evaluated from these copies; *PROT legs appear in placed Kalshi combo receipts (data/real_kalshi_combos.jsonl), which are tickets, not the full board.
- pick_log export used: research/daily_grading_2026-12-26/dabble_snapshot/pick_log_snapshot.json.gz (mtime 2026-12-26 08:18 PT)
- forward tracker used: research/forward_tracker/log.jsonl (last pre-tip snapshot per leg) + results.jsonl
- pick_log: {"path": "research/daily_grading_2026-12-26/dabble_snapshot/pick_log_snapshot.json.gz", "raw_graded_rows": 204180, "dedup_rows": 82073, "no_price": 23479, "invalid_price": 0}
- forward_tracker: {"legs": 32696, "graded": 31103, "ungraded_or_void": 1593, "ungraded_by_day_tail": {"2026-12-18": 60, "2026-12-21": 7, "2026-12-23": 49, "2026-12-25": 22, "2026-12-26": 1204}}

## *PROT vs STD

*PROT = Kalshi Protected Picks series, detected from the ticker series suffix `PROT` (e.g. KXNBAPTSPROT). pick_log export rows carry a ticker only when flags contain `kalshi_ticker=`; Kalshi rows without a ticker are labelled `STD(no ticker)`. Dabble rows have no PROT concept and are labelled `STD(Dabble)`.

- forward_tracker:Kalshi STD: 31103
- pick_log:Dabble STD(Dabble): 79847
- pick_log:Kalshi STD: 940
- pick_log:Kalshi STD(no ticker): 1286

## Definitions

- Side: pick_log `over` -> YES, `under` -> NO; forward tracker uses its yes/no side.
- Ask: Kalshi venue_price / forward-tracker ask (probability). Dabble venue_price is American odds converted to implied probability (vig included).
- Fee: Kalshi taker fee ceil_centicent(0.07*P*(1-P)) on Kalshi boards; Dabble rows carry no Kalshi fee (payout/multiplier vig not modelled).
- ROI net = sum(hit - ask - fee) / sum(ask + fee). Bootstrap: 1000 game-clustered resamples, slices with >= 30 priced legs.
- Ranking filter: >= 30 priced legs and >= 5 games. Rankings are descriptive, not a pass/fail verdict; many slices are compared, so top slices need fresh OOS confirmation.
- Full-season rule (Blaine, Dec 16): the full cumulative window is the primary view; the latest night is a forward execution check only.

## Rows by day and board (tail)

- 2026-12-08 pick_log:Dabble: 1078
- 2026-12-08 pick_log:Kalshi: 13
- 2026-12-09 forward_tracker:Kalshi: 810
- 2026-12-09 pick_log:Dabble: 233
- 2026-12-10 forward_tracker:Kalshi: 2443
- 2026-12-10 pick_log:Dabble: 2763
- 2026-12-10 pick_log:Kalshi: 34
- 2026-12-11 forward_tracker:Kalshi: 500
- 2026-12-12 forward_tracker:Kalshi: 3301
- 2026-12-13 forward_tracker:Kalshi: 1327
- 2026-12-14 forward_tracker:Kalshi: 220
- 2026-12-15 forward_tracker:Kalshi: 5
- 2026-12-16 forward_tracker:Kalshi: 2654
- 2026-12-16 pick_log:Dabble: 2363
- 2026-12-16 pick_log:Kalshi: 50
- 2026-12-17 forward_tracker:Kalshi: 865
- 2026-12-17 pick_log:Dabble: 936
- 2026-12-17 pick_log:Kalshi: 2
- 2026-12-18 forward_tracker:Kalshi: 2230
- 2026-12-19 forward_tracker:Kalshi: 1244
- 2026-12-21 forward_tracker:Kalshi: 2079
- 2026-12-22 forward_tracker:Kalshi: 2061
- 2026-12-23 forward_tracker:Kalshi: 2116
- 2026-12-23 pick_log:Dabble: 2601
- 2026-12-23 pick_log:Kalshi: 50
- 2026-12-24 pick_log:Dabble: 62
- 2026-12-24 pick_log:Kalshi: 1
- 2026-12-25 forward_tracker:Kalshi: 725
- 2026-12-25 pick_log:Dabble: 1064
- 2026-12-25 pick_log:Kalshi: 48

## Window: latest_night (n=1837, 2026-12-25 to 2026-12-25)

### board

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | 1064 | 8 | 1 | 55.1% | 0.524 | +0.017 | 3.3% | [0.521, 0.580] | [-0.020, +0.048] | [-0.037, +0.091] |
| forward_tracker:Kalshi | 725 | 5 | 1 | 81.7% | 0.830 | -0.014 | -2.7% | [0.787, 0.843] | [-0.040, +0.017] | [-0.059, +0.009] |
| pick_log:Kalshi | 48 | 6 | 1 | 22.9% | 0.260 | -0.031 | -15.3% | [0.133, 0.365] | [-0.087, +0.049] | [-0.383, +0.160] |

### board|side

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | NO | 606 | 8 | 1 | 58.7% | 0.530 | +0.062 | 11.7% | [0.548, 0.626] | [+0.012, +0.105] | [+0.023, +0.200] |
| forward_tracker:Kalshi | NO | 463 | 5 | 1 | 84.9% | 0.837 | +0.012 | 0.4% | [0.813, 0.879] | [-0.011, +0.030] | [-0.024, +0.025] |
| pick_log:Kalshi | YES | 33 | 6 | 1 | 18.2% | 0.179 | +0.002 | -3.4% | [0.086, 0.344] | [-0.110, +0.138] | [-0.615, +0.671] |
| pick_log:Dabble | YES | 458 | 8 | 1 | 50.2% | 0.519 | -0.026 | -5.0% | [0.457, 0.548] | [-0.095, +0.044] | [-0.182, +0.084] |
| forward_tracker:Kalshi | YES | 262 | 5 | 1 | 76.0% | 0.819 | -0.059 | -8.3% | [0.704, 0.807] | [-0.120, +0.008] | [-0.160, -0.002] |
| pick_log:Kalshi | NO | 15 | 4 | 1 | 33.3% | 0.437 | -0.104 | -26.2% | [0.152, 0.583] | n/a | n/a |

### board|prot

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | STD(Dabble) | 1064 | 8 | 1 | 55.1% | 0.524 | +0.017 | 3.3% | [0.521, 0.580] | [-0.015, +0.048] | [-0.028, +0.090] |
| forward_tracker:Kalshi | STD | 725 | 5 | 1 | 81.7% | 0.830 | -0.014 | -2.7% | [0.787, 0.843] | [-0.040, +0.017] | [-0.059, +0.009] |
| pick_log:Kalshi | STD(no ticker) | 48 | 6 | 1 | 22.9% | 0.260 | -0.031 | -15.3% | [0.133, 0.365] | [-0.087, +0.049] | [-0.379, +0.171] |

### board|side|prot

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | NO | STD(Dabble) | 606 | 8 | 1 | 58.7% | 0.530 | +0.062 | 11.7% | [0.548, 0.626] | [+0.014, +0.111] | [+0.027, +0.211] |
| forward_tracker:Kalshi | NO | STD | 463 | 5 | 1 | 84.9% | 0.837 | +0.012 | 0.4% | [0.813, 0.879] | [-0.012, +0.030] | [-0.025, +0.025] |
| pick_log:Kalshi | YES | STD(no ticker) | 33 | 6 | 1 | 18.2% | 0.179 | +0.002 | -3.4% | [0.086, 0.344] | [-0.099, +0.143] | [-0.585, +0.674] |
| pick_log:Dabble | YES | STD(Dabble) | 458 | 8 | 1 | 50.2% | 0.519 | -0.026 | -5.0% | [0.457, 0.548] | [-0.094, +0.048] | [-0.181, +0.092] |
| forward_tracker:Kalshi | YES | STD | 262 | 5 | 1 | 76.0% | 0.819 | -0.059 | -8.3% | [0.704, 0.807] | [-0.120, +0.003] | [-0.160, -0.008] |
| pick_log:Kalshi | NO | STD(no ticker) | 15 | 4 | 1 | 33.3% | 0.437 | -0.104 | -26.2% | [0.152, 0.583] | n/a | n/a |

### board|family

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Kalshi | nfl | receptions | 1 | 1 | 1 | 100.0% | 0.800 | +0.200 | 23.3% | [0.207, 1.000] | n/a | n/a |
| pick_log:Dabble | nfl | reception_yds | 75 | 3 | 1 | 58.7% | 0.500 | +0.105 | 21.0% | [0.474, 0.691] | [-0.001, +0.168] | [-0.003, +0.338] |
| pick_log:Dabble | nfl | pass_yds | 14 | 3 | 1 | 57.1% | 0.499 | +0.072 | 14.5% | [0.326, 0.786] | n/a | n/a |
| pick_log:Dabble | nba | reb+ast | 63 | 5 | 1 | 57.1% | 0.528 | +0.038 | 7.3% | [0.449, 0.686] | [-0.092, +0.131] | [-0.173, +0.247] |
| pick_log:Dabble | nba | rebounds | 115 | 5 | 1 | 57.4% | 0.528 | +0.031 | 5.8% | [0.483, 0.660] | [-0.034, +0.079] | [-0.064, +0.149] |
| pick_log:Dabble | nba | pts+reb | 92 | 5 | 1 | 51.1% | 0.504 | +0.025 | 5.0% | [0.410, 0.611] | [-0.071, +0.101] | [-0.141, +0.201] |
| pick_log:Dabble | nba | points | 141 | 5 | 1 | 53.9% | 0.504 | +0.019 | 3.8% | [0.457, 0.619] | [-0.038, +0.086] | [-0.076, +0.171] |
| pick_log:Kalshi | nba | assists | 4 | 1 | 1 | 50.0% | 0.470 | +0.030 | 3.7% | [0.150, 0.850] | n/a | n/a |
| pick_log:Dabble | nba | blocks | 16 | 3 | 1 | 62.5% | 0.607 | +0.018 | 3.0% | [0.386, 0.815] | n/a | n/a |
| pick_log:Dabble | nfl | receptions | 62 | 3 | 1 | 56.5% | 0.550 | +0.016 | 3.0% | [0.441, 0.681] | [-0.085, +0.163] | [-0.153, +0.299] |
| pick_log:Dabble | nba | assists | 107 | 5 | 1 | 57.9% | 0.539 | +0.014 | 2.6% | [0.485, 0.669] | [-0.056, +0.086] | [-0.105, +0.159] |
| pick_log:Dabble | nba | steals | 27 | 4 | 1 | 59.3% | 0.582 | +0.010 | 1.8% | [0.407, 0.755] | n/a | n/a |
| forward_tracker:Kalshi | nba | assists | 135 | 5 | 1 | 85.9% | 0.840 | +0.019 | 1.2% | [0.791, 0.908] | [-0.041, +0.073] | [-0.059, +0.077] |
| pick_log:Dabble | nba | pts+reb+ast | 133 | 5 | 1 | 50.4% | 0.504 | +0.006 | 1.2% | [0.420, 0.587] | [-0.032, +0.045] | [-0.063, +0.090] |
| pick_log:Dabble | nba | threes | 86 | 5 | 1 | 61.6% | 0.583 | -0.001 | -0.2% | [0.511, 0.712] | [-0.077, +0.064] | [-0.134, +0.108] |
| forward_tracker:Kalshi | nba | threes | 184 | 5 | 1 | 82.6% | 0.827 | -0.001 | -1.2% | [0.765, 0.874] | [-0.040, +0.053] | [-0.059, +0.053] |
| forward_tracker:Kalshi | nba | points | 199 | 5 | 1 | 80.4% | 0.827 | -0.023 | -3.8% | [0.743, 0.853] | [-0.075, +0.031] | [-0.099, +0.025] |
| forward_tracker:Kalshi | nba | rebounds | 207 | 5 | 1 | 79.2% | 0.830 | -0.038 | -5.6% | [0.732, 0.842] | [-0.063, -0.019] | [-0.087, -0.034] |
| pick_log:Dabble | nba | pts+ast | 69 | 5 | 1 | 44.9% | 0.502 | -0.054 | -10.7% | [0.338, 0.566] | [-0.124, -0.002] | [-0.248, -0.004] |
| pick_log:Dabble | nfl | pass_tds | 6 | 3 | 1 | 50.0% | 0.569 | -0.069 | -12.2% | [0.188, 0.812] | n/a | n/a |
| pick_log:Dabble | nfl | rush_yds | 26 | 3 | 1 | 46.2% | 0.503 | -0.063 | -12.5% | [0.288, 0.645] | n/a | n/a |
| pick_log:Kalshi | nba | points | 43 | 5 | 1 | 18.6% | 0.228 | -0.042 | -21.9% | [0.097, 0.326] | [-0.103, +0.040] | [-0.471, +0.142] |
| pick_log:Dabble | nfl | targets6 | 24 | 3 | 1 | 58.3% | n/a | n/a | n/a | [0.388, 0.755] | n/a | n/a |
| pick_log:Dabble | nfl | pass_attempts | 8 | 3 | 1 | 75.0% | n/a | n/a | n/a | [0.409, 0.929] | n/a | n/a |

### board|ask_band

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Kalshi | 0.40-0.50 | 2 | 2 | 1 | 100.0% | 0.420 | +0.580 | 128.8% | [0.342, 1.000] | n/a | n/a |
| pick_log:Dabble | 0.30-0.40 | 8 | 4 | 1 | 75.0% | 0.362 | +0.388 | 107.0% | [0.409, 0.929] | n/a | n/a |
| pick_log:Kalshi | 0.70-0.80 | 1 | 1 | 1 | 100.0% | 0.780 | +0.220 | 26.2% | [0.207, 1.000] | n/a | n/a |
| pick_log:Dabble | 0.40-0.50 | 124 | 8 | 1 | 58.9% | 0.477 | +0.111 | 23.4% | [0.501, 0.671] | [+0.025, +0.200] | [+0.053, +0.417] |
| pick_log:Kalshi | 0.80-0.85 | 2 | 2 | 1 | 100.0% | 0.820 | +0.180 | 20.4% | [0.342, 1.000] | n/a | n/a |
| pick_log:Kalshi | 0.50-0.60 | 3 | 2 | 1 | 66.7% | 0.553 | +0.113 | 16.8% | [0.208, 0.939] | n/a | n/a |
| forward_tracker:Kalshi | 0.90-0.95 | 147 | 5 | 1 | 96.6% | 0.920 | +0.046 | 4.4% | [0.923, 0.985] | [+0.020, +0.073] | [+0.016, +0.074] |
| pick_log:Dabble | 0.50-0.60 | 626 | 8 | 1 | 52.4% | 0.523 | +0.001 | 0.2% | [0.485, 0.563] | [-0.039, +0.031] | [-0.074, +0.059] |
| forward_tracker:Kalshi | 0.80-0.85 | 116 | 5 | 1 | 82.8% | 0.822 | +0.006 | -0.5% | [0.749, 0.886] | [-0.036, +0.051] | [-0.055, +0.049] |
| forward_tracker:Kalshi | 0.95-1.00 | 74 | 5 | 1 | 93.2% | 0.965 | -0.032 | -3.6% | [0.851, 0.971] | [-0.107, +0.040] | [-0.112, +0.039] |
| forward_tracker:Kalshi | 0.85-0.90 | 128 | 5 | 1 | 83.6% | 0.869 | -0.033 | -4.7% | [0.762, 0.890] | [-0.064, -0.006] | [-0.082, -0.016] |
| forward_tracker:Kalshi | 0.70-0.80 | 216 | 5 | 1 | 71.3% | 0.747 | -0.034 | -6.2% | [0.649, 0.769] | [-0.075, +0.016] | [-0.117, +0.004] |
| pick_log:Dabble | 0.60-0.70 | 62 | 8 | 1 | 59.7% | 0.638 | -0.041 | -6.5% | [0.473, 0.710] | [-0.107, +0.013] | [-0.166, +0.020] |
| forward_tracker:Kalshi | 0.60-0.70 | 35 | 5 | 1 | 60.0% | 0.646 | -0.046 | -9.3% | [0.436, 0.744] | [-0.112, +0.037] | [-0.193, +0.031] |
| pick_log:Dabble | 0.70-0.80 | 5 | 1 | 1 | 60.0% | 0.744 | -0.144 | -19.3% | [0.231, 0.882] | n/a | n/a |
| pick_log:Kalshi | 0.60-0.70 | 2 | 2 | 1 | 50.0% | 0.605 | -0.105 | -19.6% | [0.095, 0.905] | n/a | n/a |
| pick_log:Kalshi | 0.10-0.20 | 16 | 5 | 1 | 12.5% | 0.148 | -0.023 | -20.4% | [0.035, 0.360] | n/a | n/a |
| forward_tracker:Kalshi | 0.50-0.60 | 7 | 4 | 1 | 42.9% | 0.559 | -0.130 | -25.6% | [0.158, 0.750] | n/a | n/a |
| pick_log:Kalshi | 0.30-0.40 | 6 | 3 | 1 | 16.7% | 0.333 | -0.167 | -52.2% | [0.030, 0.564] | n/a | n/a |
| pick_log:Kalshi | 0.00-0.10 | 10 | 4 | 1 | 0.0% | 0.063 | -0.063 | -100.0% | [0.000, 0.278] | n/a | n/a |
| pick_log:Kalshi | 0.20-0.30 | 6 | 5 | 1 | 0.0% | 0.225 | -0.225 | -100.0% | [0.000, 0.390] | n/a | n/a |
| forward_tracker:Kalshi | 0.40-0.50 | 1 | 1 | 1 | 0.0% | 0.450 | -0.450 | -100.0% | [0.000, 0.793] | n/a | n/a |
| forward_tracker:Kalshi | 0.30-0.40 | 1 | 1 | 1 | 0.0% | 0.360 | -0.360 | -100.0% | [0.000, 0.793] | n/a | n/a |
| pick_log:Dabble | no_price | 239 | 8 | 1 | 58.2% | n/a | n/a | n/a | [0.518, 0.642] | n/a | n/a |

### board|side|ask_band

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Kalshi | YES | 0.40-0.50 | 2 | 2 | 1 | 100.0% | 0.420 | +0.580 | 128.8% | [0.342, 1.000] | n/a | n/a |
| pick_log:Dabble | YES | 0.30-0.40 | 5 | 3 | 1 | 80.0% | 0.369 | +0.431 | 116.7% | [0.376, 0.964] | n/a | n/a |
| pick_log:Dabble | NO | 0.30-0.40 | 3 | 3 | 1 | 66.7% | 0.351 | +0.316 | 90.0% | [0.208, 0.939] | n/a | n/a |
| pick_log:Kalshi | YES | 0.30-0.40 | 2 | 2 | 1 | 50.0% | 0.345 | +0.155 | 38.6% | [0.095, 0.905] | n/a | n/a |
| pick_log:Dabble | NO | 0.40-0.50 | 56 | 8 | 1 | 60.7% | 0.476 | +0.131 | 27.5% | [0.476, 0.724] | [+0.003, +0.250] | [+0.006, +0.527] |
| pick_log:Kalshi | NO | 0.70-0.80 | 1 | 1 | 1 | 100.0% | 0.780 | +0.220 | 26.2% | [0.207, 1.000] | n/a | n/a |
| pick_log:Kalshi | YES | 0.80-0.85 | 1 | 1 | 1 | 100.0% | 0.800 | +0.200 | 23.3% | [0.207, 1.000] | n/a | n/a |
| pick_log:Dabble | YES | 0.40-0.50 | 68 | 8 | 1 | 57.4% | 0.478 | +0.095 | 19.9% | [0.455, 0.684] | [-0.026, +0.190] | [-0.054, +0.400] |
| pick_log:Kalshi | NO | 0.80-0.85 | 1 | 1 | 1 | 100.0% | 0.840 | +0.160 | 17.7% | [0.207, 1.000] | n/a | n/a |
| pick_log:Kalshi | NO | 0.50-0.60 | 3 | 2 | 1 | 66.7% | 0.553 | +0.113 | 16.8% | [0.208, 0.939] | n/a | n/a |
| pick_log:Dabble | NO | 0.50-0.60 | 308 | 8 | 1 | 58.1% | 0.526 | +0.055 | 10.5% | [0.525, 0.635] | [-0.006, +0.104] | [-0.011, +0.197] |
| forward_tracker:Kalshi | NO | 0.90-0.95 | 98 | 5 | 1 | 98.0% | 0.922 | +0.058 | 5.7% | [0.929, 0.994] | [+0.035, +0.079] | [+0.032, +0.080] |
| forward_tracker:Kalshi | NO | 0.70-0.80 | 117 | 5 | 1 | 79.5% | 0.750 | +0.045 | 4.2% | [0.713, 0.858] | [+0.010, +0.068] | [-0.005, +0.072] |
| pick_log:Dabble | NO | 0.60-0.70 | 35 | 8 | 1 | 65.7% | 0.641 | +0.016 | 2.5% | [0.492, 0.792] | [-0.155, +0.213] | [-0.241, +0.335] |
| forward_tracker:Kalshi | YES | 0.90-0.95 | 49 | 5 | 1 | 93.9% | 0.917 | +0.022 | 1.8% | [0.835, 0.979] | [-0.065, +0.084] | [-0.076, +0.085] |
| forward_tracker:Kalshi | YES | 0.80-0.85 | 42 | 5 | 1 | 83.3% | 0.822 | +0.011 | 0.1% | [0.694, 0.917] | [-0.069, +0.117] | [-0.096, +0.128] |
| forward_tracker:Kalshi | NO | 0.95-1.00 | 58 | 5 | 1 | 96.6% | 0.965 | +0.000 | -0.2% | [0.883, 0.990] | [-0.069, +0.039] | [-0.073, +0.038] |
| forward_tracker:Kalshi | NO | 0.80-0.85 | 74 | 5 | 1 | 82.4% | 0.822 | +0.003 | -0.9% | [0.722, 0.894] | [-0.026, +0.036] | [-0.043, +0.031] |
| forward_tracker:Kalshi | YES | 0.85-0.90 | 45 | 5 | 1 | 84.4% | 0.867 | -0.023 | -3.5% | [0.712, 0.923] | [-0.078, +0.059] | [-0.098, +0.058] |
| forward_tracker:Kalshi | NO | 0.85-0.90 | 83 | 5 | 1 | 83.1% | 0.870 | -0.039 | -5.3% | [0.737, 0.897] | [-0.071, -0.010] | [-0.091, -0.021] |
| forward_tracker:Kalshi | NO | 0.60-0.70 | 26 | 5 | 1 | 61.5% | 0.643 | -0.028 | -6.7% | [0.425, 0.776] | n/a | n/a |
| pick_log:Dabble | YES | 0.50-0.60 | 318 | 8 | 1 | 46.9% | 0.520 | -0.051 | -9.9% | [0.414, 0.523] | [-0.103, +0.017] | [-0.198, +0.033] |
| pick_log:Kalshi | YES | 0.10-0.20 | 14 | 5 | 1 | 14.3% | 0.151 | -0.008 | -10.5% | [0.040, 0.399] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.50-0.60 | 2 | 2 | 1 | 50.0% | 0.545 | -0.045 | -11.1% | [0.095, 0.905] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.95-1.00 | 16 | 5 | 1 | 81.2% | 0.962 | -0.149 | -15.8% | [0.570, 0.934] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.60-0.70 | 9 | 5 | 1 | 55.6% | 0.652 | -0.097 | -16.8% | [0.267, 0.811] | n/a | n/a |
| pick_log:Dabble | YES | 0.60-0.70 | 27 | 8 | 1 | 51.9% | 0.634 | -0.116 | -18.3% | [0.340, 0.693] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.70-0.80 | 99 | 5 | 1 | 61.6% | 0.744 | -0.128 | -18.6% | [0.518, 0.706] | [-0.196, -0.053] | [-0.278, -0.087] |
| pick_log:Dabble | NO | 0.70-0.80 | 5 | 1 | 1 | 60.0% | 0.744 | -0.144 | -19.3% | [0.231, 0.882] | n/a | n/a |
| pick_log:Kalshi | NO | 0.60-0.70 | 2 | 2 | 1 | 50.0% | 0.605 | -0.105 | -19.6% | [0.095, 0.905] | n/a | n/a |
| forward_tracker:Kalshi | NO | 0.50-0.60 | 5 | 3 | 1 | 40.0% | 0.564 | -0.164 | -31.2% | [0.118, 0.769] | n/a | n/a |
| pick_log:Kalshi | YES | 0.00-0.10 | 10 | 4 | 1 | 0.0% | 0.063 | -0.063 | -100.0% | [0.000, 0.278] | n/a | n/a |
| pick_log:Kalshi | YES | 0.20-0.30 | 4 | 4 | 1 | 0.0% | 0.212 | -0.212 | -100.0% | [0.000, 0.490] | n/a | n/a |
| pick_log:Kalshi | NO | 0.30-0.40 | 4 | 3 | 1 | 0.0% | 0.328 | -0.328 | -100.0% | [0.000, 0.490] | n/a | n/a |
| pick_log:Kalshi | NO | 0.20-0.30 | 2 | 2 | 1 | 0.0% | 0.250 | -0.250 | -100.0% | [0.000, 0.658] | n/a | n/a |
| pick_log:Kalshi | NO | 0.10-0.20 | 2 | 1 | 1 | 0.0% | 0.130 | -0.130 | -100.0% | [0.000, 0.658] | n/a | n/a |
| forward_tracker:Kalshi | NO | 0.40-0.50 | 1 | 1 | 1 | 0.0% | 0.450 | -0.450 | -100.0% | [0.000, 0.793] | n/a | n/a |
| forward_tracker:Kalshi | NO | 0.30-0.40 | 1 | 1 | 1 | 0.0% | 0.360 | -0.360 | -100.0% | [0.000, 0.793] | n/a | n/a |
| pick_log:Dabble | NO | no_price | 199 | 8 | 1 | 57.8% | n/a | n/a | n/a | [0.508, 0.644] | n/a | n/a |
| pick_log:Dabble | YES | no_price | 40 | 8 | 1 | 60.0% | n/a | n/a | n/a | [0.446, 0.737] | n/a | n/a |

### Top positive-EV candidate slices (side x prot x family x ask band)

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+reb+ast | 0.50-0.60 | 35 | 5 | 1 | 57.1% | 0.503 | +0.068 | 13.5% | [0.409, 0.720] | [-0.030, +0.190] | [-0.059, +0.379] |
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+reb | 0.50-0.60 | 40 | 5 | 1 | 57.5% | 0.507 | +0.068 | 13.3% | [0.422, 0.715] | [-0.073, +0.214] | [-0.143, +0.421] |
| pick_log:Dabble | NO | STD(Dabble) | nba | points | 0.50-0.60 | 50 | 5 | 1 | 56.0% | 0.511 | +0.049 | 9.7% | [0.423, 0.688] | [-0.040, +0.140] | [-0.079, +0.275] |
| forward_tracker:Kalshi | NO | STD | nba | threes | 0.90-0.95 | 30 | 5 | 1 | 100.0% | 0.918 | +0.082 | 8.3% | [0.886, 1.000] | [+0.077, +0.086] | [+0.078, +0.088] |
| pick_log:Dabble | NO | STD(Dabble) | nba | reb+ast | 0.50-0.60 | 30 | 5 | 1 | 56.7% | 0.540 | +0.027 | 5.0% | [0.392, 0.726] | [-0.118, +0.167] | [-0.218, +0.312] |
| pick_log:Dabble | NO | STD(Dabble) | nba | rebounds | 0.50-0.60 | 30 | 5 | 1 | 56.7% | 0.545 | +0.022 | 4.1% | [0.392, 0.726] | [-0.205, +0.225] | [-0.381, +0.411] |
| pick_log:Dabble | YES | STD(Dabble) | nba | points | 0.50-0.60 | 42 | 5 | 1 | 52.4% | 0.507 | +0.016 | 3.3% | [0.377, 0.666] | [-0.078, +0.157] | [-0.154, +0.309] |
| forward_tracker:Kalshi | NO | STD | nba | points | 0.70-0.80 | 35 | 5 | 1 | 77.1% | 0.752 | +0.019 | 0.8% | [0.610, 0.879] | [-0.065, +0.096] | [-0.102, +0.109] |
| forward_tracker:Kalshi | NO | STD | nba | threes | 0.70-0.80 | 33 | 5 | 1 | 75.8% | 0.749 | +0.008 | -0.7% | [0.590, 0.872] | [-0.035, +0.058] | [-0.064, +0.059] |
| pick_log:Dabble | YES | STD(Dabble) | nba | pts+reb | 0.50-0.60 | 41 | 5 | 1 | 46.3% | 0.503 | -0.039 | -7.8% | [0.321, 0.613] | [-0.135, +0.165] | [-0.267, +0.328] |
| pick_log:Dabble | YES | STD(Dabble) | nba | pts+reb+ast | 0.50-0.60 | 55 | 5 | 1 | 45.5% | 0.505 | -0.051 | -10.0% | [0.330, 0.585] | [-0.091, +0.003] | [-0.181, +0.006] |
| forward_tracker:Kalshi | YES | STD | nba | rebounds | 0.70-0.80 | 33 | 5 | 1 | 57.6% | 0.742 | -0.166 | -23.8% | [0.408, 0.728] | [-0.284, -0.085] | [-0.396, -0.131] |

### Worst negative-EV slices (side x prot x family x ask band)

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| forward_tracker:Kalshi | YES | STD | nba | rebounds | 0.70-0.80 | 33 | 5 | 1 | 57.6% | 0.742 | -0.166 | -23.8% | [0.408, 0.728] | [-0.284, -0.085] | [-0.396, -0.131] |
| pick_log:Dabble | YES | STD(Dabble) | nba | pts+reb+ast | 0.50-0.60 | 55 | 5 | 1 | 45.5% | 0.505 | -0.051 | -10.0% | [0.330, 0.585] | [-0.091, +0.003] | [-0.181, +0.006] |
| pick_log:Dabble | YES | STD(Dabble) | nba | pts+reb | 0.50-0.60 | 41 | 5 | 1 | 46.3% | 0.503 | -0.039 | -7.8% | [0.321, 0.613] | [-0.135, +0.165] | [-0.267, +0.328] |
| forward_tracker:Kalshi | NO | STD | nba | threes | 0.70-0.80 | 33 | 5 | 1 | 75.8% | 0.749 | +0.008 | -0.7% | [0.590, 0.872] | [-0.035, +0.058] | [-0.064, +0.059] |
| forward_tracker:Kalshi | NO | STD | nba | points | 0.70-0.80 | 35 | 5 | 1 | 77.1% | 0.752 | +0.019 | 0.8% | [0.610, 0.879] | [-0.065, +0.096] | [-0.102, +0.109] |
| pick_log:Dabble | YES | STD(Dabble) | nba | points | 0.50-0.60 | 42 | 5 | 1 | 52.4% | 0.507 | +0.016 | 3.3% | [0.377, 0.666] | [-0.078, +0.157] | [-0.154, +0.309] |
| pick_log:Dabble | NO | STD(Dabble) | nba | rebounds | 0.50-0.60 | 30 | 5 | 1 | 56.7% | 0.545 | +0.022 | 4.1% | [0.392, 0.726] | [-0.205, +0.225] | [-0.381, +0.411] |
| pick_log:Dabble | NO | STD(Dabble) | nba | reb+ast | 0.50-0.60 | 30 | 5 | 1 | 56.7% | 0.540 | +0.027 | 5.0% | [0.392, 0.726] | [-0.118, +0.167] | [-0.218, +0.312] |
| forward_tracker:Kalshi | NO | STD | nba | threes | 0.90-0.95 | 30 | 5 | 1 | 100.0% | 0.918 | +0.082 | 8.3% | [0.886, 1.000] | [+0.077, +0.086] | [+0.078, +0.088] |
| pick_log:Dabble | NO | STD(Dabble) | nba | points | 0.50-0.60 | 50 | 5 | 1 | 56.0% | 0.511 | +0.049 | 9.7% | [0.423, 0.688] | [-0.040, +0.140] | [-0.079, +0.275] |
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+reb | 0.50-0.60 | 40 | 5 | 1 | 57.5% | 0.507 | +0.068 | 13.3% | [0.422, 0.715] | [-0.073, +0.214] | [-0.143, +0.421] |
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+reb+ast | 0.50-0.60 | 35 | 5 | 1 | 57.1% | 0.503 | +0.068 | 13.5% | [0.409, 0.720] | [-0.030, +0.190] | [-0.059, +0.379] |

## Window: rolling_7_graded_nights (n=14281, 2026-12-18 to 2026-12-25)

### board

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | 3727 | 24 | 3 | 54.5% | 0.521 | +0.007 | 1.4% | [0.529, 0.561] | [-0.009, +0.025] | [-0.017, +0.048] |
| forward_tracker:Kalshi | 10455 | 277 | 6 | 83.7% | 0.844 | -0.007 | -1.8% | [0.829, 0.844] | [-0.018, +0.004] | [-0.031, -0.005] |
| pick_log:Kalshi | 99 | 19 | 3 | 23.2% | 0.232 | +0.000 | -4.1% | [0.160, 0.325] | [-0.076, +0.099] | [-0.385, +0.331] |

### board|side

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | NO | 2158 | 24 | 3 | 58.4% | 0.527 | +0.040 | 7.7% | [0.563, 0.605] | [-0.002, +0.085] | [-0.005, +0.162] |
| pick_log:Kalshi | YES | 78 | 19 | 3 | 17.9% | 0.173 | +0.006 | -1.5% | [0.110, 0.279] | [-0.077, +0.107] | [-0.500, +0.523] |
| forward_tracker:Kalshi | NO | 6555 | 276 | 6 | 84.8% | 0.855 | -0.008 | -1.8% | [0.839, 0.856] | [-0.022, +0.007] | [-0.034, -0.001] |
| forward_tracker:Kalshi | YES | 3900 | 270 | 6 | 81.8% | 0.824 | -0.006 | -1.9% | [0.805, 0.829] | [-0.025, +0.013] | [-0.041, +0.004] |
| pick_log:Dabble | YES | 1569 | 24 | 3 | 49.1% | 0.516 | -0.026 | -5.1% | [0.467, 0.516] | [-0.079, +0.023] | [-0.152, +0.044] |
| pick_log:Kalshi | NO | 21 | 7 | 2 | 42.9% | 0.450 | -0.022 | -7.8% | [0.245, 0.635] | n/a | n/a |

### board|prot

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | STD(Dabble) | 3727 | 24 | 3 | 54.5% | 0.521 | +0.007 | 1.4% | [0.529, 0.561] | [-0.009, +0.025] | [-0.018, +0.048] |
| forward_tracker:Kalshi | STD | 10455 | 277 | 6 | 83.7% | 0.844 | -0.007 | -1.8% | [0.829, 0.844] | [-0.017, +0.004] | [-0.030, -0.005] |
| pick_log:Kalshi | STD(no ticker) | 99 | 19 | 3 | 23.2% | 0.232 | +0.000 | -4.1% | [0.160, 0.325] | [-0.079, +0.109] | [-0.412, +0.376] |

### board|side|prot

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | NO | STD(Dabble) | 2158 | 24 | 3 | 58.4% | 0.527 | +0.040 | 7.7% | [0.563, 0.605] | [-0.003, +0.086] | [-0.006, +0.164] |
| pick_log:Kalshi | YES | STD(no ticker) | 78 | 19 | 3 | 17.9% | 0.173 | +0.006 | -1.5% | [0.110, 0.279] | [-0.075, +0.111] | [-0.478, +0.539] |
| forward_tracker:Kalshi | NO | STD | 6555 | 276 | 6 | 84.8% | 0.855 | -0.008 | -1.8% | [0.839, 0.856] | [-0.022, +0.006] | [-0.035, -0.002] |
| forward_tracker:Kalshi | YES | STD | 3900 | 270 | 6 | 81.8% | 0.824 | -0.006 | -1.9% | [0.805, 0.829] | [-0.027, +0.015] | [-0.044, +0.007] |
| pick_log:Dabble | YES | STD(Dabble) | 1569 | 24 | 3 | 49.1% | 0.516 | -0.026 | -5.1% | [0.467, 0.516] | [-0.076, +0.021] | [-0.148, +0.040] |
| pick_log:Kalshi | NO | STD(no ticker) | 21 | 7 | 2 | 42.9% | 0.450 | -0.022 | -7.8% | [0.245, 0.635] | n/a | n/a |

### board|family

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Kalshi | nba | rebounds | 3 | 1 | 1 | 100.0% | 0.547 | +0.453 | 78.1% | [0.439, 1.000] | n/a | n/a |
| pick_log:Kalshi | nfl | receptions | 2 | 2 | 2 | 100.0% | 0.615 | +0.385 | 58.9% | [0.342, 1.000] | n/a | n/a |
| pick_log:Dabble | nfl | reception_yds | 98 | 4 | 2 | 56.1% | 0.500 | +0.081 | 16.2% | [0.463, 0.655] | [+0.001, +0.153] | [+0.001, +0.306] |
| pick_log:Dabble | nfl | pass_yds | 18 | 4 | 2 | 55.6% | 0.499 | +0.056 | 11.2% | [0.337, 0.754] | n/a | n/a |
| pick_log:Dabble | nfl | receptions | 77 | 4 | 2 | 59.7% | 0.546 | +0.048 | 8.8% | [0.486, 0.700] | [-0.081, +0.171] | [-0.147, +0.317] |
| pick_log:Dabble | nba | pts+reb | 387 | 20 | 2 | 53.5% | 0.503 | +0.042 | 8.4% | [0.485, 0.584] | [+0.007, +0.076] | [+0.015, +0.152] |
| pick_log:Dabble | nba | rebounds | 469 | 20 | 2 | 56.7% | 0.530 | +0.034 | 6.5% | [0.522, 0.611] | [-0.010, +0.077] | [-0.019, +0.146] |
| pick_log:Dabble | nba | points | 550 | 20 | 2 | 55.6% | 0.506 | +0.025 | 4.9% | [0.515, 0.597] | [-0.005, +0.055] | [-0.011, +0.107] |
| forward_tracker:Kalshi | nba | assists | 1096 | 45 | 5 | 85.9% | 0.848 | +0.011 | 0.3% | [0.838, 0.879] | [-0.008, +0.030] | [-0.019, +0.026] |
| pick_log:Dabble | nba | reb+ast | 284 | 20 | 2 | 52.1% | 0.521 | -0.000 | -0.1% | [0.463, 0.579] | [-0.044, +0.044] | [-0.086, +0.085] |
| pick_log:Dabble | nba | threes | 352 | 20 | 2 | 58.2% | 0.570 | -0.003 | -0.5% | [0.530, 0.633] | [-0.052, +0.044] | [-0.091, +0.076] |
| forward_tracker:Kalshi | ncaab | moneyline | 119 | 119 | 5 | 81.5% | 0.814 | +0.001 | -1.0% | [0.736, 0.875] | [-0.068, +0.061] | [-0.092, +0.064] |
| forward_tracker:Kalshi | nba | threes | 1474 | 45 | 5 | 83.6% | 0.837 | -0.001 | -1.2% | [0.817, 0.854] | [-0.020, +0.017] | [-0.034, +0.010] |
| forward_tracker:Kalshi | ncaab | total | 2321 | 223 | 5 | 83.9% | 0.840 | -0.002 | -1.2% | [0.823, 0.853] | [-0.029, +0.024] | [-0.043, +0.018] |
| pick_log:Dabble | nba | pts+reb+ast | 551 | 20 | 2 | 51.7% | 0.501 | -0.009 | -1.7% | [0.476, 0.559] | [-0.048, +0.031] | [-0.096, +0.062] |
| forward_tracker:Kalshi | ncaab | spread | 2114 | 223 | 5 | 85.7% | 0.870 | -0.013 | -2.2% | [0.842, 0.871] | [-0.039, +0.011] | [-0.052, +0.005] |
| forward_tracker:Kalshi | nba | rebounds | 1630 | 45 | 5 | 82.6% | 0.838 | -0.012 | -2.4% | [0.807, 0.844] | [-0.030, +0.007] | [-0.046, -0.002] |
| forward_tracker:Kalshi | nhl | points | 169 | 8 | 2 | 81.7% | 0.833 | -0.017 | -3.1% | [0.751, 0.868] | [-0.117, +0.069] | [-0.148, +0.071] |
| pick_log:Dabble | nba | pts+ast | 312 | 20 | 2 | 49.0% | 0.503 | -0.017 | -3.4% | [0.435, 0.546] | [-0.055, +0.020] | [-0.109, +0.039] |
| pick_log:Dabble | nba | assists | 438 | 20 | 2 | 57.8% | 0.542 | -0.019 | -3.5% | [0.531, 0.623] | [-0.073, +0.038] | [-0.133, +0.069] |
| forward_tracker:Kalshi | nba | points | 1532 | 45 | 5 | 80.3% | 0.825 | -0.022 | -3.8% | [0.782, 0.822] | [-0.043, -0.001] | [-0.064, -0.012] |
| pick_log:Dabble | nba | steals | 69 | 16 | 2 | 52.2% | 0.581 | -0.059 | -10.2% | [0.406, 0.635] | [-0.148, +0.029] | [-0.252, +0.051] |
| pick_log:Dabble | nba | blocks | 38 | 10 | 2 | 52.6% | 0.606 | -0.080 | -13.2% | [0.373, 0.675] | [-0.220, +0.088] | [-0.363, +0.152] |
| pick_log:Kalshi | nba | points | 87 | 17 | 2 | 18.4% | 0.204 | -0.020 | -13.8% | [0.116, 0.278] | [-0.086, +0.068] | [-0.449, +0.268] |
| pick_log:Kalshi | nba | assists | 7 | 3 | 2 | 28.6% | 0.343 | -0.057 | -19.3% | [0.082, 0.641] | n/a | n/a |
| pick_log:Dabble | nfl | rush_yds | 36 | 4 | 2 | 41.7% | 0.502 | -0.102 | -20.3% | [0.271, 0.578] | [-0.252, +0.098] | [-0.502, +0.194] |
| pick_log:Dabble | nfl | pass_tds | 8 | 4 | 2 | 37.5% | 0.573 | -0.198 | -34.5% | [0.137, 0.694] | n/a | n/a |
| pick_log:Dabble | nfl | targets6 | 29 | 4 | 2 | 55.2% | n/a | n/a | n/a | [0.375, 0.716] | n/a | n/a |
| pick_log:Dabble | nfl | pass_attempts | 11 | 4 | 2 | 72.7% | n/a | n/a | n/a | [0.434, 0.903] | n/a | n/a |

### board|ask_band

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Kalshi | 0.40-0.50 | 3 | 3 | 2 | 100.0% | 0.423 | +0.577 | 127.0% | [0.439, 1.000] | n/a | n/a |
| pick_log:Dabble | 0.30-0.40 | 10 | 6 | 3 | 60.0% | 0.359 | +0.241 | 67.1% | [0.313, 0.832] | n/a | n/a |
| pick_log:Kalshi | 0.50-0.60 | 5 | 4 | 2 | 80.0% | 0.562 | +0.238 | 38.1% | [0.376, 0.964] | n/a | n/a |
| pick_log:Kalshi | 0.70-0.80 | 2 | 2 | 2 | 100.0% | 0.780 | +0.220 | 26.2% | [0.342, 1.000] | n/a | n/a |
| pick_log:Kalshi | 0.80-0.85 | 3 | 3 | 2 | 100.0% | 0.827 | +0.173 | 19.5% | [0.439, 1.000] | n/a | n/a |
| pick_log:Dabble | 0.85-0.90 | 1 | 1 | 1 | 100.0% | 0.855 | +0.145 | 17.0% | [0.207, 1.000] | n/a | n/a |
| forward_tracker:Kalshi | 0.40-0.50 | 93 | 71 | 6 | 52.7% | 0.453 | +0.074 | 12.1% | [0.426, 0.625] | [-0.024, +0.174] | [-0.089, +0.335] |
| forward_tracker:Kalshi | 0.50-0.60 | 230 | 140 | 6 | 61.7% | 0.553 | +0.064 | 8.2% | [0.553, 0.678] | [-0.009, +0.139] | [-0.047, +0.213] |
| pick_log:Dabble | 0.40-0.50 | 406 | 24 | 3 | 50.0% | 0.474 | +0.026 | 5.4% | [0.452, 0.548] | [-0.032, +0.092] | [-0.068, +0.194] |
| pick_log:Dabble | 0.50-0.60 | 2246 | 24 | 3 | 52.7% | 0.521 | +0.006 | 1.1% | [0.506, 0.547] | [-0.013, +0.024] | [-0.025, +0.045] |
| forward_tracker:Kalshi | 0.60-0.70 | 607 | 241 | 6 | 66.9% | 0.651 | +0.018 | 0.2% | [0.630, 0.705] | [-0.025, +0.057] | [-0.062, +0.061] |
| forward_tracker:Kalshi | 0.90-0.95 | 2160 | 276 | 6 | 91.7% | 0.921 | -0.003 | -0.9% | [0.905, 0.928] | [-0.019, +0.010] | [-0.026, +0.006] |
| forward_tracker:Kalshi | 0.70-0.80 | 2175 | 275 | 6 | 74.5% | 0.749 | -0.004 | -2.2% | [0.727, 0.763] | [-0.022, +0.017] | [-0.047, +0.005] |
| forward_tracker:Kalshi | 0.85-0.90 | 1769 | 273 | 6 | 85.9% | 0.871 | -0.012 | -2.2% | [0.842, 0.875] | [-0.028, +0.004] | [-0.040, -0.004] |
| forward_tracker:Kalshi | 0.80-0.85 | 1404 | 261 | 6 | 81.1% | 0.821 | -0.010 | -2.4% | [0.790, 0.831] | [-0.030, +0.009] | [-0.049, -0.001] |
| forward_tracker:Kalshi | 0.95-1.00 | 1993 | 275 | 6 | 94.4% | 0.972 | -0.028 | -3.0% | [0.933, 0.954] | [-0.040, -0.016] | [-0.043, -0.019] |
| pick_log:Dabble | 0.60-0.70 | 176 | 23 | 3 | 60.8% | 0.632 | -0.024 | -3.9% | [0.534, 0.677] | [-0.082, +0.033] | [-0.129, +0.052] |
| pick_log:Dabble | 0.70-0.80 | 7 | 3 | 2 | 71.4% | 0.745 | -0.031 | -4.1% | [0.359, 0.918] | n/a | n/a |
| pick_log:Kalshi | 0.30-0.40 | 10 | 6 | 2 | 30.0% | 0.329 | -0.029 | -12.9% | [0.108, 0.603] | n/a | n/a |
| pick_log:Kalshi | 0.20-0.30 | 15 | 12 | 2 | 20.0% | 0.224 | -0.024 | -15.3% | [0.070, 0.452] | n/a | n/a |
| pick_log:Kalshi | 0.60-0.70 | 2 | 2 | 1 | 50.0% | 0.605 | -0.105 | -19.6% | [0.095, 0.905] | n/a | n/a |
| forward_tracker:Kalshi | 0.30-0.40 | 20 | 17 | 6 | 30.0% | 0.358 | -0.058 | -19.9% | [0.145, 0.519] | n/a | n/a |
| pick_log:Kalshi | 0.00-0.10 | 19 | 9 | 2 | 5.3% | 0.065 | -0.012 | -23.7% | [0.009, 0.246] | n/a | n/a |
| pick_log:Kalshi | 0.10-0.20 | 40 | 17 | 2 | 7.5% | 0.145 | -0.070 | -51.0% | [0.026, 0.199] | [-0.145, +0.025] | [-1.000, +0.102] |
| forward_tracker:Kalshi | 0.20-0.30 | 3 | 3 | 3 | 0.0% | 0.277 | -0.277 | -100.0% | [0.000, 0.561] | n/a | n/a |
| forward_tracker:Kalshi | 0.10-0.20 | 1 | 1 | 1 | 0.0% | 0.150 | -0.150 | -100.0% | [0.000, 0.793] | n/a | n/a |
| pick_log:Dabble | no_price | 881 | 24 | 3 | 59.8% | n/a | n/a | n/a | [0.565, 0.630] | n/a | n/a |

### board|side|ask_band

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Kalshi | YES | 0.40-0.50 | 3 | 3 | 2 | 100.0% | 0.423 | +0.577 | 127.0% | [0.439, 1.000] | n/a | n/a |
| pick_log:Dabble | YES | 0.30-0.40 | 5 | 3 | 1 | 80.0% | 0.369 | +0.431 | 116.7% | [0.376, 0.964] | n/a | n/a |
| pick_log:Kalshi | YES | 0.30-0.40 | 3 | 3 | 2 | 66.7% | 0.337 | +0.330 | 89.3% | [0.208, 0.939] | n/a | n/a |
| pick_log:Kalshi | NO | 0.50-0.60 | 5 | 4 | 2 | 80.0% | 0.562 | +0.238 | 38.1% | [0.376, 0.964] | n/a | n/a |
| pick_log:Kalshi | NO | 0.70-0.80 | 2 | 2 | 2 | 100.0% | 0.780 | +0.220 | 26.2% | [0.342, 1.000] | n/a | n/a |
| pick_log:Kalshi | YES | 0.80-0.85 | 2 | 2 | 2 | 100.0% | 0.820 | +0.180 | 20.4% | [0.342, 1.000] | n/a | n/a |
| pick_log:Kalshi | NO | 0.80-0.85 | 1 | 1 | 1 | 100.0% | 0.840 | +0.160 | 17.7% | [0.207, 1.000] | n/a | n/a |
| pick_log:Dabble | NO | 0.85-0.90 | 1 | 1 | 1 | 100.0% | 0.855 | +0.145 | 17.0% | [0.207, 1.000] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.40-0.50 | 48 | 36 | 5 | 54.2% | 0.453 | +0.089 | 15.2% | [0.403, 0.674] | [-0.056, +0.240] | [-0.156, +0.471] |
| pick_log:Dabble | NO | 0.30-0.40 | 5 | 5 | 3 | 40.0% | 0.349 | +0.051 | 14.7% | [0.118, 0.769] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.50-0.60 | 111 | 74 | 6 | 64.0% | 0.554 | +0.085 | 11.9% | [0.547, 0.723] | [-0.012, +0.193] | [-0.051, +0.306] |
| pick_log:Dabble | NO | 0.40-0.50 | 191 | 24 | 3 | 52.4% | 0.475 | +0.048 | 10.1% | [0.453, 0.593] | [-0.046, +0.135] | [-0.097, +0.286] |
| pick_log:Dabble | NO | 0.50-0.60 | 1122 | 24 | 3 | 57.1% | 0.524 | +0.048 | 9.1% | [0.542, 0.600] | [+0.002, +0.093] | [+0.003, +0.178] |
| forward_tracker:Kalshi | NO | 0.40-0.50 | 45 | 37 | 6 | 51.1% | 0.453 | +0.058 | 8.7% | [0.370, 0.650] | [-0.087, +0.203] | [-0.222, +0.395] |
| forward_tracker:Kalshi | NO | 0.50-0.60 | 119 | 79 | 6 | 59.7% | 0.552 | +0.044 | 4.7% | [0.507, 0.680] | [-0.051, +0.134] | [-0.121, +0.206] |
| pick_log:Dabble | YES | 0.40-0.50 | 215 | 24 | 3 | 47.9% | 0.473 | +0.006 | 1.2% | [0.413, 0.546] | [-0.093, +0.097] | [-0.198, +0.206] |
| forward_tracker:Kalshi | YES | 0.60-0.70 | 254 | 163 | 6 | 67.3% | 0.651 | +0.023 | 1.0% | [0.613, 0.728] | [-0.043, +0.089] | [-0.089, +0.109] |
| pick_log:Dabble | YES | 0.60-0.70 | 61 | 22 | 3 | 63.9% | 0.633 | +0.006 | 1.0% | [0.514, 0.748] | [-0.128, +0.142] | [-0.201, +0.226] |
| forward_tracker:Kalshi | NO | 0.90-0.95 | 1381 | 268 | 6 | 92.4% | 0.921 | +0.003 | -0.2% | [0.909, 0.937] | [-0.013, +0.019] | [-0.020, +0.015] |
| forward_tracker:Kalshi | NO | 0.60-0.70 | 353 | 156 | 6 | 66.6% | 0.652 | +0.014 | -0.3% | [0.615, 0.713] | [-0.038, +0.066] | [-0.080, +0.075] |
| pick_log:Kalshi | YES | 0.20-0.30 | 13 | 11 | 2 | 23.1% | 0.220 | +0.011 | -0.6% | [0.082, 0.503] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.85-0.90 | 649 | 233 | 6 | 87.1% | 0.870 | +0.000 | -0.9% | [0.843, 0.894] | [-0.026, +0.025] | [-0.039, +0.020] |
| forward_tracker:Kalshi | NO | 0.70-0.80 | 1179 | 235 | 6 | 75.4% | 0.750 | +0.004 | -1.2% | [0.729, 0.778] | [-0.027, +0.032] | [-0.053, +0.025] |
| forward_tracker:Kalshi | NO | 0.80-0.85 | 846 | 219 | 6 | 81.6% | 0.821 | -0.006 | -1.9% | [0.788, 0.840] | [-0.036, +0.023] | [-0.055, +0.016] |
| forward_tracker:Kalshi | YES | 0.90-0.95 | 779 | 255 | 6 | 90.5% | 0.920 | -0.015 | -2.2% | [0.882, 0.924] | [-0.043, +0.011] | [-0.052, +0.006] |
| forward_tracker:Kalshi | YES | 0.95-1.00 | 492 | 206 | 6 | 94.9% | 0.970 | -0.021 | -2.3% | [0.926, 0.965] | [-0.045, +0.000] | [-0.048, -0.002] |
| forward_tracker:Kalshi | NO | 0.85-0.90 | 1120 | 246 | 6 | 85.3% | 0.871 | -0.019 | -3.0% | [0.831, 0.872] | [-0.041, +0.002] | [-0.055, -0.007] |
| forward_tracker:Kalshi | YES | 0.80-0.85 | 558 | 200 | 6 | 80.5% | 0.821 | -0.016 | -3.2% | [0.770, 0.835] | [-0.046, +0.012] | [-0.068, +0.002] |
| forward_tracker:Kalshi | NO | 0.95-1.00 | 1501 | 265 | 6 | 94.3% | 0.973 | -0.030 | -3.3% | [0.930, 0.953] | [-0.046, -0.016] | [-0.049, -0.018] |
| forward_tracker:Kalshi | YES | 0.70-0.80 | 996 | 241 | 6 | 73.5% | 0.747 | -0.012 | -3.4% | [0.707, 0.761] | [-0.043, +0.014] | [-0.074, +0.002] |
| pick_log:Dabble | NO | 0.70-0.80 | 7 | 3 | 2 | 71.4% | 0.745 | -0.031 | -4.1% | [0.359, 0.918] | n/a | n/a |
| pick_log:Dabble | NO | 0.60-0.70 | 115 | 23 | 3 | 59.1% | 0.632 | -0.041 | -6.4% | [0.500, 0.677] | [-0.133, +0.057] | [-0.210, +0.090] |
| pick_log:Dabble | YES | 0.50-0.60 | 1124 | 24 | 3 | 48.2% | 0.519 | -0.036 | -7.0% | [0.453, 0.511] | [-0.083, +0.011] | [-0.159, +0.021] |
| forward_tracker:Kalshi | NO | 0.30-0.40 | 9 | 8 | 5 | 33.3% | 0.363 | -0.030 | -12.2% | [0.121, 0.646] | n/a | n/a |
| pick_log:Kalshi | NO | 0.60-0.70 | 2 | 2 | 1 | 50.0% | 0.605 | -0.105 | -19.6% | [0.095, 0.905] | n/a | n/a |
| pick_log:Kalshi | YES | 0.00-0.10 | 19 | 9 | 2 | 5.3% | 0.065 | -0.012 | -23.7% | [0.009, 0.246] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.30-0.40 | 11 | 9 | 5 | 27.3% | 0.355 | -0.082 | -26.4% | [0.097, 0.566] | n/a | n/a |
| pick_log:Kalshi | YES | 0.10-0.20 | 38 | 17 | 2 | 7.9% | 0.145 | -0.066 | -48.7% | [0.027, 0.208] | [-0.145, +0.031] | [-1.000, +0.144] |
| pick_log:Kalshi | NO | 0.30-0.40 | 7 | 6 | 2 | 14.3% | 0.326 | -0.183 | -58.1% | [0.026, 0.513] | n/a | n/a |
| pick_log:Kalshi | NO | 0.20-0.30 | 2 | 2 | 1 | 0.0% | 0.250 | -0.250 | -100.0% | [0.000, 0.658] | n/a | n/a |
| pick_log:Kalshi | NO | 0.10-0.20 | 2 | 1 | 1 | 0.0% | 0.130 | -0.130 | -100.0% | [0.000, 0.658] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.20-0.30 | 2 | 2 | 2 | 0.0% | 0.270 | -0.270 | -100.0% | [0.000, 0.658] | n/a | n/a |
| forward_tracker:Kalshi | NO | 0.20-0.30 | 1 | 1 | 1 | 0.0% | 0.290 | -0.290 | -100.0% | [0.000, 0.793] | n/a | n/a |
| forward_tracker:Kalshi | NO | 0.10-0.20 | 1 | 1 | 1 | 0.0% | 0.150 | -0.150 | -100.0% | [0.000, 0.793] | n/a | n/a |
| pick_log:Dabble | NO | no_price | 717 | 24 | 3 | 61.9% | n/a | n/a | n/a | [0.583, 0.654] | n/a | n/a |
| pick_log:Dabble | YES | no_price | 164 | 24 | 3 | 50.6% | n/a | n/a | n/a | [0.430, 0.582] | n/a | n/a |

### Top positive-EV candidate slices (side x prot x family x ask band)

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| forward_tracker:Kalshi | NO | STD | ncaab | total | 0.60-0.70 | 30 | 27 | 5 | 86.7% | 0.658 | +0.209 | 28.7% | [0.703, 0.947] | [+0.066, +0.314] | [+0.075, +0.445] |
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+reb | 0.50-0.60 | 159 | 20 | 2 | 59.7% | 0.506 | +0.092 | 18.1% | [0.520, 0.671] | [+0.008, +0.172] | [+0.015, +0.339] |
| forward_tracker:Kalshi | YES | STD | ncaab | total | 0.50-0.60 | 73 | 52 | 5 | 65.8% | 0.551 | +0.106 | 15.6% | [0.543, 0.756] | [-0.034, +0.245] | [-0.090, +0.399] |
| pick_log:Dabble | YES | STD(Dabble) | nba | threes | 0.60-0.70 | 35 | 17 | 2 | 71.4% | 0.629 | +0.086 | 13.6% | [0.549, 0.837] | [-0.087, +0.265] | [-0.137, +0.420] |
| pick_log:Dabble | NO | STD(Dabble) | nba | reb+ast | 0.50-0.60 | 101 | 20 | 2 | 59.4% | 0.533 | +0.061 | 11.5% | [0.497, 0.685] | [-0.020, +0.138] | [-0.039, +0.260] |
| pick_log:Dabble | NO | STD(Dabble) | nba | points | 0.40-0.50 | 30 | 18 | 2 | 53.3% | 0.483 | +0.050 | 10.4% | [0.361, 0.698] | [-0.144, +0.225] | [-0.302, +0.465] |
| pick_log:Dabble | NO | STD(Dabble) | nba | rebounds | 0.50-0.60 | 132 | 20 | 2 | 59.8% | 0.543 | +0.055 | 10.1% | [0.513, 0.678] | [-0.014, +0.116] | [-0.026, +0.214] |
| forward_tracker:Kalshi | NO | STD | nba | rebounds | 0.60-0.70 | 53 | 26 | 5 | 73.6% | 0.657 | +0.079 | 9.4% | [0.604, 0.836] | [-0.070, +0.220] | [-0.127, +0.306] |
| pick_log:Dabble | NO | STD(Dabble) | nba | points | 0.50-0.60 | 178 | 20 | 2 | 55.6% | 0.510 | +0.046 | 9.1% | [0.483, 0.627] | [-0.016, +0.108] | [-0.031, +0.212] |
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+ast | 0.50-0.60 | 116 | 20 | 2 | 55.2% | 0.507 | +0.044 | 8.7% | [0.461, 0.639] | [-0.055, +0.136] | [-0.109, +0.267] |
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+reb+ast | 0.50-0.60 | 164 | 20 | 2 | 54.9% | 0.505 | +0.044 | 8.6% | [0.472, 0.623] | [-0.028, +0.121] | [-0.056, +0.241] |
| forward_tracker:Kalshi | NO | STD | nhl | points | 0.80-0.85 | 30 | 8 | 2 | 90.0% | 0.818 | +0.082 | 8.6% | [0.744, 0.965] | [-0.001, +0.154] | [-0.014, +0.175] |
| pick_log:Dabble | NO | STD(Dabble) | nba | assists | 0.50-0.60 | 89 | 20 | 2 | 59.6% | 0.552 | +0.043 | 7.8% | [0.492, 0.691] | [-0.071, +0.180] | [-0.130, +0.326] |
| forward_tracker:Kalshi | NO | STD | nba | assists | 0.70-0.80 | 141 | 44 | 5 | 81.6% | 0.755 | +0.060 | 6.1% | [0.744, 0.871] | [-0.001, +0.115] | [-0.019, +0.133] |
| forward_tracker:Kalshi | YES | STD | nba | assists | 0.80-0.85 | 51 | 29 | 5 | 86.3% | 0.818 | +0.044 | 4.1% | [0.743, 0.932] | [-0.054, +0.129] | [-0.077, +0.143] |

### Worst negative-EV slices (side x prot x family x ask band)

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Kalshi | YES | STD(no ticker) | nba | points | 0.10-0.20 | 36 | 17 | 2 | 8.3% | 0.146 | -0.063 | -46.1% | [0.029, 0.218] | [-0.141, +0.031] | [-1.000, +0.150] |
| pick_log:Dabble | YES | STD(Dabble) | nba | pts+ast | 0.50-0.60 | 128 | 20 | 2 | 39.8% | 0.505 | -0.107 | -21.2% | [0.318, 0.485] | [-0.182, -0.035] | [-0.361, -0.070] |
| pick_log:Dabble | YES | STD(Dabble) | nba | points | 0.40-0.50 | 30 | 18 | 2 | 40.0% | 0.477 | -0.077 | -16.2% | [0.246, 0.577] | [-0.242, +0.096] | [-0.512, +0.201] |
| forward_tracker:Kalshi | NO | STD | nhl | points | 0.85-0.90 | 39 | 8 | 2 | 76.9% | 0.872 | -0.103 | -12.6% | [0.617, 0.874] | [-0.262, +0.059] | [-0.307, +0.058] |
| pick_log:Dabble | YES | STD(Dabble) | nba | threes | 0.50-0.60 | 64 | 19 | 2 | 48.4% | 0.553 | -0.069 | -12.5% | [0.366, 0.604] | [-0.143, +0.003] | [-0.259, +0.005] |
| forward_tracker:Kalshi | YES | STD | ncaab | spread | 0.60-0.70 | 33 | 32 | 5 | 57.6% | 0.640 | -0.064 | -12.2% | [0.408, 0.728] | [-0.237, +0.108] | [-0.384, +0.140] |
| forward_tracker:Kalshi | YES | STD | nba | rebounds | 0.70-0.80 | 191 | 45 | 5 | 67.0% | 0.748 | -0.077 | -11.9% | [0.601, 0.733] | [-0.128, -0.022] | [-0.186, -0.046] |
| pick_log:Dabble | YES | STD(Dabble) | nba | reb+ast | 0.50-0.60 | 118 | 20 | 2 | 47.5% | 0.532 | -0.058 | -10.8% | [0.387, 0.564] | [-0.138, +0.022] | [-0.260, +0.042] |
| pick_log:Dabble | YES | STD(Dabble) | nba | pts+reb+ast | 0.50-0.60 | 200 | 20 | 2 | 45.0% | 0.503 | -0.053 | -10.5% | [0.383, 0.519] | [-0.117, +0.014] | [-0.234, +0.028] |
| forward_tracker:Kalshi | YES | STD | nba | points | 0.90-0.95 | 77 | 37 | 5 | 83.1% | 0.916 | -0.085 | -9.8% | [0.732, 0.899] | [-0.166, -0.005] | [-0.186, -0.011] |
| pick_log:Dabble | YES | STD(Dabble) | nba | assists | 0.50-0.60 | 69 | 19 | 2 | 49.3% | 0.546 | -0.053 | -9.7% | [0.378, 0.608] | [-0.135, +0.046] | [-0.247, +0.084] |
| forward_tracker:Kalshi | NO | STD | nba | points | 0.60-0.70 | 76 | 34 | 5 | 60.5% | 0.652 | -0.047 | -9.4% | [0.493, 0.708] | [-0.187, +0.094] | [-0.304, +0.116] |
| forward_tracker:Kalshi | NO | STD | nba | threes | 0.80-0.85 | 154 | 45 | 5 | 75.3% | 0.820 | -0.067 | -9.3% | [0.680, 0.815] | [-0.144, -0.009] | [-0.186, -0.023] |
| forward_tracker:Kalshi | NO | STD | nhl | points | 0.90-0.95 | 33 | 8 | 2 | 84.8% | 0.920 | -0.072 | -8.3% | [0.691, 0.933] | [-0.200, +0.056] | [-0.220, +0.055] |
| forward_tracker:Kalshi | YES | STD | nba | points | 0.80-0.85 | 110 | 38 | 5 | 76.4% | 0.822 | -0.059 | -8.3% | [0.676, 0.833] | [-0.133, +0.006] | [-0.172, -0.005] |

## Window: full_cumulative (n=113176, 2026-10-20 to 2026-12-25)

### board

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | 79847 | 761 | 52 | 57.2% | 0.546 | +0.009 | 1.6% | [0.569, 0.576] | [+0.005, +0.013] | [+0.009, +0.023] |
| pick_log:Kalshi | 2226 | 398 | 47 | 51.7% | 0.509 | +0.002 | -1.5% | [0.496, 0.538] | [-0.016, +0.020] | [-0.051, +0.019] |
| forward_tracker:Kalshi | 31103 | 942 | 21 | 83.3% | 0.843 | -0.010 | -2.2% | [0.829, 0.837] | [-0.016, -0.004] | [-0.029, -0.014] |

### board|side

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | NO | 48946 | 760 | 52 | 61.1% | 0.569 | +0.022 | 3.8% | [0.606, 0.615] | [+0.013, +0.030] | [+0.022, +0.054] |
| pick_log:Kalshi | NO | 670 | 159 | 37 | 73.3% | 0.728 | +0.008 | -0.3% | [0.698, 0.765] | [-0.029, +0.038] | [-0.054, +0.038] |
| pick_log:Dabble | YES | 30901 | 757 | 52 | 51.2% | 0.516 | -0.008 | -1.6% | [0.506, 0.517] | [-0.018, +0.002] | [-0.035, +0.003] |
| forward_tracker:Kalshi | NO | 20007 | 933 | 20 | 84.5% | 0.855 | -0.010 | -2.1% | [0.840, 0.850] | [-0.017, -0.002] | [-0.029, -0.012] |
| forward_tracker:Kalshi | YES | 11096 | 878 | 21 | 81.1% | 0.821 | -0.010 | -2.3% | [0.804, 0.818] | [-0.021, +0.002] | [-0.037, -0.009] |
| pick_log:Kalshi | YES | 1556 | 319 | 47 | 42.4% | 0.412 | -0.000 | -2.4% | [0.400, 0.449] | [-0.022, +0.022] | [-0.077, +0.028] |

### board|prot

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | STD(Dabble) | 79847 | 761 | 52 | 57.2% | 0.546 | +0.009 | 1.6% | [0.569, 0.576] | [+0.005, +0.012] | [+0.009, +0.023] |
| pick_log:Kalshi | STD | 940 | 139 | 13 | 85.2% | 0.835 | +0.021 | 1.5% | [0.828, 0.873] | [-0.005, +0.045] | [-0.016, +0.043] |
| forward_tracker:Kalshi | STD | 31103 | 942 | 21 | 83.3% | 0.843 | -0.010 | -2.2% | [0.829, 0.837] | [-0.016, -0.004] | [-0.028, -0.015] |
| pick_log:Kalshi | STD(no ticker) | 1286 | 316 | 46 | 27.2% | 0.283 | -0.011 | -7.4% | [0.249, 0.297] | [-0.038, +0.011] | [-0.163, +0.002] |

### board|side|prot

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | NO | STD(Dabble) | 48946 | 760 | 52 | 61.1% | 0.569 | +0.022 | 3.8% | [0.606, 0.615] | [+0.013, +0.031] | [+0.023, +0.054] |
| pick_log:Kalshi | NO | STD | 427 | 79 | 7 | 89.5% | 0.857 | +0.038 | 3.4% | [0.862, 0.920] | [+0.010, +0.064] | [+0.002, +0.064] |
| pick_log:Kalshi | YES | STD | 513 | 74 | 12 | 81.7% | 0.815 | +0.006 | -0.4% | [0.781, 0.848] | [-0.032, +0.043] | [-0.051, +0.040] |
| pick_log:Dabble | YES | STD(Dabble) | 30901 | 757 | 52 | 51.2% | 0.516 | -0.008 | -1.6% | [0.506, 0.517] | [-0.018, +0.002] | [-0.035, +0.004] |
| forward_tracker:Kalshi | NO | STD | 20007 | 933 | 20 | 84.5% | 0.855 | -0.010 | -2.1% | [0.840, 0.850] | [-0.018, -0.002] | [-0.030, -0.012] |
| forward_tracker:Kalshi | YES | STD | 11096 | 878 | 21 | 81.1% | 0.821 | -0.010 | -2.3% | [0.804, 0.818] | [-0.022, +0.002] | [-0.037, -0.009] |
| pick_log:Kalshi | YES | STD(no ticker) | 1043 | 295 | 46 | 23.1% | 0.234 | -0.003 | -5.3% | [0.206, 0.258] | [-0.028, +0.022] | [-0.154, +0.049] |
| pick_log:Kalshi | NO | STD(no ticker) | 243 | 84 | 37 | 44.9% | 0.497 | -0.045 | -11.6% | [0.387, 0.511] | [-0.127, +0.043] | [-0.278, +0.054] |

### board|family

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | nhl | saves | 444 | 243 | 41 | 55.0% | 0.501 | +0.048 | 9.5% | [0.503, 0.595] | [+0.002, +0.097] | [+0.004, +0.194] |
| pick_log:Dabble | nba | blocks | 407 | 152 | 39 | 65.4% | 0.577 | +0.054 | 9.3% | [0.606, 0.698] | [-0.011, +0.120] | [-0.019, +0.210] |
| pick_log:Dabble | nba | steals | 952 | 224 | 43 | 60.6% | 0.576 | +0.034 | 5.8% | [0.575, 0.637] | [-0.004, +0.070] | [-0.008, +0.122] |
| pick_log:Dabble | nfl | receptions | 1219 | 83 | 24 | 56.2% | 0.528 | +0.027 | 5.1% | [0.534, 0.590] | [-0.008, +0.060] | [-0.014, +0.113] |
| pick_log:Dabble | nba | assists | 7031 | 334 | 46 | 59.9% | 0.533 | +0.026 | 4.8% | [0.587, 0.610] | [+0.009, +0.041] | [+0.018, +0.078] |
| pick_log:Dabble | nba | rebounds | 7357 | 335 | 46 | 58.0% | 0.529 | +0.024 | 4.5% | [0.569, 0.591] | [+0.012, +0.036] | [+0.023, +0.069] |
| pick_log:Dabble | nfl | reception_yds | 1567 | 81 | 24 | 51.5% | 0.501 | +0.019 | 3.8% | [0.490, 0.540] | [-0.011, +0.050] | [-0.022, +0.100] |
| pick_log:Dabble | nba | reb+ast | 3917 | 319 | 44 | 54.3% | 0.522 | +0.016 | 3.0% | [0.527, 0.558] | [+0.003, +0.028] | [+0.005, +0.053] |
| pick_log:Kalshi | nhl | points | 293 | 44 | 5 | 88.4% | 0.850 | +0.034 | 2.9% | [0.842, 0.916] | [-0.008, +0.070] | [-0.020, +0.071] |
| pick_log:Kalshi | nfl | pass_yds | 16 | 12 | 2 | 93.8% | 0.908 | +0.029 | 2.6% | [0.717, 0.989] | n/a | n/a |
| pick_log:Kalshi | nba | rebounds | 271 | 89 | 28 | 77.9% | 0.743 | +0.026 | 2.2% | [0.725, 0.824] | [-0.020, +0.073] | [-0.042, +0.086] |
| pick_log:Kalshi | nba | assists | 211 | 87 | 32 | 64.5% | 0.619 | +0.025 | 2.1% | [0.578, 0.706] | [-0.036, +0.088] | [-0.076, +0.121] |
| pick_log:Dabble | nba | pts+reb | 5312 | 318 | 44 | 51.6% | 0.505 | +0.009 | 1.8% | [0.502, 0.529] | [-0.002, +0.019] | [-0.004, +0.037] |
| pick_log:Kalshi | nhl | goals | 45 | 14 | 3 | 84.4% | 0.822 | +0.023 | 1.8% | [0.712, 0.923] | [-0.081, +0.115] | [-0.107, +0.133] |
| pick_log:Dabble | nba | points | 8374 | 335 | 46 | 55.2% | 0.504 | +0.008 | 1.7% | [0.541, 0.562] | [-0.002, +0.019] | [-0.003, +0.037] |
| pick_log:Dabble | nhl | shots_on_goal | 11611 | 338 | 45 | 58.7% | 0.544 | +0.008 | 1.4% | [0.578, 0.596] | [-0.003, +0.020] | [-0.006, +0.037] |
| pick_log:Dabble | nfl | pass_yds | 250 | 83 | 25 | 50.0% | 0.502 | +0.006 | 1.2% | [0.438, 0.562] | [-0.056, +0.071] | [-0.113, +0.142] |
| pick_log:Dabble | nhl | assists | 5570 | 321 | 44 | 64.8% | 0.633 | +0.006 | 1.0% | [0.636, 0.661] | [-0.007, +0.019] | [-0.010, +0.031] |
| pick_log:Dabble | nba | pts+reb+ast | 8039 | 325 | 45 | 54.2% | 0.503 | +0.004 | 0.9% | [0.531, 0.553] | [-0.007, +0.016] | [-0.014, +0.031] |
| pick_log:Dabble | nhl | goals | 3561 | 317 | 44 | 71.8% | 0.716 | +0.002 | 0.2% | [0.703, 0.733] | [-0.013, +0.015] | [-0.018, +0.021] |
| pick_log:Dabble | nhl | points | 3020 | 322 | 44 | 55.9% | 0.560 | -0.001 | -0.2% | [0.541, 0.576] | [-0.017, +0.016] | [-0.031, +0.029] |
| pick_log:Dabble | nba | pts+ast | 4394 | 318 | 44 | 50.4% | 0.503 | -0.002 | -0.5% | [0.489, 0.518] | [-0.015, +0.010] | [-0.029, +0.020] |
| pick_log:Dabble | nba | threes | 5434 | 326 | 46 | 57.0% | 0.565 | -0.006 | -1.1% | [0.557, 0.583] | [-0.023, +0.008] | [-0.040, +0.015] |
| pick_log:Dabble | nfl | rush_yds | 610 | 81 | 24 | 50.8% | 0.503 | -0.006 | -1.2% | [0.469, 0.548] | [-0.047, +0.030] | [-0.092, +0.060] |
| forward_tracker:Kalshi | ncaab | moneyline | 431 | 430 | 20 | 80.0% | 0.805 | -0.004 | -1.7% | [0.760, 0.835] | [-0.043, +0.029] | [-0.064, +0.024] |
| forward_tracker:Kalshi | nba | assists | 2779 | 109 | 17 | 84.0% | 0.846 | -0.006 | -1.7% | [0.825, 0.853] | [-0.019, +0.006] | [-0.032, -0.003] |
| forward_tracker:Kalshi | nhl | points | 2136 | 99 | 14 | 82.4% | 0.831 | -0.007 | -1.9% | [0.807, 0.840] | [-0.030, +0.016] | [-0.047, +0.008] |
| forward_tracker:Kalshi | nba | threes | 3736 | 109 | 17 | 82.7% | 0.835 | -0.007 | -2.0% | [0.815, 0.839] | [-0.019, +0.004] | [-0.033, -0.006] |
| forward_tracker:Kalshi | ncaab | spread | 6604 | 726 | 19 | 85.4% | 0.865 | -0.011 | -2.0% | [0.845, 0.862] | [-0.025, +0.003] | [-0.036, -0.005] |
| forward_tracker:Kalshi | ncaab | total | 7591 | 727 | 19 | 83.6% | 0.845 | -0.009 | -2.0% | [0.828, 0.844] | [-0.025, +0.006] | [-0.038, -0.003] |
| forward_tracker:Kalshi | nba | rebounds | 4073 | 109 | 17 | 82.5% | 0.835 | -0.010 | -2.3% | [0.813, 0.837] | [-0.022, +0.002] | [-0.037, -0.008] |
| pick_log:Kalshi | nba | threes | 98 | 32 | 8 | 76.5% | 0.772 | -0.009 | -2.6% | [0.672, 0.838] | [-0.113, +0.097] | [-0.164, +0.107] |
| forward_tracker:Kalshi | nba | points | 3753 | 109 | 17 | 80.7% | 0.825 | -0.018 | -3.3% | [0.794, 0.819] | [-0.030, -0.006] | [-0.047, -0.019] |
| pick_log:Kalshi | nfl | reception_yds | 86 | 27 | 7 | 83.7% | 0.872 | -0.035 | -4.8% | [0.745, 0.900] | [-0.134, +0.051] | [-0.166, +0.050] |
| pick_log:Kalshi | nfl | receptions | 43 | 22 | 12 | 65.1% | 0.671 | -0.020 | -4.9% | [0.502, 0.776] | [-0.209, +0.194] | [-0.332, +0.273] |
| pick_log:Kalshi | nfl | rush_yds | 28 | 21 | 7 | 78.6% | 0.820 | -0.035 | -5.2% | [0.605, 0.898] | n/a | n/a |
| pick_log:Kalshi | nba | points | 1119 | 284 | 45 | 25.7% | 0.269 | -0.011 | -7.5% | [0.233, 0.284] | [-0.033, +0.013] | [-0.160, +0.009] |
| pick_log:Dabble | nfl | pass_tds | 157 | 76 | 21 | 53.5% | 0.587 | -0.048 | -8.3% | [0.457, 0.611] | [-0.132, +0.027] | [-0.224, +0.046] |
| pick_log:Kalshi | nfl | touchdowns | 11 | 9 | 2 | 54.5% | 0.586 | -0.041 | -9.6% | [0.280, 0.787] | n/a | n/a |
| pick_log:Dabble | nfl | targets6 | 418 | 64 | 20 | 48.6% | n/a | n/a | n/a | [0.438, 0.533] | n/a | n/a |
| pick_log:Dabble | nfl | pass_attempts | 203 | 76 | 21 | 50.7% | n/a | n/a | n/a | [0.439, 0.575] | n/a | n/a |
| pick_log:Kalshi | nba | reb+ast | 1 | 1 | 1 | 0.0% | n/a | n/a | n/a | [0.000, 0.793] | n/a | n/a |
| pick_log:Kalshi | nba | pts+ast | 1 | 1 | 1 | 0.0% | n/a | n/a | n/a | [0.000, 0.793] | n/a | n/a |
| pick_log:Kalshi | nba | pts+reb | 1 | 1 | 1 | 0.0% | n/a | n/a | n/a | [0.000, 0.793] | n/a | n/a |
| pick_log:Kalshi | nhl | assists | 1 | 1 | 1 | 100.0% | n/a | n/a | n/a | [0.207, 1.000] | n/a | n/a |
| pick_log:Kalshi | nhl | shots_on_goal | 1 | 1 | 1 | 0.0% | n/a | n/a | n/a | [0.000, 0.793] | n/a | n/a |

### board|ask_band

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | 0.10-0.20 | 30 | 25 | 19 | 26.7% | 0.172 | +0.095 | 55.4% | [0.142, 0.444] | [-0.039, +0.258] | [-0.231, +1.478] |
| pick_log:Dabble | 0.30-0.40 | 621 | 319 | 49 | 40.3% | 0.362 | +0.040 | 11.1% | [0.365, 0.442] | [+0.006, +0.075] | [+0.017, +0.206] |
| pick_log:Dabble | 0.85-0.90 | 36 | 30 | 21 | 91.7% | 0.865 | +0.052 | 6.0% | [0.782, 0.971] | [-0.044, +0.135] | [-0.050, +0.156] |
| pick_log:Kalshi | 0.20-0.30 | 236 | 169 | 43 | 25.4% | 0.230 | +0.025 | 5.1% | [0.203, 0.313] | [-0.030, +0.086] | [-0.175, +0.302] |
| pick_log:Dabble | 0.40-0.50 | 11370 | 742 | 51 | 49.7% | 0.475 | +0.022 | 4.7% | [0.488, 0.506] | [+0.013, +0.032] | [+0.027, +0.067] |
| pick_log:Kalshi | 0.70-0.80 | 200 | 114 | 30 | 80.5% | 0.757 | +0.048 | 4.6% | [0.745, 0.854] | [-0.028, +0.125] | [-0.053, +0.145] |
| pick_log:Kalshi | 0.85-0.90 | 257 | 112 | 20 | 91.1% | 0.870 | +0.041 | 3.7% | [0.869, 0.940] | [+0.008, +0.072] | [+0.000, +0.073] |
| forward_tracker:Kalshi | 0.40-0.50 | 234 | 190 | 20 | 48.7% | 0.454 | +0.033 | 3.3% | [0.424, 0.551] | [-0.036, +0.099] | [-0.113, +0.173] |
| pick_log:Kalshi | 0.90-0.95 | 170 | 77 | 18 | 94.1% | 0.917 | +0.024 | 2.0% | [0.895, 0.968] | [-0.021, +0.060] | [-0.029, +0.059] |
| pick_log:Dabble | 0.60-0.70 | 5919 | 700 | 49 | 64.9% | 0.642 | +0.007 | 1.1% | [0.637, 0.661] | [-0.005, +0.019] | [-0.008, +0.029] |
| pick_log:Dabble | 0.70-0.80 | 3562 | 333 | 46 | 75.6% | 0.748 | +0.008 | 1.1% | [0.742, 0.770] | [-0.007, +0.024] | [-0.009, +0.032] |
| pick_log:Dabble | 0.50-0.60 | 34046 | 736 | 50 | 53.5% | 0.532 | +0.004 | 0.7% | [0.530, 0.541] | [-0.002, +0.009] | [-0.003, +0.018] |
| pick_log:Kalshi | 0.00-0.10 | 183 | 132 | 40 | 7.1% | 0.066 | +0.005 | 0.6% | [0.042, 0.118] | [-0.032, +0.045] | [-0.516, +0.582] |
| pick_log:Dabble | 0.80-0.85 | 598 | 265 | 44 | 80.9% | 0.816 | -0.006 | -0.8% | [0.776, 0.839] | [-0.038, +0.023] | [-0.047, +0.028] |
| pick_log:Kalshi | 0.95-1.00 | 93 | 37 | 8 | 95.7% | 0.962 | -0.005 | -0.8% | [0.895, 0.983] | [-0.061, +0.037] | [-0.065, +0.035] |
| forward_tracker:Kalshi | 0.90-0.95 | 6456 | 932 | 21 | 91.2% | 0.920 | -0.008 | -1.4% | [0.905, 0.919] | [-0.016, -0.000] | [-0.023, -0.006] |
| pick_log:Kalshi | 0.30-0.40 | 103 | 81 | 36 | 35.0% | 0.339 | +0.010 | -1.5% | [0.264, 0.445] | [-0.087, +0.108] | [-0.289, +0.263] |
| forward_tracker:Kalshi | 0.70-0.80 | 6530 | 929 | 20 | 74.7% | 0.747 | +0.000 | -1.7% | [0.737, 0.758] | [-0.011, +0.010] | [-0.032, -0.004] |
| pick_log:Dabble | 0.20-0.30 | 230 | 159 | 41 | 25.7% | 0.262 | -0.005 | -2.0% | [0.204, 0.317] | [-0.059, +0.053] | [-0.225, +0.204] |
| forward_tracker:Kalshi | 0.85-0.90 | 5408 | 924 | 20 | 86.1% | 0.871 | -0.010 | -2.0% | [0.852, 0.870] | [-0.019, -0.000] | [-0.030, -0.009] |
| forward_tracker:Kalshi | 0.80-0.85 | 4160 | 873 | 20 | 81.0% | 0.821 | -0.011 | -2.6% | [0.798, 0.822] | [-0.022, +0.003] | [-0.039, -0.009] |
| forward_tracker:Kalshi | 0.95-1.00 | 5706 | 893 | 21 | 94.6% | 0.972 | -0.026 | -2.8% | [0.940, 0.952] | [-0.034, -0.018] | [-0.037, -0.021] |
| pick_log:Kalshi | 0.80-0.85 | 203 | 113 | 27 | 80.8% | 0.821 | -0.013 | -2.9% | [0.748, 0.856] | [-0.066, +0.036] | [-0.092, +0.031] |
| pick_log:Kalshi | 0.50-0.60 | 82 | 59 | 28 | 54.9% | 0.548 | +0.001 | -2.9% | [0.441, 0.652] | [-0.114, +0.101] | [-0.235, +0.147] |
| forward_tracker:Kalshi | 0.60-0.70 | 1894 | 786 | 21 | 64.7% | 0.652 | -0.005 | -3.2% | [0.625, 0.668] | [-0.028, +0.016] | [-0.065, -0.000] |
| forward_tracker:Kalshi | 0.30-0.40 | 58 | 53 | 20 | 36.2% | 0.364 | -0.002 | -4.8% | [0.251, 0.491] | [-0.118, +0.126] | [-0.350, +0.288] |
| forward_tracker:Kalshi | 0.50-0.60 | 645 | 428 | 20 | 54.3% | 0.553 | -0.010 | -4.8% | [0.504, 0.581] | [-0.054, +0.035] | [-0.125, +0.030] |
| pick_log:Dabble | 0.90-0.95 | 14 | 3 | 3 | 85.7% | 0.922 | -0.065 | -7.0% | [0.601, 0.960] | n/a | n/a |
| pick_log:Kalshi | 0.40-0.50 | 86 | 59 | 31 | 41.9% | 0.444 | -0.025 | -9.2% | [0.320, 0.524] | [-0.140, +0.075] | [-0.338, +0.126] |
| pick_log:Kalshi | 0.60-0.70 | 104 | 73 | 28 | 57.7% | 0.646 | -0.069 | -12.9% | [0.481, 0.667] | [-0.169, +0.032] | [-0.280, +0.024] |
| pick_log:Kalshi | 0.10-0.20 | 451 | 237 | 45 | 11.3% | 0.145 | -0.032 | -26.2% | [0.087, 0.146] | [-0.059, -0.001] | [-0.446, -0.061] |
| forward_tracker:Kalshi | 0.20-0.30 | 11 | 11 | 8 | 9.1% | 0.271 | -0.180 | -68.1% | [0.016, 0.377] | n/a | n/a |
| forward_tracker:Kalshi | 0.10-0.20 | 1 | 1 | 1 | 0.0% | 0.150 | -0.150 | -100.0% | [0.000, 0.793] | n/a | n/a |
| pick_log:Dabble | no_price | 23421 | 731 | 50 | 61.7% | n/a | n/a | n/a | [0.610, 0.623] | n/a | n/a |
| pick_log:Kalshi | no_price | 58 | 8 | 2 | 72.4% | n/a | n/a | n/a | [0.598, 0.822] | n/a | n/a |

### board|side|ask_band

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | YES | 0.10-0.20 | 30 | 25 | 19 | 26.7% | 0.172 | +0.095 | 55.4% | [0.142, 0.444] | [-0.044, +0.250] | [-0.259, +1.416] |
| pick_log:Kalshi | NO | 0.10-0.20 | 17 | 14 | 13 | 17.6% | 0.141 | +0.035 | 17.9% | [0.062, 0.410] | n/a | n/a |
| pick_log:Dabble | NO | 0.30-0.40 | 232 | 180 | 47 | 43.1% | 0.376 | +0.055 | 14.5% | [0.369, 0.495] | [-0.008, +0.114] | [-0.023, +0.303] |
| forward_tracker:Kalshi | NO | 0.30-0.40 | 28 | 26 | 16 | 42.9% | 0.366 | +0.062 | 12.1% | [0.265, 0.609] | n/a | n/a |
| pick_log:Kalshi | NO | 0.70-0.80 | 81 | 57 | 23 | 85.2% | 0.764 | +0.088 | 9.7% | [0.759, 0.913] | [-0.004, +0.168] | [-0.022, +0.201] |
| pick_log:Dabble | NO | 0.40-0.50 | 5162 | 711 | 51 | 52.0% | 0.474 | +0.046 | 9.6% | [0.506, 0.533] | [+0.029, +0.062] | [+0.061, +0.130] |
| pick_log:Dabble | YES | 0.30-0.40 | 389 | 236 | 45 | 38.6% | 0.354 | +0.032 | 8.9% | [0.339, 0.435] | [-0.015, +0.078] | [-0.043, +0.220] |
| forward_tracker:Kalshi | NO | 0.40-0.50 | 104 | 93 | 18 | 51.0% | 0.453 | +0.057 | 8.4% | [0.415, 0.604] | [-0.038, +0.153] | [-0.119, +0.291] |
| pick_log:Kalshi | YES | 0.30-0.40 | 71 | 59 | 33 | 38.0% | 0.338 | +0.043 | 7.6% | [0.276, 0.497] | [-0.069, +0.154] | [-0.241, +0.391] |
| pick_log:Kalshi | YES | 0.20-0.30 | 214 | 158 | 43 | 25.7% | 0.227 | +0.030 | 7.2% | [0.203, 0.319] | [-0.025, +0.091] | [-0.154, +0.330] |
| pick_log:Kalshi | YES | 0.50-0.60 | 38 | 33 | 17 | 60.5% | 0.551 | +0.054 | 6.4% | [0.447, 0.744] | [-0.095, +0.196] | [-0.198, +0.317] |
| pick_log:Dabble | NO | 0.85-0.90 | 36 | 30 | 21 | 91.7% | 0.865 | +0.052 | 6.0% | [0.782, 0.971] | [-0.051, +0.134] | [-0.059, +0.155] |
| pick_log:Kalshi | YES | 0.85-0.90 | 113 | 60 | 18 | 92.0% | 0.870 | +0.051 | 4.9% | [0.856, 0.958] | [+0.001, +0.096] | [-0.008, +0.100] |
| pick_log:Dabble | NO | 0.50-0.60 | 17618 | 734 | 49 | 55.6% | 0.534 | +0.022 | 4.1% | [0.549, 0.564] | [+0.011, +0.033] | [+0.020, +0.062] |
| pick_log:Dabble | YES | 0.70-0.80 | 4 | 3 | 2 | 75.0% | 0.722 | +0.028 | 3.9% | [0.301, 0.954] | n/a | n/a |
| pick_log:Kalshi | NO | 0.90-0.95 | 80 | 37 | 6 | 95.0% | 0.916 | +0.034 | 3.1% | [0.878, 0.980] | [-0.029, +0.082] | [-0.038, +0.083] |
| pick_log:Kalshi | NO | 0.85-0.90 | 144 | 54 | 10 | 90.3% | 0.870 | +0.033 | 2.8% | [0.843, 0.941] | [-0.016, +0.074] | [-0.027, +0.075] |
| pick_log:Dabble | YES | 0.60-0.70 | 1519 | 570 | 49 | 64.3% | 0.629 | +0.014 | 2.2% | [0.618, 0.666] | [-0.010, +0.040] | [-0.017, +0.064] |
| pick_log:Kalshi | NO | 0.95-1.00 | 53 | 18 | 5 | 98.1% | 0.962 | +0.019 | 1.7% | [0.901, 0.997] | [-0.021, +0.040] | [-0.024, +0.038] |
| pick_log:Kalshi | YES | 0.00-0.10 | 182 | 131 | 40 | 7.1% | 0.066 | +0.005 | 1.3% | [0.042, 0.118] | [-0.031, +0.049] | [-0.502, +0.641] |
| pick_log:Kalshi | YES | 0.90-0.95 | 90 | 41 | 14 | 93.3% | 0.918 | +0.016 | 1.1% | [0.862, 0.969] | [-0.054, +0.070] | [-0.064, +0.070] |
| pick_log:Dabble | NO | 0.70-0.80 | 3558 | 331 | 46 | 75.6% | 0.748 | +0.008 | 1.1% | [0.742, 0.770] | [-0.007, +0.023] | [-0.009, +0.031] |
| pick_log:Kalshi | YES | 0.70-0.80 | 119 | 63 | 20 | 77.3% | 0.753 | +0.021 | 1.0% | [0.690, 0.839] | [-0.090, +0.116] | [-0.136, +0.135] |
| pick_log:Dabble | NO | 0.60-0.70 | 4400 | 674 | 49 | 65.2% | 0.647 | +0.005 | 0.8% | [0.638, 0.666] | [-0.011, +0.021] | [-0.017, +0.032] |
| pick_log:Dabble | YES | 0.40-0.50 | 6208 | 716 | 51 | 47.8% | 0.475 | +0.003 | 0.7% | [0.466, 0.491] | [-0.013, +0.020] | [-0.027, +0.041] |
| pick_log:Kalshi | NO | 0.80-0.85 | 98 | 57 | 15 | 82.7% | 0.822 | +0.005 | -0.7% | [0.740, 0.889] | [-0.076, +0.081] | [-0.104, +0.085] |
| forward_tracker:Kalshi | YES | 0.60-0.70 | 807 | 513 | 21 | 66.2% | 0.650 | +0.011 | -0.7% | [0.628, 0.694] | [-0.025, +0.045] | [-0.061, +0.044] |
| forward_tracker:Kalshi | YES | 0.40-0.50 | 130 | 105 | 19 | 46.9% | 0.455 | +0.014 | -0.7% | [0.386, 0.555] | [-0.070, +0.106] | [-0.185, +0.187] |
| pick_log:Dabble | NO | 0.80-0.85 | 598 | 265 | 44 | 80.9% | 0.816 | -0.006 | -0.8% | [0.776, 0.839] | [-0.036, +0.023] | [-0.045, +0.028] |
| forward_tracker:Kalshi | NO | 0.70-0.80 | 3681 | 803 | 20 | 75.1% | 0.748 | +0.004 | -1.2% | [0.737, 0.765] | [-0.011, +0.020] | [-0.031, +0.008] |
| forward_tracker:Kalshi | NO | 0.90-0.95 | 4302 | 910 | 20 | 91.4% | 0.920 | -0.006 | -1.2% | [0.905, 0.922] | [-0.016, +0.003] | [-0.022, -0.002] |
| forward_tracker:Kalshi | YES | 0.85-0.90 | 1806 | 734 | 20 | 86.4% | 0.870 | -0.006 | -1.6% | [0.848, 0.879] | [-0.023, +0.011] | [-0.035, +0.003] |
| pick_log:Dabble | YES | 0.20-0.30 | 226 | 155 | 41 | 25.7% | 0.261 | -0.005 | -1.8% | [0.204, 0.317] | [-0.061, +0.060] | [-0.235, +0.228] |
| forward_tracker:Kalshi | YES | 0.90-0.95 | 2154 | 797 | 21 | 90.8% | 0.920 | -0.012 | -1.9% | [0.895, 0.920] | [-0.028, +0.002] | [-0.035, -0.004] |
| forward_tracker:Kalshi | NO | 0.85-0.90 | 3602 | 853 | 20 | 86.0% | 0.871 | -0.011 | -2.2% | [0.848, 0.871] | [-0.023, -0.000] | [-0.035, -0.009] |
| forward_tracker:Kalshi | NO | 0.80-0.85 | 2576 | 747 | 20 | 81.3% | 0.821 | -0.008 | -2.2% | [0.798, 0.828] | [-0.024, +0.009] | [-0.041, -0.002] |
| forward_tracker:Kalshi | YES | 0.70-0.80 | 2849 | 792 | 20 | 74.2% | 0.747 | -0.005 | -2.4% | [0.726, 0.758] | [-0.024, +0.014] | [-0.049, +0.001] |
| forward_tracker:Kalshi | NO | 0.95-1.00 | 4321 | 871 | 20 | 94.8% | 0.972 | -0.024 | -2.7% | [0.941, 0.954] | [-0.034, -0.015] | [-0.037, -0.017] |
| pick_log:Dabble | YES | 0.50-0.60 | 16428 | 729 | 50 | 51.3% | 0.529 | -0.016 | -3.0% | [0.505, 0.521] | [-0.027, -0.004] | [-0.052, -0.008] |
| forward_tracker:Kalshi | YES | 0.80-0.85 | 1584 | 616 | 20 | 80.5% | 0.820 | -0.015 | -3.1% | [0.785, 0.824] | [-0.036, +0.004] | [-0.056, -0.007] |
| forward_tracker:Kalshi | YES | 0.95-1.00 | 1385 | 578 | 21 | 94.0% | 0.971 | -0.031 | -3.4% | [0.926, 0.951] | [-0.049, -0.015] | [-0.052, -0.017] |
| forward_tracker:Kalshi | YES | 0.50-0.60 | 344 | 258 | 20 | 54.9% | 0.552 | -0.003 | -3.5% | [0.497, 0.601] | [-0.059, +0.056] | [-0.133, +0.069] |
| pick_log:Kalshi | YES | 0.95-1.00 | 40 | 19 | 4 | 92.5% | 0.963 | -0.038 | -4.2% | [0.801, 0.974] | [-0.145, +0.041] | [-0.153, +0.040] |
| pick_log:Kalshi | YES | 0.80-0.85 | 105 | 59 | 21 | 79.0% | 0.821 | -0.030 | -4.9% | [0.703, 0.857] | [-0.112, +0.048] | [-0.147, +0.045] |
| forward_tracker:Kalshi | NO | 0.60-0.70 | 1087 | 516 | 20 | 63.6% | 0.653 | -0.018 | -5.0% | [0.607, 0.664] | [-0.048, +0.012] | [-0.096, -0.006] |
| pick_log:Kalshi | YES | 0.60-0.70 | 66 | 46 | 19 | 62.1% | 0.646 | -0.024 | -6.1% | [0.501, 0.729] | [-0.148, +0.108] | [-0.250, +0.139] |
| forward_tracker:Kalshi | NO | 0.50-0.60 | 301 | 227 | 20 | 53.5% | 0.554 | -0.019 | -6.4% | [0.478, 0.590] | [-0.080, +0.044] | [-0.172, +0.048] |
| pick_log:Dabble | NO | 0.90-0.95 | 14 | 3 | 3 | 85.7% | 0.922 | -0.065 | -7.0% | [0.601, 0.960] | n/a | n/a |
| pick_log:Kalshi | NO | 0.40-0.50 | 56 | 35 | 21 | 42.9% | 0.446 | -0.018 | -7.6% | [0.308, 0.559] | [-0.161, +0.127] | [-0.384, +0.239] |
| pick_log:Dabble | NO | 0.20-0.30 | 4 | 4 | 2 | 25.0% | 0.276 | -0.026 | -9.4% | [0.046, 0.699] | n/a | n/a |
| pick_log:Kalshi | NO | 0.50-0.60 | 44 | 30 | 20 | 50.0% | 0.545 | -0.045 | -11.1% | [0.358, 0.642] | [-0.183, +0.085] | [-0.357, +0.119] |
| pick_log:Kalshi | YES | 0.40-0.50 | 30 | 27 | 19 | 40.0% | 0.439 | -0.039 | -12.3% | [0.246, 0.577] | [-0.206, +0.138] | [-0.487, +0.268] |
| pick_log:Kalshi | NO | 0.20-0.30 | 22 | 20 | 14 | 22.7% | 0.251 | -0.024 | -13.9% | [0.101, 0.434] | n/a | n/a |
| forward_tracker:Kalshi | YES | 0.30-0.40 | 30 | 27 | 18 | 30.0% | 0.362 | -0.062 | -20.7% | [0.167, 0.479] | [-0.213, +0.111] | [-0.598, +0.254] |
| pick_log:Kalshi | NO | 0.30-0.40 | 32 | 28 | 20 | 28.1% | 0.343 | -0.062 | -21.6% | [0.156, 0.454] | [-0.237, +0.123] | [-0.689, +0.304] |
| pick_log:Kalshi | NO | 0.60-0.70 | 38 | 31 | 20 | 50.0% | 0.647 | -0.147 | -24.6% | [0.348, 0.652] | [-0.305, +0.007] | [-0.479, -0.014] |
| pick_log:Kalshi | YES | 0.10-0.20 | 434 | 234 | 45 | 11.1% | 0.145 | -0.034 | -27.9% | [0.084, 0.144] | [-0.064, -0.006] | [-0.477, -0.098] |
| forward_tracker:Kalshi | YES | 0.20-0.30 | 7 | 7 | 7 | 14.3% | 0.267 | -0.124 | -49.1% | [0.026, 0.513] | n/a | n/a |
| forward_tracker:Kalshi | NO | 0.20-0.30 | 4 | 4 | 3 | 0.0% | 0.277 | -0.277 | -100.0% | [0.000, 0.490] | n/a | n/a |
| pick_log:Kalshi | NO | 0.00-0.10 | 1 | 1 | 1 | 0.0% | 0.080 | -0.080 | -100.0% | [0.000, 0.793] | n/a | n/a |
| forward_tracker:Kalshi | NO | 0.10-0.20 | 1 | 1 | 1 | 0.0% | 0.150 | -0.150 | -100.0% | [0.000, 0.793] | n/a | n/a |
| pick_log:Dabble | NO | no_price | 17324 | 731 | 50 | 64.8% | n/a | n/a | n/a | [0.641, 0.655] | n/a | n/a |
| pick_log:Dabble | YES | no_price | 6097 | 731 | 50 | 52.8% | n/a | n/a | n/a | [0.515, 0.540] | n/a | n/a |
| pick_log:Kalshi | YES | no_price | 54 | 7 | 2 | 75.9% | n/a | n/a | n/a | [0.631, 0.854] | n/a | n/a |
| pick_log:Kalshi | NO | no_price | 4 | 2 | 1 | 25.0% | n/a | n/a | n/a | [0.046, 0.699] | n/a | n/a |

### Top positive-EV candidate slices (side x prot x family x ask band)

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | YES | STD(Dabble) | nhl | goals | 0.30-0.40 | 31 | 30 | 16 | 45.2% | 0.346 | +0.105 | 30.4% | [0.292, 0.622] | [-0.075, +0.289] | [-0.215, +0.841] |
| pick_log:Dabble | NO | STD(Dabble) | nba | reb+ast | 0.40-0.50 | 391 | 211 | 43 | 57.3% | 0.470 | +0.103 | 21.8% | [0.523, 0.621] | [+0.055, +0.154] | [+0.116, +0.326] |
| pick_log:Dabble | NO | STD(Dabble) | nba | assists | 0.60-0.70 | 39 | 31 | 14 | 74.4% | 0.620 | +0.124 | 20.0% | [0.589, 0.854] | [-0.010, +0.245] | [-0.016, +0.394] |
| pick_log:Dabble | NO | STD(Dabble) | nba | blocks | 0.50-0.60 | 51 | 48 | 31 | 64.7% | 0.555 | +0.092 | 16.6% | [0.510, 0.764] | [-0.045, +0.209] | [-0.081, +0.374] |
| pick_log:Dabble | NO | STD(Dabble) | nhl | points | 0.30-0.40 | 31 | 26 | 19 | 41.9% | 0.360 | +0.059 | 16.4% | [0.264, 0.592] | [-0.102, +0.214] | [-0.277, +0.598] |
| pick_log:Dabble | YES | STD(Dabble) | nhl | assists | 0.60-0.70 | 58 | 48 | 30 | 72.4% | 0.632 | +0.093 | 14.7% | [0.598, 0.822] | [-0.023, +0.213] | [-0.037, +0.335] |
| pick_log:Dabble | NO | STD(Dabble) | nba | pts+reb | 0.40-0.50 | 473 | 221 | 43 | 55.2% | 0.483 | +0.069 | 14.3% | [0.507, 0.596] | [+0.022, +0.111] | [+0.046, +0.230] |
| pick_log:Dabble | NO | STD(Dabble) | nhl | shots_on_goal | 0.30-0.40 | 160 | 129 | 39 | 43.8% | 0.383 | +0.054 | 14.2% | [0.363, 0.515] | [-0.024, +0.132] | [-0.062, +0.343] |
| pick_log:Dabble | NO | STD(Dabble) | nfl | pass_yds | 0.40-0.50 | 38 | 30 | 12 | 55.3% | 0.486 | +0.067 | 13.7% | [0.397, 0.699] | [-0.093, +0.230] | [-0.190, +0.475] |
| pick_log:Dabble | YES | STD(Dabble) | nba | assists | 0.40-0.50 | 243 | 177 | 44 | 52.3% | 0.462 | +0.061 | 13.2% | [0.460, 0.585] | [-0.007, +0.125] | [-0.015, +0.271] |
| pick_log:Dabble | YES | STD(Dabble) | nhl | assists | 0.30-0.40 | 207 | 137 | 35 | 39.1% | 0.346 | +0.046 | 13.2% | [0.327, 0.459] | [-0.016, +0.111] | [-0.045, +0.321] |
| pick_log:Dabble | NO | STD(Dabble) | nhl | saves | 0.40-0.50 | 119 | 105 | 34 | 54.6% | 0.484 | +0.062 | 12.8% | [0.457, 0.633] | [-0.031, +0.151] | [-0.064, +0.312] |
| pick_log:Dabble | NO | STD(Dabble) | nba | rebounds | 0.40-0.50 | 477 | 256 | 43 | 52.0% | 0.461 | +0.059 | 12.7% | [0.475, 0.564] | [+0.012, +0.105] | [+0.026, +0.228] |
| pick_log:Dabble | YES | STD(Dabble) | nba | blocks | 0.50-0.60 | 62 | 47 | 26 | 61.3% | 0.545 | +0.068 | 12.5% | [0.488, 0.724] | [-0.059, +0.193] | [-0.109, +0.355] |
| forward_tracker:Kalshi | NO | STD | ncaab | spread | 0.40-0.50 | 74 | 70 | 15 | 52.7% | 0.452 | +0.075 | 12.2% | [0.415, 0.637] | [-0.043, +0.182] | [-0.128, +0.350] |

### Worst negative-EV slices (side x prot x family x ask band)

| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |
|---|---|---|---|---|---|---|---|---|---|---|
| pick_log:Dabble | YES | STD(Dabble) | nfl | pass_tds | 0.50-0.60 | 43 | 35 | 13 | 34.9% | 0.554 | -0.205 | -37.0% | [0.224, 0.498] | [-0.337, -0.051] | [-0.612, -0.093] |
| pick_log:Kalshi | YES | STD(no ticker) | nba | points | 0.10-0.20 | 410 | 226 | 45 | 11.2% | 0.145 | -0.033 | -27.0% | [0.085, 0.146] | [-0.063, -0.002] | [-0.465, -0.070] |
| pick_log:Dabble | YES | STD(Dabble) | nba | steals | 0.60-0.70 | 38 | 27 | 15 | 47.4% | 0.649 | -0.175 | -27.0% | [0.325, 0.627] | [-0.324, -0.009] | [-0.499, -0.014] |
| pick_log:Dabble | NO | STD(Dabble) | nfl | pass_yds | 0.50-0.60 | 82 | 51 | 18 | 41.5% | 0.506 | -0.091 | -18.0% | [0.314, 0.523] | [-0.199, +0.022] | [-0.394, +0.043] |
| forward_tracker:Kalshi | YES | STD | nba | rebounds | 0.60-0.70 | 57 | 44 | 15 | 57.9% | 0.665 | -0.086 | -14.9% | [0.450, 0.698] | [-0.221, +0.058] | [-0.347, +0.063] |
| pick_log:Kalshi | NO | STD(no ticker) | nba | points | 0.40-0.50 | 30 | 20 | 13 | 40.0% | 0.447 | -0.047 | -13.8% | [0.246, 0.577] | [-0.235, +0.112] | [-0.547, +0.202] |
| pick_log:Dabble | YES | STD(Dabble) | nfl | rush_yds | 0.40-0.50 | 94 | 53 | 18 | 42.6% | 0.488 | -0.062 | -12.8% | [0.330, 0.526] | [-0.167, +0.047] | [-0.343, +0.097] |
| forward_tracker:Kalshi | NO | STD | nhl | points | 0.60-0.70 | 187 | 78 | 14 | 59.4% | 0.656 | -0.062 | -11.6% | [0.522, 0.661] | [-0.129, -0.000] | [-0.215, -0.024] |
| forward_tracker:Kalshi | NO | STD | nba | threes | 0.60-0.70 | 124 | 67 | 15 | 59.7% | 0.659 | -0.062 | -11.5% | [0.509, 0.679] | [-0.138, +0.017] | [-0.228, +0.001] |
| forward_tracker:Kalshi | NO | STD | ncaab | spread | 0.50-0.60 | 169 | 149 | 19 | 50.3% | 0.548 | -0.045 | -11.0% | [0.428, 0.577] | [-0.133, +0.037] | [-0.267, +0.035] |
| pick_log:Dabble | NO | STD(Dabble) | nfl | pass_tds | 0.60-0.70 | 37 | 31 | 8 | 56.8% | 0.637 | -0.070 | -11.0% | [0.409, 0.713] | [-0.234, +0.088] | [-0.367, +0.136] |
| pick_log:Dabble | YES | STD(Dabble) | nhl | shots_on_goal | 0.40-0.50 | 245 | 173 | 42 | 41.6% | 0.464 | -0.048 | -10.3% | [0.356, 0.479] | [-0.108, +0.013] | [-0.233, +0.027] |
| forward_tracker:Kalshi | NO | STD | nhl | points | 0.95-1.00 | 112 | 53 | 13 | 87.5% | 0.961 | -0.086 | -9.2% | [0.801, 0.924] | [-0.147, -0.031] | [-0.155, -0.035] |
| pick_log:Dabble | YES | STD(Dabble) | nba | pts+ast | 0.50-0.60 | 1604 | 311 | 44 | 46.6% | 0.510 | -0.044 | -8.6% | [0.442, 0.491] | [-0.068, -0.020] | [-0.133, -0.039] |
| forward_tracker:Kalshi | NO | STD | nba | assists | 0.80-0.85 | 288 | 104 | 17 | 76.4% | 0.822 | -0.058 | -8.2% | [0.712, 0.809] | [-0.105, -0.010] | [-0.139, -0.024] |
