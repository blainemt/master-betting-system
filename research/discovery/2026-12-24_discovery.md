# Discovery scout, 2026-12-24

Scope: read-only research. No bets, no trading APIs, no DB writes, no queue edits.

## Current gaps (from MASTER_FINDINGS.md and queue.json)
- Every completed study is NO EDGE on executable prices. Dec 1-16 2026 real-ask legs are negative after fees (NBA all-Kalshi -1.27 pp, NCAAB -2.15% ROI).
- Calibration of 90%+ legs in parlay math is the one repeated DEPLOYABLE FIX (NCAAB raw p overstates joint chance ~3.5x; use ask or 0.94-0.95).
- Parlay construction: RFQ fill/fair falls with leg count and same-game concentration (median 0.514 for 3-sport tickets vs 0.860 for 1-sport). Pricing of large combos is the main drag.
- Recent wins are conditional only (NBA NO miss0 +5.90 pp, not confirmed in broad sample).

## Findings

1. **Parlay overpricing grows with leg count; calibration depends on time-to-expiry.**
   Moshrefi, "Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets", arXiv:2607.14430 (submitted 2026-07-15). 23M Kalshi moneyline trades. Cross-game parlays priced above the product of leg prices, with the markup increasing in leg count, even when legs come from the well-calibrated mid-life TTE regime. Leg calibration departs from perfect as expiry approaches (step-like in last 10 minutes).
   Why it matters: independent confirmation of the leg-count markup we measured in RFQ fills (FBQ-005/016). Gap addressed: big-parlay pricing. Caveat: moneyline only, not props, and not a betting edge by itself.
   Source: https://arxiv.org/abs/2607.14430

2. **Calibration slopes vary by domain and horizon.**
   Le, arXiv:2602.19520 (rev. Aug 2026), 353M Kalshi/Polymarket trades. Sports slope is near 1 at short horizons and about 1.74 beyond one month; about half of raw slope variation is noise per the authors.
   Why it matters: supports horizon-aware calibration of our 90%+ legs and warns against fitting slopes on noisy raw variation. Gap addressed: calibration. Already tracked; not re-read this run.
   Source: https://arxiv.org/abs/2602.19520

3. **Kaggle March Machine Learning Mania 2026 writeups (already tracked).**
   Season-grouped CV, symmetric matchup rows, isotonic or spline calibration, probability clipping. Relevant as a validation pattern (season-grouped CV) for NCAAB. Not re-fetched this run; no new numbers.
   Source: https://www.kaggle.com/competitions/march-machine-learning-mania-2026

## Source status this run
- Reddit (r/Kalshi top.json): returned an HTML placeholder, not JSON. No content used. Prior 403/429 blocks continue for the other seed subs; they were not fetched further.
- Hacker News Algolia search ("Kalshi calibration", "prediction market sports calibration"): 0 hits both queries. Nothing usable.
- arXiv export API: one timeout and one 429 rate limit. Used the abs page for 2607.14430 directly.
- Pages used: 4 webfetch calls succeeded or returned data (arXiv abs, Reddit placeholder, HN x2); 2 failed. Total webfetch attempts: 6 of 8 allowed.

## Not found
- No new relevant subreddit or GitHub repo was verified this run. GitHub and prefetch hits were generic (MAPIE, crepes, Kelly calculators, small sports hobby repos). Low signal.
- No new Kaggle winning-solution page was checked.

## Verdict
No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses that match our existing gaps. Candidate experiments are in 2026-12-24_experiments.json.
