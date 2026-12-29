# Round 497 preregistration — first sealed look at the round 450 frozen CBB M_all pre-tip capture

Written 2026-12-17 ~00:40 PT, before any outcome aggregation for this sample.

## Queue assignment and seal check

This round works the OPEN queue item `Forward-log model p at quote time for the CBB form-residual feature` (`IDEA_QUEUE.md`, QUEUE section from `cbb_rest_form_2026-12-02`) and the first look of the frozen round 450 CBB capture. That item requires scoring only at the sealed NCAAB look of at least 14 Pacific dates from the December 3, 2026 freeze; its first eligible date was approximately December 14, 2026. Today is December 17, 2026 PT (00:33 PST at start), so the 14-Pacific-date seal has passed. The capture was frozen and committed before the games; model p and exact-side Kalshi ask were both timestamped before the earliest paired tip. This is therefore a genuinely prospective first look on real Kalshi prices (not an exposed diagnostic, and not the November 29 holdout).

The queue order was checked: no OPEN `## CURRENT` item is scoreable with new data right now (CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits on the live-clock capture; CURRENT 4/8/14 and P1 are BLOCKED/locked; P2 is done for paper replay with production enable BLOCKED; P3–P5 are BLOCKED). Scout #243 was closed DONE by round 496 and must not be reused. The assigned November 29 reliability refresh for this date and the frozen live-clock paper test are also checked below and reported separately. The reliability source under `reliability_2026-11-29/` and the frozen live-clock audit (`output.json`: 0 eligible snapshots in 0 games) are not new scoreable work; the live-clock source scan is not repeated while no new eligible capture exists.

## Hypothesis and strongest counterargument

The frozen M_all CBB home-win logistic model (raw_margin, neutral, rest_diff, short_diff, form_diff, travel_diff) is compared against the exact-side Kalshi YES ask on the same team contracts, scored on settlement by Brier and log loss. The queue's prior exposed diagnostic already found M_all is worse than the Kalshi ask on 8,181 historical contracts (Brier +0.0079), so the prior expectation is no edge.

The strongest counterargument to any positive result is size and dependence: this is 44 YES-side contracts in 22 games on a single Pacific date. The two sides of each game are complementary, so the effective independent sample is at most 22 games. A single-date 22-game sample cannot certify a model or support a promotion, and a noisy negative or positive result here does not settle the model's true edge. A second counterargument is that the capture itself had unverified historical source/roster/schedule custody (documented in the round 450 report); only the frozen model and the quoted prices are verified.

## Frozen cohort

- Sources (read-only): the committed immutable audit pair `research/model_continuous/round_450/bootstrap_forecasts.json` and `bootstrap_quotes.json` (run `20261203T150929780588Z`), verified by `round_450/verify_capture.py`.
- Include every row in `bootstrap_quotes.json['paired']`: **44 YES-side ticker-sides in 22 games**, all with `side == "yes"`, `0 < bid < ask < 1`, model_p finite, and `forecast_at <= ask_at < start_utc`. Forecast at `2026-12-03T15:09:32.208123Z`; asks received `2026-12-03T15:09:33.022298Z`; earliest paired tip `2026-12-03T23:00:00Z` (3:00 PM PT Dec 3). All games are game_day 2026-12-03.
- Do not use the 15:06-15:07 development passes (single last-page receipt timestamp) or the later 16:10/17:14 passes as additional looks. They are not part of the primary cohort.

## Outcomes

Settlement uses finalized Kalshi market results for the same tickers from the static cached settled-market JSON `research/freebuff_runs/ess001_cache/markets/KXNCAAMBGAME_settled.json`. Require `status == "finalized"` and `result` in `{"yes","no"}` for all 44 rows; compare against the overlapping tickers in `research/forward_tracker/results.jsonl` and `research/strategy_lab/chalk_capture/data/settled.jsonl` and fail closed if any matching ticker disagrees. No live database or API is opened. Outcome is `y = 1` if the market result is yes (the quoted side is YES for every row), else 0. Do not open November 29 live-ticket settlements or round 450's other passes.

Preflight note: a schema check of the settled-market cache printed the dictionary shape and result fields for three tickers (SDAKUNF-UNF, EWUPRST-EWU, SACCSF-CSF) before this preregistration was written; no aggregate outcomes, scores, or rule choices were computed, and the cohort, metrics, bootstrap, and decision rules are fixed by the pre-existing round 450 preregistration and queue item. The scoring script and all aggregates are run only after this file exists.

## Fixed metrics and bootstrap

Loss uses recorded `model_p` and the exact-side `ask` from the same paired row. Probabilities are clipped to `[0.001, 0.999]` for log loss.

Two primary inferential looks (registered family size 2):
1. Mean paired Brier difference `(model_p - y)^2 - (ask - y)^2` over all 44 sides; negative favors the model.
2. Mean paired log-loss difference on the same rows; negative favors the model.

Uncertainty: 2,000-draw percentile bootstrap resampling games (cluster `game_id`, 22 clusters), seed `497`. Report the 95% interval. If fewer than 10 games, intervals would be unavailable (not the case here).

Descriptive only (no separate inferential claims):
- n sides, n games, hits, hit rate, mean model_p, mean ask, mean ask-bid, hit minus model_p, hit minus ask, Brier(model_p), Brier(ask), log loss(model_p), log loss(ask).
- Blaine's Dec 3 model-p floor table: sides with `model_p >= {0.70, 0.75, 0.80, 0.85}`, each with n sides, n games, hits, hit rate, mean model_p, mean ask (descriptive, small n).
- Probability-band table (`<50`, `50-60`, `60-70`, `70-80`, `80-90`, `>=90` %): n, hits, hit rate, mean model_p, mean ask.
- Agreement of prices relative to the `15:09:29Z` frozen run with the later passes, as a capture-integrity check only (not additional looks).

## Look ledger

Sample ID `cbb_round450_sealed_look_dec03_2026` (new; does not overlap the closed historical sample `cbb_restform_kalshi_pretip_winner_dec2025_nov2026`). Before computing outcomes, call `look_ledger.check_planned_looks({"cbb_round450_sealed_look_dec03_2026": 2})` and save the preflight result. After scoring, register the two planned primary looks with `look_ledger.register_look` and report Holm adjustment over those two looks. If capacity or registration fails (e.g. conflicting keys), stop and report instead of forcing a score.

## Decision rules and limits

- Report newly scored prospective real-Kalshi comparisons (`prospective_n = 44` if all rows settle), held-out OOS under the November 29 prereg = **0**, and exposed_n = 0. This is a prospective first look on a fresh frozen capture, not a held-out Nov 29 comparison.
- No promotion and no production change regardless of sign: one date / 22 games is far below any promotion bar, and the existing promotion rule requires an OOS winner vs the Kalshi ask with CI excluding 0 through unchanged gates. Report the result as OPEN and insufficient sample; do not adopt a model blend, rule, or bonus.
- If both primary CIs exclude 0 in the model-favorable direction, report the point estimates and say explicitly that n=22 games cannot certify; do not promote. If the model is worse than the ask with CI excluding 0, report that honestly as a FAIL diagnostic for this frozen model vs ask on this sample, still without claiming a stable certified loss at n=22.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not touch round 450's sealed/other captures beyond reading the committed bootstrap pair and the settled-result cache. Do not open round 450's November 29 or other sealed samples.
