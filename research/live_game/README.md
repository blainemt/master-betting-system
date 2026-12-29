> **READ FIRST (all bots):** open [`BLAINE_STANDING_ORDERS.md`](../../BLAINE_STANDING_ORDERS.md) section "Never forget" (top of file), then [`research/memory/READ_FIRST.md`](../../research/memory/READ_FIRST.md). Blaine's standing orders override anything below.

# research/live_game

Clock-aware in-game probability work. Paper only.

| File | What it is |
|---|---|
| `INVENTORY.md` | Verified census of live prices and game-state files (kickoff, 2026-11-30). |
| `NOTES_2026-11-30.md` | What was run, the diagnostic numbers, and what to send to Strategy Lab / Model Researcher. |
| `FROZEN_RULE_clock_emp_v1.md` | Preregistered forward paper rule (starts after 2026-11-30 9:55 PM PT). |
| `CAPTURE_SPEC.md` | How to start capturing the missing in-game tape without touching the recorder. |
| `clock_model.py` | Training, quote↔PBP join, paper-log writer. Read-only vs `master.db` and `data/raw/nba_v2/summary`. |
| `results/clock_emp_v1_train.json` | Frozen training tables. |
| `results/clock_emp_v1_diagnostic_metrics.json` | Exposed 2026-27 diagnostic (not a promotion). |
| `results/paper_log_historical_nba_gamelines.jsonl.gz` | 18,712 graded historical paper-log rows. |

Re-run the diagnostic (still not a promotion):

```
python3 research/live_game/clock_model.py --frozen-at 2026-12-01T05:55:00+00:00
```

Do not start a Kalshi poller from this folder unless Data Guardian has cleared `CAPTURE_SPEC.md`.
