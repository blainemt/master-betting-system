# Head-coach review — round 129

Round 129 demonstrated that the forecast groups contained information about recorded wind, but stopped one step short of the wager: it did not show that forecast wind predicts whether the total finishes under. The next drill was to train a total prediction using only the forecast and test it on later games. Even that is not proof of value against a market price, and this particular archive has been repeatedly examined.

**Verdict: NOT_GO for the trained forecast-group probability model; NEEDS_FORWARD_DATA for an NFL wind-total economic test.** Coaching and the [preregistration](PREREG.md) were committed as `30e6092a9` before calculating this round. No model was promoted and no sealed outcomes were accessed.

## Test and results

The existing archive covers four venue/airport pairs (Chicago/Midway, Kansas City/MCI, Buffalo/BUF and New England/Boston). The outcome is whether the full-game score finished under the historical sportsbook closing total; that total is a scoring threshold, not a Kalshi ask. Both models were trained on the same 2021–22 matches. The constant model predicted 54.10% under for every game. The forecast-group model predicted 61.90% under when the forecast was below 10 mph and 50.00% when it was at least 10 mph. The probabilities use the preregistered one-win, one-loss smoothing.

In 2023–24, **56 matched games across 41 dates** were scored from 71 scheduled games; 15 lacked qualifying forecasts. The under rate was 37.50% overall. In the low-forecast group it was 5/21 = **23.81%**, against the model's 61.90% prediction. In the high-forecast group it was 16/35 = **45.71%**, against 50.00% predicted. Overall, the group model averaged **54.46%** predicted under versus **37.50%** observed. There were no pushes or missing total outcomes among the matched games. Discovery had 59 of 75 scheduled games matched; 16 forecasts were unavailable.

| 2023–24 score, lower is better | Constant | Forecast groups | Gain: constant minus groups [95% date-cluster CI] | Local BY q |
|---|---:|---:|---:|---:|
| Brier | 0.26193 | 0.27870 | −0.01677 [−0.03282, −0.00030] | 0.06959 |
| Log loss | 0.71706 | 0.75177 | −0.03472 [−0.06735, −0.00113] | 0.06959 |

The two-sided local BH q is 0.04640 for each metric; the family contains two scores and the 10,000-draw bootstrap resamples dates, preserving games within each sampled date. Bootstrap sign p-values are approximate, and the intervals fix the fitted probabilities rather than including training uncertainty. The larger adaptive search has unknown multiplicity; results and local q-values **do not establish a general effect**. The later seasons and selected sample are exposed, not an independent OOS holdout. Date clustering also does not remove repeated-team, venue or season dependence. Historical forecast publication time is assumed rather than authenticated; airport wind differs from field-level wind and 31 of 146 scheduled games lacked qualifying forecasts. The [study](study.py), [results](results.json) and separate [recount](verification.json) reproduce counts, probabilities and losses; the recount does not independently verify bootstrap, source timestamps or the underlying scores.

This result is compatible with round 129's finding that forecast groups predict the recorded wind threshold: predicting weather is not the same as predicting a total. It does not show that forecasts can never help; it says this simple fitted rule failed in this exposed temporal comparison to a constant baseline. The baseline is not the market.

## Pricing and parlay readiness

No new independently custodied, sized, settled Kalshi leg was evaluated. NFL total model-versus-market log loss, Brier, calibration, fee-adjusted ask ROI and +1¢ ROI are **unknown**. Zero round-built 750x+ paper tickets, authenticated maker payouts, demonstrated positive-EV tickets, settlements or hits; whole-day ticket counts are unknown. Gross pre-fee break-even chance is **0.133333% at 750x** and **0.100000% at 1000x**. The joint model chance, maker haircut and EV gap remain unknown. See the [scoreboard entry](SCOREBOARD_ENTRY.md).

## Next drill and unfinished work

Freeze a genuinely new eligible outdoor game and capture a kickoff-covering NWS forecast with issuance and receipt at least three hours before kickoff, plus a contemporaneous exact-side native Kalshi book with positive displayed size and verified terms. Do not count forecast revisions of the same game as new games. Once an independently preregistered cohort contains at least 40 eligible settled games, assess both directions with date/game clustering, the stipulated per-contract fee, +1¢ stress and multiplicity correction. No new prospective game or native book was captured in this round; a predictive development test is not a forward enrollment.

The five new Firecrawl-sourced and mechanically tested trends were **not completed**. The available Firecrawl accounting workflow writes outside this round's permitted write boundary, so no unaccounted billed call was made. Historical public ticket splits, verified Pinnacle closing prices, field-level wind and authenticated historical forecast publication remain missing. No [LIT→OURS] claim was confirmed. Five proposed blind spots and an original open claim are recorded in [coaching prompts](COACH_PROMPTS.md); the shared feature universe and playbook are outside the authorized write paths. The 660 prior main-loop reports were read programmatically in full, but not individually reviewed in detail; global novelty and multiplicity cannot be guaranteed.
