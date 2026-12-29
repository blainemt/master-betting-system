# Head coach: R144 audited clocks, but we still have not measured a trade

R144 checked 512 recorded paths and caught repeated rule labels. That is useful custody work, but it did not prove an execution or improve the NBA model. This round measures how much of the already exposed college quote cushion survives explicit cost assumptions. It is an arithmetic drill, not the economic test Blaine asked for. Next, stop recycling the same exposed slice: finish the two registered studies only when their original gates allow, and secure queue and settlement evidence for a properly powered future NBA study.

## Verdict: NEEDS_FORWARD_DATA

**No economic hypothesis was scored, no new economic study or cohort was opened, and no feature was promoted.** R139 and R140 remain formally reported below, open and unchanged. The lane's two-unscored-cohort restriction prevents a third preregistration. The fixed studies' original 20-date gates cannot be met within their discovery and validation windows. We did not retire either study merely to open another. Their embargoes, R37's NBA season holdout, and every other seal remain intact.

Economic tests run **0**, fixed original slots **8 + 16**, evaluated settlement outcomes **0**, evidenced fills **0**. Actual fill rate, time to fill, filled versus unfilled hit rates, adverse selection, maker EV, fee-adjusted return, injury effect, model-versus-ask log loss, calibration, confidence intervals and adjusted p-values are **not estimable**. The absence of a score is neither evidence of profitability nor evidence that adverse selection destroys the spread. This round does not complete the requested settled, real-price OOS test.

The outcome-blind [plan](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed as `1704547e6` before this calculation. The calculation used only R140's previously exposed Dec 1 pregame quote intentions, with 512 overlapping labels, 488 distinct ticker/side/price groups, 42 physical games, and 14 nonempty of 16 price×side×depth cells. It accessed no settlement data. The source SHA-256 `ceaef5d61fd8c15586c8897451ba9a43a1056c84f38fd6cfa3bbee3e5a86d8e7` matches the committed source; see [calculation](fee_hurdles.py), [aggregate results](fee_hurdles.json), and [tests](test_fee_hurdles.py). Duplicate rules, opposite sides and same-game contracts mean rows are not independent executions or independent games.

## What the cost assumptions do

For recorded initial ask `a`, hypothetical passive bid `p`, and a chosen cost assumption `f`, the hurdle is `a − p − f` in cents per contract. This asks only how much of the quoted difference remains; the ask is not necessarily the win probability conditional on a fill. It is not ROI or expected profit.

| Assumed cost / paper change | Eligible labels | Positive / zero / negative hurdles | Mean hurdle, cents | Median, cents |
|---|---:|---:|---:|---:|
| Zero fee | 512 | 512 / 0 / 0 | 1.934 | 2.000 |
| Maker exception sensitivity: unrounded `0.0175 × p × (1−p)` | 512 | 512 / 0 / 0 | 1.613 | 1.599 |
| Requested stress: unrounded `0.07 × p × (1−p)` | 512 | 372 / 0 / 140 | 0.649 | 0.544 |
| Same stress, hypothetical bid raised 1¢ | 320 | 202 / 0 / 118 | 0.196 | 0.268 |

The +1¢ calculation excludes 192 labels that cease to meet the passive and at-or-below-midpoint rule. Its 320-label mean is on a different selected group; it is not a paired change for all 512. A changed bid could change both queue and execution, neither of which is observed. The calculated per-contract numbers are identical for hypothetical sizes 1, 10 and 100 only because these sensitivities are **unrounded**. They do not measure size, fragmented-fill or rounding effects. No actual maker fee was authenticated for this dated series/account; even the multiplier-one scenario is merely a sensitivity, not a claim that this market paid it.

Kalshi's [published July 7, 2026 fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) gives default maker multiplier zero, a `0.0175` maker factor for applicable exceptions, and a `0.07` general taker factor. The [fee page](https://kalshi.com/fee-schedule) lists maker charges on most combos and separately lists nonstandard series; its complete dynamic series table was not independently recovered. Exact effective-date, account, series, rounding, and execution fragmentation require authentication. There are no observed fees in this cohort.

## Existing preregisters, formally reported

| Study | Original split and fixed slots | Status |
|---|---|---|
| [R139](../round_139/PREREG.md), NCAAB winners | Discovery Dec 1; validation Dec 2–7; final Dec 8–14 sealed; 8 slots | 43 games and 532 overlapping labels in earlier captured quotes; 0/8 economic slots scored. Outcome embargo until at least Dec 11 noon PT and any later applicable gate; independently committed audited grader required after embargo. Discovery and validation allow at most 1 and 6 dates, below the 20-date minimum. |
| [R140](../round_140/PREREG.md), NCAAB winners | Discovery Dec 1–7; validation Dec 15–21; final Dec 22–28 sealed; 16 slots | 42 games and 512 overlapping labels in sampled quotes; 0/16 economic slots scored. Outcome embargo and later gates still apply; validation is in the future. Each discovery/validation window permits at most 7 dates, below the 20-date minimum. |

Both protocols require 200 authenticated or queue-supported fills, 40 games and 20 dates per cell; positive independent validation, physical-game and whole-date dependence, BY across all slots with untestable slots retained, authenticated costs and the +1¢ stress. The requirements cannot be relaxed retrospectively. The observations do not prove a fill, nonfill, complete order lifetime or a news-timing effect. A feasible extension would require a separate prospective registration only after the two-cohort rule permits it and without disturbing other seals. R37's separate NBA prop study starts discovery in October 2027; these college markets are not NBA evidence.

## Scoreboard and parlay readiness

| Sport / market | Newly scored settled legs | Model / market log loss and calibration | Paper ROI at ask plus fee |
|---|---:|---|---|
| NCAAB game winners | 0 | Unknown; no frozen model forecast or permitted settlement | Unknown |
| NBA player props | 0 | Unknown in this round; NBA holdout sealed | Unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

The previously exposed Nov 13–15 mixed-sport selected-leg reference remains n=473, model/ask log loss approximately 0.375/0.313, hit/model/ask 89.6%/79.8%/90.6%; it is not a fresh score. This round built **0** paper 750x+ tickets, obtained **0** authenticated combo fills, and recorded **0** newly settled ticket hits; day-wide totals, model joint probability and actual payout/haircut are unknown. Before costs, 750x and 1000x require joint win probabilities of 0.133333% and 0.100000%; no evidence here establishes those probabilities or positive EV.

## Next drill

After all applicable gates, formally score the fixed slots with the independently audited original scorer, official cash payout and contract-specific terms; report unestimable cells and the original failed sample gate. Obtain independently archived as-known schedules, time-sequenced book/trade data, gaps and halt flags, order-arrival/queue evidence, fee and settlement terms, and timestamped news before a new NBA maker study. Where evidence is missing, keep executions unidentified; do not invent a queue haircut or reinterpret sampled no-crossing as nonfill. A sufficiently long forward schedule, independent validation and a separately sealed final check must be feasible before a future study is opened.

[OURS, OPEN] A price cushion that survives a nominal fee formula may still fail after fee rounding and fill-conditioned selection, or it may survive both. Falsify in either direction with a preregistered independent, sufficiently powered date-separated cohort, authenticated execution/fee fragmentation and official payouts; this round supplies no outcome evidence for either sign.
