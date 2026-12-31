# CLA-954 scripts: walk-forward validation of the "already do" table, pass 4

Claude Architect worker 6, 2026-12-30, 06:54–07:25 AM PT. Research only.

- Every number came from inline single-line `jq` programs (`python3` needs approval in this runner). `cla954_anchor_rank_shadow.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout.** Outcomes come only from `CLA-781_scripts/g781.jsonl`, which holds tracker legs with game-date tokens Dec 3–26 (filtered before any result was joined, see that folder's README). The pool extracts hold quotes and anchor fields for Dec 26–30 game tokens and **no outcomes**. Top-level pool fields were never printed (the `watch_items` text quotes sealed hit rates); leg fields were selected by name.

Paths: `S` = this directory, `G` = `research/claude_architect/reports/CLA-781_scripts/g781.jsonl`, `POOL` = `data/prewarm_pool/pool_2026*.json`. Type absolute paths when pasting; no `cd`.

## Files

| File | Rows | What |
|---|---:|---|
| `f0.jsonl` | 16,111 | Feature rows from `G`: mid 0.85+, width 8c or less, ask 0.99 or less, bid above 0 |
| `f954.jsonl` | 16,111 | `f0` + `xdr` (as-of class residual from strictly earlier dates) |
| `wf_full.jsonl` | 16 | One object per test date: `coef` (8), `nt`, `rows` (scored legs with `ps`) |
| `wf_arms.jsonl` | 16 | One object per test date: `coefs` (6 arms), `rows` (`l`, `pa` = 6 arm probabilities) |
| `s1_stack_cells.json` | | Stack vs mid: slices, classes, bands |
| `s2_arm_cells.json` | | Six arms vs mid |
| `s3_selection.json` | | Top-16 / top-40 selection and threshold swap sets |
| `s6_swap_profile.json` | | Profile of promoted and demoted legs; steam buckets |
| `frozen_stack_v1.json` | | Weights fit on all 22 dates, naive SE |
| `pool_sharp.jsonl` | 20,206 | Pool legs with a non-null `sharp_p`, all 215 builds |
| `pool_all.jsonl` | 57,016 | Every pool leg, all builds: quote, `sharp_p`, `best_p`, `rank_p`, `model_p`, phase, start |
| `s4_anchor_cells.json` | | Anchor minus mid by sport, market, side; flips; audit counts |
| `rank_test.jsonl` | 210 | Per-snapshot ticket fills, no mid floor (placer minimum price 0.80) |
| `s5_rank_floor90.json` | | Ranking summary with the 0.90 mid floor |
| `multiple_testing_ledger.jsonl` | 6 families | 100 looks |
| `cla954_anchor_rank_shadow.py` | | Shadow layer `cla954.anchor_rank_shadow.v1` (unexecuted) |

`g781` fields used: `l` leg id, `s` sport, `cls` class, `side`, `g` game token, `d` date, `a1`/`b1` ask and bid at the decision quote, `m` mid, `w` width in cents, `st` mid change against the last quote 60+ min older, `qa` quote age in minutes, `cp1` production `cal_p`, `prop`, `mk`, `V` G715 verdict, `y` outcome.

## Programs

### P1 feature rows
```
jq -c 'def lgt: (. / (1 - .)) | log; def clip(a; b): if . < a then a elif . > b then b else . end; select(.m != null and .m > 0.8499 and .w < 9 and .a1 < 0.991 and .b1 > 0) | (1 - .b1) as $q2 | .a1 as $a | (if ($a + $q2) > 1.0000001 then (reduce range(0; 40) as $i ([1, 8]; ((.[0] + .[1]) / 2) as $k | if ((pow($a; $k) + pow($q2; $k)) > 1) then [$k, .[1]] else [.[0], $k] end) | ((.[0] + .[1]) / 2) as $k | pow($a; $k)) else $a end) as $pw | (.l|split(":")[0]|split("-")) as $tk | {l, d, s, cls, side, g, ent: (.g + "|" + (if .prop then $tk[2] elif .mk == "total" then "T" elif .mk == "spread" then ("S" + ($tk[2]|gsub("[0-9]";""))) else "M" end)), y, m, a: .a1, w, pw: $pw, xdev: (($pw|lgt) - (.m|lgt)), xw: (.w / 100), xst: ((.st // 0)|clip(0 - 0.1; 0.1)), xage: (((.qa|clip(0; 100000)) + 1)|log / 5), xmod: (if .cp1 == null then 0 else ((((.cp1|clip(0.02; 0.98))|lgt) - (.m|lgt))|clip(0 - 2; 2)) end), xside: (if .side == "no" then 1 else 0 end), cp: .cp1, V}' G > S/f0.jsonl
```

### P2 as-of class drift
```
jq -s -c 'sort_by(.d) | group_by(.d) | foreach .[] as $G ({S: {}, out: []}; .S as $S | .out = ($G | map(. as $r | ($S[$r.s + "|" + $r.cls] // {n: 0, r: 0}) as $c | $r + {xdr: ($c.r / ($c.n + 200))})) | .S = (reduce $G[] as $r ($S; ($r.s + "|" + $r.cls) as $k | .[$k] = {n: ((.[$k].n // 0) + 1), r: ((.[$k].r // 0) + $r.y - $r.m)})); .out[])' S/f0.jsonl > S/f954.jsonl
```

### P3 walk-forward fit, full stack (about 2.5 min)
Shared defs `DEFS`:
```
def sg: 1 / (1 + ((0 - .)|exp)); def lgt: (. / (1 - .))|log; def solve($A; $b): ($b|length) as $n | (reduce range(0; $n) as $i ([$A, $b]; .[0] as $M | .[1] as $v | $M[$i][$i] as $pv | ($M[$i]|map(. / $pv)) as $ri | ($v[$i] / $pv) as $vi | [[range(0; $n) as $r | if $r == $i then $ri else ($M[$r][$i]) as $f | [range(0; $n) as $c | ($M[$r][$c] - $f * $ri[$c])] end], [range(0; $n) as $r | if $r == $i then $vi else ($v[$r] - $M[$r][$i] * $vi) end]]) | .[1]); def fit($T; $k): reduce range(0; 7) as $it ([range(0; $k)|0]; . as $b | (reduce $T[] as $r ({g: [range(0; $k)|0], H: [range(0; $k)|[range(0; $k)|0]]}; ($r.x) as $x | (($r.o + ([range(0; $k)|($b[.] * $x[.])]|add))|sg) as $p | ($r.y - $p) as $e | ($p * (1 - $p)) as $w | {g: [range(0; $k) as $j | (.g[$j] + $e * $x[$j])], H: [range(0; $k) as $j | [range(0; $k) as $c | (.H[$j][$c] + $w * $x[$j] * $x[$c])]]})) as $S | ([range(0; $k) as $j | ($S.g[$j] - 0.01 * $b[$j])]) as $g | ([range(0; $k) as $j | [range(0; $k) as $c | ($S.H[$j][$c] + (if $j == $c then 0.01 else 0 end))]]) as $H | solve($H; $g) as $dl | [range(0; $k) as $j | ($b[$j] + $dl[$j])]);
```
Program:
```
jq -s -c 'DEFS [0,1,2,3,4,5,6,7] as $M | ($M|length) as $k | (map([1, .xdev, (.xw * 10), (.xst * 10), .xage, .xmod, .xside, (.xdr * 10)] as $f | {l, d, s, cls, side, ent, y, m, a, w, cp, V, o: (.m|lgt), x: [$M[] as $i | $f[$i]]})) as $R | ($R|map(.d)|unique) as $D | range(6; ($D|length)) as $i | $D[$i] as $dt | ($R|map(select(.d < $dt))) as $T | fit($T; $k) as $b | {coef: $b, d: $dt, nt: ($T|length), rows: [$R[] | select(.d == $dt) | . as $r | {l, d, s, cls, side, ent, y, m, a, w, cp, V, ps: (($r.o + ([range(0; $k)|($b[.] * $r.x[.])]|add))|sg)}]}' S/f954.jsonl > S/wf_full.jsonl
```
The solver has no pivoting; the ridge of 0.01 keeps the Hessian positive definite. One object per fold avoids a top-level comma stream, which this runner refuses.

### P4 walk-forward fit, six arms
```
jq -s -c 'DEFS [[0],[0,1],[0,2,3,4],[0,5],[0,6],[0,7]] as $MM | (map([1, .xdev, (.xw * 10), (.xst * 10), .xage, .xmod, .xside, (.xdr * 10)] as $f | {l, d, y, o: ((.m / (1 - .m))|log), f: $f})) as $R | ($R|map(.d)|unique) as $D | range(6; ($D|length)) as $i | $D[$i] as $dt | ($R|map(select(.d < $dt))) as $T0 | ($R|map(select(.d == $dt))) as $E0 | [$MM[] as $M | ($M|length) as $k | ($T0|map({y, o, x: [$M[] as $i | .f[$i]]})) as $T | fit($T; $k) as $b | {b: $b, ps: ($E0|map(. as $r | [$M[] as $i | $r.f[$i]] as $x | (($r.o + ([range(0; $k)|($b[.] * $x[.])]|add))|sg)))}] as $A | {d: $dt, coefs: ($A|map(.b)), rows: [range(0; ($E0|length)) as $j | {l: $E0[$j].l, pa: ($A|map(.ps[$j]))}]}' S/f954.jsonl > S/wf_arms.jsonl
```

### P5 stack cells (`s1_stack_cells.json`)
```
jq -s -c 'def cse(f): length as $n | ((map(f)|add) / $n) as $mu | (group_by(.d)|map((map(f)|add) - (length * $mu))) as $G | [$mu, ((($G|map(. * .)|add)|sqrt) / $n)]; def ll(p): if .y == 1 then (0 - (p|log)) else (0 - ((1 - p)|log)) end; def cell: {n: length, dates: (map(.d)|unique|length), hit: ((map(.y)|add) / length * 10000|round / 100), mid: ((map(.m)|add) / length * 10000|round / 100), stack: ((map(.ps)|add) / length * 10000|round / 100), gap_mid_pp: (cse(.y - .m)|map(. * 10000|round / 100)), gap_stack_pp: (cse(.y - .ps)|map(. * 10000|round / 100)), br_mid: ((map((.y - .m) * (.y - .m))|add) / length * 100000|round / 100000), dbrier_e5: (cse((.y - .ps) * (.y - .ps) - (.y - .m) * (.y - .m))|map(. * 10000000|round / 100)), dlogloss_e5: (cse(ll(.ps) - ll(.m))|map(. * 10000000|round / 100))}; (map(.rows)|add) as $R | ($R|map(select(.m > 0.8999))) as $H | {all85: ($R|cell), all90: ($H|cell), m85_90: ($R|map(select(.m < 0.8999))|cell), by_cls: ($H|group_by(.s + "|" + .cls)|map({k: (.[0].s + "|" + .[0].cls)} + cell)), band: ($H|group_by(if .m < 0.93 then "a90_93" elif .m < 0.96 then "b93_96" else "c96_99" end)|map({k: (if .[0].m < 0.93 then "a90_93" elif .[0].m < 0.96 then "b93_96" else "c96_99" end)} + cell)), pass: ($H|map(select(.V == "PASS"))|cell), tight5: ($H|map(select(.w < 6))|cell)}' S/wf_full.jsonl
```
`cse(f)` returns `[mean, date-clustered SE]`: per-date sums of centred values, root of the sum of squares over n.

### P6 arm cells (`s2_arm_cells.json`)
```
cat S/wf_arms.jsonl S/f954.jsonl | jq -n -c 'def cse(f): length as $n | ((map(f)|add) / $n) as $mu | (group_by(.d)|map((map(f)|add) - (length * $mu))) as $G | [($mu * 10000000|round / 100), ((($G|map(. * .)|add)|sqrt) / $n * 10000000|round / 100)]; (reduce inputs as $r ({P: {}, R: [], C: null}; if ($r|has("coefs")) then (reduce $r.rows[] as $q (.; .P[$q.l] = $q.pa) | .C = $r.coefs) else .R += [$r] end)) as $A | [$A.R[] | select($A.P[.l] != null) | {d, s, cls, y, m, w, pa: $A.P[.l]}] as $R | ($R|map(select(.m > 0.8999))) as $H | ["level","devig","width_steam_age","model","side","drift"] as $N | {n90: ($H|length), arms: [range(0; 6) as $j | {arm: $N[$j], coef_last: ($A.C[$j]|map(. * 1000|round / 1000)), all90: ($H|cse((.y - .pa[$j]) * (.y - .pa[$j]) - (.y - .m) * (.y - .m))), props: ($H|map(select(.cls == "yes_floor" or .cls == "no_ceiling"))|cse((.y - .pa[$j]) * (.y - .pa[$j]) - (.y - .m) * (.y - .m))), lines: ($H|map(select(.cls != "yes_floor" and .cls != "no_ceiling"))|cse((.y - .pa[$j]) * (.y - .pa[$j]) - (.y - .m) * (.y - .m))), floors: ($H|map(select(.cls == "yes_floor"))|cse((.y - .pa[$j]) * (.y - .pa[$j]) - (.y - .m) * (.y - .m))), gap_pp: (($H|map(.y - .pa[$j])|add) / ($H|length) * 10000|round / 100)}]}'
```

### P7 selection (`s3_selection.json`)
```
jq -s -c 'def pick($L; $K): reduce $L[] as $r ({o: [], seen: {}}; if ((.o|length) < $K) and ((.seen[$r.ent] // false)|not) then (.o += [$r] | .seen[$r.ent] = true) else . end) | .o; def sel($U; $K): ($U|group_by(.d)|map(select(length > ($K * 2)) | . as $G | pick(($G|sort_by(0 - .ps)); $K) as $A | pick(($G|sort_by(0 - .m)); $K) as $B | {d: $G[0].d, ha: ($A|map(.y)|add), hb: ($B|map(.y)|add), na: ($A|length), nb: ($B|length), ma: (($A|map(.m)|add) / ($A|length)), mb: (($B|map(.m)|add) / ($B|length)), ov: ($A|map(.l) as $la | $B|map(select(.l as $x | $la|index($x)))|length)})) as $D | {dates: ($D|length), stack_hits: ($D|map(.ha)|add), stack_n: ($D|map(.na)|add), mid_hits: ($D|map(.hb)|add), mid_n: ($D|map(.nb)|add), overlap: ($D|map(.ov)|add), stack_meanmid: (($D|map(.ma)|add) / ($D|length) * 10000|round / 100), mid_meanmid: (($D|map(.mb)|add) / ($D|length) * 10000|round / 100), clean_stack: ($D|map(select(.ha == .na))|length), clean_mid: ($D|map(select(.hb == .nb))|length), date_wins_stack: ($D|map(select(.ha > .hb))|length), date_wins_mid: ($D|map(select(.hb > .ha))|length)}; def sw: {n: length, hit: (if length > 0 then ((map(.y)|add) / length * 10000|round / 100) else null end), mid: (if length > 0 then ((map(.m)|add) / length * 10000|round / 100) else null end), stack: (if length > 0 then ((map(.ps)|add) / length * 10000|round / 100) else null end)}; (map(.rows)|add) as $R | ($R|map(select(.m > 0.8999 and .w < 6))) as $T | {top16_all: sel($T; 16), top16_props: sel(($T|map(select(.cls == "yes_floor" or .cls == "no_ceiling"))); 16), top16_floors: sel(($T|map(select(.cls == "yes_floor"))); 16), top40_all: sel($T; 40), swap90: {promoted: ($R|map(select(.ps > 0.8999 and .m < 0.8999))|sw), demoted: ($R|map(select(.m > 0.8999 and .ps < 0.8999))|sw)}, swap93: {promoted: ($R|map(select(.ps > 0.9299 and .m < 0.9299))|sw), demoted: ($R|map(select(.m > 0.9299 and .ps < 0.9299))|sw)}, swap96: {promoted: ($R|map(select(.ps > 0.9599 and .m < 0.9599))|sw), demoted: ($R|map(select(.m > 0.9599 and .ps < 0.9599))|sw)}}' S/wf_full.jsonl
```
Ties on the mid are broken by file order (`sort_by` is stable).

### P8 swap profile and steam buckets (`s6_swap_profile.json`)
Join `wf_full.jsonl` scores to `f954.jsonl` by leg id with `cat A B | jq -n 'reduce inputs …'` dispatching on `has("coef")`; then for each swap set report mean width, mean `xst`, counts with `xst` above +0.0099 and below −0.0099, class mix; and hit / mid / stack by steam bucket at mid 0.90+.

### P9 frozen weights (`frozen_stack_v1.json`)
Same `sg`, `solve`; `gh($T; $k; $b)` returns the ridge-penalised gradient and Hessian; `fit` runs 7 Newton steps on all 16,111 rows; naive SE of weight j is the square root of element j of `solve(H; e_j)`.

### P10 pool extracts (price fields only)
```
cat POOL | jq -c '.generated_pt as $g | .legs[]? | select(.sharp_p != null) | {gen: $g, t: .ticker, side, sp: .sport, k: .kind, prot: .protected, a: .side_ask, b: .side_bid, shp: .sharp_p, bp: .best_p, rp: .rank_p, mp: .model_p, nb: .sharp_books, tier: .sharp_tier, src: .sharp_source, ph: .phase, sam: .sharp_age_min, st: .start_utc}' > S/pool_sharp.jsonl
cat POOL | jq -c '.generated_pt as $g | .legs[]? | {gen: $g, t: .ticker, side, sp: .sport, k: .kind, prot: .protected, a: .side_ask, b: .side_bid, shp: .sharp_p, bp: .best_p, rp: .rank_p, mp: .model_p, ph: .phase, st: .start_utc, ps: .prob_source}' > S/pool_all.jsonl
```

### P11 anchor cells (`s4_anchor_cells.json`)
```
jq -s -c 'map(select(.ph == "pregame" and .a != null and .b != null and .b > 0 and .st != null) | . + {ge: ((.gen[0:19] + "Z"|fromdateiso8601) + 28800), se: (.st[0:19] + "Z"|fromdateiso8601), m: ((.a + .b) / 2), w: (((.a - .b) * 100)|round), gk: (.t|split("-")[1])}) | map(select((.ge + 10800) < .se and .w < 9 and .a < 0.991)) | group_by(.t + ":" + .side) | map(max_by(.ge)) | . as $U | ($U|map(select(.m > 0.8999 or .shp > 0.8999))) as $H | {unique_legs: ($U|length), in90: ($H|length), games: ($H|map(.gk)|unique|length), slate_tokens: ($H|map(.gk[0:7])|unique), flips: {shp90_mid_lt90: ($H|map(select(.shp > 0.8999 and .m < 0.8999))|length), mid90_shp_lt90: ($H|map(select(.m > 0.8999 and .shp < 0.8999))|length), abs_gt2: ($H|map(select((.shp - .m) > 0.02 or (.m - .shp) > 0.02))|length), abs_gt5: ($H|map(select((.shp - .m) > 0.05 or (.m - .shp) > 0.05))|length)}, audit: ($U|map(select(.mp != null)) | {n: length, blk_shp: (map(select((.mp - .shp) > 0.07 or (.shp - .mp) > 0.07))|length), blk_mid: (map(select((.mp - .m) > 0.07 or (.m - .mp) > 0.07))|length)}), cells: ($H|group_by(.sp + "|" + .k + "|" + .side)|map(. as $C | ($C|length) as $n | (($C|map(.shp - .m)|add) / $n) as $mu | ($C|group_by(.gk)|map(map(.shp - .m - $mu)|add)) as $G | [$C[0].sp, $C[0].k, $C[0].side, $n, ($G|length), (($C|map(.shp)|add) / $n * 1000|round / 10), (($C|map(.m)|add) / $n * 1000|round / 10), ($mu * 1000|round / 10), ((($G|map(. * .)|add)|sqrt) / $n * 1000|round / 10)]))}' S/pool_sharp.jsonl
```
`gen` is Pacific wall clock (−08:00), so +28,800 s gives UTC; `st` is UTC. Cell columns: sport, kind, side, legs, games, mean anchor %, mean mid %, mean gap pp, game-clustered SE pp.

### P12 ranking test
Per-snapshot fills (`rank_test.jsonl` omits the `.m > 0.8999` filter and uses `.a > 0.7999`; `s5_rank_floor90.json` is the version below plus an aggregation step):
```
jq -s -c 'def ent: (.t|split("-")) as $k | ($k[0] + "|" + $k[1] + "|" + (($k[2] // "")|gsub("[0-9]";""))); def fill($L; $tg): reduce $L[] as $r ({n: 0, la: 0, lm: 0, seen: {}}; if (.la > $tg) and ((.seen[$r.e] // false)|not) then (.n += 1 | .la += ($r.a|log) | .lm += ($r.m|log) | .seen[$r.e] = true) else . end) | {n, la, lm, ok: ((.la > $tg)|not)}; map(select(.ph == "pregame" and .a != null and .b != null and .b > 0 and .st != null and .rp != null and .a < 0.991) | . + {ge: ((.gen[0:19] + "Z"|fromdateiso8601) + 28800), se: (.st[0:19] + "Z"|fromdateiso8601), m: ((.a + .b) / 2), w: (((.a - .b) * 100)|round)} | select((.ge + 10800) < .se and .w < 9 and .m > 0.8999) | . + {e: ent}) | group_by(.gen) | map(select(length > 39) | . as $U | (0 - (10|log)) as $tg | (0 - (4|log)) as $t4 | {gen: $U[0].gen, n: ($U|length), rp: fill(($U|sort_by(0 - .rp)); $tg), ask: fill(($U|sort_by(0 - .a)); $tg), mid: fill(($U|sort_by(0 - .m)); $tg), drag: fill(($U|sort_by((.m|log) / (.a|log))); $tg), rp4: fill(($U|sort_by(0 - .rp)); $t4), ask4: fill(($U|sort_by(0 - .a)); $t4), mid4: fill(($U|sort_by(0 - .m)); $t4), drag4: fill(($U|sort_by((.m|log) / (.a|log))); $t4)})' S/pool_all.jsonl
```
Aggregation: medians over snapshots where the target was reached of `n`, `exp(-la)` (posted multiple), `exp(lm)` (all-hit probability), `exp(lm / n)` (mean leg mid), `lm / la` (ticket drag).

## Check values

| Check | Value |
|---|---|
| `f954.jsonl` rows / at mid 0.90+ | 16,111 / 10,149 |
| Test rows, mid 0.85+ / 0.90+ | 11,715 / 7,370 |
| Fold training counts, first and last | 4,396 / 15,531 |
| Stack − mid Brier at 0.90+ | +6.91 ×10⁻⁵, SE 4.53 |
| Level arm at 0.90+ | −0.98 ×10⁻⁵, SE 0.79 |
| Top-16 all classes, stack / mid hits | 218 / 216 of 224 |
| Unique strict-pregame pool legs / in the 90%+ region | 672 / 556 |
| `OVER` legs (anchor 0.90+, mid under 0.90) | 62 |
| Snapshots with 40+ legs at mid 0.90+ | 156 |
| 4x all-hit probability, `rank_p` / drag | 11.9% / 20.55% |

## jq notes from this run

- A function named after the usual word for log-odds is refused (substring rule); it is `lgt` here.
- `X | log / 5` is `log(X) / 5`. `(.a + .b) / 2` must be wrapped before `as`.
- Background `jq -s` fits: full stack about 2.5 min, six arms about 2 min, run side by side without trouble.
