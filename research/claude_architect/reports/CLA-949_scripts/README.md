# CLA-949 scripts: walk-forward validation, "Not done" (pass 4)

Claude Architect worker 5, 2026-12-30, 06:39 to about 07:15 AM PT. Research and shadow prototype only.

- Every number in `../cla-949_walk_forward_validation_not_done.md` came from the inline single-line `jq` programs below (jq 1.7), run with absolute paths. `python3 -c` was refused, so `cla949_design_audit.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened. No network call, order or RFQ. No production file was edited; `research/live_snipe/prewarm_pool.py` was read with `grep` for two constants only.
- **Holdout.** NFL rows with `gameday` on or after 2026-12-27 are dropped in A0 before any residual is built (10 scored rows). `g781.jsonl` and `P4_placed.jsonl` end at Dec 26; placed rows are also filtered by ticker date token. The two named subreddits have no thread created on or after Dec 27.

Paths: `NFL` = `data/raw/nfl_games.csv`, `G781` = `research/claude_architect/reports/CLA-781_scripts/g781.jsonl`, `P4` = `research/claude_architect/reports/CLA-792_scripts/P4_placed.jsonl`, `S` = this directory. Type them in full when pasting.

## Column trap (found and fixed in this run)

In `nfl_games.csv` the fields are 0-based: `season` 1, `game_type` 2, `week` 3, `gameday` 4, `home_score` 10, `result` 12 (home minus away), `total` 13, **`spread_line` 26** (positive = home favoured), `home_spread_odds` 28, `total_line` 29. The first pass used index 28 for the spread; the margin classes then showed 0% and 100% hit rates. `spread_line` is filled from 1999; the odds columns only from 2006.

## A0 game table

```
grep -v "^game_id" NFL | jq -R -c 'split(",") | select(.[10] != "" and .[29] != "" and .[26] != "" and .[4] < "2026-12-27") | {se: (.[1]|tonumber), gt: .[2], wk: .[3], gd: .[4], res: (.[12]|tonumber), tot: (.[13]|tonumber), sl: (.[26]|tonumber), tl: (.[29]|tonumber)} | . + {rt: (.tot - .tl), rm: (if .sl > 0 then (.res - .sl) elif 0 > .sl then ((0 - .res) + .sl) else null end)}' > S/a0_nfl.jsonl
```

## A1 fits per test season under three designs (WF, LOSO, WF5)

```
jq -s -c 'def phi: (. / 1.4142135623730951) as $x | (1 / (1 + 0.3275911 * $x)) as $t | (1 - ((((1.061405429 * $t - 1.453152027) * $t + 1.421413741) * $t - 0.284496736) * $t + 0.254829592) * $t * ((0 - $x * $x) | exp)) as $e | 0.5 * (1 + $e); def sd: (length) as $n | ((add) / $n) as $mu | ((map((. - $mu) * (. - $mu)) | add) / ($n - 1)) | sqrt; . as $G | [14.25, 17.25, 21.25, 24.25, 28.25] as $K | [range(2006; 2027)] | map(. as $S | ($G | map(select(.se == $S))) as $te | [["WF", ($G | map(select(.se < $S)))], ["LOSO", ($G | map(select(.se != $S)))], ["WF5", ($G | map(select(.se < $S and .se > ($S - 6))))]] | map(.[0] as $dn | .[1] as $T | [["tot", "rt"], ["mar", "rm"]] | map(.[0] as $fam | .[1] as $f | ($T | map(.[$f]) | map(select(. != null))) as $tr | ($te | map(.[$f]) | map(select(. != null))) as $ev | ($tr | sd) as $s | ($tr | length) as $n | $K | map(. as $k | [{side: "up", pE: ((($tr | map(select(. < $k)) | length) + 0.5) / ($n + 1)), h: (($ev | map(select(. < $k)) | length) / ($ev | length))}, {side: "dn", pE: ((($tr | map(select(. > (0 - $k))) | length) + 0.5) / ($n + 1)), h: (($ev | map(select(. > (0 - $k))) | length) / ($ev | length))}] | map(. + {S: $S, des: $dn, fam: $fam, k: $k, n: ($ev | length), ntr: $n, sd: $s, pN: (($k / $s) | phi)}))))) | flatten | .[]' S/a0_nfl.jsonl > S/a1_cells.jsonl
```

Each row is one cell of `n` events that share one claim, so the cell Brier is `p*p - 2*p*h + h`.

## A2 join the designs

```
jq -s -c 'group_by([.S, .fam, .side, .k] | tostring) | map((map(select(.des == "WF")) | .[0]) as $w | (map(select(.des == "LOSO")) | .[0]) as $l | (map(select(.des == "WF5")) | .[0]) as $v | {S: $w.S, fam: $w.fam, side: $w.side, k: $w.k, n: $w.n, h: $w.h, wfN: $w.pN, wfE: $w.pE, loN: $l.pN, loE: $l.pE, w5N: $v.pN, w5E: $v.pE, sdw: $w.sd, sdl: $l.sd, ntr: $w.ntr}) | .[]' S/a1_cells.jsonl > S/a2_join.jsonl
```

## A3 recipe scores per design (season-clustered SE)

```
jq -s -c 'def br(p): (p) * (p) - 2 * (p) * .h + .h; def sh(p): if (p) >= 0.97 then 0.999 else (p) end; def cl(p): [(p), 0.95] | min; def S($R; f): ($R | map(.n) | add) as $N | (($R | map(.n * (f)) | add) / $N) as $mu | ($R | group_by(.S) | map(((map(.n * (f)) | add) - $mu * (map(.n) | add)) | . * .) | add) as $v | ($R | map(.S) | unique | length) as $D | [(($mu * 1000000) | round / 1000000), ((((($D / ($D - 1)) * $v) | sqrt) / $N * 1000000) | round / 1000000)]; def cell($R): {ev: ($R | map(.n) | add), hit: (S($R; .h) | .[0]), c_wfN: (S($R; .wfN) | .[0]), c_wfE: (S($R; .wfE) | .[0]), c_loE: (S($R; .loE) | .[0]), b_wfN: (S($R; br(.wfN)) | .[0]), b_wfE: (S($R; br(.wfE)) | .[0]), b_loE: (S($R; br(.loE)) | .[0]), wf_E_N: S($R; br(.wfE) - br(.wfN)), wf_clip: S($R; br(cl(.wfE)) - br(.wfE)), wf_sharp: S($R; br(sh(.wfE)) - br(.wfE)), wf_blend: S($R; br(0.8 * .wfE + 0.2 * .wfN) - br(.wfE)), lo_E_N: S($R; br(.loE) - br(.loN)), lo_clip: S($R; br(cl(.loE)) - br(.loE)), lo_sharp: S($R; br(sh(.loE)) - br(.loE)), lo_blend: S($R; br(0.8 * .loE + 0.2 * .loN) - br(.loE)), opt_E: S($R; br(.loE) - br(.wfE)), opt_N: S($R; br(.loN) - br(.wfN)), w5_E: S($R; br(.w5E) - br(.wfE))}; . as $J | ([$J | group_by(.fam + "_" + .side)[] | {k: (.[0].fam + "_" + .[0].side)} + cell(.)] + [{k: "ALL"} + cell($J)] + [{k: "ALL_2006_15"} + cell($J | map(select(.S < 2016)))] + [{k: "ALL_2016_26"} + cell($J | map(select(.S > 2015)))]) | .[]' S/a2_join.jsonl > S/a3_cells.jsonl
```

## A4 reliability buckets (band on the walk-forward empirical claim)

```
jq -s -c 'def S($R; f): ($R | map(.n) | add) as $N | (($R | map(.n * (f)) | add) / $N) as $mu | ($R | group_by(.S) | map(((map(.n * (f)) | add) - $mu * (map(.n) | add)) | . * .) | add) as $v | ($R | map(.S) | unique | length) as $D | [(($mu * 10000) | round / 100), (if $D > 1 then ((((($D / ($D - 1)) * $v) | sqrt) / $N * 10000) | round / 100) else null end)]; map(. + {bd: (if 0.85 > .wfE then "a_lt85" elif 0.9 > .wfE then "b_85_90" elif 0.95 > .wfE then "c_90_95" elif 0.97 > .wfE then "d_95_97" else "e_97plus" end), cls: (.fam + "_" + .side)}) | . as $J | ([$J | group_by(.cls + "|" + .bd)[] | {k: (.[0].cls + "|" + .[0].bd), ev: (map(.n) | add), seasons: (map(.S) | unique | length), hit: (S(.; .h) | .[0]), wfE: (S(.; .wfE) | .[0]), loE: (S(.; .loE) | .[0]), wfN: (S(.; .wfN) | .[0]), gap_wfE: S(.; .h - .wfE), gap_loE: S(.; .h - .loE), gap_wfN: S(.; .h - .wfN)}] + [$J | group_by(.bd)[] | {k: ("ALL|" + .[0].bd), ev: (map(.n) | add), seasons: (map(.S) | unique | length), hit: (S(.; .h) | .[0]), wfE: (S(.; .wfE) | .[0]), loE: (S(.; .loE) | .[0]), wfN: (S(.; .wfN) | .[0]), gap_wfE: S(.; .h - .wfE), gap_loE: S(.; .h - .loE), gap_wfN: S(.; .h - .wfN)}]) | .[]' S/a2_join.jsonl > S/a4_buckets.jsonl
```

## A5 season-grouped fits restricted to the past (for the selection emulation)

Same `phi` and `sd` definitions as A1. For decision season `S` and each earlier season `P`, fit on the seasons before `S` other than `P`.

```
jq -s -c '<phi; sd as in A1> . as $G | [14.25, 17.25, 21.25, 24.25, 28.25] as $K | [range(2010; 2027)] | map(. as $S | ($G | map(select(.se < $S))) as $past | [range(1999; $S)] | map(. as $P | ($past | map(select(.se == $P))) as $te | ($past | map(select(.se != $P))) as $T | [["tot", "rt"], ["mar", "rm"]] | map(.[0] as $fam | .[1] as $f | ($T | map(.[$f]) | map(select(. != null))) as $tr | ($te | map(.[$f]) | map(select(. != null))) as $ev | ($tr | sd) as $s | ($tr | length) as $n | $K | map(. as $k | [{side: "up", gE: ((($tr | map(select(. < $k)) | length) + 0.5) / ($n + 1)), h: (($ev | map(select(. < $k)) | length) / ($ev | length))}, {side: "dn", gE: ((($tr | map(select(. > (0 - $k))) | length) + 0.5) / ($n + 1)), h: (($ev | map(select(. > (0 - $k))) | length) / ($ev | length))}] | map(. + {S: $S, P: $P, fam: $fam, k: $k, n: ($ev | length), gN: (($k / $s) | phi)}))))) | flatten | .[]' S/a0_nfl.jsonl > S/a5_gcv.jsonl
```

## A6 selection emulation and its summary

```
cat S/a2_join.jsonl S/a5_gcv.jsonl | jq -s -c 'def pa($a): if $a == "N" then .pn elif $a == "E" then .pe elif $a == "Ec" then ([.pe, 0.95] | min) elif $a == "Es" then (if .pe >= 0.97 then 0.999 else .pe end) else (0.8 * .pe + 0.2 * .pn) end; def sc($R; $a): ($R | map(.n) | add) as $N | (($R | map(pa($a) as $p | .n * ($p * $p - 2 * $p * .h + .h)) | add) / $N); def best($R): ["N", "E", "Ec", "Es", "B"] | map(. as $a | [sc($R; $a), $a]) | min; (map(select(has("gE") | not)) | map({S, fam, side, k, n, h, pn: .wfN, pe: .wfE})) as $W | (map(select(has("gE"))) | map({D: .S, S: .P, fam, side, k, n, h, pn: .gN, pe: .gE})) as $Gc | [range(2010; 2027)] | map(. as $D | ["tot_up", "tot_dn", "mar_up", "mar_dn", "ALL"] | map(. as $g | ($W | map(select(.S < $D and ($g == "ALL" or (.fam + "_" + .side) == $g)))) as $prq | ($Gc | map(select(.D == $D and ($g == "ALL" or (.fam + "_" + .side) == $g)))) as $gcv | ($W | map(select(.S == $D and ($g == "ALL" or (.fam + "_" + .side) == $g)))) as $te | best($prq) as $bp | best($gcv) as $bg | {D: $D, g: $g, n: ($te | map(.n) | add), prq_pick: $bp[1], prq_est: $bp[0], gcv_pick: $bg[1], gcv_est: $bg[0], real_prq: sc($te; $bp[1]), real_gcv: sc($te; $bg[1]), real_N: sc($te; "N"), real_E: sc($te; "E"), real_B: sc($te; "B"), prq_est_E: sc($prq; "E"), gcv_est_E: sc($gcv; "E"), prq_est_N: sc($prq; "N"), gcv_est_N: sc($gcv; "N")})) | flatten | .[]' > S/a6_select.jsonl
```

Summary: `group_by(.g)`, then per group the pick counts, the mean of `real_prq`, `real_gcv`, `real_N`, the mean and standard error across the 17 decision seasons of `real_gcv - real_prq`, `real_prq - real_N`, `real_E - prq_est_E`, `real_E - gcv_est_E`, and the mean absolute value of the last two.

## A7 seasons won

Per class on `a2_join.jsonl`: `group_by(.S)`, sum `n * (Brier difference)` per season, count negative and positive sums, for E − N, sharpen − E, clip − E and LOSO − WF.

## A8 whole-slate booster sets

```
cat S/a2_join.jsonl S/a0_nfl.jsonl | jq -s -c '(map(select(has("wfE") and .fam == "tot" and .side == "up")) | reduce .[] as $r ({}; .[($r.S | tostring) + "|" + ($r.k | tostring)] = [$r.wfE, $r.wfN])) as $P | map(select(has("rt") and .gt == "REG" and .se > 2005)) | group_by((.se | tostring) + "|" + .wk) | map(. as $W | [21.25, 24.25, 28.25] | map(. as $k | ($P[($W[0].se | tostring) + "|" + ($k | tostring)]) as $p | ($W | length) as $g | {se: $W[0].se, wk: $W[0].wk, k: $k, g: $g, miss: ($W | map(select(.rt > $k)) | length), pE: $p[0], pN: $p[1], jE: pow($p[0]; $g), jN: pow($p[1]; $g), jEs: pow((if $p[0] >= 0.97 then 0.999 else $p[0] end); $g), jEc: pow(([$p[0], 0.95] | min); $g)})) | flatten | .[]' > S/a8_sets.jsonl
```

Summary per `k`: slates, legs, misses, expected misses under E and N, perfect slates (`miss == 0`), sums of `jE`, `jN`, `jEs`, `jEc`, the Brier score of each joint claim, `z = sum(I - j) / sqrt(sum over seasons of (season sum of (I - j))^2)`, and the dispersion `sum((miss - g(1 - pE))^2) / sum(g pE (1 - pE))`. Independence check: with `p` = 1 − misses / legs, compare the perfect count with `sum(p^g)` and `sqrt(sum(q(1 - q)))`, `q = p^g`.

## B0 unique placed legs with a twin mid

```
jq -s -c 'map(select(.m != null and .ask != null and .cp != null and (.ticker|test("26DEC(27|28|29|30|31)")|not))) | group_by(.ticker + "|" + .side) | map(sort_by(.date) | .[0] as $f | {t: $f.ticker, side: $f.side, cls: $f.cls, sp: $f.sport, mk: $f.mk, d: $f.date, g: ($f.ticker|split("-")[1]), ask: $f.ask, cp: $f.cp, mp: $f.mp, m: $f.m, w: $f.w, y: $f.y, copies: length, prot: ($f.ticker|split("-")[0]|test("PROT"))}) | .[]' P4 > S/b0_placed_u.jsonl
```

## B1 recipes by class (cal_p ≥ 0.90, twin mid ≥ 0.90, ask ≥ 0.90; quote width 5c or less)

```
jq -s -c 'def S($R; f; ck): ($R|length) as $N | (($R|map(f)|add)/$N) as $mu | ($R|group_by(ck)|map(((map(f)|add) - $mu*length) | . * .)|add) as $v | ($R|map(ck)|unique|length) as $D | [(($mu*100000)|round/100000), (if $D > 1 then ((((($D/($D - 1))*$v)|sqrt)/$N*100000)|round/100000) else null end)]; def sq(f): ((f) - .y) * ((f) - .y); def mn($R; f): ((($R|map(f)|add)/($R|length)*10000)|round/100); def cell($R): ($R|length) as $N | if $N == 0 then null else {n: $N, dates: ($R|map(.d)|unique|length), games: ($R|map(.g)|unique|length), hit: mn($R; .y), ask: mn($R; .ask), mid: mn($R; .m), cp: mn($R; .cp), gap_cp: S($R; .y - .cp; .d), gap_mid: S($R; .y - .m; .d), gap_mid_g: S($R; .y - .m; .g), gap_ask: S($R; .y - .ask; .d), b_cp: (S($R; sq(.cp); .d)|.[0]), b_mid: (S($R; sq(.m); .d)|.[0]), b_ask: (S($R; sq(.ask); .d)|.[0]), d_clip: S($R; sq(.c95) - sq(.cp); .g), d_sharp: S($R; sq(.s97) - sq(.cp); .g), d_b80: S($R; sq(.b80) - sq(.cp); .g), d_mid: S($R; sq(.m) - sq(.cp); .g), d_min: S($R; sq(.mn) - sq(.cp); .g), d_ask: S($R; sq(.ask) - sq(.cp); .g), d_ask_vs_mid: S($R; sq(.ask) - sq(.m); .g), n97: ($R|map(select(.cp >= 0.97))|length), h97: ($R|map(select(.cp >= 0.97))|map(.y)|add)} end; map(select(.w != null and 6 > .w)) | map(. + {c95: ([.cp, 0.95]|min), s97: (if .cp >= 0.97 then 0.999 else .cp end), b80: (0.8 * .cp + 0.2 * .m), mn: ([.cp, .m]|min)}) | . as $A | ["PROT_YES", "PLAYER_YES_UNPROT", "PLAYER_NO", "OTHER_NO"] | map(. as $c | {cls: $c, cp90: cell($A|map(select(.cls == $c and .cp >= 0.9))), m90: cell($A|map(select(.cls == $c and .m >= 0.9))), ask90: cell($A|map(select(.cls == $c and .ask >= 0.9)))}) | .[]' S/b0_placed_u.jsonl > S/b1_placed_recipes.jsonl
```

Date-clustered gaps on 4 dates are too tight to trust; the report quotes the game-clustered ones (`gap_mid_g`, and every `d_*`).

## B2 protected floors: twin-mid split and walk-forward blend weight

```
jq -s -c 'def c($R): ($R | length) as $N | if $N == 0 then null else {n: $N, games: ($R | map(.g) | unique | length), hit: ((($R | map(.y) | add) / $N * 10000) | round / 100), ask: ((($R | map(.ask) | add) / $N * 10000) | round / 100), mid: ((($R | map(.m) | add) / $N * 10000) | round / 100), cp: ((($R | map(.cp) | add) / $N * 10000) | round / 100)} end; def lw($R; $w): ($R | map(($w * .cp + (1 - $w) * .m) as $p | if .y == 1 then (0 - ($p | log)) else (0 - ((1 - $p) | log)) end) | add); map(select(.cls == "PROT_YES" and .w != null and 6 > .w)) | . as $A | ($A | map(.d) | unique) as $D | {dates: $D, ask90_m90: c($A | map(select(.ask >= 0.9 and .m >= 0.9))), ask90_mlt90: c($A | map(select(.ask >= 0.9 and 0.9 > .m))), ask96: c($A | map(select(.ask >= 0.96))), ask90_95: c($A | map(select(.ask >= 0.9 and 0.96 > .ask))), by_date: ($D | map(. as $d | {d: $d, hi: c($A | map(select(.d == $d and .ask >= 0.9 and .m >= 0.9))), lo: c($A | map(select(.d == $d and .ask >= 0.9 and 0.9 > .m)))})), wf_w: ([range(1; $D | length)] | map($D[.] as $d | ($A | map(select(.d < $d and .cp >= 0.9))) as $tr | ([0, 0.2, 0.4, 0.5, 0.6, 0.8, 1] | map(. as $w | [lw($tr; $w), $w]) | min | .[1]) as $w | ($A | map(select(.d == $d and .cp >= 0.9))) as $te | {d: $d, w: $w, ntr: ($tr | length), nte: ($te | length), b_cp: (($te | map((.cp - .y) * (.cp - .y)) | add) / (($te | length) + 0.000001)), b_wf: (($te | map((($w * .cp + (1 - $w) * .m) - .y) | . * .) | add) / (($te | length) + 0.000001)), b_mid: (($te | map((.m - .y) * (.m - .y)) | add) / (($te | length) + 0.000001))}))}' S/b0_placed_u.jsonl
```

## C0 prop bands by sport and side, C1 walk-forward side offset, C2 its score

```
jq -s -c 'def gp($R): ($R|length) as $N | (($R|map(.y - .m)|add)/$N) as $mu | ($R|group_by(.d)|map(((map(.y - .m)|add) - $mu*length) | . * .)|add) as $v | ($R|map(.d)|unique|length) as $D | {n: $N, dates: $D, hit: ((($R|map(.y)|add)/$N*10000)|round/100), mid: ((($R|map(.m)|add)/$N*10000)|round/100), ask: ((($R|map(.a1)|add)/$N*10000)|round/100), gap: (($mu*10000)|round/100), se: (if $D > 1 then ((((($D/($D - 1))*$v)|sqrt)/$N*10000)|round/100) else null end)}; map(select(.prop and .m != null and .w != null and 6 > .w and .m >= 0.8 and 0.995 > .m)) | map(. + {bd: (if 0.85 > .m then "80-85" elif 0.9 > .m then "85-90" elif 0.95 > .m then "90-95" else "95-99" end)}) | group_by(.s + "|" + .cls + "|" + .bd) | map({k: (.[0].s + "|" + .[0].cls + "|" + .[0].bd)} + gp(.)) | .[]' G781
```

```
jq -s -c 'map(select(.s == "nba" and .prop and .m != null and .w != null and 6 > .w and .m >= 0.9 and 0.995 > .m)) | . as $A | ($A | map(.d) | unique) as $D | [range(5; $D | length)] | map($D[.] as $d | ($A | map(select(.d < $d))) as $tr | ($A | map(select(.d == $d))) as $te | (($tr | map(select(.cls == "no_ceiling"))) | ((map(.y - .m) | add) / (length + 200))) as $on | (($tr | map(select(.cls == "yes_floor"))) | ((map(.y - .m) | add) / (length + 200))) as $oy | $te | map((if .cls == "no_ceiling" then $on else $oy end) as $o | ([([.m + $o, 0.995] | min), 0.5] | max) as $p | {d, g, cls, y, m, p: $p, on: $on, oy: $oy})) | flatten | .[]' G781 > S/c1_side_wf.jsonl
```

C2: on `c1_side_wf.jsonl`, date-clustered mean of `(p - y)^2 - (m - y)^2` for all rows and per side, plus the count of dates with a negative per-date sum.

## D1 cap by walk-forward and by leave-one-date-out, D2 reliability bands

```
jq -s -c 'map(select(.cp1 != null and .cp1 >= 0.9 and .m != null and .w != null and 6 > .w)) | group_by(.s) | map(. as $A | ($A | map(.d) | unique) as $D | def ll($R; $c): ($R | map(([.cp1, $c] | min) as $p | if .y == 1 then (0 - ($p | log)) else (0 - ((1 - $p) | log)) end) | add); def bestc($R): [0.93, 0.94, 0.95, 0.96, 0.97, 0.98, 0.99, 0.999] | map(. as $c | [ll($R; $c), $c]) | min | .[1]; [range(5; $D | length)] | map($D[.] as $d | ($A | map(select(.d == $d))) as $te | bestc($A | map(select(.d < $d))) as $cw | bestc($A | map(select(.d != $d))) as $cl | $te | map({s, d, g, y, cp: .cp1, m, cw: $cw, cl: $cl})) | flatten) | flatten | .[]' G781 > S/d1_cap_designs.jsonl
```

D1 summary: per sport and pooled, date-clustered paired Brier differences of `min(cp, cw)`, `min(cp, cl)`, the mid and the sharpened `cp` against raw `cp`, and of the two caps against each other. Pooled cap counts are not meaningful (the first row of a date decides the label); read caps per sport.

```
jq -s -c 'def gp($R; f): ($R | length) as $N | (($R | map(.y - (f)) | add) / $N) as $mu | ($R | group_by(.d) | map(((map(.y - (f)) | add) - $mu * length) | . * .) | add) as $v | ($R | map(.d) | unique | length) as $D | {n: $N, dates: $D, hit: ((($R | map(.y) | add) / $N * 10000) | round / 100), p: ((($R | map(f) | add) / $N * 10000) | round / 100), gap: (($mu * 10000) | round / 100), se: (if $D > 1 then ((((($D / ($D - 1)) * $v) | sqrt) / $N * 10000) | round / 100) else null end)}; def bd(f): (f) as $p | if 0.93 > $p then "90-93" elif 0.95 > $p then "93-95" elif 0.97 > $p then "95-97" else "97+" end; map(select(.m != null and .w != null and 6 > .w and .cp1 != null)) | . as $A | ([$A | map(select(.m >= 0.9)) | group_by(.s + "|" + bd(.m))[] | {k: ("mid|" + .[0].s + "|" + bd(.[0].m))} + gp(.; .m)] + [$A | map(select(.cp1 >= 0.9)) | group_by(.s + "|" + bd(.cp1))[] | {k: ("cal|" + .[0].s + "|" + bd(.[0].cp1))} + gp(.; .cp1)] + [$A | map(select(.m >= 0.9)) | group_by(bd(.m))[] | {k: ("mid|ALL|" + bd(.[0].m))} + gp(.; .m)] + [$A | map(select(.cp1 >= 0.9)) | group_by(bd(.cp1))[] | {k: ("cal|ALL|" + bd(.[0].cp1))} + gp(.; .cp1)]) | .[]' G781 > S/d2_bands.jsonl
```

## Source recheck

```
jq -s -c 'map(select(.subreddit == "sportsbook" or .subreddit == "NBAanalytics")) | {hi: (group_by(.subreddit)|map([.[0].subreddit, (map(select(.alpha_score >= 12))|length), (map(select((.top_comments // [])|length > 0))|length)])), sb_hi: (map(select(.subreddit == "sportsbook" and .alpha_score >= 12)) | sort_by(0 - .alpha_score) | map([.created_date[0:10], .alpha_score, .title[0:70]]))}' research/discovery/reddit_alpha/posts.jsonl
```

Thread counts by creation window use `created_utc` against 1798358400 (Dec 27, 2026 00:00 PT) and 1796112000 (Dec 1).

## Golden values

- `a0_nfl.jsonl`: 7,506 rows, seasons 1999–2026, last `gd` 2026-12-26, 31 pick'em rows, SD of `rt` 13.409, SD of `rm` 13.161.
- `a3_cells.jsonl` row `ALL`: 113,170 events, `b_wfN` 0.06109, `b_wfE` 0.06097, `opt_E` [−0.000005, 0.000012].
- `a8_sets.jsonl`: 361 slates per distance; perfect 111, 165, 235; sums of `jN` 145.98, 205.28, 272.08.
- `b0_placed_u.jsonl`: 2,147 rows, 2,111 with width 5c or less; `PROT_YES` 421.
- B2: 108 legs (99 hits) at twin mid ≥ 0.90 and 86 legs (70 hits) below; walk-forward weight 0 on Dec 22, 23 and 25.
- `c1_side_wf.jsonl`: 3,071 rows; Brier mid 0.061277, offset 0.061305.
- `d1_cap_designs.jsonl`: 7,585 rows; pooled raw 0.068233, walk-forward cap 0.067982, leave-one-date-out cap 0.067973, mid 0.064862.
