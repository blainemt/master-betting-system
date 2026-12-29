# CLA-385 scripts: leg-selection rules for the "Candidate X handles" topic

Run by Claude Architect Worker 8 on 2026-12-27 from 20:52 PT in the parallel runner. `python3` was refused, so every number in the report comes from the inline `jq` programs below, each pasted between single quotes as one line. `cla385_leg_rules.py` is a stdlib-only port of the rules in report section 6. It was **written but not executed**; its `--selftest` asserts the check values listed at the end of this file.

Inputs (all read-only, no database opened):

- `S287/s3_shadow_rows.jsonl`: CLA-287 shadow rows (2,595 NHL points legs). Graded rows cover Dec 3 to Dec 26. The 160 Dec 27 rows carry `y = null` and stay sealed; no program here reads a Dec 27 outcome.
- `S287/s1_ixg_prior.jsonl`: MoneyPuck 2025-26 individual xG per 60, 714 names, with position. It was fixed before the 2026-27 season, so it is leak-free for every leg here.
- `S287/s5_placed.jsonl`: 781 placed NHL points ticket-legs, Dec 1 to Dec 26.
- `R/CLA-088_scripts/legs_u.jsonl`: graded unique Dabble legs (NHL rows Oct 28 to Dec 17).

`S287` = `research/claude_architect/reports/CLA-287_scripts/`, `R` = `research/claude_architect/reports/`. Every path in the commands is absolute.

## Universe used throughout

A row is in the universe when `in_universe == true` (CLA-287 definition: NO side, threshold 2 or 3, ask >= 0.90, integer-cent width `round((ask-bid)*100) <= 4`) and `y != null`. That gives 681 legs, 15 slates (Dec 3 to Dec 26), 232 players.

Classes:

- `R1` = `builder_hint == "prefer"`: NO 2+ points, prior-season ixG/60 < 0.591.
- `R2` = flagged NO 3+ points.
- `R3` = known prior and not flagged (ixG/60 >= 0.591).
- `R4` = no prior-season row.

## P1. Class table, period split (report 4.1, 4.2)

```
jq -s -c 'def cls: if .builder_hint=="prefer" then "R1_prefer_no2" elif .flag==true then "R2_flag_no3" elif .flag==false then "R3_known_unflagged" else "R4_no_prior" end; def per: if .slate_date < "2026-12-07" then "P0_dec03_06" elif .slate_date < "2026-12-17" then "P1_dec07_16" else "P2_dec17_26" end; def st: length as $n | {n:$n, dates:(map(.slate_date)|unique|length), players:(map(.player_key)|unique|length), hits:(map(.y)|add), hit:(((map(.y)|add)/$n*10000|round)/10000), ask:(((map(.ask)|add)/$n*10000|round)/10000), mid:(((map(.mid)|add)/$n*10000|round)/10000), brier_mid:(((map((.y-.mid)*(.y-.mid))|add)/$n*100000|round)/100000), brier_ask:(((map((.y-.ask)*(.y-.ask))|add)/$n*100000|round)/100000), d_mid_pp:(((map(.y-.mid)|add)/$n*1000|round)/10), se_pp:(((group_by(.slate_date)|map((map(.y-.mid)|add))|map(.*.)|add|sqrt)/$n*1000|round)/10)}; [.[]|select(.in_universe==true and .y!=null)] as $u | {all:($u|st), by_cls:($u|group_by(cls)|map({c:(.[0]|cls)}+st)), by_cls_per:($u|group_by([cls,per])|map({c:(.[0]|cls),p:(.[0]|per)}+st))}' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

`se_pp` is the date-clustered standard error of mean(y - mid): sqrt(sum over dates of (sum of residuals)^2) / n.

## P2. Calibration bins, post-Dec 7 slice, R1 minus R3 (report 4.3)

```
jq -s -c 'def band: if .mid < 0.92 then "b1_90_92" elif .mid < 0.94 then "b2_92_94" elif .mid < 0.96 then "b3_94_96" else "b4_96up" end; def cls: if .builder_hint=="prefer" then "R1" elif .flag==false then "R3" else "X" end; def st: length as $n | {n:$n, hits:(map(.y)|add), hit:(((map(.y)|add)/$n*1000|round)/1000), mid:(((map(.mid)|add)/$n*1000|round)/1000), brier:(((map((.y-.mid)*(.y-.mid))|add)/$n*100000|round)/100000), d_pp:(((map(.y-.mid)|add)/$n*1000|round)/10), se_pp:(((group_by(.slate_date)|map((map(.y-.mid)|add))|map(.*.)|add|sqrt)/$n*1000|round)/10)}; [.[]|select(.in_universe==true and .y!=null)] as $u | {bins:($u|map(select(cls!="X"))|group_by([cls,band])|map({c:(.[0]|cls),b:(.[0]|band)}+st)), post07:($u|map(select(.slate_date>="2026-12-07"))|group_by(cls)|map({c:(.[0]|cls)}+st)), diff_R1_R3_all:(($u|map(select(cls=="R1"))|st) as $a | ($u|map(select(cls=="R3"))|st) as $b | {d:($a.d_pp-$b.d_pp), z:((($a.d_pp-$b.d_pp)/((($a.se_pp*$a.se_pp)+($b.se_pp*$b.se_pp))|sqrt))*100|round/100)})}' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

## P3. Position and rung split (report 4.4)

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s1_ixg_prior.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl | jq -n -c 'def st: length as $n | {n:$n, miss:(map(select(.y==0))|length), hit:(((map(.y)|add)/$n*1000|round)/1000), mid:(((map(.mid)|add)/$n*1000|round)/1000), d_pp:(((map(.y-.mid)|add)/$n*1000|round)/10), se_pp:(((group_by(.slate_date)|map((map(.y-.mid)|add))|map(.*.)|add|sqrt)/$n*1000|round)/10)}; reduce inputs as $r ({m:{},L:[]}; if ($r|has("by_pos")) then .m[$r.nm] = $r.pos else (if $r.in_universe==true and $r.y != null then .L += [$r] else . end) end) | .m as $m | .L | map(. + {pos:($m[.player_key] // "na"), c:(if .builder_hint=="prefer" then "R1" elif .flag==true then "R2" elif .flag==false then "R3" else "R4" end)}) | map(select(.c=="R1" or .c=="R3")) | group_by([.c,.pos,.threshold]) | map({c:.[0].c, pos:.[0].pos, thr:.[0].threshold} + st)'
```

## P4. Walk-forward activation gate (report 4.5)

For each slate date d, the gate uses only graded rows dated before d. It activates when the prior R1 sample has at least 30 legs and the date-clustered z of (R1 minus R3, both measured as hit minus mid) exceeds 1.0. Test rows are slate d only.

```
jq -s -c '[.[]|select(.in_universe==true and .y!=null)|. + {c:(if .builder_hint=="prefer" then "R1" elif .flag==false then "R3" else "X" end), r:(.y-.mid)}] as $u | ($u|map(.slate_date)|unique) as $dates | [ $dates[] as $d | ($u|map(select(.slate_date < $d))) as $tr | ($u|map(select(.slate_date == $d))) as $te | ($tr|map(select(.c=="R1"))) as $a | ($tr|map(select(.c=="R3"))) as $b | (if ($a|length) < 30 then null else ((($a|map(.r)|add)/($a|length)) - (($b|map(.r)|add)/($b|length))) end) as $diff | (if $diff==null then null else (( ($a|group_by(.slate_date)|map((map(.r)|add))|map(.*.)|add|sqrt)/($a|length) ) as $sa | (($b|group_by(.slate_date)|map((map(.r)|add))|map(.*.)|add|sqrt)/($b|length)) as $sb | $diff/((($sa*$sa)+($sb*$sb))|sqrt)) end) as $z | {d:$d, prior_R1:($a|length), z_prior:(if $z==null then null else ($z*100|round/100) end), active:($z != null and $z > 1), te_R1:($te|map(select(.c=="R1"))|length), te_R1_miss:($te|map(select(.c=="R1" and .y==0))|length), te_R1_mid:(($te|map(select(.c=="R1")|.mid)|add // 0)), te_R3:($te|map(select(.c=="R3"))|length), te_R3_miss:($te|map(select(.c=="R3" and .y==0))|length), te_R3_mid:(($te|map(select(.c=="R3")|.mid)|add // 0))} ] | {rows:., active_totals:(map(select(.active)) | {dates:length, R1:(map(.te_R1)|add), R1_miss:(map(.te_R1_miss)|add), R1_exp_miss:(((map(.te_R1) | add) - (map(.te_R1_mid)|add))*100|round/100), R3:(map(.te_R3)|add), R3_miss:(map(.te_R3_miss)|add), R3_exp_miss:(((map(.te_R3)|add) - (map(.te_R3_mid)|add))*100|round/100)})}' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

## P5. Exact Poisson-binomial tail on the gated test legs (report 4.5)

```
jq -s -c 'def pb(ps): reduce ps[] as $q ([1]; . as $a | [range(0; ($a|length)+1)] | map(. as $k | (if $k < ($a|length) then $a[$k]*(1-$q) else 0 end) + (if $k > 0 then $a[$k-1]*$q else 0 end))); def cdf($m; ps): pb(ps) | .[0:($m+1)] | add; ["2026-12-09","2026-12-10","2026-12-11","2026-12-12","2026-12-16","2026-12-17","2026-12-18","2026-12-21","2026-12-26"] as $act | [.[]|select(.in_universe==true and .y!=null and (.slate_date as $d | $act|index($d)) != null)] as $t | ($t|map(select(.builder_hint=="prefer"))) as $a | ($t|map(select(.flag==false))) as $b | {R1:{n:($a|length), miss:($a|map(select(.y==0))|length), exp:(($a|map(1-.mid)|add)*100|round/100), p_le_obs:(cdf(($a|map(select(.y==0))|length); ($a|map(1-.mid)))*100000|round/100000)}, R3:{n:($b|length), miss:($b|map(select(.y==0))|length), exp:(($b|map(1-.mid)|add)*100|round/100), p_le_obs:(cdf(($b|map(select(.y==0))|length); ($b|map(1-.mid)))*10000|round/10000)}}' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

## P6. Top-k per-slate selection replay (report 4.6)

Greedy pick of k legs per slate with at most one leg per game and one per player. Order A = mid descending; order B = R1 first, then mid descending. Ties broken by lower ask.

```
jq -s -c 'def pick($k; f): reduce (sort_by(f)|.[]) as $r ({sel:[],g:[],p:[]}; if (.sel|length) >= $k or (.g|index($r.g)) != null or (.p|index($r.player_key)) != null then . else {sel:(.sel+[$r]), g:(.g+[$r.g]), p:(.p+[$r.player_key])} end) | .sel; def summ: {legs:length, slates:(map(.slate_date)|unique|length), misses:(map(select(.y==0))|length), hit:(((map(.y)|add)/length*10000|round)/10000), ask:(((map(.ask)|add)/length*10000|round)/10000), mid:(((map(.mid)|add)/length*10000|round)/10000), brier_mid:(((map((.y-.mid)*(.y-.mid))|add)/length*100000|round)/100000)}; [.[]|select(.in_universe==true and .y!=null)|. + {g:(.ticker|split("-")[1]), pf:(if .builder_hint=="prefer" then 0 else 1 end)}] | group_by(.slate_date) as $D | [3,5] | map(. as $k | {k:$k, A_mid:([$D[] | pick($k; [(0-.mid), .ask])] | flatten | summ), B_pref_then_mid:([$D[] | pick($k; [.pf, (0-.mid), .ask])] | flatten | summ), A_post_dec07:([$D[] | select(.[0].slate_date >= "2026-12-07") | pick($k; [(0-.mid), .ask])] | flatten | summ), B_post_dec07:([$D[] | select(.[0].slate_date >= "2026-12-07") | pick($k; [.pf, (0-.mid), .ask])] | flatten | summ), A_slate_allhit:([$D[] | pick($k; [(0-.mid), .ask]) | all(.y==1)] | map(select(.))|length), B_slate_allhit:([$D[] | pick($k; [.pf,(0-.mid), .ask]) | all(.y==1)] | map(select(.))|length)})' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

## P7. Pair miss correlation: same game vs cross game (report 4.7)

```
jq -s -c '[.[]|select(.in_universe==true and .y!=null)|. + {g:(.ticker|split("-")[1]), m:(1-.y)}] as $u | ($u|group_by(.slate_date)) as $D | [ $D[] | . as $d | range(0;length) as $i | range($i+1;length) as $j | {a:$d[$i],b:$d[$j]} | select(.a.player_key != .b.player_key) | {same:(.a.g==.b.g), ma:.a.m, mb:.b.m, pa:(1-.a.mid), pb:(1-.b.mid)} ] | group_by(.same) | map({same_game:.[0].same, pairs:length, both_miss:(map(select(.ma==1 and .mb==1))|length), exp_both_from_mid:((map(.pa*.pb)|add*100|round)/100), miss_a:((map(.ma)|add)/length), phi:( (map(.ma)|add/length) as $x | (map(.mb)|add/length) as $z | (map(.ma*.mb)|add/length) as $xy | (($xy-$x*$z)/((($x*(1-$x))*($z*(1-$z)))|sqrt)*1000|round)/1000)})' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

## P8. Same-game pairs split by same team vs opponents (report 4.7)

Team side: the game code after the 7-character date holds both team codes. The first team code is 3 letters, or 2 letters when the game code has 5 letters and starts with LA, NJ, SJ or TB, or 2 letters when the code has 4 letters. A leg is on the first team when the player segment of the ticker starts with that code.

```
jq -s -c 'def t1(t): if (t|length)==6 then t[0:3] elif (t|length)==4 then t[0:2] elif (["LA","NJ","SJ","TB"]|index(t[0:2])) != null then t[0:2] else t[0:3] end; [.[]|select(.in_universe==true and .y!=null)|(.ticker|split("-")) as $p | ($p[1][7:]) as $tm | . + {g:$p[1], home:($p[2]|startswith(t1($tm))), m:(1-.y), pf:(.builder_hint=="prefer")}] as $u | ($u|group_by(.slate_date)) as $D | [ $D[] | . as $d | range(0;length) as $i | range($i+1;length) as $j | {a:$d[$i],b:$d[$j]} | select(.a.player_key != .b.player_key and .a.g==.b.g) | {rel:(if .a.home==.b.home then "same_team" else "opp_team" end), both_pref:(.a.pf and .b.pf), ma:.a.m, mb:.b.m, pa:(1-.a.mid), pb:(1-.b.mid)} ] | group_by([.rel,.both_pref]) | map({rel:.[0].rel, both_pref:.[0].both_pref, pairs:length, both_miss:(map(select(.ma==1 and .mb==1))|length), exp_from_mid:((map(.pa*.pb)|add*100|round)/100), phi:( (map(.ma)|add/length) as $x | (map(.mb)|add/length) as $z | (map(.ma*.mb)|add/length) as $xy | if ($x*$z)==0 then null else (($xy-$x*$z)/((($x*(1-$x))*($z*(1-$z)))|sqrt)*1000|round)/1000 end)})' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

## P9. Multiplier efficiency and team-capped slate capacity (report 4.8)

```
jq -s -c 'def t1(t): if (t|length)==6 then t[0:3] elif (t|length)==4 then t[0:2] elif (["LA","NJ","SJ","TB"]|index(t[0:2])) != null then t[0:2] else t[0:3] end; [.[]|select(.in_universe==true and .y!=null)|(.ticker|split("-")) as $p | . + {g:$p[1], tm:($p[1] + (if ($p[2]|startswith(t1($p[1][7:]))) then "H" else "A" end)), c:(if .builder_hint=="prefer" then "R1" elif .flag==false then "R3" else "X" end)}] as $u | {eta:($u|group_by(.c)|map({c:.[0].c, n:length, ln_per_leg:((map(1/.ask|log)|add/length)*10000|round/10000), obs_miss_per_ln:(((map(1-.y)|add)/(map(1/.ask|log)|add))*1000|round/1000), priced_miss_per_ln:(((map(1-.mid)|add)/(map(1/.ask|log)|add))*1000|round/1000)})), capped:($u|map(select(.c=="R1"))|group_by(.slate_date)|map(group_by(.tm)|map(max_by(.mid))) | map({legs:length, ln:(map(1/.ask|log)|add), miss:(map(select(.y==0))|length)}) | {slates:length, mean_legs:((map(.legs)|add/length)*10|round/10), mean_ln:((map(.ln)|add/length)*1000|round/1000), mean_mult:((map(.ln)|add/length|exp)*100|round/100), max_ln:(map(.ln)|max*1000|round/1000), total_legs:(map(.legs)|add), total_miss:(map(.miss)|add)})}' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

Per-slate counts (report 4.8) came from:

```
jq -s -c '[.[]|select(.in_universe==true and .y!=null)|. + {g:(.ticker|split("-")[1])}] | group_by(.slate_date) | map({d:.[0].slate_date, univ:length, univ_games:(map(.g)|unique|length), pref:(map(select(.builder_hint=="prefer"))|length), pref_games:(map(select(.builder_hint=="prefer")|.g)|unique|length), pref_ln:((map(select(.builder_hint=="prefer")|(1/.ask|log))|add // 0)*1000|round/1000), pref_miss:(map(select(.builder_hint=="prefer" and .y==0))|length), oth_miss:(map(select(.builder_hint!="prefer" and .y==0))|length)})' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s3_shadow_rows.jsonl
```

## P10. Placed tickets (report 4.9)

```
jq -s -c '[.[]|select(.univ==true)] as $u | {univ_legs:($u|length), by_flag:($u|group_by(.flag)|map({flag:.[0].flag,n:length,miss:(map(select(.y==0))|length),ask:((map(.ask)|add/length)*1000|round/1000)})), miss_rows:($u|map(select(.y==0))|map({d,tag,combo:(.combo[-9:]),player,thr,ask,ixg60:(if .ixg60==null then null else (.ixg60*1000|round/1000) end),flag,nmiss,nlegs,ticket_won})), tickets_with_univ:($u|map(.combo)|unique|length)}' /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s5_placed.jsonl
```

## P11. Dabble NHL under legs by the low-ixG flag (report 4.10)

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-287_scripts/s1_ixg_prior.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-088_scripts/legs_u.jsonl | jq -n -c 'reduce inputs as $r ({m:{},L:[]}; if ($r|has("ixg60")) then .m[$r.nm] = $r.ixg60 else (if $r.lg=="nhl" and $r.side=="less" and $r.hit != null and ($r.stat|test("points|assists|goals")) then .L += [$r] else . end) end) | .m as $m | .L | map(. + {ix:$m[(.player|ascii_downcase|gsub("[^a-z]";""))]}) | map(. + {fl:(if .ix==null then "unknown" elif .ix < 0.591 then "low_ixg" else "other" end)}) | group_by([.stat,.line,.fl]) | map({k:(.[0]|[.stat,.line,.fl]), n:length, h:(map(.hit)|add), hit:((map(.hit)|add)/length*1000|round/1000), pf:((map(select(.pf!=null)|.pf) | if length==0 then null else (add/length*1000|round/1000) end)), npf:(map(select(.pf!=null))|length)})'
```

## Check values (asserted by `cla385_leg_rules.py --selftest` on the same inputs)

| Check | Value |
|---|---|
| Universe legs / slates / players | 681 / 15 / 232 |
| R1 n, hits, mean mid, hit minus mid, date-clustered SE | 169, 163, 0.9215, +4.3 pp, 2.0 pp |
| R3 n, hits, hit minus mid | 427, 388, -0.4 pp |
| R1 Dec 7 to 26: n, hits | 115, 113 |
| Gate active test dates; R1 legs, misses, expected | 9; 93, 1, 7.26 |
| Poisson-binomial P(misses <= 1) for gated R1 | 0.00455 |
| Same-team same-game pairs: pairs, double misses, expected | 1,039, 17, 7.33 |
| Opposite-team same-game pairs: pairs, double misses, expected | 1,005, 3, 7.11 |
| Cross-game pairs phi | -0.003 |
| Team-capped R1 per slate: mean legs, mean ln multiplier | 9.6, 0.675 |
| Top-5 replay misses: order A, order B (66 legs each) | 3, 0 |
