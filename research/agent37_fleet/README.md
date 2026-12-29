# Agent37 research fleet

Grok Bot, Freebuff, and Claude Code workers can use this standard-library Python runner on the shared box to offload CPU and RAM backtests, odds sweeps, and data processing. It reads the API key from `/home/box/.agent37_api_key` and never uploads that key.

## Run jobs

```bash
cd /workspace/master-betting
R="python3 research/agent37_fleet/agent37_runner.py"

$R status

# 50 parallel shards = 200 GB RAM at 2 vCPU / 4 GB each.
$R run-batch --script /path/to/backtest.py --parallel 50 --memory 4 \
  --input /path/to/historical_export.parquet \
  --pip numpy --pip pandas --timeout 3600

# Larger memory: 6 x 32 GB = 192 GB.
$R run-batch --script /path/to/odds_sweep.py --parallel 6 --memory 32 \
  --type performance --pip numpy --pip pandas

$R cleanup --dry-run
$R cleanup
```

Use the full available capacity for heavy multi-sport work. There is no default per-batch micro-cap. `--dry-run` checks inputs, capacity, and estimated cost without creating sandboxes. Pass script arguments after `--`.

For different jobs, write a manifest. Manifests automatically run up to 50 jobs at once; additional jobs wait for a free worker. Paths inside the manifest are relative to the manifest file.

```json
{
  "jobs": [
    {"name": "nba", "script": "backtest.py", "args": ["--sport", "NBA"], "inputs": ["nba.csv"]},
    {"name": "nfl", "script": "backtest.py", "args": ["--sport", "NFL"], "inputs": ["nfl.csv"]},
    {"name": "nhl", "script": "backtest.py", "args": ["--sport", "NHL"], "inputs": ["nhl.csv"]}
  ]
}
```

```bash
$R run-batch --manifest /path/to/jobs.json --pip numpy --pip pandas
```

## Job contract

Each job gets its own `agent37-base` sandbox. The script and uploaded files are placed in `AGENT37_INPUT_DIR`, which is also the working directory; uploaded directories retain their folder name. Write results to `AGENT37_OUTPUT_DIR`. Use `AGENT37_SHARD_INDEX` and `AGENT37_SHARD_COUNT` to divide work across identical shards.

```python
import json, os
from pathlib import Path

shard = int(os.environ["AGENT37_SHARD_INDEX"])
shards = int(os.environ["AGENT37_SHARD_COUNT"])
# Process items where item_index % shards == shard.
Path(os.environ["AGENT37_OUTPUT_DIR"], "result.json").write_text(json.dumps({"shard": shard}))
```

Results and logs are downloaded before deletion to `~/.local/state/agent37_fleet/results/<batch-id>/`, or to a new directory given by `--output-dir`. Each job has a numbered subdirectory containing `output/` and `logs/`; `summary.json` records the overall result. Inputs and outputs are transferred through the sandbox exec API, up to 100 MB per job.

## Capacity and spending

- Tier 2 limit: 200 GB concurrent RAM and at most 50 sandboxes, shared across all workers through a locked ledger in `~/.local/state/agent37_fleet/`. Existing workspace instances count toward the limit.
- Sizes: 2 vCPU / 4 GB, 4 vCPU / 8 GB, 4 vCPU / 16 GB, and 4 vCPU / 32 GB. Use `--type performance` for sustained CPU-heavy work (4x compute rate).
- The runner can use the full $56 funded balance by default. If additional funds are added, `--total-budget 75` permits up to the absolute cumulative $75 hard cap. It never tops up the wallet.
- Before launching, the runner reserves the worst-case cost for the requested timeout. After deletion, it records estimated actual usage. `--max-cost` is an optional per-batch limit only.

## Cleanup and data safety

Each sandbox is deleted as soon as its results are downloaded, including when the job fails. `try/finally` handles errors and termination signals; a local watchdog handles a killed controller or an exceeded deadline. Provider auto-sleep and auto-delete are fallbacks if the controller box itself goes down. If deletion fails, the runner tries to stop the sandbox and returns an error.

`cleanup` deletes orphaned fleet sandboxes and leaves running jobs owned by active controllers alone. `cleanup --stop` stops instead, but stopped disks still bill. Unmanaged instances are preserved unless `--include-unmanaged` is used, which also removes unmanaged sleeping, stopped, or failed instances.

Upload exported research data only. The runner refuses protected live databases (`master.db`, `pm.db`, `snapshots.db`, and their WAL/SHM files), credential files, and symlinks. Keep results in research storage; this runner does not modify live betting, cash-out, or production models.

## Smoke test

```bash
$R run-batch --script research/agent37_fleet/smoke_test.py --parallel 1 \
  --memory 4 --pip numpy --pip pandas --timeout 300
```

API reference: https://www.agent37.com/docs/llms-full.txt
