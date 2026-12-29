# Head coach: the last round fixed a source gate but still replayed the wrong drill

Round 135 correctly withheld promotion after both overtime interactions failed, but it revisited an idea round 123 had already tested and still produced no native-priced cohort. A cleaned historical source is not a winning ticket. Drill a different mechanism with a stronger baseline and a penalty control, then confront the price-custody gap; stop treating another synthetic endpoint as market proof.

**Verdict: NOT_GO for this fixed historical predictive specification; NEEDS_FORWARD_DATA for economic performance.** Confidence is high that all four fixed development gates failed; confidence in any real market edge is unknown. Nothing is promoted. The [preregistration](PREREG.md) was committed as `3084bab74` before these source rows or test results were examined.

## What was tested

A team's recent rotation-change feature is the fraction of its previous game's five highest-minute players who were absent from the top five in the preceding game. Ties use ascending recorded player ID. Both teams' features were added to a baseline with each team's previous-ten scoring, points allowed and wins, last margin, next-day turnaround and last-game top-five minute share. This records prior rotation membership, not target-game availability, injury, starting status, shared court minutes or a coach's intent. Histories reset each season and update only after the full date. Player rank may be distorted by integer-like clocks or overtime; invalid or omitted games can alter the recorded predecessor. Publication vintage, roster completeness and team identities were not independently authenticated.

SHA-verified 2022–23 through 2025–26 player logs contributed **1,220 / 1,222 / 1,219 / 1,222 valid games**, respectively; excluded fractions were **0.81% / 0.65% / 0.33% / 0.65%** of source games. The 2024–25 source has 1,223 games, seven fewer than a full 1,230-game season; missing source games are not captured by the exclusion fraction. Training used **2,129** eligible games from 2022–24. Validation used **1,064** games in 2024–25 and **1,065** in 2025–26, 144 dates each. These seasons have been repeatedly examined and are chronological development, not a project-wide independent holdout. The named sealed pools and 2026–27 outcomes were not opened.

Targets were synthetic full-game scores **>240.5** and **<210.5**, including overtime; they are not matched to a venue's contracts. Gain below means baseline minus challenger log loss; positive favors the challenger. Game and date bootstrap intervals are conditional on fitted models, and date sign-flip p-values assume symmetry. Repeated teams and training uncertainty are not fully captured. BH/BY use six preregistered slots: four executed two-sided predictive tests plus two unavailable economic tests set to p=1; this does not correct the much wider adaptive project search.

| Target and fit | 2024–25 gain | 2025–26 gain | Pooled gain | 95% game CI | 95% date CI | p | BH / BY q |
|---|---:|---:|---:|---|---|---:|---|
| >240.5 ridge | +.000401 | +.000609 | +.000505 | [−.000328, +.001326] | [−.000263, +.001271] | .209 | .401 / .982 |
| >240.5 unpenalized | +.000404 | +.000610 | +.000507 | [−.000309, +.001327] | [−.000278, +.001302] | .212 | .401 / .982 |
| <210.5 ridge | −.000916 | −.000449 | −.000683 | [−.001947, +.000534] | [−.001932, +.000497] | .266 | .401 / .982 |
| <210.5 unpenalized | −.000921 | −.000456 | −.000688 | [−.001957, +.000569] | [−.001948, +.000475] | .267 | .401 / .982 |

All intervals cross zero and every BY q exceeds .10. Under ridge, upper-tail pooled observed / baseline / challenger rates were **27.34% / 28.09% / 28.03%**, and baseline / challenger LL **.562068 / .561563** and Brier **.189594 / .189370**. Lower-tail rates were **17.24% / 16.25% / 16.23%**, LL **.433971 / .434653** and Brier **.134089 / .134307**. These are coarse model-versus-model calibration summaries, not evidence of beating the market.

[Study](study.py), [results](results.json) and compressed per-game predictions preserve the drill. [Independent saved-prediction checks](verification.json) recompute targets, losses, intervals, sign flips and BH/BY, but do not reconstruct source histories, refit models, or authenticate a price or execution. The [prior-report inventory](prior_reports_manifest.json) reads and fingerprints 682 available top-level reports; its headings and verdict extraction are mechanical review, not independent statistical reanalysis. The copied [mass-search reference](mass_search_reference.py) was not run and the daemon was not edited.

## Economics, count and next drill

This round executed **four predictive comparisons, zero native-priced cells, zero economic tests and zero survivors**. The [round-local count](TEST_COUNTS.csv) records the inherited heterogeneous total **11,396 → 11,400**; this is not a unique-cell count or a defensible global FDR denominator. No valid independently frozen model forecast, exact-side native ask with positive size, compatible settlement and final outcome chain was established. Market log loss, ask calibration, ask ROI, +1¢ ROI, fill and intervals remain unknown. Positive displayed depth alone does not prove a fill. Recompute `0.07 × ask × (1 − ask)` after +1¢ and consider actual rounded fees if an eligible cohort becomes available.

The [round scoreboard](SCOREBOARD.md) carries earlier exposed sport/market benchmarks and their limits. Newly built ≥750x paper tickets / authenticated maker prices / proven positive-EV tickets / newly settled hits were **0 / 0 / 0 / 0** for this round; system-wide daily totals are unknown. Gross 750x / 1000x break-even chances are **0.133333% / 0.100000%** before fees. The joint probability, payout haircut and joint-minus-break-even gap are unknown. No newly independently graded legs fall into the 75–<85% or 85–<95% model buckets.

Next, rotate away from rank-only roster replays: establish timestamped verified target-game lineups and an independently committed NBA alternate-line forecast joined to a fresh exact-side native ask, depth and final settlement. Preregister the complete eligible price-cell family and test both directions with game clustering, BH/BY and +1¢ stress; separately verify source completeness and true minute clocks. Do not promote on the current exposed synthetic tests.

**[OURS, OPEN; archive novelty unverified]:** a change in a team's verified shared-court rotation might alter total-tail risk differently when a primary ball handler is confirmed absent, even with stable top-five aggregate minute share. Falsify in either direction using timestamped lineups, possession or substitution overlap, fully specified historical dates and a separate prospectively frozen exact-ask cohort, with game/date clustering, complete multiplicity, fees and +1¢. This round did not observe those inputs.

Paper only. No orders, bets, RFQs, venue tickets, model promotion, protected-service changes or push. The shared logs and scoreboard have concurrent changes; this round's local records avoid taking ownership of other lanes' work.
