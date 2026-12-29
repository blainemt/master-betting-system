# Discovery scout: 2026-12-17

Scope: read-only research scan. No bets, no data stores touched, no queue edits.

## Gaps pulled from MASTER_FINDINGS.md and queue.json
- Nearly every completed study is NO EDGE on executable Kalshi asks (0 of 25+ frozen-audit rows PASS; FBQ-031 proxy-to-ask gap; MU-001 reversal on Dec 2026 asks).
- Open gaps: parlay/RFQ markup vs leg count and time-to-event; calibration of high-probability legs (NCAAB 90%+ overconfidence, NBA tail calibration); whether sports prices are biased at all (FLB) once fees are applied.
- Reddit was blocked this run (403 in prefetch; old.reddit JSON returned a placeholder page). No Reddit evidence is used below.

## Findings

1. **Kalshi sports moneyline calibration depends on time-to-expiry; parlays are overpriced vs product of legs, growing with leg count.**
   - Source: https://arxiv.org/abs/2607.14430 (Moshrefi, Jul 2026; 23M Kalshi NBA/MLB/NHL moneyline trades, Mar-May 2026).
   - Mid-life prices are near-calibrated; in the final 10 minutes the calibration curve becomes step-like (Prelec curvature well above 1). Cross-game parlays are priced above the product of contemporaneous leg prices, with the gap rising in leg count even when legs are in the well-calibrated regime.
   - Why it matters: supports a leg-count markup term in our RFQ haircut work (FBQ-005/016/017) and suggests we should record time-to-tip for every leg. Caveat: moneyline only, not props; spring 2026 window; not yet tested on our fills.

2. **Prediction-market calibration is domain- and horizon-specific; sports is near-calibrated at short horizons and underconfident (prices compressed toward 50%) beyond one month.**
   - Source: https://arxiv.org/abs/2602.19520 (Le, rev. Aug 2026; 353M trades, Kalshi and Polymarket). Table 4 sports slopes 0.90-1.10 within 48h, 1.74 beyond one month.
   - Why it matters: our NCAAB 90%+ overconfidence finding (FBQ-004, -1.9 to -2.4 pp) is in the opposite direction for long-horizon sports markets, so calibration maps must be horizon-conditioned, not one pooled map. Authors state roughly half of raw slope variation is estimation noise, so treat as a prior, not a fix.

3. **Favorite-longshot bias is absent or reversed in sports on Polymarket.**
   - Source: https://arxiv.org/abs/2609.12878 (Cardozo and Rivero-Wildemauwe, Sep 2026; 588M trades). Sports longshot returns are positive under both weighting schemes; favorite returns are not consistently positive.
   - Why it matters: argues against importing a generic FLB shading into our sports legs. Consistent with our negative results in FBQ-022 and FBQ-034. Caveat: Polymarket, not Kalshi.

4. **Classic time-to-expiry FLB result.**
   - Source: https://doi.org/10.1111/j.1468-0297.2012.02561.x (Page and Clemen, Economic Journal 2013). Longer horizons underprice favorites and overprice longshots.
   - Why it matters: background theory for the horizon split in item 2. Older, so low novelty.

5. **Kaggle March Machine Learning Mania 2026 top solutions: season-grouped CV, isotonic calibration, probability clipping.**
   - Sources: https://www.kaggle.com/competitions/march-machine-learning-mania-2026/writeups/march-machine-learning-mania-2026-1st-place-solut (1st, Brier 0.1097; isotonic on out-of-fold preds, y clipped to [0.001, 0.999]; deliberate sharpening of 97%+/3%- picks) and https://www.kaggle.com/c/march-machine-learning-mania-2026/writeups/4th-place-solution-for-the-march-machine-learning (XGB+LGBM 0.65/0.35, symmetric matchup augmentation, clip [0.025, 0.975]) and https://www.kaggle.com/c/march-machine-learning-mania-2026/writeups/march-machine-learning-mania-2026-silver-medal-s (19th place; spline mapping of predicted margin to win probability, 80/20 blend against a simpler model).
   - Why it matters: margin-to-probability splines and symmetric matchup training are methods we have not tested. Kaggle Brier scores are on tournament games, not comparable to our Kalshi legs. Caveat: sharpening is a deliberate negative-EV bet in their setting.

## Not used
- Reddit seed subs: blocked this run (see above).
- Items in the 2026-12-17 prefetch (HN conformal prediction, GitHub MAPIE/crepes, NBA prop GitHub repos) are generic or unrelated to our gaps; only conformal intervals could matter for abstention, and that is low priority.

## Confidence
- Items 1-3: medium. Recent, large samples, but not on our data and not on executable asks.
- Item 4: high for the theory, low novelty.
- Item 5: medium for the methods, low transfer to our markets.
