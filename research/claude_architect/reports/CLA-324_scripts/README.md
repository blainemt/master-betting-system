# CLA-324 scripts: rebounds leg-selection rules (contested vs uncontested rebound share, NBA-02)

Research and shadow only. Everything here reads JSON extracts already on disk and writes only into this folder. No SQLite file, parquet file or network source was opened. No result for a game dated 2026-12-27 or later was read: ticket programs filter `ld <= "2026-12-26"`, and the Dec 27 pool programs read quotes only.

`R = research/claude_architect/reports`, `OUT = R/CLA-324_scripts` (type the paths out; shell variables are refused in the worker session).

## What ran and what did not

| Item | Executed? | How |
|---|---|---|
| `stage_r1_join.jq`, `stage_r2_legrules.jq`, `stage_p_picks.jq`, `stage_t_ticket_lint.jq`, `stage_t_ticket_rows.jq`, `fwd_dec26_build.jq` | Yes, as inline one-line programs | The saved files are the executed programs re-flowed over several lines. `jq -f` is refused, so the files themselves were never run. To run one, join its lines and paste the body inside single quotes (no apostrophes, no comments). |
| `tests/assertions.jq` | Yes, inline: **49 of 49 pass** (`tests/assertions_result.json`), run twice, the second time with the saved text joined to one line | hand-derived expectations on the fixture goldens. Running the file from disk through shell substitution was refused, so the file itself was never loaded by jq. |
| `passes.md` (20 analysis programs) | Yes, inline | bodies as executed |
| `cla324_reb_leg_rules.py`, `test_cla324_reb_leg_rules.py` | **No. Never executed** (`python3` is refused) | Port of the stages plus a validator. Run `--selftest` and the unittest file first; both compare with the jq goldens in `tests/`. |

`stage_t_ticket_rows.jq` was added during packaging. It is the per-ticket half of the ticket stage with a `violations` list, so the Python `lint_ticket` has a row-level golden. On the real ticket file it reproduces the replay: 110 tickets, 1 with no violation, block clean 20 against 34.97 by asks and 29.58 by rule.

## Files

| File | Rows | Content |
|---|---:|---|
| `pool_1352_reb_joined.json` | 108 | Stage R1. Protected rebounds legs of the 1:52 PM PT Dec 27 pool joined to the CLA-229 shadow feed: `tk, pre, mts, prot, side, th, bid, ask, w, pos, st, cz, orb, pm, inj, fl` |
| `shadow_cla324_legrules_2026-12-27.jsonl` | 108 | Stage R2. Schema `cla324.nba02.legrules.v1`, 28 keys per row, always inert |
| `shadow_cla324_picks_2026-12-27.jsonl` | 4 | Stage P. Schema `cla324.nba02.picks.v1`, one row per ladder |
| `fwd_dec26_reb.jsonl` | 118 | Placed rebounds legs of Dec 26, one row per market and side, with as-of opponent rate and share score (null-safe mean ask) |
| `stage_*.jq`, `fwd_dec26_build.jq` | - | the stage programs |
| `passes.md` | 20 programs | every analysis pass with its input and purpose; superseded passes are marked |
| `cla324_reb_leg_rules.py` | 569 lines | Python port, **not executed** |
| `test_cla324_reb_leg_rules.py` | 34 tests | unittest file, **not executed** |
| `tests/fixture_pool_joined.json` | 28 | synthetic joined pool legs, one branch each (`fx` = fixture id) |
| `tests/expected_legrules.jsonl` | 28 | stage R2 on that fixture |
| `tests/expected_picks.jsonl` | 4 | stage P on those rows |
| `tests/fixture_ticket_legs.jsonl` | 21 | four synthetic tickets in the `ticket_legs_rung.jsonl` shape |
| `tests/expected_ticket_rows.jsonl` | 4 | `stage_t_ticket_rows.jq` on that fixture |
| `tests/expected_ticket_lint.json` | 1 | `stage_t_ticket_lint.jq` on that fixture |
| `tests/assertions.jq`, `tests/assertions_result.json` | 49 | assertions and the recorded result |

## Run order

```
cat R/CLA-229_scripts/shadow_nba02_2026-12-27.jsonl R/CLA-297_scripts/shadow_pool_legs_latest_1352.jsonl | jq -n -c '<stage_r1_join.jq>' > OUT/pool_1352_reb_joined.json
jq -c '<stage_r2_legrules.jq>' OUT/pool_1352_reb_joined.json > OUT/shadow_cla324_legrules_2026-12-27.jsonl
jq -s -c '<stage_p_picks.jq>' OUT/shadow_cla324_legrules_2026-12-27.jsonl > OUT/shadow_cla324_picks_2026-12-27.jsonl
jq -s -c '<stage_t_ticket_lint.jq>' R/CLA-305_scripts/ticket_legs_rung.jsonl
jq -s -c '<stage_t_ticket_rows.jq>' R/CLA-305_scripts/ticket_legs_rung.jsonl
cat R/CLA-229_scripts/stage_a_pg.jsonl R/CLA-305_scripts/ticket_legs_rung.jsonl | jq -n -c '<fwd_dec26_build.jq>' > OUT/fwd_dec26_reb.jsonl
```

Fixtures and assertions:

```
jq -c '<stage_r2_legrules.jq>' OUT/tests/fixture_pool_joined.json > OUT/tests/expected_legrules.jsonl
jq -s -c '<stage_p_picks.jq>' OUT/tests/expected_legrules.jsonl > OUT/tests/expected_picks.jsonl
jq -s -c '<stage_t_ticket_rows.jq>' OUT/tests/fixture_ticket_legs.jsonl > OUT/tests/expected_ticket_rows.jsonl
jq -s -c '<stage_t_ticket_lint.jq>' OUT/tests/fixture_ticket_legs.jsonl > OUT/tests/expected_ticket_lint.json
cat OUT/tests/expected_legrules.jsonl OUT/tests/expected_picks.jsonl OUT/tests/expected_ticket_rows.jsonl OUT/tests/expected_ticket_lint.json | jq -s -c '<tests/assertions.jq>'
```

Python, once it is available (not run here):

```
python3 research/claude_architect/reports/CLA-324_scripts/cla324_reb_leg_rules.py --selftest
python3 -m unittest discover -s research/claude_architect/reports/CLA-324_scripts -p 'test_cla324*.py' -v
python3 research/claude_architect/reports/CLA-324_scripts/cla324_reb_leg_rules.py \
  --pool-joined research/claude_architect/reports/CLA-324_scripts/pool_1352_reb_joined.json \
  --out research/claude_architect/reports/CLA-324_scripts/shadow_cla324_legrules_2026-12-27.py.jsonl \
  --picks-out research/claude_architect/reports/CLA-324_scripts/shadow_cla324_picks_2026-12-27.py.jsonl
```

The script refuses an output path outside `research/claude_architect/reports/`.

## Stage R2 rules in one table

| Step | Rule |
|---|---|
| Price class | ask 0.96+ = A; 0.90 to 0.96 = B; 0.80 to 0.90 = C; under 0.80 = D; no ask = X |
| `p_rule` | A: min(ask, 0.97); B: 0.86; C: ask; D and X: null |
| Vetoes (any one gives `EXCLUDE`) | `V_NO_CEILING` side is not yes; `V_NOT_PROTECTED` YES leg off the protected series; `V_IN_PLAY` not flagged pre-game, or minutes to start at or below 0; `V_LISTED_OUT` injury status Out or the feed flag; `V_NO_QUOTE` bid or ask missing; `V_EMPTY_BOOK` bid under 0.30; `V_WIDE_QUOTE` ask minus bid above 6c; `V_BELOW_FLOOR_PRICE` class D |
| Demoting cautions | `C_INJURY_TAG` (any tag other than Not listed or Out), `C_LOW_MINUTES` (projected minutes under 20), `C_TEAM_CHANGED` |
| Notes that do not change the role | `C_B_BAND`, `N_NO_FEED`, `N_THIN_FEED`, `L_OPP_CRASH`, `L_CTW_HI`, `L_CTW_LO` |
| Role | vetoed: `EXCLUDE`; A: `ANCHOR`, or `ANCHOR_CHECK` with a demoting caution; C: `PRICED_FLOOR` or `PRICED_FLOOR_CHECK`; B: `LAST_RESORT` |
| Order and rank | role, then higher ask, then narrower quote, then ticker |
| Stage P deal | `ANCHOR` rows by rank, round-robin over 100x / 250x / 500x / 1000x with caps 6 / 6 / 8 / 8; `PRICED_FLOOR` rows the same way with caps 2 / 3 / 3 / 4; at most 2 per team and 3 per game inside each deal |

## Golden values (real data)

| Check | Value |
|---|---|
| Leg-rule rows / keys per row | 108 / 28 |
| Roles | ANCHOR 21, ANCHOR_CHECK 2, PRICED_FLOOR 28, PRICED_FLOOR_CHECK 1, LAST_RESORT 54, EXCLUDE 2 |
| Price classes | A 24, B 55, C 29 |
| Vetoes | `V_IN_PLAY` 2 (two legs of a game already under way at the snapshot) |
| Non-inert rows | 0 |
| Ticket replay, Dec 20 to Dec 26 | 110 tickets; rebounds block clean on 20; 34.97 expected by asks; 29.58 by `p_rule` |
| Kept subset (class A up to 8 + class C up to 4) | 72 tickets; 59 clean; 50.45 expected by `p_rule` |
| Tickets with no lint violation | 1 of 110 |
| Dec 26 forward table | 118 rows; 60 protected YES legs, 54 hits |

## Traps met

- **Asks averaged over null rows.** The first Dec 26 builder added a missing ask as zero and still counted the row, so mean asks were biased low (one leg showed 0.80 instead of 0.95) and every ask-band row of the first Dec 26 summary was wrong. `fwd_dec26_build.jq` counts only rows with an ask. Pass P08 in `passes.md` is marked superseded.
- **jq `//` treats `false` as missing.** `($x // default)` replaces `false` as well as `null`. The stages use it only on numbers and lists; a boolean field must be tested with `== null`.
- **Position-suffix tickers do not join the feed.** Tickers such as `DETKHUERTERSF`, `LACMSTRUSSF` and `CHADSCHRODERPG` end in a position code, not a jersey number, so the R1 test for digits after the prefix fails and the leg gets `N_NO_FEED` (4 of 108 legs).
- **Python `round` is banker's rounding.** 12.5 becomes 12 in Python and 13 in jq. The port has its own `jq_round`; the ticket fixture is built so that `meanA` lands on 12.5 tenths.
- **Number text in labels.** jq prints a number literal as it was written (`2.0` stays `2.0`). Pick labels match Python's `str` for the values in these files; a literal such as `0.90` would not.
- **Programs over about 10,000 characters are refused** in one Bash call, so each stage and the assertions ran as separate calls.

## Stage behaviours a reader might not expect

Found while porting. The saved stage programs were left unchanged; the Python port notes each choice.

| # | Stage | Behaviour | Shown by |
|---|---|---|---|
| 1 | P | An empty ladder stops the program: `add` over no legs is null, and null times 100 is an error. Any pool that cannot fill all four ladders fails. | probe with two anchors; the port returns `None` |
| 2 | T summary | Stops with a division error when no ticket dated Dec 26 has a kept leg, and when no ticket holds a NO leg. | probes with a Dec 25 ticket and with an empty NO list; fixture ticket `FIX_T3_C_OVER` alone |
| 3 | P | Team and game caps are applied inside the anchor deal and inside the priced-floor deal separately. A ladder can hold 2 anchors and 1 or more priced floors from one team. | probe: joint team count 3 on two ladders |
| 4 | P | No one-leg-per-player rule. Two rungs of one player can land on one ladder. | same probe: one player twice on the 100x ladder |
| 5 | P | A leg no ladder can take is dropped without a record. | probe: 9 same-team anchors, 8 dealt |
| 6 | R2 | `p_rule` and `price_class` are filled on `EXCLUDE` rows, including NO legs and unprotected legs, as if they were protected floors. | F14 (NO leg, class B, 0.86), F15 to F23 |
| 7 | R2 | A leg with no feed row is a full `ANCHOR`: no injury or minutes check was possible, and nothing demotes it. | F25 |
| 8 | R2 | A missing `minutes_to_start` passes when `pre` is true; a missing `pre` is vetoed. | F26; port test `test_in_play` |
| 9 | R2 | Class B has no check role: a B leg with a demoting caution is still `LAST_RESORT`. | F09 |
| 10 | R2 | `C_LOW_MINUTES` fires on projected minutes of 0, so a listed-out leg carries it as well. | F18, F28 |
| 11 | R2 | A leg with no ask sorts after every other excluded leg (its ask key is 0). | F21, rank 28 |
| 12 | R2 | `slate_date` and `pool_snapshot` are constants inside the program. | every row; the port takes them as arguments |
| 13 | R2 | The program redefines `has` with one argument, which hides the builtin inside it. | harmless here; rename before adding object tests |
| 14 | R1 | When two feed rows share a prefix (two players with the same initial and surname on one team), the first is taken silently. | not on this slate |
| 15 | T | Ticket legs with no ask or no grade are dropped before counting, so a ticket's rebounds count can be understated. | `FIX_T4_NULL_ASK` (n = 2 of 4 rows) |
| 16 | T | The kept subset breaks equal asks by input order. | stable in jq and in the port |

Rank is stable: the order key ends with the ticker, so ties need a duplicate ticker.
