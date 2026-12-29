# NCAAB paper forecast loop

From the repository root:

```bash
nohup python3 -u research/codex_manager/builds/2026-12-08_ncaab_forward/paper_loop.py --loop >> research/codex_manager/builds/2026-12-08_ncaab_forward/paper_loop.log 2>&1 < /dev/null &
```

The process holds an exclusive lock on `paper_loop.pid` and writes its PID there; a second instance exits. Check the PID and log to verify it is alive. The loop needs to be restarted after a host restart. At 00:05 Pacific it fetches the day's schedule, then repeats approximately three hours before the first scheduled tip. If started after a scheduled time, it catches up immediately. Failures retry every ten minutes. Process restarts can repeat a pass; the frozen runner locks the output and keeps the earliest forecast per game. Schedule changes after the second pass can be missed. On a day with no upcoming ESPN events the fetch retries rather than guessing that a failed or empty response is complete.

Each pass performs free, public ESPN scoreboard GETs for the slate's calendar day and the following day, with timeouts. It reads only the schedule columns of `data/cbb/games.parquet`, overlays the current pregame ESPN schedule in this directory, and writes `schedule.parquet` here. It does not save scores, query odds, or write the shared data file. The normal `research/cbb/daily_collect.py` process fetches the same source but also rewrites shared data and generates other files, so this isolated schedule refresh avoids interfering with it. If ESPN fails, no stale-schedule forecast is silently substituted.

Output is `daily_forward_forecasts.jsonl` here, including the original Dec 5 frozen rows with their original timestamps. To run one slate manually:

```bash
python3 research/codex_manager/builds/2026-12-08_ncaab_forward/paper_loop.py --slate 2026-12-09
```

The frozen ratings do not learn from forward games; rest becomes stale, and no injury information is included. The loop records forecasts only; it does not grade outcomes or place orders. Respect the look ledger and every overlapping seal before any grading. The runner verifies the frozen input hashes, refuses post-tip captures, and needs a separately frozen model for a new season.
