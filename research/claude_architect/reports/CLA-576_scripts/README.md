# CLA-576 scripts: follow-through on CLA-550 (all-sport booster engine)

Research only. Nothing here places a bet, sends or accepts an RFQ, opens any SQLite database,
reads `-wal`/`-shm` files or touches production code. No result for a game dated 2026-12-27 or
later is read: every program filters `d < "2026-12-27"` or uses inputs that end on 2026-12-26.

`python3` was refused in this runner on December 28, 2026 (02:41 PT), so every number came from
inline `jq` (02:41–02:50 PT). `cla576_booster_engine_v2.py` and its tests have **never been executed**.
`--slurpfile` is also refused ("dangerous flags"), so joins stream several files into one
`jq -n 'reduce inputs …'` and dispatch on a field only one file has (`ou` for NBA games, `gid` for NHL games).

## Inputs (all reused, read-only)

| File | Use |
|---|---|
| `../CLA-295_scripts/wf_plc.jsonl` | 7,272 placed unique Kalshi legs (Nov 8 – Dec 26) |
| `../CLA-085_scripts/nba_feat.jsonl` | 344 NBA 2026-27 games with close `ou`, home handicap `sp`, finals `hs`/`as` (to Dec 25; Nov 22, Dec 23 and Dec 26 games absent) |
| `../CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl` | 4,535 NHL finals 2023-24 to Dec 22, 2026 (`tot` = `hg + ag`, includes the OT/shootout winner's goal) |
| `../CLA-550_scripts/a3_games_unified.jsonl` | 18,178 games across the six sports `{sp, d, L, T, r}` |
| `../CLA-269_scripts/shadow_dabble16_replay.jsonl` | 39 Dabble 16-leg replay slips, graded legs, structural-under flag `su` |

## Outputs

| File | Rows | What |
|---|---|---|
| `b0_tt_no_legs.jsonl` | 229 | Placed tail-total NO legs, 82–97c (reproduces CLA-550's 229) |
| `b1_nba_tt_join.jsonl` | 92 | NBA legs joined to close; 59 joined; `line`, `L` (close or team-implied), `sig` (walk-forward SD on strictly earlier games), `k`, `p_norm`, `p_emp`, `T` |
| `b2_nhl_tt_join.jsonl` | 41 | NHL game-total legs; `line`, `T` (36 joined), `p_all`, `p_season`, `p_365` (strictly earlier games) |
| `b3_admission_replay_cells.jsonl` | 28 | CLA-550 admission rules (anchor fix included) replayed on every placed leg, by verdict and sport |
| `b4_sigma_rungs_low_k.jsonl` | 6 | Walk-forward σ-rung base rates at k = 0.5, 0.75, 1.0, 1.25, 1.5, 2.0 |

## Golden values

- b0: 229 legs; KXNHLTOTAL 41 legs, 2 misses, 4.85 expected; KXNBATOTAL 59 legs, 4 misses, 7.3 expected.
- b1: 59 joined; hit 0.9322, ask 0.8758, p_norm 0.8623, p_emp 0.8668; Brier ask 0.0636, Normal 0.0669, empirical 0.0658; k median 1.088; outcome check 0 mismatches.
- b2: 41 legs, 36 joined, 0 outcome mismatches; Brier ask 0.0532, p_365 0.0516; line 9.5: 17 legs, ask 0.9094, base 0.9241, 0 misses.
- Pooled NBA (joined) + NHL: 100 legs, 70 games, 6 misses against 12.2 expected; ΔBrier(base − ask) +0.00062 (SE 0.00439, z 0.14); 50/50 blend −0.00063 (z −0.29).
- b3: admitted boosters n 3,085, +0.8 pp (z 1.35); blocked `*PROT` YES under 96c n 699, −6.7 pp (z −3.45); admitted `*PROT` YES 96c+ 90 of 90 (P(all hit at ask) 0.0948).
- b4: k = 1.5 / 2.0 reproduce CLA-550 P3 (NBA 0.947 / 0.981; NHL 0.927 / 0.952; MLB 0.916 / 0.958; CLA-550 printed MLB 1.5 as 0.915).
- Parity: odd final totals NHL 0.683, MLB 0.592, NFL 0.527, NCAAF 0.527, NCAAB 0.517, NBA 0.506.

## Programs (paste between single quotes; absolute paths)

**b0** (`jq -c … wf_plc.jsonl > b0_tt_no_legs.jsonl`):
```
select(.kind=="leg" and .sd=="no" and (.t|split("-")[0]|test("TOTAL")) and .a>=0.82 and .a<=0.97 and .cls!="prop_no_ceiling" and .cls!="prot_floor_yes" and .cls!="std_prop_yes") | {t,sp,cls,gk,a,y,d}
```

**b1** (`cat nba_feat.jsonl b0_tt_no_legs.jsonl | jq -n -c '…' > b1_nba_tt_join.jsonl`). Kalshi strike suffix N means "Over N − 0.5". Kalshi game key = date + away + home. `sp` in `nba_feat` is the home handicap (mean of margin + sp is −0.10 on 344 games), so the home implied total is (ou − sp)/2:
```
def kd: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}; def tm: ({"NYK":"NY","GSW":"GS","SAS":"SA","NOP":"NO","UTA":"UTAH","WAS":"WSH"}[.] // .); def phi: (1 + ((. / (2|sqrt))|erf))/2; def dn: strptime("%Y-%m-%d")|mktime/86400|floor; def sd: (add/length) as $m | (map((.-$m)*(.-$m))|add/(length-1)|sqrt); reduce inputs as $r ({g:[],l:[]}; if ($r|has("ou")) then .g += [$r] else .l += [$r] end) | .g as $G | .l[] | select(.sp=="nba") | (.t|split("-")) as $p | select($p[0]=="KXNBATOTAL" or $p[0]=="KXNBATEAMTOTAL") | .gk as $k | ("20"+$k[0:2]+"-"+kd[$k[2:5]]+"-"+$k[5:7]) as $ds | ($ds|dn) as $dd | ($k[7:10]|tm) as $A | ($k[10:13]|tm) as $H | ([$G[] | select(.a==$A and .h==$H and (((.d|dn) - $dd)|fabs) <= 1)] | first) as $m | ([$G[] | select(.ou!=null and .sp!=null and ((.d|dn) < $dd))]) as $E | if $m==null or $m.ou==null then . + {join:false} else (if $p[0]=="KXNBATOTAL" then {kind:"game", line:(($p[2]|tonumber)-0.5), L:$m.ou, R:($E|map(.total-.ou)), T:$m.total} else ($p[2][0:3]|tm) as $tc | ($tc==$H) as $ish | {kind:"team", line:(($p[2][3:]|tonumber)-0.5), L:(if $ish then ($m.ou-$m.sp)/2 else ($m.ou+$m.sp)/2 end), R:($E|map(.hs-(.ou-.sp)/2, .as-(.ou+.sp)/2)), T:(if $ish then $m.hs else $m.as end)} end) as $x | ($x.R|sd) as $s | (($x.line-$x.L)/$s) as $kk | . + {join:true, kind:$x.kind, line:$x.line, L:$x.L, T:$x.T, n_prior:($E|length), sig:($s*100|round/100), k:($kk*1000|round/1000), p_norm:($kk|phi), p_emp:(($x.R|map(select(. < ($x.line-$x.L)))|length) / ($x.R|length))} end
```

**b2** (`cat g_hist.jsonl g_2026.jsonl b0_tt_no_legs.jsonl | jq -n -c '…' > b2_nhl_tt_join.jsonl`):
```
def kd: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}; def tm: ({"LAK":"LA","SJS":"SJ","NJD":"NJ","TBL":"TB"}[.] // .); def dn: strptime("%Y-%m-%d")|mktime/86400|floor; reduce inputs as $r ({g:[],l:[]}; if ($r|has("gid")) then .g += [$r] else .l += [$r] end) | (.g|map(. + {dd:(.d|dn), key:((.a|tm)+(.h|tm))})) as $G | .l[] | select(.sp=="nhl" and (.t|startswith("KXNHLTOTAL-"))) | .gk as $k | ("20"+$k[0:2]+"-"+kd[$k[2:5]]+"-"+$k[5:7]|dn) as $dd | ((.t|split("-")[2]|tonumber)-0.5) as $line | ([$G[]|select(.key==$k[7:] and ((.dd-$dd)|fabs)<=1)]|first) as $m | ([$G[]|select(.dd < $dd)]) as $E | ($E|map(select(.d >= "2026-09-01"))) as $S | ($E|map(select(.dd >= $dd-365))) as $Y | . + {line:$line, T:($m.tot // null), join:($m!=null), n_all:($E|length), n_season:($S|length), p_all:(($E|map(select(.tot < $line))|length)/($E|length)), p_season:(($S|map(select(.tot < $line))|length)/(if ($S|length)>0 then ($S|length) else 1 end)), p_365:(($Y|map(select(.tot < $line))|length)/($Y|length)), mean_season:(if ($S|length)>0 then ($S|map(.tot)|add/length) else null end)}
```

**Pooled Brier test** (`cat b1_nba_tt_join.jsonl b2_nhl_tt_join.jsonl | jq -s -c '…'`). Trap: `add|sqrt/length` divides by the absolute value of the number, not the row count; bind `length as $n` first.
```
def r: .*100000|round/100000; def cl(f): length as $n | (map(f)|add/$n) as $m | (group_by(.gk)|map((map(f - $m)|add)|.*.)|add|sqrt/$n) as $se | {d:($m|r), se:($se|r), z:(if $se>0 then ($m/$se*100|round/100) else null end)}; map(select(.sp=="nhl" or .join)) | map(. + {pb:(if .sp=="nba" then .p_emp else .p_365 end)}) | map(. + {dB:((.y-.pb)*(.y-.pb) - (.y-.a)*(.y-.a)), dM:((.y-((.a+.pb)/2))*(.y-((.a+.pb)/2)) - (.y-.a)*(.y-.a)), g:(.pb-.a), e:(.y-.a)}) | {all:{n:length, G:(map(.gk)|unique|length), miss:(map(1-.y)|add), exp:(map(1-.a)|add|.*10|round/10), base:cl(.dB), blend:cl(.dM)}, by:(group_by(.sp)|map({sp:.[0].sp, n:length, base:cl(.dB), blend:cl(.dM)})), slope:((map(.g*.e)|add)/(map(.g*.g)|add)|.*1000|round/1000), halves:(sort_by(.d) | [.[0:(length/2|floor)], .[(length/2|floor):]] | map({from:(.[0].d), to:(.[-1].d), n:length, miss:(map(1-.y)|add), exp:(map(1-.a)|add|.*10|round/10), base:cl(.dB)}))}
```

**b3 admission replay** (`jq -s -c '…' wf_plc.jsonl > b3_admission_replay_cells.jsonl`): CLA-550 classifier, CLA-550 rules, plus the v2 anchor fix (moneyline YES at 82c+ admitted as a winning-side anchor):
```
def comp: (.t|split("-")[0]) as $s | if .cls=="prot_floor_yes" then "B4_prot_yes" elif .cls=="prop_no_ceiling" then "B3_prop_no" elif .cls=="std_prop_yes" then "B5_unprot_yes" elif ($s|test("TOTAL")) then (if .sd=="no" then "B1_total_no" else "B1y_total_yes" end) elif ($s|test("SPREAD")) then (if .sd=="no" then "B2_spread_no" else "B2y_spread_yes" end) else "B0_ml_"+.sd end; def verdict: .bc as $c | if .sp=="ncaab" then "block_ncaab" elif $c=="B5_unprot_yes" then "block_unprot_yes" elif $c=="B4_prot_yes" then (if .a>=0.96 then "admit_prot96" else "block_prot_u96" end) elif ($c=="B1_total_no" or $c=="B3_prop_no") then (if .a>=0.82 and .a<=0.97 then "admit_booster" elif .a>0.97 then "watch_98plus" else "block_under82" end) elif $c=="B0_ml_yes" then (if .a>=0.82 then "admit_anchor_ml" else "block_ml_under82" end) else "shadow_class" end; def cell: length as $n | (map(.y-.a)|add/$n) as $m | (group_by(.gk)|map((map(.y-.a-$m)|add)|.*.)|add|sqrt/$n) as $se | {n:$n, hit:(map(.y)|add/$n*1000|round/1000), ask:(map(.a)|add/$n*1000|round/1000), gap_pp:($m*1000|round/10), se_pp:($se*1000|round/10), z:(if $se>0 then ($m/$se*100|round/100) else null end)}; map(select(.kind=="leg" and .d < "2026-12-27")) | map(. + {bc:comp}) | map(. + {v:verdict}) | [ (group_by(.v)|map({sp:"ALL", v:.[0].v} + cell)), (group_by([.sp,.v])|map(select(length>=20))|map({sp:.[0].sp, v:.[0].v} + cell)) ] | flatten | .[]
```

**b4 low-k σ rungs** (`jq -s -c '…' a3_games_unified.jsonl > b4_sigma_rungs_low_k.jsonl`); σ from strictly earlier dates, burn-in 200 games (80 NBA/NCAAF); NHL residual is T minus the expanding mean of T:
```
def ks: [0.5,0.75,1.0,1.25,1.5,2.0]; map(select(.d < "2026-12-27" and .T != null and (.sp=="nhl" or .L != null))) | group_by(.sp) | map(.[0].sp as $sp | (if $sp=="nba" or $sp=="ncaaf" then 80 else 200 end) as $burn | sort_by(.d) | group_by(.d) | reduce .[] as $day ({n:0,s:0,q:0,c:{},m:0}; . as $S | (if $sp=="nhl" then {mu:($S.s/(if $S.n>0 then $S.n else 1 end))} else {mu:0} end) as $M | (if $S.n > 1 then ((($S.q - $S.s*$S.s/$S.n)/($S.n-1))|sqrt) else null end) as $sig | (if $S.n >= $burn and $sig != null then reduce ($day[]) as $g (.c; (if $sp=="nhl" then ($g.T - $M.mu) else $g.r end) as $res | reduce ks[] as $k (.; .[($k|tostring)] = ((.[($k|tostring)] // {n:0,no:0,yes:0}) | .n += 1 | .no += (if $res < $k*$sig then 1 else 0 end) | .yes += (if $res > -$k*$sig then 1 else 0 end)))) else .c end) as $c | .c = $c | .m += (if $S.n >= $burn then ($day|length) else 0 end) | reduce ($day[]) as $g (.; (if $sp=="nhl" then $g.T else $g.r end) as $v | .n += 1 | .s += $v | .q += $v*$v)) | {sp:$sp, scored:.m, sig_last:((((.q - .s*.s/.n)/(.n-1))|sqrt)*100|round/100), rates:(.c|to_entries|map({k:.key, no:(.value.no/.value.n*1000|round/1000), yes:(.value.yes/.value.n*1000|round/1000)}))}) | .[]
```

**NHL line table by season** (`cat g_hist.jsonl g_2026.jsonl | jq -s -c '…'`):
```
map(select(.d < "2026-12-27")) | group_by(.s) | map(. as $G | {s:$G[0].s, n:($G|length), mean:($G|map(.tot)|add/length*100|round/100), ot_share:($G|map(select(.ot or .so))|length/($G|length)*1000|round/1000), lines:([6.5,7.5,8.5,9.5,10.5,11.5]|map(. as $L | {L:$L, p_no:(($G|map(select(.tot < $L))|length)/($G|length)*1000|round/1000)}))}) | .[]
```

**NHL 9.5 drift by window** (`jq -s -c '…' g_2026.jsonl`; golden: Sep 29 – Nov 26 0.930 on 399 games, Nov 27 – Dec 21 0.911 on 190, Dec 8 – 22 0.922 on 115). Trap: `map(select(…))|length/(length)` is always 1; bind the subset first.
```
[["2026-11-27","2026-12-21"],["2026-12-08","2026-12-22"],["2026-09-29","2026-11-26"]] as $W | . as $G | $W | map(. as $w | ($G|map(select(.d >= $w[0] and .d <= $w[1]))) as $S | {from:$w[0], to:$w[1], n:($S|length), p_le9:(($S|map(select(.tot <= 9))|length)/($S|length)*1000|round/1000), p_le8:(($S|map(select(.tot <= 8))|length)/($S|length)*1000|round/1000)}) | .[]
```

**Parity and tail mass** (`jq -s -c '…' a3_games_unified.jsonl`):
```
map(select(.d < "2026-12-27" and .T != null)) | group_by(.sp) | map(. as $G | ($G|length) as $n | {sp:$G[0].sp, n:$n, odd_share:(($G|map(select((.T % 2) == 1))|length)/$n*1000|round/1000)}) | .[]
```
```
map(select(.d < "2026-12-27" and .T != null and (.sp=="mlb" or .sp=="nhl"))) | group_by(.sp) | map(. as $G | ($G|length) as $n | {sp:$G[0].sp, n:$n, mass:([range(5;16)]|map(. as $t | {t:$t, p:(($G|map(select(.T==$t))|length)/$n*1000|round/1000), cdf:(($G|map(select(.T <= $t))|length)/$n*1000|round/1000)})), halves:($G|sort_by(.d)|[.[0:($n/2|floor)], .[($n/2|floor):]]|map(. as $H | {from:$H[0].d, odd:(($H|map(select((.T%2)==1))|length)/($H|length)*1000|round/1000)}))}) | .[]
```

**Dabble structural unders by half and stat** (`jq -s -c '…' shadow_dabble16_replay.jsonl`); SE clustered by slate date:
```
def r3: .*1000|round/1000; def cell: length as $n | (map(.y - .p)|add/$n) as $m | (group_by(.date)|map((map(.y-.p-$m)|add)|.*.)|add|sqrt/$n) as $se | {n:$n, D:(map(.date)|unique|length), hit:(map(.y)|add/$n|r3), p:(map(.p)|add/$n|r3), gap_pp:($m*1000|round/10), se_pp:($se*1000|round/10), t:(if $se>0 then ($m/$se*100|round/100) else null end)}; [ .[] | select(.built) | .date as $d | .legs[] | select(.y != null) | . + {date:$d} ] | map(select(.date < "2026-12-27")) | (map(.date)|unique) as $D | ($D[($D|length/2|floor)]) as $mid | [ (group_by([.lg,.su])|map({lg:.[0].lg, su:.[0].su, half:"all"} + cell)), (map(select(.lg=="nhl" and .su==1)) | group_by(.date < $mid) | map({lg:"nhl", su:1, half:(if .[0].date < $mid then "first" else "second" end), from:(map(.date)|min), to:(map(.date)|max)} + cell)), (map(select(.lg=="nhl" and .su==1)) | group_by(.stat)|map({lg:"nhl", su:1, stat:.[0].stat, side:(map(.side)|unique)} + cell)) ] | flatten | .[]
```

## Traps met

- `--slurpfile` is refused; stream files into `jq -n 'reduce inputs …'` instead.
- Redirecting to `/tmp` inside a compound command is refused; write into this folder with absolute paths.
- `add|sqrt/length` silently divides by the number itself (jq `length` of a number is its absolute value). The first pooled run printed SE ≈ 2.3 for that reason.
- An object value containing `>` must be parenthesised (`above:(.p > .a)`).
- `nba_feat.jsonl` lacks the Nov 22, Dec 23 and Dec 26 slates, so 33 of 92 NBA game/team tail-total legs do not join (Nov 22: 8 legs, 2 misses, 0.9 expected; Dec 23: 22 legs, 0 misses, 3.0 expected; Dec 26: 3 legs, 0 misses, 0.2 expected). `g_2026.jsonl` ends Dec 22 (5 of 41 NHL legs do not join; their outcomes `y` are still used, and base rates use only earlier games).
