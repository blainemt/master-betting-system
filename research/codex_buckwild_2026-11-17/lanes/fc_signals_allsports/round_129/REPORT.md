# Head coach — a plausible interaction still has to replicate

Round 128 rejected the fixed NHL shooting adjustment and showed that source publication times did not prove collector possession. That was good defense against lookahead, but it did not deliver a priced, forward-tested news signal. This round rotates to NFL and tests whether simultaneous quarterback and offensive-line report flags add information beyond each flag burden on its own. The positive adjustment improved the 2024 replay, but worsened 2023 log loss; the fixed two-season gate failed. Next drill: stop treating archived flags as official inactive surprises. Prospectively capture expected starters, independent first receipt of official inactives, a frozen post-news forecast, exact-side sized native ask, and compatible settlement. Do not retune this coefficient on these seasons.

**Verdict: NOT_GO** for both fixed historical adjustments; **NEEDS_FORWARD_DATA** for F2c news and market economics. Confidence is high that the stated gate failed; the general interaction and executable value remain unknown. [Coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `59ada560c` before feature construction and scoring. The seasons are repeatedly exposed to research, so these chronological replays are development, not independent confirmation. No model or rule was promoted.

## NFL home winner — flagged quarterback × line burden

For each team, cap the number of flagged quarterbacks at one and flagged offensive linemen at two. The feature is the away product minus the home product. The baseline already includes both separate burden differences and prior-three-game margin; the challengers add or subtract a fixed 0.15 times the interaction from its logit. A report flag does not establish a starter, an actual absence, news surprise, or causality. Modification dates, historical source vintage, active rosters and settlement conventions are not independently verified. The baseline coefficients are fixed and are not a market benchmark.

| Split | Games / dates | Feature −2 / −1 / 0 / +1 / +2 | Home win | Forecast mean base / plus / minus | LL base / plus / minus | Brier base / plus / minus |
|---|---:|---|---:|---|---|---|
| 2021–22 discovery | 427 / 88 | 16 / 28 / 348 / 19 / 16 | 54.80% | 53.14 / 53.05 / 53.21% | .662465 / .663151 / .663765 | .234234 / .234575 / .234780 |
| 2023 replay | 219 / 45 | 10 / 13 / 167 / 16 / 13 | 57.53% | 53.66 / 53.78 / 53.53% | .672449 / .672937 / .674699 | .239502 / .239396 / .240722 |
| 2024 replay | 211 / 48 | 9 / 8 / 177 / 12 / 5 | 54.03% | 52.72 / 52.63 / 52.79% | .625296 / .618737 / .633556 | .217925 / .214912 / .221825 |

Aggregate forecast-minus-observed calibration in percentage points, baseline / plus / minus: discovery **−1.66 / −1.75 / −1.59**, 2023 **−3.88 / −3.75 / −4.01**, 2024 **−1.31 / −1.40 / −1.23**. These are overall averages, not probability-bucket calibration.

| Replay / direction | Baseline minus challenger LL | 95% game-cluster CI | 95% date-cluster CI | p / BH q / BY q |
|---|---:|---|---|---|
| 2023 plus | −.000489 | [−.007951, +.006589] | [−.008336, +.007036] | .9028 / 1 / 1 |
| 2023 minus | −.002250 | [−.009430, +.005154] | [−.009831, +.005584] | .5771 / 1 / 1 |
| 2024 plus | +.006559 | [+.002032, +.011293] | [+.003715, +.009506] | .0054 / .0162 / .0397 |
| 2024 minus | −.008260 | [−.013537, −.003369] | [−.011891, −.005082] | .0026 / .0156 / .0382 |

Positive differences favor the challenger. The locally significant 2024 result did **not** replicate in 2023; the fixed plus direction worsened that year's LL, and minus was worse in 2024. No cross-season pass. Only 52 and 34 games respectively had nonzero interaction, and repeated-team dependence is not eliminated by game or date clusters. Four of four predictive comparisons and zero of two economic slots were estimable. BH/BY used all **six** preplanned slots, with unavailable economic slots assigned p=1; this local correction does not cover the much broader adaptive research search.

Of 1,087 regular-season records, three were invalid or tied; of the 1,084 valid games, 193 lacked three-game history, 28 failed the report-date guard, three lacked a current team report, one had an unknown selected-position status, and two had duplicate injury IDs, leaving **857**. The two-day guard excluded zero in this sample. Exclusions are sequential; missing reports are not assumed healthy. See [study](study.py), [saved rows](scored.csv), and [results](results.json) for input hashes and metrics. An independent [check](verification.json) recomputed all saved score summaries to maximum absolute error 1.4e−16 and reconstructed 32 sampled games from the underlying source; it did not independently audit all exclusions, the bootstrap, historical vintage, receipt times, native prices, or settlement.

## Scoreboard, costs and parlay readiness

This is a historical report-proxy test, not a timed Firecrawl F2c inactive-news test. No Firecrawl credits were spent. The sealed forward pool and other protected pools were not opened.

| Sport / market | Independent model vs native ask LL, Brier, calibration | Fee-adjusted paper ROI at sized ask / +1¢ |
|---|---|---|
| NFL home winner / QB × OL report interaction | Unknown: no independent post-news forecast, exact-side sized native ask and compatible verified settlement | Unknown / unknown |
| NBA, NHL, CFB, CBB, MLB and other markets | Not newly assessed | Not newly assessed |

New independently graded 75–<85% / 85–<95% model legs: **0 / 0**. Round-built ≥750x paper combinations / authenticated maker-priced / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, calibrated joint chance, actual maker payout and fill haircut are unknown. Gross 750x / 1000x break-even is **0.133333% / 0.100000%** before fees; the gap to a validated joint forecast at actual payout is unknown. No executable 99%-versus-50% gap was demonstrated. The previously exposed selected Nov 13–15 mixed-sport reference remains n=473, model/ask LL .375/.313 and observed/model/ask 89.6%/79.8%/90.6%; it is not fresh NFL evidence.

**Next original claim [OURS, OPEN]:** An unexpected starting-center replacement could have a larger effect on a mobility-limited quarterback facing frequent blitzes, or less effect if quick-pass adjustments offset pressure. Falsify with independent expected and actual starter receipts, prior-season training, date-separated discovery and validation, untouched future holdout, both signs, game/date clusters and full-family BY; require prequote forecast custody, sized native ask, compatible settlement, fee `0.07P(1−P)` and +1¢ stress. This round did not test that claim. Shared playbook and global feature-universe edits are outside this round's explicit lane scope.

No bets, orders, RFQs, venue tickets, protected-service edits, sealed-holdout reads, or production-model changes. Commits are local only.
