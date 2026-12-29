# PREREG_ensemble.md

Paper only. Written 2026-11-30 PT, before any outcome scoring in this folder. One declared look. No production change.

## Question

Do stacking weights that combine the model probability, the market ask (as a prior), and frozen R_prod, fitted on a training window, beat both the ask and frozen R_prod on a later window, on real timed Kalshi asks?

## Relationship to shrinkage

A two-component stack of (model_p, ask) is the same family as `PREREG_shrinkage.md` S-lin / S-logit. This file still runs, but it is not independent evidence. Multiplicity is counted across both files: any "survivor" that is only a reparametrization of a shrinkage look is the same look, not a second one.

## Equations

Let `m_i` be model_p after the frozen 0.95 cap (missing or >=0.95 → treat m as missing; in the stack, drop the model component for that row and renormalize, or replace m with ask; pre-register replacement by ask so the row stays complete).

E1 (probability simplex, market prior as a component):

```
p = w_m * m + w_a * ask + w_r * R_prod
w_m, w_a, w_r >= 0,  w_m + w_a + w_r = 1
```

Fit by minimizing train log loss on the simplex (grid in steps of 0.05 on each weight that sums to 1: 21*22/2 = 231 points, a fixed finite grid, no adaptive search).

E2 (logit stack with intercept, market as prior):

```
logit(p) = α + β_m * logit(m) + β_a * logit(ask)
```

`R_prod` is omitted here because it is a linear function of m and ask in probability space and would be nearly collinear on the logit scale. Fit by maximum likelihood on train (unconstrained α, β; no regularization). This is effectively S-logit plus an intercept, and is counted as overlapping shrinkage S3. If `|corr(logit(m), logit(ask))| > 0.995` on train, mark E2 unstable and do not promote it.

## Windows

Same split: train 2026-11-06..2026-11-21, eval 2026-11-22..2026-11-27, barred Nov 28-29. Eval 6 days: no promotion.

## Sample

Same `k_legs` complete rows as shrinkage: 59,874 legs excluding barred, 261 games, timed asks, ask max 0.90. Train 38,708; eval 21,166.

## Metrics

Eval log loss and Brier versus ask and versus R_prod, game-clustered bootstrap B=2000, seed 20261136, 95% CI. Hit minus ask by the same bands as the shrinkage prereg, reported not used to pick.

Survive: E1 (the only non-overlapping look) has both log loss and Brier 95% CIs vs ask and vs R_prod entirely below 0, n_ask>0, and weights were locked on train. E2 cannot independently survive; it is reported as a shrinkage overlap. Promotion blocked by n_days<14.

Kill: otherwise. Expect most (probably all) to fail the "beat the ask" test, because R_prod already sits near the ask.

## Multiplicity

E1 is one new look. E2 is not a new look relative to shrinkage S3/S4 (report, do not double-count). No extra grids.

## Hard rules

Same as the other preregs in this folder.
