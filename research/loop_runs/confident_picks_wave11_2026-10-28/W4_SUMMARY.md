# Wave11 W4 — Live calibration multi-night path

Implemented an offline analytical readiness path over immutable nightly shadow
snapshots and grades. Reports accept an explicitly reviewed evidence policy,
count qualifying nights and unique settled admitted markets, report remaining
nights/markets, and evaluate a Brier cap. The earliest admitted observation per
ticker fixes the scoring unit; repeated scans do not inflate readiness evidence.
Without a policy, readiness remains NOT-READY.

Added `grade-finals --input finals.json` and the callable `grade_finals` hook for
exact-ticker authoritative settlements. Explicit NO sides invert YES results;
voids do not score, provisional/missing finals and unknown sides remain pending.
Both admission groups can be graded. Immutable grade conflicts fail and identical
retries are idempotent. No score-derived contract inference or network access.

Current real archive: 0 nights, 0 settled markets, no approved evidence policy.
Nights remaining: unknown until reviewed thresholds exist; report emits null.
Synthetic fixtures establish behavior only and are not collected evidence.

Activation checklist:
1. Review thresholds before collecting evaluation evidence; retain review source.
2. Archive fresh original-time scans over distinct nights, retaining rejections.
3. Attach traceable exact-market finals and review coverage, event correlations,
   probability calibration, market baselines, uncertainty and out-of-sample validity.
4. Verify analytical READY against the retained policy and underlying evidence.
5. Recheck exact ticket legs/sides, joint probability, correlation, price, EV,
   stake and maximum loss with fresh state and quotes.
6. Obtain Blaine's explicit exact-leg yes on legs, price and amount. Analytical
   READY grants no trading authorization; execution controls are separate.

All archive/report/grade outputs keep accepted=false and order_ready=false.
No orders, RFQs, activation switch, scheduler or push was introduced or invoked.
Policy review provenance is reported, not cryptographically authenticated; review
quality and timing require human verification. Distinct tickers may correlate.

Validation: `python3 -m pytest -q tests/test_live*.py` — 67 passed.
Offline calibration tests cover multi-night promotion, pending/nonfinal/void
handling, side inversion, deduplication, idempotence, grade conflicts, policy
validation and perpetual execution lockout. Default real-archive CLI report
verified NOT-READY with zero nights and null nights remaining.
