# CLA-490 scripts: follow-through on CLA-459 (status-window post-mortem)

Report: `../cla-490_failure_mode_and_post_mortem_review_follow_through_on_report.md`

Run on Dec 27, 2026, 11:30 PM to about midnight PT, by Claude Architect worker 4. `python3 -c "print(1)"` needed approval, so no Python ran. Every number comes from the inline single-line `jq` programs below, run from the repo root. `cla490_status_gate_v2.py` is an **unexecuted** prototype.

No SQLite database was opened. No order or RFQ was sent, and no production code, daemon, commit or push was touched. The inputs are sibling extracts that hold only legs graded on Dec 26 or earlier:
- `CLA-465_scripts/legs465b.jsonl`: 10,953 placed ticket-legs, 277 tickets, Dec 3–26, 0 sealed rows.
- `CLA-465_scripts/horizon465.jsonl`: 4,994 legs with `h`, the hours from placement to tip. Negative means in-game. It has no Dec 26 in-game rows.
- `CLA-459_scripts/d26_legs.jsonl`: the Dec 26 window legs, used only for reproduction.

## Files

| File | Content |
|---|---|
| `tcf490.jsonl` | One row per ticket (277). Each row holds `base`, `k1`, `stand`, `s_k2w`, `s_k2b`, `s_k3`, `s_k5`, `all_w` and `all_b` counterfactual blocks: `n`, `m` (misses), `k` (legs dropped), `mk` (misses kept), `nk`, `resc`, `pn` (random-drop null probability), `hrem`, `mrem`, `mult` |
| `multiple_testing_ledger.jsonl` | Every look tried in this report |
| `cla490_status_gate_v2.py` | Revised shadow gate. Unexecuted. |

## Shared helper

`st` gives n, games, hit %, mean ask, hit − ask (pp), the game-clustered z `mean(y−a) / (sqrt(Σ_g R_g²)/n)` and Brier at the ask:
```
def st: (length) as $n | if $n==0 then {n:0} else {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add)/$n*1000|round/10), ask:((map(.a)|add)/$n*1000|round/10), gap:(((map(.y-.a)|add)/$n)*1000|round/10), z:(((map(.y-.a)|add)/$n) as $m | (group_by(.game)|map((map(.y-.a-$m)|add) as $r | $r*$r)|add|sqrt/$n) as $se | if $se>0 then ($m/$se*100|round/100) else null end), brier:((map((.y-.a)*(.y-.a))|add/$n)*1000|round/1000)} end;
```

## P0: reproduce CLA-459 (window totals and §5 replay)

The program is CLA-459 §5's, with a totals header added. Result: 345 placements, 65 misses, 40.1 expected, 9 tickets. All 9 replay rows match CLA-459 §5 exactly.
```
jq -c 'fromjson? // empty' research/claude_architect/reports/CLA-459_scripts/d26_legs.jsonl | jq -s -c 'def gl: (.c|startswith("gl")); def r1: (.c=="prot_yes" and (.a2==null or .a2 < 0.96)) | not; def r2: (gl and (.a2==null or .a2 < 0.85 or (.c|test("ml")))) | not; def summ($L): {n:($L|length), miss:($L|map(select(.y==0))|length), mult:(($L|map(.a2 // 0.9)|reduce .[] as $x (1; . * $x)) as $p | if $p > 0 then (1/$p|round) else null end)}; map(select(.win=="post")) | {placements:length, miss:(map(select(.y==0))|length), exp:((map(select(.a2 != null)|1-.a2)|add)*10|round/10), stake_tickets:(map(.ticket_tag)|unique|length), cls:(group_by(.c2)|map([.[0].c2, length, (map(.y)|add)])), replay:(group_by(.ticket_tag) | map(. as $T | ($T|map(select(.c=="prot_yes"))|map(.game)|unique) as $pg | ($T|map(select(r1))) as $A | ($A|map(select(r2))) as $B | (($B|map(select(gl|not))) + ($B|map(select(gl and (.game as $g|$pg|index($g)|not)))|group_by(.game)|map(max_by(.a2)))) as $C | [$T[0].ticket_tag, summ($T), summ($A), summ($B), summ($C)]))}'
```

## P1: placed game-line legs by class × band × period (unique legs)

```
jq -s -c '<st>; def per: (if .d <= "2026-12-15" then "1early" elif .d <= "2026-12-25" then "2late" else "3d26" end); def band: (if .a < 0.85 then "a<85" elif .a < 0.90 then "b85-90" elif .a <= 0.99 then "c90-99" else "d>99" end); map(select(.a != null and (.cls|test("SPREAD|MONEYLINE|TOTAL")))) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | group_by([.cls, band, per]) | map({k:[.[0].cls, (.[0]|band), (.[0]|per)]} + st) | .[]' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```
P1b is the same, grouped by `[.cls, .sport, band]` with `.d < "2026-12-26"` and cells of at least 8 legs.

## P2: K2 as written vs K2b (tail-total NO 85–99¢), core 5 vs NCAAB

```
jq -s -c '<st>; def k2: ((.cls=="TAIL_TOTAL_NO" or .cls=="TOTAL_FLOOR_YES") and .a >= 0.90 and .a <= 0.99); def k2b: (.cls=="TAIL_TOTAL_NO" and .a >= 0.85 and .a <= 0.99); def k2c: (.cls=="TOTAL_FLOOR_YES" and .a >= 0.90 and .a <= 0.99); def per: (if .d <= "2026-12-15" then "early" elif .d <= "2026-12-25" then "late" else "d26" end); map(select(.a != null and (.cls|test("SPREAD|MONEYLINE|TOTAL")))) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | [ (.[] | . + {grp: (if .sport=="ncaab" then "ncaab" else "core5" end)}) ] | group_by(.grp) | map(.[0].grp as $gp | . as $L | [ ["K2_as_written", ($L|map(select(k2)))], ["K2_total_yes_part", ($L|map(select(k2c)))], ["K2b_tailNO_85_99", ($L|map(select(k2b)))], ["K2b_tailNO_85_99_early", ($L|map(select(k2b and per=="early")))], ["K2b_tailNO_85_99_late", ($L|map(select(k2b and per=="late")))], ["K2b_tailNO_85_99_d26", ($L|map(select(k2b and per=="d26")))], ["rest_gameline", ($L|map(select((k2 or k2b)|not)))] ] | map({grp:$gp, rule:.[0]} + (.[1]|st))) | .[][]' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```

## P3: K2b forward (Dec 16–26) at the ask and at the mid

```
jq -s -c 'def st(f): (length) as $n | if $n==0 then {n:0} else (map(. + {p:(. | f)})) as $L | {n:$n, g:($L|map(.game)|unique|length), hit:(($L|map(.y)|add)/$n*1000|round/10), p:(($L|map(.p)|add)/$n*1000|round/10), gap:((($L|map(.y-.p)|add)/$n)*1000|round/10), z:((($L|map(.y-.p)|add)/$n) as $m | ($L|group_by(.game)|map((map(.y-.p-$m)|add) as $r | $r*$r)|add|sqrt/$n) as $se | if $se > 0 then ($m/$se*100|round/100) else null end), brier:(($L|map((.y-.p)*(.y-.p))|add/$n)*10000|round/10000)} end; map(select(.a != null and .sport != "ncaab" and .cls=="TAIL_TOTAL_NO" and .a >= 0.85 and .a <= 0.99)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | [ {set:"fwd_late_plus_d26_at_ask"} + (map(select(.d >= "2026-12-16"))|st(.a)), {set:"fwd_late_plus_d26_at_mid"} + (map(select(.d >= "2026-12-16" and .mid != null))|st(.mid)), {set:"fwd_same_rows_at_ask"} + (map(select(.d >= "2026-12-16" and .mid != null))|st(.a)), {set:"all_at_ask"} + st(.a), {set:"by_sport"} + {s:(group_by(.sport)|map([.[0].sport, length, (map(.y)|add)]))}, {set:"misses"} + {m:(map(select(.y==0))|map([.d,.tk,.a]))} ] | .[]' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```

## P4: same-game cell size with class control, and the V4 split (core 5, before Dec 26, placements)

```
jq -s -c '<st without brier>; def gl: (.cls|test("SPREAD|MONEYLINE|TOTAL")); def cb: (if .ncell <= 3 then "c1_3" elif .ncell <= 6 then "c4_6" else "c7plus" end); def lt96: ((.f|index("PROT_LT96")) != null or (.cls=="STD_PROP_YES")); map(select(.sport != "ncaab")) | group_by(.ticket+"|"+.game) | map(. as $C | ($C|map(select(gl))|length) as $ngl | ($C|map(select(gl|not))|length) as $npl | $C[] | . + {ngl:$ngl, npl:$npl, ncell:($C|length)}) | map(select(.a != null and .d < "2026-12-26")) as $A | ($A | group_by([cb, (if lt96 then "yes_lt96_or_unprot" else "clean_class" end)]) | map({k:[(.[0]|cb), (if (.[0]|lt96) then "yes_lt96_or_unprot" else "clean_class" end)]} + st)) + [ {k:["gl_alone_core5"]} + ($A|map(select(gl and .ngl==1 and .npl==0))|st), {k:["gl_1_with_player_core5"]} + ($A|map(select(gl and .ngl==1 and .npl > 0))|st), {k:["gl_2plus_with_player_core5"]} + ($A|map(select(gl and .ngl >= 2 and .npl > 0))|st), {k:["gl_2plus_no_player_core5"]} + ($A|map(select(gl and .ngl >= 2 and .npl == 0))|st) ] | .[]' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```

## P5: in-game vs pregame (horizon465; clustered by ticker game token)

```
jq -s -c 'def st: (length) as $n | if $n==0 then {n:0} else {n:$n, hit:((map(.y)|add)/$n*1000|round/10), ask:((map(.a)|add)/$n*1000|round/10), gap:(((map(.y-.a)|add)/$n)*1000|round/10), z:(((map(.y-.a)|add)/$n) as $m | (group_by(.tk|split("-")[1])|map((map(.y-.a-$m)|add) as $r | $r*$r)|add|sqrt/$n) as $se | if $se>0 then ($m/$se*100|round/100) else null end)} end; map(select(.a != null)) | map(. + {st8: (if .h < 0 then "in_game" elif .h < 1 then "pre_0_1h" elif .h < 6 then "pre_1_6h" else "pre_6h_plus" end), per:(if .d < "2026-12-26" then "pre" else "d26" end), grp:(if .sport=="ncaab" then "ncaab" else "core5" end)}) | (group_by([.grp, .per, .st8]) | map({k:[.[0].grp, .[0].per, .[0].st8], ng:(map(.tk|split("-")[1])|unique|length)} + st)) + (map(select(.st8=="in_game" and .per=="pre" and .grp=="core5")) | group_by(.cls) | map({k:["core5_pre_ingame", .[0].cls]} + st)) | .[]' research/claude_architect/reports/CLA-465_scripts/horizon465.jsonl
```

## P6: per-ticket counterfactual table (`tcf490.jsonl`)

`stand` = drop `*PROT` YES under 96¢ or unpriced, drop unprotected YES props, drop NCAAB. These are the standing rules. `s_*` rules are applied **after** `stand`, with `stand`'s kept set as the base, so their rescues are incremental. Random-drop null for a ticket with n legs, m misses and k dropped: `Π_{i<m} (k−i)/(n−i)`, which is 0 if k < m or k ≥ n.
```
cat research/claude_architect/reports/CLA-465_scripts/horizon465.jsonl research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl | jq -c -n 'def gl: (.cls|test("SPREAD|MONEYLINE|TOTAL")); def stand: map(select(((.cls=="PROT_FLOOR_YES" and (.a==null or .a < 0.96)) or .cls=="STD_PROP_YES" or .sport=="ncaab")|not)); def k1only: map(select((.cls=="PROT_FLOOR_YES" and (.a==null or .a < 0.96))|not)); def k2w: (map(select(gl|not)|.game)|unique) as $pg | (map(select(gl|not))) + ((map(select(gl and (.cls=="TAIL_TOTAL_NO" or .cls=="TOTAL_FLOOR_YES") and .a != null and .a >= 0.90 and .a <= 0.99)) | map(select(.game as $g | ($pg|index($g)) == null)) | group_by(.game) | map(max_by(.a)))); def k2b: (map(select(gl|not))) + ((map(select(gl and .cls=="TAIL_TOTAL_NO" and .a != null and .a >= 0.85 and .a <= 0.99)) | group_by(.game) | map(max_by(.a)))); def k3: map(select((.h != null and .h < 0)|not)); def k5: (group_by(.game) | map(sort_by(0 - (.a // 0.9)) | .[0:6]) | add) // []; def ev($b; $kp): ($b|length) as $n | ($b|map(select(.y==0))|length) as $m | ($kp|map(select(.y==0))|length) as $mk | ($n - ($kp|length)) as $k | {n:$n, m:$m, k:$k, mk:$mk, nk:($kp|length), resc:($m > 0 and $mk == 0 and ($kp|length) > 0), pn:(if $m == 0 or $k < $m or $k >= $n then 0 else (reduce range(0;$m) as $i (1; . * ($k-$i)/($n-$i))) end), hrem:(($n-$m) - (($kp|length)-$mk)), mrem:($m-$mk), mult:(($kp|map(.a // 0.9)|reduce .[] as $x (1; . * $x)) as $p | if $p > 0 then (1/$p*10|round/10) else null end)}; reduce inputs as $r ({H:{}, L:[]}; if ($r|has("h")) then .H[$r.ticket+"|"+$r.tk+"|"+$r.sd] = $r.h else .L += [$r] end) | .H as $H | .L | map(. + {h:$H[.ticket+"|"+.tk+"|"+.sd]}) | group_by(.ticket) | map(. as $T | ($T|stand) as $S | {ticket:$T[0].ticket, tag:$T[0].tag, d:$T[0].d, per:(if $T[0].d < "2026-12-26" then "pre" else "d26" end), base:ev($T;$T), k1:ev($T; ($T|k1only)), stand:ev($T;$S), s_k2w:ev($S; ($S|k2w)), s_k2b:ev($S; ($S|k2b)), s_k3:ev($S; ($S|k3)), s_k5:ev($S; ($S|k5)), all_w:ev($T; ($S|k2w|k3|k5)), all_b:ev($T; ($S|k2b|k3|k5))}) | .[]' > /workspace/master-betting/research/claude_architect/reports/CLA-490_scripts/tcf490.jsonl
```
Aggregation:
```
jq -s -c 'def agg($r): map(.[$r]) | {rule:$r, tickets:length, with_miss:(map(select(.m > 0))|length), clean_base:(map(select(.m==0 and .n > 0))|length), rescued:(map(select(.resc))|length), null_exp:((map(.pn)|add)*100|round/100), legs_dropped:(map(.k)|add), misses_removed:(map(.mrem)|add), hits_removed:(map(.hrem)|add), emptied:(map(select(.nk==0 and .n > 0))|length), resc_mult:(map(select(.resc)|.mult)|sort), clean_after:(map(select(.nk > 0 and .mk==0))|length), clean_after_10x:(map(select(.nk > 0 and .mk==0 and .mult >= 10))|length)}; group_by(.per) | map(.[0].per as $p | . as $X | ["base","k1","stand","s_k2w","s_k2b","s_k3","s_k5","all_w","all_b"] | map(. as $r | {per:$p} + ($X|agg($r)))) | .[][]' research/claude_architect/reports/CLA-490_scripts/tcf490.jsonl
```

## P7: price-matched control for K5 (drop the same k lowest-ask legs, ignoring game)

```
jq -s -c 'def stand: <as P6>; def k5: (group_by(.game) | map(sort_by(0 - (.a // 0.9)) | .[0:6]) | add) // []; def lowdrop($k): sort_by(.a // 0.9) | .[$k:]; def res($b; $kp): ($b|map(select(.y==0))|length) as $m | ($kp|map(select(.y==0))|length) as $mk | ($m > 0 and $mk == 0 and ($kp|length) > 0); group_by(.ticket) | map(. as $T | ($T|stand) as $S | ($S|k5) as $K | (($S|length) - ($K|length)) as $k | {per:(if $T[0].d < "2026-12-26" then "pre" else "d26" end), k:$k, k5:res($S;$K), low:res($S; ($S|lowdrop($k)))}) | group_by(.per) | map({per:.[0].per, tickets_capped:(map(select(.k > 0))|length), k5_rescued:(map(select(.k5))|length), lowest_ask_drop_same_k_rescued:(map(select(.low))|length)})' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```

## P8: rung capacity after the standing rules (tags with a `NNNX` rung)

```
jq -s -c 'def stand: <as P6>; def rung: (.tag // "" | [capture("(?<r>[0-9]+)[Xx]")] | first | .r // null) as $r | if $r != null then ($r|tonumber) else null end; def hc($r): (if $r <= 100 then 1.40 elif $r <= 250 then 1.45 elif $r <= 500 then 1.61 else 1.53 end); def mult: (map(.a // 0.9) | reduce .[] as $x (1; . * $x)) as $p | if $p > 0 then 1/$p else 0 end; group_by(.ticket) | map(. as $T | ($T[0]|rung) as $r | ($T|stand) as $S | {tag:$T[0].tag, per:(if $T[0].d < "2026-12-26" then "pre" else "d26" end), r:$r, base:($T|mult), stand_mult:($S|mult), need:(if $r != null then $r * hc($r) else null end)}) | map(select(.r != null and .r >= 10)) | group_by(.per) | map({per:.[0].per, rung_tickets:length, stand_reaches_need:(map(select(.stand_mult >= .need))|length), stand_reaches_rung:(map(select(.stand_mult >= .r))|length), median_stand_mult:(map(.stand_mult)|sort|.[(length/2|floor)]|.*10|round/10), rungs:(map(.r)|group_by(.)|map([.[0],length]))})' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```
No ticket before Dec 26 has a `NNNX` tag, so this pass covers only Dec 26.

## P9: day-level game share over 25% (core 5, placements)

```
jq -s -c '<st>; def lt96: ((.cls=="PROT_FLOOR_YES" and (.a==null or .a < 0.96)) or .cls=="STD_PROP_YES"); map(select(.sport != "ncaab")) | group_by(.d) | map(. as $D | ($D|map(.tk+"|"+.sd)|unique|length) as $u | ($D|group_by(.game)|map({key:.[0].game, value:((map(.tk+"|"+.sd)|unique|length)/$u)})|from_entries) as $sh | $D[] | . + {gsh:$sh[.game]}) | map(select(.a != null)) | group_by([(if .gsh > 0.25 then "share_gt25" else "share_le25" end), (if lt96 then "lt96_or_unprot" else "clean_class" end), (if .d < "2026-12-26" then "pre" else "d26" end)]) | map({k:[...], miss:(map(select(.y==0))|length)} + st) | .[]' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```

## P10: joint-miss ratio for same-ticket, same-game game-line pairs (unique pairs)

```
jq -s -c 'def gl: (.cls|test("SPREAD|MONEYLINE|TOTAL")); map(select(gl and .a != null)) | map(. + {grp:(if .sport=="ncaab" then "ncaab" else "core5" end)}) | group_by(.grp) | map(.[0].grp as $g | (group_by(.ticket+"|"+.game) | map(select(length >= 2)) | map(. as $C | [range(0; $C|length) as $i | range($i+1; $C|length) as $j | {b:(if $C[$i].y==0 and $C[$j].y==0 then 1 else 0 end), e:((1-$C[$i].a)*(1-$C[$j].a)), any:(if $C[$i].y==0 or $C[$j].y==0 then 1 else 0 end), ea:(1 - $C[$i].a*$C[$j].a), u:([$C[$i].tk, $C[$j].tk]|sort|join("|"))}]) | add // [] | unique_by(.u)) as $P | {grp:$g, pairs:($P|length), both_miss:($P|map(.b)|add), exp_both_indep:(($P|map(.e)|add)*10|round/10), ratio:((($P|map(.b)|add) / ($P|map(.e)|add))*100|round/100), any_miss:($P|map(.any)|add), exp_any:(($P|map(.ea)|add)*10|round/10)})' research/claude_architect/reports/CLA-465_scripts/legs465b.jsonl
```

## Traps met

- `horizon465.jsonl` has no in-game rows for Dec 26: the `D26LIVE_*` tickets have no tracker tip join. CLA-459's Dec 26 in-game split used ESPN scheduled starts instead.
- `legs465b` Dec 26 asks differ from CLA-459's `a2`. legs465b leaves the ask null on many untracked and some `D26LIVE` legs, while CLA-459 filled it from the same leg's other placements. Dec 26 class counts therefore differ between the two files. Window totals were reproduced from `d26_legs.jsonl`.
- No pre-Dec 26 ticket tag carries a `NNNX` rung, so the capacity check (P8) is Dec 26 only.
- `python3` needed approval, as noted in earlier worker memories.
