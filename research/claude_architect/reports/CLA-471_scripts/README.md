# CLA-471 scripts: Simulation and Correlation post-mortem

Written December 27, 2026, 11:06 PM to about 11:45 PM PT, by Claude Architect worker 6.

- Every program below ran as one inline `jq` line from the repository root. `python3 -c` needed approval, so no Python ran. `cla471_dependence_shadow.py` is a port that has **not been executed**.
- No SQLite database was opened. The inputs are sibling extracts:
  - `CLA-453_scripts/legs453.jsonl`: 10,953 placed ticket-legs, 277 tickets, Dec 3–26, with placement bid, ask, mid and quote class.
  - `CLA-282_scripts/a_blocks.jsonl`: ticket-game blocks with atom direction and side.
  - `CLA-457_scripts/tk457.jsonl`: ticket fill multiples.
  - `CLA-055_scripts/legs_graded.jsonl`: 704 graded Dabble slip legs, Oct 21 – Dec 11.
- Sealed-holdout check: 0 ticket-legs carry a `26DEC27`–`26DEC31` date token (S1 check), so no Dec 27+ game result was read.
- Paths are shortened below. `R/` means `/workspace/master-betting/research/claude_architect/reports/` and `S/` means `R/CLA-471_scripts/`. Every command actually ran with absolute paths.

## S1: leg table `t471.jsonl` (10,953 rows)

Leg probability `p` is set as follows:
1. Use the placement mid when the quote class is TIGHT, WIDE_5_7C or WIDE_BID_BACKED.
2. Otherwise use the ask.
3. Otherwise use `cal_p`.
4. Otherwise use `p_engine`.
5. Otherwise leave it null.

Results by source: mid 7,780 rows (hit 87.2% at 88.0%); ask 1,701 (77.7% at 81.4%); null 1,472, all on untracked tickets. Those 45 tickets are left out of the probability passes.

`dir` is +1 for YES player legs, −1 for NO ceilings and 0 for game legs. `isP` marks player units.

```
jq -c '(.unit|split("|")[1]) as $u | ($u|test("^(game_total|moneyline|spread|team_total)")|not) as $isP | ((.qc=="TIGHT" or .qc=="WIDE_5_7C" or .qc=="WIDE_BID_BACKED") and .mid != null) as $um | {ticket, d, tag, stake, tk, sd, sport, cls, game, unit, isP:$isP, dir:(if (.cls=="PROT_FLOOR_YES" or .cls=="STD_PROP_YES") then 1 elif .cls=="PROP_CEILING_NO" then -1 else 0 end), y, a, mid, qc, prot:(.tk|split("-")[0]|test("PROT")), plt96:(.prot_below_96 == true), p:(if $um then .mid elif .a != null then .a elif .cp != null then .cp else .p_engine end), psrc:(if $um then "mid" elif .a != null then "ask" elif .cp != null then "cp" else "engine" end), ts}' R/CLA-453_scripts/legs453.jsonl > S/t471.jsonl
```

**Trap (found and fixed in this run).** In the first version, `p` was the raw mid on every row. EMPTY_BOOK and OUT_OF_BAND quotes have fake mids near 0.50; on Dec 8 every tail-total NO "at 0.50" hit. That inflated the ticket variance ratio to 2.87, and 1.46 of it was a "cross-game correlation". With the S1 rule the ratio is 1.03. Never centre on a mid whose bid is missing or below 30c.

## P1: miss-count overdispersion by relation (`p1_overdispersion.json`)

Within each ticket, the sum of residual products over pairs is ((Σr)² − Σr²)/2. It is computed per ticket, per game and per player unit, then differenced to give same-unit, same-game-other and cross-game terms, each divided by Σp(1−p). Date-centred residuals subtract the date's mean residual.

```
jq -s -c 'def pp(f): (map(f)|add) as $R | (map(f*f)|add) as $Q | (($R*$R - $Q)/2); def dec($T; $V): {VR: (1 + (2*(map(.tot)|add) + (map(.q)|add) - $V)/$V), c_unit: (2*(map(.su)|add)/$V), c_same_game_other: (2*(map(.so)|add)/$V), c_cross_game: (2*(map(.sx)|add)/$V)}; group_by(.ticket) | map(select(all(.p != null))) | flatten | map(. + {r: (.y - .p)}) | (group_by(.d) | map({key: .[0].d, value: (map(.r)|add/length)}) | from_entries) as $DM | map(. + {rc: (.r - $DM[.d])}) | group_by(.ticket) | map({d: .[0].d, vm: (map(.p*(1 - .p))|add), q: (map(.r*.r)|add), qc: (map(.rc*.rc)|add), tot: pp(.r), sg: ([group_by(.game)[] | pp(.r)]|add), su: ([group_by(.unit)[] | select(.[0].isP) | pp(.r)]|add // 0), sug: ([group_by(.unit)[] | select(.[0].isP|not) | pp(.r)]|add // 0), totc: pp(.rc), sgc: ([group_by(.game)[] | pp(.rc)]|add), suc: ([group_by(.unit)[] | select(.[0].isP) | pp(.rc)]|add // 0), sugc: ([group_by(.unit)[] | select(.[0].isP|not) | pp(.rc)]|add // 0)}) | map(. + {so: (.sg - .su - .sug), sx: (.tot - .sg), soc: (.sgc - .suc - .sugc), sxc: (.totc - .sgc)}) | (map(.vm)|add) as $V | {tickets: length, raw: dec(.; $V), date_centered: {VR: (1 + (2*(map(.totc)|add) + (map(.qc)|add) - $V)/$V), c_unit: (2*(map(.suc)|add)/$V), c_same_game_other: (2*(map(.soc)|add)/$V), c_cross_game: (2*(map(.sxc)|add)/$V)}, by_date: (group_by(.d) | map((map(.vm)|add) as $v | [.[0].d, length, (2*(map(.su)|add)/$v*100|round/100), (2*(map(.so)|add)/$v*100|round/100), (2*(map(.sx)|add)/$v*100|round/100), (2*(map(.sxc)|add)/$v*100|round/100)]))}' S/t471.jsonl > S/p1_overdispersion.json
```

Golden values: 232 tickets; VR 1.027; same unit +0.083; same game, other unit −0.020; cross-game −0.102.

## B1: same-player blocks with a one-factor Gaussian copula (`blocks471.jsonl`, 433 unique blocks)

- Φ uses the Abramowitz–Stegun 7.1.26 erf approximation. Φ⁻¹ is 46 bisection steps on [−8, 8].
- The factor integral uses 41 nodes, z from −5 to 5 in steps of 0.25, with normal-density weights normalised to sum to 1.
- Each leg's hit probability given z is Φ((Φ⁻¹(p) + dir·√ρ·z)/√(1−ρ)). The grid is ρ = 0, 0.05, …, 0.70, stored as `pa[0..14]`.
- Blocks are deduplicated by their sorted `ticker:side` set; `nt` is the number of tickets that carried the block.

```
jq -n -c 'def Phi($x): (if $x < 0 then -1 else 1 end) as $s | (($x|fabs)/1.4142135623730951) as $z | (1/(1 + 0.3275911*$z)) as $t | (1 - (((((1.061405429*$t - 1.453152027)*$t) + 1.421413741)*$t - 0.284496736)*$t + 0.254829592)*$t*((0 - $z*$z)|exp)) as $e | 0.5*(1 + $s*$e); def pinv($p): reduce range(0;46) as $i ([-8,8]; ((.[0]+.[1])/2) as $m | if Phi($m) < $p then [$m,.[1]] else [.[0],$m] end) | add/2; ([range(0;41)] | map(-5 + 0.25*.)) as $Z | ($Z | map((0 - .*./2)|exp)) as $W0 | ($W0|add) as $WS | ($W0|map(./$WS)) as $W | ([range(0;15)] | map(.*0.05)) as $R | [inputs] | group_by(.ticket) | map(select(all(.p != null))) | map(group_by(.unit)[] | select(.[0].isP and length >= 2)) | map({key: (map(.tk+":"+.sd)|sort|join(",")), d: .[0].d, game: .[0].game, sport: .[0].sport, k: length, y: (if all(.y==1) then 1 else 0 end), nmiss: (map(select(.y==0))|length), mixed: ((map(.dir)|unique|length) > 1), prot: (map(select(.prot))|length), L: map({q: ([([.p, 0.01]|max), 0.995]|min), dir})}) | group_by(.key) | map(.[0] + {nt: length}) | map(. as $b | ($b.L|map(.q)|reduce .[] as $x (1; .*$x)) as $pi | ($b.L|map(. + {c: pinv(.q)})) as $LC | $b + {pi: $pi, pa: ($R | map(. as $rho | if $rho == 0 then $pi else ($rho|sqrt) as $sr | ((1 - $rho)|sqrt) as $sq | [range(0;41) as $j | ($W[$j] * ($LC | map(Phi((.c + .dir*$sr*$Z[$j])/$sq)) | reduce .[] as $x (1; .*$x)))] | add end))} | del(.L)) | .[]' S/t471.jsonl > S/blocks471.jsonl
```

## P2: walk-forward ρ selection and scoring (`p2_copula_walkforward.json`)

For each test date, ρ is chosen by log loss on blocks from earlier dates. A date is tested only when at least 60 training blocks exist. The test dates are Dec 21, 22, 23, 25 and 26.

```
jq -s -c 'def ll($p; $y): (if $y == 1 then ($p|log) else ((1 - $p)|log) end); def best($T): [range(0;15) as $i | {i: $i, L: ($T | map(ll(.pa[$i]; .y)) | add)}] | max_by(.L) | .i; . as $B | (map(.d)|unique) as $D | ([range(0;15) as $i | {rho: ($i*0.05), L: ($B|map(ll(.pa[$i]; .y))|add)}] | max_by(.L)) as $full | [ $D[] as $d | ($B|map(select(.d < $d))) as $T | select(($T|length) >= 60) | best($T) as $i | ($B|map(select(.d == $d)) | map(. + {rho_i: $i, pc: .pa[$i]}))[] ] as $TE | {blocks: length, hit: (map(.y)|add), pi_sum: (map(.pi)|add), full_best: $full, full_pa_sum_at_best: (map(.pa[($full.rho/0.05|round)])|add), test: {n: ($TE|length), dates: ($TE|map(.d)|unique|length), games: ($TE|map(.game)|unique|length), hit: ($TE|map(.y)|add), pi_sum: ($TE|map(.pi)|add), pc_sum: ($TE|map(.pc)|add), rho_used: ($TE|map(.rho_i*0.05)|unique), brier_pi: ($TE|map((.y - .pi)*(.y - .pi))|add/length), brier_pc: ($TE|map((.y - .pc)*(.y - .pc))|add/length), ll_pi: ($TE|map(ll(.pi; .y))|add/length), ll_pc: ($TE|map(ll(.pc; .y))|add/length), dbrier_se: ($TE | map(((.y - .pc)*(.y - .pc)) - ((.y - .pi)*(.y - .pi))) as $x | ($x|add/length) as $m | ($TE|group_by(.game)|map(map(((.y - .pc)*(.y - .pc)) - ((.y - .pi)*(.y - .pi)) - $m)|add)|map(.*.)|add|sqrt)/($TE|length)), lift_buckets: ($TE | map(. + {lb: (if (.pc/.pi) < 1.0 then "a_<1.00" elif (.pc/.pi) < 1.05 then "b_1.00-1.05" elif (.pc/.pi) < 1.10 then "c_1.05-1.10" else "d_1.10+" end)}) | group_by(.lb) | map({lb: .[0].lb, n: length, g: (map(.game)|unique|length), hit: (map(.y)|add/length*1000|round/1000), pi: (map(.pi)|add/length*1000|round/1000), pc: (map(.pc)|add/length*1000|round/1000)})), by_kind: ($TE | group_by([.sport, .mixed]) | map({k: (.[0].sport + "|mixed=" + (.[0].mixed|tostring)), n: length, hit: (map(.y)|add/length*1000|round/1000), pi: (map(.pi)|add/length*1000|round/1000), pc: (map(.pc)|add/length*1000|round/1000)}))}}' S/blocks471.jsonl > S/p2_copula_walkforward.json
```

Golden values:
- Full-sample best ρ is 0.15.
- Test set: 359 blocks, 37 games.
- Brier: 0.19992 at the product of mids against 0.19981 with the copula (Δ −0.00011, game-clustered SE 0.00030).
- Log loss: −0.58758 against −0.58741.

## P3: stacked-leg marginals (`p3_stack_marginals.json`) and the *PROT split

```
jq -n -c '[inputs] | group_by(.ticket) | map(select(all(.p != null))) | map(group_by(.unit)[] | select(.[0].isP) | (map(.dir)|unique|length > 1) as $mx | (length) as $k | map(. + {bk: (if $k == 1 then "solo" elif $mx then "mixed" else "aligned" end)}))| flatten | unique_by(.tk+":"+.sd+":"+.bk) | map(. + {h: (if .d < "2026-12-16" then "H1" else "H2" end)}) | group_by([.bk, .dir]) | map(. as $X | {k: (.[0].bk + "|dir" + (.[0].dir|tostring)), n: length, g: (map(.game)|unique|length), hit: (map(.y)|add/length*1000|round/1000), p: (map(.p)|add/length*1000|round/1000), gap: ((map(.y - .p)|add/length)*1000|round/10), z: ((map(.y - .p)|add/length) as $m | ((group_by(.game)|map(map(.y - .p - $m)|add)|map(.*.)|add|sqrt)/length) as $se | (if $se > 0 then ($m/$se*100|round/100) else null end)), H1: (map(select(.h=="H1")) | [length, ((map(.y - .p)|add // 0)/([length,1]|max)*1000|round/10)]), H2: (map(select(.h=="H2")) | [length, ((map(.y - .p)|add // 0)/([length,1]|max)*1000|round/10)])})' S/t471.jsonl > S/p3_stack_marginals.json
```

This *PROT split was printed only, not saved:

```
jq -n -c '[inputs] | group_by(.ticket) | map(select(all(.p != null))) | map(group_by(.unit)[] | select(.[0].isP and length >= 2) | (map(.dir)|unique|length > 1) as $mx | map(select(.dir == 1) | . + {mx: $mx})) | flatten | unique_by(.tk+":"+.sd+":"+(.mx|tostring)) | group_by([.mx, .prot, .plt96]) | map({k: ("mixed=" + (.[0].mx|tostring) + "|prot=" + (.[0].prot|tostring) + "|lt96=" + (.[0].plt96|tostring)), n: length, g: (map(.game)|unique|length), hit: (map(.y)|add/length*1000|round/1000), p: (map(.p)|add/length*1000|round/1000), gap: ((map(.y - .p)|add/length)*1000|round/10)})' S/t471.jsonl
```

Output:

| Block | *PROT? | Under 96c? | n | Games | Hit | p | Gap |
|---|---|---|---|---|---|---|---|
| Aligned | no | — | 72 | 14 | 0.778 | 0.835 | −5.8 |
| Aligned | yes | no (96c+) | 31 | 12 | 1.000 | 0.957 | +4.3 |
| Aligned | yes | yes | 255 | 25 | 0.804 | 0.862 | −5.8 |
| Mixed | no | — | 20 | 8 | 0.700 | 0.846 | −14.6 |
| Mixed | yes | no (96c+) | 5 | 3 | 1.000 | 0.945 | +5.5 |
| Mixed | yes | yes | 60 | 15 | 0.733 | 0.860 | −12.7 |

## A1: anti-aligned ticket-game blocks (`anti_blocks.jsonl`, 310 rows)

This applies CLA-380 P7a's anti_PM and anti_PT tests to the `a_blocks` atoms:

```
jq -c 'select(.atoms != null) | . as $b | ($b.atoms) as $A | {tk: $b.tk, g: $b.g, anti: (([$A[] as $x | $A[] as $z | select($x.gf=="P" and $z.gf=="M" and ($x.dir*$x.side*$z.dir*$z.side) < 0)] | length > 0) or ([$A[] as $x | $A[] as $z | select($x.gf=="P" and $z.gf=="T" and ($x.dir*$z.dir) < 0)] | length > 0)), antiM: [$A[] as $x | $A[] as $z | select($x.gf=="P" and $z.gf=="M" and ($x.dir*$x.side*$z.dir*$z.side) < 0) | $z.lk] | unique, antiT: [$A[] as $x | $A[] as $z | select($x.gf=="P" and $z.gf=="T" and ($x.dir*$z.dir) < 0) | $z.lk] | unique} | select(.anti)' R/CLA-282_scripts/a_blocks.jsonl > S/anti_blocks.jsonl
```

## P4: two-sided ticket counterfactuals (`p4_ticket_counterfactuals.json`)

- A ticket is **rescued** when it had a miss, the rule drops every missed leg, and at least one leg remains.
- The random-drop control is the exact hypergeometric probability that k random drops cover all m misses: Π_{i<m} (k−i)/(n−i).
- `est_pay` is stake × Π(1/ask of the kept legs) × 0.60. The 0.60 is the median fill-to-fair ratio from CLA-282.
- R5 drops every game-level leg in a flagged anti-aligned ticket-game block. This approximates "drop the game leg first".

```
cat S/anti_blocks.jsonl S/t471.jsonl | jq -n -c 'def hyp($n; $m; $k): if $k < $m or $m == 0 then 0 else reduce range(0; $m) as $i (1; . * ($k - $i) / ($n - $i)) end; def keepbest: (sort_by(0 - (.p // .a // 0.5)) | .[1:]); def drops($r): if $r == "R0_prot_lt96" then map(select(.plt96)) elif $r == "R0b_unprot_yes" then map(select(.cls == "STD_PROP_YES")) elif $r == "R1_one_leg_per_player" then [group_by(.unit)[] | select(.[0].isP and length >= 2) | keepbest[]] elif $r == "R2_mixed_drop_yes" then [group_by(.unit)[] | select(.[0].isP and (map(.dir)|unique|length) > 1) | .[] | select(.dir == 1)] elif $r == "R3_game_cap3" then [group_by(.game)[] | select(length > 3) | sort_by(0 - (.p // .a // 0.5)) | .[3:][]] elif $r == "R4_one_game_leg_per_game" then [group_by(.game)[] | map(select(.isP|not)) | select(length >= 2) | keepbest[]] elif $r == "R5_anti_aligned_game_leg" then map(select(.anti and (.isP|not))) elif $r == "R6_R0_plus_R0b" then map(select(.plt96 or .cls == "STD_PROP_YES")) elif $r == "R7_R6_plus_R1" then (map(select(.plt96 or .cls == "STD_PROP_YES")) as $a | (map(select((.plt96 or .cls == "STD_PROP_YES")|not)) | [group_by(.unit)[] | select(.[0].isP and length >= 2) | keepbest[]]) as $b | $a + $b) else [] end; reduce inputs as $r ({A: {}, L: []}; if ($r|has("anti")) then .A[$r.tk + "|" + $r.g] = true else .L += [$r] end) | .A as $A | .L | map(. + {anti: ($A[.ticket + "|" + .game] // false), id: (.tk + ":" + .sd)}) | group_by(.ticket) as $T | ["R0_prot_lt96", "R0b_unprot_yes", "R1_one_leg_per_player", "R2_mixed_drop_yes", "R3_game_cap3", "R4_one_game_leg_per_game", "R5_anti_aligned_game_leg", "R6_R0_plus_R0b", "R7_R6_plus_R1"] | map(. as $r | [$T[] | . as $L | (drops($r) | map(.id) | unique) as $D | ($L | map(select(.id as $i | $D | index([$i]) | not))) as $K | ($L | map(select(.id as $i | $D | index([$i])))) as $X | ($L|map(select(.y == 0))|length) as $m | ($X|map(select(.y == 0))|length) as $xm | {t: $L[0].ticket, d: $L[0].d, stake: $L[0].stake, n: ($L|length), m: $m, k: ($X|length), xm: $xm, xh: (($X|length) - $xm), xp: ($X|map(.p // empty)|add // 0), xpn: ($X|map(.p // empty)|length), rescued: ($m > 0 and $xm == $m and ($K|length) > 0), to1: ($m > 1 and ($m - $xm) <= 1), clean_hurt: ($m == 0 and ($X|length) > 0), rmult: ($K | map(1/(.a // .p // 0.9)) | reduce .[] as $x (1; .*$x)), ctl: hyp(($L|length); $m; ($X|length))}] | {rule: $r, tickets_touched: (map(select(.k > 0))|length), legs_dropped: (map(.k)|add), dropped_hit: (map(.xh)|add), dropped_miss: (map(.xm)|add), dropped_hit_rate: ((map(.xh)|add) / ([(map(.k)|add), 1]|max) * 1000|round/1000), dropped_mean_p: ((map(.xp)|add) / ([(map(.xpn)|add), 1]|max) * 1000|round/1000), rescued: (map(select(.rescued))|length), random_ctl: (map(.ctl)|add*100|round/100), to_le1: (map(select(.to1))|length), clean_hurt: (map(select(.clean_hurt))|length), rescued_list: (map(select(.rescued)) | map({t, d, n, k, m, mult: (.rmult*10|round/10), stake: (.stake*100|round/100), est_pay: (.stake * .rmult * 0.6 * 100 | round/100)}))})' > S/p4_ticket_counterfactuals.json
```

## P5: stack cost left after the current rules (`p5_residual_stack_cost.json`)

This pass drops *PROT YES under 96c and unprotected YES first, then ranks the legs inside each player unit by p.

```
jq -n -c 'def st: (length) as $n | if $n == 0 then {n:0} else (map(.y - .p)|add/$n) as $m | ((group_by(.game)|map(map(.y - .p - $m)|add)|map(.*.)|add|sqrt)/$n) as $se | {n: $n, g: (map(.game)|unique|length), hit: (map(.y)|add/$n*1000|round/1000), p: (map(.p)|add/$n*1000|round/1000), gap_pp: ($m*1000|round/10), z: (if $se > 0 then ($m/$se*100|round/100) else null end), brier_gain_if_dropped_vs_p: null} end; [inputs] | map(select(.p != null and (.plt96|not) and .cls != "STD_PROP_YES")) | group_by(.ticket) | map(group_by(.unit)[] | select(.[0].isP) | (length) as $k | (map(.dir)|unique|length > 1) as $mx | sort_by(0 - .p) | to_entries | map(.value + {rk: .key, k: $k, mx: $mx})) | flatten | unique_by(.tk + ":" + .sd + ":" + (.rk|tostring) + (.k > 1|tostring)) | {solo: (map(select(.k == 1)) | unique_by(.tk+.sd) | st), stack_best: (map(select(.k > 1 and .rk == 0)) | unique_by(.tk+.sd) | st), stack_rest: (map(select(.k > 1 and .rk > 0)) | unique_by(.tk+.sd) | st), stack_rest_by_dir: (map(select(.k > 1 and .rk > 0)) | unique_by(.tk+.sd) | group_by(.dir) | map({dir: .[0].dir} + st)), stack_rest_by_sport: (map(select(.k > 1 and .rk > 0)) | unique_by(.tk+.sd) | group_by(.sport) | map({s: .[0].sport} + st)), stack_rest_mixed: (map(select(.k > 1 and .rk > 0)) | unique_by(.tk+.sd) | group_by(.mx) | map({mixed: .[0].mx} + st)), stack_rest_late: (map(select(.k > 1 and .rk > 0 and .d >= "2026-12-20")) | unique_by(.tk+.sd) | st)}' S/t471.jsonl > S/p5_residual_stack_cost.json
```

## P6: ticket joint calibration (`p6_ticket_joint_calibration.json`)

P6 computes the Poisson-binomial miss pmf at mid; the copula version uses ρ = 0.15 on stacked units.

**Trap:** the first run passed `1 − p` to the pmf helper, which returns hit counts rather than miss counts. The helper must be fed `p`.

```
cat S/blocks471.jsonl S/t471.jsonl | jq -n -c 'def pmf: reduce .[] as $p ([1]; . as $f | [range(0; ($f|length)+1)] | map(. as $k | (($f[$k] // 0) * $p) + (if $k > 0 then ($f[$k-1] * (1 - $p)) else 0 end))); reduce inputs as $r ({B: {}, L: []}; if ($r|has("pa")) then .B[$r.key] = $r.pa else .L += [$r] end) | .B as $B | .L | group_by(.ticket) | map(select(all(.p != null))) | map(. as $L | ([group_by(.unit)[] | select(.[0].isP and length >= 2) | (map(.tk+":"+.sd)|sort|join(",")) as $k | {pi: (map(.p)|reduce .[] as $x (1; .*$x)), pc: ($B[$k][3] // null)}]) as $S | (map(.p)|reduce .[] as $x (1; .*$x)) as $pi | {t: .[0].ticket, d: .[0].d, n: length, m: (map(select(.y==0))|length), pi: $pi, pcop: ($S | reduce .[] as $s ($pi; if $s.pc != null then . * $s.pc / $s.pi else . end)), pmf: (map(.p)|pmf), stake: .[0].stake}) | {tickets: length, clean: (map(select(.m == 0))|length), E_clean_indep: (map(.pi)|add*100|round/100), E_clean_copula015: (map(.pcop)|add*100|round/100), le1: (map(select(.m <= 1))|length), E_le1: (map(.pmf[0:2]|add)|add*100|round/100), le2: (map(select(.m <= 2))|length), E_le2: (map(.pmf[0:3]|add)|add*100|round/100), le3: (map(select(.m <= 3))|length), E_le3: (map(.pmf[0:4]|add)|add*100|round/100), by_pclean: (map(. + {b: (if .pi >= 0.1 then "a_10%+" elif .pi >= 0.01 then "b_1-10%" elif .pi >= 0.001 then "c_0.1-1%" else "d_<0.1%" end)}) | group_by(.b) | map({b: .[0].b, n: length, clean: (map(select(.m == 0))|length), E_indep: (map(.pi)|add*100|round/100), E_cop: (map(.pcop)|add*100|round/100), le1: (map(select(.m <= 1))|length), E_le1: (map(.pmf[0:2]|add)|add*100|round/100), legs_mean: (map(.n)|add/length|round)})), brier_clean_indep: (map((((if .m == 0 then 1 else 0 end)) - .pi) as $e | $e*$e)|add/length), brier_clean_cop: (map((((if .m == 0 then 1 else 0 end)) - .pcop) as $e | $e*$e)|add/length)}' > S/p6_ticket_joint_calibration.json
```

## P7: Dabble slip overdispersion (`p7_dabble_overdispersion.json`) and per-date excess

```
jq -s -c 'def pp(f): (map(f)|add) as $R | (map(f*f)|add) as $Q | (($R*$R - $Q)/2); def pmf: reduce .[] as $p ([1]; . as $f | [range(0; ($f|length)+1)] | map(. as $k | (($f[$k] // 0) * $p) + (if $k > 0 then ($f[$k-1] * (1 - $p)) else 0 end))); def dec: (map(.vm)|add) as $V | {slips: length, legs: (map(.n)|add), miss: (map(.m)|add), em: (map(.em)|add*10|round/10), VR: ((1 + (2*(map(.tot)|add) + (map(.q)|add) - $V)/$V)*100|round/100), VRc: ((1 + (2*(map(.totc)|add) + (map(.qc)|add) - $V)/$V)*100|round/100), c_same_team: (2*(map(.st)|add)/$V*100|round/100), c_opp_team: (2*(map(.so)|add)/$V*100|round/100), c_diff_event: (2*(map(.sx)|add)/$V*100|round/100), c_diff_event_centered: (2*(map(.sxc)|add)/$V*100|round/100), all_hit: (map(select(.m == 0))|length), E_all_hit: (map(.pm0)|add*100|round/100), le1: (map(select(.m <= 1))|length), E_le1: (map(.pmf[0:2]|add)|add*100|round/100), le2: (map(select(.m <= 2))|length), E_le2: (map(.pmf[0:3]|add)|add*100|round/100)}; map(select(.pm != null and .pm > 0.03 and .pm < 0.995)) | map(. + {r: (.hit - .pm)}) | (group_by(.date) | map({key: .[0].date, value: (unique_by(.key) | map(.r)|add/length)}) | from_entries) as $DM | map(. + {rc: (.r - $DM[.date])}) | group_by(.slip_id) | map(select(length >= 12)) | map({s: .[0].slip_id, d: .[0].date, n: length, m: (map(select(.hit == 0))|length), em: (map(1 - .pm)|add), vm: (map(.pm*(1 - .pm))|add), q: (map(.r*.r)|add), qc: (map(.rc*.rc)|add), tot: pp(.r), totc: pp(.rc), sev: ([group_by(.event_id)[] | pp(.r)]|add), st: ([group_by(.event_id + "|" + .team)[] | pp(.r)]|add), sevc: ([group_by(.event_id)[] | pp(.rc)]|add), pm0: (map(.pm)|reduce .[] as $x (1; .*$x)), pmf: (map(.pm)|pmf)}) | map(. + {so: (.sev - .st), sx: (.tot - .sev), sxc: (.totc - .sevc)}) | {all12: dec, n16: (map(select(.n == 16))|dec)}' R/CLA-055_scripts/legs_graded.jsonl > S/p7_dabble_overdispersion.json

jq -s -c 'map(select(.pm != null and .pm > 0.03 and .pm < 0.995)) | group_by(.slip_id) | map(select(length >= 12)) | map({d: .[0].date, n: length, m: (map(select(.hit == 0))|length), em: (map(1 - .pm)|add)}) | group_by(.d) | map({d: .[0].d, slips: length, miss: (map(.m)|add), em: (map(.em)|add*10|round/10), excess_per_slip: (((map(.m)|add) - (map(.em)|add))/length*10|round/10)}) | {dates: length, rows: map([.d, .slips, .miss, .em, .excess_per_slip]), between_date_var_share: (. as $D | (map(.excess_per_slip)|add/length) as $mu | (map((.excess_per_slip - $mu)*(.excess_per_slip - $mu))|add/length*100|round/100))}' R/CLA-055_scripts/legs_graded.jsonl
```

The field named `between_date_var_share` is actually the variance of per-slip excess across dates (6.19 misses²). It is not a share.

## P8: fill efficiency against same-player duplication (`p8_fill_eff_dup.json`)

P8 is a two-regressor OLS by normal equations. The second variant adds `and (.tag|startswith("D26LATE")|not)` to the select.

```
jq -s -c 'map(select(.fm != null and .fm > 0 and .np == .n)) | map({le: ((.fm|log) + .lpa), lf: (0 - .lpa), xs: ((.legs|map(select(.f|index(["PLAYER_DUP"])))|length)/.n)}) | (length) as $N | (map(.lf)|add/$N) as $ml | (map(.xs)|add/$N) as $mx | (map(.le)|add/$N) as $me | map({e: (.le - $me), l: (.lf - $ml), x: (.xs - $mx)}) | (map(.l*.l)|add) as $Sll | (map(.x*.x)|add) as $Sxx | (map(.l*.x)|add) as $Slx | (map(.l*.e)|add) as $Sle | (map(.x*.e)|add) as $Sxe | ($Sll*$Sxx - $Slx*$Slx) as $D | (($Sxx*$Sle - $Slx*$Sxe)/$D) as $bl | (($Sll*$Sxe - $Slx*$Sle)/$D) as $bx | (map((.e - $bl*.l - $bx*.x)*(.e - $bl*.l - $bx*.x))|add/($N - 3)) as $s2 | {N: $N, b_logfair: ($bl*1000|round/1000), se_logfair: (($s2*$Sxx/$D)|sqrt*1000|round/1000), b_dupshare: ($bx*1000|round/1000), se_dupshare: (($s2*$Sll/$D)|sqrt*1000|round/1000)}' R/CLA-457_scripts/tk457.jsonl
```

## Files

- `t471.jsonl`
- `tk471.jsonl`: stale. It was built from the first, raw-mid `p`; do not use it.
- `blocks471.jsonl`
- `anti_blocks.jsonl`
- `p1_*.json` to `p8_*.json`
- `multiple_testing_ledger.jsonl`
- `cla471_dependence_shadow.py`: unexecuted port of the S1, B1 and lint stages.
