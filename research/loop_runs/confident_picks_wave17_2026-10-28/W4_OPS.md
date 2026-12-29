# Wave17 W4 pre-tip operations

PHI@WSH tip: 2026-10-28 4:30 PM PT (23:30 UTC). Paper only; no orders.

Model % is OUR `model_p >= 0.89`; Kalshi supplies YES ask only, `0 < ask <= 0.90`, with `model_p - ask <= 0.15`. NBA rules are unchanged. See [clarification](CLARIFICATION_MODEL_PCT.md).

## Operator one-liners (run from repository root)

Write a fresh Wave17 receipt from local cached evidence, alongside the existing Wave15 watcher (no new poller, no external API requests, no snapshot append):

```sh
python3 scripts/confident_picks_rebuild.py --date 2026-10-28 --output-dir research/loop_runs/confident_picks_wave17_2026-10-28
```

After the existing watcher exits, start the single watcher with Wave17 output:

```sh
nohup python3 scripts/nhl_neartip_capture.py --date 2026-10-28 --interval 180 --output-dir research/loop_runs/confident_picks_wave17_2026-10-28 > research/loop_runs/confident_picks_wave17_2026-10-28/neartip_stdout.log 2>&1 &
```

Do not start a second poller. The shared instance lock and legacy-process check reject overlapping watchers across output directories. W4 observed PID 140391 running with Wave15 output and left it running. An already running Python process does not pick up these source edits.

## Cadence and receipts

The new process polls every 900 seconds above 60 minutes to tip, 180 seconds within 60 minutes, 60 seconds within 30 minutes, and 30 seconds within 15 minutes. Sleep is capped at the next faster cadence boundary; time spent capturing/rebuilding is accounted for before sleeping. Recorder robots, host spacing and persisted backoff still apply.

`--output-dir` controls capture log, latest capture, canonical rebuilt board, handoff and rebuild history together. Each confirmed-IN poll rebuilds even when evidence is unchanged, using the canonical model/ask admission path and append-only placeable snapshots. Files are `neartip_capture.log`, `neartip_last.json`, `confident_board_DATE.json`, `neartip_handoff_DATE.json`, and `neartip_rebuilds_DATE.jsonl`. No confirmed-IN rows means no handoff rebuild. READY describes admitted legs; inspect `paper_tickets` separately before calling tickets ready.

No optional alert watcher was added. No Odds API requests were made by W4, preserving the existing quota; W4 did not freshly verify remaining quota.

Validation: 44 tests passed across neartip, canonical rebuild, NHL confirmation and recorder confirmation. Includes Wave17 rebuild/handoff destination coverage and cadence boundary checks.

W4 executed the cached rebuild above successfully; see `confident_board_2026-10-28.json` for the generated timestamp and readiness. This is a historical cached report, not live quote validation.
