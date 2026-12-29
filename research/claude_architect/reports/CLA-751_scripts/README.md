# CLA-751 scripts: programs and outputs

Every number in the CLA-751 report comes from the inline `jq` programs below, each run as one line with absolute paths (`R` = `/workspace/master-betting/research/claude_architect/reports`; type it out in full when pasting). `python3` was not used, so `cla751_unit_lint.py` **has never been executed**. No SQLite database, `-wal`/`-shm` file or parquet file was opened. Every graded row is filtered to dates before 2026-12-27.

## Inputs (reused, not rebuilt)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Tracker legs, NBA 15,312 / NCAAB 14,615 / NHL 2,429, Dec 3–26: first/last quote, cal_p first/last (`c0`/`c1`), model generation stamps (`mg0`/`mg1`), outcome |
| `R/CLA-057_scripts/dataset_a_dedup.jsonl` | 9,751 | Unique settled Kalshi contracts from `data/real_kalshi_combos.jsonl` (Sep 23–Dec 25): ticker, side, ask, outcome, sport |
| `research/loss_autopsy/legs_all.jsonl` | 10,289 (pre-Dec 27) | Placed ticket-legs, 267 tickets, Dec 1–26, with `combo`, ticker, side, ask, `result` |
| `R/CLA-638_scripts/placed_drift.jsonl` | 2,614 | Placed NBA/NHL/NCAAB ticket-legs with fill mid |

## Outputs

| File | What |
|---|---|
| `c1_coupling_by_sport.json` | Settled contracts, ask in [0.80, 0.995): same-game pair classes per sport, joint misses vs expected (ask-implied × k², k = observed/ask-implied misses per sport) |
| `c2_team_split_and_placebo.json` | Player pairs split by same/opposite team and side, plus same-date cross-game placebo |
| `c3_direction_factor_pairs.json` | Unit × direction classes (PP, PG, GG), games, games with a joint miss, top-game share, ratio minus top game |
| `c4_tracker_coupling_jackknife.json` | Tracker universe at mid ≥ 0.85 (tight last quote): unit × direction classes, adjacent-game placebo, leave-one-game-out jackknife SE |
| `d1_drift_float_model_by_sport.json` | Integer drift buckets × screen band × sport; float census; model-move splits for 90c+ risers |
| `d2_nhl_85_90_fallers.json` | Anatomy of the post-hoc NHL 85–90c faller cell |
| `p1_placed_nhl_fallers.json` | The same cell on placed NHL fills |
| `f1_float_grid_sport_agnostic.json` | Every tight quote pair (bid ≥ 0.30, width ≤ 5c, screen mid ≥ 0.85): share of exact-k moves a float test misclassifies |
| `l1_ticket_lint_by_sport.json` | Placed tickets: pair classes, tickets carrying each, de-duplicated pair joint misses |
| `l2_ticket_coupling_factor.json` | Ticket-level second-order coupling factor from the persistent-class R table |
| `w1_datasetA_window_split.json` | Player-pair classes, IS (< Dec 10) vs OOS (Dec 10–25), settled contracts |
| `w2_tracker_window_split.json` | Same on tracker NBA/NHL, IS Dec 3–21 vs OOS Dec 22–26 |
| `multiple_testing_ledger.jsonl` | 280 cells this pass |
| `cla751_unit_lint.py` | Unexecuted port of the ticket lint (`cla751.unit_lint.v1`) |

## Shared definitions

- **Team / unit.** `tm(entity; matchup)` returns the first prefix length in [3, 2, 4] whose entity prefix equals the start or end of the matchup string (game token minus its 7-character date). `c1`–`c3` used order [4, 3, 2]; `c4` onward uses [3, 2, 4] (4-letter first wrongly matched names such as `MIAM…`). Game markets: TOTAL (not TEAMTOTAL) → unit `GAME`; SPREAD/GAME/TEAMTOTAL → team letters with digits stripped.
- **Direction.** `dir = -1` for YES (the leg misses when its unit is low), `+1` for NO (misses when high).
- **Expected joint misses.** Σ q_a q_b. On tracker legs q = 1 − mid. On contracts/ledger legs q = (1 − ask) × k, with k per sport (per kind in c3).
- **Excluded pairs.** The same contract; nested rungs (same series, same entity) are reported separately or dropped.

## c3 (unit × direction, settled contracts)

```
jq -s -c 'def r2: . * 100 | round / 100; def tm($e;$M): ([4,3,2] | map(. as $L | select(($e|length) > $L and (($e[0:$L] == $M[0:$L]) or ($e[0:$L] == $M[(($M|length)-$L):])))) | first) as $L | if $L == null then null else $e[0:$L] end; map(select(.date < "2026-12-27" and .ask != null and .ask >= 0.80 and .ask < 0.995 and (.sport|IN("nba","nhl","nfl","cbb","cfb")))) | map(. as $r | (.t|split("-")) as $p | ($r.series|test("GAME|SPREAD|TOTAL|1H|1Q|STOCK")) as $gm | ($r.series|test("TOTAL")) as $tot | ($r.series|test("TEAM")) as $tt | . + {gt:$p[1], kind:(if $gm then "G" else "P" end), stat:($r.series|sub("PROT";"")), ent:$p[2], m:(1-.y), q:(1-.ask), unit:(if $gm then (if $tot and ($tt|not) then "GAME" else ($p[2]|gsub("[0-9]";"")) end) else tm($p[2]; ($p[1][7:])) end), dir:(if .side == "yes" then -1 else 1 end)}) | group_by(.sport) | map(. as $S | ($S|group_by(.kind)|map({key:.[0].kind, value:((map(.m)|add)/(map(.q)|add))})|from_entries) as $K | ($S | group_by(.gt) | map(. as $L | [range(0;$L|length) as $i | range($i+1;$L|length) as $j | $L[$i] as $a | $L[$j] as $b | select($a.ent != $b.ent and $a.unit != null and $b.unit != null) | select(($a.stat == $b.stat and $a.unit == $b.unit and $a.kind == "G") | not) | (([$a.kind,$b.kind]|sort|join(""))) as $kk | ($a.dir * $b.dir) as $sd | {g:$a.gt, kk:$kk, rel:(if $a.unit == $b.unit then "same_unit" elif $a.unit == "GAME" or $b.unit == "GAME" then "team_x_game" else "opp_teams" end), dd:(if $sd > 0 then "same_dir" else "opp_dir" end), mm:($a.m*$b.m), e:($a.q*$b.q*$K[$a.kind]*$K[$b.kind])}]) | add // []) as $P | {sport:$S[0].sport, K:($K|map_values(r2)), cells:($P | group_by([.kk,.rel,.dd]) | map(. as $C | {kk:.[0].kk, rel:.[0].rel, dd:.[0].dd, pairs:length, games:(map(.g)|unique|length), both:(map(.mm)|add), e_cal:(map(.e)|add|r2), g_with_joint:(map(select(.mm > 0).g)|unique|length), top_game_joint:(group_by(.g)|map(map(.mm)|add)|max)} | . + {ratio:(if .e_cal > 0 then (.both/.e_cal|r2) else null end), ratio_minus_top:(if .e_cal > 0 then ((.both - .top_game_joint)/.e_cal|r2) else null end)}))})' R/CLA-057_scripts/dataset_a_dedup.jsonl > R/CLA-751_scripts/c3_direction_factor_pairs.json
```

`c1` is the same input and filter with classes `P_same_ent_opp_side / P_same_ent_same_stat_rungs / P_same_ent_same_side_xstat / P_diff_ent / G_same_mkt_rungs / G_cross_mkt / PG_player_x_game`, one k per sport, and a Poisson upper tail `def pois($k;$l)`. `c2` restricts to player legs, pairs within a date, and classes `placebo_cross_game_same_date` / `same_game_{same,opp}_team_{same,opp}_side`.

## c4 (tracker, jackknife, placebo)

```
jq -s -c 'def r2: . * 100 | round / 100; def tm($e;$M): ([3,2,4] | map(. as $L | select(($e|length) > $L and (($e[0:$L] == $M[0:$L]) or ($e[0:$L] == $M[(($M|length)-$L):])))) | first) as $L | if $L == null then null else $e[0:$L] end; def jk: (map(.b)|add) as $B | (map(.e)|add) as $E | length as $G | (map(select(($E - .e) > 0) | ($B - .b)/($E - .e))) as $R | if ($R|length) < 2 or $E == 0 then {R:null, se:null, G:$G} else ($R|add/($R|length)) as $Rb | {R:($B/$E|r2), se:((($R|map((. - $Rb)*(. - $Rb))|add) * ($G-1)/$G)|sqrt|r2), G:$G} end; def prs($A;$B;$x): [$A[] as $a | $B[] as $b | select($a.ent != $b.ent) | select(($a.ser == $b.ser and $a.unit == $b.unit and ($a.unit == "GAME" or ($a.ser|test("SPREAD|GAME")))) | not) | {g:(if $x then ($a.gt + "|" + $b.gt) else $a.gt end), rel:(if $x then "placebo_xgame" elif $a.unit == $b.unit then "same_unit" elif $a.unit == "GAME" or $b.unit == "GAME" then "team_x_game" else "opp_teams" end), dd:(if $a.dir * $b.dir > 0 then "same_dir" else "opp_dir" end), mm:($a.m*$b.m), e:($a.q*$b.q)}]; map(select(.d < "2026-12-27" and .t1 < .tip and (.a1-.b1) <= 0.0501 and .b1 >= 0.30 and .a1 <= 0.99 and ((.a1+.b1)/2) >= 0.85)) | map((.l|split(":")[0]|split("-")) as $p | ($p[0]|test("GAME|SPREAD|TOTAL")) as $gm | . + {gt:$p[1], ser:$p[0], ent:$p[2], m:(1-.y), q:(1-((.a1+.b1)/2)), unit:(if $gm then (if ($p[0]|test("TOTAL")) then "GAME" else ($p[2]|gsub("[0-9]";"")) end) else tm($p[2]; ($p[1][7:])) end), dir:(if (.l|endswith(":yes")) then -1 else 1 end)}) | group_by(.s) | map(. as $S | {sport:$S[0].s, legs:($S|length), games:($S|map(.gt)|unique|length), units:($S|map(.unit)|unique|length), cells:([$S | group_by(.d)[] | group_by(.gt) as $G | ([range(0;$G|length) as $k | $G[$k] as $g | [range(0;$g|length) as $i | range($i+1;$g|length) as $j | prs([$g[$i]];[$g[$j]];false)[]][]] + [range(0;($G|length)-1) as $k | prs($G[$k];$G[$k+1];true)[]])[]] | group_by([.rel,.dd]) | map({rel:.[0].rel, dd:.[0].dd, pairs:length, both:(map(.mm)|add), e:(map(.e)|add|r2)} + (group_by(.g) | map({b:(map(.mm)|add), e:(map(.e)|add)}) | jk)))})' R/CLA-645_scripts/e645.jsonl > R/CLA-751_scripts/c4_tracker_coupling_jackknife.json
```

The placebo pairs every leg in game k with every leg in the next game (sorted by game token) on the same date. Jackknife clusters are games (placebo: game pairs).

## d1 (drift × band × sport, float census, model moves)

```
jq -s -c 'def cse(f): (map(f)|add/length) as $mu | (group_by(.g) | map((map(f)|add) - (length*$mu))) as $s | ($s|length) as $G | (if $G > 1 then ((($s|map(.*.)|add) * $G/($G-1)) | sqrt) / (.|length) else null end); def r1: . * 1000 | round / 10; def cell: if length == 0 then {n:0} else {n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length|r1), pm:(map(.m1)|add/length|r1), r:(map(.y-.m1)|add/length|r1), se:((cse(.y-.m1) // 0)|r1)} end; map(select(.d < "2026-12-27" and .t1 < .tip and (.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30 and .a0 <= 0.99) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2)} | select(.m0 >= 0.85) | . + {dh:(((.a1+.b1)*100|round) - ((.a0+.b0)*100|round)), raw:(((.a1+.b1)/2) - ((.a0+.b0)/2))} | . + {bk:(if .dh <= -5 then "a_le_-2.5c" elif .dh == -4 then "b_-2c" elif .dh < 0 then "c_-0.5..-1.5c" elif .dh == 0 then "d_0" elif .dh < 4 then "e_+0.5..+1.5c" elif .dh == 4 then "f_+2c" elif .dh == 5 then "g_+2.5c" else "h_ge_+3c" end), band:(if .m0 >= 0.90 then "90+" else "85-90" end), mmv:(if (.c1 - .c0) >= 0.01 then "model_up" elif (.c0 - .c1) >= 0.01 then "model_down" else "model_flat" end)}) | group_by(.s) | map(. as $S | {sport:$S[0].s, n:length, float_census:{exact_1c:($S|map(select(.dh == 2))|length), exact_1c_fail:($S|map(select(.dh == 2 and (.raw >= 0.01|not)))|length), exact_2c:($S|map(select(.dh == 4))|length), exact_2c_fail:($S|map(select(.dh == 4 and (.raw >= 0.02|not)))|length), exact_3c:($S|map(select(.dh == 6))|length), exact_3c_fail:($S|map(select(.dh == 6 and (.raw >= 0.03|not)))|length), exact_m2c:($S|map(select(.dh == -4))|length), exact_m2c_fail:($S|map(select(.dh == -4 and (.raw <= -0.02|not)))|length)}, drift:[group_by([.band,.bk])[] | {band:.[0].band, bk:.[0].bk} + cell], risers90_by_model:[map(select(.band == "90+" and .dh >= 4)) | group_by(.mmv)[] | {mmv:.[0].mmv} + cell], risers90_newgen:[map(select(.band == "90+" and .dh >= 4)) | group_by(.mg1 != .mg0)[] | {newgen:(.[0].mg1 != .[0].mg0)} + cell], ge25_by_model:[map(select(.band == "90+" and .dh >= 5)) | group_by(.mmv)[] | {mmv:.[0].mmv} + cell]})' R/CLA-645_scripts/e645.jsonl > R/CLA-751_scripts/d1_drift_float_model_by_sport.json
```

`dh` is integer half-cents: `round((a+b)·100) = round(mid·200)`. No coverage (`cov4h`) filter, so the NBA 90c+ ≥ 2.5c cell is the 65-leg S718_1 rule-stage count.

## d2 (NHL 85–90c fallers)

```
jq -s -c '<d1 cse/r1 helpers; cell adds d:(dates) and pm0> map(select(.s == "nhl" and .d < "2026-12-27" and .t1 < .tip and (.a0-.b0) <= 0.0501 and .b0 >= 0.30 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30 and .a0 <= 0.99) | . + {m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), dh:(((.a1+.b1)*100|round) - ((.a0+.b0)*100|round)), sd:(.l|split(":")[1]), rung:(.l|split(":")[0]|split("-")[3])} | select(.m0 >= 0.85 and 0.90 > .m0)) | {fallers_all:(map(select(.dh < 0))|cell), fall_small:(map(select(.dh < 0 and .dh > -4))|cell), by_window:[map(select(.dh < 0)) | group_by(.d <= "2026-12-21")[] | {IS:(.[0].d <= "2026-12-21")} + cell], by_side:[…group_by(.sd)…], by_rung:[…group_by(.rung)…], flat:(map(select(.dh == 0))|cell), risers:(map(select(.dh > 0))|cell), last_mid_band_fallers:[…group_by(.m1 >= 0.85)…]}' R/CLA-645_scripts/e645.jsonl > R/CLA-751_scripts/d2_nhl_85_90_fallers.json
```

## p1 (placed NHL fills)

```
cat R/CLA-645_scripts/e645.jsonl R/CLA-638_scripts/placed_drift.jsonl | jq -n -c 'def r1: . * 1000 | round / 10; reduce inputs as $r ({E:{}, P:[]}; if ($r|has("ticket")) then .P += [$r] elif $r.s == "nhl" then .E[$r.l] = {t0:$r.t0, a0:$r.a0, b0:$r.b0, tip:$r.tip} else . end) | .E as $E | [.P[] | select(.se == "KXNHLPTS") | ($E[.l]) as $e | select($e != null) | ((.ts[0:19]+"Z")|fromdateiso8601) as $tf | select($tf >= $e.t0 and (($e.a0-$e.b0) <= 0.0501) and $e.b0 >= 0.30 and .qc == "TIGHT") | (($e.a0+$e.b0)/2) as $m0 | {l, ticket, y, d, m0:$m0, mp:.mid_place, a, dh:(((.mid_place*200)|round) - (($m0*200)|round)), pre:((($e.tip - $tf)/60) > 0)}] | {placed_nhl_joined:length, pregame:(map(select(.pre))|length), cells:[map(select(.pre and .m0 >= 0.85 and 0.90 > .m0)) | group_by(<fell/flat/rose>)[] | {cls, n, uniq_legs, tickets, hit, mid_fill, ask_fill}], all_band_9095:[same for .m0 >= 0.90]}' > R/CLA-751_scripts/p1_placed_nhl_fallers.json
```

## f1 (float grid, sport-agnostic)

```
jq -n -c '[range(31;100) as $a0 | range(1;6) as $w0 | ($a0 - $w0) as $b0 | select($b0 >= 30) | {a:($a0/100), b:($b0/100)}] as $Q | [$Q[] as $x | $Q[] as $y | (($x.a+$x.b)/2) as $m0 | (($y.a+$y.b)/2) as $m1 | select($m0 >= 0.85 and $x.a <= 0.99) | ((($y.a+$y.b)*100|round) - (($x.a+$x.b)*100|round)) as $dh | select($dh|IN(2,4,5,6,-4)) | {dh:$dh, fail:(if $dh > 0 then (($m1 - $m0) >= ($dh/200) | not) else (($m1 - $m0) <= ($dh/200) | not) end), m0:$m0}] | group_by(.dh) | map({drift_c:(.[0].dh/2), quote_pairs:length, float_fail:(map(select(.fail))|length), fail_pct:((map(select(.fail))|length)/length*1000|round/10), fail_pct_m0_ge90:((map(select(.m0 >= 0.90 and .fail))|length)/(map(select(.m0 >= 0.90))|length)*1000|round/10)})' > R/CLA-751_scripts/f1_float_grid_sport_agnostic.json
```

## l1 (placed-ticket lint, de-duplicated pairs)

```
jq -s -c 'def r2: …; def tm(…) [3,2,4] …; map(select(.slate_date < "2026-12-27" and (.result == "hit" or .result == "miss") and .ask != null and .ask < 0.995 and .ticker != null)) | map((.ticker|split("-")) as $p | ($p[0]|test("GAME|SPREAD|TOTAL|1H|1Q")) as $gm | (($p[0]|test("TOTAL")) and ($p[0]|test("TEAM")|not)) as $tot | . + {gt:$p[1], ser:($p[0]|sub("PROT";"")), ent:(if $gm then ($p[2]|gsub("[0-9]";"")) else $p[2] end), kind:(if $gm then "G" else "P" end), m:(if .result == "miss" then 1 else 0 end), q:(1-.ask), unit:(if $tot then "GAME" elif $gm then ($p[2]|gsub("[0-9]";"")) else tm($p[2]; ($p[1][7:])) end), dir:(if .side == "yes" then -1 else 1 end), lk:(.ticker + ":" + .side)}) | group_by(.sport) | map(. as $S | ($S | unique_by(.lk)) as $U | (($U|map(.m)|add)/($U|map(.q)|add)) as $k | ($S | group_by(.combo) | map(. as $T | [pairs in same game token, classes T_OPP_same_entity / same_entity_rungs / T_ENTITY_same_side_xstat / game_same_mkt_rungs / {same_unit,team_x_game,opp_teams}_{same,opp}_dir, pk = sorted ticker:side pair, mm, e = q_a q_b k²]) | add // []) as $P | {sport, tickets, legs, uniq_legs, k, cells:(group_by(.c) | map({c, ticket_pairs, tickets_with, uniq_pairs, both_u, e_u} + ratio_u))})' research/loss_autopsy/legs_all.jsonl > R/CLA-751_scripts/l1_ticket_lint_by_sport.json
```

`both_u`/`e_u` use each distinct leg pair once (copy-inflation control, CLA-746). The exact text sits in the session transcript; the bracketed parts are written out in full in the l2 program below, which shares them.

## l2 (ticket coupling factor, persistent classes only)

```
jq -s -c 'def tm($e;$M): ([3,2,4] | map(. as $L | select(($e|length) > $L and (($e[0:$L] == $M[0:$L]) or ($e[0:$L] == $M[(($M|length)-$L):])))) | first) as $L | if $L == null then null else $e[0:$L] end; {nba:{T_ENTITY_same_side_xstat:3.0, T_OPP_same_entity:0.5}, nhl:{same_unit_same_dir:1.5}, nfl:{same_unit_opp_dir:0.3}} as $RT | map(select(.slate_date < "2026-12-27" and (.result == "hit" or .result == "miss") and .ask != null and .ask < 0.995 and .ticker != null and (.sport|IN("nba","nhl","nfl")))) | map((.ticker|split("-")) as $p | ($p[0]|test("GAME|SPREAD|TOTAL|1H|1Q")) as $gm | (($p[0]|test("TOTAL")) and ($p[0]|test("TEAM")|not)) as $tot | . + {gt:$p[1], ser:($p[0]|sub("PROT";"")), ent:(if $gm then ($p[2]|gsub("[0-9]";"")) else $p[2] end), kind:(if $gm then "G" else "P" end), q:(1-.ask), unit:(if $tot then "GAME" elif $gm then ($p[2]|gsub("[0-9]";"")) else tm($p[2]; ($p[1][7:])) end), dir:(if .side == "yes" then -1 else 1 end), lk:(.ticker + ":" + .side)}) | group_by(.sport) | map(.[0].sport as $s | ($RT[$s]) as $R | group_by(.combo) | map(. as $T | [range(0;$T|length) as $i | range($i+1;$T|length) as $j | $T[$i] as $a | $T[$j] as $b | select($a.gt == $b.gt and $a.lk != $b.lk and $a.unit != null and $b.unit != null and $a.kind == "P" and $b.kind == "P") | (if $a.ent == $b.ent then (if $a.side != $b.side then "T_OPP_same_entity" elif $a.ser == $b.ser then "rungs" else "T_ENTITY_same_side_xstat" end) else ((if $a.unit == $b.unit then "same_unit" else "opp_teams" end) + (if $a.dir * $b.dir > 0 then "_same_dir" else "_opp_dir" end)) end) as $c | {c:$c, x:((($R[$c] // 1) - 1) * $a.q * $b.q)}] as $X | {n:($T|length), lf:($X|map(.x)|add // 0), neg:($X|map(select(.x < 0))|length), pos:($X|map(select(.x > 0))|length)}) | {sport:$s, tickets:length, legs_median:(map(.n)|sort|.[(length/2|floor)]), factor_median:(map(.lf)|sort|.[(length/2|floor)]|exp|.*1000|round/1000), factor_p10:(map(.lf)|sort|.[(length/10|floor)]|exp|.*1000|round/1000), factor_p90:(map(.lf)|sort|.[(length*9/10|floor)]|exp|.*1000|round/1000), tickets_with_neg_pair:(map(select(.neg > 0))|length), neg_pairs_median_if_any:(map(select(.neg > 0).neg)|sort|if length > 0 then .[(length/2|floor)] else null end), tickets_with_pos_pair:(map(select(.pos > 0))|length), pos_pairs_median_if_any:(map(select(.pos > 0).pos)|sort|if length > 0 then .[(length/2|floor)] else null end)})' research/loss_autopsy/legs_all.jsonl > R/CLA-751_scripts/l2_ticket_coupling_factor.json
```

An earlier l2 run used an in-sample table that also had NBA T_OPP 0.46, NHL 2.0 and NFL opp-teams-same-dir 0.5 (NFL median 0.925, NHL 1.133). The window split showed NFL opp-teams-same-dir does not persist, so that run was replaced. It is counted in the ledger.

## w1 / w2 (window splits)

`w1` is `c3` restricted to player-player pairs, with `w = (date < "2026-12-10" ? IS : OOS)` added to the `group_by`, k per sport × window, and classes `same_ent_opp_side / same_ent_same_side_xstat / {same_team,opp_teams}_{same,opp}_dir` (rungs dropped). `w2` is the `c4` leg filter for NBA and NHL with `w = (d <= "2026-12-21" ? IS : OOS)` and the same four team × direction classes, without jackknife or placebo.
