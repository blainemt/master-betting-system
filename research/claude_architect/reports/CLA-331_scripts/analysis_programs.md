# CLA-331 analysis programs

Built 2026-12-27, 4:09 to about 4:35 PM PT. Every program ran inline as a one-line `jq` program from the repo root (Python and `jq -f` are refused in the worker session). `R = research/claude_architect/reports`; type paths out in full (shell variables are refused).

No SQLite file was opened. Today's receipts were read through pre-bet fields only (see P8).

Shared definitions (paste in front of a program that uses them):

```
def dck(fl; kf): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | if ($n1 == 0 or $n0 == 0) then {n1: $n1, n0: $n0} else ((map(select(fl)) | map(.hit - .ask) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(.hit - .ask) | add) / $n0) as $m0 | (group_by(kf) | map(map(if fl then ((.hit - .ask) - $m1) / $n1 else (0 - ((.hit - .ask) - $m0) / $n0) end) | add)) as $d | ($d | length) as $C | {n1: $n1, n0: $n0, m1: $m1, m0: $m0, diff: ($m1 - $m0), se: (($d | map(. * .) | add) * $C / ($C - 1) | sqrt), C: $C} end;
def cell: if length == 0 then {n: 0} else {n: length, hit: (map(.hit) | add / length), ask: (map(.ask) | add / length)} end;
```

`dck` = flagged minus unflagged mean of `hit - ask`, standard error clustered on `kf` (slate date `.sd`).
Base leg filter ("narrow 90c+ YES"): `.m and .side == "yes" and .ask >= 0.9 and (.ask - .bid) < 0.05 and .p.a.n >= 8`. Flag `FH` = `.p.a.ftr >= 0.15`; `PT` = `.p.a.pft >= 0.17`.

## P0. Join the leg panel to forecast means -> `legsx.jsonl` (report 2.1)

```
cat R/CLA-236_scripts/legs236.jsonl R/CLA-053_scripts/nba_panel_box.jsonl | jq -c -n 'reduce inputs as $r ({L: [], M: {}}; if ($r | has("tk")) then .L += [$r] else .M[$r.ticker + "|" + $r.side] = {mean: $r.mean, sdv: $r.sd, z: $r.z, R20: $r.R20, m20: $r.m20, M20: $r.M20, n20: $r.n20, pm: $r.pm, mmean: $r.mmean, av: $r.av, am: $r.am} end) | . as $S | $S.L[] | . + {x: $S.M[.tk + "|" + .side]}' > R/CLA-331_scripts/legsx.jsonl
```

Check: 13,215 rows, 13,215 with `x`, 10,685 with `m`, 804 narrow 90c+ YES.

## P1. Same-game dependence of the event (report 3.7), input `CLA-236_scripts/stage_b_asof.jsonl`, `jq -s -c`

```
map(select((.tg // 0) == 0 and .a.b10 != null and .a.b10 >= 20 and .a.n >= 5)) | (map(if .ev.f then 1 else 0 end) | add / length) as $m | group_by(.g) | map(. as $G | {g: .[0].g, n: length, k: (map(if .ev.f then 1 else 0 end) | add), ep: (map(.a.pft) | add), vp: (map(.a.pft * (1 - .a.pft)) | add), tm: ([range(0; length) as $i | range($i + 1; length) as $j | select($G[$i].t == $G[$j].t) | (((if $G[$i].ev.f then 1 else 0 end) - $m) * ((if $G[$j].ev.f then 1 else 0 end) - $m))]), op: ([range(0; length) as $i | range($i + 1; length) as $j | select($G[$i].t != $G[$j].t) | (((if $G[$i].ev.f then 1 else 0 end) - $m) * ((if $G[$j].ev.f then 1 else 0 end) - $m))])}) | . as $R | def cl(f): ($R | map(f | add // 0) | add) as $S | ($R | map(f | length) | add) as $N | ($S / $N) as $e | ($R | length) as $C | {n: $N, cov: $e, r: ($e / ($m * (1 - $m))), se_r: ((($R | map(((f | add // 0) - $e * (f | length)) | . * .) | add) * $C / ($C - 1) | sqrt) / $N / ($m * (1 - $m)))}; {m: $m, games: ($R | length), rows: ($R | map(.n) | add), teammates: cl(.tm), opponents: cl(.op), count_mean: ($R | map(.k) | add / length), count_var: (($R | map(.k) | add / length) as $mu | $R | map((.k - $mu) * (.k - $mu)) | add / (length - 1)), resid_var: ($R | map((.k - .ep) * (.k - .ep)) | add / length), pb_var: ($R | map(.vp) | add / length), dist: ($R | map(.k) | group_by(.) | map({k: .[0], games: length}))}
```

Result: m 0.1181; 272 games; 3,251 rows; teammates 8,616 pairs r -0.0077 (se 0.0091); opponents 9,708 pairs r +0.0129 (se 0.0114); count mean 1.412, variance 1.372; residual variance 1.275 against 1.204.

## P2. Minutes against baseline by realised class and by pre-game flag (report 3.2), same input, `jq -s -c`

```
map(select((.tg // 0) == 0 and .a.b10 != null and .a.b10 >= 24 and .st == 1 and .a.sr10 >= 0.7 and .a.n >= 8)) | def q(f): (map(select(f)) | map(.min - .a.b10) | sort) as $d | ($d | length) as $n | {n: $n, mean: ($d | add / $n), p10: $d[($n * 0.1 | floor)], p25: $d[($n * 0.25 | floor)], p50: $d[($n * 0.5 | floor)], le4: (($d | map(select(. <= (0 - 4))) | length) / $n), le6: (($d | map(select(. <= (0 - 6))) | length) / $n), le10: (($d | map(select(. <= (0 - 10))) | length) / $n)}; {all: q(true), none: q((.ev.f or .ev.q3 or .ev.p5) | not), f: q(.ev.f), q1only: q(.ev.q1 and (.ev.h1 | not)), h1: q(.ev.h1), q3: q(.ev.q3), p5: q(.ev.p5), fo: q(.ev.fo), hi17: q(.a.pft >= 0.17), lo17: q(.a.pft < 0.17), fh15: q(.a.ftr >= 0.15), fl15: q(.a.ftr < 0.15), p5hi: q(.a.p5r >= 0.12), p5lo: q(.a.p5r < 0.12)}
```

The `p_short6` constants: 6+ short in games without the catalog event = (0.1103 x 1,596 - 0.1711 x 187) / 1,409 = 0.102; with it 0.171.

## P3. Flag x cushion on real floors (report 3.3, 3.4), input `legsx.jsonl`, `jq -s -c`, needs `dck`

```
map(select(.m and .side == "yes" and .ask >= 0.9 and (.ask - .bid) < 0.05 and .p.a.n >= 8 and .x != null and .x.mean != null)) | map(. + {fh: (.p.a.ftr >= 0.15), pt: (.p.a.pft >= 0.17), cu: (.x.mean / .thr), band: ((.x.mean / .thr) as $c | if $c < 1.5 then "a<1.5" elif $c < 2 then "b1.5-2" elif $c < 3 then "c2-3" else "d3+" end)}) | def cell2: {n: length, hit: (map(.hit) | add / length), ask: (map(.ask) | add / length), mid: (map((.ask + .bid) / 2) | add / length)}; {n: length, by: (group_by([.fh, .band]) | map({fh: .[0].fh, band: .[0].band} + cell2)), bymk: (group_by([.mk, .fh]) | map({mk: .[0].mk, fh: .[0].fh} + cell2)), thin_fh_vs_thin: (map(select(.cu < 2)) | dck(.fh; .sd)), deep_fh_vs_deep: (map(select(.cu >= 2)) | dck(.fh; .sd)), all_fh: dck(.fh; .sd), all_pt: dck(.pt; .sd), thin_pt: (map(select(.cu < 2)) | dck(.pt; .sd)), reb_fh: (map(select(.mk == "player_rebounds")) | dck(.fh; .sd))}
```

## P4. Other price classes and NO ceilings (report 3.3), `legsx.jsonl`, `jq -s -c`, needs `dck`, `cell`

```
map(select(.m and .ask != null and .bid != null and (.ask - .bid) < 0.05 and .p.a.n >= 8)) | {yes_tail: (map(select(.side == "yes" and .ask <= 0.35 and .ask >= 0.03)) | cell + {c: dck(.p.a.ftr >= 0.15; .sd)}), no_ceiling: (map(select(.side == "no" and .ask >= 0.9)) | cell + {c: dck(.p.a.ftr >= 0.15; .sd)}), yes85: (map(select(.side == "yes" and .ask >= 0.85 and .ask < 0.9)) | cell + {c: dck(.p.a.ftr >= 0.15; .sd)}), yes96: (map(select(.side == "yes" and .ask >= 0.96)) | cell + {c: dck(.p.a.ftr >= 0.15; .sd)})}
```

`yes_tail` is empty: the panel holds no narrow YES leg priced at 35c or less.

## P5. Calibration, Brier, halves (report 3.3, 3.5), `legsx.jsonl`, `jq -s -c`, needs `dck`

```
map(select(.m and .side == "yes" and .ask >= 0.9 and (.ask - .bid) < 0.05 and .p.a.n >= 8)) | map(. + {fh: (.p.a.ftr >= 0.15), mid: ((.ask + .bid) / 2), band: (if .ask >= 0.96 then "c96+" elif .ask >= 0.93 then "b93-96" else "a90-93" end)}) | def cell3: {n: length, hit: (map(.hit) | add / length), ask: (map(.ask) | add / length), mid: (map(.mid) | add / length), cp: (map(.cp) | add / length), brier_mid: (map((.hit - .mid) * (.hit - .mid)) | add / length), brier_ask: (map((.hit - .ask) * (.hit - .ask)) | add / length), brier_cp: (map((.hit - .cp) * (.hit - .cp)) | add / length)}; (map(.sd) | unique) as $D | {dates: $D, all: cell3, fh: (map(select(.fh)) | cell3), rest: (map(select(.fh | not)) | cell3), bands: (group_by([.fh, .band]) | map({fh: .[0].fh, band: .[0].band} + cell3)), first_half: (map(select(.sd <= $D[7])) | dck(.fh; .sd)), second_half: (map(select(.sd > $D[7])) | dck(.fh; .sd))}
```

## P6. Walk-forward shift and veto trigger (report 3.5), `legsx.jsonl`, `jq -s -c`

```
def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); map(select(.m and .side == "yes" and .ask >= 0.9 and (.ask - .bid) < 0.05 and .p.a.n >= 8)) | map(. + {fh: (.p.a.ftr >= 0.15), mid: ((.ask + .bid) / 2)}) | . as $A | (map(.sd) | unique) as $D | [range(0; ($D | length)) as $i | ($A | map(select(.sd < $D[$i] and .fh))) as $tr | ($A | map(select(.sd < $D[$i] and (.fh | not)))) as $tn | (if ($tr | length) >= 20 then ((((($tr | map(.hit) | add) + 2) / (($tr | length) + 4)) | lg) - (($tr | map(.mid) | add / length) | lg)) else 0 end) as $sh | (if (($tr | length) >= 20 and ($tn | length) >= 20) then ((($tr | map(.hit - .mid) | add / length) - ($tn | map(.hit - .mid) | add / length)) < (0 - 0.02)) else false end) as $veto | $A[] | select(.sd == $D[$i]) | {sd, fh, hit, mid, sh: $sh, veto: $veto, p: (if .fh then ((.mid | lg) + $sh | sg) else .mid end)}] | {n: length, brier_mid: (map((.hit - .mid) * (.hit - .mid)) | add / length), brier_rule: (map((.hit - .p) * (.hit - .p)) | add / length), flagged: (map(select(.fh)) | {n: length, brier_mid: (map((.hit - .mid) * (.hit - .mid)) | add / length), brier_rule: (map((.hit - .p) * (.hit - .p)) | add / length)}), shifts: (group_by(.sd) | map({sd: .[0].sd, sh: .[0].sh, veto: .[0].veto})), veto_dates: (map(select(.veto)) | map(.sd) | unique)}
```

## P7. Leg co-miss (report 3.7), `legsx.jsonl`, `jq -s -c`

Different players, same game, by number of flagged players in the pair:

```
map(select(.m and .side == "yes" and .ask >= 0.9 and (.ask - .bid) < 0.05 and .p.a.n >= 8)) | map({g, id: .p.id, fh: (.p.a.ftr >= 0.15), e: (.hit - .ask), v: (.ask * (1 - .ask)), sd}) | group_by(.g) | map(. as $G | [range(0; length) as $i | range($i + 1; length) as $j | select($G[$i].id != $G[$j].id) | {k: ([$G[$i].fh, $G[$j].fh] | map(select(.)) | length), p: ($G[$i].e * $G[$j].e), s: (($G[$i].v * $G[$j].v) | sqrt)}]) | . as $R | [0, 1, 2] | map(. as $k | ($R | map(map(select(.k == $k)))) as $Q | ($Q | map(map(.p) | add // 0) | add) as $S | ($Q | map(map(.s) | add // 0) | add) as $V | ($Q | map(length) | add) as $N | ($Q | map(select(length > 0)) | length) as $C | {k: $k, pairs: $N, games: $C, r: ($S / $V), se: ((($Q | map(((map(.p) | add // 0) - ($S / $V) * (map(.s) | add // 0)) | . * .) | add) * $C / ($C - 1) | sqrt) / $V)})
```

Same player, different markets: the same program with the pair filter `select($G[$i].id == $G[$j].id and $G[$i].mk != $G[$j].mk)`, `mk` added to the mapped row, `k: (if $G[$i].fh then 1 else 0 end)` and the outer list `[0, 1]`.

## P8. Realised event cost by cushion and shortfall (report 3.4), `legsx.jsonl`, `jq -s -c`, needs `cell`

```
map(select(.m and .side == "yes" and .ask >= 0.9 and (.ask - .bid) < 0.05 and .p.a.b10 != null and .x != null and .x.mean != null)) | map(. + {cu: (.x.mean / .thr), sh: ((.p.min - .p.a.b10) <= (0 - 6))}) | {n: length, ev_thin: (map(select(.p.ev.f and .cu < 2)) | cell), ev_deep: (map(select(.p.ev.f and .cu >= 2)) | cell), no_thin: (map(select((.p.ev.f | not) and .cu < 2)) | cell), no_deep: (map(select((.p.ev.f | not) and .cu >= 2)) | cell), short6_ev: (map(select(.p.ev.f and .sh)) | cell), short6_noev: (map(select((.p.ev.f | not) and .sh)) | cell), ev_noshort: (map(select(.p.ev.f and (.sh | not))) | cell), noev_noshort: (map(select((.p.ev.f | not) and (.sh | not))) | cell), p5: (map(select(.p.ev.p5)) | cell), fo: (map(select(.p.ev.fo)) | cell)}
```

## P9. Opposing star and backup centre (report 3.8), `CLA-236_scripts/stage_b_asof.jsonl`, `jq -s -c`

```
map(select((.tg // 0) == 0)) | (group_by(.id) | map(sort_by(.dt) | . as $P | [range(0; length) as $i | $P[$i] + {e: ($P[0:$i] | map(.pts) | sort | {n: length, mu: (if length > 0 then (add / length) else null end), p90: (if length >= 10 then .[(length * 0.9 | floor)] else null end)}), er: ($P[0:$i] | map(.reb) | sort | {p90: (if length >= 10 then .[(length * 0.9 | floor)] else null end)})}]) | add) as $A | ($A | group_by([.g, .t]) | map({key: (.[0].g + "|" + .[0].t), value: (map(select(.st == 1 and .pos == "C")) | sort_by(0 - (.a.b10 // 0)) | (.[0] // null) | if . == null then null else {id: .id, fh: (.a.ftr >= 0.15), pt: (.a.pft >= 0.17), n: .a.n, b10: .a.b10, f: .ev.f, q3: .ev.q3} end)}) | from_entries) as $C | def ct(fl; y): (map(select(fl)) | length) as $n1 | (map(select(fl | not)) | length) as $n0 | ((map(select(fl)) | map(y) | add) / $n1) as $m1 | ((map(select(fl | not)) | map(y) | add) / $n0) as $m0 | (group_by(.slate) | map(map(if fl then (y - $m1) / $n1 else (0 - (y - $m0) / $n0) end) | add)) as $d | ($d | length) as $K | {n1: $n1, n0: $n0, m1: $m1, m0: $m0, diff: ($m1 - $m0), se: (($d | map(. * .) | add) * $K / ($K - 1) | sqrt)}; ($A | map(select(.st == 1 and .a.b10 != null and .a.b10 >= 28 and .e.n >= 10)) | map(. + {oc: $C[.g + "|" + .opp]}) | map(select(.oc != null and .oc.n >= 8 and .oc.b10 != null and .oc.b10 >= 20))) as $ST | ($A | map(select(.st == 0 and .pos == "C" and .a.b10 != null and .a.b10 >= 10 and .a.n >= 8)) | map(. + {tc: $C[.g + "|" + .t]}) | map(select(.tc != null and .tc.n >= 8 and .tc.b10 != null and .tc.b10 >= 24))) as $BK | {stars: ($ST | length), star_tail_by_flag: ($ST | ct(.oc.fh; (if .pts >= .e.p90 then 1 else 0 end))), star_tail_by_pft: ($ST | ct(.oc.pt; (if .pts >= .e.p90 then 1 else 0 end))), star_tail_by_event: ($ST | ct(.oc.f; (if .pts >= .e.p90 then 1 else 0 end))), star_pts_by_flag: ($ST | ct(.oc.fh; (.pts - .e.mu))), star_pts_by_event: ($ST | ct(.oc.f; (.pts - .e.mu))), star_pts_by_q3: ($ST | ct(.oc.q3; (.pts - .e.mu))), backups: ($BK | length), bk_min_by_flag: ($BK | ct(.tc.fh; (.min - .a.b10))), bk_min_by_event: ($BK | ct(.tc.f; (.min - .a.b10))), bk_min_by_q3: ($BK | ct(.tc.q3; (.min - .a.b10))), bk_rebtail_by_flag: ($BK | map(select(.er.p90 != null)) | ct(.tc.fh; (if .reb >= .er.p90 then 1 else 0 end))), bk_rebtail_by_event: ($BK | map(select(.er.p90 != null)) | ct(.tc.f; (if .reb >= .er.p90 then 1 else 0 end)))}
```

"Own P90" is the 90th-percentile value of the player's own earlier games (10+ needed); "at or above" it happens in 13 to 17% of games because of ties.

## P10. Dec 26 forward day (report 3.6)

```
cat R/CLA-236_scripts/fwd26_asof.jsonl R/CLA-236_scripts/fwd26_legs.jsonl | jq -c -n 'reduce inputs as $r ({A: {}, L: []}; if ($r | has("tg")) then .A[$r.id] = $r.a else .L += [$r] end) | . as $S | [$S.L[] | select(.m) | . + {a: $S.A[.id]} | select(.a != null and .a.n >= 8)] | map(. + {fh: (.a.ftr >= 0.15), band: (if .ask >= 0.96 then "c96+" elif .ask >= 0.9 then "b90-96" else "a<90" end)}) | def cell4: {n: length, hit: (map(.y) | add / length), ask: (map(.ask) | add / length)}; {n: length, yes: (map(select(.side == "yes")) | group_by([.fh, .band]) | map({fh: .[0].fh, band: .[0].band} + cell4)), yes_prot: (map(select(.side == "yes" and .prot)) | group_by([.fh, .band]) | map({fh: .[0].fh, band: .[0].band} + cell4)), no: (map(select(.side == "no")) | group_by(.fh) | map({fh: .[0].fh} + cell4))}'
```

## P11. Today's receipts, pre-bet fields only (report 5.1 to 5.4)

Extract (the only read of the receipts' values; no fill, payout, balance or settlement field is selected):

```
cat data/real_bets/2026-12-27_*.json | jq -c '{tag, stake, n_legs, target_multiple, protected_picks, legs: [.legs[] | {player, player_key, player_team, ticker, side, side_ask, side_bid, rung, series, sport, protected, game_key, kind, leg_type}]}' > R/CLA-331_scripts/d27_tickets_prebet.jsonl
```

Also run once: key names of one receipt and one leg (`keys`), and the `ticker`, `title`, `yes_sub_title`, `rules_secondary` text of the first Protected leg of `2026-12-27_D27_PROT_A_100X.json` (one NFL, one NBA) for the rule text in report 3.9.

Then stages S0, S1, S2 (the three `.jq` files). Wave summary, `jq -s -c` on `d27_legs_ft.jsonl`:

```
def hi: ((.fl // []) | index("FT_HI")) != null; (group_by(.tag) | map(.[0].stake) | add) as $W | (map(select(.side == "yes")) | unique_by(.tkr)) as $U | {nba_ticket_stake: $W, slots: length, distinct_legs: (unique_by([.tkr, .side]) | length), distinct_yes_legs: ($U | length), distinct_players: (map(.nk) | unique | length), hi_players: (map(select(hi)) | map(.nk) | unique | length), yes_slots: (map(select(.side == "yes")) | length), yes_hi_slots: (map(select(.side == "yes" and hi)) | length), yes_hi_distinct: ($U | map(select(hi)) | length), ask_hi: ($U | map(select(hi)) | map(.ask) | add / length), ask_rest: ($U | map(select(.ns == 1 and (hi | not))) | map(.ask) | add / length), gate: ($U | group_by([hi, (if .ask >= 0.96 then "96+" elif .ask >= 0.9 then "90-95" else "u90" end)]) | map({hi: (.[0] | hi), band: (if .[0].ask >= 0.96 then "96+" elif .[0].ask >= 0.9 then "90-95" else "u90" end), n: length})), status: (unique_by(.nk) | map(.st) | group_by(.) | map({k: .[0], n: length})), top_hi: (map(select(.side == "yes" and hi)) | group_by(.tkr) | map({tkr: .[0].tkr, player: .[0].player, pos: .[0].pos, ask: .[0].ask, bid: .[0].bid, p: .[0].p, ftr: .[0].ftr, pf36: .[0].pf36, pm: .[0].pm, tickets: length, dollars: ((map(.stake) | add) * 100 | round / 100)}) | sort_by(0 - .dollars) | .[0:10])}
```

Stack check (report 5.3), `jq -s -c` on the S1 file: flagged YES players per game on `D27_NBA_YES90_1000X`, with the Poisson-binomial chance of 3+ events:

```
map(select(.ticket_tag == "D27_NBA_YES90_1000X" and .side == "yes" and .foul_class == "FT_HI")) | unique_by(.name_key) | group_by(.game_key) | map({gk: .[0].game_key, n: length, players: map([.player, .p_ft_tonight]), sum_p: (map(.p_ft_tonight) | add), p3plus: (map(.p_ft_tonight) as $p | reduce $p[] as $x ([1]; . as $d | [range(0; ($d | length) + 1) as $k | ((if $k < ($d | length) then $d[$k] * (1 - $x) else 0 end) + (if $k > 0 then $d[$k - 1] * $x else 0 end))]) | (.[3:] | add // 0))}) | sort_by(0 - .n) | .[0:3]
```

## Traps met

- `legs236.jsonl` has no forecast mean; the cushion needs the join in P0.
- A contrast with an empty arm divides null by zero; `dck` and `cell` above guard for it.
- Four of today's tickets hold no YES NBA leg, so any per-ticket sum over YES players is null there; use `// 0`.
- Kalshi receipts spell five players with accents that the ESPN-based feed key lacks (28 slots unmatched until mapped).
- The per-wave list of flagged players in a game is larger than the per-ticket list; compute stacks per ticket.
- NCAAB: `data/cbb/summaries` already holds Dec 27 games; cut on slate before any analysis (`ncaab/README.md`).
