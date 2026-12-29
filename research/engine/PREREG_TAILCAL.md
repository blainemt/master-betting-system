# Pre-registration: production-model tail reliability + calibrator (TAILCAL)

Registered 2026-10-21 ~13:15 PT before computing any reliability number below. Calibration diagnostic (no betting test, not in a BH family).

- Forecasts: the **served** v2/v3 production distributions (`bundle.dist.sf(line, mean)` of `models/v2/<lg>/artifacts/v3/<market>.pkl`) applied to
  out-of-fold means from `<market>_cv.npz` (season A: NBA/NHL 2024-25) and `<market>_holdout.npz` (season B: 2025-26), production family only.
  Caveat stated in advance: the served distribution shape was fit with data through 2026-04, so season-B reliability is if anything optimistic.
- Strikes: (1) every actual historical strike in `data/odds_hist.db` for that player-game (via engine.data.quotes), (2) the full half-integer
  ladder 0.5..ceil(mean+6 sd) (alt/Kalshi/Dabble tails). Side = the more likely side; p_side = max(p, 1-p).
- Calibrator: Kull beta calibration on P(over) per (league, market), fit on season A ladder rows only; evaluated on season B. Isotonic reported as a comparison.
- Report for season B: raw vs calibrated reliability in side buckets [.5,.6) [.6,.7) [.7,.8) [.8,.9) [.9,.95) [.95,1], for both strike sets, plus by strike
  distance |L - mean| / sd ([0,.5) [.5,1) [1,2) >=2). Acceptance: calibrated |hit - mean p| < raw in the 80-90/90-95/95+ buckets on season B, else the
  calibrator is not exposed for that market.
- Live calibrator: refit on seasons A+B, stored in `data/engine/tail_calibrator.json`; top lists keep raw prob and add the calibrated prob.

## Addendum A (2026-10-21 ~13:25 PT, written AFTER seeing the raw ladder and actual-strike tables of season B)
Finding that motivated it: raw served probabilities are calibrated across the full ladder but **overconfident at strikes books actually hung**
(e.g. NBA points 80-90% side bucket: 83.5% claimed, 67.9% hit). Books place lines where the market thinks ~50%, so a big model probability at a
book strike is mostly model error. A ladder-fit calibrator cannot fix this. Added calibrators (fit on season A actual-strike rows only,
evaluated once on season B actual strikes; season B never used in fitting):
1. `book_strike`: beta calibration of P(over) fit on season-A actual-strike rows (use when no market fair exists at the strike).
2. `market_blend`: logistic y_over ~ a*logit(p_model) + b*logit(p_market) + c, p_market = median no-vig across books at that exact strike
   (use when a sharp/consensus fair at the strike exists).
Same side buckets; exposure rule: exposed for a market if its season-B tail error (80-90, 90-95, 95+) is below raw. This addendum is
post-hoc in design; it is reported as such, and forward tracking remains the arbiter.

## Addendum B (2026-10-21 ~13:35 PT, after Addendum A results)
The tail-error acceptance rule is undefined when a calibrator (correctly) leaves the 80%+ buckets empty at book strikes, which happened for
most markets. Exposure rule replaced by: calibrator exposed iff its season-B log loss on actual strikes is below the raw served model's.
Tail tables are still reported. Post-hoc, stated.
