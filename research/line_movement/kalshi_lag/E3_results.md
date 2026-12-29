# E3 - Does Kalshi lag sportsbooks after late scratches/news, and is the stale window tradeable after fee?
Written Dec 8 2026 (box clock, PT) by Line Movement Watcher. Read-only on snapshots.db (ro URI); caches rebuilt from it in `cache/` (rebuildable, not source). Nothing new captured, no paid API used.
Split fixed in PREREG.md before any numbers: **IS = t_post before 2026-12-01 00:00Z, OOS = from then through Dec 8.** All thresholds below were fixed before OOS was viewed; the 5pp row is a pre-registered sensitivity, not a tuned choice.

## Bottom line
- **Lag cannot be resolved at the minutes scale with current capture.** Kalshi per-ticker snapshots are ~6.6-21 min apart (median), books ~11-39 min. The bracket on each lag measurement is a median of 40-71 min wide, larger than any plausible lag. Among book moves where Kalshi's mid caught up (>=50% of the book's move, same direction), Kalshi was already at or before the book snapshot in 59-88% of cases, so there is **no visible Kalshi lag** at this resolution; sub-15-minute lag is neither shown nor ruled out.
- **Stale-window edge is not tradeable after the Kalshi fee in this data.** Pinnacle-referenced mean net edge per contract (fair - Kalshi ask - fee): IS -1.1c (n=224), OOS -1.6c (n=48); clustered bootstrap 95% CIs are entirely below zero (IS -1.44c to -0.75c, OOS -2.46c to -0.95c). Even the optimistic "stale quote" variant is negative. Gross edge averaged +0.9c IS / +0.4c OOS vs a ~2.0c average fee. The non-move control sits at about -3.5c net, so moves recover ~2.4c vs control (IS) but not enough to clear fees.
- **Late-scratch ground truth is nearly absent**: 1 `starter_scratched` event and 3 NHL `goalie_confirmed` events exist in `news_event`. No scratch-specific lag number is possible (n=1). ESPN-injury 'out' events are usable only descriptively (below).
- Edge = expected value vs book no-vig fair, **not realized P&L** (no outcomes used). Selecting positive-net cases from this sheet would be winner's-curse on noisy fair values; it was not tested as a rule.

## 1. Capture inventory (step1_*.json; all from `data/snapshots.db`)
Tables: `kalshi_ladder_snapshot` (6,191,453 rows, 2026-10-21 19:06Z to 2026-12-08 23:01Z; **has yes/no bid, ask and top-of-book size** per ticker; markets: NBA points/rebounds/assists/threes/PRA + spread/total, NHL goals/points + spread/total, NFL pass/rush/rec yards, receptions + spread/total), `line_snapshot` (5,672,103 rows, Oct 21 to Dec 8; sources ESPN odds, Kalshi (game lines only: ML/spread/total, price only, no depth), Pinnacle, Bovada, FanDuel, DraftKings, Dabble, Underdog), `news_event` (15,951 rows), `news_lag` (4.16M rows), `injury_snapshot` (226,957), `lineup_snapshot` (82,633), `goalie_snapshot` (1,698).
Cadence from 30k-row (ladder) / 60k-row (line_snapshot) id windows, gaps between distinct fetch times per ticker/key:
| window (UTC start) | table | median gap | p10 | p90 | median snapshots per key in window |
|---|---|---|---|---|---|
| Nov 7 02:08 | ladder | 1,162 s (19.4 min) | 897 s | 2,163 s | 2 |
| Dec 2 02:31 | ladder | 396 s (6.6 min) | 301 s | 949 s | 6 |
| Dec 3 21:14 | ladder | 457 s (7.6 min) | 130 s | 1,529 s | 5 |
| Dec 7 17:58 | ladder | 1,289 s (21.5 min) | 286 s | 5,075 s | 9 |
| Nov 2 21:58 | books | 2,175 s (36 min) | 454 s | 4,603 s | 2 |
| Nov 11 14:52 | books | 1,508 s (25 min) | 88 s | 14,699 s | 1 |
| Dec 3 00:28 | books | 691 s (11.5 min) | 225 s | 2,173 s | 4 |
| Dec 6 20:03 | books | 2,358 s (39 min) | 227 s | 3,816 s | 2 |
Book rows are slot-driven (`T-6h`, `T-2h`, `T-60m`, `T-15m`, `T-3m`, plus `news:` and `kalshi-refresh:` sweeps); Kalshi rows come from `kalshi-refresh:` (every ~2-20 min) and `kalshi-priority:` slots. These are samples of windows, not a full-history census.
**Late scratch/news timestamps**: `news_event.first_seen_at` is the recorder's capture time, not source publication (docs/NEWS_LAG.md). 5,633 of 15,951 rows carry both event_id and player (NBA injury_status 2,875, lineup_confirmed 905, starter_scratched 1; NFL 1,647; NHL injury_status 202, goalie_confirmed 3). Other sources: `injury_snapshot` (ESPN injury membership), `lineup_snapshot` (RotoWire), `data/_guardian_injury_archive/` (not inspected).
`news_lag` already measures book reaction to news but Kalshi appears only for 28 NHL anytime-goal news events (1,227 rows, 92 'moved', prob_move empty) and is unusable for E3.

## 2. What is needed to measure lag (proposal only; nothing started)
- Resolution: <=60 s Kalshi and book quotes from ~T-3h through tip, with orderbook depth, plus a **true news timestamp** (publication time) rather than recorder first-seen. Needed lag resolution for a stale window to matter is on the order of 1-5 min, so ~1 min cadence gives a +/-1 min bracket vs +/-20-35 min today.
- Kalshi: public keyless market-data GETs (`/markets` by event/series with yes/no bid/ask + sizes); docs/pm_kalshi_rate_limits.md: authenticated Basic tier ~200 tokens/s, default request 10 tokens (~20 reads/s; unauthenticated quota not established). A 10-game NBA slate with ~7 series per game is ~70 calls per sweep, ~4 s at 20 reads/s, so 60 s cadence is feasible. Cost $0.
- Books: Pinnacle guest direct feed is free; docs/NEWS_LAG.md allows acceleration only T-90m..T-3m with >=60 s host spacing and robots check. The Odds API (single-event odds endpoint, credits = markets x regions per call, per docs/research/FREE_ODDS_SOURCES.md): 4 prop markets x 1 book-region = 4 credits per game-poll; 10 games x 1-min polls x 3 h = 7,200 credits/night (about 7% of the 100k/month plan), or ~1,200 credits for targeted +/-15 min windows around lineup release. Whether Pinnacle props are available via that API for the plan was not verified here.
- News: NBA official injury report updates (15-min cadence), RotoWire confirmed-lineup page, and timestamped beat-reporter posts via X so true publication time can be logged next to the quote tape.

## 3. Measured results (existing data)
Method (PREREG.md): reference-book sharp move = same book/event/player/market/x.5 line, consecutive coherent over+under pairs, |delta no-vig P(over)| >= 3pp (5pp sensitivity), interval <=60 min. Kalshi match = ladder ticker with the same event/player/market/line (yes = over). Kalshi 'caught up' = first snapshot (within 3 h after book t_post) whose yes-mid moved >=50% of the book's delta in the same direction vs the last Kalshi snapshot <= t_pre (age <=60 min). `lag_obs` = Kalshi snapshot time minus book t_post (negative = Kalshi had already moved by the time we saw the book move). Censored events (never caught within 3 h) are the remainder of n_ok. Per-event CSVs: `E3_events_thr3.csv`, `E3_events_thr5.csv`.
Sample sizes: book moves >=3pp = 13,677 total (Pinnacle 876, Bovada 12,801; FanDuel produced none after filters); matched to Kalshi ladder and ok: Pinnacle 224 IS / 48 OOS, Bovada 1,975 IS / 525 OOS.

### Lag (minutes), by reference book and sample
| thr_pp | ref_book | sample | n_matched | n_ok | caught_3h | frac_caught | lag_median_min | lag_mean_min | p10 | p25 | p75 | p90 | kalshi_first_frac | median_bracket_min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | Pinnacle | IS | 233 | 224 | 105 | 0.469 | -2.8 | 2.3 | -27.2 | -10.1 | 7.9 | 32.0 | 0.648 | 52.3 |
| 3 | Pinnacle | OOS | 51 | 48 | 18 | 0.375 | -6.2 | -6.7 | -24.5 | -13.8 | -3.9 | 4.3 | 0.833 | 40.2 |
| 3 | Bovada | IS | 2024 | 1975 | 705 | 0.357 | -0.9 | 4.7 | -15.8 | -5.8 | 14.3 | 36.0 | 0.59 | 55.4 |
| 3 | Bovada | OOS | 568 | 525 | 190 | 0.362 | -4.0 | -5.0 | -27.8 | -12.0 | 1.7 | 11.5 | 0.711 | 57.1 |
| 5 | Pinnacle | IS | 70 | 67 | 33 | 0.493 | -6.1 | -2.6 | -28.3 | -18.4 | -0.8 | 24.1 | 0.758 | 54.9 |
| 5 | Pinnacle | OOS | 16 | 16 | 11 | 0.688 | -6.0 | -4.6 | -28.0 | -13.7 | 0.5 | 10.6 | 0.727 | 47.5 |
| 5 | Bovada | IS | 636 | 627 | 262 | 0.418 | -1.2 | 1.5 | -16.1 | -7.3 | 6.5 | 27.7 | 0.695 | 63.1 |
| 5 | Bovada | OOS | 198 | 179 | 75 | 0.419 | -8.0 | -9.8 | -27.9 | -20.1 | -3.1 | 1.8 | 0.88 | 71.2 |

Reading: frac_caught is the share of ok events that caught up within 3 h (rest censored). Lag quantiles are over caught events only (selection: events where Kalshi never moved are excluded and are the majority, 31-64% depending on book/threshold), so they understate any lag in the non-catching cases. kalshi_first_frac = share of caught events whose Kalshi catch-up snapshot was at or before the book's t_post. The control (non-move) 'caught' column in the summary JSONs is not comparable because the threshold scales with a tiny delta.

### Stale-window edge after fee (per contract, C=1)
Fee = ceil(0.07*C*P*(1-P)*100)/100 per contract (models/lab/kalshi_alt.py:12-15; docs/PREDICTION_MARKETS.md:27, which notes the Kalshi PDF returned 429 so the formula is not independently validated; maker fees/series overrides unverified, strategy treated as taker). Edge = book post-move no-vig fair prob of the moved side minus Kalshi ask for that side minus fee. **net_a** = optimistic stale upper bound (last Kalshi quote at or before the book's t_post; may already have updated between that snapshot and the book move). **net_b** = first Kalshi quote after t_post (median 5-7 min later).
| thr_pp | ref_book | sample | n_ok | gross_a | fee_a | net_a | net_a_pos | net_a_gt2c | n_pos_size10 | size_med_a | net_b | net_b_pos | n_b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | Pinnacle | IS | 224 | 0.0089 | 0.02 | -0.0111 | 0.304 | 0.089 | 41 | 572.0 | -0.0193 | 0.23 | 183 |
| 3 | Pinnacle | OOS | 48 | 0.0039 | 0.02 | -0.0161 | 0.271 | 0.042 | 8 | 935.35 | -0.0207 | 0.217 | 46 |
| 3 | Bovada | IS | 1975 | 0.0049 | 0.02 | -0.015 | 0.304 | 0.123 | 387 | 510.93 | -0.0182 | 0.282 | 1470 |
| 3 | Bovada | OOS | 525 | 0.0072 | 0.02 | -0.0128 | 0.32 | 0.103 | 106 | 561.5699999999999 | -0.0165 | 0.263 | 422 |
| 5 | Pinnacle | IS | 67 | 0.0095 | 0.02 | -0.0105 | 0.403 | 0.134 | 15 | 340.96 | -0.0187 | 0.264 | 53 |
| 5 | Pinnacle | OOS | 16 | 0.005 | 0.02 | -0.015 | 0.375 | 0.062 | 4 | 50.01 | -0.0199 | 0.2 | 15 |
| 5 | Bovada | IS | 627 | 0.0128 | 0.02 | -0.0072 | 0.4 | 0.203 | 151 | 400.0 | -0.011 | 0.371 | 450 |
| 5 | Bovada | OOS | 179 | 0.0105 | 0.02 | -0.0095 | 0.363 | 0.151 | 45 | 564.0 | -0.0153 | 0.296 | 142 |

size_med_a = median top-of-book ask size in contracts (yes_ask_size/no_ask_size) for the traded side; n_pos_size10 = events with net_a>0 and ask size >= 10 contracts. So fill-able size usually existed (median several hundred contracts at the top of book), but the average trade is net negative.

Clustered (event x player) bootstrap, 95% CI of mean net edge, against the matched control through the identical pipeline:
| thr_pp | source | sample | variant | n_move | clusters | net_mean | ci_lo | ci_hi | n_ctl | ctl_net_mean |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | Pinnacle | IS | net_a | 224 | 192 | -0.0111 | -0.0144 | -0.0075 | 5381 | -0.035 |
| 3 | Pinnacle | IS | net_b | 183 | 163 | -0.0193 | -0.024 | -0.0153 | 4192 | -0.0358 |
| 3 | Pinnacle | OOS | net_a | 48 | 44 | -0.0161 | -0.0246 | -0.0095 | 1529 | -0.0345 |
| 3 | Pinnacle | OOS | net_b | 46 | 42 | -0.0207 | -0.0284 | -0.0137 | 1239 | -0.0338 |
| 3 | Bovada | IS | net_a | 1975 | 838 | -0.015 | -0.017 | -0.0131 | 7691 | -0.0451 |
| 3 | Bovada | IS | net_b | 1470 | 643 | -0.0182 | -0.0208 | -0.0158 | 6109 | -0.0481 |
| 3 | Bovada | OOS | net_a | 525 | 223 | -0.0128 | -0.0157 | -0.0096 | 2039 | -0.0388 |
| 3 | Bovada | OOS | net_b | 422 | 176 | -0.0165 | -0.0194 | -0.0137 | 1662 | -0.0395 |
| 5 | Pinnacle | IS | net_a | 67 | 60 | -0.0105 | -0.0189 | -0.0017 | 1657 | -0.0356 |
| 5 | Pinnacle | IS | net_b | 53 | 49 | -0.0187 | -0.0271 | -0.0101 | 1297 | -0.0358 |
| 5 | Pinnacle | OOS | net_a | 16 | 16 | -0.015 | -0.0252 | -0.0042 | 495 | -0.0343 |
| 5 | Pinnacle | OOS | net_b | 15 | 15 | -0.0199 | -0.0291 | -0.0109 | 408 | -0.0342 |
| 5 | Bovada | IS | net_a | 627 | 344 | -0.0072 | -0.0113 | -0.0031 | 2437 | -0.0452 |
| 5 | Bovada | IS | net_b | 450 | 252 | -0.011 | -0.0159 | -0.006 | 1949 | -0.0476 |
| 5 | Bovada | OOS | net_a | 179 | 94 | -0.0095 | -0.0151 | -0.0035 | 641 | -0.0399 |
| 5 | Bovada | OOS | net_b | 142 | 71 | -0.0153 | -0.0199 | -0.0106 | 525 | -0.0407 |


### News-linked vs not (E3_news_linked_moves.csv; news_event first_seen within 30 min before t_pre to t_post for the same event)
| source | sample | news_linked | n | caught_frac | net_a_mean | net_b_mean | net_a_pos | gross_a_mean |
|---|---|---|---|---|---|---|---|---|
| Bovada | IS | False | 790 | 0.353 | -0.0146 | -0.0187 | 0.291 | 0.0054 |
| Bovada | IS | True | 1185 | 0.359 | -0.0153 | -0.0179 | 0.312 | 0.0046 |
| Bovada | OOS | False | 214 | 0.29 | -0.0112 | -0.0167 | 0.332 | 0.0088 |
| Bovada | OOS | True | 311 | 0.412 | -0.0139 | -0.0164 | 0.312 | 0.0061 |
| Pinnacle | IS | False | 100 | 0.46 | -0.011 | -0.0189 | 0.34 | 0.009 |
| Pinnacle | IS | True | 124 | 0.476 | -0.0112 | -0.0196 | 0.274 | 0.0088 |
| Pinnacle | OOS | False | 20 | 0.2 | -0.0096 | -0.0112 | 0.3 | 0.0104 |
| Pinnacle | OOS | True | 28 | 0.5 | -0.0207 | -0.0273 | 0.25 | -0.0007 |

Pinnacle OOS news-linked n=28, not-linked n=20: no consistent difference; all net means negative.

### Players ruled 'out'/'doubtful' (ESPN report membership): did Kalshi adjust? (E3_out_players_adjustment.csv, E3_out_players_book_quotes.csv)
- 443 player-ticker observations (22 players; NBA 'out' 191 IS + 167 OOS rows, NBA 'doubtful' 36 + 39, NHL 'out' 10 IS) with yes-ask >= 0.15 before the news. In only **4 of 443** did the yes ask fall to <=50% of its pre-news level within the observed follow-up (median follow-up 12-309 min by group). Kalshi mostly kept quoting these players at unchanged prices.
- This is **not evidence of a tradeable stale Kalshi quote**: the 22 (event, player) 'out' pairs split as 5 where books had quotes before the news and none after (consistent with a pulled line), 14 where books kept quoting after the news (so the status flag was probably not a same-game scratch, or was stale), 3 with no book rows. Follow-up for the 5 pulled-line cases is short (2-25 min for several), and capture may simply end near tip. No box-score/outcome check and no check of Kalshi's DNP/void rule was done, so whether those players actually sat is unknown.

## 4. Limits and what is insufficient
- Cadence limit: lag bracket median 40-71 min (above); lags under ~20-35 min are unresolvable. This is the central reason no minute-scale lag number is reported as established.
- Scratch/true-news n: 1 starter_scratched, 3 goalie_confirmed; ESPN 'out' timestamps are recorder first-seen. No OOS result for scratches exists.
- Pinnacle OOS n is small (48 events at 3pp, 16 at 5pp); Bovada is a weaker reference than Pinnacle and has the large n. FanDuel produced no qualifying moves.
- Same-line moves only (line changes excluded), x.5 lines only, props with a Kalshi ladder only (Kalshi game-line quotes in `line_snapshot` have no depth and were not analysed).
- Edge uses book fair, not outcomes; positive-net subsets (20-40% of events) are expected under noise and were not validated.
- Overlapping events from the same player/market are clustered in the CIs but not fully independent across lines.

## Files
`PREREG.md`, `STATUS.md`, scripts `step1_*.py`, `step2*.py`, `step3a_extract.py`, `step3_lag.py <thr>`, `step4_summary.py`, `step5_news.py`, `step5b_out_players.py`, `step6_tables.py`, `_ro.py`, `_md.py`; data `E3_events_thr3.csv`, `E3_events_thr5.csv`, `E3_events_thr*_summary.json`, `E3_summary_table.csv`, `E3_net_edge_bootstrap.csv`, `E3_news_linked_moves.csv`, `E3_out_players_*.csv`, `step1_cadence.json`, `step1_coverage.json`. Reproduce: run step3a_extract.py (ladder, lines), then step3_lag.py 0.03 and 0.05, step4_summary.py, step5/5b, step6.
