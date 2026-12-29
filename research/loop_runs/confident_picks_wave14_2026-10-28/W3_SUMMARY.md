# Wave14 W3 summary

Extended frozen Wave13 history with game-balanced diagnostics, missing-grade coverage, per-night and leave-one-night-out sensitivity for model-only, numeric joint, and confirmed-player joint cohorts. Exact source SHA256 and inherited conflict counts are retained in W3_backtest.json; ALGO.md documents interpretation and reproduction.

35 source/timing/league/market cohorts remain separate. Zero graded confirmed-player joint observations. Numeric-joint evidence is single-night within every nonempty cohort, so omitting that night leaves no graded evidence. No additional calendar history or prospective reliability established. SYSTEM READY / TONIGHT EMPTY remains the supplied operational status; existing numeric and participation rules remain unchanged.

Validation: `python3 -m research.cal89.wave14_backtest` completed; `python3 -m pytest -q tests/test_cal89_wave14.py tests/test_cal89_wave13.py tests/test_cal89_ticket_backtest.py` — 13 passed. Tests cover boundary gates, strict boolean participation, no input mutation, missing grades, clustering, unknown identity/date handling, cohort separation and model-only versus joint selection.

No API usage, orders, network, DB writes, production edits, push or app restart.
