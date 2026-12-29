# CLA-332 stages and analysis programs

Research only. Nothing here places bets, edits production code, or reads results for games on or after 2026-12-27.

## What ran and what did not

- Ran: both stages as-run and fixed, on the real inputs and on the fixtures; all 12 analysis programs re-run inline and compared byte for byte with the stored outputs.
- Did not run: the Python port and its tests were not written (python3 is refused in this runner). `jq -f` is also refused, so each `.jq` file is a one-line program body that must be pasted inline inside single quotes.
- Defects D1 to D5 are demonstrated on the fixtures. D6 to D11 were found by reading the code; they abort the as-run stage, so they are not in the fixtures.

## Files

| File | What it is |
|---|---|
| `s1_leg_rules.jq`, `s2_ticket_lint.jq` | Stage bodies exactly as run |
| `s1_leg_rules_fixed.jq`, `s2_ticket_lint_fixed.jq` | Fixed stage bodies |
| `shadow_legrules_dec27_1157.jsonl`, `d27_ticket_lint.json` | As-run outputs on the real pool and receipts |
| `shadow_legrules_dec27_1157_fixed.jsonl`, `d27_ticket_lint_fixed.json` | Fixed outputs on the same inputs |
| `tests/fixture_shadow.jsonl` | 21 feed rows: 6 real, 15 constructed |
| `tests/fixture_pool.json` | 36 legs: 6 real, 30 constructed, each tagged `fixture_case` |
| `tests/fixture_tickets.json` | 3 tickets: `FIX_BREAKS_ALL`, `FIX_CLEAN_ANCHORS`, `FIX_EDGE` |
| `tests/expected_s1.jsonl`, `tests/expected_s2.json` | As-run stage output on the fixtures |
| `tests/expected_s1_fixed.jsonl`, `tests/expected_s2_fixed.json` | Fixed stage output on the fixtures |
| `p_cells.jq`, `a1.jq`, `a2.jq`, `a4.jq`, `b1.jq`, `b2.jq`, `c1.jq`, `d1.jq`, `e1.jq`, `e2.jq`, `e3.jq`, `h1.jq` | Analysis program bodies exactly as run |

## Commands

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-332_scripts`. Replace `<body>` with the one-line file content.

| Program | Command | Output |
|---|---|---|
| S1 | `cat R/CLA-237_scripts/shadow_nba10_20261227.jsonl /workspace/master-betting/data/prewarm_pool/pool_20261227T1157.json \| jq -s -c '<body>'` | `shadow_legrules_dec27_1157.jsonl` |
| S2 | `cat R/CLA-237_scripts/shadow_nba10_20261227.jsonl /workspace/master-betting/data/real_bets/2026-12-27_*.json \| jq -s -c '<body>'` | `d27_ticket_lint.json` |
| S1 on fixtures | `cat S/tests/fixture_shadow.jsonl S/tests/fixture_pool.json \| jq -s -c '<body>'` | `tests/expected_s1*.jsonl` |
| S2 on fixtures | `cat S/tests/fixture_shadow.jsonl S/tests/fixture_tickets.json \| jq -s -c '<body>'` | `tests/expected_s2*.json` |
| p_cells | `jq -s -c '<body>' R/CLA-147_scripts/feat147.jsonl` | `pts_cells.jsonl` |
| a1, a2, a4, c1, e1, e2, e3 | `jq -s -c '<body>' S/pts_cells.jsonl` | `a1_cushion_bands.json`, `a2_splits.json`, `a4_rule_cells.json`, `c1_independence.json`, `e1_joint_model.json`, `e2_walkforward_arms.json`, `e3_floor_q_coef.json` |
| b1 | `jq -s -c '<body>' R/CLA-147_scripts/legs147x.jsonl` | `b1_real_legs.json` |
| b2 | `cat R/CLA-147_scripts/legs147x.jsonl R/CLA-237_scripts/fwd_dec26_legs.jsonl \| jq -s -c '<body>'` | `b2_class_rate_vs_ask.json` |
| d1 | `cat R/CLA-147_scripts/feat147.jsonl S/pts_cells.jsonl \| jq -s -c '<body>'` | `d1_game_script.json` |
| h1 | `jq -s -c '<body>' R/CLA-237_scripts/fwd_dec26_legs.jsonl` | `h1_fwd_dec26.json` |

e2 takes about five minutes; the rest finish in seconds.

## Verification (re-run, then `cmp` with the stored output)

| Program | Result |
|---|---|
| S1 as-run, real pool | identical |
| S2 as-run, real receipts | identical |
| p_cells, a1, a2, a4, b1, b2, c1, d1, e1, e2, e3, h1 | identical, all 12 |
| S1 fixed, real pool | identical to the as-run output (56 rows) |
| S2 fixed, real receipts | same values; four fields added per ticket |

## Fixture results, as-run against fixed

| Case | As-run | Fixed |
|---|---|---|
| S1: 35 points legs emitted | baseline | 33 rows identical, 2 differ |
| `FXABSTRONGHI2-10` (cushion 2.7, usage 0.27, fouls 2.5 per 36) | INCLUDE | REVIEW, flag `STRONG_HI_USAGE_CANDIDATE` |
| `FXBGANCHORB7-3` (side null) | class CEILING, veto `NO_PLAYER_CEILING` | class NONE, veto `SIDE_UNKNOWN` |
| `FIX_BREAKS_ALL` | all 9 lint codes | adds `PTS_VETOED_ANCHOR` (2 vetoed anchors, 4 non-anchor YES) |
| `FIX_CLEAN_ANCHORS` | lint empty, 3 anchors | unchanged |
| `FIX_EDGE` | no `PTS_OVER_BUDGET`, 0 script-linked games, 4 anchors | adds `PTS_OVER_BUDGET` (3 non-anchor YES), `PTS_VETOED_ANCHOR` (1), `PTS_SCRIPT_LINKED` (1) |

## Defects in the as-run stages

None of these changes a number on the real Dec 27 pool or receipts.

| # | Stage | Minimal input | As-run | Fixed |
|---|---|---|---|---|
| D1 | S1 | YES Protected leg, cushion 2.5 to 3, usage 0.24 or more, fouls under 4 per 36 | INCLUDE | REVIEW with `STRONG_HI_USAGE_CANDIDATE` |
| D2 | S1, S2 | leg with side null or missing | treated as a NO leg | `SIDE_UNKNOWN`, counted in `side_unknown` |
| D3 | S2 | ticket with 3 non-anchor YES points legs and 1 NO points leg | not over budget (3 minus 1) | `PTS_OVER_BUDGET` from `non_anchor_yes` |
| D4 | S2 | anchor-class leg tagged Questionable, or empty bid, live, or not Protected | counted as a clean anchor | `vetoed_anchor_candidates`, `PTS_VETOED_ANCHOR` |
| D5 | S2 | points leg plus a spread leg in the same game with no `game_key` | not script-linked | linked through the ticker game segment |
| D6 | S1, S2 | feed row with status OK and null `mean_pts_l20` or `mean_min_l20` | run aborts | guarded; class NONE |
| D7 | S1, S2 | feed row with null `kalshi_team` and `kalshi_player_key` | run aborts | row skipped |
| D8 | S1 | input with no pool object | run aborts | zero rows |
| D9 | S1 | status OK with a null player block | veto text `STATUS_OK` | `NO_FEATURES` |
| D10 | S2 | points leg with ask 0 | run aborts (divide by zero) | leg ignored in price products |
| D11 | S1, S2 | non-string ticker, series or side | run aborts | read as an empty string |

Left as designed: an empty-string `injury_status` still raises `INJURY_TAG`; `anchor_rung` and `strong_rung` are filled for NO legs; the shared token `OKCJWILLIAMS` is vetoed as ambiguous.

## Notes on the analysis programs

- d1: `ths` above 0 means the team is the underdog (home sides with a positive spread lost by 5.5 on average). `pre_pos_ge10` is the 10-point underdog cell; `pre_neg_ge10` is the 10-point favourite cell.
- b2: the class rate for cushion under 1 is a placeholder of 0.45, not a measured rate. It touches 1 Protected leg and 24 panel legs.
- b2, h1: 41 of the 43 Dec 26 Protected points YES legs are used. The two dropped legs (Isaiah Joe 15+, no ask; one unmatched 5+ leg at 0.89) both hit.
- S1 takes the lower of the minutes-scaled window mean and the production mean, so its cushion is never above the panel cushion the class rates were measured on.
