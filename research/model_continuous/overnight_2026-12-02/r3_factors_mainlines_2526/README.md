# R3 — rest / back-to-back / home / pace / blowout coefficients conditional on the Kalshi ask, NBA/NHL main lines 2025-26 (paper only)

PREREG `PREREG.md` (commit 655b9137f, before scoring). Scorer `score.py`; output `out/results.csv` (68 statistics, Holm). Same rows and split as R1 (YES sides only). Looks: 68 registered on `r1_kx_mainlines_2526_*`.
Extends the CBB rest/form/travel round and the leg-grid feature cells (pace, blowout, home, b2b) to NBA/NHL main lines, on a fresh sample.

## Result: no factor is real-and-unpriced (high confidence)
Coefficient g on the factor in y ~ logit(ask) + factor (train, game-bootstrap 95% CI) | TEST dBrier (factor minus ask-only) | edge r on TEST:
| cell | g [CI] | TEST dBrier [CI] | edge r c/$1 (n) |
|---|---|---|---|
| NBA ML rest_diff | -0.12 [-0.34, +0.09] | +0.0000 [-0.0017, +0.0017] | -5.0 [-8.7, -1.2] (418) |
| NBA ML b2b_diff | +0.13 [-0.25, +0.51] | -0.0003 [-0.0014, +0.0007] | -5.6 [-9.3, -1.8] (417) |
| NBA ML home | +0.17 [-0.20, +0.53] | +0.0007 [-0.0005, +0.0019] | -4.3 [-7.9, -0.6] (423) |
| NBA spread rest/b2b/home | -0.02 / -0.04 / +0.08 (all CIs include 0) | ~0 | n <= 4 (non-evidence) |
| NHL ML rest_diff / b2b_diff / home | +0.02 / -0.29 [-0.65, +0.05] / +0.03 | ~0; b2b +0.0021 (worse) | -1.6 / -3.0 / -2.5 (CIs include 0) |
| NHL spread rest/b2b/home | +0.01 / -0.17 / +0.08 | ~0 | +0.4 / -1.2 / +0.6 (include 0) |
| NBA total b2b_count | -0.18 [-0.44, +0.08] | **+0.0023 [+0.0010, +0.0037] worse** (Holm 0.04) | n=0 |
| NBA total abs_margin (blowout) | +0.014 per pt [-0.014, +0.044] | -0.0002 | n=5 (non-evidence) |
| NBA total pace_z | -0.12 [-0.29, +0.04] | +0.0010 | -5.4 [-14.9, +3.9] (356) |
| NHL total b2b_count | -0.24 [-0.47, +0.005] | +0.0004 | -0.8 (944) |
| NHL total abs_margin | -0.07 [-0.51, +0.37] | -0.0000 | +0.2 (451) |
No g CI excludes 0; no factor improves TEST Brier or log loss; every factor-selected edge with n >= 30 is <= +0.6c and mostly negative. The market already prices rest, back-to-backs, home, pace and blowout risk on main lines (or the effects are below detection at ~600 test games). Holm p of 0 on n <= 4 edge cells is a degenerate-bootstrap artifact.
Confidence: **high** nothing to promote; **moderate** that these factors are fully priced (coefficient CIs allow ~±0.3 logit, about ±5 pts at p=0.5).
