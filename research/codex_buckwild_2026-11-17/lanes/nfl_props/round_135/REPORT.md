# Head coach: the bias drill was useful, but it did not know who could play

Round 134 showed that selecting training rows by later appearance can distort receiver-floor forecasts, but its missing-row-as-zero label is not venue settlement. Round 80 had already examined injury reports on a different exposed cohort and failed its gate. This round brought those reports into round 134's full preselected cohort. The result is a promising directional drill, but it still misses the preset multiple-test gate and cannot demonstrate a market edge. Next drill: freeze independently timestamped player availability, exact contract settlement and probabilities before the quote, then test on future games; don't retune these exposed seasons.

**Verdict: NOT_GO on the preregistered developmental gate; NEEDS_FORWARD_DATA for market economics.** Confidence is high that the specified gate failed; confidence in a real, executable edge is low. Nothing is promoted. [Preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `04bb9b143` before the test.

## Availability proxy test

For each team-game select the previous three games' pass-attempt-leading QB and target-leading WR/TE. Both models use the same ten previous-game features and all preselected training rows. The challenger adds the receiver's and QB's Questionable/Doubtful/Out injury-report flags; missing and blank reports are coded zero but are not verified healthy. A missing receiver stats row is coded zero for the synthetic 40+ receiving-yard target. That is not evidence of participation or a Kalshi loss; actual settlement could be void or otherwise differ. The discovery 2023 and validation 2024–25 are repeatedly exposed seasons, not independent prospective OOS. Positive log-loss gain favors the challenger.

| Period | Team-games / physical games | Baseline / challenger log loss | Gain, 95% game-cluster CI |
|---|---:|---:|---:|
| 2023 discovery | 348 / 211 | .642510 / .630338 | +.012172 [−.009720, +.033544] |
| 2024 validation | 350 / 214 | .650288 / .635388 | +.014900 [−.003138, +.033538] |
| 2025 validation | 345 / 212 | .665896 / .649327 | +.016569 [−.001680, +.035351] |
| Pooled 2024–25 validation | 695 / 426 | .658036 / .642307 | +.015728 [+.002644, +.029057] |

Pooled validation Brier improved from .232075 to .225459; observed achievement was 60.43%, against baseline/challenger forecasts 62.81% / 62.88%. Game-clustered centered two-sided p=.019898, BH q=.059694 and BY q=.109439 for three planned slots: one predictive test run, two unavailable priced-side tests assigned p=1. BY exceeds the fixed .10 gate. These local corrections do not cover the wider adaptive search. Both yearly validation intervals include zero. The bootstrap conditions on fixed predictions and does not account for fit, repeated teams and players, date dependence, label uncertainty or source revisions.

The 2021–25 construction retained 1,720 of 2,238 scheduled team-games after the three-game warmup; 223 lacked valid prior identity or volume and 295 lacked an eligible QB or receiver. Among all retained team-games, 189 receiver flags and 118 QB flags were positive; among the 1,043 scored 2023–25 rows, 115 and 67 respectively were positive. Each validation year trained on strictly earlier seasons (1,025 and 1,375 training team-games). No status duplicates or unknown values caused exclusion. Previously audited report `date_modified` cannot establish original publication or quote-time availability, and the archived 2025 file lacks that field. A report is not a roster or route count; no matching report does not prove availability.

[Study](study.py), [builder](build_study.py), [scores](scored.csv.gz) and [results](results.json) record the calculation. A separate [verification](verification.json) matched all 1,043 scored rows and the baseline features and forecasts to round 134, checked binary flags and reproduced pooled loss and Brier. It did not independently rebuild the player or injury join, refit models, establish source vintage or verify settlement.

## Coverage and parlay readiness

A [metadata-only recheck](COVERAGE_WARNING.md) found pregame-named files in both overlapping P4/P5 streams for all 13 archived Nov 26/29 games, with 4/6/7 empty Thanksgiving half-hour bins and 3–4 for Sunday. Filenames cannot prove quote validity, depth, continuous capture or fills. The original full-window/finality gates and earliest Dec 22, 08:00 PT embargo remain unchanged. No selections or outcomes were opened.

No independent priced model/ask NFL receiver legs were graded, so comparative market log loss, calibration, fee-adjusted ROI and +1¢ stress are unknown. New independent 75–<85% / 85–<95% legs: 0 / 0. This round built 0 paper 750x+ tickets, observed 0 authenticated maker prices and settled 0 with 0 hits; daily totals, model joint, quoted payout and fill haircut are unknown. Gross break-even chances are .133333% at 750x and .100000% at 1000x. The [round scoreboard entry](SCOREBOARD_ENTRY.md) includes the historical mixed-sport baseline; the shared scoreboard already has another lane's staged changes, so this round does not include those changes in its commit. No bets, orders, RFQs or venue tickets were placed.

**[OURS, OPEN; novelty unverified]** A full preselected receiver cohort may benefit from a separately timed active-status model even when aggregate calibration hardly moves. Falsifier: on independently frozen future contracts, adding verified availability fails to improve both log loss and Brier against the same baseline or fails a separately registered native-ask, game-clustered YES/NO economic test after fees and +1¢ stress. This replay cannot establish that claim or action/void treatment.
