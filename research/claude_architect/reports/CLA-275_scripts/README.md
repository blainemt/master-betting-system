# CLA-275 source-status prototype

Shadow-only research code. Everything here was executed with `python3` on 2026-12-27 (09:35–09:55 AM PT).
No database was opened; inputs are JSON/JSONL extracts and the tracker's JSONL files.
`R` = repo root, `S` = `research/claude_architect/reports`.

## Files

| File | What it is |
|---|---|
| `source_status.py` | The prototype: `leg_status`, `player_labels`, `ticket_verdict`, `slip_summary`, `grade`, `feed_status`, `scout_rows`, CLI (`shadow`, `scout`) |
| `test_source_status.py` | 22 unit tests (`python3 -m pytest -q -p no:cacheprovider S/CLA-275_scripts/test_source_status.py`) |
| `backtest_source_status.py` | Walk-forward replay; writes `res_backtest.json` |
| `parity_cla272.py` | Row-by-row comparison with CLA-272's executed jq sidecar; writes `res_parity_cla272.json` |
| `forward_register.py` | Builds today's shadow files and freezes the forward-test numbers |
| `show_results.py` | Prints blocks of a result file (`show_results.py res_backtest.json placed.by_gate`) |
| `res_backtest.json` | All tables of report section 5 |
| `res_parity_cla272.json` | Parity result: 32,773 rows, 0 field mismatches |
| `shadow_leg_status_2026-12-27.jsonl` | 1,310 leg rows, schema `cla275.source_status.leg.v1`, as of 17:53:55 UTC |
| `shadow_feed_status_2026-12-27.json` | 24 feed rows, schema `cla275.source_status.feed.v1` |
| `forward_test_2026-12-27.json` | Frozen forward test (293 legs, 271.32 predicted hits) |
| `scout_source_status.jsonl` | 46 rows, schema `cla275.source_status.scout.v1` (three discovery runs) |

## Commands (absolute paths; one `cd` at most per command in this runner)

```
python3 S/CLA-275_scripts/backtest_source_status.py S/CLA-182_scripts S/CLA-209_scripts R/research/forward_tracker/runs.jsonl S/CLA-275_scripts/res_backtest.json
python3 S/CLA-275_scripts/parity_cla272.py S/CLA-182_scripts S/CLA-272_scripts R/research/forward_tracker/runs.jsonl S/CLA-275_scripts/res_parity_cla272.json
python3 S/CLA-275_scripts/forward_register.py R 2026-12-27 S/CLA-272_scripts/shadow_source_status_2026-12-27.jsonl
python3 S/CLA-275_scripts/source_status.py shadow --slate 2026-12-28 --asof 2026-12-28T15:00:00-08:00 --log R/research/forward_tracker/log.jsonl --runs R/research/forward_tracker/runs.jsonl --out <dir> --predictions R/data/predictions --snapshots R/research/availability/snapshots
python3 S/CLA-275_scripts/source_status.py scout --dir R/research/discovery --out <file>
```

## Inputs

- `S/CLA-182_scripts/q.jsonl` (220,855 tracker quotes, slim), `legs.jsonl` (results, voids through Dec 25).
- `S/CLA-209_scripts/asof.jsonl` (outcomes incl. Dec 26), `pj.jsonl` (4,711 placed legs with placement time).
- `research/forward_tracker/runs.jsonl` (383 logger runs), `log.jsonl` (today's slate only, streamed by date code).
- `S/CLA-272_scripts/shadow_hist_t60.jsonl` and `shadow_source_status_2026-12-27.jsonl` (parity reference).

## Check values

- Tests: 22 passed.
- Panel sizes: 27,723 / 31,060 / 32,322 graded legs with a quote at tip − 180 / − 60 / − 10 min.
- Tip − 60: ALLOW 29,716, REQUOTE 1,188, BLOCK 156.
- NBA player-games at tip − 60 (player-level label): listed 47 with 17 voids, unlisted 1,334 with 13 voids (same as CLA-272).
- Placed legs: 4,711; BLOCK 229 (hit 0.8472, ask 0.8925).

## Traps

- A leg's start time can change between tracker rows (50 legs). `leg_status` uses the start time on the row in force at the decision time; the replay sets its checkpoints from the last row's start time.
- jq rounds ages half away from zero, Python rounds half to even: ages differ by one rounding step on about 8% of rows. The parity script allows 0.1 min and 0.01 h.
- `REQUOTE` and `NO_COVERAGE` carry no hit-rate signal (section 5.6, 5.8); do not use them as vetoes.
- In this runner: a command with two `cd` calls, a heredoc holding braces next to quotes, and `sed -E 's///'` in a pipe were refused; use the Write tool for scripts and absolute paths.
