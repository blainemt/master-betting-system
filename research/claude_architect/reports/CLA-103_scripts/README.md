# CLA-103 scripts and reproduction

Every number in the CLA-103 report came from single-line `jq` programs pasted inline. The runner refused `python3`, DuckDB and `jq -f`. No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-103_scripts` and must be typed in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `panel_trk.jsonl` | 25,712 | Tracked Kalshi legs, Dec 3-25 (NBA props, NCAAB lines, NHL points). `src`, `sp` sport, `fam` market, `sd` side, `d` slate date, `a` last pregame ask, `m` mid, `c` production `cal_p` at that quote, `y` result, `g` game id |
| `panel_plc.jsonl` | 7,676 | Placed legs with an ask, core sports only. Same fields; `fam` is the Kalshi series with the sport prefix and `PROT` removed, `prot` flags the protected contract, `m` is null |
| `wf_trk_ask.jsonl` | 7,120 | Walk-forward test legs, input = ask. Adds `x` input, `ps` prior shift, `psc` cell prior shift, `pl` Platt, `iso` isotonic, `dl` fitted shift, `wa`/`wb` Platt coefficients, `ntr` training legs at 0.90+ |
| `wf_trk_mod.jsonl` | 6,258 | Same, input = `cal_p` |
| `wf_plc_ask.jsonl` | 2,147 | Same, placed legs, input = ask |
| `cla103_stack_calibration_proto.py` | | Prototype of report sections 6 and 7. **Not executed.** First test: `python3 cla103_stack_calibration_proto.py --selftest` must print `selftest ok` |

The walk-forward files do not carry the game id, so the top-16 pass has no one-leg-per-game constraint.

## P1. Panels

```
jq -c '{src:"trk", sp:.s, fam:.m, sd:.sd, d:.tip[0:10], a:.la, m:.lm, c:.c1, y:.hit, g:.gid}' research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl > S/panel_trk.jsonl

jq -c 'select(.sport=="nba" or .sport=="nfl" or .sport=="nhl" or .sport=="cbb" or .sport=="cfb" or .sport=="mlb") | select(.ask!=null and .ask>0 and .ask<1) | {src:"plc", sp:(if .sport=="cbb" then "ncaab" elif .sport=="cfb" then "ncaaf" else .sport end), fam:(.series | sub("^KX";"") | sub("^NCAAMB";"") | sub("^NCAAFB";"") | sub("^NCAAF";"") | sub("^NBA";"") | sub("^NFL";"") | sub("^NHL";"") | sub("^MLB";"") | sub("PROT";"")), prot:(.series|test("PROT")), sd:.side, d:.date, a:.ask, m:null, c:.pcal, y:.y, g:(.t|split("-")[1])}' research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl > S/panel_plc.jsonl
```

## P2. Reliability with a date-clustered SE (report sections 2 and 3)

Shared definitions:

```
def r4: (.*10000|round/10000);
def band: if . < 0.92 then "a90_92" elif . < 0.94 then "b92_94" elif . < 0.96 then "c94_96" elif . < 0.98 then "d96_98" else "e98p" end;
def st(f): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map(map(.y - f - $r)|add)) as $c | ($c|length) as $D | {n:$n, D:$D, hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($r|r4), se:(if $D>1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n|r4) else null end)};
```

By sport and ask band (both panels as two file arguments to `jq -s -c`):

```
map(select(.a >= 0.90 and .a < 1)) | (group_by(.src + "|" + .sp) | map({k: (.[0].src + "|" + .[0].sp + "|all90"), ask: st(.a), mid: (if .[0].m != null then (st(.m)|{p,gap,se}) else null end)})) + (group_by(.src + "|" + .sp + "|" + (.a|band)) | map({k: (.[0].src + "|" + .[0].sp + "|" + (.[0].a|band)), ask: st(.a), mid: (if .[0].m != null then (st(.m)|{p,gap,se}) else null end)})) | .[]
```

Variants: group on `.src + "|" + .sp + "|" + .fam + (if .prot then "+PROT" else "" end) + "|" + .sd` (leg type, cells of 20+); select `.c >= 0.90` and report `st(.c)` beside `st(.a)` (model bucket); bucket `(.c - .m)` with cut points 0, 0.02, 0.05, 0.10 (disagreement); week blocks with cut dates 2026-12-10 and 2026-12-17.

The research as-of tables use the same `st` on `p1` with the cluster key set to the NFL season-week (`.g[0:7]`), the MLB date (`.g|split("|")[0]`) or the fold date (`.fold`).

## P3. Walk-forward fit (report section 4; writes the `wf_*.jsonl` files)

Ask input on the tracked panel. For the model input replace the row filter with `select(.c != null and .c >= 0.85 and .c < 1 and .a != null and .a < 1)` and `x: .c, xr: (.c*200|round/200), lx: (.c|clip|lg)`. For placed legs change the input file.

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def nshift($rows): ($rows|map(.y)|add) as $sy | reduce range(0;8) as $i (0; . as $d | ($rows | map((.lx + $d) | sg)) as $p | $d + (($sy - ($p|add)) / (($p | map(. * (1 - .)) | add) + 0.000001))); def platt($rows): reduce range(0;15) as $i ({a:0,b:1}; . as $w | ($rows | map(((($w.a + $w.b * .lx) | sg)) as $p | [($p - .y), (($p - .y) * .lx), ($p*(1-$p)), ($p*(1-$p)*.lx), ($p*(1-$p)*.lx*.lx)])) as $s | ($s|map(.[0])|add) as $g0 | ($s|map(.[1])|add) as $g1 | (($s|map(.[2])|add) + 0.001) as $h00 | ($s|map(.[3])|add) as $h01 | (($s|map(.[4])|add) + 0.001) as $h11 | ($h00*$h11 - $h01*$h01) as $det | {a: ($w.a - ($h11*$g0 - $h01*$g1)/$det), b: ($w.b - ($h00*$g1 - $h01*$g0)/$det)}); def pav($rows): ($rows | group_by(.xr) | map({x: .[0].xr, n: length, s: (map(.y)|add)})) | reduce .[] as $b ([]; (. + [$b]) | until((length < 2) or ((.[-2].s / .[-2].n) <= (.[-1].s / .[-1].n)); (.[-2] as $u | .[-1] as $v | .[0:-2] + [{x: $u.x, n: ($u.n + $v.n), s: ($u.s + $v.s)}]))); def isop($bl; $x): ([$bl[] | select(.x <= $x)] | if length == 0 then $bl[0] else .[-1] end) | (.s / .n); 200 as $K | (map(select(.a != null and .a >= 0.85 and .a < 1)) | map(. + {x: .a, xr: (.a*200|round/200), lx: (.a|clip|lg)})) as $R | ($R | map(.d) | unique) as $dates | ($R | map(.sp) | unique) as $sports | $dates[5:][] as $d | $sports[] as $s | ($R | map(select(.d < $d and .sp == $s))) as $tr | ($R | map(select(.d == $d and .sp == $s and .x >= 0.90))) as $te | select(($te|length) > 0 and ($tr|length) >= 300) | ($tr | map(select(.x >= 0.90))) as $t9 | select(($t9|length) >= 100) | nshift($t9) as $dl | platt($tr) as $w | pav($tr) as $iso | (($t9|map(.y)|add)/($t9|length)) as $ys | (($t9|map(.x)|add)/($t9|length)) as $xs | ($t9 | group_by(.fam + "|" + .sd) | map({k: (.[0].fam + "|" + .[0].sd), n: length, sy: (map(.y)|add), sx: (map(.x)|add)}) | reduce .[] as $c ({}; .[$c.k] = $c)) as $cells | $te[] | ($cells[(.fam + "|" + .sd)] // {n:0, sy:0, sx:0}) as $c | ((($c.sy + $K*$ys)/($c.n + $K)) | clip | lg) as $ly | ((($c.sx + $K*$xs)/($c.n + $K)) | clip | lg) as $lxc | {sp, fam, sd, d, a, m, c, y, x, ps: ((.lx + $dl)|sg), psc: ((.lx + $ly - $lxc)|sg), pl: (($w.a + $w.b*.lx)|sg), iso: (isop($iso; .xr)|clip), dl: $dl, wa: $w.a, wb: $w.b, ntr: ($t9|length)}' S/panel_trk.jsonl > S/wf_trk_ask.jsonl
```

Design notes: test dates start at the sixth date; training is every earlier date of the same sport; the prior shift and the cell shift train on input >= 0.90, Platt and isotonic on input >= 0.85; isotonic uses 0.5 pp bins and a left-continuous step lookup; the cell shift shrinks to the sport value with 200 pseudo-legs.

## P4. Scoring (report 4.1 to 4.3)

`cat S/wf_trk_mod.jsonl | jq -s -r` with `st` extended by Brier, log loss and tail ECE, the paired date-clustered Brier difference, and a predictor table:

```
def cdiff(f; g): (group_by(.d) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: $m, dse: (if $D > 1 then ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N) else null end)};
map(. + {P: {raw: .x, ps: .ps, psc: .psc, platt: .pl, iso: .iso, cap945: (if .x > 0.945 then 0.945 else .x end), ask: .a, mid: .m, min_ask: (if .x < .a then .x else .a end), min_mid: (if .x < .m then .x else .m end)}}) | (group_by(.sp) + [.]) | map(. as $rows | ... | $ks | map(. as $k | {k: $k} + ($rows | st(.P[$k])) + ($rows | cdiff(.P[$k]; .x))))
```

Tail ECE inside `st`: `(group_by(.x|band) | map((map(.y - f)|add) | if . < 0 then (0 - .) else . end) | add / $n)`.

Guard every `$D/($D-1)` with `if $D > 1`: the placed NFL cell has one fold and stops the program otherwise.

## P5. Legs kept at a floor, and top 16 per slate (report 5.1, 5.2)

Floor: for `$T` in 0.90, 0.93, 0.95 and each predictor key, `map(select(.P[$k] >= $T)) | st(.P[$k])`.

Top 16:

```
map(. + {P: {model: .x, ask: .a, mid: .m, min_mid: (if .x < .m then .x else .m end)}}) | (group_by(.sp) + [map(select(.sp != "ncaab"))]) | map(. as $rows | ("model","ask","mid","min_mid") as $k | ($rows | group_by(.d) | map(select(length >= 16) | sort_by(0 - .P[$k]) | .[0:16])) as $sl | {k: $k, slates: ($sl|length), hit: (($sl|map(map(.y)|add)|add) / ($sl|map(length)|add)), perfect: ($sl|map(select((map(.y)|add) == 16))|length), mean_prod: (($sl|map(map(.P[$k]|log)|add|exp)|add)/($sl|length))})
```

## Golden values

| Check | Value |
|---|---|
| Tracked NBA, ask 0.90+ | n 3,631; hit 0.9254; ask 0.9342; gap -0.0088 (SE 0.0044); mid gap +0.0005 |
| Tracked NCAAB, `cal_p` 0.90+ | n 4,638; hit 0.9157; model 0.9459; gap -0.0302 (SE 0.0042) |
| NCAAB, model minus mid above 10 pp | n 443; hit 0.7427; model 0.9427 |
| Walk-forward NCAAB model, raw | n 3,359; gap -0.0333; Brier 0.07856 |
| Walk-forward NCAAB model, prior shift / Platt / isotonic / mid | Brier 0.07782 / 0.07750 / 0.07756 / 0.07153 |
| NCAAB top 16 by min(model, mid) | 13 slates; hit 0.9904; 11 perfect |
| Last-fold prior shift on the ask | NBA -0.174; NCAAB -0.228; NHL -0.037 |
