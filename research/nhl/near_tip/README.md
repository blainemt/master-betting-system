# NHL near-tip sidecar (scratch and goalie flags)

Script: `research/nhl/near_tip_sidecar.py` (NHL Specialist). Standalone. It uses free public sources only, opens no DB, never calls :8787, and never writes `data/predictions/`.

Why it exists: the served NHL predictor (`models/v2/nhl/predict_daily.py`) reads `snapshots.db`, ignores confirmed goalies, injuries and scratches, and writes its file non-atomically (see `research/nhl/near_tip_refresh_check_2026-12-16.md`). This sidecar adds a per-player DROP/DEMOTE/KEEP gate next to the predictions instead of changing them.

## Sources (all free, plain HTTP)
| Source | URL | Used for |
|---|---|---|
| NHL api-web schedule | `https://api-web.nhle.com/v1/schedule/<YYYY-MM-DD>` | games on the date, `startTimeUTC` (also stored as PT), `gameState`, `gameScheduleState` |
| NHL api-web schedule, previous day | same, `<date - 1>` | back-to-back: a team that played the day before |
| DailyFaceoff starting goalies | `https://www.dailyfaceoff.com/starting-goalies/<YYYY-MM-DD>` (for today it also tries `/starting-goalies`) | projected starter, status, note, source, status time |
| ESPN NHL injuries | `https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries` | injury status and note per player |
| Predictions (read-only) | `data/predictions/nhl_<YYYY-MM-DD>.json` | the player list (`players` keyed by lowercase name, with `team` and `event_id`) |

DailyFaceoff parsing: the script reads `__NEXT_DATA__` → `props.pageProps.data[]`. Fields used: `{home,away}GoalieName` and `{home,away}NewsStrengthName`. It checks that the page date matches the requested date. If `__NEXT_DATA__` is missing or empty, it falls back to parsing the rendered HTML text. On Dec 9, 16 and 17 pages the fallback matched the JSON parser exactly.

Goalie status mapping: DFO `Confirmed` → `CONFIRMED`, `Likely` → `LIKELY`, a named goalie with no strength (shown as "Unconfirmed" on the page) → `UNCONFIRMED`, and no goalie listed, or DFO unavailable with no earlier snapshot → `UNKNOWN`. If DFO fails but an earlier snapshot exists, the earlier goalie is carried forward with `stale_carried_from_pt`.

Team codes are normalized to NHL api-web codes. The alias map covers ESPN `NJ`→`NJD`, `SJ`→`SJS`, `LA`→`LAK`, `TB`→`TBL`, plus `UTAH`, `LV`, `WAS` and others.

## CLI
```
python3 research/nhl/near_tip_sidecar.py [--date YYYY-MM-DD] [--window-only | --force]
                                        [--dry-run] [--allow-started] [--now ISO] [--out-dir DIR] [--quiet]
```
- `--date`: slate date. The default is today in PT. NHL schedule dates are ET dates, which match the PT slate date for evening games.
- default (no mode flag): same as `--force`. It refreshes every unstarted game.
- `--force`: refresh all unstarted games (`FUT`/`PRE`, and before the scheduled start), whatever the window.
- `--window-only`: this is the T-90/T-30 runner. It fetches the NHL schedule first. A game is refreshed only if it is unstarted, `10 <= minutes_to_puck_drop <= 105`, and not yet refreshed in that same window. The window is `T-90` for 60 to 105 minutes and `T-30` for 10 to 59 minutes, recorded per game in `windows_refreshed`. If no game needs a refresh and no started game needs a lock update, it prints one line (`no games in T-90/T-30 window` or `no games need refresh (T-90/T-30 already refreshed)`) and exits 0 without writing. Run it every 5 to 10 minutes.
- `--allow-started`: for testing only. It also refreshes games that have started. It is off by default.
- `--dry-run`: fetch and evaluate, print the summary and the markdown, and write nothing.
- `--now ISO`: for testing only. It overrides the clock, for example to replay a T-30 moment. A game is never "started" before its scheduled start, so a past pregame moment can be replayed.
- `--out-dir DIR`: write somewhere other than `research/nhl/near_tip/`. `latest.json` is updated only in the default directory, unless you add `--update-latest`.

A game counts as started when the scheduled start has passed and the state is not `FUT`/`PRE`. A delayed game that is still `FUT`/`PRE` after its scheduled time stays refreshable.

Exit codes: 0 on success or no-op, 2 if the NHL schedule cannot be fetched.

## Outputs (atomic: temp file in the same directory, fsync, then `os.replace`)
- `research/nhl/near_tip/nhl_near_tip_<YYYY-MM-DD>.json`: the sidecar.
- `research/nhl/near_tip/nhl_near_tip_<YYYY-MM-DD>.md`: a short summary with a games table and the DROP and DEMOTE lists.
- `research/nhl/near_tip/latest.json`: a copy of the last sidecar written in the default directory, plus `latest_source`. Check `date` before using it.
- Runtime outputs (`*.json`, `*.md`, lock and temp files) are git-ignored by `research/nhl/near_tip/.gitignore`. Only this README is tracked.
- A file lock (`.sidecar.lock`) serializes concurrent runs.

## Pregame preservation
Once a game has started (`LIVE`, `CRIT`, `OFF`, `FINAL`), its last pregame snapshot is never overwritten. The game keeps its pregame goalies, B2B flags, flips and `snapshot_pt`, and the `player_flags` of its players are kept as they were. Only `live_game_state`, `live_state_checked_pt` and `pregame_locked: true` change. The lock is written on the first run after puck drop, even in `--window-only` mode.

If a game had already started before any sidecar snapshot existed, there is no pregame data to preserve. The game gets a placeholder with `pregame_missing: true` and `pregame_locked: false`. Its players get `verdict: "KEEP"` with `evaluated: false`, are counted as `NOT_EVALUATED`, and must not be treated as cleared.

## JSON schema (`nhl_near_tip_sidecar/1`)
```
{
  schema, date, generated_pt, generated_utc, mode, dry_run,
  refreshed_games: [game_id...],            // refreshed in this run
  refreshed_windows: {game_id: "T-90"|"T-30"},
  sources: {schedule, schedule_yesterday{teams}, dailyfaceoff{ok, parser, page_date, games},
            espn_injuries{ok, timestamp, players}, predictions{path, exists, generated, players}},
  games: {                                  // keyed by NHL game id (string)
    <game_id>: {
      game_id, away, home,                  // NHL 3-letter codes (NJD, SJS, LAK, TBL)
      start_time_utc, start_time_pt, schedule_state,
      live_game_state, live_state_checked_pt,
      game_state_at_snapshot, minutes_to_puck_drop, snapshot_pt,
      pregame_locked, captured_after_start, [pregame_missing],
      away_b2b, home_b2b,                   // true/false, or null if yesterday's schedule failed
      away_goalie, home_goalie: {name, status: CONFIRMED|LIKELY|UNCONFIRMED|UNKNOWN, dfo_strength,
                                 dfo_goalie_id, status_updated_utc, note, source_name, flip_from_previous},
      goalie_flips: [{team, side, from, to, from_status, to_status, detected_pt, minutes_to_puck_drop, late}],
      goalie_status_changes: [{team, side, goalie, from, to, detected_pt}],
      late_goalie_flip,                     // any flip detected at <= 120 min to puck drop
      windows_refreshed: ["T-90", "T-30"], last_window_refreshed, refresh_count
    }
  },
  injuries_slate: [{player, team, status, espn_status, injury_type, note, updated_utc, return_date}],
  player_flags: {                           // keyed by normalized player name (lowercase, no accents or punctuation)
    "<name>": {
      player, team, opponent, home_away, game_id,
      verdict: "DROP"|"DEMOTE"|"KEEP", reasons: [...], [evaluated: false],
      injury_status, injury_note,
      b2b, opp_b2b,
      own_goalie, own_goalie_status, opp_goalie, opp_goalie_status,
      minutes_to_puck_drop, live_game_state, pregame_locked
    }
  },
  summary: {games, games_started, games_refreshed, players,
            verdicts: {DROP, DEMOTE, KEEP, NOT_EVALUATED}, b2b_teams: [...]},
  runs: [last 50 runs: {at_pt, mode, refreshed, windows, dfo_ok, espn_ok}]
}
```

## Verdict rules (first match wins)
1. **DROP** if the ESPN status is `OUT`, `IR`, `LTIR` or `SCRATCHED`. IR becomes LTIR when the status or short comment says "long-term injured reserve". Scratch wording counts only in the status or short comment, never in speculative long comments.
2. **DEMOTE** if any of these hold:
   - ESPN status is `DAY-TO-DAY`, `QUESTIONABLE` or `DOUBTFUL`.
   - The game has not started, it is at or inside T-45 (`minutes_to_puck_drop <= 45`), and the player's own or opposing starting goalie is `UNCONFIRMED` or `UNKNOWN`.
   - A late goalie flip happened in the player's game, meaning the projected starter changed versus the previous sidecar snapshot at 120 minutes or less to puck drop. This applies to players on both teams and stays in effect for the rest of the pregame period.
   - The player's own team is on a back-to-back. This is a caution on overs: the NS-2 out-of-sample test found B2B overs fall short by about 8 points, and more against the opposing starter. Consumers decide how to treat unders.
3. **KEEP** otherwise. The metadata (`b2b`, `own_goalie_status`, `opp_goalie_status`, and so on) is still attached.

Goalie flips are compared by normalized goalie name against the previous snapshot of the same game. Status-only changes, such as UNCONFIRMED to CONFIRMED, go to `goalie_status_changes` and are not flips. A repeated run with unchanged sources produces no flips.

## How downstream consumers should read it (Bet Placer, Dabble Picks, Strategy Lab)
1. Open `research/nhl/near_tip/nhl_near_tip_<slate date>.json`. The writes are atomic, so a plain `json.load` is safe. Check that `date` is the slate you want.
2. For each NHL player-prop leg, normalize the player name the same way: lowercase, strip accents and punctuation, drop Jr/Sr suffixes. Look it up in `player_flags`. `data/predictions` keys already use this form, except that the sidecar also strips accents and punctuation. As a fallback, match on `player` plus `team`.
3. `DROP`: remove the leg, because the player is out or on IR/LTIR.
   `DEMOTE`: keep the leg only if your rules allow flagged legs. Read `reasons` to see why: DTD, goalie unconfirmed at T-45 or later, late goalie flip, or B2B.
   `KEEP`: no near-tip flag.
   If `evaluated` is false, the sidecar has no pregame data for that game. Fall back to your own checks.
4. If a player is not in `player_flags`, the predictions file did not list them. Check `injuries_slate` by name and team, and the game's goalies in `games`.
5. Check `generated_pt` for freshness. Inside T-90 the file should be under about 60 minutes old, and inside T-45 under about 20. Also check `sources.dailyfaceoff.ok` and `sources.espn_injuries.ok`.
6. Game-level legs (moneyline, total) can use `games[game_id]` for goalie status, flips and B2B. No served NHL game-line model exists, so these are informational flags only.

The sidecar is a gate, not a model. It does not change any probability.
