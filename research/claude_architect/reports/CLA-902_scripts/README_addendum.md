# CLA-902 scripts: addendum (programs run after the packaging pass)

Written 2026-12-30 about 04:25 PST by the main thread. `README.md` covers the builds and passes a0–a7. This file holds the programs for the player-cluster check, a8, a9, a10 and a11, exactly as run (single-line `jq`, absolute paths; `S` below stands for `/workspace/master-betting/research/claude_architect/reports/CLA-902_scripts`, which was typed in full in every call).

Also changed after the packaging pass: `ybc_pass4_shadow.py` gained the log-only tag `FLOOR_HIGH_EFF_PREF` (YES rushing, rung ≤ 60, tier high → `TAG`) and one unittest case for it. The file has still never been executed.

## Player-cluster check of the low-tier cells (printed, not saved)

```
jq -s -c 'def r1: (. * 1000 | round / 10); def pc: (length) as $N | ((map(.h - .q) | add) / $N) as $m | (group_by(.pid) | map([length, (map(.h - .q) | add)])) as $G | ($G | length) as $C | ((($G | map((.[1] - .[0] * $m) | . * .) | add) * $C / ($C - 1) | sqrt) / $N) as $se | {n: $N, hits: (map(.h) | add), players: $C, weeks: (map(.wk) | unique | length), exp_hits: (map(.q) | add | . * 10 | round / 10), pb_sd: ((map(.q * (1 - .q)) | add) | sqrt | . * 100 | round / 100), d: ($m | r1), se_player: ($se | r1), top_player_share: (($G | map(.[0]) | max) / $N | r1)}; map(select(.s > 2022 and .t != null and .t.nx == 0)) | group_by(.L) | map({L: .[0].L, c: pc}) | .[]' S/legs902.jsonl
```

Golden: b100 `{n: 206, hits: 20, players: 45, weeks: 62, exp_hits: 40.6, pb_sd: 5.67, d: -10, se_player: 2}`; b075 106 of 377, expected 127.6, SD 9.08; b125 3 of 90, expected 9.9, SD 2.95.

## a8 high-tier floors by season (`a8_high_eff_floors.jsonl`)

```
jq -s -c 'def r1: (. * 1000 | round / 10); def c4: [length, (map(.h) | add), ((map(.h) | add) / length | r1), ((map(.q) | add) / length | r1), (((map(.h - .q) | add) / length) | r1)]; map(select(.s > 2022 and .t != null and (.L == "f80" or .L == "f85" or .L == "f90"))) | group_by(.L) | map(. as $R | {L: .[0].L, all_by_s: ($R | group_by(.s) | map([.[0].s, c4])), hi_by_s: ($R | map(select(.t.nx == 2)) | group_by(.s) | map([.[0].s, c4])), nothi_by_s: ($R | map(select(.t.nx != 2)) | group_by(.s) | map([.[0].s, c4])), hi: ($R | map(select(.t.nx == 2)) | c4), nothi: ($R | map(select(.t.nx != 2)) | c4), hi_players: ($R | map(select(.t.nx == 2)) | map(.pid) | unique | length), hi_q90: ($R | map(select(.t.nx == 2 and .q >= 0.9)) | c4)}) | .[]' S/legs902.jsonl > S/a8_high_eff_floors.jsonl
```

Golden: f85 `hi [442, 411, 93, 89.8, 3.2]`, `nothi [698, 627, 89.8, 90, -0.2]`; f90 `hi [293, 280, 95.6, 93.2, 2.4]`. Note `nothi` includes `thin` rows (tier null).

## a9 decomposition (`a9_decomp.json`)

Reads `j902.jsonl`, where `q` is the tercile object (not the rating). Terciles of `ypc8` and `x10` are cut from panel rows of earlier seasons. The sixth element of each cell is the Poisson-binomial z.

```
jq -s -c 'def r1: (. * 1000 | round / 10); def c4: if length == 0 then [0] else [length, (map(.h) | add), ((map(.h) | add) / length | r1), ((map(.q) | add) / length | r1), (((map(.h - .q) | add) / length) | r1), (((map(.h) | add) - (map(.q) | add)) / ((map(.q * (1 - .q)) | add) | sqrt) | . * 100 | round / 100)] end; map(select(.kind == null)) as $J | def cuts($S; f): ($J | map(select(.s < $S) | f | select(. != null)) | sort) as $v | ($v | length) as $n | [$v[($n / 3 | floor)], $v[(2 * $n / 3 | floor)]]; (reduce (2023, 2024, 2025, 2026) as $S ({}; .[($S | tostring)] = {y: cuts($S; .ypc8), x: cuts($S; .x10)})) as $C | def ter($v; $c): (if $v == null then null elif $v < $c[0] then 0 elif $v > $c[1] then 2 else 1 end); [$J[] | select(.s > 2022 and .q != null and .q.nx != null) | . as $r | ($C[($r.s | tostring)]) as $c | {s: $r.s, tn: $r.q.nx, ty: ter($r.ypc8; $c.y), tx: ter($r.x10; $c.x), p: $r.p, y: $r.y}] as $R | def brk($i; $thr): ($R | map(select(.p[$i] >= $thr) | . + {h: .y[$i], q: .p[$i]})); def flo($T): ($R | map(. as $r | ([range(0; 7) | select($r.p[.] >= $T)] | max) as $i | select($i != null) | . + {h: .y[$i], q: .p[$i]})); def tab: {n_lo: (map(select(.tn == 0)) | c4), y_lo: (map(select(.ty == 0)) | c4), x_lo: (map(select(.tx == 0)) | c4), n_lo_y_not: (map(select(.tn == 0 and .ty != 0)) | c4), y_lo_n_not: (map(select(.ty == 0 and .tn != 0)) | c4), n_lo_x_lo: (map(select(.tn == 0 and .tx == 0)) | c4), n_lo_x_not: (map(select(.tn == 0 and .tx != 0)) | c4), x_lo_n_not: (map(select(.tx == 0 and .tn != 0)) | c4), n_hi: (map(select(.tn == 2)) | c4), y_hi: (map(select(.ty == 2)) | c4), x_hi: (map(select(.tx == 2)) | c4), n_hi_y_not: (map(select(.tn == 2 and .ty != 2)) | c4), y_hi_n_not: (map(select(.ty == 2 and .tn != 2)) | c4), n_hi_x_hi: (map(select(.tn == 2 and .tx == 2)) | c4), n_hi_x_not: (map(select(.tn == 2 and .tx != 2)) | c4), x_hi_n_not: (map(select(.tx == 2 and .tn != 2)) | c4)}; {cuts: $C, b100: (brk(5; 0.15) | tab), b075: (brk(4; 0.25) | tab), f85: (flo(0.85) | tab), f90: (flo(0.9) | tab)}' S/j902.jsonl > S/a9_decomp.json
```

Golden: b100 `n_lo [206, 20, 9.7, 19.7, -10, -3.64]`, `y_lo [189, 18, 9.5, 19.4, -9.9, -3.45]`, `x_lo [194, 39, 20.1, 19.9, 0.2, 0.07]`; f90 `x_hi_n_not [90, 78, 86.7, 92.5, -5.8, -2.09]`. 2026 cuts: yards per carry 3.935 / 4.618, explosive rate 0.0851 / 0.1197.

## a10 selection replay A, hard preference (`a10_selection_replay.jsonl`)

```
jq -s -c 'def r1: (. * 1000 | round / 10); def c3: if length == 0 then [0] else [length, (map(.h) | add), ((map(.h) | add) / length | r1), ((map(.q) | add) / length | r1)] end; def pick($N; $pref): (group_by(.wk) | map(sort_by(0 - .q) as $a | (if $pref then (($a | map(select(.t.nx == 2))) + ($a | map(select(.t.nx != 2)))) else $a end) | .[0:$N]) | add); map(select(.s > 2022 and .t != null and .w < 19)) | . as $A | [("f85", "f90") as $L | ($A | map(select(.L == $L))) as $R | (3, 5) as $N | {L: $L, N: $N, base: ($R | pick($N; false) | c3), pref: ($R | pick($N; true) | c3), base_s: ($R | pick($N; false) | group_by(.s) | map([.[0].s, (c3 | .[0], .[2])])), pref_s: ($R | pick($N; true) | group_by(.s) | map([.[0].s, (c3 | .[0], .[2])])), weeks: ($R | map(.wk) | unique | length)}] | .[]' S/legs902.jsonl > S/a10_selection_replay.jsonl
```

Regular season only (`w < 19`). Golden: f85 N 3 `base [210, 197, 93.8, 93.2]`, `pref [210, 195, 92.9, 91.9]`.

## a11 selection replay B, walk-forward adjusted rating (`a11_wf_selection.jsonl`)

```
jq -s -c 'def r1: (. * 1000 | round / 10); def c3: if length == 0 then [0] else [length, (map(.h) | add), ((map(.h) | add) / length | r1), ((map(.q) | add) / length | r1)] end; def topn($N; f): (group_by(.wk) | map(sort_by(0 - f) | .[0:$N]) | add); map(select(.s > 2022 and .w < 19 and (.L == "f85" or .L == "f90" or .L == "f80"))) | . as $A | [("f80", "f85", "f90") as $L | ($A | map(select(.L == $L))) as $R | ([(2024, 2025, 2026) as $S | ($R | map(select(.s < $S))) as $T | (($T | map(.h - .q) | add) / ($T | length)) as $a | ([(0, 1, 2) as $t | ($T | map(select(.t.nx == $t))) | (length) as $n | (((map(.h - .q) | add) / $n) - $a) * ($n / ($n + 100))]) as $sh | $R[] | select(.s == $S) | . + {qa: (.q + (if .t.nx == null then 0 else $sh[.t.nx] end))}]) as $X | (3, 5) as $N | {L: $L, N: $N, by_rating: ($X | topn($N; .q) | c3), by_adjusted: ($X | topn($N; .qa) | c3), swapped_in: (($X | topn($N; .q) | map(.g + .pid)) as $b | $X | topn($N; .qa) | map(select((.g + .pid) as $k | ($b | index($k)) == null)) | c3), swapped_out: (($X | topn($N; .qa) | map(.g + .pid)) as $b | $X | topn($N; .q) | map(select((.g + .pid) as $k | ($b | index($k)) == null)) | c3), rating_s: ($X | topn($N; .q) | group_by(.s) | map([.[0].s, (c3 | .[2])])), adjusted_s: ($X | topn($N; .qa) | group_by(.s) | map([.[0].s, (c3 | .[2])]))}] | .[]' S/legs902.jsonl > S/a11_wf_selection.jsonl
```

The shift for a `thin` row is 0 (it keeps its rating minus nothing), so thin rows compete on the raw rating. Golden: f80 N 5 `by_rating [260, 234, 90, 90.5]`, `by_adjusted [260, 239, 91.9, 90.1]`, `swapped_in [64, 58, 90.6, 88.7]`, `swapped_out [64, 53, 82.8, 90.2]`; f90 N 3 `by_rating [154, 149, 96.8, 94.3]`, `by_adjusted [154, 148, 96.1, 94.2]`.

## Notes from the packaging pass worth keeping

- Leg classes overlap: f85 and f90 pick the same rung on 669 back-games, c90 and c95 on 904. Never pool classes.
- In `j902.jsonl` the field `q` is the tercile object; in `legs902.jsonl` `q` is the rating and terciles are `t`.
- A back with no history gets `nxeb` equal to the league prior, so he lands in the middle tercile by construction.
- a6 kept 1,020 of 1,044 games (24 lacked exactly two lead-back rows); its `E_sd` is a root mean square, not a centred SD.
- The clustered SE is too small on near-all-miss cells (b100 low, b125 cells, a3's 1 of 30); use the Poisson-binomial SD.
