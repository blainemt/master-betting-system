# Head coach: round 133 lost the travel drill; measure the clock before calling it recovery

Round 133's travel × congestion feature lost both fixed predictive tests. It correctly demanded a real clock but did not establish one. Round 134 joined a separate scheduled-tip archive and tested whether a continuous start-to-start interval adds predictive value beyond back-to-back status. The drill failed its gate; the schedule join is useful, but it is neither actual recovery time nor an executable price.

**Verdict: NOT_GO for the scheduled-clock predictive feature; NEEDS_FORWARD_DATA for native-ask economics and any promotion.** Confidence in a *profitable edge*: unknown. No model, market rule, survivor or ticket is promoted.

## Source gate and study design

The original [preregistration](PREREG.md) was committed as `d47fda5a9` before schedule extraction. Its fixed 90% coverage gate failed: **0/1,220** reconstructed 2022–23 games matched the NBA event archive. The test did not run. [Coverage code and counts](coverage.py) show the gate and attrition in [coverage.json](coverage.json). This is a failure of this archive/matching design, not proof the games did not happen or that another source cannot provide times.

After seeing only source coverage, a separate [narrower preregistration](PREREG_2.md) was committed as `bbaf35adb` before model comparisons. It retained the same endpoints, methods and gates, but trained on **1,002 games in 2023–24** and evaluated **1,026 games in 2024–25 and 944 in 2025–26**. Those seasons have been exposed repeatedly; the validation is chronological development replay, not independent OOS proof. The source window was selected after the coverage result, so local multiplicity correction does not cover this adaptive choice or earlier program research.

For each game, the challenger adds home and away hours from each team's immediately preceding reconstructed scheduled start to the current scheduled start; the baseline already includes calendar back-to-back indicators, previous-ten scoring, points allowed and win rate, and last margin. Both use the same standardized ridge logistic model. Outcomes are synthetic full-game totals including overtime. Exact event side, price and settlement are not attached. The game logs were hash-checked, and **1,203/1,222**, **1,209/1,219** and **1,177/1,222** reconstructed games uniquely matched by PT date and team identities in discovery and the two validation seasons. Of history-eligible games, **39**, **28** and **109**, respectively, lacked a current or predecessor match; none was imputed. The test uses **1,970 validation games**, 287 game dates.

Scheduled start-to-start is not the interval from actual game end to arrival or sleep. Scheduled times may have been revised after the event; their pregame custody was not authenticated. Earlier excluded source games, incomplete original schedules, game-date conventions and neutral venues can distort predecessor identity or exposure. These caveats limit inference even with high match rates.

## Results

Gain is baseline minus challenger log loss; positive favors the new feature. The two-sided p-values use date-cluster sign flips; 95% bootstrap intervals cluster separately by game and date. The intervals condition on fitted models; repeated-team dependence and fit uncertainty remain. BH/BY use four preregistered slots: these two actual comparisons and two unavailable economic slots assigned p=1.

| Synthetic outcome | 2024–25 gain | 2025–26 gain | Pooled gain | 95% game CI | 95% date CI | p | BH / BY q |
|---|---:|---:|---:|---|---|---:|---|
| Total >240.5 | −0.000372 | +0.000531 | +0.000061 | [−0.000348, +0.000468] | [−0.000581, +0.000637] | 0.8484 | 1.000 / 1.000 |
| Total <210.5 | −0.000133 | −0.000590 | −0.000352 | [−0.000749, +0.000040] | [−0.000795, +0.000065] | 0.1060 | 0.424 / 0.884 |

Both failed the requirement of positive gain in each season, positive pooled game and date lower bounds, and BY q≤0.10. For >240.5, pooled observed / baseline / challenger rates were **26.90% / 26.41% / 26.40%**, baseline / challenger log loss **0.554597 / 0.554537**, and Brier **0.186498 / 0.186465**. For <210.5, the corresponding rates were **17.66% / 17.60% / 17.62%**, log loss **0.444891 / 0.445243**, and Brier **0.138165 / 0.138303**. These are model-versus-model metrics, not market comparisons; CIs span zero and do not establish absence of every fatigue effect.

[Study](study.py) reproduces the fixed model and [results](results.json) records the metrics. [Verification](verification.json) recomputes outcomes, scores, bootstrap intervals, sign flips and correction from the saved forecasts; it does not independently reconstruct features, fit the models or authenticate timestamps. Code runs one process at low CPU and I/O priority, SQLite is read-only, and no current-season rows were queried.

## Economics, count and next drill

This round ran **2 predictive tests**, **0 priced cells**, **0 economic tests**, **0 discoveries** and **0 survivors**; local BH/BY family has four slots. [Test counts](TEST_COUNTS.csv) carry the inherited heterogeneous count **11,392 → 11,394**; this is neither a unique-cell count nor a global FDR denominator. No native side-specific ask with size, unambiguous rules, prequote forecast custody and independently verified final settlement was established. Market log loss, calibration against ask, fee-adjusted ROI, +1¢ ROI and an actual fill are unknown. Even positive displayed depth would not establish a fill; fees are 0.07×ask×(1−ask), recomputed after +1¢, and actual per-contract rounding may be higher.

[Scoreboard](SCOREBOARD.md) retains prior exposed sport/market comparisons and their limits. Round-built ≥750x paper tickets, authenticated maker prices and newly settled hits are **0 / 0 / 0**, with whole-day system counts unknown. The gross payout-implied chances for 750x and 1000x are **0.133333%** and **0.100000%** before costs; calibrated joint chance, actual fill, haircut and joint-minus-break-even gap are unknown. No independent 75–<85% or 85–<95% legs were graded.

Next, seek a separately witnessed complete official schedule with actual end times and timestamped revisions; preregister a two-sided end-to-start recovery test against the existing baseline, without reusing the exposed seasons as final confirmation. In parallel, assemble a genuinely prospective NBA native-ask cohort with exact settlement, side, price, depth and prequote model custody. Do not convert another synthetic game-total gain into a market-edge claim.

**[OURS, OPEN; novelty unverified]** Start-to-start intervals may conceal a larger recovery deficit specifically when prior games have overtime or late finishes. Falsify by comparing preregistered end-to-start and start-to-start predictors with both main effects, on complete timestamped schedules, and then test against independently captured native asks. This round did not observe actual game ends.

The shared scoreboard already contains concurrent staged and unstaged edits from other lanes; the round-local scoreboard records this result without committing or overwriting their work. Paper only; no bets, orders, RFQs, Kalshi/Dabble tickets, protected data, or running services were changed. Local commits only.
