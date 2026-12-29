# CLA-440 scripts: bench-depth minutes stability (NCAAB-03), failure-mode and post-mortem review

Built 2026-12-27, 22:18 to about 22:50 PT, by Claude Architect Worker 4. Run every command from any directory: all paths are absolute. Inputs are other reports' extracts plus `research/loss_autopsy/legs_all.jsonl`, all read-only. No SQLite, parquet or network source was opened. No result for a game dated December 27 or later was read.

`python3 -c` was refused in this session. Every number in the report comes from the single-line `jq` programs below, run exactly as listed (each program is one line; they are wrapped here only by the viewer). `R` below means `/workspace/master-betting/research/claude_architect/reports`; the commands as run used the full path.

## Outputs

| File | Rows | Producer |
|---|---:|---|
| `legs440.jsonl` | 6,361 | Stage 1 |
| `tk440.jsonl` | 244 | Stage 2 |
| `p1_class_tables.json` | | P1 |
| `p2_miss_attribution.json` | | P2 |
| `p3_ticket_counterfactuals.json` | | P3 |
| `p4_rule_stability_wf.json` | | P4 |
| `p5_replacement_counterfactual.json` | | P5 |
| `p6_rescue_concentration.json` | | P6 |
| `p7_wide_spread_floor.json` | | P7 |

Printed only (not saved): coverage check, walk-forward Brier z (P4b), spread buckets and R3 concentration (P8), Dabble (P9), Dec 26 ledger (P10), NCAAB (P11), the Antetokounmpo leg (P12).

## Stage 1: `legs440.jsonl`

Input order matters: `hist346.json` first (read with `input as $H`).

```
cat R/CLA-346_scripts/hist346.json R/CLA-250_scripts/stage_a_nba.jsonl R/CLA-161_scripts/nba_bench_state.jsonl R/CLA-250_scripts/stage_b_asof.jsonl R/CLA-424_scripts/legs424c.jsonl | jq -c -n 'def cl: split(" ") | map(select(. as $w | (["Jr.","Jr","Sr.","Sr","II","III","IV"] | index($w)) == null)); def nk: cl as $w | (($w[0][0:1]) + ($w[1:]|join(""))) | ascii_upcase | gsub("[^A-Z]";""); def nk2: cl as $w | (($w[0][0:1]) + ($w|last)) | ascii_upcase | gsub("[^A-Z]";""); def dn: strptime("%Y-%m-%d") | mktime / 86400; input as $H | reduce inputs as $r ({nm:{},ts:{},cb:{},l:[]}; if ($r|has("ticket")) then .l += [$r] elif ($r|has("jprev")) then .ts[$r.t] += [{sd:$r.sd, pre:$r.pre, post:$r.post}] elif ($r|has("pl")) and ($r.sport == "nba") and ($r|has("a")|not) then reduce ($r.pl[]) as $p (.; .nm[($p[3]|nk)][$p[0]] = 1 | .nm[($p[3]|nk2)][$p[0]] = 1) elif ($r|has("a")) and ($r.sport == "nba") then .cb[$r.ab] += [{sd:$r.slate, b:$r.a.bshc}] else . end) | . as $S | $S.l[] | . as $L | (if .key != null then (.key|split("|")[1]) else (($S.nm[.tok] // {}) | keys) as $ids | (if ($ids|length) == 1 then $ids[0] else null end) end) as $id | (($S.nm[.tok] // {}) | keys | length) as $nid | (($H[$id // "x"] // []) | map(select(.[0] < $L.d))) as $p | ($p[([0, ($p|length) - 10] | max):]) as $w | ($w|length) as $n | (if $n > 0 then (($w|map(.[1])|add)/$n) else null end) as $m | (if $n > 1 then ((($w|map((.[1]-$m)*(.[1]-$m))|add)/($n-1))|sqrt) else null end) as $s | (if $n > 0 then (($w|map(.[2])|add)/$n) else null end) as $psr | (if $n > 0 then ($w|map(select(.[1] <= $m - 8))|length) else null end) as $nsh | (($H[$id // "x"] // []) | map(select(.[0] == $L.d)) | first) as $rr | (if $n > 0 then ($w|last|.[4]) else null end) as $tm | (($S.ts[$tm // "x"] // []) | map(select(.sd <= $L.d)) | sort_by(.sd) | last) as $tr | (if $tr == null then null elif $tr.sd == $L.d then $tr.pre else ($tr.post // $tr.pre) end) as $T | (($S.cb[$tm // "x"] // []) | map(select(.sd <= $L.d)) | sort_by(.sd) | last) as $cb | {ticket, d, tag, stake, cls, sd, tk, mk, prot, k, a, y, tok, id:$id, nid:$nid, pn:$n, pmm:$m, pmsd:$s, psr:$psr, nsh:$nsh, plo:(if $n > 0 then ($w|map(.[1])|min) else null end), tm:$tm, rmin:($rr[1] // .min), rst:$rr[2], rmar:$rr[3], n10m:$T.n10m, bsd:$T.bsd, bsdnb:$T.bsdnb, jac:$T.jac, stchg:$T.stchg, bpl:$T.bpl, tstale:(if $tr == null then null else (($L.d|dn) - ($tr.sd|dn)) end), bshc:$cb.b, sp:.sp, cz:.cz, act_pts:.pts, src424:.src}' > R/CLA-440_scripts/legs440.jsonl
```

Field guide:
- `id`: ESPN athlete id, either from the CLA-424 same-game key or from a unique name key in `stage_a_nba`. `nid` is the number of ids sharing the name key; `nid` > 1 with `id` null means ambiguous.
- `pn`, `pmm`, `pmsd`, `psr`, `nsh`, `plo`: last-10 window strictly before `d`.
- `tm`: ESPN team abbreviation from the player's last window game.
- `rmin`, `rst`, `rmar`: realised minutes, start and team margin. Realisation only: never a predictor.
- `n10m`, `bsd`, `bsdnb`, `jac`, `stchg`, `bpl`: CLA-161 team state. `pre` of that night's row, or `post` of the latest earlier row, with `tstale` in days.
- `bshc`: CLA-250 competitive bench share. It comes from the stage_b row on or before `d`; a stage_b row's `a` block is itself strictly as-of that row's slate.
- `sp`: CLA-330 closing spread (same-game rows only).

Coverage check (printed): 6,361 rows; 5,996 with id; 5,955 with `pn` ≥ 5; 3,494 with `rmin`; 215 ambiguous; 150 unmatched.

```
jq -s -c '{n:length, id:(map(select(.id != null))|length), pn5:(map(select(.pn >= 5))|length), team:(map(select(.n10m != null))|length), bshc:(map(select(.bshc != null))|length), rmin:(map(select(.rmin != null))|length), amb:(map(select(.id == null and .nid > 1))|length), nomatch:(map(select(.id == null and .nid == 0))|length), byd:(group_by(.d)|map([.[0].d, length, (map(select(.pn>=5))|length), (map(select(.rmin != null))|length)]))}' R/CLA-440_scripts/legs440.jsonl
```

## Stage 2: `tk440.jsonl` (rule codes on every NBA leg of every ticket)

```
cat R/CLA-440_scripts/legs440.jsonl R/CLA-424_scripts/tk424.jsonl | jq -c -n 'def tested: (.mk == "PTS" or .mk == "REB" or .mk == "AST" or .mk == "3PT"); def fl: if (.pn // 0) < 5 then [] else [ (if .sd == "no" and .a >= 0.795 and .psr >= 0.5 and .pmsd >= 6 and tested then "R1_VOL_NO" else empty end), (if .sd == "no" and .psr >= 0.5 and .nsh >= 2 and tested then "R2_SHORT2_NO" else empty end), (if .sd == "yes" and .a >= 0.90 and (.n10m // 0) >= 9.6 then "R3_DEEP_YES90" else empty end), (if .sd == "yes" and (.mk == "PTS" or .mk == "REB") and .a >= 0.90 and (.bshc // 0) >= 0.38 and .pmm >= 30 then "R4_FLAGA" else empty end), (if .sd == "yes" and .psr < 0.5 then "R5_BENCH_YES" else empty end), (if .sd == "yes" and .psr >= 0.5 and .pmsd >= 6 then "R6_VOL_YES" else empty end), (if .sd == "yes" and .pmm >= 30 and .sp != null and (.sp|fabs) >= 10 then "R7_WIDE_STAR_YES" else empty end) ] end + (if .sd == "yes" and .prot and .a != null and .a < 0.96 then ["C2_PROT_LT96"] else [] end); reduce inputs as $r ({f:{},t:[]}; if ($r|has("legs")) then .t += [$r] else .f[$r.ticket + "|" + $r.tk + "|" + $r.sd] = ($r|fl) end) | . as $S | $S.t | map(. as $t | .legs |= map(. + {g:($S.f[$t.ticket + "|" + .tk + "|" + .sd] // [])})) | .[]' > R/CLA-440_scripts/tk440.jsonl
```

Known quirks:
- In stage 2, `.a >= 0.795` with a null ask is false in jq only because `null >= 0.795` is false. A null ask passes `<` tests, so R5 and R6 (which have no ask test) can flag unpriced legs. That affects ticket counts but not P&L: P&L uses fully priced tickets only.
- Rules R5/R6/R7 compare `.psr`/`.pmsd` without a null guard. `pn` ≥ 5 guarantees `psr`, and `pmsd` is non-null when `pn` ≥ 2.
- The leg key is ticket + market ticker + side, as in CLA-424.

## P1: class tables (`p1_class_tables.json`)

```
jq -s -c 'def cell: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.d) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, h:$h, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), dt:(map(.d)|unique|length)}; def mc: if (.pn // 0) < 5 then "unk" elif .psr < 0.5 then "bench" elif .pmsd >= 6 then "vol" elif .pmsd < 4 and .nsh == 0 then "stable" else "mid" end; def band: if .a >= 0.96 then "96+" elif .a >= 0.90 then "90-96" elif .a >= 0.80 then "80-90" else "lt80" end; map(select(.a != null and .y != null)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length}) | map(. + {mc:mc, band:band}) | . as $U | {uniq:($U|length), by_side_class:($U|group_by(.sd)|map({sd:.[0].sd, all:cell, cls:(group_by(.mc)|map({c:.[0].mc} + cell))})), yes_band_class:($U|map(select(.sd=="yes"))|group_by(.band)|map({b:.[0].band, all:cell, cls:(group_by(.mc)|map({c:.[0].mc} + cell))})), yes_prot_band_class:($U|map(select(.sd=="yes" and .prot))|group_by(.band)|map({b:.[0].band, all:cell, cls:(group_by(.mc)|map({c:.[0].mc} + cell))})), no80_class:($U|map(select(.sd=="no" and .a >= 0.795))|group_by(.mc)|map({c:.[0].mc} + cell)), no80_vol_by_mk:($U|map(select(.sd=="no" and .a >= 0.795 and .mc == "vol"))|group_by(.mk)|map({m:.[0].mk} + cell)), no80_short2:($U|map(select(.sd=="no" and .a >= 0.795 and .mc != "unk" and .mc != "bench"))|group_by(.nsh >= 2)|map({s2:(.[0].nsh >= 2)} + cell))}' R/CLA-440_scripts/legs440.jsonl > R/CLA-440_scripts/p1_class_tables.json
```

## P2: miss attribution (`p2_miss_attribution.json`)

```
jq -s -c 'def ok: .rmin != null and .pmm != null and (.pn // 0) >= 5; map(select(ok)) | group_by(.tk + .sd) | map(.[0]) | map(. + {short4:(.rmin <= .pmm - 4), short8:(.rmin <= .pmm - 8), dnp:(.rmin == 0), extra4:(.rmin >= .pmm + 4), blow:((.rmar // 0 | fabs) >= 15), mcl:(if .psr < 0.5 then "bench" elif .pmsd >= 6 then "vol" elif .pmsd < 4 and .nsh == 0 then "stable" else "mid" end)}) | def rate(f): (length) as $n | (map(select(f))|length) as $k | {n:$n, k:$k, pct:(if $n > 0 then ($k/$n*1000|round/10) else null end)}; {yes:(map(select(.sd == "yes")) | {miss:(map(select(.y == 0)) | {short4:rate(.short4), short8:rate(.short8), dnp:rate(.dnp), blow:rate(.blow), blow_and_short4:rate(.blow and .short4)}), hit:(map(select(.y == 1)) | {short4:rate(.short4), short8:rate(.short8), dnp:rate(.dnp), blow:rate(.blow)}), short4_miss_by_preclass:(map(select(.y == 0 and .short4)) | group_by(.mcl) | map({c:.[0].mcl, n:length})), all_by_preclass:(group_by(.mcl) | map({c:.[0].mcl, n:length, short4:(map(select(.short4))|length), miss:(map(select(.y==0))|length), miss_short4:(map(select(.y==0 and .short4))|length)})), short4_miss_pre_flags:(map(select(.y == 0 and .short4)) | {n:length, vol:(map(select(.mcl=="vol"))|length), nsh2:(map(select(.nsh >= 2))|length), bench:(map(select(.mcl=="bench"))|length), deep:(map(select(.n10m >= 9.6))|length), any:(map(select(.mcl=="vol" or .nsh >= 2 or .mcl=="bench" or .n10m >= 9.6))|length)}), all_pre_flags:{n:length, any:(map(select(.mcl=="vol" or .nsh >= 2 or .mcl=="bench" or .n10m >= 9.6))|length)}}), no:(map(select(.sd == "no")) | {miss:(map(select(.y == 0)) | {extra4:rate(.extra4), blow:rate(.blow)}), hit:(map(select(.y == 1)) | {extra4:rate(.extra4), blow:rate(.blow)}), extra4_miss_by_preclass:(map(select(.y == 0 and .extra4)) | group_by(.mcl) | map({c:.[0].mcl, n:length})), all_by_preclass:(group_by(.mcl) | map({c:.[0].mcl, n:length, extra4:(map(select(.extra4))|length), miss:(map(select(.y==0))|length), miss_extra4:(map(select(.y==0 and .extra4))|length)}))})}' R/CLA-440_scripts/legs440.jsonl > R/CLA-440_scripts/p2_miss_attribution.json
```

Note: P2 keeps the first copy of each unique leg and does not filter on ask, so it includes unpriced legs (953 YES, 1,109 NO with a box).

## P3: ticket counterfactuals, drop (`p3_ticket_counterfactuals.json`)

```
jq -s -c '. as $T | ["R1_VOL_NO","R2_SHORT2_NO","R3_DEEP_YES90","R4_FLAGA","R5_BENCH_YES","R6_VOL_YES","R7_WIDE_STAR_YES","ANY_TOPIC","C2_PROT_LT96"] | map(. as $R | ($T | map(. as $t | ($t.legs | map(select(if $R == "ANY_TOPIC" then (.g | map(select(startswith("R"))) | length > 0) else (.g | index($R)) != null end))) as $F | ($t.legs | map(select(if $R == "ANY_TOPIC" then (.g | map(select(startswith("R"))) | length == 0) else (.g | index($R)) == null end))) as $K | {t:$t, F:$F, fm:($F|map(select(.y == 0))|length), fh:($F|map(select(.y == 1))|length), priced:($t.legs|all(.a != null)), pa:($t.legs|map(.a // 1)|reduce .[] as $x (1; . * $x)), pk:($K|map(.a // 1)|reduce .[] as $x (1; . * $x)), kclean:($K|all(.y == 1))})) as $X | ($X | map(.F[]) | map(select(.a != null))) as $FL | ($X | map(select(.priced and (.F|length) > 0))) as $P | {rule:$R, tickets_flagged:($X|map(select((.F|length) > 0))|length), legs:($X|map(.F|length)|add), uniq:($X|map(.F[]|.tk + .sd)|unique|length), miss_removed:($X|map(.fm)|add), hits_removed:($X|map(.fh)|add), hit:(if ($FL|length) > 0 then (($FL|map(.y)|add)/($FL|length)*1000|round/10) else null end), ask:(if ($FL|length) > 0 then (($FL|map(.a)|add)/($FL|length)*1000|round/10) else null end), excess_miss:(($FL|map(1 - .y)|add) - ($FL|map(1 - .a)|add) | . * 10 | round / 10), rescued_clean:($X|map(select(.t.miss > 0 and .t.miss == .fm))|length), rescued_le1:($X|map(select(.t.miss > 1 and (.t.miss - .fm) <= 1))|length), clean_touched:($X|map(select(.t.miss == 0 and (.F|length) > 0))|length), usd_flagged:($X|map(select((.F|length) > 0))|map(.t.stake)|add|.*100|round/100), priced_flagged:($P|length), pnl_actual:($P|map(if .t.miss == 0 then .t.stake * (1/.pa - 1) else (0 - .t.stake) end)|add|.*100|round/100), pnl_drop:($P|map(if .kclean then .t.stake * (1/.pk - 1) else (0 - .t.stake) end)|add|.*100|round/100), rescued_ids:($X|map(select(.t.miss > 0 and .t.miss == .fm))|map({id:.t.ticket, d:.t.d, stake:.t.stake, n:.t.n, miss:.t.miss, pk:(.pk*10000|round/10000), pa:(.pa*1000000|round/1000000)}))})' R/CLA-440_scripts/tk440.jsonl > R/CLA-440_scripts/p3_ticket_counterfactuals.json
```

Caveats:
- For C2, a ticket whose every leg is flagged has an empty kept set (`pk` = 1). Its drop P&L is 0, meaning the ticket is not placed. Two C2 tickets are like that.
- A `rescued_ids` entry with `pa` = 1 is an unpriced ticket (S2026Q4YEAVWZLCCJNAY2).

## P4: rule stability and walk-forward Brier (`p4_rule_stability_wf.json`)

```
jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.d) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, h:$h, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), dt:(map(.d)|unique|length)} end; def tested: (.mk == "PTS" or .mk == "REB" or .mk == "AST" or .mk == "3PT"); def rule($R): if (.pn // 0) < 5 then false elif $R == "R1" then (.sd == "no" and .a >= 0.795 and .psr >= 0.5 and .pmsd >= 6 and tested) elif $R == "R2" then (.sd == "no" and .psr >= 0.5 and .nsh >= 2 and tested) elif $R == "R3" then (.sd == "yes" and .a >= 0.90 and (.n10m // 0) >= 9.6) elif $R == "R4" then (.sd == "yes" and (.mk == "PTS" or .mk == "REB") and .a >= 0.90 and (.bshc // 0) >= 0.38 and .pmm >= 30) elif $R == "R5" then (.sd == "yes" and .psr < 0.5) elif $R == "R6" then (.sd == "yes" and .psr >= 0.5 and .pmsd >= 6) elif $R == "R7" then (.sd == "yes" and .pmm >= 30 and .sp != null and (.sp|fabs) >= 10) else false end; def base($R): if $R == "R1" or $R == "R2" then (.sd == "no" and .a >= 0.795 and tested) elif $R == "R3" or $R == "R4" then (.sd == "yes" and .a >= 0.90) else (.sd == "yes") end; def br(f): (map((f - .y) * (f - .y))|add/length*100000|round/100000); map(select(.a != null and .y != null)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | . as $U | ["R1","R2","R3","R4","R5","R6","R7"] | map(. as $R | ($U | map(select(base($R) and (.pn // 0) >= 5))) as $B | ($B|map(select(rule($R)))) as $F | ($B|map(select(rule($R)|not))) as $N | ($B|map(select(.d <= "2026-12-16"))) as $tr | ($B|map(select(.d > "2026-12-16"))) as $te | ($tr|map(select(rule($R)))) as $trF | (if ($trF|length) > 0 then (($trF|map(.y - .a)|add)/(($trF|length) + 20)) else 0 end) as $off | {rule:$R, flagged:($F|cell), unflagged:($N|cell), first_half:($F|map(select(.d <= "2026-12-16"))|cell), second_half:($F|map(select(.d > "2026-12-16"))|cell), prot:($F|map(select(.prot))|cell), nonprot:($F|map(select(.prot|not))|cell), flagged_ex_prot_lt96:($F|map(select((.prot and .a < 0.96)|not))|cell), unflagged_ex_prot_lt96:($N|map(select((.prot and .a < 0.96)|not))|cell), wf:{off:($off*1000|round/1000), test_n:($te|length), test_flagged:($te|map(select(rule($R)))|length), brier_ask:($te|br(.a)), brier_rule:($te|br(if rule($R) then ([[.a + $off, 0.99]|min, 0.01]|max) else .a end))}})' R/CLA-440_scripts/legs440.jsonl > R/CLA-440_scripts/p4_rule_stability_wf.json
```

P4b, date-clustered z of the Brier difference (printed):

```
jq -s -c 'def tested: (.mk == "PTS" or .mk == "REB" or .mk == "AST" or .mk == "3PT"); def rule($R): if (.pn // 0) < 5 then false elif $R == "R3" then (.sd == "yes" and .a >= 0.90 and (.n10m // 0) >= 9.6) elif $R == "R4" then (.sd == "yes" and (.mk == "PTS" or .mk == "REB") and .a >= 0.90 and (.bshc // 0) >= 0.38 and .pmm >= 30) elif $R == "R5" then (.sd == "yes" and .psr < 0.5) elif $R == "R6" then (.sd == "yes" and .psr >= 0.5 and .pmsd >= 6) elif $R == "R1" then (.sd == "no" and .a >= 0.795 and .psr >= 0.5 and .pmsd >= 6 and tested) else false end; def base($R): if $R == "R1" then (.sd == "no" and .a >= 0.795 and tested) elif $R == "R3" or $R == "R4" then (.sd == "yes" and .a >= 0.90) else (.sd == "yes") end; map(select(.a != null and .y != null)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | . as $U | ["R1","R3","R4","R5","R6"] | map(. as $R | ($U | map(select(base($R) and (.pn // 0) >= 5))) as $B | ($B|map(select(.d <= "2026-12-16" and rule($R)))) as $trF | (($trF|map(.y - .a)|add)/(($trF|length) + 20)) as $off | ($B|map(select(.d > "2026-12-16")) | map(. as $l | (if rule($R) then ([[.a + $off, 0.99]|min, 0.01]|max) else .a end) as $f | {d, dd:((($f - .y)*($f - .y)) - ((.a - .y)*(.a - .y)))})) as $T | ($T|group_by(.d)|map(map(.dd)|add)) as $S | {rule:$R, off:($off*1000|round/1000), n:($T|length), dsum:($T|map(.dd)|add*10000|round/10000), dmean:(($T|map(.dd)|add)/($T|length)*100000|round/100000), z:((($S|add) / ($S|map(.*.)|add|sqrt))*100|round/100), dates:($S|length)})' R/CLA-440_scripts/legs440.jsonl
```

Output: R1 z +1.32, R3 −0.65, R4 −1.52, R5 −0.36, R6 +1.32.

## P5: switch-player replacement (`p5_replacement_counterfactual.json`)

```
jq -s -c '. as $T | [["R3_DEEP_YES90",0.95],["R4_FLAGA",0.95],["R5_BENCH_YES",0.90],["R6_VOL_YES",0.90],["C2_PROT_LT96",0.97]] | map(. as [$R, $q] | ($T | map(select(.legs|all(.a != null))) | map(. as $t | ($t.legs|map(select(.g|index($R) != null))) as $F | ($t.legs|map(select(.g|index($R) == null))) as $K | ($t.legs|map(.a)|reduce .[] as $x (1; . * $x)) as $pa | ($K|all(.y == 1)) as $kc | ($F|length) as $nf | {nf:$nf, clean:($t.miss == 0), stake:$t.stake, pa:$pa, pc_ask:(if $kc then ($F|map(.a)|reduce .[] as $x (1; . * $x)) else 0 end), pc_q:(if $kc then pow($q; $nf) else 0 end)}) | map(select(.nf > 0))) as $X | {rule:$R, q:$q, tickets:($X|length), actual_clean:($X|map(select(.clean))|length), exp_clean_replace_at_ask:($X|map(.pc_ask)|add*100|round/100), exp_clean_replace_at_q:($X|map(.pc_q)|add*100|round/100), actual_pnl:($X|map(if .clean then .stake*(1/.pa - 1) else (0 - .stake) end)|add*100|round/100), exp_pnl_replace_at_q:($X|map(.pc_q * .stake * (1/.pa - 1) - (1 - .pc_q) * .stake)|add*100|round/100), exp_pnl_replace_at_ask:($X|map(.pc_ask * .stake * (1/.pa - 1) - (1 - .pc_ask) * .stake)|add*100|round/100)})' R/CLA-440_scripts/tk440.jsonl > R/CLA-440_scripts/p5_replacement_counterfactual.json
```

The C2 `exp_pnl_replace_at_q` value (+$2,717) assumes a 97¢ replacement at the old multiplier. That is not achievable, so the report does not quote it.

## P6: rescue concentration (`p6_rescue_concentration.json`)

```
jq -s -c '. as $T | ["R3_DEEP_YES90","R5_BENCH_YES"] | map(. as $R | {rule:$R, top:($T | map(select(.legs|all(.a != null))) | map(. as $t | ($t.legs|map(select(.g|index($R) != null))) as $F | ($t.legs|map(select(.g|index($R) == null))) as $K | ($t.legs|map(.a)|reduce .[] as $x (1; . * $x)) as $pa | ($K|all(.y == 1)) as $kc | ($F|map(.a)|reduce .[] as $x (1; . * $x)) as $pf | select(($F|length) > 0 and $kc and $t.miss > 0) | {id:$t.ticket, d:$t.d, tag:$t.tag, stake:$t.stake, n:$t.n, miss:$t.miss, nf:($F|length), fmiss:($F|map(select(.y==0))|length), gain_at_ask:(($pf * $t.stake * (1/$pa - 1) - (1 - $pf) * $t.stake + $t.stake)*100|round/100), payout_if_clean:(($t.stake/$pa)*100|round/100), missed:($F|map(select(.y==0))|map(.tk))}))})' R/CLA-440_scripts/tk440.jsonl > R/CLA-440_scripts/p6_rescue_concentration.json
```

## P7: wide-spread YES (R8, `p7_wide_spread_floor.json`)

```
jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.d) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, h:$h, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end), dt:(map(.d)|unique|length)} end; def r8: .sd == "yes" and .sp != null and (.sp|fabs) >= 8; def br(f): (map((f - .y) * (f - .y))|add/length*100000|round/100000); map(select(.a != null and .y != null and .sd == "yes" and (.pn // 0) >= 5 and .sp != null)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | . as $B | ($B|map(select(.d <= "2026-12-16" and r8))) as $trF | (($trF|map(.y - .a)|add)/(($trF|length) + 20)) as $off | ($B|map(select(.d > "2026-12-16"))) as $te | {flag:($B|map(select(r8))|cell), unflag:($B|map(select(r8|not))|cell), flag_star:($B|map(select(r8 and .pmm >= 30))|cell), flag_ex_prot96:($B|map(select(r8 and ((.prot and .a < 0.96)|not)))|cell), unflag_ex_prot96:($B|map(select((r8|not) and ((.prot and .a < 0.96)|not)))|cell), first:($B|map(select(r8 and .d <= "2026-12-16"))|cell), second:($B|map(select(r8 and .d > "2026-12-16"))|cell), second_unflag:($B|map(select((r8|not) and .d > "2026-12-16"))|cell), wf:{off:($off*1000|round/1000), n:($te|length), brier_ask:($te|br(.a)), brier_rule:($te|br(if r8 then ([[.a + $off, 0.99]|min, 0.01]|max) else .a end))}, sp_dates:($B|map(.d)|unique)}' R/CLA-440_scripts/legs440.jsonl > R/CLA-440_scripts/p7_wide_spread_floor.json
```

## P8: spread buckets and R3 concentration (printed)

```
jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.d) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end)} end; def spb: if .sp == null then "na" else (.sp|fabs) as $s | if $s < 4 then "a_lt4" elif $s < 8 then "b_4_8" elif $s < 12 then "c_8_12" else "d_12p" end end; map(select(.a != null and .y != null and .sd == "yes" and (.pn // 0) >= 5)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | {by_spread:(group_by(spb)|map({b:(.[0]|spb), all:cell, star:(map(select(.pmm >= 30))|cell), short4:(map(select(.rmin != null))|(length) as $n | (map(select(.rmin <= .pmm - 4))|length) as $k | {n:$n, k:$k, pct:(if $n>0 then ($k/$n*1000|round/10) else null end)}), blow15:(map(select(.rmar != null))|(length) as $n | (map(select((.rmar|fabs) >= 15))|length) as $k | {n:$n, pct:(if $n>0 then ($k/$n*1000|round/10) else null end)})})), r3_miss_teams:(map(select(.a >= 0.90 and (.n10m // 0) >= 9.6 and .y == 0))|group_by(.tm)|map({t:.[0].tm, m:length})|sort_by(0 - .m)|.[0:8]), r3_teams:(map(select(.a >= 0.90 and (.n10m // 0) >= 9.6))|map(.tm)|unique|length), r3_miss_short4:(map(select(.a >= 0.90 and (.n10m // 0) >= 9.6 and .y == 0 and .rmin != null))|{n:length, short4:(map(select(.rmin <= .pmm - 4))|length)}), r3_hit_short4:(map(select(.a >= 0.90 and (.n10m // 0) >= 9.6 and .y == 1 and .rmin != null))|{n:length, short4:(map(select(.rmin <= .pmm - 4))|length)}), r3_by_mk:(map(select(.a >= 0.90 and (.n10m // 0) >= 9.6))|group_by(.mk)|map({m:.[0].mk} + cell)), nr3_by_mk:(map(select(.a >= 0.90 and (.n10m // 0) < 9.6))|group_by(.mk)|map({m:.[0].mk} + cell))}' R/CLA-440_scripts/legs440.jsonl
```

Output (unique YES legs with a spread):

| Spread | n | Hit | Ask | Diff | Short 4+ | Margin ≥ 15 |
|---|---:|---:|---:|---:|---:|---:|
| < 4 | 289 | 89.6 | 87.7 | +2.0 | 12.1% | 20.8% |
| 4–8 | 135 | 85.9 | 88.9 | −3.0 | 17.0% | 27.4% |
| 8–12 | 265 | 81.1 | 86.6 | −5.5 | 32.5% | 34.3% |
| 12+ | 56 | 87.5 | 88.9 | −1.4 | 21.4% | 55.4% |

R3: misses on 16 teams, led by LAC 6, BOS 5, CHI/GS/UTAH 3 each. 10 of 19 R3 misses with a box were 4+ minutes short, against 21 of 125 R3 hits.

## P9: Dabble (printed)

```
jq -s -c 'def cl: if (.pn // 0) < 5 then "unk" elif .psr < 0.5 then "bench" elif .pmsd >= 6 then "vol" elif .pmsd < 4 then "stable_sd" else "mid" end; def cell: (length) as $n | (map(.hit)|add) as $h | (map(.pf // 0.5)|add) as $p | {n:$n, h:$h, hit:(($h/$n)*1000|round/10), pf:(($p/$n)*1000|round/10), pp:((($h-$p)/$n)*1000|round/10), dt:(map(.date)|unique|length), slips:(map(.slip)|unique|length)}; map(select(.hit != null)) | {all:cell, in16:(map(select(.in16))|cell), by_side_class:(group_by(.side)|map({side:.[0].side, cls:(group_by(cl)|map({c:(.[0]|cl)} + cell))})), d_range:[(map(.date)|min), (map(.date)|max)], pf_null:(map(select(.pf == null))|length)}' R/CLA-161_scripts/dabble_nba161.jsonl
```

35 legs have a null `pf` and are scored at 0.5 in the `pf` column. The Dabble stable class here has no `nsh` condition, because the file does not carry it.

## P10: December 26 ledger (printed)

```
jq -s -c 'def cell: (length) as $n | if $n == 0 then {n:0} else (map(if .result == "hit" then 1 else 0 end)|add) as $h | (map(.ask)|add) as $sa | {n:$n, h:$h, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10)} end; map(select(.result == "hit" or .result == "miss")) | {all:cell, placed:(map(select(.placed))|cell), vol_no80:(map(select(.side == "no" and .ask >= 0.795 and .flag_vol_starter))|cell), unvol_no80:(map(select(.side == "no" and .ask >= 0.795 and (.flag_vol_starter|not)))|cell), deep_yes90:(map(select(.side == "yes" and .ask >= 0.90 and .flag_deep_rot))|cell), undeep_yes90:(map(select(.side == "yes" and .ask >= 0.90 and (.flag_deep_rot|not)))|cell), vol_yes:(map(select(.side == "yes" and .psr >= 0.5 and .pmsd >= 6))|cell), bench_yes:(map(select(.side == "yes" and .psr < 0.5))|cell), other_yes:(map(select(.side == "yes" and .psr >= 0.5 and .pmsd < 6))|cell), yes_prot_like_lt96:(map(select(.side == "yes" and .ask < 0.96 and (.ticker|test("PROT"))))|cell), yes96:(map(select(.side == "yes" and .ask >= 0.96))|cell)}' R/CLA-251_scripts/forward_ledger_2026-12-26.jsonl
```

## P11: NCAAB placed legs (printed) and the failed join

```
jq -s -c 'map(select(.sport == "cbb" and (.result == "hit" or .result == "miss") and .ask != null)) | unique_by(.ticker + .side) | (group_by(.market + "|" + .side)|map({k:(.[0].market + "|" + .[0].side), n:length, hit:((map(select(.result=="hit"))|length)/length*1000|round/10), ask:((map(.ask)|add/length)*1000|round/10)})), {uniq:length, tickets:([.[].combo]|unique|length)}' /workspace/master-betting/research/loss_autopsy/legs_all.jsonl
```

Join attempt: placed totals were keyed by date | side | line (±0.5) against `R/CLA-161_scripts/ncaab_legs161.jsonl` (`m == "total"`). Only 8 of 328 legs matched a unique game: 248 matched several games and 72 matched none. A team-code map would be needed; it was not built, because NCAAB is excluded from live tickets.

## P12: the leg behind the R3 rescues (printed)

```
jq -s -c 'map(select(.tk == "KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8")) | {copies:length, tickets:(map(.ticket)|unique|length), stake:(map(.stake)|add*100|round/100), a:(map(.a)|unique), row:(.[0]|{pn, pmm, pmsd, psr, nsh, n10m, bshc, rmin, rmar, tm, sp})}' R/CLA-440_scripts/legs440.jsonl
```

Output: 10 copies on 10 tickets, $14.95 total stake, ask 0.90, `pmm` 31.6, `pmsd` 2.41, `psr` 1, `nsh` 0, `n10m` 9.6, `bshc` 0.354.

## Traps met

- `legs424c.jsonl` has no ask on any leg for December 14, 15, 19 and 20. Another 510 ticket-legs elsewhere also lack one. Filter `.a != null` before any price comparison: jq treats `null < 0.96` as true.
- `{s2:.[0].nsh >= 2}` does not parse in jq. Wrap the value in parentheses.
- An unbalanced parenthesis shows up as "INVALID_CHARACTER", not as a bracket error. That happened twice in this session.
- `cd … && jq … > file` is refused. Use absolute paths and no `cd`.
