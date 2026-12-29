# Head coach: the last round explained a block but did not test a model

Round 89 proved that one public quote request was blocked. It produced no usable goalie news, price or market comparison. Repeating that endpoint would not fix the research gap. This round tested a different, historical scorekeeper question: does a venue's difference between home and visiting teams' credited rates repeat? **The fixed adjustment did not pass.** Next drill: seek independently timed scorer personnel changes or genuine pregame player forecasts with matched native asks. Do not keep adjusting this same exposed sample to force a result.

## Verdict: NOT_GO for this fixed historical diagnostic

The [plan](PREREG.md) was committed as `470df28d3deaa1dd8fd63b62418134bc864179d2` before the outcomes were calculated. It compares each venue's earlier home-versus-visitor rate difference with later games, after subtracting each team's prior home or road rate. It checks the earlier pattern and its opposite. A positive gain means a smaller squared prediction error than assuming no venue-specific difference; these are team event-rate errors, not betting returns.

| NBA credited event / adjustment | 2024–25 gain | 2025–26 gain | Pooled gain [95% game interval] | BH q / BY q |
|---|---:|---:|---:|---:|
| Assists / same direction | −0.00013328 | −0.00002234 | −0.00007781 [−0.00021957, +0.00006777] | .711 / 1.000 |
| Assists / reversed | −0.00029754 | −0.00043468 | −0.00036611 [−0.00051372, −0.00021944] | .00030 / .00093 |
| Blocks / same direction | +0.00002701 | +0.00000139 | +0.00001420 [+0.00000034, +0.00002853] | .138 / .427 |
| Blocks / reversed | −0.00007177 | −0.00004900 | −0.00006039 [−0.00007450, −0.00004614] | .00030 / .00093 |
| Rebounds / same direction | −0.00006374 | −0.00000858 | −0.00003616 [−0.00011504, +0.00004316] | .744 / 1.000 |
| Rebounds / reversed | −0.00011401 | −0.00017355 | −0.00014378 [−0.00022310, −0.00006318] | .00240 / .00745 |

Each line covers 1,230 games and 30 arena labels per season, 2,460 game observations pooled. The block result was positive in both seasons but missed the fixed BY threshold of .10. For 2025–26, block zero-baseline/adjusted mean squared error was .00139801/.00139662; the improvement is very small. The low q values on reversed adjustments indicate deterioration under this calculation, not profitable signals. Six comparisons were run; the fixed local family contains 12 tests including six unavailable economic tests set to p=1. Neither correction accounts for the much wider history of adaptive research. The two completed seasons had already been exposed; this is a chronological replay, not independent confirmation.

**Limits:** knowing the number of made or missed shots requires seeing the game; this does not forecast a player prop before tip. A team's home baseline also absorbs much of its own arena effect, so this cannot cleanly identify scorer bias or prove that it is absent. Team tactics, opponents, arena labels and shared training data remain confounders. Game-only resampling does not fully account for repeated teams, venues or uncertainty in the training rates. The [independent reconstruction](verification.json) matched all six 2025–26 counts and point estimates from the same source; it did not independently audit the data, intervals or causal interpretation. Confidence is **high** that these calculations missed the preset gate; confidence in any market edge is **unknown**. The code and full results are [here](results.json).

There are no independently frozen pregame probabilities, exact-side native asks with depth, or settled outcomes in this new test. Model-versus-ask log loss, Brier, calibration, ROI and +1¢ ROI are **unknown**. Nothing is promoted or wired into a model.

## Existing forward paper: NEEDS_FORWARD_DATA

A [round-local, read-only status refresh](results/STATUS.md) at 11:59 AM PT reports internally graded / recorded rows: W1 0/16, W1e 0/22, W1a2 0/15, W1m 0/261, S1P 0/24, N1b 0/0. Zero internal grades do not prove the games are unsettled. One new S1P row appeared since the preceding reconciliation; it was ungraded here. Generic saved price movement is not verified CLV.

These **previous** reconciliations through Nov 29 3:55 AM PT are not new grades or proven fills: W1 late under NFL 2/2 and CFB 9/13, fee-inclusive-cost ROI +95.16% and +32.80% (CFB 95% game interval [−12.88%, +78.12%]), +1¢ +91.42% and +30.30%. W1e early under NFL 2/2 and CFB 10/19, older ask-only ROI +81.97% and −0.64%; +1¢ +78.67% and −2.53%. W1a2 adjusted late NFL 1/1 and CFB 9/13, old ask-only ROI +85.39% and +33.94%; +1¢ +81.97% and +31.33%. W1m NFL 27/32 rungs in two games and CFB 115/212 in 13 games, old ask-only ROI +58.82% and +9.29%; +1¢ +55.85% and +7.08%. Rungs share games; two NFL games cannot support a useful interval. Each sport needs 40 qualifying windy games and the other frozen conditions.

S1L previously matched 2,611 rungs in 25 NBA games: adjusted/midpoint log loss .460480/.460415, difference +.000065 [−.001107, +.001187] by game; actual/model/mid 42.05%/41.82%/41.94%. Although the raw count exceeds 150, eligibility and settlement remain unresolved, and midpoint is not ask. S1P previously reconciled 10 wins in 23 picks across 12 games, old fee-proxy ROI −10.70% [−38.67%, +25.30%], −12.57% at +1¢; model/saved-ask log loss .61848/.60004. It needs 150 eligible legs. N1b has zero signals and 30-minute follow-ups against 100 required; N1c has no independently authenticated first-public goalie signal paired with an exact-side quote against 60 required. CLV is unknown for both.

The [scoreboard](SCOREBOARD_ENTRY.md) separates sports, markets and denominators. This round built 0 paper 750x+ combinations, obtained 0 maker prices and settled 0/0; all-source daily counts, model joint chance and fill haircut are unknown. Before fees, break-even is .133333% at 750x and .100000% at 1000x; the model gap is unknown. New independently graded 75–<85% / 85–<95% legs: 0/0.

Five ranked [research leads and an open claim](IDEAS_AND_CLAIM.md) are local handoffs; the shared catalog, playbook and shadow tables are outside this round's write scope. Firecrawl used **0 credits** this round; live balance was **57,023** at 12:02 PM PT, above the 15,000 reserve, subject to concurrent use. The collector was alive and untouched. No bets, orders, RFQs, exchange tickets, pushes or protected-service edits. No sealed historical holdout was opened.
