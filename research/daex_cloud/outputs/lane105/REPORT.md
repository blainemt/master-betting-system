# Lane 105 — Independent Synthetic Audit of Lane 102 Placement-Path Guard

**ALL RESULTS ARE SYNTHETIC.** This is a paper-only independent audit. No real market data, exchange, order API, database, recorder, port 8787, credentials, network, or live placement path was used or created. Nothing goes live without Blaine's approval.

## Verdict

**REPRODUCED.** Lane 105 independently rebuilt the placement-path guard from the stated rules without importing, reading, or executing Lane 102, Lane 98, Lane 95, Lane 92, or Lane 87 files. The rebuilt guard produces **12 `PAPER_PASS` and 32 `PAPER_REJECT` across 44 synthetic cases**, matching Lane 102's reported counts and rules. **No live placement path exists** (`LIVE_PLACEMENT_ENABLED = False`; `live_placement_available()` returns `False`; every result has `live_placement: False`). The independent deterministic test suite has **23 tests**, all passing.

## Independently verified guards

All guards hold in the rebuilt guard and across the synthetic ledger:

1. **Core-6 sport only:** NBA, NFL, NHL, NCAAB, NCAAF, and MLB pass; SOCCER, TENNIS, UFC, and non-string values reject.
2. **Synthetic date on or before 2026-12-26:** 2026-12-26 passes; 2026-12-27, 2026-12-28, and later reject; dates from 2026-12-28 also carry `DATE_IN_HOLDOUT`; malformed or non-ISO dates reject.
3. **Stake is positive finite plain dollars:** positive int/float passes; zero, negative, bool, string, `None`, list, NaN, and plus/minus infinity reject.
4. **Kalshi Protected Picks enabled:** Kalshi `protected_picks` must be exactly `True`; false, missing, None, zero, and string reject. Dabble is not subject to that Kalshi flag.
5. **Exact `*PROT` on every YES player prop:** the ticker must end with exact uppercase `*PROT`; missing, lowercase, extra suffix, embedded-but-not-terminal, and trailing-space tickers reject. NO player props and non-player game lines do not require `*PROT`. Legacy `leg_type` and `player` prop markers are also covered. One bad YES prop rejects the whole ticket.
6. **Dabble slips exactly 16 legs:** 16 passes; 0, 1, 15, 17, 32, and other lengths reject. Kalshi combos accept other positive leg counts.
7. **Model probability present, finite, at least 0.85, and at least the side ask:** missing, bool, string, NaN, plus/minus infinity, above 1, below 0.85, and below ask reject. Boundary pairs `0.85/0.85`, `0.90/0.90`, `0.95/0.90`, and `0.90/0.85` pass. Invalid asks reject. Every leg is checked, not only the first.
8. **Side-first direction:** `OVER` means `YES` on a strictly lower alt line (`line < main_line`); `UNDER` means `NO` on a strictly higher alt line (`line > main_line`). Inverted sides, equal lines, wrong-side lines, invalid lean/side, and invalid line values reject. Every leg is checked.
9. **Paper only:** statuses are limited to `PAPER_PASS` and `PAPER_REJECT`; results are deterministic, inputs are not mutated, and no order, network, database, or live path exists.

## Synthetic case coverage (`placement_cases.csv`)

All counts below are **SYNTHETIC**:

| Group | Cases | Expected status | Notes |
|---|---:|---|---|
| pass | 12 | PAPER_PASS | 6 core sports x Kalshi + Dabble |
| sport | 3 | PAPER_REJECT | SOCCER, TENNIS, UFC |
| date | 2 | PAPER_REJECT | 2026-12-27 cutoff, 2026-12-28 holdout |
| stake | 6 | PAPER_REJECT | 0, -6, True, string, NaN, Inf |
| protected_picks | 2 | PAPER_REJECT | false and missing on Kalshi |
| prot_tag | 3 | PAPER_REJECT | missing, lowercase, extra suffix |
| dabble_legs | 2 | PAPER_REJECT | 15 and 17 legs |
| model_prob | 6 | PAPER_REJECT | missing, NaN, Inf, below 0.85, below ask, string |
| direction | 8 | PAPER_REJECT | side inversions, line relations, invalid lean/side |

Passing cases cover all six core sports on both Kalshi and Dabble. Reject cases cover all six core sports, all three named non-core sports, every guard, and boundary conditions. `placement_cases.csv` records expected and actual status, reasons, sport, date, platform, stake, protected picks, leg count, representative leg fields, ticker, and notes.

## Files and reproduction

Work is confined to `outputs/lane105/`. Python standard library only; LF endings; no `__pycache__`; no database/recorder/port 8787/network/exchange/order API/RFQ access; no bets; no git operations.

```bash
mkdir -p outputs/lane105
cd outputs/lane105
PYTHONDONTWRITEBYTECODE=1 python3 -B audit_lane102.py --write-cases
PYTHONDONTWRITEBYTECODE=1 python3 -B test_audit_lane102.py -v
```

Deliverables: `audit_lane102.py`, `test_audit_lane102.py` (23 deterministic tests), `REPORT.md`, `placement_cases.csv` (44 synthetic cases).

## Risks and limits

This is an independent synthetic specification audit only. It does not validate real-market calibration or profitability and does not create or authorize any live placement path. Any future live wiring requires separate review and Blaine's explicit approval.
