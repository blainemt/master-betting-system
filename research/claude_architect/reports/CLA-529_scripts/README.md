# CLA-529 helper files

Everything here was produced with `cat` and inline one-line `jq`. `python3` needs approval in the headless worker, so nothing was run in Python. No SQLite database, `-wal`/`-shm` file, port or production file was touched. No result dated Dec 27, 2026 or later was read.

| File | Rows | Program |
|---|---:|---|
| `nba_end.jsonl` | 344 | P1 |
| `nba_pg.jsonl` | 7,578 | P2 |
| `cfb_end.jsonl` | 313 | P3, then `jq -c 'select(.d < "2026-12-27")'` (drops one game with an ESPN UTC date of Dec 27, holdout) |

Run all commands from any directory; paths are absolute.

## P1: NBA end-game window per game

```
cat /workspace/master-betting/data/raw/nba_v2/summary/*.json | jq -c '(.header.competitions[0]) as $c | ($c.competitors|map(select(.homeAway=="home"))[0]) as $H | ($c.competitors|map(select(.homeAway=="away"))[0]) as $A | ($H.id) as $h | ([.boxscore.players[]? | .team.id as $t | .statistics[0] as $st | ($st.labels|index("PTS")) as $ip | ($st.labels|index("MIN")) as $im | $st.athletes[]? | select(.athlete.id != null) | {key:.athlete.id, value:{n:.athlete.displayName, t:$t, pts:((.stats[$ip] // "0")|tonumber? // 0), min:((.stats[$im] // "0")|tonumber? // 0)}}] | from_entries) as $nm | [.plays[]? | (.clock.displayValue // "0") as $cl | (if ($cl|test(":")) then ($cl|split(":")|(.[0]|tonumber)*60+(.[1]|tonumber)) else ($cl|tonumber) end) as $s | (if .team.id==$h then 1 else -1 end) as $sg | (if .scoringPlay then (.scoreValue // 0) else 0 end) as $v | ((.homeScore|tonumber) - (.awayScore|tonumber)) as $ma | {p:.period.number, s:$s, ma:$ma, mb:($ma - $v*$sg), sg:$sg, v:$v, ft:((.type.text // "")|test("Free Throw")), fl:((.type.text // "")|test("Foul")), pid:(.participants[0].athlete.id // null)}] as $P | ($P|map(select(.p==4 and .s>=120))|last|.ma) as $m2 | ($P|map(select(.p==4))|last|.ma) as $mr | ($P|map(select(.p>=4 and .s<=120))) as $W | {g:.header.id, d:$c.date, h:$h, ha:$H.team.abbreviation, aa:$A.team.abbreviation, hs:($H.score|tonumber), as_:($A.score|tonumber), m2:$m2, mr:$mr, ot:(($P|map(.p)|max) > 4), np:($P|length), wpts:[($W|map(select(.sg==1)|.v)|add // 0), ($W|map(select(.sg==-1)|.v)|add // 0)], lft:[($W|map(select(.sg==1 and .ft and .mb>0)|.v)|add // 0), ($W|map(select(.sg==-1 and .ft and .mb<0)|.v)|add // 0)], lfta:[($W|map(select(.sg==1 and .ft and .mb>0))|length), ($W|map(select(.sg==-1 and .ft and .mb<0))|length)], tr:[($W|map(select(.sg==1 and .mb<0)|.v)|add // 0), ($W|map(select(.sg==-1 and .mb>0)|.v)|add // 0)], wfl:($W|map(select(.fl))|length), pl:[($W|map(select(.pid!=null and .v>0))|group_by(.pid)[] | {pid:.[0].pid, w:(map(.v)|add), lft:(map(select(.ft and .mb*.sg>0)|.v)|add // 0), trp:(map(select(.mb*.sg<0)|.v)|add // 0)})], bx:[$nm|to_entries[]|{pid:.key, n:.value.n, t:.value.t, pts:.value.pts, min:.value.min}]}' > /workspace/master-betting/research/claude_architect/reports/CLA-529_scripts/nba_end.jsonl
```

Fields: `m2` = home minus away after the last Q4 play with at least 120 s left; `mr` = margin after the last Q4 play; window = period ≥ 4 and clock ≤ 120 s (includes the last 2:00 of each overtime). `wpts`, `lft` (leader free-throw points), `lfta`, `tr` (points scored while trailing) are `[home, away]`. Trap: `from_entries` with `{k: …}` keys failed with "Cannot use null as object key" on this jq; use `{key, value}`.

## P2: NBA player-game table

```
jq -c '. as $g | (reduce .pl[] as $p ({}; .[$p.pid] = $p)) as $W | .bx[] | select(.min > 0) | {g:$g.g, d:($g.d[0:10]), pid, nk:(.n|ascii_downcase|gsub("[^a-z]";"")), t, home:(.t == $g.h), pts, min, w:($W[.pid].w // 0), lft:($W[.pid].lft // 0), trp:($W[.pid].trp // 0), l2:($g.m2|fabs)}' /workspace/master-betting/research/claude_architect/reports/CLA-529_scripts/nba_end.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-529_scripts/nba_pg.jsonl
```

## P3: NCAAF end-game window per game

`data/raw/cfb/summary/` also holds `*.receipt.json` files; the glob `*[0-9].json` skips them.

```
cat /workspace/master-betting/data/raw/cfb/summary/*[0-9].json | jq -c 'select(.header != null) | (.header.competitions[0]) as $c | [.drives.previous[]?.plays[]? | (.clock.displayValue // "0") as $cl | (if ($cl|test(":")) then ($cl|split(":")|(.[0]|tonumber)*60+(.[1]|tonumber)) else ($cl|tonumber) end) as $s | {p:.period.number, s:$s, ma:(((.homeScore // 0)|tonumber) - ((.awayScore // 0)|tonumber)), tot:(((.homeScore // 0)|tonumber) + ((.awayScore // 0)|tonumber)), kn:((.text // "")|test("kneel|Kneel"))}] as $P | ($P|map(select(.p == 4 and .s >= 120))|last) as $a | ($P|map(select(.p == 4))|last) as $b | select($a != null and $b != null) | {g:.header.id, d:($c.date[0:10]), m2:$a.ma, mr:$b.ma, t2:$a.tot, tr:$b.tot, kneel:($P|map(select(.kn))|length), sp:(.pickcenter[0].spread // null), ou:(.pickcenter[0].overUnder // null)}' > /workspace/master-betting/research/claude_architect/reports/CLA-529_scripts/cfb_end.jsonl
```

## Analysis passes (inline `jq -s`; outputs quoted in the report)

| Report section | Input | Program core |
|---|---|---|
| §3.2 mechanism and spread table | `cat CLA-077_scripts/nba_games.jsonl nba_end.jsonl` | join on `g`; buckets of abs(`m2`) {0–2, 3–9, 10+} and abs(close spread) {<4, 4–8, 8+}; means of window points, leader FT, FTA, fouls, total − close |
| §3.2 persistence and counterfactual | `cat nba_pg.jsonl CLA-077_scripts/nba_legs.jsonl` | date-ordered `reduce` builds strictly prior `wpg`/`lpg`; Pearson r on rows with ≥ 5 prior games; legs joined on `gid + "|" + nk`; `cfw` = grade with `pts − w`, `cfl` = grade with `pts − lft` |
| §3.2 L3 terciles | same | tercile cuts of `wpg` over joined legs with an ask; `gap = mean(hit − ask)`, `z = gap / sqrt(mean(ask(1 − ask)) / n)`; halves split at 2026-12-15 |
| §3.2 / §3.3 / §3.4 walk-forward tails | `nba_games.jsonl`; `CLA-061_scripts/feat.jsonl`; `data/raw/nfl_games.csv` | `def wf($tr; $te; k)`: pooled train rate `pp`; bucket rate `(hits + 20·pp)/(n + 20)`; per-test-game paired Brier difference; mean and SE = sd/√n |
| §3.2 / §3.3 margin change | `nba_end.jsonl`; `CLA-061_scripts/pbp_marks.jsonl` | leader's margin at end of regulation minus at 2:00, by lead bucket {1–3, 4–6, 7–9, 10–14, 15+} |
| §3.3 mechanism | `cat CLA-061_scripts/feat.jsonl CLA-061_scripts/pbp_marks.jsonl` | join on `id`; `late = sum(reg) − sum(m2)`; buckets of abs lead at 2:00 and of `sp` |
| §3.4 NFL | `data/raw/nfl_games.csv` via `jq -R -s` split on lines and commas | columns 1 season, 4 gameday, 8 away score, 10 home score, 12 result, 14 overtime, 26 spread_line, 29 total_line; seasons ≥ 2010, gameday < 2026-12-24 |
| §3.5 NCAAF | `cfb_end.jsonl` | by abs(`m2`) bucket: late points `tr − t2`, leader margin change, ±7 changes, kneel share |
| §3.6 MLB | `CLA-046_scripts/sbr_clean.jsonl` | home −1.5 cover vs `rlp` (de-vigged); `rl = +1.5` rows graded as home +1.5; by season and favourite side; overs vs `tp` by `mlc` bucket; pushes dropped |

Trap found while writing these: in jq, `r(map(select(…))|length/(length))` divides the filtered length by itself (the pipe binds lower than the call argument). Write `r((map(select(…))|length)/length)`. The first NFL and NCAAB tail passes printed 100% for every tail rate because of this; the report uses the corrected passes.
