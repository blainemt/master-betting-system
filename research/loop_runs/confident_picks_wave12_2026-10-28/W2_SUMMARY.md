# Wave12 W2 — game-line placeable path audit

Result: **NOT-READY**. No cached game ML/spread/total establishes Model ≥89% and captured Kalshi ask ≤90c tonight or among the audited graded captures. No orders, network calls, pushes, or admission-rule changes.

Evidence: `research/cal89/gamelines_wave12_2026-10-28.json`, captured 2026-10-28 20:07:56 UTC. Reproduce with `python3 -m scripts.game_lines.placeable_audit`. Databases are opened read-only in read transactions; reruns can differ as collectors append data. Candidate sources overlap; counts are rows, not unique executable contracts.

| Tonight, upcoming PT-day events | Candidate rows |
|---|---:|
| NBA ML / spread / total | 24 / 1,508 / 1,389 |
| NHL ML / spread / total | 8 / 64 / 140 |
| MLB ML / spread / total | 0 / 12 / 19 |
| NFL | 0 |
| Total | 3,164 |

2,793 candidate rows have captured asks ≤90c. All 3,164 lack a supported cached model probability. NBA/NHL artifacts and their daily derivatives are retired by `models/v2/runtime.py` because training includes SBR data. MLB lacks a supported game forecast. No supported simulator module exists. The only daily game cache, `games_2026-10-21.json`, contains 11 NBA and two NHL forecasts, all retired; no NFL entry exists.

Historical `pick_log` and `list_snapshots` produce 2,102 binary-graded game-line captures across separate source/timing/league/market cohorts. Only 31 have a numeric frozen Model %, none ≥89%; every cohort has zero 89∩90 and zero full admissions. Sources may overlap and must not be pooled for a hit-rate claim. Post-start captures are reported separately. Pick-log prices are execution-price proxies, not verified historical best asks. Market-derived list probabilities remain missing Model %. Strong observed win records with missing Model % do not establish qualification.

The saved CV artifacts show that high game-model probabilities can exist historically: NFL H2H has 95 Elo, 44 GLM, three XGB, five LGBM and nine ensemble rows with either side ≥89%. These are separate model-family diagnostics, not a combined sample or selected production forecasts. They have no captured Kalshi asks, so the intersection is unknown. NBA H2H also has high-probability rows but remains retired. Every retained spread/total CV family has zero sides ≥89% at its recorded main line; that does not exclude higher probabilities at alternate lines. Historical `game_lines.db` sportsbook prices, including assumed-price rows, cannot establish Kalshi asks.

Required artifacts to restore scoring:

- NBA/NHL: retrain and validate on permitted non-SBR histories, with source provenance, prior-only feature cutoffs, temporal validation, calibration, and frozen exact-contract forecasts. Do not re-enable old pickles or daily derivatives.
- NFL ML: a fresh `data/predictions/games_<date>.json` from the saved NFL H2H model and strictly earlier game history, carrying event identity, probability, model version and feature cutoff. No fresh predictions were fabricated during this audit.
- Spreads/totals: a supported simulator or cached forecast adapter with a calibrated margin/total distribution and exact side/line/push semantics. NFL's existing ML-to-spread fallback is explicitly unvalidated; totals pickles/CV alone are not served daily forecasts. Captured integer greater-than contracts retain the existing half-point conversion.
- Historical 89∩90 proof: frozen model probability and version/cutoff, exact event/side/line, contemporaneous explicit Kalshi ask with timestamp, and binary settlement. Market-only pricing must never become Model %.

The existing placeable adapter already accepts game contracts without prop-only lineup requirements. Added a read-only audit entrypoint and regression tests demonstrating admission with a fixture NFL forecast, rejection of retired NBA forecasts, missing totals fallback, source-separated historical counts, and preservation of prop lineup gates. No production model hooks or engine behavior needed changing.

Validation: `python3 -m pytest -q tests/test_game_lines_wave12.py tests/test_placeable.py` — **22 passed**.
