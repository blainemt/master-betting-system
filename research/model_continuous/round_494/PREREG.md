# Round 494 preregistration

## Assigned checks

1. **Printed Model % reliability refresh for December 10.** Reproduce the existing published bucket table from the December 9 refresh and verify its displayed arithmetic against `research/model_continuous/round_472/reliability_verification.json`. Do not reread the underlying outcomes or add a sensitivity. This is a repeat description: newly scored sides and new held-out comparisons are fixed at zero.
2. **Frozen live-clock paper protocol.** Use the unchanged `research/model_continuous/live_clock_2026-11-29/PREREG.md`. The existing audit says no eligible timed player snapshot / final join. Do not open the Nov 29 live receipts or repeat the source screen; prior round reports and the queue prohibit another source check until a new eligible capture is established. If no new capture is supplied, record WAITING and zero scores.

## Scout #233 exposed diagnostic

**Hypothesis.** In an early, wide CBB Kalshi book, the forward tracker's recorded calibrated probability (`cal_p`) may score better than the exact-side ask. This is a bounded check of Scout #233's book-width / lead-time hypothesis, not a refit or a full interaction test.

**Cohort and timing.** Use only forward-tracker ticker-sides whose Kalshi result was recorded as settled on 2026-12-10 (Dec 9 tip date), and whose earliest saved pre-tip quote with a valid `cal_p`, side ask, and bid was at least 18 hours before tip. Use one earliest eligible row per `(ticker, side)`. The result date is after Scout #233's exploratory script was written on Dec 9, so these ticker-sides were not in that earlier run. This is nevertheless an **exposed diagnostic**, not held-out OOS: the cohort was already settled when this preregistration was written.

The metadata-only eligibility screen found 754 settled ticker-sides, 622 with the required early quote across 37 games. The early-quote width is `ask - bid`; the Scout's existing cutoffs imply 605 wide rows (`>= $0.035`), 8 tight rows (`<= $0.015`), and 9 middle rows. All 622 are NCAAB. These counts used no settlement direction or score.

**Scoring rule.** Primary group: the fixed wide early rows (`ask - bid >= $0.035`). Outcome is 1 when the recorded Kalshi result equals the quoted side, otherwise 0. Compare the paired Brier loss of `cal_p` with the paired Brier loss of the exact same-time side ask: mean `(cal_p - outcome)^2 - (ask - outcome)^2`. A negative difference favors `cal_p`. Report the paired log-loss difference as secondary, clipping both probabilities to `[0.001, 0.999]` for log loss. No midpoint, fee proxy, fill claim, threshold search, or alternate subgroup scoring.

Use a 2,000-draw percentile bootstrap that resamples games, seed `49412010`; report the row count and game count. The 8 tight rows and 9 middle rows are availability counts only, not comparison groups. If the primary group has fewer than 10 games, report the point estimates and mark its interval unavailable. Report `exposed_n` separately from held-out OOS; held-out OOS is fixed at zero. No coefficient fitting, policy promotion, production change, bets, orders, RFQs, or spending.
