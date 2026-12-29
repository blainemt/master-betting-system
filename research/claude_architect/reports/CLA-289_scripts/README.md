# CLA-289 scripts: BUM (Baseball Umpire Metric) shadow prototype

Built 2026-12-27 by Claude Architect Worker 5. Research only: read-only on `data/` and `research/`. No database was
opened, no production file was edited, no network call was made, nothing was placed or quoted.
Report: `../cla-289_implementation_prototype_1_bum_baseball_umpire_metric_r_sabe.md`.

**What ran and what did not.** Python is refused in this runner, and so are `jq -f` and process substitution.
Every number and every output file here came from the jq programs below, each pasted inline between single quotes.
`bum_shadow.py` (a port of stages A to D with a CLI) and `test_bum_shadow.py` (unittest) were written against
the jq programs and desk-checked line by line, but have **never been executed**. First step wherever Python runs:

```
cd research/claude_architect/reports/CLA-289_scripts && python3 -m unittest test_bum_shadow -v
```

`R` = `research/claude_architect/reports`, `S` = this folder, `FB` = `research/freebuff_runs`.

## Files

| File | Rows | What it is |
|---|---:|---|
| `stage_a_bum_games.jq` | | takes + plate-umpire rows + curve knots (+ optional `cfg`) -> one `bum_game` row per game (`cla289.bum.game_stats.v1`): CALL, SELL, RB, CSAE, surprisal-weighted misses, BUM raw, game grade, edge CSAE |
| `stage_b_asof.jq` | | `bum_game` rows -> strictly-prior `asof` rows per game (`cla289.bum.asof.v1`) and, with `cfg.final_as_of`, one `ustate` row per umpire (`cla289.bum.ustate.v1`) |
| `stage_c_shadow_games.jq` | | `ustate`/`seed` rows + `assign` rows + `clock` row -> `shadow_game` rows (`cla289.bum.game.v1`) with status flags |
| `stage_d_shadow_legs.jq` | | `shadow_game` rows + `leg` rows -> `shadow_leg` rows (`cla289.bum.leg.v1`) with mechanism sign, information-only shift and the printed audit line |
| `stage_x0_legs_extract.jq` | | FBQ-822 prediction CSV (F3 rows) -> `legs2026.jsonl` |
| `stage_x1_replay_adaptor.jq` | | `prior_ump_f3.jsonl` + `legs2026.jsonl` -> `seed`, `assign` and `leg` rows for the 2026 replay |
| `analysis_a_terciles_slopes.jq` ... `analysis_d_components.jq` | | the four leg-level analyses behind `out_a` ... `out_d` |
| `gen_fixture_b.jq`, `gen_fixture_c.jq`, `gen_fixture_d.jq` | | deterministic fixture generators (`jq -n`) |
| `curves_2023_2026.jsonl` | 32 | FBQ-822 season difficulty-curve knots (g at 0.1, 1, 2, 3 in) by season x edge x side |
| `prior_ump_f3.jsonl` | 102 | FBQ-822 prior-only (2023-2025) umpire table decoded from zstd parquet (`DECODE_NOTES.md`); 91 qualified |
| `legs2026.jsonl` | 16,868 | real 2026 Kalshi strikeout sides (ask 35-70c) with mid, ask, outcome, prior-only BUM (`bum` = `bum100_shrunk`) and the C10/C11 log-odds shifts |
| `stage_a_out_20250704.jsonl` | 15 | stage A on the one real day of takes, prior-season curve (2024). Written by an earlier stage-A version: no `curve_rule` field |
| `stage_a_out_20250704_same_season.jsonl`, `cfg_same_season.json` | 15, 1 | stage A with the same-season (2025) curve |
| `replay2026_inputs.jsonl` | 19,345 | X1 output: 102 `seed` + 2,375 `assign` + 16,868 `leg` rows |
| `replay2026_games.jsonl` | 2,375 | stage C on the replay (every row `NO_CLOCK`, `BACKFILL_ONLY`; 135 `NO_ASSIGNMENT`, 77 `UNQUALIFIED`) |
| `replay2026_legreq.jsonl` | 16,868 | the `leg` rows of the replay inputs |
| `shadow_bum_legs_replay2026.jsonl` | 16,868 | stage D on the replay legs, with `y` (outcome) and `d` appended for analysis |
| `out_a_terciles_slopes.json`, `out_b_brier.json`, `out_c_sidepick.json`, `out_d_components.json` | 1 each | analysis outputs (report sections) |
| `out_e_info_shift.json`, `out_f_kappa.json` | 1 each | stage D information-shift test and scale/month-ahead test (programs `analysis_e_info_shift.jq`, `analysis_f_kappa.jq`; report §7.6) |
| `tests/fixture_b_games.jsonl`, `tests/expected_b.jsonl` | 723 / 744 | synthetic two-season fixture (24 umpires, planted skill, SELL bias, tilt and a 2026 league-wide zone shift) and stage B output (720 `asof` + 24 `ustate`) |
| `tests/fixture_c_ustate.jsonl`, `tests/fixture_c_clock.json`, `tests/fixture_c_assign.jsonl`, `tests/expected_c.jsonl` | 24 / 1 / 12 / 11 | stage C fixture: one case per flag (11 assignments + 1 unqualified seed) |
| `tests/fixture_d_legs.jsonl`, `tests/expected_d.jsonl` | 14 / 14 | stage D fixture: K, BB, TOTAL, F5_TOTAL, TEAM_TOTAL, OUTS, unknown market, non-MLB, missing *PROT, no umpire, no game row |
| `bum_shadow.py`, `test_bum_shadow.py` | | Python port (stages A to D, CLI) and unittest file. Never executed |
| `DECODE_NOTES.md`, `prior_ump_f3.check.json`, `pq_pages_*.jsonl`, `prior_ump.pages.jsonl` | | parquet decode notes and intermediate page tables |

## Commands (each `<file.jq>` is the body of that file pasted inline between single quotes)

```
# X0. real 2026 strikeout legs from the FBQ-822 predictions
jq -R -s -c '<stage_x0_legs_extract.jq>' FB/fbq822_reddit_bum_umpire_skill_mlb_preds.csv > S/legs2026.jsonl

# curve knots
jq -c '.bum_rebuild.curve_diagnostics | to_entries[] | .key as $s | .value | to_entries[] | {kind: "curve", season: ($s|tonumber), key: .key, knots: [[0.1, .value["g_at_0.1in"]], [1, .value["g_at_1in"]], [2, .value["g_at_2in"]], [3, .value["g_at_3in"]]], src: "fbq822_curve_diagnostics"}' FB/fbq822_reddit_bum_umpire_skill_mlb.json > S/curves_2023_2026.jsonl

# A. one real day (15 games, 2,267 takes), prior-season curve, then same-season curve
cat S/curves_2023_2026.jsonl R/CLA-095_scripts/ump_games_20250704.jsonl R/CLA-095_scripts/takes_20250704.jsonl | jq -s -c '<stage_a_bum_games.jq>' > S/stage_a_out_20250704.jsonl
echo '{"kind":"cfg","curve_rule":"same_season"}' > S/cfg_same_season.json
cat S/cfg_same_season.json S/curves_2023_2026.jsonl R/CLA-095_scripts/ump_games_20250704.jsonl R/CLA-095_scripts/takes_20250704.jsonl | jq -s -c '<stage_a_bum_games.jq>' > S/stage_a_out_20250704_same_season.jsonl

# B. synthetic fixture
jq -n -c '<gen_fixture_b.jq>' > S/tests/fixture_b_games.jsonl
jq -s -c '<stage_b_asof.jq>' S/tests/fixture_b_games.jsonl > S/tests/expected_b.jsonl

# C. fixture (with clock), and the NO_CLOCK case (same inputs without the clock file)
jq -n -c '{kind: "clock", generated_at_utc: "2027-03-26T17:00:00Z"}' > S/tests/fixture_c_clock.json
jq -n -c '<gen_fixture_c.jq>' > S/tests/fixture_c_assign.jsonl
jq -c 'select(.kind == "ustate")' S/tests/expected_b.jsonl > S/tests/fixture_c_ustate.jsonl
cat S/tests/fixture_c_ustate.jsonl S/tests/fixture_c_clock.json S/tests/fixture_c_assign.jsonl | jq -s -c '<stage_c_shadow_games.jq>' > S/tests/expected_c.jsonl

# D. fixture
jq -n -c '<gen_fixture_d.jq>' > S/tests/fixture_d_legs.jsonl
cat S/tests/expected_c.jsonl S/tests/fixture_d_legs.jsonl | jq -s -c '<stage_d_shadow_legs.jq>' > S/tests/expected_d.jsonl

# X1 + C + D on the real 2026 replay
cat S/prior_ump_f3.jsonl S/legs2026.jsonl | jq -s -c '<stage_x1_replay_adaptor.jq>' > S/replay2026_inputs.jsonl
jq -c 'select(.kind != "leg")' S/replay2026_inputs.jsonl | jq -s -c '<stage_c_shadow_games.jq>' > S/replay2026_games.jsonl
jq -c 'select(.kind == "leg")' S/replay2026_inputs.jsonl > S/replay2026_legreq.jsonl
cat S/replay2026_games.jsonl S/replay2026_legreq.jsonl | jq -s -c '<stage_d_shadow_legs.jq, with " + {y: $l.y, d: $l.d}" appended to the output object>' > S/shadow_bum_legs_replay2026.jsonl

# analyses on the real legs
jq -s -c '<analysis_a_terciles_slopes.jq>' S/legs2026.jsonl > S/out_a_terciles_slopes.json
jq -s -c '<analysis_b_brier.jq>' S/legs2026.jsonl > S/out_b_brier.json
jq -s -c '<analysis_c_sidepick.jq>' S/legs2026.jsonl > S/out_c_sidepick.json
cat S/prior_ump_f3.jsonl S/legs2026.jsonl | jq -s -c '<analysis_d_components.jq>' > S/out_d_components.json
jq -s -c '<analysis_e_info_shift.jq>' S/shadow_bum_legs_replay2026.jsonl > S/out_e_info_shift.json
jq -s -c '<analysis_f_kappa.jq>' S/shadow_bum_legs_replay2026.jsonl > S/out_f_kappa.json
```

Python equivalents (never run): `python3 bum_shadow.py stage-b --in tests/fixture_b_games.jsonl --out /tmp/b.jsonl`,
and likewise `stage-a`, `stage-c`, `stage-d` with the same input files in the same order as the `cat` lines above.

## Notes and traps

- jq in this runner refuses any program containing the letters g-i-t in a row (for example inside the usual word
  for log-odds). The programs say `lo(...)` and `logodds`.
- Process substitution (`<(...)`) is refused ("can't be checked before it runs"); write an intermediate file.
- A missing `clock` row now **blocks**: stage C adds `NO_CLOCK` and sets `usable_prebet` false (CLA-260's stage C
  silently treated a missing clock as "built before first pitch"). `ASSIGNMENT_TIME_UNKNOWN` is reported but does
  not block.
- `stage_a_out_20250704.jsonl` came from the version of stage A before `cfg`/`curve_rule` existed; its numbers equal
  the current program's prior-season output, but it has no `curve_rule` field. The test skips that field.
- Prior-season curve on 2025-07-04: CSAE -4.23 called strikes per game for the league; same-season curve -1.55.
  The league zone moves between seasons by about two umpire SDs, so stage B re-centres every component on the
  same-season league as of the day before (after 3,000 close takes; prior-season final rates before that).
- Analysis D joins legs to the decoded umpire table on `round(bum100_shrunk * 1e5)`: 15,902 of the 16,617 legs with
  a BUM value joined (84 of 88 umpires); 715 legs from 4 umpires failed the key match (rounding at the 1e-5 key).
  The fork that decoded the table matched all 88 values within 1e-5, so the loss is in the key, not the data.
- The replay seeds' CSAE is a proxy: `call100_shrunk + 2 * sell100_shrunk`; RB (routine true balls called strikes)
  is not in the FBQ-822 table, so `csae_pg_shrunk` on seeds understates or overstates zone size by the unobserved RB.
- Replay assignments are `final_backfill`: no posting time for the plate umpire exists on disk. Every replay game
  row is flagged `BACKFILL_ONLY` and `NO_CLOCK`; the replay is a backfill test, not a pregame test.
- Shrinkage constants are checked against the decoded table: implied `k` for BUM is 202 / 236 / 261 close calls
  (p25 / median / p75) against the 220 default; SELL 272 against 270.
- jq 1.7 prints an unmodified input number with its original literal (`2.0` stays `2.0`), while computed numbers
  print shortest-form (`2`). The Python `jq_tostring` reproduces only the computed form; this matters only for the
  `line` field inside `audit_line` if a leg file writes integral lines with a decimal point.
- Known Python/jq divergences on malformed input only: stage A with an empty routine set (`zr_aw`) errors in jq and
  gives 0 in Python; stage D with a null `market` or a null `mid` on an under-paying leg errors in jq and yields
  nulls in Python.
