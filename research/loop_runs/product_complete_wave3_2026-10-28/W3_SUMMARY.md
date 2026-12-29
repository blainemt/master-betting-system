# Worker 3 — Props50 / Unders readiness

Implemented empty Props50 snapshot persistence with reason-aware idempotent
versioning. Structured readiness distinguishes absent upcoming events, absent
Dabble candidates, missing quotes, model rejection and other gates. Markdown
contains the same reason and readiness payload as the snapshot. Empty-state UIs
show persisted readiness counts.

Unders now inspects the offline pool for diagnostics even without qualification.
Readiness reports over/under/qualifying-under counts, qualification blockers,
overs-only pools, admission and selection counts, and exclusions. All existing
qualification, quote, model and ticket gates remain intact. Changed empty-board
readiness creates a new snapshot version. No Dabble quote was fabricated.

## October 28 readiness

Read-only offline build at **2026-10-28 17:59:41 UTC** against the current local
DB; these are build diagnostics, not a claim of live quote availability or a new
production publication. Existing data/exports were left untouched by this worker.
The pool has changed since the earlier 178-row overs-only observation.

| Props sport | Upcoming events | Sport candidates | Dabble candidates | Missing quote rejects | Model rejects | Ranked rows |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 12 | 1396 | 816 | 816 | 0 | 0 |
| NHL | 4 | 106 | 78 | 78 | 0 | 0 |
| NFL | 0 | 0 | 0 | 0 | 0 | 0 |
| MLB | 1 | 0 | 0 | 0 | 0 | 0 |

NFL: `no_events=1`; MLB: `missing_candidate_pool=1`. Model rejection counts
are zero because quote checks rejected the NBA/NHL candidates first, not because
models were verified ready.

Unders: **1696 candidates**, **700 unders**, **689 overs**, **307 other
selections**, **2 qualifying markets**, **177 qualifying under candidates**,
**0 admitted**, **0 selected**. Of the qualifying unders, **167** were rejected
for Model below 89% or missing and **10** for no Dabble line at the strike.
The remaining **1519** candidates were not unders in qualifying markets; this
includes **523** under candidates outside qualifying markets. `overs_only_pool=0`.

## Validation and operator path

`python3 -m pytest -q tests/test_unders_list.py tests/test_unders_tracking.py tests/test_daily_top50.py`

16 tests passed. Coverage includes no-event / missing-pool / missing-quote /
model-gate Props50 payloads, Markdown agreement, empty snapshot persistence and
versioning, unders qualification and overs-only diagnostics, and frozen UI counts.
`git diff --check` passed.

The props/unders sections in `docs/FREEZE_PIPELINE.md` describe Dabble-only direct
feed configuration (`DIRECT_FEEDS=api.dabble.com`, `feeds.tick`), real fixture
capture, scheduled pregame candidate creation, inspection, and offline rebuild.
The historical multi-feed live-pass script must not be run unchanged. Captured
quotes and scheduled candidates are both required; no synthetic price, multiplier,
backdating, or gate relaxation is allowed.

No live requests, Odds API usage, orders, pushes, or production DB snapshot writes.
