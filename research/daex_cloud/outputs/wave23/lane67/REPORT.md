# Lane 67 — Synthetic feature-timing availability audit across core-6 sports

**Result: 12 usable / 57 rejected overall (69 synthetic cases), 0 timing-rejected cases marked usable. Tests: 20 deterministic tests passed.** All data and metrics are **SYNTHETIC** research output. No real market data, databases/recorder/port 8787, or bets were used; no real out-of-sample edge is claimed, and nothing goes live without Blaine's approval.

## Rule implemented

A synthetic feature row is **usable only when its feature timestamp is strictly before its quote timestamp**. Equal timestamps, feature timestamps after the quote, missing timestamps, invalid timestamps, missing quote timestamps, and invalid quote timestamps are rejected.

Rows are also rejected when:
- the sport is outside the core 6 (soccer, tennis, and UFC are rejected),
- either timestamp date is on or after **2026-12-27**, including the **2026-12-28 through 2027-02-25** holdout window,
- the synthetic label is not exactly `SYNTHETIC`.

Timestamps are validated as ISO-8601 `YYYY-MM-DDTHH:MM:SS[.ffffff]` values without timezone suffixes; canonical microsecond precision is preserved for the 1-microsecond boundary.

## Boundary cases included

Each of the six core sports contains:
- a usable **feature one microsecond before quote** on **2026-12-26** (`23:59:59.999998` vs `23:59:59.999999`), confirming a quote dated 2026-12-26 remains allowed;
- a usable feature five minutes before quote;
- rejected equal timestamps;
- rejected feature-after-quote (one second later);
- rejected missing feature timestamp;
- rejected invalid feature timestamp;
- rejected invalid quote timestamp;
- rejected non-synthetic label (`REAL`);
- rejected quote dated **2026-12-27**;
- rejected quote in the holdout start (**2026-12-28**);
- rejected quote in the holdout (**2027-02-25**).

Separate valid-timing rows for **SOCCER, TENNIS, and UFC** are included and rejected solely for non-core sport.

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

Every one of the 54 rejected core-sport rows and 3 rejected non-core rows is marked `rejected`; the audit confirms **0** rejected timing cases are treated as usable. Detailed per-row status and reason codes are in `timing_cases.csv`.

## Tests

`test_feature_timing_availability.py` contains **20 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane67 -p 'test_*.py' -v`, 20 tests OK). Coverage includes strict-before timing, one-microsecond boundary precision, equal and after timestamps, missing and invalid feature/quote timestamps, core-sport acceptance and soccer/tennis/UFC rejection, 2026-12-26 allowance, 2026-12-27/holdout rejection, non-synthetic label rejection, generated counts overall/by sport, and explicit confirmation that no rejected timing case is usable.
