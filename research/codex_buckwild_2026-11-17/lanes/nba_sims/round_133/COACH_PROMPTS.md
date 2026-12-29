# Coach as Blaine — round 133

Round 132 challenged the input instead of pretending another marginal simulator fixes it. That found a clock regime break, but 18 web-extracted games do not establish a repair, roster completeness, or any predictive edge. Round 131's calibration exercise had already failed; the previous prompts got us a useful input audit, not a model improvement. This round must quantify a reproducible repair under explicit limits.

1. Can we reconstruct older minute totals without inventing seconds?
2. Why should team-minute conservation help; when does overtime invalidate it?
3. What if the missing seconds are concentrated in the players we care about?
4. Are historical minute seconds really absent or only formatted differently?
5. Can a player with under one minute be missing altogether?
6. What happens when an entire appearance is missing?
7. Does a normal-looking team total hide two offsetting source errors?
8. Can a player rename make a complete game look incomplete?
9. Is a box-score extract independently authenticated as original PDF bytes?
10. Are web source omissions selected by particular teams or dates?
11. Do training repairs use information unavailable at forecast time?
12. Can completed-game totals repair historical training labels without leaking into forecasts?
13. What if the constraints actually make player-level accuracy worse?
14. Does the gain hold for both absolute and squared error?
15. Does the repair eliminate ranking ties or merely change their common offset?
16. Does an OOS season replicate the same gain and uncertainty?
17. How much do recurrent players and teams undermine game-cluster uncertainty?
18. Can inferred source precision shift minute thresholds in either direction?
19. Are extra-period games treated using their actual total instead of assuming 240?
20. Are true zero-minute DNPs distinguishable from omitted appearances?
21. Can a simulator enforce five-player-on-court minutes without forcing fake certainty?
22. What does an adaptive 100,000-path run prove when the inputs are unverified?
23. Where are timestamped injury status and lineup shocks in the player-minute distribution?
24. How does a corrected input change same-team and opposing-player joint outcomes?
25. Where is the pregame-custodied prediction paired with an executable sized ask?
26. What is the net payout after the maker's haircut and fee?
27. Which 750x candidate has an actually verified joint chance above its actual break-even?
28. Could a 99%-versus-50% discrepancy be a stale status, DNP, or bad match instead of edge?
29. Are we testing an already exposed sample and overstating independence?
30. What exact test would show this repair is wrong or economically useless?

## Three-level question ladder

- Why might minute imputation matter? Truncation systematically depresses recorded minutes. Why not add 30 seconds everywhere? A team's discarded seconds are constrained by the known total. What could break it? Missing players, player-specific fractional clocks, bad aliases or use of hindsight. Test a symmetric conservation estimator against the fixed midpoint on separately dated historical games; measure both signs, uncertainty and source coverage. This repairs historical labels only; game totals and appearances are never pregame features.
- Why are correlated simulated minutes important? Five positions share a fixed game clock. Why is a conservation calculation insufficient? Rotation, substitution and overtime determine joint dependencies. What would disprove a useful model? A future pregame-frozen joint prediction fails proper scoring against observed games and prices. No claim of simulator improvement follows from the present data check.
- Why might a large apparent edge evaporate? The executable ask, fee and maker haircut move break-even. Why not claim a 750x winner from a probability alone? One lucky outcome says little about 0.1% tails. What is the falsifier? A preregistered forward sample of exact-sided, timestamped, sized asks and settled tickets fails calibrated joint-probability and net-EV checks. We have no such cohort here.

## New blind spots

See FEATURE_UNIVERSE.md; these are unvalidated candidate factors, not asserted discoveries. The present drill tests only the historical clock-repair claim.
