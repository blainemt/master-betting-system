# Round 1573 — NCAAB forward scoring preparation

## Head-coach review

R1572 made a start on quote selection, but no eligible priced OOS result exists. The drill now is to make the existing forward evaluation reproducible while preserving its seals and its single look. Preparing a calculator is not evidence that the model beats the market.

## Work and decision

The NBA R1464 2026–27 look was already registered and scored. The existing [manager report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md) records 310 games: candidate log loss 0.62336 versus 0.59929 for provider-labeled de-vigged DK prices; candidate minus DK +0.02407, simultaneous 95% game-clustered interval [−0.00491, +0.05440], Holm-adjusted p=0.142. The candidate failed its market criterion and the NBA game-winner family is closed. The price timestamps do not establish pre-tip closes. This round did not rerun the look.

The Dec 2 college freeze was already reconciled in [model_continuous round 441](../../model_continuous/round_441/REPORT.md). The [PRESAFE forward plan](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) begins Dec 4 and requires at least 14 Pacific game dates and 200 eligible settled games, applicable seal releases, verified overlap exclusions and advance look registration. Those conditions are not met. The separate Elo/margin/rest forward freeze includes Dec 4–5 games and is not complete; that family has two scored looks and one remaining. The fwd_dec3 looks remain sealed until noon PT and may have additional gates. Other listed manager plans need later dates or additional captures. No sealed outcomes were accessed.

Under the pre-noon NCAAB preparation fallback, created [scoring primitives](presafe_score.py) for the existing PRESAFE plan. They implement paper fee-adjusted profit, probability scores, calibration bins, the specified date-cluster bootstrap and Holm correction. The public entry point refuses to consume rows before the earliest possible completion or without explicit gate attestations. Those attestations are not independently verified by the code. [Usage and limitations](SCORING_PREP.md) specify the required independent custody and look checks. Four synthetic tests passed, covering gate-before-row-access, timestamp and duplicate rejection, fee arithmetic, calibration, missing inference and Holm adjustment. No actual cohort was processed. No new preregistration or scored look was opened.

## Scoreboard and constraints

New scored games, Kalshi-ask comparisons, forward legs, 750x+ paper tickets and hits: **0**. New log loss, calibration, ROI, Holm inference and fill-adjusted joint EV are unavailable; no model was promoted. The shared scoreboard has pre-existing uncommitted changes and was not edited. Available disk was below 25 GiB, but this round produced no bulky derived artifacts to compress. No status-only commit was made while no economic score was eligible. Paper only; no bets, orders, RFQs, deletions, frozen-list edits, outcome peeks, live-database writes or protected-process changes.
