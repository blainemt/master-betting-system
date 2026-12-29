# CLA-124 helper files

Everything in the CLA-124 report was computed with inline single-line `jq` on 2026-12-26. Python and DuckDB are refused in this runner, and `jq -f` is refused too, so each program has to be pasted inline. No database and no parquet file was read. Paths are relative to the repo root; `R=research/claude_architect/reports`.

**Two sessions wrote this directory.** The first (about 9:26–9:55 PM PT) built the extracts and sections 1–10 below, then ended on a provider lockout before writing a report. The second (about 10:02–10:31 PM PT) reused the extracts, recomputed every table and result, and wrote the report, `lc1_tables.json` and the current `lc1_cushion.py`. Where sections 6–8 below differ from "Second-session programs" at the end, the second session is what the report uses.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `tape_games_t.jsonl` | 816 | `research/live_game/capture/2026-12-*.jsonl` | One row per game on the live tape (NBA 109, NHL 90, NFL 23, NCAAB 594). `s` is the list of in-game states `[sec_remaining, home, away, period, score_mismatch, last_play_age_s, espn_wp_home, fetch_epoch]`; `fin` is `[home, away, final period]`; `d` is the start time (UTC) |
| `nba_tl.jsonl` | 344 | `data/raw/nba_v2/summary/4019*.json` | NBA 2026-27 scoring timeline per game: `sc` is `[regulation seconds left, home, away]` at every scoring play in regulation; `fin` is `[home, away, last period]` |
| `nba_3pt.jsonl` | 344 | same | Made threes per player per quarter (`q`, five slots, last is overtime) and the box-score total `T`. The play-by-play sum equals the box total on 7,606 of 7,606 player-games |
| `nhl_pp7.jsonl` | 600 | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | Per skater per game: shots on goal `s`, goals `g`, points `pt` in seven segments (P1, P2, P3 0–10, P3 10–15, P3 15–18, P3 18–20, overtime). Shootout excluded. Skaters come from `rosterSpots`, so zero-stat skaters are present |
| `lc1_tables.json` | | report §4 | LC-1 tables, version `lc1_v2_2026-12-26`. Parsed and consistency-checked with `jq` (Tier A at or above Tier B in every cell; band and row lengths match) |
| `lc1_cushion.py` | | report §5 | Prototype evaluator that loads `lc1_tables.json`. **Never executed** |

Other inputs, reused as they are: `CLA-075_scripts/nhl_goals.jsonl` (600 NHL goal timelines), `CLA-075_scripts/kq_join.jsonl` (in-game Kalshi ladder quotes, Dec 9–13), `CLA-099_scripts/ncaab_live_base.jsonl` (NCAAB checkpoint scores), `CLA-033_scripts/rows.jsonl` (NBA player-quarters), `CLA-100_scripts/nba_margin.json`, `CLA-100_scripts/mlb_innings.jsonl`, `CLA-062_scripts/gx.jsonl` (NCAAF quarters), `research/loss_autopsy/legs_all.jsonl` (placed legs).

## Conventions used in every pass

- `rem` is regulation seconds left (the tape's `sec_remaining`). Overtime rows are dropped.
- Remaining count `R` = final total (overtime included) minus the total at the state.
- Empirical quantile: `def q($p): sort | .[((length * $p) | ceil) - 1];`
- Time marks. NBA: 1440, 1080, 720, 540, 360, 240, 120, 60. NHL: 1800, 1200, 900, 600, 300, 180, 120, 60. NCAAB: 1200, 600, 300, 120.
- Margin bands. NBA: 0–5, 6–12, 13+. NCAAB: 0–3, 4–7, 8–12, 13–19, 20+. NHL: lead 0, 1, 2, 3+.
- NO-type rules (room, lead) are scored with the earlier mark: `first((marks) | select(. >= $rem))`. YES-type rules (points still needed) are scored with the later mark: `last((marks) | select(. <= $rem))`. Scoring a YES rule with the earlier mark gives a meaningless low hit rate (the first draft of the tape pass did this; it was rerun).
- "First per game-mark" is the first tape row of a game inside a mark's interval: `group_by(.e + "|" + (.t | tostring)) | map(.[0])`.

## Programs

### 1. Tape reduction

```
cat research/live_game/capture/2026-12-*.jsonl | jq -c -R -n 'reduce (inputs | fromjson? | select(.league != null and .event_id != null)) as $r ({}; if $r.is_final == true then (.[$r.event_id].fin = [$r.home_score, $r.away_score, $r.period] | .[$r.event_id].l = $r.league | .[$r.event_id].d = $r.start_utc) elif ($r.status == "in" and $r.sec_remaining != null) then (.[$r.event_id].l = $r.league | .[$r.event_id].d = $r.start_utc | .[$r.event_id].m = $r.short | .[$r.event_id].s += [[$r.sec_remaining, $r.home_score, $r.away_score, $r.period, (if $r.score_mismatch_sb_vs_pbp == true then 1 else 0 end), ($r.last_play_age_s | if . == null then null else floor end), $r.espn_wp_home, ($r.fetched_at[0:19] + "Z" | fromdateiso8601)]]) else . end) | to_entries[] | {e: .key} + .value' > $R/CLA-124_scripts/tape_games_t.jsonl
```

`fromjson?` skips the few truncated tape lines.

### 2. NBA scoring timeline

```
cat data/raw/nba_v2/summary/4019*.json | jq -c 'def cs: if test(":") then (split(":") | (.[0] | tonumber) * 60 + (.[1] | tonumber)) else tonumber end; {id: .header.id, d: .header.competitions[0].date, done: .header.competitions[0].status.type.completed, sc: [.plays[]? | select(.scoringPlay == true and .period.number <= 4) | [((4 - .period.number) * 720 + (.clock.displayValue | cs)), .homeScore, .awayScore]], fin: (.plays | last | [.homeScore, .awayScore, .period.number])}' > $R/CLA-124_scripts/nba_tl.jsonl
```

Score at a mark `$t`: `(([$g.sc[] | select(.[0] >= $t)] | last) // [0, 0, 0])`.

### 3. NBA made threes

```
cat data/raw/nba_v2/summary/4019*.json | jq -c '(reduce (.plays[]? | select(.scoringPlay == true and .scoreValue == 3 and ((.participants // []) | length) > 0)) as $p ({}; ($p.participants[0].athlete.id) as $a | ([$p.period.number, 5] | min) as $q | .[$a][$q - 1] += 1)) as $S | {id: .header.id, d: .header.competitions[0].date, pl: [.boxscore.players[]? | .statistics[0] as $st | (($st.labels // $st.names) | index("3PT")) as $i | $st.athletes[]? | select(((.stats // []) | length) > 0) | {p: .athlete.id, nm: .athlete.displayName, T: (.stats[$i] | split("-") | .[0] | tonumber), q: [range(0; 5) as $j | ($S[.athlete.id][$j] // 0)]}]}' > $R/CLA-124_scripts/nba_3pt.jsonl
```

### 4. NHL skater segments

```
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '(reduce (.plays[] | select(.periodDescriptor.periodType != "SO" and (.typeDescKey == "shot-on-goal" or .typeDescKey == "goal"))) as $p ({}; ($p.periodDescriptor) as $pd | ($p.timeInPeriod | split(":") | .[0] | tonumber) as $m | (if $pd.periodType == "OT" then 6 elif $pd.number == 3 then (if $m < 10 then 2 elif $m < 15 then 3 elif $m < 18 then 4 else 5 end) else ($pd.number - 1) end) as $b | ($p.details) as $d | if $p.typeDescKey == "goal" then (.[($d.scoringPlayerId | tostring)].s[$b] += 1 | .[($d.scoringPlayerId | tostring)].g[$b] += 1 | .[($d.scoringPlayerId | tostring)].p[$b] += 1 | (if $d.assist1PlayerId != null then .[($d.assist1PlayerId | tostring)].p[$b] += 1 else . end) | (if $d.assist2PlayerId != null then .[($d.assist2PlayerId | tostring)].p[$b] += 1 else . end)) else .[($d.shootingPlayerId | tostring)].s[$b] += 1 end)) as $S | {id: .id, d: .gameDate, sk: [.rosterSpots[] | select(.positionCode != "G") | (.playerId | tostring) as $k | {p: $k, s: [range(0; 7) as $i | ($S[$k].s[$i] // 0)], g: [range(0; 7) as $i | ($S[$k].g[$i] // 0)], pt: [range(0; 7) as $i | ($S[$k].p[$i] // 0)]}]}' > $R/CLA-124_scripts/nhl_pp7.jsonl
```

### 5. Expanding prior for players (NHL shown; NBA threes use the same shape)

```
(reduce (sort_by(.d)[]) as $g ({pl: {}, rows: []}; reduce $g.sk[] as $k (.; (.pl[$k.p] // {n: 0, s: 0, g: 0, p: 0}) as $pr | ($k.s | add) as $S | ($k.g | add) as $G | ($k.pt | add) as $P | (if $pr.n >= 10 then .rows += [{f: (if $g.d < "2026-12-01" then "A" else "B" end), ms: ($pr.s / $pr.n), mg: ($pr.g / $pr.n), mp: ($pr.p / $pr.n), s: $k.s, g: $k.g, pt: $k.pt, S: $S, G: $G, P: $P}] else . end) | .pl[$k.p] = {n: ($pr.n + 1), s: ($pr.s + $S), g: ($pr.g + $G), p: ($pr.p + $P)})) | .rows)
```

The prior for a game uses only that player's earlier games; a row is emitted once ten earlier games exist.

### 6. Walk-forward shape (NBA shown)

```
jq -s -c '<defs>; [rows: one per game and mark with d, t, b, R, tm] as $rows | [(["2026-11-15", "2026-12-01"], ["2026-12-01", "2026-12-09"], ["2026-12-09", "2027-01-01"]) as $fd | ($rows | map(select(.d < $fd[0]))) as $F | ($F | group_by((.t | tostring) + .b) | map({key: ..., value: {n, q90, q95, q98, q99, mx, mn, q02, tq99, tmx}}) | from_entries) as $Q | $rows[] | select(.d >= $fd[0] and .d < $fd[1]) | $Q[(.t | tostring) + .b] as $c | select($c != null and $c.n >= 20) | {id, t, fold: $fd[0], v: [(.R <= $c.q90), ...]}] | ...counts by fold, pooled and by mark'
```

Each fold fits its quantiles on every game dated before the fold and scores the games inside it. A cell needs 20 fit games. NHL folds start 2026-11-01, 11-15, 12-01, 12-09; NCAAB folds 2026-11-20, 12-01, 12-09.

### 7. Tape test shape

`cat <fit file> tape_games.jsonl | jq -n -c '[inputs] as $all | (fit cells from the rows dated before 2026-12-09) as $Q | [tape rows of the league, regulation, rem inside the table] ...'`. The fit file is `nba_tl.jsonl` (NBA) or `ncaab_live_base.jsonl` (NCAAB). The NHL pass embeds the fixed room table. The tape file used by these passes had no timestamp column; `tape_games_t.jsonl` is the same extract with one.

### 8. Price pass

`cat nba_tl.jsonl $R/CLA-075_scripts/kq_join.jsonl | jq -n -c ...`: total rungs with `room = (k | floor) - (hs + as) >= 0`, NO side, graded by `yes | not`; level 2 = room at or above the table, level 1 = one step short (NBA: at or above the fit 99th percentile; NHL: one goal less room); first observation per rung and level (`group_by(.key + "|" + (.lev | tostring)) | map(min_by(.t))`); ask buckets at 0.90, 0.925, 0.96, 0.98, 0.995.

### 9. Real post-tip legs joined to the tape

```
cat research/loss_autopsy/legs_all.jsonl $R/CLA-124_scripts/tape_games_t.jsonl | jq -n -c '[inputs] as $all | ($all | map(select(.s != null)) | reduce .[] as $g ({}; .[$g.e] = $g)) as $G | [$all[] | select(.ticker != null and .event_id != null and .lead_h != null and .lead_h < 0 and (.result == "hit" or .result == "miss") and (.market | test("TOTAL|SPREAD|GAME")))] | group_by(.ticker + .side + .placed) | map(.[0]) | .[] | ((.placed[0:19] + "Z" | fromdateiso8601) + 28800) as $pt | $G[.event_id] as $g | (if $g == null then null else ([$g.s[] | select(.[7] <= $pt)] | last) end) as $s | select($s != null) | [.sport, (.ticker | split("-") | (.[0] + "|" + last)), .side, .thr, .ask, .result, [$s[3], $s[0], $s[1], $s[2], ($pt - $s[7])], .final]'
```

`placed` is Pacific time with a `-08:00` suffix, so 28,800 seconds are added to reach UTC. The state is the last tape row at or before the placement.

### 10. Feed deltas

Consecutive tape rows of one game 30 to 100 seconds apart: change in the total. Counted per league at thresholds 1 to 12, plus the number of decreases.

## Checks made

- NBA timeline: 344 games, all completed, 15 with overtime, about 118 scoring plays per game.
- Threes: play-by-play sum equals the box total on 7,606 of 7,606 player-games.
- Tape: 90 NBA, 76 NHL, 483 NCAAB and 21 NFL games have a final row and at least 20 in-game rows.
- Counts in the report were read from the printed JSON; Wilson bounds and Brier scores were computed by a jq calculator pass, not by hand.

## Second-session programs (what the report uses)

All passes share one shape. Rows are one per game (or player-game) and mark with a remaining count `R`. Per fold:

```
($rows | map(select(.d < $fd[0])) | group_by(cell) | map({key, value: ((map(.R) | sort) as $R | {n, R, thr: [q(0.95), q(0.98), q(0.99), q(0.995), q(0.995) + SHOCK], lo: [q(0.05), q(0.02), q(0.005)]})}) | from_entries) as $Q
| $rows[] | select(.d >= $fd[0] and .d < $fd[1]) | $Q[cell] as $c | select($c != null and $c.n >= 20)
| {id, t, v: [($c.thr[] as $th | [(.R <= $th), ((count of fit R <= $th) + 0.5) / ($c.n + 1)]), ($c.lo[] as $th | [(.R >= $th), ((count of fit R >= $th) + 0.5) / ($c.n + 1)])]}
```

`v[i][0]` is the outcome of the boundary leg and `v[i][1]` its predicted probability; hit counts, mean prediction and Brier are aggregated per mark and per fold. `q(0.995)` equals the cell maximum when the cell has under 200 rows.

- Shock: 8 (NBA, NCAAB, NCAAF), 1 (NHL), 4 (MLB), 1 (player counts), 3 (player points). Cell minimum 20 games, 50 for player cells and MLB.
- Folds. NBA: 2026-11-15, 12-01, 12-09. NHL: 11-01, 11-15, 12-01, 12-09. NCAAB: 11-20, 12-01, 12-09. NCAAF: 10-17, 11-07, 12-01. MLB: 2024, 2025. NBA players (`CLA-033_scripts/rows.jsonl`): fit season `A` (2025-26), test season `B`. NHL skaters: 11-15, 12-01. NBA threes: 12-01, 12-09.
- NBA player band: `mu_rem = (1 - s) * (8 * mu0 + x) / (8 + s)`, floored to 0.5 (rebounds, assists; top band 6) or 2 (points; top band 20). Read `rows.jsonl` with `jq -n '[inputs | ...]'` one stat per call; three stats in one call is too much memory.
- NHL skaters and NBA threes: the expanding prior is built with `foreach (sort_by(.d)[]) as $g ({pl: {}, out: []}; .out = [] | reduce ...; .out[])`, which emits each game's rows without growing one large array.
- MLB rows: `select((.h | length) >= 8 and (.a | length) >= 9)`, innings 5–8, state from home minus away after the inning.
- Price pass: `cat nba_tl.jsonl nhl_goals.jsonl kq_join.jsonl | jq -n '[inputs] as $all | ...'`, fit on games dated before 2026-12-09, TOTAL rungs with `slack = (k | floor) - (hs + as) >= 0`, regulation only, tier A / B / C / D / E by slack against `q995 + shock`, `q995`, `q99`, `q95`; first observation per ticker inside each tier (`group_by(.tk) | map(min_by(.t))`); NO result is `.yes | not`.
- Tape pass: same fit (plus `ncaab_live_base.jsonl`), applied to `tape_games_t.jsonl` rows in regulation at or inside the first mark; first row per game and mark. The single NBA miss is event 401910130 (POR at IND, Dec 18): tape row `[720, 47, 62, period 3]` against a 100–108 final.
- Feed deltas: consecutive tape rows 30–100 s apart in the same period.
- Real legs: `legs_all.jsonl` with `lead_h < 0`, unique on ticker + side + placed; mean asks over priced legs only.
