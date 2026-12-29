# Wave14 W4 — Live calibration night scaffolding

Delivered offline nightly intake in `research/live_snipe/night.py` and seven
regression cases in `tests/test_live_calibration_night.py`.

Shared operational baseline remains SYSTEM READY / TONIGHT EMPTY; this task did
not rescan tonight or establish fresh placeable tickets. LIVE SNIPE calibration
remains NOT-READY without reviewed evidence policy and qualifying settled nights.
No live observations or grades were fabricated or imported by this task. Test
fixtures ran only in temporary directories.

## Night workflow

Produce a genuine saved shadow board using the existing shadow workflow, then:

```bash
python3 -m research.live_snipe.night \
  --night 2026-10-28 --input /path/to/saved-shadow-board.json
python3 -m research.live_snipe.calibration report
```

The intake requires `mode: shadow`, an observations array and a finite original
`generated_at`. It recomputes admission at that original time, preserves source
row timestamps, and identifies the exact source bytes with SHA-256. It does not
renew timestamps, trust saved admission flags, collect data or place orders.
Use the actual local event-night date. The source file must be retained for audit;
a digest proves identity, not upstream truth or freshness.

Each immutable snapshot gets an immutable receipt under
`research/live_snipe/shadow_nights/YYYY-MM-DD/receipts/`. The receipt records
snapshot ID, original time, admission/rejection counts and rejection reasons.
The command prints the receipt plus the archive's current calibration report,
including pending grades. Identical input retries are idempotent. Empty boards
are explicit zero-observation scans and never qualifying evidence nights.
A receipt is historical evidence, not current ticket readiness.

After authoritative settlement, use the existing offline hook:

```bash
python3 -m research.live_snipe.calibration grade-finals --input /path/to/finals.json
python3 -m research.live_snipe.calibration report
```

Finals require exact ticker, final status, YES outcome, source and original grade
time, as documented in `research/live_snipe/LIVE_CALIBRATION.md`. Observations
without an explicit YES/NO side remain ungraded. No readiness policy was invented.
Repeated scans cannot inflate the existing unique settled-market readiness count.

All output authorization flags remain false. Model >=89, ask <=90, gap <=15 and
confirmed participation rules were not changed. No network calls, Odds API
credits, Kalshi orders, secrets, app restarts or port :8787 changes occurred.
The near-tip polling process was not touched.

Validation:

```text
python3 -m pytest -q tests/test_live_calibration_night.py tests/test_live_calibration.py tests/test_live_snipe_shadow.py tests/test_live_snipe_dry_run.py
40 passed in 0.12s
```

Coverage: original-time admission, duplicate import counts, stale-board rejection,
invalid-input no-write behavior, empty-night CLI output, immutable archive
integration and exact-side final grading; socket access is forbidden in new tests.

Commit target: `Wave14 W4: live cal scaffolding`. Only the new module, test and
this summary belong to W4. If `.git` is read-only, these files are left for parent.

Git staging failed: `fatal: Unable to create
'/workspace/master-betting/.git/index.lock': Read-only file system`.
No commit could be created. All three exclusive W4 files remain for parent to
stage and commit with the target message above. Nothing was pushed.
