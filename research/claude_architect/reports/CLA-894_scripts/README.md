# CLA-894 helper programs

Read-only against repo data; every output is in this folder. Each `jq` program is one line with no apostrophes, because the parallel runner refuses `jq -f`, multi-line programs and Python. `$D` below stands for `research/claude_architect/reports/CLA-894_scripts` (write the path out in full when running; the runner refuses shell variables). The two long programs are saved as `build_legs.jq` and `stage_e1.jq`; paste their bodies inline between single quotes.

The programs were copied from the session that produced the report. If one fails to parse after copying, the field notes beside it say what it computes.

## Sealed-data guard

`data/raw/nfl_games.csv` was refreshed on 2026-12-30 and may hold scores from December 27 onward. Step 2 keeps only rows with `gameday < "2026-12-27"` before parsing any field. Use the December 26 weekly backfill, not a later one.

## Run order

### 1. Player-game extract (`pg.jsonl`, 27,120 rows)

Program P1 in `../CLA-128_scripts/README.md`, unchanged, with the output path set to this folder.

### 2. Game table (`gm.jsonl`, 1,923 rows)

```
jq -R -c 'def nn(i): (.[i] | if . == "" or . == "NA" or . == null then null else tonumber end); gsub("\"[^\"]*\"";"") | split(",") | select(.[0] != "game_id") | select((.[1] | tonumber) >= 2020) | select(.[4] < "2026-12-27") | select(.[8] != "" and .[8] != "NA") | {g:.[0], s:(.[1]|tonumber), gt:.[2], w:(.[3]|tonumber), day:.[4], aw:.[7], as:nn(8), hm:.[9], hs:nn(10), sp:nn(26), tl:nn(29), roof:.[33], surf:.[34], temp:nn(35), wind:nn(36)}' data/raw/nfl_games.csv > $D/gm.jsonl
```

`sp` is `spread_line` (positive = home favoured), `tl` is `total_line`. The away score field is named `as`, which is a jq keyword: read it as `.["as"]`.

### 3. Legs (`legs.jsonl`, 126,505 rows)

```
cat $D/gm.jsonl $D/pg.jsonl | jq -s -c '<body of build_legs.jq>' > $D/legs.jsonl
```

Golden values: `_meta` = `MU 11.3745, ms 1.46156, ss 0.11648, mi 0.022343, si 0.0056242, nz 813` (identical to CLA-128); 123,322 legs; 3,182 `_tg` rows. Takes about two minutes.

Leg row fields: `c` (class, `mk|ty`), `y`, `m` (own-window margin, larger = safer), `pos`, `s`, `k` (season × 100 + week), `g`, `tm`, `ra` (receivers), `itt`, `fav`, `tl`, `hm`, `od` (1 = outdoors or open roof), `wind` (mph or null), `ok`, `gap`, `dir`, `mdep`, `intr`, `adot`, `inacc`.

Classes: `payd`/`cmp`/`rec`/`recyd` × `floor`, `floor2`, `ceil`, `ceil2`, `brkA` (YES at 1.5× the window median for receivers, 1.25× for quarterbacks), `brkB` (YES at 2× the median); `int|no2`, `int|no3`, `p40|no2`, `p20|yes1`, `p20|yes2`, `r20|yes1`.

### 4. Game-level booster legs (`glegs.jsonl`, 20,490 rows)

```
grep -h -v -F '"c":"_meta"' $D/gm.jsonl $D/legs.jsonl | grep -F -e '"c":"_tg"' -e '"hm":' | jq -s -c 'def r4: (. * 10000 | round / 10000); (reduce (.[] | select(.c == "_tg")) as $r ({}; ($r.k | split("|")) as $p | .[$p[0]] |= ((. // []) + [$r.f]))) as $GF | .[] | select(.hm != null and .sp != null and .tl != null and .hs != null) | . as $q | ($GF[$q.g] // []) as $fs | select(($fs | length) == 2) | ($q.hs + $q["as"]) as $tot | ($q.hs - $q["as"]) as $res | (if $q.sp >= 0 then $res else (0 - $res) end) as $fm | (if $q.sp >= 0 then $q.sp else (0 - $q.sp) end) as $asp | {pos: "G", s: $q.s, k: ($q.s * 100 + $q.w), g: $q.g, tm: "", m: $q.tl, itt: $asp, fav: 0, od: (if ($q.roof == "outdoors" or $q.roof == "open") then 1 else 0 end), wind: $q.wind, ok: ($fs[0].ok + $fs[1].ok), gap: ((($fs[0].gap + $fs[1].gap) / 2) | r4), dir: ((($fs[0].dir + $fs[1].dir) / 2) | r4), mdep: ((($fs[0].mdep + $fs[1].mdep) / 2) | r4), intr: (($fs[0].intr + $fs[1].intr) | r4), adot: ((($fs[0].adot + $fs[1].adot) / 2) | r4), inacc: (($fs[0].inacc + $fs[1].inacc) | r4)} as $b | (((17, 21, 24, 28) as $d | $b + {c: "TC|\($d)", y: (if $tot < $q.tl + $d then 1 else 0 end)}), ((14, 17, 21) as $d | $b + {c: "TF|\($d)", y: (if $tot > $q.tl - $d then 1 else 0 end)}), ((17, 21, 24, 28) as $d | $b + {c: "SF|\($d)", y: (if $fm < $asp + $d then 1 else 0 end)}), ((14, 17, 21, 24) as $d | $b + {c: "SD|\($d)", y: (if (0 - $fm) < $d then 1 else 0 end)}))' > $D/glegs.jsonl
```

`TC` NO Over close +d; `TF` YES Over close −d; `SF` NO favourite by spread +d; `SD` NO underdog by d. For game legs the stage reads `m` = total line and `itt` = absolute spread; `fav` is a constant.

### 5. Walk-forward stage (`e1_*.jsonl`)

Four runs of `stage_e1.jq`, each under two minutes:

```
grep -F '"pos":"QB"' $D/legs.jsonl | jq -s -c '<body of stage_e1.jq>' > $D/e1_qb.jsonl
grep -F '"c":"recyd|' $D/legs.jsonl | jq -s -c '<body of stage_e1.jq>' > $D/e1_recyd.jsonl
grep -F -e '"c":"rec|' -e '"c":"r20|' $D/legs.jsonl | jq -s -c '<body of stage_e1.jq>' > $D/e1_rec.jsonl
jq -s -c '<body of stage_e1.jq>' $D/glegs.jsonl > $D/e1_game.jsonl
```

What the stage does, per class and test season (2022–2026), using earlier seasons only:

- `p0`: `(hits + 1) / (n + 2)`.
- B1 (`p1`): logistic on `[1, z(m), z(itt), z(fav)]`, six Newton steps from the base-rate intercept, ridge 0.001 on the Hessian diagonal.
- One-parameter add-ons with B1 as a fixed offset, three Newton steps: `pg` (gap), `pd` (dir), `pm` (mdep), `pi` (intr), `px` (inacc), `pa` (adot), `po` (roof, centred).
- Two-parameter interactions with offset B1 + roof: `pmo`, `pdo`, `pgo` (feature and feature × centred roof).
- Wind models on training rows with wind, only when there are more than 300: `pw` (wind z), `pmw`, `pdw` (feature and feature × wind z, offset B1 + wind). `wk` = 1 on test rows that have wind and a fitted wind model.
- `_coef` rows hold the fitted coefficients per class and fold (`b1`, `bg`, `bd`, `bm`, `bi`, `bx`, `ba`, `bo`, `mo`, `dq`, `go`, `bw`, `mw`, `dw`; pairs are `[main, interaction]`).

The section 4.9 file `e1_qbfloor2.jsonl` came from the same B1 fit run on `grep -F '"pos":"QB"' $D/legs.jsonl | grep -F -e '|floor' -e '"c":"p20|yes1"'`, with `prep` also carrying `tm`, raw `dir` (`rd`), raw `intr` (`ri`), `itt`, `fav`, and the output reduced to `{c, s, k, g, tm, y, p0, p1, zd, zi, zx, za, zm, rd, ri, itt, fav, dcut}` where `dcut` = training mean of `dir` + 1.2816 SD.

### 6. Aggregations

All read `cat $D/e1_qb.jsonl $D/e1_recyd.jsonl $D/e1_rec.jsonl $D/e1_game.jsonl | grep -v -F '"c":"_coef"' | jq -s -c '…'`.

Per class (`a1_class.jsonl`). Values are `[mean, lo, hi]` × 100,000, clustered on `k`:

```
def ci: [(.[0] * 100000 | round), ((.[0] - 1.96 * .[1]) * 100000 | round), ((.[0] + 1.96 * .[1]) * 100000 | round)]; def cs(f): . as $R | ($R | length) as $N | (($R | map(f) | add) / $N) as $md | ($R | group_by(.k) | map({n: length, sd: (map(f) | add)})) as $c | ($c | length) as $C | (if $C > 1 then ((($c | map((.sd - .n * $md) * (.sd - .n * $md)) | add) * $C / ($C - 1) / ($N * $N)) | sqrt) else 0 end) as $se | [$md, $se]; def bd(a; b): ((.y - a) * (.y - a) - (.y - b) * (.y - b)); def fb(f): (group_by(.s) | map(select(0 > (map(f) | add))) | length); group_by(.c)[] | . as $R | ($R | map(select(.wk == 1))) as $W | {c: $R[0].c, n: ($R | length), hit: ((($R | map(.y) | add) / ($R | length)) * 10000 | round / 100), p1: ((($R | map(.p1) | add) / ($R | length)) * 10000 | round / 100), br1: ((($R | map((.y - .p1) * (.y - .p1)) | add) / ($R | length)) * 100000 | round), b1v0: ($R | cs(bd(.p1; .p0)) | ci), g: ($R | cs(bd(.pg; .p1)) | ci), gf: ($R | fb(bd(.pg; .p1))), d: ($R | cs(bd(.pd; .p1)) | ci), df: ($R | fb(bd(.pd; .p1))), m: ($R | cs(bd(.pm; .p1)) | ci), i: ($R | cs(bd(.pi; .p1)) | ci), x: ($R | cs(bd(.px; .p1)) | ci), a: ($R | cs(bd(.pa; .p1)) | ci), o: ($R | cs(bd(.po; .p1)) | ci), mo: ($R | cs(bd(.pmo; .po) - bd(.pm; .p1)) | ci), dq: ($R | cs(bd(.pdo; .po) - bd(.pd; .p1)) | ci), go: ($R | cs(bd(.pgo; .po) - bd(.pg; .p1)) | ci), nw: ($W | length), w: (if ($W | length) > 50 then ($W | cs(bd(.pw; .p1)) | ci) else null end), mw: (if ($W | length) > 50 then ($W | cs(bd(.pmw; .pw) - bd(.pm; .p1)) | ci) else null end), dw: (if ($W | length) > 50 then ($W | cs(bd(.pdw; .pw) - bd(.pd; .p1)) | ci) else null end)}
```

Per family (`a2_family.jsonl`): the same body after `map(. + {fm: fam}) | group_by(.fm)[]`, plus `weeks`, `p0`, `br0`, `mf`, with

```
def fam: (.c | split("|")) as $p | (if ($p[0] == "TC" or $p[0] == "TF" or $p[0] == "SF" or $p[0] == "SD") then ("booster " + $p[0]) elif ($p[1] == "floor" or $p[1] == "floor2" or .c == "p20|yes1") then "YES floors" elif ($p[1] == "ceil" or $p[1] == "ceil2" or $p[0] == "int" or $p[0] == "p40") then "NO ceilings" elif ($p[1] == "brkA" or $p[1] == "brkB") then ("breakout " + $p[0]) else "mid" end);
```

Ledger (report section 4.8), on `a1_class.jsonl`:

```
jq -s -c '. as $A | (["g","d","m","i","mo","dq","go","mw","dw"] | map(. as $t | ($A | map(.[$t]) | map(select(. != null))) as $v | {t: $t, n: ($v | length), better: ($v | map(select(0 > .[0])) | length), sig_better: ($v | map(select(0 > .[2])) | length), sig_worse: ($v | map(select(.[1] > 0)) | length)})) as $L | {tests: $L, controls: (["x","a","o","w"] | map(. as $t | ($A | map(.[$t]) | map(select(. != null))) as $v | {t: $t, n: ($v | length), better: ($v | map(select(0 > .[0])) | length), sig_better: ($v | map(select(0 > .[2])) | length), sig_worse: ($v | map(select(.[1] > 0)) | length)}))}' $D/a1_class.jsonl
```

Favoured-side calibration (section 4.4):

```
def r4: (. * 10000 | round / 100); def bkt: (if . < 0.85 then "a_lt85" elif . < 0.90 then "b_85_90" elif . < 0.93 then "c_90_93" elif . < 0.96 then "d_93_96" elif . < 0.98 then "e_96_98" else "f_98up" end); map(select(.pos != "G")) as $P | map(select(.pos == "G")) as $Gm | (["player", $P], ["game", $Gm]) as $set | ("p0", "p1", "pg", "pd", "pm") as $m | ($set[1] | map({q: (if .[$m] >= 0.5 then .[$m] else (1 - .[$m]) end), yy: (if .[$m] >= 0.5 then .y else (1 - .y) end)})) as $R | {set: $set[0], m: $m, n: ($R | length), brier: (($R | map((.yy - .q) * (.yy - .q)) | add) / ($R | length) * 100000 | round), ge90: ($R | map(select(.q >= 0.90)) | [length, ((map(.q) | add) / length | r4), ((map(.yy) | add) / length | r4)]), ge95: ($R | map(select(.q >= 0.95)) | [length, ((map(.q) | add) / length | r4), ((map(.yy) | add) / length | r4)]), bk: ($R | group_by(.q | bkt) | map([(.[0].q | bkt), length, ((map(.q) | add) / length | r4), ((map(.yy) | add) / length | r4)]))}
```

Marked-up versus marked-down legs among B1's 90%+ legs (section 4.4). The side is fixed by B1, so `up`/`down` arrays are `[n, hit, B1, model]`:

```
def r2: (. * 10000 | round / 100); def fam: (.c | split("|")) as $p | (if .pos == "G" then "boosters" elif ($p[1] == "floor" or $p[1] == "floor2" or .c == "p20|yes1") then "YES floors" elif ($p[1] == "ceil" or $p[1] == "ceil2" or $p[0] == "int" or $p[0] == "p40") then "NO ceilings" elif ($p[1] == "brkA" or $p[1] == "brkB") then "NO median-multiple" else "mid" end); map(. + {fm: fam, s1: (.p1 >= 0.5)}) | map(select((if .s1 then .p1 else (1 - .p1) end) >= 0.90)) | group_by(.fm)[] | . as $G | ("pg", "pd", "pm") as $m | ($G | map({k, e: ((if .s1 then .y else (1 - .y) end) - (if .s1 then .p1 else (1 - .p1) end)), dz: ((if .s1 then .[$m] else (1 - .[$m]) end) - (if .s1 then .p1 else (1 - .p1) end)), yy: (if .s1 then .y else (1 - .y) end), q1: (if .s1 then .p1 else (1 - .p1) end)} | . + {z: (if .dz > 0.005 then 2 elif .dz < (0 - 0.005) then 0 else 1 end)})) as $R | ($R | map(select(.z == 2))) as $H | ($R | map(select(.z == 0))) as $O | select(($H | length) > 0 and ($O | length) > 0) | (($H | map(.e) | add) / ($H | length)) as $mh | (($O | map(.e) | add) / ($O | length)) as $mo | ($R | group_by(.k) | map(map(if .z == 2 then (.e - $mh) / ($H | length) elif .z == 0 then (0 - (.e - $mo) / ($O | length)) else 0 end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {fam: $G[0].fm, m: $m, n90: ($R | length), base_hit: (($R | map(.yy) | add) / ($R | length) | r2), base_pred: (($R | map(.q1) | add) / ($R | length) | r2), up: [($H | length), (($H | map(.yy) | add) / ($H | length) | r2), (($H | map(.q1) | add) / ($H | length) | r2), (($H | map(.q1 + .dz) | add) / ($H | length) | r2)], down: [($O | length), (($O | map(.yy) | add) / ($O | length) | r2), (($O | map(.q1) | add) / ($O | length) | r2), (($O | map(.q1 + .dz) | add) / ($O | length) | r2)], up_minus_down: (($mh - $mo) | r2), lo: (($mh - $mo - 1.96 * $se) | r2), hi: (($mh - $mo + 1.96 * $se) | r2)}
```

### 7. Flag contrasts (sections 4.5 and 4.9)

Shared helper: residual difference (flagged minus rest) of `y − p1`, clustered on the key `kf`:

```
def r2: (. * 10000 | round / 100); def dd(f; kf): . as $R | ($R | map(select(f))) as $H | ($R | map(select(f | not))) as $O | (($H | map(.y - .p1) | add) / ($H | length)) as $mh | (($O | map(.y - .p1) | add) / ($O | length)) as $mo | ($R | group_by(kf) | map(map(if f then (.y - .p1 - $mh) / ($H | length) else (0 - (.y - .p1 - $mo) / ($O | length)) end) | add)) as $ci | ($ci | length) as $C | (($ci | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {nf: ($H | length), hit_f: (($H | map(.y) | add) / ($H | length) | r2), p1_f: (($H | map(.p1) | add) / ($H | length) | r2), nr: ($O | length), hit_r: (($O | map(.y) | add) / ($O | length) | r2), p1_r: (($O | map(.p1) | add) / ($O | length) | r2), resid_diff: (($mh - $mo) | r2), lo: (($mh - $mo - 1.96 * $se) | r2), hi: (($mh - $mo + 1.96 * $se) | r2), clusters: $C};
```

- Section 4.5 cells: on floor rows of the three player `e1` files (`grep -h -F -e '|floor' -e '"c":"p20|yes1"' … | grep -v -F '"c":"_coef"'`), split QB and non-QB, flags `.od == 1 and .zm >= 0.43`, `.wz >= 1` on rows with wind, and `.zm >= 0.43` within windy and within calm rows; clustered on `.k`.
- Section 4.9 slices: on `e1_qbfloor2.jsonl`, `$M` = rows with class `payd|floor` or `cmp|floor`; flags `.zd >= 1.2816`, `(0 - 1.2816) >= .zi`, `(0 - 1.2816) >= .zx`, `.zm >= 1.2816`, `(0 - 1.2816) >= .zd`; cluster key `(.tm + (.s | tostring))`.
- Volume and favourite splits: join `natt` from the `_tg` rows by `g|tm`; split at the median (329 attempts) and at `fav >= 3`.

Season-by-season walk-forward of the flag (section 4.9):

```
jq -s -c 'def sig: (1 / (1 + ((0 - .) | exp))); def lgt: ((. / (1 - .)) | log); map(select(.c == "payd|floor" or .c == "cmp|floor")) as $M | [(2023, 2024, 2025, 2026) as $S | ($M | map(select(.s < $S and .zd >= 1.2816))) as $tr | (reduce range(0; 10) as $n (0; . as $b | ($tr | map(((.p1 | lgt) + $b) | sig)) as $q | ([range(0; $tr | length) | ($tr[.].y - $q[.])] | add) as $g | ($q | map(. * (1 - .)) | add) as $h | ($b + ($g - 2 * $b) / ($h + 2)))) as $dl | {S: $S, ntr: ($tr | length), dl: ($dl * 1000 | round / 1000), rows: ($M | map(select(.s == $S)) | map(. as $r | (if .zd >= 1.2816 then (((.p1 | lgt) + $dl) | sig) else .p1 end) as $p2 | {k: $r.k, ts: ($r.tm + ($r.s | tostring)), fl: (if $r.zd >= 1.2816 then 1 else 0 end), d: (($r.y - $p2) * ($r.y - $p2) - ($r.y - $r.p1) * ($r.y - $r.p1))}))}] as $F | ($F | map(.rows) | add) as $R | ($R | length) as $N | (($R | map(.d) | add) / $N) as $md | ($R | group_by(.ts) | map({n: length, sd: (map(.d) | add)})) as $c | ($c | length) as $C | ((($c | map((.sd - .n * $md) * (.sd - .n * $md)) | add) * $C / ($C - 1) / ($N * $N)) | sqrt) as $se | {folds: ($F | map({S, ntr, dl, n_flag: (.rows | map(.fl) | add), d_flag_x1e5: ((.rows | map(select(.fl == 1) | .d) | if length > 0 then (add / length * 100000 | round) else null end))})), n: $N, dbr_x1e5: ($md * 100000 | round), lo: (($md - 1.96 * $se) * 100000 | round), hi: (($md + 1.96 * $se) * 100000 | round), clusters: $C}' $D/e1_qbfloor2.jsonl
```

Golden values: shifts 0.248, 0.315, 0.361, 0.361; pooled −25 [−50, +1] on 2,740 legs, 126 clusters.

## Traps met

- Earlier briefs' large extracts (`CLA-128_scripts/pg.jsonl`, `legs_all.jsonl`, `tg.jsonl`; `CLA-066`, `CLA-081`, `CLA-086` leg files) are no longer on disk. Rebuild from raw files with steps 1–3; it takes about three minutes.
- A field named `as` must be read as `.["as"]`.
- `_coef` rows contain `"cl":"payd|floor"`, so a `grep -F '|floor'` on an `e1` file also catches them; drop them with `grep -v -F '"c":"_coef"'`.
- A local `def` placed after `… as $x |` closes over the bound variables; that is how `prep` sees the training constants.
- Five expanding training windows share most of their rows. Five matching coefficient signs are not five confirmations; score the out-of-sample Brier.
- A constant baseline and a game-line baseline can disagree about whether a flag is "priced": check both before writing the interpretation.
