# R1479 — NBA price-free winner model, 2006–07

## Head-coach review
R1478's altitude feature did not beat the incumbent or Elo and lost against an unauthenticated historical price series. Its sample is closed. Earlier work repeatedly re-used exposed cohorts, often without authenticated injuries or executable asks. The drill this round was a fixed-model replication on a disjoint earlier season; it did not establish improvement over Elo and supplies no market comparison. Do not promote it. The five hypotheses and choice are recorded in the [preregistration](PREREG.md).

## Registered historical result
The R1476 model's team ratings, opponent-adjusted form, rest, back-to-backs and scheduled-city travel proxies were evaluated on 1,230 nonneutral 2006–07 games. Models and features use only strictly earlier game dates, and each date's state is updated after its forecasts. The sample is retrospectively exposed development, not an untouched prospective test. Lower scores are better.

| Comparison | Model | Elo | Model minus Elo | Simultaneous 95% game-bootstrap interval | Holm p |
|---|---:|---:|---:|---:|---:|
| Log loss | 0.63295 | 0.63075 | +0.00220 | [−0.00750, +0.01189] | 1.000 |
| Brier | 0.22107 | 0.22015 | +0.00092 | [−0.00320, +0.00518] | 1.000 |

The model was numerically worse, with intervals consistent with either direction. Both market comparisons were unavailable and entered the four-test Holm family as p=1. Intervals are Bonferroni simultaneous percentile intervals from 10,000 paired game resamples; they are not Holm-inverted intervals. Game resampling does not address dependence via teams, dates, or overlapping model training; the family correction does not capture broader adaptive research.

Descriptive calibration on both team sides: forecasts in 70–80% averaged **74.64%**, with **192/271 (70.85%)** hits; those in 80–90% averaged **84.26%**, with **98/126 (77.78%)** hits. These buckets are descriptive, not separate inference tests.

## Provenance and limits
The fixed [2005–08 game archive and feature code](../round_1476/) were used; only game rows through April 18, 2007 were passed into feature construction. The score is based on strictly earlier-date fits after at least 500 training games. The as-of injury inputs required for the full requested model are unavailable; no injury was inferred from box scores. Travel uses scheduled-city approximations, not authenticated itineraries.

`data/odds_hist.db` has NBA player props but no established NBA game moneyline closes. The preregistered [supplementary historical odds archive](https://github.com/davidbrodkey/nba_betting/tree/main/xlsx_betting_data) starts with 2007–08; it has no 2006–07 workbook, so zero games have a matched market reference. There is no verified closing line, Kalshi ask, fee, depth or fill. Paper ROI, actual-fill joint probability and 750x/1000x ticket EV are unavailable. New independent forward legs / 750x+ paper tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No bets, orders, RFQs or promotion.

The first look was registered and committed before scoring. It is now 1/3 looks; future looks on this exposed sample require registration and combined Holm adjustment, and it closes after three. The NHL and college cohorts have not met their initial look gates; Dec 3 forward looks remain sealed until noon PT. No new prospective cohort was opened. [Scorer](score.py), [results](results.json), and the manager look ledger record the procedure. R1476's synthetic same-date feature isolation and odds-normalization tests passed (2 tests). Free disk was approximately 9.8 GiB during the round; this round's outputs are small and no bulky derived artifact belonging to it was eligible for useful compression. No raw or other parties' files were deleted or compressed.
