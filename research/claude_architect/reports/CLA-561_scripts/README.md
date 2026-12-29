# CLA-561 scripts and extracts

Cross-sport transfer of section "A. Modeling & Features" of
`research/discovery/external_models_gap_audit_2026-12-23.md`. Built 2026-12-28 in the Claude
Architect parallel runner, where `python3` is refused. Every program below is one line of
`jq`, run with absolute paths. `R=` stands for
`/workspace/master-betting/research/claude_architect/reports`. Write the full path when you
run a program, because shell variables are refused in the runner.
`cla561_feature_shadow.py` is an **unexecuted** port.

Holdout: inputs end Dec 24 (NCAAB), Dec 22 (NHL), 2026 week 15 (NFL), 2025 (MLB). No
game on or after Dec 27 was read.

## P1 half-life builds

Weights `0.5^(g/h)`, g = 0 for the most recent prior game, H = [1,2,3,5,10,20,40,100000(flat)].

NCAAB (`ew_ncaab.jsonl`, 39,128 rows):
```
jq -c -s 'map(select(.d < "2026-12-27" and .min != null)) | group_by(.p) | .[] | sort_by(.d) | . as $gs | range(0; length) as $i | $gs[$i] as $r | select($r.min > 0) | ($gs[0:$i] | map(select(.min > 0)) | reverse | .[0:40]) as $pr | select(($pr|length) >= 3) | [1,2,3,5,10,20,40,100000] as $H | {g:$r.g, p:$r.p, t:$r.t, d:$r.d, n:($pr|length), min:$r.min, pts:$r.pts, reb:$r.reb, st:$r.s, nall:$i, ss:(($gs[0:$i]|map(select(.s == true))|length)/$i), E:[ $H[] as $h | ($pr | to_entries | map(.value + {w: pow(0.5; (.key / $h))})) as $w | ($w|map(.w)|add) as $sw | ($w|map(.w * .min)|add) as $sm | {m:($sm / $sw), p:(($w|map(.w * .pts)|add) / $sm), r:(($w|map(.w * .reb)|add) / $sm)} ]}' R/CLA-540_scripts/ncaab_pg540.jsonl > R/CLA-561_scripts/ew_ncaab.jsonl
```

NFL (`ew_nfl.jsonl`, 28,522 rows; excludes 2026 week 16+):
```
jq -c -s 'map(select((.pos == "WR" or .pos == "TE" or .pos == "RB") and ((.s == 2026 and .w >= 16) | not))) | group_by(.pid) | .[] | sort_by(.s * 100 + .w) | . as $gs | range(0; length) as $i | $gs[$i] as $r | ($gs[0:$i] | reverse | .[0:48]) as $pr | select(($pr|length) >= 4) | [1,2,3,5,10,20,40,100000] as $H | {pid:$r.pid, pos:$r.pos, tm:$r.tm, g:$r.g, s:$r.s, d:($r.s * 100 + $r.w), n:($pr|length), tgt:$r.tgt, recy:$r.recy, car:$r.car, ry:$r.ry, rec:$r.rec, E:[ $H[] as $h | ($pr | to_entries | map(.value + {w: pow(0.5; (.key / $h))})) as $w | ($w|map(.w)|add) as $sw | ($w|map(.w * .tgt)|add) as $st | ($w|map(.w * .car)|add) as $sc | {t:($st / $sw), y:(if $st > 0 then (($w|map(.w * .recy)|add) / $st) else 0 end), c:($sc / $sw), q:(if $sc > 0 then (($w|map(.w * .ry)|add) / $sc) else 0 end)} ]}' R/CLA-066_scripts/pg.jsonl > R/CLA-561_scripts/ew_nfl.jsonl
```

MLB (`ew_mlb.jsonl`, 12,940 rows):
```
jq -c -s 'group_by(.pid) | .[] | sort_by(.d) | . as $gs | range(0; length) as $i | $gs[$i] as $r | ($gs[0:$i] | reverse | .[0:60]) as $pr | select(($pr|length) >= 3) | [1,2,3,5,10,20,40,100000] as $H | {pid:$r.pid, pk:$r.pk, d:$r.d, y:$r.y, n:($pr|length), pa:$r.pa, k:$r.k, pi:$r.pi, E:[ $H[] as $h | ($pr | to_entries | map(.value + {w: pow(0.5; (.key / $h))})) as $w | ($w|map(.w)|add) as $sw | ($w|map(.w * .pa)|add) as $sb | {b:($sb / $sw), k:(($w|map(.w * .k)|add) / $sb)} ]}' R/CLA-525_scripts/mlb_sp_games.jsonl > R/CLA-561_scripts/ew_mlb.jsonl
```

NHL (`ew_nhl.jsonl`, 19,161 rows):
```
jq -c -s 'map(select(.d < "2026-12-27" and ((.id|tostring)[4:6] == "02")) | . as $gm | .P[] | {id:$gm.id, d:$gm.d, p, pos, s, pts:(.g + .a)}) | group_by(.p) | .[] | sort_by(.d) | . as $gs | range(0; length) as $i | $gs[$i] as $r | ($gs[0:$i] | reverse | .[0:60]) as $pr | select(($pr|length) >= 3) | [1,2,3,5,10,20,40,100000] as $H | {id:$r.id, p:$r.p, pos:$r.pos, d:$r.d, n:($pr|length), s:$r.s, pts:$r.pts, E:[ $H[] as $h | ($pr | to_entries | map(.value + {w: pow(0.5; (.key / $h))})) as $w | ($w|map(.w)|add) as $sw | {s:(($w|map(.w * .s)|add) / $sw), q:(($w|map(.w * .pts)|add) / $sw)} ]}' R/CLA-068_scripts/games_sorted.jsonl > R/CLA-561_scripts/ew_nhl.jsonl
```

## P2 walk-forward selection (`hl_*.json`)

One program, with three `def` lines changed per sport. This is the NCAAB form:
```
jq -c -s 'def S: [["pts","p","m","pts"],["reb","r","m","reb"]]; def V: [["m","min"]]; def T0: 8; def z(f): (map(f)) as $a | (map(.n)) as $n | ($n|add) as $N | (($a|add)/$N) as $m | length as $D | ([range(0;$D) as $i | ($a[$i] - ($n[$i]*$m)) | . * .] | add) as $q | (($q * $D / ($D - 1)) | sqrt / $N) as $se | (if $se > 0 then ($m / $se) else 0 end) | . * 100 | round / 100; map(select(.n >= 5)) | group_by(.d) | map(. as $rs | {d:$rs[0].d, n:($rs|length), M:(S|map(. as $s | [range(0;8) as $i | [range(0;8) as $j | ($rs|map(((.E[$i][$s[1]] * .E[$j][$s[2]]) - .[$s[3]]) | . * .)|add)]])), v:(V|map(. as $s | [range(0;8) as $j | ($rs|map((.E[$j][$s[0]] - .[$s[1]]) | . * .)|add)]))}) | . as $D | (S|length) as $ns | (V|length) as $nv | reduce range(0; length) as $t ({C:null, cv:null, rec:[], picks:[]}; $D[$t] as $x | (if (.C != null and $t >= T0) then (.C as $C | .cv as $cv | ([range(0;8) as $h | ([range(0;$ns) as $s | $C[$s][$h][$h] / $C[$s][7][7]] | add)] | to_entries | min_by(.value) | .key) as $gh | ([range(0;$ns) as $s | ([range(0;8) as $i | range(0;8) as $j | {i:$i, j:$j, e:$C[$s][$i][$j]}] | min_by(.e))]) as $ps | ([range(0;$nv) as $s | ([range(0;8) as $j | {j:$j, e:$cv[$s][$j]}] | min_by(.e) | .j)]) as $vb | .rec += [{d:$x.d, n:$x.n, f:[range(0;$ns) as $s | $x.M[$s][7][7]], g:[range(0;$ns) as $s | $x.M[$s][$gh][$gh]], p:[range(0;$ns) as $s | $x.M[$s][$ps[$s].i][$ps[$s].j]], x:[range(0;$ns) as $s | $x.M[$s][6][1]], vf:[range(0;$nv) as $s | $x.v[$s][7]], vb:[range(0;$nv) as $s | $x.v[$s][$vb[$s]]], vx:[range(0;$nv) as $s | $x.v[$s][1]]}] | .picks += [{d:$x.d, gh:$gh, ps:($ps|map([.i,.j])), vb:$vb}]) else . end) | .C = (if .C == null then $x.M else [range(0;$ns) as $s | [range(0;8) as $i | [range(0;8) as $j | (.C[$s][$i][$j] + $x.M[$s][$i][$j])]]] end) | .cv = (if .cv == null then $x.v else [range(0;$nv) as $s | [range(0;8) as $j | (.cv[$s][$j] + $x.v[$s][$j])]] end)) | . as $o | $o.rec as $R | ($R|map(.n)|add) as $N | {N:$N, D:($R|length), first:$R[0].d, last_pick:$o.picks[-1], stats:[range(0;$ns) as $s | {stat:S[$s][0], flat:(($R|map(.f[$s])|add)/$N|sqrt), glob:(($R|map(.g[$s])|add)/$N|sqrt), per:(($R|map(.p[$s])|add)/$N|sqrt), fixed:(($R|map(.x[$s])|add)/$N|sqrt), z_per_flat:($R|z(.p[$s] - .f[$s])), z_per_glob:($R|z(.p[$s] - .g[$s])), z_fixed_flat:($R|z(.x[$s] - .f[$s]))}], vol:[range(0;$nv) as $s | {v:V[$s][0], flat:(($R|map(.vf[$s])|add)/$N|sqrt), best:(($R|map(.vb[$s])|add)/$N|sqrt), hl2:(($R|map(.vx[$s])|add)/$N|sqrt), z_best_flat:($R|z(.vb[$s] - .vf[$s])), z_hl2_flat:($R|z(.vx[$s] - .vf[$s]))}]}' R/CLA-561_scripts/ew_ncaab.jsonl > R/CLA-561_scripts/hl_ncaab.json
```

Per-sport changes:
- MLB: `def S: [["k","k","b","k"]]; def V: [["b","pa"]]; def T0: 30;` on `ew_mlb.jsonl`.
- NFL receiving: `def S: [["recy","y","t","recy"]]; def V: [["t","tgt"]]; def T0: 17;` and the first filter becomes `map(select(.n >= 5 and (.pos == "WR" or .pos == "TE")))`.
- NFL rushing: `def S: [["ry","q","c","ry"]]; def V: [["c","car"]]; def T0: 17;` with filter `.pos == "RB"`.
- NHL: a volume-only form (`def V: [["s","s"],["q","pts"]]`, no `S`), which also reports half-lives 10 (`vx`, index 4) and 40 (`v6`, index 6) and counts the picks.

Indices: `[i, j]` = [rate half-life index, volume half-life index] into H; `x` = fixed rule (rate 40, volume 2).

Check values: NCAAB pts flat/global/per 5.32468/5.32021/5.32066 (N 28,470, 34 dates);
MLB K 2.31975/2.31223/2.31113 (N 11,540); NFL rec 29.3143/28.7446/28.6832 (N 17,537);
NFL rush 31.3255/29.8334/29.7429 (N 7,339); NHL SOG flat 1.32896, best 1.32886.

## P3 NHL production comparison (`nhl_vs_prod.json`)

`cat ew_nhl.jsonl CLA-540_scripts/nhl_join.jsonl | jq -c -n 'reduce inputs …'`, joined on
`id|p`. The blend is `sm + w·(f − sm)` with `w = Σ(f−sm)(s−sm) / Σ(f−sm)²` over earlier dates,
and the first 8 dates are used for training only. Check values: N 10,339; production 1.30836,
flat 1.32400, blend 1.30870, h3 blend 1.30982.

## P4 NHL Kalshi points legs (`nhl_legs_hl.jsonl`, `nhl_legs_tilt.json`)

The legs file is `grep '"sp":"nhl"' R/CLA-264_scripts/panel_cls.jsonl > nhl_legs_raw.jsonl`. The join:
```
cat R/CLA-068_scripts/feat.jsonl R/CLA-561_scripts/ew_nhl.jsonl R/CLA-561_scripts/nhl_legs_raw.jsonl | jq -c -n 'def pge($k; $l): 1 - ([range(0; $k)] | map(. as $x | (($l|log) * $x) - $l - (([range(1; $x + 1)] | map(log) | add) // 0) | exp) | add); def cd($t; $nm): ($nm|split(" ")) as $p | ($p[0][0:1] + ($p[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]";"") | . as $n | ([$t] + (if $t == "LAK" then ["LA"] elif $t == "TBL" then ["TB"] elif $t == "NJD" then ["NJ"] elif $t == "SJS" then ["SJ"] else [] end)) | map(. + $n); reduce inputs as $r ({c:{}, e:{}, L:[]}; if ($r|has("qc")) then .L += [$r] elif ($r|has("E")) then .e[($r.p|tostring) + "|" + $r.d] = [$r.E[7].q, $r.E[4].q, $r.E[2].q, $r.n] elif ($r|has("nm")) then reduce cd($r.T; $r.nm)[] as $k (.; .c[$k] = ($r.p|tostring)) else . end) | . as $st | $st.L[] | (.l|split(":")|.[0]|split("-")) as $q | ($q[2]|gsub("[0-9]";"")) as $code | ($q[3]|tonumber) as $k | $st.c[$code] as $pid | ($st.e[($pid // "x") + "|" + .d]) as $e | select($e != null and $e[0] > 0) | {d, g, sd, y, mid, a, b, w, qc, k:$k, n:$e[3], lf:$e[0], l10:$e[1], l3:$e[2], pf:pge($k; $e[0]), p10:pge($k; $e[1]), p3:pge($k; ([$e[2], 0.01]|max))}' > R/CLA-561_scripts/nhl_legs_hl.jsonl
```
The tilt uses CLA-189's P4 one-parameter Newton fit on `logit(mid)`. It is refit before each
date, starting at date index 4, with date-clustered Brier differences. Side probabilities are
`p` for YES and `1 − p` for NO. Features: `frec = p3s − pfs`, `f10 = p10s − pfs`,
`fdis = pfs − mid`, `fdis10 = p10s − mid`. Check values: 2,126 legs; Brier mid 0.135084, flat
0.139938, h10 0.140359, h3 0.144734.

## P5 NCAAB anchor (`anchor_ncaab*.json*`)

Build: `cat CLA-061_scripts/feat.jsonl CLA-540_scripts/ncaab_pg540.jsonl ew_ncaab.jsonl | jq -c -n 'reduce inputs …'`.
It dispatches on `ou` (lines), `E` (projections, n ≥ 5) and `fga` (box rows, which give team
points `TP[g|t]` and the teams in each game). The favourite is the team whose points minus the
opponent's equal `fm`. `T = ou/2 ± sp/2`. `S = Σ E[4].p·E[2].m`, `M = Σ E[2].m`, and
`Sh = S·200/max(M, 100)`. The output is one JSON array of team-games, each with a `P` list of
`{pts, pr, pf}`.

Player walk-forward: `pred = pr · r^β`, β ∈ {0, .25, .5, .75, 1, 1.25}, chosen by summed SSE
on earlier dates, with the first 8 dates as training. `r = T/Sh` gives `anchor_ncaab_wf.json`.
`r2 = T / (team's prior mean actual points, ≥ 3 earlier lined games)` gives
`anchor_ncaab_wf_r2.json`. Check values: realised roster 5.24787 → 5.18213 (N 24,723);
leak-free 5.18140 → 5.13872 (N 15,510), with β 0.75 on 20 of 22 folds.

Terciles (`anchor_ncaab_terciles.json`): players with `pr ≥ 12`, sorted by `T/Sh`, split into
three equal groups.

## P6 NFL anchor (`nfl_anchor_rows.jsonl`, `nfl_anchor_wf.jsonl`, `nfl_rb_spread_wf.json`)

The join uses `CLA-081_scripts/feat.jsonl` (`f.fav` = the team's points favoured by,
`f.tot`) on `g|pid`. `Ti = tot/2 + fav/2`; `pr_rec = E[4].y·E[3].t`; `pr_ry = E[3].q·E[2].c`.
Walk-forward β grid {−0.5, 0, .25, .5, .75, 1, 1.5} on `(Ti/22.5)^β`, starting at week index 17.
The RB spread arm is `pr_ry·max(1 + γ·fav/10, 0.3)` with γ ∈ {0, .1, .2, .3, .5, .8}.

## P7 NHL anchor (`nhl_anchor_wf.json`)

`nhl_ou.jsonl` (game total) is joined to `games_sorted` (id → date and teams) and to
`nhl_join` (production `sm`). The prediction is `sm·(ou/6)^β`. Only 8 dates match, so this
arm is under-powered.

## P8 NCAAB starter bands (`starter_bands_ncaab.json`)

Bands by `ss` (prior starter share): bench < 0.2, swing < 0.8, starter otherwise. For each
band the program reports minutes RMSE against `E[2].m`, and floor misses among rows with
`pr = E[4].p·E[2].m ≥ 10`.

## Traps

- `cd dir && … > file` is refused; use absolute paths with no `cd`.
- NCAAB tracker legs (`panel_cls`) are only GAME/SPREAD/TOTAL, so no player-leg test is possible.
- The NHL box extract has no TOI, so per-game counts cannot be split into volume and rate here.
- Kalshi NHL player codes include a jersey number; strip the digits before joining.
