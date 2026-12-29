# CLA-246 scripts: NHL referee whistle rate, shadow prototype

Built 2026-12-27 by Claude Architect Worker 5. Read-only on `data/` and `research/`. Report:
`../cla-246_implementation_prototype_referee_whistle_rate.md`.

**What ran and what did not.** Python is refused in this runner (`python3 -c "print(1)"` needs approval), and so
is `jq -f`. Every number and every output file here came from the jq programs below, pasted inline between
single quotes. `nhl_ref_whistle.py` and `test_nhl_ref_whistle.py` are a port of those programs and have **never
been executed**. First step wherever Python runs: `python3 -m unittest test_nhl_ref_whistle -v` from this folder.
No database was opened, no production file was edited, no network call was made.

`R` = `research/claude_architect/reports`, `S` = this folder.

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a1_pbp.jq` | | NHL play-by-play JSON -> result row: penalties, penalty minutes, estimated power-play chances |
| `stage_a2_rightrail.jq` | | right-rail slim JSON -> referees, official power-play chances, penalty minutes |
| `stage_a3_assemble.jq` | | history + overtime flags + results + right-rail + pregame crews -> one game row per finished game |
| `stage_b_rater.jq` | | game rows -> as-of index per game, per-date snapshots, final state |
| `stage_c0_context.jq` | | `research/context/<date>.json` -> pregame NHL crew rows (alias applied) |
| `stage_c_shadow_games.jq` | | snapshots + pregame crews + clock -> shadow game rows, `cla246.nhl_ref_whistle.game.v1` |
| `stage_d_shadow_legs.jq` | | shadow game rows + leg requests -> shadow leg rows, `cla246.nhl_ref_whistle.leg.v1` |
| `build_leg_requests.jq` | | Dec 26 leg requests from tracker legs, box scores and role labels |
| `res26.jsonl` | 600 | stage A1 on `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (2026-27 to Dec 22) |
| `rr_all.jsonl` | 4,355 | stage A2 on `research/context/ref_history/nhl_rightrail_slim/*.json` (2023-24 to Nov 28 2026). Built before the alias line was added to A2; the aliased key does not occur in it |
| `ot_hist.jsonl` | 4,535 | overtime flag per game from `R/CLA-084_scripts/feat.jsonl` |
| `pregame_crews_nhl.jsonl` | 87 | stage C0 on `research/context/2026-12-*.json` (11 slates, Dec 8 to Dec 26) |
| `games_all.jsonl` | 4,535 | stage A3: 3,935 history games, 600 of 2026-27 (419 right-rail crews, 76 pregame crews, 105 without a crew) |
| `ref_asof.jsonl` | 4,535 + 40 + 1 | stage B: game rows, last 40 snapshots (Nov 11 to Dec 22), state as of Dec 22 |
| `clock_run.json` | 1 | `{kind: "clock", generated_at_utc}` |
| `shadow_ref_games_dec2026.jsonl` | 87 | **shadow game rows** for every pregame crew, Dec 8 to Dec 26 (60 keys) |
| `shadow_ref_games_2026-12-26.jsonl` | 11 | the Dec 26 slate (latest context snapshot on disk) |
| `box_dec26.jsonl` | 11 | Dec 26 finals and skater lines from `data/raw/nhl_box/2026020601..611.json` |
| `leg_requests_2026-12-26.jsonl` | 299 | real Kalshi NHL points legs of Dec 26 with last pregame quote, role label, box-score grade |
| `shadow_ref_legs_2026-12-26.jsonl` | 299 | **shadow leg rows** (47 keys); `outcome` carried through for the replay |
| `nhl_ref_whistle.py`, `test_nhl_ref_whistle.py` | | Python port and 35 unittest methods. Never executed |
| `tests/fixture_a1_pbp.jsonl`, `expected_a1.jsonl` | 3 / 3 | synthetic games: coincident minors, double minor, fight, misconduct, penalty shot, overtime, shootout |
| `tests/fixture_a2_rightrail.jsonl`, `expected_a2.jsonl` | 3 / 3 | right-rail rows: normal, aliased and apostrophe names, one-referee row |
| `tests/fixture_b_games.jsonl`, `expected_b.jsonl` | 8 / 10 | toy games over two seasons (duplicate, unfinished, no-crew, unknown referee) -> 6 games, 3 snapshots, state |
| `tests/fixture_c_inputs.jsonl`, `expected_c.jsonl` | 13 / 10 | clock, two snapshots, ten pregame crews covering every status and flag |
| `tests/fixture_d_legs.jsonl`, `expected_d.jsonl` | 10 / 10 | leg requests: Kalshi YES and NO, Dabble, total, spread, unknown role, unrated crew, missing game |

## Commands (each `<...>` is the body of the named `.jq` file pasted inline)

```
# A1. results from play-by-play
cat research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json | jq -c '<stage_a1_pbp.jq>' > S/res26.jsonl
# A2. referees and official power-play chances
cat research/context/ref_history/nhl_rightrail_slim/*.json | jq -c '<stage_a2_rightrail.jq>' > S/rr_all.jsonl
# overtime flags for the history seasons
jq -c 'select(has("lm")) | {src: "ot", gid: (.gid|tostring), ot: (.ot // false)}' R/CLA-084_scripts/feat.jsonl > S/ot_hist.jsonl
# C0. pregame crews
cat research/context/2026-12-*.json | jq -c '<stage_c0_context.jq>' > S/pregame_crews_nhl.jsonl
# A3. one game table
cat R/CLA-148_scripts/nhl_g.jsonl S/ot_hist.jsonl S/res26.jsonl S/rr_all.jsonl S/pregame_crews_nhl.jsonl \
  | jq -s -c '<stage_a3_assemble.jq>' > S/games_all.jsonl
# B. as-of rater
jq -s -c '<stage_b_rater.jq>' S/games_all.jsonl > S/ref_asof.jsonl
# C. shadow game rows
jq -n -c '{kind: "clock", generated_at_utc: (now | floor | todate)}' > S/clock_run.json
cat S/ref_asof.jsonl S/pregame_crews_nhl.jsonl S/clock_run.json | jq -n -c '<stage_c_shadow_games.jq>' > S/shadow_ref_games_dec2026.jsonl
# leg requests for one slate, then D. shadow leg rows
grep -h "26DEC26" R/CLA-060_scripts/ft_legs.jsonl | cat S/box_dec26.jsonl R/CLA-156_scripts/sk_all.jsonl - \
  | jq -s -c '<build_leg_requests.jq>' > S/leg_requests_2026-12-26.jsonl
cat S/shadow_ref_games_2026-12-26.jsonl S/leg_requests_2026-12-26.jsonl | jq -n -c '<stage_d_shadow_legs.jq>' > S/shadow_ref_legs_2026-12-26.jsonl
```

Leg request layout: `{src: "leg", leg_key, ticket_id, platform ("kalshi" | "dabble"), game_key or event_id (ESPN),
market, side ("yes" | "no" | "over" | "under" | "more" | "less"), player, player_id, rung, ticker,
pp_role ("pp1" | "pp2" | "none" | null), p_base, ask, bid, quote_ts}`.

## Golden values

| Check | Value |
|---|---|
| Stage A1 vs official count | 419 games with both: correlation 0.986, exact in 358 (85.4%), within one in 417 (99.5%), mean 6.06 vs 6.13; penalty minutes equal in 419 of 419 |
| Stage B vs `R/CLA-156_scripts/nhl_ref.jsonl` | 4,354 games to Nov 28 2026: index identical (largest gap 0) |
| Stage B, 2026-27 | 600 games, 495 with a crew, 485 rated (76 of them pregame crews, Dec 8 to Dec 22) |
| State as of Dec 22 | 46 referees, 42 with 30+ effective games, rating SD 0.150 chances per 60 |
| Stage C | 87 rows, all `RATED` and `usable_prebet`; 8 `HIGH_WHISTLE`, 21 `LOW_WHISTLE`; replica of the deployed veto fires on 13 and has no production index on 10 |
| Stage C before the alias | 82 rated, 5 `CREW_UNRATED`: every one a T.J. Luxmore game |
| Stage D, Dec 26 | 299 rows: 44 headwind, 107 tailwind, 148 neutral; 7 `prot_required`; 292 graded from the box |
| Fixtures | hand values in report section 9 equal the golden rows |

## Traps

- The pregame source writes "T.J. Luxmore"; the NHL API writes "Thomas John Luxmore". Without the alias in
  `stage_c0_context.jq` the referee starts from zero games and his crews are unrated. Watch `UNKNOWN_REF`.
- Score a pregame crew with the latest snapshot dated strictly before the slate (`baseline_asof`), never the end state.
- Two ages are reported: `baseline_age_days` (league and team terms, which learn from every game) and
  `ref_state_age_days` (referee ratings, which learn only from games with a crew). `STATE_STALE` keys on the second.
- A chained command of about 13,000 characters was refused as over-length; keep one stage per call.
- `jq` precedence: `map(f) | add / (map(g) | length)` divides by the length of the sum; bind the list first.
- A threshold cell is not a finding. The high-whistle cell was 9 points under its ask on Dec 8 to 18 (104 legs,
  5 games) and 3 points over on Dec 26 (51 legs, 2 games).

## Timing

About 25 minutes of wall clock and roughly 50 tool turns. The play-by-play pass over 600 files takes under a minute.
