# Prereg addendum — sweep 20, H14b: replicate the combo DNP/scalar settlement rule (incl. NO-side legs) on post-Dec 2 tickets

Written Dec 9 2026 ~4:05 AM PT, before any fetch. Extends prereg_2026-12-02_sweep10_H14_void_legs.md (sweep 10, medium confidence; only 1 clean case, YES side; NO side untested).

- Universe: every KXMVE ticker in data/real_kalshi_combos.jsonl + research/bankroll_scaling/safe_leg_requote_log.jsonl (read-only), public GET /trade-api/v2/markets. Legs from each combo's mve_selected_legs (market_ticker, side).
- Clean case = finalized combo with >= 1 leg result=scalar and every other leg won on its side.
- Rule under test: combo settlement_value_dollars = product over scalar legs of (v if side yes else 1 - v), v = leg settlement_value_dollars; tolerance 0.01.
- Also: combos with >= 1 scalar leg and >= 1 lost leg must settle 0 (no).
- Pass (raise to HIGH): >= 3 clean cases incl. >= 1 NO-side scalar leg, 0 contradictions. Any contradiction is reported verbatim.
- Descriptive: how often scalar legs appear in our logged combos; mean v vs the leg's side ask at build where logged.
