# Wave15 W4 — live shadow scaffolding

Implemented `research/live_snipe/shadow_ledger.py`: offline, transactional append-only
SQLite history with content deduplication, code fingerprints, source timestamps,
model p/ask/gap, explicit confirmation flags, rejection counts, and best passing
2–4 leg proposals. Each exact scan batch is evaluated independently. Joint p is an
independent-product estimate. Missing freshness remains visible and cannot confer
live readiness. No execution path or API calls are present.

Added an eight-line optional hook in `scripts/confident_picks_rebuild.py`:
`MB_LIVE_SHADOW_LEDGER=1`, optional `MB_LIVE_SHADOW_LEDGER_PATH`. Default off;
non-dry rebuilds with admitted legs append independently. A locked ledger has a
0.2-second timeout and reports its exception type without failing the rebuild.
All current admission and combo gates remain in effect, including 89/90/15 and
strict NBA confirmation. No W1 core loop, W2 filters, W3 calibration markdown,
or W5 ready board changes were made by W4.

Replay artifacts:

- `data/live_snipe/shadow/ledger.sqlite3`: 272 versioned records for 136 scan batches, verified SQLite
  integrity and repeat-run deduplication.
- `research/live_snipe/shadow/replay.json`: per-night counts and eight read-only
  actual-bet comparisons, including per-leg current-rule rejection reasons.
- `research/live_snipe/SHADOW.md`: schema semantics, replay command, hook setup,
  evidence limitations, bounded ticket search and offline test command.

Only Oct 21 has a cached `scans_*.jsonl` night in `data/live_snipe/`. It contains
38,763 observations across 136 exact scan timestamps. Current-rule replay admits
427 observations over 67 unique markets and proposes 152 tickets. All 427 admitted
observations have cached grades: 358 hits, 69 misses. These repeat observations are
correlated and provide only one night, not evidence of 427 independent trials.
Zero proposed tickets have complete live freshness evidence. Final-box starter
flags are used only for grading, never admission. Historical props missing explicit
confirmed-lineup evidence remain rejected.

Eight actual bets (95 journal legs) have documented placement evidence. None is an
exact proposed ticket. Twelve journal-leg occurrences overlap an admitted ticker in
some scan; that does not establish admission at execution time. No actual journal
leg passes every current rule using only its stored entry evidence; incomplete
legacy records fail closed. Actual comparisons use stored entry model probabilities,
not a fabricated fresh estimator rerun. Placement and recorded outcomes are read
from existing journals; no source journal is changed.

Validation: **76 passed** using offline fixtures in
`test_live_snipe_shadow_ledger.py`, `test_live_snipe_shadow.py`,
`test_live_snipe_dry_run.py`, `test_confident_picks_rebuild.py`, and
`test_parlay_rules.py`. Includes missing confirmation/freshness, final-evidence
leak prevention, gap/EV/correlation gates, durable replay idempotence, hook disabled,
dry-run no-write behavior, and an actual exclusive SQLite lock during rebuild.

No network calls, Odds API usage, Kalshi orders, pushes, rule edits, or NBA softening.
Commit: `Wave15 W4: live shadow scaffolding` (local only).

DONE

Concurrent shared-repository commits captured the scaffold module, its docs and
fixture tests in `4f7a1ee` before the W4 artifact/hook commit. A final replay refresh
uses the current code fingerprint; earlier fingerprint records remain append-only.
