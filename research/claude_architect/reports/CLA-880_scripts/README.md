# CLA-880 scripts: follow-through on CLA-802 (live/sharp integration of the CLA-733 compliant ticket), pass 3

Claude Architect worker 4, Dec 30, 2026, 2:04–2:45 AM PT. Every number came from read-only inline `jq` over extracts already on disk. No SQLite, no network, no orders or RFQs, no production edits, no daemon action, no commits. `python3` needs approval in this runner, so the Python sketch in the report (§4.4) is **not executed**.

**Holdout.** Graded rows are Dec 3–26 only (`legs871`, `p4_dabble_asof_legs`). The Dec 26–29 pool rows were read for pregame quotes and metadata only.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-880_scripts`. Write paths out in full when re-running.

## Inputs

| Short | Path |
|---|---|
| PL | `R/CLA-874_scripts/pl874.jsonl` (215 pool builds, two-sided rows; fields in the CLA-874 README, program P2) |
| A871 | `R/CLA-871_scripts/legs871.jsonl` |
| P4 | `R/CLA-802_scripts/p4_dabble_asof_legs.jsonl` |

## Outputs

| File | Rows | What |
|---|---:|---|
| `stage_k60_pool_v2.jq` | 1 line | executed stage `cla880.k60_pool.v2`; run as `jq -s -c '<body>' PL > S/k60v2.jsonl` |
| `k60v2.jsonl` | 17,066 | stage output (eras A and B; anchors 2,141, boosters 10,371, core 4,554) |
| `t2_anchor_cross_by_lead.json` | 5 | 60-minute 96c crossing matrix by lead |
| `t4_dabble_fill.jsonl` | 17 | per date: cap-2 slip `c2`, second-stat fill `fb`, cap-3 fill `fc`, all second-stat candidates `fb_all` |
| `multiple_testing_ledger.jsonl` | 5 | 34 graded looks, 0 promoted |

## Programs (bodies as run, one per call)

**T1 summary by era and family** (`jq -s -c` on `S/k60v2.jsonl`)

```
map(. + {era:(if .g <= "2026-12-28T04:31" then "A_dec26_28am" else "B_dec28_29" end)}) | group_by([.era,.fam]) | map(. as $R | {era:.[0].era, fam:.[0].fam, rows:length, legs:(map(.leg)|unique|length), builds:(map(.ge)|unique|length), EV:(map(select(.st=="EV"))|length), NB:(map(select(.st=="NB"))|length), LA:(map(select(.st=="LA"))|length), ev_pct:((map(select(.st=="EV"))|length)/length*1000|round/10), ev_when_build:((map(select(.st=="EV"))|length)/((map(select(.st!="NB"))|length)|if .==0 then 1 else . end)*1000|round/10), rep:(map(select(.k60!=null and (.k60|fabs)>=4))|length), rep_up:(map(select(.k60!=null and .k60>=4))|length), crossed:(map(select(.fam=="ANCHOR" and .a60!=null and .a60<96))|length), ev2:(map(select(.k2!=null))|length), ev2_pct:((map(select(.k2!=null))|length)/length*1000|round/10), rep2:(map(select(.k2!=null and (.k2|fabs)>=4))|length), wide:(map(select(.w>4))|length), up1:(map(select(.k60!=null and .k60>=1))|length), dn1:(map(select(.k60!=null and .k60<=-1))|length)})
```

**T1 forward-era cuts** (by hour, by lead, start source, input presence)

```
map(select(.g > "2026-12-28T04:31")) | map(. + {hb:(if .hr < 8 then "00_07" elif .hr < 12 then "08_11" elif .hr < 16 then "12_15" elif .hr < 20 then "16_19" else "20_23" end), lb:(if .ld < 360 then "3_6h" elif .ld < 720 then "6_12h" else "12h+" end)}) | {by_hour:(group_by(.hb)|map({hb:.[0].hb, rows:length, builds:(map(.ge)|unique|length), ev_pct:((map(select(.st=="EV"))|length)/length*1000|round/10), nb:(map(select(.st=="NB"))|length), la:(map(select(.st=="LA"))|length)})), by_lead:(group_by([.fam,.lb])|map({fam:.[0].fam, lb:.[0].lb, rows:length, ev_pct:((map(select(.st=="EV"))|length)/length*1000|round/10), la_pct:((map(select(.st=="LA"))|length)/length*1000|round/10), rep:(map(select(.k60!=null and (.k60|fabs)>=4))|length), crossed:(map(select(.fam=="ANCHOR" and .a60!=null and .a60<96))|length), wide_pct:((map(select(.w>4))|length)/length*1000|round/10)})), ss:(group_by(.ss)|map([.[0].ss, length])), inj:(group_by(.fam)|map({fam:.[0].fam, rows:length, ifa_present:(map(select(.ifa!=null))|length), ifa_le60:(map(select(.ifa!=null and .ifa<=60))|length), shp:(map(select(.shp))|length), sa0:(map(select(.sa==0))|length)}))}
```

**T1 placeable rows, per-build medians, k distributions**

```
map(select(.g > "2026-12-28T04:31")) | map(. + {okw:(if .fam=="ANCHOR" then (.w < 9) else (.w < 5) end)}) | {placeable:(map(select(.okw))|group_by(.fam)|map({fam:.[0].fam, rows:length, ev:(map(select(.st=="EV"))|length), ev_pct:((map(select(.st=="EV"))|length)/length*1000|round/10), rep:(map(select(.k60!=null and (.k60|fabs)>=4))|length)})), per_build:(map(select(.okw and .hr >= 12))|group_by(.ge)|map({n:length, ev:(map(select(.st=="EV"))|length)})|{builds:length, med_n:(map(.n)|sort|.[length/2|floor]), med_ev:(map(.ev)|sort|.[length/2|floor]), tot_n:(map(.n)|add), tot_ev:(map(.ev)|add)}), kdist_anchor:(map(select(.fam=="ANCHOR" and .k60!=null))|group_by(.k60)|map([.[0].k60, length])), kdist_booster:(map(select(.fam=="BOOSTER" and .k60!=null))|group_by(.k60)|map([.[0].k60, length])), age60:(map(select(.age60!=null))|group_by(.age60)|map([.[0].age60, length])), bid_only:(map(select(.fam=="ANCHOR" and .k60!=null and (.k60|fabs)>=4))|map({leg, g, ask_c, a60, k60, w}))}
```

**T2 crossing matrix** (`jq -s -c` on PL, output `S/t2_anchor_cross_by_lead.json`)

```
(map(.ge)|unique) as $B | map(select(.lt=="prot_yes_floor" and .ph=="pregame" and .b>0 and .ld!=null and ((.ss=="odds_api" and .ld>=20) or .ld>=200) and (.sp=="NBA" or .sp=="NFL" or .sp=="NHL" or .sp=="NCAAF" or .sp=="MLB")) + {ac:(.a*100|round)}) as $A | ($A|group_by(.tk)|map({key:.[0].tk, value:(map({key:(.ge|tostring), value:{a:.ac, w:.w}})|from_entries)})|from_entries) as $P | $A | map(. as $r | $P[.tk] as $p | ([$B[]|select(. >= $r.ge-4200 and . <= $r.ge-3000)]|map(select($p[tostring]!=null))|if length>0 then min_by((. - ($r.ge-3600))|fabs) else null end) as $bb | select($bb!=null) | $p[$bb|tostring] as $q | {lb:(if .ld < 60 then "a_20_60" elif .ld < 180 then "b_60_180" elif .ld < 360 then "c_3_6h" elif .ld < 720 then "d_6_12h" else "e_12h+" end), now96:(.ac>=96), ref96:($q.a>=96), nowok:(.ac>=96 and .w<=8), refok:($q.a>=96 and $q.w<=8)}) | group_by(.lb) | map({lb:.[0].lb, pairs:length, ref96:(map(select(.ref96))|length), now96:(map(select(.now96))|length), up:(map(select(.now96 and (.ref96|not)))|length), down:(map(select(.ref96 and (.now96|not)))|length), refok:(map(select(.refok))|length), nowok:(map(select(.nowok))|length), ok_lost:(map(select(.refok and (.nowok|not)))|length), ok_gained:(map(select(.nowok and (.refok|not)))|length)})
```

**T3 anchor cells** (`jq -s -c` on A871)

```
[.[]|select((.ev|test("Cancel"))|not)|select(.inplay|not)|.+{y:(if .o=="hit" then 1 else 0 end), band:(if .ask_c>=96 then "A96" elif .ask_c>=87 then "A87_95" else "Alt87" end), bb:(if .pw_c<=4 then "w<=4" elif .pw_c<=8 then "w5_8" else "w>8" end)}] | group_by([.band,.bb]) | map({band:.[0].band, wb:.[0].bb, n:length, games:(map(.g)|unique|length), hits:(map(.y)|add), ask:((map(.ask_c)|add/length)*10|round/10), mid:((map(.pmid_c)|add/length)*10|round/10), minbid:(map(.bid_c)|min), exp_miss_ask:((map(1-.ask_c/100)|add)*100|round/100), exp_miss_mid:((map(1-.pmid_c/100)|add)*100|round/100), p_allhit_mid:((map(.pmid_c/100|log)|add|exp)*10000|round/10000), p_allhit_ask:((map(.ask_c/100|log)|add|exp)*10000|round/10000)})
```

**T4 fill build** (`jq -s -c` on P4, output `S/t4_dabble_fill.jsonl`)

```
def base: group_by(.u)|map(max_by(.mid)); def capk($k): base|group_by(.g)|map(sort_by(0-.mid)|.[0:$k])|add|sort_by(0-.mid); def ser: (.l|split("-")[0]); group_by(.d)|map(. as $D | ($D|capk(2)) as $c2 | ($c2|map(.l)) as $L2 | ($c2|map(.u)) as $U2 | ($c2|map({key:.u, value:ser})|from_entries) as $S2 | (16-($c2|length)) as $need | ($D|map(select(.u as $u | ($U2|index($u)) != null))|map(select(ser != $S2[.u]))|group_by(.u)|map(max_by(.mid))|sort_by(0-.mid)) as $fb | ($D|capk(3)|map(select(.l as $l | ($L2|index($l)) == null))) as $fc | {d:.[0].d, games:($D|map(.g)|unique|length), n2:($c2|length), need:$need, availB:($fb|length), availC:($fc|length), c2:($c2[0:16]|map({l,g,u,y,mid})), fb:((if $need>0 then $fb[0:$need] else [] end)|map({l,g,u,y,mid})), fc:((if $need>0 then $fc[0:$need] else [] end)|map({l,g,u,y,mid})), fb_all:($fb|map({l,g,u,y,mid}))})|.[]
```

**T4 per-date table** (`jq -c` on `S/t4_dabble_fill.jsonl`)

```
{d, games, n2, need, availB, availC, c2h:(.c2|map(.y)|add), c2e:((.c2|map(.mid)|add)*100|round/100), fbn:(.fb|length), fbh:(.fb|map(.y)|add), fbe:((.fb|map(.mid)|add // 0)*100|round/100), fcn:(.fc|length), fch:(.fc|map(.y)|add), fce:((.fc|map(.mid)|add // 0)*100|round/100)}
```

**T4 second-stat pair cells** (`jq -s -c` on `S/t4_dabble_fill.jsonl`; only players in the top-16 slip)

```
[.[] | . as $D | ($D.c2|map({key:.u, value:.})|from_entries) as $C | $D.fb_all[] | select($C[.u] != null) | . + {d:$D.d, y1:$C[.u].y, m1:$C[.u].mid, l1:$C[.u].l, short:($D.need > 0)}] | . as $R | def cell: if length==0 then {n:0} else {n:length, players:(map(.u)|unique|length), games:(map(.g)|unique|length), hit2:((map(.y)|add/length)*1000|round/10), mid2:((map(.mid)|add/length)*1000|round/10), z2:((map(.y-.mid)|add) / ((group_by(.g)|map((map(.y-.mid)|add) as $s | $s*$s)|add|sqrt) + 0.000001)*100|round/100), hit1:((map(.y1)|add/length)*1000|round/10), mid1:((map(.m1)|add/length)*1000|round/10), both_real:(map(.y*.y1)|add), both_exp_indep:((map(.mid*.m1)|add)*100|round/100), miss2:(map(1-.y)|add), miss1:(map(1-.y1)|add), comiss:(map((1-.y)*(1-.y1))|add), comiss_exp:((map((1-.mid)*(1-.m1))|add)*100|round/100)} end; {all:($R|cell), short_dates:($R|map(select(.short))|cell), full_dates:($R|map(select(.short|not))|cell), nba:($R|map(select(.l|startswith("KXNBA")))|cell), nhl:($R|map(select(.l|startswith("KXNHL")))|cell), yes_yes:($R|map(select((.l|split(":")[1])=="yes" and (.l1|split(":")[1])=="yes"))|cell), opp:($R|map(select((.l|split(":")[1])!=(.l1|split(":")[1])))|cell), no_no:($R|map(select((.l|split(":")[1])=="no" and (.l1|split(":")[1])=="no"))|cell), h1:($R|map(select(.d < "2026-12-17"))|cell), h2:($R|map(select(.d >= "2026-12-17"))|cell)}
```

## Check values

- Era A (builds up to Dec 28 4:31 AM PT) equals CLA-802's `shadow_k60_pool.jsonl`: anchors 967 / 700 EV / 167 NB / 100 LA / 27 REPRICE / 48 crossed; boosters 4,180 / 2,800 / 992 / 388 / 21; core 1,773 / 1,229 / 398 / 146 / 15.
- Era B: anchors 1,174 / 921 / 148 / 105 / 10; boosters 6,191 / 5,057 / 513 / 621 / 49; core 2,781 / 2,349 / 221 / 211 / 10.
- T4 cap 2 equals CLA-802 P4: 11 full slips, 169 hits against 169.21 expected.
- T3: 161 pregame two-sided legs; 96c+ 36 of 36.

## Traps met

- A first version of the pair-cell program failed on `number and null cannot be multiplied`: `fb_all` is built from every cap-2 player, but `c2` is cut to the top 16, so a lookup can be null. Guard with `select($C[.u] != null)`.
- Listener stream files are `.jsonl.zst`; `zstd` and `python3` are refused here, so no listener row was read.
- Listener status at 2:06 AM PT showed `writes_paused: true` since 10:04:31 UTC; at 2:21 AM it was false. Free space was 19 GB and the lake 75–86 MB, so neither guard in `BronzeWriter.check_disk` was true at the time of reading. Cause not established.
