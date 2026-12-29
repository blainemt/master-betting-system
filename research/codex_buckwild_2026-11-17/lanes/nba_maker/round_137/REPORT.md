# Head coach: round 136 named the execution problem but stopped short of measuring its effect

Round 136 established that FIFO does not reveal a hypothetical order's arrival or queue and that crossing a quote is not proof of a fill. It did not provide an estimator that carries that uncertainty into profit. This round preregistered and checked a conservative intention-level profit envelope. Next drill: enroll genuinely prospective, real Kalshi books and official settlements under the existing frozen protocol, and validate bounded arrival and queue evidence before claiming any fill. Don't mistake the synthetic arithmetic for a market result.

## Verdict: NEEDS_FORWARD_DATA — no edge demonstrated

**Economic tests 0; fixed cells scored 0/32; real paper intentions, verified fills and settled games 0.** Consequently fill rate, time to fill, filled/unfilled hit rate, adverse selection, net per filled contract, confidence intervals, corrected p-values, +1c stress results and paper ROI are **not estimable**. The required real economic test was not completed: this is a failed round against the requirement to score one, not proof that maker orders lose or that they win. The 2026–27 season remains sealed under the earlier [forward protocol](../round_37/FORWARD_PREREG.md); its discovery window does not begin until October 2027. No promotion, bankroll rule change or ticket recommendation follows.

The [preregistration](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed first as `f9ce9fac7`, before running the test. It freezes a real Kalshi 32-cell, two-sided, date-clustered forward study, with 2027–28 discovery/validation, 2028–29 sealed final, BY correction, actual fee verification, a fee stress, and a separately reclassified +1c price stress. It adds a worst-case **per-intention** payoff bound; it is not a per-fill EV or a calibrated probability. The permitted windows, queue and settlement requirements are not changed.

## What the arithmetic test established

The independent exhaustive oracle in [intention_bounds.py](intention_bounds.py) compared endpoint calculations to every possible fill assignment for **7,381 synthetic fixture vectors**, including empty sets and vectors of up to four intentions. Every result matched; see [toy_results.json](toy_results.json). For two hypothetical intentions with fill payoffs +30c and −40c, both fill-ambiguous, the mean payoff per intention can range from **−20c to +15c** depending on which fills. This is a constructed example, not two real contracts or an estimated confidence interval. Independent per-order extremes may not be jointly possible, so the interval is an outer bound; the actual venue and our hypothetical orders may interact.

An audited complete arrival interval, order status, queue upper bound, event chronology and counterfactual continuity are needed to narrow these bounds. A cited quote crossing by itself cannot do so. If a path is censored, the fill stays ambiguous unless nonfill is proven. A +1c stress can change passive status and queue position, so the protocol recalculates its eligible cohort and fill bounds.

## Fee and implementation constraints

The current public [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), effective July 7, 2026, states that the default maker multiplier is zero, with stated exceptions; exact series, date, rounding, and future changes still require authentication. The requested `0.07 × P × (1−P)` is a separate stress, not an asserted maker fee. [Book](https://docs.kalshi.com/websockets/orderbook-updates) and [trade](https://docs.kalshi.com/websockets/public-trades) sources describe feeds but do not by themselves prove cross-stream ordering, bounded arrival or the counterfactual execution. No feed was connected or order submitted.

## Scoreboard and parlay readiness

| Sport / market | New independent priced legs | Model / ask log loss | Calibration and paper ROI at authenticated ask |
|---|---:|---|---|
| NBA player props | 0 | unavailable | unavailable |
| Other sports / markets | not studied | unavailable | unavailable |

Previously exposed Nov 13–15 selected mixed-sport reference: **473 legs**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**. This is not this round's test or a sport-specific estimate. Newly independently graded legs in 75–<85% / 85–<95% buckets: **0 / 0**. This round built **0** paper 750x+ tickets and observed **0** authenticated combo prices and **0/0** newly settled ticket hits. Whole-day ticket count, actual fill haircut and calibrated joint probabilities are unknown. Gross 750x / 1000x requires **0.133333% / 0.100000%** break-even win probability before costs. A maker single-leg envelope does not prove the joint edge or actual combo payout.

[OURS, OPEN] Even a favorable crossing-proxy sample can leave the sign of intention-level net unidentified if fill ambiguity selects losses; a fully audited real cohort with a positive lower bound and independent replication would falsify the concern for that specific setup. No claim of a real edge is made. No sealed data, frozen lists, preregs, live services, actual bets, orders, RFQs or tickets were accessed or changed.
