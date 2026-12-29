# CLA-760 scripts

All programs are single-line jq, run inline from the repo root (python3 needs approval in this runner). `R` below stands for `/workspace/master-betting/research/claude_architect/reports`. Write every path out in full when running; do not use a shell variable.

Common helper used in every pass (game-clustered mean residual):

```
def cl: length as $n | if $n == 0 then {n:0} else (map(.r)|add/$n) as $m | (group_by(.g) | map((map(.r - $m)|add) | . * .) | add | sqrt / $n) as $se | {n:$n, g:(map(.g)|unique|length), res:($m*1000|round/10), se:($se*1000|round/10)} end;
```

## X1. Extract j760.jsonl (placed_join + ledger lead_h + ticker game key)

```
cat research/loss_autopsy/legs_all.jsonl R/CLA-714_scripts/placed_join.jsonl | jq -n -c 'reduce inputs as $r ({L:{},out:[]}; if ($r|has("lead_h")) then .L[($r.combo + "|" + $r.ticker + ":" + ($r.side // "yes"))] = {lead_h:$r.lead_h, mp:$r.model_p, team:$r.team, line:$r.line, ksd:$r.kalshi_outcome, inj:$r.injury_at_entry} else .out += [$r + (.L[($r.combo + "|" + $r.k)] // {nolook:true})] end) | .out[]' > R/CLA-760_scripts/j760.jsonl
jq -c 'select(.s != null) | . + {tkey:(.date + "|" + .combo)}' R/CLA-760_scripts/j760.jsonl > R/CLA-760_scripts/j760b.jsonl
jq -c '. + {gm:(.k | split("-") | .[1] // "x")}' R/CLA-760_scripts/j760b.jsonl > R/CLA-760_scripts/j760.jsonl
```

(The first pass emits 3,978 ledger rows without a `lead_h` key with `s` null; the second line drops them. `j760b.jsonl` is an intermediate.) Check: 8,440 rows; tracker tip vs `lead_h < 0` agree on 3,862/3,862.

## a1 phase by sport (a1_phase_by_sport.json)

```
jq -s -c 'CL def bk: if .lead_h < 0 then "a_inplay" elif .lead_h < 1 then "b_0_1h" elif .lead_h < 3 then "c_1_3h" else "d_3h_plus" end; [.[] | select(.lead_h != null and .ask != null and .y != null)] as $R | {tw:($R | group_by(.s) | map(.[0].s as $s | group_by(bk) | map({s:$s, b:(.[0]|bk)} + (map({r:(.y - .ask), g:.gm, y:.y, a:.ask})|cl)))), tw_all_inplay:($R | map(select(.lead_h < 0)) | map({r:(.y - .ask), g:.gm, y:.y, a:.ask})|cl), tw_all_pre:($R | map(select(.lead_h >= 0)) | map({r:(.y - .ask), g:.gm, y:.y, a:.ask})|cl), uniq:($R | group_by(.k) | map(min_by(.pt // 0)) | group_by(.s) | map(.[0].s as $s | group_by(.lead_h < 0) | map({s:$s, inplay:(.[0].lead_h < 0)} + (map({r:(.y - .ask), g:.gm, y:.y, a:.ask})|cl)))), uniq_all:(...), uniq_all_xnfl:(...), depth:($R | map(select(.lead_h < 0)) | group_by(.s) | map({s:.[0].s, med_min_in:(map(.lead_h * -60) | sort | .[length/2|floor] | round), max_min_in:(map(.lead_h * -60)|max|round)}))}' R/CLA-760_scripts/j760.jsonl
```

Here `CL` is the helper above, extended with `hit` and `ask` fields: `hit:((map(.y)|add/$n)*1000|round/1000), ask:((map(.a)|add/$n)*1000|round/1000)`. The two `(...)` entries are the same `uniq` expression without the sport split, and then with `select(.s != "nfl")`. Check: pooled in-play n 831, g 63, res −5.2, se 1.8.

## b1 calibration halves (b1_calib_gap_by_sport.json)

Unique pregame legs with `cal`. Grouped by sport × (`date < 2026-12-13`); fields: hit, ask, cal, `vs_ask`, `vs_cal` (via cl), and Brier of ask, cal and min(cal, ask) via `def br(f): (map((f - .y) | . * .) | add / length * 10000 | round / 10000);`.

## b2 model gap (b2_model_gap_by_sport.json)

```
jq -s -c 'CL [.[] | select(.lead_h != null and .lead_h >= 0 and .ask != null and .y != null and .cal != null)] | group_by(.k) | map(min_by(.pt // 0)) as $U | {gap_by_sport: ($U | group_by(.s) | map(.[0].s as $s | group_by(if (.cal - .ask) >= 0.03 then "gap3" else "lt3" end) | map({s:$s, b:(if (.[0].cal - .[0].ask) >= 0.03 then "gap3" else "lt3" end), hit:((map(.y)|add/length)*1000|round/1000), ask:((map(.ask)|add/length)*1000|round/1000), cal:((map(.cal)|add/length)*1000|round/1000), vs_cal:(map({r:(.y - .cal), g:.gm})|cl)} + (map({r:(.y - .ask), g:.gm})|cl)))), gap_mid_by_sport: ($U | map(select(.qa != null and .qb != null and .qage != null and .qage <= 180 and .qb >= 0.30 and (.qa - .qb) <= 0.05)) | map(. + {mid:((.qa + .qb)/2)}) | group_by(.s) | map(.[0].s as $s | group_by((.cal - .mid) >= 0.03) | map({s:$s, flag:((.[0].cal - .[0].mid) >= 0.03), hit:((map(.y)|add/length)*1000|round/1000), mid:((map(.mid)|add/length)*1000|round/1000), cal:((map(.cal)|add/length)*1000|round/1000)} + (map({r:(.y - .mid), g:.gm})|cl))))}' R/CLA-760_scripts/j760.jsonl
```

## c1 reuse by sport (c1_reuse_by_sport.json)

```
jq -s -c 'CL [.[] | select(.ask != null and .y != null)] as $R | ($R | group_by(.date + "|" + .k) | map({s:.[0].s, k:.[0].k, gm:.[0].gm, y:.[0].y, ask:(map(.ask)|add/length), nt:(map(.combo)|unique|length)})) as $U | {reuse: ($U | group_by(.s) | map(.[0].s as $s | group_by(if .nt == 1 then "a1" elif .nt <= 3 then "b2_3" elif .nt <= 9 then "c4_9" else "d10" end) | map({s:$s, b:(.[0].nt | if . == 1 then "a1" elif . <= 3 then "b2_3" elif . <= 9 then "c4_9" else "d10" end), legs:length, tl:(map(.nt)|add), hit:((map(.y)|add/length)*1000|round/1000), ask:((map(.ask)|add/length)*1000|round/1000), miss_kills:((map(select(.y == 0) | .nt)|add) // 0)} + (map({r:(.y - .ask), g:.gm})|cl)))), reuse4_all:($U | map(select(.nt >= 4)) | map({r:(.y - .ask), g:.gm})|cl), reuse1_3_all:($U | map(select(.nt < 4)) | map({r:(.y - .ask), g:.gm})|cl), top_kill_share:($U | group_by(.s) | map({s:.[0].s, miss_ticket_legs:(map(select(.y == 0) | .nt)|add), from_4plus:(map(select(.y == 0 and .nt >= 4) | .nt)|add // 0)}))}' R/CLA-760_scripts/j760.jsonl
```

## d1 PROT YES by sport (d1_prot_by_sport.json)

```
jq -s -c 'CL [.[] | select(.ask != null and .y != null and .side == "yes" and (.mk|test("PROT$")))] | group_by(.k) | map(min_by(.pt // 0)) | group_by(.s) | map(.[0].s as $s | group_by(if .ask >= 0.96 then "ge96" elif .ask >= 0.90 then "90_96" else "lt90" end) | map({s:$s, b:(.[0].ask | if . >= 0.96 then "ge96" elif . >= 0.90 then "90_96" else "lt90" end), hit:((map(.y)|add/length)*1000|round/1000), ask:((map(.ask)|add/length)*1000|round/1000), inplay:(map(select(.lead_h != null and .lead_h < 0))|length), tracked:(map(select(.qa != null))|length)} + (map({r:(.y - .ask), g:.gm})|cl)))' R/CLA-760_scripts/j760.jsonl
```

## e1 CLV by sport (e1_clv_by_sport.json)

```
jq -s -c 'CL [.[] | select(.lead_h != null and .lead_h >= 0 and .ask != null and .y != null and .la != null and .lb != null and .lt != null and .pt != null and .lb >= 0.30 and (.la - .lb) <= 0.05 and .lt >= (.pt + 600))] | map(. + {clv:(((.la + .lb)/2) - .ask), z:(.y - .ask)}) | group_by(.s) | map(.[0].s as $s | {s:$s, n:length, g:(map(.gm)|unique|length), mean_clv:((map(.clv)|add/length)*1000|round/10), mean_real:((map(.z)|add/length)*1000|round/10), neg:(map(select(.clv <= -0.02)) | map({r:.z, g:.gm})|cl), flat:(map(select(.clv > -0.02 and .clv < 0.02)) | map({r:.z, g:.gm})|cl), pos:(map(select(.clv >= 0.02)) | map({r:.z, g:.gm})|cl), bias:(map({r:(.z - .clv), g:.gm})|cl)})' R/CLA-760_scripts/j760.jsonl
```

## f1 v2 shadow by sport (f1_shadow_v2_by_sport.json)

```
jq -s -c 'CL [.[] | select(.y != null and .fill_ask != null)] | map(. + {gm:(.leg | split("-") | .[1] // "x")}) | group_by(.sport) | map(.[0].sport as $s | group_by(.action) | map({s:$s, action:.[0].action, hit:((map(.y)|add/length)*1000|round/1000), fill:((map(.fill_ask)|add/length)*1000|round/1000)} + (map({r:(.y - .fill_ask), g:.gm})|cl)))' R/CLA-714_scripts/shadow_v2_placed_dec01_25.jsonl
```

## g1 v2 phase blind spot, halves, v2.1 relabel (g1_v2_phase_blindspot.json)

```
cat R/CLA-760_scripts/j760.jsonl R/CLA-714_scripts/shadow_v2_placed_dec01_25.jsonl | jq -n -c 'CL reduce inputs as $r ({A:{},J:[]}; if ($r|has("schema")) then .A[($r.combo + "|" + $r.leg)] = $r.action else .J += [$r] end) | .A as $A | [.J[] | . + {act:($A[(.combo + "|" + .k)] // "UNGRADED")}] as $J | {inplay_actions:($J | map(select(.lead_h != null and .lead_h < 0)) | group_by(.s) | map({s:.[0].s, acts:(group_by(.act)|map([.[0].act, length]))})), halves:($J | map(select(.lead_h != null and .ask != null and .y != null and .s != "nfl")) | group_by(.date < "2026-12-13") | map({first_half:(.[0].date < "2026-12-13"), inplay:(map(select(.lead_h < 0)) | map({r:(.y - .ask), g:.gm})|cl), pre:(map(select(.lead_h >= 0)) | map({r:(.y - .ask), g:.gm})|cl)})), v2fix:($J | map(select(.y != null and .ask != null)) | map(. + {act2:(if (.lead_h != null and .lead_h < 0) then "BLOCK_PHASE" elif .act == "BLOCK_PHASE" then "PASS_OR_OTHER" else .act end)}) | group_by(.act2) | map({act2:.[0].act2} + (map({r:(.y - .ask), g:.gm})|cl)))}'
```

Check: v2fix BLOCK_PHASE n 831, res −5.2, se 1.8; NO_QUOTE 4,392, 0.0.

## h1 ticket level (h1_ticket_inplay.json)

```
jq -s -c '[.[] | select(.y != null)] | group_by(.combo) | map({c:.[0].combo, n:length, ip:(map(select(.lead_h != null and .lead_h < 0) | .s) | unique), allhit:(all(.y == 1)), exp:(if all(.ask != null) then (reduce .[] as $l (1; . * $l.ask)) else null end)}) | group_by(.ip | length > 0) | map({any_inplay:(.[0].ip|length > 0), tickets:length, mean_legs:((map(.n)|add/length)*10|round/10), allhit:(map(select(.allhit))|length), exp_sum:((map(.exp // 0)|add)*100|round/100), by_sport:(map(.ip[]) | group_by(.) | map([.[0], length]))})' R/CLA-760_scripts/j760.jsonl
```

## i1 sibling pregame vs in-play copies (i1_inplay_vs_sibling_pre.json); i2 in-play × reuse (i2_inplay_x_reuse.json)

i1: group by `.k`, keep legs with both `lead_h < 0` and `>= 0` rows; `ip_ask` = mean in-play ask, `pre_ask` = ask of the latest pregame placement; cl vs each.

i2: group by `date|k`; `ip` = all rows in play; drop mixed legs; group by `[ip, nt >= 4]`; cl vs mean ask.

## j1 Dabble reuse (j1_dabble_reuse.json)

```
jq -s -c 'CL [.[] | select(.hit != null and .p != null)] as $R | {rows:length, slips:(map(.slip_id)|unique|length), leagues:(group_by(.league)|map([.[0].league, length])), by_reuse:($R | group_by(.key) | map({lg:.[0].league, g:.[0].event_id, y:.[0].hit, p:.[0].p, q:.[0].q, ns:(map(.slip_id)|unique|length)}) | group_by(.lg) | map(.[0].lg as $l | group_by(.ns >= 3) | map({lg:$l, reuse3:(.[0].ns >= 3), legs:length, hit:((map(.y)|add/length)*1000|round/1000), p:((map(.p)|add/length)*1000|round/1000)} + (map({r:(.y - .p), g:.g})|cl))))}' R/CLA-055_scripts/legs_graded.jsonl
```

## k1 book floor churn (k1_floor_churn_book.json)

Input `R/CLA-754_scripts/gl754.jsonl`, rows with `d < 2026-12-27`. Fold to the favourite side at open (`po`, `pc`, `y`), with cluster `g = d`. Keep rows where `po >= 0.80` or `pc >= 0.80`. Per sport: Brier of open and close, and the cells pass-both / open-pass-close-fail / open-fail-close-pass at 0.85, each with hit, po, pc, and cl vs open and vs close. NHL rows carry no `pho`/`phc`, so they drop out.

## Other one-off checks

- `grep -c -E 'KXNCAAF|KXMLB' research/forward_tracker/log.jsonl` returns 0.
- The sport-level coverage count on `placed_join.jsonl` (prot, tracker-covered, tip, sealed ticker tokens) returns 0 sealed tickers in every sport.
