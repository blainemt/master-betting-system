# Head coach: the schedule drill failed, so put the missing travel mechanism under pressure

Round 132 added basic schedule congestion and lost all four preregistered predictive comparisons. Its next instruction was right: test a travel interaction with its component effects in the baseline. But neither round has an authenticated native ask or proof of execution; a historical model improvement alone would not win a parlay. Drill next: build reliable schedule, venue and actual start-time custody, then test a truly independent priced cohort.

**Verdict: NOT_GO** for both fixed historical predictive comparisons; **NEEDS_FORWARD_DATA** for native-ask economics and promotion. The [preregistration](PREREG.md) was committed as `5d05ea6fb` before the analysis. No candidate, model change or trading rule was promoted. This is development on repeatedly exposed prior seasons, not independent prospective OOS proof. Backlog family: **P5 travel × congestion**.

## What was tested

For each team, the challenger added whether a 3-in-4 schedule coincided with at least a two-hour UTC-offset change between its previous game's arena and the current arena. The baseline already included separate time-zone-jump and density indicators, previous-ten scoring, points allowed and win rate, last margin and back-to-back status. Both had the same regularization. Outcome thresholds were synthetic game totals above 240.5 or below 210.5, including overtime. Discovery fit used 2,096 games from 2022–24; validation used 1,054 games in 2024–25 and 1,053 in 2025–26, 144 dates each. The interaction appeared for home / away teams in 20 / 20 validation games in 2024–25 and 16 / 13 in 2025–26; some games can contain both, so these are appearances, not independent events.

Log-loss gain is baseline minus challenger, so positive favors the interaction. Intervals are conditional on the fitted models. Two-sided date-cluster sign flips assume symmetry; repeated-team dependence, model-fit uncertainty and earlier adaptive research are not fully represented. BH and BY adjusted four preregistered slots: two actual tests plus two unavailable economic tests set to p=1.

| Synthetic game total | 2024–25 gain | 2025–26 gain | Pooled gain | 95% game-cluster CI | 95% date-cluster CI | Two-sided p | BH / BY q |
|---|---:|---:|---:|---|---|---:|---|
| >240.5 | −.000089 | −.001936 | −.001012 | [−.002520, +.000363] | [−.002404, +.000298] | .15279 | .61117 / 1.00000 |
| <210.5 | −.000227 | −.000059 | −.000143 | [−.001039, +.000861] | [−.001023, +.000803] | .76101 | 1.00000 / 1.00000 |

Both tests failed the fixed requirements of positive gain in each validation season, positive interval lower bounds and BY q≤.10. For >240.5, pooled observed / baseline / challenger rates were **27.34% / 26.96% / 26.99%**, log losses **.562876 / .563888** and Brier **.189529 / .189881**. For <210.5, rates were **17.37% / 16.60% / 16.61%**, log losses **.436276 / .436419** and Brier **.135041 / .135057**. These are model-versus-model metrics, not market comparisons.

Source SHA256 and preregistered data gates passed. The reconstructed source excludes 10, 8, 4 and 8 games in the four seasons; seven 2024–25 games were already missing from that season's source. Missing games can distort both congestion and the previous venue. Zone offsets use local calendar-date noon, not actual tip-off; a previous venue is not proof of the flight, departure time or where off-days were spent. Neutral-site games, schedule completeness, source timing and corrected scores are not independently authenticated. Small interaction counts limit power, and this result does not establish that travel or fatigue has no effect.

[Study and results](study.py) reproduce the computation and [results.json](results.json) records source checks and metrics. [Verification](verification.json) recomputes evaluation losses, bootstrap intervals, sign-flip p-values and BH/BY from saved forecasts; it does not independently reconstruct features, refit models or authenticate sources.

## Economics and parlay readiness

There were **2 predictive tests, 0 priced cells, 0 economic tests, 0 discoveries and 0 survivors**. The inherited heterogeneous lane count is **11,390 → 11,392**, not a unique-cell count or global multiple-testing denominator. [Round counts](TEST_COUNTS.csv) distinguish actual tests from planned slots. No native side-specific ask with positive size, correct event and settlement, timing, independent forecast custody and finality was established. Model-versus-market log loss, calibration, net ROI and +1¢ ROI are therefore unavailable. Displayed depth alone would not establish a fill. Fees must use 0.07×ask×(1−ask), with the fee recalculated under +1¢ stress; real per-contract rounding can be higher.

[Scoreboard](SCOREBOARD.md) carries prior exposed model-versus-ask comparisons with their limitations. This round built **0** paper tickets at 750x+, observed **0** maker prices and **0** newly settled ticket hits; system-wide daily totals are unknown. Gross payout-implied break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. Actual fill, calibrated joint probability and the joint-to-payout gap are unknown. There are no newly graded independent legs in either the 75–<85% or 85–<95% bucket.

## Next drill

Reconcile a complete official team schedule, neutral venues and tip-off timestamps against these historical feeds. Then preregister a two-sided test of actual recovery hours and direction of time-zone travel, with a matched baseline and a separately frozen, independently custodied native-ask forward cohort. Do not reuse this exposed sample as independent confirmation. Build no survivor until a full family, multiplicity, game clustering, native asks, fee stress and forward validation are established.

**[OURS, OPEN; archive novelty unverified]** Venue-to-venue offset may overstate circadian stress when a team arrives early enough to adjust; it may also understate disruption when a short scheduled recovery includes late arrivals. Falsify using timestamped travel or documented arrival proxies, true game clocks and a fixed two-sided historical design, then validate against independently captured asks. This round did not measure actual arrivals.

Paper only; no bets, orders, RFQs, Kalshi/Dabble tickets or changes to protected services, data, sealed holdouts or models. Local commits only.
