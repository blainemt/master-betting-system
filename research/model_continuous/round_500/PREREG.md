# Round 500 preregistration — Scout #243 tip-time contrast, Dec 16, 2026 PT settled increment (exposed)

Written 2026-12-17 15:43 PST, before opening outcome directions for this cohort.

## Queue assignment

No OPEN `## CURRENT` or P1–P5 item is scoreable this round (CURRENT 9 waits on the unioned historical-tier ledger, CURRENT 10 waits on live clock capture, CURRENT 19 is DONE and compromised for the Dec 8 tickets, P1/P3–P5 are BLOCKED, P2 is DONE). The only new settled forward-tracker date with usable near-tip quotes is tip date 2026-12-16 PT. Round 498 already scored a Dec 16 CBB shadow near-tip cohort and said not to reuse it; this round therefore excludes every `(ticker, side)` in round 498's result file. It also excludes round 494's scored ticker-sides. The test is a continuation of Scout #243's fixed tip-time buckets on a disjoint date increment and is an **exposed diagnostic** with no promotion.

## Hypothesis and strongest counterargument

Scout #243's exploratory Dec. 4–9 sample found the 9:00–10:30 PM ET near-tip bucket looked better than mid (+1.9 pp hit-minus-mid), while earlier buckets were near zero; round 496 found no `cal_p` versus ask advantage in that bucket on Dec 10–13 and no replication of the late hit-minus-mid edge. This round asks whether the model-minus-ask Brier/log-loss penalty is larger for late tips (>= 9:00 PM ET) than for early tips (< 9:00 PM ET) on the new Dec 16, 2026 PT settled increment.

The strongest counterargument is exposure and overlap. The tip-time buckets were found in exploratory data, this increment was already settled before preregistration, and the same Dec 16 forward-tracker date was also inspected by the nightly deep 2026-12-17 report by sport/market (a different question and aggregation). The late arm on this date has only 5 games after excluding round 498's contracts, so any interval is fragile. Quotes are recorded quotes, not verified fills. A positive or negative result would not justify a rule or production change.

## Frozen cohort and selection

- Sources: append-only `research/forward_tracker/log.jsonl` and `research/forward_tracker/results.jsonl`, plus the exclusion lists in `research/model_continuous/round_498/cbb_shadow_mid_cal_result.json` and `research/model_continuous/round_494/scout233_result.json`. No live database, API, ticket receipt, or round 450 file is opened.
- Include result rows with `status` in `{finalized, settled}` and `result` in `{yes, no}`; `void` and unparseable rows are excluded.
- Exclude every `(ticker, side)` in round 498's 773 result rows and round 494's 605 result rows (the overlap with round 494 is expected to be zero on this date).
- For each remaining ticker-side with side in `{yes, no}`, scan `log.jsonl` rows with non-null `ask`, `bid`, `cal_p`, `tip`, `logged_at`; parseable timezone-aware timestamps; `0 < ask < 1`, `ask > bid > 0`; `0 <= cal_p <= 1`. Compute `lead = (tip - logged_at)` hours and keep `0 < lead <= 3`. Select the row with the smallest positive lead (closest to tip); exact ties keep the earliest log appearance.
- Keep rows whose selected quote midpoint `(ask + bid) / 2 >= 0.75`, and whose tip timestamp converts to US/Pacific date **2026-12-16** (settlement may be Dec 16 or Dec 17 PT).
- One row per `(ticker, side)`. Cluster by `game_id` if present else `event`; rows without a cluster are dropped.

**Metadata-only preflight (no outcome direction opened):** 2,257 qualifying near-tip sides before the midpoint cut; 1,773 after `mid >= 0.75`; excluding round 498 removes 508 ticker-sides, leaving **1,265 eligible sides in 30 games** (NBA 1,123 / 13 games; NCAAB 99 / 13 games; NHL 43 / 4 games). By fixed ET bucket: `< 7 PM` 21 sides / 5 games; `7–9 PM` 1,100 / 20; `9–10:30 PM` 144 / 5; `10:30 PM+` 0 / 0. Early (`< 9 PM ET`) = 1,121 sides / 25 games; late (`>= 9 PM ET`) = 144 sides / 5 games.

## Fixed contrast and metrics

Tip time is converted to US Eastern time with fixed UTC-5 (December EST), matching Scout #243. Define `late = tip_hour_ET >= 21.0` and `early = tip_hour_ET < 21.0`.

Outcome `y = 1` if the settled result equals the quoted side, else `0`. For each row, paired loss differences (positive means `cal_p` is worse than the exact-side `ask`):

- Brier: `d_B = (cal_p - y)^2 - (ask - y)^2`.
- Log loss: `d_L = -[y log p_c + (1-y) log(1-p_c)] + [y log p_a + (1-y) log(1-p_a)]`, with both probabilities clipped to `[0.001, 0.999]`.

Primary look: `mean(d_B | late) - mean(d_B | early)`. Positive means the model-vs-ask Brier penalty is larger late than early. Secondary look: the same late-minus-early contrast for `d_L`. Holm adjustment is over these two looks only.

Uncertainty: 2,000-draw percentile bootstrap resampling whole game clusters (seed `500243`). Each draw resamples the 30 game clusters with replacement, computes the sides-weighted mean `d_B` (or `d_L`) within late and within early, and takes the difference; draws missing either arm are redrawn. Report the 95% interval and row/game counts. Because the late arm has only 5 games, the interval is explicitly fragile and descriptive.

Descriptive only: per-bucket and per-sport n, games, hit rate, mean `cal_p`, mean `ask`, mean mid, mean width, hit-minus-mid, hit-minus-ask, and Brier/log-loss `cal_p − ask` means. No threshold searches, model refits, or extra tests.

## Look registration and decision rules

- New sample ID: `scout243_tip_time_dec16_2026_excl_r498`. Call `look_ledger.check_planned_looks({sample_id: 2})` before opening outcomes; if capacity is insufficient, do not score. Register both looks with `look_ledger.register_look` after computing them.
- Scout #243's adoption bar requires at least 1,500 late legs; this cohort has 144 late sides, so no tip-time rule is adopted regardless of sign or significance.
- Do not promote, do not change production, and do not place bets, orders, RFQs, or spending. No Firecrawl and no live database writes.
- Do not open round 450's sealed capture, do not reuse round 496's Dec 10–13 cohort, and do not reuse round 498's Dec 16 CBB shadow cohort.
