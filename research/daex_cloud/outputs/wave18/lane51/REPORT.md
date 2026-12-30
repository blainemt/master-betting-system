# Lane 51 — Synthetic feature-timing audit, core 6 sports

**All cases and every metric in this report are SYNTHETIC.** Research only. No bets, no live database access, and no real out-of-sample edge is claimed. This synthetic audit cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Rules checked

- Core six sports only, audited separately with no pooling: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected.
- Synthetic dates only on/before 2026-12-26. The holdout window 2026-12-28 through 2027-02-25 (Dec 28 2026 through Feb 25 2027) is untouched and explicitly rejected by the date gate.
- A feature is usable only when its timestamp is strictly before the quote timestamp (`feature_ts < quote_ts`).
- A feature timestamp equal to or after the quote timestamp is leakage and is rejected. Missing feature timestamps are rejected.
- A case may have one or more features. It is USABLE only when every feature is present and strictly before quote. If any present feature is at/after quote, the row is LEAKED; otherwise, if any feature is missing, the row is MISSING_TIMESTAMP. All individual rejection reasons are retained in `feature_cases.csv`.
- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble slips are constructed; no Protected Picks setting, *PROT marking, 16-leg Dabble slip, dollar stake, or ceiling-rung exposure logic is exercised by this timestamp-only audit.

## Per-sport row counts (synthetic)

| Sport | Total rows | Usable | Leaked | Missing timestamp | Leaked equal | Leaked after | Usable rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 24 | 9 | 9 | 6 | 3 | 6 | 37.5% |
| NFL | 16 | 6 | 6 | 4 | 2 | 4 | 37.5% |
| NHL | 16 | 6 | 6 | 4 | 2 | 4 | 37.5% |
| NCAAB | 24 | 9 | 9 | 6 | 3 | 6 | 37.5% |
| NCAAF | 16 | 6 | 6 | 4 | 2 | 4 | 37.5% |
| MLB | 24 | 9 | 9 | 6 | 3 | 6 | 37.5% |
| **All sports (counts only, not pooled)** | **120** | **45** | **45** | **30** | **15** | **30** | **37.5%** |

Counts are reported per sport; the final row is a display sum only and is not used for any pooled inference.

## Method and interpretation

`feature_timing_audit.py` deterministically generates synthetic pregame cases per sport, each with a quote timestamp and one or two feature timestamps. Statuses are assigned solely by timestamp ordering and missingness, never by any label or outcome. `feature_cases.csv` records every case with its timestamps, row status, and rejection reasons. This is a leakage and as-of logic check only, not a live model change. Historical or synthetic timestamp checks cannot establish a real out-of-sample edge; any candidate change still requires a separately preregistered forward test.
