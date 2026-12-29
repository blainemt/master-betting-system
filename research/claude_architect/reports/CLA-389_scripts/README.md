# CLA-389 scripts: leg-selection rules for harvest coverage

Report: `../cla-389_leg_selection_rules_harvest_coverage.md`. Run date 2026-12-27, from `research/claude_architect/reports/`.

**What ran:** the inline `jq` programs below. Every number in the report comes from them. **What did not run:** `cla389_coverage_rules.py`, because `python3` is refused in this runner. It is a reference port and has never been executed.

No database, parquet, production module or web source was opened. Settled results are dated Dec 25 or earlier. The Dec 27–28 pool was read for pre-bet quotes only.

## Inputs

| Short | Path (relative to `research/claude_architect/reports/`) |
|---|---|
| FH | `CLA-291_scripts/stage_d_flag_history.jsonl` (as-of coverage flag, 32 run dates × 6 sports) |
| PLC | `CLA-103_scripts/panel_plc.jsonl` (7,676 placed contracts) |
| DAB | `CLA-111_scripts/wf_legs.jsonl` (Dabble legs with engine probability) |
| POOL | `../../../data/prewarm_pool/latest_pool.json` (generated 8:56 PM Dec 27), `pool_20261226T2150.json`, `pool_20261226T1928.json` |
| POSTS | `../../discovery/reddit_alpha/posts.jsonl` (6,187 threads) |

## Outputs

| File | Program | Rows |
|---|---|---|
| `legs389.jsonl` | P1x | 4,661 placed legs at 85–99c with as-of flag `fl`, class `k`, fold, compliance `comp` |
| `out_p2_cells.jsonl` | P2 | flag × fold × class × sport × compliance × band cells |
| `out_p4_offsets.jsonl` | P4 | walk-forward offsets (all, compliant) |
| `out_p5_dabble.json` | P5 | Dabble calibration by flag (its `all16` field is wrong: see traps) |
| `out_p5_dabble_slates.jsonl` | P5b | per-slate replay V0 / V2 / V1 (correct counts) |
| `out_p6_lines.jsonl` | P6 | game-line cells by sport, side, flag, fold |

P1 (harvest counts), P7 (pool capacity by sport) and P8 (vetoes applied to the Dec 28 pool) only print to the terminal. Their values are in report §3.6 and §3.8.

## Programs (exact bodies as run)

P1x, extract:
```
cat CLA-291_scripts/stage_d_flag_history.jsonl CLA-103_scripts/panel_plc.jsonl | jq -n -c 'reduce inputs as $r ({h:[],l:[]}; if ($r|has("cer")) then .h += [$r] else (if ($r.src=="plc" and $r.a!=null and $r.a>=0.85 and $r.a<1) then .l += [$r] else . end) end) | (.h|group_by(.d)|map({d:.[0].d, f:(map(select(.under or .nocov)|.sp))})) as $H | .l[] | . as $x | ([$H[]|select(.d <= $x.d)]|last) as $hh | select($hh!=null) | (["TOTAL","TEAMTOTAL","1HTOTAL","1QTOTAL"]|index($x.fam)) as $it | (["SPREAD","1HSPREAD","1QSPREAD"]|index($x.fam)) as $isp | (["GAME","1H"]|index($x.fam)) as $iml | (if $it!=null then "tail_total" elif $isp!=null then "spread" elif $iml!=null then "moneyline" elif $x.prot and $x.sd=="yes" then "prot_floor" elif $x.sd=="yes" then "std_floor" else "no_ceiling" end) as $k | {sp:$x.sp,fam:$x.fam,k:$k,sd:$x.sd,prot:$x.prot,d:$x.d,g:$x.g,a:$x.a,y:$x.y,fd:$hh.d,fl:(($hh.f|index($x.sp))!=null),fs:($hh.f|join(",")),fold:(if $x.d<="2026-12-10" then "A" else "B" end),comp:((["ncaab"]|index($x.sp))==null and ($k!="no_ceiling") and ($k!="prot_floor" or $x.a>=0.96) and ($k!="std_floor" or $x.d<"2026-12-21") and $x.a<0.98)}' > CLA-389_scripts/legs389.jsonl
```

P2, cell scorer (anchor ask − 0.01, SE clustered by game):
```
jq -s -c 'def sc: {n:length, G:(map(.g)|unique|length), hit:((map(.y)|add/length*1000|round)/10), p0:((map(.a-0.01)|add/length*1000|round)/10), dpp:((map(.y-(.a-0.01))|add/length*1000|round)/10), se:(((group_by(.g)|map(map(.y-(.a-0.01))|add|.*.)|add|sqrt)/length*1000|round)/10), br:((map(pow(.y-(.a-0.01);2))|add/length*100000|round)/100000)}; . as $L | ( [["ALL"], ["fl"], ["fold","fl"], ["k","fl"], ["sp","fl"], ["comp","fl"], ["comp","fold","fl"], ["comp","k","fl"]] | .[] as $keys | $L | group_by([.[$keys[]]]|tostring)[] | {key:([.[0][$keys[]]|tostring]|join("|")), dims:($keys|join(","))} + sc ), ( $L | map(select(.a>=0.90)) | group_by([.comp,.fl]|tostring)[] | {key:("a90|comp="+(.[0].comp|tostring)+"|fl="+(.[0].fl|tostring))}+sc ), ( $L | map(select(.a<0.90)) | group_by([.comp,.fl]|tostring)[] | {key:("a85_90|comp="+(.[0].comp|tostring)+"|fl="+(.[0].fl|tostring))}+sc )' CLA-389_scripts/legs389.jsonl > CLA-389_scripts/out_p2_cells.jsonl
```

P4, walk-forward logit offsets (10 Newton steps, fit on fold A, score on fold B):
```
jq -s -c 'def lg(p): (p/(1-p))|log; def sg(z): 1/(1+((-z)|exp)); def fit(rows): reduce range(0;10) as $i (0; . as $b | (rows|map(sg(lg(.a-0.01)+$b))) as $ps | ([rows,$ps]|transpose|map(.[1]-.[0].y)|add) as $gr | ($ps|map(.*(1-.))|add) as $h | $b - $gr/$h); def br(rows; b): (rows|map(pow(.y - sg(lg(.a-0.01)+b);2))|add/length); . as $L | [{set:"all"},{set:"comp"}] | .[] | .set as $s | ($L|map(select($s=="all" or .comp))) as $S | ($S|map(select(.fold=="A"))) as $A | ($S|map(select(.fold=="B"))) as $B | fit($A) as $bp | fit($A|map(select(.fl))) as $bf | fit($A|map(select(.fl|not))) as $bu | {set:$s, nA:($A|length), nB:($B|length), nBfl:($B|map(select(.fl))|length), b_pool:$bp, b_fl:$bf, b_unfl:$bu, brier_anchor:br($B;0), brier_pool:br($B;$bp), brier_flag:(((($B|map(select(.fl))) as $x | br($x;$bf)*($x|length)) + (($B|map(select(.fl|not))) as $x | br($x;$bu)*($x|length))) / ($B|length))}' CLA-389_scripts/legs389.jsonl > CLA-389_scripts/out_p4_offsets.jsonl
```

P5b, Dabble 16 replay (one leg per player, ≤ 3 per game, flagged-sport cap 99 / 8 / 0):
```
cat CLA-291_scripts/stage_d_flag_history.jsonl CLA-111_scripts/wf_legs.jsonl | jq -n -c 'reduce inputs as $r ({h:[],l:[]}; if ($r|has("cer")) then .h += [$r] elif ($r.p!=null and $r.y!=null) then .l += [$r] else . end) | (.h|group_by(.d)|map({d:.[0].d, f:(map(select(.under or .nocov)|.sp))})) as $H | [.l[] | . as $x | ([$H[]|select(.d <= $x.date)]|last) as $hh | select($hh!=null) | {d:$x.date, sp:$x.lg, pl:($x.k|split("|")[1]), g:$x.ev, p:$x.p, y:$x.y, fl:(($hh.f|index($x.lg))!=null)}] as $L | def pick(rows; capfl): reduce (rows|sort_by(-.p))[] as $c ([]; if length>=16 then . elif (map(select(.pl==$c.pl))|length)>0 then . elif (map(select(.g==$c.g))|length)>=3 then . elif ($c.fl and (map(select(.fl))|length)>=capfl) then . else . + [$c] end); ($L|group_by(.d)) as $D | [[99,"V0"],[8,"V2_cap8"],[0,"V1_veto"]] | map(. as $v | ($D|map(pick(.; $v[0]))|map(select(length==16))) as $S | {v:$v[1], full:($S|length), dates:($S|map(.[0].d)), hits_by_slate:($S|map(map(.y)|add)), p_mean:(($S|add|map(.p)|add/length)*1000|round/1000), fl_legs:($S|add|map(select(.fl))|length), ge15:($S|map(select((map(.y)|add)>=15))|length), all16:($S|map(select((map(.y)|add)==16))|length)})[]' > CLA-389_scripts/out_p5_dabble_slates.jsonl
```

P6, game-line cells: P2's `sc` plus `D` (dates), grouped by `[.k,.sp,.sd,.fl]` over `tail_total` and `spread` rows, with fold A and B Δ. The output is `out_p6_lines.jsonl`.

P7, pool capacity by sport: `jq -c '[.legs[] | {sp:.sport, g:.game_key, a:.side_ask}] | group_by(.sp) | map({sp:.[0].sp, n:length, lnM:(map((1/.a)|log)|add), lnM_cap3:(group_by(.g)|map(sort_by(.a)|.[0:3]|map((1/.a)|log)|add)|add)})' POOL`

P8, vetoes on the Dec 28 pool. It applies V4 (`*PROT` with mid under 0.96), V5 (width over 5c), V6 (98c+, mid under 0.85) and V7 (w over 0.35 for `total_no` types, over 0.20 otherwise), then keeps the 2 lowest-w legs per game and sums ln(1/ask). Golden values: 10 admitted (NHL 7, NFL 2, NCAAF 1); ln M 0.8850, of which NHL 0.7515; w̄ 0.1497. Veto counts: V4 1, V5 8, V6 98c 6, V6 band 9, V7 9.

## Golden values

- `legs389.jsonl`: 4,661 rows. Fold A 2,225 (21 dates, 665 flagged); fold B 2,436 (9 dates, 435 flagged).
- P2: flagged +1.2 (SE 1.0, n 1,100); unflagged +0.7 (0.6, n 3,561); compliant flagged +2.5 (3.0, 87); compliant unflagged +1.6 (1.0, 1,004).
- P4: all legs, Brier anchor 0.0905663, pooled 0.0907287, flag 0.0907316. Compliant: 0.0886328, 0.0886593, 0.0887504.
- P5b: V0 16 full slates, 184 hits of 256; V2 8 slates, 92 hits; V1 2 slates, 28 hits.

## Traps met

- **`all16` in `out_p5_dabble.json` is wrong.** `map(select(length==16) and (…)==16)` returns booleans for every full slate. P5b uses `select(length==16 and …)`. The `by_flag` block in that file is correct.
- **INVALID_CHARACTER compile error.** It came from one extra closing parenthesis in `def br`, not from any character.
- **Refused commands:** a `| tee file` at the end of a pipeline, and a trailing `; cat` after a redirect inside a long `jq` command, were refused as "multiple operations". Plain `> file; cat file` worked.
- **Flag tracks sport.** The flag is almost identical to sport (NHL 31 of 32 dates, NCAAF 32 of 32). Only NCAAB varies (16 of 32), so it is the one within-sport test.
