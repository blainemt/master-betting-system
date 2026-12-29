# Live / in-game data inventory

**Date:** 2026-11-30, inspection window ~9:47–10:12 PM PT (America/Los_Angeles).  
**Author:** Live-Game Model kickoff. Paper only. Read-only against live databases. The recorder was not modified or restarted.  
**How counts were produced:** direct SQLite `mode=ro` queries and filesystem reads of the files named below. Counts are not copied from prior notes.

## Verdict (up front)

A proper clock-aware backtest needs two things at the same timestamp: a Kalshi price and a game state (score, time remaining, and ideally possessions / fouls / injuries). We have more of each than the Nov 29 live-clock notes assumed, but they only join cleanly on a **selected slice of NBA game lines**.

- Timestamped **Kalshi game-line prices after tip-off exist** in `data/master.db` table `quotes` (NBA / NFL / NHL). They are sparse: typically a handful of unique minutes per game, but with a full alt ladder at each snapshot.
- Contemporaneous **NBA play-by-play with a wall-clock on every play** exists in `data/raw/nba_v2/summary/*.json` for **82 of 177** NBA games that have after-start Kalshi game-line quotes. Date coverage is 2026-10-21 through 2026-11-22, with holes. **95 games are missing summaries**, including almost all games after Nov 22.
- **NFL:** after-start Kalshi game-line quotes exist (44 events). Local play-by-play is **not** on disk (`data/raw/nfl_box` is an archive stub). No historical join is possible until PBP is restored or recaptured.
- **NCAAB:** no in-game (and almost no continuous) Kalshi quotes in `master.quotes` or `snapshots.db`. A one-off open-market pull from tonight lives in `research/college_basketball/`. Pregame CBB models exist and have already failed promotion gates (see that inventory). There is **no** NCAAB live price+state series to backtest against.
- The live **recorder is pregame-first** (slots T-6h, T-2h, T-60m, T-15m, T-3m; unstarted games only). It is running and healthy. Do not touch it. Some post-tip Kalshi rows leak into `snapshots.db` / `master.quotes` anyway, but that is not a designed in-game capture and is not paired with a recorded game state.
- `data/odds_hist.db` is **stale** (last data 2026-10-21, file mtime 2026-10-28 9:01 AM PT) and holds The Odds API **book prop** history, not live Kalshi prices.

**A full in-game backtest (dense clock + prices + fouls/possessions/mid-game injuries, all three sports) is not possible from what is already captured.** A limited NBA game-line diagnostic **is** possible; it was run this kickoff and is reported in `NOTES_2026-11-30.md`. It found **no** out-of-sample edge versus Kalshi. That diagnostic is not a promotion test.

## 1. What the recorder is doing

Path: `/workspace/master-betting/recorder/` (do-not-touch).

- Heartbeat at inspection: `/workspace/master-betting/data/ops/recorder.heartbeat.json` — `status=ok`, last success `2026-12-01T05:48:05Z` (**2026-11-30 9:48:05 PM PT**), expected interval 60s, pid 526584.
- Slot schedule in `recorder/schedule.py`: **T-6h, T-2h, T-60m, T-15m, T-3m**, all **before** `start_utc`. `recorder/run.py` filters to `start_utc > now`. `recorder/kalshi_alt_live.py` also selects only future games.
- Sports in `recorder/sources.py`: `nba`, `nfl`, `nhl` only. **No NCAAB.**
- Writes primarily to `/workspace/master-betting/data/snapshots.db` (31,072,077,824 bytes ≈ 31 GiB at 2026-11-30 9:48 PM PT, plus a ~328 MiB WAL that was active).

This is a live pregame snapshotter (Kalshi ladders, book lines, injuries, lineups, news), not a clock-synced in-game logger.

## 2. `data/snapshots.db` (recorder output, live)

Read-only schema and counts, queried 2026-11-30 ~9:50–10:00 PM PT.

| Table | Rows (exact count or max_id=count) | Time range (UTC) | Notes |
|---|---:|---|---|
| `kalshi_ladder_snapshot` | **4,765,051** | 2026-10-21T19:06:30Z – 2026-12-01T05:30:38Z | Timestamped Kalshi bid/ask/sizes by ticker. NBA 2,262,322; NFL 1,161,279; NHL 1,341,450. Series are props + SPREAD + TOTAL only (17 series; **no ML / KXNBAGAME** in this table). |
| `line_snapshot` | **4,665,573** | 2026-10-21T11:09:43Z – 2026-12-01T05:33:36Z | Book + Kalshi lines. NBA 2,951,776; NFL 591,869; NHL 1,121,928. Top Kalshi subset: NBA 1,179,468; NHL 389,529; NFL 251,539. |
| `event_snapshot` | 2,382 | 2026-10-21T11:09:41Z – **2026-11-30T13:19:57Z** | NBA 1,070, NFL 279, NHL 1,033. **Stale relative to other tables** (last row ~5:19 AM PT Nov 30). Pregame event identity, not a live score series. |
| `injury_snapshot` | 188,348 (max_id) | 2026-10-21T15:00:42Z – 2026-12-01T02:28:39Z | Pregame injury reports, not a mid-game injury clock. |
| `lineup_snapshot` | 65,767 (max_id) | 2026-10-21T17:00:34Z – 2026-12-01T02:28:49Z | |
| `goalie_snapshot` | 1,312 (max_id) | 2026-10-21T17:52:31Z – 2026-12-01T02:28:50Z | NHL only. |
| `kalshi_offer_capture` | 37,534 (max_id) | 2026-11-06T19:47:44Z – 2026-12-01T05:48:56Z | Offer-audit payloads. |
| `kalshi_offer_page` | 18,718 (max_id) | 2026-11-06T19:47:46Z – 2026-12-01T05:48:56Z | |
| `raw_blob` | 60,177 (max_id) | 2026-10-21T11:09:43Z – 2026-12-01T05:48:56Z | Raw HTTP bodies. |
| `snapshot_run` | 77,166 (max_id) | 2026-10-21T11:09:41Z – 2026-12-01T05:49:31Z | Run log; still writing during inspection. |
| `news_event` | 13,274 (max_id) | 2026-10-21T17:00:30Z – 2026-12-01T02:28:39Z | |
| `news_lag` | max_id 3,228,618 | (not fully ranged this pass) | |

**Ladder quality issues (verified):**

- **1,571,538** ladder rows have `event_id=''` and `start_utc` NULL (unmatched series pulls). One empty event_id string accounts for all of them.
- After-start ladder rows with a usable `start_utc` are **sparse**: NBA SPREAD 1,036 rows / **13 events**; NBA TOTAL 899 / 13; NFL SPREAD 52 / 2 (all in the first 5 minutes); NFL TOTAL 38 / 2; NHL SPREAD 98 / 10; NHL TOTAL 144 / 10. This table is **not** the best in-game price source.
- `line_snapshot` slot groups are dominated by the pregame slots (T-6h 594,498; T-2h 611,429; T-60m 562,532; T-15m 397,358; T-3m 205,657) plus `kalshi-refresh:*` and some `news:*` slots.

## 3. `data/master.db` (14 GiB, live) — best existing in-game Kalshi prices

File: `/workspace/master-betting/data/master.db` (14,669,152,256 bytes, actively updated during inspection).

- `quotes`: **11,975,812** rows, `fetched_at` 2026-10-21T03:24:29Z – 2026-12-01T05:50:00Z (**2026-10-20 8:24 PM PT – 2026-11-30 9:50 PM PT**).
- Kalshi subset: NBA **3,136,098**; NHL **2,015,399**; NFL **1,494,723**; MLB 1,036 (World Series window only).
- `pregame` flag: 11,886,999 pregame=1; **88,813** pregame=0.
- **No `ncaab` / `cbb` league** in `quotes`.
- `events`: **631** rows, current/recent slate with **final** scores and `state` values such as `post` or a listed tip time. This is **not** a historized live scoreboard. `updated_at` runs through 2026-12-01T05:49:57Z.

### After-start Kalshi game-line quotes (joined to `events.start_utc`)

Restricted to `book='Kalshi'`, markets SPREAD / TOTAL / ML, `fetched_at >= start_utc`, and (for the in-window counts) within a generous game-length cap (NBA/NHL 150 min, NFL 210 min). Almost all after-start quotes fall inside that window; only a few hundred are clearly post-game.

| League | Market | After-start quotes | Events | In-window quotes | Unique minutes / event (p50 / max) | Unique lines / event (p50) |
|---|---|---:|---:|---:|---|---|
| NBA | SPREAD | 22,729 | 177 | 22,360 | 3 / 6 | 59 |
| NBA | TOTAL | 21,396 | 177 | 21,001 | 3 / 5 | 56 |
| NBA | ML | 842 | 172 | 826 | 2 / 6 | 2 |
| NFL | SPREAD | 5,699 | 44 | 5,671 | 4 / 6 | 50 |
| NFL | TOTAL | 4,162 | 44 | 4,150 | 4 / 7 | 37 |
| NFL | ML | 257 | 41 | 255 | 3 / 7 | 2 |
| NHL | SPREAD | 4,486 | 166 | 4,294 | 3 / 7 | 12 |
| NHL | TOTAL | 5,639 | 166 | 5,467 | 3 / 7 | 16 |
| NHL | ML | 849 | 154 | 806 | 3 / 7 | 2 |

Prices are timestamped. Each snapshot usually carries the **alt ladder**, not a single main line. Cadence is a few snapshots per game, not a 30-second clock. There is **no game state stored on the quote row**.

`quotes.price` is mixed (sometimes a 0–1 YES probability, sometimes American odds); `quotes.ask` is usually the YES probability when present. Normalization used in the paper log is documented in `clock_model.py:yes_ask`.

## 4. `data/odds_hist.db` — stale, not Kalshi, not in-game

Path: `/workspace/master-betting/data/odds_hist.db` (228,458,496 bytes). **mtime 2026-10-28 9:01:14 AM PT.** Not written since.

| Table | Rows | Range |
|---|---:|---|
| `prop_lines` | 689,912 | `snapshot_ts` 2023-09-08T00:10:41Z – 2026-10-21T01:00:36Z |
| `events` | 7,275 | `commence_time` 2023-09-08T00:20:00Z – 2026-10-21T02:40:00Z |
| `ledger` | 4,120 | 2026-10-21 only |
| `runs` | 20 | — |

This is The Odds API book **prop** history used by `odds_hist/`. It is not a live Kalshi recorder and it does not extend into the current in-game window.

## 5. Other price / line stores

- `/workspace/master-betting/data/game_lines.db` (48,893,952 bytes, mtime 2026-11-30 3:48:41 PM PT): historical **open/close** game lines, 48,128 `game_lines` rows, game dates 1999-09-12 – 2026-12-01. Not intra-game.
- `/workspace/master-betting/data/pm.db` (2,857,406,464 bytes, mtime 2026-10-28 9:02:42 AM PT): one-shot prediction-market dump. `pm_prices` 1,395,392 rows, venue=`kalshi` only; `ts` unix 1744657200–1792609200 (~2025-04-14 to ~2026-10-21). `pm_markets` fetched_at is only 2026-10-21. `pm_alt_markets` / `pm_alt_prices` are **empty**. Not a live in-game feed and not current.
- `/workspace/master-betting/data/early_season_spreads.sqlite`: pregame early-vs-close observations, 3,774 rows, captured 2026-10-22 – 2026-12-01. Not in-game.
- `/workspace/master-betting/data/real_kalshi_combos.jsonl` (247,337 bytes, mtime 2026-11-30 8:11 PM PT): **placed combo tickets**, not a price tape.
- `/workspace/master-betting/data/live_snipe/`: snipe combo scans from late October–early November, not a game-state tape.

## 6. Game-state / PBP data

### NBA (usable for a join)

- `/workspace/master-betting/data/raw/nba_v2/summary/`: **2,630** ESPN summary JSON files. **Every file inspected in a full pass has wall-clock timestamps on plays** (`plays[].wallclock`, plus score, period, clock). `wallclockAvailable` is true on the files checked.
  - Date coverage: 2023-10 through 2025-04 (2023-24 and 2024-25) and 2026-10 (84) + 2026-11 (80) for 2026-27. **The 2025-26 season is missing** (no dates between 2025-04 and 2026-10).
  - Last summary write batch: mtime through **2026-11-23 12:12 AM PT**. Current-season summaries stop being complete after early/mid November.
  - Overlap with the 177 NBA events that have after-start Kalshi game lines: **82 games** (2026-10-21T01:50Z – 2026-11-22T01:00Z). **95 games missing**, first miss 2026-11-06, and nearly all of Nov 24–Dec 1.
- `/workspace/master-betting/data/raw/nba_v2/box/`: 2,686 final boxes (same ID range as summaries, also stale after ~Nov 23).
- `/workspace/master-betting/data/raw/nba_box/`: 148 final player boxes, mtime 2026-11-23 – 2026-11-30, **no PBP / no clock**.
- `/workspace/master-betting/data/raw/nba_v2/scoreboard/`: 584 daily ESPN scoreboard files (2023-10-24 – 2026-12-01). One file per date, typically a late or end-of-day snapshot, **not** a per-minute tape.
- `scoreboard_updates/` (34 files) and `updates/` (35 entries): not a dense live tape.

Fouls appear as PBP event types and can be counted in-period from summaries. Possession count is not a first-class field; it can be approximated from play types. Mid-game injuries are **not** historized against quote timestamps.

### NFL / NHL / NCAAB game state

- `data/raw/nfl_box/` and `data/raw/nhl_pbp/` contain only `ARCHIVED_TO_DRIVE.md`. Local NFL/NHL PBP is **not** on the box.
- `data/raw/games_v2/`: daily ESPN NFL scoreboards for 2026-11-23 – 2026-12-01 (end-of-day / daily, not PBP).
- `data/raw/nfl_v4/`: injuries, weather, scoreboard snapshots, replay feature pickles — not a joined in-game price+clock tape.
- `data/cbb/` and `research/cbb/`: pregame feature/game/OOS files and a failed promotion path. `data/cbb/kalshi/` is a burst of market JSON from **2026-11-04 8:25–8:39 AM PT**, not a continuous live capture. Tonight’s one-off open-market pull is in `research/college_basketball/` (`INVENTORY_2026-11-30.md`; prices as of 8:54 PM PT Nov 30).

## 7. Prior live-clock research (do not treat as current fact without this inventory)

- `research/model_continuous/live_clock_2026-11-29/`: n=0 scored snapshots. That audit looked at a compact archive **without** play wall-clocks and did not join `master.quotes` after-start game lines. Those two conclusions are **outdated** relative to the files on disk today: full summaries **do** have `plays[].wallclock`, and after-start Kalshi game-line quotes **do** exist in `master.quotes`.
- `research/model_continuous/live_clock_pmf_2026-11-29/`: player-prop remaining-minutes PMF diagnostic, 27 games / 16,420 rungs, **n_ask=0**. Clock beat a no-clock ignore baseline on calibration, but could not be compared to a live Kalshi ask. Not a promotion. Selected PBP sample.
- `SEGMENT_SCOREBOARD.md` still records that those historical live-clock snapshots had no timed Kalshi asks. That remains true of the **prop-PMF** path; it is **not** true of NBA/NFL/NHL **game-line** quotes in `master.quotes`.

## 8. What is missing (and the cheapest fix)

Coordinate with Data Guardian conceptually; do not modify the recorder, and do not start a second Kalshi poller that can 429 the recorder.

1. **Designed in-game capture** (all target sports): a **new companion logger**, separate from the recorder, that during live games only writes `(fetched_at, event_id, ESPN/game state, Kalshi ML/spread/total alt ladder)` every 30–60s to a new jsonl/sqlite under `research/live_game/capture/` (or a Data Guardian–owned path). Must honor `snapshots.db` `http_backoff` for `api.elections.kalshi.com` and stay off the recorder’s process. Details: `CAPTURE_SPEC.md`.
2. **Backfill 95 missing NBA ESPN summaries** for the after-start quote events listed in the kickoff notes (game IDs are in `events` ∩ quotes, not in `data/raw/nba_v2/summary`). This is the cheapest way to enlarge the historical NBA join. Also backfill **2025-26** summaries if we want a third training season (standing orders want 3–5 recent seasons; we currently have two).
3. **Restore or recapture NFL (and NHL if wanted) PBP** from Drive or ESPN summaries so the existing after-start NFL quotes can be joined.
4. **Start NCAAB Kalshi pregame + in-game snapshots.** Nothing in `master.quotes` / `snapshots.db` today. Series names are already documented in `research/college_basketball/INVENTORY_2026-11-30.md` (KXNCAAMBGAME / SPREAD / TOTAL, etc.).
5. Mid-game injuries, official possession counts, and a dense (sub-minute) price clock are not captured. Fouls can be derived from PBP once summaries exist.

## 9. What this kickoff already built

See `NOTES_2026-11-30.md`, `FROZEN_RULE_clock_emp_v1.md`, and `results/`. A baseline clock model was joined to 18,712 graded NBA in-game game-line quotes on 79 games and **lost to the Kalshi ask** on Brier and log loss (game-clustered 90% interval excludes zero on the pooled set). That is an exposed historical diagnostic, not a promotion. A frozen-rule forward paper log is preregistered for games starting after 2026-12-01T05:55:00Z (2026-11-30 9:55 PM PT).
