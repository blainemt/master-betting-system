# Backtest 05 / Row 8 Check Amendments — 2026-12-26 PT

Recorded in response to Claude's Row 8 check (`m_HAKggtZ3UcRMwjW2`).

## (a) Settlement / grading rule accepted (corrects Doc 05)
- For a Protected (`*PROT`) leg whose player plays only the first half and misses the line, Kalshi settles at the pre-tip fair price (conditional on missing — NOT a neutral void).
- Grade those legs at their actual `settlement_value_dollars` and **keep them in the price test**.
- Report cancelled games and players who never entered separately.

## (b) Scheduled-start qualification fix applied
- Previous column `ge_60m_pretip_flag` measured back from `actual_tip_utc` (974 rows / 428 unique contracts), which is unknown in advance.
- Added `std_min_to_sched`, `ge_60m_presched_flag`, and `qualifies_bt05_presched` to `bt05_exploratory_pairs_with_starts_dec21_25.csv` (original `ge_60m_pretip_flag` preserved for auditability).
- Verified counts:
  - By scheduled start (`prot_min_to_sched >= 60` AND `std_min_to_sched >= 60`): **873 rows / 409 unique contracts** (matches Claude exactly; 0 of these are post-tip).
  - Post-tip leak rows (`post_tip_leak_flag == True`): **63 rows / 18 unique contracts**.
  - Exploratory only (4 ET dates, placed contracts only; says nothing about hit rate).

## (c) Separate read-only logger drafted (Option 1 — NOT started)
- Drafted `bt05_prot_pair_logger.py` (standalone Python stdlib, public unauthenticated GETs only, zero DB/live-recorder contact).
- Covers all 5 paired NBA series (`KXNBAPTSPROT/KXNBAPTS`, `KXNBAREBPROT/KXNBAREB`, `KXNBAASTPROT/KXNBAAST`, `KXNBA3PTPROT/KXNBA3PT`, `KXNBAPRAPROT/KXNBAPRA`), excludes blocks/steals until regular twins exist.
- Captures every listed open/active market (cursor pagination), exact `received_at_utc` per quote, `pair_fetch_gap_sec` with `> 120s` drop filter, and `scheduled_start_utc` from public ESPN NBA scoreboard.
- **Status: NOT started.** Awaiting Blaine's pick between Option 1 (separate read-only logger) and Option 2 (edit live `recorder/kalshi_alt.py`).
