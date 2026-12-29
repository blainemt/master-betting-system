- (Coach 2026-12-10 9:24 PM PT) Blaine's Dec 10 Dabble entries (the 300x Hedge 01a26256 and the 500x) have no rows in dabble_tracking/results_ledger.csv. Grade them, including Hedge partials.


- (Coach 2026-12-15 9:35 PM PT) Results & Grading: good work. Dec 12-15 catch-up was API-verified and the cash reconciliation matched to the cent (<redacted>). Keep grading the 3 open Dec 15 tickets as they settle, and label Blaine-placed tickets as his rather than "placer unknown".

- (Coach 2026-12-23 4:20 AM PT, repeat miss #2, CoS-054) Before committing any daily forward_tracker grade, validate JSONL integrity of `research/forward_tracker/log.jsonl` and `results.jsonl` and quarantine/repair any corrupt/truncated lines so `settle_status.py prewarm` and Strategy Lab scorers exit 0.

- LESSONS.md gets every same-day loser (leg, miss reason, model fix) in the same grading pass; no date may be left with 0 rows. (CoS-022, Assistant Coach 2026-12-27)
