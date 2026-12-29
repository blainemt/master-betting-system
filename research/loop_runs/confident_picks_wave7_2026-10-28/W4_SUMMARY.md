# Worker 4 — live shadow board

Implemented `research/live_snipe/shadow.py`: one-shot public-data rescan or offline
archive inspection, atomic local JSON output, individually placeable candidates,
and all rejected observations with reasons. No orders, RFQ creation, execution
client, auto-betting loop, or commits.

Required archive fields are scan_ts, quote_ts, model_ts, state, and est_stale;
missing values remain explicit nulls. Fresh candidates require finite timestamps
within 60 seconds (at most 5 seconds future skew), explicit live state, active/open
market, fresh model evidence, and existing leg admission rules. Public rescans now
record model_ts and explicitly mark missing game-line inputs stale. No historical
timestamps are manufactured or renewed in offline mode.

Dry-run requires these fields on both initial and rescan observations before
selection. Missing/null/invalid/stale evidence fails closed. Existing source-snapshot
recomputation and final freshness/combo checks still run. Updated one historical
archive test to allow rejection at the earlier evidence-validation stage.

Usage and Blaine's exact legs/price/amount permission checklist are documented in
research/live_snipe/SHADOW.md. Individually admitted candidates are not executable
combos; request timestamps cannot establish upstream event publication latency.
Use unique output paths to retain nightly archives. No live network run was made.

Validation: 99 passed via:

```
python3 -m pytest -q tests/test_live_snipe_shadow.py tests/test_live_snipe_dry_run.py tests/test_freshness.py tests/test_live_state.py tests/test_live_placeable.py tests/test_parlay_rules.py
```

Changes confined to research/live_snipe/*, tests/test_live_snipe_shadow.py,
tests/test_live_placeable.py, and this summary. Other workers' workspace changes
were left untouched. Still NOT authorized for auto-betting.
