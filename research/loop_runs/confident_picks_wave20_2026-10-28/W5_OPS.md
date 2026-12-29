# Wave20 W5 — near-tip operations

Run from `/workspace/master-betting`:

```bash
python3 scripts/nhl_neartip_once.py --date 2026-10-28 --output-dir research/loop_runs/confident_picks_wave20_2026-10-28
```

The helper always enables the existing poller's `--once` mode. It takes the
same nonblocking global lock (`data/nhl_neartip_capture.lock`) and retains the
legacy-process guard. If another poller is active, it prints
`another neartip process is active; exiting without capture` and exits 0.
It never kills or signals that process, removes its lock file, or waits for it.
Do not unlink the lock file: its inode is the mutual-exclusion boundary.

When free, it runs one capture for upcoming NHL events, records lineup counts,
and invokes the canonical rebuild/handoff when confirmed starter skaters exist.
It exits without a cadence sleep. No upcoming events exits cleanly; projected
rows alone skip the rebuild. Capture/rebuild failures are logged by the existing
loop; exit 0 alone is not evidence of a successful capture.

Inspect `neartip_capture.log`, `neartip_last.json`, and, after a confirmed-skater
handoff, `neartip_handoff_2026-10-28.json` and
`neartip_rebuilds_2026-10-28.jsonl` in the selected output directory. Check receipt
timestamps and `capture_error`; old receipts can remain after errors or skips.
Without `--output-dir`, the shared poller default is the Wave15 directory.

The running poller holds its lock through cadence sleeps (>60 minutes: up to
900 seconds, bounded by the next cadence transition). A busy helper therefore
does not force its wake; let the holder reach its next poll (reported near
3:31 PM PT when this task was issued). There is no existing wake-file hook, so
none is signaled or introduced. Keep the existing tip-window watchdog running;
this helper does not replace or restart either service.

The clarification remains in force: Model % is our model probability, with
`model_p >= 0.89`, `0 < YES ask <= 0.90`, and `model_p - ask <= 0.15`.
The helper reuses existing admission rules and paper-ticket handling; no orders
are placed.
