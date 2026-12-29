# CLA-135 helper files

Read-only against repo data. Everything here was written by single-line `jq` programs; Python and DuckDB were refused in the runner. No database was opened. Run from the repo root. `D` below stands for `research/claude_architect/reports/CLA-135_scripts` and must be typed in full where shell variables are refused.

No box count was read. The real sources (`ngs_rushing.csv.gz`, `ftn_charting_*.csv`, `pbp_participation_2025.csv`) are in `/workspace/nfl_cos050_051/raw`, outside the runner's readable directory. These files test a readable stand-in.

## Files

| File | Rows | Content |
|---|---:|---|
| `tgw.jsonl` | 7,428 | As-of windows per team-game. `src: "off"` rows: `g`, `s`, `tm`, `n` (games in window, 4–8), `rr8`, `pe8`, `oypc8`. `src: "def"` rows: `tm` is the defending team; `d_rr8`, `d_pe8`, `d_ypc8` |
| `legs135.jsonl` | 1 + 31,486 | Row 1 (`kind: "z"`): z-score constants from 2020–2021 windows. Then one row per rushing leg: `s`, `w`, `g`, `pid`, `nm`, `tm`, `opp`, `x` (actual yards), `vol4`, `md8`, `fav`, the six window features, `oi`, `di`, `bi`, `k` (rung), `c` (class), `y` (leg outcome), `q` (baseline leg probability) |
| `wf_rb.jsonl` | 54 | Third test per class and feature: `N`, `weeks`, `hit`, `exp_raw`, `br_raw`, `br_ctrl`, `br_feat`, `dB`, `se`, `terc` (n, hit, baseline expected, control expected per third), `bys` (per test season: n, high-minus-low residual gap, Brier change) |
| `wf_tt.jsonl` | 20 | Same for tail totals and alt spreads, families `TC`, `TF`, `SF`, `SD`, features `grr`, `goi`, `gdi`, `gdy`, `gbi` |
| `wf_slope.jsonl` | 56 | Slope test without a control: `b_all`, `se_b`, `z_b` (all seasons, cluster sandwich), `dB`, `se`, `folds` ([season, n, fitted slope, Brier change]). Includes the spread row `favz` |
| `wf_slope_favctl.jsonl` | 56 | Slope test with the spread in control and feature models: adds `b_fav`, `br_ctrl` |
| `espn_form.jsonl` | 80 | Per 2026 game: `id`, `wk`, `rows` of `{t, n, sg}` (team, designed rushes, shotgun-tagged rushes) |
| `cla135_box8_shadow_prototype.py` | — | Prototype for the real feature. Never executed |

## Definitions

- Window: the team's previous 8 games by `season*100 + week` (minimum 4), regular season and playoffs, crossing seasons.
- `rr8` = non-QB carries ÷ (non-QB carries + attempts + sacks). `pe8` = pass yards ÷ (attempts + sacks). `oypc8` = non-QB rush yards ÷ non-QB carries. `d_*` = the same allowed by the defence.
- `oi = z(rr8) − z(pe8)`, `di = z(d_pe8) − z(d_ypc8)`, `bi = oi + di`.
- Classes from the CLA-081 M2 rung probability `p` (rungs 25, 40, 50, 60, 75, 100, 125): `F87` p ≥ 0.87; `F75` 0.75 ≤ p < 0.87; `C90` p ≤ 0.10 scored as the NO leg; `C97` p ≤ 0.03; `B100` rung 100; `M50` rung 50.
- Slope-test sets: `FL75` = F87 ∪ F75; suffix `S` = `vol4 >= 14`.
- Cluster for every standard error: season-week.

## P1. Team windows

```
jq -s -c 'def nz: if . == null then 0 else . end; (map(select(.st == "REG" or .st == "POST")) | group_by(.g + "|" + .tm) | map({g: .[0].g, s: .[0].s, w: .[0].w, t: (.[0].s * 100 + .[0].w), tm: .[0].tm, opp: .[0].opp, rc: (map(select(.pos != "QB") | .car | nz) | add), ryd: (map(select(.pos != "QB") | .ry | nz) | add), att: (map(.att | nz) | add), sk: (map(.sk | nz) | add), py: (map(.py | nz) | add)})) as $TG | def win($rows; $key): ($rows | group_by(.[$key]) | map(sort_by(.t) | . as $a | range(0; length) as $i | ($a[([0, $i - 8] | max):$i]) as $w | select(($w | length) >= 4) | {g: $a[$i].g, s: $a[$i].s, team: $a[$i][$key], n: ($w | length), rc: ($w | map(.rc) | add), ryd: ($w | map(.ryd) | add), att: ($w | map(.att) | add), sk: ($w | map(.sk) | add), py: ($w | map(.py) | add)})); (win($TG; "tm")[] | {src: "off", g, s, tm: .team, n, rr8: (.rc / (.rc + .att + .sk)), pe8: (.py / (.att + .sk)), oypc8: (.ryd / .rc)}), (win($TG; "opp")[] | {src: "def", g, s, tm: .team, n, d_rr8: (.rc / (.rc + .att + .sk)), d_pe8: (.py / (.att + .sk)), d_ypc8: (.ryd / .rc)})' research/claude_architect/reports/CLA-066_scripts/pg.jsonl > D/tgw.jsonl
```

## P2. Legs

`jq -s` over `D/tgw.jsonl` and `CLA-081_scripts/preds.jsonl`. Computes the four z constants from `s < 2022` windows, builds lookups keyed `g|tm`, keeps `kind == "p" and mk == "ry" and stub == 0`, joins offence on `g|tm` and defence on `g|opp`, then emits one row per class the rung falls in (rule list above), using `p2[i]` as the baseline.

## P3. Third test (`wf_rb.jsonl`)

```
jq -s -c 'def sig: 1 / (1 + ((0 - .) | exp)); def clamp: if . < 0.002 then 0.002 elif . > 0.998 then 0.998 else . end; def lgt: (. / (1 - .)) | log; def fit($rows; $a0; $lam): reduce range(0; 8) as $i ($a0; . as $a | ($rows | reduce .[] as $r ([0, 0]; (($r.l + $a) | sig) as $q | [.[0] + $r.y - $q, .[1] + $q * (1 - $q)])) as $S | $a + (($S[0] - $lam * ($a - $a0)) / ($S[1] + $lam))); map(select(.kind != "z")) as $all | ("F87", "F75", "C90", "C97", "B100", "M50") as $c | ("rr8", "pe8", "oypc8", "d_rr8", "d_pe8", "d_ypc8", "oi", "di", "bi") as $f | ($all | map(select(.c == $c and .[$f] != null) | {s, wk: (.s * 100 + .w), y, q, l: (.q | clamp | lgt), x: .[$f]})) as $R | [(2023, 2024, 2025, 2026) as $S | ($R | map(select(.s < $S))) as $tr | ($R | map(select(.s == $S))) as $te | select(($tr | length) > 60 and ($te | length) > 0) | ($tr | map(.x) | sort) as $xs | $xs[(($xs | length) / 3 | floor)] as $lo | $xs[(($xs | length) * 2 / 3 | floor)] as $hi | fit($tr; 0; 0) as $a0 | [range(0; 3) as $j | fit(($tr | map(select((if .x < $lo then 0 elif .x < $hi then 1 else 2 end) == $j))); $a0; 10)] as $aj | $te[] | (if .x < $lo then 0 elif .x < $hi then 1 else 2 end) as $j | ((.l + $a0) | sig) as $pc | ((.l + $aj[$j]) | sig) as $pf | {s, wk, j: $j, y, q, pc: $pc, pf: $pf, d: ((($pf - .y) * ($pf - .y)) - (($pc - .y) * ($pc - .y)))}] as $P | select(($P | length) > 0) | ($P | length) as $N | (($P | map(.d) | add) / $N) as $m | ($P | group_by(.wk) | map({n: length, sd: (map(.d) | add)})) as $cl | ($cl | length) as $C | {c: $c, f: $f, N: $N, weeks: $C, hit: (($P | map(.y) | add) / $N), exp_raw: (($P | map(.q) | add) / $N), br_raw: (($P | map((.q - .y) * (.q - .y)) | add) / $N), br_ctrl: (($P | map((.pc - .y) * (.pc - .y)) | add) / $N), br_feat: (($P | map((.pf - .y) * (.pf - .y)) | add) / $N), dB: $m, se: ((($C / ($C - 1)) * ($cl | map((.sd - .n * $m) * (.sd - .n * $m)) | add) | sqrt) / $N), terc: [range(0; 3) as $j | ($P | map(select(.j == $j))) as $t | {j: $j, n: ($t | length), hit: (($t | map(.y) | add) / ($t | length)), exq: (($t | map(.q) | add) / ($t | length)), exc: (($t | map(.pc) | add) / ($t | length))}], bys: [($P | group_by(.s)[] | . as $g | ($g | map(select(.j == 0))) as $l | ($g | map(select(.j == 2))) as $h | {s: $g[0].s, n: ($g | length), gap: (if ($l | length) == 0 or ($h | length) == 0 then null else ((($h | map(.y - .q) | add) / ($h | length)) - (($l | map(.y - .q) | add) / ($l | length))) end), dB: (($g | map(.d) | add) / ($g | length))})]}' D/legs135.jsonl > D/wf_rb.jsonl
```

The tail-leg version (`wf_tt.jsonl`) is the same program over `D/tgw.jsonl` plus `CLA-105_scripts/nfl_legs105.jsonl`: game features are the mean of the two teams' values (`grr`, `goi`, `gdi`, `gdy`; `gbi = goi + gdi`), family is the first two characters of the class code, baseline is `p1`, cluster is the first seven characters of the game id, folds are 2022–2026 with training from 2021.

## P4. Slope tests

`wf_slope.jsonl`: baseline logit + offset + slope × feature, two-parameter Newton with ridge 1 on the slope, against offset only. `wf_slope_favctl.jsonl`: adds `fav / 6` (null treated as 0) to both models; three-parameter Newton by Gauss-Jordan (the `solve` function from the CLA-108 README). Slope standard error: `sqrt(C/(C-1) * sum_c (r . s_c)^2)` with `r` the slope row of the inverse Hessian and `s_c` the cluster score sum.

## P5. Formation

```
cat data/raw/grading/espn_nfl_*.json | jq -c '{id: .header.id, wk: .header.week, rows: [.drives.previous[]? | .team.abbreviation as $t | .plays[]? | select(.type.text == "Rush" or .type.text == "Rushing Touchdown") | select(.text != null and ((.text | test("kneel|scramble|Aborted|FUMBLES \\(Aborted")) | not)) | {t: $t, sg: (if (.text | test("Shotgun")) then 1 else 0 end)}] | group_by(.t) | map({t: .[0].t, n: length, sg: (map(.sg) | add)})}' > D/espn_form.jsonl
```

ESPN codes `WSH` and `LAR` map to `WAS` and `LA`.

## Golden values

- `tgw.jsonl`: 3,714 `off` rows, 3,714 `def` rows; `rr8` mean 0.3875 (range 0.245–0.552).
- z constants: `rr8` 0.37735 ± 0.05504; `pe8` 6.80951 ± 0.77907; `d_pe8` 6.78529 ± 0.73778; `d_ypc8` 4.34741 ± 0.51304 (980 windows each).
- Class counts: F87 1,411; F75 1,857; C90 12,189; C97 5,665; B100 5,182; M50 5,182.
- F87 `bi` third test: N 1,092, thirds 321 / 360 / 411, hits 0.925 / 0.919 / 0.898, Brier change +0.000075.
- FL75 `bi` slope after spread control: −0.101, z −3.02; Brier change −0.000427, z −1.27.
- FL75 spread slope: +0.242, z 4.29; Brier change −0.001060, z −3.10.
- Formation: 3,962 rushes, 63.3% without the shotgun tag; team correlation with `rr8` 0.286, with `pe8` 0.355.

## Known gaps

- The stand-in is not validated against any box count (report §4.3).
- No market price in the rushing panel.
- `fav` is the closing spread from CLA-081; it is null for no rows in the floor classes.
- The prototype has never run; see its header.
