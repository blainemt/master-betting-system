# Lineup and minutes/TOI feed spec (Correlation Analyst, Dec 9 2026 PT)

Purpose: pre-game flags (minutes/TOI trending down, teammate out or in, line/PP role changes) that can be joined to Kalshi/Dabble prop legs, so a leg whose usage fell is not stacked as if it were average. All sources below are free, plain GET, no key. Every endpoint was fetched once on Dec 9 2026 ~12:55 AM PT unless marked "not tested". Paper analysis only: nothing here writes to a live DB.

## 0. What already exists in the repo (read-only, not duplicated)
- `research/availability/` (`auto_pass.py`, daily `2026-12-0X.md`, `snapshots/<date>/{nba,nhl,ncaab}_inj_HHMMPT.json` every ~20–40 min, `nba_official/`, `nba_edition_state.json`): ESPN injury snapshots plus official NBA injury report PDF editions, already diffed against planned/placed legs. This is the best archive for "who was listed out before tip" back to Dec 1.
- `data/raw/lineups/dailyfaceoff/<date>/<team-slug>.html.gz` (Nov 24–Dec 8, 32 teams/day, NHL line combinations page) and `data/raw/lineups/rotowire/<date>/nba.html.gz` (NBA starters page); `data/lineups.db` (do not open; live).
- `data/raw/nba_box/<espn_event>.json` (130 games, Nov 19–Dec 8: ESPN box with MIN per player, starter flag, DNP reason) and `data/raw/nhl_box/<gameId>.json` (367 games, 51 game dates: NHL boxscore with `toi`, `shifts`, per-player). `data/raw/nba_injury_pdf`, `nhl_shifts`, `nhl_rightrail` only hold `ARCHIVED_TO_DRIVE.md` stubs.
So the missing piece is a clean per-slate snapshot joined to leg tickers plus the minutes/TOI trend; that is what `lineup_toi_logger.py` produces.

## 1. Sources (exact URLs, fields, timing)
All times PT unless noted. "Before lock" = before the Kalshi market closes at tip.

### NBA
| Source | URL | Fields used | When it is useful |
|---|---|---|---|
| Official injury report PDF | `https://ak-static.cms.nba.com/referee/injury/Injury-Report_YYYY-MM-DD_HH_MMPM.pdf` (ET stamp, e.g. `Injury-Report_2026-12-08_11_30PM.pdf`; HTTP 200, parse with `pdftotext -layout`) | game date/time ET, matchup, team, player (`Last, First`), Current Status (Out/Doubtful/Questionable/Probable/Available), Reason | New editions through the afternoon and again before tip; take the newest edition at T-90 and T-30 min. Authoritative for Out/Doubtful. |
| ESPN injuries (league) | `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries` | per team: athlete id/name, status (Out/Day-To-Day), date, short/long comment | Updates faster than the PDF but unconfirmed; use for early flags. 1.1 MB per fetch. |
| ESPN scoreboard | `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMMDD` (date is the US/ET game day; Dec 9 returned zero NBA games) | event id, start time UTC, teams, status | Slate and event ids. |
| ESPN game summary | `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=<id>` (pre-game: `injuries`, `lastFiveGames`, `leaders`, `pickcenter`; `boxscore` has teams only) | per-game injury list, last five results | Optional per-game cross-check (130 KB). |
| ESPN athlete game log | `https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/<athleteId>/gamelog` | `events[].stats` aligned to `labels`: MIN, FG, 3PT, REB, AST, STL, BLK, TO, PTS; `gameDate`, opponent; whole season, one call per player (230 KB) | Season-average and recent-5 minutes before the game. |
| ESPN box (after games) | `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=<id>` (post-game `boxscore.players[].statistics[].athletes[]`: `stats` aligned to `names`, `starter`, `didNotPlay`, `reason`) | MIN, starter | Already stored under `data/raw/nba_box`. |
| Rotowire NBA lineups | `https://www.rotowire.com/basketball/nba-lineups.php` (HTTP 200; no games to show on Dec 9) | projected starters, "may not play" tags (projected minutes are subscriber-only) | Starters ~2–3 hours before tip. Not parsed yet. |
| NBA CDN scoreboard | `https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json` | — | HTTP 403 Access Denied from the box: do not use. |

### NHL
| Source | URL | Fields used | When useful |
|---|---|---|---|
| Schedule | `https://api-web.nhle.com/v1/schedule/YYYY-MM-DD` | `gameWeek[].games[]`: id, startTimeUTC, away/home abbrev, gameState (Dec 9 returned 3 games: DET@NJD 2026020496, TOR@DAL 2026020497, SJS@LAK 2026020498) | Slate and game ids. |
| Player game log | `https://api-web.nhle.com/v1/player/<playerId>/game-log/20262027/2` | per game: `toi` (mm:ss), `shifts`, goals, assists, points, shots, `gameDate`, opponent (13 KB) | Season-average and recent-5 TOI. |
| Boxscore (after games) | `https://api-web.nhle.com/v1/gamecenter/<gameId>/boxscore` | `playerByGameStats.{away,home}Team.{forwards,defense,goalies}[]`: `playerId`, `sweaterNumber`, `name`, `position`, `toi`, `shifts` (pre-game it only has the game header) | Already stored under `data/raw/nhl_box`. |
| Landing / right rail | `https://api-web.nhle.com/v1/gamecenter/<gameId>/landing` and `/right-rail` | `matchup.skaterComparison` (last 5 games leaders), season series, last-10 record, team stats | Context only; no lineup, no injuries. |
| Roster | `https://api-web.nhle.com/v1/roster/<ABBR>/20262027` (`/current` returns 307, use the season form) | playerId, sweaterNumber, name, position | Maps ticker jersey -> playerId. |
| DailyFaceoff line combinations | `https://www.dailyfaceoff.com/teams/<team-slug>/line-combinations` (HTTP 200; JSON in `<script id="__NEXT_DATA__">` -> `props.pageProps.combinations`: `updatedAt`, `source`, `players[]` with `name`, `groupIdentifier` f1–f4, d1–d3, g, pp1/pp2, pk1/pk2, ir, `positionIdentifier`, `injuryStatus` (dtd/out/ir), `last5`, `last10`) | Lines, PP units, IR/DTD list | Morning of game day; changes when beat writers confirm. |
| DailyFaceoff starting goalies | `https://www.dailyfaceoff.com/starting-goalies` (`__NEXT_DATA__` -> `props.pageProps.data[]`: home/away team, goalie name, `...NewsStrengthName` e.g. Confirmed/Likely, `dateGmt`) | confirmed starter | Mid-day to warmups. |
| NHL official PDFs / shift charts | not tested (repo stubs say they were archived) | — | skip. |

## 2. Join to legs
Leg ticker `KX<NBA|NHL><PTS|REB|AST|3PT|GOAL|...>-<yyMONdd><AWAY><HOME>-<TEAM><INITIAL><LASTNAME><jersey>-<rung>:<side>` carries date, game, team, a player token and jersey (e.g. `SASDVASSELL24`, `SEAJMELANSON63`).
1. Game: `<yyMONdd><AWAY><HOME>` -> ESPN event id or NHL gameId via the scoreboard/schedule (abbrev + date; ESPN scoreboard uses `SA`, `GS`, `NO`, `UTAH` while Kalshi tickers use e.g. `SAS`; build one abbreviation map and log unmatched games).
2. Player: (team abbrev, jersey) -> athlete id from the team roster (`data/raw/nba_box` athlete ids for NBA, NHL roster endpoint for NHL), confirm by last-name token. Unmatched players are logged as such, never guessed.
3. Flags per (game, player), computed only from data stamped before the snapshot time:
   - `min_recent5` / `min_season` / `min_drop_pct` (NBA MIN; NHL TOI from `toi`), games counted, last game date.
   - `status_official`, `status_espn` (Out/Doubtful/Questionable/Day-To-Day/none) and snapshot time.
   - `teammates_out`: list of rotation teammates (season MIN >= 24 NBA; TOI >= 15:00 NHL) listed Out/Doubtful; `teammate_out_minutes_share` = sum of their season minutes.
   - NHL: line (f1–f4/d1–d3), `pp_unit` (pp1/pp2/none), `goalie_confirmed`, `line_changed_vs_prev_day`.
4. Key to the leg tables: `date|game|team|player_token`, then to `legs.csv`/ticket legs by `leg` ticker.

## 3. Timing before lock
Kalshi props lock at tip. Pull: T-6h (morning lines/goalie, early injury), T-90 min (official PDF new edition; this is when Bet Placer builds), T-30 min (final PDF edition, confirmed goalie). The logger is idempotent per run (timestamped folder). Pre-tip Forward Tracker snapshots are the join target for backtests.

## 4. Fetch discipline and limits
Plain GETs, `User-Agent` set, >= 1 s between calls, one fetch of each league-wide file per run, no retries on 403/429. Per NHL slate of 3 games: ~13 requests + ~100 game logs only for rotation skaters. NBA per-player game logs are the expensive part (230 KB each); fetch only for players with an open leg or in the top-9 minutes of each team.

## 5. Gaps (stated plainly)
- No free source of projected minutes (Rotowire's is paid) and no pre-game NBA starting lineup API reachable from the box (`cdn.nba.com` is blocked); starters would have to come from the Rotowire page or from the ESPN depth chart (not tested).
- ESPN injury snapshots are "unconfirmed vs official"; archived snapshots start Dec 1, so the backtest history is Dec 3–8 only.
- Local box archives cover NBA Nov 19–Dec 8 (130 games, partial) and NHL 51 game dates; season averages for NBA therefore need the ESPN game log.
