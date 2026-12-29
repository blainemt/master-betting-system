# CLA-617 scripts: live and sharp-market integration of pregame projected PP1 unit changes (NHL-05)

Built 2026-12-28, 05:25–05:45 AM PT by Claude Architect Worker 5. Report: `../cla-617_live_and_sharp_market_integration_pregame_projected_pp1_unit.md`.

Research and shadow only. No bet, RFQ, stake, probability or production file was touched. No SQLite database was opened. `python3` was refused in this runner ("requires approval"), so every number came from the inline `jq` programs below. The Dec 27+ holdout is excluded (every program filters `sd` below `2026-12-27` or reads inputs that end on Dec 26).

Paths: `R` = `research/claude_architect/reports`, `S` = this folder. Each program was pasted inline on one line; line breaks below are for reading only.

## Data files

| File | Rows | Content |
|---|---|---|
| `j617.jsonl` | 1,508 | CLA-338 `panel338.jsonl` tracked legs (`src == "trk"`, Dec 3–17) joined on ticker + side to CLA-090 `legs_fl.jsonl`: first mid `fm`, last pregame mid `lm`, model `c0`/`c1`, hours before start of the first quote `ft_h`, last quote `lt_h` and the page capture `cap_h` |
| `book617.jsonl` | 254 | Odds API NHL points main-line (0.5) props from CLA-284 `book_props_nhl.jsonl`: devigged open (about 24 h before start) `po` and close `pc`, joined to CLA-338 `pt338.jsonl` player rows on PT date + letters-only name. Dec 16, 17, 26 only (the dates with both a page and an open snapshot) |
| `g617.jsonl` | 320 | ESPN NHL grading summaries, final games: goals with period, team, strength and participant keys; penalties with period and team. **Includes Dec 27 games; every consumer filters them out** |
| `live617.jsonl` | 1,892 | Tracked + Dec 26 NO points legs with pregame mid, PP1 class, player points by end of P1 (`s1`) and P2 (`s2`), final (`sf`), opponent non-fight penalties in P1–P2 (`op2`), team PP goals in P1–P2 (`ppg2`), and the naive re-price at the 1st (`pl1`) and 2nd (`pl2`) intermission |

`sf` matches the box score (`pts`) on 1,885 of 1,892 legs.

## Programs

### P1 build `j617.jsonl`
```
cat R/CLA-090_scripts/legs_fl.jsonl R/CLA-338_scripts/panel338.jsonl | jq -n -c '
reduce inputs as $r ({f: {}, p: []}; if ($r.s == "nhl") then .f[$r.tk + "|" + $r.sd] = $r elif ($r.src == "trk") then .p += [$r] else . end)
| .f as $F | .p[] | . as $p | ($F[$p.tk + "|" + $p.side]) as $q | select($q != null)
| ($q.tip | .[0:19] + "Z" | fromdateiso8601) as $tl | ($q.tip | .[19:22] | tonumber) as $off | ($tl - $off * 3600) as $tipu
| ($q.ft | .[0:19] + "Z" | fromdateiso8601 - $off * 3600) as $ftu | ($q.lt | .[0:19] + "Z" | fromdateiso8601 - $off * 3600) as $ltu
| {sd: $p.sd, tk: $p.tk, gk: $p.gk, side: $p.side, th: $p.th, t: $p.t, k: $p.k, chg: $p.chg, c153: $p.c153, proj: $p.proj, il: $p.il, inow: $p.inow,
   lead: $p.lead, age: $p.age, fm: $q.fm, lm: $q.lm, la: $q.la, c0: $q.c0, c1: $q.c1, n: $q.n, hit: $q.hit, pmid: $p.mid,
   ft_h: ((($tipu - $ftu) / 3600) * 100 | round / 100), lt_h: ((($tipu - $ltu) / 3600) * 100 | round / 100), cap_h: $p.lead}' > S/j617.jsonl
```

### P2 intraday Kalshi move and calibration by class (T1)
```
jq -s -c 'def cell: (length) as $n | (map(.gk)|unique|length) as $g | {n: $n, g: $g, hit: ((map(.hit)|add)/$n*1000|round/10), fm: ((map(.fm)|add)/$n*1000|round/10), lm: ((map(.lm)|add)/$n*1000|round/10), mv: ((map(.lm - .fm)|add)/$n*1000|round/10), mvse: (((map(.lm - .fm)|add)/$n) as $m | ((group_by(.gk) | map((map(.lm - .fm - $m)|add)) | map(.*.)|add|sqrt)/$n*1000|round/10)), bf: ((map(pow(.hit - .fm;2))|add)/$n*100000|round/100000), bl: ((map(pow(.hit - .lm;2))|add)/$n*100000|round/100000), res_l: ((map(.hit - .lm)|add)/$n*1000|round/10), res_lse: (((map(.hit - .lm)|add)/$n) as $m | (group_by(.gk)|map((map(.hit - .lm - $m)|add))|map(.*.)|add|sqrt)/$n*1000|round/10)};
map(select(.side=="no")) | {all: cell, by_chg: (group_by(.chg)|map({c: .[0].chg} + cell)), by_real: (map(select(.proj != null)) | group_by([.proj, .inow]) | map({proj: .[0].proj, inow: .[0].inow} + cell)), by_chg_real: (group_by([.chg, .inow]) | map({c: .[0].chg, inow: .[0].inow} + cell))}' S/j617.jsonl
```
(The `mvse` field in the first run was written with an unused `$s`/`$G` binding; the value is the same game-clustered SE.)

### P3 move size, direction and production refresh by class
```
jq -s -c 'map(select(.side=="no")) | group_by(.chg) | map((length) as $n | {c: .[0].chg, n: $n, dc: ((map(.c1 - .c0)|add)/$n*1000|round/10), c_moved: (map(select((.c1 - .c0)|fabs > 0.005))|length), mv2: (map(select((.lm - .fm)|fabs >= 0.02))|length), mv2dir: (map(select((.lm - .fm) >= 0.02))|length), c1: ((map(.c1)|add)/$n*1000|round/10), hit: ((map(.hit)|add)/$n*1000|round/10), bc1: ((map(pow(.hit - .c1;2))|add)/$n*100000|round/100000), blm: ((map(pow(.hit - .lm;2))|add)/$n*100000|round/100000), ft_cap: (map(select(.ft_h > .cap_h))|length)})' S/j617.jsonl
```

### P4 build `book617.jsonl` (T2 sharp books)
```
cat R/CLA-284_scripts/book_props_nhl.jsonl R/CLA-338_scripts/pt338.jsonl | jq -n -c '
def imp(a): if a > 0 then 100 / (a + 100) else (0 - a) / ((0 - a) + 100) end;
def fair: [.books | to_entries[] | .value | select(.alt == false and .o != null and .u != null) | (imp(.o)) as $io | (imp(.u)) as $iu | $io / ($io + $iu)] | if length == 0 then null else add / length end;
reduce inputs as $r ({b: {}, p: {}}; if ($r.fam != null) then (if ($r.fam == "sog") then . else (($r.tip - 28800 | strftime("%Y-%m-%d")) + "|" + ($r.player | ascii_downcase | gsub("[^a-z]"; "")) + "|" + $r.fam) as $key | ($r | fair) as $f | .b[$key][$r.kind] = $f | .b[$key].tip = $r.tip | .b[$key].snap_open = (if $r.kind == "open" then $r.snap else .b[$key].snap_open end) end) elif ($r.kd == "pl") then .p[$r.sd + "|" + $r.k] = $r else . end)
| .p as $P | .b | to_entries[] | (.key | split("|")) as $s | ($P[$s[0] + "|" + $s[1]]) as $q | select($q != null and .value.open != null and .value.close != null)
| {sd: $s[0], k: $s[1], fam: $s[2], po: (.value.open * 10000 | round / 10000), pc: (.value.close * 10000 | round / 10000), t: $q.t, eid: $q.eid, chg: $q.chg, proj: $q.proj, il: $q.il, inow: $q.inow, page: $q.page, lead: $q.lead, y: (if $s[2] == "points" then $q.pts elif $s[2] == "goals" then $q.g else $q.a end)}' > S/book617.jsonl
```
Summary passes: game-clustered mean of `pc - po`, `|pc - po|`, count of moves of 2 pp or more, and `y >= 1` minus `pc`, by `chg` and by `[proj, inow]` (same `cell` shape as P2 with `eid` as the cluster).

### P5 vacancy (injury/scratch) pass (T3)
```
cat R/CLA-338_scripts/pt338.jsonl S/j617.jsonl | jq -n -c 'reduce inputs as $r ({tg: {}, pl: {}, J: []}; if ($r.kd == "tg") then .tg[$r.sd + "|" + $r.t] = $r elif ($r.kd == "pl") then .pl[$r.sd + "|" + $r.t] += [$r.k] elif ($r.fm != null) then .J += [$r] else . end)
| .tg as $T | .pl as $P | [.J[] | select(.side == "no") | . as $j | ($T[$j.sd + "|" + $j.t]) as $g | ($P[$j.sd + "|" + $j.t] // []) as $dr
| (if $g.lu == null then null else ($g.lu | map(select(. as $x | $dr | index($x) | not)) | length) end) as $nvac | . + {nvac: $nvac, pp1inj: ($g.pp1inj // null | if type == "array" then length else . end), gap: $g.gap}]
| <cell as in P2, cluster gk> | {vac: (map(select(.nvac != null and .gap == 0))|group_by([(.nvac > 0), .chg])|map(...)), vac_any: (...)}'
```
A vacancy is a last-game PP1 member who did not dress tonight (`gap == 0` only).

### P6 build `g617.jsonl`
```
cat data/raw/grading/espn_nhl_*.json | jq -c 'select(.header != null and .plays != null) | (.header.competitions[0]) as $c
| ($c.competitors | map({key: (.team.id|tostring), value: .team.abbreviation}) | from_entries) as $tm | select(($c.status.type.completed // false) == true)
| {eid: .header.id, sd: ($c.date | .[0:16] + ":00Z" | fromdateiso8601 - 28800 | strftime("%Y-%m-%d")), teams: ($c.competitors | map(.team.abbreviation)),
   goals: [.plays[] | select(.type.text == "Goal") | {p: .period.number, tm: $tm[(.team.id // "") | tostring], st: (.strength.abbreviation // null), nm: [.participants[]? | .athlete.displayName | ascii_downcase | gsub("[^a-z]"; "")]}],
   pens: [.plays[] | select((.type.text // "") as $x | ["Blocked","Face Off","Giveaway","Goal","Hit","Missed","Period End","Period Start","Shot","Stoppage","Takeaway","End of Game","Shootout","Game End","Period Official","Official Challenge","Early Intermission Start","Early Intermission End","Shootout Complete"] | index($x) | not) | {p: .period.number, tm: $tm[(.team.id // "") | tostring], ty: .type.text}]}' > S/g617.jsonl
```
Reading the files with `jq -R 'fromjson?'` returns nothing (they are pretty-printed); stream them with plain `cat … | jq -c`.

### P7 build `live617.jsonl` (T4)
```
cat R/CLA-338_scripts/pt338.jsonl R/CLA-338_scripts/panel338.jsonl S/g617.jsonl | jq -n -c '
def pcdf($l; $k): if $k < 0 then 0 else reduce range(0; $k + 1) as $i ({s: 0, t: (0 - $l | exp)}; .s += .t | .t = .t * $l / ($i + 1)) | .s end;
def lam($m; $k): reduce range(0; 50) as $i ({lo: 0.0001, hi: 8}; ((.lo + .hi) / 2) as $x | if pcdf($x; $k) > $m then .lo = $x else .hi = $x end) | (.lo + .hi) / 2;
reduce inputs as $r ({e: {}, g: {}, L: []}; if ($r.kd == "pl") then .e[$r.sd + "|" + $r.t + "|" + $r.k] = $r.eid elif ($r.goals != null) then .g[$r.eid] = $r elif ($r.src == "trk" or $r.src == "d26") then .L += [$r] else . end)
| .e as $E | .g as $G | .L[] | select(.side == "no" and .mid != null and .sd != "2026-12-27") | . as $l | ($E[$l.sd + "|" + $l.t + "|" + $l.k]) as $eid | ($G[$eid // ""]) as $gm | select($gm != null)
| ([$gm.goals[] | select(.nm | index($l.k))]) as $mine | ($mine | map(select(.p == 1)) | length) as $s1 | ($mine | map(select(2 >= .p)) | length) as $s2 | ($mine | length) as $sf
| ([$gm.pens[] | select(.tm != $l.t and .tm != null and 2 >= .p and ([.ty] | inside(["Fighting","Misconduct","Game Misconduct","Shootout End","failed shot attempt","Match Penalty"]) | not))] | length) as $op2
| ([$gm.goals[] | select(.tm == $l.t and .st == "power-play" and 2 >= .p)] | length) as $ppg2 | ([$gm.goals[] | select(.tm == $l.t and 2 >= .p)] | length) as $tg2
| (lam($l.mid; $l.th - 1)) as $lm
| {sd: $l.sd, src: $l.src, tk: $l.tk, eid: $eid, t: $l.t, k: $l.k, th: $l.th, mid: $l.mid, chg: $l.chg, proj: $l.proj, inow: $l.inow, lam: ($lm * 1000 | round / 1000), s1: $s1, s2: $s2, sf: $sf, op2: $op2, ppg2: $ppg2, tg2: $tg2,
   hit: (if $l.th > $sf then 1 else 0 end), pts_chk: $l.pts,
   pl2: (if $s2 >= $l.th then null else (pcdf($lm / 3; $l.th - 1 - $s2) * 10000 | round / 10000) end),
   pl1: (if $s1 >= $l.th then null else (pcdf($lm * 2 / 3; $l.th - 1 - $s1) * 10000 | round / 10000) end)}' > S/live617.jsonl
```
Known approximation: `[.ty] | inside([...])` is a substring test, so a type such as "Misconduct" also drops "Game Misconduct" (intended) and any type whose text is a substring of a listed one. Coincidental minors are not netted out.

### P8 live calibration cells
`cell(f)` = n, games, hit, mean p, residual (hit − p) with a game-clustered SE, Brier; bucket `ob` = `op0-1`, `op2-3`, `op4+`. Groupings run: all; by `proj`; by `ob`; by `[proj, ob]`; by `[proj, ppg2 > 0]`; by `[th, s2]`; by `[half, proj, ob]` with half = `sd` from `2026-12-09` on; 1st-intermission `pl1` all, by `proj`, need-one-more; `pl2` 0.90+ and 0.85–0.95 by `proj`.

### P9 two-way walk-forward of the one live cell
```
jq -s -c 'def lg(p): ((p | if . > 0.9995 then 0.9995 elif 0.0005 > . then 0.0005 else . end) as $q | ($q / (1 - $q)) | log); def sg(x): 1 / (1 + ((0 - x) | exp));
def fit(R): reduce range(0; 25) as $i (0; . as $b | (R | map(sg(lg(.pl2) + $b)) ) as $P | ([R, $P] | transpose | map(.[0].hit - .[1]) | add) as $g | ($P | map(. * (1 - .)) | add) as $h | $b + $g / $h);
def br(R; b): (R | map(pow(.hit - sg(lg(.pl2) + b); 2)) | add) / (R|length);
map(select(.pl2 != null)) | map(. + {h: (if .sd >= "2026-12-09" then "late" else "early" end), cell: (.proj == true and .op2 >= 4)}) as $A
| [["early","late"],["late","early"]] | map(.[0] as $tr | .[1] as $te | ($A | map(select(.h == $tr and .cell))) as $F | ($A | map(select(.h == $te and .cell))) as $T | (fit($F)) as $b
| {train: $tr, b: ($b*1000|round/1000), ntr: ($F|length), nte: ($T|length), brier_naive: (br($T; 0)*100000|round/100000), brier_adj: (br($T; $b)*100000|round/100000)})' S/live617.jsonl
```

## Golden values (for a port)

- P2 all NO legs: n 1,478, 77 games, hit 82.7, first mid 82.5, last mid 82.1, move −0.4 (SE 0.1), Brier first 0.13311, last 0.13308.
- P4: 254 player-games, 22 games; points PROMOTED move 0.0 (SE 0.8), DEMOTED −0.4 (0.6), STAY +0.4 (0.4), OFF +0.1 (0.3).
- P7/P8: alive at 2nd intermission 1,713; hit 91.2, naive `pl2` 91.2, residual 0.0 (SE 0.8), Brier 0.0717 (pregame mid on the same legs 0.08739).
- P9: early→late Brier 0.11435 naive vs 0.11577 adjusted; late→early 0.16925 vs 0.16865.
