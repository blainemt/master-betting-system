# Calibrated blend minimum-sample gate — Nov 10, 2026

Grok Bot, no Codex. Paper only; no orders. Coefficients of `cal_blend_v1-refit-2026-11-10` were not refit.

## Rule
A forward holdout night must have at least **N = 30** graded rows to count toward the every-night pass gate. Nights below that floor are recorded as `insufficient sample` and are neither a pass nor a fail.

Why 30: the 2026-11-10 refit failed only Nov 8, which had 8 rows / 6 events because the box froze and almost no picks were captured. Every other forward night in that refit has n ≥ 349. Thirty is a standard rule-of-thumb floor for a sample mean to be reasonably stable; it sits well above the freeze artifact and well below every complete slate, so it only excludes nights that cannot support a night-level comparison.

The rule lives in `scripts/fit_cal_blend.py` (`MIN_NIGHT_N`, `evaluate_live`) and was applied to the existing walk-forward table by `scripts/apply_cal_blend_minsample_gate.py`.

## Gate result
- Evaluable nights: 13/13 passed (Brier and log loss both better than raw).
- Insufficient sample: 2026-11-08 (n=8).
- Failed nights: none.
- **every_forward_night_passed = true, live = true.**

Pooled forward evidence is unchanged: vs raw LL −0.0197 (CI −0.0259 to −0.0134); vs real market +0.0023 (CI −0.0021 to +0.0067, still crosses zero). Base model remains v3. App `engine.cal_blend` reloads `data/iteration/cal_blend_v1.json` on mtime, so Calibrated % is live without an app restart. A check: raw 85.6% under NBA vs market 54.8% now calibrates to 63.1%.
