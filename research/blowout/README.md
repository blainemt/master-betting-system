# NBA blowout risk

Implementation: `engine/blowout.py`. Cached main home spreads feed a normal margin estimate; Kalshi alternate strikes are excluded as main-spread estimates. Missing spreads remain unknown. NBA picks, Top 50 and Alt 50 display P(15+) and High; JSON/API list rows carry `blowout_prob`, `blowout_high`, spread, total, source and snapshot time.

High means absolute spread at least 10 or P(15+) at least 0.35. High-risk rows remain visible, but Alt 50 selection, its Python parlay calculator, `picks.build_parlays` and app ticket validation exclude them. This portfolio rule is always on. NFL/NHL are unchanged.

`MINUTES_ADJUSTMENT_ENABLED` is OFF. The daily NBA generator supports adjusting the existing stat mean by adjusted / projected minutes before distribution export, calibration and play-probability multiplication. It requires an explicit pregame lineup role. Do not enable without a valid registered held-out replay; regenerating daily projections is required after a future promotion.

- Protocol: [PREREG.md](PREREG.md).
- Evidence gate: [RESULTS.md](RESULTS.md), [machine results](RESULTS.json). 115,238 cached graded props; zero eligible served replays; probability promotion unsupported.
- ESPN snapshot: [postmortem](postmortem_2026-10-21.md), [machine snapshot](postmortem_2026-10-21.json). At 2026-10-21 19:08 PT all 43 legs remained pending. Actuals/minutes are current observations, not final grades.
- Verification: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q`: 561 passed, 16 subtests passed, zero failures.

Reproduce the cached eligibility gate with `python3 -m research.blowout.evaluate`. Refresh this evening's ESPN scoreboard and summaries with `python3 -m research.blowout.postmortem`; this uses recorder robots/backoff transport and writes immutable raw receipts through existing recorder storage. Neither command calls paid odds or order endpoints.
