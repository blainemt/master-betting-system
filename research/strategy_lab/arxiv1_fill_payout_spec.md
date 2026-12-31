# ARXIV-1 fill-payout (RFQ cut) model — preregistration spec

- Author: Strategy Lab (worker), 2026-12-30 PT
- Request: Grok Bot, after Blaine's arXiv review, `research/papers/ARXIV_REVIEW_2026-12-30.md` section on arXiv 2607.14430 ("Prices, Probabilities, and Parlays") and its test plan item 1 ("Execution-aware ladder builder").
- Status at lock: field-meaning checks on `data/real_kalshi_combos.jsonl` were done (schema, which field is the all-in filled multiple, whether posted_mult equals the leg-ask product). **No model has been fit and no cut regression or OOS metric has been computed before this lock.**
- Paper only. Read-only inputs. No bets, no RFQ/order calls, no live endpoints, no live DBs.

## 1. Question
How does the posted-vs-filled cut on our real Kalshi combo fills depend on posted multiple, leg count, and leg-family mix, and does a model using those features predict the **filled** payout out of sample better than the H29 baseline that uses only `log(posted_mult)`? Then turn the fitted relation into a ladder-tier planner.

## 2. Prior work this extends (not duplicates)
- H29 (`research/market_scout/sweep22_H29_E2_oos_findings_2026-12-23.md`): in-sample on n=110 Dec 9–23 fills; log(posted_mult) explains 53% of log-cut variance; leg count adds ~0 once posted is controlled; live, NO-share, PROT-share penalties. In-sample only, no walk-forward prediction test, no ladder inversion.
- SLQ-028: H29 cut surface stress, sub-25x decomposition (in-sample).
- SLQ-086: empirical multileg haircut curve for 2–8 legs.
- SLQ-084 / FBQ-821: walk-forward haircut of realized all-in / posted on 289 receipts through Dec 27; isotonic(log posted) beat OLS and a flat haircut; verdict TOO SHORT for the FBQ-821 inflation rule. Predicted the **ratio**, not a tier planner, and did not test family features against the H29 baseline.
- FBQ-506: most sub-1.00 cuts are sub-1c rounding. FBQ-778: stored posted_mult equals the product of leg asks (no RFQ haircut inside it). BP-55: correlated RFQ audit.
- **New here:** (a) one verified, deduplicated fill panel with a single all-in filled-multiple definition across all schemas; (b) walk-forward OOS comparison of family-feature ridge / curvature / isotonic models against the H29 `log_posted`-only baseline on **log filled payout**, with date- and ticket-clustered CIs and BH/Holm; (c) a ladder-tier planner that inverts the fitted cut to the posted multiple needed for a target filled payout, with prediction intervals, and a check of whether posted tiers map to filled tiers in the same order.

## 3. Data and holdout
- Input: `data/real_kalshi_combos.jsonl` (read-only), plus `legs_file` JSON and `receipt` JSON referenced by rows (read-only) when inline legs lack asks/sides.
- **Holdout: any fill placed on or after 2026-12-28 00:00 America/New_York is excluded and never scored.** Placement time = first available of placed_at, ts_pt, fill_time_utc, fill_pt, placed_pt, ts_rfq, ts (naive timestamps: PT for *_pt/placed_at, UTC otherwise), converted to ET. A fill with no placement timestamp is excluded (cannot prove it is pre-holdout).
- Walk-forward date key = placement ET date (the decision date). ET `slate_date` is recorded for reference only.

## 4. Field definitions (verified before lock)
- Candidate fill row: not `row_type=leg_grades`; event not in {settlement, missed_legs_final_regrade, leg_grades_update, close, ev_correction, fill_reconciliation, correction, ticket_dead_unsettled, combo_group}; has legs (inline, legs_file, or receipt).
- Exclude `mode = mve_taker_limit_buy` (not RFQ; leg asks absent).
- **Filled all-in multiple** `F` = contracts / all-in dollars paid (cost + fees). Verified: `filled_allin_mult` equals contracts/stake_allin, contracts/all_in, contracts/allin or contracts/stake wherever those exist (209/209 within 1%). Computation order: contracts / first positive of (stake_allin, all_in, allin, stake, cost+fee(s), total_cost); else payout_dollars/cost_dollars; else filled_allin_mult. Pre-fee fields (`fill_multiple`, `fill_multiple_gross`, and Dec-29 `filled_mult`) are **not** used.
- **Posted multiple** `P`: product of chosen-side leg asks when every leg has an ask (ask keys: side_ask, ask, ask_now, market_ask, live_ask, ask_at_build, price, yes_ask for YES/unknown side, no_ask for NO side; cents if >1; list-format legs [ticker, side, ask, p] use index 2). If leg asks are incomplete, use stored `posted_mult`. Record |stored/product − 1|; flag >5% as `posted_mismatch` (sensitivity only).
- **Cut** = P / F (H29 convention; >1 means the fill paid less than posted). Target for modelling: `y = log(F)` (log filled payout). Equivalently log cut = log P − log F.
- Dedup: identical order_id → keep one. Distinct orders on the same combo ticker (top-ups / repeat buys) are kept as separate fills and share one **ticket cluster** = combo ticker.

## 5. Features (known at placement)
- `logP = log(P)`, `logP2 = logP^2`, `logn = log(n_legs)`
- `prot_share`: share of legs whose series ticker contains "PROT" (or leg flag protected/protected_picks true)
- `no_share`: share of legs with side NO (legs with unknown side: if the row has no side info at all, no_share is imputed with the training median and `side_missing`=1)
- `mixed_sport`: 1 if legs span >1 sport (sport from leg field or ticker prefix)
- `is_live`: 1 if row in_game true, or live true, or live_legs > 0 and live_legs >= pregame_legs, or tag/ticket contains LIVE or INGAME, or any leg has in_game/placed_in_game true or phase=live
- `sg_share`: 1 − n_games / n_legs (game = ticker event segment)
- time of day ET: `tod_morning` (hour < 12), `tod_evening` (hour >= 17); afternoon is the reference.

## 6. Models
- **B0 flat haircut**: log F = log P + median_train(log F − log P).
- **B1 H29 baseline**: OLS log F ~ 1 + logP.
- **M1 ridge (paper form)**: ridge log F ~ 1 + logP + logn + prot_share + no_share + mixed_sport + is_live + sg_share + tod_morning + tod_evening (+ side_missing). alpha = 1.0, features standardized on the training fold.
- **M2 ridge + curvature**: M1 plus logP2.
- **M3 isotonic**: isotonic regression of log F on logP (increasing), from SLQ-084.
- Prediction intervals: training-fold residual quantiles (10%, 90%) added to the point prediction (80% PI).

## 7. Walk-forward
Expanding window by placement ET date. For each test date d with at least 7 distinct earlier dates in the panel, fit on all fills with date < d and predict all fills on d. All OOS metrics use only these predictions.

## 8. Metrics and inference
- Primary metric: MAE of log F (equivalently log cut). Secondary: RMSE, OOS R² = 1 − SSE_model/SSE_B0flat, median absolute error, 80% PI coverage, bias (mean predicted − realized log F).
- Improvement of model X vs baseline = MAE_baseline − MAE_X (positive = X better). Relative reduction = 1 − MAE_X/MAE_baseline.
- Bootstrap B = 2000, seed 20261230: (a) date-clustered (resample ET dates), (b) ticket-clustered (resample combo tickers). 95% percentile CIs. One-sided p for "improvement > 0" = (1 + #{boot ≤ 0}) / (B + 1), using the date-clustered bootstrap.
- By tier: realized filled-multiple buckets F < 25, 25–75, 75–175, 175–375, 375–750, ≥ 750 (around 50/100/250/500/1000), plus posted buckets P < 25, 25–100, 100–250, 250–500, 500–1000, ≥ 1000. Report n, median realized F, median predicted F, MAE per model.
- Report date_min, date_max, n_days, n for the panel and the OOS evaluation set; n_days < 14 ⇒ TOO SHORT.

## 9. Formal cells (N_cells = 8), BH and Holm at 0.05
1. C1 (primary): M1 ridge beats B1 H29 on OOS MAE log F.
2. C2: M2 ridge+curvature beats B1.
3. C3: M3 isotonic beats B1.
4. C4: M1 beats B0 flat haircut.
5. C5: B1 beats B0 flat haircut.
6. C6: family features add value beyond posted + leg count: ridge(logP, logn) vs M1 (MAE reduction > 0).
7. C7: leg count adds value beyond posted: B1 vs ridge(logP, logn).
8. C8: calibration slope of realized log F on M1-predicted log F differs from 1? Reported as slope with CI; the cell tests slope = 1 (two-sided, date-clustered bootstrap p = 2·min(share ≥1, share ≤1)).

## 10. Success criteria and verdict
- **DEPLOYABLE_TOOL** (shadow planner usable by the ladder builder): C1 passes BH at 0.05 with date-clustered 95% CI lower bound > 0, relative MAE reduction of the best challenger vs B1 ≥ 10%, 80% PI coverage between 0.70 and 0.90, OOS n_days ≥ 14, and the result holds with ticket-clustered CI lower bound > 0.
- **SHADOW**: some challenger improves on B1 with point estimate > 0 but the deployable conditions are not all met, or n_days < 14.
- **NO_IMPROVEMENT**: no challenger beats B1 (best point improvement ≤ 0 or CI clearly includes 0 and relative reduction < 5%).
- The review's stricter bar (prediction error falls ≥ 20%) is reported separately.

## 11. Ladder planner
- Fit the selected model (lowest OOS MAE among B1, M1, M2, M3) on all pre-holdout fills.
- For target filled payouts T ∈ {50, 100, 250, 500, 1000}: reference profile = median features (n_legs, shares, flags by majority) of pre-holdout fills with realized F in [T/√2, T·√2]; fallback all fills if fewer than 8.
- Required posted P*: solve P / cut_hat(P, profile) = T on a log grid P ∈ [2, 50000]; if several roots, take the smallest P above the profile's typical range is not required — take the root nearest the profile median posted; report if no root.
- Expected filled payout when posting P = T (no inflation), and when posting the historical median posted of tickets targeting T (target_multiple field) if available.
- 80% prediction interval on filled payout from full-sample residual quantiles (10/90) of the selected model, inflated by the walk-forward residual spread ratio if walk-forward residuals are wider.
- Expected leg count = median n_legs of the reference profile set.
- Tier order check: for tickets with target_multiple in {50,100,250,500,1000}, median realized F by target; count inversions (a higher target with lower median realized F).
