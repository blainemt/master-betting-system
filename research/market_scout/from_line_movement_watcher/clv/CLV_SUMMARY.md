# CLV / line-movement ledger summary

Generated 2026-12-08T15:19:30-08:00 (America/Los_Angeles). Script: `research/line_movement/clv/clv_ledger.py`. Ledger: `clv_ledger.csv` (one row per leg per ticket/slip).

CLV sign convention: positive = the price we took was better than the close (we beat the close). Units: implied-probability points (0.01 = 1 pt).
* **Kalshi**: pick = side ask recorded when the ticket was built; close = mid of the side bid/ask in the last captured ladder snapshot before tip (`kalshi_ladder_snapshot`). `clv_pts = close_mid - pick_ask` (pays the spread); `clv_mid_pts = close_mid - pick_mid` when the pick-time bid is known.
* **Dabble**: pick = Dabble two-sided no-vig probability of the picked side at slip delivery (slip field `dabble_novig_p`); close = Dabble no-vig of the same side AT THE SAME LINE in the last pregame snapshot (`line_snapshot`, slots T-6h/T-2h/T-60m/T-15m/T-3m). If the line moved so the pick line is gone, the row is `no_close` with `line_moved=1` (no fabricated CLV). `sharp_clv_pts` = Pinnacle no-vig close at the same line minus the Dabble pick no-vig.
* Headline CLV metric: Kalshi `clv_mid_pts` (close mid - pick mid; spread-neutral) and Dabble `clv_pts`; the ask->mid (what we actually paid) version is shown in the paid column and is lower by roughly half the spread by construction.
* Headline stats use `status=closed` only (close within 60 min of tip) and de-duplicate identical legs across tickets/slips (earliest pick kept).

## Row status counts

| platform | status | rows |
|---|---|---:|
| dabble | closed | 432 |
| dabble | closed_stale | 52 |
| dabble | no_close | 7 |
| dabble | pending | 95 |
| dabble | unmatched | 679 |
| kalshi | closed | 3024 |
| kalshi | closed_stale | 326 |
| kalshi | no_close | 94 |
| kalshi | pending | 309 |
| kalshi | unmatched | 902 |

## CLV by leg type (unique legs, closed)

| group | n | mean CLV (pts) | 95% CI | median | % beat close | mean paid CLV (ask->mid) | graded n | hit rate | note |
|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| platform: dabble | 253 | -0.0046 | [-0.007, -0.0023] | -0.0004 | 41.1 | -0.0046 | 0 |  | LOSES to close |
| platform: kalshi | 1752 | -0.0008 | [-0.002, 0.0004] | 0.0 | 45.0 | -0.0116 | 749 | 0.824 | not distinguishable from 0 |
| platform+sport: dabble | nba | 86 | -0.011 | [-0.0162, -0.0058] | -0.0037 | 37.2 | -0.011 | 0 |  | LOSES to close |
| platform+sport: dabble | nfl | 21 | -0.0042 | [-0.0101, 0.0018] | -0.0004 | 28.6 | -0.0042 | 0 |  | small n |
| platform+sport: dabble | nhl | 146 | -0.0009 | [-0.0033, 0.0015] | -0.0001 | 45.2 | -0.0009 | 0 |  | not distinguishable from 0 |
| platform+sport: kalshi | nba | 806 | -0.0052 | [-0.0075, -0.0028] | 0.0 | 37.6 | -0.0161 | 410 | 0.815 | LOSES to close |
| platform+sport: kalshi | ncaab | 112 | 0.0017 | [-0.0008, 0.0041] | 0.0 | 42.0 | -0.0086 | 109 | 0.881 | not distinguishable from 0 |
| platform+sport: kalshi | nfl | 117 | -0.007 | [-0.0112, -0.0029] | -0.005 | 25.6 | -0.0188 | 0 |  | LOSES to close |
| platform+sport: kalshi | nhl | 717 | 0.0047 | [0.0039, 0.0055] | 0.005 | 57.0 | -0.0058 | 230 | 0.813 | BEATS close |
| platform+market_type: dabble | player_prop | 253 | -0.0046 | [-0.007, -0.0023] | -0.0004 | 41.1 | -0.0046 | 0 |  | LOSES to close |
| platform+market_type: kalshi | moneyline | 4 | 0.0087 | [-0.0074, 0.0249] | 0.0075 | 75.0 | 0.0038 | 4 | 0.5 | small n |
| platform+market_type: kalshi | player_prop | 1561 | -0.0011 | [-0.0024, 0.0002] | 0.0 | 45.5 | -0.012 | 640 | 0.814 | not distinguishable from 0 |
| platform+market_type: kalshi | spread | 82 | 0.0025 | [-0.0005, 0.0055] | 0.0 | 42.7 | -0.0066 | 43 | 0.907 | not distinguishable from 0 |
| platform+market_type: kalshi | total | 105 | 0.001 | [-0.0016, 0.0037] | 0.0 | 38.1 | -0.0093 | 62 | 0.887 | not distinguishable from 0 |
| platform+sport+market_type: dabble | nba | player_prop | 86 | -0.011 | [-0.0162, -0.0058] | -0.0037 | 37.2 | -0.011 | 0 |  | LOSES to close |
| platform+sport+market_type: dabble | nfl | player_prop | 21 | -0.0042 | [-0.0101, 0.0018] | -0.0004 | 28.6 | -0.0042 | 0 |  | small n |
| platform+sport+market_type: dabble | nhl | player_prop | 146 | -0.0009 | [-0.0033, 0.0015] | -0.0001 | 45.2 | -0.0009 | 0 |  | not distinguishable from 0 |
| platform+sport+market_type: kalshi | nba | player_prop | 751 | -0.0056 | [-0.0081, -0.0032] | 0.0 | 37.7 | -0.0166 | 410 | 0.815 | LOSES to close |
| platform+sport+market_type: kalshi | nba | spread | 28 | 0.0066 | [-0.0007, 0.0139] | 0.005 | 53.6 | -0.002 | 0 |  | small n |
| platform+sport+market_type: kalshi | nba | total | 27 | -0.0043 | [-0.0086, 0.0001] | 0.0 | 18.5 | -0.0157 | 0 |  | small n |
| platform+sport+market_type: kalshi | ncaab | moneyline | 4 | 0.0087 | [-0.0074, 0.0249] | 0.0075 | 75.0 | 0.0038 | 4 | 0.5 | small n |
| platform+sport+market_type: kalshi | ncaab | spread | 43 | 0.0 | [-0.003, 0.003] | 0.0 | 39.5 | -0.0105 | 43 | 0.907 | not distinguishable from 0 |
| platform+sport+market_type: kalshi | ncaab | total | 65 | 0.0023 | [-0.0013, 0.006] | 0.0 | 41.5 | -0.0082 | 62 | 0.887 | not distinguishable from 0 |
| platform+sport+market_type: kalshi | nfl | player_prop | 113 | -0.0073 | [-0.0116, -0.003] | -0.005 | 24.8 | -0.0193 | 0 |  | LOSES to close |
| platform+sport+market_type: kalshi | nfl | spread | 1 | 0.0 |  | 0.0 | 0.0 | -0.005 | 0 |  | small n |
| platform+sport+market_type: kalshi | nfl | total | 3 | 0.0017 | [-0.0101, 0.0134] | 0.005 | 66.7 | -0.005 | 0 |  | small n |
| platform+sport+market_type: kalshi | nhl | player_prop | 697 | 0.0047 | [0.0039, 0.0055] | 0.005 | 57.4 | -0.0059 | 230 | 0.813 | BEATS close |
| platform+sport+market_type: kalshi | nhl | spread | 10 | 0.002 | [-0.0027, 0.0067] | 0.0 | 30.0 | -0.0035 | 0 |  | small n |
| platform+sport+market_type: kalshi | nhl | total | 10 | 0.007 | [0.0011, 0.0129] | 0.005 | 60.0 | -0.0005 | 0 |  | small n |
| platform+sport+market_type+side: dabble | nba | player_prop | over | 14 | -0.004 | [-0.0129, 0.0049] | -0.0002 | 42.9 | -0.004 | 0 |  | small n |
| platform+sport+market_type+side: dabble | nba | player_prop | under | 72 | -0.0124 | [-0.0183, -0.0065] | -0.0048 | 36.1 | -0.0124 | 0 |  | LOSES to close |
| platform+sport+market_type+side: dabble | nfl | player_prop | over | 3 | 0.0017 | [-0.0013, 0.0047] | 0.0009 | 66.7 | 0.0017 | 0 |  | small n |
| platform+sport+market_type+side: dabble | nfl | player_prop | under | 18 | -0.0051 | [-0.012, 0.0017] | -0.0004 | 22.2 | -0.0051 | 0 |  | small n |
| platform+sport+market_type+side: dabble | nhl | player_prop | over | 10 | 0.0072 | [-0.0048, 0.0192] | 0.0001 | 50.0 | 0.0072 | 0 |  | small n |
| platform+sport+market_type+side: dabble | nhl | player_prop | under | 136 | -0.0015 | [-0.0039, 0.0009] | -0.0002 | 44.9 | -0.0015 | 0 |  | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | nba | player_prop | no | 317 | 0.0101 | [0.008, 0.0123] | 0.005 | 61.5 | 0.0015 | 183 | 0.836 | BEATS close |
| platform+sport+market_type+side: kalshi | nba | player_prop | yes | 434 | -0.0172 | [-0.0208, -0.0135] | -0.01 | 20.3 | -0.0299 | 227 | 0.797 | LOSES to close |
| platform+sport+market_type+side: kalshi | nba | spread | no | 24 | 0.0081 | [-0.0002, 0.0164] | 0.005 | 58.3 | -0.0006 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nba | spread | yes | 4 | -0.0025 | [-0.0127, 0.0077] | -0.0025 | 25.0 | -0.01 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nba | total | no | 9 | -0.0128 | [-0.0211, -0.0044] | -0.01 | 0.0 | -0.0239 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nba | total | yes | 18 | 0.0 | [-0.0039, 0.0039] | 0.0 | 27.8 | -0.0117 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | ncaab | moneyline | yes | 4 | 0.0087 | [-0.0074, 0.0249] | 0.0075 | 75.0 | 0.0038 | 4 | 0.5 | small n |
| platform+sport+market_type+side: kalshi | ncaab | spread | no | 43 | 0.0 | [-0.003, 0.003] | 0.0 | 39.5 | -0.0105 | 43 | 0.907 | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | ncaab | total | yes | 65 | 0.0023 | [-0.0013, 0.006] | 0.0 | 41.5 | -0.0082 | 62 | 0.887 | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | nfl | player_prop | no | 81 | -0.008 | [-0.0132, -0.0027] | -0.005 | 22.2 | -0.0207 | 0 |  | LOSES to close |
| platform+sport+market_type+side: kalshi | nfl | player_prop | yes | 32 | -0.0056 | [-0.0129, 0.0017] | -0.005 | 31.2 | -0.0159 | 0 |  | not distinguishable from 0 |
| platform+sport+market_type+side: kalshi | nfl | spread | no | 1 | 0.0 |  | 0.0 | 0.0 | -0.005 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nfl | total | no | 1 | 0.01 |  | 0.01 | 100.0 | 0.005 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nfl | total | yes | 2 | -0.0025 | [-0.0172, 0.0122] | -0.0025 | 50.0 | -0.01 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nhl | player_prop | no | 670 | 0.0049 | [0.0041, 0.0057] | 0.005 | 58.7 | -0.0058 | 206 | 0.835 | BEATS close |
| platform+sport+market_type+side: kalshi | nhl | player_prop | yes | 27 | -0.0009 | [-0.0041, 0.0023] | 0.0 | 25.9 | -0.0072 | 24 | 0.625 | small n |
| platform+sport+market_type+side: kalshi | nhl | spread | no | 10 | 0.002 | [-0.0027, 0.0067] | 0.0 | 30.0 | -0.0035 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nhl | total | no | 5 | 0.012 | [0.0019, 0.0221] | 0.01 | 80.0 | 0.005 | 0 |  | small n |
| platform+sport+market_type+side: kalshi | nhl | total | yes | 5 | 0.002 | [-0.0004, 0.0044] | 0.0 | 40.0 | -0.006 | 0 |  | small n |
| platform+price_band: dabble | 50-70 | 151 | -0.0056 | [-0.0088, -0.0024] | -0.0004 | 42.4 | -0.0056 | 0 |  | LOSES to close |
| platform+price_band: dabble | 70-80 | 64 | -0.003 | [-0.0064, 0.0004] | -0.0008 | 39.1 | -0.003 | 0 |  | not distinguishable from 0 |
| platform+price_band: dabble | 80-90 | 17 | -0.001 | [-0.0043, 0.0024] | -0.0003 | 47.1 | -0.001 | 0 |  | small n |
| platform+price_band: dabble | 90-95 | 14 | -0.0075 | [-0.0157, 0.0007] | -0.0014 | 28.6 | -0.0075 | 0 |  | small n |
| platform+price_band: dabble | <50 | 7 | -0.0009 | [-0.0364, 0.0346] | -0.0155 | 42.9 | -0.0009 | 0 |  | small n |
| platform+price_band: kalshi | 50-70 | 178 | -0.0021 | [-0.0071, 0.0029] | 0.0 | 32.0 | -0.0099 | 126 | 0.643 | not distinguishable from 0 |
| platform+price_band: kalshi | 70-80 | 367 | -0.0003 | [-0.0026, 0.0019] | 0.0 | 46.9 | -0.0121 | 155 | 0.748 | not distinguishable from 0 |
| platform+price_band: kalshi | 80-90 | 808 | 0.0007 | [-0.0007, 0.0021] | 0.0 | 48.6 | -0.0103 | 298 | 0.876 | not distinguishable from 0 |
| platform+price_band: kalshi | 90-95 | 342 | -0.0032 | [-0.0065, 0.0001] | 0.0 | 42.4 | -0.0136 | 164 | 0.933 | not distinguishable from 0 |
| platform+price_band: kalshi | 95+ | 50 | -0.0047 | [-0.01, 0.0006] | 0.0 | 38.0 | -0.0169 | 5 | 1.0 | not distinguishable from 0 |
| platform+price_band: kalshi | <50 | 7 | -0.0243 | [-0.0827, 0.0341] | 0.0 | 42.9 | -0.0386 | 1 | 1.0 | small n |
| platform+lead_bucket: dabble | 3-12h | 181 | -0.0055 | [-0.0084, -0.0025] | -0.0015 | 38.7 | -0.0055 | 0 |  | LOSES to close |
| platform+lead_bucket: dabble | <3h | 72 | -0.0025 | [-0.0062, 0.0013] | 0.0 | 47.2 | -0.0025 | 0 |  | not distinguishable from 0 |
| platform+lead_bucket: kalshi |  | 3 | -0.1767 | [-0.3985, 0.0452] | -0.2 | 33.3 | -0.215 | 0 |  | small n |
| platform+lead_bucket: kalshi | 12-30h | 80 | -0.0101 | [-0.0158, -0.0043] | -0.01 | 23.8 | -0.0238 | 0 |  | LOSES to close |
| platform+lead_bucket: kalshi | 3-12h | 851 | 0.0025 | [0.0014, 0.0036] | 0.005 | 51.2 | -0.0076 | 365 | 0.836 | BEATS close |
| platform+lead_bucket: kalshi | <3h | 818 | -0.0027 | [-0.0047, -0.0008] | 0.0 | 40.7 | -0.0138 | 384 | 0.812 | LOSES to close |
| platform+sport+price_band: dabble | nba | 50-70 | 82 | -0.0102 | [-0.0154, -0.005] | -0.0026 | 37.8 | -0.0102 | 0 |  | LOSES to close |
| platform+sport+price_band: dabble | nba | <50 | 4 | -0.0281 | [-0.057, 0.0008] | -0.0291 | 25.0 | -0.0281 | 0 |  | small n |
| platform+sport+price_band: dabble | nfl | 50-70 | 21 | -0.0042 | [-0.0101, 0.0018] | -0.0004 | 28.6 | -0.0042 | 0 |  | small n |
| platform+sport+price_band: dabble | nhl | 50-70 | 48 | 0.0016 | [-0.0016, 0.0048] | 0.0002 | 56.2 | 0.0016 | 0 |  | not distinguishable from 0 |
| platform+sport+price_band: dabble | nhl | 70-80 | 64 | -0.003 | [-0.0064, 0.0004] | -0.0008 | 39.1 | -0.003 | 0 |  | not distinguishable from 0 |
| platform+sport+price_band: dabble | nhl | 80-90 | 17 | -0.001 | [-0.0043, 0.0024] | -0.0003 | 47.1 | -0.001 | 0 |  | small n |
| platform+sport+price_band: dabble | nhl | 90-95 | 14 | -0.0075 | [-0.0157, 0.0007] | -0.0014 | 28.6 | -0.0075 | 0 |  | small n |
| platform+sport+price_band: dabble | nhl | <50 | 3 | 0.0354 | [-0.0168, 0.0876] | 0.0474 | 66.7 | 0.0354 | 0 |  | small n |
| platform+sport+price_band: kalshi | nba | 50-70 | 133 | -0.0021 | [-0.0087, 0.0045] | 0.0 | 33.8 | -0.0104 | 86 | 0.651 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nba | 70-80 | 164 | -0.0036 | [-0.0079, 0.0008] | 0.0 | 42.7 | -0.0167 | 72 | 0.722 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nba | 80-90 | 307 | -0.0039 | [-0.007, -0.0008] | 0.0 | 36.8 | -0.0147 | 136 | 0.875 | LOSES to close |
| platform+sport+price_band: kalshi | nba | 90-95 | 180 | -0.009 | [-0.0149, -0.003] | 0.0 | 40.0 | -0.02 | 110 | 0.918 | LOSES to close |
| platform+sport+price_band: kalshi | nba | 95+ | 15 | -0.021 | [-0.0344, -0.0076] | -0.01 | 0.0 | -0.0313 | 5 | 1.0 | small n |
| platform+sport+price_band: kalshi | nba | <50 | 7 | -0.0243 | [-0.0827, 0.0341] | 0.0 | 42.9 | -0.0386 | 1 | 1.0 | small n |
| platform+sport+price_band: kalshi | ncaab | 50-70 | 5 | 0.001 | [-0.0192, 0.0212] | -0.005 | 40.0 | -0.009 | 5 | 0.6 | small n |
| platform+sport+price_band: kalshi | ncaab | 70-80 | 38 | 0.005 | [0.0002, 0.0098] | 0.005 | 52.6 | -0.0043 | 38 | 0.868 | BEATS close |
| platform+sport+price_band: kalshi | ncaab | 80-90 | 34 | 0.0015 | [-0.0029, 0.0058] | 0.0 | 38.2 | -0.009 | 33 | 0.879 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | ncaab | 90-95 | 35 | -0.0017 | [-0.0049, 0.0014] | 0.0 | 34.3 | -0.0129 | 33 | 0.939 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nfl | 50-70 | 2 | -0.005 | [-0.0148, 0.0048] | -0.005 | 0.0 | -0.0125 | 0 |  | small n |
| platform+sport+price_band: kalshi | nfl | 70-80 | 38 | -0.0064 | [-0.0143, 0.0014] | -0.005 | 26.3 | -0.0182 | 0 |  | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nfl | 80-90 | 52 | -0.0088 | [-0.0159, -0.0016] | -0.0025 | 30.8 | -0.02 | 0 |  | LOSES to close |
| platform+sport+price_band: kalshi | nfl | 90-95 | 17 | -0.0053 | [-0.0102, -0.0004] | 0.0 | 11.8 | -0.0194 | 0 |  | small n |
| platform+sport+price_band: kalshi | nfl | 95+ | 8 | -0.0025 | [-0.0066, 0.0016] | -0.0025 | 25.0 | -0.015 | 0 |  | small n |
| platform+sport+price_band: kalshi | nhl | 50-70 | 38 | -0.0024 | [-0.0055, 0.0008] | 0.0 | 26.3 | -0.0083 | 35 | 0.629 | not distinguishable from 0 |
| platform+sport+price_band: kalshi | nhl | 70-80 | 127 | 0.0041 | [0.0022, 0.0059] | 0.005 | 56.7 | -0.0068 | 45 | 0.689 | BEATS close |
| platform+sport+price_band: kalshi | nhl | 80-90 | 415 | 0.0052 | [0.0042, 0.0062] | 0.005 | 60.5 | -0.0059 | 129 | 0.876 | BEATS close |
| platform+sport+price_band: kalshi | nhl | 90-95 | 110 | 0.0062 | [0.004, 0.0084] | 0.005 | 53.6 | -0.0025 | 21 | 1.0 | BEATS close |
| platform+sport+price_band: kalshi | nhl | 95+ | 27 | 0.0037 | [0.0005, 0.0069] | 0.005 | 63.0 | -0.0094 | 0 |  | small n |
| platform+clv_sign: dabble | beat | 86 | 0.0097 | [0.0071, 0.0124] | 0.0056 | 100.0 | 0.0097 | 0 |  | BEATS close |
| platform+clv_sign: dabble | flat | 49 | -0.0001 | [-0.0001, 0.0] | 0.0 | 36.7 | -0.0001 | 0 |  | not distinguishable from 0 |
| platform+clv_sign: dabble | lost | 118 | -0.017 | [-0.0204, -0.0136] | -0.0102 | 0.0 | -0.017 | 0 |  | LOSES to close |
| platform+clv_sign: kalshi | beat | 789 | 0.0143 | [0.0134, 0.0152] | 0.01 | 100.0 | 0.0036 | 321 | 0.822 | BEATS close |
| platform+clv_sign: kalshi | flat | 382 | 0.0 | [0.0, 0.0] | 0.0 | 0.0 | -0.0093 | 152 | 0.803 | not distinguishable from 0 |
| platform+clv_sign: kalshi | lost | 581 | -0.0219 | [-0.0244, -0.0194] | -0.01 | 0.0 | -0.0337 | 276 | 0.837 | LOSES to close |

(prop-level `platform+sport+market_type+stat` breakdown is in `clv_by_leg_type.csv`.)

## Pending legs (tip not yet passed): adverse / steam flags

None flagged (thresholds: Dabble adverse <= -3 pts, sharp <= -5 pts or Pinnacle -3 with 2 books; Kalshi worst mid move <= -5 pts). Ten largest adverse moves among pending legs:

| platform | slate | leg | side | pick | worst move (pts) | latest move (pts) |
|---|---|---|---|---:|---:|---:|
| dabble | 2026-12-08 | Leon Draisaitl under 1.5 | under | 0.6461 | -0.0256 | 0.0001 |
| dabble | 2026-12-08 | Lane Hutson over 1.5 | over | 0.6114 | -0.0228 | -0.0002 |
| kalshi | 2026-12-08 | Evan Bouchard | no | 0.76 | -0.02 | -0.02 |
| kalshi | 2026-12-08 | Boston University@Saint Joseph's SPREAD 6.5 no (Boston University wins | no | 0.93 | -0.02 | -0.02 |
| kalshi | 2026-12-08 | USC@San Diego SPREAD 27.5 no (USC wins by over 27.5 points) | no | 0.94 | -0.02 | -0.02 |
| kalshi | 2026-12-08 | Bethune-Cookman@Virginia SPREAD 50.5 no (Virginia wins by over 50.5 po | no | 0.92 | -0.02 | 0.0 |
| kalshi | 2026-12-08 | Cutter Gauthier | no | 0.75 | -0.015 | -0.015 |
| kalshi | 2026-12-08 | Brady Tkachuk | no | 0.79 | -0.015 | -0.01 |
| kalshi | 2026-12-08 | Alabama@Houston SPREAD 5.5 no (Alabama wins by over 5.5 points) | no | 0.95 | -0.015 | -0.015 |
| kalshi | 2026-12-08 | UT Rio Grande Valley@Texas State TOTAL 118.5 yes (Over 118.5 points) | yes | 0.93 | -0.015 | -0.015 |

## Notes / data gaps

* No public-bet-% / money-% data exists in any source we map, so reverse line movement (RLM) cannot be computed; `steam_flag` = >=2 two-sided books (Dabble/Pinnacle/Bovada/Underdog) moved the picked side >=2 pts the same way, mean >=2.5 pts, none opposed (Dabble legs only).
* Kalshi movement is Kalshi-only (single venue): `max_adverse_pts` = worst side-mid minus pick mid between pick and tip/latest; `adverse_flag` is only set for Dabble legs (needs sportsbook books).
* Book snapshots (line_snapshot) exist only at slots T-6h, T-2h, T-60m, T-15m, T-3m, so the Dabble "close" is usually 3-15 min before tip, and movement is coarse.
* snapshots.db is read with mode=ro (WAL included for fresh data); odds_hist.db (props to 2026-10-21 only) and game_lines.db are not used; no DB is written.
