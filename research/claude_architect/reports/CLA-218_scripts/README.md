# CLA-218 scripts: NFL-02 directional overthrows vs underthrows (shadow prototype)

Written 2026-12-27 (PT) in two sessions (03:10–03:25 and 06:58–07:20). Research only.
Report: `../cla-218_implementation_prototype_directional_overthrows_vs_underthro.md`.

## Files

| File | What it is |
|---|---|
| `overthrow_underthrow.py` | Prototype module and CLI (`build`, `shadow`, `backtest`). Reads nflverse play-by-play CSV(.gz), an optional charted label CSV, the nflverse games CSV and the CLA-128 rung-leg file. No database, no network, no trading call. `PROMOTED = False` is a constant. Session 2 added schema v2 (listed starter) and the consumer readers `load_shadow`, `index_shadow`, `row_is_pregame`, `kalshi_leg_context`, `dabble_leg_context`, `tag_legs`. |
| `test_overthrow_underthrow.py` | 50 unit tests on synthetic fixtures (43 from session 1, 7 from session 2). |
| `cla218_checks.py` | Session 2. Regenerates the report's ledger, flag test, fidelity checks, tail-total test, placed-leg tag, starter comparison, real-ticker test and known-starter sensitivity. Writes `checks_results.json`. |
| `cla218_coverage.py` | Session 2. Prints the coverage table, starter match rates, fold values and the reliability table quoted in the report. |
| `checks_results.json` | Output of `cla218_checks.py`. |
| `features_team_game.jsonl` | 2,166 team-games, 2023 to week 16 of 2026: as-of features for the expected starter (1,707 with a twin, 459 with no window). |
| `shadow_nfl02_upcoming.jsonl` | 20 shadow rows, schema `cla218.nfl02.v2`, for the 10 week-16 games that had not kicked off at 2026-12-27 15:10 UTC. |
| `wf_results.json` | Walk-forward output: pooled, by family and by class for `ou_deep`, `ur_deep`, `dir_deep`, `dir_all`, plus block persistence. |
| `verify_features_team_game.jsonl`, `verify_wf_results.json` | Scratch reruns from session 2, byte-identical to the two files above. Safe to delete (`rm` was refused in that session). |
| `verify_shadow.jsonl` | The schema v1 shadow rows exactly as session 1 published them (previous-game starter rule). Kept only for the v1-to-v2 comparison in the report; `load_shadow` rejects it by design. Safe to delete. |
| `__pycache__/` | Bytecode left by one run. Safe to delete. |

## How it was run

From the repository root. Python worked in both sessions; shell variables were refused, so paths are written out.

```
python3 -c "import sys,pytest; sys.dont_write_bytecode=True; sys.exit(pytest.main(['-q','-p','no:cacheprovider','research/claude_architect/reports/CLA-218_scripts/test_overthrow_underthrow.py']))"

python3 -B research/claude_architect/reports/CLA-218_scripts/overthrow_underthrow.py build \
  --pbp research/nfl_specialist/ns9_cos028/raw/play_by_play_2023.csv.gz \
        research/nfl_specialist/ns9_cos028/raw/play_by_play_2024.csv.gz \
        research/nfl_specialist/ns9_cos028/raw/play_by_play_2025.csv.gz \
        data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz \
  --out research/claude_architect/reports/CLA-218_scripts/features_team_game.jsonl

python3 -B research/claude_architect/reports/CLA-218_scripts/overthrow_underthrow.py shadow \
  --pbp <the same four files, freshest last> \
  --games data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv \
  --generated-at 2026-12-27T15:10:00Z \
  --out research/claude_architect/reports/CLA-218_scripts/shadow_nfl02_upcoming.jsonl

python3 -B research/claude_architect/reports/CLA-218_scripts/overthrow_underthrow.py backtest \
  --pbp <the same four files> \
  --legs research/claude_architect/reports/CLA-128_scripts/legs_all.jsonl \
  --out research/claude_architect/reports/CLA-218_scripts/wf_results.json

python3 -B research/claude_architect/reports/CLA-218_scripts/cla218_checks.py
python3 -B research/claude_architect/reports/CLA-218_scripts/cla218_coverage.py
```

Each command was run as one line in the session; the backslashes above are for reading.
Add `--labels <csv>` to `build`, `shadow` or `backtest` once a charted label file exists (contract in the report, section 6).

## Reading the shadow file from a consumer

```python
import overthrow_underthrow as ou
idx = ou.index_shadow(ou.load_shadow("shadow_nfl02_upcoming.jsonl"))   # raises on any bad row
ctx = ou.kalshi_leg_context("KXNFLPASSYDSPROT-26DEC27SFKC-SFBPURDY13-225", idx,
                            now_utc="2026-12-27T15:12:00Z")
# ctx["teams"][0]["flags"], ["status"], ["starter_changed"], ["pregame"]; ctx["is_prot"]; ctx["applies"]
ctx = ou.dabble_leg_context("401873153", "KC", idx, stat="receptions")
tagged = ou.tag_legs(graded_legs_df, features_df)                        # adds nfl02_flag
```

The returned object can only be logged. It has no field that changes a leg, a rung, a price or a stake.

## Golden values (2026-12-27)

- Tests: `50 passed`.
- Aimed attempts: 70,760 (2023: 19,185; 2024: 18,505; 2025: 18,287; 2026: 14,783).
- Touch classes: comp 45,799; inc_untouched 13,024; inc_reach 7,467; inc_hit 2,878; int 1,592.
- Text labels: over 9, under 2, throwaway 86 (none after 2024).
- Legs: 51,489 loaded, 47,080 with a twin, 37,970 test legs in 60 season-weeks.
- Pooled Brier: control 0.07915; `ou_deep` 0.07918; `ur_deep` 0.07915; `dir_deep` 0.07916; `dir_all` 0.07921.
- Tail legs: 703 games, 9,392 test legs, control Brier 0.10441; feature changes +0.00001, +0.00013, +0.00004, +0.00008.
- Known-starter sensitivity: 36,846 test legs, control Brier 0.07876; feature changes 0.00000, +0.00001, +0.00002, +0.00007.
- Real tickers: 266 looked up, 229 player-team matches, 37 game scope, 0 mismatches, 0 unresolved.
- Shadow file: 20 rows, 16 `OK_TWIN_ONLY`, 4 `NO_HISTORY`, 6 flags, 5 rows with `starter_changed=true`.

## Traps

- The 2026 play-by-play was pulled 2026-12-26 10:28 PT; the two games that kicked off later that day are not in it.
  `upcoming_shadow` skips any game whose kickoff is not after `--generated-at`.
- `home_qb_id` / `away_qb_id` in the games file are filled for the next two weeks of unplayed games. For played games they
  hold the man who started, so using them in a backtest is a look-ahead (that is why `known_starter_sensitivity` is labelled
  a sensitivity check). Only `upcoming_shadow` uses them.
- A feature frame round-tripped through pandas turns a missing `expected_qb_id` into NaN; `make_shadow_row` normalises it.
- `qb_hit` is broader than PFF "hit as threw" (543 vs 161 for the same 35 quarterbacks in 2026).
- About 44-51% of `inc_untouched` plays are throwaways or drops by PFF's counts, so the class is not "overthrows".
- The PFF join in `cla218_checks.py` keys on first initial plus surname; session 1 used an unsaved join and got slightly
  different play counts (2,312 vs 2,296 untouched incompletions).
- One shell command of about 20,000 characters is refused by the runner; make file changes with the editor instead of a long heredoc.
