# CLA-356 scripts and outputs

Worker 6, December 27, 2026 (about 7:53 to 8:40 PM PT). Python was refused in this runner, so every number in the report comes from the inline `jq` programs below. Run them from `/workspace/master-betting`.

## Inputs (all read-only, no SQLite)

| File | Rows | What it is |
|---|---|---|
| `asof_slim.jsonl` (this folder) | 18,607 | Written by an earlier CLA-356 attempt at 6:50 PM PT, which stopped on a model lockout. It is a slim copy of `CLA-306_scripts/replay_asof_v2.jsonl` (the same 18,607 NBA/NHL player-prop legs, priced 30 minutes before each slate's first tip; built from `CLA-298_scripts/asof_legs_l30.jsonl`). Fields: `d` slate date, `sp`, `cl` (`B_STD_YES` standard YES floor, `C_NO_CEIL` NO ceiling), `qs` quote state (`tight`/`wide`/`empty_book`), `st` lint status, `a` ask, `b` bid, `w` width, `p` leg probability (own mid, or ask − 3c on wide/empty books), `g` game, `sub` player key, `lk` ladder key, `y` outcome (null on Dec 27). |
| `../CLA-305_scripts/ticket_legs_rung.jsonl` | 18,202 | Real placed ticket-legs, Sep 23 to Dec 26, with ask, outcome, side, `prot`, `prop`, market ticker. |

The earlier attempt's own outputs (`res_a_placed_cells.jsonl`, `res_b_cells.jsonl`, `res_c_dependence.jsonl`, `replay_tickets.jsonl`) are kept but not used. Their programs were not saved, so their definitions cannot be checked. Every `w6_*` file is recomputed with the programs below.

Results from December 27 onward stay sealed. Every program filters `d < "2026-12-27"` or `ld < "2026-12-27"`.

## Outputs

| File | Program |
|---|---|
| `w6_a_asof_cells.jsonl` | Calibration by class × sport × p band × fold (dev Dec 3–19, test Dec 20–26), with game-clustered SE of hit − p, and Brier scores for the mid and the ask. |
| `w6_b_placed_cells.jsonl` | Placed legs deduplicated by (market, side), with class × ask band × fold. |
| `w6_c_pair_comiss.jsonl` | Within-game pairs of tight 85%+ as-of legs: observed both-miss count against independence, split by relation (same ladder, same player, teammates, opponents). |
| `w6_d_ladder_replay.jsonl` | Ladder replay: policies R0, R1 and R2 × targets 100/250/500/1000x × 19 slates. |
| `w6_d2_capacity_r3.jsonl` | Slate capacity under safest-rung caps, plus policy R3. |
| `w6_e_dabble16_replay.jsonl` | Dabble 16-leg replay, policies D1 to D3. |

## Programs (each is one line, pasted inline)

Calibration cells (A):
```
jq -s -c 'map(select(.y!=null and .d<"2026-12-27" and .p>=0.80)) | map(. + {f:(if .d<="2026-12-19" then "dev" else "test" end), bd:(if .p<0.85 then "80-85" elif .p<0.90 then "85-90" elif .p<0.93 then "90-93" elif .p<0.96 then "93-96" else "96+" end)}) | group_by([.cl,.sp,.bd,.f]) | map(length as $n | {k:([.[0].cl,.[0].sp,.[0].bd,.[0].f]|join("|")), n:$n, games:(map(.g)|unique|length), hit:((map(.y)|add)/$n*10000|round/10000), p:((map(.p)|add)/$n*10000|round/10000), ask:((map(.a)|add)/$n*10000|round/10000), se:((group_by(.g)|map((map(.y-.p)|add) as $s|$s*$s)|add|sqrt)/$n*10000|round/10000), brier_p:((map((.y-.p)*(.y-.p))|add)/$n*10000|round/10000), brier_a:((map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000)}) | .[]' research/claude_architect/reports/CLA-356_scripts/asof_slim.jsonl
```

Placed-leg cells (B): see the report, section 3.2. The class is derived from the series prefix of `m`: NCAAB → `XX_NCAAB`; `prot` with YES → `PROT_YES`; a prop with YES → `STD_YES_PROP`; a prop with NO → `NO_CEIL`; `TOTAL` series with NO/YES → `TOTAL_NO`/`TOTAL_YES`; `SPREAD` series with NO/YES → `SPREAD_NO`/`SPREAD_YES`; `GAME`/`1H` with YES → `ML_YES`. Rows are deduplicated by `[.m,.s]` (first outcome, mean ask), and rows with a null ask are dropped.

Pair co-miss (C):
```
jq -s -c 'map(select(.y!=null and .d<"2026-12-27" and .p>=0.85 and .qs=="tight")) | group_by(.g) | map(. as $L | [range(0;$L|length) as $i | range($i+1;$L|length) as $j | $L[$i] as $x | $L[$j] as $z | {r:(if $x.lk==$z.lk then "ladder" elif $x.sub==$z.sub then "player" elif ($x.sub[0:3])==($z.sub[0:3]) then "team" else "opp" end), c:([$x.cl,$z.cl]|sort|join("+")), o:((1-$x.y)*(1-$z.y)), e:((1-$x.p)*(1-$z.p)), q:((1-$x.p)*(1-$z.p)*(1-(1-$x.p)*(1-$z.p)))}]) | add | group_by([.r,.c]) | map({r:.[0].r, c:.[0].c, pairs:length, both_miss_obs:(map(.o)|add), both_miss_exp:((map(.e)|add)*10|round/10), ratio:(((map(.o)|add)/(map(.e)|add))*100|round/100), z:((((map(.o)|add)-(map(.e)|add))/((map(.q)|add)|sqrt))*100|round/100)}) | .[]' research/claude_architect/reports/CLA-356_scripts/asof_slim.jsonl
```
The `z` treats pairs as independent, which overstates precision because pairs share legs. Read it as a rough guide.

Ladder replay (D) builder:
```
def bld(L; M; pc; gc; key): reduce L[] as $x ({legs:[], lm:0, pl:{}, gm:{}}; if .lm >= (M|log) then . elif (.pl[$x|key]//0)>=pc then . elif (.gm[$x.g]//0)>=gc then . else .legs += [$x] | .lm += (-($x.a|log)) | .pl[$x|key]=((.pl[$x|key]//0)+1) | .gm[$x.g]=((.gm[$x.g]//0)+1) end);
```
- Pool: tight quotes with p ≥ 0.85, graded slates Dec 3–26.
- R0: every tight leg, sorted by p descending, one copy per ticker, no game cap.
- R1/R2 pool: `C_NO_CEIL` with lint not `BLOCK` and p < 0.96, plus `B_STD_YES` with p ≥ 0.96 (the standard twin standing in for a `*PROT` YES floor at 96c+). One leg per player, at most 3 per game. R1 sorts by p descending; R2 sorts by κ = ln(ask)/ln(p) descending, then p.
- R3: the safest rung per player only, ranked by κ.
- CAP_*: the posted multiplier from taking every safest-rung leg, with at most 2 or 3 per game.

Dabble (E): the same pool at p ≥ 0.90, tight quotes, lint not `BLOCK`, one leg per player. D1 takes the top 16 by p with at most 2 per game. D2 does the same but excludes NO ceilings at p ≥ 0.96. D3 allows 1 per game.
