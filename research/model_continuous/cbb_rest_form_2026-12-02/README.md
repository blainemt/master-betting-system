# CBB rest / short-rest / recent-form / travel round (paper only, Dec 2 2026)

Files: `PREREG.md` (committed 4996084c1, 9:27 PM PT, before any scoring; its header says "~9:40 PM", a clerical slip, the git commit time governs), `common.py`, `build_sample.py`, `score.py`, `register_looks.py`, `results.json`, `coefficients.csv`, `coefficients_holm.csv`, `holm_results.json`, `sample_split.json`. Looks are in `research/model_continuous/LOOK_LEDGER.jsonl` and `look_ledger/2026-12-02_cbb_rest_form.json`.

## Bottom line
Nothing promoted. The features carry small but real in-sample signal. Out of sample they do NOT add significant home-win skill after Holm, and they do not come close to the Kalshi price.

## Data and split
- Baseline M0 = existing price-free v1 ratings forecast `raw_margin` (team strength + home court) + neutral flag, recalibrated by logistic/ridge.
- Sample: 18,496 final games (of 20,415; 1,919 = 9.4% excluded because a visiting team has no recorded home venue, typically non-D1; this is a selection caveat).
- Train 12,877 games, 331 dates, through 2025-12-04. Test 5,619 games, 143 dates, 2025-12-05..2026-11-28 (frozen, by date). Test home-win rate 63.2%.
- Travel: coordinates were available for all venue cities used (repo GeoNames cities15000 gazetteer, GeoNames cities1000 fallback downloaded once, plus a 7-entry manual patch; approximate). So travel IS included.
- Features: rest_diff (cap 7), short_diff (played within 2 days), form_diff (last 5 same-season margin residuals vs v1 forecast, shrink 3), travel_diff (away minus home miles / 1000). N=5 only.

## Coefficients (M_all fit on train; 95% bootstrap CI over 2,000 train resamples; per 1 SD)
| feature | logit home-win | margin (pts) | per raw unit (margin) |
|---|---|---|---|
| rest_diff | -0.026 [-0.075, +0.026] | +0.12 [-0.13, +0.38] | +0.07 pts per day |
| short_diff | -0.059 [-0.113, -0.008] | -0.32 [-0.58, -0.06] | -1.10 pts (home on short rest vs away not) |
| form_diff | +0.086 [+0.043, +0.128] | +0.43 [+0.22, +0.63] | +0.092 pts per form-pt |
| travel_diff | +0.074 [+0.031, +0.120] | +0.55 [+0.33, +0.77] | +0.72 pts per 1,000 away-miles |
Holm across the 5 non-ratings coefficients per target (`coefficients_holm.csv`): form and travel survive on both targets; short_diff survives only on margin (p 0.046) and not on logit (p 0.08); rest_diff does not. These are in-sample-on-train coefficients, not OOS.

## OOS (test, n=5,619). Delta = feature model minus baseline, negative = better. Game bootstrap 2,000 draws, seed 20261203.
Baseline test: Brier 0.18602, logloss 0.54626, margin RMSE 12.141.
| model | Brier delta [95% CI] | logloss delta [95% CI] | Holm p (Brier / logloss) |
|---|---|---|---|
| M_all | -0.00054 [-0.00113, +0.00003] | -0.00163 [-0.00303, -0.00026] | 0.63 / 0.22 |
| rest only | -0.00013 [-0.00035, +0.00010] | -0.00035 [-0.00092, +0.00022] | 1.00 / 1.00 |
| form only | -0.00028 [-0.00067, +0.00011] | -0.00087 [-0.00184, +0.00005] | 1.00 / 0.63 |
| travel only | -0.00015 [-0.00049, +0.00019] | -0.00044 [-0.00123, +0.00039] | 1.00 / 1.00 |
Margin RMSE delta: M_all -0.0145 [-0.036, +0.008]; rest +0.0087 [-0.002, +0.020]; form -0.0207 [-0.032, -0.009]; travel -0.0026 [-0.017, +0.013]. The three group margin deltas were computed but NOT pre-declared; I registered them afterwards as looks (so the family is 12, not 9). Only form margin RMSE survives Holm (p 0.007), and that is a 0.17% RMSE gain (12.141 -> 12.121). M_all's unadjusted logloss CI excludes 0 but does not survive Holm (0.22). Promotion criterion (both Brier and logloss Holm-adjusted CIs exclude 0): not met by any group.
Test window caveat: it includes Nov 1-28 2026, where earlier rounds already looked at rest/travel diagnostics. OOS vs training, not virgin.

## Edge vs Kalshi price
Held-out (T0-style) n_ask = 0: my model p was never logged before tip beside an ask. Edge vs Kalshi price: not measurable as held-out, n_ask=0.
Exposed diagnostic only: real pre-start hourly-candle YES asks exist for test games (8,181 contracts, 4,889 games; 6,515/3,898 from 2025-26, 1,666/991 from Nov 2026), none from the sealed look or paper capture. Model minus ask (positive = model worse):
- M_all: Brier +0.00792 [+0.00582, +0.00997], logloss +0.02375 [+0.01848, +0.02895]
- M0: Brier +0.00848 [+0.00634, +0.01052], logloss +0.02528 [+0.02010, +0.03028]
- M_all minus M0 on these contracts: Brier -0.00056 [-0.00124, +0.00011].
The features recover about 7% of the baseline's Brier gap to the ask; both models are clearly worse than the price (Holm-significant). Mean ask 0.516, hit 0.511. Also worse vs mid by the same amount.

## Bookmaker diagnostic (NOT Kalshi; retrospective closes, n=5,611 test games with a close)
OLS slope of (margin + close home spread) on the model's margin adjustment (M_all minus M0): +0.14 [-0.23, +0.50]. Cannot distinguish "priced in" (0) from "book missed it" (1); an adjustment SD of 0.8 pts is too small to resolve.

## Count of everything tried
5 models x 2 targets; 12 primary looks (9 pre-declared + 3 disclosed margin deltas), 4 Kalshi looks, 1 book look, 1 form definition (N=5), 0 other N. Primary and Kalshi samples are now CLOSED (>=3 looks); no new variants on them.

## Verdict and confidence
- Promote nothing (high confidence): no Holm-significant OOS Brier+logloss gain; no held-out Kalshi comparison.
- Rest as a standalone factor adds nothing (moderate-high). Form and travel are real associations in training (moderate-high) that translate to small OOS gains (Brier -0.0003/-0.0002, not significant); form's margin gain is real but tiny (moderate).
- Travel sign: away travel helps the HOME team (+0.72 pts/1,000 mi); consistent with fatigue, but it may proxy for opponent-quality/schedule type (low-moderate on causality).
- Kalshi: the CBB ratings model is worse than the market by about 0.8 Brier points regardless of features (high confidence, exposed sample).
- Caveats: 9.4% exclusion; manual coordinate patch approximate; v1 forecast already contains tempo/continuity; form window overlaps earlier exposed Nov looks.
