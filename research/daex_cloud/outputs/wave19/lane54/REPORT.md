# Lane 54 — Independent synthetic audit of Lane 51 feature-timing check

**All cases and every metric in this report are SYNTHETIC.** Research only. No bets, no live database access, and no real out-of-sample edge is claimed. This synthetic audit cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Verdict on the timing rules: **REPRODUCED**

The timing rules were independently reimplemented and checked with direct boundary probes plus an independent per-sport synthetic grid. Lane 51 reported usable/leaked/missing counts and 23/23 tests; the independent grid here is allowed to differ in row counts. The verdict assesses the timing rules themselves: a feature is usable only if its timestamp is strictly before quote; equality or later is leakage; missing timestamps are rejected; sports are not pooled; synthetic dates stay on/before 2026-12-26 and outside the 2026-12-28..2027-02-25 holdout window.

## Rule-check results (synthetic)

| Check | Result | Detail |
|---|---|---|
| strictly_before_usable | PASS | expected USABLE, observed USABLE |
| equal_leaked | PASS | expected LEAKED, observed LEAKED |
| after_leaked | PASS | expected LEAKED, observed LEAKED |
| missing_rejected | PASS | expected MISSING_TIMESTAMP, observed MISSING_TIMESTAMP |
| multi_all_before_usable | PASS | expected USABLE, observed USABLE |
| multi_one_leak_rejected | PASS | expected LEAKED, observed LEAKED |
| multi_one_missing_rejected | PASS | expected MISSING_TIMESTAMP, observed MISSING_TIMESTAMP |
| grid_usable_only_if_all_strictly_before | PASS | violations=0 |
| grid_leaked_has_at_or_after_quote_feature | PASS | violations=0 |
| grid_missing_has_missing_feature | PASS | violations=0 |
| grid_dates_within_ceiling_and_outside_holdout | PASS | violations=0 |
| per_sport_partition_no_pooling | PASS | violations=0 |

## Independent Lane 54 grid counts (synthetic)

| Sport | Total rows | Usable | Leaked | Missing timestamp | Leaked equal | Leaked after | Usable rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 20 | 6 | 10 | 4 | 4 | 6 | 30.0% |
| NFL | 20 | 6 | 10 | 4 | 4 | 6 | 30.0% |
| NHL | 10 | 3 | 5 | 2 | 2 | 3 | 30.0% |
| NCAAB | 30 | 9 | 15 | 6 | 6 | 9 | 30.0% |
| NCAAF | 10 | 3 | 5 | 2 | 2 | 3 | 30.0% |
| MLB | 20 | 6 | 10 | 4 | 4 | 6 | 30.0% |
| **All sports (display sum only, not pooled)** | **110** | **33** | **55** | **22** | **22** | **33** | **30.0%** |

## Lane 51 reported counts vs primary-source recount vs Lane 54 grid

| Sport | Lane 51 reported (U/L/M) | Lane 51 CSV recount (U/L/M) | Lane 54 independent (U/L/M) | Reported rule check |
|---|---|---|---|---|
| NBA | 9/9/6 (n=24) | 9/9/6 (n=24) | 6/10/4 (n=20) | MATCH |
| NFL | 6/6/4 (n=16) | 6/6/4 (n=16) | 6/10/4 (n=20) | MATCH |
| NHL | 6/6/4 (n=16) | 6/6/4 (n=16) | 3/5/2 (n=10) | MATCH |
| NCAAB | 9/9/6 (n=24) | 9/9/6 (n=24) | 9/15/6 (n=30) | MATCH |
| NCAAF | 6/6/4 (n=16) | 6/6/4 (n=16) | 3/5/2 (n=10) | MATCH |
| MLB | 9/9/6 (n=24) | 9/9/6 (n=24) | 6/10/4 (n=20) | MATCH |

The Lane 51 CSV was independently reclassified from its timestamps. Its per-sport usable/leaked/missing counts match Lane 51's reported counts, and no row_status contradicted the independent reclassification.

## Method and scope

- Independent deterministic generator and classifier in `audit_lane51.py`; `audit_cases.csv` contains every Lane 54 synthetic case with timestamps, row status, and rejection reasons.
- Multi-feature rows are usable only when every feature is present and strictly before quote. A leaked feature makes the row LEAKED even if another feature is missing; all rejection details remain recorded.
- All six core sports are audited separately with no pooling. Soccer, tennis, and UFC are rejected by the sport gate.
- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble slips are constructed; no Protected Picks setting, *PROT marking, 16-leg Dabble slip, dollar stake, or ceiling-rung exposure logic is exercised by this timestamp-only audit.
- This is a read-only, synthetic timing-rule audit, not a live model change. It cannot establish a real out-of-sample edge; any candidate change requires a separately preregistered forward test.
