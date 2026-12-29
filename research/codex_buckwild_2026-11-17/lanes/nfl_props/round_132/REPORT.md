# Head coach: stop measuring absence in circles; test a football interaction

Round 131 tested another historical feed-presence signal but did not establish whether an eligible player was active, whether a contract settled, or whether a price was beatable. Its small selected cohort and postgame inclusion rule cannot support a football model. This round drills a different question: does the interaction of recent receiver target-share change and team passing-volume change improve a receiving-yard floor forecast beyond the two changes separately? Next, pursue timestamped availability and settlement-compatible native asks for a fresh prospective cohort; do not tune this interaction on the same exposed seasons.

**Verdict: NOT_GO for the prespecified development gate; NEEDS_FORWARD_DATA for both priced sides.** Confidence is high that the stated gate failed; confidence is low about the sign and size of a real-world effect. Nothing is promoted. [Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `86188edb1` before this test.

## Historical conditional receiver-floor test

Each team-game selects the prior-three-game passing-attempt-leading QB and target-leading WR/TE, both present in all prior frames. The fixed interaction is the selected receiver's latest-game target-share change versus the mean of the previous two games, multiplied by the latest change in team attempts divided by 40. Both components and prior-level features are in each model. Expanding training uses earlier seasons only; 2023 is discovery, 2024–25 are later replays. All years were previously examined and are development, not independent prospective proof. The receiver 40-yard floor is a synthetic label, not a verified venue contract.

| Period | Team-games / physical games | Baseline LL | Interaction LL | Baseline minus interaction LL, 95% game-cluster CI |
|---|---:|---:|---:|---:|
| 2023 discovery | 304 / 196 | .605831 | .607375 | −.001544 [−.007347, +.004315] |
| 2024 validation | 299 / 202 | .611691 | .610769 | +.000922 [−.001420, +.003240] |
| 2025 validation | 297 / 202 | .638598 | .636882 | +.001716 [−.001766, +.005298] |
| Pooled validation | **596 / 404** | **.625100** | **.623782** | **+.001318 [−.000788, +.003413]** |

Discovery has the opposite sign from each validation year, and the pooled interval includes zero. Two-sided centered game-bootstrap p=.22248; local BH q=.66743 and BY q=1 across three planned slots: one predictive comparison actually run and two unrun future priced-side endpoints assigned p=1. The BY and direction gates both fail. This correction does not account for prior adaptive research. Baseline/challenger pooled Brier is .217553/.217093; observed receiver floor rate is 65.77%, against 67.14% / 67.16% mean forecasts. These are model-to-model results, not evidence against the market. Training team-games for 2022/23/24/25 were 294/575/879/1,178, all from earlier years.

The five-season frame retained 1,475 team-games of 2,238 scheduled after warmup. Upstream excluded 223 for invalid prior identity/volume, 295 for no eligible QB or receiver, and 245 for missing/duplicate current participants. Requiring a current team frame and both current player rows uses postgame information: inactive, zero-target or feed-omitted players can be systematically excluded. Source vintage and revision timing are unverified. Bootstrap resamples physical games with both teams together, treating fitted forecasts and cohort as fixed; it does not account for repeated players, teams, slates, fitting or source-selection uncertainty.

[Study](study.py), [compressed predictions](scored.csv.gz), [numerical results](results.json), and [independent retained-feature verification](verification.json) are available. The verification matched all 900 2023–25 selected team-games and labels to round 128 and independently recomputed both new features and interaction to numerical precision, plus pooled loss. It did not independently reconstruct exclusions, refit models, validate historical timestamp provenance or verify venue settlement. [Source manifest](read_manifest.json) records 667 prior top-level reports and seven requested source files read.

## P4/P5 capture and sealed evidence

The [metadata-only audit](coverage_all.json) and [warning](COVERAGE_WARNING.md) found pregame-named files for all 13 games in the archived Nov 26/29 schedule, zero file mtimes at or after kickoff, and 4/6/7 empty half-hour filename bins for the Thanksgiving games versus 3–4 for Sunday. The schedule may be incomplete or revised; bins are phase-sensitive, and filenames and mtimes do not prove eligible prices, size, provenance, fills or continuous recording. The overlapping P4/P5 streams are not independent. Preserve their original protocols and at least the Dec 22, 08:00 PT embargo; their payloads, selections and outcomes were not opened.

## Market and parlay readiness

NFL receiver-prop model versus ask log loss, calibration, fee-adjusted paper ROI and +1¢ stress are **unknown**: no independently custodied forecast was matched to a correctly timed, sized native ask and compatible venue settlement. Newly graded independent 75–<85% / 85–<95% legs: **0 / 0**. This round constructed **0** ≥750x paper tickets, acquired **0** authenticated maker prices, settled **0** and recorded **0** hits. Day-wide counts, calibrated joint chance, payout and fill haircut are unknown. Before costs, break-even hit rates are **0.133333% at 750x** and **0.100000% at 1000x**; the gap versus a calibrated joint estimate is unknown.

Prior exposed mixed-sport selected-leg context, not a new result: Nov 13–15 n=473, model/ask log loss .375/.313 and observed/model/ask 89.6%/79.8%/90.6%. No bet, order, RFQ or Kalshi/Dabble ticket was placed.

**[OURS, OPEN; novelty unverified]** A receiver's rising share of a shrinking team passing pool can conceal a loss of absolute opportunity, so a model should test the interaction over and above both trends. Falsifier: on independently custodied future games, an availability-aware, settlement-compatible model with that interaction fails to improve game-clustered log loss and Brier versus the two-main-effect model and fails both native-ask priced-side economic gates after fees, +1¢ stress and family-wide multiplicity control. This exposed replay is a failed development gate, not independent confirmation or refutation.
