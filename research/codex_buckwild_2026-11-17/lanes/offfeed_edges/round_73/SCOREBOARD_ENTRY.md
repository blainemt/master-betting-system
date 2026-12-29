# Round 73 scoreboard — paper research

All paper ROI below uses saved asks plus the fee proxy, not verified fills. Confidence intervals cluster games; these outcomes overlap earlier rounds, and multiple rungs from one game are dependent.

| Sport / market | Model vs market log loss; calibration | Saved-ask ROI / +1¢ |
|---|---|---|
| NBA scorekeeper picks S1P, 23 picks / 12 games | Model / ask LL .61848 / .60004; hit / model / ask 43.48% / 51.51% / 46.87%. Model-minus-ask LL CI [−.01635, +.04478]. | −10.70% [−38.67%, +25.30%]; −12.57% |
| NBA scorekeeper all-rung S1L, 2,611 binary rungs / 25 games | Model / **midpoint** LL .460480 / .460415; hit / model / midpoint 42.05% / 41.82% / 41.94%; 74 nonbinary settlements excluded. | Not computed for all rungs; midpoint is not an ask. |
| CFB total W1m, 212 rungs / 13 games | Model / ask LL .53475 / .54293; hit / model / ask 54.25% / 52.84% / 48.37%; LL difference CI [−.04572, +.03050]. | +9.29% [−25.00%, +44.06%]; +7.08% |
| NFL total W1m, 32 rungs / 2 games | Model / ask LL .49823 / .58325; hit / model / ask 84.38% / 57.51% / 52.31%. Two-game uncertainty is uninformative. | +58.82%; +55.85% |
| CFB total W1a, 13 games | No independent model probabilities; no market LL comparison. | +33.94% [−13.32%, +80.84%]; +31.33% |
| NFL total W1a, 2 games | No independent model probabilities; no market LL comparison. | +98.50%; +94.57% |
| NHL visitor 2+ shots, 2025–26 exposed replay, 1,621 skater appearances / 97 games | No native ask. Baseline / rink model LL .64021 / .64183; hit / baseline / rink model 43.12% / 49.90% / 49.82%. | Unknown. |
| Other sports / market types | No new matched observations. | Unknown. |

None reaches the full preregistered decision and execution gates. This round built 0 paper 750x+ combinations, maker-priced 0, verified positive-EV 0, newly settled 0/0. Whole-day cross-lane totals, actual payout, haircut and joint probability are unknown. Before fees, 750x and 1000x require 0.1333% and 0.1000% respectively; model-to-breakeven gap is unknown. New independently verified 75–<85% and 85–<95% calibrated legs: 0 / 0.
