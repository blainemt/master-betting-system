# Quote-time log: model p next to the Kalshi ask, before tip (Blaine priority 1, Dec 2 2026)

Paper only. Read-only on everything except `log/` here. No orders, no auth, no live DB, no frozen script, no NBA predict / candidate-builder / `cal_prob` edits. Exp 131's frozen script is untouched.

## Run one snapshot (schedule this every 30 min, 08:00-20:30 PT, or hourly)
```
cd /workspace/master-betting && /usr/bin/timeout 10m python3 research/model_continuous/quote_time_log/snapshot_quote_log.py
```
- Runtime: 35 s measured on a light overnight slate (31 HTTP requests, 2,182 rows). A full NBA/NHL prop night is bigger; test-mode run on a full Dec 2 slate took about 55 s (about 6,500 markets fetched). Plan for 30-90 s, budget cap 220 requests, 0.25 s between requests.
- Idempotent: one file per 10-minute UTC bucket (`log/snap_YYYYMMDDTHHMMZ.parquet`); a rerun in the same bucket prints IDEMPOTENT and exits. `fcntl` lock (`log/.snapshot.lock`): an overlapping run prints LOCKED and exits 0. Files are written to a temp name then renamed; they are never edited. `log/manifest.jsonl` appends one line per file (sha256, counts, coverage, gaps).
- `--dry-run` builds and prints without writing. `--horizon-hours` (default 36) bounds how far ahead games are logged.

## What is logged (one row per (ticker, side), both sides, every snapshot; dedupe at scoring)
snapshot_ts_utc / snapshot_ts_pt, sport, series, market_type (moneyline, spread, total, prop_points/rebounds/assists/threes), event_ticker, game_key (`sport|event_ticker.split('-')[1]`), ticker, side, line, player, team, game_start_utc/pt, game_date_pt, start_source, minutes_to_tip, pregame (always True), yes_bid/yes_ask/no_bid/no_ask, bid/ask/mid of the row's side, ask_valid, sizes, volume, open_interest, model_p (clamped [.01,.99] via models.serve_cap.cap_served_p), model_p_raw, model_p_capped, saturated (raw >= .999 or <= .001), serve_missing_p05_p95 (raw <= .05 or >= .95, the serve_cap_missing rule), model_source/version/file, model_file_mtime_utc, model_generated_utc, model_obs_utc, model_age_min, main_line_rank (spread/total: rank of |yes mid - .5| inside the event at snapshot time; 1 = main line; moneyline = 1), proj_minutes and injury_status for NBA props, yes_p_unmodeled_reason.
Rows are refused (counted in `notes.refused`) if the start has passed by Kalshi occurrence-3h, by ESPN, or ESPN state is not `pre`. Start = min(Kalshi occurrence - 3h, ESPN start). On 48 ESPN-matched events the two agreed exactly.

## Where model p comes from (all read-only, already written)
| Sport / market | Source | Notes |
|---|---|---|
| NBA props (pts/reb/ast/3pt) | `data/predictions/nba_<date>.json` pmf, P(X >= ceil(floor_strike)) | join by ESPN game -> team -> normalized player name -> unique pmf; file mtime and `generated` logged |
| NHL points | `data/predictions/nhl_<date>.json` pmf | same join; Kalshi KXNHLPTS only |
| NCAAB ML/spread/total | latest frozen-model p per ticker from `research/cbb_track_2026-11-30/shadow/quotes.jsonl` (tail read) | model p is price-free; `model_age_min` is the age of the shadow run; already clipped to [.001,.999] by that script so raw cannot be recovered |
| NFL ML/spread/total | `game_model.probability` (frozen estimators, features_asof logged in model_generated_utc) | computed live at the snapshot, no file age |
| NBA/NHL ML/spread/total | `game_model.probability` (certified-only) | returns None today, so these rows are logged with model_p null; they fill in automatically if a bucket is certified |
`cal_prob` is NOT logged: it blends in the ask (NHL props 0.35 model + 0.65 ask), so it is not an independent model p.

## Scoring
```
python3 research/model_continuous/quote_time_log/score_quote_log.py --fetch-results
```
Pre-declared: per (ticker, side) take the snapshot with minutes_to_tip in [5, 240] closest to 30 (ties: later). Excluded and counted: no model p, saturated, invalid ask, model observed after the quote, void / scalar / unsettled. Brier and log loss for model vs ask (diff = model - ask, negative is better for the model), game-clustered percentile bootstrap (2,000 draws, seed 20261203, cluster = game_key), n / n_games / n_days, n_days < 14 flagged TOO SHORT, n_ask = 0 printed as NON-EVIDENCE. Tables: overall, per sport, per market type, sport x market, main-lines-only (moneyline plus rank-1 spread/total), reliability by ask bucket. Output in `score_out/`. Settlement comes from public `GET /markets?tickers=` (cached in `results_cache.jsonl`). Never claim BEATS-ASK or CERTIFIED from one slice.
`python3 -m pytest -q test_quote_log.py -p no:cacheprovider` runs synthetic plumbing tests (3 pass).

## First real snapshot (Dec 2 2026 10:18 PM PT, `first_snapshot_summary.txt`)
2,182 rows = 1,091 markets x 2 sides; NBA 384, NHL 360, NFL 90, NCAAB 1,348 rows. Markets with a model p: NCAAB 619 of 674 (91.8%: ML 44/48, spread 258/281, total 317/345), NFL 45 of 45, NBA game lines 0 of 192, NHL game lines 0 of 180; overall 664 of 1,091 (60.9%). Rows with both model p and a valid ask: 1,291 (NCAAB 1,201, NFL 90). No NBA/NHL prop markets were open for unstarted games at that hour (Kalshi lists them day-of), so the prop path was verified in test mode on finalized Dec 2 markets (NBA 96.7% join, NHL points 97.2%), not live.

## Gaps
- NBA and NHL moneyline/spread/total: no served model p (adapter returns None; uncertified). 
- NBA team totals (114 open pregame markets at the first snapshot), NHL assists/anytime goal (0 open then), protected NBA rebounds/threes, NHL shots on goal, NBA PRA, NFL props, MLB, other periods/halves: no served p or no Kalshi series found; only counted (`notes.gap_series_open_pregame_markets`), not logged.
- NCAAB: about 8% of markets have no p yet (not in the shadow forecast join, new or unmapped games).
- NBA and NHL props only exist once Kalshi opens them (day of game); the earliest snapshots of a day will not include them.

## Risks
1. Prediction files are overwritten in place; the log records generated/mtime, but a model p is only point-in-time if a snapshot runs while that file version is served. Snapshots missed during a window are lost for that window.
2. NCAAB p freshness depends on the hourly shadow routine (model_age_min logged).
3. Uses public ESPN scoreboard GETs (start times, game state) in addition to Kalshi GETs; if ESPN fails, start falls back to Kalshi occurrence - 3h and NBA/NHL/NFL model joins are skipped for those games (they show as gaps, not errors).
4. One snapshot per game window is not independent evidence; many legs per game are correlated, so only game-clustered CIs and n_days >= 14 count.
