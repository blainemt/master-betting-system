# Exp 165 PREREG — scout-2026-12-02-161 NCAAB ML leg gate: model vs market-normal (written Dec 3 2026 ~10:10 AM PT, before scoring the 2026-27 holdout)

Paper/offline, read-only on data/cbb. Strategy Lab. Scout's preregistered test (FINDINGS.md #161), restricted to what is on disk.

Universe: NCAAB full-game moneyline legs, one per (game, side). Regular games only (min_games >= 5), final, margin and close spread present.
- Fit window: data/cbb/oos_predictions.parquet seasons 2025+2026 (frozen OOS folds). Model P = p_home_win as stored. Close margin cm = -home_spread.
  SD = std(margin - cm) on the fit window only. Nothing else is fit.
- Holdout (verdict): season 2027 from features.parquet, model margin = production_calibration intercept + slope * raw_margin, model sd = production residual group sd (as in Scout's diagnostic). Closing spread from closing_lines.parquet.
Rules (a leg is a side with P >= 0.80 under the rule):
- A: model P(side) >= 0.80
- B: Phi(cm_side / SD) >= 0.80
- C: A and B on the same side
- D: Phi((0.15*model_margin + 0.85*cm)_side / SD) >= 0.80 (w = 0.15 fixed)
Report per rule: n legs, legs/day, hit rate with Wilson 95%, mean of the rule's own P, expected misses per 20 legs = 20*(1-hit), calibration by bin.
Primary: C hit rate minus A hit rate on 2026-27 holdout; day-block bootstrap (2,000, seed 165) CI on that difference.
Kill (Scout's rule): gate idea dies if C does not lift the hit rate above A by >= 2.0 pp on 2026-27, or C volume < 20% of A's.
Secondary chronological check inside the fit window: same comparison per season (2025, 2026), with B's SD refit on the OTHER season only (no in-sample sd).
Counted tests: 1 (primary). Not a price test: no contemporaneous Kalshi ML asks are on disk for these legs (data/cbb/kalshi holds event responses, closing_all_books has only explicit_close phase, so the earliest-line version is UNTESTABLE). A pass is a calibration/risk-filter result, not an edge vs Kalshi price.
