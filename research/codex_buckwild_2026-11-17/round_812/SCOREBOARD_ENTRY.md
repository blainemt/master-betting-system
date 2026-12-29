
## Round 812 — college half/full price disagreement and paper consolidation

| Sport / market | Settled observations / hits | Model / ask log loss | Hit / model / ask | Paper ROI at ask + rounded fee proxy |
|---|---:|---:|---:|---:|
| NBA assists props | 7,655 / 3,234 | .5149 / .5047 | 42.25% / 42.44% / 43.75% | −6.92% |
| NBA points props | 9,983 / 4,611 | .5485 / .5350 | 46.19% / 46.55% / 47.62% | −6.34% |
| NBA PRA props | 7,997 / 3,980 | .6345 / .6045 | 49.77% / 49.79% / 51.81% | −7.35% |
| NBA rebounds props | 10,714 / 4,742 | .5189 / .5133 | 44.26% / 44.56% / 46.02% | −7.20% |
| NBA threes props | 10,550 / 4,609 | .5331 / .5245 | 43.69% / 43.63% / 45.07% | −6.50% |
| NHL points props | 9,588 / 4,156 | .5234 / .5225 | 43.35% / 43.28% / 44.88% | −6.90% |
| NCAAB full-game winner, R812 Dec 2–9 forward | Not yet captured / 0 | Unknown | Unknown | Unknown |
| NFL and game-line markets | Not newly graded | Unknown | Unknown | Unknown |

The paper-trial aggregate is a **descriptive regrade of existing published candidate grades**, not fresh OOS. It counts correlated candidate rungs and sides, not independent games or executed fills. For finite log loss, 331 NBA/NHL prop rows with a 0 or 1 model probability or ask were excluded, as were 2,580 nonbinary/pending rows; NFL/game lines were deliberately outside this audit. It uses the already-recorded settlement and ask, and a rounded one-contract fee proxy; chronology, native settlement, size and execution were not reauthenticated. Across 56,487 rows / 25,332 wins, model/ask LL **.5434/.5325**, hit/model/ask **44.85%/44.97%/46.44%**, hypothetical ROI **−6.86%**. Probability bins 0.8–<0.9: **5,635**, hit/model/ask **82.95%/84.59%/84.09%**; 0.9–<1.0: **845**, **86.04%/91.91%/87.49%**. The latest available graded date is Nov 28, not a current independent validation. [Regrade and source hashes](round_812/paper_regrade.json).

R812 **NEEDS_FORWARD_DATA**: the source worker is scheduled for Dec 2–9; no outcomes, intervals or price screens are available yet. R223 and R812 outcomes remain sealed through Dec 11 noon PT and all settlement/rule gates. Full real/paper reconciliation and authenticated current OOS calibration remain incomplete. [Report](round_812/REPORT.md).

Round-built ≥750x paper constructions / maker-priced / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide counts, model joint and payout-implied chance unknown. Gross 750x / 1000x break-even **0.133333% / 0.100000%**, before costs.
