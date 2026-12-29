# Round 1572 — NCAAB forward-test preparation

## Head-coach review

R1571 protected the seals but produced no priced OOS score. A repeated gate report does not advance the model. The useful next step is to make the existing forward test easier to execute correctly, without turning preparation into a performance look or manufacturing a fresh historical window.

## Decision and work

At approximately 08:34 PT on December 4, the sole authorized R1464 2026–27 market look had already been registered and scored, closing the NBA game-winner family. On 310 games the candidate's log loss was 0.62336 versus 0.59929 for provider-labeled de-vigged DK prices; candidate minus market was +0.02407, simultaneous 95% game-clustered interval [−0.00491, +0.05440], Holm-adjusted p=0.142. The candidate failed its preregistered market criterion. The reported price timestamps do not establish pre-tip closes. See the [existing report](../../codex_manager/builds/2026-12-04_r1464_202627/REPORT.md); this round did not rerun it.

The Dec 2 college freeze's 54 priced games were already reconciled in [model_continuous round 441](../../model_continuous/round_441/REPORT.md). The existing [PRESAFE preregistration](../../codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md) requires at least 14 Pacific game dates and 200 eligible settled games, all applicable seal releases, verified overlap exclusions and advance registration. It is not yet scoreable. The separate NCAAB Elo/margin/rest family has two scored looks; its Dec 4–5 freeze is incomplete. NHL's planned assessments are later, subject to all gates. The fwd_dec3 cohorts remain sealed until noon PT, with their other gates still in force afterward.

Following the pre-noon fallback, the round prepared an offline [quote selector](prepare_quotes.py) for the existing PRESAFE plan. It checks strict pre-tip timestamps, valid bid/ask pairs, provenance fields, half-point strikes, and conflicting observations, then applies that plan's predeclared side selection. The [usage and limits](QUOTE_PREP.md) explain that this accepts normalized inputs only and does not verify receipts, map markets, compute model probabilities, grade results, enforce seals or place orders. Seven synthetic tests passed; **no real cohort was processed**. No new preregistration or scored look was opened. The helper is preliminary and needs independent source and selection review before use in an official score.

## Scoreboard and constraints

New scored games, Kalshi-ask comparisons, forward legs, 750x+ paper tickets and hits: **0**. New loss, calibration, ROI, Holm inference and fill-adjusted joint EV are unavailable; no model was promoted. The shared scoreboard has pre-existing uncommitted changes and was not edited. Disk had about 11 GiB free; this round made no bulky derived artifacts eligible for compression. Other people's files and running services were left alone. No bets, orders, RFQs, deletions, frozen-list edits, outcome peeks, live-database writes or protected-process changes were made. No status-only commit was made while no economic score was eligible.
