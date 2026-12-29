# Head coach: stop mistaking a plausible story for a model gain

Round 132's target-share × team-volume story failed its development gate, and its selected-player cohort still conditions on information known only after the game. Its solid coaching question was whether a role persists; its weak point was that neither forecasts nor quotes were ready for a real market comparison. This round tests whether unstable prior receiver target share adds prediction beyond its mean and trend. Next round should drill a genuinely pregame availability-aware roster and settlement mapping or a separately eligible native-ask study; do not tune another dispersion cutoff on these exposed years.

**Verdict: NOT_GO for this fixed historical feature; NEEDS_FORWARD_DATA for priced sides.** Nothing is promoted. [Preregistration](PREREG.md), [coaching](COACH_PROMPTS.md), and [blind spots](FEATURE_UNIVERSE.md) were locally committed as `45ec68f52` before the test.

## Conditional historical receiver-floor test

Within each team-game the selected QB is the previous three games' passing-attempt leader, and the selected WR/TE is the target leader; both must appear in all three prior player frames and the current frame. The proposed feature is the population standard deviation of the receiver's share of team targets across the three prior games. Both models include prior levels, latest share change and team pass-attempt change. Training expands chronologically; 2023 is discovery and 2024–25 are validation replays. Those seasons have been repeatedly examined, so they are developmental and not independent prospective confirmation. The 40-yard label is synthetic, with no established venue settlement match.

| Period | Team-games / physical games | Baseline LL | With dispersion LL | Baseline minus dispersion LL, 95% game-cluster CI |
|---|---:|---:|---:|---:|
| 2023 discovery | 304 / 196 | .605831 | .603737 | +.002094 [−.007224, +.011592] |
| 2024 validation | 299 / 202 | .611691 | .616720 | −.005029 [−.014810, +.004699] |
| 2025 validation | 297 / 202 | .638598 | .641416 | −.002817 [−.009343, +.003354] |
| Pooled validation | 596 / 404 | .625100 | .629026 | −.003927 [−.009693, +.001922] |

Validation effects went in the opposite direction from discovery and both were negative; the pooled interval spans zero. The centered two-sided game-bootstrap p=.18578, BH q=.55734, BY q=1 for three prespecified family slots: one predictive comparison run and two unavailable economic endpoints set to p=1. This local correction excludes previous adaptive research. Baseline versus challenger pooled Brier is .217553 versus .219390; hit rate is 65.77% versus mean forecasts 67.14% and 67.22%. These compare historical models, not model versus market. Training counts for scoring 2022, 2023, 2024 and 2025 were 294, 575, 879 and 1,178 team-games respectively, with strictly earlier seasons only.

The five-season frame retained 1,475 of 2,238 scheduled team-games after warmup; 223 were excluded for invalid prior identity/volume, 295 for no eligible QB or receiver, and 245 for missing/duplicate current participants. The final eligibility condition uses postgame information and can systematically omit inactive, zero-target or feed-omitted players. Source revision timing is unverified. The clustered intervals hold fitted forecasts and the selected cohort fixed; they omit model-fitting, repeated-player/team, date and selection uncertainty.

[Study](study.py), [compressed forecasts](scored.csv.gz) and [numerical results](results.json) provide the calculation. A separately reconstructed prior-share arithmetic check matched all 900 retained 2023–25 labels and original baseline features against round 128, and recomputed the new dispersion to numerical precision; see [verification](verification.json) and [code](verify.py). It does not independently reconstruct exclusions, refit the models, establish source vintage or verify venue settlement.

## P4/P5 forward preservation and capture

The [metadata-only recheck](COVERAGE_WARNING.md) found pregame-named files in both overlapping streams for all 13 archived Nov 26/29 games, but Thanksgiving had 4/6/7 and Sunday 3–4 empty half-hour filename bins. No file mtime was after kickoff. The schedule may be incomplete, bins are phase-sensitive and filenames cannot prove quote validity, depth, execution or completeness. P4 is registered in [R101](../../../round_101/PREREG.md), P5 in [R127](../../../round_127/PREREG.md); both retain their original full-window and finality gates, with no reading of selections or outcomes before at least Dec 22, 08:00 PT.

## Market and parlay readiness

NFL receiver props: independently matched model versus native-ask log loss, calibration, fee-adjusted ROI and +1¢ stress are unknown; no independent prequote forecast with sized ask and compatible final settlement was scored. New independent 75–<85% / 85–<95% graded legs: 0 / 0. This round built 0 ≥750x paper tickets, observed 0 authenticated maker prices and settled 0 with 0 hits. Day-wide counts, correlation-aware calibrated joint probability, actual fill haircut and EV gap are unknown. Gross pre-fee break-even is 0.133333% at 750x and 0.100000% at 1000x. No bets, orders, RFQs or venue tickets were placed.

The prior exposed Nov 13–15 mixed-sport selection had n=473, model/ask log loss .375/.313 and observed/model/ask 89.6%/79.8%/90.6%; it is historical context, not new evidence for this NFL feature.

**[OURS, OPEN; novelty unverified]** A receiver's unstable share may carry less information than a stable share when an offense changes quarterback or personnel. Falsifier: an availability-aware model that includes this pregame interaction does not improve game-clustered log loss and Brier on independent future games and fails a separately registered, fee- and +1¢-stressed exact-side native-ask test. This round did not test the interaction.
