# CLA-487 scripts: follow-through on CLA-455 (marginal effect of adding one leg)

Report: `../cla-487_failure_mode_and_post_mortem_review_follow_through_on_report.md`

Every number in the report comes from inline single-line `jq` programs run on 2026-12-27 between 23:29 and 23:45 PT from the repo root. `python3` needed approval in this runner, so `cla487_marginal_add_gate_v2.py` was **not executed**; its reference behaviour is stage S9 below, whose Dec 26 output is saved as `shadow_replay_d26.jsonl`. Run the self-check offline with `python3 -I research/claude_architect/reports/CLA-487_scripts/cla487_marginal_add_gate_v2.py`.

No database, network, order or RFQ endpoint was touched. No result for any game on or after 2026-12-27 was opened (inputs end on Dec 26).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-487_scripts`.

## Inputs (existing extracts, read-only)

- `R/CLA-176_scripts/tl.jsonl`: graded ticket-legs Sep 23 – Dec 25. Only tickets with every leg priced and graded are used (383 tickets, 13,076 legs).
- `R/CLA-266_scripts/stage_c_loo_2026-12-26.jsonl`: Dec 26, 34 tickets, 1,449 ticket-legs.
- `R/CLA-182_scripts/panel.jsonl`: tracker universe Dec 3–25. Checked for replacement supply only: it holds NBA player props alone (no tails, no `*PROT`), so it cannot price a strict replacement.

## Outputs

| File | Rows | Content |
|---|---|---|
| `legs_a.jsonl` | 13,076 | Sep 23 – Dec 25 priced ticket-legs: era, slate, ticket, leg, ask, outcome, game, player key, class, sport, stake, contracts |
| `legs_b.jsonl` | 1,449 | Dec 26 ticket-legs, same layout (classes mapped NO_CEIL→PLAYER_NO, YES_PROP→PLAYER_YES_STD, TAIL→TAIL_NO, ML→TEAM_YES) |
| `pos.jsonl` | 14,525 | One row per ticket position in descending-ask order: `j`, `sg` (same-game legs earlier), `spb` (same-player earlier), `ok` (all earlier legs hit), `A` (ask product before) |
| `pairs.jsonl` | 106,942 | Unique same-game leg pairs per slate: pair type, compliance mix, residual product `r=(y1-a1)(y2-a2)` |
| `class_offsets_wf.jsonl` | 44 | Per slate, shrunk class offsets from the prior 21 days only |
| `shadow_replay_d26.jsonl` | 1,449 | `cla487.marginal_add.v2` shadow records for every Dec 26 candidate |
| `multiple_testing_ledger.jsonl` | 18 | Every variant tested here |

## Golden values (re-run checks)

1. Tickets/legs/wins: Sep–Nov 162 / 4,694 / 5; Dec 1–25 221 / 8,382 / 2; Dec 26 34 / 1,449 / 2 (matches CLA-455).
2. One-miss tickets by veto of the sole miss, Dec 1–25: V1 1, V2 2, V3 4, V4 8 (=15, matches CLA-455). Sep–Nov: V1 7, V2 1, V3 2, V4 3, V5 5, strict keep 2.
3. Deduped game blocks of 11+ legs, all legs, Dec: 119 blocks, ratio 0.64 (CLA-455: 0.638).
4. Strict (V1–V5) rebuild, no game cap: Sep–Nov 34 wins vs 24.93; Dec 52 vs 47.69; Dec 26 12 vs 7.6. S9 replay on Dec 26: 15 tickets built, 12 won, 7.6 expected.
5. Fair value per staked dollar, 500–1,000x posted: 0.443 (67 tickets).

## Stage programs (paste between single quotes, one line each; run from `R`)

S1 legs_a:
```
jq -c -s 'group_by(.tk) | map(select(all(.[]; .a != null and .y != null))) | .[] | (.[0].ld) as $sl | (if $sl >= "2026-12-01" then "DEC" else "SEPNOV" end) as $e | .[] | (.k|split(":")[0]|split("-")) as $p | {e:$e, sl:$sl, tk, k, a, y, g, pl:(if ($p|length) >= 4 then ($p[1]+"-"+$p[2]) else null end), cls, sp, stake, contracts}' CLA-176_scripts/tl.jsonl > S/legs_a.jsonl
```

S2 legs_b:
```
jq -c '(.leg|split(":")[0]|split("-")) as $p | {e:"D26", sl:.d, tk:.ticket, k:.leg, a:.ask, y, g:$p[1], pl:(if ($p|length) >= 4 then ($p[1]+"-"+$p[2]) else null end), cls:({"NO_CEIL":"PLAYER_NO","YES_PROP":"PLAYER_YES_STD","TAIL":"TAIL_NO","ML":"TEAM_YES","PROT_YES":"PROT_YES"}[.cls]), sp:($p[0]|ascii_downcase|sub("^kx";"")|.[0:3]), tag}' CLA-266_scripts/stage_c_loo_2026-12-26.jsonl > S/legs_b.jsonl
```

S3 pos (input `cat S/legs_a.jsonl S/legs_b.jsonl`):
```
jq -s -c 'group_by(.tk) | .[] | sort_by([(0 - .a), .k]) | . as $L | reduce range(0; length) as $j ({out:[], gc:{}, pc:{}, ok:1, A:1}; ($L[$j]) as $l | .out += [{e:$l.e, sl:$l.sl, tk:$l.tk, j:($j+1), n:($L|length), k:$l.k, a:$l.a, y:$l.y, g:$l.g, cls:$l.cls, sp:$l.sp, sg:(.gc[$l.g] // 0), spb:(if $l.pl == null then 0 else (.pc[$l.pl] // 0) end), ok:.ok, A:.A, gmax:(.gc|[.[]]|max // 0), ngames:(.gc|length)}] | .gc[$l.g] = ((.gc[$l.g] // 0) + 1) | (if $l.pl != null then .pc[$l.pl] = ((.pc[$l.pl] // 0) + 1) else . end) | .ok = (.ok * $l.y) | .A = (.A * $l.a)) | .out[]' > S/pos.jsonl
```

S4 conditional add-one, by compliance and same-game bucket (input `S/pos.jsonl`; game-clustered z):
```
jq -s -c 'def v4: ((.cls == "PROT_YES" or .cls == "PLAYER_YES_STD") and .a < 0.96); def v2: (.sp == "cbb" or .sp == "nca"); def comp: ((v4|not) and (v2|not)); def b: if .sg == 0 then "new" elif .sg <= 2 then "sg1-2" else "sg3+" end; def z: (group_by([.sl,.g]) | map((map(.y - .a)|add))) as $r | (($r|add) / ((($r|map(.*.))|add)|sqrt + 1e-9)); def st: {n:length, hit:((map(.y)|add/length*1000|round)/10), ask:((map(.a)|add/length*1000|round)/10), gap:(((map(.y-.a)|add)/length*1000|round)/10), zg:(z*100|round/100)}; map(select(.ok == 1)) | group_by([.e, (if comp then "C" else "NC" end)])[] | {e:.[0].e, c:(if (.[0]|comp) then "C" else "NC" end), rows:(group_by(b) | map({sg:(.[0]|b)} + st))}'
```

S5 pairs (input `cat S/legs_a.jsonl S/legs_b.jsonl`; output `S/pairs.jsonl`). Team of a player is the first three letters of the player token (approximation):
```
jq -s -c 'def v4: ((.cls == "PROT_YES" or .cls == "PLAYER_YES_STD") and .a < 0.96); def v2: (.sp == "cbb" or .sp == "nca"); def comp: ((v4|not) and (v2|not)); map(select(.a != null)) | group_by([.sl, .k]) | map(.[0] + {reuse:length}) | group_by([.sl, .g])[] | . as $G | ($G|length) as $m | range(0; $m) as $i | range($i+1; $m) as $j | ($G[$i]) as $x | ($G[$j]) as $w | (($x.k|split(":")[0]|split("-"))) as $px | (($w.k|split(":")[0]|split("-"))) as $pw | {e:$x.e, sl:$x.sl, g:$x.g, m:$m, cx:(if ($x|comp) and ($w|comp) then "CC" elif ($x|comp) or ($w|comp) then "CN" else "NN" end), typ:(if ($x.pl != null and $x.pl == $w.pl) then "same_player" elif ($x.pl != null and $w.pl != null) then (if ($px[2][0:3] == $pw[2][0:3]) then "teammates" else "opponents" end) elif ($x.pl == null and $w.pl == null) then "game_game" else "player_game" end), c1:$x.cls, c2:$w.cls, r:(($x.y - $x.a) * ($w.y - $w.a)), b:($x.y * $w.y), pp:($x.a * $w.a)}'
```

S6 pair aggregate (input `S/pairs.jsonl`):
```
jq -s -c 'def z: (group_by([.sl,.g]) | map((map(.r)|add))) as $q | (($q|add) / ((($q|map(.*.))|add)|sqrt + 1e-12)); group_by([.e, .cx, .typ])[] | {e:.[0].e, cx:.[0].cx, typ:.[0].typ, pairs:length, games:(map([.sl,.g])|unique|length), cov_x1000:((map(.r)|add/length*100000|round)/100), both_vs_prod:(((map(.b)|add)/(map(.pp)|add))*1000|round/1000), z:(z*100|round/100)}'
```

S7 deduped game-block survival (input `cat S/legs_a.jsonl S/legs_b.jsonl`):
```
jq -s -c 'def v4: ((.cls == "PROT_YES" or .cls == "PLAYER_YES_STD") and .a < 0.96); def v2: (.sp == "cbb" or .sp == "nca"); def comp: ((v4|not) and (v2|not)); def sb: if .s == 1 then "1" elif .s == 2 then "2" elif .s <= 5 then "3-5" elif .s <= 10 then "6-10" else "11+" end; def z: (group_by(.sl) | map((map(.y - .p)|add))) as $q | (($q|add) / ((($q|map(.*.))|add)|sqrt + 1e-12)); [true, false] as $modes | $modes[] as $cm | ([.[] | select(($cm|not) or comp)] | group_by([.tk, .g]) | map({e:.[0].e, sl:.[0].sl, ks:(map(.k)|sort), s:length, y:(map(.y)|min), p:(map(.a)|reduce .[] as $x (1; . * $x))}) | unique_by([.sl, .ks]) | group_by([.e, sb]) | map({mode:(if $cm then "compliant" else "all" end), e:.[0].e, s:(.[0]|sb), blocks:length, surv:((map(.y)|add/length*1000|round)/10), exp:((map(.p)|add/length*1000|round)/10), ratio:(((map(.y)|add)/(map(.p)|add))*100|round/100), zsl:(z*100|round/100)}))[]'
```

S8 strict rebuild arms (input `cat S/legs_a.jsonl S/legs_b.jsonl`):
```
jq -s -c 'def strict: (.a >= 0.80 and (.sp != "cbb" and .sp != "nca") and .cls != "PLAYER_NO" and .cls != "PLAYER_YES_STD" and ((.cls != "PROT_YES") or .a >= 0.96)); def build($cap): sort_by([(0 - .a), .k]) | reduce .[] as $l ({legs:[], gc:{}}; if ((.gc[$l.g] // 0) >= $cap) then . else .legs += [$l] | .gc[$l.g] = ((.gc[$l.g] // 0) + 1) end) | .legs; def z: (group_by(.sl) | map((map(.y - .p)|add))) as $q | (($q|add) / ((($q|map(.*.))|add)|sqrt + 1e-12)); group_by(.tk) | map(. as $T | [99, 2, 1] | map(. as $c | ($T | map(select(strict)) | build($c)) as $L | {e:$T[0].e, sl:$T[0].sl, tk:$T[0].tk, arm:("strict_cap" + ($c|tostring)), nl:($L|length), y:(if ($L|length) == 0 then null else ($L|map(.y)|min) end), p:($L|map(.a)|reduce .[] as $x (1; . * $x))})) | add | map(select(.nl > 0)) | group_by([.e, .arm]) | map({e:.[0].e, arm:.[0].arm, tickets:length, legs:(map(.nl)|add), wins:(map(.y)|add), exp:((map(.p)|add)*100|round/100), ratio:(((map(.y)|add)/(map(.p)|add))*100|round/100), zsl:(z*100|round/100), med_posted:((map(1/.p)|sort) as $s | ($s[($s|length/2|floor)])*10|round/10), max_posted:((map(1/.p)|max)*10|round/10), brier:((map((.y-.p)*(.y-.p))|add/length)*10000|round/10000)})[]'
```

S9 v2 shadow gate replay (input `S/legs_b.jsonl`, output `S/shadow_replay_d26.jsonl`). Classes are derived from the ticker, not from `cls`. Known defect fixed in the Python port but not in this stage: a 3-part `*PROT` ticker (KXNBA2DPROT) is not treated as a player prop; there are none on Dec 26, and 10 such legs exist Sep–Dec 25.
```
jq -s -c '0.0016 as $f | def ser: (.k|split("-")[0]); def isprot: (ser | endswith("PROT")); def isplayer: ((.k|split(":")[0]|split("-")|length) >= 4); def blocks: ([ (if .a < 0.80 then "V1_ASK_LT_80" else empty end), (if (.sp == "cbb" or .sp == "nca") then "V2_NCAAB" else empty end), (if (isplayer and (.k|endswith(":no"))) then "V3_PLAYER_NO_CEILING" else empty end), (if (isplayer and (.k|endswith(":yes")) and (isprot|not)) then "V5_YES_PROP_NOT_PROT" else empty end), (if (isplayer and (.k|endswith(":yes")) and .a < 0.96) then "V4_YES_PROP_LT_96" else empty end) ]); group_by(.tk) | map(sort_by([(0 - .a), .k]) | . as $L | reduce range(0; length) as $j ({out:[], A:1, gc:{}, n:0}; ($L[$j]) as $c | (.A) as $A | ((.gc[$c.g] // 0)) as $sg | ($c|blocks) as $b | ($A / ($A + $f)) as $cr | ($c.a * ($A + $f) / ($A * $c.a + $f)) as $vr | ([ (if $sg > 0 then "SAME_GAME_ADD" else empty end), (if $cr < 0.60 then "ADD_INEFFICIENT" else empty end), (if $vr < 0.95 then "VALUE_RATIO_LT_95" else empty end) ]) as $lab | .out += [{schema:"cla487.marginal_add.v2", slate_date:$c.sl, wave_label:$c.tag, ticket_build_id:$c.tk, candidate:$c.k, ask:$c.a, cls:$c.cls, game:$c.g, n_before:.n, same_game_before:$sg, posted_before:(1/($A + $f)*100|round/100), posted_after:(1/($A*$c.a + $f)*100|round/100), credit_hat:($cr*10000|round/10000), value_ratio_after:($vr*10000|round/10000), blocks:$b, labels:$lab, decision:(if ($b|length) > 0 then "BLOCK" elif ($lab|length) > 0 then "ADD_LABELLED" else "ADD_OK" end), promoted:false, y:$c.y}] | (if ($b|length) == 0 then (.A = ($A * $c.a) | .n += 1 | .gc[$c.g] = ($sg + 1)) else . end)) | .out[]) | .[]'
```

S10 fair value per staked dollar by posted rung (input `S/legs_a.jsonl`):
```
jq -s -c 'map(select(.e != "D26")) | group_by(.tk) | map({e:.[0].e, A:(map(.a)|reduce .[] as $x (1; . * $x)), stake:.[0].stake, c:.[0].contracts, n:length} | .P = (.stake / .c) | .post = (1 / .P) | .b = (.post | if . < 20 then "0 <20x" elif . < 50 then "1 20-50x" elif . < 100 then "2 50-100x" elif . < 250 then "3 100-250x" elif . < 500 then "4 250-500x" elif . < 1000 then "5 500-1000x" else "6 1000x+" end)) | group_by(.b) | map({b:.[0].b, tickets:length, med_legs:((map(.n)|sort) as $s | $s[($s|length/2|floor)]), staked:((map(.stake)|add)*100|round/100), value_per_dollar:(((map(.c * .A)|add) / (map(.stake)|add))*1000|round/1000), med_fair_mult:((map(1/.A)|sort) as $s | $s[($s|length/2|floor)] | round)})[]'
```

S11 walk-forward ticket-survival scoring. Offsets stage (input `cat S/legs_a.jsonl S/legs_b.jsonl`, output `S/class_offsets_wf.jsonl`):
```
jq -s -c 'def ck: (if (.sp == "cbb" or .sp == "nca") then "CBB" elif ((.cls == "PROT_YES" or .cls == "PLAYER_YES_STD") and .a < 0.96) then "YESPROP_LT96" elif .cls == "PROT_YES" then "PROT96" elif .cls == "PLAYER_YES_STD" then "STD96" elif .a < 0.80 then "LT80" else .cls end); (map(.sl)|unique) as $days | (unique_by([.sl,.k]) | map({sl, c:ck, r:(.y - .a)})) as $U | $days | map(. as $d | ($d | strptime("%Y-%m-%d") | mktime - 21*86400 | strftime("%Y-%m-%d")) as $lo | {sl:$d, off:($U | map(select(.sl < $d and .sl >= $lo)) | group_by(.c) | map({key:.[0].c, value:{n:length, off:((map(.r)|add) / (length + 200))}}) | from_entries)}) | .[]'
```
Scoring stage (input `cat S/class_offsets_wf.jsonl S/legs_a.jsonl S/legs_b.jsonl`):
```
jq -s -c 'def ck: (if (.sp == "cbb" or .sp == "nca") then "CBB" elif ((.cls == "PROT_YES" or .cls == "PLAYER_YES_STD") and .a < 0.96) then "YESPROP_LT96" elif .cls == "PROT_YES" then "PROT96" elif .cls == "PLAYER_YES_STD" then "STD96" elif .a < 0.80 then "LT80" else .cls end); def kb($n): if $n <= 5 then "k01-05" elif $n <= 10 then "k06-10" elif $n <= 20 then "k11-20" elif $n <= 40 then "k21-40" else "k41+" end; {"SEPNOV":{"k01-05":1.007,"k06-10":0.861,"k11-20":0.803,"k21-40":0.621,"k41+":0.271}, "ALL":{"k01-05":1.029,"k06-10":0.842,"k11-20":0.692,"k21-40":0.528,"k41+":1.033}} as $R | (map(select(has("off"))) | map({key:.sl, value:.off}) | from_entries) as $O | map(select(has("tk"))) | map(select(.e != "SEPNOV")) | group_by(.tk) | map(. as $T | ($T|length) as $n | ($T[0].sl) as $d | ($T|map(.a)|reduce .[] as $x (1; . * $x)) as $pa | {e:$T[0].e, sl:$d, n:$n, y:($T|map(.y)|min), p_ask:$pa, p_len:($pa * (if $T[0].e == "D26" then $R.ALL else $R.SEPNOV end)[kb($n)] | if . > 0.999 then 0.999 else . end), p_cls:($T | map(.a + ($O[$d][ck].off // 0) | if . > 0.999 then 0.999 elif . < 0.01 then 0.01 else . end) | reduce .[] as $x (1; . * $x))}) | group_by(.e) | map(.[0].e as $e | . as $X | {e:$e, tickets:length, wins:(map(.y)|add)} + ([ "p_ask", "p_len", "p_cls"] | map(. as $m | {key:$m, value:{sum:(($X|map(.[$m])|add)*100|round/100), brier:(($X|map((.y - .[$m]) * (.y - .[$m]))|add/length)*100000|round/100000), logloss:(($X|map(.[$m] as $p | if .y == 1 then (0 - ($p|log)) else (0 - ((1 - $p)|log)) end)|add/length)*10000|round/10000)}}) | from_entries))[]'
```
- Offsets: unique `(slate, leg)` residuals `y − a` by class key (CBB, YESPROP_LT96, PROT96, STD96, LT80, else `cls`), window `[d − 21 days, d)`, offset = Σr / (n + 200).
- Length ratios (prefix survival / ask product): fit on Sep–Nov for December: {k1–5 1.007, k6–10 0.861, k11–20 0.803, k21–40 0.621, k41+ 0.271}; fit on Sep–Dec 25 for Dec 26: {1.029, 0.842, 0.692, 0.528, 1.033}.
- Predictors: `p_ask = Π a`; `p_len = p_ask × ratio[n bucket]`; `p_cls = Π clamp(a + offset, 0.01, 0.999)`.

## Traps

- Unique-leg counts depend on dedupe order: the same leg can carry different asks on different tickets. The ledger (report table 4) classifies the first-seen instance (Dec strict 383, Dec 26 strict 77); the strict-first pass (table 5) keeps any instance that qualifies (387 and 86). Both are reported where used.
- `zg` on a class where every leg hit (`*PROT` 96c+) is not a significance statistic: all residuals are positive. Use the exact binomial (0.972^50 = 0.24 for December).
- Dec 26 is one slate: slate-clustered z there is ±1 by construction. Game-clustered z is reported instead.
- Prefix and conditional rows overlap across tickets (legs are reused). Read ratios and gaps; only clustered z is a significance statement.
