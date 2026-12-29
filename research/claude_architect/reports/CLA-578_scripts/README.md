# CLA-578 scripts and outputs

Written 2026-12-28 from 02:42 AM PT by Claude Architect worker 5. All numbers come from read-only, single-line inline `jq` over extracts saved by earlier briefs. `python3` needed approval in this runner and was not used. No database was opened, no RFQ or order was sent, no production file was edited, and nothing was committed. Every graded row is dated Dec 26, 2026 or earlier. The Dec 28 pool was read for quotes only.

## Files

| File | Content |
|---|---|
| `t2_halves.jsonl` | F1: the CLA-549 T2 pair correlation per sport × half. Arrays are `[rho, date-clustered SE, pairs, dates]` |
| `t2b_team_side.jsonl` | F3: different-player same-game pairs split by teammate/opponent and side pair |
| `t9_wf_double_miss.jsonl` | F2: half-B double misses, realized / independence / half-A ρ |
| `t9b_wf_joint_brier.jsonl` | F2: half-B joint-hit Brier gain of the ρ lift |
| `results.jsonl` | Every other number in the report (schema `cla578.result.v1`) |
| `multiple_testing_ledger.jsonl` | 187 looks; 283 combined with CLA-549 |
| `cla578_cluster_rule_v2.py` | Shadow linter v2 (fixes D1–D8). **Never executed**; run `python3 cla578_cluster_rule_v2.py --selftest` first |

## Inputs (read-only)

- `../CLA-178_scripts/wf_legs.jsonl` (placed legs, walk-forward `p2`, unit `u`; `u == "T"` marks a game-level leg)
- `../CLA-274_scripts/panel_trk26.jsonl` (tracker, Dec 3–26)
- `../CLA-543_scripts/legs_{nba,nfl,nhl,mlb,ncaab,ncaaf}.jsonl` (walk-forward research rungs)
- `../CLA-067_scripts/pg.jsonl` (NBA 2026-27 player boxes)
- `../CLA-542_scripts/shadow_pool_legs_20261228.jsonl`, `../CLA-542_scripts/sport_registry_20261226.jsonl` (quotes and series only)

## Split dates (median test date per sport)

`{"cbb":"2026-12-08","cfb":"2026-11-28","nba":"2026-12-16","nfl":"2026-11-29","nhl":"2026-12-08"}`. Half B is `d >=` the split date.

## Programs (paste inline, one line, single quotes, absolute paths)

**t2_halves:** the CLA-549 appendix program with two changes: after the residual step add `map(. as $x | . + {h: (if $x.d >= $med[$x.sp] then "B" else "A" end)})`; carry `h: $S[0].h` into each date×sport row; and finish with `group_by([.sp,.h])` instead of `group_by(.sp)`. `agg` also returns the date count.

**t2b_team_side** (on wf_legs):
```
jq -s -c '<$med> as $med | [.[] | select(.d >= "2026-11-01" and .a >= 0.85 and .a <= 0.99)] | group_by([.m,.s]) | map(.[0] | . + {r: (.y - .p2)}) | (group_by(.sp)|map({key: .[0].sp, value: (map(.r*.r)|add/length)})|from_entries) as $msr | map(select(.u != "T")) | group_by([.d,.g]) | map(. as $L | [range(0; $L|length) as $i | range($i+1; $L|length) as $j | $L[$i] as $a | $L[$j] as $b | select($a.u != $b.u) | {sp: $a.sp, d: $a.d, h: (if $a.d >= $med[$a.sp] then "B" else "A" end), tm: (if $a.u[0:3] == $b.u[0:3] then "team" else "opp" end), sd: (if $a.s == $b.s then ($a.s + $b.s) else "mixed" end), rr: ($a.r * $b.r)}]) | flatten | group_by([.sp,.tm,.sd]) | map(... rho = sum(rr)/N/msr; date-clustered SE as in CLA-549 agg; rhoA/rhoB on halves ...) | .[]'
```
The stat-pair split restricts to `.sp == "nba"`, `.s == "yes"`, opposite team prefixes, and types each pair by the sorted series stems (`split("-")[0] | sub("KXNBA";"") | sub("PROT";"")`). Trap: the run that produced the report emitted `group_by(.st) + group_by(.pr)` with a label built from the first element. The first ten rows are the stat groups and the last three are the class groups; the labels are only correct for the grouping key.

**t9 / t9b:** enumerate all within-(date, game) pairs of unique legs. Type each pair as `line` (both `u == "T"`), `player_x_line`, `same_player` (same `u`), `opp_3pt_reb_yes` (NBA, both YES, different team prefix, series stems {3PT, REB}), or `other_player`. Then:
- t9: `rhoA` = mean(r_i r_j)/msr over half A. Half B: `dmB_real = Σ(1−y_i)(1−y_j)`, `dmB_indep = Σ q_i q_j`, `dmB_rhoA = Σ (q_i q_j + rhoA √(p_i q_i p_j q_j))`, with `p = p2`.
- t9b: half B only, with fixed ρ_A from t9. `p1 = clip(p_i p_j + ρ_A v, 0.001, 0.999)`. Gain = mean[(yy − pp)² − (yy − p1)²]. SE clustered by date.

**NHL S549-1 within-game slope:** NHL `NO_CEIL` unique legs; `x = 1` if `ind == "I"`, `e = y − a`. Keep `(d, g)` groups that contain both values of x; demean x and e within the group; `b = Σ xd·ed / Σ xd²`; SE = √(Σ_date (Σ xd·(ed − b·xd))²) / Σ xd². The within date × band version groups by `(d, ask band)` with bands 85–89 / 90–94 / 95+.

**Tracker 98c+:** `panel_trk26.jsonl`, `select(.a != null and .a >= 0.975 and .a < 1 and .y != null)`, grouped by `[sp, fam, sd]`. z = Σ(y − m) / √(Σ_game (Σ(y − m))²).

**Research top bands:** `cat ../CLA-543_scripts/legs_*.jsonl | jq -c -n '[inputs | select(.p >= 0.90)] ...'`, banded at 90 / 95 / 97.5, grouped by `[sp, c, band]`, game-clustered z. For NHL `TA` (NO Over k+0.5 goals), group by k.

**v1 classifier replay:** series = `split("-")[0]`; `ls = (series|test("(TOTAL|SPREAD|WINMARGIN|GAME|ML|1H|1Q|F5|TEAMTOTAL)"))`; P iff `(parts|length) >= 3 and (parts[2]|test("^[A-Z]{2,4}[A-Z]+[0-9]+$")) and (ls|not)`. Compare with `u == "T"`.

**Box mechanism** (`pg.jsonl`): players with `min >= 20` and 5+ games, demeaned by player-season mean. Ordered opposite-team pairs within a game: count correlation Σ x_a z_b / √(Σx_a² Σz_b²). Floor events: shooter (average ≥ 1.5 threes) with `tpm >= 1`; rebounder (average ≥ 6) with `reb >= floor(0.6 × average)`. φ with game-clustered SE.

## Golden values (a port must reproduce)

| Quantity | Value |
|---|---|
| Unique test legs NBA / NHL / NFL / NCAAB / NCAAF | 3,426 / 808 / 409 / 456 / 47 |
| NBA other-player pairs, total over team × side cells | 37,361 (equal to CLA-549) |
| NBA other player, half A / B | −0.026 (0.005) / 0.009 (0.006) |
| NCAAB lines, half A / B | 0.214 / 0.205 |
| NBA opp 3PT+REB YES | −0.139 (0.025), 687 pairs |
| t9b NBA line Brier gain ×1e5 | 173 (SE 95) |
| t9b NBA same player | −17 (SE 6) |
| NHL solo within game | +8.4 (5.1), 31 games |
| NBA REB NO 98c+ | 62 of 69, mid 96.9 |
| NHL TA k9 / k10 hit | 92.6 / 95.2 (3,531 games) |
| v1 classifier, player read as line | NBA 75, NFL 9, NHL 1 |
