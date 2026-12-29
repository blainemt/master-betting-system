# CLA-572 scripts: cross-sport transfer, harvest coverage

All passes are single-line inline `jq` programs run from `/workspace/master-betting` on Dec 28, 2026. Python was not used. Inputs are extracts saved by earlier briefs, dated through Dec 26 (NCAAB game table through Dec 23). Paths below are relative to `research/claude_architect/reports/`.

## Inputs
- `CLA-286_scripts/s4_trk_flags.jsonl`: tracked legs with first and last pre-tip ask/mid, outcome, family
- `CLA-473_scripts/pl473.jsonl`: placed ticket-legs with class, mid, bid, game token
- `CLA-044_scripts/analysis_2027.jsonl`: NCAAB ESPN/DraftKings game table (tiers, ranks, close, finals)

## Passes and golden values

| Pass | Output | Golden values |
|---|---|---|
| a1 build | `a1_legs_cov.jsonl` | 26,950 rows; NBA gq 3,138 / 4,263 / 5,464; NCAAB 3,184 / 3,992 / 4,743; NHL 542 / 597 / 1,027 |
| p2 calibration by sport × tercile × band | `p2_cal_by_gq.jsonl` | NCAAB all, gq 1: gap −1.6, SE 1.1 |
| p3 low against rest by family | `p3_lo_vs_rest_by_family.jsonl` | NBA rebounds diff +3.4, z 3.19 |
| p4 walk-forward (sport, tercile, low/rest offsets) | `p4_wf_legs.jsonl`, `p4_wf_scores.jsonl` | All: n 20,397, Brier mid 0.12752, d_cell +0.00013, d_lo −0.00003 |
| p6 walk-forward fine cells | `p6_wf_family_side.jsonl` | NBA rebound NO low: n 457, Brier 0.10144 → 0.09861 |
| b1 NCAAB attention against the DK close | `b1_ncaab_attention_book.jsonl` | LO resid SD 17.7, over15 18.6% |
| b2 NCAAB attention against the Kalshi mid | `b2_ncaab_attention_kalshi.jsonl` | HI spread YES +10.3, z 3.55 |
| p5 placed legs by tercile | `p5_placed_by_gq.jsonl` | NBA PROP_CEILING_NO low: 425 legs, +4.1, z 3.34 |

## Programs (exact)

a1 build:
```
jq -s -c 'map(select(.lm != null and .y != null and .tight) | (.tk | split("-")) as $p | {sp, d, g, tk, sd, fam, m: .lm, a: .la, y, gt: $p[1], pt: (if (.fam | startswith("player")) then $p[2] else null end), se: $p[0]}) as $L | ($L | group_by(.gt) | map({key: .[0].gt, value: ([.[].tk] | unique | length)}) | from_entries) as $G | ($L | map(select(.pt != null)) | group_by(.gt + "|" + .pt) | map({key: (.[0].gt + "|" + .[0].pt), value: ([.[].se] | unique | length)}) | from_entries) as $P | $L | map(. + {gmb: $G[.gt], pmb: (if .pt then $P[.gt + "|" + .pt] else null end)}) | group_by(.sp + .d) | map((map(.gmb) | sort) as $s | ($s | length) as $n | map(. + {gq: (if .gmb < $s[($n/3|floor)] then 1 elif .gmb < $s[(2*$n/3|floor)] then 2 else 3 end)})) | flatten | .[]' CLA-286_scripts/s4_trk_flags.jsonl > CLA-572_scripts/a1_legs_cov.jsonl
```

p2 calibration:
```
jq -s -c 'def cell($r): ($r|length) as $n | ($r|map(.y - .m)|add/$n) as $mu | ($r|group_by(.gt)|map(map(.y - .m - $mu)|add|.*.)|add|sqrt/$n) as $se | {n:$n, g:($r|map(.gt)|unique|length), hit:(($r|map(.y)|add/$n*1000|round)/10), mid:(($r|map(.m)|add/$n*1000|round)/10), gap:($mu*1000|round/10), se:($se*1000|round/10), z:(if $se>0 then ($mu/$se*100|round/100) else null end), brier:(($r|map((.y-.m)*(.y-.m))|add/$n*100000|round)/100000)}; . as $A | [["all",0],["p85",0.85],["p90",0.9]] | map(.[1] as $lo | .[0] as $lab | $A | map(select(.m >= $lo)) | group_by(.sp) | map(.[0].sp as $s | group_by(.gq) | map({band:$lab, sp:$s, gq:.[0].gq} + cell(.)))) | flatten | .[]' CLA-572_scripts/a1_legs_cov.jsonl
```

p3 low against rest (the split-half version adds `h` = H1 if `d < "2026-12-15"`):
```
jq -s -c 'def cell($r): ...same as p2 plus mu, sev...; group_by(.sp + .fam) | map(.[0] as $h | (map(select(.gq==1))) as $lo | (map(select(.gq > 1))) as $hi | cell($lo) as $a | cell($hi) as $b | {sp:$h.sp, fam:$h.fam, lo:($a|del(.mu,.sev)), rest:($b|del(.mu,.sev)), diff:(($a.mu - $b.mu)*1000|round/10), z:((($a.mu - $b.mu)/((($a.sev*$a.sev)+($b.sev*$b.sev))|sqrt))*100|round/100)}) | .[]'
```

p4 walk-forward build (first five dates are training only):
```
jq -s -c 'def sg: 1/(1+((0 - .)|exp)); def fit: . as $r | ($r|map(.y)|add) as $sy | reduce range(0;5) as $i (0; . as $b | ($r|map((.lz+$b)|sg)) as $p | ($p|map(.*(1-.))|add) as $h | if $h>0 then $b + ($sy - ($p|add))/$h else $b end); map(([.m,0.005]|max|[.,0.995]|min) as $mc | . + {mc:$mc, lz:(($mc/(1-$mc))|log)}) | . as $A | ($A|map(.d)|unique) as $D | [range(5; $D|length)] | map($D[.] as $d | ($A|map(select(.d < $d))) as $tr | ($tr|group_by(.sp)|map({key:.[0].sp, value:fit})|from_entries) as $bs | ($tr|group_by(.sp + (.gq|tostring))|map({key:(.[0].sp + (.[0].gq|tostring)), value:fit})|from_entries) as $bc | ($tr|group_by(.sp + (if .gq==1 then "L" else "R" end))|map({key:(.[0].sp + (if .gq==1 then "L" else "R" end)), value:fit})|from_entries) as $bl | $A | map(select(.d == $d)) | map({sp, d, gt, fam, gq, y, m:.mc, p_sp:((.lz + ($bs[.sp] // 0))|sg), p_cell:((.lz + ($bc[.sp + (.gq|tostring)] // 0))|sg), p_lo:((.lz + ($bl[.sp + (if .gq==1 then "L" else "R" end)] // 0))|sg)})) | flatten | .[]' CLA-572_scripts/a1_legs_cov.jsonl > CLA-572_scripts/p4_wf_legs.jsonl
```

p4 scorer (t is the date-clustered t of the per-date Brier gain against the mid):
```
jq -s -c 'def br($k): (map((.y - .[$k])|.*.)|add/length); def cl($k): (group_by(.d)|map((map((.y - .m)|.*.)|add) - (map((.y - .[$k])|.*.)|add))) as $v | ($v|length) as $n | ($v|add/$n) as $mu | ($v|map((. - $mu)|.*.)|add/($n-1)|sqrt) as $s | ($mu/($s/($n|sqrt))*100|round/100); def sc: {n:length, dates:(map(.d)|unique|length), b_mid:(br("m")*100000|round/100000), d_sp:((br("p_sp")-br("m"))*100000|round/100000), d_cell:((br("p_cell")-br("m"))*100000|round/100000), d_lo:((br("p_lo")-br("m"))*100000|round/100000), t_cell_gain:cl("p_cell"), t_lo_gain:cl("p_lo")}; ...' CLA-572_scripts/p4_wf_legs.jsonl
```
Note: `cl` sums per-date gains rather than averaging them, which is a date-weighted t. The sign convention is positive = offset better.

p6 is p4 with the cell key `sp + fam + sd + (L|R)`, scored on the subsets named in the output.

b1 and b2 assign the attention tier as `HI` if `h_rank` or `a_rank` is set or both tiers are `P`, `LO` if both tiers are `L`, else `MID`. b2 joins NCAAB tracker legs on the ESPN game id (`g` = `id`) through `cat analysis_2027.jsonl a1_legs_cov.jsonl | jq -s`. All 11,919 legs joined.

p5 joins `pl473` unique legs (`unique_by(.tk + .sd)`, bid ≥ 0.30, mid present) to the tracker tercile through the game token (`game` = `gt`); `gq` 0 means no tracker breadth (all NFL).

## Prototype
`cla572_coverage.py` has not been executed. The golden values above are its acceptance tests.
