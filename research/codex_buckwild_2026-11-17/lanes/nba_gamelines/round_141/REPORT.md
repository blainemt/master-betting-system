# Head coach: R140 captured no eligible rung; stop opening unscorable studies

R140's travel idea never reached a listed eligible total and its fixed shifts were not a trained model. R139 captured 29 rungs, but all come from one game and cannot supply an independent game-level interval. The next drill is to close empty one-shot captures, preserve the unscored cohorts, and make eventual grading reject incomplete settlements and false precision. **Verdict: NEEDS_FORWARD_DATA; no model or price edge is promoted.** Confidence is high in the eight synthetic checks below; confidence in economic edge is unknown.

## Formal disposition of existing preregistrations

- [R140](../round_140/PREREG.md): **closed as an empty one-shot capture**, with zero eligible rungs and games. The one sweep and its four unscored scenario-by-side inference slots are reported in [R140's report](../round_140/REPORT.md). This is not a negative test or a scored hypothesis; it must not be backfilled.
- [R138](../round_138/REPORT.md): **closed as an empty one-shot capture**, zero target rungs. Its discarded unmatched inventory leaves the reason uncertain; it must not be backfilled.
- [R139](../round_139/PREREG.md): **WAITING**, 29 frozen total rungs in one game, four planned coefficient-by-side tests and zero scored. The original protocol explicitly forbids inspecting or grading 2026–27 outcomes absent separate authorization. Its priced observations have unauthenticated quote freshness, depth and settlement rules; native NO size was absent. One game cannot support a game-cluster confidence interval or independent edge claim.
- [R137](../round_137/PREREG.md): **WAITING**, frozen schedule-load moneyline cohort, four planned tests and zero scored; its protocol similarly seals outcomes. Neither waiting cohort was opened or modified.

No new preregistration was opened: the Dec 1 3:09 AM PT close-as-many-as-you-open instruction also bars opening a new prereg when the lane has at least two unscored frozen cohorts. R140 and R138 are formally closed because their fixed one-shot selections were empty, but that does not retire R137 or R139. The requested new PREREG.md and its pre-outcome commit are therefore deliberately deferred. This round formally reports already-open protocols, runs no new actual market or outcome test, and does not count a report as a score.

## Synthetic grading drill

[Offline primitives](grading_primitives.py) and [eight synthetic tests](test_grading.py) implement part of R139's already-registered game-averaged evaluation. The code has no file, network or database input. It requires an exact ticker settlement manifest, refuses unknown/incomplete or duplicate settlements, counts voids without calling them losses, compares scenario log loss and Brier against midpoint and ask, uses fee-adjusted selected-leg ROI with recomputed +1¢ cost, leaves ROI undefined when no leg qualifies, resamples games, refuses confidence intervals and p-values for one game, and includes untestable cells as p=1 in the four-slot BH/BY family. The unit tests passed with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_141 -p 'test_grading.py' -v`.

This is **not a usable end-to-end authenticated grader**: it cannot establish that any real contract has final binary settlement, correct event/rule identity, pregame timestamp, executable side size or permissible access; it does not read the frozen cohort, generate date-cluster sensitivity, account for global adaptive multiplicity, or output every confidence interval required by the original protocol. Undefined bootstrap replicates suppress ROI intervals; a selected ask whose stressed price reaches $1 is excluded from stressed ROI and counted, so any future report must disclose this exclusion. Its tests do not constitute a wager, execution, prospective model forecast, or OOS result.

## Scoreboard

| Sport / market | Newly scored priced rungs / games | Model versus market log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA totals, YES and NO | 0 / 0 | Unknown; no authorized settlements | Unknown / unknown |
| NBA moneyline, YES and NO | 0 / 0 | Unknown; no authorized settlements | Unknown / unknown |
| NBA spreads, team totals, other sports | Not assessed | Unknown | Unknown |

Real economic inference tests run **0**, of four planned per R139 and R137; effect sizes, CIs, p-values and BH/BY q-values are unavailable. The previously reported selected mixed-sport Nov 13–15 leg sample has n=473, model/ask log loss **0.375/0.313** and observed/model/ask **89.6%/79.8%/90.6%**; it is neither a new result nor a calibrated NBA game-line cohort. New graded 75–<85% / 85–<95% model legs: **0 / 0**.

This round built **0** paper tickets paying 750x or more; authenticated maker payouts, proven positive EV, newly settled tickets and hits: **0 / 0 / 0 / 0**. Whole-day totals, joint probability, fill haircut and payout-implied chance are unknown. Gross break-even chance is **0.133333% at 750x** and **0.100000% at 1000x**, before costs; there is no measured model-joint-to-fill gap.

## Next drill

Preserve both unscored cohorts and all named seals. Once an original protocol's complete window, finality and access requirements are satisfied, use an independently verified manifest and complete the remaining inference and date-cluster checks before running its scorer. Separately prepare a timestamp-safe trained team model and full-universe paper watch with true side-specific price and depth custody; do not open another lane prereg while two frozen cohorts remain unscored. An authentic positive fee- and stress-adjusted OOS edge against actual asks remains unproved. No bets, orders, RFQs or Kalshi/Dabble tickets were placed; no protected services or data were modified.
