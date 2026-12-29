# CLV / line-movement ledger summary

Generated 2026-12-25T01:48:35-08:00 (America/Los_Angeles). Script: `research/line_movement/clv/clv_ledger.py`. Ledger: `clv_ledger.csv` (one row per leg per ticket/slip).

CLV sign convention: positive = the price we took was better than the close (we beat the close). Units: implied-probability points (0.01 = 1 pt).
* **Kalshi**: pick = side ask recorded when the ticket was built; close = mid of the side bid/ask in the last captured ladder snapshot before tip (`kalshi_ladder_snapshot`). `clv_pts = close_mid - pick_ask` (pays the spread); `clv_mid_pts = close_mid - pick_mid` when the pick-time bid is known.
* **Dabble**: pick = Dabble two-sided no-vig probability of the picked side at slip delivery (slip field `dabble_novig_p`); close = Dabble no-vig of the same side AT THE SAME LINE in the last pregame snapshot (`line_snapshot`, slots T-6h/T-2h/T-60m/T-15m/T-3m). If the line moved so the pick line is gone, the row is `no_close` with `line_moved=1` (no fabricated CLV). `sharp_clv_pts` = Pinnacle no-vig close at the same line minus the Dabble pick no-vig.
* Headline CLV metric: Kalshi `clv_mid_pts` (close mid - pick mid; spread-neutral) and Dabble `clv_pts`; the ask->mid (what we actually paid) version is shown in the paid column and is lower by roughly half the spread by construction.
* Headline stats use `status=closed` only (close within 60 min of tip) and de-duplicate identical legs across tickets/slips (earliest pick kept).

## Row status counts

| platform | status | rows |
|---|---|---:|
| dabble | pending | 21 |
| dabble | unmatched | 1609 |
| kalshi | closed | 16584 |
| kalshi | closed_stale | 1512 |
| kalshi | no_close | 4449 |
| kalshi | pending | 204 |
| kalshi | unmatched | 6166 |

## CLV by leg type (unique legs, closed)

| group | n | mean CLV (pts) | 95% CI | median | % beat close | mean paid CLV (ask->mid) | graded n | hit rate | note |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| platform: kalshi | 3836 | 0.0009 | [0.0003, 0.0015] | 0.0 | 43.0 | -0.0092 | 2040 | 0.868 | BEATS close |
| platform+sport: kalshi | nba | 2425 | 0.0001 | [-0.0008, 0.001] | 0.0 | 40.6 | -0.0102 | 1378 | 0.885 | not distinguishable from 0 |
| platform+sport: kalshi | ncaab | 294 | 0.0021 | [0.0007, 0.0034] | 0.0 | 45.6 | -0.0081 | 252 | 0.833 | BEATS close |
| platform+sport: kalshi | nfl | 123 | -0.0076 | [-0.012, -0.0033] | -0.005 | 26.0 | -0.0194 | 0 |  | LOSES to close |
| platform+sport: kalshi | nhl | 994 | 0.0037 | [0.003, 0.0043] | 0.005 | 50.2 | -0.0058 | 410 | 0.834 | BEATS close |
| platform+market_type: kalshi | moneyline | 5 | 0.009 | [-0.0036, 0.0216] | 0.01 | 80.0 | 0.004 | 4 | 0.5 | small n |
| platform+market_type: kalshi | player_prop | 3353 | 0.0008 | [0.0001, 0.0015] | 0.0 | 43.2 | -0.0094 | 1745 | 0.871 | BEATS close |
| platform+market_type: kalshi | spread | 227 | 0.0024 | [0.0006, 0.0042] | 0.0 | 42.7 | -0.0061 | 132 | 0.909 | BEATS close |
| platform+market_type: kalshi | total | 251 | 0.001 | [-0.0006, 0.0025] | 0.0 | 39.0 | -0.0089 | 159 | 0.811 | not distinguishable from 0 |
| platform+sport+market_type: kalshi | nba | player_prop | 2293 | 0.0 | [-0.0009, 0.0009] | 0.0 | 40.8 | -0.0104 | 1341 | 0.883 | not distinguishable from 0 |
| platform+sport+market_type: kalshi | nba | spread | 69 | 0.0039 | [-0.0005, 0.0083] | 0.0 | 44.9 | -0.0035 | 21 | 0.905 | not distinguishable from 0 |
| platform+sport+market_type: kalshi | nba | total | 63 | -0.0012 | [-0.0045, 0.0021] | 0.0 | 28.6 | -0.0111 | 16 | 1.0 | not distinguishable from 0 |
| platform+sport+market_type: kalshi | ncaab | moneyline | 5 | 0.009 | [-0.0036, 0.0216] | 0.01 | 80.0 | 0.004 | 4 | 0.5 | small n |
| platform+sport+market_type: kalshi | ncaab | spread | 131 | 0.0018 | [-0.0001, 0.0038] | 0.0 | 45.8 | -0.0079 | 109 | 0.908 | not distinguishable from 0 |
| platform+sport+market_type: kalshi | ncaab | total | 158 | 0.002 | [0.0002, 0.0039] | 0.0 | 44.3 | -0.0086 | 139 | 0.784 | BEATS close |
| platform+sport+market_type: kalshi | nfl | player_prop | 115 | -0.0078 | [-0.0124, -0.0032] | -0.005 | 25.2 | -0.02 | 0 |  | LOSES to close |
| platform+sport+market_type: kalshi | nfl | spread | 3 | -0.0033 | [-0.0318, 0.0251] | 0.0 | 33.3 | -0.0083 | 0 |  | small n |
| platform+sport+market_type: kalshi | nfl | total | 5 | -0.007 | [-0.0207, 0.0067] | -0.01 | 40.0 | -0.013 | 0 |  | small n |
| platform+sport+market_type: kalshi | nhl | player_prop | 945 | 0.0038 | [0.0031, 0.0045] | 0.005 | 51.4 | -0.0059 | 404 | 0.832 | BEATS close |
| platform+sport+market_type: kalshi | nhl | spread | 24 | 0.0015 | [-0.002, 0.0049] | 0.0 | 20.8 | -0.004 | 2 | 1.0 | small n |
| platform+sport+market_type: kalshi | nhl | total | 25 | 0.0012 | [-0.0029, 0.0053] | 0.0 | 32.0 | -0.0048 | 4 | 1.0 | small n |
| platform+sport+market_type+side: kalshi | nba | player_prop | no | 1438 | 0.0054 | [0.0046, 0.0063] | 0.005 | 51.5 | -0.0042 | 937 | 0.906 | BEATS close |
| platform+sport+market_type+side: kalshi | nba | player_prop | yes | 855 | -0.0092 | [-0.0111, -0.0072] | 0.0 | 22.8 | -0.0207 | 404 | 0.829 | LOSES to close |
| platform+sport+market_type+side: kalshi | nba | spread | no | 60 | 0.0047 | [-0.0002, 0.0097] | 0.0 | 48.3 | -0.0028 | 21 | 0.905 | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | nba | spread | yes | 9 | -0.0017 | [-0.0071, 0.0038] | 0.0 | 22.2 | -0.0078 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nba | total | no | 32 | -0.0019 | [-0.0074, 0.0036] | 0.0 | 28.1 | -0.0116 | 10 | 1.0 | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | nba | total | yes | 31 | -0.0005 | [-0.004, 0.003] | 0.0 | 29.0 | -0.0106 | 6 | 1.0 | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | ncaab | moneyline | yes | 5 | 0.009 | [-0.0036, 0.0216] | 0.01 | 80.0 | 0.004 | 4 | 0.5 | small n |
| platform+sport+market_type+side: kalshi | ncaab | spread | no | 117 | 0.0015 | [-0.0005, 0.0034] | 0.0 | 45.3 | -0.0083 | 99 | 0.899 | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | ncaab | spread | yes | 14 | 0.005 | [-0.0023, 0.0123] | 0.0025 | 50.0 | -0.0046 | 10 | 1.0 | small n |
| platform+sport+market_type+side: kalshi | ncaab | total | no | 37 | 0.0003 | [-0.0034, 0.0039] | 0.0 | 43.2 | -0.0118 | 28 | 0.821 | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | ncaab | total | yes | 121 | 0.0026 | [0.0004, 0.0047] | 0.0 | 44.6 | -0.0076 | 111 | 0.775 | BEATS close |
| platform+sport+market_type+side: kalshi | nfl | player_prop | no | 83 | -0.0086 | [-0.0143, -0.0029] | -0.005 | 22.9 | -0.0215 | 0 |  | LOSES to close |
| platform+sport+market_type+side: kalshi | nfl | player_prop | yes | 32 | -0.0056 | [-0.0129, 0.0017] | -0.005 | 31.2 | -0.0159 | 0 |  | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | nfl | spread | no | 3 | -0.0033 | [-0.0318, 0.0251] | 0.0 | 33.3 | -0.0083 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nfl | total | no | 1 | 0.01 |  | 0.01 | 100.0 | 0.005 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nfl | total | yes | 4 | -0.0112 | [-0.0253, 0.0028] | -0.01 | 25.0 | -0.0175 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nhl | player_prop | no | 918 | 0.0039 | [0.0032, 0.0046] | 0.005 | 52.2 | -0.0058 | 380 | 0.845 | BEATS close |
| platform+sport+market_type+side: kalshi | nhl | player_prop | yes | 27 | -0.0009 | [-0.0041, 0.0023] | 0.0 | 25.9 | -0.0072 | 24 | 0.625 | small n |
| platform+sport+market_type+side: kalshi | nhl | spread | no | 24 | 0.0015 | [-0.002, 0.0049] | 0.0 | 20.8 | -0.004 | 2 | 1.0 | small n |
| platform+sport+market_type+side: kalshi | nhl | total | no | 14 | 0.0014 | [-0.006, 0.0089] | 0.0 | 42.9 | -0.0043 | 4 | 1.0 | small n |
| platform+sport+market_type+side: kalshi | nhl | total | yes | 11 | 0.0009 | [-0.0003, 0.0021] | 0.0 | 18.2 | -0.0055 | 0 |  | small n |
| platform+price_band: kalshi | 50-70 | 205 | -0.0017 | [-0.0061, 0.0026] | 0.0 | 31.7 | -0.0093 | 128 | 0.641 | not distinguishable from 0 |
| platform+price_band: kalshi | 70-80 | 452 | 0.0004 | [-0.0015, 0.0024] | 0.0 | 45.6 | -0.0104 | 184 | 0.717 | not distinguishable from 0 |
| platform+price_band: kalshi | 80-90 | 1768 | 0.0022 | [0.0013, 0.003] | 0.0 | 47.6 | -0.0084 | 797 | 0.877 | BEATS close |
| platform+price_band: kalshi | 90-95 | 1211 | 0.0001 | [-0.0009, 0.0012] | 0.0 | 38.2 | -0.0091 | 791 | 0.91 | not distinguishable from 0 |
| platform+price_band: kalshi | 95+ | 193 | -0.0009 | [-0.0026, 0.0007] | 0.0 | 36.8 | -0.0126 | 139 | 0.986 | not distinguishable from 0 |
| platform+price_band: kalshi | <50 | 7 | -0.0243 | [-0.0827, 0.0341] | 0.0 | 42.9 | -0.0386 | 1 | 1.0 | small n |
| platform+lead_bucket: kalshi |  | 3 | -0.1767 | [-0.3985, 0.0452] | -0.2 | 33.3 | -0.215 | 0 |  | small n |
| platform+lead_bucket: kalshi | 12-30h | 174 | -0.0026 | [-0.0067, 0.0015] | 0.0 | 41.4 | -0.0241 | 4 | 1.0 | not distinguishable from 0 |
| platform+lead_bucket: kalshi | 3-12h | 1351 | 0.0033 | [0.0025, 0.0041] | 0.005 | 50.0 | -0.0059 | 693 | 0.85 | BEATS close |
| platform+lead_bucket: kalshi | 30h+ | 4 | -0.0325 | [-0.0886, 0.0236] | -0.03 | 25.0 | -0.045 | 0 |  | small n |
| platform+lead_bucket: kalshi | <3h | 2304 | 0.0001 | [-0.0007, 0.0009] | 0.0 | 39.0 | -0.0096 | 1343 | 0.877 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nba | 50-70 | 142 | -0.0019 | [-0.008, 0.0043] | 0.0 | 34.5 | -0.01 | 86 | 0.651 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nba | 70-80 | 193 | -0.0017 | [-0.0056, 0.0021] | 0.0 | 44.0 | -0.0139 | 73 | 0.712 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nba | 80-90 | 1067 | 0.0017 | [0.0004, 0.0029] | 0.0 | 45.2 | -0.0092 | 507 | 0.89 | BEATS close |
| platform+sport+price_band: kalshi | nba | 90-95 | 869 | -0.0006 | [-0.002, 0.0008] | 0.0 | 36.7 | -0.0097 | 583 | 0.914 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nba | 95+ | 147 | -0.002 | [-0.0041, -0.0] | 0.0 | 31.3 | -0.0135 | 128 | 0.984 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nba | <50 | 7 | -0.0243 | [-0.0827, 0.0341] | 0.0 | 42.9 | -0.0386 | 1 | 1.0 | small n |
| platform+sport+price_band: kalshi | ncaab | 50-70 | 6 | 0.0008 | [-0.0156, 0.0173] | -0.0025 | 33.3 | -0.0092 | 5 | 0.6 | small n |
| platform+sport+price_band: kalshi | ncaab | 70-80 | 51 | 0.005 | [0.0011, 0.0089] | 0.005 | 52.9 | -0.0038 | 49 | 0.796 | BEATS close |
| platform+sport+price_band: kalshi | ncaab | 80-90 | 104 | 0.0029 | [0.0006, 0.0053] | 0.0 | 45.2 | -0.0069 | 77 | 0.792 | BEATS close |
| platform+sport+price_band: kalshi | ncaab | 90-95 | 131 | 0.0003 | [-0.0013, 0.0019] | 0.0 | 44.3 | -0.0105 | 119 | 0.882 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | ncaab | 95+ | 2 | 0.0 | [0.0, 0.0] | 0.0 | 0.0 | -0.0175 | 2 | 1.0 | small n |
| platform+sport+price_band: kalshi | nfl | 50-70 | 4 | 0.0 | [-0.0139, 0.0139] | -0.005 | 25.0 | -0.0063 | 0 |  | small n |
| platform+sport+price_band: kalshi | nfl | 70-80 | 38 | -0.0064 | [-0.0143, 0.0014] | -0.005 | 26.3 | -0.0182 | 0 |  | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nfl | 80-90 | 56 | -0.0104 | [-0.0181, -0.0027] | -0.0075 | 30.4 | -0.0218 | 0 |  | LOSES to close |
| platform+sport+price_band: kalshi | nfl | 90-95 | 17 | -0.0053 | [-0.0102, -0.0004] | 0.0 | 11.8 | -0.0194 | 0 |  | small n |
| platform+sport+price_band: kalshi | nfl | 95+ | 8 | -0.0025 | [-0.0066, 0.0016] | -0.0025 | 25.0 | -0.015 | 0 |  | small n |
| platform+sport+price_band: kalshi | nhl | 50-70 | 53 | -0.0017 | [-0.0044, 0.001] | 0.0 | 24.5 | -0.0075 | 37 | 0.622 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nhl | 70-80 | 170 | 0.0031 | [0.0014, 0.0047] | 0.0 | 49.4 | -0.0066 | 62 | 0.661 | BEATS close |
| platform+sport+price_band: kalshi | nhl | 80-90 | 541 | 0.0044 | [0.0035, 0.0053] | 0.005 | 54.5 | -0.0057 | 213 | 0.878 | BEATS close |
| platform+sport+price_band: kalshi | nhl | 90-95 | 194 | 0.0036 | [0.002, 0.0051] | 0.0 | 43.3 | -0.0045 | 89 | 0.921 | BEATS close |
| platform+sport+price_band: kalshi | nhl | 95+ | 36 | 0.0039 | [0.0011, 0.0067] | 0.005 | 63.9 | -0.0081 | 9 | 1.0 | BEATS close |
| platform+clv_sign: kalshi | beat | 1649 | 0.0136 | [0.0131, 0.0142] | 0.01 | 100.0 | 0.0033 | 855 | 0.854 | BEATS close |
| platform+clv_sign: kalshi | flat | 1037 | 0.0 | [0.0, 0.0] | 0.0 | 0.0 | -0.0083 | 560 | 0.889 | not distinguishable from 0 |
| platform+clv_sign: kalshi | lost | 1150 | -0.0165 | [-0.0178, -0.0151] | -0.01 | 0.0 | -0.0278 | 625 | 0.869 | LOSES to close |

(prop-level `platform+sport+market_type+stat` breakdown is in `clv_by_leg_type.csv`.)

## Pending legs (tip not yet passed): adverse / steam flags

| platform | slate | leg | side | pick | latest move (pts) | worst move (pts) | flag |
|---|---|---|---|---:|---:|---:|---|
| kalshi | 2026-12-23 | Philadelphia wins by over 4.5 points (NO) | no | 0.8 | -0.19 | -0.19 |  |
| kalshi | 2026-12-23 | Full Game: Over 213.5 points scored (YES) | yes | 0.81 | -0.14 | -0.145 |  |
| kalshi | 2026-12-23 | Savion Williams: 50+ receiving yards (NO) | no | 0.8 | -0.065 | -0.085 |  |
| kalshi | 2026-12-23 | Jonnu Smith: 30+ receiving yards (NO) | no | 0.81 | -0.04 | -0.05 |  |
| kalshi | 2026-12-23 | Kalif Raymond: 10+ receiving yards (YES) | yes | 0.8 | -0.05 | -0.05 |  |
| kalshi | 2026-12-23 | Kalif Raymond: 2+ receptions (YES) | yes | 0.8 | -0.05 | -0.05 |  |

## Notes / data gaps

* No public-bet-% / money-% data exists in any source we map, so reverse line movement (RLM) cannot be computed; `steam_flag` = >=2 two-sided books (Dabble/Pinnacle/Bovada/Underdog) moved the picked side >=2 pts the same way, mean >=2.5 pts, none opposed (Dabble legs only).
* Kalshi movement is Kalshi-only (single venue): `max_adverse_pts` = worst side-mid minus pick mid between pick and tip/latest; `adverse_flag` is only set for Dabble legs (needs sportsbook books).
* Book snapshots (line_snapshot) exist only at slots T-6h, T-2h, T-60m, T-15m, T-3m, so the Dabble "close" is usually 3-15 min before tip, and movement is coarse.
* snapshots.db is read with mode=ro (WAL included for fresh data); odds_hist.db (props to 2026-10-21 only) and game_lines.db are not used; no DB is written.
