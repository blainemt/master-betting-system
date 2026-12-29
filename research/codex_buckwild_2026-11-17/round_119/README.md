# Operating the sealed R119 study

`worker.py` is a best-effort quote-only observer, started in tmux session `codex_r119_lit`. It does not query settlements or place orders. It reads recorder SQLite in read-only mode and samples games within six hours of scheduled kickoff every 30 minutes, storing compact gzip receipts. It does not survive a machine reboot automatically. Watch the local worker log, disk space and coverage; missed polls, delayed recorder writes, schedule changes and exchange timing are not fixed by code. Nothing in these files establishes executable liquidity or a fill.

Do not read outcomes before 2026-12-22 16:00 UTC. `grade.py` enforces that gate before opening input files or calling the public settlement API. Afterward it requires a separately audited, complete independent schedule JSON, with format:

```json
{"independent_verified": true, "source": "schedule source and retrieval time", "audit_note": "independent full-window completeness review", "games": [{"event_id": "401...", "start_utc": "2026-11-24T01:15:00+00:00"}]}
```

The sample above is schema only, **not** the real schedule. Build and independently audit the complete schedule later, including postponed games and missing captures. Then run `python3 research/codex_buckwild_2026-11-17/round_119/grade.py --schedule PATH`. The grader refuses missing game receipts, invalid or conflicting identity/timestamps and unresolved public results. The boolean and audit note are an explicit handoff, not proof of an independent audit; verify them against evidence before interpreting output. The roster/prop universe and event-to-ticker mapping also require independent completeness checks. `collector.py grade` deliberately remains blocked; `grade.py` is the separately guarded full grader. No output alone is a promotion.
