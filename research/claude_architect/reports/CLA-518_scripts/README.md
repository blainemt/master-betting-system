# CLA-518 scripts — cross-sport transfer of opponent free-throw drawing and CTG usage

Run every command from `/workspace/master-betting`. Each body is a single-line jq program; paste it inline, because `jq -f` is refused in the parallel runner. python3 was refused this session. Outcomes are used through 2026-12-26 PT only: ESPN timestamps are filtered with `d < "2026-12-27T08"` and slate dates with `< "2026-12-27"`.

## Extracts

**E1 NFL team penalty stats** → `nfl_g518.jsonl` (89 games; the filter is applied at use)
```
cat data/raw/grading/espn_nfl_*.json | jq -c '{gid: .header.id, d: .header.competitions[0].date, wk: .header.week, tm: [.header.competitions[0].competitors[] | {ab: .team.abbreviation, ha: .homeAway, s: (.score|tonumber? // null)}], st: [.boxscore.teams[] | {ab: .team.abbreviation, s: (reduce .statistics[] as $x ({}; . + {($x.name): $x.displayValue}))}]} | {gid, d, wk, tm, st: [.st[] | {ab, fdp: (.s.firstDownsPenalty|tonumber? // null), fd: (.s.firstDowns|tonumber? // null), pen: (.s.totalPenaltiesYards // "" | split("-") | map(tonumber? // null)), yds: (.s.totalYards|tonumber? // null), rza: (.s.redZoneAttempts // "")}]}' > research/claude_architect/reports/CLA-518_scripts/nfl_g518.jsonl
```

**E2 NFL as-of team-games** → `nfl_tg518.json`
```
jq -s -c 'map(select(.d < "2026-12-27T08")) | [.[] | . as $g | .st as $s | ($s|length) as $n | range(0;$n) as $i | {d: $g.d, tm: $s[$i].ab, op: $s[1-$i].ab, pc: $s[$i].pen[0], py: $s[$i].pen[1], fdc: $s[1-$i].fdp, fdd: $s[$i].fdp, pd: $s[1-$i].pen[0]}] | sort_by(.d) | group_by(.tm) | map(. as $t | [range(0; length) as $k | $t[$k] + {k: $k, pr_pc: (if $k > 0 then ($t[0:$k]|map(.pc)|add/length) else null end), pr_fdc: (if $k > 0 then ($t[0:$k]|map(.fdc)|add/length) else null end), pr_pd: (if $k > 0 then ($t[0:$k]|map(.pd)|add/length) else null end), npr: $k}]) | flatten' research/claude_architect/reports/CLA-518_scripts/nfl_g518.jsonl > research/claude_architect/reports/CLA-518_scripts/nfl_tg518.json
```

**E3 NCAAF team penalties** → `cfb_g518.jsonl` (314 games; team key = ESPN team id)
```
cat data/raw/cfb/summary/*[0-9].json | jq -c '{gid: .header.id, d: .header.competitions[0].date, st: [.boxscore.teams[]? | {ab: (.team.id), s: (reduce .statistics[] as $x ({}; . + {($x.name): $x.displayValue}))} | {ab, pen: (.s.totalPenaltiesYards // "" | split("-") | map(tonumber? // null)), fd: (.s.firstDowns|tonumber? // null)}]} | select((.st|length) == 2)' > research/claude_architect/reports/CLA-518_scripts/cfb_g518.jsonl
```

## Passes

`corr` helper used in P1–P3:
`def corr(xs; ys): (xs|length) as $n | (xs|add/$n) as $mx | (ys|add/$n) as $my | ([range(0;$n)] | map((xs[.]-$mx)*(ys[.]-$my)) | add) / (((xs|map((.-$mx)*(.-$mx))|add)|sqrt) * ((ys|map((.-$my)*(.-$my))|add)|sqrt));`

**P1 NFL persistence** (input `nfl_tg518.json`): `<corr> map(select(.npr >= 2)) as $r | {n: ($r|length), teams: ($r|map(.tm)|unique|length), corr_pc_asof: corr($r|map(.pr_pc); $r|map(.pc)), corr_fdc_asof: corr($r|map(.pr_fdc); $r|map(.fdc)), corr_pd_asof: corr($r|map(.pr_pd); $r|map(.pd)), mean_fdc: ($r|map(.fdc)|add/length), mean_pc: ($r|map(.pc)|add/length), max_npr: ($r|map(.npr)|max)}`
→ n 98, r −0.146 / −0.037 / −0.092

**P2 NCAAF persistence** (`jq -s` on `cfb_g518.jsonl`): `<corr> map(select(.d < "2026-12-27T08")) | [.[] | . as $g | range(0;2) as $i | {d: $g.d, tm: $g.st[$i].ab, pc: $g.st[$i].pen[0], py: $g.st[$i].pen[1], pd: $g.st[1-$i].pen[0], pdy: $g.st[1-$i].pen[1]} | select(.pc != null and .pd != null)] | sort_by(.d) | group_by(.tm) | map(. as $t | [range(1; length) as $k | $t[$k] + {npr: $k, pr_pc: ($t[0:$k]|map(.pc)|add/length), pr_py: ($t[0:$k]|map(.py)|add/length), pr_pd: ($t[0:$k]|map(.pd)|add/length)}]) | flatten | . as $r | {n: length, teams: (map(.tm)|unique|length), corr_pc: corr($r|map(.pr_pc); $r|map(.pc)), corr_py: corr($r|map(.pr_py); $r|map(.py)), corr_pd: corr($r|map(.pr_pd); $r|map(.pd)), n2: ($r|map(select(.npr>=2))|length), corr_pc_n2: (($r|map(select(.npr>=2))) as $q | corr($q|map(.pr_pc); $q|map(.pc))), mean_pc: (map(.pc)|add/length)}`
→ n 485, r 0.199 / 0.217 / 0.009; ≥ 2 priors: 0.219 (n 347). The SD pass gives 2.77 (mean 5.90, n 628 team-games).

**P3 NHL game persistence** (`jq -s` on `CLA-340_scripts/g340.jsonl`): `<corr> map(select(.gr == 1 and .d >= "2026-10-15" and .d < "2026-12-27")) as $g | {n: ($g|length), c_pen: corr($g|map(.f.xpen); $g|map(.R.pen)), c_ppg: corr($g|map(.f.xppg); $g|map(.R.ppg)), c_ppg_tot: corr($g|map(.R.ppg); $g|map(.tot)), c_xppg_tot: corr($g|map(.f.xppg); $g|map(.tot))}`
→ n 504, r 0.160 / 0.103 / 0.433 / 0.022

**P4 NHL star floors** → `res_nhl_star_floor.json` (`jq -s` on `CLA-340_scripts/elig340.jsonl`): `map(select(.d < "2026-12-27" and .r >= 0.85 and .d >= "2026-10-20")) | . as $A | ($A|map(select(.d < "2026-11-20"))|map(.orel)|sort) as $o | ($o[(($o|length)/3|floor)]) as $c1 | ($o[(($o|length)*2/3|floor)]) as $c2 | ($A|map(.a)|sort|.[((length)/2|floor)]) as $am | {cuts: [$c1, $c2, $am], n: ($A|length), cells: ($A | map(. + {ob: (if .orel < $c1 then "lo" elif .orel < $c2 then "mid" else "hi" end), ub: (if .a >= $am then "ppHI" else "ppLO" end), half: (if .d < "2026-11-25" then "H1" else "H2" end), hit: (if .pts >= 1 then 1 else 0 end), bp: (1 - ((0 - .r)|exp))}) | group_by([.ub, .ob, .half]) | map({k: [.[0].ub, .[0].ob, .[0].half], n: length, hit: (map(.hit)|add/length*1000|round/10), base: (map(.bp)|add/length*1000|round/10), se: ((map(.hit)|add/length) as $p | ($p*(1-$p)/length)|sqrt*1000|round/10)}))}`

**P5 NHL 2+ point tail** → `res_nhl_tail2.json`: same input; `r >= 0.6`, fixed cuts 0.97972 / 1.04812 from P4, `ub` split at `a >= 0.25`, base `1 - e^-r - r e^-r`, cells by `[ub, ob]` with `ppp` mean.

**P6 NCAAB floors** → `res_ncaab_dep_x_opf.json` (`jq -s` on `CLA-344_scripts/pl344.jsonl`): `map(select(.pm >= 10 and .n >= 5 and .mm >= 20)) | map(. + {k: ((.pm*0.6)|floor), dep: (.fm/.pm), half: (if .dayn < 20797 then "H1" else "H2" end)} | . + {hit: (if .pts >= .k then 1 else 0 end)}) | ...` with terciles on `dep` and `opf` (full-sample cuts: dep 0.2174 / 0.3108, opf −0.00757 / 0.01023), cells by `[db, ob]` dropping the middle terciles. The cuts use the full sample, which is a mild look-ahead on the bands only. The DiD contrast does not depend on it.

**P7 NCAAB tail** → `res_ncaab_tail.json`: same rows; tail = `pts >= ceil(1.5*pm)`.

**P8 NBA placed cells** → `res_nba_placed_dep_x_opp.json` (`jq -s` on `CLA-438_scripts/nba_legs438.jsonl`): `map(select(.prop == true and .s == "yes" and .a != null and .a >= 0.85 and .gd < "2026-12-27" and .ftapg != null and .ptspg != null and .ptspg > 0 and .o_cfa != null)) | unique_by([.m, .s]) | ...` with `o_cfa` terciles (−1.03498 / 0.74138) and a dependence median of 0.22330, cells by `[PTS|OTHER, db, ob]`.

**P9 NBA drill** → `res_nba_depHI_stingy_drill.json`: same rows, flagged cell only. Date-clustered SE: `. as $X | ($X|length) as $N | ($X|map(.r)|add/$N) as $m | ($X|group_by(.gd)|map((map(.r)|add) - $m*length)|map(.*.)|add|sqrt/$N)`.

**P10 NBA walk-forward** → `res_nba_wf_brier.json`, `res_nba_wf_placebos.json`:
`def wf(f): (map(. + {fl: f}) | sort_by(.gd)) as $A | ($A|map(.gd)|unique) as $D | [ $D[] as $d | ($A|map(select(.gd < $d and .fl))) as $tr | ($tr|length) as $nt | (if $nt > 0 then ($tr|map(.y - .a)|add/$nt) else 0 end) as $off | ($off * $nt / ($nt + 50)) as $sh | $A[] | select(.gd == $d) | {y, a, fl, p: (if .fl then ([([(.a + $sh), 0.99]|min), 0.5]|max) else .a end)} ] | {n_fl: (map(select(.fl))|length), d_brier_x1e4: (((map((.y-.p)*(.y-.p))|add) - (map((.y-.a)*(.y-.a))|add))/length*10000|round/10)};`
Note: the field is named `d_brier_x1e4`, but because of the `round/10` it actually holds ΔBrier × 10³.

**P11 NBA usage terciles** → `res_nba_usage_terciles.json` (`jq -s` on `CLA-504_scripts/nba_legs_rank504.jsonl`): YES, ask ≥ 0.85, `ask - bid <= 0.05`, `dt < "2026-12-27"`, `us` terciles (0.10714 / 0.15154), residual vs `cp`, game-clustered SE.
