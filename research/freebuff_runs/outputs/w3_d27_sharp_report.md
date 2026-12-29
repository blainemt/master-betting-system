# W3-D27 Sharp-Consensus Discount Pockets vs Kalshi (Interim)

Research only. No bets, no live code/model changes, no git commit/push. Read-only derived inputs; no SQLite opened. All new files are under `research/freebuff_runs/` with prefix `w3_d27_sharp_`. Hard cutoff: ET slate_date <= 2026-12-26. Heavy join/evaluation is offloaded to Agent37 Tier 2.

Status: INTERIM (data audit + join design complete; full synchronized panel evaluation in progress on Agent37).

## Data audit (as of first pass)
- Inputs used from `research/runpod_gpu/batch19_build/data/`:
  - `kalshi_pregame_snapshots.parquet`: 3,028,906 rows, 68,103 unique tickers, 523 snapshot times (Dec 3-26, 2026), all `pregame=True`; series NBA/NCAAB/NFL/NHL game, spread, total and NBA/NHL player props.
  - `sharp_event_odds.parquet`: 5,442,994 rows; books include fanduel, draftkings, betrivers, williamhill_us, bovada, fanatics, betmgm, betonlineag, mybookieag, circasports, lowvig. **Pinnacle is absent from this file.** `close` quotes are at median 4.4 min before start; `open` quotes exist only for NBA/NFL/NHL props (Dec 15-26) and some alt lines.
  - `book_game_snapshots_dec.parquet`: 1,515,041 rows, game-level h2h/spreads/totals only, 548 snapshot times (~30-min grid at :05/:35), includes **pinnacle** (49,802 rows), **circasports** (47,400 rows), lowvig, betonlineag, and many retail books; spans Dec 1-26, 2026.
  - `results.jsonl` (forward_tracker) provides finalized yes/no results for 30,952 of 68,103 Kalshi tickers (props plus NCAAB game/spread/total); NBA/NFL/NHL game/spread/total are graded from `nba_games.parquet`, `nhl_games.parquet`, `nfl_games.parquet`; NBA/NHL props are graded from box-score parquets.
- `/workspace/master-betting/research/freebuff_runs/sharp_legs.parquet` **does not exist** in the project (searched research tree, excluding data/). Reported as a missing input.
- Kalshi ticker conventions confirmed: spread `TEAMn` = YES if TEAM wins by >= n; total `N` = YES if total points >= N; moneyline = team wins. Props `...-SUBJ-thr` = YES if stat >= thr (equivalent to over thr-0.5).
- Synchronization constraint: Kalshi snapshots are on a ~30-min pregame grid; sharp close quotes are at ~4.4 min pre-tip. `book_game_snapshots_dec` has intermediate snapshots (~10-30 min grid) so game-level legs can be tightly synchronized (|dt| <= 10 min) to Pinnacle/Circa/consensus. For props, strict no-lookahead matching to sharp close leaves only ~265 tickers with a Kalshi snapshot after sharp close; a separately labelled close-consensus check (Kalshi last pregame snapshot vs sharp close, time gap <= 30 min) will quantify the gap and is not treated as strict synchronized evidence.

## Predeclared variants (planned)
1. Panel G (game-level, tight sync to `book_game_snapshots_dec`, |dt| <= 10 min, both pregame): Pinnacle-priority sharp fair (Pinnacle, else Circa, else median book consensus) and all-book consensus. Entry = latest pregame Kalshi snapshot with a valid synchronized sharp quote. Thresholds sharp fair >= 0.85 and >= 0.90; discount d = sharp_fair - kalshi_ask in [0.03,0.06] split into 0.03-0.04, 0.04-0.05, 0.05-0.06. Taker fee exact `ceil(0.07*C*P*(1-P)*100)/100`.
2. Panel P-close (props + alt lines from `sharp_event_odds` close consensus): Kalshi last pregame snapshot matched within <= 30 min of sharp close; labelled non-strict (book close later than Kalshi snapshot). Thresholds/bands same.
3. Panel P-strict: sharp quote timestamp <= Kalshi snapshot timestamp and freshness <= 15 min (sharp open panels and the small sharp-close-after-snapshot subset).
4. Walk-forward split by ET date (train early dates, test later dates), game/date clustered t-stats, BH correction over all logged variants, CLV vs closing sharp consensus, realized fee-adjusted ROI, and 3/5/8/12-leg cross-game ticket simulation after empirical RFQ haircut.

All tested variants will be appended to `research/freebuff_runs/experiment_log.jsonl` under study `W3-D27-SHARP`.

## Interim finding
No actionable rule can be stated yet. Full join and out-of-sample evaluation are running; the final report will replace this interim text with exact thresholds/filters and ROI, or the precise missing-data reason.
