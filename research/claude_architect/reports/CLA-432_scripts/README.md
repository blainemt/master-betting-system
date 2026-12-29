# CLA-432 scripts: post-mortem of placed NHL tickets against pregame projected PP1 unit changes (NHL-05)

Research and shadow only. Nothing here places a bet, sends an RFQ, changes a probability, a stake or production code. Stage rows carry `action: "LOG_ONLY"`, `applied: false`, `stake_usd_change: 0`.

`python3` was refused in this runner ("requires approval"), so every number in the report comes from the inline `jq` programs below. They are saved here verbatim as one-line bodies. `jq -f` is refused too, so to re-run one, paste the body between single quotes. `R` = `research/claude_architect/reports`, `S` = `R/CLA-432_scripts`. Use absolute paths in this runner.

No SQLite file, parquet, protected app or network source was opened. No Dec 27+ result was opened: every graded row is from Dec 3 to Dec 26.

## Inputs (all from earlier briefs)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 | every leg of 277 placed Kalshi tickets, Dec 3–26, with `ticket`, `y` (leg result 1/0), `a` (ask), `stake`, `cls`, `sport` |
| `R/CLA-338_scripts/panel338.jsonl` | 2,656 | NHL leg rows with projected-PP1 class `chg` (`STAY`/`PROMOTED`/`DEMOTED`/`OFF`, null when no pregame page), `proj`, `inow`, `il`, outcome `w`; sources `trk` (tracked), `d26` (Dec 26 tracked), `plc` (placed) |
| `R/CLA-153_scripts/pj.jsonl` | 11,412 | realised last-game unit class `c` (`STAY`, `UPL`, `DNL`, `INCV`, `UPV`, `RET`, `NONE`, `NA`) per skater-game |
| `R/CLA-338_scripts/pt338.jsonl` | 12,046 | team-game rows (`kd: "tg"`) with `nprom`, `ndem`, `page` |
| `R/CLA-340_scripts/elig340.jsonl` | 14,215 | realised power-play points `ppp` per skater-game |

## Outputs

| File | Rows | Content |
|---|---:|---|
| `legs432.jsonl` | 10,953 | audit rows + `ser` (series) + `pl` (NHL player join: `k`, `t`, `th`, `chg`, `c153`, `page`, `lead`, `age`, `proj`, `il`, `inow`, `pts`, `w`, `mid`, `pask`); `pl` null for non-NHL and NHL game lines |
| `tk432.jsonl` | 147 | NHL-bearing tickets, every leg compact (`tk`, `sd`, `sport`, `cls`, `y`, `a`, `ser`, `g`, `th`, `k`, `t`, `chg`, `c153`, `proj`, `il`, `inow`) |
| `pm432_tickets.jsonl` | 147 | shadow stage, schema `cla432.nhl05.pm.v1` |

## Golden values

| Check | Value |
|---|---|
| NHL ticket-legs in `legs432.jsonl` | 2,018 (PTS 832, GOAL 641, AST 261, TOTAL 125, SPREAD 95, GAME 35, TEAMTOTAL 29) |
| NHL player legs joined to `panel338` | 1,689; with a projected class 1,028; `w` disagrees with `y` on 0 rows |
| NHL-bearing tickets | 147, $306.98 staked, 2 clean, 6 with one miss, median 34 legs and 6 misses |
| Misses on those tickets | 890 total, 284 NHL, 232 NHL player props |
| Placed NHL player legs with an ask | 1,597 ticket-legs, 656 unique (655 NO, 1 YES) |
| Stage rule counts | `BLOCK_STANDING_NO_PLAYER_CEILING` 124, `WARN_LEG_REUSE_OVER_40PCT_WAVE` 90, `LOG_THREE_PLUS_ONE_UNIT` 15, `BLOCK_YES_PROP_NOT_PROT_SERIES` 4 |

## Programs (run order)

### 1. Build `legs432.jsonl`

```
cat R/CLA-338_scripts/panel338.jsonl R/CLA-153_scripts/pj.jsonl R/CLA-269_scripts/audit_legs_replay.jsonl | jq -n -c '<body>' > S/legs432.jsonl
```

```
reduce inputs as $r ({P:{},C:{},A:[]}; if ($r|has("gid")) then .C[$r.sd+"|"+$r.t+"|"+$r.k]=$r.c elif ($r|has("gk")) then (if (.P[$r.tk+"|"+$r.side]==null or $r.src=="plc") then .P[$r.tk+"|"+$r.side]=$r else . end) elif ($r|has("ticket")) then .A+=[$r] else . end) | .P as $P | .C as $C | .A[] | ($P[.tk+"|"+.sd]) as $p | . + {ser:(.tk|split("-")[0]), pl:(if $p then {src:$p.src, k:$p.k, t:$p.t, th:$p.th, chg:$p.chg, c153:($C[($p.sd)+"|"+$p.t+"|"+$p.k] // $p.c153), page:$p.page, lead:$p.lead, age:$p.age, proj:$p.proj, il:$p.il, inow:$p.inow, pts:$p.pts, w:$p.w, mid:$p.mid, pask:$p.ask} else null end)}
```

Note: in the audit file `sd` is the side; in `panel338` `sd` is the slate date and `side` is the side.

### 2. Build `tk432.jsonl`

```
jq -s -c '<body>' S/legs432.jsonl > S/tk432.jsonl
```

```
group_by(.ticket) | map(select(any(.[]; .sport=="nhl"))) | .[] | {ticket:.[0].ticket, d:.[0].d, tag:.[0].tag, stake:.[0].stake, n:length, miss:(map(1 - .y)|add), nhl:(map(select(.sport=="nhl"))|length), noask:(map(select(.a==null))|length), legs:(map({tk, sd, sport, cls, y, a, ser, g:(.tk|split("-")[1]), th:.pl.th, k:.pl.k, t:.pl.t, chg:.pl.chg, c153:.pl.c153, proj:.pl.proj, il:.pl.il, inow:.pl.inow}))}
```

### 3. Placed leg cells (report section 3), `jq -s -c` on `S/legs432.jsonl`

```
def cs: (length) as $n | (map(.r)|add/$n) as $m | (group_by(.g)|map((map(.r - $m)|add) as $s | $s*$s)|add) as $v | {n:$n, games:(map(.g)|unique|length), hit:((map(.y)|add)/$n*1000|round/10), ask:((map(.a)|add)/$n*1000|round/10), diff:($m*1000|round/10), se:(($v|sqrt)/$n*1000|round/10), xmiss:((map(.a - .y)|add)*10|round/10)}; map(select(.sport=="nhl" and .pl!=null and .a!=null)) | map(. + {g:(.tk|split("-")[1]), r:(.y - .a), cl:(.pl.chg // "NOPAGE"), u:(.tk+"|"+.sd)}) | {noask:0, tl_all:(cs), tl_by:(group_by(.cl)|map({c:.[0].cl} + cs)), uq_by:(group_by(.u)|map(.[0] + {cp:length})|group_by(.cl)|map({c:.[0].cl} + cs)), uq_all:(group_by(.u)|map(.[0])|cs), c153_tl:(map(select(.pl.c153!=null))|group_by(.pl.c153)|map({c:.[0].pl.c153} + cs))}
```

```
def cs: (length) as $n | (map(.r)|add/$n) as $m | (group_by(.g)|map((map(.r - $m)|add) as $s | $s*$s)|add) as $v | {n:$n, games:(map(.g)|unique|length), hit:((map(.y)|add)/$n*1000|round/10), ask:((map(.a)|add)/$n*1000|round/10), diff:($m*1000|round/10), se:(($v|sqrt)/$n*1000|round/10)}; map(select(.sport=="nhl" and .pl!=null and .a!=null)) | map(. + {g:(.tk|split("-")[1]), r:(.y - .a), cl:(.pl.chg // "NOPAGE"), u:(.tk+"|"+.sd), st:(.ser|sub("KXNHL";"")), pu:((.pl.proj|tostring)+"/"+(.pl.inow|tostring))}) | (group_by(.u)|map(.[0] + {cp:length})) as $U | {uq_c153:($U|map(select(.pl.c153!=null))|group_by(.pl.c153)|map({c:.[0].pl.c153} + cs)), uq_stat_cls:($U|group_by([.st,.cl])|map({s:.[0].st,c:.[0].cl} + cs)), uq_projnow:($U|map(select(.pl.chg!=null))|group_by(.pu)|map({pu:.[0].pu} + cs + {miss:(map(1 - .y)|add)})), uq_rung:($U|group_by([.st,.pl.th])|map({s:.[0].st,th:.[0].pl.th} + cs)), sides:($U|group_by(.sd)|map({s:.[0].sd,n:length}))}
```

Calibration buckets and 85c+/90c+ by class:

```
map(select(.sport=="nhl" and .pl!=null and .a!=null)) | group_by(.tk+.sd) | map(.[0] + {cp:length}) | map(. + {b:(if .a >= 0.95 then "95+" elif .a >= 0.90 then "90-95" elif .a >= 0.85 then "85-90" elif .a >= 0.80 then "80-85" else "lt80" end), cl:(.pl.chg // "NOPAGE")}) | {buckets:(group_by(.b)|map({b:.[0].b, n:length, hit:((map(.y)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10), brier:((map(pow(.y - .a;2))|add)/length*10000|round/10000)})), hi85_by_cls:(map(select(.a >= 0.85))|group_by(.cl)|map({c:.[0].cl, n:length, hit:((map(.y)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10)})), hi90_by_cls:(map(select(.a >= 0.90))|group_by(.cl)|map({c:.[0].cl, n:length, hit:((map(.y)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10)}))}
```

NHL YES legs on placed tickets:

```
map(select(.sport=="nhl" and .sd=="yes")) | group_by(.cls) | map({c:.[0].cls, n:length, uniq:(map(.tk)|unique|length), hit:(map(.y)|add), ask:((map(.a // 0)|add)/length*1000|round/10), dates:(map(.d)|unique), tickets:(map(.ticket)|unique|length), ser:(map(.ser)|unique)})
```

### 4. Ticket summary and veto counterfactuals, `jq -s -c` on `S/tk432.jsonl`

```
{tickets:length, stake:(map(.stake)|add*100|round/100), clean:(map(select(.miss==0))|length), one:(map(select(.miss==1))|length), medlegs:(map(.n)|sort|.[length/2|floor]), medmiss:(map(.miss)|sort|.[length/2|floor]), allmiss_nhlprop:(map(select(.miss>0 and ([.legs[]|select(.y==0 and (.ser|test("PTS|AST|GOAL")|not))]|length)==0))|length), anymiss_nhl:(map(select(any(.legs[]; .y==0 and .sport=="nhl")))|length), nhl_only:(map(select(.nhl==.n))|length), byd:(group_by(.d)|map({d:.[0].d,t:length,clean:(map(select(.miss==0))|length),le1:(map(select(.miss<=1))|length),stake:(map(.stake)|add*100|round/100)})), misses:{all:(map(.miss)|add), nhl:(map([.legs[]|select(.y==0 and .sport=="nhl")]|length)|add), nhlprop:(map([.legs[]|select(.y==0 and (.ser|test("KXNHL(PTS|AST|GOAL)")))]|length)|add)}}
```

Veto counterfactuals (`pay` = stake divided by the ask product of the kept legs; legs without an ask count as 1):

```
def isprop: (.ser|test("KXNHL(PTS|AST|GOAL)")) and .sd=="no"; def lk: (.ser|test("KXNHL(PTS|AST)")) and .sd=="no"; def drop($r): if $r=="R0_all_nhl_no_ceilings" then isprop elif $r=="T1_proj_pp1_pts_ast" then (lk and .proj==true) elif $r=="T2_stay_pts_ast" then (lk and .chg=="STAY") elif $r=="T3_changed_any" then (isprop and (.chg=="PROMOTED" or .chg=="DEMOTED")) elif $r=="T4_c153_stay_pts_ast" then (lk and .c153=="STAY") elif $r=="T6_offunit_pts_ast" then (lk and .chg=="OFF") elif $r=="C1_rung1_pts_ast" then (lk and .th==1) else false end; def mult(L): (L|map(select(.a!=null and .a > 0)|.a)|reduce .[] as $x (1; . * $x)) as $p | (1 / $p); . as $T | ["R0_all_nhl_no_ceilings","T1_proj_pp1_pts_ast","T2_stay_pts_ast","T3_changed_any","T4_c153_stay_pts_ast","T6_offunit_pts_ast","C1_rung1_pts_ast"] | map(. as $r | $T | map(. as $t | ($t.legs|map(select(drop($r))))) as $D | {r:$r, legs_dropped:($D|map(length)|add), miss_dropped:($D|map(map(select(.y==0))|length)|add), hit_dropped:($D|map(map(select(.y==1))|length)|add), touched:($D|map(select(length>0))|length)} + ($T | map(. as $t | ($t.legs|map(select(drop($r)|not))) as $K | {m0:$t.miss, m1:($K|map(select(.y==0))|length), s:$t.stake, pay0:(if $t.miss==0 then $t.stake*mult($t.legs) else 0 end), pay1:(if ($K|map(select(.y==0))|length)==0 and ($K|length)>0 then $t.stake*mult($K) else 0 end)}) | {rescued:(map(select(.m0>0 and .m1==0))|length), rescued_ids_pay:(map(select(.m0>0 and .m1==0))|map(.pay1*100|round/100)), now_le1:(map(select(.m1<=1))|length), pay0:(map(.pay0)|add*100|round/100), pay1:(map(.pay1)|add*100|round/100)}))|.[]
```

Placebo (40 hash seeds; drop the same number of NHL PTS/AST NO legs at random):

```
def lk: (.ser|test("KXNHL(PTS|AST)")) and .sd=="no"; def h($s): ((.tk + $s)|explode|reduce .[] as $c (7; (. * 31 + $c) % 1000003)) % 1000; . as $T | ($T|map(.legs[]|select(lk))|length) as $pool | [535,468,410] | map(. as $nd | ($nd*1000/$pool) as $f | [range(0;40)|tostring] | map(. as $s | $T | map(. as $t | ($t.legs|map(select((lk and (h($s) < $f))|not))) as $K | ($t.legs|map(select(lk and (h($s) < $f)))) as $D | {m0:$t.miss, m1:($K|map(select(.y==0))|length), dm:($D|map(select(.y==0))|length), dl:($D|length)}) | {resc:(map(select(.m0>0 and .m1==0))|length), dm:(map(.dm)|add), dl:(map(.dl)|add)}) | {nd:$nd, pool:$pool, mean_resc:(map(.resc)|add/length), max_resc:(map(.resc)|max), p_ge3:(map(select(.resc>=3))|length), p_ge2:(map(select(.resc>=2))|length), mean_dl:(map(.dl)|add/length), mean_dm:(map(.dm)|add/length)})
```

Tickets whose misses are all NHL PTS/AST NO legs:

```
def lk: (.ser|test("KXNHL(PTS|AST)")) and .sd=="no"; map(select(.miss>0 and ([.legs[]|select(.y==0 and (lk|not))]|length)==0)) | map({ticket, d, tag, stake:(.stake*100|round/100), n, miss, missed:([.legs[]|select(.y==0)|(.tk|split("-")) as $p|{p:($p[2]+"-"+$p[3]), s:(.ser|sub("KXNHL";"")), a, chg, c153, proj, inow, g}])})|.[]
```

Leg reuse among missed NHL legs:

```
map(select(.legs!=null))|[.[].legs[]|select(.sport=="nhl" and .y==0)] | group_by(.tk+.sd) | {missed_unique:length, missed_tl:(map(length)|add), multi:(map(select(length>1))|length), multi_tl:(map(select(length>1)|length)|add), top:(sort_by(-length)|.[0:8]|map({tk:.[0].tk, cp:length, chg:.[0].chg, cls:.[0].cls}))}
```

Same projected-unit NO pairs on placed tickets:

```
def lk: (.ser|test("KXNHL(PTS|AST)")) and .sd=="no" and .a!=null; [.[] | .ticket as $tid | [.legs[]|select(lk and .proj==true)] | group_by(.g+.t) | .[] | select(length>1) | (unique_by(.k)) as $u | [range(0;$u|length) as $i | range($i+1;$u|length) as $j | {tid:$tid, u:($u[0].g+$u[0].t), y1:$u[$i].y, y2:$u[$j].y, e00:((1 - $u[$i].a)*(1 - $u[$j].a)), e11:($u[$i].a*$u[$j].a)}] | .[]] | {pairs:length, tickets:(map(.tid)|unique|length), units:(map(.u)|unique|length), both_miss:(map(select(.y1==0 and .y2==0))|length), exp_both_miss:(map(.e00)|add*10|round/10), both_hit:(map(select(.y1==1 and .y2==1))|length), exp_both_hit:(map(.e11)|add*10|round/10), unique_unit_pairs:(map(.u)|unique|length)}
```

Game-line legs (`cat R/CLA-338_scripts/pt338.jsonl S/tk432.jsonl | jq -n -c`); first program prints the list, second the change split:

```
[.[].legs[]|select(.ser=="KXNHLTOTAL" or .ser=="KXNHLTEAMTOTAL" or .ser=="KXNHLSPREAD")] | group_by(.tk+.sd) | map(.[0] + {cp:length}) | {n:length, tl:(map(.cp)|add), by:(group_by([.ser,.sd])|map({s:.[0].ser, side:.[0].sd, n:length, hit:(map(.y)|add), ask:((map(.a // 0)|add)/length*1000|round/10)})), misses:(map(select(.y==0))|map({tk, sd, a, cp, g}))}
```

```
reduce inputs as $r ({G:{},L:{}}; if ($r.kd=="tg") then .G[$r.sd+"|"+$r.t+$r.opp]={page:$r.page, ch:(($r.nprom // 0) + ($r.ndem // 0)), gf:$r.gf, ga:$r.ga, ou:$r.ou} elif ($r|has("ticket")) then reduce ($r.legs[]|select(.ser|test("KXNHL(TOTAL|SPREAD|TEAMTOTAL)"))) as $l (.; .L[$l.tk+$l.sd] = $l) else . end) | .G as $G | [.L[] | ("20" + (.g[0:2]) + "-12-" + .g[5:7]) as $d | ($d+"|"+(.g[7:])) as $key | . + {gm:($G[$key])}] | {n:length, matched:(map(select(.gm!=null))|length), paged:(map(select(.gm.page==true))|length), by_ch:(map(select(.gm.page==true))|group_by(.gm.ch > 0)|map({anychange:(.[0].gm.ch > 0), n:length, hit:(map(.y)|add), ask:((map(.a // 0)|add)/length*1000|round/10)})), unmatched:(map(select(.gm==null)|.g)|unique)}
```

Power-play point share of missed vs hit NO legs (`cat R/CLA-340_scripts/elig340.jsonl S/tk432.jsonl | jq -n -c`):

```
reduce inputs as $r ({E:{},L:{}}; if ($r|has("ppp")) then .E[$r.d+"|"+$r.T+"|"+($r.nm|ascii_downcase|gsub("[^a-z]";""))]={ppp:$r.ppp,pts:$r.pts,g:$r.g} else reduce ($r.legs[]|select((.ser|test("KXNHL(PTS|AST)")) and .sd=="no" and .k!=null)) as $l (.; .L[$l.tk] = $l) end) | .E as $E | [.L[] | . as $l | ("20" + (.g[0:2]) + "-" + ({"JAN":"01","DEC":"12"}[.g[2:5]]) + "-" + .g[5:7]) as $d | ($E[$d+"|"+.t+"|"+.k]) as $e | . + {e:$e}] | {n:length, joined:(map(select(.e!=null))|length), by:(map(select(.e!=null))|group_by([.ser, .y])|map({s:.[0].ser, y:.[0].y, n:length, ppp1:(map(select(.e.ppp>=1))|length), ppp_share:((map(select(.e.ppp>=1))|length)/length*100|round)})), miss_by_cls:(map(select(.e!=null and .y==0))|group_by(.chg)|map({c:.[0].chg, n:length, ppp1:(map(select(.e.ppp>=1))|length)}))}
```

### 5. Passed side and walk-forward, `jq -s -c` on `R/CLA-338_scripts/panel338.jsonl`

Unplaced tracked NO legs by class:

```
def cs: (length) as $n | (map(.r)|add/$n) as $m | (group_by(.gk)|map((map(.r - $m)|add) as $s | $s*$s)|add) as $v | {n:$n, games:(map(.gk)|unique|length), hit:((map(.w)|add)/$n*1000|round/10), ask:((map(.ask)|add)/$n*1000|round/10), diff:($m*1000|round/10), se:(($v|sqrt)/$n*1000|round/10)}; map(select(.src!="plc" and .w!=null and .ask!=null and .side=="no")) | map(. + {r:(.w - .ask), cl:(.chg // "NOPAGE")}) | {all:cs, by_cls:(group_by(.cl)|map({c:.[0].cl} + cs)), by_th_cls:(map(select(.series=="KXNHLPTS"))|group_by([.th,.cl])|map({th:.[0].th,c:.[0].cl} + cs)), hi85:(map(select(.ask>=0.85))|group_by(.cl)|map({c:.[0].cl} + cs)), c153:(map(select(.c153!=null))|group_by(.c153)|map({c:.[0].c153} + cs))}
```

Changed class at 85c+ by half:

```
def cs: (length) as $n | (map(.w - .ask)|add/$n) as $m | (group_by(.gk)|map((map(.w - .ask - $m)|add) as $s | $s*$s)|add) as $v | {n:$n, games:(map(.gk)|unique|length), hit:((map(.w)|add)/$n*1000|round/10), ask:((map(.ask)|add)/$n*1000|round/10), diff:($m*1000|round/10), se:(($v|sqrt)/$n*1000|round/10)}; map(select(.w!=null and .ask!=null and .side=="no" and .chg!=null and .ask >= 0.85)) | group_by(.tk) | map(.[0]) | map(. + {ch:(if (.chg=="PROMOTED" or .chg=="DEMOTED") then "CHANGED" else .chg end), h:(if .sd >= "2026-12-11" then "late" else "early" end)}) | {all:(group_by(.ch)|map({c:.[0].ch} + cs)), halves:(group_by([.ch,.h])|map({c:.[0].ch,h:.[0].h} + cs)), changed_by_stat:(map(select(.ch=="CHANGED"))|group_by(.series)|map({s:.[0].series} + cs)), changed_by_date:(map(select(.ch=="CHANGED"))|group_by(.sd)|map({d:.[0].sd, n:length, hit:(map(.w)|add)}))}
```

Walk-forward on placed legs (train on every panel row dated strictly before the test date; shrunk one-step offsets with prior weight 20):

```
def lg: (if . > 0.99 then 0.99 elif . < 0.01 then 0.01 else . end) as $p | ($p/(1 - $p)|log); def sg: 1/(1+(0 - .|exp)); def off(R): ((R|map(.w - .ask)|add // 0) / ((R|map(.ask*(1 - .ask))|add // 0) + 20)); map(select(.w!=null and .ask!=null and .chg!=null and .side=="no")) as $A | ($A|map(select(.src=="plc"))|map(.sd)|unique) as $D | [$D[] as $d | ($A|map(select($d > .sd))) as $tr | ($tr|length) as $ntr | ($A|map(select(.src=="plc" and .sd==$d))) as $te | (off($tr)) as $g | ($tr|group_by(.chg)|map({key:.[0].chg, value:off(.)})|from_entries) as $C | $te[] | . + {ntr:$ntr, pg:((.ask|lg) + $g|sg), pc:((.ask|lg) + ($C[.chg] // 0)|sg)}] | map(select(.ntr >= 100)) | {n:length, dates:(map(.sd)|unique), games:(map(.gk)|unique|length), hit:((map(.w)|add)/length*1000|round/10), b_ask:((map(pow(.w - .ask;2))|add)/length*100000|round/100000), b_glob:((map(pow(.w - .pg;2))|add)/length*100000|round/100000), b_cls:((map(pow(.w - .pc;2))|add)/length*100000|round/100000), by:(group_by(.chg)|map({c:.[0].chg, n:length, hit:((map(.w)|add)/length*1000|round/10), ask:((map(.ask)|add)/length*1000|round/10), pc:((map(.pc)|add)/length*1000|round/10)}))}
```

### 5b. October–November out-of-sample check (`cat R/CLA-153_scripts/pj.jsonl R/CLA-429_scripts/legs429.jsonl | jq -n -c`)

Leg cells by `c153`:

```
def cs: (length) as $n | (map(.r)|add/$n) as $m | (group_by(.gm)|map((map(.r - $m)|add) as $s | $s*$s)|add) as $v | {n:$n, games:(map(.gm)|unique|length), hit:((map(.y)|add)/$n*1000|round/10), ask:((map(.a)|add)/$n*1000|round/10), diff:($m*1000|round/10), se:(($v|sqrt)/$n*1000|round/10)}; reduce inputs as $r ({J:{},L:[]}; if ($r|has("gid")) then .J[$r.sd+"|"+$r.t] += [{k:$r.k, c:$r.c}] elif (($r.ser // "")|test("KXNHL(PTS|AST|GOAL)")) and ("2026-12-01" > $r.gd) and $r.o != "void" and $r.a != null then .L += [$r] else . end) | .J as $J | [.L[] | ({"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"}[.tm] // .tm) as $kc | (.t|split("-")[2]) as $code | ($code[($kc|length):]|ascii_downcase|gsub("[0-9]";"")) as $nm | ($nm[0:1]) as $ini | ($nm[1:]) as $sur | [($J[.gd+"|"+.tm] // [])[] | select((.k|startswith($ini)) and (.k|endswith($sur)))] as $mm | . + {nmatch:($mm|length), c153:(if ($mm|length)==1 then $mm[0].c else null end), y:(if .o=="hit" then 1 else 0 end), gm:(.t|split("-")[1])}] as $X | ($X|map(select(.side=="no"))) as $N | {legs:($X|length), matched:($X|map(select(.nmatch==1))|length), side:($X|group_by(.side)|map({s:.[0].side,n:length})), tl_all:($N|map(. + {r:(.y - .a)})|cs), tl:($N|map(select(.c153!=null)|. + {r:(.y - .a)})|group_by(.c153)|map({c:.[0].c153} + cs)), uq:($N|map(select(.c153!=null)|. + {r:(.y - .a)})|group_by(.t)|map(.[0])|group_by(.c153)|map({c:.[0].c153} + cs))}
```

Ticket rescues (golden: 106 tickets, 23 dates, 2 clean, 6 with at most one miss, T4 rescues 2, R0 rescues 17):

```
reduce inputs as $r ({J:{},L:[]}; if ($r|has("gid")) then .J[$r.sd+"|"+$r.t] += [{k:$r.k, c:$r.c}] elif ($r|has("nl")) and ("2026-12-01" > $r.sd) then .L += [$r] else . end) | .J as $J | [.L[] | (.tm // "") as $tm | (.ser // "") as $ser | ({"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"}[$tm] // $tm) as $kc | (if ($ser|test("KXNHL(PTS|AST|GOAL)")) then ((.t|split("-")[2])[($kc|length):]|ascii_downcase|gsub("[0-9]";"")) else "" end) as $nm | [($J[(.gd // "")+"|"+$tm] // [])[] | select(($nm|length) > 1 and (.k|startswith($nm[0:1])) and (.k|endswith($nm[1:])))] as $mm | . + {ser:$ser, c153:(if ($mm|length)==1 then $mm[0].c else null end)}] | group_by(.tk) | map({tk:.[0].tk, sd:.[0].sd, nl:.[0].nl, nm:.[0].nm, nhl:length, nhl_miss:(map(select(.o=="miss"))|length), t4:(map(select(.o=="miss" and (.ser|test("KXNHL(PTS|AST)")) and .side=="no" and .c153=="STAY"))|length), r0:(map(select(.o=="miss" and (.ser|test("KXNHL(PTS|AST|GOAL)")) and .side=="no"))|length)}) | {tickets:length, dates:(map(.sd)|unique|length), clean:(map(select(.nm==0))|length), le1:(map(select(.nm <= 1))|length), allmiss_nhl:(map(select(.nm > 0 and .nm == .nhl_miss))|length), rescue_t4:(map(select(.nm > 0 and .nm == .t4))|length), rescue_r0:(map(select(.nm > 0 and .nm == .r0))|length), med_legs:(map(.nl)|sort|.[length/2|floor]), med_miss:(map(.nm)|sort|.[length/2|floor])}
```

Trap: some `legs429` rows have a null team; `{...}[null]` stops jq with "Cannot index object with null", so bind `(.tm // "")` first.

Dabble slips with NHL legs (`cat R/CLA-338_scripts/pt338.jsonl R/CLA-242_scripts/slip_in_dabble.jsonl | jq -n -c`):

```
reduce inputs as $r ({P:{},S:[]}; if ($r.kd=="pl") then .P[$r.sd+"|"+$r.k]={chg:$r.chg, page:$r.page, inow:$r.inow} elif ($r|has("slip_id")) then .S+=[$r] else . end) | .P as $P | .S | map(. + {pc:(if .sport=="nhl" then ($P[.slate_date+"|"+.player_key].chg // "NOPAGE") else null end)}) | group_by(.slip_id) | map(select(any(.[]; .sport=="nhl"))) | {slips:length, sizes:(map(length)|group_by(.)|map({s:.[0],n:length})), legs:(map(length)|add), nhl_legs:(map(map(select(.sport=="nhl"))|length)|add), clean:(map(select(all(.[]; .result!=0)))|length), le1:(map(select((map(select(.result==0))|length) <= 1))|length), nhl_by_cls:([.[][]|select(.sport=="nhl")]|group_by(.pc)|map({c:.[0].pc, n:length, graded:(map(select(.result!=null))|length), hit:(map(select(.result==1))|length)})), all_miss_nhl:(map(select((map(select(.result==0))|length) > 0 and all(.[]|select(.result==0); .sport=="nhl")))|length), rescue_skip_changed:(map(select((map(select(.result==0))|length) > 0 and all(.[]|select(.result==0); .pc=="PROMOTED" or .pc=="DEMOTED")))|length), one_miss_changed:(map(select((map(select(.result==0))|length)==1 and any(.[]; .result==0 and (.pc=="PROMOTED" or .pc=="DEMOTED"))))|length), dates:(map(.[0].slate_date)|unique|length)}
```

By class, side, stat and line (cells with 8+ legs):

```
reduce inputs as $r ({P:{},S:[]}; if ($r.kd=="pl") then .P[$r.sd+"|"+$r.k]={chg:$r.chg} elif ($r|has("slip_id")) then .S+=[$r] else . end) | .P as $P | .S | map(select(.sport=="nhl" and .result!=null) | . + {pc:($P[.slate_date+"|"+.player_key].chg // "NOPAGE")}) | group_by([.pc, .side, .stat, .line]) | map({c:.[0].pc, s:.[0].side, st:.[0].stat, l:.[0].line, n:length, hit:(map(.result)|add)}) | map(select(.n >= 8))
```

### 6. Shadow stage `cla432.nhl05.pm.v1`

```
jq -s -c '<body>' S/tk432.jsonl > S/pm432_tickets.jsonl
```

```
def isp: (.ser|test("KXNHL(PTS|AST|GOAL)")); def lk: (.ser|test("KXNHL(PTS|AST)")); def tch: (.chg=="STAY" or .chg=="PROMOTED" or .chg=="DEMOTED"); (reduce .[] as $t ({}; reduce ($t.legs|map(.tk+":"+.sd)|unique)[] as $l (.; .[$t.d+"|"+$l] += 1))) as $CP | (group_by(.d)|map({key:.[0].d, value:length})|from_entries) as $W | .[] | . as $t | ($t.legs|map(select(isp and .sd=="no"))) as $P | ($t.legs|map(select(isp and .sd=="yes"))) as $Y | ([$t.legs[]|select(lk and .sd=="no" and .proj==true)]|group_by(.g+"|"+.t)|map(map(.k)|unique|length)|max // 0) as $UM | ($t.legs|map(.tk+":"+.sd)|unique|map($CP[$t.d+"|"+.])|max) as $RM | {schema:"cla432.nhl05.pm.v1", ticket:$t.ticket, slate_date:$t.d, tag:$t.tag, stake_usd:($t.stake*100|round/100), n_legs:$t.n, n_miss:$t.miss, n_nhl_legs:$t.nhl, nhl_player_no_ceiling_legs:($P|length), nhl_player_no_ceiling_miss:($P|map(select(.y==0))|length), nhl_player_yes_legs:($Y|length), yes_not_prot_series:($Y|map(select((.ser|test("PROT"))|not))|length), pp1_class_known_legs:($P|map(select(.chg!=null))|length), pp1_touched_legs:($P|map(select(tch))|length), pp1_touched_miss:($P|map(select(tch and .y==0))|length), changed_legs:($P|map(select(.chg=="PROMOTED" or .chg=="DEMOTED"))|length), changed_miss:($P|map(select((.chg=="PROMOTED" or .chg=="DEMOTED") and .y==0))|length), max_players_one_proj_unit:$UM, max_leg_copies_in_wave:$RM, wave_tickets:$W[$t.d], max_leg_share_of_wave:(($RM/$W[$t.d])*100|round/100), misses_all_nhl_player_no:(($t.miss>0) and (($t.legs|map(select(.y==0 and ((isp and .sd=="no")|not)))|length)==0)), rules:([(if ($P|length)>0 then "BLOCK_STANDING_NO_PLAYER_CEILING" else empty end), (if ($Y|map(select((.ser|test("PROT"))|not))|length)>0 then "BLOCK_YES_PROP_NOT_PROT_SERIES" else empty end), (if ($RM/$W[$t.d]) > 0.4 and $W[$t.d] >= 5 then "WARN_LEG_REUSE_OVER_40PCT_WAVE" else empty end), (if $UM >= 3 then "LOG_THREE_PLUS_ONE_UNIT" else empty end)]), action:"LOG_ONLY", applied:false, stake_usd_change:0}
```

Known limits of the stage as run: `wave_tickets` counts only NHL-bearing tickets of the slate (the replay universe here), not every ticket of the wave; the `PROT` test is on the series prefix (text before the first hyphen), so Washington's Protas tickers do not count as protected; `max_leg_copies_in_wave` counts any leg (NBA included) among those tickets.

## Traps met

- `python3 -c` refused. Programs with `<` are fine without a redirect; with `>` redirect put the larger side first (`$d > .sd`).
- `group_by(.gm.ch>0)` without spaces failed to parse (`unexpected '>'`); write `.gm.ch > 0`.
- `.tk|split("-")[2]+"-"+(.tk|...)` fails (the second `.tk` runs on a string); bind `(.tk|split("-")) as $p` first.
- 180 NHL ticket-legs have a null ask (mostly Dec 15, Dec 22 and game lines); every price cell filters `.a != null` first.
