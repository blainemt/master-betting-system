**These dates were used before. Results can only KILL or NOMINATE for a forward paper test. Verdict: KILL.**

# FBQ-872: Where is the ask-over-mid overpay smallest (sport, family, ask band, minutes before start)?

No train-selected cell has hit-minus-ask > 0 at t >= 2 that holds with adequate support on both test and holdout. The only train cells with a positive hit-minus-ask at t >= 2 are NCAAB ML 0-30 and its aggregates. They are driven by all-hit train cells (20/20 or 45/45) with 8-14 dates and 11-23 games, and they fail holdout (negative) or lack test support. One thin 4-way cell (NCAAB ML 85-89 0-30, train n=20) is positive on test (n=2, 1 game) and holdout (+0.49c, t=0.08; -0.32c after the taker fee), but it fails the support floor, holdout significance, and the taker fee. It is not a NOMINATE.

The cost map still gives a clear descriptive answer. Outcomes match the mid overall: mean hit 88.74% versus mean mid 88.66% (+0.08c). The ask overpays the mid by 1.69c on average, but the median is 1.0c and the mean excluding wide quotes (ask-minus-mid >= 5c) is 1.08c. Wide quotes are 6.11% of rows and add 0.67c to the overall mean. Tightest quotes are NFL/NHL/NBA, ML and player props, 0-30 and 30-60 minutes before start; widest are NCAAB/NCAAF Spread and Total in train/test and 180+ minutes. No train-selected cell produces a positive taker edge on holdout; a few cells flip from negative train edge to positive holdout edge, which is not a train rule.

Research only. No database was written. No network, orders, RFQs, live code edits, or git actions were made. No raw prediction dumps were written. Inputs were read-only derived files; `data/odds_hist.db` was inspected only read-only for schema/counts (URI mode=ro, PRAGMA query_only=ON). No UTC timestamp was sliced: the legs export already contains a slate-date field `date`.

## 1. Data audit and fixed split

| Input | Rows | Columns / notes |
|---|---|---|
| `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` | 50,022 | Columns verified: `date, sport, game, player, team, stat_family, leg_type, kalshi_ticker, side, bid, ask, quote_minutes_before_start, outcome_hit`. No nulls. Ask 0.85-0.95; 234 dates; 2025-11-03 to 2026-12-26. |
| `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` | 3,028,906 | Columns: `snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side, bid, ask, market_status`. Dec 2026 snapshots only; no outcome; not joined. |
| `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet` | 1,515,041 | Columns: `sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price, lead_h`. Dec 2026 only; no outcome; not joined. |
| `data/odds_hist.db` (read-only) | 4 tables | Read-only schema/count check: events 7,275; prop_lines 689,912; ledger 4,120; runs 20. Historical prop lines; no Kalshi ask/mid; not joined. No writes. |

Legs checks: rows=50,022; nulls=0; ask_min=0.85, ask_max=0.95; bid_min=0.00, bid_max=0.94; ask<bid=0; bid=0 rows=11; duplicate (ticker, side, date) rows=0. Outcomes are 0/1 only. Max date is 2026-12-26; no row on/after 2026-12-27 was read. `date` is the exported slate date, used as-is.

Sports: NCAAB 17,478, NBA 13,615, NCAAF 10,816, NFL 5,910, NHL 2,203. Stat families: Total 19,362, Spread 15,451, Receiving 3,902, ML 2,638, REB 1,769, 3PM 1,593, PTS 1,530, AST 1,213, Rushing 1,114, NHL Points 1,059, Passing 391.

### Fixed split

| Split | Date range | Rows | Dates | Games | Rows/date | 0-30 | 60-180 | Ask c | Ask-mid c | Hit % | Wide>=5c |
|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 2025-11-03 .. 2026-09-28 | 2,929 | 149 | 1,484 | 19.7 | 15.7% | 67.5% | 90.08 | 2.27 | 88.73 | 9.25% |
| test | 2026-10-01 .. 2026-11-30 | 30,301 | 61 | 2,657 | 496.7 | 16.1% | 61.4% | 90.40 | 1.92 | 88.42 | 8.49% |
| holdout | 2026-12-01 .. 2026-12-26 | 16,792 | 24 | 1,054 | 699.7 | 90.8% | 3.2% | 90.30 | 1.16 | 89.34 | 1.26% |

The split has a large coverage shift. Train has no NBA and no NHL rows. Train is 68.4% NCAAB, 17.9% NCAAF, 13.7% NFL; 67.5% of train quotes are 60-180 minutes before start. Test adds NBA and NHL but has no NBA player props, no NHL Points, and no NFL Spread/Total/ML. Holdout is 90.8% 0-30 minutes, 53.3% NBA, 34.7% NCAAB, 8.9% NHL, 3.0% NFL, and has no NCAAF and no NFL Passing/Receiving/Rushing. Only NCAAB ML/Spread/Total appears in all three splits.

**Coverage by sport and stat family (rows).** Cells with zero rows in a split cannot be selected or validated there.

| sport / stat_family | train | test | holdout |
|---|---|---|---|
| NBA / 3PM | 0 | 0 | 1,593 |
| NBA / AST | 0 | 0 | 1,213 |
| NBA / ML | 0 | 0 | 6 |
| NBA / PTS | 0 | 0 | 1,530 |
| NBA / REB | 0 | 0 | 1,769 |
| NBA / Spread | 0 | 2,035 | 1,305 |
| NBA / Total | 0 | 2,622 | 1,542 |
| NCAAB / ML | 1,698 | 403 | 93 |
| NCAAB / Spread | 212 | 3,191 | 2,063 |
| NCAAB / Total | 94 | 6,050 | 3,674 |
| NCAAF / ML | 130 | 303 | 0 |
| NCAAF / Spread | 196 | 5,834 | 0 |
| NCAAF / Total | 197 | 4,156 | 0 |
| NFL / ML | 0 | 0 | 5 |
| NFL / Passing | 30 | 361 | 0 |
| NFL / Receiving | 289 | 3,613 | 0 |
| NFL / Rushing | 83 | 1,031 | 0 |
| NFL / Spread | 0 | 0 | 295 |
| NFL / Total | 0 | 0 | 203 |
| NHL / NHL Points | 0 | 0 | 1,059 |
| NHL / Spread | 0 | 187 | 133 |
| NHL / Total | 0 | 515 | 309 |

Quote-minute share by split: train: 0-30 15.7%, 30-60 15.8%, 60-180 67.5%, 180+ 1.1%; test: 0-30 16.1%, 30-60 19.0%, 60-180 61.4%, 180+ 3.5%; holdout: 0-30 90.8%, 30-60 1.5%, 60-180 3.2%, 180+ 4.6%.

Ask-band share by split: train: 85-89 44.2%, 90-92 27.3%, 93-95 28.4%; test: 85-89 40.4%, 90-92 27.4%, 93-95 32.2%; holdout: 85-89 41.0%, 90-92 28.5%, 93-95 30.4%.

## 2. Definitions and method

- `mid = (bid + ask) / 2`. `ask_minus_mid_c = (ask - mid) * 100 = (ask - bid) / 2 * 100`, the half-spread in cents.
- `hit_minus_ask_c = (outcome_hit - ask) * 100` (pre-fee).
- Fees per leg on ask `P`: taker `0.07 * P * (1 - P)`; maker stress `0.0175 * P * (1 - P)`. `taker edge = hit - ask - taker fee`; `maker-stress edge = hit - ask - maker-stress fee`. The maker-stress number is a fee-only sensitivity on the same ask fill. No maker fill price or maker ROI/EDGE claim is made; the FBQ-400 fill simulator is therefore not applicable and was not run.
- Ask bands: 85-89c, 90-92c, 93-95c. Minute buckets: 0-30 = [0,30), 30-60 = [30,60), 60-180 = [60,180), 180+ = [180, inf).
- Cluster SE: CR1 by `game` and by `date`; report the larger. `t = mean / SE`, with t >= 2 meaning a positive mean at t >= 2. Cells with fewer than 2 clusters in both dimensions have t = n/a.
- Primary support rule (set from the cell-count audit before scanning edge signs): train n >= 30, at least 5 dates, at least 5 games. A cell holds on test/holdout if its point estimate is > 0 in both with the same support rule; a strong hold also requires t >= 2 in both. Sensitivity thresholds n >= 10, 20, 50 are run on the 4-way cell space. A wide-quote sensitivity excludes rows with ask-minus-mid >= 5c.
- Multiple-testing ledger: every scanned cell family, support threshold, wide-quote filter, and fee definition is counted in Section 6. All rules are selected on train only; no result on/after 2026-12-27 was read.

## 3. Headline: outcomes match the mid; the ask overpays

| Split | n | Ask c | Mid c | Hit % | Hit-mid c | Hit-ask c | SE c | Ask-mid c (mean) | Ask-mid c (median) | t(hit-ask) | SE basis |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all | 50,022 | 90.35 | 88.66 | 88.74 | +0.08 | -1.60 | 0.25 | 1.69 | 1.0 | -6.34 | date |
| train | 2,929 | 90.08 | 87.81 | 88.73 | +0.93 | -1.34 | 0.87 | 2.27 | 0.5 | -1.55 | date |
| test | 30,301 | 90.40 | 88.49 | 88.42 | -0.07 | -1.99 | 0.33 | 1.92 | 1.0 | -5.97 | date |
| holdout | 16,792 | 90.30 | 89.13 | 89.34 | +0.21 | -0.96 | 0.38 | 1.16 | 1.0 | -2.52 | date |

| Split | Taker fee c | Taker edge c | t(taker) | Maker-stress fee c | Maker-stress edge c | t(maker-stress) | Wide>=5c rows | Ask-mid all | Ask-mid excl wide>=5c | Wide contribution c |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 0.60 | -2.21 | -8.72 | 0.15 | -1.75 | -6.93 | 3,056 (6.11%) | 1.69 | 1.08 | 0.67 |
| train | 0.62 | -1.96 | -2.25 | 0.15 | -1.50 | -1.72 | 271 (9.25%) | 2.27 | 0.78 | 1.57 |
| test | 0.60 | -2.59 | -7.77 | 0.15 | -2.14 | -6.42 | 2,573 (8.49%) | 1.92 | 1.14 | 0.88 |
| holdout | 0.61 | -1.56 | -4.13 | 0.15 | -1.11 | -2.93 | 212 (1.26%) | 1.16 | 1.05 | 0.13 |

The overall mean matches the mid: hit 88.74% vs mid 88.66% (+0.08c, t = +0.36). The ask overpays mid by 1.685c, and hit-minus-ask is -1.603c. The 1.69c average is a wide-quote tail: median ask-minus-mid is 1.0c, and dropping 6.11% of rows with ask-minus-mid >= 5c lowers the mean to 1.08c. In holdout the wide share is only 1.26% and the mean is 1.16c (median 1.0c).

## 4. Cost map: where and when the ask overpay is smallest

All figures are cents. `ask-mid` is the mean with median in parentheses; `hit-ask` is pre-fee; `SE c` is the larger of the game- and date-cluster SEs; `t` is hit-ask / SE. `taker edge` subtracts the 0.07 fee. Full cells are in the JSON.

### By sport

| Split | Sport | n | dates/games | Ask-mid c (median) | Hit % | Hit-ask c | SE c | t | Taker edge c | SE basis |
|---|---|---|---|---|---|---|---|---|---|---|
| train | NCAAB | 2,004 | 132/1115 | 2.33 (0.5) | 87.97 | -1.86 | 1.07 | -1.75 | -2.49 | date |
| train | NCAAF | 523 | 15/362 | 3.11 (0.5) | 89.87 | -0.49 | 2.39 | -0.20 | -1.09 | date |
| train | NFL | 402 | 2/7 | 0.87 (0.5) | 91.04 | +0.12 | 2.24 | +0.05 | -0.45 | game |
| test | NCAAF | 10,293 | 43/944 | 2.60 (0.5) | 87.28 | -2.76 | 0.55 | -5.07 | -3.39 | game |
| test | NFL | 5,005 | 27/65 | 0.75 (0.5) | 90.31 | -0.29 | 0.74 | -0.39 | -0.88 | game |
| test | NBA | 4,657 | 33/248 | 0.99 (1.0) | 88.73 | -1.93 | 0.84 | -2.31 | -2.52 | game |
| test | NHL | 702 | 32/232 | 0.68 (0.5) | 90.17 | +0.83 | 1.16 | +0.72 | +0.17 | game |
| test | NCAAB | 9,644 | 28/1168 | 2.34 (1.5) | 88.37 | -2.27 | 0.66 | -3.47 | -2.86 | date |
| holdout | NBA | 8,958 | 22/145 | 1.05 (1.0) | 89.42 | -0.78 | 0.62 | -1.25 | -1.39 | date |
| holdout | NHL | 1,501 | 19/141 | 0.86 (0.5) | 88.81 | -0.95 | 1.03 | -0.91 | -1.58 | game |
| holdout | NCAAB | 5,830 | 19/729 | 1.47 (1.0) | 89.25 | -1.34 | 0.56 | -2.37 | -1.93 | game |
| holdout | NFL | 503 | 12/39 | 0.53 (0.5) | 90.66 | +0.27 | 2.08 | +0.13 | -0.33 | game |

### By stat_family

| Split | Stat family | n | dates/games | Ask-mid c (median) | Hit % | Hit-ask c | SE c | t | Taker edge c | SE basis |
|---|---|---|---|---|---|---|---|---|---|---|
| train | ML | 1,828 | 142/1023 | 0.60 (0.5) | 89.72 | -0.44 | 1.10 | -0.40 | -1.05 | date |
| train | Spread | 408 | 54/402 | 6.94 (3.5) | 85.05 | -4.42 | 2.95 | -1.50 | -5.07 | date |
| train | Total | 291 | 50/282 | 8.17 (2.0) | 84.54 | -4.77 | 3.13 | -1.52 | -5.43 | date |
| train | Passing | 30 | 2/6 | 0.67 (0.5) | 96.67 | +5.37 | 3.65 | +1.47 | +4.82 | game |
| train | Receiving | 289 | 2/7 | 0.91 (0.5) | 89.62 | -1.16 | 2.60 | -0.44 | -1.73 | game |
| train | Rushing | 83 | 2/6 | 0.81 (0.5) | 93.98 | +2.67 | 3.04 | +0.88 | +2.13 | game |
| test | Spread | 11,247 | 54/2515 | 1.92 (1.0) | 88.06 | -2.21 | 0.49 | -4.48 | -2.82 | game |
| test | Total | 13,343 | 54/2588 | 2.43 (1.0) | 87.96 | -2.49 | 0.49 | -5.04 | -3.09 | date |
| test | Passing | 361 | 27/62 | 0.64 (0.5) | 90.86 | +0.86 | 2.25 | +0.38 | +0.24 | date |
| test | Receiving | 3,613 | 27/64 | 0.78 (0.5) | 90.01 | -0.62 | 0.81 | -0.77 | -1.21 | game |
| test | Rushing | 1,031 | 27/64 | 0.68 (0.5) | 91.17 | +0.47 | 1.04 | +0.45 | -0.11 | game |
| test | ML | 706 | 34/358 | 0.53 (0.5) | 89.24 | -0.92 | 1.64 | -0.56 | -1.54 | game |
| holdout | Spread | 3,796 | 24/1014 | 1.00 (0.5) | 89.30 | -1.44 | 0.75 | -1.91 | -2.02 | game |
| holdout | Total | 5,728 | 24/1051 | 1.32 (1.0) | 89.46 | -1.08 | 0.75 | -1.44 | -1.67 | date |
| holdout | 3PM | 1,593 | 17/109 | 1.15 (1.0) | 90.52 | +0.65 | 1.02 | +0.64 | +0.02 | date |
| holdout | AST | 1,213 | 17/109 | 1.17 (1.0) | 89.37 | -0.76 | 0.84 | -0.90 | -1.38 | game |
| holdout | PTS | 1,530 | 17/109 | 1.04 (1.0) | 88.17 | -1.45 | 0.76 | -1.92 | -2.10 | game |
| holdout | REB | 1,769 | 17/109 | 1.27 (1.0) | 89.20 | -0.70 | 0.63 | -1.10 | -1.33 | game |
| holdout | ML | 104 | 16/99 | 0.51 (0.5) | 88.46 | -1.32 | 3.18 | -0.41 | -1.95 | game |
| holdout | NHL Points | 1,059 | 14/99 | 0.99 (1.0) | 89.05 | -0.89 | 1.29 | -0.69 | -1.51 | date |

### By ask band

| Split | Ask band | n | dates/games | Ask-mid c (median) | Hit % | Hit-ask c | SE c | t | Taker edge c | SE basis |
|---|---|---|---|---|---|---|---|---|---|---|
| train | 85-89 | 1,296 | 137/778 | 2.34 (0.5) | 84.26 | -2.71 | 1.41 | -1.92 | -3.50 | date |
| train | 90-92 | 801 | 114/503 | 2.60 (0.5) | 90.64 | -0.38 | 1.32 | -0.29 | -0.95 | date |
| train | 93-95 | 832 | 120/456 | 1.84 (0.5) | 93.87 | -0.15 | 0.99 | -0.15 | -0.54 | game |
| test | 85-89 | 12,238 | 61/2611 | 1.60 (1.0) | 85.17 | -1.91 | 0.44 | -4.39 | -2.70 | date |
| test | 90-92 | 8,300 | 61/2429 | 1.69 (1.0) | 89.01 | -2.04 | 0.40 | -5.09 | -2.61 | game |
| test | 93-95 | 9,763 | 61/2472 | 2.51 (1.0) | 91.98 | -2.04 | 0.38 | -5.32 | -2.43 | date |
| holdout | 85-89 | 6,891 | 24/1041 | 1.10 (1.0) | 86.66 | -0.40 | 0.49 | -0.81 | -1.18 | date |
| holdout | 90-92 | 4,790 | 24/979 | 1.14 (1.0) | 89.87 | -1.14 | 0.48 | -2.37 | -1.72 | date |
| holdout | 93-95 | 5,111 | 24/1001 | 1.26 (1.0) | 92.45 | -1.53 | 0.44 | -3.50 | -1.93 | game |

### By quote_minutes_before_start bucket

| Split | Minutes | n | dates/games | Ask-mid c (median) | Hit % | Hit-ask c | SE c | t | Taker edge c | Wide>=5c | SE basis |
|---|---|---|---|---|---|---|---|---|---|---|---|
| train | 0-30 | 460 | 21/43 | 1.08 (0.5) | 91.74 | +0.91 | 1.89 | +0.48 | +0.34 | 1.1% | game |
| train | 30-60 | 462 | 94/278 | 2.43 (0.5) | 86.15 | -3.70 | 2.01 | -1.84 | -4.33 | 9.3% | date |
| train | 60-180 | 1,976 | 138/1157 | 2.14 (0.5) | 88.87 | -1.08 | 1.01 | -1.07 | -1.71 | 10.0% | date |
| train | 180+ | 31 | 10/23 | 25.74 (41.0) | 74.19 | -16.35 | 13.82 | -1.18 | -16.95 | 80.6% | date |
| test | 0-30 | 4,892 | 42/94 | 0.88 (0.5) | 90.39 | -0.16 | 0.78 | -0.20 | -0.75 | 0.6% | game |
| test | 30-60 | 5,753 | 48/519 | 1.38 (0.5) | 87.07 | -3.15 | 0.83 | -3.81 | -3.76 | 5.4% | date |
| test | 60-180 | 18,601 | 57/2059 | 2.17 (1.0) | 88.33 | -2.04 | 0.39 | -5.22 | -2.64 | 11.0% | date |
| test | 180+ | 1,055 | 38/358 | 5.30 (1.5) | 88.15 | -3.21 | 1.51 | -2.13 | -3.75 | 18.5% | game |
| holdout | 0-30 | 15,242 | 19/919 | 1.09 (1.0) | 89.26 | -0.96 | 0.40 | -2.38 | -1.57 | 0.8% | date |
| holdout | 30-60 | 248 | 16/60 | 0.81 (0.5) | 89.11 | -2.11 | 2.92 | -0.72 | -2.66 | 1.2% | game |
| holdout | 60-180 | 537 | 12/84 | 1.05 (1.0) | 89.20 | -1.66 | 1.74 | -0.95 | -2.24 | 0.0% | game |
| holdout | 180+ | 765 | 17/153 | 2.88 (2.5) | 91.11 | +0.01 | 1.47 | +0.01 | -0.55 | 11.6% | game |

### Sport x minutes (n>=30, dates>=5, games>=5; cell = n / ask-mid c / hit-ask c)

**test**

| Sport | 0-30 | 30-60 | 60-180 | 180+ |
|---|---|---|---|---|
| NCAAB | 122 / 5.61 / -7.78 | 1927 / 1.77 / -3.07 | 7296 / 2.01 / -2.01 | 299 / 12.63 / -1.20 |
| NCAAF | 317 / 0.91 / +0.58 | 3279 / 1.24 / -3.35 | 6579 / 3.24 / -2.56 | 118 / 8.79 / -6.69 |
| NBA | – | – | 4114 / 0.95 / -1.66 | 524 / 1.32 / -4.43 |
| NFL | 4453 / 0.75 / -0.00 | 525 / 0.78 / -2.73 | – | – |
| NHL | – | – | 588 / 0.66 / +0.84 | 111 / 0.77 / +0.55 |

**holdout**

| Sport | 0-30 | 30-60 | 60-180 | 180+ |
|---|---|---|---|---|
| NCAAB | 5264 / 1.23 / -1.31 | – | – | 517 / 3.90 / -0.29 |
| NBA | 8171 / 1.06 / -0.75 | 135 / 0.82 / -0.77 | 442 / 1.10 / -1.25 | 210 / 0.79 / -0.95 |
| NFL | 358 / 0.53 / -0.67 | 91 / 0.51 / -0.26 | – | – |
| NHL | 1449 / 0.87 / -0.95 | – | – | – |

### Cheapest and dearest 4-way cells on test (n >= 30)

**Lowest ask-minus-mid (cheapest quotes)**

| Cell (sport / family / ask / minutes) | n | dates/games | Ask-mid c (median) | Wide>=5c | Hit % | Hit-ask c | SE c | t | Taker edge c |
|---|---|---|---|---|---|---|---|---|---|
| NCAAF / ML / 90-92 / 60-180 | 47 | 8/25 | 0.51 (0.5) | 0.0% | 95.7 | +4.51 | 4.28 | +1.05 | +3.95 |
| NCAAB / ML / 85-89 / 60-180 | 141 | 27/74 | 0.51 (0.5) | 0.0% | 87.2 | +0.02 | 4.01 | +0.01 | -0.76 |
| NCAAB / ML / 93-95 / 60-180 | 109 | 23/58 | 0.52 (0.5) | 0.0% | 96.3 | +2.17 | 2.57 | +0.85 | +1.79 |
| NCAAF / ML / 85-89 / 60-180 | 119 | 13/61 | 0.53 (0.5) | 0.0% | 88.2 | +1.27 | 4.22 | +0.30 | +0.48 |
| NCAAB / ML / 90-92 / 60-180 | 82 | 22/44 | 0.53 (0.5) | 0.0% | 87.8 | -3.11 | 5.18 | -0.60 | -3.69 |
| NHL / Spread / 85-89 / 60-180 | 114 | 27/114 | 0.54 (0.5) | 0.0% | 93.0 | +6.33 | 2.38 | +2.66 | +5.52 |
| NCAAF / ML / 85-89 / 30-60 | 40 | 8/21 | 0.54 (0.5) | 0.0% | 80.0 | -6.75 | 10.56 | -0.64 | -7.55 |
| NCAAB / ML / 93-95 / 30-60 | 35 | 10/19 | 0.54 (0.5) | 0.0% | 100.0 | +6.09 | 0.19 | +31.72 | +5.69 |
| NCAAF / ML / 93-95 / 60-180 | 60 | 11/30 | 0.57 (0.5) | 0.0% | 93.3 | -0.63 | 5.85 | -0.11 | -1.03 |
| NFL / Passing / 85-89 / 0-30 | 153 | 27/55 | 0.59 (0.5) | 0.0% | 89.5 | +2.48 | 2.34 | +1.06 | +1.70 |
| NFL / Rushing / 85-89 / 30-60 | 40 | 7/7 | 0.60 (0.5) | 0.0% | 85.0 | -2.23 | 5.50 | -0.40 | -3.00 |
| NFL / Passing / 90-92 / 0-30 | 83 | 26/48 | 0.61 (0.5) | 0.0% | 94.0 | +2.90 | 3.00 | +0.97 | +2.33 |

**Highest ask-minus-mid (widest quotes)**

| Cell (sport / family / ask / minutes) | n | dates/games | Ask-mid c (median) | Wide>=5c | Hit % | Hit-ask c | SE c | t | Taker edge c |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB / Total / 93-95 / 180+ | 109 | 18/84 | 19.96 (5.5) | 56.0% | 94.5 | +0.00 | 3.11 | +0.00 | -0.36 |
| NCAAB / Spread / 93-95 / 180+ | 84 | 21/69 | 14.86 (3.0) | 40.5% | 96.4 | +1.95 | 2.05 | +0.95 | +1.59 |
| NCAAF / Total / 93-95 / 180+ | 52 | 8/42 | 9.14 (8.0) | 84.6% | 88.5 | -6.19 | 4.63 | -1.34 | -6.55 |
| NCAAF / Spread / 93-95 / 180+ | 32 | 6/28 | 7.75 (5.8) | 68.8% | 93.8 | -0.41 | 4.25 | -0.10 | -0.79 |
| NCAAB / Total / 93-95 / 0-30 | 31 | 9/13 | 7.37 (3.0) | 29.0% | 74.2 | -19.77 | 11.91 | -1.66 | -20.17 |
| NCAAF / Total / 93-95 / 60-180 | 745 | 38/504 | 5.88 (3.5) | 45.8% | 88.9 | -5.15 | 1.25 | -4.11 | -5.55 |
| NCAAF / Spread / 93-95 / 60-180 | 991 | 40/533 | 3.70 (1.5) | 30.2% | 93.4 | -0.54 | 0.96 | -0.57 | -0.94 |
| NCAAF / Total / 85-89 / 60-180 | 1277 | 41/596 | 3.56 (1.0) | 28.3% | 81.4 | -5.84 | 1.10 | -5.29 | -6.62 |

**Highest hit-minus-ask (least negative / most positive edge)**

| Cell (sport / family / ask / minutes) | n | dates/games | Ask-mid c | Hit % | Hit-ask c | SE c | t | SE basis | Taker edge c |
|---|---|---|---|---|---|---|---|---|---|
| NHL / Total / 85-89 / 180+ | 36 | 6/29 | 0.81 | 94.4 | +7.53 | 4.54 | +1.66 | date | +6.73 |
| NHL / Spread / 85-89 / 60-180 | 114 | 27/114 | 0.54 | 93.0 | +6.33 | 2.38 | +2.66 | game | +5.52 |
| NCAAB / ML / 93-95 / 30-60 | 35 | 10/19 | 0.54 | 100.0 | +6.09 | 0.19 | +31.72 | date | +5.69 |
| NCAAF / ML / 90-92 / 60-180 | 47 | 8/25 | 0.51 | 95.7 | +4.51 | 4.28 | +1.05 | game | +3.95 |
| NCAAF / Spread / 93-95 / 0-30 | 50 | 12/23 | 1.06 | 98.0 | +4.06 | 2.12 | +1.91 | date | +3.66 |
| NFL / Passing / 90-92 / 0-30 | 83 | 26/48 | 0.61 | 94.0 | +2.90 | 3.00 | +0.97 | game | +2.33 |
| NFL / Passing / 85-89 / 0-30 | 153 | 27/55 | 0.59 | 89.5 | +2.48 | 2.34 | +1.06 | game | +1.70 |
| NCAAB / ML / 93-95 / 60-180 | 109 | 23/58 | 0.52 | 96.3 | +2.17 | 2.57 | +0.85 | game | +1.79 |
| NCAAB / Spread / 93-95 / 180+ | 84 | 21/69 | 14.86 | 96.4 | +1.95 | 2.05 | +0.95 | game | +1.59 |
| NCAAF / Total / 93-95 / 30-60 | 311 | 28/214 | 2.02 | 95.5 | +1.57 | 1.33 | +1.18 | date | +1.17 |
| NCAAF / ML / 85-89 / 60-180 | 119 | 13/61 | 0.53 | 88.2 | +1.27 | 4.22 | +0.30 | game | +0.48 |
| NFL / Rushing / 85-89 / 0-30 | 343 | 27/56 | 0.62 | 88.3 | +1.20 | 1.62 | +0.74 | date | +0.42 |

### Cheapest and dearest 4-way cells on holdout (n >= 30)

**Lowest ask-minus-mid (cheapest quotes)**

| Cell (sport / family / ask / minutes) | n | dates/games | Ask-mid c (median) | Wide>=5c | Hit % | Hit-ask c | SE c | t | Taker edge c |
|---|---|---|---|---|---|---|---|---|---|
| NFL / Spread / 85-89 / 0-30 | 94 | 6/28 | 0.51 (0.5) | 0.0% | 87.2 | +0.32 | 5.01 | +0.06 | -0.48 |
| NCAAB / ML / 85-89 / 0-30 | 39 | 13/39 | 0.51 (0.5) | 0.0% | 87.2 | +0.49 | 6.35 | +0.08 | -0.32 |
| NFL / Spread / 90-92 / 0-30 | 62 | 6/28 | 0.52 (0.5) | 0.0% | 95.2 | +4.13 | 3.51 | +1.17 | +3.56 |
| NFL / Spread / 93-95 / 0-30 | 53 | 5/28 | 0.53 (0.5) | 0.0% | 92.5 | -1.57 | 5.78 | -0.27 | -1.96 |
| NFL / Total / 90-92 / 0-30 | 43 | 6/28 | 0.53 (0.5) | 0.0% | 88.4 | -2.88 | 4.96 | -0.58 | -3.44 |
| NFL / Total / 85-89 / 0-30 | 54 | 6/28 | 0.54 (0.5) | 0.0% | 83.3 | -4.11 | 4.65 | -0.88 | -4.88 |
| NHL / Spread / 85-89 / 0-30 | 81 | 16/81 | 0.55 (0.5) | 0.0% | 88.9 | +1.99 | 3.53 | +0.56 | +1.19 |
| NHL / Total / 90-92 / 0-30 | 88 | 17/66 | 0.56 (0.5) | 0.0% | 88.6 | -2.36 | 3.24 | -0.73 | -2.94 |
| NHL / Total / 85-89 / 0-30 | 131 | 17/107 | 0.56 (0.5) | 0.0% | 85.5 | -1.63 | 3.25 | -0.50 | -2.41 |
| NFL / Total / 93-95 / 0-30 | 51 | 7/29 | 0.57 (0.5) | 0.0% | 92.2 | -2.06 | 3.75 | -0.55 | -2.44 |
| NHL / Total / 93-95 / 0-30 | 60 | 17/60 | 0.61 (0.5) | 0.0% | 90.0 | -3.57 | 3.92 | -0.91 | -3.99 |
| NBA / Spread / 93-95 / 30-60 | 37 | 9/26 | 0.65 (0.5) | 0.0% | 89.2 | -5.22 | 5.45 | -0.96 | -5.59 |

**Highest ask-minus-mid (widest quotes)**

| Cell (sport / family / ask / minutes) | n | dates/games | Ask-mid c (median) | Wide>=5c | Hit % | Hit-ask c | SE c | t | Taker edge c |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB / Total / 93-95 / 180+ | 116 | 5/68 | 4.62 (3.5) | 26.7% | 94.0 | -0.12 | 2.75 | -0.04 | -0.51 |
| NCAAB / Total / 90-92 / 180+ | 75 | 3/51 | 4.32 (3.5) | 25.3% | 92.0 | +0.92 | 2.97 | +0.31 | +0.35 |
| NCAAB / Spread / 90-92 / 180+ | 47 | 4/40 | 4.32 (3.0) | 10.6% | 83.0 | -8.02 | 5.29 | -1.52 | -8.59 |
| NCAAB / Total / 85-89 / 180+ | 112 | 3/72 | 4.09 (3.5) | 22.3% | 88.4 | +1.38 | 2.94 | +0.47 | +0.59 |
| NCAAB / Spread / 93-95 / 180+ | 72 | 4/53 | 3.61 (3.0) | 9.7% | 93.1 | -1.08 | 3.02 | -0.36 | -1.47 |
| NCAAB / Spread / 85-89 / 180+ | 87 | 6/59 | 2.64 (2.5) | 2.3% | 88.5 | +1.36 | 3.40 | +0.40 | +0.57 |
| NCAAB / Total / 93-95 / 0-30 | 1018 | 17/556 | 1.43 (1.0) | 1.2% | 92.8 | -1.00 | 0.94 | -1.06 | -1.40 |
| NCAAB / Total / 85-89 / 0-30 | 1236 | 17/610 | 1.39 (1.0) | 1.9% | 86.4 | -0.75 | 1.10 | -0.68 | -1.53 |

**Highest hit-minus-ask (least negative / most positive edge)**

| Cell (sport / family / ask / minutes) | n | dates/games | Ask-mid c | Hit % | Hit-ask c | SE c | t | SE basis | Taker edge c |
|---|---|---|---|---|---|---|---|---|---|
| NFL / Spread / 90-92 / 0-30 | 62 | 6/28 | 0.52 | 95.2 | +4.13 | 3.51 | +1.17 | game | +3.56 |
| NBA / 3PM / 85-89 / 0-30 | 727 | 17/109 | 1.09 | 90.2 | +3.19 | 1.59 | +2.00 | date | +2.40 |
| NHL / Spread / 85-89 / 0-30 | 81 | 16/81 | 0.55 | 88.9 | +1.99 | 3.53 | +0.56 | game | +1.19 |
| NBA / Spread / 90-92 / 60-180 | 43 | 5/24 | 0.88 | 93.0 | +1.93 | 3.72 | +0.52 | game | +1.36 |
| NBA / Spread / 93-95 / 180+ | 53 | 10/35 | 0.72 | 96.2 | +1.70 | 2.70 | +0.63 | game | +1.34 |
| NCAAB / Total / 85-89 / 180+ | 112 | 3/72 | 4.09 | 88.4 | +1.38 | 2.94 | +0.47 | game | +0.59 |
| NCAAB / Spread / 85-89 / 180+ | 87 | 6/59 | 2.64 | 88.5 | +1.36 | 3.40 | +0.40 | game | +0.57 |
| NBA / Spread / 93-95 / 60-180 | 90 | 9/54 | 0.88 | 95.6 | +1.27 | 2.33 | +0.54 | date | +0.89 |
| NCAAB / Total / 90-92 / 180+ | 75 | 3/51 | 4.32 | 92.0 | +0.92 | 2.97 | +0.31 | game | +0.35 |
| NBA / Total / 90-92 / 0-30 | 309 | 18/114 | 0.78 | 91.9 | +0.88 | 1.88 | +0.47 | date | +0.31 |
| NBA / Total / 85-89 / 0-30 | 424 | 18/116 | 0.79 | 87.7 | +0.62 | 2.29 | +0.27 | date | -0.16 |
| NBA / REB / 90-92 / 0-30 | 567 | 17/108 | 1.27 | 91.5 | +0.62 | 1.18 | +0.52 | game | +0.04 |

**Cost-map takeaways.**

- Avoid wide quotes first. Wide rows (ask-minus-mid >= 5c) are 6.11% of all rows and 9.25% of train, and they lift the average ask overpay from 1.08c to 1.69c. They also have worse hit rates: in train/test the wide NCAAB/NCAAF Spread and Total rows have hit-minus-ask of about -6c to -10c. Excluding them, the average ask-minus-mid is 0.78c train, 1.14c test, 1.05c holdout.
- Sport/family: tightest are NFL, NHL, and NBA; ML, Passing, Rushing, and Receiving. NCAAB and NCAAF Spread/Total have high mean ask-minus-mid in train/test because of wide quotes, not because of all rows. In holdout, Spread 1.00c and Total 1.32c are close to the player props (1.04-1.27c).
- Ask band: no stable monotonic ordering. Holdout is tightest at 85-89c (1.10c) versus 93-95c (1.26c); test is widest at 93-95c (2.51c); train is widest at 90-92c (2.60c). Higher ask bands have higher hit rates (e.g., holdout 93-95c hit 92.0%) but hit-minus-ask stays negative in every marginal band (-0.15c to -2.71c).
- Minutes before start: 0-30 and 30-60 usually have the lowest ask-minus-mid (about 0.5-1.4c in test/holdout), while 180+ is wider (5.30c test, 2.88c holdout, 25.7c train with only n=31). But 0-30 still has negative hit-minus-ask: -0.16c test, -0.96c holdout (t=-2.38); train 0-30 is +0.91c (t=0.48), inflated by the NCAAB ML all-hit cell.
- Holdout-only positive cells exist (for example NBA 3PM 85-89 0-30: +3.19c, t=2.00; NFL Spread 90-92 0-30: +4.13c, t=1.17), but train has zero NBA rows and zero NFL Spread rows. They cannot be selected on train and would be post-hoc holdout mining.

## 5. Counterargument first: thin cells and coverage discontinuity

**Coverage prevents most out-of-sample cell validation.** Under the primary support rule (n>=30, dates>=5, games>=5), the number of eligible cells and the number present in all three splits is:

| Cell family | Train eligible | Test eligible | Holdout eligible | In all 3 splits |
|---|---|---|---|---|
| 4-way: sport x family x ask band x minutes | 16 | 74 | 48 | 0 |
| 3-way: sport x family x ask band | 14 | 38 | 38 | 4 |
| 3-way: sport x family x minutes | 11 | 34 | 24 | 0 |
| 3-way: sport x ask band x minutes | 12 | 39 | 22 | 0 |
| 3-way: family x ask band x minutes | 12 | 44 | 38 | 6 |
| 2-way: sport x family | 6 | 13 | 14 | 3 |
| 2-way: sport x ask band | 6 | 15 | 12 | 3 |
| 2-way: sport x minutes | 5 | 14 | 9 | 1 |
| 2-way: family x ask band | 9 | 18 | 22 | 7 |
| 2-way: family x minutes | 7 | 16 | 14 | 4 |
| 2-way: ask band x minutes | 9 | 12 | 12 | 9 |
| 1-way: sport | 2 | 5 | 4 | 1 |
| 1-way: stat_family | 3 | 6 | 8 | 3 |
| 1-way: ask band | 3 | 3 | 3 | 3 |
| 1-way: minutes | 4 | 4 | 4 | 4 |

There are **zero** 4-way cells with n>=30 in all three splits. There are zero 3-way cells with sport x family x minutes in all three splits. The train-eligible 4-way cells all have holdout n of 0-7 rows:

| Train-eligible 4-way cell | Train n | dates/games | Train hit-ask c | Train t | Test n | Holdout n |
|---|---|---|---|---|---|---|
| NCAAB / ML / 85-89 / 60-180 | 614 | 105/343 | -2.49 | -1.22 | 141 | 0 |
| NCAAB / ML / 93-95 / 60-180 | 402 | 90/237 | +0.52 | +0.31 | 109 | 0 |
| NCAAB / ML / 90-92 / 60-180 | 340 | 82/208 | +1.61 | +0.86 | 82 | 1 |
| NCAAB / ML / 85-89 / 30-60 | 133 | 53/74 | -6.44 | -1.34 | 14 | 0 |
| NCAAB / Spread / 85-89 / 60-180 | 106 | 36/106 | -2.89 | -0.68 | 997 | 4 |
| NCAAB / ML / 93-95 / 30-60 | 87 | 42/54 | +0.38 | +0.13 | 35 | 0 |
| NCAAB / ML / 90-92 / 30-60 | 76 | 39/47 | +2.34 | +0.67 | 18 | 0 |
| NCAAF / Total / 90-92 / 60-180 | 64 | 10/64 | +4.28 | +1.61 | 714 | 0 |
| NCAAF / Spread / 90-92 / 60-180 | 57 | 9/57 | +0.19 | +0.04 | 1,031 | 0 |
| NCAAF / Total / 85-89 / 60-180 | 55 | 10/55 | +1.85 | +0.44 | 1,277 | 0 |
| NCAAB / Total / 85-89 / 60-180 | 52 | 32/52 | -9.13 | -1.55 | 1,645 | 7 |
| NCAAB / Spread / 90-92 / 60-180 | 44 | 22/44 | -8.86 | -1.28 | 560 | 1 |
| NCAAF / Spread / 85-89 / 60-180 | 44 | 8/43 | -0.68 | -0.10 | 1,595 | 0 |
| NCAAF / ML / 93-95 / 60-180 | 39 | 10/39 | +3.38 | +1.18 | 60 | 0 |
| NCAAF / Spread / 93-95 / 60-180 | 37 | 10/37 | +1.14 | +0.30 | 991 | 0 |
| NCAAF / ML / 85-89 / 60-180 | 35 | 7/35 | -1.51 | -0.24 | 119 | 0 |

The train split has no NBA or NHL rows and no NFL Spread/Total/ML rows; the holdout has no NCAAF rows and no NFL Passing/Receiving/Rushing rows. Only NCAAB ML/Spread/Total overlaps across all three splits at the sport x family level. A train-selected rule in NCAAF cannot be checked on holdout because holdout has zero NCAAF rows.

**Sign flips are not train rules.** Seven cell-family combinations with support in both train and holdout have a positive holdout taker edge while their train taker edge is negative: NCAAB / ML / 85-89 (3-way, train -3.57c, holdout +0.49c), Spread / 85-89 / 60-180 (train -3.04c, holdout +1.25c), Spread / 90-92 / 60-180 (train -4.33c, holdout +1.98c), Spread / 93-95 / 60-180 (train -6.40c, holdout +1.32c), ML / 85-89 (train -3.43c, holdout +2.29c), Spread / 60-180 (train -4.08c, holdout +1.43c), and Total / 30-60 (train -7.40c, holdout +0.35c). None was positive on train, so a train-only rule would not select them; the sign flips are consistent with the split's coverage shift.

**All-hit cells make the plug-in t-stat look huge when there is no observed loss.** In train, NCAAB ML 85-89 0-30 is 20/20 hits (11 games, 8 dates) and NCAAB ML 0-30 is 45/45 hits (23 games, 14 dates). Because ask is capped at 95c, `hit - ask` is mechanically positive (at least +5c) whenever every outcome hits. The CR1 SE only sees the small ask variation, so t is 32.7 and 15.4. It does not measure the unobserved downside risk. Wilson 95% intervals show the issue:

| Cell / unit | Hits | Hit rate | Wilson 95% CI | Ask c | Lower bound - ask c |
|---|---|---|---|---|---|
| NCAAB ML 85-89 0-30 train rows | 20/20 | 100.0% | [83.9%, 100.0%] | 87.40 | -3.51 |
| NCAAB ML 85-89 0-30 train games | 11/11 | 100.0% | [74.1%, 100.0%] | 87.40 | -13.28 |
| NCAAB ML 0-30 train rows | 45/45 | 100.0% | [92.1%, 100.0%] | 90.22 | +1.91 |
| NCAAB ML 0-30 train games | 23/23 | 100.0% | [85.7%, 100.0%] | 90.22 | -4.53 |
| NCAAB ML 85-89 0-30 test rows | 2/2 | 100.0% | [34.2%, 100.0%] | 85.50 | -51.26 |
| NCAAB ML 85-89 0-30 holdout rows | 34/39 | 87.2% | [73.3%, 94.4%] | 86.69 | -13.40 |

For the 20/20 train cell, the Wilson lower bound (83.9%) is below the mean ask (87.4%), so train does not establish a true hit probability above the ask. With 11 effective games (paired favorite exposures), the lower bound is 74.1%, 13.3c below the ask. A zero-loss thin cell is not evidence of an edge; it is missing the loss tail. The same artifact appears in holdout: NFL 180+ is 38/38 hits over 3 dates and 4 games (+9.45c), excluded by the support floor.

**Multiple testing.** The ledger in Section 6 counts 33 cell-selection groups x 3 fee definitions = 99 rule variants, covering 861 cell-level fee tests. Under a null with a positive tail of about 2.3% for t>=2, about 2.3 false-positive variants and 19.6 false-positive cell tests are expected by chance. The scan's train-positive results are all the same NCAAB ML 0-30 cluster, not independent discoveries. The Bonferroni critical z is about 3.48 across variants and 4.02 across cell tests.

**Thin near-miss.** The only train-positive 4-way cell at a relaxed n>=20 threshold is NCAAB ML 85-89 0-30. It is positive on test (n=2, 1 game, t=n/a) and holdout (+0.49c, t=0.08), but holdout is not significant; after the taker fee holdout is -0.32c. It is one of many scanned variants and is not a NOMINATE.

## 6. Rule scan and ledger

Definitions: a **cell test** is one cell in one fee definition. A **variant** is one cell-selection group (family / threshold / filter) x one fee definition. `both pos raw` means train t>=2 positive and point estimate > 0 in both test and holdout, with no support floor. `both pos support` also requires the test and holdout cells to meet the same support rule as train. `both sig` requires positive and t>=2 in both test and holdout. Counts are shown as `pre-fee / taker / maker-stress`.

### 6.1 Primary scan (train support: n>=30, dates>=5, games>=5; all rows)

| Cell family | Train cells (nonempty) | Train eligible | Train + t>=2 | Both pos raw | Both pos support | Both sig | Survivors |
|---|---|---|---|---|---|---|---|
| 4-way: sport x family x ask band x minutes | 69 | 16 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: sport x family x ask band | 27 | 14 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: sport x family x minutes | 27 | 11 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: sport x ask band x minutes | 31 | 12 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: family x ask band x minutes | 44 | 12 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: sport x family | 9 | 6 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: sport x ask band | 9 | 6 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: sport x minutes | 11 | 5 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: family x ask band | 18 | 9 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: family x minutes | 17 | 7 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: ask band x minutes | 12 | 9 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: sport | 3 | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: stat_family | 6 | 3 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: ask band | 3 | 3 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: minutes | 4 | 4 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

### 6.2 4-way threshold sensitivity (train support n>=nmin, dates>=5, games>=5)

| Support rule | Train cells (nonempty) | Train eligible | Train + t>=2 | Both pos raw | Both pos support | Both sig | Survivors |
|---|---|---|---|---|---|---|---|
| n>=10 | 69 | 29 | 3 / 3 / 3 | 1 / 0 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| n>=20 | 69 | 21 | 1 / 1 / 1 | 1 / 0 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| n>=30 (reference; also in 6.1) | 69 | 16 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| n>=50 | 69 | 11 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

### 6.3 Wide-quote exclusion sensitivity (drop ask-minus-mid >= 5c; primary support)

| Cell family | Train cells (nonempty) | Train eligible | Train + t>=2 | Both pos raw | Both pos support | Survivors |
|---|---|---|---|---|---|---|
| 4-way: sport x family x ask band x minutes | 64 | 13 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: sport x family x ask band | 26 | 12 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: sport x family x minutes | 25 | 9 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: sport x ask band x minutes | 28 | 11 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 3-way: family x ask band x minutes | 43 | 11 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: sport x family | 9 | 5 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: sport x ask band | 9 | 6 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: sport x minutes | 11 | 5 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: family x ask band | 18 | 8 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: family x minutes | 17 | 7 | 1 / 1 / 1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 2-way: ask band x minutes | 12 | 9 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: sport | 3 | 2 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: stat_family | 6 | 3 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: ask band | 3 | 3 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| 1-way: minutes | 4 | 3 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

### 6.4 Ledger totals

| Ledger item | Count |
|---|---|
| Cell-selection groups (primary 15 + threshold extra 3 + wide-excl 15) | 33 |
| Fee definitions per group (pre-fee / taker / maker-stress) | 3 |
| Rule variants (groups x fee definitions) | 99 |
| Train eligible cell-family combinations (sum over groups) | 287 |
| Cell-level fee tests (eligible cells x 3 fees, sum over groups) | 861 |
| Train positive t>=2 cell tests (pre / taker / maker-stress) | 10 / 10 / 10 |
| Both test & holdout > 0, raw (pre / taker / maker-stress) | 2 / 0 / 2 |
| Both > 0 with support (pre / taker / maker-stress) | 0 / 0 / 0 |
| Both > 0 and t>=2 (pre / taker / maker-stress) | 0 / 0 / 0 |
| Survivors (pre / taker / maker-stress) | 0 / 0 / 0 |

Counts are cell-selection tests across groups; the same cell can appear under both n>=10 and n>=20. Section 6.5 lists each unique train-positive cell once.

### 6.5 All unique train-positive cells across every scan

| Family | Cell | Train n/dates/games | Train hit | Train hit-ask c (t) | Test n | Test hit-ask c (t) | Holdout n | Holdout hit-ask c (t) | Holdout taker edge c | Result |
|---|---|---|---|---|---|---|---|---|---|---|
| 3-way: sport x family x minutes | NCAAB / ML / 0-30 | 45/14/23 | 100.0% | +9.78 (15.4) | 4 | +12.25 (5.4) | 84 | -2.92 (-0.7) | -3.55 | FAIL: holdout <=0 |
| 2-way: sport x minutes | NCAAB / 0-30 | 49/15/26 | 98.0% | +7.80 (3.7) | 122 | -7.78 (-1.1) | 5264 | -1.31 (-2.2) | -1.91 | FAIL: holdout <=0 |
| 2-way: family x minutes | ML / 0-30 | 49/16/27 | 100.0% | +9.65 (16.2) | 10 | +10.00 (7.0) | 91 | -1.85 (-0.5) | -2.48 | FAIL: holdout <=0 |
| 4-way | NCAAB / ML / 90-92 / 0-30 | 13/6/7 | 100.0% | +9.08 (46.6) | 2 | +10.00 (n/a) | 22 | -9.23 (-1.0) | -9.80 | FAIL: holdout <=0 |
| 4-way | NCAAB / ML / 85-89 / 0-30 | 20/8/11 | 100.0% | +12.60 (32.7) | 2 | +14.50 (n/a) | 39 | +0.49 (0.1) | -0.32 | FAIL: test n<10 |
| 4-way | NCAAB / ML / 93-95 / 0-30 | 12/5/6 | 100.0% | +5.83 (20.9) | 0 | n/a | 23 | -2.65 (-0.4) | -3.05 | FAIL: holdout <=0 |

No cell survives. The NCAAB ML 0-30 cluster fails holdout for the 2-way/3-way aggregates. The 4-way 85-89 band is the only positive-on-both point estimate, but test has 2 legs from 1 game and holdout t is 0.08; it also turns negative after the taker fee (-0.32c).

## 7. Verdict: KILL

**These dates were used before. Results can only KILL or NOMINATE for a forward paper test. Verdict: KILL.**

1. No train-selected cell has hit-minus-ask > 0 at t >= 2 that holds with adequate support on both test and holdout. The only train t>=2 positives are the NCAAB ML 0-30 cluster, an all-hit thin-cell artifact; the 2-way and 3-way aggregates go negative on holdout, and the 4-way 85-89 band has test n=2 and holdout t=0.08.
2. The fixed split's coverage changes too much for cell-level validation: zero 4-way cells have n>=30 in all three splits, train has no NBA/NHL, and holdout has no NCAAF and no NFL player props. Only NCAAB sport x family cells overlap across all three splits.
3. The cost map answer to 'where is the overpay smallest' is descriptive only: tight quotes are about 0.5-1.0c ask-minus-mid, versus 3-20c on wide NCAAB/NCAAF Spread/Total and 180+ rows. The overall 1.69c average is inflated by the 6.1% wide-quote tail. Outcomes match the mid (hit-mid +0.08c overall), so the ask overpay is a cost, not a signal. No train-selected cell has a positive taker edge on holdout with support; seven train-and-holdout-supported cells flip from negative train edge to positive holdout edge.
4. What would change the verdict: forward data with overlapping sport/family/hour coverage across train and holdout, and a pre-registered rule with enough games to observe losses. The only thin cell worth watching forward is NCAAB ML 85-89 0-30, but it is not a NOMINATE from this split.

Research only. No orders, RFQs, network calls, credential reads, database writes, live code edits, or git actions. Files: script `research/freebuff_runs/fbqx872_ask_minus_mid_cost_map.py`, compact results `research/freebuff_runs/fbqx872_work/fbqx872_results.json`, report `research/freebuff_runs/fbqx872_ask_minus_mid_cost_map_report.md`. No raw prediction CSV/parquet dumps were written.
