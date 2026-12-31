# Round 615 PREREG correction — leakage guard for `look1_rank_gap`

**Written:** 2026-12-30 ~16:15 PT, after the first off-box scoring run aborted at the pre-registered leakage guard and **before any look result (Brier, log-loss, CI, p-value, fold or coefficient) was computed or seen**. The worker's `main()` asserts all three leakage guards before the looks loop; it stopped on the first factor with `AssertionError: ('rank_gap', 0.2711057948996435, 0.25)`. No look was run and no outcome-look metric exists yet.

## What happened

- The pre-registered guard in `PREREG.md` was: pooled `|corr(factor, y)| < 0.25` for each of the three factors, to catch accidental outcome encoding.
- The already-completed outcome join (which is needed before the guard assertion) gave two **counts only**: 2,592 matched events pre-dedupe → 2 duplicates dropped → 2,590 panel events, 0 ties dropped, `y` ones 1,597; and the guard value for `look1_rank_gap` was `|corr(rank_gap, y)| = 0.271106`.
- Cause: `rank_gap` is the pregame AP poll rank advantage of the home team. Poll ranking is genuine **pregame** strength information; a 0.27 correlation with the home-win outcome is expected and is **not** outcome leakage. Unlike the near-constant spread proxy flags of round 614 (whose correlations were 0.004–0.030), a strength covariate naturally tracks the outcome.

## Correction (pre-registered now, before any look result)

1. **Look definition unchanged:** `look1_rank_gap` remains `rank_gap = ((away_rank if present else 26) − (home_rank if present else 26)) / 10.0` from the matched schedule row's `home_rank`/`away_rank` columns (pregame poll metadata, never scores). Looks, folds, seeds, bootstrap draws, Holm family of 3, shape criterion and paper-only status are **unchanged**.
2. **Guard for `look1_rank_gap` replaced** by a two-part pregame-only guard:
   - (a) **Source trace:** `rank_gap` is built only from `home_rank`/`away_rank` of `ncaaf_schedule_outcomes_615.parquet` (which are the lake schedule's pregame poll columns); the worker code never reads `home_points`/`away_points` to build any factor. Asserted by the independent verifier by recomputing `rank_gap` from those two metadata columns and confirming exact equality for all panel rows.
   - (b) **Pregame-consistency check (outcome-free):** `corr(rank_gap, logit(p_close)) > 0.05` — a legitimate pregame strength factor must be positively reflected in the pregame closing line, with the sign in the expected direction. (Computed from `p_close` and `rank_gap` only, no `y`.)
   - (c) **Sanity cap:** `|corr(rank_gap, y)| < 0.40` (replaces 0.25 only for this look).
3. **Guards unchanged at 0.25** for `look2_rest_diff` and `look3_early_season` (both are schedule-metadata factors not expected to track outcome strongly); if either aborts, that look stops scoring and will be disclosed, not patched after seeing results.

Disclosed limitation: this is a post-hoc correction of an audit threshold after the guard tripped, made with zero look results seen. The full audit trail (failed run log `agent37_run/000/logs/stderr.log`, this correction, the corrected worker rerun, and the independent verifier) is kept in `research/model_continuous/round_615/`.
