# CLA-675 scripts (inline jq; follow-through on CLA-645)

Report: `../cla-675_live_and_sharp_market_integration_follow_through_on_report_c.md`. Research only. No SQLite opened, no RFQ, no order, no daemon touched, no production code edited. `python3 -c` needed approval in this runner, so every number comes from inline `jq`. `gate675.py` is a prototype that was **not executed**.

Holdout: the path extract keeps only tracker rows whose tip is before `2026-12-27T00:00` (local time parsed as Z, epoch 1798329600). Outcomes come only from `CLA-637_scripts/legs637.jsonl`, which ends on Dec 26. I read no Dec 27+ result.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-675_scripts`. Type paths out in full when re-running (the runner refuses shell variables).

## Files

| File | Rows | What |
|---|---:|---|
| `paths_raw.jsonl` | 32,773 | One row per tracker leg with tip before Dec 27: `l, s, mk, g, tm, pl, tip`, and `q` = every pre-tip quote as `[t, ask, bid, cal_p, injury, proj_min, model_generated]` (time-sorted) |
| `paths.jsonl` | 32,356 | Plus outcome `y` and date `d` (NBA 15,312 / NCAAB 14,615 / NHL 2,429; Dec 3–26; 218,813 quotes, mean 6.8 per leg) |
| `q1_staleness_curve.json` | 6 | 90c+ clean screen quotes by screen age (time to the last quote) |
| `q2_drop_hazard_by_lead.json` | 20 | ≥2c down-move hazard per leg-hour by time to tip, consecutive quote pairs |
| `q3_nba_news_first_last.json` | 8 | NBA player legs: own-status and `proj_min` change between first and last quote |
| `q4_last_move_and_path_dip.json` | 13 | Last-interval move and path-dip cells against the place mid |
| `q4b_fresh_drop_wf.json` | 4 | Fresh last-interval drop, train/test split |
| `q5_model_vs_mid_brier.json` | 6 | Paired Brier, `cal_p` and `model_p` against the mid, game-clustered |
| `q6_staleness_wf.json`, `q6b_staleness_wf_se.json` | 8 + 8 | Staleness curve split Dec 3–16 / Dec 17–26 with clustered SEs (`q6` `ag_se` column is wrong: divided by games; use `q6b`) |
| `q7_width_band_placer_gap.json` | 9 | 90c+ last-quote legs by width band and ask-vs-mid floor |
| `q8_yes_floor_96_band_at_place.json` | 7 | Player YES floors by 96c band at screen and at placement (standard twins) |
| `q9_mid_calibration_by_lead.json`, `q9b_overnight_mid_wf.json` | 18 + 2 | Mid calibration by time to tip; overnight cell walk-forward |

## Programs (verbatim, one line each)

**E0 path extract**
```
jq -c 'select(.ask != null and .bid != null and .tip != null and .logged_at != null) | ((.logged_at[0:19]+"Z")|fromdateiso8601) as $t | ((.tip[0:19]+"Z")|fromdateiso8601) as $tip | select($t < $tip and $tip < 1798329600) | {l:.leg, s:.sport, mk:.market, g:.game_id, tm:.team, pl:.player, tip:$tip, t:$t, a:.ask, b:.bid, c:.cal_p, inj:.injury, pm:.proj_min, mg:(if .model_generated == null then null else (((.model_generated[0:19]+"Z")|fromdateiso8601) - 28800) end)}' /workspace/master-betting/research/forward_tracker/log.jsonl | jq -s -c 'group_by(.l) | map(sort_by(.t) | {l:.[0].l, s:.[0].s, mk:.[0].mk, g:.[0].g, tm:.[0].tm, pl:.[0].pl, tip:.[0].tip, q:map([.t,.a,.b,.c,.inj,.pm,.mg])}) | .[]' > S/paths_raw.jsonl
```

**E1 outcome join**
```
cat R/CLA-637_scripts/legs637.jsonl S/paths_raw.jsonl | jq -n -c 'reduce inputs as $r ({Y:{}, L:[]}; if ($r|has("y")) then .Y[$r.l] = $r.y else .L += [$r] end) | .Y as $Y | .L[] | select($Y[.l] != null) | . + {y:$Y[.l], d:(.tip|todate|.[0:10])}' > S/paths.jsonl
```

**Q1 staleness curve** (clean screen = width ≤ 5c and bid ≥ 0.30, ask 0.90–0.99; one screen quote per leg per age bin, the latest in the bin; placement = last pre-tip quote)
```
jq -s -c 'def bin(g): if g<30 then "a<30m" elif g<60 then "b30-60m" elif g<120 then "c1-2h" elif g<240 then "d2-4h" elif g<480 then "e4-8h" elif g<960 then "f8-16h" else "g16h+" end; def r: (.*10000|round)/10000; [ .[] | . as $L | ($L.q|last) as $z | (($z[1]+$z[2])/2) as $m1 | ($L.q[0:-1] | map(. as $x | {gp:(($z[0]-$x[0])/60), a:$x[1], b:$x[2]}) | map(select(.a>=0.90 and .a<=0.99 and (.a-.b)<=0.0501 and .b>=0.30)) | map(. + {bn:bin(.gp)}) | group_by(.bn) | map(min_by(.gp)) | .[] | {s:$L.s, gm:$L.g, y:$L.y, bn, a0:.a, m0:((.a+.b)/2), m1:$m1}) ] | group_by(.bn) | map((map(select(.m1-.m0 <= -0.02))) as $A | {bn:.[0].bn, n:length, games:(map(.gm)|unique|length), p_against:(($A|length)/length|r), hit:(map(.y)|add/length|r), a0:(map(.a0)|add/length|r), m0:(map(.m0)|add/length|r), m1:(map(.m1)|add/length|r), hit_m_a0:((map(.y-.a0)|add/length)|r), br_screen_mid:(map((.y-.m0)*(.y-.m0))|add/length|r), br_place_mid:(map((.y-.m1)*(.y-.m1))|add/length|r), ag_n:($A|length), ag_hit:(if ($A|length)>0 then ($A|map(.y)|add/length|r) else null end), ag_a0:(if ($A|length)>0 then ($A|map(.a0)|add/length|r) else null end), ag_m1:(if ($A|length)>0 then ($A|map(.m1)|add/length|r) else null end)}) | .[]' S/paths.jsonl > S/q1_staleness_curve.json
```

**Q2 drop hazard by lead** (consecutive pairs, clean 90c+ at the earlier quote)
```
jq -s -c 'def lb(h): if h<1 then "a<1h" elif h<3 then "b1-3h" elif h<6 then "c3-6h" elif h<12 then "d6-12h" elif h<24 then "e12-24h" else "f24h+" end; def r: (.*10000|round)/10000; [ .[] | . as $L | [range(0; ($L.q|length)-1)] | map(. as $i | $L.q[$i] as $x | $L.q[$i+1] as $w | select($x[1]>=0.90 and $x[1]<=0.99 and ($x[1]-$x[2])<=0.0501 and $x[2]>=0.30) | {s:$L.s, lb:lb(($L.tip-$x[0])/3600), hrs:(($w[0]-$x[0])/3600), dm:((($w[1]+$w[2])/2)-(($x[1]+$x[2])/2))}) | .[] ] | (group_by(.lb) | map({grp:"all", lb:.[0].lb, pairs:length, med_gap_h:(map(.hrs)|sort|.[length/2|floor]|r), drops:(map(select(.dm<=-0.02))|length), drop_share:((map(select(.dm<=-0.02))|length)/length|r), drops_per_leg_hour:(((map(select(.dm<=-0.02))|length)/(map(.hrs)|add))|r), mean_abs_dm:(map(if .dm<0 then -.dm else .dm end)|add/length|r)})) + (group_by([.s,.lb]) | map({grp:.[0].s, lb:.[0].lb, pairs:length, drops:(map(select(.dm<=-0.02))|length), drops_per_leg_hour:(((map(select(.dm<=-0.02))|length)/(map(.hrs)|add))|r)})) | .[]' S/paths.jsonl > S/q2_drop_hazard_by_lead.json
```

**Q3 NBA news between first and last quote** (sign +1 for YES, −1 for NO; status severity Not listed 0 < Day-To-Day 1 < Questionable 2)
```
jq -s -c 'def sev(x): if x=="Questionable" then 2 elif x=="Day-To-Day" then 1 else 0 end; def r: (.*10000|round)/10000; [ .[] | select(.s=="nba" and .pl!=null) | . as $L | ($L.q[0]) as $f | ($L.q|last) as $z | select(($f[5]!=null) and ($z[5]!=null) and $f[1]>=0.90 and $f[1]<=0.99 and ($f[1]-$f[2])<=0.0501 and $f[2]>=0.30 and ($L.q|length)>=2) | (if ($L.l|endswith(":yes")) then 1 else -1 end) as $sg | ((($z[5]-$f[5])*$sg)) as $nd | ((sev($z[4])-sev($f[4]))*$sg*-1) as $id | {gm:$L.g, y:$L.y, a0:$f[1], m0:(($f[1]+$f[2])/2), m1:(($z[1]+$z[2])/2), side:(if $sg==1 then "yes" else "no" end), nb:(if $nd>=3 then "min_for>=3" elif $nd<=-3 then "min_against<=-3" elif $nd>=1 then "min_for1-3" elif $nd<=-1 then "min_against-1to-3" else "min_flat" end), ib:(if $id>0 then "status_for" elif $id<0 then "status_against" else "status_same" end)} ] | ((group_by(.nb)|map({k:("pm:"+.[0].nb), R:.})) + (group_by(.ib)|map({k:("inj:"+.[0].ib), R:.})) + (group_by([.side,.nb])|map({k:("pm:"+.[0].side+":"+.[0].nb), R:.}))) | map(.k as $k | .R | {k:$k, n:length, games:(map(.gm)|unique|length), hit:(map(.y)|add/length|r), a0:(map(.a0)|add/length|r), m0:(map(.m0)|add/length|r), m1:(map(.m1)|add/length|r), hit_m_a0:(map(.y-.a0)|add/length|r), hit_m_m1:(map(.y-.m1)|add/length|r), p_against:((map(select(.m1-.m0<=-0.02))|length)/length|r)}) | .[]' S/paths.jsonl > S/q3_nba_news_first_last.json
```
Teammate-vanish count (players whose last tracker quote is more than 90 minutes before their game's last quote): 10 players in 10 games, too few to test. The program is the `reduce` one-liner in the session log; it reads `paths_raw.jsonl` only.

**Q4 last move and path dip** (legs with ≥3 quotes, clean 90c+ last quote)
```
jq -s -c 'def r: (.*10000|round)/10000; def cell(k): {k:k, n:length, games:(map(.gm)|unique|length), hit:(map(.y)|add/length|r), m1:(map(.m1)|add/length|r), a1:(map(.a1)|add/length|r), hit_m_m1:(map(.y-.m1)|add/length|r), se_naive:((map(.y-.m1)|add/length) as $u | (map((.y-.m1-$u)*(.y-.m1-$u))|add/length/length|sqrt)|r)}; [ .[] | select((.q|length)>=3) | . as $L | ($L.q|last) as $z | ($L.q[-2]) as $p | select($z[1]>=0.90 and $z[1]<=0.99 and ($z[1]-$z[2])<=0.0501 and $z[2]>=0.30) | (($z[1]+$z[2])/2) as $m1 | (($p[1]+$p[2])/2) as $mp | ($L.q | map((.[1]+.[2])/2) | min) as $mn | {s:$L.s, gm:$L.g, y:$L.y, m1:$m1, a1:$z[1], last_move:($m1-$mp), last_gap_h:(($z[0]-$p[0])/3600), dip:($mn-$m1)} ] | [ (map(select(.last_move<=-0.02))|cell("last_move_down>=2c")), (map(select(.last_move>-0.02 and .last_move<0.02))|cell("last_move_flat")), (map(select(.last_move>=0.02))|cell("last_move_up>=2c")), (map(select(.last_move<=-0.02 and .last_gap_h<=1.25))|cell("last_move_down_within75m")), (map(select(.dip<=-0.02))|cell("path_dip>=2c_below_last")), (map(select(.dip<=-0.04))|cell("path_dip>=4c_below_last")), (map(select(.dip>-0.02))|cell("no_dip")) ] + (group_by(.s)|map(. as $S | [($S|map(select(.last_move<=-0.02))|cell("last_move_down>=2c:"+$S[0].s)), ($S|map(select(.dip<=-0.02))|cell("path_dip>=2c:"+$S[0].s))])|flatten) | .[]' S/paths.jsonl > S/q4_last_move_and_path_dip.json
```

**Q4b fresh drop walk-forward** (legs with ≥2 quotes)
```
jq -s -c 'def r: (.*10000|round)/10000; def cse(f): length as $N | (map(f)|add/$N) as $mu | (group_by(.gm)|map({n:length, sd:(map(f)|add)})) as $G | ($G|map((.sd-.n*$mu)*(.sd-.n*$mu))|add|sqrt/$N); [ .[] | select((.q|length)>=2) | . as $L | ($L.q|last) as $z | ($L.q[-2]) as $p | select($z[1]>=0.90 and $z[1]<=0.99 and ($z[1]-$z[2])<=0.0501 and $z[2]>=0.30) | (($z[1]+$z[2])/2) as $m1 | (($p[1]+$p[2])/2) as $mp | select(($m1-$mp) <= -0.02) | {w:(if $L.d<="2026-12-16" then "train" else "test" end), fast:((($z[0]-$p[0])/3600) <= 1.25), gm:$L.g, y:$L.y, m:$m1} ] | group_by([.w,.fast]) | map({w:.[0].w, fast_le75m:.[0].fast, n:length, games:(map(.gm)|unique|length), hit:(map(.y)|add/length|r), mid:(map(.m)|add/length|r), hit_m_mid:(map(.y-.m)|add/length|r), se:(cse(.y-.m)|r)}) | .[]' S/paths.jsonl > S/q4b_fresh_drop_wf.json
```

**Q5 model vs mid paired Brier** (CLA-645 `e645.jsonl`, clean last book; second run uses `model_p` from Dec 10 and appends)
```
jq -s -c 'def r: (.*100000|round)/100000; map(select(.c1!=null and (.a1-.b1)<=0.0501 and .b1>=0.30) | ((.a1+.b1)/2) as $m | . + {dd:(((.y-$m)*(.y-$m)) - ((.y-.c1)*(.y-.c1)))}) | group_by(.s) | map(. as $S | ($S|group_by(.g)|map({n:length, sd:(map(.dd)|add)})) as $G | ($S|map(.dd)|add/length) as $mu | ($G|map((.sd - .n*$mu)*(.sd - .n*$mu))|add|sqrt / ($S|length)) as $se | ($S|group_by(.d)|map(map(.dd)|add/length)) as $D | {s:$S[0].s, n:($S|length), games:($G|length), dates:($D|length), brier_gain_model_over_mid:($mu|r), se_cluster:($se|r), z:(($mu/$se)*100|round/100), days_model_better:($D|map(select(.>0))|length)}) | .[]' R/CLA-645_scripts/e645.jsonl > S/q5_model_vs_mid_brier.json
```
(`model_p` variant: replace `.c1` with `.mp1`, add `and .d>="2026-12-10"`, and append with `>>`.)

**Q6b staleness walk-forward with clustered SEs**
```
jq -s -c 'def bin(g): if g<120 then "a<2h" elif g<480 then "b2-8h" elif g<960 then "c8-16h" else "d16h+" end; def r: (.*10000|round)/10000; def cse(f): length as $N | (map(f)|add/$N) as $mu | (group_by(.gm)|map({n:length, sd:(map(f)|add)})) as $G | ($G|map((.sd-.n*$mu)*(.sd-.n*$mu))|add|sqrt/$N); [ .[] | . as $L | ($L.q|last) as $z | (($z[1]+$z[2])/2) as $m1 | ($L.q[0:-1] | map(. as $x | {gp:(($z[0]-$x[0])/60), a:$x[1], b:$x[2]}) | map(select(.a>=0.90 and .a<=0.99 and (.a-.b)<=0.0501 and .b>=0.30)) | map(. + {bn:bin(.gp)}) | group_by(.bn) | map(min_by(.gp)) | .[] | {w:(if $L.d<="2026-12-16" then "train" else "test" end), gm:$L.g, y:$L.y, bn, a0:.a, m0:((.a+.b)/2), m1:$m1}) ] | group_by([.w,.bn]) | map((map(select(.m1-.m0 <= -0.02))) as $A | {w:.[0].w, bn:.[0].bn, ag_n:($A|length), ag_games:($A|map(.gm)|unique|length), ag_hit_m_a0:($A|map(.y-.a0)|add/length|r), ag_se:($A|cse(.y-.a0)|r), ag_hit_m_m1:($A|map(.y-.m1)|add/length|r), ag_se_m1:($A|cse(.y-.m1)|r)}) | .[]' S/paths.jsonl > S/q6b_staleness_wf_se.json
```
(`q6_staleness_wf.json` is the same pass with p_against, keep-hit and avoided-miss columns; its `ag_se` divides by games and is wrong.)

**Q7 width bands the placer admits** (last quote, ask 0.90–0.99)
```
jq -s -c 'def r: (.*10000|round)/10000; def cse(f): length as $N | (map(f)|add/$N) as $mu | (group_by(.g)|map({n:length, sd:(map(f)|add)})) as $G | ($G|map((.sd-.n*$mu)*(.sd-.n*$mu))|add|sqrt/$N); def cell(k): {k:k, n:length, games:(map(.g)|unique|length), hit:(map(.y)|add/length|r), ask:(map(.a1)|add/length|r), mid:(map((.a1+.b1)/2)|add/length|r), hit_m_ask:(map(.y-.a1)|add/length|r), hit_m_mid:(map(.y-(.a1+.b1)/2)|add/length|r), se:(cse(.y-(.a1+.b1)/2)|r)}; map(select(.a1>=0.90 and .a1<=0.99)) | [ (map(select((.a1-.b1)<=0.0101))|cell("w<=1c")), (map(select((.a1-.b1)>0.0101 and (.a1-.b1)<=0.0501))|cell("w2-5c")), (map(select((.a1-.b1)>0.0501 and (.a1-.b1)<=0.0801))|cell("w6-8c_placer_admits")), (map(select((.a1-.b1)>0.0801))|cell("w>8c")), (map(select((.a1-.b1)<=0.0801 and ((.a1+.b1)/2)<0.90))|cell("ask>=90_mid<90_placer_admits")), (map(select((.a1-.b1)<=0.0801 and ((.a1+.b1)/2)>=0.90))|cell("ask>=90_mid>=90")) ] + (map(select((.a1-.b1)>0.0501 and (.a1-.b1)<=0.0801)) | group_by(.s) | map(cell("w6-8c:"+.[0].s))) | .[]' R/CLA-645_scripts/e645.jsonl > S/q7_width_band_placer_gap.json
```

**Q8 YES-floor 96c band at placement** (standard player YES twins, clean last book)
```
jq -s -c 'def r: (.*10000|round)/10000; def cse(f): length as $N | (map(f)|add/$N) as $mu | (group_by(.g)|map({n:length, sd:(map(f)|add)})) as $G | ($G|map((.sd-.n*$mu)*(.sd-.n*$mu))|add|sqrt/$N); def cell(k): {k:k, n:length, games:(map(.g)|unique|length), hit:(map(.y)|add/length|r), ask1:(map(.a1)|add/length|r), mid1:(map((.a1+.b1)/2)|add/length|r), ask0:(map(.a0)|add/length|r), hit_m_ask1:(map(.y-.a1)|add/length|r), hit_m_mid1:(map(.y-(.a1+.b1)/2)|add/length|r), se_mid1:(cse(.y-(.a1+.b1)/2)|r), hit_m_ask0:(map(.y-.a0)|add/length|r)}; map(select((.mk|startswith("player_")) and (.l|endswith(":yes")) and (.a1-.b1)<=0.0501 and .b1>=0.30)) | [ (map(select(.a1>=0.96 and .a1<=0.99))|cell("place_ask_96_99")), (map(select(.a1>=0.90 and .a1<0.96))|cell("place_ask_90_95")), (map(select(.a0>=0.96 and .a0<=0.99 and (.a0-.b0)<=0.0501 and .a1<0.96))|cell("screen96_place_below96")), (map(select(.a0>=0.96 and .a0<=0.99 and (.a0-.b0)<=0.0501 and .a1>=0.96))|cell("screen96_place96")), (map(select(.a0<0.96 and .a1>=0.96 and .a1<=0.99))|cell("screen_below96_place96")) ] + (map(select(.a1>=0.90 and .a1<=0.99)) | group_by([.s, (if .a1>=0.96 then "96_99" else "90_95" end)]) | map(cell("place_"+.[0].s+"_"+(if .[0].a1>=0.96 then "96_99" else "90_95" end)))) | .[]' R/CLA-645_scripts/e645.jsonl > S/q8_yes_floor_96_band_at_place.json
```

**Q9 mid calibration by time to tip** (one quote per leg per lead bin, the latest in the bin)
```
jq -s -c 'def lb(h): if h<3 then "a1-3h" elif h<6 then "b3-6h" elif h<12 then "c6-12h" elif h<24 then "d12-24h" else "e24h+" end; def r: (.*10000|round)/10000; def cse(f): length as $N | (map(f)|add/$N) as $mu | (group_by(.gm)|map({n:length, sd:(map(f)|add)})) as $G | ($G|map((.sd-.n*$mu)*(.sd-.n*$mu))|add|sqrt/$N); [ .[] | . as $L | $L.q | map(select(.[1]>=0.90 and .[1]<=0.99 and (.[1]-.[2])<=0.0501 and .[2]>=0.30) | {lb:lb(($L.tip-.[0])/3600), a:.[1], m:((.[1]+.[2])/2)}) | group_by(.lb) | map(last) | .[] | . + {s:$L.s, gm:$L.g, y:$L.y} ] | (group_by(.lb) | map({k:("all:"+.[0].lb), n:length, games:(map(.gm)|unique|length), hit:(map(.y)|add/length|r), mid:(map(.m)|add/length|r), hit_m_mid:(map(.y-.m)|add/length|r), se:(cse(.y-.m)|r), hit_m_ask:(map(.y-.a)|add/length|r), brier_mid:(map((.y-.m)*(.y-.m))|add/length|r)})) + (group_by([.s,.lb]) | map({k:(.[0].s+":"+.[0].lb), n:length, hit_m_mid:(map(.y-.m)|add/length|r), se:(cse(.y-.m)|r)})) | .[]' S/paths.jsonl > S/q9_mid_calibration_by_lead.json
```

**Q9b overnight cell walk-forward**
```
jq -s -c 'def r: (.*10000|round)/10000; def cse(f): length as $N | (map(f)|add/$N) as $mu | (group_by(.gm)|map({n:length, sd:(map(f)|add)})) as $G | ($G|map((.sd-.n*$mu)*(.sd-.n*$mu))|add|sqrt/$N); [ .[] | . as $L | $L.q | map(select(.[1]>=0.90 and .[1]<=0.99 and (.[1]-.[2])<=0.0501 and .[2]>=0.30) | select((($L.tip-.[0])/3600) >= 12 and (($L.tip-.[0])/3600) < 24) | {m:((.[1]+.[2])/2)}) | if length>0 then (last + {w:(if $L.d<="2026-12-16" then "train" else "test" end), gm:$L.g, y:$L.y, d:$L.d}) else empty end ] | group_by(.w) | map({w:.[0].w, n:length, games:(map(.gm)|unique|length), dates:(map(.d)|unique|length), hit_m_mid:(map(.y-.m)|add/length|r), se:(cse(.y-.m)|r), days_negative:(group_by(.d)|map(map(.y-.m)|add/length)|map(select(.<0))|length)}) | .[]' S/paths.jsonl > S/q9b_overnight_mid_wf.json
```

## Code inspection (read-only)

`research/live_snipe/fast_parlay_placer.py`: `refresh_leg` (line 315), `standing_rule_problems` (342), `leg_edge` (503), `count_live_games` (514), `--max-spread` default 0.08 (1065), `--min-price` default 0.80 (1063). Not edited.
