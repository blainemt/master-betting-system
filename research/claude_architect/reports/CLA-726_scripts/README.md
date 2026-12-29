# CLA-726 scripts (leg-selection rules; follow-through on CLA-696, pass 2)

All numbers came from inline `jq` (python3 needed approval in this runner). `R` = `/workspace/master-betting/research/claude_architect/reports`,
`S` = `R/CLA-726_scripts`, `A1` = `R/CLA-696_scripts/a1_legs.jsonl` (9,761 December placed ticket-legs with CLA-696 gate action),
`B1` = `R/CLA-696_scripts/b1_legs.jsonl` (32,365 graded tracker legs, first/T-3h/last pre-tip quotes), `POOL` = `/workspace/master-betting/data/prewarm_pool/latest_pool.json`
(quotes and clocks only, no results; see the note under W4 about the 08:10 and 08:26 versions; frozen copy `S/pool_snapshot.json`). No SQLite database was opened. No result for a game on or after Dec 27 was read.

Unique-leg rule (CLA-715 copy-inflation trap): every placed-leg table groups by `m + ":" + s` and keeps the earliest placement (`max_by(.lead)`).

| File | What |
|---|---|
| `u1_unique_gate.json` | CLA-696 gate replay on 4,775 unique placed legs, by action and half |
| `u2_beta_class_band.json` | EV exponent beta = ln(hit/ask)/ln(1/ask) by class x ask band, pregame non-NCAAB unique legs |
| `u3_clock_buckets.json` | Gap vs ask by verified minutes to start (rule-clean classes) |
| `u4_width_floor_markup.json` | Width buckets, floor source (ask vs mid at 0.90), ask-minus-mid markup; legs with a placement mid |
| `t7_no_ceiling_drift.json` | Tracker NBA/NHL player NO at last mid 0.85-0.90 by T-3h-to-last drift (S696-1 selector test) |
| `t8_same_game_pairs.json` | Same-game double misses vs independence, tracker props at last mid 0.90-0.995, one leg per entity |
| `t9_no_ceiling_high_band.json` | Tracker player NO ceilings at last mid 0.90-0.995 by band and half |
| `w1_pool_dec28_0810_gate.json` | Gate actions on the Dec 28 08:10 pool version (both slate dates; superseded, not used in the report) |
| `pool_snapshot.json` | Frozen copy of the 08:26 PT pool used by W2-W5 |
| `w5_rung_gap.json` | Worked-example rung gaps, cap-3 ticket, fill-cost table |
| `t10_placed_vs_unplaced_no.json` | Placed vs unplaced player NO legs at the same tracker last mid |
| `w2_pool_dec28_variants.json` | D6 variants (one / two / all game lines per game) on the same pool |
| `w3_dec28_ticket.json` | Worked example: compliant Dec 28 ticket, legs listed |
| `w4_dec28_dabble16.json` | Worked example: Dabble-style 16 from the compliant Dec 28 legs (2 per game) |
| `leg_rules_726.py` | Unexecuted Python port: `leg_action`, `build_kalshi_ticket`, `build_dabble16`, `ticket_audit`, `--selftest` |
| `multiple_testing_ledger.jsonl` | Looks counted for this brief |

Note for the port: pool legs carry `start_utc`, not `verified_min_to_start`. The caller must compute it with the CLA-649/673 clock
(ESPN scheduled + 10 min for NBA; never the Kalshi fallback start, which runs 3 h late). The worked-example passes below use `phase == "pregame"` only,
which is safe at 08:10 PT for evening games but is not the live rule.

## U1 unique-leg gate replay

```
jq -s -c 'def z: (map(.hit - .a)|add) as $s | (group_by(.g)|map((map(.hit - .a)|add) as $e | $e*$e)|add) as $v | (if $v > 0 then ($s/($v|sqrt)*100|round/100) else null end); def st: {n:length, g:([.[].g]|unique|length), hit:((map(.hit)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10), gap:(((map(.hit - .a)|add)/length)*1000|round/10), z:z, bri:((map((.hit - .a)*(.hit - .a))|add)/length*10000|round/10000), xs:((map(.a - .hit)|add)*10|round/10)}; map(select(.hit != null and .a != null)) | group_by(.m+":"+.s) | map(max_by(.lead) + {ntk:length}) | map(.h = (if .d <= "2026-12-16" then "H1" else "H2" end)) as $U | {unique_legs:($U|length), copies_mean:(($U|map(.ntk)|add)/($U|length)*100|round/100), by_act:($U|group_by(.act)|map({act:.[0].act, all:st, H1:(map(select(.h=="H1"))|if length>0 then st else null end), H2:(map(select(.h=="H2"))|if length>0 then st else null end)})), ok:($U|group_by(.ok)|map({ok:.[0].ok, all:st, H1:(map(select(.h=="H1"))|if length>0 then st else null end), H2:(map(select(.h=="H2"))|if length>0 then st else null end)}))}' A1 > S/u1_unique_gate.json
```

## U2 EV exponent by class x band

```
jq -s -c 'def cz: (map(.hit - .a)|add) as $s | (group_by(.g)|map((map(.hit - .a)|add) as $e | $e*$e)|add|sqrt) as $v | {s:$s, v:$v}; def st: (cz) as $c | ((map(.hit)|add)/length) as $h | ((map(.a)|add)/length) as $a | {n:length, g:([.[].g]|unique|length), hit:($h*1000|round/10), ask:($a*1000|round/10), gap:(($h - $a)*1000|round/10), z:(if $c.v > 0 then ($c.s/$c.v*100|round/100) else null end), beta:(if $h > 0 then ((($h/$a)|log)/((1/$a)|log)*100|round/100) else null end), beta_se:(if $h > 0 then (($c.v/length)/($h*((1/$a)|log))*100|round/100) else null end), lnM_per_leg:((map((1/.a)|log)|add)/length*1000|round/1000)}; map(select(.hit != null and .a != null)) | group_by(.m+":"+.s) | map(max_by(.lead)) | map(select(.sp != "cbb" and .vm != null and .vm >= 2)) | map(.h = (if .d <= "2026-12-16" then "H1" else "H2" end) | .band = (if .cls == "prot_yes" then (if .a >= 0.96 then "96+" elif .a >= 0.90 then "90-95" else "<90" end) elif .a >= 0.98 then "98+" elif .a >= 0.95 then "95-97" elif .a >= 0.90 then "90-94" elif .a >= 0.85 then "85-89" else "<85" end)) | group_by(.cls+"|"+.band) | map(select(length >= 15) | {k:(.[0].cls+"|"+.[0].band), all:st, H1:(map(select(.h=="H1"))|if length >= 10 then (st|[.n,.gap,.beta]) else null end), H2:(map(select(.h=="H2"))|if length >= 10 then (st|[.n,.gap,.beta]) else null end)})' A1 > S/u2_beta_class_band.json
```

## U3 clock buckets

```
jq -s -c 'def cz: (map(.hit - .a)|add) as $s | (group_by(.g)|map((map(.hit - .a)|add) as $e | $e*$e)|add|sqrt) as $v | (if $v > 0 then ($s/$v*100|round/100) else null end); def st: {n:length, g:([.[].g]|unique|length), hit:((map(.hit)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10), gap:(((map(.hit - .a)|add)/length)*1000|round/10), z:cz}; map(select(.hit != null and .a != null)) | group_by(.m+":"+.s) | map(max_by(.lead)) | map(select(.sp != "cbb" and .vm != null and (.cls != "prot_yes" or .a >= 0.96) and .cls != "prop_yes_unprot")) | map(.b = (if .vm < -60 then "a:<-60" elif .vm < -10 then "b:-60..-10" elif .vm < 0 then "c:-10..0" elif .vm < 2 then "d:0..2" elif .vm < 15 then "e:2..15" elif .vm < 60 then "f:15..60" elif .vm < 180 then "g:60..180" elif .vm < 720 then "h:180..720" else "i:720+" end)) | group_by(.b) | map({b:.[0].b, all:st, nba:(map(select(.sp=="nba"))|if length>=10 then st else null end), nhl:(map(select(.sp=="nhl"))|if length>=10 then st else null end)})' A1 > S/u3_clock_buckets.json
```

## U4 width, floor source, markup

```
jq -s -c 'def czm: (map(.hit - .mid)|add) as $s | (group_by(.g)|map((map(.hit - .mid)|add) as $e | $e*$e)|add|sqrt) as $v | (if $v > 0 then ($s/$v*100|round/100) else null end); def cza: (map(.hit - .a)|add) as $s | (group_by(.g)|map((map(.hit - .a)|add) as $e | $e*$e)|add|sqrt) as $v | (if $v > 0 then ($s/$v*100|round/100) else null end); def st: {n:length, g:([.[].g]|unique|length), hit:((map(.hit)|add)/length*1000|round/10), mid:((map(.mid)|add)/length*1000|round/10), ask:((map(.a)|add)/length*1000|round/10), gap_mid:(((map(.hit - .mid)|add)/length)*1000|round/10), z_mid:czm, gap_ask:(((map(.hit - .a)|add)/length)*1000|round/10), z_ask:cza, bri_mid:((map((.hit - .mid)*(.hit - .mid))|add)/length*10000|round/10000), bri_ask:((map((.hit - .a)*(.hit - .a))|add)/length*10000|round/10000)}; map(select(.hit != null and .a != null and .mid != null and .w != null)) | group_by(.m+":"+.s) | map(max_by(.lead)) | map(select(.sp != "cbb" and .vm != null and .vm >= 2 and .cls != "prop_yes_unprot")) | {width:(map(.wb = (if .w <= 0.0105 then "a:<=1c" elif .w <= 0.0205 then "b:2c" elif .w <= 0.0305 then "c:3c" elif .w <= 0.0455 then "d:4c" else "e:5c+" end)) | group_by(.wb) | map({wb:.[0].wb, all:st})), floor:(map(select(.a >= 0.85 or .mid >= 0.85)) | map(.fb = (if .mid >= 0.90 and .a >= 0.90 then "both>=90" elif .a >= 0.90 then "ask>=90,mid<90" elif .mid >= 0.90 then "mid>=90,ask<90" elif .mid >= 0.85 then "mid85-89" else "mid<85,ask>=85" end)) | group_by(.fb) | map({fb:.[0].fb, all:st})), markup:(map(select(.mid >= 0.85)) | map(.mk = (if (.a - .mid) <= 0.0055 then "a:ask-mid<=0.5c" elif (.a - .mid) <= 0.0155 then "b:1c" elif (.a - .mid) <= 0.0255 then "c:2c" else "d:3c+" end)) | group_by(.mk) | map({mk:.[0].mk, all:st}))}' A1 > S/u4_width_floor_markup.json
```

## T7 NO-ceiling drift selector (tracker)

```
jq -s -c 'def cz: (map(.y - .p)|add) as $s | (group_by(.g)|map((map(.y - .p)|add) as $e | $e*$e)|add|sqrt) as $v | (if $v > 0 then ($s/$v*100|round/100) else null end); def st: {n:length, g:([.[].g]|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(.p)|add)/length*1000|round/10), gap:(((map(.y - .p)|add)/length)*1000|round/10), z:cz}; map(select(.kind == "prop" and .sd == "no" and .y != null and .mL != null and .mE != null and .wL != null and .wL <= 4 and .mL >= 0.85 and .mL < 0.90 and (.sp == "nba" or .sp == "nhl"))) | map(.p = .mL | .h = (if .d <= "2026-12-16" then "H1" else "H2" end) | .dr = (if (.mE - .mL) >= 0.0195 then "fell2c+" elif (.mL - .mE) >= 0.0195 then "rose2c+" else "flat" end)) | group_by(.sp+"|"+.dr) | map({k:(.[0].sp+"|"+.[0].dr), all:st, H1:(map(select(.h=="H1"))|if length>=10 then st else null end), H2:(map(select(.h=="H2"))|if length>=10 then st else null end)})' B1 > S/t7_no_ceiling_drift.json
```

## T8 same-game double misses (pairs via sums: sum over i<j of f_i f_j = ((sum f)^2 - sum f^2)/2)

```
jq -s -c 'def pairs(f): (map(f)|add) as $s | (map(f*f)|add) as $q | (($s*$s - $q)/2); map(select(.y != null and .mL != null and .wL != null and .wL <= 4 and .mL >= 0.90 and .mL <= 0.995 and .kind == "prop" and (.sp == "nba" or .sp == "nhl"))) | group_by(.ent) | map(max_by(.mL)) | group_by(.g) | map(select(length >= 2) | {g:.[0].g, sp:.[0].sp, h:(if .[0].d <= "2026-12-16" then "H1" else "H2" end), n:length, bmR:pairs(1 - .y), bmE:pairs(1 - .mL), ahR:pairs(.y), ahE:pairs(.mL)}) | group_by(.sp+"|"+.h) | map({k:(.[0].sp+"|"+.[0].h), games:length, pairs:(map(.n*(.n-1)/2)|add), both_miss_real:(map(.bmR)|add), both_miss_exp:(map(.bmE)|add*10|round/10), ratio:(((map(.bmR)|add)/(map(.bmE)|add))*100|round/100), z:(((map(.bmR - .bmE)|add)/((map((.bmR - .bmE)*(.bmR - .bmE))|add)|sqrt))*100|round/100), allhit_pair_real:(map(.ahR)|add), allhit_pair_exp:(map(.ahE)|add*10|round/10)})' B1 > S/t8_same_game_pairs.json
```

## T9 high-band NO ceilings (tracker)

```
jq -s -c 'def cz: (map(.y - .mL)|add) as $s | (group_by(.g)|map((map(.y - .mL)|add) as $e | $e*$e)|add|sqrt) as $v | (if $v > 0 then ($s/$v*100|round/100) else null end); def st: {n:length, g:([.[].g]|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(.mL)|add)/length*1000|round/10), gap:(((map(.y - .mL)|add)/length)*1000|round/10), z:cz}; map(select(.kind == "prop" and .sd == "no" and .y != null and .mL != null and .wL != null and .wL <= 4 and .mL >= 0.90 and .mL <= 0.995)) | map(.h = (if .d <= "2026-12-16" then "H1" else "H2" end) | .bd = (if .mL >= 0.975 then "975+" elif .mL >= 0.95 then "95-97" else "90-94" end)) | group_by(.sp+"|"+.bd) | map({k:(.[0].sp+"|"+.[0].bd), all:st, H1:(map(select(.h=="H1"))|if length>=10 then st else null end), H2:(map(select(.h=="H2"))|if length>=10 then st else null end)})' B1 > S/t9_no_ceiling_high_band.json
```

## W3 worked-example ticket (Dec 28 slate, 08:10 PT pool)

```
jq -c '[.legs[] | select(.game_key|startswith("26DEC28")) | (.side_ask) as $a | (.side_bid) as $b | (if $a != null and $b != null then (($a + $b)/2) else null end) as $m | (if $a != null and $b != null then ($a - $b) else null end) as $w | (if (.sport|IN("NBA","NFL","NHL","NCAAF","MLB")|not) then "BLOCK_SPORT" elif .phase != "pregame" then "BLOCK_INPLAY" elif $a == null or $b == null then "BLOCK_NO_QUOTE" elif ((.leg_type|test("prot|player|prop")) and .side == "yes" and (.protected|not)) then "BLOCK_UNPROT_YES" elif (.protected and .side == "yes" and $a < 0.96) then "BLOCK_PROT_UNDER_96" elif $w > 0.045 then "HOLD_WIDE" elif (.protected and .side == "yes") then "ANCHOR_OK" elif $a >= 0.98 then "FILLER_98" elif ((.leg_type|test("_no")) and $m >= 0.85 and $m < 0.90) then "BOOSTER_OK" elif $m >= 0.90 then "CORE_OK" else "BOOSTER_ONLY" end) as $act | {gk:.game_key, sp:.sport, pl:(.player // "GL"), lt:.leg_type, a:$a, m:$m, w:$w, act:$act}] as $L | ($L|map(select(.act|test("_OK")))|group_by(.gk + "|" + .pl)|map(min_by(.a))) as $T | {acts:($L|group_by(.act)|map({(.[0].act):length})|add), ticket:{legs:($T|length), games:([$T[].gk]|unique|length), M_ask:(($T|map((1/.a)|log)|add|exp)*10|round/10), M_mid:(($T|map((1/.m)|log)|add|exp)*10|round/10), P_all_mid:(($T|map(.m|log)|add|exp)*1000|round/1000), exp_miss_mid:(($T|map(1 - .m)|add)*100|round/100)}, legs:($T|map([.sp, .gk, .pl, .lt, .a, .m, .act]))}' POOL > S/w3_dec28_ticket.json
```

W1 is the same program without the date filter, plus a unit summary. W2 drops the unprotected-YES and sport checks (the pool has no such legs).
Cause of the W1/W2 difference (35 vs 34 units): the prewarm loop regenerated `POOL` at 08:26:23 PT during this run (237 legs; the 08:10 version had 235).
W1 read the 08:10 version, and W2–W5 read the 08:26 version. `pool_snapshot.json` is a frozen copy of the 08:26 pool. Re-running W3 against it gives a
byte-identical file (`cmp`), and W2 re-run against it gives the same values. W4 and W5 are derived from W3. The report uses only W2–W5. Point every program above
at `S/pool_snapshot.json` to reproduce the numbers.

## W5 rung gaps (input W3)

```
jq -c '.legs | map({gk:.[1], pl:.[2], a:.[4], m:.[5]}) as $L | ($L|map((1/.a)|log)|add) as $la | ($L|map((1/.m)|log)|add) as $lm | ($L | sort_by(0 - .m, .pl) | reduce .[] as $x ({c:{}, o:[]}; if ((.c[$x.gk] // 0) >= 3) then . else .c[$x.gk] = ((.c[$x.gk] // 0) + 1) | .o += [$x] end) | .o) as $C | ($C|map((1/.a)|log)|add) as $ca | ($C|map((1/.m)|log)|add) as $cm | {full:{n:($L|length), lnA:($la*1000|round/1000), MA:($la|exp*100|round/100), MM:($lm|exp*100|round/100), P:((0 - $lm)|exp*1000|round/1000)}, cap3:{n:($C|length), games:([$C[].gk]|unique|length), lnA:($ca*1000|round/1000), MA:($ca|exp*100|round/100), MM:($cm|exp*100|round/100), P:((0 - $cm)|exp*1000|round/1000), dropped:(($L|map(.pl+"@"+.gk)) - ($C|map(.pl+"@"+.gk)))}, rungs:([110,220,650,1600,2200]|map(. as $t | {t:$t, gap_cap3:((($t|log) - $ca)*100|round/100), ev_fill_prot90_95:(((0 - 1.0)*(($t|log) - $ca))|exp*1000|round/1000), ev_fill_unprot90_94:(((0 - 0.17)*(($t|log) - $ca))|exp*1000|round/1000), legs_needed_at_92c:((($t|log) - $ca)/((1/0.92)|log)|ceil), legs_needed_at_87c:((($t|log) - $ca)/((1/0.87)|log)|ceil)}))}' S/w3_dec28_ticket.json > S/w5_rung_gap.json
```

## T10 placed vs unplaced player NO at the same tracker last mid

```
cat A1 B1 | jq -n -c 'def cz: (map(.y - .mL)|add) as $s | (group_by(.g)|map((map(.y - .mL)|add) as $e | $e*$e)|add|sqrt) as $v | (if $v > 0 then ($s/$v*100|round/100) else null end); def st: {n:length, g:([.[].g]|unique|length), hit:((map(.y)|add)/length*1000|round/10), mid:((map(.mL)|add)/length*1000|round/10), gap:(((map(.y - .mL)|add)/length)*1000|round/10), z:cz}; reduce inputs as $r ({P:{}, B:[]}; if ($r|has("tk")) then .P[$r.m + ":" + $r.s] = true else (if ($r.kind == "prop" and $r.sd == "no" and $r.y != null and $r.mL != null and $r.wL != null and $r.wL <= 4 and $r.mL >= 0.80 and $r.mL < 0.95 and ($r.sp == "nba" or $r.sp == "nhl")) then .B += [$r] else . end) end) | . as $S | $S.B | map(.placed = ($S.P[.l] // false) | .h = (if .d <= "2026-12-16" then "H1" else "H2" end) | .bd = (if .mL >= 0.90 then "90-94" elif .mL >= 0.85 then "85-89" else "80-84" end)) | group_by(.sp + "|" + .bd + "|" + (.placed|tostring)) | map({k:(.[0].sp + "|" + .[0].bd + "|placed=" + (.[0].placed|tostring)), all:st, H1:(map(select(.h=="H1"))|if length>=10 then st else null end), H2:(map(select(.h=="H2"))|if length>=10 then st else null end)})' > S/t10_placed_vs_unplaced_no.json
```

## W4 worked-example Dabble 16

```
jq -c '.legs | map({sp:.[0], gk:.[1], pl:.[2], lt:.[3], a:.[4], m:.[5]}) | sort_by(0 - .m) | reduce .[] as $x ({cnt:{}, out:[]}; if (.out|length) >= 16 then . elif ((.cnt[$x.gk] // 0) >= 2) then . else .cnt[$x.gk] = ((.cnt[$x.gk] // 0) + 1) | .out += [$x] end) | .out | {n:length, games:([.[].gk]|unique|length), exp_hits:((map(.m)|add)*100|round/100), P16:((map(.m|log)|add|exp)*1000|round/1000), P15plus:((map(.m|log)|add|exp) * (1 + (map((1 - .m)/.m)|add)) * 1000 | round/1000), min_mid:(map(.m)|min), legs:map([.gk, .pl, .lt, .m])}' S/w3_dec28_ticket.json > S/w4_dec28_dabble16.json
```
