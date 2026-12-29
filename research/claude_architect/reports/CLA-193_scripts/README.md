# CLA-193 scripts and reproduction

Every number in the CLA-193 report came from single-line `jq` programs pasted inline. The runner refused `python3`, so `cla193_pick_card_shadow.py` was **never executed**. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-193_scripts` and `R` for `research/claude_architect/reports`; type both in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `box_nb.jsonl` | 5,545 | Player box rows from `data/raw/nba_box/4019*.json` (Nov 19–Dec 26): `g` game id, `dte` UTC start, `tm`, `k` lowercase name, `st` starter, `min`, `pts`, `reb`, `ast`, `tpm`, `src:"nb"`. Fills the Nov 19–Dec 1 hole in `CLA-053_scripts/box_rows.jsonl`. Union of the two: 466 games, 10,267 player-games |
| `nba_lights.jsonl` | 13,215 | Tracked Kalshi NBA legs, Dec 3–25. `l` ticker:side, `d` slate date, `g` ESPN game id, `mk` market, `sd`, `thr`, `a` ask, `b` bid, `c` production `cal_p`, `y` result, `pl` letters-only player key, `h5,n5,h10,n10,h20,n20` hits and games in the last 5/10/20 games played before this game, `hs,ns` season to date, `R20,pn20` the CLA-053 values (built on the gapped box set; do not expect equality) |
| `placed_lights.jsonl` | 2,119 | Unique placed NBA prop legs from `research/loss_autopsy/legs_all.jsonl` (Dec 1–25; PTS, REB, AST, 3PT, PRA; standard and `*PROT`). `k` ticker\|side, `d`, `cls` (`PROT_YES`, `STD_YES`, `NO`), `st`, `thr`, `a` ask, `y`, `tl` ticket-legs, `cp`, light counts, `led` the ledger's own `l10_side_rate` |
| `placed_lights_dec26.jsonl` | 279 | Same for Dec 26 from `CLA-171_scripts/dec26_legs.jsonl`; `named` false when the ticker's player code was not seen on the tracked panel (37 legs) |
| `ncaab_tot_lights.jsonl` | 6,160 | Tracked NCAAB total legs (from `CLA-123_scripts/wl_panel.jsonl`): `m` last mid, `a` last ask, `c` model, `y`, `h`/`n` side hits and games over the two teams' last 10 games each (`nh`, `na` games per team), `chk` the result recomputed from the final total (equals `y` on all rows) |
| `dabble_lights.jsonl` | 419 | Graded Dabble NBA legs from `CLA-088_scripts/legs_u.jsonl` with light counts at the Dabble line (more: stat > line; less: stat < line), `q` Dabble price, `pe` builder estimate, `pf` final probability |
| `cla193_pick_card_shadow.py` | | Prototype of report section 9. **Not executed.** First test: `python3 cla193_pick_card_shadow.py --selftest` must print `selftest ok` |

## Shared definitions (paste in front of the tabulation programs)

```
def r4: (.*10000|round/10000);
def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n:$n, D:$D, hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($r|r4), se:(if $D>1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end)};
def lt: (if (.h5 == 5 and .h10 == 10 and (.h20/.n20) >= 0.95) then "1green" elif (.h10 <= 8 or .h5 <= 3) then "3red" else "2yellow" end);
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end;
def fit($rows): reduce range(0;10) as $i ({a:0,b:0}; . as $w | ($rows | map(((.o + $w.a + $w.b * .x) | sg) as $p | [($p - .y), (($p - .y) * .x), ($p*(1-$p)), ($p*(1-$p)*.x), ($p*(1-$p)*.x*.x)])) as $s | ($s|map(.[0])|add) as $g0 | ($s|map(.[1])|add) as $g1 | (($s|map(.[2])|add) + 0.001) as $h00 | ($s|map(.[3])|add) as $h01 | (($s|map(.[4])|add) + 0.001) as $h11 | ($h00*$h11 - $h01*$h01) as $det | {a: ($w.a - ($h11*$g0 - $h01*$g1)/$det), b: ($w.b - ($h00*$g1 - $h01*$g0)/$det)});
def cdiff(f; g): (group_by(.d) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: $m, dse: (((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add)) | sqrt) / $N)};
```

`st(f)` is hit rate, mean of probability `f`, gap and a date-clustered SE. `fit` is a two-parameter offset logistic (offset `o`, feature `x`) by ten Newton steps. `cdiff(f; g)` is the paired Brier difference with a date-clustered SE.

## P1. Box rows from the second ESPN source

```
cat data/raw/nba_box/4019*.json | jq -c '. as $G | .players[] | .team.abbreviation as $tm | .statistics[0] as $s | ($s.keys) as $K | $s.athletes[] | select((.didNotPlay // false) | not) | select((.stats | length) > 0) | . as $a | (reduce range(0; $K|length) as $i ({}; .[$K[$i]] = $a.stats[$i])) as $st | {g: $G.id, dte: $G.date, tm: $tm, k: ($a.athlete.displayName | ascii_downcase), st: $a.starter, min: ($st.minutes | tonumber? // 0), pts: ($st.points | tonumber? // 0), reb: ($st.rebounds | tonumber? // 0), ast: ($st.assists | tonumber? // 0), tpm: ((($st["threePointFieldGoalsMade-threePointFieldGoalsAttempted"] // "0-0") | split("-")[0]) | tonumber? // 0), src: "nb"}' > S/box_nb.jsonl
```

## P2. Tracked NBA legs with lights

```
cat R/CLA-053_scripts/box_rows.jsonl S/box_nb.jsonl R/CLA-053_scripts/nba_panel_box.jsonl | jq -c -n 'def nk: ascii_downcase | gsub("[^a-z]"; ""); reduce inputs as $r ({B:{}, G:{}, L:[]}; if ($r|has("pts")) then (($r.k|nk)) as $k | .G[$r.g] = $r.dte | (if ((.B[$k] // {}) | has($r.g)) then . else .B[$k][$r.g] = {t:$r.dte, min:$r.min, player_points:$r.pts, player_rebounds:$r.reb, player_assists:$r.ast, player_threes:$r.tpm} end) else .L += [$r] end) | .B as $B | .G as $G | .L[] | select(.hit != null) | . as $l | ($G[$l.gid]) as $gt | (($B[($l.player|nk)] // {}) | to_entries | map(.value) | map(select(.min > 0 and .t < ($gt // "0"))) | sort_by(.t) | reverse) as $pr | ($pr | map(.[$l.market] as $v | if $l.side == "yes" then (if $v >= $l.thr then 1 else 0 end) else (if $v < $l.thr then 1 else 0 end) end)) as $h | {l: ($l.ticker + ":" + $l.side), d: $l.dt, g: $l.gid, mk: $l.market, sd: $l.side, thr: $l.thr, a: $l.ask, b: $l.bid, c: $l.cp, y: $l.hit, gt: ($gt != null), ns: ($h|length), hs: ($h|add // 0), h5: ($h[0:5]|add // 0), n5: ($h[0:5]|length), h10: ($h[0:10]|add // 0), n10: ($h[0:10]|length), h20: ($h[0:20]|add // 0), n20: ($h[0:20]|length), R20: $l.R20, pn20: $l.n20, av: $l.av, am: $l.am, pm: $l.pm, st: $l.st, pl: ($l.player|nk)}' > S/nba_lights.jsonl
```

Checks: 13,215 rows; every leg's game found; result recomputed from the realized stat agrees on 10,683 of 10,685 legs that carry it; `n10 == 10` on 12,906; ask ≥ 0.90 on 4,010.

Analysis filter used everywhere: `map(. + {m: ((.a + .b)/2)}) | map(select(.n20 >= 10 and .n10 == 10 and (.a - .b) <= 0.05))` (12,228 legs; 3,065 at `m >= 0.90`).

- Report 4.1: group on `.h10` or `.h20` and apply `st(.m)`; Brier as `map((P - .y)*(P - .y))|add/length` for `P` in `.m`, `.c`, `.h20/.n20`, `.h10/10`, `.h5/5`, `(.h20+1)/(.n20+2)`.
- Report 4.2: `map(select(.m >= 0.90)) | group_by(.sd + "|" + lt) | map({k: ..., mid: st(.m), askgap: (st(.a)|.gap)})`; period split adds `(if .d <= "2026-12-16" then "train" else "test" end)` to the key; market split adds `.mk`.
- Report 4.3 (walk-forward): with `$R` the filtered rows plus `o: (.m|clip|lg)` and features `r5: (.h5/5 - .m)`, `r10`, `r20`, `rs: (.hs/.ns - .m)`, `green`, `red` (0/1):

```
($R|map(.d)|unique) as $dates | ("r5","r10","r20","rs","green","red") as $f | ("all","m85","m90") as $u | [$dates[5:][] as $d | ($R | map(select(.d < $d) | select(inu($u)) | {o, y, x: .F[$f]})) as $tr | fit($tr) as $w | $R[] | select(.d == $d) | select(inu($u)) | {d, y, m, p: ((.o + $w.a + $w.b * .F[$f]) | sg), wb: $w.b, wa: $w.a}] | {f: $f, u: $u, n: length, D: (map(.d)|unique|length), brier_mid: (map((.m-.y)*(.m-.y))|add/length), brier_wf: (map((.p-.y)*(.p-.y))|add/length), cd: cdiff(.p; .m), b_mean: (group_by(.d)|map(.[0].wb)|add/length)}
```

with `def inu($u): ($u == "all" or ($u == "m85" and .m >= 0.85) or ($u == "m90" and .m >= 0.90));`. Runs in about a minute.

- Report 4.4 (top 16):

```
def pick(kf): sort_by(kf) | reverse | reduce .[] as $l ({pick:[], pl:{}, gc:{}}; if ((.pick|length) < 16 and ((.pl[$l.pl] // false)|not) and ((.gc[$l.g] // 0) < 3)) then (.pick += [$l] | .pl[$l.pl] = true | .gc[$l.g] = ((.gc[$l.g] // 0) + 1)) else . end) | .pick;
```

applied per slate (`group_by(.d)`) with keys `[.m, .c]`, `[.c, .m]`, `[(.h20/.n20), (.h10/10), (.h5/5), .m]`, or after `map(select(lt == "1green"))`.

## P3. Placed NBA legs with lights

Dec 1–25 (protected rows carry the player as "Name: 2+ threes (YES PROTECTED)" and often no `line`, so the name is cut at the colon and the rung is read from the ticker's last segment):

```
cat R/CLA-053_scripts/box_rows.jsonl S/box_nb.jsonl research/loss_autopsy/legs_all.jsonl | jq -c -n 'def nk: ascii_downcase | gsub("[^a-z]"; ""); reduce inputs as $r ({B:{}, L:[]}; if ($r|has("pts")) then (($r.k|nk)) as $k | (if ((.B[$k] // {}) | has($r.g)) then . else .B[$k][$r.g] = {t:$r.dte, min:$r.min, PTS:$r.pts, REB:$r.reb, AST:$r.ast, "3PT":$r.tpm, PRA:($r.pts+$r.reb+$r.ast)} end) elif ($r.sport == "nba" and (($r.market // "") | startswith("KXNBA"))) then .L += [$r] else . end) | .B as $B | .L | map(select(.result == "hit" or .result == "miss") | select(.ask != null and .ask > 0 and .ask < 1 and .player != null)) | map(. + {stt: (.market | sub("^KXNBA";"") | sub("PROT";""))}) | map(select(.stt == "PTS" or .stt == "REB" or .stt == "AST" or .stt == "3PT" or .stt == "PRA")) | group_by(.ticker + "|" + .side + "|" + .date) | map(.[0] + {tl: length}) | .[] | . as $l | ($l.ticker | split("-") | last | tonumber?) as $thr | (($B[($l.player | split(":")[0] | nk)] // {}) | to_entries | map(.value) | map(select(.min > 0 and .t < ($l.date + "T15:00Z"))) | sort_by(.t) | reverse) as $pr | ($pr | map(.[$l.stt] as $v | if $l.side == "yes" then (if $v >= $thr then 1 else 0 end) else (if $v < $thr then 1 else 0 end) end)) as $h | {k: ($l.ticker + "|" + $l.side), d: $l.date, cls: (if ($l.market|endswith("PROT")) then "PROT_YES" elif $l.side == "yes" then "STD_YES" else "NO" end), st: $l.stt, thr: $thr, a: $l.ask, y: (if $l.result == "hit" then 1 else 0 end), tl: $l.tl, cp: $l.cal_p, h5: ($h[0:5]|add // 0), n5: ($h[0:5]|length), h10: ($h[0:10]|add // 0), n10: ($h[0:10]|length), h20: ($h[0:20]|add // 0), n20: ($h[0:20]|length), led: $l.l10_side_rate}' > S/placed_lights.jsonl
```

Checks: 2,119 unique legs (NO 1,099; `STD_YES` 674; `PROT_YES` 346 on Dec 21, 22, 25); `h10/10` equals the ledger's `l10_side_rate` on 1,493 of 1,572 legs.

Dec 26 uses `CLA-171_scripts/dec26_legs.jsonl` (no player name): the ticker's third segment is mapped to a player key through `nba_lights.jsonl` (`.N[($r.l | split("-")[2])] = $r.pl`), the cutoff is `"2026-12-26T15:00Z"`, and input rows dispatch on `has("pts")` (box), `has("mk")` (tracked lights), `has("ser")` (Dec 26 legs). 242 of 279 legs matched.

Tabulation: `map(select(.n10 == 10 and .n20 >= 10 and .a >= 0.90)) | group_by(.cls + "|" + lt) | map({k: ..., ask: st(.a)})`.

Trap: `test("PROT")` on the ticker matches the NHL player Ilya Protas (`WSHIPROTAS62`). Classify on `.market | endswith("PROT")`.

## P4. NCAAB total legs with a two-team last-10 light

```
cat R/CLA-044_scripts/analysis_2027.jsonl R/CLA-123_scripts/wl_panel.jsonl | jq -c -n 'reduce inputs as $r ({T:{}, G:{}, L:[]}; if ($r|has("h_id")) then (if $r.tot != null then (.G[$r.id] = {day:$r.day, h:$r.h_id, a:$r.a_id, tot:$r.tot} | .T[$r.h_id] += [{day:$r.day, tot:$r.tot}] | .T[$r.a_id] += [{day:$r.day, tot:$r.tot}]) else . end) elif ($r.s == "ncaab" and $r.m == "total") then .L += [$r] else . end) | .T as $T | .G as $G | .L[] | . as $l | ($G[$l.g]) as $gm | select($gm != null) | def hs($tid): (($T[$tid] // []) | map(select(.day < $gm.day)) | sort_by(.day) | reverse | .[0:10] | map(if $l.sd == "yes" then (if .tot > $l.thr then 1 else 0 end) else (if .tot < $l.thr then 1 else 0 end) end)); hs($gm.h) as $hh | hs($gm.a) as $ha | {d: $l.d, g: $l.g, sd: $l.sd, thr: $l.thr, m: $l.lm, a: $l.la, c: $l.c1, y: $l.hit, nh: ($hh|length), na: ($ha|length), h: (($hh|add // 0) + ($ha|add // 0)), n: (($hh|length)+($ha|length)), chk: (if $l.sd == "yes" then (if $gm.tot > $l.thr then 1 else 0 end) else (if $gm.tot < $l.thr then 1 else 0 end) end)}' > S/ncaab_tot_lights.jsonl
```

Checks: 6,160 rows, `chk == y` on all, 6,140 with five or more prior games for both teams. Light: `(.h/.n)` ≥ 0.95 green, ≥ 0.80 yellow, else red; filter `(.a - .m) <= 0.0251` for a tight quote.

## P5. Dabble NBA legs

Same join as P3 with stat keys `points`, `rebounds`, `assists`, `threes`, `points_rebounds_assists`, `points_assists`, `points_rebounds`, `rebounds_assists`, strict inequalities at the line and cutoff `.date + "T15:00Z"`. Light on `.h10/.n10` with `n10 >= 5`: ≥ 0.8 green, ≥ 0.5 yellow, else red; scored with `st(.pf)` and `st(.q)`.

## P6. Pick-card grade, take rule and price floor (report 5 and 6)

Input `R/CLA-186_scripts/base.jsonl`; filter `select(.c != null and .m != null and .a != null and .a < 1 and (.a - .m) <= 0.0251)`.

```
def grade: (.c - .a) as $e | if $e >= 0.05 then "A:+5up" elif $e >= 0.02 then "B:+2to5" elif $e >= 0 then "C:0to2" elif $e >= (0 - 0.02) then "D:-2to0" else "F:under-2" end;
def per: if .d <= "2026-12-16" then "1train" elif .d <= "2026-12-25" then "2test" else "3dec26" end;
```

Group `select(.c >= 0.90)` on `.sp + "|" + grade`, on `.sp + "|" + per + "|" + (if (.c - .a) >= 0.02 then "take" else "pass" end)` and on `.sp + "|" + per + "|" + (if .m >= 0.90 then "mid90+" else "mid<90" end)`; report `st(.a)`, `st(.c)|.gap`, `st(.m)`.

Edge walk-forward: rows with `.m >= 0.5`, `o: (.m|clip|lg)`, `x: ((.c|clip|lg) - (.m|clip|lg))`; per sport, test dates from the sixth, training on earlier dates with `.m >= 0.80` and 300+ legs; score legs at `.m >= 0.90`.

## P7. Devig modes (report 7)

Kalshi: `R/CLA-188_scripts/dv_rows.jsonl`, filter `select(.pr != null and .pw != null and .m != null and .y != null and .w != null) | select(.w <= 5 and .m >= 0.90)`. `w` is the width in whole cents (a filter of `.w <= 0.05` keeps nothing and the program stops on a divide by null). Score `.m`, `.pr`, `.pw`, `.a`.

Sportsbook: `cat R/CLA-188_scripts/ml_ncaab.jsonl R/CLA-188_scripts/ml_nfl.jsonl R/CLA-188_scripts/ml_ncaaf.jsonl`, with `S = qf + qd`, proportional `qf / S`, additive `qf - (S - 1)/2`, and power by bisection:

```
def pwr($a; $b): reduce range(0;40) as $i ([1, 4]; ((.[0] + .[1]) / 2) as $k | if ((($a|log) * $k | exp) + (($b|log) * $k | exp)) > 1 then [$k, .[1]] else [.[0], $k] end) | ((.[0] + .[1]) / 2) as $k | (($a|log) * $k | exp);
```

## Golden values

| Check | Value |
|---|---|
| Tight NBA legs with 10+ prior games; at mid ≥ 0.90 | 12,228; 3,065 |
| L20 = 20 of 20: legs, hit, mid | 864, 0.9294, 0.9195 |
| Brier on 12,228: mid, raw L20, raw L10, raw L5 | 0.13401, 0.14132, 0.14465, 0.15676 |
| Mid ≥ 0.90, both sides: green / yellow / red gap vs mid | +0.0072 (0.0063) / +0.0017 (0.0064) / −0.0058 (0.0091) |
| Walk-forward, `r10`, mid ≥ 0.90: n, Brier mid, Brier fitted | 2,565, 0.061688, 0.061843 |
| Top 16: hits by mid / by light | 197 of 203 / 200 of 203 |
| Placed `*PROT` at 90c+, green: Dec 21–25 / Dec 26 | 39 of 44 / 25 of 29 |
| NCAAB model 90%+ grade A: legs, hit, model, ask | 947, 0.8057, 0.9478, 0.8399 |
| NCAAB model 90%+, mid ≥ 0.90 vs below, Dec 17–25 | 0.9412 (970) vs 0.8269 (335) |
| Kalshi tight mid ≥ 0.90: gaps mid / proportional / power / ask | +0.0027 / +0.0120 / −0.0038 / −0.0083 (9,812 legs) |
| NCAAB favourites, proportional ≥ 0.90: gaps proportional / additive / power / raw | +0.0297 / +0.0167 / +0.0066 / +0.0020 (518 games) |
| Dabble L10 green: legs, raw rate, hit, builder | 64, 0.8441, 0.625, 0.6236 |
