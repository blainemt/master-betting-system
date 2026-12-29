# Round 496 preregistration — Scout #243 tip-time buckets, post-Dec. 9 settled increment

## Queue assignment

The queue entry `2026-12-09 — Tip-time buckets, post-Dec. 9 settled increment (Scout #243)` is IN PROGRESS for round 496. It asks for a disjoint increment after Dec. 9 for recorded near-tip model probability versus exact-side Kalshi ask and settlement, excluding round 494's 605 scored ticker-sides and any previously scored contract-side. This is an **exposed diagnostic** if scoreable, with no promotion. The Nov. 29 held-out item remains BLOCKED; the Dec. 10 printed Model % refresh already exists and round 494 verified it; the frozen live-clock audit remains at 0 eligible snapshots in 0 games; CURRENT 9 still waits for the unioned ledger; P1 is locked BLOCKED, P2 is done, and P3–P5 are BLOCKED. None of those supplies new scoreable work this round.

## Hypothesis and strongest counterargument

Scout #243's exploratory Dec. 4–9 sample found near-tip (<=3h before tip) legs with mid >= 0.75 were close to their midpoint overall, with hit-minus-mid near zero before 9 PM ET, +0.5 pp in the 7–9 PM ET bucket, and +1.9 pp (clustered SE 1.1; n=928) in the 9–10:30 PM ET bucket. Scout adopted no rule and set a holdout bar of at least 1,500 late legs with hit-minus-mid >= +1.5 pp (SE <= 0.8) to adopt a bonus. This round tests whether the recorded calibrated model probability (`cal_p`) beats the exact-side Kalshi ask on settled post-Dec. 9 legs in the fixed tip-time buckets.

The strongest counterargument is selection and exposure. The late-night bucket and thresholds came from an exploratory sample; this increment was already settled when this preregistration was written, so the scores are exposed, not held-out OOS. The tracker's quotes are recorded quotes, not verified fills, and the late bucket has few NBA games. A positive result here would still not justify a rule or production change.

## Frozen cohort and selection

- Sources: append-only `research/forward_tracker/log.jsonl` snapshots and `research/forward_tracker/results.jsonl` binary settlements. No live database, API, or ticket receipt is opened.
- Include tickers whose result row has `status` in `{finalized, settled}` and `result` in `{yes, no}`, and whose `settled` timestamp with explicit timezone converts to a US/Pacific date strictly after `2026-12-09` (i.e. Dec. 10 through Dec. 15, 2026 PT). Exclude `void` and unparseable timestamps.
- Exclude every `(ticker, side)` pair listed in `research/model_continuous/round_494/scout233_result.json` (605 ticker-sides) so round 494's scored contracts cannot be reused.
- For each remaining `(ticker, side)` with side in `{yes, no}`, use `log.jsonl` rows that have non-null `ask`, `bid`, `cal_p`, `tip`, and `logged_at`, with `0 < ask < 1`, `ask > bid > 0`, and a parseable timezone-aware tip and logged_at. Compute prep time `lead = (tip - logged_at)` in hours. Keep only rows with `0 < lead <= 3`. Select the row with the smallest positive lead (closest to tip), matching Scout #243's last-snapshot rule; break exact ties by earliest appearance in the log file.
- Keep ticker-sides whose selected quote's midpoint `(ask + bid) / 2 >= 0.75`.
- One row per `(ticker, side)`. A metadata-only screen before outcomes found **4,783** eligible ticker-sides in **203** games, tips Dec. 10–13, 2026. Counts above use no outcome direction.

## Fixed buckets and metrics

Tip time is converted to US Eastern time using the same fixed UTC-5 offset as Scout #243 (EST in December). Buckets are fixed:

1. before 7:00 PM ET (`< 19.0`),
2. 7:00–9:00 PM ET (`19.0 <= h < 21.0`),
3. 9:00–10:30 PM ET (`21.0 <= h < 22.5`),
4. 10:30 PM ET or later (`>= 22.5`).

The primary bucket is **9:00–10:30 PM ET**. Descriptive rows are reported for all four buckets and per sport, with no additional cutoffs, threshold searches, or model-p refits.

The outcome is `y = 1` if the settled result equals the quoted side, otherwise `y = 0`. Loss uses the recorded `cal_p` and the exact-side `ask` from the same selected snapshot:

- Primary comparison (one look): mean paired Brier difference `(cal_p - y)^2 - (ask - y)^2` in the 9:00–10:30 PM ET bucket. Negative favors `cal_p`.
- Secondary comparison (one look): mean paired log-loss difference on the same rows, clipping both probabilities to `[0.001, 0.999]`. Negative favors `cal_p`.
- Descriptive only: n, game count, hit rate, mean `cal_p`, mean `ask`, mean `ask - bid`, and hit-minus-ask per bucket and per sport; `p_clock`-style comparisons do not apply here.

Uncertainty uses a 2,000-draw percentile bootstrap that resamples games (cluster `game_id` if present else `event`), seed `496243`; report the 95% interval and row/game counts. If the primary bucket has fewer than 10 games, report point estimates and mark intervals unavailable. Register both planned looks in `research/model_continuous/LOOK_LEDGER.jsonl` under sample ID `scout243_tip_buckets_post_2026_12_09_excl_r494`, after calling `check_planned_looks` for the two planned comparisons before opening outcomes. Holm adjustment is over those two looks only.

## Decision rules and limits

- Report `exposed_n` separately from held-out OOS; held-out OOS is fixed at **0** because this retrospective Scout increment does not meet the Nov. 29 holdout preregistration.
- Scout #243's own adoption bar requires at least 1,500 late (>= 9 PM ET) legs with hit-minus-mid >= +1.5 pp and SE <= 0.8. If this increment has fewer late legs than that, report the exposed diagnostic and its uncertainty; do not call it a validation or adopt any tip-time bonus regardless of sign.
- Do not promote, do not change production, and do not place bets, orders, RFQs, or any spending. No Firecrawl, no live database writes.
- Do not open round 450's CBB capture or Nov. 29 live-ticket settlements to fit or choose a rule.
