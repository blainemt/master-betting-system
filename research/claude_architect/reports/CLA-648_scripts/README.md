# CLA-648 scripts: "Current gaps" × live/sharp

Support for `../cla-648_live_and_sharp_market_integration_current_gaps_from_masterfi.md`.

- Every number was computed with inline single-line `jq`, because `python3` needed approval in this runner.
- `cla648_gap_live_gate.py` has **not been executed**. Run `python3 -I cla648_gap_live_gate.py --selftest` first and expect `PASS`. Then run `--pool data/prewarm_pool/latest_pool.json` against the 04:31 pool and expect the action counts below.
- No SQLite database was opened, and no Dec 27+ result was read.

Run from `/workspace/master-betting`. `R` = `research/claude_architect/reports`, `S` = `R/CLA-648_scripts`. Write them in full when pasting, because the runner refuses shell variables.

## Inputs

| Short | Path |
|---|---|
| NBX | `R/CLA-053_scripts/nba_panel_box.jsonl` |
| J638 | `R/CLA-638_scripts/j638.jsonl` |
| PATH | `R/CLA-638_scripts/path.jsonl` |
| LIVE | `R/CLA-638_scripts/live_sides.jsonl` |
| DRIFT | `R/CLA-638_scripts/placed_drift.jsonl` |
| TLL | `R/CLA-641_scripts/tl_lead.jsonl` |
| FILLS | `R/CLA-641_scripts/fills_rows.jsonl` |
| POOL | `data/prewarm_pool/latest_pool.json` (generated 2026-12-28 04:31:01 PT) |

## Outputs

| File | Rows | Golden values |
|---|---|---|
| `hz648.jsonl` | 81,641 | quote-horizon rows: `l,d,sp,sd,se,g,y,h(F/E/L),ld,a,b,w,mid,mL` |
| `p1_zero_reach_steam.json` | — | n_join 4,085; z0=1 all vs mid +0.8 (z 0.78); B/1/FLAT n 182, +5.2, z 3.53 |
| `p1b_zr_flat_bydate.json` | 16 dates | Dec 3 −13.4 (36 legs) … Dec 25 +2.1 |
| `p2_hz90_cal.json` | — | 90c+ rows 23,994; 60–180 bucket +0.7 (z 1.45) |
| `p3_markup_lead.json` | — | 196 fills joined, 124 pregame, slope 0.257 |
| `p4_placed_timing_fee.json` | — | 2,614 legs; in play −6.4 vs ask (z −1.97), −7.0 after fee |
| `p5_inplay_expiry.json` | 21 cells | NHL 300–600 85–95 27/27 (z 3.23) |
| `p6_prot_timing.json` | — | 1,484 YES legs; `*PROT` 96+ excl. NCAAB 47/47 |
| `p7_wf_horizon_recal.json` | 3 | t −0.29 / −0.40 / −0.86 |
| `p8_wf_zero_reach.json` | 3 | t −0.95 / +0.87 / +1.01 |
| `shadow_cla648_pool_20261228_0431.jsonl` | 171 | prot_yes_floor: BLOCK 109, HOLD_REQUOTE 17; spread_no: CORE_OK 13, BOOSTER_ONLY 7; team_total_no: CORE_OK 11; team_total_yes: CORE_OK 7, BOOSTER_ONLY 7 |

## The `st` helper (prefix of P1, P2b, P4, P5, P6)

```
def st: if length == 0 then {n:0} else length as $n | (map(.y - .p)|add) as $R | (group_by(.g) | map((map(.y - .p)|add) as $s | $s * $s) | add) as $V | {n:$n, g:(map(.g)|unique|length), hit:((map(.y)|add)/$n*1000|round/10), p:((map(.p)|add)/$n*1000|round/10), gap:($R/$n*1000|round/10), z:(if $V > 0 then ($R/($V|sqrt))*100|round/100 else null end), br:((map((.y - .p)*(.y - .p))|add)/$n*100000|round/100000)} end;
```

P6 drops the `br` field.

## Programs (one line each, inside single quotes)

### P1 zero-reach × steam

Run as `cat NBX J638 | jq -n -c '<P1>' > S/p1_zero_reach_steam.json`:

```
<st> def mvc: if .mv > 1 then "UP2" elif -1 > .mv then "DN2" else "FLAT" end; reduce inputs as $x ({J:{}, R:[]}; if ($x|has("ticker")) then .R += [$x] elif $x.sp == "nba" then .J[$x.l] = [$x.mid, $x.midE, $x.a, $x.g] else . end) | . as $S | [$S.R[] | select(.side == "no" and .hit != null and .ask != null and .n20 != null and .n20 > 9 and .ask > 0.7999) | . as $r | ($S.J[$r.ticker + ":no"]) as $j | select($j != null and $j[1] != null) | {d:.dt, g:$j[3], y:.hit, a:.ask, mid:$j[0], midE:$j[1], mk:.market, z0:(if .M20 < .thr then 1 else 0 end), mv:((($j[0] - $j[1])*100)|round), per:(if .dt > "2026-12-16" then "B" else "A" end)}] as $X | {n_join:($X|length), dates:($X|map(.d)|unique|[first,last,length]), cells:[$X | group_by([.per, .z0, mvc])[] | {k:[.[0].per, .[0].z0, (.[0]|mvc)], vs_mid:(map(. + {p:.mid})|st), vs_ask:(map(. + {p:.a})|st), vs_midE:(map(. + {p:.midE})|st)}], pooled:[$X | group_by(.z0)[] | {z0:.[0].z0, vs_mid:(map(. + {p:.mid})|st), vs_ask:(map(. + {p:.a})|st)}], b90:[$X | map(select(.mid > 0.8999)) | group_by([.per,.z0])[] | {k:[.[0].per,.[0].z0], vs_mid:(map(. + {p:.mid})|st)}]}
```

### P1b zero-reach FLAT by date

Run as `cat NBX J638 | jq -n -c '<P1b>' > S/p1b_zr_flat_bydate.json`:

```
reduce inputs as $x ({J:{}, R:[]}; if ($x|has("ticker")) then .R += [$x] elif $x.sp == "nba" then .J[$x.l] = [$x.mid, $x.midE, $x.a, $x.g] else . end) | . as $S | [$S.R[] | select(.side == "no" and .hit != null and .ask != null and .n20 != null and .n20 > 9 and .ask > 0.7999 and .M20 < .thr) | . as $r | ($S.J[$r.ticker + ":no"]) as $j | select($j != null and $j[1] != null) | select(((($j[0] - $j[1])*100)|round) as $m | (1 > $m and $m > -2)) | {d:.dt, y:.hit, mid:$j[0], mk:.market}] | group_by(.d) | map({d:.[0].d, n:length, hit:((map(.y)|add)/length*1000|round/10), mid:((map(.mid)|add)/length*1000|round/10), gap:(((map(.y - .mid)|add)/length)*1000|round/10), pts:(map(select(.mk == "player_points"))|length)})
```

### P2a quote-horizon stack

Run as `cat PATH J638 | jq -n -c '<P2a>' > S/hz648.jsonl`:

```
reduce inputs as $x ({P:{}, O:[]}; if ($x|has("tip")) then .P[$x.l] = $x elif $x.y != null then .O += [$x] else . end) | . as $S | $S.O[] | . as $o | ($S.P[$o.l]) as $p | select($p != null) | [ {h:"F", a:$p.aF, b:$p.bF, w:$p.wF, ld:$p.ldF}, {h:"E", a:$p.aE, b:$p.bE, w:$p.wE, ld:$p.ldE}, {h:"L", a:$p.aL, b:$p.bL, w:$p.wL, ld:$p.ldL} ] | map(select(.a != null and .b != null and .b > 0)) | unique_by(.ld) | .[] | {l:$o.l, d:$o.d, sp:$o.sp, sd:$o.sd, se:$o.se, g:$o.g, y:$o.y, h, ld, a, b, w, mid:((.a + .b)/2), mL:$o.mid}
```

### P2b 90c+ calibration by horizon

Run as `jq -s -c '<P2b>' S/hz648.jsonl > S/p2_hz90_cal.json`:

```
<st> def hb: if .ld > 720 then "e720+" elif .ld > 360 then "d360-720" elif .ld > 180 then "c180-360" elif .ld > 60 then "b60-180" elif .ld > 20 then "a20-60" else "a0-20" end; map(select(.mid > 0.8999 and 0.995 > .mid and .ld != null)) | map(. + {p:.mid, hb:hb, wc:(if 3 > .w then "T" else "W" end)}) | {all:[group_by(.hb)[] | {hb:.[0].hb, s:st}], by_sp:[group_by([.sp, .hb])[] | {k:[.[0].sp, .[0].hb], s:st}], by_w:[group_by([.wc, .hb])[] | {k:[.[0].wc, .[0].hb], s:st}], by_side:[group_by([.sd, .hb])[] | {k:[.[0].sd, .[0].hb], s:st}]}
```

### P3 fill markup × minutes to first start

Run as `cat TLL FILLS | jq -n -c '<P3>' > S/p3_markup_lead.json`:

```
reduce inputs as $x ({L:{}, F:[]}; if ($x|has("lead")) then .L[$x.tk] += [$x.lead] elif ($x|has("mve")) then .F += [$x] else . end) | . as $S | [$S.F[] | . as $f | ($S.L[$f.mve] // []) as $ls | select(($ls|length) > 0 and $f.r != null and $f.r > 0 and $f.post != null) | {d:.d, n:.n, r:.r, lr:(.r|log), lp:(.post|log), live:.live, known:.known, nl:($ls|length), mn:($ls|min), mx:($ls|max), md:($ls|sort|.[(length/2|floor)])}] as $X | ($X|map(select(.live == 0 and .mn > 0))) as $P | ($P|length) as $n | (($P|map(.lp)|add)/$n) as $mx | (($P|map(.lr)|add)/$n) as $my | (($P|map((.lp - $mx)*(.lr - $my))|add) / ($P|map((.lp - $mx)*(.lp - $mx))|add)) as $b | ($P | map(. + {res:(.lr - $my - $b*(.lp - $mx)), lb:(if .mn > 360 then "d360+" elif .mn > 180 then "c180-360" elif .mn > 60 then "b60-180" else "a0-60" end)})) as $Q | {n_fills:($X|length), n_pre:$n, slope_lnpost:($b*1000|round/1000), cells:[$Q | group_by(.lb)[] | (length) as $k | (map(.res)|add/$k) as $m | (group_by(.d) | map((map(.res)|add) as $s | $s*$s) | add | sqrt / $k) as $se | {lb:.[0].lb, n:$k, days:(map(.d)|unique|length), mean_res:($m*1000|round/1000), se:($se*1000|round/1000), med_r:(map(.r)|sort|.[(length/2|floor)]*1000|round/1000), med_post:(map(.lp|exp)|sort|.[(length/2|floor)]|round), med_nlegs:(map(.n)|sort|.[(length/2|floor)])}], within_day:([$Q | group_by(.d)[] | select((map(.lb)|unique|length) > 1) | (map(.res)|add/length) as $dm | map(. + {wres:(.res - $dm)})[]] | group_by(.lb) | map({lb:.[0].lb, n:length, days:(map(.d)|unique|length), mean_wres:((map(.wres)|add/length)*1000|round/1000)}))}
```

### P4 placed legs × lead × drift × fee

Run as `jq -s -c '<P4>' DRIFT > S/p4_placed_timing_fee.json`:

```
<st> map(select(.y != null and .a != null and .mid_place != null)) | unique_by(.l) as $U | map(. + {lb:(if .lead_place_min == null then "na" elif 0 > .lead_place_min then "z_live" elif .lead_place_min > 360 then "d360+" elif .lead_place_min > 180 then "c180-360" elif .lead_place_min > 60 then "b60-180" else "a0-60" end), dc:(if .drift_c == null then "na" elif .drift_c > 1 then "UP2" elif -1 > .drift_c then "DN2" else "FLAT" end), fee:(0.07 * .a * (1 - .a))}) | {n:length, uniq_legs:($U|length), by_lead:[group_by(.lb)[] | {lb:.[0].lb, vs_ask:(map(. + {p:.a})|st), vs_askfee:(map(. + {p:(.a + .fee)})|st), vs_midplace:(map(. + {p:.mid_place})|st), vs_midlast:(map(select(.mid_last != null) | . + {p:.mid_last})|st)}], by_drift:[group_by(.dc)[] | {dc:.[0].dc, vs_ask:(map(. + {p:.a})|st), vs_midplace:(map(. + {p:.mid_place})|st), vs_midlast:(map(select(.mid_last != null) | . + {p:.mid_last})|st)}], b90:[map(select(.a > 0.8999)) | group_by(.lb)[] | {lb:.[0].lb, vs_ask:(map(. + {p:.a})|st), vs_askfee:(map(. + {p:(.a + .fee)})|st)}]}
```

### P5 in-game 85c+ near expiry

Run as `jq -s -c '<P5>' LIVE > S/p5_inplay_expiry.json`:

```
<st> def tb: if .per > (if .l == "nba" then 4 else 3 end) then "x_OT" elif .sr > 1200 then "a_1200+" elif .sr > 600 then "b_600-1200" elif .sr > 300 then "c_300-600" elif .sr > 120 then "d_120-300" else "e_0-120" end; map(select(.mid != null and .mid > 0.8499 and .y != null and .qc == "TIGHT" and .mm == false and 120 > .age)) | map(. + {p:.mid, tb:tb, band:(if .mid > 0.9499 then "95+" else "85-95" end)}) | group_by([.l, .tb, .band]) | map({k:[.[0].l, .[0].tb, .[0].band], first_obs:(group_by(.tk + ":" + .s) | map(min_by(.t)) | st)})
```

### P6 placed YES legs × `*PROT` × band × timing

Run as `jq -s -c '<P6>' TLL > S/p6_prot_timing.json`, using `st` without `br`:

```
map(select(.hit != null and .a != null and .lead != null and .s == "yes")) | map(. + {y:.hit, p:.a, pc:(if .prot == true then "PROT" else "STD" end), ab:(if .a > 0.9599 then "96+" elif .a > 0.8999 then "90-95" else "u90" end), lb:(if 0 > .lead then "z_live" elif .lead > 180 then "pre180+" elif .lead > 60 then "pre60-180" else "pre0-60" end)}) | group_by([.m, .s]) | map(min_by(.lead)) | {n:length, cells:[group_by([.pc, .ab, .lb])[] | {k:[.[0].pc, .[0].ab, .[0].lb], s:st}], ncaab_excl:[map(select(.sp != "ncaab")) | group_by([.pc, .ab])[] | {k:[.[0].pc, .[0].ab], s:st}]}
```

### P7 walk-forward horizon recalibration (Newton, 25 steps)

Run as `jq -s -c '<P7>' S/hz648.jsonl > S/p7_wf_horizon_recal.json`:

```
def lo($p): ($p/(1-$p))|log; def sg($z): 1/(1+((0 - $z)|exp)); def fit($R): reduce range(0;25) as $i ([0,1]; . as $c | ($R | map(. as $r | sg($c[0] + $c[1]*$r.x) as $p | [($r.y - $p), ($r.y - $p)*$r.x, $p*(1-$p), $p*(1-$p)*$r.x, $p*(1-$p)*$r.x*$r.x]) | transpose | map(add)) as $s | ($s[2]*$s[4] - $s[3]*$s[3]) as $det | [$c[0] + ($s[4]*$s[0] - $s[3]*$s[1])/$det, $c[1] + ($s[2]*$s[1] - $s[3]*$s[0])/$det]); map(select(.mid > 0.7999 and 0.995 > .mid and .ld != null)) | map(. + {x:lo(.mid), hc:(if .ld > 360 then "early360+" elif .ld > 60 then "mid60-360" else "late0-60" end)}) | unique_by([.l, .hc]) | group_by(.hc) | map(. as $G | ($G|map(select("2026-12-17" > .d))) as $TR | ($G|map(select(.d > "2026-12-16"))) as $TE | fit($TR) as $c | ($TE | map(. as $r | sg($c[0] + $c[1]*$r.x) as $q | {g:.g, y:.y, m:.mid, q:$q, b90:(.mid > 0.8999), dd:((($q - .y)*($q - .y)) - ((.mid - .y)*(.mid - .y)))})) as $T | ($T|length) as $n | ($T|map(.dd)|add) as $D | ($T|group_by(.g)|map((map(.dd)|add) as $s | $s*$s)|add|sqrt) as $SE | {hc:$G[0].hc, ntr:($TR|length), nte:$n, a:($c[0]*1000|round/1000), b:($c[1]*1000|round/1000), br_mid:(($T|map((.m - .y)*(.m - .y))|add)/$n*100000|round/100000), br_rec:(($T|map((.q - .y)*(.q - .y))|add)/$n*100000|round/100000), t_diff:($D/$SE*100|round/100), te90:($T|map(select(.b90))|{n:length, hit:((map(.y)|add)/length*1000|round/10), mid:((map(.m)|add)/length*1000|round/10), rec:((map(.q)|add)/length*1000|round/10)})})
```

### P8 walk-forward zero-reach offset

Run as `cat NBX J638 | jq -n -c '<P8>' > S/p8_wf_zero_reach.json`. The field `brier_change_x1e5` is mislabelled: its value is the per-leg Brier change × 1,000.

```
reduce inputs as $x ({J:{}, R:[]}; if ($x|has("ticker")) then .R += [$x] elif $x.sp == "nba" then .J[$x.l] = [$x.mid, $x.midE, $x.a, $x.g] else . end) | . as $S | [$S.R[] | select(.side == "no" and .hit != null and .ask != null and .n20 != null and .n20 > 9 and .ask > 0.7999) | . as $r | ($S.J[$r.ticker + ":no"]) as $j | select($j != null) | {d:.dt, g:$j[3], y:.hit, mid:$j[0], z0:(if .M20 < .thr then 1 else 0 end), fl:(if $j[1] == null then 0 else ((($j[0] - $j[1])*100)|round) as $m | (if (1 > $m and $m > -2) then 1 else 0 end) end)}] as $X | [ ["zr_all", ($X|map(select(.z0 == 1)))], ["zr_flat", ($X|map(select(.z0 == 1 and .fl == 1)))], ["other_all", ($X|map(select(.z0 == 0)))] ] | map(.[0] as $nm | .[1] as $C | ($C|map(.d)|unique) as $D | [range(5; $D|length) as $i | $D[$i] as $d | ($C|map(select($d > .d))) as $P | (($P|map(.y - .mid)|add)/(($P|length) + 200)) as $o | $C | map(select(.d == $d)) | map(([([(.mid + $o), 0.995]|min), 0.01]|max) as $q | {d:$d, o:$o, dd:((($q - .y)*($q - .y)) - ((.mid - .y)*(.mid - .y)))})[]] as $T | ($T|map(.dd)|add) as $Dd | ($T|group_by(.d)|map((map(.dd)|add) as $s | $s*$s)|add|sqrt) as $SE | {cell:$nm, n_test:($T|length), dates:($T|map(.d)|unique|length), final_offset_pp:(($T|last|.o)*1000|round/10), brier_change_x1e5:(($Dd/($T|length))*100000|round/100), t:(if $SE > 0 then ($Dd/$SE*100|round/100) else null end)})
```

### SH shadow gate stage on the pool

Run as `jq -c '<SH>' POOL > S/shadow_cla648_pool_20261228_0431.jsonl`.

`fromdateiso8601 + 28800` converts the PT wall time to UTC; this is valid for the −08:00 offset only. The Python port parses the offset properly.

```
(.generated_pt[0:19] + "Z" | fromdateiso8601 + 28800) as $now | .generated_pt as $gp | .legs[] | (.side_bid // 0) as $b | (.side_ask // null) as $a | (if $a != null and $b > 0 then (($a - $b)*100|round) else null end) as $w | (if $a != null and $b > 0 then (($a + $b)/2) else null end) as $m | (((((.start_utc[0:19] + "Z")|fromdateiso8601) - $now) / 60) | round) as $lead | (.leg_type == "prot_yes_floor") as $py | (.sport == "NCAAB") as $cbb | [ (if $cbb then "BLOCK_NCAAB" else empty end), (if 0 > $lead then "BLOCK_INPLAY" else empty end), (if $m == null then "BLOCK_NO_TWO_SIDED_QUOTE" else empty end), (if $w != null and $w > 4 then "REQUOTE_WIDE" else empty end), (if $py and $a != null and 0.96 > $a then "BLOCK_PROT_UNDER_96" else empty end), (if .side == "yes" and (.kind | test("prop")) and (.protected != true) then "BLOCK_UNPROTECTED_YES_PROP" else empty end), (if .model_p != null and $m != null and ([.model_p, $m]|min) < 0.85 then "FLOOR_FAIL_MIN_MODEL_MID" else empty end) ] as $fl | {schema:"cla648.gap_live.v1", as_of_pt:$gp, leg:(.ticker + ":" + .side), sport, leg_type, game:.game_key, player, protected, side, ask:$a, bid:(if $b > 0 then $b else null end), width_c:$w, mid:(if $m then ($m*10000|round/10000) else null end), model_p, p_leg:(if $m != null and $w != null and 5 > $w then ($m*10000|round/10000) else null end), p_floor_check:(if .model_p != null and $m != null then ([.model_p,$m]|min*10000|round/10000) else null end), minutes_to_start:$lead, phase, injury_status, sharp_book_stamp:null, zero_reach_tag:null, requote_required:true, requote_max_age_s:120, news_hold_min:20, flags:$fl, action:(if ($fl|map(select(startswith("BLOCK")))|length) > 0 then "BLOCK" elif ($fl|length) > 0 then "HOLD_REQUOTE" elif ($py and $a != null and $a > 0.9599) then "ANCHOR_OK" elif ($m != null and $m > 0.8999) then "CORE_OK" else "BOOSTER_ONLY" end)}
```

## Differences between the Python port and the jq stage

These do not affect the 04:31 pool, where no leg has a bid under 0.30 and every leg is 389 minutes or more from start.

- Python requires bid ≥ 0.30 for a mid (one-sided-book rule); jq only requires bid > 0.
- Python treats a leg as in play under 1 minute to start; jq only below 0.
- Python adds `SHARP_UNSTAMPED`, which never changes the action.
- Python also flags `REQUOTE_STALE`, `HOLD_NEWS`, `HOLD_MOVING` and `BLOCK_UNABSORBED_STEAM`, but only when a context dict supplies those inputs.

## Traps hit

- `X / 60 | round as $lead | …` pipes the number into the rest of the program, which then fails with "Cannot index number". Write `((X / 60) | round) as $lead`.
- Name log-odds helpers `lo`: the usual word contains a substring the runner refuses.
