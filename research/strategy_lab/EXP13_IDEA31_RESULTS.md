# Exp 13: IDEA-2026-11-29-31, market-anchored blend logit(p) = a·logit(devig) + b·logit(model) + c (PAPER / RESEARCH ONLY)

Script: `exp13_idea31_blend.py`. Output: `exp13_idea31_results.json`.

Method:
- The fit is a hand-written Newton-Raphson MLE, because statsmodels is not installed.
- SEs are game-cluster sandwich SEs.
- The universe is the same as Exp 10/11 (n = 25,805). The test unit is the favourite side.
- Train covers dates ≤ Nov 20. Test covers Nov 21–27.
- Test-set CIs come from a 2,000-draw game-clustered bootstrap of the paired loss difference.
- The asks are the ~11 AM PT build snapshot, not the closing price.

## Verdict: KILL (moderate-high confidence for NBA and pooled; NFL and NHL are undetermined)

**Strongest counterargument first.**
- The test set has only 104 games over 7 nights. The pooled CI on the blend's gain over raw de-vig (log loss −0.00042, CI [−0.00103, +0.00017]) does not rule out a small real gain.
- NFL gives the model its largest weight (b = 0.19, naive LR 9.3). But NFL has only 5 training games and 9 test games, so "the model adds nothing in NFL" is **not shown**. It is simply unmeasured.
- NHL's blend does beat raw de-vig out of sample.

Why it is still a KILL:
- The NHL gain is entirely recalibration of de-vig (a = 1.19 in the de-vig-only fit). Blend minus de-vig_fit in NHL is −0.00021, CI [−0.00134, +0.00092].
- Nowhere does the blend beat the raw ask out of sample with a CI below zero.

## Results (test set Nov 21–27; a negative difference means the blend is better)

| sport | train / test n (test games) | b (model coefficient), cluster 95% CI | blend − devig_raw LL [CI] | blend − devig_fit LL [CI] | blend − ask_raw LL [CI] | nights blend beats devig |
|---|---|---|---|---|---|---|
| ALL | 15,719 / 10,086 (104) | 0.0249 [−0.0713, +0.1212]; a = 1.0202; implied model weight 0.024; naive LR 1.30 | −0.00042 [−0.00103, +0.00017] | −0.00018 [−0.00062, +0.00019] | +0.00028 [−0.00077, +0.00146] | 2 / 7 |
| NBA | 12,843 / 7,367 (45) | 0.0016 [−0.0943, +0.0975]; LR 0.005 | −0.00017 [−0.00071, +0.00041] | −0.00001 [−0.00005, +0.00002] | +0.00062 [−0.00064, +0.00209] | 3 / 6 |
| NFL | 724 / 1,195 (9; 5 train games) | 0.1889 [−0.2194, +0.5972]; a = 0.7813; implied weight 0.195; naive LR 9.28 | +0.0014 [−0.0114, +0.0128] | +0.00137 [−0.01049, +0.01138] | +0.00114 [−0.01277, +0.01412] | 1 / 5 |
| NHL | 2,152 / 1,524 (50) | 0.1529 [−0.5597, +0.8655]; LR 0.43 | **−0.00328 [−0.00585, −0.00055]** (Brier −0.00115 [−0.00222, −0.00008]) | −0.00021 [−0.00134, +0.00092] | −0.00228 [−0.00554, +0.00103] | 5 / 6 |

ALL, test-set log loss by predictor:

| predictor | test log loss |
|---|---|
| ask_raw | 0.56806 |
| blend | 0.56834 |
| devig_fit | 0.56851 |
| devig_raw | 0.56875 |
| model_fit | 0.58873 |
| model_raw | 0.60267 |

The model on its own is clearly worse than the market:
- ALL: model_fit − devig_raw = +0.01998 [+0.01191, +0.03019].
- NBA: +0.01897 [+0.01027, +0.03041].

Band check:
- On de-vig ≥ .75, blend hit − p is +0.37 pts, against +1.27 for de-vig.
- On model ≥ .75 legs, blend − ask LL is +0.00229 [+0.00049, +0.00408]. In other words, the blend is significantly worse than the raw ask on exactly the legs our model likes.

## Ideas Bot claims
- Ideas Bot said b ≈ 0. **Replicated** for ALL and NBA.
- For NFL it is **not confirmed and not refuted**: the CI is −0.22 to +0.60.

## Same-model check for IDEA-28 (cheap check; NOT scored)
- Question: are the prereg `paper_model_p` values on the 78 NFL yard legs the same model as the paper-trial NFL model_p?
- Both data/predictions/nfl_2026-11-29.json (the file the paper trial freezes) and nfl_2026-11-29_v4.json report model_version `nfl-p0-cv-selected`.
- Their quantiles are **identical for all 78 legs**.
- 1 − P(X ≥ line − 0.5) taken from the 99 quantiles reproduces paper_model_p **exactly on 78/78** legs, from either file.
- So it is the same model the paper trial grades. No legs were graded.

## Effect on real bet construction
**None.** Do not blend the model into the price, and do not apply any shrink. FITTED_MARKUP is untouched.
