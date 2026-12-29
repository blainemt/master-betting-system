# CLA-734 scripts (post-mortem on CLA-703 Booster Count v2.2, pass 2)

All work ran as inline `jq` (python3 needed approval and was not used). Paths are relative to
`/workspace/master-betting/research/claude_architect/reports/`. Inputs are read-only sibling extracts:

- `CLA-715_scripts/placed_asof.jsonl` (7,358 graded placed Kalshi ticket-legs, NBA/NHL/NCAAB, slates Dec 1–23; placement time `pt`, ask paid `a`, outcome `y`, last tracker quote at/before placement `q1`)
- `CLA-715_scripts/placed_paths.jsonl` (16,293 tracker quote rows for 2,457 placed legs; `t`/`tip` Pacific wall clock read as UTC, same frame as `pt`)
- `CLA-703_scripts/c703.jsonl` (27,844 tracker legs, first/T-3h/last mids, walk-forward hazard `hz`)
- `CLA-088_scripts/legs_u.jsonl` (1,089 graded Dabble legs, Oct 21–Dec 25) and `CLA-055_scripts/legs_graded.jsonl` (704 graded Dabble legs)

No Dec 27+ outcome is read: the latest placed slate is Dec 23, the latest Dabble date Dec 25.

## Files

| File | What |
|---|---|
| `x734.jsonl` | P0: placed ticket-legs + last pre-tip tracker quote (`aL`,`bL`,`mL`,`wL`,`tL`), quote age at placement `age1`, lead `lead1` (min), post-placement quote count `npost` |
| `x734b.jsonl` | P0b: adds v2.2 `k` class, event code `ev`, *PROT standard-twin quote `tq` (CLA-303: PROT mid = standard mid), `mLx` (last pre-tip mid; twin for PROT), `tLx`, `hz`, `src` |
| `replay_placed_stage_f.jsonl` | P10: CLA-703 `stage_f_leg_features.jq` run unchanged on 7,233 placed ticket-legs (venue kalshi, `k_mid_now` = ask paid, age 0) |
| `replay_placed_ladder.jsonl` | P12: `stage_l_ladder_check.jq` on the 190 placed tickets |
| `stage_l_ladder_check.jq` | New stage L (ladder feasibility) |
| `fixtures_ladder.jsonl`, `expected_ladder.jsonl` | 4 stage-L fixtures and their jq output |
| `ledger_entry_cla734.json` | Multiple-testing ledger entry |

## Programs (verbatim bodies; run as `jq … 'BODY' input > output`)

P0 (build `x734.jsonl`; input `cat CLA-715_scripts/placed_paths.jsonl CLA-703_scripts/c703.jsonl CLA-715_scripts/placed_asof.jsonl | jq -n -c`):
```
reduce inputs as $r ({P:{},Q:{},R:[]}; if ($r|has("pt")) then .R += [$r] elif ($r|has("pF")) then .Q[$r.l] = {pF:$r.pF,pE:$r.pE,pL:$r.pL,wF:$r.wF,wL:$r.wL,hz:$r.hz,cy:$r.cy,ck:$r.ck,ent:$r.ent} elif ($r|has("mg")) then .P[$r.l] += [$r] else . end) | . as $A | $A.R[] | . as $x | (($A.P[$x.l] // []) | sort_by(.t)) as $path | ($path | map(select(.tip > .t and .b != null and .b > 0 and .a != null))) as $pre | ($pre|last) as $qL | ($path|map(select(.t > $x.pt and .tip > .t and .b != null and .b > 0))|length) as $npost | ($x.l|split(":")[0]|split("-")[0]) as $ser | ($x + {ser:$ser, prot_ser:($ser|test("PROT")), m1:(if ($x.b1 != null and $x.b1 > 0 and $x.a1 != null) then (($x.a1 + $x.b1)/2) else null end), w1:(if ($x.b1 != null and $x.a1 != null) then ((($x.a1 - $x.b1)*100)|round) else null end), age1:(if $x.q1t != null then ($x.pt - $x.q1t) else null end), lead1:(if ($x.tip != null) then (($x.tip - $x.pt)/60|floor) else null end), aL:$qL.a, bL:$qL.b, tL:$qL.t, mL:(if $qL != null then (($qL.a + $qL.b)/2) else null end), wL:(if $qL != null then ((($qL.a - $qL.b)*100)|round) else null end), npost:$npost} + {q:($A.Q[$x.l])})
```

P0b (build `x734b.jsonl`; input `cat CLA-703_scripts/c703.jsonl CLA-734_scripts/x734.jsonl | jq -n -c`):
```
def cl: if (.ser|test("TOTAL")) then "tail_total" elif (.ser|test("SPREAD|GAME")) then "team_line" elif .side=="yes" then (if .prot_ser then "prot_yes" else "unprot_yes_prop" end) else "player_no" end; reduce inputs as $r ({Q:{},R:[]}; if ($r|has("pF")) then .Q[$r.l]={pF:$r.pF,pE:$r.pE,pL:$r.pL,wF:$r.wF,wL:$r.wL,hz:$r.hz,cy:$r.cy,ent:$r.ent,tipE:(($r.tip+"Z")|fromdateiso8601),ldL:$r.ldL} elif ($r|has("pt")) then .R += [$r] else . end) | . as $A | $A.R[] | (if .prot_ser then $A.Q[(.l|sub("PROT-";"-"))] else .q end) as $tq | del(.q) + {k:cl, ev:(.l|split("-")[1]), tq:$tq, mLx:(if .prot_ser then ($tq.pL // null) else (.mL // $tq.pL // null) end), wLx:(if .prot_ser then ($tq.wL // null) else (.wL // $tq.wL // null) end), tLx:(if .prot_ser then (if $tq != null then ($tq.tipE - 60*$tq.ldL) else null end) elif .mL != null then .tL elif $tq != null then ($tq.tipE - 60*$tq.ldL) else null end), pFx:($tq.pF // null), hz:($tq.hz // null), src:(if .prot_ser then (if $tq != null then "twin" else "none" end) elif .mL != null then "path" elif $tq != null then "q669" else "none" end)}
```

Common prefix for P2–P9 (`jq -s -c` on `x734b.jsonl`):
```
map(. + {leadX:(if .lead1 != null then .lead1 elif .tq != null then ((.tq.tipE - .pt)/60|floor) else null end)})
```
Unique legs are always `group_by(.l) | map(min_by(.pt))` (first placement of each leg; CLA-715 copy-inflation rule). Leg SEs are clustered by event code `ev`; ticket SEs by slate date.

P2 (§3.2 drift by class and half):
```
def st(p): . as $A | ($A|length) as $n | (if $n == 0 then {n:0} else ($A|map(.y - (p))|add/$n) as $m | ($A|group_by(.ev)|map((map(.y - (p))|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, miss:($A|map(1 - .y)|add), hit:($A|map(.y)|add/$n*1000|round/10), d_ask:(($A|map(.y - .a)|add/$n)*1000|round/10), d_mL:($m*1000|round/10), se:($se*1000|round/10), ask:(($A|map(.a)|add/$n)*1000|round/10), mL:(($A|map(.mLx)|add/$n)*1000|round/10)} end); def kb: if .s=="ncaab" then "ncaab" elif (.k=="team_line" or .k=="tail_total") then "team" else .k end; PREFIX | map(select(.a != null and .mLx != null and .tLx != null and .tLx > .pt and .leadX != null and .leadX > 0)) | group_by(.l) | map(min_by(.pt)) | {n:length, by_k:(group_by(kb)|map({k:(.[0]|kb), all:st(.mLx), fell3:(map(select(.mLx - .a <= -0.025))|st(.mLx)), rest:(map(select(.mLx - .a > -0.025))|st(.mLx)), H1:(map(select(.d < "2026-12-14"))|st(.mLx)), H2:(map(select(.d >= "2026-12-14"))|st(.mLx))}))}
```

P3 (§3.3 two-sided late-requote drop rules):
```
def kb: (as P2); def drop($r): if $r == "floor" then (if .k == "prot_yes" then .mLx < 0.96 else .mLx < 0.85 end) elif $r == "fall3" then (.mLx - .a <= -0.025) elif $r == "fall3_ncaab" then (.s == "ncaab" and .mLx - .a <= -0.025) elif $r == "floor_noprot" then (.k != "prot_yes" and .mLx < 0.85) elif $r == "prot96" then (.k == "prot_yes" and .mLx < 0.96) else false end; PREFIX | map(. + {ev_ok:(.a != null and .mLx != null and .tLx != null and .tLx > .pt and .leadX != null and .leadX > 0)}) | . as $R | (map(select(.ev_ok)) | group_by(.l) | map(min_by(.pt))) as $U | ["floor","floor_noprot","prot96","fall3","fall3_ncaab"] | map(. as $r | ($U|map(select(drop($r)))) as $D | {rule:$r, uniq_dropped:($D|length), miss_dropped:($D|map(1 - .y)|add), hits_dropped:($D|map(.y)|add), exp_miss_ask:(($D|map(1 - .a)|add // 0)*10|round/10), excess:((($D|map(1 - .y)|add // 0) - ($D|map(1 - .a)|add // 0))*10|round/10), by_k:($D|group_by(kb)|map([(.[0]|kb), length, (map(1 - .y)|add)])), tickets:($R | group_by(.c) | map(select((map(1 - .y)|add) > 0)) | {with_miss:length, rescued:(map(select(all(.[]; .y == 1 or (.ev_ok and drop($r)))))|length), legs_dropped_mean:((map(map(select(.ev_ok and drop($r)))|length)|add)/length*10|round/10)})})
```

P4 (§3.4 count truncation; safest K legs per ticket by ask, one per event):
```
def clean715: (.s != "ncaab") and (.k != "unprot_yes_prop") and (if .k == "prot_yes" then .a >= 0.96 else true end) and ((.leadX // 1) > 0); def kal_ok: (.s != "ncaab") and (.k != "unprot_yes_prop") and (.k != "player_no") and (if .k == "prot_yes" then .a >= 0.96 else true end); def trunc($K; f): map(select(f)) | group_by(.ev) | map(max_by(.a)) | sort_by(0 - .a) | if length >= $K then .[0:$K] else null end; def cell($K; f): map(trunc($K; f) as $t | if $t == null then empty else {d:.[0].d, pred:($t|map(.a)|reduce .[] as $p (1; . * $p)), clean:(if all($t[]; .y == 1) then 1 else 0 end), miss:($t|map(1 - .y)|add), emiss:($t|map(1 - .a)|add)} end) | . as $T | ($T|length) as $n | if $n == 0 then {K:$K, n:0} else ($T|map(.clean - .pred)|add/$n) as $m | ($T|group_by(.d)|map((map(.clean - .pred)|add) - length*$m)|map(.*.)|add|sqrt/$n) as $se | {K:$K, t:$n, dt:($T|map(.d)|unique|length), clean:(($T|map(.clean)|add/$n)*1000|round/1000), pred:(($T|map(.pred)|add/$n)*1000|round/1000), cal:($m*1000|round/1000), se:($se*1000|round/1000), xmiss:((($T|map(.miss - .emiss)|add)/$n)*100|round/100)} end; PREFIX | [.[] | select(.a != null and .a > 0)] | group_by(.c) as $G | {all_legs:([3,5,8,12,16,24]|map(. as $K | $G|cell($K; true))), clean715:([3,5,8,12,16]|map(. as $K | $G|cell($K; clean715))), kalshi_ok:([1,2,3,4,5]|map(. as $K | $G|cell($K; kal_ok))), H1_all:([3,5,8,16]|map(. as $K | $G|map(select(.[0].d < "2026-12-14"))|cell($K; true))), H2_all:([3,5,8,16]|map(. as $K | $G|map(select(.[0].d >= "2026-12-14"))|cell($K; true))), player_no_only:([3,5,8,12]|map(. as $K | $G|cell($K; .k == "player_no")))}
```
(The `all_legs`/`kalshi_ok` and `clean715`/halves/`player_no_only` cells ran as two calls; the second call also printed `by_pred`, the actual tickets grouped by product of asks.)

P5 (§3.1 v2.2 block reasons on unique placed legs, two-sided):
```
def reasons: [ (if .s == "ncaab" then "NCAAB" else empty end), (if .k == "unprot_yes_prop" then "UNPROT_YES_PROP" else empty end), (if .k == "player_no" then "PLAYER_NO_CEILING" else empty end), (if (.k == "prot_yes" and .a < 0.96) then "PROT_FLOOR_96" else empty end), (if ((.leadX // 1) <= 0) then "IN_PLAY" else empty end) ]; def st: . as $A | ($A|length) as $n | (if $n == 0 then {n:0} else ($A|map(.y - .a)|add/$n) as $m | ($A|group_by(.ev)|map((map(.y - .a)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, ev:($A|map(.ev)|unique|length), dt:($A|map(.d)|unique|length), miss:($A|map(1 - .y)|add), xmiss:((($A|map(.a - .y)|add))*10|round/10), d:($m*1000|round/10), z:(if $se > 0 then ($m/$se*100|round/100) else null end)} end); PREFIX | [.[] | select(.a != null and .a > 0)] | map(. + {rs:reasons}) | . as $R | (group_by(.l)|map(min_by(.pt))) as $U | {first_reason:($U|group_by(.rs[0] // "CLEAN")|map({r:(.[0].rs[0] // "CLEAN")} + st + {H1:(map(select(.d < "2026-12-14"))|st|{n,d,z}), H2:(map(select(.d >= "2026-12-14"))|st|{n,d,z})})), tickets:(...rescue counts; see report §3.1...)}
```
Note `xmiss` here is `sum(a − y)` = realised misses − ask-implied misses.

P7 (§3.5 hazard as requote order on placed legs):
```
PREFIX | map(select(.a != null and .mLx != null and .tLx != null and .tLx > .pt and (.leadX // 0) > 0 and .hz != null)) | group_by(.l) | map(min_by(.pt)) | map(. + {mv:((((.mLx - .a) * 100) | round) as $c | ($c <= -3 or $c >= 2)), dn:(.mLx - .a <= -0.025)}) | {buckets:(group_by(if .hz < 0.07 then "a" elif .hz < 0.15 then "b" else "c" end) | map({b:.[0].hz, n:length, dn:((map(select(.dn))|length)/length*1000|round/1000), mv:((map(select(.mv))|length)/length*1000|round/1000)})), queue:(group_by(.d) | map(select(length >= 10)) | map(sort_by(0 - .hz) as $s | ($s|length) as $n | {d:.[0].d, n:$n, movers:($s|map(select(.mv))|length), first_half:($s[0:(($n/2)|floor)]|map(select(.mv))|length)}) | {dates:length, movers:(map(.movers)|add), first_half:(map(.first_half)|add), share:(((map(.first_half)|add)/(map(.movers)|add))*1000|round/1000), legs:(map(.n)|add)})}
```

P8 (§3.6 placement lead; within-date and within-event contrasts):
```
PREFIX | map(select(.a != null and .a > 0 and .leadX != null and .leadX > 0)) | group_by(.l) | map(min_by(.pt)) | . as $U | def we(f): ($U | map(select(f)) | group_by(.ev) | map({ev:.[0].ev, d:.[0].d, L:map(select(.leadX <= 90)), E:map(select(.leadX > 90))}) | map(select((.L|length) >= 3 and (.E|length) >= 3)) | map({ev, d, nL:(.L|length), nE:(.E|length), aL:((.L|map(.a)|add)/(.L|length)), aE:((.E|map(.a)|add)/(.E|length)), diff:(((.L|map(.y - .a)|add)/(.L|length)) - ((.E|map(.y - .a)|add)/(.E|length)))}) | . as $D | ($D|length) as $k | if $k < 2 then {k:$k} else ($D|map(.diff)|add/$k) as $m | {events:$k, dates:($D|map(.d)|unique|length), nL:($D|map(.nL)|add), nE:($D|map(.nE)|add), mean_diff_pp:($m*1000|round/10), se_pp:((($D|map((.diff - $m)*(.diff - $m))|add)/($k*($k-1)))|sqrt*1000|round/10), pos:($D|map(select(.diff > 0))|length)} end); {within_event_all:we(true), within_event_player_no:we(.k == "player_no"), within_event_non_ncaab:we(.s != "ncaab")}
```
The within-date version groups by `.d` with at least 10 legs per side (same body, `group_by(.d)`).

P9 (§3.7 same-event stacking):
```
[.[] | select(.a != null and .a > 0)] | group_by([.c, .ev]) | map({d:.[0].d, s:.[0].s, n:length, any_miss:(if any(.[]; .y == 0) then 1 else 0 end), p_any:(1 - (map(.a)|reduce .[] as $p (1; . * $p))), miss:(map(1 - .y)|add), emiss:(map(1 - .a)|add)}) | group_by(if .n == 1 then "1" elif .n <= 3 then "2-3" else "4+" end) | map(...)
```

P10 (stage F replay mapping; the stage body is `CLA-703_scripts/stage_f_leg_features.jq` pasted unchanged, with the final `legf` call preceded by this mapping):
```
select(.a != null and .a > 0) | {ticker:(.l|split(":")[0]), sport:.s, series:.ser, side:.side, event:.ev, venue:"kalshi", is_prot:.prot_ser, k_mid_first:.pFx, k_width_first:(.tq.wF // null), k_mid_now:.a, k_width_now:(.w1 // 1), requote_age_s:0, floor:null, move_hazard:.hz, ctx:{c:.c, d:.d, l:.l, y:.y, a:.a, k:.k, lead:(...)}} | legf
```
Assumptions: the ask paid is treated as a FRESH requote (age 0); width unknown at placement for 3,116 of 4,218 unique legs is set to 1c (so width never REQUOTEs here).

P11 (§3.8 per-date v2.2 Kalshi ticket from KEEP legs, budget rule):
```
def bud($t): reduce .[] as $x ({p:1, L:[]}; if (.p * $x.ctx.a) >= $t then {p:(.p * $x.ctx.a), L:(.L + [$x])} else . end); map(select(.decision == "KEEP")) | group_by(.ctx.l) | map(.[0]) | group_by(.ctx.d) | map((group_by(.event)|map(max_by(.ctx.a))|sort_by(0 - .ctx.a)) as $E | {d:.[0].ctx.d, events:($E|length), full_pred:($E|map(.ctx.a)|reduce .[] as $p (1; . * $p)|.*1000|round/1000), full_clean:(if all($E[]; .ctx.y == 1) then 1 else 0 end), b:([0.75,0.5,0.25,0.1]|map(. as $t | ($E|bud($t)) as $B | {t:$t, k:($B.L|length), pred:($B.p*1000|round/1000), clean:(if all($B.L[]; .ctx.y == 1) then 1 else 0 end)}))})
```

P12 (stage L on real tickets): body of `stage_l_ladder_check.jq` with the final `ladder` call replaced by
```
group_by(.ctx.c) | map({c:.[0].ctx.c, d:.[0].ctx.d, protected_picks:true, target_mult:(1 / (map(.ctx.a)|reduce .[] as $p (1; . * $p))), legs:.} | ladder) | .[]
```
run with `jq -s -c` on `replay_placed_stage_f.jsonl`. `target_mult` is the fair multiplier at the asks paid (a proxy for the requested rung; the actual RFQ multiplier is not in the panel).

Dabble passes (§3.9) ran on `CLA-088_scripts/legs_u.jsonl` (`pf`, `hit`, `side`, `slip`, `ev`) and `CLA-055_scripts/legs_graded.jsonl` (`p`, `hit`, `side`, `slip_id`, `event_id`), grouping by side, side × month, probability band and slip.
