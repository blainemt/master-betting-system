# CLA-962 scripts — Niche open models / repos, walk-forward pass 4

Run 2026-12-30, 07:14 to 07:42 AM PT, Claude Architect worker 6. `python3 -c` needed approval, so every number in the report comes from the inline single-line `jq` programs below. Paste a body between single quotes (no body contains an apostrophe). Use absolute paths and no `cd`.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `D` = `R/CLA-962_scripts`.

`cla962_iso_ev_shadow.py` is an **unexecuted** Python port of stages S2 and S3 plus the scoring helpers. It adds one field the jq shadow file does not carry (`s962_1`); in the jq file derive it as `sp == "nba" and (c3 - m3) < -0.005`.

## Inputs (sibling extracts, read only)

| File | Rows | Used for |
|---|---:|---|
| `R/CLA-953_scripts/wide.jsonl` | 39,805 | tracker legs Dec 3–31; `q[0]` = quote in force 10 min before start, `q[3]` = 6 h, `q[4]` = 12 h; `c` = `cal_p`; `y` null from Dec 27 |
| `R/CLA-931_scripts/l931.jsonl` | 26,076 | 2026 MLB strikeout legs: 6 h quote, as-of strikeout rate `ks`, expected batters `bf`, rung `r`, outcome |
| `R/CLA-949_scripts/b0_placed_u.jsonl` | 2,147 | unique placed legs with tracker twin mid `m`, `cp`, `ask`, `y` |

Sibling extracts disappear between sessions. `w1_rows.jsonl` and `m3_rows.jsonl` here are self-contained copies of what this brief used.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `w1_rows.jsonl` | 31,908 | one row per tracker leg with 6 h, 10 min and 12 h quotes (S1) |
| `w2_wf.jsonl` | 10,540 | graded walk-forward test rows with `ic`, `ig` (S2) |
| `shadow_cla962_dec27_29.jsonl` | 2,934 | unseen Dec 27–29 rows with frozen `ic`, `ig`, flags; no outcome field (S3) |
| `frozen_maps_v1.jsonl` | 3 | frozen isotonic maps per sport, fit through Dec 26 (S3b) |
| `m3_rows.jsonl` | 26,076 | MLB rows with Poisson model probability `pm` (M1) |
| `m3_wf.jsonl` | 22,313 | MLB test rows with walk-forward isotonic `ic` (M2) |
| `res_*.json[l]` | — | result tables quoted in the report |
| `sealed_forecast_dec27_29.json` | — | registered tests T962-1 to T962-4 |
| `multiple_testing_ledger.jsonl` | 10 | ledger rows |

## Shared definitions

```
def clip: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end;
def pav: reduce .[] as $b ([]; (. + [$b]) | until((length < 2) or ((.[length - 1].s / .[length - 1].n) >= (.[length - 2].s / .[length - 2].n)); (.[length - 2] as $p | .[length - 1] as $q | (.[0:(length - 2)] + [{s: ($p.s + $q.s), n: ($p.n + $q.n), lo: $p.lo, hi: $q.hi}]))));
def cz($X; v): ($X|group_by(.d)|map(map(v)|add)) as $dd | if ($dd|length) < 2 then null else ((($dd|add) / (($dd|map(. * .)|add)|sqrt)) * 100 | round) / 100 end;
def r1: (. * 1000 | round) / 10;
def r5: (. * 100000 | round) / 100000;
```

`cz` is the date-clustered z of a sum. Each program below is one line when run; the definitions it needs are pasted in front of it.

## S1 `w1_rows.jsonl` (`jq -c '<body>' R/CLA-953_scripts/wide.jsonl > D/w1_rows.jsonl`)

```
select(.q[0] != null and .q[3] != null) | .q[0] as $q0 | .q[3] as $q3 | select($q0.a != null and $q0.b != null and $q3.a != null and $q3.b != null and $q3.c != null) | {l, sp, cls, mk, sd, g, d, th, pl: (.t | split("-") | .[2]), a3: $q3.a, b3: $q3.b, c3: $q3.c, mp3: $q3.mp, h3: $q3.h, a0: $q0.a, b0: $q0.b, c0: $q0.c, a4: (.q[4].a), b4: (.q[4].b), c4: (.q[4].c), y}
```

## S2 `w2_wf.jsonl` (`jq -s -c '<clip, pav + body>' D/w1_rows.jsonl > D/w2_wf.jsonl`)

```
def binsy($T): $T | group_by(.bi) | map({s: (map(.y)|add), n: length, lo: .[0].bi, hi: .[0].bi}); def binsg($T): $T | group_by(.gi) | map({s: (map(.y - .m3)|add), n: length, lo: .[0].gi, hi: .[0].gi}); def look($B; $i): $B | min_by(if $i < .lo then (.lo - $i) elif $i > .hi then ($i - .hi) else 0 end) | (.s / .n); map(select(.y != null and .d < "2026-12-27")) | map(. + {m3: ((.a3 + .b3) / 2), m0: ((.a0 + .b0) / 2)}) | map(select((.a3 - .b3) < 0.0501 and .a3 > 0.795 and .a3 < 0.995)) | map(. + {bi: ((.c3 * 50) | floor), gi: ((((.c3 - .m3) | if . > 0.15 then 0.15 elif . < (0 - 0.15) then (0 - 0.15) else . end) * 100) | round)}) as $R | ($R | map(.d) | unique) as $D | [range(5; ($D | length))] | map($D[.] as $dt | ["nba","nhl","ncaab"] | map(. as $s | ($R | map(select(.sp == $s and .d < $dt))) as $tr | ($R | map(select(.sp == $s and .d == $dt))) as $te | if (($tr | length) < 200) or (($te | length) == 0) then [] else (binsy($tr) | pav) as $B | (binsg($tr) | pav) as $G | $te | map(. as $x | $x + {ic: (look($B; $x.bi) | clip), ig: (($x.m3 + look($G; $x.gi)) | clip)}) end)) | flatten | .[]
```

## S3 `shadow_cla962_dec27_29.jsonl` (`jq -s -c '<clip, pav, binsy, binsg, look + body>' D/w1_rows.jsonl`)

```
map(select(.d < "2026-12-30")) | map(. + {m3: ((.a3 + .b3) / 2), m0: ((.a0 + .b0) / 2)}) | map(select((.a3 - .b3) < 0.0501 and .a3 > 0.795 and .a3 < 0.995)) | map(. + {bi: ((.c3 * 50) | floor), gi: ((((.c3 - .m3) | if . > 0.15 then 0.15 elif . < (0 - 0.15) then (0 - 0.15) else . end) * 100) | round)}) as $R | ["nba","nhl","ncaab"] | map(. as $s | ($R | map(select(.sp == $s and .y != null and .d < "2026-12-27"))) as $tr | ($R | map(select(.sp == $s and .d >= "2026-12-27"))) as $te | (binsy($tr) | pav) as $B | (binsg($tr) | pav) as $G | $te | map(. as $x | {l: $x.l, d: $x.d, sp: $x.sp, cls: $x.cls, g: $x.g, a3: $x.a3, b3: $x.b3, m3: $x.m3, c3: $x.c3, a0: $x.a0, b0: $x.b0, m0: $x.m0, ic: (look($B; $x.bi) | clip), ig: (($x.m3 + look($G; $x.gi)) | clip), ntr: ($tr | length)})) | flatten | map(. + {ev_cal: (if (.c3 - .a3) >= 0.05 then "EV5" elif (.c3 - .a3) >= 0.02 then "EV2" elif (.m3 - .c3) >= 0.02 then "NEG" else "NEU" end), ev_iso: ((.ic - .a3) >= 0.02), frozen: "cla962.v1"}) | .[]
```

**S3b `frozen_maps_v1.jsonl`:** the same prep on graded rows before Dec 27, then per sport `{sp, ntr, version, fit_through, iso_calp_bins_2c: (binsy($tr) | pav | out), iso_gap_bins_1c: (binsg($tr) | pav | out)}` with `def out: map({lo, hi, n, v: ((.s / .n) * 10000 | round / 10000)});`. Bin index for `cal_p` is `floor(cal_p × 50)`; for the gap it is the gap in whole cents.

## C1 drift cells → `res_w1a_clv_cells.json` (`jq -s -c` on `w1_rows.jsonl`)

```
def r2: (. * 10000 | round) / 100; def cell($X): ($X|length) as $n | if $n == 0 then {n:0} else (($X|map(.dr)|add) / $n) as $mu | {n:$n, nd:($X|group_by(.d)|length), gap:((($X|map(.gm)|add) / $n)|r2), drift:($mu|r2), se:((($X|group_by(.d)|map(map(.dr - $mu)|add)|map(. * .)|add|sqrt) / $n)|r2), clv:((($X|map(.cl)|add) / $n)|r2)} end; map(select(.d < "2026-12-30")) | map(. + {m3: ((.a3 + .b3) / 2), m0: ((.a0 + .b0) / 2)}) | map(select((.a3 - .b3) < 0.0501 and (.a0 - .b0) < 0.0501 and .a3 > 0.795 and .a3 < 0.995)) | map(. + {gm: (.c3 - .m3), ga: (.c3 - .a3), dr: (.m0 - .m3), cl: (.m0 - .a3), per: (if .d < "2026-12-27" then "seen" else "unseen" end)}) | map(. + {fl: (if .ga > 0.0499 then "EV5" elif .ga > 0.0199 then "EV2" elif (.gm + 0.0199) < 0 then "NEG" else "NEU" end)}) as $R | {cells: ($R | group_by([.per, .sp, .fl]) | map({k: (.[0] | [.per, .sp, .fl])} + cell(.))), cells90: ($R | map(select(.a3 >= 0.9)) | group_by([.per, .fl]) | map({k: (.[0] | [.per, "all90", .fl])} + cell(.)))}
```

## C2 slopes → `res_w1b_slopes.json`

```
def slope($X; f): ($X|length) as $n | if $n < 30 then {n:$n} else (($X|map(f)|add) / $n) as $gb | (($X|map(.dr)|add) / $n) as $db | ($X|map(((f) - $gb) * ((f) - $gb))|add) as $sxx | (($X|map(((f) - $gb) * (.dr - $db))|add) / $sxx) as $b | ($X|group_by(.d)|map(map(((f) - $gb) * ((.dr - $db) - $b * ((f) - $gb)))|add)|map(. * .)|add|sqrt) as $s | {n:$n, nd:($X|group_by(.d)|length), b:(($b * 1000|round) / 1000), se:((($s / $sxx) * 1000|round) / 1000)} end; map(select(.d < "2026-12-30")) | map(. + {m3: ((.a3 + .b3) / 2), m0: ((.a0 + .b0) / 2)}) | map(select((.a3 - .b3) < 0.0501 and (.a0 - .b0) < 0.0501 and .a3 > 0.795 and .a3 < 0.995)) | map(. + {gm: (.c3 - .m3), g0: (if .c0 == null then null else (.c0 - .m0) end), dr: (.m0 - .m3), per: (if .d < "2026-12-27" then "seen" else "unseen" end)}) as $R | ($R | map(select(.a4 != null and .b4 != null and .c4 != null)) | map(select((.a4 - .b4) < 0.0501)) | map(. + {g4: (.c4 - ((.a4 + .b4) / 2))})) as $L | {fwd6h: ($R | group_by([.per, .sp]) | map({k: (.[0] | [.per, .sp])} + slope(.; .gm))), fwd6h_all: ($R | group_by(.per) | map({k: .[0].per} + slope(.; .gm))), lag12h: ($L | group_by([.per, .sp]) | map({k: (.[0] | [.per, .sp])} + slope(.; .g4))), lag12h_all: ($L | group_by(.per) | map({k: .[0].per} + slope(.; .g4))), lag_rows_fwd: ($L | group_by(.per) | map({k: .[0].per} + slope(.; .gm))), rev10m_all: ($R | map(select(.g0 != null)) | group_by(.per) | map({k: .[0].per} + slope(.; .g0)))}
```

The SE is a date-cluster sandwich. With 2 or 3 unseen dates it is not usable and the report prints none.

## C4 slates → `res_w1c_slates16.jsonl`

```
def pick($C; f): ($C | sort_by(f) | reverse) | reduce .[] as $x ({s: [], g: {}, p: {}}; if (.s | length) >= 16 then . elif ((.g[$x.g] // 0) >= 2) or ((.p[$x.pl] // 0) >= 1) then . else (.s += [$x] | .g[$x.g] = ((.g[$x.g] // 0) + 1) | .p[$x.pl] = 1) end) | .s; def sc($S): {n: ($S|length), em: ((($S|map(.m0)|add) * 100 | round) / 100), e3: ((($S|map(.m3)|add) * 100 | round) / 100), hit: ($S|map(.y // 0)|add)}; map(select(.d < "2026-12-30" and (.sp == "nba" or .sp == "nhl"))) | map(. + {m3: ((.a3 + .b3) / 2), m0: ((.a0 + .b0) / 2)}) | map(select((.a3 - .b3) < 0.0501 and (.a0 - .b0) < 0.0501 and .a3 > 0.795 and .a3 < 0.995)) | map(. + {ga: (.c3 - .a3), mn: ([.c3, .m3] | min)}) | group_by(.d) | map(select(length >= 40)) | map({d: .[0].d, pool: length, ask: sc(pick(.; .a3)), mid: sc(pick(.; .m3)), cal: sc(pick(.; .c3)), evr: sc(pick(.; .ga)), mn: sc(pick(.; .mn))}) | .[]
```

**Trap:** `hit` is 0 on Dec 27–29 rows because the outcome is null, not because the legs missed. Read only `em` (expected hits at the closing mid) for those dates. Full slates are those with `ask.n == 16`.

## B1 bucket tables → `res_w2a_buckets.json` (`jq -s -c '<r1, r5, cz + body>' D/w2_wf.jsonl`)

```
def mean($X; v): (($X|map(v)|add) / ($X|length)); def cell($X): ($X|length) as $n | if $n == 0 then {n:0} else {n:$n, nd:($X|group_by(.d)|length), hit:(mean($X; .y)|r1), mid:(mean($X; .m3)|r1), ask:(mean($X; .a3)|r1), cal:(mean($X; .c3)|r1), z_mid:cz($X; .y - .m3), bm:(mean($X; .e)|r5), d_cal:(mean($X; .dc)|r5), z_cal:cz($X; .dc), d_iso:(mean($X; .di)|r5), z_iso:cz($X; .di), d_gap:(mean($X; .dg)|r5), z_gap:cz($X; .dg), d_cls:(mean($X; .d0)|r5), z_cls:cz($X; .d0)} end; map(. + {e: ((.y - .m3) * (.y - .m3))}) | map(. + {dc: (((.y - .c3) * (.y - .c3)) - .e), di: (((.y - .ic) * (.y - .ic)) - .e), dg: (((.y - .ig) * (.y - .ig)) - .e), d0: (((.y - .m0) * (.y - .m0)) - .e), band: (if .m3 >= 0.9 then "90+" else "80-90" end)}) as $R | {by_cls: ($R | group_by([.cls, .band]) | map({k: (.[0] | [.cls, .band])} + cell(.))), by_sp90: ($R | map(select(.band == "90+")) | group_by(.sp) | map({k: .[0].sp} + cell(.))), all90: cell($R | map(select(.band == "90+"))), all: cell($R)}
```

## B2 EV selection → `res_w2b_ev.jsonl`, `res_w2d_ev_pooled.json`

Per sport, with `def sel($X)` returning `{n, nd, hit, ask, mid, gap, z: cz($X; .y - .a3), z_mid: cz($X; .y - .m3)}`:
`iso_ev2` = `(.ic - .a3) >= 0.02`; `iso_ev2_90` adds `.a3 >= 0.9`; `cal_ev2` = `(.c3 - .a3) >= 0.02`; `gap_ev1` = `(.ig - .a3) >= 0.01`; `none` = `(.ic - .a3) < 0.02`; `dislike90` = `.m3 >= 0.9 and (.m3 - .ic) >= 0.05`; `ok90` = `.m3 >= 0.9 and (.m3 - .ic) < 0.05`.
The pooled file repeats `iso_ev2` and `none` over all sports and over NBA+NHL, and adds the per-date contrast: for dates with at least 10 selected and 10 unselected legs, mean of (selected hit − ask) minus (unselected hit − ask), with the plain SE across dates.

## S962-1 check → `res_w2c_nba_neg.json` (`jq -s -c '<r1, cz + body>' D/w1_rows.jsonl`)

```
def cell($X): ($X|length) as $n | if $n == 0 then {n:0} else {n:$n, nd:($X|group_by(.d)|length), hit:((($X|map(.y)|add) / $n)|r1), mid:((($X|map(.m3)|add) / $n)|r1), res:((($X|map(.y - .m3)|add) / $n)|r1), z:cz($X; .y - .m3)} end; map(select(.y != null and .d < "2026-12-27" and .sp == "nba")) | map(. + {m3: ((.a3 + .b3) / 2)}) | map(select((.a3 - .b3) < 0.0501 and .a3 > 0.795 and .a3 < 0.995)) | map(. + {neg: ((.c3 - .m3) < (0 - 0.005)), band: (if .m3 >= 0.9 then "90+" else "80-90" end)}) as $R | {cells: ($R | group_by([.band, .neg, .cls]) | map({k: (.[0] | [.band, .neg, .cls])} + cell(.))), neg_by_date: ($R | map(select(.neg)) | group_by(.d) | map([.[0].d, length, ((map(.y - .m3) | add) / length * 1000 | round / 10)])), neg_ex_d10_d12: cell($R | map(select(.neg and .d != "2026-12-10" and .d != "2026-12-12"))), neg_all: cell($R | map(select(.neg))), pos_all: cell($R | map(select(.neg | not)))}
```

## C3 distance to close (printed; unseen on `shadow_cla962_dec27_29.jsonl`, graded on `w2_wf.jsonl`)

Rows with `(a0 - b0) < 0.0501`. Per cell: mean of `(x - m0)²` × 10⁴ for `x` in `m3`, `a3`, `c3`, `ic`, `ig`. On graded rows also `mean((y - x)² - (y - m0)²)` × 10⁴ for `c3`, `ic`, `m3`. Information share `β = (D - realized) / (2 D)`.

## M1 `m3_rows.jsonl` (`jq -c '<body>' R/CLA-931_scripts/l931.jsonl`)

```
select(.ks != null and .bf != null and .mid != null and .bid != null and .ask != null) | (.ks * .bf) as $lam | .r as $r | (reduce range(0; $r) as $k ({t: ((0 - $lam) | exp), s: 0}; .s += .t | .t = (.t * $lam / ($k + 1))) | (1 - .s)) as $pm | {d, g: .gp, pid, r, y, mid, bid, ask, lam: $lam, pm: $pm}
```

## M2 `m3_wf.jsonl` (`jq -s -c '<clip, pav + body>' D/m3_rows.jsonl`)

```
def bins($T): $T | group_by(.bi) | map({s: (map(.y) | add), n: length, lo: .[0].bi, hi: .[0].bi}); map(. + {bi: ((.pm * 50) | floor)}) as $R | ["2026-05-01","2026-06-01","2026-07-01","2026-08-01","2026-09-01","2026-10-01"] as $E | [range(0;5)] | map(. as $f | ($R | map(select(.d < $E[$f]))) as $tr | (bins($tr) | pav) as $B | $R | map(select(.d >= $E[$f] and .d < $E[$f + 1])) | map(. as $x | ($B | min_by(if $x.bi < .lo then (.lo - $x.bi) elif $x.bi > .hi then ($x.bi - .hi) else 0 end)) as $blk | $x + {ic: (($blk.s / $blk.n) | clip), fold: $f, ntr: ($tr | length)})) | flatten | .[]
```

## A1 MLB Brier → `res_m3a_brier.json`; A2 MLB EV → `res_m3b_ev.json`

A1: per row `dr = (y - pm)² - (y - mid)²`, `di = (y - ic)² - (y - mid)²`; cells `ALL`, `Y90` (`mid >= 0.9`), `Y80` (`0.8 <= mid < 0.9`), `N90` (`mid <= 0.1`, hit and probability on the NO side), `N80` (`0.1 < mid <= 0.2`), and one cell per fold. Each cell: `n`, `nd`, `hit`, `mid`, `z_mid`, `bm`, `d_raw`, `z_raw`, `d_iso`, `z_iso`.

A2 (rows with `ask < 0.995 and bid > 0.005`): YES picks `ask >= 0.8 and (ic - ask) >= 0.02` (also `>= 0.9`, also with `pm`), YES unselected `(ic - ask) < 0.02`; NO picks `(1 - bid) >= 0.8 and (bid - ic) >= 0.02` scored as `1 - y` against `1 - bid`; veto cells `mid >= 0.9 and (mid - ic) >= 0.05` and `mid <= 0.1 and (ic - mid) >= 0.05`.

Per-rung base rate check (printed): Brier of each rung's own test-window hit rate = 0.1795; raw model 0.16903; isotonic 0.16921; mid 0.16080.

## D placed legs → `res_w4_placed_ev.jsonl` (`jq -s -c '<r1, cz + body>' R/CLA-949_scripts/b0_placed_u.jsonl`)

```
def sel($X): ($X|length) as $n | ($X|map(.m|select(. != null))) as $M | {n:$n, nd:($X|group_by(.d)|length), hit:((($X|map(.y)|add) / $n)|r1), ask:((($X|map(.ask)|add) / $n)|r1), twin:(if ($M|length) > 0 then ((($M|add) / ($M|length))|r1) else null end), cp:((($X|map(.cp)|add) / $n)|r1), miss:($X|map(1 - .y)|add), z:cz($X; .y - .ask)}; map(select(.cp != null and .ask != null and .y != null and .d < "2026-12-27")) | map(select((.t | test("26DEC2[789]") | not) and (.t | test("26DEC3[01]") | not))) | map(. + {fl: (if (.cp - .ask) >= 0.02 then "EV2" elif (.ask - .cp) >= 0.05 then "NEG5" else "NEU" end), band: (if .ask >= 0.96 then "96+" elif .ask >= 0.9 then "90-95" else "u90" end)}) | group_by([.cls, .sp, .band, .fl]) | map({k: (.[0] | [.cls, .sp, .band, .fl])} + sel(.)) | .[]
```

## Golden values (for a re-run or the Python port)

| Check | Value |
|---|---|
| `w1_rows.jsonl` rows | 31,908 |
| graded rows with clean 6 h and closing quotes, ask 80–99c | 14,089 on 21 dates |
| unseen rows, same filters | 2,907 on 3 dates |
| `w2_wf.jsonl` rows / dates | 10,540 / 16 (NBA 5,209, NCAAB 4,535, NHL 796) |
| mid6 90%+ test legs: hit, mid | 4,697: 94.0%, 93.8% |
| isotonic minus mid Brier at 90%+ | +0.00147, z 2.52 |
| MLB test rows / dates | 22,313 / 147 |
| MLB isotonic minus mid Brier | +0.00841, z 7.90 |
| mid-ranked full slates | 150 hits of 160 |

## Traps met in this run

- `wide.jsonl` holds Dec 30–31 legs whose games had not started at the log end. Their `q[0]` is not a true closing quote. Filter `d < "2026-12-30"`.
- NBA `cal_p` never sits 2c above the 6 h ask, so a `cal_p` EV cell in NBA is empty, not missing.
- The in-sample monotone gap map has steep tails built on 24 to 65 legs. Score any such tail walk-forward before quoting it.
- A date-clustered SE on 2 or 3 dates prints small numbers (even 0). Do not turn those into z values.
- `python3 -c` needed approval; all work was inline `jq`. No program above uses `jq -f`, a shell variable or a `cd`.
