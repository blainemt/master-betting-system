# CLA-696 scripts (CLA-648 follow-through, pass 2)

All programs ran inline with `jq` (python3 needed approval in this runner). Paths are absolute in the runs;
below `R` = `/workspace/master-betting/research/claude_architect/reports` and `S` = `R/CLA-696_scripts`.
No SQLite database was opened. No result for a game on or after Dec 27, 2026 was read (pools are used for
quotes and clocks only; every graded input ends Dec 26).

| File | Rows | What |
|---|---|---|
| `a1_legs.jsonl` | 9,761 | Every December placed ticket-leg (`R/CLA-641_scripts/tl_lead.jsonl`) joined to its placement quote (`R/CLA-641_scripts/pl_join.jsonl`, 4,390 with a tracker mid), with gate class `cls` and gate action `act` |
| `a2_act_tables.json` | — | Realized hit vs ask by action, by half (H1 Dec 1–16, H2 Dec 17–25), and class × action |
| `a3_tickets.jsonl` | 1 line (array of 263) | Ticket-level replay: actual result, product of asks, OK-leg pruned result and product, fill price `P` |
| `a4_excess_by_action.json` | — | Excess misses (sum of ask − hit) by action |
| `b1_legs.jsonl` | 32,365 | One row per graded tracker leg with first (`F`), T−3h (`E`, ld ≥ 180) and last pre-tip (`L`) mid, width and lead, from `R/CLA-648_scripts/hz648.jsonl` |
| `b2_threshold_horizon.json` | — | 90c+ threshold selection at E vs L, the re-quote drop set, by class and half |
| `b3_dabble16_horizon.json` | — | Dabble-style 16-leg slips built at E, at L, and at E with an L swap |
| `cla696_gate_replay.py` | — | Unexecuted Python port of stage A1 + ticket audit, with `--selftest` |

Known stage defect (kept for reproducibility, excluded from every table): jq treats `null < 0.96` as true, so
1,316 ticket-leg rows with a null ask (all on 42 tickets) are labelled `BLOCK_PROT_UNDER_96` or `BOOSTER_ONLY`
in `a1_legs.jsonl`. Every table filters `.a != null`. The Python port maps them to `BLOCK_NO_QUOTE`.

## A1 — gate classification of placed ticket-legs

```
cat R/CLA-641_scripts/pl_join.jsonl R/CLA-641_scripts/tl_lead.jsonl | jq -n -c 'def isgame: (test("GAME|SPREAD|TOTAL|1H|1Q")); reduce inputs as $r ({P:{}, L:[]}; if ($r|has("rg")) then .P[$r.tk+"|"+$r.m+"|"+$r.s] = $r else .L += [$r] end) | . as $S | $S.L[] | . as $x | ($S.P[$x.tk+"|"+$x.m+"|"+$x.s]) as $q | ($x.ser|isgame) as $gm | (if $gm then "game" else "prop" end) as $kind | (if $q != null and $q.mnow != null then $q.mnow else null end) as $mid | (if $q != null then $q.wnow else null end) as $w | (if $mid != null then $mid else $x.a end) as $p | (if $x.lead == null then null elif $x.sp == "nba" then ($x.lead + 10) else $x.lead end) as $vm | (if $x.sp == "cbb" then "BLOCK_NCAAB" elif $vm == null then "BLOCK_NO_CLOCK" elif $vm < 2 then "BLOCK_INPLAY" elif ($kind == "prop" and $x.s == "yes" and ($x.prot|not)) then "BLOCK_UNPROT_YES" elif ($x.prot and $x.a < 0.96) then "BLOCK_PROT_UNDER_96" elif $x.prot then "ANCHOR_OK" elif ($w != null and $w > 0.045) then "HOLD_WIDE" elif ($kind == "game" and $x.s == "no" and $p >= 0.85 and $p < 0.90) then "BOOSTER_OK" elif $p >= 0.90 then "CORE_OK" else "BOOSTER_ONLY" end) as $act | (if $x.prot then "prot_yes" elif $kind == "prop" and $x.s == "no" then "prop_no_ceiling" elif $kind == "prop" then "prop_yes_unprot" elif $x.s == "no" then "game_no" else "game_yes" end) as $cls | {tk:$x.tk, m:$x.m, s:$x.s, sp:$x.sp, ser:$x.ser, g:$x.g, d:$x.d, a:$x.a, hit:$x.hit, lead:$x.lead, vm:$vm, nl:$x.nl, cls:$cls, mid:$mid, w:$w, psrc:(if $mid != null then "mid" else "ask" end), act:$act, ok:($act|test("_OK"))}' > S/a1_legs.jsonl
```

`vm` = verified minutes to start. The tracker tip is ESPN scheduled; NBA actual start is ESPN + 10 min
(CLA-649), so NBA gets +10. In play = `vm < 2`.

## A2 — realized hit by action and half

```
jq -s -c 'def z: (map(.hit - .a)|add) as $s | (group_by(.g)|map((map(.hit - .a)|add) as $e | $e*$e)|add) as $v | (if $v > 0 then ($s/($v|sqrt)*100|round/100) else null end); def st: {n:length, g:([.[].g]|unique|length), hit:((map(.hit)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10), gap:(((map(.hit - .a)|add)/length)*1000|round/10), z:z, bri:((map((.hit - .a)*(.hit - .a))|add)/length*10000|round/10000)}; map(select(.hit != null and .a != null)) | (map(.h = (if .d <= "2026-12-16" then "H1" else "H2" end))) as $R | {nrows:($R|length), by_act: ($R|group_by(.act)|map({act:.[0].act, all:st, H1:(map(select(.h=="H1"))|if length>0 then st else null end), H2:(map(select(.h=="H2"))|if length>0 then st else null end)})), ok_vs_block: ($R|group_by(.ok)|map({ok:.[0].ok, all:st})), cls_act: ($R|group_by(.cls+"/"+.act)|map({k:(.[0].cls+"/"+.[0].act), all:st}))}' S/a1_legs.jsonl > S/a2_act_tables.json
```

## A3 — tickets (pruned to gate-OK legs)

```
cat R/CLA-641_scripts/fills_rows.jsonl S/a1_legs.jsonl | jq -n -c 'reduce inputs as $r ({F:{}, L:[]}; if ($r|has("mve")) then .F[$r.mve] = $r else .L += [$r] end) | . as $S | ($S.L | group_by(.tk) | map(. as $t | ($t|map(.hit)) as $h | {tk:$t[0].tk, d:$t[0].d, nl:length, win:(if any($h[]; . == 0) then 0 elif all($h[]; . == 1) then 1 else null end), pA:(reduce ($t[]|.a // 1) as $a (1; . * $a)), nok:(map(select(.ok))|length), allok:all(.ok), ok_win:(($t|map(select(.ok))|map(.hit)) as $k | if ($k|length) == 0 then null elif any($k[]; . == 0) then 0 elif all($k[]; . == 1) then 1 else null end), ok_pA:(reduce ($t[]|select(.ok)|.a // 1) as $a (1; . * $a)), P:($S.F[$t[0].tk].P), acts:($t|group_by(.act)|map({(.[0].act):length})|add)}))' > S/a3_tickets.jsonl
```

`pA` here uses `a // 1`, which inflates 42 tickets with null asks; the actual-ticket calibration in the
report uses this corrected pass instead (tickets with every ask present):

```
jq -s -c 'map(select(.hit != null)) | group_by(.tk) | map(select(all(.a != null))) | map({d:.[0].d, nl:length, win:(if any(.hit == 0) then 0 else 1 end), pA:(reduce .[].a as $a (1; . * $a)), okn:(map(select(.ok))|length)}) | {n:length, wins:(map(.win)|add), exp:(map(.pA)|add*100|round/100), sd:((map(.pA*(1 - .pA))|add)|sqrt*100|round/100), H1:(map(select(.d <= "2026-12-16"))|{n:length, w:(map(.win)|add), e:(map(.pA)|add*100|round/100)}), H2:(map(select(.d > "2026-12-16"))|{n:length, w:(map(.win)|add), e:(map(.pA)|add*100|round/100)}), short:(map(select(.nl <= 10))|{n:length, w:(map(.win)|add), e:(map(.pA)|add*100|round/100)}), long:(map(select(.nl > 10))|{n:length, w:(map(.win)|add), e:(map(.pA)|add*100|round/100)})}' S/a1_legs.jsonl
```

Pruned survival (OK legs never carry a null ask, so `ok_pA` is clean):

```
jq -c 'map(select(.win != null)) | {pruned:(map(select(.ok_win != null)) | {n:length, wins:(map(.ok_win)|add), exp:(map(.ok_pA)|add*100|round/100), sd:((map(.ok_pA*(1 - .ok_pA))|add)|sqrt*100|round/100), H1:(map(select(.d <= "2026-12-16"))|{n:length, w:(map(.ok_win)|add), e:(map(.ok_pA)|add*100|round/100)}), H2:(map(select(.d > "2026-12-16"))|{n:length, w:(map(.ok_win)|add), e:(map(.ok_pA)|add*100|round/100)})})}' S/a3_tickets.jsonl
```

Expected vs realized misses per ticket, OK vs blocked legs:

```
jq -s -c 'map(select(.hit != null and .a != null)) | (group_by(.tk) | map({tk:.[0].tk, h:(if .[0].d <= "2026-12-16" then "H1" else "H2" end), okE:(map(select(.ok))|map(1 - .a)|add // 0), okR:(map(select(.ok))|map(1 - .hit)|add // 0), blE:(map(select(.ok|not))|map(1 - .a)|add // 0), blR:(map(select(.ok|not))|map(1 - .hit)|add // 0), nok:(map(select(.ok))|length), nbl:(map(select(.ok|not))|length)})) as $T | {tickets:($T|length), byhalf:($T|group_by(.h)|map({h:.[0].h, n:length, ok_legs:(map(.nok)|add), ok_exp_miss:(map(.okE)|add*10|round/10), ok_real_miss:(map(.okR)|add), bl_legs:(map(.nbl)|add), bl_exp_miss:(map(.blE)|add*10|round/10), bl_real_miss:(map(.blR)|add)})), per_ticket_excess:{ok:(($T|map(.okR - .okE)|add)/($T|length)*100|round/100), bl:(($T|map(.blR - .blE)|add)/($T|length)*100|round/100)}}' S/a1_legs.jsonl
```

## A4 — excess misses by action

```
jq -s -c 'map(select(.hit != null and .a != null)) | group_by(.act) | map({act:.[0].act, rows:length, tickets:([.[].tk]|unique|length), excess_miss:((map(.a - .hit)|add)*10|round/10), per_100_legs:(((map(.a - .hit)|add)/length)*1000|round/10)}) | sort_by(0 - .excess_miss)' S/a1_legs.jsonl > S/a4_excess_by_action.json
```

## A5 — *PROT cutoff, leave-one-date-out (unique legs, pregame by verified clock)

```
jq -s -c 'map(select(.hit != null and .a != null and .cls == "prot_yes" and .vm != null and .vm >= 2)) | group_by(.m+":"+.s) | map(max_by(.lead)) as $U | ($U|[.[].d]|unique) as $D | [0.90,0.92,0.94,0.95,0.96,0.97,0.98] as $C | $D | map(. as $d | ($U|map(select(.d != $d))) as $tr | ($U|map(select(.d == $d))) as $te | ($C | map(. as $c | ($tr|map(select(.a >= $c))) as $s | {c:$c, n:($s|length), gap:(if ($s|length) > 0 then (($s|map(.hit - .a)|add)/($s|length)) else -1 end)}) | map(select(.n >= 10 and .gap >= 0)) | first) as $ch | ($te|map(select(.a >= ($ch.c // 2)))) as $sel | ($te|map(select(.a < ($ch.c // 2)))) as $rej | {test_date:$d, chosen_c:$ch.c, train_n:$ch.n, sel_n:($sel|length), sel_hit:($sel|map(.hit)|add), sel_ask:(if ($sel|length)>0 then (($sel|map(.a)|add)/($sel|length)*1000|round/10) else null end), rej_n:($rej|length), rej_hit:($rej|map(.hit)|add), rej_ask:(if ($rej|length)>0 then (($rej|map(.a)|add)/($rej|length)*1000|round/10) else null end)})' S/a1_legs.jsonl
```

Per-cent detail at 94–96c: same filter, then `map(select(.a >= 0.94 and .a < 0.97)) | group_by(.a) | map({a:.[0].a, n:length, hit:(map(.hit)|add), g:([.[].g]|unique|length)})`.

## A6 — placed NO ceilings by band × half × sport (unique legs, pregame)

```
jq -s -c 'def z: (map(.hit - .a)|add) as $s | (group_by(.g)|map((map(.hit - .a)|add) as $e | $e*$e)|add|sqrt) as $v | ($s/$v*100|round/100); map(select(.hit != null and .a != null and .cls == "prop_no_ceiling" and .vm != null and .vm >= 2)) | group_by(.m+":"+.s) | map(max_by(.lead)) | map(.band = (if .a >= 0.90 then "90+" elif .a >= 0.85 then "85-89" elif .a >= 0.80 then "80-84" else "<80" end) | .hf = (if .d <= "2026-12-16" then "H1" else "H2" end)) | group_by(.band+"/"+.hf+"/"+.sp) | map(select(length >= 20) | {k:(.[0].band+"/"+.[0].hf+"/"+.[0].sp), n:length, g:([.[].g]|unique|length), hit:((map(.hit)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10), z:z, mid:(map(select(.mid != null)|.mid)|if length > 0 then (add/length*1000|round/10) else null end), nmid:(map(select(.mid != null))|length)})' S/a1_legs.jsonl
```

Tracker universe at the last mid: `jq -s -c 'map(select(.kind == "prop" and .sd == "no" and .mL != null and .ldL >= 0 and .wL <= 4 and .mL >= 0.85 and .mL < 0.90)) | map(.hf = (if .d <= "2026-12-16" then "H1" else "H2" end)) | group_by(.hf+"/"+.sp) | map({k:(.[0].hf+"/"+.[0].sp), n:length, g:([.[].g]|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(.mL)|add)/length*1000|round/10)})' S/b1_legs.jsonl`

## A7 — placed game-line NO boosters (unique legs, non-NCAAB)

```
jq -s -c 'map(select(.hit != null and .a != null and .cls == "game_no" and .sp != "cbb")) | group_by(.m+":"+.s) | map(max_by(.lead // -9999)) | map(.typ = (.ser|sub("^KX(NBA|NHL|NFL|NCAAF)";"")) | .band = (if .a >= 0.95 then "95+" elif .a >= 0.90 then "90-94" elif .a >= 0.85 then "85-89" else "<85" end) | .ph = (if .vm == null then "noclk" elif .vm < 2 then "inplay" else "pre" end)) | group_by(.sp+"/"+.typ+"/"+.band+"/"+.ph) | map({k:(.[0].sp+"/"+.[0].typ+"/"+.[0].band+"/"+.[0].ph), n:length, g:([.[].g]|unique|length), hit:(map(.hit)|add), ask:((map(.a)|add)/length*1000|round/10), dates:([.[].d]|unique|length)})' S/a1_legs.jsonl
```

## B1 — per-leg horizon table

```
jq -s -c 'map(select(.ld >= 0)) | group_by(.l) | map(. as $r | ($r|map(select(.h=="E"))|first) as $e | ($r|map(select(.h=="L"))|first) as $L | ($r|map(select(.h=="F"))|first) as $f | ($r[0].l|split(":")[0]|split("-")) as $p | {l:$r[0].l, d:$r[0].d, sp:$r[0].sp, sd:$r[0].sd, se:$r[0].se, g:$r[0].g, y:$r[0].y, ent:($p[1] + "-" + ($p[2] // "" | sub("[0-9]+$"; ""))), kind:(if ($r[0].se|test("GAME|SPREAD|TOTAL")) then "game" else "prop" end), mF:($f.mid // null), ldF:($f.ld // null), wF:($f.w // null), mE:($e.mid // null), ldE:($e.ld // null), wE:($e.w // null), mL:($L.mid // null), ldL:($L.ld // null), wL:($L.w // null)}) | .[]' R/CLA-648_scripts/hz648.jsonl > S/b1_legs.jsonl
```

Widths `w` are in cents in hz648.

## B2 — 90c+ threshold selection, T−3h vs last, with re-quote drop

```
jq -s -c 'def st(p): (map(.y - (p)) ) as $e | {n:length, g:([.[].g]|unique|length), hit:((map(.y)|add)/length*1000|round/10), p:((map(p)|add)/length*1000|round/10), gap:((($e|add)/length)*1000|round/10), z:((($e|add)) / ((group_by(.g)|map((map(.y - (p))|add) as $s | $s*$s)|add)|sqrt) *100|round/100), bri:((map((.y - (p))*(.y - (p)))|add)/length*100000|round/100000)}; map(select(.mE != null and .mL != null and .wE != null and .wL != null)) | map(.cls = (.kind + "_" + .sd) | .hf = (if .d <= "2026-12-16" then "H1" else "H2" end)) | (map(select(.mE >= 0.90 and .mE < 0.995 and .wE <= 4))) as $SE | (map(select(.mL >= 0.90 and .mL < 0.995 and .wL <= 4))) as $SL | {SE_all:($SE|st(.mE)), SE_atL:($SE|st(.mL)), SL_all:($SL|st(.mL)), SE_keep:($SE|map(select(.mL >= 0.90 and .wL <= 4))|st(.mE)), SE_drop:($SE|map(select((.mL >= 0.90 and .wL <= 4)|not))|st(.mE)), SE_drop_atL:($SE|map(select((.mL >= 0.90 and .wL <= 4)|not))|st(.mL)), SL_new:($SL|map(select((.mE >= 0.90 and .wE <= 4)|not))|st(.mL)), by_cls:($SE|group_by(.cls+"/"+.sp)|map(. as $c | {k:($c[0].cls+"/"+$c[0].sp), SE:($c|st(.mE)), drop:($c|map(select((.mL >= 0.90 and .wL <= 4)|not))|if length>1 then st(.mE) else null end), dropL:($c|map(select((.mL >= 0.90 and .wL <= 4)|not))|if length>1 then st(.mL) else null end)})), SL_cls:($SL|group_by(.cls+"/"+.sp)|map({k:(.[0].cls+"/"+.[0].sp), SL:st(.mL)})), halves:($SE|group_by(.hf)|map({h:.[0].hf, SE:st(.mE), drop:(map(select((.mL >= 0.90 and .wL <= 4)|not))|st(.mE))}))}' S/b1_legs.jsonl > S/b2_threshold_horizon.json
```

## B3 — Dabble-style 16 by horizon

Candidates: mid 0.85–0.97, width ≤ 4c, one leg per player/team entity, at most 2 per game; greedy by mid.
Swap: keep E legs whose L mid is ≥ 0.85, tight and not more than 3c under the E mid; refill from L.

```
jq -s -c 'def pick(m; w; $k; $pre): reduce (map(select((m) >= 0.85 and (m) <= 0.97 and (w) <= 4)) | sort_by(0 - (m)) | .[]) as $c ({s:$pre, ents:($pre|map(.ent)), gc:($pre|group_by(.g)|map({(.[0].g):length})|add // {})}; if (.s|length) >= $k then . elif (.ents|index($c.ent)) != null then . elif ((.gc[$c.g] // 0) >= 2) then . elif ((.s|map(.l)|index($c.l)) != null) then . else .s += [$c] | .ents += [$c.ent] | .gc[$c.g] = ((.gc[$c.g] // 0) + 1) end) | .s; def sc(p): {n:length, hits:(map(.y)|add), exp:((map(p)|add)*100|round/100)}; def run($ex): map(select(.mE != null and .mL != null and .wE != null and .wL != null)) | map(select(if $ex then .sp != "ncaab" else true end)) | group_by(.d) | map(. as $D | ($D|pick(.mE; .wE; 16; [])) as $E | ($D|pick(.mL; .wL; 16; [])) as $L | ($E|map(select(.mL >= 0.85 and .wL <= 4 and .mL >= (.mE - 0.03)))) as $keep | ($D|map(select(. as $x | ($E|map(.l)|index($x.l)) == null))|pick(.mL; .wL; 16; $keep)) as $SW | {d:$D[0].d, E:($E|sc(.mE)), EatL:($E|sc(.mL)), L:($L|sc(.mL)), SW:($SW|sc(.mL)), nswap:(($E|length) - ($keep|length))}) | map(select(.E.n == 16 and .L.n == 16 and .SW.n == 16)) | {slips:length, E:{hits:(map(.E.hits)|add), exp:(map(.E.exp)|add), exp_atL:(map(.EatL.exp)|add), perfect:(map(select(.E.hits==16))|length), f15:(map(select(.E.hits>=15))|length)}, L:{hits:(map(.L.hits)|add), exp:(map(.L.exp)|add), perfect:(map(select(.L.hits==16))|length), f15:(map(select(.L.hits>=15))|length)}, SW:{hits:(map(.SW.hits)|add), exp:(map(.SW.exp)|add), perfect:(map(select(.SW.hits==16))|length), f15:(map(select(.SW.hits>=15))|length), swaps:(map(.nswap)|add)}, perdate:map([.d, .E.hits, .L.hits, .SW.hits, .nswap])}; {noNCAAB:run(true), withNCAAB:run(false)}' S/b1_legs.jsonl > S/b3_dabble16_horizon.json
```

## C1 — core and booster availability per game by horizon (pool quotes only)

```
jq -s -c 'map(select(.sport != "NCAAB" and .m0 != null and .m0 >= 2 and .prot == false and .bid != null and .bid >= 0.30 and .w <= 0.045)) | map(.mid = ((.ask + .bid)/2) | .gl = (.lt|test("spread|total|moneyline")) | .core = (.mid >= 0.90 and .mid < 0.995) | .boost = (.gl and (.lt|test("_no")) and .mid >= 0.85 and .mid < 0.90) | .hz = (if .m0 < 60 then "a0-60" elif .m0 < 180 then "b60-180" elif .m0 < 360 then "c180-360" elif .m0 < 720 then "d360-720" else "e720+" end)) | group_by(.run+"|"+.gk) | map({sport:.[0].sport, hz:.[0].hz, core:(map(select(.core))|length), core_gl:(map(select(.core and .gl))|length), boost:(map(select(.boost))|length), indep:((map(select(.core and .gl))|length) + (map(select(.boost))|length) > 0)}) | group_by(.sport+"/"+.hz) | map({k:(.[0].sport+"/"+.[0].hz), rungames:length, core_per_game:((map(.core)|add)/length*10|round/10), core_gameline_per_game:((map(.core_gl)|add)/length*10|round/10), booster_per_game:((map(.boost)|add)/length*100|round/100), share_with_gameline_core_or_booster:((map(select(.indep))|length)/length*1000|round/10)})' R/CLA-673_scripts/pool_join.jsonl
```
