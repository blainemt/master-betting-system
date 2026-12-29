# Close timestamps vs tip — 10 2026-27 NBA games

Read-only check of `data/game_lines.db`. Tip times come from the ESPN scoreboard cache (`data/raw/nba_v2/scoreboard`) and match `notes.start_utc` on all 324 games with an ESPN close field. The live ESPN scoreboard API confirmed tip times for 2026-10-21 and 2026-11-29. `source_updated_at` is always null, so the only close timestamp is `fetched_at`.

The **price-selected** row is the same rule used for the 0.59929 market log loss: `notes.espn_field=="close"`, latest `fetched_at`.

## Summary (324 games with an ESPN close field)

- Price-selected row near tip (≤30 min before tip): **1** / 324
- Price-selected row fetched after tip: **310** / 324
- Price-selected row fetched before tip (any lead time): **14** / 324
- Median minutes before tip for the price-selected row: **-2823.8** (negative = after tip; about 47.1 hours after tip)
- Games with *any* close-tagged row within 30 min before tip: **38** / 324
- Games with *any* pregame close-tagged row: **229** / 324

The latest-fetch rule often replaces an earlier pregame capture with a retrospective refetch, so the line used as "close" is usually not a near-tip snapshot even when one exists.

## Ten games, evenly spaced by date (times America/Los_Angeles)

| date | game | tip (PT) | price-row fetched (PT) | minutes before tip | near-tip (≤30 min)? | price-row status | any near-tip capture? | best pregame lead (min) |
|---|---|---|---|---:|---|---|---|---:|
| 2026-10-21 | Atlanta Hawks at Orlando Magic | 2026-10-21 04:00:00 PM PT | 2026-10-29 01:08:26 PM PT | -11348.4 | no | retrospective_close_timing_unverified | no | — |
| 2026-10-25 | Los Angeles Lakers at Utah Jazz | 2026-10-25 02:00:00 PM PT | 2026-10-29 01:08:30 PM PT | -5708.5 | no | retrospective_close_timing_unverified | no | — |
| 2026-10-30 | Houston Rockets at Dallas Mavericks | 2026-10-30 05:00:00 PM PT | 2026-10-31 04:03:56 PM PT | -1383.9 | no | retrospective_close_timing_unverified | no | 57.3 |
| 2026-11-04 | Dallas Mavericks at San Antonio Spurs | 2026-11-04 06:30:00 PM PT | 2026-11-06 04:05:26 PM PT | -2735.4 | no | retrospective_close_timing_unverified | no | 148.1 |
| 2026-11-09 | Denver Nuggets at Houston Rockets | 2026-11-09 05:30:00 PM PT | 2026-11-11 04:09:16 PM PT | -2799.3 | no | retrospective_close_timing_unverified | no | 82.3 |
| 2026-11-13 | Utah Jazz at Houston Rockets | 2026-11-13 05:30:00 PM PT | 2026-11-15 03:48:50 PM PT | -2778.8 | no | retrospective_close_timing_unverified | no | 75.3 |
| 2026-11-18 | Philadelphia 76ers at Orlando Magic | 2026-11-18 04:00:00 PM PT | 2026-11-20 03:45:35 PM PT | -2865.6 | no | retrospective_close_timing_unverified | yes | 6.5 |
| 2026-11-23 | Phoenix Suns at New Orleans Pelicans | 2026-11-23 05:00:00 PM PT | 2026-11-25 03:46:56 PM PT | -2806.9 | no | retrospective_close_timing_unverified | no | 68.8 |
| 2026-11-29 | Los Angeles Lakers at Memphis Grizzlies | 2026-11-29 01:00:00 PM PT | 2026-12-01 03:53:39 PM PT | -3053.7 | no | retrospective_close_timing_unverified | no | 193.9 |
| 2026-12-04 | San Antonio Spurs at Dallas Mavericks | 2026-12-04 06:30:00 PM PT | 2026-12-03 03:52:45 PM PT | 1597.2 | no | observed_pregame | no | 1597.2 |

Negative "minutes before tip" means the price-selected close was fetched after tip. The Nov 18 Philadelphia at Orlando game had a close-tagged capture 6.5 minutes before tip, but the price-selected row is a refetch about 47.8 hours after tip.
