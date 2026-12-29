# CLA-183 scripts and reproduction

Every number in the CLA-183 report came from single-line `jq` programs pasted inline on 2026-12-27 between 01:23 and 01:45 PT. The runner refused Python and DuckDB, so no parquet was read. No SQLite file was opened. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-183_scripts` and `R` for `research/claude_architect/reports`; type both in full where shell variables are refused.

## Files

| File | Rows | What it is |
|---|---:|---|
| `wf.jsonl` | 7,228 | Walk-forward test legs from `R/CLA-116_scripts/panel_trk.jsonl` (legs with `c` or `m` at 0.90+, `post == 0`). Fields: `sp, ty, sd, d, g, a` ask, `m` mid, `c` production `cal_p`, `y`, and the fold values `uc` (cap on `c`), `um` (cap on `m`), `w` (weight on `c`), `ntrc`, `ntrm` |
| `score_model90.tsv` | 100 | key, predictor, n, dates, hit, mean p, hit − p, SE, Brier, log loss, ΔBrier vs raw `c`, SE (date-clustered) |
| `score_mid90.tsv` | 70 | Same on legs with `m >= 0.90`; ΔBrier is against the mid |
| `tails.jsonl` | 173,003 | Research tail predictions at p >= 0.90 as `{src, q, y, cl}`; `cl` is the cluster key |
| `score_tails.tsv` | 25 | key, N, clusters, hit, mean q, gap, SE, Brier raw, clip 0.975, clip 0.95, sharpened, Δsharpen, SE, Δclip95, SE, log loss raw, log loss sharpened, n 97%+, clusters, hit 97%+, mean q 97%+, gap, SE |
| `tails_rt.jsonl`, `score_tails_rt.tsv` | 33,589 / 3 | Same layout for NBA and MLB right-tail rungs |
| `cla183_recipe_audit_proto.py` | | Report section 10.3. **Not executed.** First test: `python3 cla183_recipe_audit_proto.py --selftest` must print `selftest ok` |

## P1. Walk-forward fit (writes `wf.jsonl`)

```
jq -s -c 'def cl: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def ll($p; $y): ($p|cl) as $q | if $y == 1 then (0 - ($q|log)) else (0 - ((1 - $q)|log)) end; def capv($u): if . > $u then $u else . end; def bestU($tr; f): [0.93,0.94,0.95,0.96,0.97,0.98,0.99,1] | map(. as $u | {u: $u, l: ($tr | map(ll((f|capv($u)); .y)) | add)}) | min_by(.l) | .u; def bestW($tr): [0,0.2,0.4,0.5,0.6,0.8,1] | map(. as $w | {w: $w, l: ($tr | map(ll(($w*.c + (1-$w)*.m); .y)) | add)}) | min_by(.l) | .w; (map(select(.post == 0 and .c != null and .m != null and .a != null and .a < 1 and .m < 1 and .c < 1 and (.c >= 0.90 or .m >= 0.90)))) as $R | ($R | map(.d) | unique) as $dates | ($R | map(.sp) | unique) as $sports | $dates[5:][] as $d | $sports[] as $s | ($R | map(select(.d < $d and .sp == $s))) as $tr | ($R | map(select(.d == $d and .sp == $s))) as $te | select(($te|length) > 0 and ($tr|length) >= 200) | ($tr | map(select(.c >= 0.90))) as $trc | ($tr | map(select(.m >= 0.90))) as $trm | bestU($trc; .c) as $uc | bestU($trm; .m) as $um | bestW($trc) as $w | $te[] | {sp, ty, sd, d, g, a, m, c, y, uc: $uc, um: $um, w: $w, ntrc: ($trc|length), ntrm: ($trm|length)}' R/CLA-116_scripts/panel_trk.jsonl > S/wf.jsonl
```

Design: test dates start at the sixth slate date; training is every strictly earlier date of the same sport; caps and the weight minimize training log loss on a fixed grid.

## P2. Scoring on legs with `c >= 0.90` (writes `score_model90.tsv`)

```
jq -s -r 'def r4: (.*10000|round/10000); def r5: (.*100000|round/100000); def cl: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def ll($p; $y): ($p|cl) as $q | if $y == 1 then (0 - ($q|log)) else (0 - ((1 - $q)|log)) end; def mn($a; $b): if $a < $b then $a else $b end; def st(f; g): length as $n | (map(.y - f)|add/$n) as $r | (group_by(.d) | map({e: (map(.y - f - $r)|add), n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|length) as $D | (($c|map(.s)|add)/$n) as $dm | [$n, $D, (map(.y)|add/$n|r4), (map(f)|add/$n|r4), ($r|r4), (if $D>1 then (((($D/($D-1)) * ($c|map(.e*.e)|add))|sqrt)/$n|r4) else null end), (map((f - .y)*(f - .y))|add/$n|r5), (map(ll(f; .y))|add/$n|r5), ($dm|r5), (if $D>1 then (((($D/($D-1)) * ($c|map((.s - $dm*.n)*(.s - $dm*.n))|add))|sqrt)/$n|r5) else null end)]; def cls: if .sp == "nba" and .sd == "yes" then "nba_yes_floor" elif .sp == "nba" then "nba_no_ceiling" elif .sp == "nhl" then "nhl_no_points" elif .ty == "total" then "ncaab_tail_total" elif .ty == "spread" then "ncaab_spread" else "ncaab_ml" end; map(select(.c >= 0.90)) | map(. + {P: {a_raw: .c, b_clip975: mn(.c; 0.975), c_clip95: mn(.c; 0.95), d_wfclip: mn(.c; .uc), e_sharp97: (if .c >= 0.97 then 0.999 else .c end), f_blend80: (0.8*.c + 0.2*.m), g_wfblend: (.w*.c + (1 - .w)*.m), h_minmid: mn(.c; .m), i_mid: .m, j_ask: .a}}) | ((group_by(.sp) | map({k: .[0].sp, rows: .})) + (group_by(cls) | map({k: (.[0]|cls), rows: .})) + [{k: "ALL", rows: .}]) | .[] | .k as $k | .rows as $rows | ("a_raw","b_clip975","c_clip95","d_wfclip","e_sharp97","f_blend80","g_wfblend","h_minmid","i_mid","j_ask") as $p | ([$k, $p] + ($rows | st(.P[$p]; .c))) | @tsv' S/wf.jsonl > S/score_model90.tsv
```

`score_mid90.tsv`: same program with the row filter `select(.m >= 0.90)`, predictors `a_mid: .m, b_clip975: mn(.m; 0.975), c_clip95: mn(.m; 0.95), d_wfclip: mn(.m; .um), e_sharp97: (if .m >= 0.97 then 0.999 else .m end), f_ask: .a, g_model: .c`, and reference `.m` in `st(.P[$p]; .m)`.

Variants used in the report (same `st` or a cut-down of it):
- Reliability by band (3.5): group on `.sp + "|" + (.c|band)` with cut points 0.92, 0.94, 0.96, 0.97, 0.98, 0.99.
- Per-date wins (3.6): `group_by(.d) | map(map(b(f) - b(g))|add)` and count negatives; halves split at 2026-12-16.
- Floors (3.7): `map(select(P >= $T)) | st(P)` for T in 0.93, 0.95, 0.97.

## P3. Sixteen-leg sets (report 3.8)

```
jq -s -r 'def r4: (.*10000|round/10000); def mn($a; $b): if $a < $b then $a else $b end; def pick($rows; f): ($rows | group_by(.d) | map((sort_by(0 - f) | reduce .[] as $r ({seen: {}, out: []}; if (.seen[$r.g] // false) or ((.out|length) >= 16) then . else (.seen[$r.g] = true | .out += [$r]) end) | .out) | select(length == 16))); def joint(f): (map(f|log)|add|exp); def rep($sl): {slates: ($sl|length), legs: ($sl|map(length)|add), hit: (($sl|map(map(.y)|add)|add) / (($sl|map(length)|add) + 0.000001) | r4), perfect: ($sl|map(select((map(.y)|add) == 16))|length), miss1: ($sl|map(select((map(.y)|add) == 15))|length), j_raw: (($sl|map(joint(.c))|add)/(($sl|length)+0.000001)|r4), j_clip95: (($sl|map(joint(mn(.c; 0.95)))|add)/(($sl|length)+0.000001)|r4), j_sharp: (($sl|map(joint(if .c >= 0.97 then 0.999 else .c end))|add)/(($sl|length)+0.000001)|r4), j_mid: (($sl|map(joint(.m))|add)/(($sl|length)+0.000001)|r4), j_minmid: (($sl|map(joint(mn(.c; .m)))|add)/(($sl|length)+0.000001)|r4)}; . as $R | ({k: "rank_model", v: rep(pick($R; .c))}, {k: "rank_mid", v: rep(pick($R; .m))}, {k: "rank_minmid", v: rep(pick($R; mn(.c; .m)))}, {k: "rank_blend80", v: rep(pick($R; (0.8*.c + 0.2*.m)))}) | [.k, (.v|tostring)] | @tsv' S/wf.jsonl
```

One leg per game id; a slate needs 16 games. Ties under a clipped ranking are broken by input order, so the clipped-ranking row is not reproducible to the leg.

## P4. Research tail files (writes `tails.jsonl`, `score_tails.tsv`)

Normalisation, one `jq -c` per source appended to `S/tails.jsonl`:

| Source | Program body |
|---|---|
| `R/CLA-084_scripts/wf_lr.jsonl` | `select(.kind == "r") \| {src: "nhl_no_over", q: (1 - .p), y: (1 - .y), cl: .d} \| select(.q >= 0.90)` |
| `R/CLA-085_scripts/nba_wf_legs.jsonl` | `select(.p1 >= 0.90) \| {src: ("nba_" + .fam), q: .p1, y, cl: .id}` |
| `R/CLA-085_scripts/ncaab_wf_legs.jsonl` | same with `"ncaab_"` |
| `R/CLA-086_scripts/nfl_wf_legs.jsonl` | `select(.p1 >= 0.90) \| {src: ("nfl_" + .c[0:2]), q: .p1, y, cl: .g[0:7]}` |
| `R/CLA-086_scripts/mlb_wf_legs.jsonl` | `select(.p1 >= 0.90) \| {src: ("mlb_" + .c[0:1]), q: .p1, y, cl: (.g\|split("\|")[0])}` |
| `R/CLA-083_scripts/ncaaf_oof.jsonl` | `select(has("p1")) \| (if .rg == "fl" then {src: "ncaaf_yes_floor", q: .p1, y, cl: .sd} elif .rg == "up" then {src: "ncaaf_no_ceiling", q: (1 - .p1), y: (1 - .y), cl: .sd} else empty end) \| select(.q >= 0.90)` |
| `R/CLA-082_scripts/oof_all.jsonl` → `tails_rt.jsonl` | `select(has("p1") and has("y") and (.rg == "up" or .rg == "fl")) \| (if .rg == "fl" then {src: "nbaRT_yes_floor", q: .p1, y, cl: .sd} else {src: "nbaRT_no_ceiling", q: (1 - .p1), y: (1 - .y), cl: .sd} end) \| select(.q >= 0.90)` |
| `R/CLA-083_scripts/mlb_tg_oof.jsonl` → `tails_rt.jsonl` | same with `mlbRT_` and `cl: .d`. The source file ends in a truncated row: `jq` exits 5 after writing the 27,567 complete rows, so run it as its own command, not inside an `&&` chain |

Streaming scorer (per-cluster sums, then cluster-robust errors):

```
jq -n -r 'def r4: (.*10000|round/10000); def r5: (.*100000|round/100000); def cl: if . < 0.001 then 0.001 elif . > 0.999 then 0.999 else . end; def ll($p; $y): ($p|cl) as $q | if $y == 1 then (0 - ($q|log)) else (0 - ((1 - $q)|log)) end; def sq: . * .; def rep: . as $C | ($C|map(.[0])|add) as $N | ($C|length) as $D | ((($C|map(.[1])|add) - ($C|map(.[2])|add))/$N) as $gap | (if $D > 1 then ((($D/($D-1)) * ($C|map((.[1] - .[2] - $gap*.[0])|sq)|add))|sqrt)/$N else null end) as $se | ((($C|map(.[6])|add) - ($C|map(.[3])|add))/$N) as $dm | (if $D > 1 then ((($D/($D-1)) * ($C|map((.[6] - .[3] - $dm*.[0])|sq)|add))|sqrt)/$N else null end) as $dse | ((($C|map(.[5])|add) - ($C|map(.[3])|add))/$N) as $d95 | (if $D > 1 then ((($D/($D-1)) * ($C|map((.[5] - .[3] - $d95*.[0])|sq)|add))|sqrt)/$N else null end) as $d95se | ($C|map(select(.[7] > 0))) as $C7 | ($C7|map(.[7])|add // 0) as $n7 | ($C7|length) as $D7 | (if $n7 > 0 then ((($C7|map(.[8])|add) - ($C7|map(.[9])|add))/$n7) else null end) as $g7 | [$N, $D, (($C|map(.[1])|add)/$N|r4), (($C|map(.[2])|add)/$N|r4), ($gap|r4), ($se|if . == null then null else r4 end), (($C|map(.[3])|add)/$N|r5), (($C|map(.[4])|add)/$N|r5), (($C|map(.[5])|add)/$N|r5), (($C|map(.[6])|add)/$N|r5), ($dm|r5), ($dse|if . == null then null else r5 end), ($d95|r5), ($d95se|if . == null then null else r5 end), (($C|map(.[10])|add)/$N|r5), (($C|map(.[11])|add)/$N|r5), $n7, $D7, (if $n7 > 0 then (($C7|map(.[8])|add)/$n7|r4) else null end), (if $n7 > 0 then (($C7|map(.[9])|add)/$n7|r4) else null end), ($g7|if . == null then null else r4 end), (if $D7 > 1 then (((($D7/($D7-1)) * ($C7|map((.[8] - .[9] - $g7*.[7])|sq)|add))|sqrt)/$n7|r4) else null end)]; (reduce inputs as $r ({}; ($r.q) as $q | ($r.y) as $y | (if $q >= 0.97 then 0.999 else $q end) as $s | (if $q > 0.95 then 0.95 else $q end) as $c95 | (if $q > 0.975 then 0.975 else $q end) as $c975 | .[$r.src][$r.cl] |= ((. // [0,0,0,0,0,0,0,0,0,0,0,0]) | [(.[0]+1), (.[1]+$y), (.[2]+$q), (.[3]+(($q-$y)|sq)), (.[4]+(($c975-$y)|sq)), (.[5]+(($c95-$y)|sq)), (.[6]+(($s-$y)|sq)), (.[7] + (if $q >= 0.97 then 1 else 0 end)), (.[8] + (if $q >= 0.97 then $y else 0 end)), (.[9] + (if $q >= 0.97 then $q else 0 end)), (.[10] + ll($q; $y)), (.[11] + ll($s; $y))]))) as $T | ($T | to_entries) as $E | (($E | map([.key] + (.value | to_entries | map(.value) | rep))) + ($E | group_by(.key|split("_")[0]) | map([(.[0].key|split("_")[0]) + "_ALL"] + (reduce (.[].value|to_entries[]) as $e ({}; .[$e.key] = ((.[$e.key] // [0,0,0,0,0,0,0,0,0,0,0,0]) as $o | [range(0;12)] | map($o[.] + $e.value[.]))) | to_entries | map(.value) | rep)))) | .[] | @tsv' S/tails.jsonl > S/score_tails.tsv
```

173,003 rows run in a few seconds this way; a slurped `group_by` on the same file is far slower.

## P5. Other passes (same `st`, different input)

| Report section | Input | Notes |
|---|---|---|
| 4 Dec 26 holdout | `R/CLA-174_scripts/panel_dec26.jsonl` | `select(.a - .b <= 0.051 and .lt < .tip and .a < 1)`, `m = (.a + .b)/2`, frozen cap 0.96 for NBA and 0.93 for NHL, cluster key `.g` |
| 5 Protected floors | `R/CLA-103_scripts/panel_plc.jsonl` (`.sp == "nba" and .sd == "yes" and .d >= "2026-12-21"`, families matching PTS, REB, AST, 3PT), `R/CLA-171_scripts/dec26_legs.jsonl` (`.ser` matching PROT), `R/CLA-171_scripts/plc_cls.jsonl` (`.a >= 0.97`, by `.cl`) | Placed legs have no mid |
| 7 Distance table | `R/CLA-119_scripts/kal_tot2.jsonl` | `y = .hit, m = .lm, a = .la, c = .c1, t = .ptab`, `.d >= "2026-12-08"`, reference `.m` |
| 9 Dabble | `R/CLA-111_scripts/wf_legs.jsonl` | `p` engine, `pm` raw model, `pe` builder `p_est`, `pc` cell rate (not a builder claim) |

## Golden values

| Check | Value |
|---|---|
| `wf.jsonl` rows; by sport | 7,228; NBA 2,615, NCAAB 4,287, NHL 326 |
| Legs with `c >= 0.90`; dates; hit | 6,244; 15; 0.9210 |
| Brier raw / walk-forward cap / sharpened / blend 80/20 / mid | 0.07279 / 0.07243 / 0.07338 / 0.07160 / 0.06901 |
| NCAAB Brier raw / cap / mid | 0.07862 / 0.07796 / 0.07162 |
| Legs with `m >= 0.90`; mid Brier; sharpened | 6,116; 0.05666; 0.05673 |
| Top-16 by `c`: hits, perfect slates, mean joint by `c` / sharpened / mid | 192 of 208; 4 of 13; 0.7845 / 0.9761 / 0.3055 |
| Top-16 by `m`: hits, perfect slates | 204 of 208; 9 of 13 |
| `tails.jsonl` rows; NFL legs; NFL 97%+ legs, hit, claimed | 173,003; 54,665; 14,870, 0.9808, 0.9819 |
| Dec 26: legs with `c >= 0.90`; hit; raw Brier | 362; 0.9503; 0.04758 |
| Placed `*PROT` YES at ask 0.97+ | 33 of 33 (to Dec 25), 30 of 30 (Dec 26) |

## Runner notes

- A `jq` program with an unbalanced parenthesis fails with "unexpected end of file (Unix shell quoting issues?)".
- `grep` with back-ticks inside the pattern is refused as "multiple operations"; use `grep -n -w -E "pm|pc"`.
- `head -c N file | cut … && wc -l … && grep …` in one call was refused; run them as separate calls.
