# CLA-308 scripts: MLB-04 follow-through (short-start floor exit risk)

Report: `../cla-308_implementation_prototype_follow_through_on_report_cla_258_im.md`. Follows CLA-258 (`../CLA-258_scripts/`), whose library is imported and not modified. Shadow only: nothing here places, sizes, vetoes or re-prices a leg.

## Files

| File | Purpose |
|---|---|
| `floor_exit_risk.py` | Library and command line: as-of state, team short-start rate and rank, top-six flag, decomposition features, shadow row, validator, leg annotation, post-mortem table, `update` and `slate` commands |
| `forward_gate.py` | Evaluator for the gate CLA-258 froze (F1–F4) plus the two team-level checks added here (F1b, F1c); refuses to call the 2026 discovery season a forward result |
| `run_floor_risk_walkforward.py` | Parity, mechanism, box-file floor tests, Kalshi replay, permutation, decomposition, mediation; writes everything in `out/` |
| `summarize_results.py` | Prints the report's figures from `out/results.json` |
| `test_floor_exit_risk.py` | 52 unit tests (synthetic fixtures, the real files, the saved outputs) |
| `fixtures/probables_demo_2027-04-01.csv` | Input example for the `slate` command |

## Run order (from the repository root)

```sh
S=research/claude_architect/reports/CLA-308_scripts
python3 $S/run_floor_risk_walkforward.py
python3 $S/summarize_results.py > $S/out/summary.txt
python3 -m pytest -q $S/test_floor_exit_risk.py -p no:cacheprovider
python3 $S/floor_exit_risk.py slate --state $S/out/state_final.json --constants $S/out/frozen_constants.json \
        --probables $S/fixtures/probables_demo_2027-04-01.csv --date 2027-04-01 --out $S/out
# season use (2027): after each day's games, then before each slate, then at the two checkpoints
python3 $S/floor_exit_risk.py update --state STATE.json --starts finished_starts.csv --out-state STATE.json
python3 $S/forward_gate.py --legs graded_legs_2027.jsonl --season 2027 \
        --pooled-prior $S/out/kalshi_k_gate_legs_2026.jsonl --team-table team_table_2027.json \
        --constants $S/out/frozen_constants.json
```

Last full run, 2026-12-27 15:00 PT: 19,174 starts; 3,399 gate legs and 7,375 placebo legs; 52 tests passed; five runs gave the same figures (`out/summary_prev.txt` is an earlier run's printout; it differs from `summary.txt` only by fields added afterwards).

## Outputs (`out/`)

| File | Content |
|---|---|
| `results.json`, `summary.txt` | Every figure in the report |
| `frozen_constants.json` | Mean and SD of `u_short10` (2023–2026 starts), top six of 30, 85c, 5c. Do not refit |
| `state_final.json` | State through 2026-09-27: the input for the first 2027 slate |
| `team_short_open_2027.jsonl` | Opening rate, rank and flag for each of the 30 teams |
| `shadow_mlb04b_2026.jsonl` | 4,802 shadow rows for 2026 with the result block filled |
| `shadow_mlb04b_20270401.jsonl` | Three rows from the `slate` command on a made-up 2027 slate |
| `kalshi_k_gate_legs_2026.jsonl` | 10,774 graded annotations: 3,399 gate legs (YES floors) and 7,375 placebo legs (NO ceilings); the pooled-prior input for 2027 |
| `team_table_2026.json` | As-of `u_short10` for 30 teams on 184 dates (permutation input) |
| `test_ledger.jsonl` | The 110 test statistics computed in this brief |

## Inputs (read-only)

`research/freebuff_runs/fbq529_work/box_starters_2023..2026.parquet`, `games_2023..2026.parquet`, `kalshi_k_quotes.parquet`, and `../CLA-258_scripts/out/qh_starts.parquet` for the parity check. No database is opened.
