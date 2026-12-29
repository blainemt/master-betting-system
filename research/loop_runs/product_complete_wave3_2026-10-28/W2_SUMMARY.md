# W2 — Outside models collector and page

Completed 2026-10-28. Historical evidence remains **NO-GO** under `research/outside_models/PREREG.md`.

Changes:
- Collector commits a scheduled-run claim before network I/O, preventing overlapping workers from fetching the same source twice. Pick deduplication uses an immediate transaction; existing first-seen timestamps and changed-line versions remain intact.
- Public urllib requests have a two-second minimum pause between requests in the process. NBA retains its local daytime/90-minute schedule; NFL retains its six-hour schedule and repeated-failure backoff. Redirects must remain on the exact public-board allowlist; private Sam props are refused.
- Raw HTML and JSON metadata remain under `data/raw/outside_models/`, with SHA-256, observation time and an explicit unverified-publication-time label. Status records expose running/ok/error, raw path/hash, parsed count, capture success and freeze counts.
- Outside page renders collector status even without a historical artifact. Stored pregame spread overlap shows source/event, both observation times, home-normalized lines, signed gap and side agreement, largest gaps first. Capper ledger rows and observations at/after event start cannot serve as our frozen spread. Missing overlap has an explicit empty state. These compare selected lines, not independent margin forecasts.
- Updated only the Outside subsection of the product brief. No cappers.py change needed: its existing collector view remains available.

Validation: `python3 -m pytest -q tests/test_outside_models.py tests/test_ui_outside.py` — **29 passed**. All upstream requests mocked; fixtures cover parsers, repeated runs, an overlapping-worker claim, raw capture metadata, immutable first seen, backoff, polite throttling, redirect refusal, page status, opposing-side normalization, post-start/capper exclusion and HTTP rendering.

No external network requests, Odds API calls, orders, pushes or promotion to GO. Historical artifact left unchanged: the backtest writes additional research outputs outside this worker's edit scope and can retrieve ESPN schedules, so it was not regenerated. Existing unrelated workspace changes were left alone.

Limits: request spacing is process-local; source scheduling claims are shared through SQLite. A worker interrupted after claiming a run can remain marked running until its next scheduled attempt. Selected-line overlap does not establish comparable model distributions, capture-price ROI or prospective accuracy.
