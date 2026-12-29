# Round 537 — Pre-registration correction (dispersion-MLE bug fix)

**Date:** 2026-12-26 PT
**Corrected sample id:** `nfl_count_decomp_altline_fs_wf_2023_2025_fix` (3 looks)

## What happened

The first execution of `score_round537.py` (sample id `nfl_count_decomp_altline_fs_wf_2023_2025`) registered three looks in `LOOK_LEDGER.jsonl` before a code bug in the training dispersion fit was noticed.

- **Bug:** in `fit_r_market`, `scipy.stats.nbinom.logpmf` underflows to `-inf` for a handful of extreme yardage outcomes (21 rows of `player_reception_yds`, 39 rows of `player_rush_yds` in 2023). The guard `if not np.all(np.isfinite(ll)): return 1e12` then returned a flat penalty for every dispersion `r`, so `minimize_scalar` returned the boundary `r = 499.9967` with `train_ll = -1e12` for both yardage markets. Those markets' NB predictions were therefore invalid. The `player_receptions` fit was **unaffected** (`r = 17.4676`, finite `train_ll = -3771.30`), and its registered look was valid.

- **Void old-id rows:** the three rows under `nfl_count_decomp_altline_fs_wf_2023_2025` in `LOOK_LEDGER.jsonl` (two all-alt looks whose NB predictions included the broken yardage fit, plus the unaffected receptions-only look) are **void as registered looks** and must not be counted as looks. In particular the first-run all-alt values (`nb_vs_poisson_all_alt_dBrier = −0.000938`, `nb_vs_market_all_alt_dBrier = +0.015477`) are **invalid** and are not reported as results. The valid first-run receptions-only value (`+0.000783`, CI crossing 0) is reproduced in the corrected run and is the same look, not a second one.

## Correction (specification unchanged)

- `fit_r_market` now clips non-finite `logpmf` values to a fixed finite floor (`-700.0`) instead of returning a flat penalty. For the same rows the floor is constant across `r`, so it does not bias the argmax; the finite rows drive `r`.
- No other change: same panel, folds, anchor, baselines, look definitions, bootstrap seed (`20261237`), Holm procedure, and decision rule as `PREREG.md`.
- Corrected likelihood profiles confirm interior optima inside the pre-registered `[log 0.25, log 500]` bounds: `player_reception_yds` peaks near `r ≈ 1`, `player_rush_yds` near `r ≈ 2`, `player_receptions` near `r ≈ 17`.
- The corrected three looks are registered under the new sample id `nfl_count_decomp_altline_fs_wf_2023_2025_fix`.

This mirrors the round 531 `_leakfix` precedent: an invalid first execution is voided and the corrected fixed run is registered under a new sample id, with the correction written down.
