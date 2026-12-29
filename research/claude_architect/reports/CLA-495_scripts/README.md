# CLA-495 scripts: follow-through on CLA-442 (possession length and transition frequency)

Built 2026-12-27, 23:41 PT onward, by Claude Architect Worker 7. Run every command from `/workspace/master-betting` with absolute paths, as below. All inputs are other reports' extracts, opened read-only. No SQLite, `-wal`/`-shm`, parquet or network source was opened. No result for a game on or after December 27, 2026 was read: the ticket table ends with the December 26 slate.

`python3` was refused in this runner, so every number comes from the single-line `jq` programs below, copied from the commands that ran. `cla495_poss_pm_v11.py` is an **unexecuted** port.

Shorthand in the prose only: `R = research/claude_architect/reports`, `O = R/CLA-495_scripts`.

## Inputs (read-only)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-442_scripts/nba442b.jsonl` | 6,903 placed NBA ticket-legs | As-of possession features (`trp`, `ppg`, `g20`, `trg`, `hlg`), realised possession counts, `min20` |
| `R/CLA-440_scripts/legs440.jsonl` | 6,361 placed NBA prop ticket-legs | As-of last-10 minutes window strictly before the slate (`pn`, `pmm`, `pmsd`, `psr`, `nsh`, `plo`), pregame spread `sp`, realised `rmin`/`rmar` |
| `R/CLA-442_scripts/tk442.jsonl` | 277 tickets | Every leg of every ticket, all sports |
| `R/CLA-424_scripts/legs424c.jsonl` | 6,361 | Realised minutes, rebounds and assists for the tagger check |
| `R/CLA-251_scripts/forward_ledger_2026-12-26.jsonl` | 248 | Checked for unplaced Protected legs (none) |

## Golden values

- `j495.jsonl`: 6,903 rows; 2,303 Protected; 5,955 with `pn` ≥ 5.
- Protected YES with `trp` and ask: 627 unique legs. TRDEP raw cut: 181 unique. TRDEP shadow spec (`ppg` ≥ 8, `g20` ≥ 5): 169 unique. The 12 that differ: 7 of 12 hit at 83.9c mean ask.
- Sub-96c: raw TRDEP 160 vs 388 rest, −8.6 pp (SE 3.8, z −2.29), which reproduces CLA-442 exactly. Spec TRDEP 149 vs 399, −6.7 pp (SE 4.7, z −1.42).

## Programs

### J0 `j495.jsonl` (join CLA-442 legs with CLA-440 minutes window)

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-440_scripts/legs440.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl | jq -c -n 'reduce inputs as $r ({m:{},l:[]}; if ($r|has("pmsd")) then .m[$r.ticket + "|" + $r.tk + "|" + $r.sd] = {pid:$r.id, pn:$r.pn, pmm:$r.pmm, pmsd:$r.pmsd, psr:$r.psr, nsh:$r.nsh, plo:$r.plo, rmin:$r.rmin, rmar:$r.rmar, sp:$r.sp} elif ($r|has("trg")) then .l += [$r] else . end) | . as $S | $S.l[] | . + ($S.m[.ticket + "|" + .tk + "|" + .sd] // {})' > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl
```

Coverage of realised minutes in `legs440` by date: present for Dec 3 to 21 and part of Dec 25; zero for Dec 22, 23 and 26 (the same gap CLA-442 had).

### Q0 (printed): coverage and spec mismatch

```
jq -s -c '{n:length, prot:(map(select(.cls == "PROT_FLOOR_YES"))|length), with_pn5:(map(select((.pn // 0) >= 5))|length), prot_trp:(map(select(.cls == "PROT_FLOOR_YES" and .trp != null and .a != null))|group_by(.tk + .sd)|length), s1_unique_raw:(map(select(.cls == "PROT_FLOOR_YES" and .trp != null and .a != null and .trp >= 0.18861))|group_by(.tk+.sd)|length), s1_unique_spec:(map(select(.cls == "PROT_FLOOR_YES" and .trp != null and .a != null and .trp >= 0.18861 and .ppg >= 8 and .g20 >= 5))|group_by(.tk+.sd)|length), s1_lowppg:(map(select(.cls == "PROT_FLOOR_YES" and .trp != null and .a != null and .trp >= 0.18861 and (.ppg < 8 or .g20 < 5)))|group_by(.tk+.sd)|map(.[0])|{n:length, hit:(map(.y)|add), ask:(map(.a)|add/length), nm:(map(.nm)|unique)})}' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl
```

Output: 6,903 / 2,303 / 5,955 / 627 / 181 / 169; the 12 off-spec legs hit 7 at a mean ask of 0.839 (Carter Bryant, Isaac Okoro, Jake LaRavia, Jordan Goodwin, Kobe Sanders, Kris Dunn).

### Q1 `q1_s1_robustness.json` (spec S1 cell under every cluster and deletion)

`con($A;$B;k)` is the A-minus-B difference in mean (y − ask), with a joint cluster-robust SE over key `k`. Trap: `[$A[] | . + {grp:1}, $B[] | . + {grp:0}]` parses wrongly because the comma binds tighter than the pipe. The first run used that form and returned SE ≈ 390; the parenthesised form below is the one reported.

```
jq -s -c 'def T: (.trp >= 0.18861 and .ppg >= 8 and .g20 >= 5); def con($A; $B; k): (($A|map(.y - .a)|add)/($A|length)) as $ea | (($B|map(.y - .a)|add)/($B|length)) as $eb | ([($A[] | . + {grp:1}), ($B[] | . + {grp:0})] | group_by(k) | map((map(select(.grp == 1) | (.y - .a - $ea))|add // 0) / ($A|length) - (map(select(.grp == 0) | (.y - .a - $eb))|add // 0) / ($B|length)) | map(. * .) | add | sqrt) as $se | {nA:($A|length), nB:($B|length), d:((($ea - $eb)*1000)|round/10), se:(($se*1000)|round/10), z:((($ea - $eb)/$se)*100|round/100)}; def cell: (length) as $n | {n:$n, hit:((map(.y)|add)/$n*1000|round/10), ask:((map(.a)|add)/$n*1000|round/10)}; def pg: group_by(.gc + (.tok // "")) | map({y:(map(.y)|add/length), a:(map(.a)|add/length), gc:.[0].gc, gd:.[0].gd}); map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES")) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length}) | map(select(.a < 0.96)) | . as $U | ($U|map(select(T))) as $A | ($U|map(select(T|not))) as $B | {lt96_game:con($A;$B;.gc), lt96_slate:con($A;$B;.gd), lt96_player:con($A;$B;(.tok // "x")), loo:($U|map(.gd)|unique|map(. as $d | {drop:$d} + con($A|map(select(.gd != $d)); $B|map(select(.gd != $d)); .gc))), drop2_worst:con($A|map(select(.gd != "2026-12-21" and .gd != "2026-12-26")); $B|map(select(.gd != "2026-12-21" and .gd != "2026-12-26")); .gc), player_game:con($A|pg; $B|pg; .gc), drop_top5_players:con($A|map(select((.nm // "") as $n | (["Dejounte Murray","Ayo Dosunmu","Quentin Grimes","Kobe Sanders","Jaden McDaniels"]|index($n)) == null)); $B; .gc), by_slate:($U|group_by(.gd)|map({d:.[0].gd, T:(map(select(T))|if length > 0 then cell else null end), R:(map(select(T|not))|if length > 0 then cell else null end)})), band_9495:{T:($A|map(select(.a >= 0.94))|cell), R:($B|map(select(.a >= 0.94))|cell)}, band_lt94:con($A|map(select(.a < 0.94)); $B|map(select(.a < 0.94)); .gc), T_players:($A|map(.tok)|unique|length), T_games:($A|map(.gc)|unique|length)}' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q1_s1_robustness.json
```

### Q1b (printed): replication on the raw cut and decomposition

```
jq -s -c 'def con($A; $B; k): (($A|map(.y - .a)|add)/($A|length)) as $ea | (($B|map(.y - .a)|add)/($B|length)) as $eb | ([($A[] | . + {grp:1}), ($B[] | . + {grp:0})] | group_by(k) | map((map(select(.grp == 1) | (.y - .a - $ea))|add // 0) / ($A|length) - (map(select(.grp == 0) | (.y - .a - $eb))|add // 0) / ($B|length)) | map(. * .) | add | sqrt) as $se | {nA:($A|length), nB:($B|length), d:((($ea - $eb)*1000)|round/10), se:(($se*1000)|round/10), z:((($ea - $eb)/$se)*100|round/100)}; def pg: group_by(.gc + (.tok // "")) | map({y:(map(.y)|add/length), a:(map(.a)|add/length), gc:.[0].gc, gd:.[0].gd}); map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES")) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map(select(.a < 0.96)) | . as $U | ($U|map(select(.trp >= 0.18861))) as $A | ($U|map(select(.trp < 0.18861))) as $B | {raw_cut_game:con($A;$B;.gc), raw_cut_slate:con($A;$B;.gd), raw_player_game:con($A|pg;$B|pg;.gc), raw_drop_top5:con($A|map(select((.nm // "") as $n | (["Dejounte Murray","Ayo Dosunmu","Quentin Grimes","Kobe Sanders","Jaden McDaniels"]|index($n)) == null)); $B; .gc), lowppg_only:($A|map(select(.ppg < 8 or .g20 < 5))|{n:length, hit:(map(.y)|add), ask:(map(.a)|add/length*1000|round/10), players:(map(.nm)|unique)}), top5:($A|map(select((.nm // "") as $n | (["Dejounte Murray","Ayo Dosunmu","Quentin Grimes","Kobe Sanders","Jaden McDaniels"]|index($n)) != null))|{n:length, hit:(map(.y)|add), ask:(map(.a)|add/length*1000|round/10), pg:(pg|length)})}' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl
```

Output: raw game −8.6 (SE 3.8, z −2.29); raw slate −8.6 (SE 4.0, z −2.15); raw player-game −4.4 (z −1.23); raw drop top-5 −2.0 (z −0.43); off-spec sub-96c 11 legs, 6 hit, 82.8c; top-5 players 32 legs, 16 hit, 87.7c, 13 player-games.

### Q2 `q2_minutes_strat.json` (as-of minutes class × TRDEP)

Minutes class `mc` (CLA-440 definition, last-10 window strictly before the slate): `unk` if `pn` < 5; `bench` if `psr` < 0.5; `vol` if `pmsd` ≥ 6; `stable` if `pmsd` < 4 and `nsh` = 0; else `mid`.

```
jq -s -c 'def T: (.trp >= 0.18861); def mc: if (.pn // 0) < 5 then "unk" elif .psr < 0.5 then "bench" elif .pmsd >= 6 then "vol" elif .pmsd < 4 and .nsh == 0 then "stable" else "mid" end; def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end)} end; def ex: (map(.y - .a)|add/length); map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES")) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map(select(.a < 0.96)) | map(. + {mc:mc, T:T}) | . as $U | {mix:(group_by(.T)|map({T:.[0].T, n:length, cls:(group_by(.mc)|map({c:.[0].mc, n:length})), pmm:(map(select(.pmm != null)|.pmm)|add/length*10|round/10), pmsd:(map(select(.pmsd != null)|.pmsd)|add/length*100|round/100), nsh:(map(select(.nsh != null)|.nsh)|add/length*100|round/100)})), cross:(group_by(.mc)|map({c:.[0].mc, T:(map(select(.T))|cell), R:(map(select(.T|not))|cell)})), strat_contrast:(group_by(.mc)|map(select((map(select(.T))|length) > 0 and (map(select(.T|not))|length) > 0)) | map({w:((map(select(.T))|length) * (map(select(.T|not))|length) / length), d:((map(select(.T))|ex) - (map(select(.T|not))|ex))}) | {d_mh:(((map(.w * .d)|add)/(map(.w)|add))*1000|round/10)}), crude:((($U|map(select(.T))|ex) - ($U|map(select(.T|not))|ex))*1000|round/10), vol_any:{flag:($U|map(select(.mc == "vol" or .mc == "bench" or (.nsh // 0) >= 2))|cell), rest:($U|map(select((.mc == "vol" or .mc == "bench" or (.nsh // 0) >= 2)|not))|cell)}, realised:($U|map(select(.rmin != null and .pmm != null))|group_by([.T, .y])|map({T:.[0].T, y:.[0].y, n:length, short4:(map(select(.rmin <= .pmm - 4))|length), short8:(map(select(.rmin <= .pmm - 8))|length), rmin:(map(.rmin)|add/length*10|round/10), pmm:(map(.pmm)|add/length*10|round/10), blow15:(map(select((.rmar // 0|fabs) >= 15))|length)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q2_minutes_strat.json
```

### Q3 `q3_s1_miss_player_games.json` (raw-cut sub-96c TRDEP player-games with at least one miss)

```
jq -s -c 'map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES" and .trp >= 0.18861 and .a < 0.96)) | group_by(.gc + (.tok // "")) | map({nm:.[0].nm, gd:.[0].gd, gc:.[0].gc, legs:(map(.tk + .sd)|unique|length), copies:length, miss_u:(group_by(.tk+.sd)|map(select(.[0].y == 0))|length), mks:(map(.mk + (.k|tostring) + ":" + (.y|tostring))|unique), pmm:(.[0].pmm // null|if . then (.*10|round/10) else null end), pmsd:(.[0].pmsd // null|if . then (.*10|round/10) else null end), rmin:.[0].rmin, rmar:.[0].rmar, ppg:(.[0].ppg*10|round/10), trp:(.[0].trp*1000|round/1000)}) | map(select(.miss_u > 0)) | sort_by(0 - .copies)' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q3_s1_miss_player_games.json
```

### Q4 `q4_ticket_cf_null.json` (ticket rescues against the exact random-drop null)

For a ticket with n legs, m misses and k flagged legs, the chance that dropping k legs at random removes every miss is C(n−m, k−m)/C(n, k) when k ≥ m > 0, else 0 (the CLA-473 formula). It is computed with `lgamma`.

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-442_scripts/tk442.jsonl | jq -c -n 'def lc($n; $k): (($n + 1)|lgamma) - (($k + 1)|lgamma) - (($n - $k + 1)|lgamma); def pr($n; $m; $k): if $m == 0 or $k < $m then 0 else (lc($n - $m; $k - $m) - lc($n; $k)) | exp end; reduce inputs as $r ({f:{},t:[]}; if ($r|has("legs")) then .t += [$r] else .f[$r.ticket + "|" + $r.tk + "|" + $r.sd] = {trp:$r.trp, ppg:$r.ppg, g:$r.g20} end) | . as $S | ($S.t | map(. as $t | .legs |= map(. + ($S.f[$t.ticket + "|" + .tk + "|" + .sd] // {})))) as $T | def P: .cls == "PROT_FLOOR_YES" and .a != null; def rule($R): if $R == "C1_lt96_all" then (P and .a < 0.96) elif $R == "C1_lt95_all" then (P and .a < 0.95) elif $R == "C1_lt97_all" then (P and .a < 0.97) elif $R == "R1b_raw" then (P and .a < 0.96 and .trp != null and .trp >= 0.18861) elif $R == "R1b_spec" then (P and .a < 0.96 and .trp != null and .trp >= 0.18861 and .ppg >= 8 and .g >= 5) elif $R == "R1_any_ask_spec" then (P and .trp != null and .trp >= 0.18861 and .ppg >= 8 and .g >= 5) elif $R == "C1_nba_only" then (P and .a < 0.96 and .sport == "nba") elif $R == "C1_non_nba" then (P and .a < 0.96 and .sport != "nba") else false end; ["C1_lt96_all","C1_lt95_all","C1_lt97_all","C1_nba_only","C1_non_nba","R1b_raw","R1b_spec","R1_any_ask_spec"] | map(. as $R | ($T | map(. as $t | ($t.legs|map(select(rule($R)))) as $F | {n:$t.n, m:$t.miss, k:($F|length), fm:($F|map(select(.y == 0))|length), d:$t.d, stake:$t.stake, ticket:$t.ticket})) as $X | ($X|map(select(.k > 0))) as $FL | {rule:$R, flagged:($FL|length), legs:($FL|map(.k)|add), misses_removed:($FL|map(.fm)|add), rescued:($FL|map(select(.m > 0 and .m == .fm))|length), emptied:($FL|map(select(.m > 0 and .m == .fm and .k == .n))|length), null_rescued:(($FL|map(pr(.n; .m; .k))|add)*100|round/100), winners_touched:($FL|map(select(.m == 0))|length), rescued_dates:($FL|map(select(.m > 0 and .m == .fm))|group_by(.d)|map({d:.[0].d, n:length})), rescued_stake:($FL|map(select(.m > 0 and .m == .fm and .k < .n))|map(.stake)|add // 0|.*100|round/100)})' > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q4_ticket_cf_null.json
```

All rules here require a recorded ask (`.a != null`), which avoids the CLA-442 null-ask trap.

### Q5 `q5_walkforward.json` (expanding-window walk-forward with clustered paired tests)

Offsets are learned on all earlier slates, by cell (Protected/plain × spec-TRDEP/rest, with Protected 96c+ as its own cell), shrunk by n/(n+30), added to the ask and clipped to [0.005, 0.995]. The comparator is the Protected/plain series shift.

```
jq -s -c 'def T: (.trp >= 0.18861 and .ppg >= 8 and .g20 >= 5); def br(f): (map((f - .y) * (f - .y))|add/length); def cl($x): [[$x, 0.995]|min, 0.005]|max; map(select(.a != null and .trp != null and .sd == "yes" and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES"))) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map(. + {c:((if .prot then "P" else "S" end) + (if T then "T" else "R" end) + (if .prot and .a >= 0.96 then "9" else "" end))}) | (map(.gd)|unique) as $D | [range(1; $D|length) as $i | $D[$i] as $td | (map(select(.gd < $td))) as $tr | (map(select(.gd == $td))) as $te | ($tr | group_by(.c) | map({key:.[0].c, value:((map(.y - .a)|add)/(length + 30))}) | from_entries) as $off | ($tr | group_by(.prot) | map({key:(.[0].prot|tostring), value:((map(.y - .a)|add)/(length + 30))}) | from_entries) as $poff | $te | map(. + {pc:cl(.a + ($off[.c] // 0)), pp:cl(.a + ($poff[.prot|tostring] // 0)), td:$td})] | flatten | {test_legs:length, slates:(map(.td)|unique|length), brier_ask:(br(.a)*100000|round/100000), brier_series:(br(.pp)*100000|round/100000), brier_trdep_spec:(br(.pc)*100000|round/100000), slate_paired:(group_by(.td) | map(map(((.pc - .y)*(.pc - .y)) - ((.pp - .y)*(.pp - .y)))|add) as $S | {sum:(($S|add)*10000|round/10000), t_clustered:((($S|add)/($S|map(.*.)|add|sqrt))*100|round/100), slates_better:($S|map(select(. < 0))|length), slates:($S|length)}), game_paired:(group_by(.gc) | map(map(((.pc - .y)*(.pc - .y)) - ((.pp - .y)*(.pp - .y)))|add) as $G | {t_clustered:((($G|add)/($G|map(.*.)|add|sqrt))*100|round/100), games:($G|length)}), prot_test:(map(select(.prot))|{n:length, hit:(map(.y)|add/length*1000|round/10), ask:(map(.a)|add/length*1000|round/10), b_ask:(br(.a)*10000|round/10000), b_ser:(br(.pp)*10000|round/10000), b_tr:(br(.pc)*10000|round/10000)}), prot96_test:(map(select(.prot and .a >= 0.96))|{n:length, hit:(map(.y)|add/length*1000|round/10), ask:(map(.a)|add/length*1000|round/10), b_ask:(br(.a)*10000|round/10000)})}' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q5_walkforward.json
```

### Q6 `q6_tagger_edges.json` (edge cases of the CLA-442 miss tagger)

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-424_scripts/legs424c.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-442_scripts/nba442b.jsonl | jq -c -n '[inputs] | (map(select(has("src"))) | reduce .[] as $r ({}; .[$r.tk + "|" + $r.sd] = {min:$r.min, reb:$r.reb, ast:$r.ast})) as $M | map(select((has("src")|not) and .a != null and .trp != null and .ppts != null and .ptp != null and (.mk == "PTS" or .mk == "PRA") and (.cls == "PROT_FLOOR_YES" or .cls == "STD_PROP_YES" or .cls == "PROP_CEILING_NO"))) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)} + ($M[.[0].tk + "|" + .[0].sd] // {})) | map(select(.min != null and .min20 != null)) | map((.trp * .ppg) as $te | . + {te:$te, below_avg:(.ppts < .ppg), trspike_raw:((.ptp - $te) >= 0.5 * (.ppts - .ppg))}) | {yes_n:(map(select(.sd == "yes"))|length), no_n:(map(select(.sd == "no"))|length), no_miss:(map(select(.sd == "no" and .y == 0))|length), no_miss_pts_below_ppg:(map(select(.sd == "no" and .y == 0 and .below_avg))|map({tk, ppts, ppg:(.ppg*10|round/10), k, min, min20, ptp, te:(.te*10|round/10), mk})), no_miss_pra:(map(select(.sd == "no" and .y == 0 and .mk == "PRA"))|length), yes_miss_pra:(map(select(.sd == "yes" and .y == 0 and .mk == "PRA"))|length), no_miss_ppts_vs_k:(map(select(.sd == "no" and .y == 0 and .mk == "PTS"))|map(select(.ppts < .k))|length), yes_miss_ppts_vs_k:(map(select(.sd == "yes" and .y == 0 and .mk == "PTS"))|map(select(.ppts >= .k))|length)}' > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q6_tagger_edges.json
```

### Q6b (printed): search for an unplaced Protected panel

```
jq -s -c '{n:length, keys:(.[0]|keys), dates:(map(.date // .d)|unique), prot:(map(select((.ticker // "")|test("PROT")))|{n:length, placed:(map(select(.placed))|length), graded:(map(select(.result == "hit" or .result == "miss"))|length), unplaced_graded:(map(select((.placed|not) and (.result == "hit" or .result == "miss")))|length)})}' /workspace/master-betting/research/claude_architect/reports/CLA-251_scripts/forward_ledger_2026-12-26.jsonl
```

Output: 144 Protected rows, all placed. A `grep -l -r --include=*.jsonl` over `research/claude_architect/reports/` for a December Protected ticker next to `"placed":false` found no file.

### Q7 `q7_same_player.json` (same-player joint misses among Protected YES, all asks)

```
jq -s -c 'def isT: (.trp >= 0.18861 and .ppg >= 8 and .g20 >= 5); def pairexp: . as $g | [range(0; $g|length) as $i | range($i + 1; $g|length) as $j | ((1 - $g[$i].a) * (1 - $g[$j].a))] | add; map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES")) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length), copies:length}) | map(. + {tt:isT}) | group_by(.tt) | map({tt:.[0].tt, pg:(group_by(.gc + (.tok // "")) | map(select(length >= 2)) | {n_pg:length, legs:(map(length)|add), pairs:(map(length * (length - 1) / 2)|add), both_miss:(map((map(select(.y == 0))|length) as $m | ($m * ($m - 1) / 2))|add), exp_both_miss_indep:(map(pairexp)|add), any_miss_pg:(map(select(any(.[]; .y == 0)))|length), multi_miss_pg:(map(select((map(select(.y == 0))|length) >= 2))|length)}), misses:(map(select(.y == 0))|length), miss_copies:(map(select(.y == 0)|.copies)|add), hit_copies:(map(select(.y == 1)|.copies)|add)})' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q7_same_player.json
```

Trap: a `def T` used as `{T:T}` failed to compile together with `.*100`; renaming the def to `isT` and writing `(...)` around the product fixed it.

### Q8 `q8_spread_market.json` and Q8b (printed) spread coverage

```
jq -s -c 'def isT: (.trp >= 0.18861 and .ppg >= 8 and .g20 >= 5); def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y)|add) as $h | (map(.a)|add) as $sa | (group_by(.gc) | map((map(.y - .a)|add)) | map(. * .) | add) as $v | {n:$n, hit:(($h/$n)*1000|round/10), ask:(($sa/$n)*1000|round/10), pp:((($h-$sa)/$n)*1000|round/10), z:(if $v > 0 then ((($h-$sa)/($v|sqrt))*100|round/100) else null end)} end; map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES" and .a < 0.96)) | group_by(.tk + .sd) | map(.[0] + {a:(map(.a)|add/length)}) | map(. + {tt:isT, wide:(if .sp == null then "na" elif (.sp|fabs) >= 8 then "wide" else "close" end)}) | {by_spread:(group_by(.wide)|map({w:.[0].wide, T:(map(select(.tt))|cell), R:(map(select(.tt|not))|cell)})), by_mk:(group_by(.mk)|map({m:.[0].mk, T:(map(select(.tt))|cell), R:(map(select(.tt|not))|cell)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/q8_spread_market.json
```

```
jq -s -c 'map(select(.a != null and .trp != null and .sd == "yes" and .cls == "PROT_FLOOR_YES" and .a < 0.96)) | group_by(.tk + .sd) | map(.[0]) | group_by(.gd) | map({d:.[0].gd, n:length, sp_null:(map(select(.sp == null))|length)})' /workspace/master-betting/research/claude_architect/reports/CLA-495_scripts/j495.jsonl
```

Output: spread null on 8 of 261 Dec 21 legs, 0 of 26 on Dec 25, and every leg on Dec 22, 23 and 26. The spread split is therefore a slate split.
