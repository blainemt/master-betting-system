# Lane 92 — Independent Synthetic Audit of Lane 87 Placement-Path Guard

**ALL RESULTS ARE SYNTHETIC.** This is a paper-only independent audit. No real market data, exchange, order API, database, recorder, port 8787, credentials, network, or live placement path was used or created. Nothing goes live without Blaine's approval.

## Verdict

**REPRODUCED.** Lane 92 independently rebuilt the placement-path guard from the specification without importing, reading, or executing Lane 87 files (`audit_lane87.py` contains no Lane 87 import or path). The rebuilt guard produces **12 `PAPER_PASS` and 32 `PAPER_REJECT` across 44 synthetic cases**, matching Lane 87's reported counts and rules. **No live placement path exists** (`LIVE_ENABLED = False`; `has_live_placement_path()` returns `False`; every result has `live_placement: False`). The independent deterministic test suite has **19 tests**, all passing.

## Independent verification of every guard

All checks hold on the rebuilt guard and on every synthetic case:

1. **Core-6 sport only:** NBA, NFL, NHL, NCAAB, NCAAF, MLB pass; SOCCER, TENNIS, UFC and non-string values reject.
2. **Synthetic date on or before 2026-12-26:** 2026-12-26 passes; 2026-12-27, 2026-12-28, and later reject; dates from 2026-12-28 also carry `HOLDOUT_WINDOW_BLOCKED`; malformed/non-ISO dates reject.
3. **Stake positive finite plain dollars:** positive int/float passes; zero, negative, bool, strings, `None`, lists, NaN, and ±Inf reject.
4. **Kalshi Protected Picks enabled:** Kalshi `protected_picks` must be exactly `True`; false, missing, None, 0, and string reject.
5. **Exact `*PROT` on every YES player prop:** ticker must end in exact uppercase `*PROT`; missing, lowercase, extra suffix, embedded-but-not-suffix, and trailing-space cases reject. NO player props and non-player game lines do not require `*PROT`. A mixed ticket with one bad YES prop rejects as a whole.
6. **Dabble slips exactly 16 legs:** 16 passes; 15, 17, 0, and other lengths reject. Kalshi combos accept other positive leg counts.
7. **Model probability present, finite, >=0.85, >= side ask:** missing, bool, string, NaN, ±Inf, above 1, below floor, and below ask reject; boundary `.85/.85`, `.90/.90`, `.95/.90`, and `.90/.85` pass; every leg is checked, not only the first.
8. **Side-first direction:** `OVER` requires `YES` with `line < main_line`; `UNDER` requires `NO` with `line > main_line`. Inverted sides, equal lines, wrong-side lines, invalid lean/side, and invalid line values reject; all legs are checked.
9. **Statuses only `PAPER_PASS` / `PAPER_REJECT`**, deterministic, input not mutated, no order/network/database function.

## Synthetic case coverage (`placement_cases.csv`)

All counts below are **SYNTHETIC**:

| Group | Cases | Expected status | Notes |
|---|---:|---|---|
| pass | 12 | PAPER_PASS | 6 core sports × Kalshi + Dabble |
| sport | 3 | PAPER_REJECT | SOCCER, TENNIS, UFC |
| date | 2 | PAPER_REJECT | 2026-12-27 cutoff, 2026-12-28 holdout |
| stake | 6 | PAPER_REJECT | 0, -2, True, string, NaN, Inf |
| protected_picks | 2 | PAPER_REJECT | false, missing on Kalshi |
| prot_tag | 3 | PAPER_REJECT | missing, lowercase, extra suffix |
| dabble_legs | 2 | PAPER_REJECT | 15 and 17 legs |
| model_prob | 6 | PAPER_REJECT | missing, NaN, Inf, below .85, below ask, string |
| direction | 8 | PAPER_REJECT | side inversions, line relations, invalid lean/side |

Coverage includes all six core sports in passing cases and reject coverage across all six; every guard has passing context and explicit reject cases. `placement_cases.csv` records expected and actual status, reasons, sport, date, platform, stake, protected picks, leg count, representative leg fields, ticker, and notes.

## Files and reproduction

Work is confined to `outputs/lane92/`. Standard library only; LF endings; no `__pycache__`; no database/recorder/port 8787/network/exchange/order API/RFQ access; no bets; no git operations.

```bash
mkdir -p outputs/lane92
cd outputs/lane92
PYTHONDONTWRITEBYTECODE=1 python3 -B audit_lane87.py --write-cases
PYTHONDONTWRITEBYTECODE=1 python3 -B test_audit_lane87.py -v
```

Deliverables: `audit_lane87.py`, `test_audit_lane87.py` (19 deterministic tests), `REPORT.md`, `placement_cases.csv` (44 synthetic cases).

## Risks and limits

This is an independent synthetic specification audit only; it does not validate real-market calibration or profitability and does not create or authorize any live placement path. Any future live wiring requires separate review and Blaine's explicit approval.
