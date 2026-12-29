# Head-coach review — round 128

Round 128 froze a duplicate game and collected a forecast too early to reach kickoff. That produced no independent game, no book and no graded economics. The next drill has to test the forecast's information content and still distinguish weather prediction from a profitable total. Round 129 does that first drill on old, already exposed games; it does not establish an edge.

**Verdict: NEEDS_FORWARD_DATA for the wind-total strategy; NOT_GO for promotion. Confidence: moderate that this small historical sample's forecast groups carry information about the recorded wind threshold; unknown for independent seasons, stadium wind and betting returns.** The [preregistration](PREREG.md) was committed as `a13fb388a` before calculation. The development sample has been repeatedly examined; 2023–24 is temporal validation of a fixed specification, not a sealed or independent out-of-sample test.

## Result: the forecast is informative, but often wrong at the threshold

The fixed four-venue archive contains 75 scheduled games in 2021–22 and 71 in 2023–24. Forecasts matched 59 and 56 respectively; recorded wind was missing in 7 and 4 matched games. The remaining **52 training games and 52 validation games**, across **38 validation dates**, were scored. All inputs precede 2025; no scores, totals, current-season results or sealed outcomes were read. Historic airport forecast publication latency is assumed, not authenticated, and recorded game wind is an imperfect stadium proxy.

Training classified forecasts at 10 mph and assigned smoothed recorded-wind probabilities of 25.0% for low forecasts and 63.9% for high forecasts. A smoothed overall 50.0% recorded-windy rate served as the comparator. These probabilities were fixed before validation; they are probabilities of the recorded wind threshold, **not probabilities of an under**.

| 2023–24 recorded wind | Forecast <10 mph | Forecast ≥10 mph |
|---|---:|---:|
| <10 mph | 17 | 17 |
| ≥10 mph | 0 | 18 |

Thus **17 of 35** high-forecast games had recorded wind below 10 mph, and **0 of 17** low-forecast games recorded 10 mph or higher. Small-sample frequencies are not future error guarantees. Selection from only four venues and missing weather records may bias both rates.

| Validation score, lower is better | Constant baseline | Forecast groups | Gain, baseline minus groups [95% date-cluster CI] | Local BY q |
|---|---:|---:|---:|---:|
| Brier | 0.2500 | 0.1990 | +0.0510 [+0.0130, +0.0878] | 0.0147 |
| Log loss | 0.6931 | 0.5821 | +0.1110 [+0.0318, +0.1879] | 0.0147 |

The family has **two** preregistered two-sided score comparisons, 10,000 seeded date-cluster draws; BH q=0.0098 for each. The reported bootstrap sign p-values are approximate descriptive measures, not randomization tests; the fixed-model intervals omit uncertainty from training, and dates alone do not address repeated teams, seasons or venue dependence. The adaptive lane-wide multiplicity is unknown, so these local q-values do not certify a finding. [Results](results.json), [study](study.py) and [independent arithmetic check](verification.json) preserve the calculations. The check does not authenticate forecast issuance, underlying weather readings or independently repeat the bootstrap.

## Economic and 750x readiness

There were **zero newly graded, independently custodied priced paper legs**. NFL total model-vs-Kalshi log loss, Brier, calibration, fee-adjusted ask ROI and +1¢ ROI remain unknown; no contract or displayed book was captured. There were **zero round-built 750x+ paper tickets and zero round-built hits**, with whole-day counts unknown. No joint model probability, maker fill or fill haircut is available. The gross break-even chances are 0.133333% at 750x and 0.100000% at 1000x before fees; positive EV has not been demonstrated. See [scoreboard entry](SCOREBOARD_ENTRY.md).

## Next drill

Freeze a genuinely new outdoor NFL game and a collection window inside the forecast provider's horizon, then capture a forecast and exact-side native book with size at least three hours before kickoff. Audit the venue roof and preserve issuance/receipt times. Do not count repeat observations of the same game as independent. To evaluate the economic claim, the preregistered prospective cohort needs at least 40 eligible settled games, both sides and the required multiplicity correction, with a positive 90% lower bound at ask plus fees and after +1¢ stress. Today's weather classification does not satisfy that gate.

The requested five new Firecrawl-sourced and mechanically tested trends were not completed. The available Firecrawl credit-accounting workflow writes outside the round-only boundary, so no unaccounted call was made. Historical public splits, verified sharper closes, field-level wind and authenticated historical forecast publication remain missing. No [LIT→OURS] claim was confirmed. The five coaching blind spots and new original open claim are in [COACH_PROMPTS.md](COACH_PROMPTS.md); shared playbook and feature universe are outside this round's permitted write scope. The global SCOREBOARD has a short appended entry, left uncommitted because it already contains other lanes' staged and unstaged changes; the complete committed entry is local to this round.

The requested full archive was read programmatically (657 main-loop reports, approximately 3.6 MB), not manually reviewed in full; a complete novelty audit and global test count cannot be claimed.
