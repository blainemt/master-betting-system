# Running the existing fixed slots

The [dispatcher](dispatch.py) does not schedule itself. At the exact original slot, an independent authorized runner may invoke it once from the repository root:

```sh
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_144/dispatch.py nba138
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_144/dispatch.py nba139_140
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_144/dispatch.py nfl138
```

The respective slots are Dec 1 7:00 PM PT, Dec 1 7:30 PM PT, and Dec 6 4:30 PM PT. These commands are alternatives for their respective slots, not commands to run together. Before a slot the dispatcher refuses without requesting or writing. At a slot it checks that original observer files equal their recorded Git versions and that R140's roster matches its frozen commit, then calls original code with the output root redirected into this folder. R139 runs first and R140 second, so a slow R139 can make R140 miss. Each observer's own late and timing rules remain authoritative. Logs use exclusive creation; a crash can leave a partial log and prevent rerun. Do not delete it or backfill a missed slot. No scheduler has been installed or activated. R139 and R140 overlap and their frames are not independent. Two-worker limit is per dispatcher; other processes must not be run concurrently if that would exceed the box limit.

Outputs, if successfully produced, are in new `capture_r138_nba`, `capture_r138_nfl`, `capture_r139` and `capture_r140` directories and `dispatch_*.jsonl` in this round. The observer records HTTP bodies and local timestamps, not verified source freshness, liquidity, finality, fill or settlement-rule compatibility. The dispatcher is not a settlement grader or conditional probability model. Read the individual frozen preregistrations before using any receipts; don't add or loosen eligibility rules. Run `python3 -B .../round_144/test_dispatch.py` for offline tests.
