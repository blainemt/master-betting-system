# Head coach: the availability signal was not a market edge

Round 135 kept the full preselected receiver cohort and tested injury flags, but its gain missed the fixed multiple-testing gate and the injury reports were not verified as available when quotes were made. That was useful diagnosis, not a betting model. This round tested the previously proposed receiver–quarterback designation interaction. It failed the preregistered developmental gate and the joint designation was too rare to support a useful test. Next drill: capture versioned prequote player status and roster/contract identity on future games, then build a separately preregistered forward comparison with actual sized native asks and final compatible settlements. Do not repeatedly tune this exposed cohort.

**Verdict: NOT_GO for the developmental test; NEEDS_FORWARD_DATA for priced economics.** Confidence is high that the specified gate failed; confidence about the direction of a real interaction is low. No model change was promoted. [Preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `2cd5ed814` before the replay.

## Joint injury designations

The baseline predicts a previously selected receiver's synthetic 40+ yard achievement using ten prior-game features plus separate QB and receiver injury flags. The challenger adds their product. Positive gain means lower challenger log loss. Questionable, Doubtful and Out are flagged; absent or blank reports are coded zero but do not establish health. Historical publication and revision times are unauthenticated. The target treats a missing receiver stat row as zero and does not establish actual participation, a venue loss or a void. Discovery 2023 and validation 2024–25 were already exposed; they are chronological development replays, not independent prospective OOS evidence.

| Period | Team-games / physical games | Both flagged / games | Baseline / challenger log loss | Gain, 95% game-cluster CI |
|---|---:|---:|---:|---:|
| 2023 discovery | 348 / 211 | 7 / 7 | .630338 / .632544 | −.002206 [−.009170, +.004677] |
| 2024 validation | 350 / 214 | 3 / 3 | .635388 / .635297 | +.000091 [−.002014, +.002176] |
| 2025 validation | 345 / 212 | 3 / 3 | .649327 / .649559 | −.000232 [−.002568, +.002346] |
| Pooled 2024–25 validation | 695 / 426 | 6 / 6 | .642307 / .642376 | −.000069 [−.001683, +.001603] |

The prereg required at least 10 jointly flagged team-games in each year and 50 in pooled validation: all four counts failed. Pooled validation baseline/challenger Brier was .225459/.225573, observed hit rate 60.43%, and mean forecasts 62.88%/62.88%. The game-clustered centered two-sided p=.934607; BH q=1 and BY q=1 across three planned endpoints: one predictive test run, two unavailable priced-side tests assigned p=1. This local correction does not account for the wider adaptive search. The CI conditions on fitted forecasts and excludes model-fitting, repeated players/teams, time dependence and source-vintage uncertainty. Scarcity and uncertain status timing preclude interpreting this as evidence of no real interaction.

The 2021–25 construction retained 1,720 of 2,238 post-warmup team-games; 223 lacked valid prior identity or volume and 295 lacked an eligible QB or receiver. Each evaluated year trained on strictly earlier seasons, with 677, 1,025 and 1,375 training rows respectively. [Study](study.py), [builder](build_study.py), [compressed scores](scored.csv.gz) and [results](results.json) preserve the calculations and hashes. An [independent arithmetic verification](verification.json) matched all 1,043 2023–25 rows to round 135, checked the interaction product, matched baseline predictions exactly and recomputed pooled losses. It did not independently rebuild the upstream injury join, refit the challenger, check the bootstrap, authenticate source vintage or verify settlement.

## Capture and parlay readiness

A new [metadata-only audit](COVERAGE_WARNING.md) found pregame-named files in both overlapping P4/P5 streams for all 13 games in the archived Nov 26/29 schedule. Thanksgiving had 4, 6 and 7 empty 30-minute bins out of 12; Sunday had 3–4. Filename and mtime evidence cannot prove quote quality, depth, execution or continuous capture; the original full-window and finality gates and earliest Dec 22, 08:00 PT embargo remain unchanged. No protected selections, quote bodies or results were opened.

No independently priced NFL receiver model legs were graded: paired model/market log loss, calibration, ROI at ask and +1¢ stress are unknown. New independent 75–<85% / 85–<95% legs: 0 / 0. Round-built 750x+ paper tickets / authenticated maker prices / proven positive-EV tickets / settled / hits: 0 / 0 / 0 / 0 / 0. Day-wide counts, actual payout, fill haircut and calibrated joint probability are unknown. Gross breakeven is .133333% at 750x and .100000% at 1000x, before costs; the gap to a validated joint chance is unknown. [Scoreboard entry](SCOREBOARD_ENTRY.md). No bets, orders, RFQs or venue tickets were placed.

**[OURS, OPEN; novelty unverified]** The predictive contribution of a verified QB designation to a receiver floor may depend on whether the receiver's available practice participation changed in the same reporting window. Falsifier: after preregistration, a timestamp-custodied interaction fails to improve both proper scores on sufficient independent future games, or either YES/NO price test fails its prespecified game-clustered family correction, fees and +1¢ stress. This round did not test practice participation and establishes no edge.
