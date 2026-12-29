# CLA-621 scripts: offensive-zone start % (NHL-09) under live state, steam and news

Research only. Built 2026-12-28 by Claude Architect worker 4, with inline jq only (python3 is refused in this runner). `cla621_ozs_live_gate.py` has **never been executed**. No SQLite file was opened and no outcome dated 2026-12-27 or later was read: the ESPN extract filters on a Pacific date before Dec 27, the quote-path join keeps `d <= 2026-12-21`, and the Dec 26 check reads only `CLA-247_scripts/kl247_dec26.jsonl`.

## Files

| File | Rows | Content |
|---|---:|---|
| `fo621.jsonl` | 634 T + 4,317 C | ESPN grading files `data/raw/grading/espn_nhl_*.json` (317 games, Oct 28 to Dec 26). `k:"T"` = team-game: per-period (P1, P2, P3, OT) even-strength `oz`/`dz`/`nz` faceoffs, all-strength `ozx`/`dzx`, SOG `s`, goals `g`, period-end score `sc` [home, away], DK `ou`, close/open moneyline `mlc`/`mlo`, open/close total line. `k:"C"` = faceoff taker per game (ESPN athlete id): per-period `o`/`dd`/`n` draws by own zone |
| `tg621.jsonl` | 634 | `T` rows plus no-vig close `pw` and open `pwo` win probability, opponent `ods` (SOG) and `og` (goals) |
| `live621.jsonl` | 1,268 | Intermission panel (k = 1, 2) per team-game: share so far `osh`, end-zone draws `ez`, score diff `sd`, remaining regulation goals `rg`/`org`, remaining zone draws `ro`/`rd`, SOG `s`/`os`/`rs`, `f = (3-k)/3` |
| `ctr621.jsonl` | 1,216 | Centre-games (8+ draws, 5+ prior ESPN games) joined to `CLA-613_scripts/asof2.jsonl`: per-period goals `pg`, assists `pa`, draws `co`/`cd`/`cn`, prior points `ppt`, prior games `pn`, team/opp goals after P1/P2 `tg`/`og` |
| `news621.jsonl` | 14,311 | Forward skater-games from `CLA-157_scripts/zs_idx.jsonl` and `pl157.jsonl`: `nfo` = number of the team's previous-game top-2 index forwards (g >= 10) not dressed today, realised relative share `rsh`, as-of `rt`, `i30`, points `pts`, production mean `pm` |
| `res_L1_team.json` | | Report 4.2 |
| `res_L2_centre.json` | | Report 4.4 |
| `res_L3_gametotal.json` | | Report 4.3 |
| `res_T1_steam.json` | | Report 5.1 |
| `res_T2_news.json`, `res_T2b_news_kalshi.json` | | Report 6 |
| `res_T3_game_steam.json` | | Report 5.3 |
| `cla621_ozs_live_gate.py` | | Unexecuted stdlib annotator with `--selftest` |

## Zone convention (ESPN)

ESPN `Face Off` plays carry `coordinate.x` (end-zone dots at x = +/-69, neutral dots at +/-20, centre 0) and `team.id` = the winner. ESPN gives no attacking direction, so for each period the home team's direction is the sign of the sum of `sign(x) * (+1 home, -1 away)` over Shot/Goal/Missed plays with coordinates. A draw with |x| >= 60 is in the home team's offensive zone when sign(x) equals that direction. Validation: home ES offensive-zone share 0.517 (home last change), and same-period OZ share vs SOG share r = 0.456 over 1,872 team-periods with 4+ draws and 4+ shots. The NHL API play-by-play used by CLA-157 (`research/nhl/cos050_cos051_2026-12-22/phys/pbp/`) is gone from disk, so this ESPN path is now the only live-capable zone source on disk. ESPN athlete ids are not NHL ids.

## Extraction program (verbatim, one line)

```
cat /workspace/master-betting/data/raw/grading/espn_nhl_*.json | jq -c 'def fl: if . == "O" then "D" elif . == "D" then "O" else . end; def od($s): ($s // "0" | ltrimstr("+") | tonumber? // null); .header.competitions[0] as $c | ((($c.date[0:16] + ":00Z") | fromdateiso8601) - 28800 | strftime("%Y-%m-%d")) as $d | select($d < "2026-12-27") | ([$c.competitors[] | select(.homeAway == "home")] | first) as $hc | ([$c.competitors[] | select(.homeAway == "away")] | first) as $ac | $hc.team.id as $H | . as $G | (.pickcenter // [] | first) as $pk | ([1,2,3,4] | map(. as $p | [$G.plays[] | select(.period.number == $p and (.type.text == "Shot" or .type.text == "Goal" or .type.text == "Missed") and .coordinate != null and .coordinate.x != 0) | (if .coordinate.x > 0 then 1 else -1 end) * (if .team.id == $H then 1 else -1 end)] | add // 0 | if . >= 0 then 1 else -1 end)) as $dir | [$G.plays[] | select(.type.text == "Face Off" and .coordinate != null and .period.number <= 4) | .period.number as $p | .coordinate.x as $x | (if ($x | fabs) >= 60 then (if ((if $x > 0 then 1 else -1 end) == $dir[$p - 1]) then "O" else "D" end) else "N" end) as $hz | {p: $p, hz: $hz, es: (.strength.text == "Even Strength"), wh: (.team.id == $H), wp: ([.participants[]? | select(.type == "face-off-winner") | .athlete.id] | first), lp: ([.participants[]? | select(.type != "face-off-winner") | .athlete.id] | first)}] as $F | ... (team rows T and centre rows C; see the session log for the remaining ~1,500 characters: per-period counts by own zone, SOG/goals by team.id, period-end score from the last play of each period, pickcenter odds)' > .../CLA-621_scripts/fo621.jsonl
```

The remaining passes are one-line `jq -s` programs: `tg621` (pairs the two team rows of a game, American odds to no-vig probability), `live621` (slices arrays at k), the CLA-613 Gauss-Jordan OLS walk-forward (folds Nov 16 / Dec 1 / Dec 13 / Dec 27 for teams, Dec 1 / Dec 13 / Dec 27 for centres; Poisson tail 1 - exp(-mu); game-clustered paired Brier SE), date-clustered means for the Kalshi joins (key `ticker:side`, `kl157` x `nhl_mv614`), and a date-ordered reduce for as-of team shares in `res_T3`.

## Golden values

| Check | Value |
|---|---|
| ESPN games / team rows / centre rows | 317 / 634 / 4,317 |
| ES end-zone draws / ES neutral draws | 9,572 / 1,923 |
| Home ES OZ share | 0.5168 |
| Same-period OZ share vs SOG share r | 0.456 (n 1,872) |
| P1-P2 share vs P3 share r | 0.065 (n 622) |
| Quote paths joined to kl157 forwards | 1,530 |
| Fresh top-2 OZ forward absences | 60 of 878 team-games |
| Game-steam panel | 210 games |
