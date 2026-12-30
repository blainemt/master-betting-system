# Lane 70 — Independent synthetic audit of Lane 67 feature-timing availability

**Verdict: REPRODUCED. 12 usable / 57 rejected overall (69 synthetic cases); 0 timing-rejected cases marked usable. Tests: 20 deterministic tests passed.** All data and metrics are **SYNTHETIC** research output. No real market data, databases/recorder/port 8787, or bets were used; no real out-of-sample edge is claimed, and nothing goes live without Blaine's approval.

## Rule audited

A synthetic feature row is usable only when its **feature timestamp is strictly before its quote timestamp**. Rejected cases include:
- equal timestamps,
- feature timestamp after quote,
- missing feature or quote timestamp,
- malformed/invalid feature or quote timestamp,
- sports outside the core 6 (**SOCCER, TENNIS, UFC**),
- any timestamp date on or after **2026-12-27**, including the **2026-12-28 through 2027-02-25** holdout window,
- synthetic labels other than exactly `SYNTHETIC`.

Timestamps are ISO-8601 `YYYY-MM-DDTHH:MM:SS[.ffffff]` without timezone suffixes, preserving microsecond precision at the boundary.

## Boundary cases reproduced

Each core sport contains:
- a usable **feature one microsecond before quote** on **2026-12-26** (`23:59:59.999998` vs `23:59:59.999999`), confirming a quote dated 2026-12-26 is allowed;
- a usable feature 10 minutes before quote;
- rejected equal timestamps, rejected feature-after-quote (by one microsecond), rejected missing feature timestamp, rejected invalid feature timestamp, rejected invalid quote timestamp, rejected non-synthetic label (`MARKET`), rejected 2026-12-27 quote, rejected 2026-12-28 holdout-start quote, and rejected 2027-02-25 holdout-end quote.

Separate valid-timing rows for **SOCCER, TENNIS, and UFC** are rejected solely for non-core sport.

## Counts (synthetic)

| Scope / sport | Total | Usable | Rejected |
|---|---:|---:|---:|
| **Overall** | **69** | **12** | **57** |
| NBA | 11 | 2 | 9 |
| NFL | 11 | 2 | 9 |
| NHL | 11 | 2 | 9 |
| NCAAB | 11 | 2 | 9 |
| NCAAF | 11 | 2 | 9 |
| MLB | 11 | 2 | 9 |
| SOCCER (rejected submission) | 1 | 0 | 1 |
| TENNIS (rejected submission) | 1 | 0 | 1 |
| UFC (rejected submission) | 1 | 0 | 1 |

These counts match Lane 67's reported overall and per-sport synthetic case counts. The strict-before timing rule held in every case, and **0** timing-rejected cases were treated as usable. Full per-row status and reason codes are in `timing_cases.csv`.

## Tests

`test_audit_lane67.py` contains **20 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane70 -p 'test_*.py' -v`, 20 tests OK). Coverage includes the strict-before rule, one-microsecond precision, equal/later/missing/invalid timestamps, core-sport acceptance and soccer/tennis/UFC rejection, 2026-12-26 allowance, 2026-12-27/holdout rejection, non-synthetic label rejection, generated counts, explicit zero timing-rejected usable cases, and deterministic rebuild.
