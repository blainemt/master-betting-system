# Head coach: repair the clock, but don't mistake cleaner labels for an edge

Round 132 found different minute encodings and a missing appearance, but left the simulator without an actionable source-repair test. This round drilled a specific repair: use the completed-game team clock to distribute the seconds lost when a historical source floors each player's minutes. It improved reconstruction in a small exposed sample. That is useful evidence about a training-data method, not proof that the roster is complete, the NBA prop simulator is better, or a market can be beaten. Next drill: get independent second-level official historical boxes and stable player IDs, then repeat on a newly selected multi-season sample with genuine source floors and roster coverage; measure pregame forecast impact only in a separately frozen future cohort.

**Verdict: NEEDS_FORWARD_DATA for a model or economic promotion; no production change.** Confidence is moderate that the computation improves these selected complete-box examples, low that it generalizes to the whole feed, and unknown for market edge. The [preregistration](PREREG.md) and coaching materials were committed as `9a515301e` before the test. Both historical periods were previously exposed in round 132, so the later period is chronological development, not untouched OOS proof. No 2026–27 or named sealed holdout was accessed.

## What the clock drill showed

Starting from 36 previously audited team boxes in 18 games, four teams were excluded because at least one appearance was missing or unresolved. The remaining **32 teams, 336 matched appearances, 18 games** consisted of 15 teams / 160 appearances in 2022–24 discovery and 17 teams / 176 appearances in 2024–26 validation, each covering nine games. Two of the 20 selected games had already been unavailable to round 132. The audit is conditional on its cached NBA official-box text extracts and matching, not independently verified PDF bytes.

For every eligible player, we artificially floored the extracted official minutes, including in later seasons; this is a controlled reconstruction test, not a claim that the later source was floored. The baseline adds 29.5 seconds per player. The challenger evenly allocates the residual seconds needed to match the **actual completed-game official team total**, including any overtime. Both use the known appearing roster. No completed-game team clock, final appearance or selection condition is a permissible pregame predictor. The later-season totals or complete rosters would need to be independently sourced in a real repair; this test starts from those same extracted official seconds, so it does not establish that such a repair is feasible when those records are unavailable.

| Period | Games / teams / players | Baseline → constrained absolute error, seconds/player | Baseline → constrained squared error, seconds²/player |
|---|---:|---:|---:|
| 2022–24 discovery | 9 / 15 / 160 | 13.975 → 13.481 | 275.013 → 254.832 |
| 2024–26 validation | 9 / 17 / 176 | 14.966 → 13.727 | 295.727 → 257.470 |

In validation, baseline minus constrained error was **+1.239 seconds/player** [95% game-cluster bootstrap CI +0.793, +1.712] for absolute error and **+38.257 seconds²/player** [95% CI +25.595, +52.521] for squared error. Two-sided game sign-flip Monte Carlo p=.003550 for each; BH q=.003550 and BY q=.005325 across the **two tests actually run**. All nine validation games had a net positive gain for both metrics. With only nine game clusters, the separate exhaustive sign-flip check gives p=.00390625 for each; inferential validity still depends on game-level sign symmetry, and recurring players or teams may introduce further dependence. These intervals omit uncertainty in matching, source retrieval and the selected complete-roster subset. The estimated gains were positive in both validation seasons; detailed numbers are in [results](results.json).

This estimator preserves team totals but applies the same offset to every player; it cannot recover actual individual seconds or change minute rankings. A fifth/sixth floor tie occurred in 2/32 team boxes: in one, official seconds differed, so the floor lost the ordering; in the other, the official seconds also tied. Unmatched names and sub-minute omissions are not repaired by a team total. These weaknesses can directly affect rotation and same-game simulation. No claim is made that 10,000 simulation paths or this imputation fixes joint probabilities.

[Study code](study.py) records source hash, exclusions, both endpoints, clustered intervals and corrections; [independent arithmetic check](verify.py) recomputes each eligible team's metrics and exhaustively enumerates nine-game sign flips. It does not independently authenticate official PDFs, resolve identities, repeat bootstrap inference or establish forecast improvement. The team and sample sizes are too small to authenticate a general feed conversion rule.

## Market and parlay scoreboard

| Sport / market | Newly matched independent model vs native market log loss / Brier / calibration / blend | Fee-adjusted paper ROI at ask / +1¢ |
|---|---|---|
| NBA player props | Unknown; no pregame-custodied forecasts, sized native quotes and settled contracts in this drill | Unknown / unknown |
| NBA game lines | Not newly assessed | Unknown / unknown |
| Other sports and markets | Not newly assessed | Not newly assessed |

New independent 75–<85% / 85–<95% graded legs: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker-priced / validated positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Total daily constructs, daily hits, joint model probabilities, actual payout-implied chances and fill haircuts are unknown. Gross break-even before fees is **0.133333% at 750x** and **0.100000% at 1000x**. For a future authenticated ask q, the preregistered fee proxy is `.07*q*(1-q)` and is recalculated at q+.01. No executable 99%-versus-50% discrepancy was verified.

Original claim for future falsification: **when the full appearing roster and actual postgame team clock are independently available, conditioning whole-minute historical training labels on team-clock conservation may reduce player-level reconstruction error, but can leave rotation-order ambiguity intact.** Compare both error directions and downstream pregame forecasts on new dates; a worse game-clustered held-forward reconstruction or failure to improve prospective proper scores falsifies the corresponding claim. This remains open; there was no production promotion or paper ticket, RFQ, order or wager.
