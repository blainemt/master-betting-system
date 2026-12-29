# FBQ-274 — Multi-Snapshot Quote-Update Velocity & Discrete Line-Jump Forensics in `odds_hist.db`

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`)

Research only. `data/odds_hist.db` opened strictly read-only via `file:/workspace/master-betting/data/odds_hist.db?mode=ro`. No other databases, no bets, no trading APIs, no credentials, no commits/pushes. All new files are in `research/freebuff_runs/`.

## Hypothesis

Discrete rapid line/probability jumps (`|dp| >= 2pp` or `>=0.5` line point within `<=60 min`) between consecutive snapshots in `odds_hist.db` show book-to-book re-pricing lag; following the jump at a lagging book before convergence yields positive post-fee CLV and realized ROI, while slow (>4h) drift is noise.

## Data coverage (exact)

| Sport | `prop_lines` rows | Events | Books | Markets | Snapshot range |
|---|---:|---:|---:|---:|---|
| americanfootball_nfl | 144,692 | 561 | 11 | 3 | 2023-09-08T00:10:41Z .. 2026-01-04T21:15:37Z |
| basketball_nba | 480,392 | 1,298 | 13 | 4 | 2023-10-24T23:20:42Z .. 2026-04-12T22:00:45Z |
| icehockey_nhl | 64,828 | 389 | 12 | 2 | 2023-10-10T21:20:40Z .. 2026-10-21T01:00:36Z |

Multi-snapshot density (events with >=2 distinct snapshot timestamps):

| Sport | Events with 1 snap | 2 snaps | 3 snaps | 4 snaps | Event-level gaps <=60min | 60-240min | >240min |
|---|---:|---:|---:|---:|---:|---:|---:|
| basketball_nba | 1,179 | 20 | 97 | 2 | 21 | 0 | 199 |
| americanfootball_nfl | 437 | 25 | 99 | 0 | 25 | 1 | 197 |
| icehockey_nhl | 289 | 0 | 100 | 0 | 0 | 0 | 200 |

- Total multi-snapshot events: **343** of **2248** events. Snapshot gaps are mostly ~6h, ~12h, ~18h; the only short gaps are final pre-tip pairs **5-10 min** before `commence_time`.
- All 46 short-gap windows are final-snapshot windows (later snapshot after post: 0).
- `fs_nba_base.parquet`: 73,943 rows, 1,297 event_ids, seasons {'2024-25': 25256, '2023-24': 24712, '2025-26': 23975}, dates 2023-10-24 .. 2026-04-12. Outcome join is exact on `(event_id, market, player)`.

## 2. Velocity decomposition of consecutive-snapshot moves

Book-line pair = one book's consecutive-snapshot quote for one `(event, market, player)`. `any_move` = `|dp| >= 2pp` OR `|dline| >= 0.5`. Classes: discrete jump (`gap <= 60min`), gradual drift (`gap > 240min`), intermediate (`60-240min`), static/flat (no move).

| Sport | Book-line pairs | Discrete jump <=60m | Gradual drift >240m | Intermediate 60-240m | Static/flat | Strict `|dp|>=2pp` in <=60m | Line jump >=0.5 in <=60m |
|---|---:|---:|---:|---:|---:|---:|---:|
| americanfootball_nfl | 31,980 | 182 | 10,548 | 36 | 21,214 | 133 | 129 |
| basketball_nba | 26,247 | 490 | 9,695 | 0 | 16,062 | 476 | 218 |
| icehockey_nhl | 9,638 | 0 | 1,556 | 0 | 8,082 | 0 | 0 |

Overall book-line pairs: static_flat=45,358, gradual_drift_gt240=21,799, discrete_jump_le60=672, intermediate_60_to_240=36.

## 3. Lead-lag latency (observable resolution only)

| Scope | >=3-snap events | Moving book-key series | Early movers (moved by mid snapshot) | Late-only movers | Sharp early share | Retail early share | Median share of first->final consensus move already at mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| basketball_nba | 99 | 3519 | 1811 (51.5%) | 1708 | 50.8% | 52.8% | 0.39 |
| all_sports | 298 | 10822 | 6149 (56.8%) | 4673 | 57.0% | 56.5% | 0.58 |

Snapshot spacing is ~6h/~12h/~18h for early/mid snaps and 5-10 min only for the final pre-tip pair. Minute-scale (15-90 min) book-to-book lag is not observable; reported latency is bounded by the snapshot grid.

## 4. Walk-forward laggard-entry evaluation (NBA only; outcomes available)

Fixed a-priori rules (no fitted parameters). A signal fires when one or more books move (`>=0.5` line point or `>=2pp` de-vig probability) in a window, with majority direction (or sharp majority for `discrete_sharp_lead_60`). A **laggard** is a book that did not move in that direction and is quoted on the stale side versus the movers' median line/fair probability. One stalest laggard is taken per key/window (cheapest fair probability in the move direction); entry line must be within 2.0 points of the cross-book median post line. Pushes excluded. Fees: taker `ceil(0.07 p(1-p) 100)/100`; maker stress `ceil(0.0175 p(1-p) 100)/100`.

| Fold | Train seasons | Test season | Test bet rows | Test events | gid overlap |
|---|---|---|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 652 | 42 | 0 |
| F2 | 2023-24, 2024-25 | 2025-26 | 875 | 60 | 0 |
| F3 | 2023-24, 2024-25, 2025-26 | 2026-27 | 0 | 0 | 0 |

### Primary discrete-jump cell (`discrete_any_60`, ALL markets, ALL sides)

| Fold | n | events | hit rate | entry implied | post consensus | post move (pp) | ROI taker | ROI taker date 95% CI | ROI taker gid 95% CI | ROI maker | CLV forward (n) | CLV same-snapshot | BH q ROI (date) | BH q CLV fwd (date) | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|
| F1 | 41 | 5 | 0.5366 | 0.5180 | 0.5002 | +0.20 | +0.0053 | [-0.2501, +0.2299] | [-0.2501, +0.2299] | +0.0248 | n/a (n=0) | +0.0158 | 0.9732 | n/a | FAIL |
| F2 | 43 | 3 | 0.4651 | 0.5000 | 0.4867 | +0.26 | -0.1354 | [-0.4118, +0.8303] | [-0.4118, +0.8303] | -0.1188 | n/a (n=0) | +0.0182 | 0.7216 | n/a | FAIL |
| POOLED | 158 | 20 | 0.4873 | 0.5076 | 0.4955 | -0.11 | -0.0938 | [-0.2605, +0.1239] | [-0.2535, +0.0982] | -0.0764 | n/a (n=0) | +0.0196 | 0.6310 | n/a | FAIL |

### All tested cells (n >= 10), taker ROI and forward CLV/CLV same-snapshot summaries

Tested cells with n>=10: **129**. BH + Holm applied across all these cells per metric; date- and gid-clustered bootstrap B=2000.

| Fold | Signal | Market | Side | n | events | hit | ROI taker | ROI date CI | ROI gid CI | q ROI | ROI maker | resid vs post cons | CLV fwd (n) | CLV same | q CLV fwd |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|
| F1 | discrete_any_60 | ALL | ALL | 41 | 5 | 0.5366 | +0.0053 | [-0.2501, +0.2299] | [-0.2501, +0.2299] | 0.9732 | +0.0248 | +0.0364 | n/a (0) | +0.0158 | n/a |
| F1 | discrete_any_60 | ALL | over | 14 | 5 | 0.5000 | -0.0094 | [-0.7455, +0.3841] | [-0.7455, +0.3841] | 0.9732 | +0.0108 | +0.0150 | n/a (0) | +0.0229 | n/a |
| F1 | discrete_any_60 | ALL | under | 27 | 5 | 0.5556 | +0.0130 | [-0.2464, +0.2205] | [-0.2464, +0.2205] | 0.9598 | +0.0321 | +0.0475 | n/a (0) | +0.0121 | n/a |
| F1 | discrete_any_60 | player_points | ALL | 21 | 5 | 0.5714 | +0.0387 | [-0.1121, +0.1798] | [-0.1121, +0.1798] | 0.6995 | +0.0581 | +0.0679 | n/a (0) | +0.0149 | n/a |
| F1 | discrete_any_60 | player_points | under | 12 | 5 | 0.7500 | +0.3569 | [+0.1542, +0.5902] | [+0.1542, +0.5902] | 0.0081 | +0.3821 | +0.2466 | n/a (0) | +0.0070 | n/a |
| F1 | discrete_sharp_lead_60 | ALL | ALL | 33 | 5 | 0.4848 | -0.1229 | [-0.3621, +0.0919] | [-0.3621, +0.0919] | 0.4633 | -0.1065 | -0.0196 | n/a (0) | +0.0081 | n/a |
| F1 | discrete_sharp_lead_60 | ALL | over | 10 | 3 | 0.4000 | -0.2377 | [-1.0000, +0.0889] | [-1.0000, +0.0889] | 0.5052 | -0.2229 | -0.0871 | n/a (0) | +0.0155 | n/a |
| F1 | discrete_sharp_lead_60 | ALL | under | 23 | 5 | 0.5217 | -0.0729 | [-0.3772, +0.1754] | [-0.3772, +0.1754] | 0.7436 | -0.0559 | +0.0098 | n/a (0) | +0.0049 | n/a |
| F1 | discrete_sharp_lead_60 | player_points | ALL | 16 | 5 | 0.5000 | -0.1074 | [-0.3735, +0.1408] | [-0.3735, +0.1408] | 0.5683 | -0.0911 | -0.0049 | n/a (0) | +0.0101 | n/a |
| F1 | discrete_sharp_lead_60 | player_points | under | 10 | 4 | 0.7000 | +0.2544 | [-0.0791, +0.4768] | [-0.0791, +0.4768] | 0.4621 | +0.2775 | +0.1947 | n/a (0) | +0.0045 | n/a |
| F1 | discrete_strict_dp_60 | ALL | ALL | 40 | 5 | 0.4750 | -0.1713 | [-0.4276, -0.0131] | [-0.4276, -0.0131] | 0.2211 | -0.1564 | -0.0400 | n/a (0) | +0.0033 | n/a |
| F1 | discrete_strict_dp_60 | ALL | over | 13 | 5 | 0.3846 | -0.2891 | [-0.8352, +0.0522] | [-0.8352, +0.0522] | 0.3741 | -0.2756 | -0.1221 | n/a (0) | +0.0081 | n/a |
| F1 | discrete_strict_dp_60 | ALL | under | 27 | 5 | 0.5185 | -0.1145 | [-0.4803, +0.0650] | [-0.4803, +0.0650] | 0.6230 | -0.0991 | -0.0004 | n/a (0) | +0.0010 | n/a |
| F1 | discrete_strict_dp_60 | player_points | ALL | 17 | 5 | 0.6471 | +0.1350 | [-0.3179, +0.3832] | [-0.3179, +0.3832] | 0.6705 | +0.1553 | +0.1400 | n/a (0) | -0.0014 | n/a |
| F1 | discrete_strict_dp_60 | player_points | under | 11 | 5 | 0.8182 | +0.4262 | [-0.0323, +0.7080] | [-0.0323, +0.7080] | 0.3628 | +0.4515 | +0.3129 | n/a (0) | -0.0084 | n/a |
| F1 | discrete_strict_dp_60 | player_rebounds | ALL | 10 | 4 | 0.3000 | -0.4790 | [-0.6814, -0.2765] | [-0.6814, -0.2765] | 0.0081 | -0.4697 | -0.2227 | n/a (0) | -0.0060 | n/a |
| F1 | gradual_fwd_mid | ALL | ALL | 175 | 30 | 0.4343 | -0.2234 | [-0.3565, -0.0912] | [-0.3565, -0.0912] | 0.0081 | -0.2091 | -0.0763 | +0.0081 (175) | +0.0102 | 0.0043 |
| F1 | gradual_fwd_mid | ALL | over | 79 | 27 | 0.4051 | -0.2538 | [-0.4627, -0.0253] | [-0.4627, -0.0253] | 0.1700 | -0.2396 | -0.0960 | +0.0153 (79) | +0.0100 | 0.0010 |
| F1 | gradual_fwd_mid | ALL | under | 96 | 28 | 0.4583 | -0.1984 | [-0.4238, +0.0561] | [-0.4238, +0.0561] | 0.3628 | -0.1840 | -0.0602 | +0.0021 (96) | +0.0104 | 0.5504 |
| F1 | gradual_fwd_mid | player_points | ALL | 84 | 29 | 0.4167 | -0.2447 | [-0.4245, -0.0712] | [-0.4245, -0.0712] | 0.0397 | -0.2307 | -0.0884 | +0.0061 (84) | +0.0101 | 0.0103 |
| F1 | gradual_fwd_mid | player_points | over | 42 | 24 | 0.4286 | -0.2174 | [-0.5097, +0.0684] | [-0.5097, +0.0684] | 0.3628 | -0.2029 | -0.0739 | +0.0070 (42) | +0.0086 | 0.0439 |
| F1 | gradual_fwd_mid | player_points | under | 42 | 23 | 0.4048 | -0.2719 | [-0.5089, +0.0386] | [-0.5089, +0.0386] | 0.3142 | -0.2586 | -0.1029 | +0.0051 (42) | +0.0117 | 0.1382 |
| F1 | gradual_fwd_mid | player_threes | ALL | 91 | 27 | 0.4505 | -0.2037 | [-0.3675, -0.0488] | [-0.3675, -0.0488] | 0.0645 | -0.1892 | -0.0652 | +0.0099 (91) | +0.0103 | 0.0317 |
| F1 | gradual_fwd_mid | player_threes | over | 37 | 22 | 0.3784 | -0.2950 | [-0.5472, -0.0337] | [-0.5472, -0.0337] | 0.1700 | -0.2814 | -0.1210 | +0.0246 (37) | +0.0116 | 0.0010 |
| F1 | gradual_fwd_mid | player_threes | under | 54 | 25 | 0.5000 | -0.1412 | [-0.3951, +0.1537] | [-0.3951, +0.1537] | 0.5441 | -0.1260 | -0.0270 | -0.0002 (54) | +0.0094 | 0.9030 |
| F1 | gradual_final | ALL | ALL | 363 | 36 | 0.4738 | -0.1125 | [-0.2264, +0.0138] | [-0.2264, +0.0138] | 0.3142 | -0.0953 | -0.0218 | n/a (0) | +0.0170 | n/a |
| F1 | gradual_final | ALL | over | 164 | 36 | 0.4390 | -0.1585 | [-0.3692, +0.0549] | [-0.3692, +0.0549] | 0.3870 | -0.1418 | -0.0472 | n/a (0) | +0.0182 | n/a |
| F1 | gradual_final | ALL | under | 199 | 36 | 0.5025 | -0.0746 | [-0.1847, +0.0601] | [-0.1847, +0.0601] | 0.4515 | -0.0570 | -0.0009 | n/a (0) | +0.0160 | n/a |
| F1 | gradual_final | player_points | ALL | 175 | 36 | 0.4743 | -0.1189 | [-0.2519, +0.0372] | [-0.2519, +0.0372] | 0.3612 | -0.1022 | -0.0258 | n/a (0) | +0.0161 | n/a |
| F1 | gradual_final | player_points | over | 75 | 31 | 0.4667 | -0.1307 | [-0.3715, +0.1036] | [-0.3715, +0.1036] | 0.5296 | -0.1142 | -0.0353 | n/a (0) | +0.0171 | n/a |
| F1 | gradual_final | player_points | under | 100 | 32 | 0.4800 | -0.1101 | [-0.2929, +0.0740] | [-0.2929, +0.0740] | 0.4366 | -0.0933 | -0.0186 | n/a (0) | +0.0154 | n/a |
| F1 | gradual_final | player_threes | ALL | 188 | 36 | 0.4734 | -0.1064 | [-0.2631, +0.0607] | [-0.2631, +0.0607] | 0.4203 | -0.0889 | -0.0182 | n/a (0) | +0.0178 | n/a |
| F1 | gradual_final | player_threes | over | 89 | 34 | 0.4157 | -0.1819 | [-0.4360, +0.0849] | [-0.4360, +0.0849] | 0.3979 | -0.1651 | -0.0572 | n/a (0) | +0.0191 | n/a |
| F1 | gradual_final | player_threes | under | 99 | 36 | 0.5253 | -0.0386 | [-0.2048, +0.1434] | [-0.2048, +0.1434] | 0.7870 | -0.0203 | +0.0169 | n/a (0) | +0.0166 | n/a |
| F2 | discrete_any_60 | ALL | ALL | 43 | 3 | 0.4651 | -0.1354 | [-0.4118, +0.8303] | [-0.4118, +0.8303] | 0.7216 | -0.1188 | -0.0216 | n/a (0) | +0.0182 | n/a |
| F2 | discrete_any_60 | ALL | over | 23 | 2 | 0.3043 | -0.4049 | [-0.5359, -0.0338] | [-0.5359, -0.0338] | 0.0081 | -0.3929 | -0.1626 | n/a (0) | +0.0215 | n/a |
| F2 | discrete_any_60 | ALL | under | 20 | 3 | 0.6500 | +0.1745 | [-0.2360, +0.8303] | [-0.2360, +0.8303] | 0.6995 | +0.1965 | +0.1406 | n/a (0) | +0.0145 | n/a |
| F2 | discrete_any_60 | player_points | ALL | 12 | 3 | 0.4167 | -0.2643 | [-0.5530, +0.7816] | [-0.5530, +0.7816] | 0.7216 | -0.2511 | -0.0790 | n/a (0) | +0.0087 | n/a |
| F2 | discrete_any_60 | player_rebounds | ALL | 10 | 2 | 0.4000 | -0.1948 | [-0.3231, +0.9600] | [-0.3231, +0.9600] | 0.6995 | -0.1781 | -0.0727 | n/a (0) | +0.0236 | n/a |
| F2 | discrete_any_60 | player_threes | ALL | 12 | 3 | 0.5000 | -0.0881 | [-0.7016, +0.8790] | [-0.7016, +0.8790] | 0.8973 | -0.0709 | +0.0187 | n/a (0) | +0.0220 | n/a |
| F2 | discrete_sharp_lead_60 | ALL | ALL | 33 | 3 | 0.4242 | -0.2382 | [-0.4572, +0.8141] | [-0.4572, +0.8141] | 0.7216 | -0.2241 | -0.0612 | n/a (0) | +0.0109 | n/a |
| F2 | discrete_sharp_lead_60 | ALL | over | 17 | 2 | 0.2353 | -0.5647 | [-0.6069, -0.3680] | [-0.6069, -0.3680] | 0.0081 | -0.5564 | -0.2290 | n/a (0) | +0.0090 | n/a |
| F2 | discrete_sharp_lead_60 | ALL | under | 16 | 3 | 0.6250 | +0.1088 | [-0.2476, +0.8141] | [-0.2476, +0.8141] | 0.6995 | +0.1291 | +0.1170 | n/a (0) | +0.0130 | n/a |
| F2 | discrete_sharp_lead_60 | player_threes | ALL | 10 | 3 | 0.4000 | -0.2719 | [-0.7016, +0.8466] | [-0.7016, +0.8466] | 0.7216 | -0.2581 | -0.0718 | n/a (0) | +0.0143 | n/a |
| F2 | discrete_strict_dp_60 | ALL | ALL | 41 | 3 | 0.5610 | -0.0145 | [-0.0975, +0.8303] | [-0.0975, +0.8303] | 0.9087 | +0.0033 | +0.0392 | n/a (0) | +0.0175 | n/a |
| F2 | discrete_strict_dp_60 | ALL | over | 19 | 2 | 0.3684 | -0.3222 | [-0.4453, -0.2504] | [-0.4453, -0.2504] | 0.0081 | -0.3094 | -0.1335 | n/a (0) | +0.0167 | n/a |
| F2 | discrete_strict_dp_60 | ALL | under | 22 | 3 | 0.7273 | +0.2512 | [+0.0249, +0.8303] | [+0.0249, +0.8303] | 0.0081 | +0.2734 | +0.1883 | n/a (0) | +0.0182 | n/a |
| F2 | discrete_strict_dp_60 | player_rebounds | ALL | 12 | 2 | 0.4167 | -0.2374 | [-0.4540, +0.8458] | [-0.4540, +0.8458] | 0.6995 | -0.2231 | -0.0956 | n/a (0) | +0.0180 | n/a |
| F2 | discrete_strict_dp_60 | player_threes | ALL | 12 | 3 | 0.7500 | +0.2843 | [-0.0632, +0.8790] | [-0.0632, +0.8790] | 0.5107 | +0.3071 | +0.2104 | n/a (0) | +0.0178 | n/a |
| F2 | gradual_fwd_mid | ALL | ALL | 227 | 39 | 0.4934 | -0.0898 | [-0.1936, +0.0105] | [-0.1936, +0.0105] | 0.3142 | -0.0726 | -0.0039 | +0.0152 (227) | +0.0120 | 0.0010 |
| F2 | gradual_fwd_mid | ALL | over | 105 | 35 | 0.4476 | -0.1639 | [-0.3354, +0.0206] | [-0.3354, +0.0206] | 0.3142 | -0.1479 | -0.0375 | +0.0146 (105) | +0.0101 | 0.0017 |
| F2 | gradual_fwd_mid | ALL | under | 122 | 36 | 0.5328 | -0.0261 | [-0.2021, +0.1317] | [-0.2021, +0.1317] | 0.8635 | -0.0078 | +0.0251 | +0.0157 (122) | +0.0136 | 0.0010 |
| F2 | gradual_fwd_mid | player_points | ALL | 115 | 37 | 0.5130 | -0.0630 | [-0.2061, +0.0763] | [-0.2061, +0.0763] | 0.6227 | -0.0455 | +0.0115 | +0.0101 (115) | +0.0095 | 0.0010 |
| F2 | gradual_fwd_mid | player_points | over | 59 | 31 | 0.4746 | -0.1343 | [-0.3323, +0.0701] | [-0.3323, +0.0701] | 0.3979 | -0.1182 | -0.0226 | +0.0109 (59) | +0.0081 | 0.0010 |
| F2 | gradual_fwd_mid | player_points | under | 56 | 32 | 0.5536 | +0.0121 | [-0.2385, +0.2466] | [-0.2385, +0.2466] | 0.9732 | +0.0310 | +0.0475 | +0.0092 (56) | +0.0110 | 0.0095 |
| F2 | gradual_fwd_mid | player_threes | ALL | 112 | 35 | 0.4732 | -0.1174 | [-0.2863, +0.0525] | [-0.2863, +0.0525] | 0.3979 | -0.1004 | -0.0197 | +0.0204 (112) | +0.0145 | 0.0010 |
| F2 | gradual_fwd_mid | player_threes | over | 46 | 25 | 0.4130 | -0.2019 | [-0.4523, +0.0703] | [-0.4523, +0.0703] | 0.3744 | -0.1860 | -0.0567 | +0.0192 (46) | +0.0128 | 0.0172 |
| F2 | gradual_fwd_mid | player_threes | under | 66 | 32 | 0.5152 | -0.0585 | [-0.2643, +0.1363] | [-0.2643, +0.1363] | 0.7472 | -0.0406 | +0.0060 | +0.0213 (66) | +0.0157 | 0.0010 |
| F2 | gradual_final | ALL | ALL | 531 | 57 | 0.4896 | -0.0819 | [-0.1461, -0.0114] | [-0.1461, -0.0114] | 0.1290 | -0.0640 | -0.0103 | n/a (0) | +0.0178 | n/a |
| F2 | gradual_final | ALL | over | 242 | 57 | 0.4752 | -0.0868 | [-0.1998, +0.0288] | [-0.1998, +0.0288] | 0.3628 | -0.0685 | -0.0151 | n/a (0) | +0.0190 | n/a |
| F2 | gradual_final | ALL | under | 289 | 55 | 0.5017 | -0.0777 | [-0.1718, +0.0124] | [-0.1718, +0.0124] | 0.3142 | -0.0603 | -0.0063 | n/a (0) | +0.0167 | n/a |
| F2 | gradual_final | player_points | ALL | 239 | 57 | 0.5105 | -0.0499 | [-0.1670, +0.0806] | [-0.1670, +0.0806] | 0.6705 | -0.0318 | +0.0087 | n/a (0) | +0.0160 | n/a |
| F2 | gradual_final | player_points | over | 93 | 47 | 0.4946 | -0.0572 | [-0.2667, +0.1488] | [-0.2667, +0.1488] | 0.7472 | -0.0387 | -0.0020 | n/a (0) | +0.0167 | n/a |
| F2 | gradual_final | player_points | under | 146 | 53 | 0.5205 | -0.0453 | [-0.2005, +0.0920] | [-0.2005, +0.0920] | 0.6995 | -0.0274 | +0.0156 | n/a (0) | +0.0156 | n/a |
| F2 | gradual_final | player_threes | ALL | 292 | 57 | 0.4726 | -0.1080 | [-0.2039, -0.0141] | [-0.2039, -0.0141] | 0.1484 | -0.0904 | -0.0259 | n/a (0) | +0.0192 | n/a |
| F2 | gradual_final | player_threes | over | 149 | 54 | 0.4631 | -0.1052 | [-0.2482, +0.0406] | [-0.2482, +0.0406] | 0.3746 | -0.0871 | -0.0233 | n/a (0) | +0.0204 | n/a |
| F2 | gradual_final | player_threes | under | 143 | 48 | 0.4825 | -0.1109 | [-0.2577, +0.0277] | [-0.2577, +0.0277] | 0.3628 | -0.0939 | -0.0286 | n/a (0) | +0.0179 | n/a |
| POOLED | discrete_any_60 | ALL | ALL | 158 | 20 | 0.4873 | -0.0938 | [-0.2605, +0.1239] | [-0.2535, +0.0982] | 0.6310 | -0.0764 | -0.0081 | n/a (0) | +0.0196 | n/a |
| POOLED | discrete_any_60 | ALL | over | 62 | 15 | 0.4032 | -0.2230 | [-0.4130, +0.0206] | [-0.4365, +0.0353] | 0.3142 | -0.2076 | -0.0764 | n/a (0) | +0.0201 | n/a |
| POOLED | discrete_any_60 | ALL | under | 96 | 20 | 0.5417 | -0.0104 | [-0.2116, +0.2380] | [-0.1925, +0.2005] | 0.9970 | +0.0083 | +0.0359 | n/a (0) | +0.0194 | n/a |
| POOLED | discrete_any_60 | player_points | ALL | 60 | 18 | 0.5333 | -0.0190 | [-0.2743, +0.2800] | [-0.2653, +0.2576] | 0.9637 | -0.0005 | +0.0317 | n/a (0) | +0.0184 | n/a |
| POOLED | discrete_any_60 | player_points | over | 25 | 13 | 0.4000 | -0.2467 | [-0.5683, +0.1452] | [-0.5433, +0.1152] | 0.4187 | -0.2322 | -0.0961 | n/a (0) | +0.0219 | n/a |
| POOLED | discrete_any_60 | player_points | under | 35 | 18 | 0.6286 | +0.1437 | [-0.1293, +0.4405] | [-0.1425, +0.4199] | 0.5378 | +0.1649 | +0.1229 | n/a (0) | +0.0159 | n/a |
| POOLED | discrete_any_60 | player_rebounds | ALL | 36 | 15 | 0.5000 | -0.0103 | [-0.2657, +0.3582] | [-0.2541, +0.3327] | 0.9782 | +0.0099 | +0.0196 | n/a (0) | +0.0206 | n/a |
| POOLED | discrete_any_60 | player_rebounds | over | 11 | 7 | 0.4545 | -0.0609 | [-0.4607, +0.5960] | [-0.4607, +0.5960] | 0.9438 | -0.0409 | -0.0106 | n/a (0) | +0.0195 | n/a |
| POOLED | discrete_any_60 | player_rebounds | under | 25 | 14 | 0.5200 | +0.0119 | [-0.3437, +0.4755] | [-0.3057, +0.3781] | 0.9732 | +0.0322 | +0.0330 | n/a (0) | +0.0211 | n/a |
| POOLED | discrete_any_60 | player_assists | ALL | 30 | 14 | 0.5000 | -0.0835 | [-0.3593, +0.1654] | [-0.4112, +0.1926] | 0.6995 | -0.0661 | +0.0045 | n/a (0) | +0.0206 | n/a |
| POOLED | discrete_any_60 | player_assists | over | 12 | 8 | 0.5000 | -0.0514 | [-0.5484, +0.4269] | [-0.6014, +0.4943] | 0.9438 | -0.0328 | +0.0216 | n/a (0) | +0.0130 | n/a |
| POOLED | discrete_any_60 | player_assists | under | 18 | 11 | 0.5000 | -0.1049 | [-0.5322, +0.3296] | [-0.5645, +0.3010] | 0.7472 | -0.0883 | -0.0068 | n/a (0) | +0.0256 | n/a |
| POOLED | discrete_any_60 | player_threes | ALL | 32 | 13 | 0.3750 | -0.3376 | [-0.6528, +0.1444] | [-0.6498, +0.1050] | 0.3870 | -0.3255 | -0.1259 | n/a (0) | +0.0200 | n/a |
| POOLED | discrete_any_60 | player_threes | over | 14 | 9 | 0.2857 | -0.4551 | [-0.8085, +0.1962] | [-0.7863, +0.1389] | 0.3628 | -0.4444 | -0.1769 | n/a (0) | +0.0234 | n/a |
| POOLED | discrete_any_60 | player_threes | under | 18 | 11 | 0.4444 | -0.2462 | [-0.6748, +0.2735] | [-0.6748, +0.2309] | 0.5296 | -0.2331 | -0.0863 | n/a (0) | +0.0174 | n/a |
| POOLED | discrete_sharp_lead_60 | ALL | ALL | 122 | 18 | 0.4508 | -0.1889 | [-0.3612, +0.0393] | [-0.3524, +0.0090] | 0.3142 | -0.1738 | -0.0470 | n/a (0) | +0.0113 | n/a |
| POOLED | discrete_sharp_lead_60 | ALL | over | 47 | 11 | 0.3617 | -0.3369 | [-0.5310, -0.0910] | [-0.5538, -0.0686] | 0.0117 | -0.3243 | -0.1209 | n/a (0) | +0.0095 | n/a |
| POOLED | discrete_sharp_lead_60 | ALL | under | 75 | 18 | 0.5067 | -0.0961 | [-0.3306, +0.1494] | [-0.3036, +0.1160] | 0.6846 | -0.0795 | -0.0007 | n/a (0) | +0.0125 | n/a |
| POOLED | discrete_sharp_lead_60 | player_points | ALL | 41 | 16 | 0.5366 | -0.0390 | [-0.3363, +0.3067] | [-0.3382, +0.2907] | 0.8949 | -0.0214 | +0.0318 | n/a (0) | +0.0119 | n/a |
| POOLED | discrete_sharp_lead_60 | player_points | over | 14 | 8 | 0.3571 | -0.3638 | [-0.7813, +0.1418] | [-0.8169, +0.0707] | 0.3628 | -0.3522 | -0.1437 | n/a (0) | +0.0094 | n/a |
| POOLED | discrete_sharp_lead_60 | player_points | under | 27 | 14 | 0.6296 | +0.1294 | [-0.1895, +0.4106] | [-0.2194, +0.4255] | 0.6705 | +0.1502 | +0.1228 | n/a (0) | +0.0132 | n/a |
| POOLED | discrete_sharp_lead_60 | player_rebounds | ALL | 28 | 13 | 0.4643 | -0.1333 | [-0.3782, +0.2164] | [-0.3638, +0.1830] | 0.6192 | -0.1166 | -0.0219 | n/a (0) | +0.0121 | n/a |
| POOLED | discrete_sharp_lead_60 | player_rebounds | under | 19 | 12 | 0.5263 | -0.0190 | [-0.4265, +0.4097] | [-0.4051, +0.3467] | 0.9732 | -0.0002 | +0.0346 | n/a (0) | +0.0140 | n/a |
| POOLED | discrete_sharp_lead_60 | player_assists | ALL | 25 | 13 | 0.4800 | -0.1430 | [-0.4084, +0.1056] | [-0.4673, +0.1684] | 0.4633 | -0.1272 | -0.0209 | n/a (0) | +0.0091 | n/a |
| POOLED | discrete_sharp_lead_60 | player_assists | over | 11 | 7 | 0.5455 | +0.0044 | [-0.5173, +0.4761] | [-0.5669, +0.5546] | 0.9782 | +0.0236 | +0.0535 | n/a (0) | +0.0036 | n/a |
| POOLED | discrete_sharp_lead_60 | player_assists | under | 14 | 10 | 0.4286 | -0.2588 | [-0.6807, +0.0407] | [-0.6807, +0.0407] | 0.3142 | -0.2457 | -0.0794 | n/a (0) | +0.0134 | n/a |
| POOLED | discrete_sharp_lead_60 | player_threes | ALL | 28 | 13 | 0.2857 | -0.5048 | [-0.7854, +0.0460] | [-0.7913, -0.0422] | 0.2752 | -0.4959 | -0.2108 | n/a (0) | +0.0118 | n/a |
| POOLED | discrete_sharp_lead_60 | player_threes | over | 13 | 8 | 0.2308 | -0.5707 | [-0.8509, -0.0022] | [-0.8393, -0.0771] | 0.2211 | -0.5623 | -0.2300 | n/a (0) | +0.0156 | n/a |
| POOLED | discrete_sharp_lead_60 | player_threes | under | 15 | 9 | 0.3333 | -0.4478 | [-0.8769, +0.1566] | [-0.8783, +0.1110] | 0.3741 | -0.4383 | -0.1942 | n/a (0) | +0.0085 | n/a |
| POOLED | discrete_strict_dp_60 | ALL | ALL | 162 | 20 | 0.5617 | -0.0110 | [-0.0986, +0.0946] | [-0.1019, +0.0973] | 0.9438 | +0.0069 | +0.0434 | n/a (0) | +0.0117 | n/a |
| POOLED | discrete_strict_dp_60 | ALL | over | 66 | 17 | 0.5000 | -0.1040 | [-0.2910, +0.0616] | [-0.2790, +0.0710] | 0.4366 | -0.0875 | -0.0114 | n/a (0) | +0.0095 | n/a |
| POOLED | discrete_strict_dp_60 | ALL | under | 96 | 19 | 0.6042 | +0.0530 | [-0.1081, +0.2388] | [-0.1200, +0.2321] | 0.6995 | +0.0718 | +0.0810 | n/a (0) | +0.0132 | n/a |
| POOLED | discrete_strict_dp_60 | player_points | ALL | 58 | 18 | 0.6552 | +0.1738 | [-0.0001, +0.3320] | [-0.0504, +0.3656] | 0.2269 | +0.1953 | +0.1486 | n/a (0) | +0.0063 | n/a |
| POOLED | discrete_strict_dp_60 | player_points | over | 22 | 14 | 0.5455 | -0.0161 | [-0.4056, +0.2727] | [-0.3986, +0.3330] | 0.9732 | +0.0020 | +0.0432 | n/a (0) | +0.0019 | n/a |
| POOLED | discrete_strict_dp_60 | player_points | under | 36 | 16 | 0.7222 | +0.2899 | [+0.1082, +0.4836] | [+0.0467, +0.4989] | 0.0117 | +0.3134 | +0.2131 | n/a (0) | +0.0090 | n/a |
| POOLED | discrete_strict_dp_60 | player_rebounds | ALL | 38 | 15 | 0.5263 | -0.0623 | [-0.2860, +0.2850] | [-0.3126, +0.3136] | 0.8420 | -0.0452 | +0.0082 | n/a (0) | +0.0097 | n/a |
| POOLED | discrete_strict_dp_60 | player_rebounds | over | 18 | 11 | 0.5000 | -0.1330 | [-0.5633, +0.3950] | [-0.5633, +0.3950] | 0.7472 | -0.1176 | -0.0218 | n/a (0) | +0.0057 | n/a |
| POOLED | discrete_strict_dp_60 | player_rebounds | under | 20 | 12 | 0.5500 | +0.0013 | [-0.3446, +0.4462] | [-0.3035, +0.4179] | 0.9970 | +0.0200 | +0.0351 | n/a (0) | +0.0133 | n/a |
| POOLED | discrete_strict_dp_60 | player_assists | ALL | 34 | 14 | 0.5000 | -0.1387 | [-0.3826, +0.0420] | [-0.4360, +0.0922] | 0.3821 | -0.1234 | -0.0282 | n/a (0) | +0.0166 | n/a |
| POOLED | discrete_strict_dp_60 | player_assists | over | 16 | 11 | 0.5000 | -0.1089 | [-0.5428, +0.3137] | [-0.5810, +0.3940] | 0.7870 | -0.0925 | -0.0233 | n/a (0) | +0.0160 | n/a |
| POOLED | discrete_strict_dp_60 | player_assists | under | 18 | 11 | 0.5000 | -0.1652 | [-0.4498, +0.0832] | [-0.4731, +0.0664] | 0.4171 | -0.1509 | -0.0326 | n/a (0) | +0.0171 | n/a |
| POOLED | discrete_strict_dp_60 | player_threes | ALL | 32 | 13 | 0.5000 | -0.1492 | [-0.5087, +0.2776] | [-0.4874, +0.2052] | 0.6856 | -0.1342 | -0.0296 | n/a (0) | +0.0187 | n/a |
| POOLED | discrete_strict_dp_60 | player_threes | over | 10 | 8 | 0.4000 | -0.2372 | [-0.7266, +0.4169] | [-0.7596, +0.3351] | 0.6776 | -0.2221 | -0.0935 | n/a (0) | +0.0228 | n/a |
| POOLED | discrete_strict_dp_60 | player_threes | under | 22 | 12 | 0.5455 | -0.1091 | [-0.5079, +0.2916] | [-0.5138, +0.2810] | 0.7523 | -0.0942 | -0.0005 | n/a (0) | +0.0168 | n/a |
| POOLED | gradual_fwd_mid | ALL | ALL | 402 | 69 | 0.4677 | -0.1480 | [-0.2349, -0.0653] | [-0.2349, -0.0653] | 0.0081 | -0.1320 | -0.0354 | +0.0121 (402) | +0.0112 | 0.0010 |
| POOLED | gradual_fwd_mid | ALL | over | 184 | 62 | 0.4293 | -0.2025 | [-0.3382, -0.0583] | [-0.3382, -0.0583] | 0.0397 | -0.1873 | -0.0626 | +0.0149 (184) | +0.0101 | 0.0010 |
| POOLED | gradual_fwd_mid | ALL | under | 218 | 64 | 0.5000 | -0.1019 | [-0.2502, +0.0475] | [-0.2502, +0.0475] | 0.3979 | -0.0854 | -0.0125 | +0.0097 (218) | +0.0122 | 0.0017 |
| POOLED | gradual_fwd_mid | player_points | ALL | 199 | 66 | 0.4724 | -0.1397 | [-0.2534, -0.0262] | [-0.2534, -0.0262] | 0.1484 | -0.1237 | -0.0306 | +0.0084 (199) | +0.0098 | 0.0010 |
| POOLED | gradual_fwd_mid | player_points | over | 101 | 55 | 0.4554 | -0.1688 | [-0.3335, -0.0022] | [-0.3335, -0.0022] | 0.2211 | -0.1534 | -0.0439 | +0.0093 (101) | +0.0083 | 0.0010 |
| POOLED | gradual_fwd_mid | player_points | under | 98 | 55 | 0.4898 | -0.1096 | [-0.2958, +0.0992] | [-0.2958, +0.0992] | 0.5143 | -0.0931 | -0.0169 | +0.0075 (98) | +0.0113 | 0.0032 |
| POOLED | gradual_fwd_mid | player_threes | ALL | 203 | 62 | 0.4631 | -0.1561 | [-0.2778, -0.0367] | [-0.2778, -0.0367] | 0.0759 | -0.1402 | -0.0401 | +0.0157 (203) | +0.0126 | 0.0010 |
| POOLED | gradual_fwd_mid | player_threes | over | 83 | 47 | 0.3976 | -0.2434 | [-0.4212, -0.0518] | [-0.4212, -0.0518] | 0.0759 | -0.2285 | -0.0853 | +0.0216 (83) | +0.0122 | 0.0010 |
| POOLED | gradual_fwd_mid | player_threes | under | 120 | 57 | 0.5083 | -0.0957 | [-0.2562, +0.0761] | [-0.2562, +0.0761] | 0.4633 | -0.0790 | -0.0088 | +0.0116 (120) | +0.0129 | 0.0043 |
| POOLED | gradual_final | ALL | ALL | 894 | 93 | 0.4832 | -0.0943 | [-0.1541, -0.0325] | [-0.1541, -0.0325] | 0.0117 | -0.0767 | -0.0150 | n/a (0) | +0.0175 | n/a |
| POOLED | gradual_final | ALL | over | 406 | 93 | 0.4606 | -0.1157 | [-0.2239, -0.0111] | [-0.2239, -0.0111] | 0.1963 | -0.0981 | -0.0281 | n/a (0) | +0.0187 | n/a |
| POOLED | gradual_final | ALL | under | 488 | 91 | 0.5020 | -0.0765 | [-0.1512, -0.0040] | [-0.1512, -0.0040] | 0.2043 | -0.0589 | -0.0041 | n/a (0) | +0.0164 | n/a |
| POOLED | gradual_final | player_points | ALL | 414 | 93 | 0.4952 | -0.0791 | [-0.1691, +0.0121] | [-0.1691, +0.0121] | 0.3142 | -0.0616 | -0.0058 | n/a (0) | +0.0161 | n/a |
| POOLED | gradual_final | player_points | over | 168 | 78 | 0.4821 | -0.0900 | [-0.2495, +0.0678] | [-0.2495, +0.0678] | 0.4633 | -0.0724 | -0.0168 | n/a (0) | +0.0169 | n/a |
| POOLED | gradual_final | player_points | under | 246 | 85 | 0.5041 | -0.0716 | [-0.1895, +0.0433] | [-0.1895, +0.0433] | 0.4320 | -0.0542 | +0.0017 | n/a (0) | +0.0155 | n/a |
| POOLED | gradual_final | player_threes | ALL | 480 | 93 | 0.4729 | -0.1074 | [-0.1864, -0.0234] | [-0.1864, -0.0234] | 0.0759 | -0.0898 | -0.0229 | n/a (0) | +0.0186 | n/a |
| POOLED | gradual_final | player_threes | over | 238 | 88 | 0.4454 | -0.1339 | [-0.2672, -0.0010] | [-0.2672, -0.0010] | 0.2211 | -0.1163 | -0.0360 | n/a (0) | +0.0199 | n/a |
| POOLED | gradual_final | player_threes | under | 242 | 84 | 0.5000 | -0.0813 | [-0.1831, +0.0286] | [-0.1831, +0.0286] | 0.3628 | -0.0638 | -0.0100 | n/a (0) | +0.0174 | n/a |

## 5. Continuation vs mean-reversion (primary discrete-jump cell)

`resid_vs_post_cons = win - post-snapshot consensus fair prob`. Positive = realized outcome continues beyond post-jump consensus; negative = post-jump consensus overreacted.

| Scope | n | events | win rate | pre cons prob | post cons prob | post move (pp) | resid vs post cons | date CI | gid CI | resid vs pre cons | realized matches jump dir |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| all_seasons | 158 | 20 | 0.4873 | 0.4966 | 0.4955 | -0.11 | -0.0081 | [-0.1008, +0.1105] | [-0.0958, +0.0964] | -0.0092 | 0.4367 |
| F1_2024_25 | 41 | 5 | 0.5366 | 0.4982 | 0.5002 | +0.20 | +0.0364 | [-0.0978, +0.1399] | [-0.0978, +0.1399] | +0.0384 | 0.4634 |
| F2_2025_26 | 43 | 3 | 0.4651 | 0.4841 | 0.4867 | +0.26 | -0.0216 | [-0.1719, +0.4907] | [-0.1719, +0.4907] | -0.0190 | 0.3256 |

## Pass/Fail gate and interpretation

- Gate result: **NO EDGE** (`EDGE=False`).
- Snapshot grid is sparse: only 343 of 2,248 events have >=2 snapshots; only 46 event-level gaps are <=60 min (21 NBA, 25 NFL, 0 NHL).
- All <=60-min NBA windows are final pre-tip pairs (5-10 min apart), so no later snapshot exists for forward CLV or post-jump convergence after entry; forward CLV n=0 (F1) and n=0 (F2).
- Walk-forward test folds for the primary discrete cell contain few events (F1 test 2024-25: 5 events / 41 bets; F2 test 2025-26: 3 events / 43 bets), leaving game/date CIs wide and all PM/CLV CIs spanning zero or not significant after BH.
- Anchored 24-hour snapshot spacing (~6h/12h/18h) cannot resolve 15-90 minute book-to-book lag; observed early/late movement is at multi-hour resolution.
- Primary F1 test 2024-25: n=41 bets across 5 events; primary F2 test 2025-26: n=43 bets across 3 events.
- Forward CLV rows available for primary discrete cell: F1=False, F2=False. Same-snapshot cross-book CLV is mechanically positive when a laggard is stale and is not a tradeable forward CLV.
- Bottom line: the database snapshot grid is too sparse (daily plus a final 5-10 minute pre-tip pair) to identify a 15-90 minute lag window or post-jump convergence. Following discrete jumps at laggard quotes does not clear the post-fee, clustered-CI, multiplicity gate.

## Artifacts

- Script: `fbq274_multisnapshot_quote_velocity_line_jump_forensics.py`
- JSON metrics: `fbq274_multisnapshot_quote_velocity_line_jump_forensics.json`
- Report: `fbq274_multisnapshot_quote_velocity_line_jump_forensics.md`
- No intermediate prediction dumps were written. 5-line summary appended to `MASTER_FINDINGS.md`.
