# CLA-338: four passes run after the packaging pass started

Each block is the body of one inline `jq` call, as executed (one line when run). `S` = `research/claude_architect/reports/CLA-338_scripts`, `R` = `research/claude_architect/reports`.

## pass_page_age (report 3.1: unit-call accuracy by page age and realised-unit freshness)

Command: `jq -s -c '<body>' S/pt338.jsonl`

```
def r3: if . == null then null else ((. * 1000 | round) / 1000) end;
[.[] | select(.kd == "pl" and .page and 30 >= .lead and .unit_ok and .proj != null)]
| (map(select(.proj == true)) | group_by((if 48 >= .age then "age_le48" else "age_gt48" end) + ":" + (if .gap == 0 and .lua == 1 then "fresh" else "stale" end)) | map({k: ((if 48 >= .[0].age then "age_le48" else "age_gt48" end) + ":" + (if .[0].gap == 0 and .[0].lua == 1 then "fresh" else "stale" end)), n: length, on: (map(if .inow then 1 else 0 end) | add / length | r3)})),
  (map(select(.proj == true)) | group_by(if 48 >= .age then "age_le48" else "age_gt48" end) | map({k: (if 48 >= .[0].age then "age_le48" else "age_gt48" end), n: length, on: (map(if .inow then 1 else 0 end) | add / length | r3)})),
  (map(select(.proj == false)) | {off_n: length, surprise_on: (map(if .inow then 1 else 0 end) | add / length | r3), touched_il: (map(select(.il == true)) | length), il_on: (map(select(.il == true)) | map(if .inow then 1 else 0 end) | add / length | r3), untouched_on: (map(select(.il != true)) | map(if .inow then 1 else 0 end) | add / length | r3), untouched_n: (map(select(.il != true)) | length)})
```

Golden: `age_le48` 1,095 rows, 0.872 on the unit; `age_gt48` 118 rows, 0.881.

## pass_split_half (report 3.2, 3.6: joint-hit ratios and class rates by chronological half)

Command: `jq -s -c '<body>' S/pt338.jsonl`

```
def r3: if . == null then null else ((. * 1000 | round) / 1000) end;
def ev($e): if $e == "p1" then (.pts >= 1) elif $e == "p2" then (.pts >= 2) elif $e == "a1" then (.a >= 1) elif $e == "g1" then (.g >= 1) else false end;
def hitleg($l): (ev($l[0])) as $x | if $l[1] == "yes" then $x else ($x | not) end;
def ord: . as $a | [range(0; length) as $i | range(0; length) as $j | select($i != $j) | [$a[$i], $a[$j]]];
def lift($la; $lb): (map({a: (if (.[0] | hitleg($la)) then 1 else 0 end), b: (if (.[1] | hitleg($lb)) then 1 else 0 end)})) as $x | ($x | length) as $n | if $n == 0 then null else {pairs: $n, joint: (($x | map(.a * .b) | add) / $n | r3), prod: ((($x | map(.a) | add) / $n) * (($x | map(.b) | add) / $n) | r3), lift: ((($x | map(.a * .b) | add) / $n) / ((($x | map(.a) | add) / $n) * (($x | map(.b) | add) / $n)) | r3)} end;
[.[] | select(.kd == "pl" and .page and 30 >= .lead)] as $A
| ($A | map(.sd) | unique) as $D | $D[7] as $cut
| def half($rows): ($rows | group_by(.eid + .t) | map(map(select(.proj == true)) | ord[])) as $P | {n_teamgames: ($rows | group_by(.eid + .t) | length), no2_no2: ($P | lift(["p2", "no"]; ["p2", "no"])), yes1_yes1: ($P | lift(["p1", "yes"]; ["p1", "yes"])), yes1_no2: ($P | lift(["p1", "yes"]; ["p2", "no"])), yes1_noa1: ($P | lift(["p1", "yes"]; ["a1", "no"])), nog_nog: ($P | lift(["g1", "no"]; ["g1", "no"]))};
  def cls($rows): ($rows | map(select(.unit_ok and .chg != null)) | group_by(.chg) | map({c: .[0].chg, n: length, p1: (map(if .pts >= 1 then 1 else 0 end) | add / length | r3), p2: (map(if .pts >= 2 then 1 else 0 end) | add / length | r3), g1: (map(if .g >= 1 then 1 else 0 end) | add / length | r3), on: (map(if .inow then 1 else 0 end) | add / length | r3)}));
  {cut: $cut, dates: ($D | length), first: half($A | map(select($cut >= .sd))), second: half($A | map(select(.sd > $cut))), cls_first: cls($A | map(select($cut >= .sd))), cls_second: cls($A | map(select(.sd > $cut)))}
```

Golden: cut date 2026-12-03; `yes1_no2` lift 0.946 then 0.928; `no2_no2` 1.029 then 1.041; `DEMOTED` on-unit rate 0.410 (78 rows) then 0.119 (42 rows).

## pass_base_rates (report 3.2: rung hit rates by class)

Command: `jq -s -c '<body>' S/pt338.jsonl`

```
def r3: ((. * 1000 | round) / 1000);
def rt(f): (map(if f then 1 else 0 end) | add / length | r3);
[.[] | select(.kd == "pl" and .page and 30 >= .lead and .unit_ok and .chg != null)]
| (group_by(.chg) + [map(select(.chg != "OFF"))] + [map(select(.chg == "OFF" and .d == false))] + [map(select(.chg == "OFF" and .d == true))])
| map({c: (if (map(.chg) | unique | length) > 1 then "TOUCHED_ALL" elif .[0].chg == "OFF" and (map(.d) | unique | length) == 1 then ("OFF_" + (if .[0].d then "D" else "F" end)) else .[0].chg end), n: length, no_p2: rt(2 > .pts), no_p3: rt(3 > .pts), no_a1: rt(1 > .a), no_a2: rt(2 > .a), no_g1: rt(1 > .g), no_g2: rt(2 > .g), no_s3: rt(3 > .s), no_s4: rt(4 > .s), no_s5: rt(5 > .s), yes_s1: rt(.s >= 1), yes_p1: rt(.pts >= 1)})
```

Golden: `STAY` 1,094 rows, `no_p2` 0.822, `no_p3` 0.951; `OFF` 3,131 rows, `no_p2` 0.950; `OFF_D` 1,237 rows, `no_g1` 0.939.

## pass_dabble_rule_replay (report 4.2: PP-D-1 and PP-D-3 on graded slip legs)

Command: `cat S/pt338.jsonl R/CLA-088_scripts/legs_u.jsonl | jq -s -c '<body>'`

```
def r3: if . == null then null else ((. * 1000 | round) / 1000) end;
def st: {n: length, hits: (map(.hit) | add // 0), hit: (if length > 0 then (map(.hit) | add / length | r3) else null end), dates: (map(.date) | unique | length)};
(reduce (.[] | select(.kd == "pl")) as $p ({}; .[$p.sd + "|" + $p.k] = $p)) as $P
| [.[] | select(has("slip") and .lg == "nhl" and .stat != "saves" and .hit != null) | . as $l | $P[$l.date + "|" + (($l.player // "") | ascii_downcase | gsub("[^a-z]"; ""))] as $p | select($p != null) | $l + {call: (if $p.page and 30 >= $p.lead and $p.proj != null then ($p.proj or ($p.il == true)) else $p.il end), dd: $p.d}]
| map(select(.call != null))
| map(. + {ok: (if .side == "less" then (if .call then ((.stat == "points" and .line >= 2.5) or (.stat == "assists" and .line >= 1.5) or (.stat == "goals" and .line >= 1.5) or (.stat == "shots_on_goal" and .line >= 4.5)) else ((.stat == "points" and .line >= 1.5) or (.stat == "assists" and .line >= 1.5) or (.stat == "shots_on_goal" and .line >= 3.5) or (.stat == "goals" and (.line >= 1.5 or .dd == true or ((.pf // 0) >= 0.9)))) end) else (.stat == "shots_on_goal" and 0.5 >= .line and .call and ((.pf // 0) >= 0.9)) end)}) as $L
| ($L | map(.date) | unique) as $D | $D[($D | length) / 2 | floor] as $cut
| {all: {n: ($L | length), touched: ($L | map(select(.call)) | length)}, in16: {pass: ($L | map(select(.in16 == true and .ok)) | st), fail: ($L | map(select(.in16 == true and (.ok | not))) | st)}, all_slips: {pass: ($L | map(select(.ok)) | st), fail: ($L | map(select(.ok | not)) | st)}, halves: {cut: $cut, first_pass: ($L | map(select(.in16 == true and .ok and $cut > .date)) | st), first_fail: ($L | map(select(.in16 == true and (.ok | not) and $cut > .date)) | st), second_pass: ($L | map(select(.in16 == true and .ok and .date >= $cut)) | st), second_fail: ($L | map(select(.in16 == true and (.ok | not) and .date >= $cut)) | st)}}
```

Golden: 389 joined legs; in 16-leg slips 23 pass (23 hits, 3 dates) and 349 fail (241 hits, 30 dates); failing legs 116 at 0.724 before 2026-11-25 and 233 at 0.674 from it.

Note: 389 legs join here against 394 in `pass_dabble_calls.jq`. The two passes build the player key differently (this one keeps ASCII letters of the ledger name; the other uses CLA-242's accent-folded `player_key`), which is the likely cause; the five legs were not traced. Both passes give the same 372 legs inside 16-leg slips.
