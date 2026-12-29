# PREREG: NCAAB model-vs-Kalshi-ask gap diagnosis (NS-5)

Written 2026-12-23 ~8:10 AM PT, before any scoring in this folder. Paper/research only.
No model in use is modified. No bets. Protected DBs/processes untouched.

## Question
Why do NCAAB game-line model probabilities trail real pre-tip Kalshi asks, and which
adjustments are worth a preregistered multi-season walk-forward fix?

Source figures to reconcile: Assistant Coach relay of Nightly Deep 982257f9b
(research/nightly_deep_2026-12-23/REPORT.md): Dec 2-22 NCAAB n=14,342, 722 games,
dBrier +0.00970 [+0.00693, +0.01265], dLL +0.03422, exec ROI -2.67%; Dec 22 +0.00642, 77 games.

## Data (read-only)
- Quotes/outcomes: research/ncaab/capture/settled_last_pretip.parquet (last pre-tip quote per ticker, ESPN finals).
- Model: latest frozen forecast with forecast_created_at < start_utc from
  research/ncaab/capture/forecasts/forecast_*.parquet (official production calibrator
  data/cbb/production_calibration.json, Normal + continuity correction via model.gt_probability).
- Context: data/cbb/games.parquet (start_utc, neutral, conferences, scores), forecast min_games.
- Reconciliation only: research/forward_tracker/log.jsonl + results.jsonl (read-only).

## Unit and probabilities (YES side of each contract; ask = ya)
- GAME: P(YES team wins) = gt_probability(+/- mean_margin, sd_margin, 0, no_ties=True).
- SPREAD: P(YES team margin > strike) = gt_probability(side*mean_margin, sd_margin, strike).
- TOTAL: P(total > strike) = gt_probability(mean_total, sd_total, strike). YES = Over.
- 1H (3-way): p_home_h1_win / p_away_h1_win / p_h1_tie from the frozen forecast.
- 1HSPREAD / 1HTOTAL: gt_probability on mean_h1_margin / mean_h1_total (no_ties=False).
- TEAMTOTAL: derived correlated Gaussian from the preregistered TEAMTOTAL spec (T0):
  mean_team = 0.5*(mean_total +/- mean_margin); var_team = 0.25*(var_T + var_M +/- 2*cov_TM),
  cov_TM and residual SDs estimated on 2024-2026 finals (early = min_games<5 vs regular).
  Descriptive only here; it does not pre-empt the separate TEAMTOTAL prereg verdict.

## Eligibility
- Primary (FRESH): 0 < ya < 1, 0 < yb <= ya (two-sided book), quote lag before tip <= 60 min.
- Sensitivity (ALLPRETIP): 0 < ya < 1, any lag. Reported, never used for verdicts.
- PT tip date from start_utc. Dec 14-15 2026 flagged (capture outage window) but kept; report with/without.

## Metrics
- dBrier = Brier(model) - Brier(ask); dLL = LL(model) - LL(ask) (clip 1e-6). Positive = model worse.
- Mid benchmark: mid = (ya + yb)/2 (YES side).
- Calibration gap = mean(p) - hit rate (positive = overconfident).
- Game-clustered bootstrap 95% CI, B=2000, seed 20261223.
- Executable ROI (descriptive): buy side at its ask, fee 0.07*a*(1-a); r = (y - a - fee).

## Breakdowns (descriptive)
1. Exact market: GAME, SPREAD, TOTAL, 1H, 1HSPREAD, 1HTOTAL, TEAMTOTAL.
2. YES-ask band: [0,.10), [.10,.25), [.25,.40), [.40,.60), [.60,.75), [.75,.90), [.90,1).
3. Side: YES vs NO (Brier is side-invariant; the side split is by which side the model favors,
   i.e. model YES p >= 0.5 vs < 0.5, and separately Over/Under for totals, favorite/underdog
   for spread/ML where favorite = YES team whose model margin > 0).
4. Quote age: fresh <= 60 min vs stale > 60 min; tip hour PT buckets.
5. Slices with < 14 PT dates are flagged TOO SHORT.

## Mechanism hypotheses (two-sided unless stated)
- M1 Overconfidence: reliability slope of outcome on logit(model p) < 1, and/or
  calibration-in-the-large bias. Platt recalibration (a + b*logit(p_model)) fit on earlier dates.
- M2 Distribution width: empirical residual SD / model SD per market (margin, total, h1);
  a width-only rescale s fit on earlier dates.
- M3 Home/neutral bias: mean(actual margin - mean_margin) differs for neutral vs non-neutral.
- M4 Conference tier: major-vs-non-major (MAJOR conf ids {2,4,7,8,23} as in creative_angles)
  residual margin bias; also model-minus-ask mean difference by tier.
- M5 Early season: gap by min_games bins (0-2, 3-5, 6-8, 9+).
- M6 Market shrinkage: blend logit(p) = a + b*logit(p_model) + c*logit(mid), fit on strictly
  earlier PT dates (expanding, first 5 PT dates burn-in), scored OOS vs model and vs ask/mid.
  Report fraction of the model-minus-ask gap removed.
- M7 Ask/mid calibration: reliability of mid and ask themselves (slope, calibration-in-the-large).
- Decomposition: dBrier(model, ask) = [Brier(model) - Brier(outcome mean-calibrated)] ... use
  Murphy-style split is NOT required; instead report calibration gaps for model, ask and mid.

## Verdict language
Descriptive diagnosis. No promotion. Any candidate adjustment goes into
FIX_SPEC_FOR_MODEL_RESEARCHER.md for a separate preregistered walk-forward test.
