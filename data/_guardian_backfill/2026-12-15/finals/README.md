# Guardian backfill: finals Dec 11–15 2026 (Tue Dec 15 2026, ~9:05–9:12 PM PT)

Requested by Grok Bot after the ~8:44 PM PT Dec 15 box reset. The Dec 15 9 PM freshness pass (`research/data_guardian/FRESHNESS.md`, commits f12103153 and 74cfabaa7) found these finals missing.
Pattern copied from `data/_guardian_backfill/2026-12-10/finals_dec10/`.

## How
- `backfill.py` (run from the repo root: `python3 data/_guardian_backfill/2026-12-15/finals/backfill.py`) writes **only** inside this folder. It asserts that its output path is this folder and sets `fetch_data.RAW` to it.
- NBA: `models/fetch_data.py` `nba_day` + `nba_one` (ESPN summary), saved in the `data/raw/nba_box` format `{"id","date","players"}`.
- NHL: `models/fetch_data.py` `nhl_one` (api-web.nhle.com boxscore). It saves only games in state OFF or FINAL.
- NFL and NCAAB: ESPN `summary?event=` JSON, fetched with urllib, the same way `finals_dec10/nfl_summary` was made.
- `scoreboards/`: the raw ESPN scoreboards for NBA, NHL, NFL and NCAAB, Dec 11–15, plus the NHL API `score` for each day.
- `manifest.csv`: one row per game, with league, PT slate date, id, matchup, status, whether it was saved, the file, and notes. The notes say whether the game is in `data/raw` boxes or `games.parquet`.
- `cbb_finals_from_espn.csv` and `nfl_finals_from_espn.csv`: final scores taken from the ESPN scoreboards. The CBB file also has first-half scores.
- Non-final games were skipped. The script can be rerun: it keeps existing files and adds games that have gone final since.

## Saved (ESPN expected / final / saved)
| League | Date (PT) | ESPN games | Final | Saved here | Still missing |
|---|---|---|---|---|---|
| NBA boxes | Dec 11 | 1 | 1 | 1 | |
| NBA boxes | Dec 12 | 8 | 8 | 8 | |
| NBA boxes | Dec 13 | 6 | 6 | 6 | |
| NBA boxes | Dec 14 | 11 | 11 | 11 | |
| NBA boxes | Dec 15 | 2 | 1 | 1 | 401910116 DEN@POR (8:00 PM PT tip), still in progress at 9:13 PM PT |
| NHL boxes | Dec 11 | 4 | 4 | 4 (includes LA@SJ 2026020513) | |
| NHL boxes | Dec 12 | 13 | 13 | 13 | |
| NHL boxes | Dec 13 | 4 | 4 | 4 | |
| NHL boxes | Dec 14 | 5 | 5 | 5 | |
| NHL boxes | Dec 15 | 11 | 10 | 10 | 2026020546 WSH@DAL, still live/critical at 9:13 PM PT |
| NFL summaries | Dec 13 | 13 | 13 | 13 | |
| NFL summaries | Dec 14 | 1 | 1 | 1 | |
| NCAAB summaries | Dec 11 | 17 | 17 | 17 | |
| NCAAB summaries | Dec 12 | 102 | 102 | 102 | |
| NCAAB summaries | Dec 13 | 36 | 36 | 36 | |
| NCAAB summaries | Dec 14 | 16 | 16 | 16 | |
| NCAAB summaries | Dec 15 | 45 | 45 | 45 | |

Checks: every NBA box has 2 teams with player rows. Every NHL box is OFF or FINAL with about 40 skater/goalie rows. Every NFL and NCAAB summary is marked completed, and every NCAAB summary has player box data.

Notes:
- NBA Dec 11 and Dec 12 are already in `data/raw/nba_v2/box`, but not in `data/raw/nba_box`. They are saved here as copies in the nba_box format.
- NHL Dec 11: only LA@SJ (2026020513) was missing from `data/raw/nhl_box`. The other three Dec 11 games are saved here too.
- NCAAB Dec 11–13 were already complete in `data/cbb`. Their summaries are saved here as well.

## Shared stores at ~9:13 PM PT (read-only comparison)
Issues restarted the capture loops at ~9:06 PM PT, and the shared results stores filled in after that:
- `data/game_lines.db` (opened with `mode=ro&immutable=1`), `game_results`: NBA Dec 11 1/1, Dec 12 8/8, Dec 13 6/6, Dec 14 11/11, Dec 15 1/2. NHL Dec 11–14 complete, Dec 15 10/11. NFL Dec 13 13/13, Dec 14 1/1. NCAAB Dec 11–15 complete, including Dec 14 16/16 and Dec 15 45/45. Every score matches ESPN.
- `data/cbb/games.parquet`: Dec 14 16/16 and Dec 15 45/45 final, and all 216 scores for Dec 11–15 match ESPN. `data/cbb/summaries` now has all 16 Dec 14 and all 45 Dec 15 summaries.
- Player boxes are still missing from `data/raw`. `data/raw/nba_v2/box` and `data/raw/nba_box` have no NBA games from Dec 13–15. `data/raw/nhl_box` still ends at 2026020512 and has no LA@SJ or Dec 12–15 games. This folder holds those boxes.

Nothing in data/raw, data/cbb, master.db, snapshots.db, odds_hist.db, pm.db or the game_lines DBs was written by this backfill. The changes to data/cbb during this window came from the restarted cbb daily_collect (started 9:06 PM PT). Promote these files into the shared stores only through the normal pipeline or by the owning bot.

## Rerun at 11:59 PM PT Dec 15
The two games that were still being played at 9:13 PM PT are now final and saved here:
- NBA 401910116 DEN@POR, final POR 111 DEN 120, box has 13 athletes per team.
- NHL 2026020546 WSH@DAL, state OFF, WSH 3 DAL 1.

NBA Dec 15 is now 2/2 and NHL Dec 15 is now 11/11. Neither box is in `data/raw`. Nothing outside this folder was written.
