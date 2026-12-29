# Head coach: the clock drill exposed a flaw; it did not win a game

Round 134 measured how deliberately flooring recorded seconds changes top-five minute share. That is useful data-quality evidence, but the roster and schedule remain unauthenticated and no forecast or executable price was tested. Stop dressing precision work as a betting edge. This round tested three pregame schedule mechanisms on multi-season NBA game winners; next drill must verify schedule and pricing custody and test a genuinely new factor with enough cases.

**Verdict: NOT_GO for all three fixed historical forecast changes; NEEDS_FORWARD_DATA for native-price economics.** Confidence is moderate that these fixed challengers worsened the stated exposed replay, low that this establishes any general causal fatigue effect, and unknown for trading profit. The [preregistration](PREREG.md) was committed as `966585868` before feature construction and results. No model or ticket rule was promoted. No 2026–27 outcome or named sealed holdout was accessed.

## The drill

On 2022–24 training, a baseline NBA home-win model used each team's recent mean margin, previous-to-current arena distance and time-zone shift, next-day indicator, and length of the preceding road streak. Each challenger separately added home and away terms for (1) next-day eastward shift, (2) next-day westward shift, or (3) next-day road-streak length. No current-game or final-score feature enters the predictors. A complemented winner probability has the same proper score, so the paired loss comparison is two-sided; it does not test actual prices on either contract side. Past venue offsets and road streaks approximate a schedule, not the actual journey, sleep, availability or coaching; the feed's missing games, venue assignment, clock format and revision/publication times are not independently authenticated. Road streak only reflects prior **valid observed** games, resetting each season. Travel on the current date is a venue-to-venue proxy. These are related to previously searched travel and rotation families.

The sources contained 4,913 games; 623 lacked the required ten-game history and 68 failed the previous-game 1–7 day guard. The fixed analysis retained 2,112 training games and 2,110 validation games: 1,052 in 2024–25 and 1,058 in 2025–26. The seasons have been repeatedly exposed, so these are chronological developmental replays, not independent confirmation. The November 2025 slice contains 144 games and is descriptive.

| Added interaction | Active validation games (2024–25 / 2025–26) | Pooled baseline → challenger log loss | Gain [95% game-cluster CI] | Local BY q |
|---|---:|---:|---:|---:|
| Eastward next-day | 27 / 38 | .624843 → .626349 | −.001507 [−.003611, +.000516] | 1.000 |
| Westward next-day | 45 / 43 | .624843 → .625301 | −.000458 [−.001164, +.000237] | 1.000 |
| Prior road streak × next-day | 177 / 190 | .624843 → .627100 | −.002257 [−.004227, −.000392] | .564 |

Positive gain would mean the challenger improved. Seasonal gains were respectively −.001317 / −.001696, −.000640 / −.000277, and −.002488 / −.002028. The road-streak game and date intervals exclude zero in the worsening direction, but its multiplicity-corrected two-sided q is .564, so do not promote that nominal finding as established. Pooled baseline Brier was .217782; challenger Brier was .218358, .217977, and .218784, respectively. Pooled home-win rate / baseline forecast was 54.74% / 55.89%; challenger means were 55.85%, 55.90%, and 55.90%. These calibration means are not a full calibration curve. November gains were −.003706, −.001669 and −.002774; only 4, 7 and 28 November games had the respective interactions active.

Three predictive tests ran. BH and BY adjusted nine preregistered slots, including six unavailable economic tests assigned p=1; local q does not account for prior adaptive searches. Game and date clustering handle the paired outcomes but not recurring-team dependence, data corrections or model-fit uncertainty. Sparse directional travel counts limit power. See [results](results.json) for both cluster intervals, p-values, season scores and coefficients. The [independent calculation check](verification.json) refits the baseline using a separate optimizer path, reconstructs all three pooled scores from saved coefficients and confirms unique IDs and active counts; its maximum gain discrepancy is 1.51e−8. It does not independently authenticate the underlying games, feature extraction, travel, bootstrap intervals or quote provenance.

## Market and long-parlay readiness

| Sport / market | Independent feature-matched settled legs | Model vs native ask log loss, Brier and calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA game winner | 0 | Unknown | Unknown / unknown |
| NBA player props | 0 | Unknown | Unknown / unknown |
| Other sports / market types | Not assessed | Unknown | Unknown / unknown |

The earlier selected mixed-sport Nov 13–15 benchmark remains 473 legs, model/ask log loss approximately .375/.313 and observed/model/ask 89.6% / 79.8% / 90.6%; it is neither new nor evidence for these features. No eligible independently frozen feature-matched prequote forecast, sized ask and final settlement chain was established here. Accordingly, no fee or +1¢ return can be computed. New independently graded 75–<85% and 85–<95% model legs: **0 / 0**.

This round constructed **0** paper 750x+ tickets, obtained **0** authenticated maker prices, and recorded **0** newly settled paper hits; whole-day counts are unknown. The gross break-even chance is **0.133333% at 750x** and **0.100000% at 1000x**, before fees. The calibrated joint chance, actual maker payout and fill haircut are unknown, so the joint-to-break-even gap and EV are also unknown. No executable 99%-versus-50% opportunity was demonstrated.

## Next drill

Obtain independently verified game venue and start-time records, actual itinerary or travel-time proxies, and injury availability with timestamps; test an independently frozen directional-travel or time-of-day interaction with sufficient qualifying cases, on a different historical period and then a separately preregistered prospective, sized native-ask cohort. Consider exact-side player props as well as game lines, with game clustering, both trade directions and fees. Do not tune the three failed interactions on these exposed seasons.

Original open claim: **same-city consecutive away games may have a different recovery profile from equally long road streaks involving a venue change**. A chronologically independent, schedule-verified and preregistered comparison whose effect is near zero or reverses across held-out seasons would challenge the stated direction; the claim has not been tested here and is not a market edge.
