# CLA-447 scripts (manager third-time-through quick-hook post-mortem)

Report: `../cla-447_failure_mode_and_post_mortem_review_manager_third_time_throu.md`.

Everything ran as inline single-quoted `jq` from the repo root on 2026-12-27 (22:30–23:05 PT). `python3` was refused, so `cla447_hook_postmortem.py` is an **unrun** port. No database was opened and no network call was made. Paths: `R` = `research/claude_architect/reports`; type them in full when running.

## Files

| File | What it is |
|---|---|
| `s447.jsonl` | 4,423 rows of `starters351.jsonl` joined to `pg_2026.jsonl` on game_pk + pitcher: `pa` (batters faced), `np` (pitches), `k`, `bb`, `xw`, `bbe`, plus the floor and ceiling legs |
| `team_cluster_try1/2/3.json` | Team labels inferred from bullpen co-appearance (try3 is the one used: 38 labels, 3 same-game conflicts, 3,402 starts labelled) |
| `f447.jsonl` | `s447` + label `tm` + as-of features `tn tq tr pn ppa pr lq lr lp` + realized `sh qhr` |
| `res_a_decomp.json` | Exit-class decomposition, by month and leg side |
| `res_b_index_validity.json` | Index thirds against realized exits |
| `res_c_vs_mid.json` | Cells against the Kalshi mid (date-clustered z) |
| `res_d_walkforward.json` | Monthly linear logit-shift walk-forward (exclude the April fold) |
| `res_e_halves_g0_veto.json` | Season halves, G0 split-half stability, veto replays |
| `res_f_cell_walkforward.json` | Cell haircut walk-forward with as-of cut points |
| `res_g_f96_tight.json` | 96c+ floors and tightest rungs by cell |

## Programs (inline bodies)

**1. Join** (`s447.jsonl`)
```
cat R/CLA-351_scripts/starters351.jsonl R/CLA-255_scripts/pg_2026.jsonl | jq -n -c 'reduce inputs as $r ({pg:{},st:[]}; if $r.tag then .st += [$r] else .pg[($r.game_pk|tostring)+"_"+($r.pitcher|tostring)] = $r end) | .pg as $pg | .st[] | . as $s | ($pg[($s.gp|tostring)+"_"+($s.pid|tostring)]) as $b | {date, gp, pid, tag, pa: $b.pa, np: $b.pitches, k: $b.k, bb: $b.bb, xw: $b.xwoba, bbe: $b.bbe, safe, tight, csafe, ctight}' > R/CLA-447_scripts/s447.jsonl
```

**2. Team labels** (`team_cluster_try3.json`). For try2, use `$n < 8` and `0.3`.
```
cat R/CLA-447_scripts/s447.jsonl R/CLA-255_scripts/pg_2026.jsonl | jq -n -c 'reduce inputs as $r ({g:{},st:{}}; if $r.tag then .st[$r.gp|tostring] += [$r.pid] else .g[$r.game_pk|tostring] += [$r.pitcher] end) | .st as $st | .g as $g | [ $st | to_entries[] | .key as $gp | .value as $ss | $ss[] as $s | ($g[$gp] // [])[] | . as $p | select(($ss|index($p))==null) | {s:$s, r:$p, gp:$gp} ] | group_by(.s) | map((map(.gp)|unique|length) as $n | {s: .[0].s, n: $n, top: (if $n < 6 then [] else (group_by(.r) | map({r: .[0].r, c: length}) | map(select(.c >= 3 and .c >= 0.4 * $n)) | map(.r)) end)}) | . as $T | [ $T[] | .s as $s | .top[] | [$s, .] ] as $E | ([ $E[][] ] | unique | reduce .[] as $x ({}; .[$x|tostring] = $x)) as $L0 | (reduce range(0;25) as $i ($L0; reduce $E[] as $e (.; ([.[$e[0]|tostring], .[$e[1]|tostring]] | min) as $m | .[$e[0]|tostring] = $m | .[$e[1]|tostring] = $m))) as $L | {starter_labels: ([ $T[] | {s, n, lab: $L[.s|tostring]} ]), sizes: ([ $T[] | $L[.s|tostring] // empty ] | group_by(.) | map(length) | sort), conflicts: ([ $st | to_entries[] | .value | select(length==2) | select($L[.[0]|tostring] == $L[.[1]|tostring] and $L[.[0]|tostring] != null) ] | length), pairs: ([ $st | to_entries[] | .value | select(length==2) ] | length), starts_labeled: ([ $st | to_entries[] | .value[] | select($L[.|tostring] != null) ] | length)}' > R/CLA-447_scripts/team_cluster_try3.json
```

**3. As-of features** (`f447.jsonl`; state is updated after each date, so features are strictly before the slate)
```
cat R/CLA-447_scripts/team_cluster_try3.json R/CLA-447_scripts/s447.jsonl | jq -n -c 'reduce inputs as $r ({lab:{}, rows:[]}; if $r.starter_labels then .lab = (reduce $r.starter_labels[] as $x ({}; .[$x.s|tostring] = $x.lab)) else .rows += [$r] end) | .lab as $LAB | .rows | map(. + {tm: $LAB[.pid|tostring]}) | group_by(.date) | reduce .[] as $day ({S:{t:{},p:{},lg:{n:0,qh:0,nr:0,pa:0}}, out:[]}; .S as $S | (($S.lg.qh + 100*0.12)/($S.lg.n+100)) as $lq | (($S.lg.nr + 100*0.15)/($S.lg.n+100)) as $lr | (($S.lg.pa + 100*22)/($S.lg.n+100)) as $lp | .out += [ $day[] | . as $x | ($S.t[($x.tm // "none")|tostring] // {n:0,qh:0,nr:0,pa:0}) as $T | ($S.p[$x.pid|tostring] // {n:0,qh:0,nr:0,pa:0}) as $P | $x + {lq:$lq, lr:$lr, lp:$lp, tn: (if $x.tm == null then 0 else $T.n end), tq: (if $x.tm == null then 0 else (($T.qh + 15*$lq)/($T.n+15) - $lq) end), tr: (if $x.tm == null then 0 else (($T.nr + 15*$lr)/($T.n+15) - $lr) end), pn: $P.n, ppa: (($P.pa + 5*$lp)/($P.n+5) - $lp), pr: (($P.nr + 5*$lr)/($P.n+5) - $lr), sh: (if $x.pa <= 18 then 1 else 0 end), qhr: (if $x.pa >= 10 and $x.pa <= 18 and $x.np < 85 then 1 else 0 end)} ] | reduce ($day[] | select(.pa >= 10)) as $x (.; {qh: (if $x.pa <= 18 and $x.np < 85 then 1 else 0 end), nr: (if $x.pa <= 18 then 1 else 0 end), pa: $x.pa} as $u | .S.lg.n += 1 | .S.lg.qh += $u.qh | .S.lg.nr += $u.nr | .S.lg.pa += $u.pa | (if $x.tm != null then .S.t[$x.tm|tostring] |= ((. // {n:0,qh:0,nr:0,pa:0}) | .n += 1 | .qh += $u.qh | .nr += $u.nr | .pa += $u.pa) else . end) | .S.p[$x.pid|tostring] |= ((. // {n:0,qh:0,nr:0,pa:0}) | .n += 1 | .qh += $u.qh | .nr += $u.nr | .pa += $u.pa))) | .out[]' > R/CLA-447_scripts/f447.jsonl
```

**4. Result passes A–G.** Each is `jq -s -c '<program>' R/CLA-447_scripts/f447.jsonl > res_*.json`. They share these helpers:
- `lab(f; $lo; $hi)` assigns the third (L / M / H).
- `ex` computes n, hit, mid, ask, excess and a date-clustered z = Σ(y − m) / √Σ_d(Σ(y − m))².
- `fit($tr)` is a 20-step Newton fit of the one-parameter logit shift.
- `wf($L; $side)` is the cell walk-forward: as-of 33rd/67th-percentile cut and a shrunk haircut Σ(y − m)/(n + 200).

The cut points used in passes C, E and G are −0.020 and +0.0084 for `tq`, and −0.228 and +0.544 for `ppa`, all from pass B. Write the negative literals as `(0 - 0.02)`. In jq 1.6, the definitions need `def lab(f; ...)` (filter argument), not `$f`. `{sept: .a == "x"}` needs parentheses around the value.

## Traps

- Team labels are anonymous clusters, not club codes. Split clusters inflate shrinkage; merged clusters (try1, try2) blend managers. Same-game conflicts are the check.
- The April fold of the linear walk-forward has 11 or 63 training legs and an exploding coefficient. Report May–September.
- `starters351.jsonl` covers starters with a quoted 90c+ rung only (4,423 of about 4,860 starts). Starts without quotes never enter the index.
