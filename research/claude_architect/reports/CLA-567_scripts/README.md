# CLA-567 scripts: cross-sport transfer of the "Niche open models / repos" recipes

Run 2026-12-28 by Claude Architect worker 5. Only single-line inline `jq` ran; `python3` needed approval and `jq -f` was refused, so `cla567_xsport_repo_audit.py` is an **unexecuted** port. Run every command from `research/claude_architect/reports/`. No database, network call, RFQ, order or production file was touched. Every input row is dated 2026-12-26 or earlier. T3 and T4 also filter `.d < "2026-12-27"` explicitly.

## Inputs (all JSONL extracts written by earlier briefs)

| File | Rows | What it holds |
|---|---:|---|
| `CLA-475_scripts/rows475.jsonl` | 10,953 ticket-legs (277 tickets, Dec 3–26) | ask `a`, mid, `mdl` = max(model_p, cal_p), walk-forward pooled isotonic `iso`, tracked-close CLV `clv`, `copy` (0 = first placement), `sport`, `game`, `d`, `y` |
| `CLA-286_scripts/s2_wf_placed.jsonl` | 8,021 placed legs (Oct 21–Dec 26) | `sp`, `c5` class, `cs` cell, `prot`, `a`, `y`, `g` game, `d` |
| `CLA-196_scripts/wf_dabble_iso.jsonl` | 780 graded Dabble test legs | engine `p`, per-league walk-forward isotonic `ilg`, `lg`, `d`, `y` |

## Programs as run

The helper `cl(f; k)` gives the cluster-robust mean and SE of `f` over clusters `k`, with the G/(G−1) factor. It is used in all six programs.

T1: model-gap calibration by sport (recipe A, raw model). Output: `t1_out.jsonl`.
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; def r2: (. * 100 | round) / 100; def cl(f; k): (length) as $n | (map(f) | add / $n) as $m | (group_by(k) | map((map(f) | add) - (length * $m))) as $res | ($res | length) as $G | {mean: $m, se: (if $G > 1 then (($res | map(. * .) | add) * $G / ($G - 1) | sqrt) / $n else null end), G: $G}; def band: (.mdl - .a) as $g | if $g <= -0.02 then "a_le_-2c" elif $g >= 0.02 then "c_ge_+2c" else "b_flat" end; [ .[] | select(.copy == 0 and .a != null and .mid != null and .mdl != null and .a >= 0.5 and .a < 1) ] | group_by(.sport) | map( . as $L | { sport: $L[0].sport, n: ($L | length), dates: ($L | map(.d) | unique | length), games: ($L | map(.game) | unique | length), hit: ($L | map(.y) | add / length * 100 | r2), ask: ($L | map(.a) | add / length * 100 | r2), mid: ($L | map(.mid) | add / length * 100 | r2), mdl: ($L | map(.mdl) | add / length * 100 | r2), brier_ask: ($L | map((.y - .a) * (.y - .a)) | add / length | r4), brier_mid: ($L | map((.y - .mid) * (.y - .mid)) | add / length | r4), brier_mdl: ($L | map((.y - .mdl) * (.y - .mdl)) | add / length | r4), mdl_minus_mid: ($L | cl(((.y - .mdl) * (.y - .mdl)) - ((.y - .mid) * (.y - .mid)); .d) | {d: (.mean | r4), se: (if .se then (.se | r4) else null end), z: (if .se and .se > 0 then (.mean / .se | r2) else null end), G}), bands: ($L | group_by(band) | map( . as $B | ($B | cl(.y - .a; .game)) as $c | {band: ($B[0] | band), n: ($B | length), games: $c.G, hit: ($B | map(.y) | add / length * 100 | r2), ask: ($B | map(.a) | add / length * 100 | r2), hma_pp: ($c.mean * 100 | r2), se_pp: (if $c.se then ($c.se * 100 | r2) else null end), hmm_pp: ($B | map(.y - .mid) | add / length * 100 | r2)})) }) | .[]' CLA-475_scripts/rows475.jsonl > CLA-567_scripts/t1_out.jsonl
```

T2: isotonic-EV and CLV bands by sport. Output: `t2_iso_clv_out.jsonl`.
```
jq -s -c 'def r2: (. * 100 | round) / 100; def cl(f; k): (length) as $n | (map(f) | add / $n) as $m | (group_by(k) | map((map(f) | add) - (length * $m))) as $res | ($res | length) as $G | {mean: $m, se: (if $G > 1 then (($res | map(. * .) | add) * $G / ($G - 1) | sqrt) / $n else null end), G: $G}; def ib: (.iso - .a) as $g | if $g <= -0.02 then "a_iso_le_-2c" elif $g >= 0.02 then "c_iso_ge_+2c" else "b_iso_flat" end; def cb: .clv as $g | if $g <= -0.02 then "a_clv_le_-2c" elif $g >= 0.02 then "c_clv_ge_+2c" else "b_clv_flat" end; def summ(bf): group_by(bf) | map(. as $B | ($B | cl(.y - .a; .game)) as $c | {band: ($B[0] | bf), n: ($B | length), games: $c.G, hit: ($B | map(.y) | add / length * 100 | r2), ask: ($B | map(.a) | add / length * 100 | r2), hma_pp: ($c.mean * 100 | r2), se_pp: (if $c.se then ($c.se * 100 | r2) else null end)}); [ .[] | select(.copy == 0 and .a != null and .a >= 0.5 and .a < 1) ] | group_by(.sport) | map({sport: .[0].sport, iso: (map(select(.iso != null)) | summ(ib)), clv: (map(select(.clv != null)) | summ(cb))}) | .[]' CLA-475_scripts/rows475.jsonl > CLA-567_scripts/t2_iso_clv_out.jsonl
```

T3: ryanfrigo category auto-block (RF1) and thin-cell flag by sport, walk-forward by date. Output: `t3_autoblock_out.jsonl`.
```
jq -s -c 'def r2: (. * 100 | round) / 100; def cl(f; k): (length) as $n | (map(f) | add / $n) as $m | (group_by(k) | map((map(f) | add) - (length * $m))) as $res | ($res | length) as $G | {mean: $m, se: (if $G > 1 then (($res | map(. * .) | add) * $G / ($G - 1) | sqrt) / $n else null end), G: $G}; def summ: . as $B | if length == 0 then {n:0} else ($B | cl(.y - .a; .g)) as $c | {n: ($B | length), games: $c.G, dates: ($B|map(.d)|unique|length), hit: ($B | map(.y) | add / length * 100 | r2), ask: ($B | map(.a) | add / length * 100 | r2), hma_pp: ($c.mean * 100 | r2), se_pp: (if $c.se then ($c.se * 100 | r2) else null end)} end; [ .[] | select(.a != null and .a >= 0.5 and .a < 1 and .d < "2026-12-27") ] | group_by(.cs) | map( (group_by(.d) | map({d: .[0].d, n: length, s: (map(.y - .a) | add)})) as $byd | (reduce $byd[] as $x ({cum_n: 0, cum_s: 0, out: {}}; .out[$x.d] = {pn: .cum_n, ps: .cum_s} | .cum_n += $x.n | .cum_s += $x.s) | .out) as $prior | map(. + {pn: $prior[.d].pn, ps: $prior[.d].ps}) ) | flatten | map(. + {rf1: (.pn >= 30 and (.ps / (if .pn > 0 then .pn else 1 end)) < 0), thin: (.pn < 30)}) | group_by(.sp) | map({sport: .[0].sp, all: summ, rf1_blocked: (map(select(.rf1)) | summ), rf1_kept: (map(select(.rf1 | not) | select(.pn >= 30)) | summ), rf1_blocked_noprot: (map(select(.rf1 and (.prot | not))) | summ), rf1_kept_noprot: (map(select((.rf1 | not) and .pn >= 30 and (.prot | not))) | summ), thin_noprot: (map(select(.thin and (.prot | not))) | summ), mature_noprot: (map(select((.thin | not) and (.prot | not))) | summ)}) | .[]' CLA-286_scripts/s2_wf_placed.jsonl > CLA-567_scripts/t3_autoblock_out.jsonl
```

T4: class and `*PROT` price band by sport. Output: `t4_class_by_sport_out.jsonl`.
```
jq -s -c 'def r2: (. * 100 | round) / 100; def cl(f; k): (length) as $n | (map(f) | add / $n) as $m | (group_by(k) | map((map(f) | add) - (length * $m))) as $res | ($res | length) as $G | {mean: $m, se: (if $G > 1 then (($res | map(. * .) | add) * $G / ($G - 1) | sqrt) / $n else null end), G: $G}; def summ: . as $B | ($B | cl(.y - .a; .g)) as $c | {n: ($B | length), games: $c.G, dates: ($B|map(.d)|unique|length), hit: ($B | map(.y) | add / length * 100 | r2), ask: ($B | map(.a) | add / length * 100 | r2), hma_pp: ($c.mean * 100 | r2), se_pp: (if $c.se then ($c.se * 100 | r2) else null end)}; def pb: if .prot then (if .a >= 0.96 then "PROT_96+" elif .a >= 0.90 then "PROT_90-95" else "PROT_lt90" end) else .c5 end; [ .[] | select(.a != null and .a >= 0.5 and .a < 1 and .d < "2026-12-27") ] | group_by([.sp, pb]) | map({sport: .[0].sp, cls: (.[0] | pb)} + summ) | .[]' CLA-286_scripts/s2_wf_placed.jsonl > CLA-567_scripts/t4_class_by_sport_out.jsonl
```

T5: Dabble per-league isotonic against the engine. Output: `t5_dabble_out.jsonl`.
```
jq -s -c 'def r2: (. * 100 | round) / 100; def r4: (. * 10000 | round) / 10000; def cl(f; k): (length) as $n | (map(f) | add / $n) as $m | (group_by(k) | map((map(f) | add) - (length * $m))) as $res | ($res | length) as $G | {mean: $m, se: (if $G > 1 then (($res | map(. * .) | add) * $G / ($G - 1) | sqrt) / $n else null end), G: $G}; group_by(.lg) | map(. as $L | ($L | cl(((.y - .ilg)*(.y - .ilg)) - ((.y - .p)*(.y - .p)); .d)) as $b | ($L|cl(.y - .p; .d)) as $g | {lg: $L[0].lg, n: length, dates: $b.G, hit: (map(.y)|add/length*100|r2), p: (map(.p)|add/length*100|r2), gap_p_pp: ($g.mean*100|r2), gap_se: (if $g.se then ($g.se*100|r2) else null end), brier_p: (map((.y-.p)*(.y-.p))|add/length|r4), brier_ilg: (map((.y-.ilg)*(.y-.ilg))|add/length|r4), d_iso_minus_p: ($b.mean|r4), z: (if $b.se and $b.se>0 then ($b.mean/$b.se|r2) else null end), p80: (map(select(.p>=0.8)) | {n: length, hit: (if length>0 then (map(.y)|add/length*100|r2) else null end), p: (if length>0 then (map(.p)|add/length*100|r2) else null end)})}) | .[]' CLA-196_scripts/wf_dabble_iso.jsonl > CLA-567_scripts/t5_dabble_out.jsonl
```

T6: per-leg log overclaim of the model and of the ask, relative to the mid, by sport. Output: `t6_overclaim_out.jsonl`.
```
jq -s -c 'def r4: (. * 10000 | round) / 10000; [ .[] | select(.copy == 0 and .a != null and .mid != null and .mdl != null and .a >= 0.5 and .a < 1 and .mid > 0) ] | group_by(.sport) | map({sport: .[0].sport, n: length, mean_log_overclaim: (map((.mdl|log) - (.mid|log)) | add / length | r4), mean_log_ask_over_mid: (map((.a|log) - (.mid|log)) | add / length | r4), mean_log_hit_over_mid: (((map(.y) | add / length | log) - (map(.mid) | add / length | log)) | r4)}) | .[]' CLA-475_scripts/rows475.jsonl > CLA-567_scripts/t6_overclaim_out.jsonl
```

## Other files

- `multiple_testing_ledger.jsonl`: one row per tested cell family, with 0 promotions.
- `cla567_xsport_repo_audit.py`: an unexecuted Python port of the shadow writer and lint in report §7.
