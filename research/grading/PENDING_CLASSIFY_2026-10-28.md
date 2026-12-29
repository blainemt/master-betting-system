# Pending pick_log classification — 2026-10-28

Read-only snapshot at 2026-10-28T17:01:29.814184+00:00. Total pending rows: **8934**. Counts are logged observations, not unique bets. No grades, voids, or DB values changed. No network calls or paid API requests.

| League | Classification | Rows |
|---|---|---:|
| mlb | Future / not started | 131 |
| nba | Future / not started | 6351 |
| nfl | Future / not started | 145 |
| nfl | Previously classified NFL Oct 23 (excluded from new review) | 38 |
| nhl | Future / not started | 2269 |

## Evidence and disposition

Future means stored start is after the snapshot time and the local event is not completed. Local `pre` status alone does not establish future status: overdue events are separated for schedule/status refresh. No remaining row has confirmed DNP/canceled/void evidence in the reviewed event fields: **confirmed DNP/void = 0**. Missing player statistics or flags alone do not establish DNP. Truly stuck newly reviewed final rows: **0**.

The 38 NFL October 23 rows retain the existing classification in [NFL_PENDING_2026-10-23.md](NFL_PENDING_2026-10-23.md); they were counted only, not re-investigated. That audit separates missing box stats, wrong market semantics, and awaiting original source rules. See [MLB_PENDING_2026-10-29.md](MLB_PENDING_2026-10-29.md) for the existing scheduled postseason evidence; current counts include later sightings.

## Event-level scope

| League | Event | Stored start UTC | State / completed | Classification | Rows |
|---|---|---|---|---|---:|
| mlb | 401908046 | 2026-10-29T00:00:00+00:00 | pre / 0 | Future / not started | 131 |
| nba | 401909881 | 2026-10-28T23:00:00+00:00 | pre / 0 | Future / not started | 333 |
| nba | 401909882 | 2026-10-28T23:00:00+00:00 | pre / 0 | Future / not started | 324 |
| nba | 401909883 | 2026-10-28T23:00:00+00:00 | pre / 0 | Future / not started | 255 |
| nba | 401909884 | 2026-10-28T23:00:00+00:00 | pre / 0 | Future / not started | 430 |
| nba | 401909885 | 2026-10-28T23:30:00+00:00 | pre / 0 | Future / not started | 256 |
| nba | 401909886 | 2026-10-29T00:00:00+00:00 | pre / 0 | Future / not started | 1232 |
| nba | 401909887 | 2026-10-29T00:00:00+00:00 | pre / 0 | Future / not started | 1022 |
| nba | 401909888 | 2026-10-29T00:00:00+00:00 | pre / 0 | Future / not started | 834 |
| nba | 401909889 | 2026-10-29T00:00:00+00:00 | pre / 0 | Future / not started | 270 |
| nba | 401909890 | 2026-10-29T01:00:00+00:00 | pre / 0 | Future / not started | 287 |
| nba | 401909891 | 2026-10-29T01:30:00+00:00 | pre / 0 | Future / not started | 400 |
| nba | 401909892 | 2026-10-29T02:30:00+00:00 | pre / 0 | Future / not started | 564 |
| nba | 401909893 | 2026-10-30T00:00:00+00:00 | pre / 0 | Future / not started | 48 |
| nba | 401909894 | 2026-10-30T00:00:00+00:00 | pre / 0 | Future / not started | 48 |
| nba | 401909895 | 2026-10-30T02:00:00+00:00 | pre / 0 | Future / not started | 48 |
| nfl | 401873010 | 2026-10-23T00:15:00+00:00 | post / 1 | Previously classified NFL Oct 23 (excluded from new review) | 38 |
| nfl | 401873023 | 2026-10-30T00:15:00+00:00 | pre / 0 | Future / not started | 145 |
| nhl | 401892596 | 2026-10-28T23:30:00+00:00 | pre / 0 | Future / not started | 153 |
| nhl | 401892597 | 2026-10-29T00:30:00+00:00 | pre / 0 | Future / not started | 215 |
| nhl | 401892598 | 2026-10-29T01:00:00+00:00 | pre / 0 | Future / not started | 152 |
| nhl | 401892599 | 2026-10-29T02:00:00+00:00 | pre / 0 | Future / not started | 165 |
| nhl | 401892600 | 2026-10-29T23:30:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892601 | 2026-10-29T23:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892602 | 2026-10-29T23:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892603 | 2026-10-29T23:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892604 | 2026-10-30T00:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892605 | 2026-10-30T00:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892606 | 2026-10-30T00:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892607 | 2026-10-30T00:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892608 | 2026-10-30T02:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892609 | 2026-10-30T02:00:00+00:00 | pre / 0 | Future / not started | 144 |
| nhl | 401892610 | 2026-10-30T02:00:00+00:00 | pre / 0 | Future / not started | 144 |

## Reproduce / next actions

Open `data/master.db` with SQLite URI `mode=ro`; select pending rows using `(result IS NULL OR lower(result) IN ('','pending'))`, left join events by event_id, and compare `coalesce(pick_log.start_utc, events.start_utc)` to the snapshot UTC time. A live recorder may add rows after this snapshot.

For overdue pre events, refresh or verify final status before settlement. For future events, wait until completion and stored final/boxscore evidence is available. For unresolved final props, obtain exact market definitions and explicit participation/zero-stat evidence; apply venue rules before any void. Do not mass-void.

Snapshot pending row IDs SHA256: `b85bc6392d84fcf2f0dcb3043c858598e1338535116a23ed700d34bb62b6d081`.
