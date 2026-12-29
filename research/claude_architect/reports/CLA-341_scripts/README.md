# CLA-341 scripts: NHL referee whistle rate, leg-selection rules

Built 2026-12-27 by Claude Architect Worker 5. Report: `../cla-341_leg_selection_rules_referee_whistle_rate.md`.

**What ran and what did not.** Python and `jq -f` are refused in this runner. Every number and output file came from single-line jq programs pasted inline between single quotes. Each `.jq` file here is the text of a program that ran inline; none was run from file or byte-checked against the inline text. No Python port was written. No database was opened, no production file was edited, no network call was made, and no result for a game dated December 27 or later was read.

`R` = `research/claude_architect/reports`, `S` = this folder. `<x.jq>` means the body of that file pasted inline.

## Data files

| File | Rows | Content |
|---|---:|---|
| `gz.jsonl` | 4,535 | NHL games 2023-24 to Dec 22 2026: `gid`, `d`, `s`, `rated`, `z` (season-centred as-of crew z), `zf`, `nmin`, `src`, `y` (realised power-play chances per 60), `tot`, `mg` (absolute margin), `ot`, `so`, `ppo` |
| `placed_nhl_crew.jsonl` | 747 | Unique graded placed NHL legs, Dec 1–22, live entries dropped: `ticker`, `side`, `cls`, `ask` (mean over tickets), `y`, `gk`, `has` (pregame crew on disk), `z`, `veto` (`KEPT`, `VETO`, `FAILCLOSED`) |
| `dabble_nhl_crew.jsonl` | 446 | Graded Dabble NHL legs with crew `z` (null when no rated crew) |
| `pool_nhl_2026-12-27.jsonl` | 38 | NHL legs of the 4:50 PM PT pool; quotes of in-play legs set to null |
| `tickets_example_2026-12-27.jsonl` | 4 | Lint fixtures, $2.50 each. Not tickets to place |
| `shadow_nhl_ref_rules_2026-12-27.jsonl` | 51 | Stage output: 7 game, 1 slate, 38 leg, 4 ticket, 1 wave |
| `shadow_nhl_ref_rules_2026-12-27_fixed.jsonl` | 51 | Output of the fixed stage; byte-identical |

## Programs and commands

```
# an_01: game table
cat R/CLA-246_scripts/ref_asof.jsonl R/CLA-084_scripts/feat.jsonl | jq -c -n '<an_01_build_gz.jq>' > S/gz.jsonl
# an_01b, an_04, an_05, an_06, an_07, an_08, an_08b: tables from the game table
jq -s -c '<an_XX.jq>' S/gz.jsonl
# an_02: placed legs joined to pregame crews; an_02b and an_03 read the result
grep -i '"sport": "nhl"' research/loss_autopsy/legs_all.jsonl | cat R/CLA-246_scripts/shadow_ref_games_dec2026.jsonl - | jq -s -c '<an_02_placed_join.jq>' > S/placed_nhl_crew.jsonl
jq -s -c '<an_02b_placed_table.jq>' S/placed_nhl_crew.jsonl
# an_09: Dabble legs joined to crew z; an_09b reads the result
cat R/CLA-246_scripts/ref_asof.jsonl R/CLA-088_scripts/legs_u.jsonl | jq -c -n '<an_09_dabble_join.jq>' > S/dabble_nhl_crew.jsonl
jq -s -c '<an_09b_dabble_table.jq>' S/dabble_nhl_crew.jsonl
# an_10: pool extract (blanks in-play quotes)
jq -c '<an_10_pool_extract.jq>' data/prewarm_pool/placer_compat_pool.json > S/pool_nhl_2026-12-27.jsonl
# an_11: December slates by replayed veto state
jq -s -c '<an_11_dec_slates.jq>' R/CLA-246_scripts/shadow_ref_games_dec2026.jsonl
# rule stage (use the fixed file)
cat R/CLA-333_scripts/shadow_crew_rules_games_2026-12-27.jsonl S/pool_nhl_2026-12-27.jsonl S/tickets_example_2026-12-27.jsonl | jq -s -c '<stage_r_nhl_rules_fixed.jq>' > S/shadow_nhl_ref_rules_2026-12-27.jsonl
# picker: stage leg rows plus request rows {src:"pick", blocked_ticker, blocked_side, exclude_games, tie_break}
cat S/shadow_nhl_ref_rules_2026-12-27.jsonl request.jsonl | jq -s -c '<stage_pick_booster.jq>'
```

The stage takes game rows in the CLA-333 schema (`whistle_z`, `bp88_veto_fires`, `booster_action`) or the CLA-246 schema (`ref_z`, `prod_veto_would_fire`, `prod_pp_opp_z`), pool legs tagged `src: "leg"`, and tickets tagged `src: "ticket"` whose legs are `"<ticker>|<side>"` strings (Dabble: `"DABBLE:<game_key>:<player>:<stat>:<side>"`).

## Golden values

| Check | Value |
|---|---|
| `gz.jsonl` | 4,535 rows; 4,037 with a rated crew and z: 778 `HIGH`, 2,556 `MID`, 703 `LOW` |
| NO Over 9.5 by bucket (an_01b) | 92.8%, 92.7%, 93.6%; unrated 90.2% |
| Realised chances per 60 (an_01b) | Under 4: 95.2% (870 games); 4–6: 93.4% (1,530); 6–8: 92.3% (1,266); 8+: 89.0% (869) |
| `HIGH` against rest (an_04) | Total ≤ 3: 86 of 778 vs 454 of 3,259; total ≥ 10: 56 of 778 vs 231 of 3,259; goals per z +0.0513 (SE 0.0322); chances per 60 per z +0.2075 |
| Walk-forward (an_05, an_06) | 12 of 33 folds better; NO Over 9.5 Brier 0.06852 → 0.06850, 0.06623 → 0.06621, 0.06342 → 0.06353 |
| Dependence (an_07, an_08) | Team 6+ 9.39%, win by 3+ 20.10%, opponent ≤ 1 19.24%; joint 7.34%, 10.61%, 1.39%; any 30.78% (30.59 / 31.20 / 30.51 by bucket) |
| Placed legs (an_02b) | 747 unique, 373 matched; all legs `HIGH` 58 (75.9% vs 86.0% ask), `MID` 229 (84.7% vs 85.2%), `LOW` 86 (90.7% vs 84.1%) |
| Dabble (an_09b) | 446 legs, 352 matched; signed slope +0.020 per z (SE 0.024) |
| December slates (an_11) | 87 games: 64 kept, 13 vetoed, 10 failed closed; 8 `HIGH`, 21 `LOW` |
| Stage, today | 24 pregame legs: 11 `INCLUDE`, 13 `NO_BOOK_PRICE`; 14 in play; fixtures `PASS`, `BLOCK`, `WARN`, `WARN`; wave `WARN` on COL@ANA |
| Stage fixture (`tests/`) | 47 → 48 rows; slate 8 games, 4 kept, 2 vetoed, 2 failed closed; leg decisions 17 / 5 / 5 / 2; nine tickets |
| Picker fixture | 8 requests: 5 switches, 2 `NO_BOOSTER_AVAILABLE_LEAVE_EMPTY`, 1 `BLOCKED_LEG_NOT_FOUND` |

## Traps

- The pool has `yes_bid`/`yes_ask` and `side_bid`/`side_ask`. Use the side fields: for a NO leg the YES quote is the complement. `CLA-333_scripts/pool_example.py` reads the YES fields first.
- Pool rows with `phase: "live"` are in play. Their quotes are post-start information; blank them.
- No NHL Protected series exists, so every NHL YES player prop fails `RW-V1`.
- Quote width must be compared in whole cents (`round(100 * (ask - bid)) >= 5`); a float compare misfiles 5c quotes.
- `null <= -1` is true in jq. Filter unrated games before bucketing.
- The clustered-error helper returns a near-zero error when a cell has three games; do not read it.
- The first stage file double-counts a game that has two game rows and prices a crossed quote. Use `stage_r_nhl_rules_fixed.jq`.
- The wave lint counts blocked tickets and each ticket's full stake against every game it touches.
