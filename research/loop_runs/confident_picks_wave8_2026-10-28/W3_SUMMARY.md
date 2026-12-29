# Worker 3: offline confident-board rebuild

Implemented `scripts/confident_picks_rebuild.py`; existing rebuild behavior is unchanged.

The CLI reads the latest supported frozen lists for the requested slate, stamps copies using the shared confirmed NBA/NHL lineup validators and an explicit recorder connection, rebuilds cached placeable candidates, applies unchanged placeable gates, and runs the existing bounded HC paper scan. Frozen originals are never updated. The previous placeable board is excluded as an input to avoid feeding a rebuild its own output.

The report contains `admitted_legs`, `paper_tickets`, lineup change counts, source versions, cached coverage counts, placeable diagnostics, and separate model/admission/HC/ticket failure counters. Quotes remain historical evidence. An empty admitted board is a valid result; admission thresholds are never relaxed.

## Blaine's routines

Run from the repository root using the environment's Python (here `python3`):

```bash
python3 scripts/confident_picks_rebuild.py --date 2026-10-28
python3 scripts/confident_picks_rebuild.py --date 2026-10-28 --dry-run
python3 scripts/confident_picks_rebuild.py --date 2026-10-28 --write-placeable
```

Default output: `research/cal89/confident_board_DATE.json`, atomically replaced. Default slate date uses America/Los_Angeles. `--db`, `--recorder-db`, `--output-dir`, and `--pool-limit` support isolated caches and test runs. Missing master DB fails without creating it; missing recorder cache leaves lineup evidence unknown. No quote refresh or order API is invoked.

For cron, use absolute paths, an explicit slate date, and an interpreter with project dependencies. Example every ten minutes (cron's timezone should be America/Los_Angeles; escape `%` in crontab):

```cron
*/10 * * * * cd /workspace/master-betting && /usr/bin/python3 scripts/confident_picks_rebuild.py --date "$(TZ=America/Los_Angeles date +\%F)" >> /tmp/confident-rebuild.log 2>&1
```

Read/report mode opens input DBs with `mode=ro`. `--dry-run` prints JSON and suppresses both the report file and snapshot writes, even with `--write-placeable`. Without dry-run, `--write-placeable` explicitly opens the existing master DB with `mode=rw` and appends a `list:placeable` version. Identical rows and diagnostics reuse the last version. A transaction serializes version allocation. No existing freeze or grade is replaced. Report temporary filenames are unique for overlapping runs.

The cached builder's near-miss sample is bounded at 50; the pipeline rechecks that diagnostic sample after lineup stamping as well as all admitted cached rows and all supported frozen rows. HC searches the top 24 admitted legs by default (configurable 2–30), and reports truncation. Its tickets assume independent joint probabilities and remain paper estimates.

## Validation

`python3 -m pytest -q tests/test_confident_picks_rebuild.py tests/test_hc_scanner.py tests/test_placeable.py`: **57 passed**.

Tests cover no-write dry-run, missing-cache behavior, read-only master connections, copied lineup stamping, JSON report output, append-only idempotence, original snapshot preservation, real CLI execution with an empty offline cache, and existing HC/placeable gates. No commits, pushes, or orders.

Local-cache smoke run: `python3 scripts/confident_picks_rebuild.py --date 2026-10-28 --dry-run` completed successfully. It read 346 frozen rows and evaluated 4,486 cached candidates; 31 passed the model/ask pair of thresholds, but full unchanged admission left **0 admitted legs and 0 paper tickets**. No report or snapshot was written by this smoke run. A separate subprocess test exercised normal report writing against an isolated empty offline cache.
