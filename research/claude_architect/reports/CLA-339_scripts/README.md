# CLA-339 helper files: NHL-06 penalty-drawing leg-selection rules

Built 2026-12-27, about 4:40 to 5:15 PM PT, by Claude Architect worker 3 (analysis passes and first rule stage) and a packaging fork (saved programs, fixtures, corrected stage, Python port, this file).

`S/` = this folder (`research/claude_architect/reports/CLA-339_scripts/`). Run commands from `/workspace/master-betting`.

## What ran and what did not

- Every analysis pass and both rule stages ran as single-line inline `jq`. `jq -f` is refused in the research runner, so each `.jq` file here is a saved copy of a program body that was pasted between single quotes.
- `pass_P3_pair_dependence.jq` and `pass_P8_postmortem.jq` were re-run from the saved text and are byte-identical to `res_P3_pair_dependence.json` and `res_P8_postmortem_real_legs.json` (`chk_P3.json`, `chk_P8.json`, `cmp` clean).
- The other pass files (`P1`, `P2a`, `P2b`, `P4a`, `P4b`, `P6`, `P6a`, `build_gm339`) were copied from the session and **not re-run** by the fork.
- `stage_r_rules.jq` ran on the fixtures (`tests/out_stage_r.jsonl`, `tests/out_stage_r_edge_side.jsonl`). `stage_r_rules_fixed.jq` ran on the fixtures and on the real December 27 inputs.
- The corrected stage was **not** run in jq on a zero-stake-only input or an empty-ticket input; the original stage's arithmetic was probed on both (it aborts, see defects 6 and 7). The combined edge fixture includes zero-stake and null-stake tickets and runs clean.
- `cla339_penalty_draw_leg_rules.py` and `test_cla339_penalty_draw_leg_rules.py` were **never executed** (`python3` is refused here). The jq is the reference.
- No database was opened, no production file was edited, no network call was made, and no December 27 or later game result was read. The December 27 inputs are pre-bet ticket fields and the pre-game shadow feed.

## Run order

| Step | Command shape | Output |
|---|---|---|
| Closing lines | `cat data/raw/grading/espn_nhl_40189*.json \| jq -c '{eid: .header.id, hml: .pickcenter[0].homeTeamOdds.moneyLine, aml: .pickcenter[0].awayTeamOdds.moneyLine, ou: .pickcenter[0].overUnder, ...}'` | `espn_ml.jsonl` (317 games, DraftKings) |
| As-of game rows | `grep '"k":"g"' ../CLA-244_scripts/stage_b_asof.jsonl` | `g_rows.jsonl` (611 games) |
| Game table | `cat S/espn_ml.jsonl ../CLA-244_scripts/stage_a2_espn.jsonl S/g_rows.jsonl \| jq -c -n '<pass_build_gm339.jq>'` | `gm339.jsonl` (611 rows, 317 priced) |
| P1 | `jq -s -c '<pass_P1_price_controlled.jq>' S/gm339.jsonl` | `res_P1_price_controlled.jsonl` (6 targets) |
| Ticket legs | `grep -h 'KXNHL' data/real_kalshi_combos.jsonl \| jq -c '<select game-level NHL legs>'` | `tk_nhl_game_legs.jsonl` (290 instances) |
| P2a | `cat S/g_rows.jsonl S/tk_nhl_game_legs.jsonl \| jq -c -n '<pass_P2a_grade.jq>'` | `real_game_legs_graded.jsonl` (122 unique legs through Dec 26) |
| P2b | `jq -s -c '<pass_P2b_summary.jq>' S/real_game_legs_graded.jsonl` | `res_P2_real_game_legs.json` |
| P3 | `jq -s -c '<pass_P3_pair_dependence.jq>' S/g_rows.jsonl` | `res_P3_pair_dependence.json` |
| P4 raw | CSV rows of `research/context/ref_history/nhl_games_refs_asof.csv` for seasons 2023 to 2025, and `g_rows.jsonl` reshaped for 2026 | `raw_a.jsonl`, `raw_b.jsonl` |
| P4a | `cat S/raw_a.jsonl S/raw_b.jsonl \| jq -s -c '<pass_P4a_build_g4.jq>'` | `g4.jsonl` (4,546 games) |
| P4b | `jq -s -c '<pass_P4b_four_season.jq>' S/g4.jsonl` | `res_P4_four_season.jsonl` (4 targets) |
| P6 | `grep '"k":"p"' ../CLA-244_scripts/stage_b_asof.jsonl \| jq -c '<pass_P6a_skater_rows.jq>' \| jq -s -c '<pass_P6_skater_exit.jq>'` | `res_P6_skater_exit.json` |
| P8 | `cat S/g_rows.jsonl S/real_game_legs_graded.jsonl \| jq -c -n '<pass_P8_postmortem.jq>'` | `res_P8_postmortem_real_legs.json` |
| Tickets | `grep -h '"slate_date": *"2026-12-27"' data/real_kalshi_combos.jsonl \| jq -c '<slim legs>'` | `tickets_2026-12-27.jsonl` (28 tickets, pre-bet fields only) |
| Games | `grep -h '"row_type":"game"' ../CLA-244_scripts/shadow_nhl06_2026-12-27.jsonl` | `nhl06_games_2026-12-27.jsonl` (7 games) |
| Rule stage | `cat S/nhl06_games_<date>.jsonl S/tickets_<date>.jsonl \| jq -c -n '<stage_r_rules_fixed.jq>'` | `shadow_cla339_<date>_fixed.jsonl` |

The corrected stage is about 10,000 characters. One Bash call holding it plus a trailing comparison chain was refused as over-length; run the stage alone and compare in a second call. Relative paths keep it under the ceiling.

Python equivalent (unexecuted): `python3 cla339_penalty_draw_leg_rules.py --games G.jsonl --tickets T.jsonl --out OUT.jsonl`.

## Files

| File | Rows | Content |
|---|---:|---|
| `espn_ml.jsonl` | 317 | ESPN event id, DraftKings closing moneylines, total, opening moneylines |
| `g_rows.jsonl` | 611 | CLA-244 as-of game rows for 2026-27 through Dec 26 (expected chances, realised chances, scores) |
| `gm339.jsonl` | 611 | Game table: features plus no-vig home win probability `ph` on the 317 priced games |
| `raw_a.jsonl`, `raw_b.jsonl` | 3,935 / 611 | Inputs of the four-season builder (official chance counts 2023-24 to 2025-26; rebuilt counts 2026-27) |
| `g4.jsonl` | 4,546 | Four-season as-of table: expected chances and goal-rate controls, by-date state, 10-game shrinkage |
| `tk_nhl_game_legs.jsonl` | 290 | NHL game-level leg instances on placed tickets (ticker, side, ask, stake, slate) |
| `la_nhl_game_legs.jsonl` | 169 | The same leg types from `research/loss_autopsy/legs_all.jsonl` (not used in a result table) |
| `real_game_legs_graded.jsonl` | 122 | Unique placed game legs through Dec 26, graded from final scores, with penalty flags |
| `tickets_2026-12-27.jsonl` | 28 | Today's tickets, slim legs. Pre-bet fields only |
| `nhl06_games_2026-12-27.jsonl` | 7 | Today's pre-game NHL-06 game rows (schema `cla244.nhl06.v1`) |
| `res_P1_price_controlled.jsonl` | 6 | Feature slope, walk-forward Brier and flag cells against the DraftKings close |
| `res_P2_real_game_legs.json` | 1 | Placed legs: hit rate against ask by class and flag |
| `res_P3_pair_dependence.json` | 1 | Same-game pair table (611 games) and outcome rates by realised chances |
| `res_P4_four_season.jsonl` | 4 | Four-season slopes against a goal-rate baseline |
| `res_P6_skater_exit.json` | 1 | Skater penalty-minute games against ice time and floor outcomes |
| `res_P8_postmortem_real_legs.json` | 1 | Post-mortem tags on missed real legs; Dec 26 forward day |
| `shadow_cla339_2026-12-27.jsonl` | 31 | First stage output: 7 leg, 18 ticket, 5 game-exposure rows, 1 summary (schema `cla339.nhl06_rules.v1`) |
| `shadow_cla339_2026-12-27_fixed.jsonl` | 31 | Corrected stage output (schema `cla339.nhl06_rules.v1.1`) |
| `stage_r_rules.jq`, `stage_r_rules_fixed.jq` | | Rule and lint stage, first and corrected |
| `pass_*.jq` | | Analysis pass bodies |
| `chk_P3.json`, `chk_P8.json` | | Fidelity re-runs |
| `cla339_penalty_draw_leg_rules.py`, `test_cla339_penalty_draw_leg_rules.py` | | Python port and unittest file. **Not executed** |
| `tests/fixture_games.jsonl` | 3 | Constructed game rows: normal, short history (9 games), two-letter Kalshi codes (LAK at NJD) |
| `tests/fixture_tickets.jsonl` | 11 | Constructed tickets T01 to T11 (pair classes, blocked player legs, class names, unknown game, null stake, game stack, cap) |
| `tests/fixture_tickets_edge_side.jsonl` | 5 | Missing side, upper-case side, duplicate leg, `side_ask` field, both teams to win |
| `tests/fixture_tickets_zero_stake.jsonl` | 2 | Stake 0 and stake null |
| `tests/out_stage_r.jsonl`, `tests/out_stage_r_edge_side.jsonl` | 36 / 14 | First stage on the fixtures |
| `tests/out_stage_r_fixed.jsonl`, `tests/out_stage_r_fixed_edge.jsonl` | 36 / 14 | Corrected stage on the fixtures (golden files for the Python tests) |
| `tests/norm_real_*.jsonl` | 31 each | Real-input outputs with the added fields dropped, for `cmp` |
| `tests/err_*.txt`, `tests/out_orig_*_probe.txt` | | Captured stderr; the two probe error messages are in defects 6 and 7 |

## Rule constants (unchanged between stages)

Flag cuts: own expected-chance index 0.92 / 1.08, chance edge −0.15 / +0.15, game index 0.94 / 1.06. Both teams need 10 earlier games. Caps: one leg 25% of the day's dollars, one game 35%. Pair table values are the measured joint-minus-product gaps of `res_P3_pair_dependence.json`. Every row carries `prob_adjustment: 0` and `action: "LOG_ONLY"`.

## Defects found in the first stage (`stage_r_rules.jq`)

| # | Defect | Fixture evidence | Corrected stage |
|---|---|---|---|
| 1 | Team-total class ignores the rung. "Team over 4.5" YES is called `TEAM_FLOOR_YES`, "team over 1.5" NO is called `TEAM_CEILING_NO`, and both borrow pair values measured at other rungs | T06: pairs `NEG −1.4`, `POS +3.5`, `NEUTRAL −0.2`, `neg_pairs` 1 | YES at rung 3+ is `TEAM_TAIL_YES`, NO at rung 4 or lower is `TEAM_LOW_NO`; their pairs are `UNMEASURED`, `neg_pairs` 0 |
| 2 | A pair at an unmeasured rung still quotes the measured gap | T04 flags `rungs_measured: false` but other classes kept the value | `joint_gap_pp` is null when `rungs_measured` is false; the class sign is kept |
| 3 | Unknown NHL series are `ELIGIBLE` | T11: `KXNHLFIRSTGOAL` YES (a player prop with no Protected series) and `KXNHL1PTOTAL` pass with lint `OK` | `UNCLASSIFIED_SERIES`, lint `WARN` |
| 4 | Missing or upper-case `side` | E01: missing side becomes `TEAM_CEILING_NO` with leg key ending in a colon; E02: `YES` becomes `TEAM_CEILING_NO` and `NO` / `no` are counted as two legs. A missing side on a non-team-total leg would abort the stage | Side defaults to `yes` (the placer's default) and is lower-cased |
| 5 | A leg listed twice in one ticket counts as two tickets and pairs with itself | E03: 2 tickets, $4, a `NESTED` pair | De-duplicated in order; `duplicate_legs` reported, lint `WARN` |
| 6 | Zero total stake aborts the stage | Probe: "number (0) and number (0) cannot be divided because the divisor is zero" | Shares are null when the day's stake is 0 |
| 7 | No tickets aborts the stage | Probe: "null (null) and number (100) cannot be multiplied" | Day stake defaults to 0 |
| 8 | Both teams to win in one game is `UNMEASURED` with lint `OK` | E05 | `CONTRADICTORY`, lint `WARN`, `contradictory_pairs` count |
| 9 | Only `ask` / `bid` are read | E04: pool-style `side_ask` gives `ask_min` null | Falls back to `side_ask` / `side_bid`; nulls are skipped in `ask_min` / `ask_max` |
| 10 | Null stake is silently treated as $0 | T08 | `stake_missing` on the ticket row, `stake_missing_tickets` in the summary |
| 11 | A zero tie-break score prints as `-0` | `KXNHLTOTAL-26DEC20BOSNYR-10:no` | Prints `0` |
| 12 | A malformed rung (non-numeric) aborts the stage through `tonumber` | Not in a fixture; read from the code | `tonumber?` with a null fallback |
| 13 | Two legs with a missing game key pair with each other (null equals null) | Not in a fixture; read from the code | Pairs need a non-null game key |

Checked and found correct: every pair-table key matches the sorted class order; game exposure counts a ticket once per game however many of its legs are in that game (T09: one ticket, $2); player team detection picks the longer matching code first and resolved `LAAKEMPE9` and `NJJHUGHES86` correctly; no `//` in the stage is applied to a boolean.

Left as is: `rungs_measured` reads `true` for classes that have no measured rung (`TEAM_TAIL_YES`, `GAME_YES`, player legs), so read it together with `pair_class`.

## Effect on the real December 27 output

After dropping the four added fields (`stake_missing`, `duplicate_legs`, `contradictory_pairs`, `stake_missing_tickets`) and the schema version, the corrected output is byte-identical to the first output on all 31 rows (`tests/norm_real_fixed.jsonl` against `tests/norm_real_orig.jsonl`). No leg, ticket, exposure or summary value changed. On today's rows the added fields are all 0 or false.

Added by the main thread after the packaging pass: analysis_extracts.md holds the extraction one-liners (E1 to E7) and the small passes; res_P3b_pair_dependence_3seasons.json is the pair table on 2023-24 to 2025-26 (report section 3.6); tests/out_stage_r_fixed_zero_stake.jsonl is the corrected stage on the zero-stake fixture (six rows, no error).
