# Strategy Lab Exp 4 (cycle 1, Nov 28 2026): can any MARKET-ONLY formula beat the Kalshi ask out-of-sample?

PAPER ONLY. Read-only on the paper trial's frozen leg grades. Script `exp4_flb.py` -> `exp4_results.json` (about 20 s, seed 20261128).
Backlog: B-MKT-07 (favorite-longshot bias), B-MKT-09 (market-residual); v1 next-step #3 ("best model is ask minus a small constant").

## Design (fixed in the script docstring before scoring the test split)
- Rows: every graded side, YES and NO, with 0.02 <= frozen ask <= 0.98, from `data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades_*.json.gz`.
  - 59,874 sides over 18 nights (NBA 45,540, NHL 8,710, NFL 5,624).
- Chronological split by night, about 70/30: **train = Nov 6 to Nov 22 (13 nights, 42,998 sides); test = Nov 23 to Nov 27 (5 nights, 16,876 sides).**
- Bet = buy that side at its frozen ask plus Kalshi taker fee 0.07·a·(1−a) per contract. ROI per $1 staked.
- Rule A: buy every side in ask bands whose TRAIN ROI > 0. Rule B: isotonic ask→p fitted on train. Rule C: logistic on logit(ask) fitted on train. B and C bet a side only if recalibrated p > ask + fee.
- 95% CIs: bootstrap over test nights (cluster), 4,000 reps. **Only 5 test nights, so CIs are rough.**

## Results
**Every ask band lost money on train after fees.** So Rule A selects nothing.

| ask band | train n | train hit − ask | train ROI | test n | test hit − ask | test ROI |
|---|---:|---:|---:|---:|---:|---:|
| .02-.10 | 3,248 | −.0139 | −26.4% | 1,300 | −.0255 | −40.1% |
| .10-.20 | 5,969 | −.0120 | −13.9% | 2,354 | −.0254 | −22.8% |
| .20-.30 | 5,051 | −.0185 | −12.3% | 1,953 | −.0152 | −11.5% |
| .30-.40 | 4,505 | −.0168 | −9.2% | 1,754 | −.0274 | −12.3% |
| .40-.50 | 4,631 | −.0060 | −5.1% | 1,794 | −.0051 | −5.0% |
| .50-.60 | 4,375 | −.0156 | −5.9% | 1,708 | −.0148 | −5.8% |
| .60-.70 | 4,218 | −.0229 | −5.9% | 1,711 | −.0198 | −5.5% |
| .70-.80 | 4,581 | −.0080 | −2.8% | 1,790 | −.0169 | −3.9% |
| .80-.90 | 5,766 | −.0185 | −3.2% | 2,279 | −.0030 | −1.4% |
| .90-.95 | 654 | −.0254 | −3.5% | 233 | +.0013 | −0.6% |

- All sides, test: ROI **−11.2% [−13.0, −8.9]**. Train: −8.8%.
- The favorite-longshot shape is there: longshots lose the most and favorites the least. But **no band is positive after the fee** in train, and none is positive in test either.
- Recalibrated ask on test (Brier / log-loss; Δ vs raw ask, negative = better):
  - raw ask: .17530 / .52555
  - isotonic: .17523 / .52506; ΔBrier −.00007 [−.00025, +.00017]; Δlog-loss −.00049 [−.00086, −.00001]
  - logit-linear (intercept −0.0826, slope 1.004): .17506 / .52478; **ΔBrier −.00023 [−.00037, −.00009]**; Δlog-loss −.00078 [−.00109, −.00044]
  - So "ask minus a small constant" (about −2 points at ask .5) is a statistically better forecast than the raw ask. But the recalibrated p is **below ask + fee for every side**, so B and C place **0 bets**. A better forecast, no bet.
- Per sport (bands picked on train with ROI > 0 and n >= 100):
  - NBA: none. NFL: none.
  - NHL: bands .40-.50 and .70-.80, train ROI +2.0%. **Test: 468 bets, ROI +3.3% [−2.5, +15.9]** (4 test nights). Not significant; a lead only.
- Secondary, one-per-game parlays of plain favorites (ask .70-.90, highest ask first, product-of-asks price, combo fee, at most 10 per night):
  - k=3: train 130 parlays, 90 wins, ROI −3.75%. Test 40 parlays, 31 wins, **+8.05% [+1.8, +11.2]**.
  - k=5: train 130 parlays, 62 wins, ROI −16.4%. Test 30 parlays, 19 wins, **+10.1% [−13.1, +39.0]**.
  - Train was negative, so this is a sign flip over 5 nights, not a replicated edge. Pooled over all 18 nights, k=3 is about −1%. No RFQ haircut was applied. At the empirical ≤10-leg median fill ratio of 0.9365 (price ÷ 0.9365):
    - k=3: train −9.6%, test +1.5%.
    - k=5: train −21.5%, test +3.4%.

## Verdict
- **No market-only rule beats the ask out-of-sample after fees.** The recalibration result is real but tiny (0.13% of Brier). It points the wrong way for betting: favorites are slightly overpriced, so it says to bet less.
- Favorite parlays at k=3 to 5 are near break-even pre-haircut, and below it after the haircut. Their test-period gain followed a losing train period.
- Next: keep forward-logging the MKT-FAV arm (`c1_forward_paper.py`). Only an independent forward sample can confirm or kill the k=3 favorite sign flip and the NHL band lead.
