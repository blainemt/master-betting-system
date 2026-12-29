# CLA-599 scripts: 8+ defender box rate (NFL-09) × live sharp-market integration

Written 2026-12-28 (04:38–about 05:15 PT) by Claude Architect worker 7. `python3` needed approval in this runner and was not run, so every number in the report came from the single-line `jq` programs below, run with absolute paths. `box_rate_live_gate.py` is a prototype that has **not been executed**.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`. No SQLite file was opened. All outcome rows are from games before 2026-12-27 PT. The first extract pass (P1) read 89 ESPN files, including 8 games on Dec 27 (PT). Only aggregate carry counts from that pass were printed (total rush plays, game count, date range, top-5 rusher carry counts). No result from those games was looked at. P1b then deleted those rows, and the file holding them was removed.

## Inputs (read-only)

| File | Use |
|---|---|
| `data/raw/grading/espn_nfl_*.json` | 2026 play-by-play (drives → plays: type, text, period, clock, wallclock, score), header teams, `pickcenter` spread/total |
| `R/CLA-593_scripts/plays_pre27.jsonl` | ESPN event id → NFL week lookup (`id`, `wk`) |
| `R/CLA-135_scripts/legs135.jsonl` | 31,486 walk-forward rushing leg rows 2022–2026 (CLA-081 `p2` as `q`, class `c`, rung `k`, outcome `y`, box `x`) |
| `R/CLA-225_scripts/legs225c.jsonl` | 2023–2025 rushing legs with week-centred opponent stacked-box rate `d8z` (decoded COS-061 parquet) |
| `R/CLA-591_scripts/ev_lines.jsonl` | Odds API consensus open (2–8 days out) and close (≤ 30 min) spread and total per event, 2020–2023 seasons |
| `R/CLA-312_scripts/ctx.json` | team-game expected-starter flag `ok` (listed starter = as-of expected starter) |
| `R/CLA-081_scripts/feat.jsonl` | RB vacancy features `vac` (any 10%+ carry-share RB absent) and `vacf` (absent but played the previous game) |
| `R/CLA-407_scripts/dec_nfl_legs_v2.jsonl` | 864 December NFL Kalshi ticket-legs with PRE/LIVE timing |

## Outputs

| File | Rows | Content |
|---|---:|---|
| `rush_plays_pre27.jsonl` | 4,432 | Rush plays from 81 games, Oct 22 – Dec 26 2026 PT: rusher, yards, period, Shotgun flag, kneel, scramble, TD |
| `ph.jsonl` | 785 | Rusher-game first/second-half carries and yards, first-half Shotgun carries |
| `ht_legs.jsonl` | 1,745 | 2026 rushing legs (79 games, 292 rusher-games) joined to halftime state |
| `ht_rows.jsonl` | 1,610 | Legs still undecided at halftime, with model features |
| `h1_cells.json` | — | Halftime cells (report §3.2) |
| `h2_walkforward.json` | — | Halftime offset-logit walk-forward, M1/M2/M3 (report §3.3) |
| `h3_volume_split.json` | — | Halftime volume cells by week split (report §3.2) |
| `h4_m1_coefs.json` | — | M1 coefficients used in the prototype |
| `steam_legs23.jsonl` | 2,745 | 2023 rushing legs with `d8z` and open/close margin, ITT and total |
| `s1_steam_box.json` | — | Box vs move correlations and move × box cells (report §3.4) |
| `steam_legs2223.jsonl` | 12,672 | 2022–2023 rushing legs with open/close lines (no box filter) |
| `s2_move_by_season.json` | — | Move-direction cells by season (report §3.4) |
| `i1_qb_change.json` | — | Rushing legs by own/opponent QB-change flag (report §3.5) |
| `i2_vacancy.json` | — | Rushing legs by RB teammate vacancy (report §3.5) |
| `box_rate_live_gate.py` | — | Shadow gate prototype (not executed) |

## Programs (as run; paths shortened to `R/`, `D/` = `data/raw/grading/`)

**P1 rush plays** (then P1b drops Dec 27+ PT games; the unfiltered file was deleted)
```
cat D/espn_nfl_*.json | jq -c '(.header.competitions[0]) as $c | ($c.competitors | map(select(.homeAway=="home"))[0].team.abbreviation) as $h | ($c.competitors | map(select(.homeAway=="away"))[0].team.abbreviation) as $a | ($c.date) as $dt | (.header.id) as $id | (.pickcenter[0].spread // null) as $sp | (.pickcenter[0].overUnder // null) as $ou | .drives.previous[]? | (.team.abbreviation) as $tm | .plays[]? | select((.type.text == "Rush" or .type.text == "Rushing Touchdown") and ((.text // "") | test("No Play") | not)) | (.text | gsub("^(\\([^)]*\\) ?)+"; "")) as $t | {id: $id, dt: $dt, h: $h, a: $a, sp: $sp, ou: $ou, tm: $tm, per: .period.number, clk: .clock.displayValue, wc: .wallclock, hs: .homeScore, as: .awayScore, r: ($t | split(" ")[0]), y: .statYardage, sg: (.text | test("Shotgun")), kn: ($t | test("kneels")), sc: ($t | test("scrambles")), td: (.type.text == "Rushing Touchdown")}' > R/CLA-599_scripts/rush_plays.jsonl
jq -c 'select((((.dt | sub("Z";":00Z") | fromdateiso8601) - 28800) | strftime("%Y-%m-%d")) < "2026-12-27") | . + {dpt: (((.dt | sub("Z";":00Z") | fromdateiso8601) - 28800) | strftime("%Y-%m-%d"))}' rush_plays.jsonl > rush_plays_pre27.jsonl
```

**P2 rusher-halves**
```
cat R/CLA-593_scripts/plays_pre27.jsonl rush_plays_pre27.jsonl | jq -c -n 'reduce inputs as $r ({w:{}, p:[]}; if ($r|has("cls")) then .w[$r.id] = $r.wk else .p += [$r] end) | .w as $W | .p | map(. + {wk: $W[.id]}) | group_by(.id + "|" + .tm + "|" + .r) | map(. as $g | $g[0] as $f | ($g | map(select(.per <= 2))) as $h1 | ($g | map(select(.per >= 3))) as $h2 | {id: $f.id, wk: $f.wk, dpt: $f.dpt, tm: $f.tm, opp: (if $f.tm == $f.h then $f.a else $f.h end), home: ($f.tm == $f.h), sp: $f.sp, ou: $f.ou, r: $f.r, nk: ($f.r | ascii_downcase | gsub("[^a-z.]"; "") | (.[0:1] + (split(".") | last))), c1: ($h1 | map(select(.kn | not)) | length), y1: ($h1 | map(.y) | add // 0), c2: ($h2 | map(select(.kn | not)) | length), y2: ($h2 | map(.y) | add // 0), sg1: ($h1 | map(select(.sg)) | length), sc: ($g | map(select(.sc)) | length)}) | .[]' > ph.jsonl
```

**P3 join to 2026 legs** (key week | team (LAR→LA, WSH→WAS) | first initial + last name, suffixes dropped)
```
cat R/CLA-599_scripts/ph.jsonl R/CLA-135_scripts/legs135.jsonl | jq -c -n 'def fix: {"LAR":"LA","WSH":"WAS"}[.] // .; def nkey: ascii_downcase | gsub("[^a-z ]"; "") | split(" ") | map(select(. != "" and . != "jr" and . != "sr" and . != "ii" and . != "iii" and . != "iv")) | (.[0][0:1] + last); reduce inputs as $r ({h:{}, l:[]}; if ($r|has("c1")) then .h[($r.wk|tostring) + "|" + ($r.tm|fix) + "|" + $r.nk] = $r elif ($r.s == 2026 and ($r|has("c"))) then .l += [$r] else . end) | .h as $H | .l[] | . as $l | $H[($l.w|tostring) + "|" + $l.tm + "|" + ($l.nm|nkey)] as $p | select($p != null) | {g: $l.g, id: $p.id, w: $l.w, dpt: $p.dpt, tm: $l.tm, nm: $l.nm, c: $l.c, k: $l.k, q: $l.q, y: $l.y, x: $l.x, fav: $l.fav, vol4: $l.vol4, md8: $l.md8, home: $p.home, c1: $p.c1, y1: $p.y1, c2: $p.c2, y2: $p.y2, sg1: $p.sg1, xe: ($p.y1 + $p.y2)}' > R/CLA-599_scripts/ht_legs.jsonl
```
Check: 1,745 legs, 79 games; play-text yards equal box yards on 1,051 (60%) and are within 2 yards on 1,302 (75%). Labels `y` come from the box, so text noise only affects the halftime state.

**P4 persistence** (team: 8+ non-kneel, non-scramble rushes in each half; rusher: carries ≥ 3 in H1, YPC needs ≥ 5 in each half). `corr` is Pearson with SE 1/√(n−3).
```
jq -s -c 'def corr($a; $b): ... ; (map(select(.kn|not))) as $P | ($P | group_by(.id+"|"+.tm) | map({h1: map(select(.per<=2 and (.sc|not))), h2: map(select(.per>=3 and (.sc|not)))}) | map(select((.h1|length) >= 8 and (.h2|length) >= 8)) | map({ypc1, ypc2, sg1, sg2, n1, n2})) as $T | {team_ypc, team_sg, team_carries, sg1_vs_ypc2}' rush_plays_pre27.jsonl
jq -s -c 'def corr(...); (map(select(.c1 >= 5 and .c2 >= 5))) as $A | (map(select(.c1 >= 3))) as $B | {ypc, carries, yards, ypc1_vs_c2}' ph.jsonl
```
(`corr` body: `($a|length) as $n | ($a|add/$n) as $ma | ($b|add/$n) as $mb | ([range(0;$n)] | map(($a[.]-$ma)*($b[.]-$mb)) | add) as $cv | ($a|map((.-$ma)*(.-$ma))|add) as $va | ($b|map((.-$mb)*(.-$mb))|add) as $vb | {n:$n, r: (($cv/(($va*$vb)|sqrt))*1000|round/1000), se: ((1/(($n-3)|sqrt))*1000|round/1000)}`.)

**P5 halftime cells** (`cl` = hit − q with SE clustered by game)
```
def cl: (group_by(.id) | map({a: (map(.y - .q)|add), n: length})) as $C | (($C|map(.n)|add)) as $N | (($C|map(.a)|add)/$N) as $m | {n: $N, g: ($C|length), hit: ((map(.y)|add)/$N*1000|round/1000), q: ((map(.q)|add)/$N*1000|round/1000), d_pp: ($m*1000|round/10), se_pp: ((($C|map((.a - $m*.n)*(.a - $m*.n))|add)|sqrt)/$N*1000|round/10)};
```
Groups: YESfloor = F75 + F87, NOceil = C90 + C97, M50, B100. State `clr` = y1 ≥ k. Volume ratio `cr` = c1 / (vol4/2 + 0.5); bins < 0.75, 0.75–1.25, ≥ 1.25. YPC bins (c1 ≥ 4) < 3, 3–5, ≥ 5. Checks: `y` agrees with `x ≥ k` (YES) and `x < k` (NO) on every row.

**P6 halftime model rows**
```
jq -c 'select(.y1 < .k) | ([[.q, 0.01]|max, 0.99]|min) as $q | {id, w, c, k, y, q: $q, o: (($q/(1-$q))|log), grp: (if (.c|test("^C")) then "NO" else "YES" end), need: ((.k - .y1)/.k), lc: (((.c1+1)/(((.vol4 // 10)/2)+1))|log), ypcs: (((.y1 + 12)/(.c1 + 3)) - 4), sgs: (((.sg1 + 1)/(.c1 + 2)) - 0.4)}' ht_legs.jsonl > ht_rows.jsonl
```

**P7 walk-forward offset logit** (Newton 20 steps, ridge 0.5 on the diagonal, train weeks ≤ 11 or ≤ 12, test later weeks). M1 = [1, need, lc]; M2 = M1 + ypcs (live box-resistance proxy); M3 = M1 + sgs (Shotgun share). `dse` = mean Brier difference with game-clustered SE. The full program is the one in the session log; its helpers are:
```
def sig: 1/(1+((0 - .)|exp));
def gj($A; $b): (Gauss-Jordan without pivoting)
def fit($R): reduce range(0;20) as $it (zeros; Newton step with H + 0.5 I)
def pr($b): . as $r | ($r.o + ([range(0;$b|length)] | map($b[.] * $r.x[.]) | add)) | sig;
def dse($T; $a; $b): (group_by(.id) | per-game sum of squared-error differences) -> {d, se}
```
P7b refits M1 on weeks ≤ 11 and on all weeks, giving `h4_m1_coefs.json`.

**P8 steam × box (2023)**: join `legs225c` (s = 2023, d8z non-null) to `ev_lines` on season | away | home, where season = year if month ≥ 8 else year − 1. Team margin = −(home sign)·spread. ITT = total/2 + margin/2. Check: closing margin equals the nflverse `fav` within 0.5 on 2,680 of 2,745 legs. Move bins: margin move ≥ +1 "with", ≤ −1 "against", else flat. Box terciles: d8z ≤ −0.45 light, ≥ 0.45 heavy.

**P9 move by season (2022–2023, all legs)**: same join on `legs135`. 12,672 legs; `fav` agrees on 12,048.

**P10 QB change**: `ctx.json[g|tm].ok` for own and opponent; weeks ≥ 3; 2022–2026.

**P11 RB vacancy**: `feat.jsonl` RB rows keyed g|pid. Fresh = `vacf` ≥ 0.10, old = `vac` ≥ 0.10 and not fresh.

## Traps found

- The ESPN grading folder includes Dec 27 games (UTC dates up to 2026-12-27T21:25Z). Filter on the **Pacific** date: a Saturday night game has a UTC date of the next day.
- ESPN team codes `LAR`, `WSH` vs nflverse `LA`, `WAS`.
- jq: `[A|length, (B)]` parses as `A | (length, B)`. Write each element as its own parenthesised expression.
- jq: in `map(. as $k | …) | (if $j == . …)`, the `if` runs on the whole array. Put the per-element term inside the map.
- On the 2023 box subset, breakouts after a move against the team hit 2.9% vs 10.4% rated (z −4.1). On all 2023 legs the same cell is −1.6 pp and flat legs are −2.2 pp. The subset cell was an artefact of the box-covered games. Re-run any box-subset finding on the full leg set.
