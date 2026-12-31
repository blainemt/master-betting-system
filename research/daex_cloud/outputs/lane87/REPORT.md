# Lane 87 — Synthetic Placement-Path Guard Recheck

**ALL METRICS IN THIS REPORT ARE SYNTHETIC.** This is a paper-only research prototype. No exchange, order API, live database, secrets, or live placement path was used or created. Nothing goes live without Blaine's approval.

## Verdict

**PAPER PASS / PAPER REJECT guard: implemented and passing.** Synthetic ledger: **44 cases** — **12 PAPER_PASS** and **32 PAPER_REJECT**. **No live placement path exists** (`LIVE_PLACEMENT_ENABLED = False`; `live_placement_path_exists()` returns `False`; every result carries `live_placement: False`). The deterministic test suite has **17 tests**, all passing.

## Required guards (exact)

A synthetic case is accepted (`PAPER_PASS`) only if every one of these holds; otherwise it is `PAPER_REJECT` with sorted reason codes:

1. **Core-6 sport only:** `sport.strip().upper()` must be one of `NBA`, `NFL`, `NHL`, `NCAAB`, `NCAAF`, `MLB`. Soccer, tennis, UFC, and all other values reject with `sport_not_core6`.
2. **Synthetic date on or before 2026-12-26:** ISO `YYYY-MM-DD` string or `date`; after cutoff rejects with `date_after_2026-12-26`; dates on/after `2026-12-28` additionally carry `holdout_window_blocked`. Malformed dates reject `date_invalid`.
3. **Stake in plain positive finite dollars:** numeric non-bool, finite, greater than zero. Booleans, strings, `None`, NaN, ±Inf, zero, and negative amounts reject `stake_invalid`.
4. **Kalshi Protected Picks enabled:** for `platform == "kalshi"`, `protected_picks` must be exactly `True`; otherwise `protected_picks_disabled`. (All synthetic Dabble pass cases also set the flag true for uniform audit.)
5. **Exact `*PROT` on every YES player prop:** every leg detected as a player prop with normalized side `YES` must have a string ticker ending exactly in uppercase `*PROT`. Missing, lowercase, wrong-case, extra-suffix, and trailing-space tags reject `yes_prop_missing_prot`. NO props and non-player game lines do not require `*PROT`.
6. **Dabble slips exactly 16 legs:** for `platform == "dabble"`, `len(legs) == 16` exactly; 15, 17, 0, and all other lengths reject `dabble_legs_not_16` (empty also `legs_invalid`). Kalshi combos may have other positive leg counts.
7. **Model probability present, finite, >=0.85, >= side ask:** per leg, `model_prob` and `ask` must be numeric non-bool finite values; `0 <= model_prob <= 1`, `0 < ask < 1`; `model_prob >= 0.85`; `model_prob >= ask` (with a tiny float tolerance). Rejection codes: `model_prob_invalid`, `model_prob_below_0.85`, `model_prob_below_ask`, `ask_invalid`.
8. **Side-first direction:** `lean == OVER` requires `side == YES` and `line < main_line` (lower alt line); `lean == UNDER` requires `side == NO` and `line > main_line` (higher alt line). Inversions reject `direction_side_mismatch`; wrong line relation rejects `over_line_not_lower_alt` or `under_line_not_higher_alt`; invalid fields reject `lean_invalid`, `side_invalid`, `line_invalid`.
9. **Every leg checked:** all checks run on all legs; a single failing leg rejects the ticket (`legs_invalid` for missing/empty legs; `platform_invalid` for unknown platform). All synthetic cases use only `PAPER_PASS` or `PAPER_REJECT`; there are no other statuses.

## Synthetic case coverage (`placement_cases.csv`)

All counts below are **SYNTHETIC**:

| Group | Cases | Expected status | Guard exercised |
|---|---:|---|---|
| pass | 12 | PAPER_PASS | 6 sports × (Kalshi + Dabble), all guards satisfied |
| sport | 3 | PAPER_REJECT | SOCCER, TENNIS, UFC |
| date | 2 | PAPER_REJECT | 2026-12-27 cutoff; 2026-12-28 holdout |
| stake | 6 | PAPER_REJECT | 0, -5, True, string, NaN, Inf |
| protected_picks | 2 | PAPER_REJECT | Kalshi Protected Picks false/missing |
| prot_tag | 3 | PAPER_REJECT | missing, lowercase, mixed-ticket missing tag |
| dabble_legs | 2 | PAPER_REJECT | 15 and 17 legs |
| model_prob | 6 | PAPER_REJECT | missing, NaN, Inf, below .85, below ask, string |
| direction | 8 | PAPER_REJECT | OVER/NO, UNDER/YES, equal/greater/lower line, invalid lean/side |

Every one of the six core sports appears in the synthetic pass cases and has reject coverage; every guard group has both a passing context and explicit reject cases. The CSV records `case_id`, `group`, `expected_status`, actual `status`, sorted `reasons`, sport, date, platform, stake, protected picks, leg count, representative leg fields, ticker, and notes.

## Files and reproduction

All work is under `outputs/lane87/` only. Standard library only; LF endings; no `__pycache__`; no database, recorder, port 8787, network, exchange, order API, or RFQ calls; no bets; no git operations.

```bash
mkdir -p outputs/lane87
cd outputs/lane87
PYTHONDONTWRITEBYTECODE=1 python3 -B placement_guard.py --write-cases
PYTHONDONTWRITEBYTECODE=1 python3 -B test_placement_guard.py -v
```

Deliverables: `placement_guard.py`, `test_placement_guard.py` (17 deterministic tests), `REPORT.md`, `placement_cases.csv` (44 synthetic cases).

## Risks and limits

This is an independent synthetic guard specification; it does not prove real-market calibration or profitability. It rejects on missing/invalid evidence and never emits a live placement. Any future production wiring requires owner review, real validation, and Blaine's explicit approval; nothing here creates or authorizes a live path.
