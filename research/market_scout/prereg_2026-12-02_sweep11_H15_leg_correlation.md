# Prereg — H15: are legs inside our big combos correlated (same game vs cross game)?

**Frozen:** Wednesday, December 2, 2026, ~10:05 PM PT (America/Los_Angeles), before any leg-pair residuals were computed. Origin: agenda item 3. Is the 0-of-28 result on 40+ leg alt parlays maker pricing or leg correlation? LARGE_PARLAY_PRICING.md showed that the product of asks already implied near-zero hit odds. That test assumed independence, which was never checked. Sweep 10 touched only per-combo hit/miss counts for scalar-leg combos, not residual pairs.

## Data
- Legs: every leg dict with `ticker`, `side` and numeric `ask` and `bid` in `research/bankroll_scaling/safe_leg_requote_log.jsonl`. Deduplicate on (ticker, side), keeping the first-logged quote. p = (ask + bid)/2 of the bought side (mid, not ask, so that only dependence is tested). Game key = the log's `game` field, else the ticker's event segment.
- Settlement: public Kalshi `GET /trade-api/v2/markets?tickers=` (no auth, no orders). Keep result in {yes, no}; scalar/void are excluded and counted. y = 1 if result == side.
- Residual r = (y − p)/sqrt(p(1−p)).

## Test (one primary, one secondary)
- **Primary H15:** the mean product r_i·r_j over unordered pairs of distinct legs in the **same game** (different tickers) is greater than the same statistic over pairs on the **same date, different games**. Difference Δ = same − cross. CI: 95% bootstrap over games (resample game clusters with all their legs, recompute both means; 2,000 reps, seed 20261215).
- **Secondary (descriptive):** split same-game pairs by side combination (both NO, both YES, mixed), and calibration Σy vs Σp overall.
- **Confidence:** high = ≥ 150 games, CI lower > 0, same sign in both chronological halves of dates; medium = ≥ 60 games and CI excludes 0; else low.
- **Use:** if Δ > 0 at medium or better, same-game same-direction stacking raises true joint odds above the independence product, which makers may not price. That is a handoff to Strategy Lab to forward-test vs RFQ quotes. If Δ ≈ 0, the 0-of-28 result is pricing, not correlation. No edge after fees is claimed from this test alone, because it measures dependence, not ROI.

## Known limits
Legs were chosen by our model, not at random. Mid at log time is not the closing price. Multiple lines on the same player are mechanically correlated, so pairs sharing the same player key (`pkey`, or the same ticker prefix up to the last '-') are excluded from the primary test and reported separately.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.
