# Head coach — flags are not a timed market edge

Round 131's shot-volume interaction failed and still did not prove a goalie announcement or executable price. Its restraint was right, but another proxy could easily produce a false sense of progress. This round rotated to NFL, tested opposing trench report burdens beyond their separate main effects, and checked the actual stored Firecrawl receipt times. Neither fixed adjustment cleared the gate; the news clock still cannot substantiate pregame collector possession. Next drill: prospectively record the expected lineup and first receipt of official inactives, commit the post-news forecast before a sized native ask, then verify settlement. Do not tune these coefficients on the exposed seasons.

**Verdict: NOT_GO** for both fixed predictive adjustments; **NEEDS_FORWARD_DATA** for actual news and priced economics. Confidence is high that the prescribed development gate failed, low on the general football mechanism, and unknown on executable value. The [coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `b2a3c6a9b` before extraction and scoring. No model, feature, bet or ticket rule was promoted. Historical seasons have been repeatedly examined; they are not independent OOS confirmation.

## NFL home winner: opposing trench report interaction

Each team's reported offensive-line and defensive-line flagged counts are capped at two. The baseline includes both home-away burden differences and prior-three-game margins; the fixed challengers add or subtract 0.15 times (away OL flags × home DL flags − home OL flags × away DL flags) to its logit. All score the same games, including zero interaction. Weekly report flags do not prove that a starter was inactive, information was surprising, or the market had not already reacted. Source vintage and archived home-win settlement are unauthenticated; roster practice, team strength, scheme, weather and schedule may confound the association.

| Split | Games / dates | Nonzero x | Home wins | Mean forecast base / plus / minus | LL base / plus / minus | Brier base / plus / minus |
|---|---:|---:|---:|---|---|---|
| 2021–22 discovery | 427 / 88 | 213 | 54.80% | 52.97 / 53.26 / 52.63% | .667395 / .670341 / .674445 | .236290 / .237737 / .239688 |
| 2023 replay | 219 / 45 | 91 | 57.53% | 53.46 / 53.50 / 53.32% | .676777 / .677891 / .683958 | .241601 / .241538 / .245143 |
| 2024 replay | 210 / 48 | 96 | 53.81% | 52.53 / 52.60 / 52.41% | .631520 / .641175 / .631393 | .220614 / .224858 / .220440 |

Aggregate forecast minus observed in percentage points, base / plus / minus: discovery −1.83 / −1.54 / −2.17; 2023 −4.07 / −4.04 / −4.21; 2024 −1.28 / −1.20 / −1.40. These are aggregate differences, not bucket calibration.

| Replay / challenger | Baseline minus challenger LL | 95% game-cluster CI | 95% date-cluster CI | two-sided p / BH q / BY q |
|---|---:|---|---|---|
| 2023 plus | −.001113 | [−.013380, +.011690] | [−.010248, +.009019] | .8612 / 1 / 1 |
| 2023 minus | −.007180 | [−.020816, +.005117] | [−.018292, +.002595] | .2777 / .9658 / 1 |
| 2024 plus | −.009655 | [−.023602, +.004020] | [−.027162, +.010212] | .3219 / .9658 / 1 |
| 2024 minus | +.000127 | [−.013192, +.014151] | [−.020217, +.017797] | .9894 / 1 / 1 |

Positive LL differences favor the challenger. All 4/4 predictive comparisons and 0/2 economic comparisons were estimable. BH/BY use all six planned slots, assigning unavailable economic tests p=1; they do not correct the wider adaptive search. Repeated teams create dependence even after game/date resampling. From 1,087 regular-season rows, three were invalid or tied, leaving 1,084 valid games. Of those, 193 lacked prior history, 28 failed report-date checks, three had missing reports, two unknown selected statuses and two duplicate player IDs, leaving 856 scored games. Filtered data were limited to 2021–24 before feature construction.

[Study](study.py), [scored rows](scored.csv), [results](results.json), and [verification](verification.json) preserve the computation. An independent calculation reproduced the metrics (maximum absolute difference 8.85e−17) and reconstructed 32 sampled games from source rows. It did not independently audit every exclusion, bootstrap, historical source vintage, first receipt, native prices or settlement.

## NFL news receipt

The bounded Firecrawl audit found zero schedule-matched injury-status mentions in Oct 21–Nov 15 discovery. Nov 16–23 validation had 26 mentions, six documents and one game; 23 mentions were pregame-flagged and three were not. All 23 had source metadata at least 90 minutes before tip, but their stored scrape times were after tip; at 90, 30 and 5 minutes, source-time eligible / receipt-bound eligible was 23 / 0. For those 23, stored scrape minus source time ranged from 2,085.25 to 2,313.30 minutes, median 2,280.45. These are mention rows, not independent events. The stored scrape may be a later refresh: this is a missing proof of earlier possession, not proof the information was never available earlier. No first official inactive receipt, valid independent forecast or executable ask was established. [Audit code](news_audit.py) and [counts](news_audit.json) exclude the sealed forward window. No Firecrawl credits were spent.

## Market scoreboard and parlay readiness

| Sport / market | Independently forecast, sized, priced and settled legs | Model vs native ask LL / Brier / calibration | Paper ROI at ask / +1¢ after specified fee |
|---|---:|---|---|
| NFL home winner / this interaction | 0 | Unknown / unknown / unknown | Unknown / unknown |
| NFL inactive-news legs | 0 | Unknown / unknown / unknown | Unknown / unknown |
| NHL, CBB, CFB, NBA, MLB and other markets | Not newly assessed | Not newly assessed | Not newly assessed |

Independent new graded 75–<85% / 85–<95% legs: **0 / 0**. Round-built ≥750x paper constructs / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, actual fill haircut, calibrated joint chance and joint EV are unknown. Before fees, 750x and 1000x break even at **0.133333%** and **0.100000%**. No executable 99%-versus-50% gap was demonstrated. The previously exposed Nov 13–15 selected mixed-sport reference remains n=473, model/ask LL .375/.313, observed/model/ask 89.6%/79.8%/90.6%; it is not this NFL sample.

**New original claim [OURS, OPEN]:** Source-publication timestamps for a copied injury item can materially overstate an actionable news window when the only retained collection timestamp is a later refresh. Falsifier: a prospective immutable first-receipt log consistently precedes the stored refresh and confirms source-time eligibility; that would establish earlier possession for those specific items, not automatic tradeability. Test across both directions of timing discordance, with game/date clusters, chronological discovery/validation and a sealed post-freeze holdout, and native ask, size, fees, +1¢ stress and settlement for any economic claim. No general source or collector failure is inferred from one matched game.
