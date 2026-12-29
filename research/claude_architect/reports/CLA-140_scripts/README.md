# CLA-140 extracts and programs

Built 2026-12-26 with single-line `jq` only (Python and DuckDB are refused in the parallel runner). Read-only on `data/` and on other reports' extracts. No SQLite, no parquet, no network. Each command was run by hand from the repo root; nothing here was executed as a script. `OUT` = `research/claude_architect/reports/CLA-140_scripts` (the real commands used the absolute path on the right of `>`).

## Files

| File | Rows | Content |
|---|---:|---|
| `ev140.jsonl` | 344 | Per game: `teams`, `box` (`t` team id, `id`, `n`, `pos`, `s` starter, `min`, `ast`, `tov`, `pts`, `fg`/`tp`/`ft` as `[made, attempted]`), `ev` = `[elapsed_s, period, team_id, kind, p0, p1, fga, made, type, assisted]`. `kind`: 1 substitution (`p0` enters, `p1` leaves), 2 not evidence of being on the floor, 0 anything else. `type`: `3` three, `R` layup or dunk, `M` other two, `P` putback or tip |
| `pg140.jsonl` | 7,578 | Per player-game: box line, `sec` seconds on floor, `c` = on-floor teammate attempts and makes by type (`3a`, `3m`, `Ra`, `Rm`, `Ma`, `Mm`, `Pa`, `Pm`; the player's own shots are excluded) and his assists by type (`A3`, `AR`, `AM`). `d` is the Pacific date, `dt` the ESPN tip time |
| `feat140.jsonl` | 3,636 | Strictly-prior twin features per player-game (8+ earlier games, mean minutes 12+). Realised fields that must never be features: `ast`, `min`, `st`, `epm`, `epa`, `tfg` |
| `oof_floor.jsonl` | 4 + 1,593 | Fold-weight rows (`has("fold")`), then out-of-fold YES-floor rung rows (rung `k <= m20 - 1`) |
| `oof_ceil.jsonl` | 4 + 10,875 | Same for NO-ceiling rungs (`m20 + 2 <= k <= m20 + 9`) |
| `legs140.jsonl` | 2,581 | Real Kalshi assists legs from `CLA-053_scripts/nba_panel_box.jsonl` (`j == "ok"`, ask present) joined to `feat140` on game id + name key; `m` = joined |
| `prot140.jsonl` | 87 | Placed assists *PROT legs from `CLA-102_scripts/prot_yes_joined.jsonl` joined on slate date + ticker player key |
| `cla140_potential_assist_twin.py` | | Python port (lineup tracker, twins, post-mortem split, shadow row). **Not executed**: `python3 … --selftest` was refused. Its `build()` takes league rates by UTC date; the jq pass uses the Pacific date |

`feat140` fields: `np` earlier games, `n20` games in the window, `m20` mean assists last 20, `min20`, `l3` mean minutes last 3, `sdA`, `str` start share last 5, `r36` assists per 36, `pa36` potential-assist twin per 36, `pa20` per game, `conv20` = assists / potential assists, `xconv` expected conversion, `luck20` / `luck10` / `luck5` assists per game above expectation, `a2p` assists / (assists + FGA + 0.44 FTA + turnovers), `ash` assists / on-floor teammate makes, `mix3` share of assists on threes. Tonight (diagnostic): `epm` = prior share x tonight's on-floor teammate makes, `epa` = prior share x tonight's on-floor teammate attempts x expected FG%, `tfg` on-floor teammate attempts and makes.

Out-of-fold probability fields: `p0` base, `p1` + luck20, `p2` + luck10, `p3` + conversion gap, `p4` + a2p, `p5` + mix3, `pd` shape on the de-lucked mean, `pa` + luck20, luck10, a2p, mix3. All are P(assists >= k).

## 1. `ev140.jsonl`

```
cat data/raw/nba_v2/summary/*.json | jq -c 'def cs: (.clock.displayValue | if test(":") then (split(":") | (.[0]|tonumber)*60 + (.[1]|tonumber)) else tonumber end); def el: (.period.number) as $p | (cs) as $c | (if $p <= 4 then ($p - 1) * 720 + 720 - $c else 2880 + ($p - 5) * 300 + 300 - $c end); def tx: (.text // ""); def pa: (.pointsAttempted // (if (tx | test("free throw")) then 1 elif (tx | test("three point")) then 3 else 2 end)); def pr: ((. // "0-0") | split("-") | map(tonumber? // 0)); {id: .header.id, date: .header.competitions[0].date, teams: [.header.competitions[0].competitors[] | {tid: .team.id, a: .team.abbreviation, ha: .homeAway, s: ((.score // "0") | tonumber)}], box: [.boxscore.players[]? | .team.id as $t | .statistics[0] as $s | ($s.names) as $nm | $s.athletes[]? | . as $a | (reduce range(0; ($nm | length)) as $i ({}; .[$nm[$i]] = ($a.stats[$i] // null))) as $st | {t: $t, id: $a.athlete.id, n: $a.athlete.displayName, pos: ($a.athlete.position.abbreviation // null), s: $a.starter, min: (($st.MIN // "0") | tonumber? // 0), ast: (($st.AST // "0") | tonumber? // 0), tov: (($st.TO // "0") | tonumber? // 0), pts: (($st.PTS // "0") | tonumber? // 0), fg: ($st.FG | pr), tp: ($st["3PT"] | pr), ft: ($st.FT | pr)}], ev: [.plays[] | [(el), .period.number, (.team.id // null), (if .type.text == "Substitution" then 1 elif (.type.text | test("Technical|Ejection|Timeout|Challenge|Review|Delay|End Period|End Game|Flopping")) then 2 else 0 end), (.participants[0].athlete.id // null), (.participants[1].athlete.id // null), (if (.shootingPlay == true and pa >= 2) then 1 else 0 end), (if .scoringPlay == true then 1 else 0 end), (if pa == 3 then "3" elif (.type.text | test("Putback|Tip")) then "P" elif (.type.text | test("Layup|Dunk")) then "R" else "M" end), (if (.scoringPlay == true and (tx | test(" assists"))) then 1 else 0 end)]]}' > OUT/ev140.jsonl
```

## 2. `pg140.jsonl` (lineups and on-floor teammate shots)

The lineup logic is the one in `CLA-117_scripts/README.md` section 2: starters open period 1; a later period opens with every player whose first appearance in it is not "enters by substitution", topped up to five from the previous lineup.

```
jq -c 'def pend($p): if $p <= 4 then $p * 720 else 2880 + ($p - 4) * 300 end; . as $g | ($g.teams | map(select(.ha == "home"))[0]) as $H | ($g.teams | map(select(.ha == "away"))[0]) as $A | (reduce $g.box[] as $b ({}; .[$b.id] = $b.t)) as $TM | (reduce ($g.box[] | select(.s == true)) as $b ({}; .[$b.id] = 1)) as $ST | (reduce $g.ev[] as $e ({}; ($e[1] | tostring) as $p | if $e[3] == 1 then ((if $e[4] != null and .[$p][$e[4]] == null then .[$p][$e[4]] = "in" else . end) | (if $e[5] != null and .[$p][$e[5]] == null then .[$p][$e[5]] = "on" else . end)) elif $e[3] == 0 then ((if $e[4] != null and .[$p][$e[4]] == null then .[$p][$e[4]] = "on" else . end) | (if $e[5] != null and .[$p][$e[5]] == null then .[$p][$e[5]] = "on" else . end)) else . end)) as $FA | def credit($dt): if $dt <= 0 then . else (reduce (.on | keys[]) as $k (.; .sec[$k] += $dt)) end; (reduce $g.ev[] as $e ({p: 1, t: 0, on: $ST, sec: {}, c: {}}; (if $e[1] != .p then (credit(pend(.p) - .t) | .t = pend(.p) | ($FA[($e[1] | tostring)] // {}) as $fa | (.on | keys) as $prev | ([$fa | to_entries[] | select(.value == "on") | .key]) as $s0 | (reduce ($H.tid, $A.tid) as $tid ($s0; ([.[] | select($TM[.] == $tid)] | length) as $n | if $n < 5 then . + ([$prev[] | select($TM[.] == $tid and $fa[.] == null)] | .[0:(5 - $n)]) else . end)) as $s1 | .on = (reduce $s1[] as $x ({}; .[$x] = 1)) | .p = $e[1]) else . end) | credit($e[0] - .t) | (if $e[0] > .t then .t = $e[0] else . end) | (if $e[6] == 1 and $e[2] != null then ($e[8]) as $ty | (reduce (.on | keys[] | select($TM[.] == $e[2] and . != $e[4])) as $k (.; .c[$k][$ty + "a"] += 1 | (if $e[7] == 1 then .c[$k][$ty + "m"] += 1 else . end))) | (if $e[9] == 1 and $e[5] != null then .c[$e[5]]["A" + $ty] += 1 else . end) else . end) | (if $e[3] == 1 then ((if $e[5] != null then del(.on[$e[5]]) else . end) | (if $e[4] != null then .on[$e[4]] = 1 else . end)) else . end))) as $S0 | ($S0 | credit(pend(.p) - .t)) as $S | $g.box[] | select(.min > 0) | . as $b | {g: $g.id, dt: $g.date, d: (($g.date[0:16] + ":00Z") | fromdateiso8601 - 28800 | todate | .[0:10]), id: $b.id, n: $b.n, t: (if $b.t == $H.tid then $H.a else $A.a end), opp: (if $b.t == $H.tid then $A.a else $H.a end), pos: $b.pos, st: $b.s, min: $b.min, ast: $b.ast, tov: $b.tov, pts: $b.pts, fgm: $b.fg[0], fga: $b.fg[1], tpm: $b.tp[0], tpa: $b.tp[1], ftm: $b.ft[0], fta: $b.ft[1], sec: ($S.sec[$b.id] // 0), c: ($S.c[$b.id] // {})}' OUT/ev140.jsonl > OUT/pg140.jsonl
```

Checks: 7,578 rows, 344 games, 49 Pacific dates (2026-10-20 to 2026-12-25). On-floor minutes within one minute of the box on 7,542 rows. Play-by-play assists equal box assists on 7,543 rows (18,081 vs 18,084 in total). Assists by made-shot type: 7,803 threes, 6,919 layups or dunks, 3,359 other twos. On-floor teammate FG%: threes 36,778 / 104,830, layups or dunks 39,793 / 63,372, other twos 27,956 / 63,066, putbacks and tips 6,339 / 11,127.

## 3. `feat140.jsonl`

```
jq -s -c 'def mean: if length == 0 then null else add / length end; def sm(f): (map(f // 0) | add) // 0; def sd: if length < 2 then 0 else (mean) as $m | ((map((. - $m) * (. - $m)) | add) / (length - 1) | sqrt) end; def ty3: ("3", "R", "M"); def tsum($W; $t): {A: ($W | sm(.c["A" + $t])), ta: ($W | sm(.c[$t + "a"])), tm: ($W | sm(.c[$t + "m"]))}; (group_by(.d) | reduce .[] as $grp ({a: {}, m: {}}; .a as $acc | .m[$grp[0].d] = (if ($acc["3"].ta // 0) == 0 then null else ([ty3 | {key: ., value: ($acc[.].tm / $acc[.].ta)}] | from_entries) end) | reduce ty3 as $t (.; .a[$t].ta += ($grp | sm(.c[$t + "a"])) | .a[$t].tm += ($grp | sm(.c[$t + "m"])))) | .m) as $LG | group_by(.id) | map(sort_by(.dt) | . as $a | range(0; length) as $i | $a[$i] as $c | ($a[0:$i]) as $h | select(($h | length) >= 8) | $LG[$c.d] as $lg | select($lg != null) | ($h[-20:]) as $w | ($h[-10:]) as $v | ($h[-5:]) as $u | ([ty3 as $t | tsum($h; $t) | {key: $t, value: ((.tm + 150 * $lg[$t]) / (.ta + 150))}] | from_entries) as $xf | def pax($W): [ty3 as $t | tsum($W; $t) | {t: $t, A: .A, pa: (if .tm > 0 then .A * .ta / .tm else 0 end), tm: .tm, ta: .ta}] | {A: (map(.A) | add), pa: (map(.pa) | add), xa: (map(.pa * $xf[.t]) | add), tm: (map(.tm) | add), ta: (map(.ta) | add), a3: (.[0].A)}; pax($w) as $P20 | pax($v) as $P10 | pax($u) as $P5 | ([ty3 as $t | tsum($w; $t) | {key: $t, value: (if .tm > 0 then .A / .tm else 0 end)}] | from_entries) as $sh | ($w | length) as $n20 | ($w | sm(.ast)) as $A20 | ($w | sm(.min)) as $M20 | select($M20 / $n20 >= 12) | {g: $c.g, d: $c.d, id: $c.id, nm: $c.n, t: $c.t, opp: $c.opp, pos: $c.pos, st: $c.st, min: $c.min, ast: $c.ast, np: ($h | length), n20: $n20, m20: ($A20 / $n20), min20: ($M20 / $n20), l3: ($h[-3:] | map(.min) | mean), sdA: ($w | map(.ast) | sd), str: ($u | map(if .st then 1 else 0 end) | mean), r36: (36 * $A20 / $M20), pa36: (36 * $P20.pa / $M20), pa20: ($P20.pa / $n20), conv20: (if $P20.pa > 0 then $P20.A / $P20.pa else null end), xconv: (if $P20.pa > 0 then $P20.xa / $P20.pa else null end), luck20: (($P20.A - $P20.xa) / $n20), luck10: (($P10.A - $P10.xa) / ($v | length)), luck5: (($P5.A - $P5.xa) / ($u | length)), a2p: ($A20 / ([($A20 + ($w | sm(.fga)) + 0.44 * ($w | sm(.fta)) + ($w | sm(.tov))), 1] | max)), ash: (if $P20.tm > 0 then $P20.A / $P20.tm else 0 end), mix3: ($P20.a3 / ([$P20.A, 1] | max)), epm: ([ty3 as $t | $sh[$t] * ($c.c[$t + "m"] // 0)] | add), epa: ([ty3 as $t | $sh[$t] * ($c.c[$t + "a"] // 0) * $xf[$t]] | add), tfg: {ta: ([ty3 as $t | ($c.c[$t + "a"] // 0)] | add), tm: ([ty3 as $t | ($c.c[$t + "m"] // 0)] | add)}}) | .[]' OUT/pg140.jsonl > OUT/feat140.jsonl
```

3,636 rows; 3,633 have a non-null `conv20` (339 players, 35 dates, 2026-11-04 to 2026-12-25). Every analysis filters `conv20 != null`.

## 4. Walk-forward fits (`oof_floor.jsonl`, `oof_ceil.jsonl`)

Helpers `clip`, `sig`, `mean`, `dot`, `solve`, `fit($rows; $K; $lam)` are copied unchanged from `CLA-117_scripts/README.md` section 4 (7 Newton steps, ridge 0.5 on every weight except the intercept). Body, on `feat140.jsonl` with `jq -s -c`; the two files differ only in the region filter (`select($k <= $r.m20 - 1)` for floors, `select($k >= $r.m20 + 2 and $k <= $r.m20 + 9)` for ceilings):

```
map(select(.conv20 != null)) | (map(.d) | unique) as $dates | ($dates | length) as $nd | (reduce range(0; $nd) as $i ({}; .[$dates[$i]] = (($i * 5 / $nd) | floor))) as $blk | [.[] | . as $r | (2, 4, 6, 8, 10, 12, 14) as $k | select(REGION) | (($r.m20 + 1) | sqrt) as $s | (($k - 0.5 - $r.m20) / $s) as $z | ($r.m20 - $r.luck20) as $md | (($k - 0.5 - $md) / (($md + 1) | sqrt)) as $zd | [((($r.l3 - $r.min20) / 5) | clip(0 - 2; 2)), (($r.min20 - 28) / 8), ($r.sdA / $s - 0.8), $r.str] as $ctl | {g: $r.g, id: $r.id, nm: $r.nm, d: $r.d, b: $blk[$r.d], k: $k, m20: $r.m20, ast: $r.ast, min: $r.min, y: (if $r.ast >= $k then 1 else 0 end), luck10: $r.luck10, luck20: $r.luck20, dconv: ($r.conv20 - $r.xconv), a2p: $r.a2p, mix3: $r.mix3, x: ([1, $z, ($z * $z), ((($r.m20 + 1) | log) - 1.5)] + $ctl), xd: ([1, $zd, ($zd * $zd), ((($md + 1) | log) - 1.5)] + $ctl), f1: (($r.luck20 / $s / 0.05) | clip(0 - 3; 3)), f2: (($r.luck10 / $s / 0.07) | clip(0 - 3; 3)), f3: ((($r.conv20 - $r.xconv) / 0.03) | clip(0 - 3; 3)), f4: ((($r.a2p - 0.18) / 0.07) | clip(0 - 3; 3)), f5: ((($r.mix3 - 0.43) / 0.15) | clip(0 - 3; 3))}] as $legs | (range(1; 5) as $F | ($legs | map(select(.b < $F))) as $tr | ($legs | map(select(.b == $F))) as $te | fit($tr | map({x: .x, y}); 8; 0.5) as $w0 | fit($tr | map({x: (.x + [.f1]), y}); 9; 0.5) as $w1 | fit($tr | map({x: (.x + [.f2]), y}); 9; 0.5) as $w2 | fit($tr | map({x: (.x + [.f3]), y}); 9; 0.5) as $w3 | fit($tr | map({x: (.x + [.f4]), y}); 9; 0.5) as $w4 | fit($tr | map({x: (.x + [.f5]), y}); 9; 0.5) as $w5 | fit($tr | map({x: .xd, y}); 8; 0.5) as $wd | fit($tr | map({x: (.x + [.f1, .f2, .f4, .f5]), y}); 12; 0.5) as $wa | ({fold: $F, ntr: ($tr | length), nte: ($te | length), w0: $w0, w1: $w1, w2: $w2, w3: $w3, w4: $w4, w5: $w5, wd: $wd, wa: $wa}), ($te[] | del(.x, .xd) + {p0: (dot($w0; .x) | sig), p1: (dot($w1; (.x + [.f1])) | sig), p2: (dot($w2; (.x + [.f2])) | sig), p3: (dot($w3; (.x + [.f3])) | sig), p4: (dot($w4; (.x + [.f4])) | sig), p5: (dot($w5; (.x + [.f5])) | sig), pd: (dot($wd; .xd) | sig), pa: (dot($wa; (.x + [.f1, .f2, .f4, .f5])) | sig)}))
```

Five date blocks of seven dates; block 0 is train-only, so test rows start 2026-11-11. The floor fit ran in about a minute and the ceiling fit in about four, both as background commands.

## 5. Scoring helpers

Slate-date-clustered mean and standard error, and a clustered simple-regression slope (use `.sd` in place of `.d` on `legs140.jsonl`):

```
def cs(f): length as $n | ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [$m, ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n)];
def slope(f; h): (map(f) | mean) as $mx | (map(h) | mean) as $my | (map((f - $mx) * (f - $mx)) | add) as $sxx | ((map((f - $mx) * (h - $my)) | add) / $sxx) as $b | (group_by(.d) | map(map((f - $mx) * ((h - $my) - $b * (f - $mx))) | add)) as $u | ($u | length) as $C | [$b, ((($u | map(. * .) | add) * $C / ($C - 1) | sqrt) / $sxx)];
```

Real-leg filter used everywhere: `.m and .bid != null and (.ask - .bid) < 0.05` (676 YES, 1,252 NO, 15 dates). Direction-signed luck: `sg * clip(luck20 / sqrt(m20 + 1) / 0.05; -3; 3)` with `sg = -1` for YES and `+1` for NO, so a positive slope of `hit - ask` on it supports "hot teammate shooting regresses".

Name key for joins (same as `CLA-109_scripts/README.md`): lowercase, fold diacritics, drop non-letters and a trailing `jr|sr|ii|iii|iv`, remove spaces. The *PROT key is the first initial plus the remaining name tokens, upper case.

## 6. Post-mortem split

For a settled player-game with features `f` and tonight's row `c`:

```
vol   = epa - (m20 - luck20)      teammate attempts while on the floor (minutes, pace, shot volume)
conv  = epm - epa                 teammates made more or fewer of those shots than expected
share = ast - epm                 the player assisted more or fewer of the makes than his prior share
base  = 0 - luck20                the prior mean itself was inflated or deflated by past conversion
vol + conv + share + base = ast - m20
```

## 7. Team-level tail-total check

`cat OUT/pg140.jsonl CLA-085_scripts/nba_feat.jsonl | jq -s`: team-game sums of FGM, FGA, 3PM, 3PA and assists; for each team with 10+ earlier games, `luck = 3 * (3PA/g last 10) * (3P% last 10 - 3P% season) + 2 * (2PA/g last 10) * (2P% last 10 - 2P% season)` and `ar = assists / FGM` season to date; game value = home + away; outcome `tres` = total minus closing total from the CLA-085 table (188 games, 30 dates).

## Traps met

- `python3 <file> --selftest` is refused ("requires approval"), so the Python port is unverified.
- The raw-slope version of the real-leg luck test is driven by a few extreme values; use the clipped z form.
- `luck20` is in assists per game, so high-assist players dominate both tails: the top group on real legs is 185 legs from 23 players. Date clustering does not correct for that.
- The season-to-date expected FG% is shrunk toward the league (150 attempts), so on a team of good shooters part of "luck" is persistent teammate quality.
- A single-game potential-assist count must use the prior share times tonight's on-floor attempts; `A * TA / TM` is zero whenever teammates make none of a type.
- Vendor files are one snapshot dated Dec 26 and were used only for a same-date cross-check.
