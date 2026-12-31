# CLA-874 scripts

Support files for `../cla-874_live_and_sharp_market_integration_follow_through_on_report_c.md`. Written by Claude Architect worker 3, 2026-12-30, about 1:20–2:10 AM PT.

`python3` was refused in this runner ("requires approval"). Every analysis therefore ran as a **single-line inline `jq` program**, and the Python port `lsr874_live_shadow.py` with its test file is **UNEXECUTED** (desk-checked only). No SQLite database, `-wal`/`-shm` file or box store was opened. No production file was edited. No order, RFQ, daemon action or git write was made. No Dec 27+ outcome was read: graded inputs end on Dec 26, and the pool builds were read for **prices only**.

`R` below stands for `/workspace/master-betting/research/claude_architect/reports`, `S` for `R/CLA-874_scripts`, and `POOL` for `/workspace/master-betting/data/prewarm_pool`. Write the paths out in full when re-running: the runner refuses shell variables.

## Inputs (read-only)

| Input | Rows | Use |
|---|---:|---|
| `R/CLA-754_scripts/gl754.jsonl` | 3,891 games, date ≤ Dec 26 | open/close total, spread, win probability and final score (P14) |
| `R/CLA-788_scripts/bl788.jsonl` | 55,048 booster legs | strikes set from the open, re-read at the close, `mv` = line move toward the strike (P3, P5) |
| `R/CLA-812_scripts/t1_legs.jsonl` | 68,810 booster legs | strikes from the close, walk-forward Normal `pn` and ECDF `pe`, by tail side (P4, P6, P7) |
| `R/CLA-725_scripts/legs725.jsonl` | 12,928 tracker legs, Dec 3–26 | first/last quote, width, outcome (P16) |
| `POOL/pool_2026*.json` | 215 builds, Dec 26 19:19 to Dec 29 23:53 PT | **prices only**; pre-start rows only for the persistence and lead-lag passes (P1, P2, P9–P13, P15) |
| `R/CLA-073_scripts/nfl.jsonl` | nflverse game table, 1999–2026 (date ≤ Dec 26) | 27-season NFL replication of the side skew (P17–P19) |

## Outputs

| File | Rows | Program |
|---|---:|---|
| `pool874.jsonl` | 57,016 | P1 |
| `pl874.jsonl` | one per pool row with a two-sided quote | P2 |
| `wf_side874.json` | one array of scored legs (≥ 400 prior legs per key) | P7 |
| `builds874.jsonl` | 215 | P9 |
| `nflwf874.jsonl` | 309,357 NFL booster legs, 1999–2026 | P17 |
| `lsr874_live_shadow.py` | shadow gate `lsr874_v1` | unexecuted port |
| `test_lsr874_live_shadow.py` | 15 tests | unexecuted |
| `multiple_testing_ledger.jsonl` | 16 families | – |

## Programs (bodies exactly as run; paths shortened as above)

**P1 pool flatten**
```
cat POOL/pool_2026*.json | jq -c '.generated_pt as $g | .legs[] | {g:$g, tk:.ticker, s:(.side // "yes"), sp:.sport, k:.kind, lt:.leg_type, gk:.game_key, pl:.player, tm:.team, pr:(.protected == true), a:.side_ask, b:.side_bid, bp:.best_p, ps:.prob_source, mp:.model_p, shp:.sharp_p, sa:.sharp_age_min, sb:.sharp_books, st:.start_utc, ss:(.start_source // "none" | .[0:8]), ph:.phase, inj:.injury_status, ift:.injury_fetched_at, mg:.model_generated, pm:.projected_minutes, ln:.line, tip:.game_tip_utc, shc:.sharp_commence_utc}' > S/pool874.jsonl
```

**P2 derive pl874** (epoch clocks, lead, width, mid, p_use, staleness ages)
```
jq -c 'def ep: if . == null then null else (.[0:19]+"Z"|fromdateiso8601) end; (.g|ep + 28800) as $ge | (.st|ep) as $se | select(.a != null and .b != null) | ((.a + .b)/2) as $m | (if (.ps == "model" or .ps == "sharp") and .bp != null then .bp else null end) as $bp | {g:.g[0:16], day:.g[0:10], hr:(.g[11:13]|tonumber), ge:$ge, tk, s, sp, k, lt, gk, pl, pr, a, b, w:((100*(.a - .b))|round), m:$m, bp:$bp, ps, pu:(if $bp != null and $bp < $m then $bp else $m end), shp, sa, ld:(if $se == null then null else (($se - $ge)/60|round) end), ss, ph, inj, ifa:(if .ift == null then null else (($ge - (.ift|ep))/60|round) end), mga:(if .mg == null then null else (($ge - (.mg|ep))/60|round) end), pm:(if .pm == null then null else (.pm*10|round/10) end), ln}' S/pool874.jsonl > S/pl874.jsonl
```

**P3 steam buckets on bl788** (open-strike boosters, re-read at the close, pooled sports)
```
jq -s -c 'def cse: . as $R | (map(.e)|add/length) as $m | ($R|group_by(.d)|map(map(.e - $m)|add)|map(.*.)|add|sqrt) / ($R|length); map(select(.k >= 1.5)) | map(. + {e:(.y - .pn), u:(.mv/.sig), fam:(if (.typ|startswith("tot")) then "total" else "margin" end)}) | map(. + {bk:(if .u <= -0.15 then "1_away_big" elif .u <= -0.05 then "2_away" elif .u < 0.05 then "3_flat" elif .u < 0.15 then "4_toward" else "5_toward_big" end)}) | group_by([.fam,.bk]) | map({fam:.[0].fam, bk:.[0].bk, n:length, hit:((map(.y)|add/length)*10000|round/10000), pn:((map(.pn)|add/length)*10000|round/10000), pb:((map(.pb)|add/length)*10000|round/10000), d_pn_pp:((map(.e)|add/length)*10000|round/100), se_pp:((cse)*10000|round/100), brier_pn:((map((.y-.pn)*(.y-.pn))|add/length)*100000|round/100000), brier_pb:((map((.y-.pb)*(.y-.pb))|add/length)*100000|round/100000)})' R/CLA-788_scripts/bl788.jsonl
```

**P4 total side by sport and k on t1_legs**
```
jq -s -c 'def cse: . as $R | (map(.e)|add/length) as $m | ($R|group_by(.d)|map(map(.e - $m)|add)|map(.*.)|add|sqrt) / ($R|length); map(select(.fam=="total" and .k >= 1.5)) | map(. + {e:(.y - .pn)}) | group_by([.sp,.side,.k]) | map({sp:.[0].sp, side:.[0].side, k:.[0].k, n:length, hit:((map(.y)|add/length)*10000|round/10000), pn:((map(.pn)|add/length)*10000|round/10000), d_pp:((map(.e)|add/length)*10000|round/100), se_pp:((cse)*10000|round/100)})' R/CLA-812_scripts/t1_legs.jsonl
```

**P5 steam by side on bl788**
```
jq -s -c 'def cse: . as $R | (map(.e)|add/length) as $m | ($R|group_by(.d)|map(map(.e - $m)|add)|map(.*.)|add|sqrt) / ($R|length); map(select(.k >= 1.5 and (.typ|startswith("tot")))) | map(. + {e:(.y - .pn), u:(.mv/.sig)}) | map(. + {bk:(if .u <= -0.05 then "1_away" elif .u < 0.05 then "2_flat" else "3_toward" end)}) | (group_by([.typ,.bk]) | map({sp:"ALL", typ:.[0].typ, bk:.[0].bk, n:length, hit:((map(.y)|add/length)*10000|round/10000), pn:((map(.pn)|add/length)*10000|round/10000), d_pn_pp:((map(.e)|add/length)*10000|round/100), se_pp:((cse)*10000|round/100)})) + (map(select(.sp=="NFL" or .sp=="NHL" or .sp=="NBA")) | group_by([.sp,.typ,.bk]) | map({sp:.[0].sp, typ:.[0].typ, bk:.[0].bk, n:length, hit:((map(.y)|add/length)*10000|round/10000), pn:((map(.pn)|add/length)*10000|round/10000), d_pn_pp:((map(.e)|add/length)*10000|round/100), se_pp:((cse)*10000|round/100)}))' R/CLA-788_scripts/bl788.jsonl
```

**P6 side halves plus ECDF on t1_legs**
```
jq -s -c 'def cse: . as $R | (map(.e)|add/length) as $m | ($R|group_by(.d)|map(map(.e - $m)|add)|map(.*.)|add|sqrt) / ($R|length); map(select(.k >= 1.5)) | map(. + {e:(.y - .pn), b1:((.y-.pn)*(.y-.pn)), b2:((.y-.pe)*(.y-.pe))}) | group_by([.sp,.fam,.side]) | map((map(.d)|sort|.[(length/2|floor)]) as $med | . as $R | {sp:.[0].sp, fam:.[0].fam, side:.[0].side, n:length, med:$med, hit:((map(.y)|add/length)*10000|round/10000), pn:((map(.pn)|add/length)*10000|round/10000), pe:((map(.pe)|add/length)*10000|round/10000), d_pp:((map(.e)|add/length)*10000|round/100), se_pp:((cse)*10000|round/100), brier_n:((map(.b1)|add/length)*100000|round/100000), brier_e:((map(.b2)|add/length)*100000|round/100000), h1_d_pp:(($R|map(select(.d < $med))|map(.e)|add/length)*10000|round/100), h2_d_pp:(($R|map(select(.d >= $med))|map(.e)|add/length)*10000|round/100), h1n:($R|map(select(.d < $med))|length)})' R/CLA-812_scripts/t1_legs.jsonl
```

**P7 walk-forward side offset** (key = sport|family|side; offset = Σ(y − pn)/(n + 300) over strictly earlier dates; scored once the key has ≥ 400 prior legs)
```
jq -s -c 'map(select(.k >= 1.5)) | sort_by(.d) | group_by(.d) | reduce .[] as $day ({st:{}, out:[]}; .st as $S | .out += ($day | map((.sp + "|" + .fam + "|" + .side) as $key | ($S[$key] // {n:0, s:0}) as $c | . + {pa: ([0.995, ([0.5, (.pn + (if $c.n > 0 then ($c.s / ($c.n + 300)) else 0 end))] | max)] | min), np:$c.n})) | .st = (reduce $day[] as $r (.st; ($r.sp + "|" + $r.fam + "|" + $r.side) as $key | .[$key] = {n: ((.[$key].n // 0) + 1), s: ((.[$key].s // 0) + ($r.y - $r.pn))}))) | .out | map(select(.np >= 400) | {sp, fam, side, k, d, y, pn, pe, pa})' R/CLA-812_scripts/t1_legs.jsonl > S/wf_side874.json
```

**P8 walk-forward summary** (z = Σf / sqrt(Σ_date (Σf)²), f = Brier difference)
```
jq -c 'def cz(f): . as $R | ($R|group_by(.d)|map(map(f)|add)|map(.*.)|add|sqrt) as $s | (($R|map(f)|add) / $s); def r5: .*100000|round/100000; def cell: {n:length, dates:(map(.d)|unique|length), hit:(map(.y)|add/length|r5), pn:(map(.pn)|add/length|r5), pa:(map(.pa)|add/length|r5), pe:(map(.pe)|add/length|r5), bn:(map((.y-.pn)*(.y-.pn))|add/length|r5), ba:(map((.y-.pa)*(.y-.pa))|add/length|r5), be:(map((.y-.pe)*(.y-.pe))|add/length|r5), z_n_minus_a:(cz(((.y-.pn)*(.y-.pn)) - ((.y-.pa)*(.y-.pa)))*100|round/100), z_n_minus_e:(cz(((.y-.pn)*(.y-.pn)) - ((.y-.pe)*(.y-.pe)))*100|round/100)}; . as $A | [($A|group_by([.sp,.fam,.side])|map({c:(.[0].sp + "|" + .[0].fam + "|" + .[0].side)} + cell))[], ({c:"NFL+NHL total up"} + ($A|map(select((.sp == "NFL" or .sp == "NHL") and .fam == "total" and .side == "up"))|cell)), ({c:"NFL+NHL total dn"} + ($A|map(select((.sp == "NFL" or .sp == "NHL") and .fam == "total" and .side == "dn"))|cell)), ({c:"NFL+NHL total both"} + ($A|map(select((.sp == "NFL" or .sp == "NHL") and .fam == "total"))|cell)), ({c:"ALL total"} + ($A|map(select(.fam == "total"))|cell)), ({c:"ALL margin"} + ($A|map(select(.fam == "margin"))|cell)), ({c:"ALL"} + ($A|cell))]' S/wf_side874.json
```

**P9 per-build rule lint to builds874** (lsr812 L1–L7 on build prices, then caps by p_use)
```
jq -s -c 'def core: (.sp == "NBA" or .sp == "NFL" or .sp == "NHL" or .sp == "NCAAF" or .sp == "MLB"); def bst: (.k == "spread" or .k == "team_total" or .k == "total"); def ok: (core and .ld != null and .ld >= 10 and .ld <= 720 and .w < 5 and .pu >= 0.90 and (if .k == "prot_prop" then (.s == "yes" and .pr and .a >= 0.96) else true end)); def capped: sort_by(0 - .pu) | reduce .[] as $r ({gc:{}, bc:{}, pc:{}, out:[]}; ($r.gk // "x") as $g | ($r.pl // "_none") as $p | if ((.gc[$g] // 0) >= 3) or (($r|bst) and ((.bc[$g] // 0) >= 1)) or ($p != "_none" and ((.pc[$p] // 0) >= 1)) then . else (.gc[$g] = ((.gc[$g] // 0) + 1) | (if ($r|bst) then .bc[$g] = 1 else . end) | (if $p != "_none" then .pc[$p] = 1 else . end) | .out += [$r]) end) | .out; def mult: (map(.a|log)|add // 0) as $s | ((0 - $s)|exp); group_by(.g) | map(. as $B | ($B|map(select(ok))) as $P | ($P|capped) as $C | {g:.[0].g, day:.[0].day, hr:.[0].hr, n:length, late:($B|map(select(.ld == null or .ld <= 0))|length), unrel:($B|map(select(.ss != "odds_api"))|length), hold:($B|map(select(core and .ld != null and .ld > 720))|length), prot_n:($B|map(select(.k == "prot_prop" and .ld != null and .ld >= 10 and .ld <= 720))|length), prot96:($B|map(select(.k == "prot_prop" and .ld != null and .ld >= 10 and .ld <= 720 and .a >= 0.96))|length), pass_raw:($P|length), pass:($C|length), anch:($C|map(select(.k == "prot_prop"))|length), boost:($C|map(select(bst))|length), ml:($C|map(select(.k == "moneyline"))|length), games:($C|map(.gk)|unique|length), reach26:(($C[0:26]|mult)*100|round/100), reach12:(($C[0:12]|mult)*100|round/100), maxreach26:(($C|sort_by(.a)|.[0:26]|mult)*100|round/100), jp26:(($C[0:26]|map(.pu|log)|add // 0)|exp*1000|round/1000), wmean:(if ($C|length) > 0 then (($C|map(.w)|add/length)*100|round/100) else null end)}) | .[]' S/pl874.jsonl > S/builds874.jsonl
```

**P10 builds summary**
```
jq -s -c 'def med(f): (map(f)|sort) as $v | if ($v|length) == 0 then null else $v[(($v|length) / 2|floor)] end; def blk: if .hr < 6 then "00-06" elif .hr < 9 then "06-09" elif .hr < 12 then "09-12" elif .hr < 15 then "12-15" elif .hr < 18 then "15-18" elif .hr < 21 then "18-21" else "21-24" end; {byblock:(group_by([.day, (blk)])|map({day:.[0].day, blk:(.[0]|blk), builds:length, n:med(.n), late:med(.late), hold:med(.hold), prot_n:med(.prot_n), prot96:med(.prot96), pass:med(.pass), anch:med(.anch), boost:med(.boost), ml:med(.ml), games:med(.games), reach26:med(.reach26), reach26_max:(map(.reach26)|max), maxreach26:med(.maxreach26), maxreach26_max:(map(.maxreach26)|max), jp26:med(.jp26)})), overall:{builds:length, pass_med:med(.pass), pass_max:(map(.pass)|max), reach26_med:med(.reach26), reach26_max:(map(.reach26)|max), maxreach26_max:(map(.maxreach26)|max), ge10x:(map(select(.maxreach26 >= 10))|length), ge50x:(map(select(.maxreach26 >= 50))|length), zero_pass:(map(select(.pass == 0))|length), lt6:(map(select(.pass < 6))|length), anch_med:med(.anch), anch_max:(map(.anch)|max)}}' S/builds874.jsonl
```

**P11 anchor supply and persistence** (anchor A = *PROT YES ask ≥ 0.96 and width < 5c; consecutive appearances of one ticker ≤ 45 min apart, pre-start)
```
jq -s -c 'def lb: if .ld > 720 then "5_gt12h" elif .ld > 360 then "4_6to12h" elif .ld > 120 then "3_2to6h" elif .ld > 30 then "2_30to120m" else "1_le30m" end; def A: (.a >= 0.96 and .w < 5); def sh(f): ((map(select(f))|length) / length * 1000|round/1000); map(select(.k == "prot_prop" and .s == "yes" and .pr and .ld != null and .ld > 0 and (.sp == "NBA" or .sp == "NFL" or .sp == "NHL"))) | . as $ALL | ($ALL | group_by(.tk) | map(sort_by(.ge) | . as $K | [range(0; length - 1) as $i | $K[$i] as $x | $K[$i+1] as $y | select(($y.ge - $x.ge) <= 2700 and ($x|A)) | {sp:$x.sp, lb:($x|lb), nxt:(if ($y|A) then "keep" elif $y.a < 0.96 then (if (((($y.m - $x.m)*100)|round) <= -2) then "ask_steam" else "ask_tick" end) else "width" end), injchg:($x.inj != $y.inj), pmchg:((($x.pm // 0) - ($y.pm // 0))|fabs >= 2), bpchg:((($x.bp // 0) - ($y.bp // 0))|fabs >= 0.01), rev:(if ($i + 2) < ($K|length) and (($K[$i+2].ge - $y.ge) <= 2700) then ($K[$i+2]|A) else null end)}]) | add) as $T | {supply:($ALL|group_by([.sp, (lb)])|map({sp:.[0].sp, lb:(.[0]|lb), rows:length, keys:(map(.tk)|unique|length), A:sh(A), ask96:sh(.a >= 0.96), w_lt5:sh(.w < 5), pu90:sh(.pu >= 0.90)})), trans:($T|group_by([.sp,.lb])|map({sp:.[0].sp, lb:.[0].lb, n:length, keep:sh(.nxt == "keep"), ask_steam:sh(.nxt == "ask_steam"), ask_tick:sh(.nxt == "ask_tick"), width:sh(.nxt == "width")})), lost:($T|map(select(.nxt != "keep"))|{n:length, injchg:sh(.injchg), pmchg:sh(.pmchg), bpchg:sh(.bpchg), rev_known:(map(select(.rev != null))|length), rev:(map(select(.rev != null))|sh(.rev))}), kept:($T|map(select(.nxt == "keep"))|{n:length, injchg:sh(.injchg), pmchg:sh(.pmchg), bpchg:sh(.bpchg)})}' S/pl874.jsonl
```

**P12 staleness audit** (injury-fetch age, model age, sharp age, start source, late rows)
```
jq -s -c 'def q(p): sort | .[((length - 1) * p | floor)]; . as $ALL | map(select(.ld != null and .ld > 0)) | {prot: (map(select(.k == "prot_prop")) | group_by(.day) | map({day:.[0].day, n:length, ifa_null:(map(select(.ifa == null))|length), ifa50:(map(.ifa|select(. != null))|q(0.5)), ifa90:(map(.ifa|select(. != null))|q(0.9)), ifa_max:(map(.ifa|select(. != null))|max), mga_null:(map(select(.mga == null))|length), mga50:(map(.mga|select(. != null))|q(0.5)), mga90:(map(.mga|select(. != null))|q(0.9)), inj:(group_by(.inj)|map([.[0].inj, length]))})), prot_le120:(map(select(.k == "prot_prop" and .ld <= 120)) | {n:length, ifa_null:(map(select(.ifa == null))|length), ifa50:(map(.ifa|select(. != null))|q(0.5)), ifa90:(map(.ifa|select(. != null))|q(0.9)), ifa_gt60:(map(select(.ifa != null and .ifa > 60))|length), mga50:(map(.mga|select(. != null))|q(0.5)), mga90:(map(.mga|select(. != null))|q(0.9))}), boost:(map(select(.ps == "sharp")) | group_by(.day) | map({day:.[0].day, n:length, sa_vals:(group_by(.sa)|map([.[0].sa, length])|.[0:6])})), start:(group_by([.day, .ss]) | map([.[0].day, .[0].ss, length])), late:($ALL|map(select(.ld != null and .ld <= 0))|group_by([.day, .ph, .ss])|map([.[0].day, .[0].ph, .[0].ss, length])), nold:($ALL|map(select(.ld == null))|length)}' S/pl874.jsonl
```

**P13 sharp-vs-Kalshi lead-lag** (sharp-priced boosters, consecutive builds ≤ 45 min apart, pre-start)
```
jq -s -c 'def sg: if . > 0 then 1 elif . < 0 then -1 else 0 end; def mean: if length == 0 then null else (add/length*100000|round/100000) end; map(select(.ps == "sharp" and .shp != null and .ld != null and .ld > 0 and (.k != "prot_prop"))) | group_by(.tk + "|" + .s) | map(sort_by(.ge) | . as $K | [range(1; length) as $i | select(($K[$i].ge - $K[$i-1].ge) <= 2700) | {sp:$K[$i].sp, ds:($K[$i].shp - $K[$i-1].shp), dm:($K[$i].m - $K[$i-1].m), dmn:(if ($i + 1) < ($K|length) and (($K[$i+1].ge - $K[$i].ge) <= 2700) then ($K[$i+1].m - $K[$i].m) else null end), dmp:(if $i >= 2 and (($K[$i-1].ge - $K[$i-2].ge) <= 2700) then ($K[$i-1].m - $K[$i-2].m) else null end), gapp:(($K[$i-1].m) - ($K[$i-1].shp))}]) | add | . as $P | {pairs:length, keys_note:"consecutive builds within 45 min, pre-start, sharp-priced boosters", ds_ge1pp:(map(select((.ds|fabs) >= 0.01))|length), ds_ge2pp:(map(select((.ds|fabs) >= 0.02))|length), dm_ge1c:(map(select((.dm|fabs) >= 0.0099))|length), dm_ge2c:(map(select((.dm|fabs) >= 0.0199))|length), ev:($P|map(select((.ds|fabs) >= 0.01))|group_by(.sp)|map({sp:.[0].sp, n:length, mean_abs_ds:(map(.ds|fabs)|mean), same:(map((.ds|sg) * .dm)|mean), nxt:(map(select(.dmn != null)|(.ds|sg) * .dmn)|mean), prev:(map(select(.dmp != null)|(.ds|sg) * .dmp)|mean)})), ec:($P|(map(.gapp)|add/length) as $mx | (map(.dm)|add/length) as $my | {slope:((map((.gapp - $mx) * (.dm - $my))|add) / (map((.gapp - $mx) * (.gapp - $mx))|add)*10000|round/10000), mean_gap:($mx*10000|round/10000), sd_gap:((map((.gapp - $mx) * (.gapp - $mx))|add/length|sqrt)*10000|round/10000)})}' S/pl874.jsonl
```

**P14 team-total side test on gl754** (walk-forward σ per sport from strictly earlier dates, ≥ 80 team rows; strikes at implied team total ± kσ rounded outward to .5)
```
jq -s -c 'def phi: 0.5 * (1 + ((. / 1.4142135623730951)|erf)); def cse: . as $R | (map(.y - .pn)|add/length) as $m | ($R|group_by(.d)|map(map(.y - .pn - $m)|add)|map(.*.)|add|sqrt) / ($R|length); def cell: {n:length, hit:(map(.y)|add/length*10000|round/10000), pn:(map(.pn)|add/length*10000|round/10000), d_pp:((map(.y - .pn)|add/length)*10000|round/100), se_pp:(cse*10000|round/100)}; def mar: if .sp == "NHL" then (3.6 * (.phc - 0.5)) else (0 - .shc) end; map(select(.tc != null and .hs != null and .as != null and (if .sp == "NHL" then .phc != null else .shc != null end))) | map(. + {mh:((.tc + mar)/2), ma:((.tc - mar)/2)}) | sort_by(.d) | group_by(.d) | reduce .[] as $day ({st:{}, out:[]}; .st as $S | .out += [ $day[] | . as $g | ($S[$g.sp] // {n:0, ss:0}) as $c | select($c.n >= 80) | ($c.ss / $c.n | sqrt) as $sig | ({mu:$g.mh, sc:$g.hs}, {mu:$g.ma, sc:$g.as}) as $t | (1.5, 1.75, 2.0, 2.25) as $k | ({side:"up", S:((($t.mu + $k * $sig)|floor) + 0.5)}, {side:"dn", S:((($t.mu - $k * $sig)|ceil) - 0.5)}) as $leg | select($leg.S > 0) | {sp:$g.sp, d:$g.d, k:$k, side:$leg.side, sig:$sig, pn:(if $leg.side == "up" then (($leg.S - $t.mu)/$sig|phi) else (($t.mu - $leg.S)/$sig|phi) end), y:(if $leg.side == "up" then (if $t.sc < $leg.S then 1 else 0 end) else (if $t.sc > $leg.S then 1 else 0 end) end)} ] | .st = (reduce $day[] as $r (.st; .[$r.sp] = {n: ((.[$r.sp].n // 0) + 2), ss: ((.[$r.sp].ss // 0) + (($r.hs - $r.mh) * ($r.hs - $r.mh)) + (($r.as - $r.ma) * ($r.as - $r.ma)))}))) | .out | {sig:(group_by(.sp)|map([.[0].sp, (map(.sig)|add/length*100|round/100)])), bySide:(group_by([.sp,.side])|map({c:(.[0].sp + "|" + .[0].side)} + cell + ((map(.d)|sort|.[(length/2|floor)]) as $md | {h1:(map(select(.d < $md))|cell|.d_pp), h2:(map(select(.d >= $md))|cell|.d_pp)}))), byK:(map(select(.sp == "NFL" or .sp == "NHL" or .sp == "NBA"))|group_by([.sp,.side,.k])|map({c:(.[0].sp + "|" + .[0].side + "|" + (.[0].k|tostring))} + cell))}' R/CLA-754_scripts/gl754.jsonl
```

**P15 injury status table and changes** (*PROT YES rows, pre-start)
```
jq -s -c 'def mean: if length == 0 then null else (add/length*10000|round/10000) end; def A: (.a >= 0.96 and .w < 5); map(select(.k == "prot_prop" and .s == "yes" and .ld != null and .ld > 0)) | . as $ALL | {status:($ALL|map(select(.ld >= 10 and .ld <= 720))|group_by(.inj)|map({inj:.[0].inj, rows:length, keys:(map(.tk)|unique|length), a:(map(.a)|mean), m:(map(.m)|mean), bp:(map(.bp|select(. != null))|mean), A:((map(select(A))|length) / length*1000|round/1000), w_ge5:((map(select(.w >= 5))|length) / length*1000|round/1000)})), changes:($ALL|group_by(.tk)|map(sort_by(.ge) | . as $K | [range(1; length) as $i | select($K[$i].inj != $K[$i-1].inj and $K[$i].inj != null and $K[$i-1].inj != null) | {from:$K[$i-1].inj, to:$K[$i].inj, pl:$K[$i].pl, dm:($K[$i].m - $K[$i-1].m), pre3:(if $i >= 4 then ($K[$i-1].m - $K[$i-4].m) else null end), post3:(if ($i + 3) < ($K|length) then ($K[$i+3].m - $K[$i].m) else null end), dbp:(($K[$i].bp // 0) - ($K[$i-1].bp // 0)), ld:$K[$i].ld}])|add|group_by([.from,.to])|map({from:.[0].from, to:.[0].to, n:length, players:(map(.pl)|unique|length), dm:(map(.dm)|mean), pre3:(map(.pre3|select(. != null))|mean), post3:(map(.post3|select(. != null))|mean), dbp:(map(.dbp)|mean), ld_med:(map(.ld)|sort|.[(length/2|floor)])}))}' S/pl874.jsonl
```

**P16 width x steam on legs725** (last mid ≥ 0.85; steam = last mid − first mid, exact 2c via ×200 rounding; game-clustered SE)
```
jq -s -c 'def cse(f): . as $R | (map(f)|add/length) as $m | ($R|group_by(.g)|map(map(f - $m)|add)|map(.*.)|add|sqrt) / ($R|length); def stmb: ((.mL - .mF)*200|round) as $c | if $c <= -4 then "dn2" elif $c >= 4 then "up2" else "flat" end; def wbk: if .wL <= 1 then "w0_1" elif .wL <= 4 then "w2_4" else "w5p" end; def cell: {n:length, games:(map(.g)|unique|length), hit:(map(.y)|add/length*1000|round/1000), mL:(map(.mL)|add/length*1000|round/1000), aL:(map(.aL)|add/length*1000|round/1000), d_mid_pp:((map(.y - .mL)|add/length)*1000|round/10), se_pp:(cse(.y - .mL)*1000|round/10), d_ask_pp:((map(.y - .aL)|add/length)*1000|round/10)}; map(select(.mL >= 0.85 and .aL != null and .mF != null and .wL != null)) | {all:(group_by([(wbk), (stmb)])|map({wb:(.[0]|wbk), stm:(.[0]|stmb)} + cell)), exncaab:(map(select(.sp != "ncaab"))|group_by([(wbk), (stmb)])|map({wb:(.[0]|wbk), stm:(.[0]|stmb)} + cell)), stm_only_ex:(map(select(.sp != "ncaab"))|group_by(stmb)|map({stm:(.[0]|stmb)} + cell))}' R/CLA-725_scripts/legs725.jsonl
```

**P17–P19 long NFL replication** (run after the packaging fork was launched; the program bodies are in the report session and are not reproduced here)

- **P17 `nflwf874.jsonl` build** from `R/CLA-073_scripts/nfl.jsonl`: walk-forward expanding σ from strictly earlier games, starting once 256 prior games exist; strikes at the close ± kσ for k ∈ {1.5, 1.75, 2.0, 2.25, 2.5, 3.0}; families total, margin and team_total; built with `foreach` carrying a previous and a current state so a game never sees its own date. 309,357 legs.
- **P18 summary** by era × family × side, by k, and by roof, total level and overtime.
- **P19 walk-forward offset pass** on the long sample: offset = Σ(y − p_normal)/(n + 300) over strictly earlier dates, legs with 1.5 ≤ k ≤ 2.25, scored against the plain Normal by date-clustered Brier z.

## Check values

- P17–P19 (NFL 1999–2026, k ≤ 2.25): total up n 28,584, hit 0.9552 vs Normal 0.9646, calibration z −4.67, offset Brier z 2.03. Total dn hit 0.9796 vs 0.9646, calibration z 10.94, offset Brier z 6.17. Team_total dn offset Brier z 4.01; team_total up z 1.69; margin null. σ in 2026: total 13.44, margin 13.20, team total 9.42.
- P6: NFL total up, k ≥ 1.5: n 3,024, hit 0.9392 vs Normal 0.9645 (−2.54 pp, SE 0.65); halves −3.35 / −1.72. NFL total dn +1.17 (0.41).
- P7/P8: walk-forward offset, NFL total up (2,600 legs, 145 dates): Brier 0.05650 → 0.05598, date-clustered z 1.51; mean p 0.9395 vs hit 0.9400.
- P10 (corrected run, 02:04 PT): 215 builds; PASS median 12, max 48; `reach26` median 1.40, max 2.42; `maxreach26` max 2.84; 53 builds with zero PASS legs, 78 with fewer than 6; 86 passing leg-rows in 45 builds had an untrusted start (`pass_unrel`).
- **Correction to P2 and P9 as printed above.** After the packaging review, both were re-run and the files on disk (`pl874.jsonl`, `builds874.jsonl`) are from the corrected versions: P2 keeps `best_p` when `prob_source` is `model`, `sharp` **or `model+sharp`** (1,327 rows); P9's `bst` also matches kind **`game_total`** (683 rows), its `unrel` counts only sources other than `odds_api` and `espn_sch`, and it adds `pass_unrel`. The first run gave PASS max 53, `maxreach26` max 3.54 and 45 zero-PASS builds. P11–P13, P15 and the mid-versus-sharp table are unaffected (they use `prob_source == "sharp"` or *PROT rows only).
- P11: NBA anchor keep 0.876 at 2–6 h on 756 transitions; 259 lost transitions with zero injury / minutes / model changes; revert 0.399 (238 known).
- P13: 15,233 pairs; 69 sharp moves of 1 pp or more; 9 of 2 pp or more.
- P14: team-total NFL up −1.14 (0.40), NFL dn +1.16 (0.31); NHL up −1.25 (0.62), NHL dn +2.19 (0.74).
- P6 sanity check run by the packaging pass: NBA first-half cells print a gap of exactly 0.00 pp because three of four cells have 764 hits of 792 and a mean Normal p of 0.96466 (764/792 = 0.96465). It is a coincidence, not a program defect.

## Port constants (as corrected after the 27-season NFL replication)

`SIDE_OFFSET` is a walk-forward table in probability points: offset = Σ(y − p_normal)/(n + 300) over strictly earlier dates, legs with 1.5 ≤ k ≤ 2.25. Only **negative** values enter `p_use` (through `p_model_now`). Positive values are reported in the shadow field `p_model_side` and never raise `p_use`. Every key not listed is 0.

| Sport, family | up (NO Over side) | dn (NO Under / YES floor side) |
|---|---:|---:|
| NFL total | −0.0094 | +0.0150 |
| NFL team_total | −0.0074 | +0.0102 |
| NHL total | −0.014 | +0.009 |
| NHL team_total | −0.011 | +0.017 |
| NCAAB total | −0.003 | +0.008 |

`MIN_K` (the distance below which a booster is tagged `WARN_MIN_K_SIDE`, shadow only): 2.0σ on the up side of NFL and NHL totals and team totals; 1.5σ everywhere else. The first draft of the port used −0.025 and 2.25σ for NFL totals, taken from the 2024–26 sample (P6); the long sample cut the NFL up-side gap from −2.54 pp to −0.94 pp, so those values were replaced.

## Traps and known gaps

1. **Half-cent steam.** A mid is a half-cent grid, so `(Δmid × 100) | round` turns a 1.5c move into 2. P16 and the port use `(Δmid × 200) | round` with thresholds ±4. P11's `ask_steam` label still uses ×100 rounding (a 1.5c drop counts as steam); it fired on 4 of 1,940 transitions, so no reported share moves.
2. **NHL team-total mean** uses margin = 3.6 × (home win probability − 0.5), a design approximation, because the NHL puck line is ±1.5 and carries no expected margin.
3. **Sealed outcomes.** Pool rows with lead ≤ 0 are in play. They were excluded from the price-path passes (P11, P13, P15) so that Dec 27+ in-game prices, which proxy outcomes, were never read as paths. P9 and P12 only count them.
4. **`game_total` kind missed by P9.** The pools carry kind `game_total` (683 rows in 126 builds; leg types `game_total_no` and `tail_total_no`), and P9's `bst` tests `total`. Those legs were not counted in `boost` and were not held to one booster per game; 91 rows in 52 builds pass the P9 `ok` filter. PASS counts and reachable multiples in `builds874.jsonl` are therefore an upper bound in those builds. The port maps `game_total` to the total family.
5. **`model+sharp` prob source dropped by P2.** P2 keeps `best_p` only for `model` or `sharp`, so `model+sharp` rows are scored on the mid alone, and P12/P13 (`.ps == "sharp"`) leave them out. The port accepts all three.
6. **P9 is not the full lsr874 gate.** It has no trusted-start check (rows with a Kalshi occurrence start can PASS), no injury or quote-age check, no side offset and no minimum distance. `unrel` counts every non-`odds_api` start source, including `espn_schedule`.
7. **P11 sees only tickers present in both builds.** A leg that drops out of the next build is not a "lost" transition. The pool's injury, minutes and model fields changed on 0.1% of kept transitions, so "0 of 259 news-linked" has low power: it shows the pool did not see news, not that there was none.
8. **P13 next-step response is exactly 0 in all four sports.** That is plausible (only 2.8% of steps move 1c) but was not re-checked.
9. **P7 offsets pool the four k levels** of one game, so "400 prior legs" is about 100 games per key.
10. The port holds a prop whose `injury_status` is null (None is never healthy). Pools carried a null status on 258 to 1,659 pre-start *PROT rows per day, and no `injury_fetched_at` at all on Dec 26–28, so on those builds every prop would return HOLD.
