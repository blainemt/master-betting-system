# CLA-613 scripts: NHL live shot-state integration (jq only)

Run from the repo root with absolute paths. No `cd`, no shell variables, and no SQLite, parquet or network access. Dec 27+ games are dropped inside step R1, by Pacific date.

`O` below stands for `/workspace/master-betting/research/claude_architect/reports/CLA-613_scripts`; type it out in full, because the runner refuses variables.

## Files

| File | Rows | What it holds |
|---|---|---|
| `pp.jsonl` | 11,412 | One row per skater-game (ESPN grading summaries, Oct 28–Dec 26). Per-period arrays `s` (SOG incl. goals), `b` (blocked as shooter), `m` (missed), `g` (goals), indexed P1/P2/P3/OT. Box `bs` (= ESPN `S`, the true SOG), `bsm`, `bg`, `toi`. `sc` = [home, away] score at the end of P1–OT. `pe` = period-end wallclocks. DK `ou`/`sp`/`hml`/`aml` |
| `asof.jsonl` | 11,412 | `pp` + strictly-prior cumulatives `pn ps pat pb pm pg ptoi` |
| `goals.jsonl` | 317 | Goal plays (period, scorer, assisters, wallclock), period start/end wallclocks, final score |
| `asof2.jsonl` | 11,412 | `asof` + per-period assists `ap`, prior assists `ppa`, team SOG/attempts after P1/P2 (`ts`, `ta`), own/opponent goals after P1/P2 (`tg`, `og`) |
| `live_pred.jsonl` | 13,338 | L1 walk-forward test rows (k = 1, 2), with `mu` for models M0–M5; `B` = betas on the first row of each fold |
| `res_L1_brier.jsonl` | 1 | L1 Brier table |
| `live_gp_pred.jsonl` | about 22,900 | L2 test rows for goals (`t: g`) and points (`t: p`) |
| `res_L2_goal_points.jsonl` | 1 | L2 Brier table |
| `gm.jsonl` | 317 | Game table: DK total, goals after P1/P2/final, game SOG/attempts/blocked after P1/P2 |
| `cla613_nhl_live_shot_gate.py` | — | Python prototype, **unexecuted** (python refused in this runner) |

Validation: play-by-play SOG = box `S` on 11,406 of 11,412 rows. ESPN's box column labelled `SOG` is not shots on goal (it matches on only 3,139 rows).

Trap: the earlier NHL-01 source `research/nhl/cos050_cos051_2026-12-22/phys/pbp/` no longer exists on disk. ESPN athlete IDs are not NHL API IDs, so there is no join to `data/predictions` without a name + date map.

## Programs (verbatim, one line each)

### R1 extract → `pp.jsonl`
```
cat /workspace/master-betting/data/raw/grading/espn_nhl_*.json | jq -c '.header.competitions[0] as $c | ((($c.date[0:16] + ":00Z") | fromdateiso8601) - 28800 | strftime("%Y-%m-%d")) as $d | select($d < "2026-12-27") | ([$c.competitors[] | select(.homeAway == "home") | .team.abbreviation] | first) as $h | ([$c.competitors[] | select(.homeAway == "away") | .team.abbreviation] | first) as $a | (.pickcenter // [] | first) as $pk | [.plays[] | select(.type.text == "Shot" or .type.text == "Goal" or .type.text == "Missed" or .type.text == "Blocked") | {ty: .type.text, p: .period.number, sh: ([.participants[]? | select(.type == "shooter" or .type == "scorer") | .athlete.id] | first)}] as $S | . as $G | [1,2,3,4] | map(. as $p | [$G.plays[] | select(.period.number == $p)] | last | if . == null then null else [.homeScore, .awayScore] end) as $SC | ([$G.plays[] | select(.type.text == "Period End") | {p: .period.number, w: .wallclock}]) as $PE | ([$G.plays[0].wallclock] | first) as $w0 | $G.boxscore.players[] | .team.abbreviation as $t | .statistics[] | select(.name == "forwards" or .name == "defenses") | (if .name == "forwards" then "F" else "D" end) as $pos | .labels as $L | .athletes[] | .athlete.id as $id | ([$L, .stats] | transpose | map({key: .[0], value: .[1]}) | from_entries) as $B | [$S[] | select(.sh == $id)] as $M | {gid: $G.header.id, d: $d, h: $h, a: $a, t: $t, hm: ($t == $h), pid: $id, nm: .athlete.displayName, pos: $pos, toi: ($B.TOI // "0:00" | split(":") | (.[0] | tonumber) + (.[1] | tonumber) / 60), bs: ($B.S | tonumber? // null), bsog: ($B.SOG | tonumber? // null), bsm: ($B.SM | tonumber? // null), bg: ($B.G | tonumber? // null), s: ([1,2,3,4] | map(. as $p | [$M[] | select(.p == $p and (.ty == "Shot" or .ty == "Goal"))] | length)), b: ([1,2,3,4] | map(. as $p | [$M[] | select(.p == $p and .ty == "Blocked")] | length)), m: ([1,2,3,4] | map(. as $p | [$M[] | select(.p == $p and .ty == "Missed")] | length)), g: ([1,2,3,4] | map(. as $p | [$M[] | select(.p == $p and .ty == "Goal")] | length)), sc: $SC, pe: $PE, w0: $w0, ou: $pk.overUnder, sp: $pk.spread, hml: $pk.homeTeamOdds.moneyLine, aml: $pk.awayTeamOdds.moneyLine}' > O/pp.jsonl
```

### R2 as-of → `asof.jsonl`
```
jq -s -c 'map(select(.toi > 0)) | group_by(.pid) | map(sort_by(.d) | . as $R | reduce range(0; length) as $i ({acc: {n: 0, s: 0, at: 0, b: 0, m: 0, g: 0, toi: 0}, out: []}; ($R[$i]) as $r | .out += [$r + {pn: .acc.n, ps: .acc.s, pat: .acc.at, pb: .acc.b, pm: .acc.m, pg: .acc.g, ptoi: .acc.toi}] | .acc.n += 1 | .acc.s += ($r.s | add) | .acc.at += (($r.s | add) + ($r.b | add) + ($r.m | add)) | .acc.b += ($r.b | add) | .acc.m += ($r.m | add) | .acc.g += ($r.g | add) | .acc.toi += $r.toi) | .out[]) | .[]' O/pp.jsonl > O/asof.jsonl
```

### R3 goals → `goals.jsonl`
```
cat /workspace/master-betting/data/raw/grading/espn_nhl_*.json | jq -c '.header.competitions[0] as $c | ((($c.date[0:16] + ":00Z") | fromdateiso8601) - 28800 | strftime("%Y-%m-%d")) as $d | select($d < "2026-12-27") | {gid: .header.id, d: $d, A: [.plays[] | select(.type.text == "Goal") | {p: .period.number, as: [.participants[]? | select(.type == "assister") | .athlete.id], gs: ([.participants[]? | select(.type == "scorer") | .athlete.id] | first), w: .wallclock}], PE: [.plays[] | select(.type.text == "Period End" or .type.text == "Period Start") | {ty: .type.text, p: .period.number, w: .wallclock}], fin: [$c.competitors[] | {ha: .homeAway, s: (.score | tonumber)}]}' > O/goals.jsonl
```

### R4 as-of with assists and team state → `asof2.jsonl`
```
cat O/goals.jsonl O/asof.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, R: []}; if ($r | has("A")) then .G[$r.gid] = $r else .R += [$r] end) | .G as $G | .R | map(. as $r | ($G[$r.gid].A // []) as $A | . + {ap: ([1, 2, 3, 4] | map(. as $p | [$A[] | select(.p == $p and (.as | index([$r.pid]) != null))] | length))}) | group_by(.gid + "|" + .t) | map((map(.s[0]) | add) as $ts1 | (map(.s[0] + .b[0] + .m[0]) | add) as $ta1 | ((map(.s[0] + .s[1]) | add)) as $ts2 | (map(.s[0] + .b[0] + .m[0] + .s[1] + .b[1] + .m[1]) | add) as $ta2 | map(. + {ts: [$ts1, $ts2], ta: [$ta1, $ta2]})) | flatten | group_by(.pid) | map(sort_by(.d) | . as $R | reduce range(0; length) as $i ({pa: 0, out: []}; .out += [$R[$i] + {ppa: .pa}] | .pa += ($R[$i].ap | add)) | .out[]) | .[] | (if .hm then [.sc[0][0], .sc[1][0]] else [.sc[0][1], .sc[1][1]] end) as $tg | (if .hm then [.sc[0][1], .sc[1][1]] else [.sc[0][0], .sc[1][0]] end) as $og | . + {tg: $tg, og: $og}' > O/asof2.jsonl
```

### L1 walk-forward SOG → `live_pred.jsonl`
Gauss-Jordan OLS (`gj`, `ols`); models `X($m)` M0–M5; folds Nov 16 / Dec 1 / Dec 13 / Dec 27:
```
jq -s -c 'def gj: reduce range(0; length) as $i (.; (.[$i][$i]) as $p | .[$i] = (.[$i] | map(. / $p)) | . as $M | reduce range(0; length) as $j (.; if $j == $i then . else (.[$j][$i]) as $q | .[$j] = ([.[$j], $M[$i]] | transpose | map(.[0] - $q * .[1])) end)); def ols: (.[0].x | length) as $n | . as $R | [range(0; $n) as $i | [range(0; $n) as $j | ($R | map(.x[$i] * .x[$j]) | add)] + [($R | map(.x[$i] * .y) | add)]] | gj | map(last); def X($m): if $m == 0 then [1, .lam * .f, .dd * .f] elif $m == 1 then [1, .lam * .f, .dd * .f, .a * .f] elif $m == 2 then [1, .lam * .f, .dd * .f, .x * .f] elif $m == 3 then [1, .lam * .f, .dd * .f, .a * .f, .x * .f] elif $m == 4 then [1, .lam * .f, .dd * .f, .x * .f, .bl * .f, .ms * .f] else [1, .lam * .f, .dd * .f, .a * .cp * .f] end; map(select(.pn >= 5)) | map(. as $r | (if .pos == "F" then [1.641, 3.194, 0.5138] else [1.284, 3.022, 0.4250] end) as $mu | (($r.ps + 5 * $mu[0]) / ($r.pn + 5)) as $lam | (($r.ps + 20 * $mu[2]) / ($r.pat + 20)) as $cp | [1, 2] | map(. as $k | {k: $k, gid: $r.gid, d: $r.d, pos: $r.pos, pid: $r.pid, nm: $r.nm, x: ($r.s[0:$k] | add), a: (($r.s[0:$k] | add) + ($r.b[0:$k] | add) + ($r.m[0:$k] | add)), bl: ($r.b[0:$k] | add), ms: ($r.m[0:$k] | add), rem: ($r.s[$k:] | add), lam: $lam, cp: $cp, f: ((3 - $k) / 3), dd: (if $r.pos == "D" then 1 else 0 end)}) | .[]) | . as $A | [["2026-11-16", "2026-12-01"], ["2026-12-01", "2026-12-13"], ["2026-12-13", "2026-12-27"]] as $C | [1, 2][] as $k | range(0; 3) as $fo | ($C[$fo]) as $c | ($A | map(select(.k == $k and .d < $c[0]))) as $tr | ($A | map(select(.k == $k and .d >= $c[0] and .d < $c[1]))) as $te | ([range(0; 6) as $m | ($tr | map({x: X($m), y: .rem}) | ols)]) as $B | $te[] | . as $t | . + {fo: $fo, mu: [range(0; 6) as $m | ([X($m), $B[$m]] | transpose | map(.[0] * .[1]) | add | if . < 0.02 then 0.02 else . end)], ntr: ($tr | length), B: (if $t.gid == $te[0].gid and $t.pid == $te[0].pid then $B else null end)}' O/asof.jsonl > O/live_pred.jsonl
```

### L1 scoring → `res_L1_brier.jsonl`
Poisson tail `pt`; events E1/E2/E3; paired ΔBrier against M0 with game-clustered SE:
```
jq -s -c 'def pt($mu; $j): if $j <= 0 then 1 else 1 - ([range(0; $j) as $i | ($mu | pow(.; $i)) * ((0 - $mu) | exp) / ([range(1; $i + 1)] | reduce .[] as $z (1; . * $z))] | add) end; def ev($e): if $e == 1 then {j: 1, ok: true, y: (if .rem >= 1 then 1 else 0 end)} elif $e == 2 then {j: (2 - .x), ok: (.x < 2), y: (if .x + .rem >= 2 then 1 else 0 end)} else {j: (3 - .x), ok: (.x < 3), y: (if .x + .rem >= 3 then 1 else 0 end)} end; [.[] | . as $r | [1, 2, 3][] as $e | ($r | ev($e)) as $v | select($v.ok) | {k: $r.k, e: $e, g: $r.gid, y: $v.y, b: [$r.mu[] | (pt(.; $v.j) - $v.y) | . * .], p0: pt($r.mu[0]; $v.j)}] | group_by([.k, .e]) | map(. as $G | ($G | length) as $n | {k: .[0].k, e: .[0].e, n: $n, games: ($G | map(.g) | unique | length), hit: (($G | map(.y) | add) / $n | . * 1000 | round / 1000), p0: (($G | map(.p0) | add) / $n | . * 1000 | round / 1000), brier0: (($G | map(.b[0]) | add) / $n | . * 100000 | round / 100000), d: [range(1; 6) as $m | ($G | map(.b[$m] - .b[0])) as $D | ($D | add / $n) as $mn | ($G | group_by(.g) | map((map(.b[$m] - .b[0]) | add) - ($mn * length)) | map(. * .) | add | sqrt / $n) as $se | {m: $m, dB: ($mn * 100000 | round), se: ($se * 100000 | round)}]})' O/live_pred.jsonl > O/res_L1_brier.jsonl
```
The calibration bands (L1b), silent-shooter cells (L1c), fold residuals and TOI mechanism tables in the report are one-line `group_by` passes over `live_pred.jsonl` / `asof2.jsonl`. Their bodies follow the same pattern: filter `x == 0`, bucket `a` and `lam`, and compare the hit rate with `1 - exp(-mu[0])`.

### L2 goals and points → `live_gp_pred.jsonl`
Same `gj`/`ols`. `X($m) = [1, r·f, dd·f] + {[], a·f, x·f, ta·f, ts·f, gs·f}[m]`. Rows are kept only with 0 goals (t = g) or 0 points (t = p) so far. `r` is shrunk with k = 5 to the full-sample position means. Scoring uses `1 - exp(-mu)` and the same clustered-SE block, plus a `no90` band (`p0 < 0.1`).

### L3 game table → `gm.jsonl`
```
jq -s -c 'group_by(.gid) | map(. as $P | (map(select(.hm)) | .[0]) as $h | {gid: .[0].gid, d: .[0].d, ou: .[0].ou, sp: .[0].sp, hml: .[0].hml, g1: (.[0].sc[0] | add), g2: (.[0].sc[1] | add), fin: ((if .[0].sc[3] != null then .[0].sc[3] else .[0].sc[2] end) | add), s1: (map(.s[0]) | add), a1: (map(.s[0] + .b[0] + .m[0]) | add), b1: (map(.b[0]) | add), s2: (map(.s[0] + .s[1]) | add), a2: (map(.s[0] + .b[0] + .m[0] + .s[1] + .b[1] + .m[1]) | add), b2: (map(.b[0] + .b[1]) | add)}) | .[]' O/asof2.jsonl > O/gm.jsonl
```
Final = end-of-OT score (shootout goal excluded).

### L4 in-game Kalshi totals at the intermissions
```
cat O/gm.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-075_scripts/kq_join.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, Q: []}; if ($r | has("s1")) then .G[$r.gid] = $r elif ($r.l == "nhl" and $r.m == "TOTAL") then .Q += [$r] else . end) | .G as $G | .Q | map(select((.sr <= 2400 and .sr >= 2280 and .per <= 2) or (.sr <= 1200 and .sr >= 1080 and .per <= 3)) | . + {st: (if .sr > 1500 then 1 else 2 end), mid: ((.yb + .ya) / 2), y: (if (.fh + .fa) > .k then 1 else 0 end)} | select(.mid > 0.04 and .mid < 0.96)) | group_by([.e, .st, .k]) | map(min_by(.t)) | … (residual by P1-SOG above/below mean, side ≥ 85c calibration)'
```
`kq_join.e` is the ESPN event id, the same key as `pp.gid`. The tape score equals the ESPN period score on 149 of 149 joined rows.

## Prototype

`cla613_nhl_live_shot_gate.py` is stdlib only and has an `if __name__ == "__main__"` smoke test. It has never been run. Before relying on it, check parity against `live_pred.jsonl` rows, using the `M0_BETA` constants for the last fold.
