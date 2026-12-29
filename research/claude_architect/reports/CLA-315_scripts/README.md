> **Holdout guard (read before re-running).** The real-leg programs `b1_graded_rows_extract.jq` and `b2_graded_leg_panel.jq` have no date filter. On 2026-12-27 they returned no leg dated after 26DEC26 only because no Dec 27 outcome was final yet. Results for games from 2026-12-27 onward are sealed. Before any re-run, keep only legs whose game date is on or before 2026-12-26. The ticker date token is YYMONDD, so convert it to a date first; comparing the token strings does not sort by time. The pool and slate inputs of `r0` to `r3` hold quotes and pre-game tags only, no outcomes, so they are safe under the lock.

# CLA-315 scripts: NFL-04 leg-selection rules (time to throw vs opponent pressure)

Written 2026-12-27 (PT). Research and shadow only. Report: `../cla-315_leg_selection_rules_time_to_throw_vs_opponent_pressure.md`.

Nothing here opens a database, calls a trading API or edits production code. Every shadow row carries `promoted: false` and `decision_used: false`. Results for games from 2026-12-27 onward were not opened; the Dec 27 pool file holds pre-kickoff quotes only.

## What ran and what did not

| Piece | State |
|---|---|
| jq analysis programs `a1` to `a7`, `b1` to `b6` | **Executed** inline in this session |
| jq rule stages `r0`, `r1`, `r2`, `r3` | **Executed** inline. `r1` was first run with a wider receiver cap and patched; the saved `r1_leg_rules.jq` folds the patch in and was re-run: 151 of 151 rows equal the saved shadow file (compared as `tojson` strings) |
| `*.jq` files | Copies of the inline program bodies, one line each. `jq -f` is refused in the parallel runner, so the files themselves were not run |
| `leg_rules_nfl04.py`, `test_leg_rules_nfl04.py` | **Not executed** (every `python3` call was refused). Desk-checked against the jq. First job: run the tests |

## Files

| File | Rows | What it is |
|---|---:|---|
| `a1_floors_extract.jq` → `floors90.jsonl` | 8,283 | 90%+ YES floors from CLA-130 `legs_qb.jsonl` (4,382 quarterback) and `legs_rc.jsonl` (3,901 receiver), with player id |
| `a1b_sack_under_extract.jq` → `su.jsonl` | 27,939 | Defender under-0.5-sacks legs from CLA-130 `legs_df2.jsonl` |
| `a2_team_game_pairs.jq` → `tgp.jsonl` | 1,617 | One row per offence per game, 2023 to 2026: sums needed for pair statistics, one leg per player (lowest probability still at 90%+) |
| `a3_pair_estimates.jq` → `pair_floor.json` | 1 | Residual pair correlation: same offence, quarterback with receiver, receiver with receiver, opposing offences, other games; by tag; all-hit rates |
| `a4_sack_under_pairs.jq` → `pair_su.json` | 1 | Same-defence pair correlation among sack-under legs by tag, at 90%+ and 85%+ (seasons 2022 to 2026) |
| `a5_cross_family_pairs.jq` → `pair_cross.json` | 1 | Offence floors against the opposing defence's sack-under legs |
| `a6_qb_status_receiver_floors.jq` → `nohist_rc.json` | 1 | Receiver floors by quarterback-window status and by starter change (inputs `CLA-130_scripts/tf.jsonl`, `CLA-118_scripts/j.jsonl`) |
| `a7_sack_under_cells.jq` | printed | Sack-under hit rates by tag and position group at 95%+, 90%+, 85 to 90% |
| `b1_graded_rows_extract.jq` → `nfl_graded_rows.jsonl` | 1,970 | Graded Kalshi NFL passing and receiving ticket-leg rows from `data/real_kalshi_combos.jsonl` (`leg_grades` rows) |
| `b1b_placements_extract.jq` → `placements.jsonl` | 1,069 | Ticket tag and placement stamp from the non-graded rows of the same file |
| `b2_graded_leg_panel.jq` → `nfl_graded_legs.jsonl` | 688 | Unique graded legs (ticker + side), Oct 4 to Dec 26, 91 games, joined to the CLA-220 shadow row; ask, timing label |
| `b3_real_leg_tests.jq` → `real_leg_tests.json` | 1 | Ask-band calibration and tag contrasts on the real legs, game-clustered |
| `b4_real_leg_pairs.jq` | printed | Same-offence pair counts on real YES legs against their asks |
| `b5_prot_shortfall.jq` | printed | Game-clustered shortfall of `*PROT` YES legs against the ask |
| `b6_placed_ticket_stack_audit.jq` | printed | Same-offence stacking on 33 placed tickets (input `research/loss_autopsy/legs_all.jsonl`) |
| `r0_pool_nfl_extract.jq` → `pool0805_nfl_player.jsonl` | 151 | NFL player legs of `data/prewarm_pool/pool_20261227T0805.json` (8:05 AM PT, all pre-game) |
| `r1_leg_rules.jq` → `shadow_legs_2026-12-27_pool0805.jsonl` | 151 | Leg-level rule row, schema `cla315.nfl04.rules.v1` |
| `r2_ticket_picker_and_ladder.jq` → `worked_examples_2026-12-27.json` | 1 | Naive top-8, rule-built 8 and 12, four-ticket ladder allocation |
| `r3_ticket_validator.jq` → `tests/validator_expected.json` | 1 | K4 violations per ticket, plus a K5 check of the ladder |
| `leg_rules_nfl04.py` | | Python port (standard library): `load_slate_rows`, `leg_rules`, `pick_ticket`, `naive_ticket`, `deal_ladder`, `check_ticket`, `check_ladder`, `dabble_sack_under_verdict`, `check_dabble_slip` |
| `test_leg_rules_nfl04.py` | | unittest: parity with the three jq outputs, hand cases for K4, K5 and D1 to D5 |

## Run it

Where `jq -f` is allowed, from the repo root, with `D=research/claude_architect/reports/CLA-315_scripts`, `C130=research/claude_architect/reports/CLA-130_scripts`, `C220=research/claude_architect/reports/CLA-220_scripts`:

```
jq -c -f D/a1_floors_extract.jq C130/legs_qb.jsonl C130/legs_rc.jsonl > D/floors90.jsonl
jq -c -f D/a1b_sack_under_extract.jq C130/legs_df2.jsonl > D/su.jsonl
jq -s -c -f D/a2_team_game_pairs.jq D/floors90.jsonl > D/tgp.jsonl
jq -s -c -f D/a3_pair_estimates.jq D/tgp.jsonl > D/pair_floor.json
jq -s -c -f D/a4_sack_under_pairs.jq D/su.jsonl > D/pair_su.json
jq -s -c -f D/a5_cross_family_pairs.jq D/floors90.jsonl D/su.jsonl > D/pair_cross.json
jq -s -c -f D/a6_qb_status_receiver_floors.jq C130/tf.jsonl research/claude_architect/reports/CLA-118_scripts/j.jsonl > D/nohist_rc.json
jq -s -c -f D/a7_sack_under_cells.jq D/su.jsonl

grep "leg_grades" data/real_kalshi_combos.jsonl | jq -c -f D/b1_graded_rows_extract.jq > D/nfl_graded_rows.jsonl
grep -v "leg_grades" data/real_kalshi_combos.jsonl | jq -c -f D/b1b_placements_extract.jq > D/placements.jsonl
cat C220/shadow_offence_2026.jsonl D/placements.jsonl D/nfl_graded_rows.jsonl | jq -s -c -f D/b2_graded_leg_panel.jq > D/nfl_graded_legs.jsonl
jq -s -c -f D/b3_real_leg_tests.jq D/nfl_graded_legs.jsonl > D/real_leg_tests.json
jq -s -c -f D/b4_real_leg_pairs.jq D/nfl_graded_legs.jsonl
jq -s -c -f D/b5_prot_shortfall.jq D/nfl_graded_legs.jsonl
cat C220/shadow_offence_2026.jsonl research/loss_autopsy/legs_all.jsonl | jq -s -c -f D/b6_placed_ticket_stack_audit.jq

jq -c -f D/r0_pool_nfl_extract.jq data/prewarm_pool/pool_20261227T0805.json > D/pool0805_nfl_player.jsonl
cat C220/shadow_slate_2026w16.jsonl D/pool0805_nfl_player.jsonl | jq -s -c -f D/r1_leg_rules.jq > D/shadow_legs_2026-12-27_pool0805.jsonl
jq -s -c -f D/r2_ticket_picker_and_ladder.jq D/shadow_legs_2026-12-27_pool0805.jsonl > D/worked_examples_2026-12-27.json
jq -s -c -f D/r3_ticket_validator.jq <one ticket's shadow rows>

python3 -m unittest research/claude_architect/reports/CLA-315_scripts/test_leg_rules_nfl04.py
python3 D/leg_rules_nfl04.py --slate C220/shadow_slate_2026w16.jsonl --pool-legs D/pool0805_nfl_player.jsonl --out /tmp/shadow.jsonl
```

In the parallel runner each body was pasted inline in single quotes instead of `-f`. `tests/validator_expected.json` came from a wrapper that rebuilt each ticket from `worked_examples_2026-12-27.json` (those ticker strings lack the leading `KXNFL`) and applied `chk` from `r3`; it also holds a K5 check of the ladder.

## Rule set encoded (shadow; nothing is promoted)

| Rule | Definition |
|---|---|
| Family | Series containing `PASS` → `qb_floor`; `REC` → `rc_floor`; `RSH` → `rush_floor`; else `td` |
| QB group | `game_id:offence` from the CLA-220 row joined on `kalshi_teams = game_key[7:]` and the ticker's player segment starting with the Kalshi team code (`JAX`→`JAC`, `LA`→`LAR`; longest code wins) |
| K1 | Row usable = row exists and `status == "OK"`. Not usable is never a veto (`NO_TAG_LOG_STATUS`) |
| K2 | Price band by ask: `SECURE_96`, `BAND_90_95`, `BAND_85_89`, `BELOW_85` |
| K3 | Usable row with `SLOW_VS_HEAT`: receiver floor → `TIEBREAK_LAST`, `rank_penalty` 1 (ordering uses ask − 1c); other families → `LOG_ONLY`; else `NONE` |
| K4 | Per ticket, per QB group: K4a one quarterback floor; K4b no quarterback floor with a receiver floor; K4c two receiver floors (one when `rank_penalty` is 1); one leg per player. Rushing and touchdown legs sit outside the group caps |
| K5 | Across the four ladder tickets of a wave: K5a a ticker in at most 1 ticket; K5b a QB group in at most 2 tickets (1 when tight = usable row with `SLOW_VS_HEAT`); K5c dollars on tickets holding a group at most 50% of the wave stake (25% when tight) |
| D1–D5 | Dabble, dormant (NFL is off in the builder): D1 sack-under only for DB at builder probability 0.95+; D2 prefer CLEAN, then NEUTRAL, then RISK (RISK logged in shadow, swapped for a different player after promotion); D3 at most 2 per defence, 1 from a RISK defence, 4 per slip; D4 no quarterback floor with a same-group receiver floor; D5 exactly 16 legs after any swap |

K5 and D1 to D5 exist only in the Python (unexecuted). K5a and K5b were also checked in jq on the ladder example.

## Golden values (2026-12-27 run)

**`tgp.jsonl`**: 1,617 offence-games, 3,172 legs, 266 misses; 1,103 offence-games with 2+ legs; 225 tagged slow-versus-heat.

**`pair_floor.json`** (rho, week-clustered SE, z; both-miss pairs observed vs expected under independence):

| Cell | Pairs | rho | SE | z | Both-miss |
|---|---:|---:|---:|---:|---|
| `same_all` | 2,045 | 0.0991 | 0.0342 | 2.89 | 29 vs 13.99 |
| `qr_all` (quarterback × receiver) | 1,520 | 0.1349 | 0.0397 | 3.40 | 26 vs 10.17 |
| `rr_all` (receiver × receiver) | 525 | −0.0005 | 0.0394 | −0.01 | 3 vs 3.82 |
| `same_svh` | 197 | 0.1817 | 0.1193 | 1.52 | 5 vs 1.32 |
| `same_not` | 1,848 | 0.0903 | 0.0376 | 2.40 | 24 vs 12.67 |
| `qr_svh` / `qr_not` | 152 / 1,368 | 0.1901 / 0.1288 | 0.1483 / 0.0432 | 1.28 / 2.98 | 4 vs 0.99 / 22 vs 9.18 |
| `pr_only` / `slow_only` / `neither` | 596 / 282 / 970 | 0.1231 / 0.1294 / 0.0588 | | 1.69 / 1.02 / 1.58 | |
| `opp` (opposing offences) | 2,435 | 0.0041 | 0.0226 | 0.18 | 17 vs 16.31 |
| `xgame` (other games, same week) | 64,980 | 0.0039 | 0.0044 | 0.89 | 468 vs 438.05 |

All-hit rate for offences with 2+ legs (observed vs product of probabilities): all 82.23% vs 81.35% (1,103); tagged 76.98% vs 82.43% (126); untagged 82.91% vs 81.21% (977); 3+ legs 79.95% vs 76.48% (414).

**`pair_su.json`**: 90%+ zone 2,250 defence-games, 15,740 legs, 663 misses; all pairs 50,192, rho 0.0209, SE 0.0061, z 3.43, both-miss 122 vs 77.42; RISK 0.0124 (z 1.07), NEUTRAL 0.0234 (2.72), CLEAN 0.0349 (2.50). No miss on a defence's whole set (about 7 legs): 75.29% vs 75.84% predicted; RISK 69.04% vs 75.53%; rest 78.63% vs 76.01%. 85%+ zone: 19,540 legs, 78,884 pairs, rho 0.0246, z 4.79, both-miss 351 vs 243.58.

**`pair_cross.json`**: quarterback floor × opposing sack-unders 10,079 pairs, rho 0.0093, SE 0.0124, z 0.75; receiver floor × opposing sack-unders 11,818 pairs, rho −0.0113, SE 0.0093, z −1.21.

**`nohist_rc.json`** (3,293 legs): OK 2,935 legs 92.47% vs 92.28% predicted; 3 to 5 prior starts 143 legs 92.31% vs 92.34%; 0 to 2 prior starts 215 legs 89.77% vs 92.05%. No-window vs OK gap −1.58 points, z −0.79. Starter differs from the previous game's passer: 300 legs 89.00% vs 92.32%, gap −3.67 points, z −1.52; by season 88.2%, 93.0%, 85.0%, 89.8%.

**`a7` (printed)**: 95%+ zone is all DB (8,956 legs, 97.24% vs 97.58%): CLEAN 98.00% (1,100), NEUTRAL 97.36% (4,768), RISK 96.79% (3,088). 90%+: DB 97.04% (9,575), LB 91.66% (2,639), DL 15 legs. 85 to 90%: CLEAN 91.56%, NEUTRAL 87.84%, RISK 84.04%, all against about 87.7% predicted. RISK vs rest at 95%+ by season: 97.0 vs 97.5, 97.9 vs 97.5, 95.9 vs 97.2, 96.2 vs 97.8.

**`nfl_graded_legs.jsonl`**: 688 legs, 91 games, 493 with an ask, 0 unjoined; NO 300 (257 hit), YES standard 264 (191), YES `*PROT` 124 (87). Timing: pre 69, live 15, unknown 604.

**`real_leg_tests.json`**: `*PROT` YES by ask band (n, hit, mean ask): under 80c 7, 14.3%, 0.737; 80–85c 22, 63.6%, 0.819; 85–90c 23, 69.6%, 0.873; 90–95c 16, 75.0%, 0.919; 95c+ 7, 100%, 0.967. Tag contrasts (residual against ask, game-clustered): receiver YES 85c+ slow-versus-heat 11 legs 72.7% vs rest 50 legs 88.0%, gap −15.9 points, z −1.34 (21 games); all YES 85c+ gap −1.3, z −0.12; no-window YES 85c+ 8 of 8 vs 81.7%, z 3.29 (8 legs: not usable); quarterback NO × slow-hold 6 of 6 vs 88.9%, z 1.38. Dec 26 pre-game YES: WAS (tagged) 9 of 13, MIN 11 of 12, CIN 1 of 4, IND (no window) 2 of 3.

**`b5` (printed)**: `*PROT` YES 85–95c 39 legs, 6 games, 71.8% vs ask 0.892, gap −17.4 points, SE 8.2, z −2.11; 80–95c 61 legs, 7 games, 68.9% vs 0.866, z −2.36; quarterback 12 legs 58.3% vs 0.897, z −2.52; receiver 27 legs 77.8% vs 0.890, z −1.57; known pre-game 23 legs, 3 games, 78.3% vs 0.884, z −1.41. Standard YES 85–95c 41 legs, 22 games, 90.2% vs 0.878. NO 85c+ 178 legs 94.9% vs 0.924, z 1.46.

**`b4` (printed)**, YES legs at ask 80c+: quarterback × receiver 32 pairs, rho 0.74 (SE 0.44), both-miss 5 vs 0.67; receiver × receiver 40 pairs, rho 0.09 (SE 0.14), both-miss 2 vs 0.96.

**`b6` (printed)**: 33 tickets, 268 leg rows (229 hit, 39 miss), Dec 14 to 25; 18 tickets stack a quarterback leg with a same-offence receiver leg (4 had both miss); the largest same-offence group on one ticket is 17 legs.

**`shadow_legs_2026-12-27_pool0805.jsonl`**: 151 rows, all `*PROT` YES and pre-game; `qb_floor` 30, `rc_floor` 99, `rush_floor` 22; status OK 115, NO_QB_HISTORY 36; bands SECURE_96 3, BAND_90_95 44, BAND_85_89 69, BELOW_85 35; actions NONE 90, NO_TAG_LOG_STATUS 36, TIEBREAK_LAST 18, LOG_ONLY 7; `rank_penalty` 1 on 18 rows; 48 quotes wider than 5c.

**`worked_examples_2026-12-27.json`**: 47 candidates at 90c+. Naive top 8: product of asks 0.68444, stacks SF (3 receivers) and LV (quarterback + receiver). Rule 8: 0.66305 (mids 0.54452), 3 skips (K4b, K4c, K4b). Rule 12: 0.49061 (mids 0.35725), 4 skips. Ladder 4 / 6 / 8 / 10 legs: products 0.76336, 0.64617, 0.54647, 0.45290; 18 candidates found no ticket.

**`tests/validator_expected.json`**: naive 8 → `K4c_RECEIVER_CAP` on `2026_16_SF_KC:SF` (3 against cap 2) and `K4b_QB_WITH_RECEIVER` on `2026_16_TEN_LV:LV`; rule 8, rule 12 and all four ladder tickets clean; ladder has no ticker copy and no group over its ticket cap; two players sit in two tickets on different markets (Kyle Pitts, Keenan Allen).

## Known defects and inconsistencies

1. **`a6` is not one leg per player.** `j.jsonl` has a row per player-game per market (receptions and receiving yards), so the 3,293 legs come from 1,954 player-games. `a2` to `a5` use one leg per player. The week clustering covers the dependence, but the counts are legs, not players.
2. **K5a is keyed on the ticker**, so one player can sit in two ladder tickets on different markets. The ladder example does this twice. Same-player-other-stat correlation on real tickets is 0.178 (CLA-175). `check_ladder` reports it as a warning, not a violation.
3. **`r1` has no kickoff guard.** K1 tests `status` only. CLA-220's contract also requires `kicked_off == false` and a row built before the leg starts. It made no difference here (rows built 13:45 UTC, first kickoff 18:00 UTC, all legs pre-game). The Python `leg_rules` takes `require_pregame=True` for it; the default reproduces the jq.
4. **Season spans differ.** `a4` uses 2022 to 2026; `a2`, `a3`, `a5`, `a7` use 2023 to 2026. `a5` keeps sack-under legs with no quarterback window; `a4` and `a7` drop them.
5. **`b4` is not comparable with `a3`.** Its residuals are against asks that the legs under-hit on average, and a shared shortfall reads as correlation. Use the both-miss counts as direction only.
6. **Timing is mostly unknown.** Only 84 of 688 real legs have a placement stamp. `pre_yes85_svh` rests on 3 games.
7. **`t3_yes85_nohist` z = 3.29 is an artefact.** All 8 flagged legs hit, so the flagged residuals barely vary and the clustered SE is too small.
8. **`r2` skip logs are partial.** `pick` stops logging once the block is full. `deal` lumps K4 and K5b refusals into `NO_TICKET_FITS` and does not log candidates that arrive after every ticket is full (28 placed + 18 logged = 46 of 47).
9. **K2 does not look at quote width.** 48 of 151 pool quotes are wider than 5c.
10. **`PREF_RANK["UNKNOWN"]`** is ranked with NEUTRAL in the Python. The rule set does not say; that is this port's choice.

## Traps met

- `python3 -c`, `python3 <file>` and `jq -f` are refused in the parallel runner; a redirected jq pass prints nothing, so chain a summary after it with `&&`.
- `$PT[.tag]` fails with "Cannot index object with null" when a graded row has no ticket tag; guard the key (`b2`).
- `data/real_kalshi_combos.jsonl` graded rows hold legs under `.legs[]` with `market_ticker`, `outcome` and `side_ask`; there is no `.leg_grades` field (`row_type` is `"leg_grades"`).
- jq `round` is half away from zero and Python `round` is half to even; the port uses `jq_round`. No half case occurs for two-decimal quotes.
- `0.94 − 0.01` is `0.9299999999999999` in both engines, so a tagged 94c leg sorts just behind an untagged 93c leg. The tests assert that order.
- jq `unique` on rung names sorts as strings (`"1000"` before `"500"`); the port uses `sorted(set(...))` for the same order.
- Compare jq rows as `tojson` strings element by element; comparing two slices of one array can return true for different contents.
