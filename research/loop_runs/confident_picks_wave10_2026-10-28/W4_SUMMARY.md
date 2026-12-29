# Wave10 W4 — Multi-night live calibration + shadow log

LIVE SNIPE: **NOT-READY**. New archive: **0 nights, 0 observations, 0 grades**.
One legacy night exists (2026-10-21); it is not imported or counted as qualifying
freshness evidence because quote/model timestamps are missing. No observations
or settlements were fabricated and no live scan, RFQ, order or acceptance ran.

Added `research/live_snipe/calibration.py`: offline immutable snapshots grouped by
night, stable observation IDs, admitted/rejected rows, preserved source timestamps,
separate final grades, idempotent imports, conflict protection, and coverage/Brier
reporting. Existing shadow and grading workflows remain intact. Every new output
forces `accepted=false` and `order_ready=false`.

Append a night from a shadow board:

```bash
python3 -m research.live_snipe.calibration append --night 2026-10-28 \
  --input /tmp/shadow_2026-10-28.json --observed-at ORIGINAL_GENERATED_AT_UNIX_SECONDS \
  --source /tmp/shadow_2026-10-28.json
python3 -m research.live_snipe.calibration report
```

Use the actual numeric original board time, not import time. Multiple scans per
night accumulate; duplicate imports do not inflate counts. Full grade commands,
limitations, evidence requirements, and activation checklist are documented in
[ LIVE_CALIBRATION.md ](../../live_snipe/LIVE_CALIBRATION.md).
Blaine's explicit yes on exact legs/price/amount remains mandatory; no automatic
promotion or execution path is supplied. Evidence thresholds still need approval
and independent multi-night review before analytical READY can be justified.

Validation: `python3 -m pytest -q tests/test_live_calibration.py tests/test_live_snipe_shadow.py tests/test_live_snipe_dry_run.py`
— **31 passed**, including offline enforcement, two-night accumulation,
stale rejections, immutable scans/grades, unknown-grade rejection, and safety flags.
