# Round 570 pre-registration correction (pre-fit, outcome-free) — look 2 `vig_skew` definition and the `nv_over` vs `po/(po+pu)` guard

**Written:** 2026-12-27 ~21:35 PT, after the light read-only extraction (`extract_meta.json`) and **before any model fit or any outcome metric**. Only outcome-free distributions and correlations with `p_raw`/`line` were inspected.

Two outcome-free structural facts from `extract_meta.json` require this pre-fit correction:

1. **Look 2 factor definition.** The PREREG definition `vig_skew = po − nv_over` has correlation **+0.9301 with `p_raw`**, because `overround = po + pu` is nearly constant in this panel (mean 1.06853, sd 0.00346, range 1.0375–1.1185) and `po ≈ nv_over · overround`, so the raw gap is almost a rescaling of `p_raw` and cannot cleanly test vig allocation alongside `logit(nv_over)`. **Amended look-2 factor (fixed before any fit):**
   `vig_skew = (po − nv_over) / (overround − 1) − nv_over`
   = the over side's share of the total bookmaker vig minus the proportional-vig benchmark share (`nv_over`). Under proportional vig the share equals `nv_over` and `vig_skew = 0`; positive means the over side carries more vig than proportional allocation, negative means the under side does. Outcome-free stats on all 73,943 rows: mean 8.64e-5, sd 0.000652, min −0.00965, median 1.13e-5, max +0.02196; correlation with `p_raw` **−0.0789**, with `line` +0.0580. The raw gap `po − nv_over` is retained as a descriptive-only column (`vig_raw_gap`) and is not a registered look.
   Looks 1 (`overround`) and 3 (`nbooks_all`) are unchanged: outcome-free correlations with `p_raw` are +0.0196 and +0.0183.
2. **Identity guard.** `nv_over` is not exactly `po/(po+pu)` (the marginal consensus medians `po`, `pu` vs the median per-book no-vig `nv_over`): max abs difference 0.00233, p99 1.4e-4, mean abs 2.7e-5. The PREREG guard `nv_over == po/(po+pu)` within 1e-6 is therefore **relaxed to max abs diff < 0.01**, and the exact diffs are recorded in `extract_meta.json`. `nv_over` stays the baseline probability exactly as in rounds 560–569.

No outcome was opened and no model was fitted before this correction. Registered looks remain 3 under `nba_vig_structure_calib_fs_wf_2023_2026`; folds, models, inference (game-cluster bootstrap seed 20261270 + look index 1/2/3, 2,000 replicates, Holm α = 0.05) and the shape criterion are unchanged.
