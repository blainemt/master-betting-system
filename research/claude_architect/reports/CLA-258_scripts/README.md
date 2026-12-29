# CLA-258 scripts: MLB-04 quick-hook index prototype

Report: `../cla-258_implementation_prototype_manager_third_time_through_quick_ho.md`. Shadow only: nothing here places, sizes or vetoes a leg.

## Files

| File | Purpose |
|---|---|
| `qh3_index.py` | Library and command line: start labels, as-of state, index, team rank, flags, shadow row, validator, leg annotator |
| `test_qh3_index.py` | 53 unit tests |
| `run_qh3_walkforward.py` | Existence, mechanism, model-leg and real Kalshi leg tests; writes `out/wf_results.json` and the extracts |
| `summarize_results.py` | Prints the report's figures from `out/wf_results.json` |
| `fixtures/` | Demo probables CSV for a 2027 slate; header-only manager table template |
| `run_cla168_asis/` | Output of the CLA-168 script run unchanged |
| `out/` | Shadow rows, state, cuts, per-start features, leg extract, summaries |

## Run order (from the repository root)

```sh
S=research/claude_architect/reports/CLA-258_scripts
python3 -m pytest -q $S/test_qh3_index.py -p no:cacheprovider
python3 $S/qh3_index.py build --src research/freebuff_runs/fbq529_work --out $S/out
python3 $S/run_qh3_walkforward.py --src research/freebuff_runs/fbq529_work --out $S/out
python3 $S/summarize_results.py > $S/out/summary_rerun.txt
cmp $S/out/summary.txt $S/out/summary_rerun.txt && echo IDENTICAL
python3 $S/qh3_index.py slate --state $S/out/state_final.json --cuts $S/out/cuts_through_2026.json \
        --probables $S/fixtures/probables_demo_2027-04-01.csv --date 2027-04-01 --out $S/out
```

Last full run, 2026-12-27 08:35 PT: 53 passed; 19,174 starts; 4,802 shadow rows for 2026; summary identical to the earlier run.

## Inputs (read-only)

`research/freebuff_runs/fbq529_work/box_starters_2023..2026.parquet`, `games_2023..2026.parquet`, `kalshi_k_quotes.parquet`. No database is opened.

## Housekeeping

Two superseded files are safe to delete; the session's permissions refused the deletion:

- `out/kalshi_k_legs_2026.jsonl` (72 MB): every leg at every price, without `gate_key`. The kept extract is `out/kalshi_k_legs_2026_85c_plus.jsonl`.
- `out/qh_starts.jsonl` (39 MB): JSONL twin of an earlier build of `out/qh_starts.parquet`.

`__pycache__/` can also go.

## Manager table

None is on disk, so every row is keyed on team (`mgr_source = "team_proxy"`). To key on managers, fill `fixtures/managers_template.csv` (`team_id, manager_id, from_date, to_date`, inclusive ISO dates) and pass `--managers` to `build` and `slate`.
