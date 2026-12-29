# CLA-378 scripts — leg-selection rules for topic A (Modeling & Features)

Built 2026-12-27, 8:39–9:10 PM PT, in the Claude Architect parallel runner (worker 4).
`python3` was refused in this session, so every pass is a single-line `jq` program run from
the repository root. `S=` stands for `/workspace/master-betting/research/claude_architect/reports`;
write the full path when running (shell variables are refused in the runner).

No database, `-wal`/`-shm` file or protected app was opened. No result for a game on
Dec 27, 2026 or later was read: every input below stops at Dec 25 (legs) or Dec 22 (NHL).

## Inputs (all built by earlier briefs, read only)

| File | Rows | Built by | Used for |
|---|---|---|---|
| `S/CLA-189_scripts/legs_feat.jsonl` | 13,215 | CLA-189 | Kalshi NBA tracker legs Dec 3–25 with mid, width, per-stat/global/flat projections, last-10 share |
| `S/CLA-189_scripts/ew_rows.jsonl` | 6,123 | CLA-189 | as-of minutes at half-life 2 (`E[1].m`), 3 (`E[2].m`) and flat (`E[7].m`), prior games only |
| `S/CLA-189_scripts/ladders.jsonl` | 4,790 | CLA-189 | NBA rung ladders with YES-probability mid `q`, width `w`, result `ev` |

## Output

| File | Rows | Fields |
|---|---|---|
| `legs_j.jsonl` | 5,810 | `legs_feat` rows with width < 0.055 and 0.85 ≤ mid ≤ 0.985, plus `m2 m3 mf np` (as-of minutes), `mtr = s·(m2 − mf)`, `qd = qp − mid`, `cz = s·(pp − thr + 0.5)/sd` |

Check values: 5,810 legs, 4,701 with minutes features, 17 slate dates (Dec 3–25), 1,733 YES;
hit 91.27% against mean mid 90.56%. Stats: assists 1,272, points 1,381, rebounds 1,661, threes 1,496.

## Programs

### Q1 join (`legs_j.jsonl`)

```
cat S/CLA-189_scripts/ew_rows.jsonl S/CLA-189_scripts/legs_feat.jsonl | jq -c -n 'reduce inputs as $r ({e:{}, L:[]}; if ($r|has("E")) then .e[($r.g + "|" + $r.k)] = {m2:$r.E[1].m, m3:$r.E[2].m, mf:$r.E[7].m, np:$r.n} else .L += [$r] end) | .e as $e | .L[] | select(.ask != null and .bid != null and .w < 0.055 and .mid >= 0.85 and .mid <= 0.985) | . + ($e[.k] // {}) | . + {mtr:(if .m2 != null then (.s * (.m2 - .mf)) else null end), qd:(if .qp != null then (.qp - .mid) else null end), cz:(if (.pp != null and .sd != null and .sd > 0) then (.s * (.pp - .thr + 0.5) / .sd) else null end)}' > S/CLA-378_scripts/legs_j.jsonl
```

### Q2 within-cell median split (tie-breaker test, no fitted parameters)

Cell = slate date × side × mid band (0.85–0.90, 0.90–0.95, 0.95–0.985), at least 4 legs with
the feature. Legs above the cell median are "top", below are "bottom", ties at the median
dropped. `diff` = mean(hit − mid | top) − mean(hit − mid | bottom), in percentage points, with a
slate-date cluster SE. Halves: h1 = Dec 3–14, h2 = Dec 15–25.

```
jq -s -c 'def band: if .mid < 0.90 then 0 elif .mid < 0.95 then 1 else 2 end; def lab($f): group_by([.d, .side, band]) | map(map(select(.[$f] != null)) | select(length >= 4) | (map(.[$f])|sort) as $v | ($v|length) as $n | (if ($n % 2) == 1 then $v[($n-1)/2] else (($v[$n/2 - 1] + $v[$n/2]) / 2) end) as $md | map(if .[$f] > $md then . + {t:1} elif .[$f] < $md then . + {t:0} else empty end)) | add // []; def con($R): ($R|map(select(.t==1))) as $T | ($R|map(select(.t==0))) as $B | ($T|length) as $nt | ($B|length) as $nb | if ($nt < 2 or $nb < 2) then {nt:$nt, nb:$nb} else ($R | map(. + {u:(if .t==1 then ((.hit - .mid)/$nt) else ((0 - (.hit - .mid))/$nb) end)})) as $U | ($U|map(.u)|add) as $D | ($U|group_by(.d)|map(map(.u)|add)) as $ud | ($ud|length) as $k | {nt:$nt, nb:$nb, top:((($T|map(.hit - .mid)|add)/$nt*1000|round)/10), bot:((($B|map(.hit - .mid)|add)/$nb*1000|round)/10), diff:(($D*1000|round)/10), se:((((($ud|map((. - ($D/$k)) | . * .)|add) * $k / ($k - 1)) | sqrt)*1000|round)/10)} end; ["fps","qd","cz","mtr","ftl"][] as $f | lab($f) as $L | {f:$f, all:con($L), h1:con($L|map(select(.d < "2026-12-15"))), h2:con($L|map(select(.d >= "2026-12-15"))), yes:con($L|map(select(.side=="yes"))), no:con($L|map(select(.side=="no")))}' S/CLA-378_scripts/legs_j.jsonl
```

Check values (`diff ± se`, pp): fps −0.5 ± 0.9 (h1 +0.6, h2 −1.7); qd −0.0 ± 1.3 (h1 +2.4, h2
−2.9); cz −0.6 ± 1.1 (h1 +1.3, h2 −2.9); mtr +1.0 ± 1.0 (h1 +1.4, h2 +0.6); ftl +1.3 ± 1.0
(h1 +2.5, h2 −0.0). Top/bottom n = 2,322 each for fps/qd/cz.

### Q3 ladder rung calibration by YES-probability band

```
jq -c -s '[.[] | .d as $d | .se as $s | .r[] | select(.w < 0.055) | . + {d:$d, sr:$s}] as $R | def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.ev - .q)|add/$n) as $m | ($X|group_by(.d)|map({c:length, s:(map(.ev - .q)|add)})) as $g | ($g|length) as $k | {n:$n, q:(($X|map(.q)|add/$n*1000|round)/10), hit:(($X|map(.ev)|add/$n*1000|round)/10), diff:(($m*1000|round)/10), se:(((((($g|map((.s - .c*$m)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10)} end; [[0,0.05],[0.05,0.12],[0.12,0.2],[0.8,0.88],[0.88,0.95],[0.95,1.01]][] as $b | ($R|map(select(.q >= $b[0] and .q < $b[1]))) as $X | {b:$b, all:cl($X), h1:cl($X|map(select(.d < "2026-12-15"))), h2:cl($X|map(select(.d >= "2026-12-15"))), by:($X|group_by(.sr)|map({s:.[0].sr} + cl(.)))}' S/CLA-189_scripts/ladders.jsonl
```

Check values (q → hit, n): 0–5c 3.6 → 3.5 (662); 5–12c 8.4 → 8.1 (2,339; h1 +1.2, h2 −1.6);
12–20c 15.7 → 16.1 (2,436); 80–88c 83.9 → 84.2 (1,489); 88–95c 90.8 → 91.4 (1,183); 95c+ 96.1 → 94.7 (94).

### Q4 candidate vetoes by half

Rules: `yes_mtr_lt_m3` (YES, 2-game minutes 3+ below flat), `no_mtr_gt_3`, `yes_qd_le_m10`
(per-stat model 10+ pp under the mid on a YES), `no_qd_le_m10`, `yes_l10_le_7`, `yes_l10_eq_1`,
plus the YES and NO baselines. Output: n, mean mid, hit, hit − mid and its date-cluster SE.

```
jq -s -c 'def cl($X): ($X|length) as $n | if $n < 2 then {n:$n} else ($X|map(.hit - .mid)|add/$n) as $m | ($X|group_by(.d)|map({c:length, s:(map(.hit - .mid)|add)})) as $g | ($g|length) as $k | {n:$n, mid:(($X|map(.mid)|add/$n*1000|round)/10), hit:(($X|map(.hit)|add/$n*1000|round)/10), diff:(($m*1000|round)/10), se:(if $k < 2 then null else (((((($g|map((.s - .c*$m)|.*.)|add) * $k/($k-1)) | sqrt)/$n*1000) | round)/10) end)} end; def rule($r): if $r == "yes_mtr_lt_m3" then (.side=="yes" and .mtr != null and .mtr < -3) elif $r == "no_mtr_gt_3" then (.side=="no" and .mtr != null and .mtr > 3) elif $r == "yes_qd_le_m10" then (.side=="yes" and .qd != null and .qd <= -0.10) elif $r == "no_qd_le_m10" then (.side=="no" and .qd != null and .qd <= -0.10) elif $r == "yes_l10_le_7" then (.side=="yes" and .l10 != null and .l10 <= 0.7) elif $r == "yes_l10_eq_1" then (.side=="yes" and .l10 == 1) elif $r == "yes_all" then (.side=="yes") else (.side=="no") end; . as $A | ["yes_mtr_lt_m3","no_mtr_gt_3","yes_qd_le_m10","no_qd_le_m10","yes_l10_le_7","yes_l10_eq_1","yes_all","no_all"][] as $r | ($A|map(select(rule($r)))) as $X | {r:$r, all:cl($X), h1:cl($X|map(select(.d < "2026-12-15"))), h2:cl($X|map(select(.d >= "2026-12-15")))}' S/CLA-378_scripts/legs_j.jsonl
```

Check values (hit − mid, pp): yes_mtr_lt_m3 −3.5 ± 5.4 (n 35; h1 +5.9, h2 −12.3);
no_mtr_gt_3 +3.4 ± 1.8 (n 88); yes_qd_le_m10 +1.2 ± 3.0 (n 153; h1 −2.5, h2 +8.7);
no_qd_le_m10 −2.3 ± 2.0 (n 298; h1 −2.3, h2 −2.2); yes_l10_le_7 +0.9 ± 3.2 (n 91);
yes_l10_eq_1 +1.0 ± 1.1 (n 393); YES baseline +1.1 ± 0.8 (n 1,733); NO baseline +0.5 ± 0.5 (n 4,077).

### Q5 worked ladder arithmetic

Posted rung M maps to fair F (CLA-369 RFQ rung map: 100→140, 250→400, 500→1,000, 1,000→3,000).
Leg mid = ask − 0.009 (CLA-280: ask runs ~0.9 pp over the hit rate at mid ≥ 0.85).

```
jq -n -c '[[100,140],[250,400],[500,1000],[1000,3000]][] as $r | [0.88,0.92,0.95,0.97][] as $a | ($a - 0.009) as $p | ((($r[1]|log) / (0 - ($a|log))) | ceil) as $n | (pow($p; $n)) as $w | {M:$r[0], F:$r[1], ask:$a, n:$n, misses:(($n*(1-$p))*100|round/100), pwin_pct:(($w*10000|round)/100), ev_per_250:((2.5*($w*$r[0] - 1))*100|round/100)}'
jq -n -c '{d16:([0.90,0.95,0.965,0.98] | map({p:., all16:((pow(.;16))*1000|round/1000), ge15:(((pow(.;16)) + 16*pow(.;15)*(1-.))*1000|round/1000)})), prot93:((0.865/0.921)*1000|round/1000), prot93x10:((pow(0.865/0.921;10))*1000|round/1000)}'
```

## Traps met

- `legs_feat.jsonl` has rows with `qp = null` (no per-stat projection); guard before subtracting.
- A jq filter stored as a value in an array of objects (`{r:…, f:(.side == …)}`) is evaluated at
  construction against the whole array; dispatch on a rule name inside a `def` instead.
- `grep` with a `^#` pattern and `;`-chained commands were refused, as in earlier briefs.
