# In-game capture spec (for Data Guardian)

Paper / data only. **Do not modify the recorder**, `stall_watchdog`, the :8787 app, Codex forever2, mass_search, or Firecrawl loops. Do not place bets.

The recorder is a healthy pregame snapshotter. It should stay that way. In-game work needs a **companion** logger so we do not change recorder slots or fight it for Kalshi HTTP budget.

## Goal

Write a timestamped row whenever a target game is live:

- `fetched_at` (UTC, same clock as the pull)
- `event_id`, league, home, away, `start_utc`
- Game state: period, display clock, seconds remaining, home/away score, score diff, current total, possession if the source has it, team fouls in the period if available, any injury flag seen since tip
- Kalshi ladder: ML, all listed spread alts, all listed total alts (YES bid/ask/sizes, ticker, line, selection)

Sports: NBA, NFL, NCAAB first (NCAAB is currently uncaptured). NHL is optional.

Cadence: every **30–60 seconds** while `status` is in-game; one trailing snapshot at final. No pregame work (the recorder already does that).

## Where to write

Prefer `research/live_game/capture/YYYY-MM-DD.jsonl` or a Data Guardian–owned sqlite **other than** `snapshots.db` / `master.db`. Do not write into the recorder’s database from this logger.

## HTTP / collision rules

- Kalshi origin is `https://api.elections.kalshi.com`. Before each cycle, **read** `snapshots.db` `http_backoff` for that origin (query_only). If a block is active, skip the Kalshi half of the cycle; still capture ESPN/game state.
- Cap Kalshi requests conservatively (one markets page per live series per cycle is enough; do not walk the entire catalog).
- If the recorder starts failing with 429s after this logger is enabled, **stop the logger first**. The pregame freeze path is more important than this experiment.
- ESPN scoreboard / summary / gamecast: public endpoints already used in-repo. Do not scrape behind logins. Do not use the work (Freebuff) browser.

## Cheapest historical enlargements (higher leverage than a new poller for NBA)

1. Backfill ESPN summaries into `data/raw/nba_v2/summary/{event_id}.json` for the **95** 2026-27 games that already have after-start Kalshi game-line quotes in `master.quotes` but no summary. Those event_ids are the NBA `events` rows with after-start Kalshi SPREAD/TOTAL/ML quotes whose ids are absent from that directory (first misses include 401909936, 401909937, 401909287; last include 401910065–401910067). Re-running `clock_model.py` after a backfill is an updated **diagnostic**, not a frozen-rule win.
2. Backfill 2025-26 NBA summaries so training has a third recent season.
3. Restore NFL PBP from Drive (`data/raw/nfl_box/ARCHIVED_TO_DRIVE.md`) or fetch ESPN NFL summaries, then join to the 44 NFL events that already have after-start Kalshi game-line quotes.
4. Start NCAAB Kalshi snapshots (pregame and in-game) for KXNCAAMBGAME / KXNCAAMBSPREAD / KXNCAAMBTOTAL at minimum. There is no series in `master.quotes` today.

## What not to do

- Do not “upgrade” recorder slots to T+5m / live. That is a recorder change and is barred.
- Do not use `odds_hist.db` as if it were live Kalshi (it is stale book props through 2026-10-21).
- Do not treat `events.state` in `master.db` as a historical live tape (it is overwritten).
