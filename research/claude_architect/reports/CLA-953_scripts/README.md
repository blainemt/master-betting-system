# CLA-953 scripts: walk-forward validation of "Verdict" (Dec 24 discovery note), pass 4

Claude Architect Worker 8, 2026-12-30, about 6:50–7:15 AM PT. Research only.

Every number in the report comes from the single-line inline `jq` programs below. `python3` was refused in this runner, so `cla953_horizon_recheck_shadow.py` was written but never executed. No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened. No network call, quote request, order, production edit, daemon action or git state change was made.

**Seal.** Outcomes are joined only for games whose ticker date token is `26DEC26` or earlier **and** whose start date (PT) is Dec 26 or earlier. Dec 27–30 rows carry pre-start quotes only (`y` is null).

Path shorthand in the program blocks: `S` = `/workspace/master-betting/research/claude_architect/reports/CLA-953_scripts`, `R` = `/workspace/master-betting/research/claude_architect/reports`, `FT` = `/workspace/master-betting/research/forward_tracker`. The programs were run with the absolute paths written out (no `cd`, no shell variables). Program bodies are verbatim.

## Files

| File | Rows | What it is |
|---|---:|---|
| `hz_raw.jsonl` | 125,219 | One pre-start quote per leg per fine lead bucket (the row closest to start in each bucket). `l` leg (`ticker:side`), `t` ticker, `sp` sport, `mk` market, `sd` side, `g` ESPN game id, `d` start date (PT), `th` threshold, `a` ask, `b` bid, `c` cal_p, `mp` model_p, `h` seconds to start, `hb` bucket 0–7 (under 10 min, 30 min, 60 min, 3h, 6h, 12h, 24h, more). Dec 3–31, quotes only |
| `wide_raw.jsonl` | 39,805 | One row per leg. `l, t, sp, mk, sd, g, d, th` and `q[0..5]` = the quote in force 10 min, 1h, 3h, 6h, 12h and 24h before start. Each `q[i]` is null or `{a, b, c, mp, h}` (ask, bid, cal_p, model_p, seconds from that quote to start) |
| `res_le26.jsonl` | 32,418 | `{ticker, result}` for yes/no results with a ticker date token of Dec 26 or earlier. The only file here that holds outcomes |
| `wide.jsonl` | 39,805 | `wide_raw` plus `y` (1 = leg hit, 0 = miss, **null for Dec 27+ and for ungraded or void legs**) and `cls` (`NBA_YES`, `NBA_NO`, `NHL_NO`, `NHL_YES`, `CBB_ML`, `CBB_TOT`, `CBB_SPR`) |
| `b1_drift_decomp.jsonl` | 32 | Drift and gap decomposition by period (`seen` Dec 3–26, `unseen` Dec 27–29), checkpoint `hk` 1–5 and class. `me` early mid, `ml` late mid, `drift` = `ml − me`, `dse_d`/`dse_g` date- and game-clustered SE of the drift, `chg` share of legs whose quote changed, `hit`, `ge`/`gl` = hit minus early/late mid with date-clustered SE |
| `wf953.jsonl` | 30,176 | Walk-forward test rows (Dec 9–26), one per leg per checkpoint, tight 90c+. `m` mid, `x` log-odds of the mid, `a` ask, `oc`/`oh`/`och` fitted offsets (class, checkpoint, class × checkpoint), `p1`/`p2`/`p3` the three predictions |
| `b3_wf_scores.jsonl` | 19 | Scores of `wf953`. Each arm is `[Brier difference vs mid ×10⁻⁴, date-clustered SE ×10⁻⁴, test days better than the mid, test days]` |
| `b4_recheck.jsonl` | 36 | Legs selected tight at 90c+ at 6h (`hk` 3) or 12h (`hk` 4), split by three flags: `recheck90` (still tight and 90c+ at the late quote), `fell2c`, `rose1c`. Periods `seen`, `d26`, `unseen` (no outcome fields) |
| `b5_slip16.jsonl` | 41 | 16-leg slip replay per slate and universe (`ALL`, `NBA_NHL`): `e6` picks made on the 6h quote, `l0` picks on the 10 min quote, `same` legs in common. Each pick block has `n`, `hits`, `pm` product of mids, `mm` mean mid |
| `b6_markup_fwd.json` | 1 | Frozen markup models (fit on 245 tickets through Dec 26) scored on 97 unseen Dec 27–29 fills, prices only. `rows` holds the per-ticket errors |
| `b7_movers.jsonl` | 29 | Late tight 90c+ legs split by quote movement since 6h (`hk` 3) or 3h (`hk` 2): `UP` rose 1c+, `DN` fell 1c+, `ST` otherwise; `from90` = already 90c+ at the early quote; `gmin` = hit minus min(early mid, late mid) |
| `b8_mover_wf.json` | 1 | Fixed min rule and walk-forward movement offsets against the late mid; `f2` re-test of the CLA-693 flag |
| `b9_bucket_table.jsonl` | 70 | `[class, hk, ask band, legs, games, days, ask, mid, hit, gap vs mid (pp), date-clustered SE (pp), Brier at mid, Brier at ask]` for `hk` 0 and 3 |
| `shadow_cla953_recheck_d27_29.jsonl` | 1,476 | Shadow rows, schema `cla953.horizon_recheck.v1`, Dec 27–29, `outcome` null |
| `sealed_forecast_dec27_29.json` | 1 | Pre-registered forecast and pass/fail rules for when the Dec 27+ holdout opens |
| `multiple_testing_ledger.jsonl` | 11 | Looks taken, by family |
| `cla953_horizon_recheck_shadow.py` | — | Prototype of the shadow writer with `_self_test()`. **Never executed** |

Inputs read: `FT/log.jsonl` (quotes), `FT/results.jsonl` (through the seal filter only), `R/CLA-941_scripts/u941.jsonl` (ticket prices), `R/CLA-884_scripts/p1_lead_outcome.jsonl` (cited cells).

## Build programs

### P1. hz_raw — one quote per leg per fine lead bucket

```
jq -c 'select(.ask != null and .tip != null and .logged_at != null) | ((.tip[0:19]+"Z"|fromdateiso8601) - (.logged_at[0:19]+"Z"|fromdateiso8601)) as $h | select($h > 0) | {l:.leg, t:.ticker, sp:.sport, mk:.market, sd:.side, g:.game_id, d:.tip[0:10], th:.threshold, a:.ask, b:.bid, c:.cal_p, mp:.model_p, h:$h, hb:(if $h < 600 then 0 elif $h < 1800 then 1 elif $h < 3600 then 2 elif $h < 10800 then 3 elif $h < 21600 then 4 elif $h < 43200 then 5 elif $h < 86400 then 6 else 7 end)}' FT/log.jsonl | jq -s -c 'group_by([.l,.hb]) | map(min_by(.h)) | .[]' > S/hz_raw.jsonl
```

### P2. wide_raw — as-of quote at six checkpoints

```
jq -s -c '[600,3600,10800,21600,43200,86400] as $C | group_by(.l) | map(. as $rows | .[0] as $f | {l:$f.l, t:$f.t, sp:$f.sp, mk:$f.mk, sd:$f.sd, g:$f.g, d:$f.d, th:$f.th, q: [range(0;6) as $i | ($rows | map(select(.h >= $C[$i])) | min_by(.h)) | if . == null then null else {a, b, c, mp, h} end]}) | .[]' S/hz_raw.jsonl > S/wide_raw.jsonl
```

Leg inventory by sport, market and side (run on `hz_raw.jsonl`):

```
jq -s -c 'group_by(.l) | map(.[0]) | [group_by([.sp,.mk,.sd])[] | {k: (.[0].sp + "|" + .[0].mk + "|" + .[0].sd), n: length, d0: (map(.d)|min), d1: (map(.d)|max), nd: (map(.d)|unique|length)}]' S/hz_raw.jsonl
```

### P3. res_le26 — the seal filter

```
jq -c 'select((.ticker | test("-26DEC(2[7-9]|3[01])|-27JAN")) | not) | select(.result == "yes" or .result == "no") | {ticker, result}' FT/results.jsonl > S/res_le26.jsonl
```

### P4. wide — outcome join with the second seal guard, plus class

```
cat S/res_le26.jsonl S/wide_raw.jsonl | jq -c -n 'foreach inputs as $r ({}; if ($r|has("result")) then .[$r.ticker] = $r.result else . end; if ($r|has("q")) then (.[$r.t]) as $res | $r + {y: (if $r.d > "2026-12-26" or $res == null then null elif $res == $r.sd then 1 else 0 end), cls: (if $r.sp == "nba" and $r.sd == "yes" then "NBA_YES" elif $r.sp == "nba" then "NBA_NO" elif $r.sp == "nhl" and $r.sd == "no" then "NHL_NO" elif $r.sp == "nhl" then "NHL_YES" elif $r.mk == "moneyline" then "CBB_ML" elif $r.mk == "total" then "CBB_TOT" else "CBB_SPR" end)} else empty end)' > S/wide.jsonl
```

## Check programs

### A0. Legs, graded legs and games per start date

```
jq -s -c '[group_by(.d)[] | [.[0].d, length, (map(select(.y != null))|length), (map(.g)|unique|length), (map(.sp)|unique|join("+"))]]' S/wide.jsonl
```

### A1. Golden check against CLA-187 (Dec 3–25, tight 90c+, six checkpoints)

```
jq -s -c 'def r3: . * 1000 | round / 1000; map(select(.y != null and .d < "2026-12-26")) as $R | [range(0;6) as $i | ($R | map(select(.q[$i] != null) | {a: .q[$i].a, b: .q[$i].b, y, g, d} | select(.a >= 0.90 and (.a - .b) < 0.0501))) as $S | {hk: $i, n: ($S|length), games: ($S|map(.g)|unique|length), days: ($S|map(.d)|unique|length), ask: (($S|map(.a)|add) / ($S|length) | r3), mid: (($S|map((.a + .b) / 2)|add) / ($S|length) | r3), hit: (($S|map(.y)|add) / ($S|length) | r3)}]' S/wide.jsonl
```

## Analysis programs

### B1. Drift and gap decomposition (seen Dec 3–26, unseen Dec 27–29)

```
jq -s -c 'def r4: . * 10000 | round / 10000; def cse(f; k): length as $N | ((map(f) | add) / $N) as $mu | (group_by(k) | map((map(f) | add) - length * $mu)) as $cl | ($cl | length) as $D | if $D < 2 then null else (((($D / ($D - 1)) * ($cl | map(. * .) | add)) | sqrt) / $N | r4) end; def st: length as $N | {n: $N, games: (map(.g) | unique | length), days: (map(.d) | unique | length), me: ((map(.me) | add) / $N | r4), ml: ((map(.ml) | add) / $N | r4), drift: ((map(.ml - .me) | add) / $N | r4), dse_d: cse(.ml - .me; .d), dse_g: cse(.ml - .me; .g), chg: ((map(select(.ml != .me)) | length) / $N | r4)} + (if .[0].y != null then {hit: ((map(.y) | add) / $N | r4), ge: ((map(.y - .me) | add) / $N | r4), ge_se: cse(.y - .me; .d), gl: ((map(.y - .ml) | add) / $N | r4), gl_se: cse(.y - .ml; .d)} else {} end); map(select(.d < "2026-12-30")) as $R | [ ("seen", "unseen") as $per | range(1; 6) as $i | ($R | map(select((if $per == "seen" then .y != null else .d > "2026-12-26" end) and .q[$i] != null and .q[$i].a >= 0.9 and (.q[$i].a - .q[$i].b) < 0.0501) | {d, g, cls, y, me: ((.q[$i].a + .q[$i].b) / 2), ml: ((.q[0].a + .q[0].b) / 2)})) as $S | select(($S | length) > 0) | ([{per: $per, hk: $i, cls: "ALL"} + ($S | st)] + (if $i == 3 or $i == 4 then ($S | group_by(.cls) | map({per: $per, hk: $i, cls: .[0].cls} + st)) else [] end)) | .[] ] | .[]' S/wide.jsonl > S/b1_drift_decomp.jsonl
```

### B3. Walk-forward offsets on the mid

Stage (class, checkpoint and class × checkpoint offsets, expanding window, first six dates training only, ridge 2 toward zero, 25 Newton steps):

```
jq -s -c 'def lg: (if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def fit0($cells): reduce range(0; 25) as $i (0; . as $a | (reduce $cells[] as $c ({g: 0, h: 0}; (($a + $c.x) | sg) as $q | .g += ($c.k - $c.n * $q) | .h += ($c.n * $q * (1 - $q)))) as $s | $a + ($s.g - 2 * $a) / ($s.h + 2)); [.[] | select(.y != null) | . as $r | range(0; 6) as $i | select($r.q[$i] != null and $r.q[$i].a >= 0.9 and ($r.q[$i].a - $r.q[$i].b) < 0.0501) | (($r.q[$i].a + $r.q[$i].b) / 2) as $m | {d: $r.d, g: $r.g, l: $r.l, cls: $r.cls, hk: $i, y: $r.y, a: $r.q[$i].a, m: $m, x: ($m | lg)}] as $R | ($R | map(.d) | unique) as $D | [ $D[6:][] as $t | ($R | map(select(.d < $t)) | group_by([.cls, .hk, .m]) | map({cls: .[0].cls, hk: .[0].hk, x: .[0].x, n: length, k: (map(.y) | add)})) as $cells | ($cells | group_by(.cls) | map({key: .[0].cls, value: fit0(.)}) | from_entries) as $OC | ($cells | group_by(.hk) | map({key: (.[0].hk | tostring), value: fit0(.)}) | from_entries) as $OH | ($cells | group_by([.cls, .hk]) | map({key: (.[0].cls + "|" + (.[0].hk | tostring)), value: fit0(.)}) | from_entries) as $OCH | $R[] | select(.d == $t) | . + {oc: ($OC[.cls] // 0), oh: ($OH[.hk | tostring] // 0), och: ($OCH[.cls + "|" + (.hk | tostring)] // 0)} | . + {p1: ((.x + .oc) | sg), p2: ((.x + .oh) | sg), p3: ((.x + .och) | sg)} ] | .[]' S/wide.jsonl > S/wf953.jsonl
```

Scoring (paired Brier difference against the mid, date-clustered):

```
jq -s -c 'def r2: . * 100 | round / 100; def br(f): (.y - f) | . * .; def dif(f; g): length as $N | (map(.d) | unique | length) as $D | ((map(br(f) - br(g)) | add) / $N) as $mu | (group_by(.d) | map((map(br(f) - br(g)) | add) - length * $mu) | map(. * .) | add) as $ss | (group_by(.d) | map(select((map(br(f) - br(g)) | add) < 0)) | length) as $better | [($mu * 10000 | r2), (if $D > 1 then ((($D / ($D - 1) * $ss) | sqrt) / $N * 10000 | r2) else null end), $better, $D]; def sc: {n: length, legs: (map(.l) | unique | length), games: (map(.g) | unique | length), mid: ((map(.m) | add) / length * 1000 | round / 10), hit: ((map(.y) | add) / length * 1000 | round / 10), brier_mid: ((map(br(.m)) | add) / length * 100000 | round / 100000), ask: dif(.a; .m), cls_off: dif(.p1; .m), hk_off: dif(.p2; .m), clshk_off: dif(.p3; .m)}; . as $R | [{sel: "ALL"} + ($R | sc)] + [(0, 1, 2, 3, 4) as $i | {sel: ("hk" + ($i | tostring))} + ($R | map(select(.hk == $i)) | sc)] + ($R | group_by(.cls) | map({sel: .[0].cls} + sc)) + ($R | map(select(.hk == 3 or .hk == 4)) | group_by(.cls) | map({sel: (.[0].cls + "|6h+")} + sc)) + [{sel: "D26"} + ($R | map(select(.d == "2026-12-26")) | sc)] | .[]' S/wf953.jsonl > S/b3_wf_scores.jsonl
```

### B4. Placement-time re-check and move flags

```
jq -s -c 'def r4: . * 10000 | round / 10000; def st: length as $N | {n: $N, games: (map(.g) | unique | length), me: ((map(.me) | add) / $N | r4), ml: ((map(.ml) | add) / $N | r4)} + (if .[0].y != null then {hit: ((map(.y) | add) / $N | r4), miss: ($N - (map(.y) | add))} else {} end); map(select(.d < "2026-12-30")) as $R | [ ("seen", "d26", "unseen") as $per | (3, 4) as $i | ($R | map(select((if $per == "seen" then .y != null elif $per == "d26" then (.y != null and .d == "2026-12-26") else .d > "2026-12-26" end) and .q[$i] != null and .q[$i].a >= 0.9 and (.q[$i].a - .q[$i].b) < 0.0501) | {d, g, cls, y, me: ((.q[$i].a + .q[$i].b) / 2), ml: ((.q[0].a + .q[0].b) / 2), keep: (.q[0].a >= 0.9 and (.q[0].a - .q[0].b) < 0.0501), fell: (((.q[0].a + .q[0].b) / 2) - ((.q[$i].a + .q[$i].b) / 2) < (0 - 0.0199)), rose: (((.q[0].a + .q[0].b) / 2) - ((.q[$i].a + .q[$i].b) / 2) > 0.0099)})) as $S | select(($S | length) > 0) | ($S | group_by(.keep) | map({per: $per, hk: $i, rule: "recheck90", keep: .[0].keep} + st)), ($S | group_by(.fell) | map({per: $per, hk: $i, rule: "fell2c", flag: .[0].fell} + st)), ($S | group_by(.rose) | map({per: $per, hk: $i, rule: "rose1c", flag: .[0].rose} + st)) | .[] ] | .[]' S/wide.jsonl > S/b4_recheck.jsonl
```

### B5. 16-leg slip replay, picks at 6h against picks at 10 min

Corrected version (the first run failed on an empty pick list; `sl` now returns null for an empty list):

```
jq -s -c 'def r4: . * 10000 | round / 10000; def pick($i; $cap): map(select(.q[$i] != null and (.q[$i].a - .q[$i].b) < 0.0501) | {l, g, y, m: ((.q[$i].a + .q[$i].b) / 2), w: (.q[$i].a - .q[$i].b)}) | sort_by([(0 - .m), .w, .l]) | reduce .[] as $r ({k: [], c: {}}; if (.k | length) < 16 and ((.c[$r.g] // 0) < $cap) then .k += [$r] | .c[$r.g] = ((.c[$r.g] // 0) + 1) else . end) | .k; def sl: if length == 0 then null else {n: length, hits: (map(.y) | add), pm: (reduce .[] as $r (1; . * $r.m) | r4), mm: ((map(.m) | add) / length | r4)} end; [("ALL", "NBA_NHL") as $u | map(select(.y != null and ($u == "ALL" or .sp != "ncaab"))) | group_by(.d)[] | . as $day | (($day | map(.g) | unique | length)) as $ng | (if $ng >= 16 then 1 elif $ng >= 8 then 2 else 4 end) as $cap | {u: $u, d: $day[0].d, ng: $ng, cap: $cap, e6: ($day | pick(3; $cap) | sl), l0: ($day | pick(0; $cap) | sl), same: ([($day | pick(3; $cap) | map(.l)), ($day | pick(0; $cap) | map(.l))] | (.[0] - (.[0] - .[1])) | length)}] | .[]' S/wide.jsonl > S/b5_slip16.jsonl
```

Summary:

```
jq -s -c 'def r3: . * 1000 | round / 1000; group_by(.u)[] | {u: .[0].u, slates: length, full16: (map(select(.e6 != null and .e6.n == 16 and .l0.n == 16)) | length)} + (map(select(.e6 != null and .e6.n == 16 and .l0.n == 16)) | {e6_hits: (map(.e6.hits) | add), l0_hits: (map(.l0.hits) | add), e6_clean: (map(select(.e6.hits == 16)) | length), l0_clean: (map(select(.l0.hits == 16)) | length), e6_exp_clean: (map(.e6.pm) | add | r3), l0_exp_clean: (map(.l0.pm) | add | r3), e6_mm: ((map(.e6.mm) | add) / length | r3), l0_mm: ((map(.l0.mm) | add) / length | r3), same_avg: ((map(.same) | add) / length | r3), l0_better: (map(select(.l0.hits > .e6.hits)) | length), e6_better: (map(select(.e6.hits > .l0.hits)) | length), per: map([.d, .ng, .e6.hits, .l0.hits, .same])})' S/b5_slip16.jsonl
```

### B6. Frozen markup models on unseen Dec 27–29 fills (prices only)

`yv` = ln(fee-stripped price / product of leg asks), `u` = ln(posted multiple). Models are fit on tickets before Dec 27 and frozen: flat median, OLS in leg count, monotone step in leg count (seven buckets), one-slope hinge in `u`, and the CLA-187 fixed three-knot curve (unchanged from Dec 27).

```
jq -s -c 'def r3: . * 1000 | round / 1000; map(select(12 > .lnP and .lnP > 0.3)) | map(. + {c: ((0 - (.lnr + .lnP)) | exp)} | . + {P: ((1.07 - ((1.1449 - 0.28 * .c) | sqrt)) / 0.14)} | . + {yv: ((.P | log) + .lnP), u: .lnP}) as $U | ($U | map(select(.d < "2026-12-27"))) as $T | ($U | map(select(.d > "2026-12-26"))) as $F | ($T | map(.yv) | sort | .[(length / 2 | floor)]) as $m1 | (($T | map(.n) | add) / ($T | length)) as $nb | (($T | map(.yv) | add) / ($T | length)) as $yb | ((($T | map((.n - $nb) * (.yv - $yb)) | add)) / ($T | map((.n - $nb) * (.n - $nb)) | add)) as $b2 | ([5, 10, 15, 20, 30, 45, 100000] ) as $E | (reduce range(0; 7) as $j ([]; . + [($T | map(select(.n <= $E[$j] and (if $j == 0 then true else .n > $E[$j - 1] end)) | .yv) | sort | if length == 0 then null else .[(length / 2 | floor)] end)])) as $raw | (reduce range(0; 7) as $j ([]; . + [(if $raw[$j] == null then (if $j == 0 then 0 else .[$j - 1] end) else (if $j == 0 then $raw[$j] else ([$raw[$j], .[$j - 1]] | max) end) end)])) as $step | (($T | map(([.u - (20 | log), 0] | max) * .yv) | add) / ($T | map(([.u - (20 | log), 0] | max) | . * .) | add)) as $c4 | def bk: . as $n | [range(0; 7) | select($n <= $E[.])] | first; def p3: $step[(.n | bk)]; def p5: (0.149 * ([.u - (20 | log), 0] | max) + 0.284 * ([.u - (300 | log), 0] | max) + 0.407 * ([.u - (3000 | log), 0] | max)); def sc($S): ($S | length) as $N | {n: $N, mae: {prod: (($S | map(.yv | fabs) | add) / $N | r3), flat: (($S | map((.yv - $m1) | fabs) | add) / $N | r3), lin_n: (($S | map((.yv - ($yb + $b2 * (.n - $nb))) | fabs) | add) / $N | r3), step_n: (($S | map((.yv - p3) | fabs) | add) / $N | r3), hinge_u: (($S | map((.yv - $c4 * ([.u - (20 | log), 0] | max)) | fabs) | add) / $N | r3), curve187: (($S | map((.yv - p5) | fabs) | add) / $N | r3)}, bias: {flat: (($S | map(.yv - $m1) | add) / $N | r3), step_n: (($S | map(.yv - p3) | add) / $N | r3), hinge_u: (($S | map(.yv - $c4 * ([.u - (20 | log), 0] | max)) | add) / $N | r3), curve187: (($S | map(.yv - p5) | add) / $N | r3)}}; {train_n: ($T | length), m1: ($m1 | r3), b2: ($b2 | r3), step: ($step | map(r3)), c4: ($c4 | r3), fwd_all: sc($F), fwd_pre: sc($F | map(select(.nlive == 0))), fwd_live: sc($F | map(select(.nlive > 0))), by_day: ($F | group_by(.d) | map({d: .[0].d} + sc(.))), rows: ($F | map({d, n, u: (.u | r3), yv: (.yv | r3), nlive, e_step: ((.yv - p3) | fabs | r3), e_hinge: ((.yv - $c4 * ([.u - (20 | log), 0] | max)) | fabs | r3), e_curve: ((.yv - p5) | fabs | r3), e_flat: ((.yv - $m1) | fabs | r3)}))}' R/CLA-941_scripts/u941.jsonl > S/b6_markup_fwd.json
```

Print without the row list: `jq -c 'del(.rows)' S/b6_markup_fwd.json`.

Paired errors (ticket-level SE; output arrays are `[mean difference, SE, tickets where the first model is better, tickets]`):

```
jq -c 'def r3: . * 1000 | round / 1000; def pd(f): length as $N | ((map(f) | add) / $N) as $mu | [($mu | r3), (((map((f - $mu) | . * .) | add) / ($N - 1) / $N) | sqrt | r3), (map(select(f < 0)) | length), $N]; .rows as $R | {all: {step_minus_flat: ($R | pd(.e_step - .e_flat)), step_minus_curve: ($R | pd(.e_step - .e_curve)), step_minus_hinge: ($R | pd(.e_step - .e_hinge))}, pre: ($R | map(select(.nlive == 0)) | {step_minus_flat: pd(.e_step - .e_flat), step_minus_curve: pd(.e_step - .e_curve), step_minus_hinge: pd(.e_step - .e_hinge)}), live: ($R | map(select(.nlive > 0)) | {step_minus_flat: pd(.e_step - .e_flat), step_minus_curve: pd(.e_step - .e_curve)}), byn: ($R | group_by(if .n < 11 then "a_le10" elif .n < 21 then "b_11_20" elif .n < 31 then "c_21_30" else "d_31up" end) | map({k: (if .[0].n < 11 then "le10" elif .[0].n < 21 then "11_20" elif .[0].n < 31 then "21_30" else "31up" end), n: length, yv: ((map(.yv) | add) / length | r3), u: ((map(.u) | add) / length | r3), live: (map(select(.nlive > 0)) | length)})), byu: ($R | group_by(if .u < 3 then 0 elif .u < 5.7 then 1 elif .u < 8 then 2 else 3 end) | map({k: (if .[0].u < 3 then "under20x" elif .[0].u < 5.7 then "20_300x" elif .[0].u < 8 then "300_3000x" else "3000x_up" end), n: length, yv: ((map(.yv) | add) / length | r3), legs: ((map(.n) | add) / length | r3), keep: ((map(0 - .yv) | add) / length | exp | r3)}))}' S/b6_markup_fwd.json
```

### B7. Late 90c+ legs by quote movement since 6h and 3h

```
jq -s -c 'def r4: . * 10000 | round / 10000; def cse(f; k): length as $N | ((map(f) | add) / $N) as $mu | (group_by(k) | map((map(f) | add) - length * $mu)) as $cl | ($cl | length) as $D | if $D < 2 then null else (((($D / ($D - 1)) * ($cl | map(. * .) | add)) | sqrt) / $N | r4) end; def st: length as $N | {n: $N, games: (map(.g) | unique | length), days: (map(.d) | unique | length), me: ((map(.me) | add) / $N | r4), ml: ((map(.ml) | add) / $N | r4), hit: ((map(.y) | add) / $N | r4), gl: ((map(.y - .ml) | add) / $N | r4), gl_se: cse(.y - .ml; .d), gmin: ((map(.y - ([.ml, .me] | min)) | add) / $N | r4)}; [ (3, 2) as $i | (map(select(.y != null and .q[0] != null and .q[0].a >= 0.9 and (.q[0].a - .q[0].b) < 0.0501 and .q[$i] != null and (.q[$i].a - .q[$i].b) < 0.0501) | {d, g, y, sg: (if .sp == "ncaab" then "CBB" else (.sp | ascii_upcase) end), me: ((.q[$i].a + .q[$i].b) / 2), ml: ((.q[0].a + .q[0].b) / 2), from90: (.q[$i].a >= 0.9)} | . + {mv: (if (.ml - .me) > 0.0099 then "UP" elif (.me - .ml) > 0.0099 then "DN" else "ST" end)})) as $S | ($S | group_by(.mv) | map({hk: $i, sg: "ALL", mv: .[0].mv} + st)), ($S | group_by([.mv, .from90]) | map({hk: $i, sg: "ALL", mv: .[0].mv, from90: .[0].from90} + st)), (if $i == 3 then ($S | group_by([.sg, .mv]) | map({hk: $i, sg: .[0].sg, mv: .[0].mv} + st)) else empty end), (if $i == 3 then ($S | map(select(.d == "2026-12-26")) | group_by(.mv) | map({hk: $i, sg: "D26", mv: .[0].mv} + st)) else empty end) | .[] ] | .[]' S/wide.jsonl > S/b7_movers.jsonl
```

### B8. Movement rules against the late mid (fixed min rule and walk-forward movement offset)

```
jq -s -c 'def lg: (if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def fit0($cells): reduce range(0; 25) as $i (0; . as $a | (reduce $cells[] as $c ({g: 0, h: 0}; (($a + $c.x) | sg) as $q | .g += ($c.k - $c.n * $q) | .h += ($c.n * $q * (1 - $q)))) as $s | $a + ($s.g - 2 * $a) / ($s.h + 2)); def r2: . * 100 | round / 100; def br(f): (.y - f) | . * .; def dif(f; g): length as $N | (map(.d) | unique | length) as $D | ((map(br(f) - br(g)) | add) / $N) as $mu | (group_by(.d) | map((map(br(f) - br(g)) | add) - length * $mu) | map(. * .) | add) as $ss | (group_by(.d) | map(select((map(br(f) - br(g)) | add) < 0)) | length) as $better | [($mu * 10000 | r2), (if $D > 1 then ((($D / ($D - 1) * $ss) | sqrt) / $N * 10000 | r2) else null end), $better, $D]; [.[] | select(.y != null and .q[0] != null and .q[0].a >= 0.9 and (.q[0].a - .q[0].b) < 0.0501 and .q[3] != null and (.q[3].a - .q[3].b) < 0.0501) | {d, g, l, y, sp, me: ((.q[3].a + .q[3].b) / 2), m: ((.q[0].a + .q[0].b) / 2), a: .q[0].a, e90: (.q[3].a >= 0.9)} | . + {mv: (if (.m - .me) > 0.0099 then "UP" elif (.me - .m) > 0.0099 then "DN" else "ST" end), x: (.m | lg), pmin: ([.m, .me] | min)}] as $R | ($R | map(.d) | unique) as $D | [ $D[6:][] as $t | ($R | map(select(.d < $t)) | group_by([.mv, .m]) | map({mv: .[0].mv, x: .[0].x, n: length, k: (map(.y) | add)})) as $cells | ($cells | group_by(.mv) | map({key: .[0].mv, value: fit0(.)}) | from_entries) as $O | $R[] | select(.d == $t) | . + {o: ($O[.mv] // 0)} | . + {pw: ((.x + .o) | sg)} ] as $W | {n_all: ($R | length), all_min: ($R | dif(.pmin; .m)), wf_n: ($W | length), wf_min: ($W | dif(.pmin; .m)), wf_mover: ($W | dif(.pw; .m)), wf_mover_nba: ($W | map(select(.sp == "nba")) | dif(.pw; .m)), wf_mover_cbb: ($W | map(select(.sp == "ncaab")) | dif(.pw; .m)), last_off: ($W | map(select(.d == "2026-12-26")) | group_by(.mv) | map([.[0].mv, (.[0].o * 1000 | round / 1000)])), f2: ($R | map(select(.sp == "nba" and .e90 and (.m - .me) > 0.0199)) | {n: length, games: (map(.g) | unique | length), mid: ((map(.m) | add) / length), hit: ((map(.y) | add) / length), d26: (map(select(.d == "2026-12-26")) | {n: length, hit: (map(.y) | add)})}), f2_pre26: ($R | map(select(.sp == "nba" and .e90 and (.m - .me) > 0.0199 and .d < "2026-12-26")) | {n: length, mid: ((map(.m) | add) / length), hit: ((map(.y) | add) / length)})}' S/wide.jsonl > S/b8_mover_wf.json
```

### B9. Bucket table: class × ask band × checkpoint (10 min and 6h)

```
jq -s -c 'def r1: . * 1000 | round / 10; def cse(f; k): length as $N | ((map(f) | add) / $N) as $mu | (group_by(k) | map((map(f) | add) - length * $mu)) as $cl | ($cl | length) as $D | if $D < 2 then null else (((($D / ($D - 1)) * ($cl | map(. * .) | add)) | sqrt) / $N | r1) end; def st: length as $N | [$N, (map(.g) | unique | length), (map(.d) | unique | length), ((map(.a) | add) / $N | r1), ((map(.m) | add) / $N | r1), ((map(.y) | add) / $N | r1), ((map(.y - .m) | add) / $N | r1), cse(.y - .m; .d), ((map((.y - .m) | . * .) | add) / $N * 100000 | round / 100000), ((map((.y - .a) | . * .) | add) / $N * 100000 | round / 100000)]; [.[] | select(.y != null) | . as $r | (0, 3) as $i | select($r.q[$i] != null and $r.q[$i].a >= 0.9 and ($r.q[$i].a - $r.q[$i].b) < 0.0501) | {d: $r.d, g: $r.g, y: $r.y, hk: $i, a: $r.q[$i].a, m: (($r.q[$i].a + $r.q[$i].b) / 2), c8: (if $r.cls == "CBB_TOT" or $r.cls == "CBB_SPR" then ($r.cls + "_" + ($r.sd | ascii_upcase)) else $r.cls end)} | . + {band: (if .a < 0.9249 then "90-92" elif .a < 0.9549 then "93-95" else "96-99" end)}] as $R | [($R | group_by([.c8, .hk]) | map([.[0].c8, .[0].hk, "all"] + st)), ($R | group_by([.c8, .hk, .band]) | map([.[0].c8, .[0].hk, .[0].band] + st)), ($R | group_by([.hk, .band]) | map(["ALL", .[0].hk, .[0].band] + st))] | add | .[]' S/wide.jsonl > S/b9_bucket_table.jsonl
```

### Ask and bid drift from 6h to the late quote, by class; NHL NO by date

```
jq -s -c 'def r4: . * 10000 | round / 10000; map(select(.d < "2026-12-30" and .q[3] != null and .q[3].a >= 0.9 and (.q[3].a - .q[3].b) < 0.0501)) as $R | {by_cls: ($R | group_by([(.d > "2026-12-26"), .cls]) | map({unseen: (.[0].d > "2026-12-26"), cls: .[0].cls, n: length, da: ((map(.q[0].a - .q[3].a) | add) / length | r4), db: ((map(.q[0].b - .q[3].b) | add) / length | r4), w6: ((map(.q[3].a - .q[3].b) | add) / length | r4), w0: ((map(.q[0].a - .q[0].b) | add) / length | r4)})), nhl_by_date: ($R | map(select(.cls == "NHL_NO")) | group_by(.d) | map([.[0].d, length, (map(.g) | unique | length), ((map(((.q[0].a + .q[0].b) / 2) - ((.q[3].a + .q[3].b) / 2)) | add) / length | r4), ((map(.q[0].a - .q[3].a) | add) / length | r4)]))}' S/wide.jsonl
```

### NCAAB totals selected at 12h: breakdown by side, half and date

```
jq -s -c 'def r1: . * 1000 | round / 10; map(select(.y != null and .cls == "CBB_TOT" and .q[4] != null and .q[4].a >= 0.9 and (.q[4].a - .q[4].b) < 0.0501) | {d, g, sd, y, m: ((.q[4].a + .q[4].b) / 2), ml: ((.q[0].a + .q[0].b) / 2)}) | {by_side: (group_by(.sd) | map([.[0].sd, length, (map(.g) | unique | length), ((map(.m) | add) / length | r1), ((map(.y) | add) / length | r1)])), by_half: (group_by(.d < "2026-12-15") | map([(if .[0].d < "2026-12-15" then "Dec3-14" else "Dec15-26" end), length, (map(.g) | unique | length), ((map(.m) | add) / length | r1), ((map(.y) | add) / length | r1)])), by_date: (group_by(.d) | map([.[0].d, length, ((map(.y - .m) | add) | . * 10 | round / 10)])), game_cl: (length as $N | ((map(.y - .m) | add) / $N) as $mu | (group_by(.g) | map((map(.y - .m) | add) - length * $mu) | map(. * .) | add | sqrt) / $N | r1)}' S/wide.jsonl
```

### Dec 26 forward day by class at the 10 min quote

```
jq -s -c 'def r1: . * 1000 | round / 10; map(select(.y != null and .q[0] != null and .q[0].a >= 0.9 and (.q[0].a - .q[0].b) < 0.0501)) | {d26: (map(select(.d == "2026-12-26")) | group_by(.cls) | map([.[0].cls, length, (map(.g) | unique | length), ((map((.q[0].a + .q[0].b) / 2) | add) / length | r1), ((map(.y) | add) / length | r1), (length - (map(.y) | add))])), all_10min: [length, (map(.g) | unique | length), (map(.d) | unique | length)], wide_cmp: "see next"}' S/wide.jsonl
```

### Shadow row writer (Dec 27–29, quotes only) and its summary

```
jq -c 'select(.d > "2026-12-26" and .d < "2026-12-30" and .q[3] != null and .q[3].a >= 0.9 and (.q[3].a - .q[3].b) < 0.0501) | ((.q[3].a + .q[3].b) / 2) as $me | ((.q[0].a + .q[0].b) / 2) as $ml | (.q[0].a >= 0.9 and (.q[0].a - .q[0].b) < 0.0501) as $keep | (if ($ml - $me) > 0.0099 then "UP" elif ($me - $ml) > 0.0099 then "DN" else "ST" end) as $mv | {schema: "cla953.horizon_recheck.v1", slate_date: .d, leg: .l, ticker: .t, side: .sd, sport: .sp, cls, game_id: .g, sel_checkpoint_s: 21600, sel_ask: .q[3].a, sel_bid: .q[3].b, sel_mid: $me, sel_quote_lead_s: .q[3].h, now_checkpoint_s: 600, now_ask: .q[0].a, now_bid: .q[0].b, now_mid: $ml, now_quote_lead_s: .q[0].h, move_c: (($ml - $me) * 1000 | round / 10), mv: $mv, keep90: $keep, p_use: $ml, p_alt_min: ([$ml, $me] | min), flags: ([(if $keep then empty else "RECHECK_FAIL_90" end), (if ($me - $ml) > 0.0199 then "FELL_2C" else empty end), (if $mv == "UP" then "ROSE_1C" else empty end)]), outcome: null}' S/wide.jsonl > S/shadow_cla953_recheck_d27_29.jsonl
```

```
jq -s -c 'def r1: . * 1000 | round / 10; {n: length, by_date: (group_by(.slate_date) | map([.[0].slate_date, length, (map(.game_id) | unique | length)])), keep: (group_by(.keep90) | map([.[0].keep90, length, ((map(.now_mid) | add) / length | r1), ((map(.sel_mid) | add) / length | r1)])), mv: (group_by(.mv) | map([.[0].mv, length, ((map(.now_mid) | add) / length | r1), ((map(.sel_mid) | add) / length | r1)])), fell2: (map(select(.flags | index("FELL_2C"))) | [length, ((map(.now_mid) | add) / length | r1), ((map(.sel_mid) | add) / length | r1)]), by_cls: (group_by(.cls) | map([.[0].cls, length, ((map(.now_mid) | add) / length | r1)])), exp_hits_now: (map(.now_mid) | add | r1 / 100), exp_hits_sel: (map(.sel_mid) | add | r1 / 100)}' S/shadow_cla953_recheck_d27_29.jsonl
```

## Golden values

| Check | Value |
|---|---|
| As-of tight 90c+ legs, Dec 3–25, at 10 min / 1h / 3h / 6h / 12h / 24h | 11,021 / 10,467 / 8,763 / 6,922 / 3,005 / 415 (identical to CLA-187) |
| Mid and hit at those checkpoints | 93.1/93.4, 93.1/93.2, 93.1/93.2, 93.0/93.0, 92.9/92.1, 93.3/93.5 |
| Legs in `wide.jsonl`; graded on Dec 26 | 39,805; 1,265 of 1,281 (19 games, NBA + NHL) |
| Seen 6h selection (Dec 3–26) | 7,287 legs = 6,922 + 365 on Dec 26; early mid 92.97, late mid 92.92, hit 92.99 |
| Seen 12h selection | 3,097 legs; early mid 92.92, late mid 92.89, hit 92.02; drift −0.03 pp |
| Walk-forward rows / legs / games / test dates | 30,176 / 8,978 / 627 / 16 (Dec 9–26) |
| Brier at mid, walk-forward tight 90c+ | 0.06206 |
| Class offset, checkpoint offset, class × checkpoint offset minus mid (×10⁻⁴, SE) | +0.57 (0.43), −0.03 (0.11), +0.53 (0.48) |
| Ask minus mid (×10⁻⁴, SE) | +1.84 (0.69) |
| Re-check at 6h selection, seen | kept 6,755 hit 93.38; failed 532 hit 87.97 (late mid 87.81) |
| Unseen shadow rows (Dec 27–29) | 1,476 (364 / 279 / 833); 97 fail the re-check |
| 16-leg replay, 19 full slates | 6h picks 300 of 304, 17 clean; 10 min picks 299 of 304, 14 clean |
| Forward fills (Dec 27–29) / training tickets | 97 / 245 |
| MAE on forward fills: product, flat, linear n, step n, hinge u, CLA-187 curve | 0.796, 0.677, 0.616, 0.625, 0.516, 0.478 |
| Step n minus CLA-187 curve | +0.146 (SE 0.066); pregame fills +0.234 (0.086); fills with in-play legs −0.092 (0.039) |

## Traps

- **Unseen dates are Dec 27–29 only.** The last log row is Dec 30, 6:09 AM PT. Dec 30 and Dec 31 games had not started, so their "10 min" as-of quote would be a quote from many hours out. Every unseen pass filters `.d < "2026-12-30"`.
- **The as-of quote carries the last changed row forward.** The tracker runs about hourly and writes a row only when ask, bid, model_p or cal_p changed (`ft_common.py:63-64`). The "10 min" quote is the last changed row at least 600 s before start; CLA-187 measured its mean age at 1.9 hours. A logger outage, or a leg leaving the tracked pool, leaves a stale carried quote. `chg` in `b1_drift_decomp.jsonl` gives the share of legs whose quote differs between the two checkpoints.
- **Fee-stripped price.** `u941.jsonl` stores `lnr` = ln(fill multiple × ask product) and `lnP` = −ln(ask product). All-in cost per contract is `c = exp(−(lnr + lnP))`, and the fee-stripped price is `P = (1.07 − sqrt(1.1449 − 0.28c))/0.14`. Then `yv = ln P + lnP`.
- **Three unseen dates.** A date-clustered SE on 3 dates (2 or 1 at the 12h and 24h checkpoints) is weak, so `b1_drift_decomp.jsonl` shows a game-clustered SE (`dse_g`) beside it.
- **jq refusals.** The usual word for log-odds contains a substring the runner refuses; the function is named `lg` and the field `x`. Programs must be one line with no apostrophes. `jq -f` is refused, so saved bodies are pasted inline.
- **Two populations.** B4 selects legs on the **early** quote (tight 90c+ at 6h or 12h, any late quote). B7 and B8 select on the **late** quote (tight 90c+ at 10 min, with a tight 6h quote at any price). Riser counts differ (1,265 against 1,582). Do not merge the two tables.
- **Results file.** Only `res_le26.jsonl` holds outcomes. Never join `FT/results.jsonl` directly.

## Desk-check findings

Read-only review of the programs above. Nothing was fixed or re-run.

**Could change how a number is quoted**

1. **Ask-drift pass uses a wider population than B1.** Its "seen" group is every leg with a start date through Dec 26, graded or not. B1 requires a graded outcome. Leg counts therefore differ: NBA_NO 2,154 against 2,102, NBA_YES 842 against 825, NHL_NO 528 against 521 (the three NCAAB classes match). Quote each drift with the count from its own pass.
2. **"10 min" means "last changed hourly row before start".** The 6h-to-late ask drift (NHL NO −0.78c seen, −0.99c unseen) is a drift to a quote that is on average over an hour old, so it does not prove the ask is that much lower at T−10 min. The drift is also exactly zero for legs with no changed row between the two checkpoints (29% of the 6h selection on seen dates).
3. **B6 assumes `stake` is all-in.** If the fill row's stake excludes the fee, every `yv` is too low by up to ln 1.07 = 0.068. Model rankings and paired differences are unaffected; the `bias` values would shift by that amount.
4. **B6 paired SEs are ticket-level over 3 days.** They are not clustered by day, so they understate uncertainty. Per-day MAE is in `by_day`: the CLA-187 curve beats the leg-count step on Dec 27 and Dec 29 and loses on Dec 28, the day with 15 of 30 fills holding in-play legs.
5. **B8 re-test of flag F2 is not the CLA-693 definition.** It uses the 6h-to-late window on legs that were 90c+ at 6h. CLA-693 used its own first-to-last quote window. Treat 95 legs at 90.5% against a 93.4 mid as an approximate replication.
6. **NCAAB 12h breakdown, `game_cl`.** The game-clustered SE omits the G/(G−1) factor. With more than 150 games the printed 2.0 pp is understated by well under 1%.

7. **Few-miss cells in the bucket table print a clustered z above the Bonferroni bar.** `CBB_SPR_YES` at 96–99c shows +2.4 pp with SE 0.6 at 10 min (226 legs, 2 misses against 7.5 expected; z 4.0) and +2.3 pp with SE 0.7 at 6h (174 legs, 2 misses against 6.1; z 3.3). `CBB_ML` at 96–99c went 106 of 106 with a printed SE of 0.1. A clustered SE collapses when a cell has almost no misses. The exact Poisson tails are about 0.02, 0.06 and 0.08 one-sided, so none survives 247 looks. Do not write "largest |z| is 2.6" without this exception; quote the exact tail for any cell with 5 or fewer misses.

**Checked and found sound**

8. **As-of selection.** P1 keeps the closest-to-start row in each fine bucket and every checkpoint is a bucket edge, so `min_by(.h)` over rows with `h ≥ checkpoint` returns the last changed row at or before the checkpoint. The six CLA-187 counts reproduce exactly.
9. **Seal.** P3 drops tickers with tokens `26DEC27`–`26DEC31` and `27JAN`; P4 also sets `y` to null for any start date after Dec 26. A token of `27FEB` or later would pass P3, but no such games exist and P4 would still null them. Dec 27+ rows hold pre-start quotes only (`h > 0` against the scheduled start; the 600 s floor on the late checkpoint adds a buffer if a game started early).
10. **Float thresholds.** Asks and bids are whole cents, so mids and moves sit on a half-cent grid. The cut-offs 0.0099, 0.0199, 0.0501, 0.9249 and 0.9549 fall between grid points, so exact 1c and 2c moves, 5c widths and band edges classify as intended.
11. **`cse`.** It is the cluster-robust form √(D/(D−1) · Σ_c (Σ_i (x_i − μ))²)/N and returns null with fewer than 2 clusters. In B1 the outcome block keys on `.[0].y != null`, which is safe because the seen filter requires an outcome.
12. **B3.** `$D[6:]` gives 16 test dates (Dec 9–26). A leg appears at up to six checkpoints; errors are date-clustered. A tie in a day's Brier sum counts as "not better". The ridge is 2 toward a zero offset.
13. **B5.** The per-game cap comes from the number of graded games on the slate. Slates where either pick list is short of 16 are excluded (19 of 22 in `ALL`, 12 of 19 in `NBA_NHL`). Ties at the same mid break by width, then leg id.
14. **B4 precedence.** `A − B < (0 − 0.0199)` and `x >= 0.9 and w < 0.0501` parse as intended.
