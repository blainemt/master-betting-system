# Inventory of implied-probability history (2026-12-08, before scoring)

| Source | What it holds | Usable here |
|---|---|---|
| pm.db `pm_markets`/`pm_prices` (Kalshi KXNBAGAME) | game-winner markets: 2024-25 postseason 172 mkts (86 events), 2025-26 season 2,726 mkts (1,363 events) and Oct 2026 238 mkts (119 events) with results; PRICES stored only for 322 markets (2025 postseason, Apr 2025 'KXNBAGAME-25APR..') | No: no regular-season price history |
| pm.db Polymarket NBA outcome 2024-25 / early 2025-26 | ~2,984 + 554 markets | not used (not requested, different venue, no regular-season completeness check) |
| snapshots.db / nw.db (scratch) | from 2026-10-21 / 2026-11-14: KXNBASPREAD, KXNBATOTAL, player-prop ladders; NO KXNBAGAME | only for a conditional 2026-27 Kalshi-priced check |
| data/game_lines.db, gap_capture/game_lines.sqlite3 | NBA 2026-27 only (339 / 286 games, DraftKings). 2011-2021 NBA history was dropped (terms) | superseded by ESPN pull below (same season, same numbers family) |
| odds_hist.db | player props only (Odds API, key dead) | used indirectly via the Exp 193 leg panel |
| ESPN core odds (public, same ESPN family as the project's existing capture) | per-book final pregame ML/spread/total, 2021-22..2026-27, all completed regular-season games | PRIMARY source of closing implied p |

## ESPN coverage after parsing (excluding "Live" providers and non-book providers accuscore/teamrankings/consensus/betegy)
Counts are games with a usable value. `ml` = consensus de-vigged home p; `sb` = single-book baseline (DraftKings, else ESPN BET); `incons` = favorite-vs-spread contradictions dropped.

| season (start yr) | games | ml | spread | total | DraftKings | sb | incons | median books/game |
|---|---|---|---|---|---|---|---|---|
| 2021 (2021-22) | 1231 | 1231 | 1231 | 1231 | 1230 | 1230 | 0 | 12 |
| 2022 | 1231 | 1231 | 1231 | 1231 | 1231 | 1231 | 0 | 12 |
| 2023 | 1232 | 1231 | 1231 | 1231 | 1229 | 1231 | 0 | 10 |
| 2024 | 1234 | 1233 | 1232 | 1233 | 0 | 1233 | 0 | 1 (ESPN BET only) |
| 2025 (OOS) | 1235 | 1231 | 1231 | 1231 | 974 | 1225 | 0 | 1 (DraftKings or ESPN BET) |
| 2026 (forward, to 2026-12-08) | 340 | 340 | 340 | 340 | 340 | 340 | 0 | 1 (DraftKings) |

Also: player->team map for the floor-leg panel pulled from ESPN site summaries (`data/player_team.tsv`).
Caveats: ESPN's last stored pregame state is not proof of the true closing time; book mix changes sharply in 2024+ (see PREREG).
