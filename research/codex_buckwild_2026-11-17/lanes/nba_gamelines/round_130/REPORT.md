# Head coach review: round 129 measured scoring, not pace, and never faced a price

Round 129's scoring-shock feature failed and its synthetic tests did not show an executable edge. This round tested an opponent-adjusted possession shock with the same penalty in both models. It also failed: the two validation seasons disagree on direction at both thresholds. **Verdict: NOT_GO for this fixed historical feature; NEEDS_FORWARD_DATA for market economics.** Confidence is high in the checked arithmetic, moderate in the replay conditional on incomplete historical sources, and unknown for any real edge against Kalshi.

## P17: recent opponent-adjusted possession shock

The [preregistration](PREREG.md) was committed as `5a86c97b2` before scoring. Estimated game possessions average both teams' `FGA + .44 × FTA − offensive rebounds + turnovers`, including overtime. For each past team game, the feature subtracts that opponent's preceding average pace; it then compares each team's latest three adjusted games with its last ten. Only prior-day histories are used; a gap in either the team's history or the opponent adjustment propagates to exclusion. This is an estimate, not observed possession-by-possession pace; late free throws and overtime can distort it.

Discovery contained **435 games** from 2022–24. The previously researched development seasons contributed **551** and **892** games, respectively, or **1,443 games across 240 dates**. The 2026–27 season remains sealed and unopened. This is development evidence, not an independent prospective test.

| Synthetic game total | Baseline / challenger log loss | Gain, baseline minus challenger [95% game CI]; [95% date CI] | 2024–25 / 2025–26 gain | BH / BY q |
|---|---:|---:|---:|---:|
| Over 210.5 | .454483 / .454934 | −.000451 [−.002765, +.001853]; [−.003005, +.001988] | +.000265 / −.000893 | 1 / 1 |
| Over 240.5 | .574694 / .574950 | −.000256 [−.001550, +.001037]; [−.001592, +.001088] | −.001115 / +.000275 | 1 / 1 |

The complementary UNDER has the same binary proper scores, but would require its own native ask. Both comparisons fail the fixed seasonal-consistency, CI and BY gates. At 210.5, observed / baseline / challenger was 83.021% / 86.021% / 85.924%; Brier .139039 / .139073. At 240.5 it was 28.274% / 29.770% / 29.805%; Brier .194244 / .194306. The two thresholds are synthetic and are not evidence that any particular market was offered. Two predictive comparisons ran; four planned native-priced sides had no eligible data and entered the six-slot BH/BY family as p=1. The correction excludes the extensive adaptive prior research. Bootstrap intervals condition on fitted models and do not capture source, selection or global-search uncertainty.

**Coverage matters.** Valid union-game counts met the preregistered spine gate, but eleven and fifteen full-score mismatches in the discovery seasons propagate through team and opponent windows. History/adjustment exclusions reached 787 and 903 otherwise valid discovery games, leaving 277 and 158 eligible. Validation excluded 517 and 183 on that condition. The selection is substantial and possibly nonrandom; the null is not proof that opponent-adjusted pace is useless. [Verification](verification.json) independently reconstructed 200 sampled team-side histories, the residualized design, predictions and fitted gradients from the same feeds; this checks implementation, not source independence or when revisions became available.

## Source trail and forward watch

Round 50's [fetch script](../../nba_sims/round_50/fetch.py) downloaded a season parquet from a Hugging Face `resolve/main` URL and saved the bytes, size and SHA-256 in [sources.json](../../nba_sims/round_50/sources.json). It did not record a pinned upstream commit, original collection chronology or a per-game ingestion log. The seven period-only 2024–25 games therefore cannot be traced to a specific upstream omission mechanism from that script. The previously obtained official pages corroborate identities, not original release times or score-revision history. Resolving that requires independently dated snapshots or the upstream collection history.

Round 125's [watch component](../round_125/README_WATCH.md) remains incomplete: it reconciles supplied offline inputs but cannot discover every game-line rung, generate or custody full-universe model forecasts, authenticate sized quotes, or independently verify settlement. The Nov 25 freeze cannot be backdated. No independently custodied, feature-matched, sized native-ask and settled nonsealed cohort was available here, so the required two-sided economic test could not be completed; that is a real gap, not a market pass. No order, bet, RFQ or venue ticket was placed, and no model was promoted.

## Market scoreboard and parlay readiness

| Sport / market | Model vs native mid / ask log loss, Brier and calibration | Paper ROI at ask + fee / +1¢ |
|---|---|---|
| NBA full-game total YES / NO | Unknown; 0 independently custodied, priced and settled feature-matched forecasts | Unknown / unknown; n=0 |
| NBA moneyline, spread, team total and other sports | Not newly tested | Not newly tested |

New independently graded model 75–<85% / 85–<95% legs: **0 / 0**; hit rate and fee-adjusted ROI CI unknown. Round-built ≥750x paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, calibrated joint chances, payout-implied chance at an actual fill, and maker haircut remain unknown. The fee proxy is `.07 × ask × (1 − ask)`; actual venue rounding and execution remain unverified. Gross break-even at 750x / 1000x is **.133333% / .100000%** before fees; the model-to-break-even gap is unknown. The selected, exposed mixed-sport Nov 13–15 reference has n=473, model / ask log loss .375 / .313, and observed / model / ask 89.6% / 79.8% / 90.6%; it is not an independent NBA result.

## Next drill

Do not rerun this fixed feature on the same exposed years. First trace dated source versions and score corrections and quantify whether repaired historic games restore the selection funnel. Then preregister a distinct feature and genuinely forward, nonsealed pre-quote native-price test with paired exact-side asks and settlement. Complete autonomous all-rung inventory, independent forecast custody and settlement mapping before calling the paper watch operational. The new falsifiable hypothesis in [CLAIM_ENTRY.md](CLAIM_ENTRY.md) provides a targeted source-coverage test; its test remains unrun.
