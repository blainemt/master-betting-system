# Exp 236 SPEC (hash-locked in exp236_SHA256.txt BEFORE computing): IDEA-308 specification curve for the exp233 veto
Paper only. Script exp236_speccurve.py (`score`). Outputs exp236_speccurve_results.json/.md. Imports exp235_promoted_demoted.py helpers (set loading, opg) and exp233 collect()/grade() unchanged.
## Set
Exp 233 placed legs, leg date Nov 30-Dec 8 2026, settled via public GET; e = y - a - .07a(1-a) at the placement ask (cents).
## Factors: exactly 2 x 3 x 2 x 3 = 36 specs (no adjustment needed)
- p source: model_p | cal_p (placement-time; legs with that p missing are dropped for that spec).
- universe: U1 all placed legs with that p present | U2 legs with that p >= .80 | U3 legs with ask .80 <= a <= .99 (and p present).
- per-game rule: ALL legs | ONE per game (within each arm after classifying, per game the leg with smallest sha1("ticker|side")).
- gap: veto if p - ask >= 2pp | 3pp | 5pp. VETOED = veto true; KEPT = the rest of the universe.
## Per-spec statistic
KEPT minus VETOED mean e at ask (cents) with game-clustered bootstrap 95% CI (2000 draws, seed 20261209). A spec with fewer than 10 legs in either arm is UNDEFINED: it stays in the denominator (36) and counts as neither same-sign nor clearing 0. All 36 are reported with n per arm, games, date range, n_days.
## Summary and rule
share_same_sign = (# specs with KEPT-VETOED > 0, the exp233 veto direction) / 36. share_CI_gt0 = (# specs with CI lower > 0) / 36. Also report the opposite-sign share and the median diff. Reference spec = (model_p, U1, all legs, 3pp) = the exp233 veto as frozen.
VERDICT: the exp233 veto is FREEZE-WORTHY only if share_same_sign >= 75% AND share_CI_gt0 >= 25%; otherwise NOT freeze-worthy. Specs are heavily overlapping (same 6-day set), so shares are a robustness view, not independent evidence; stated in the report.
## m
36 cells (the 36 specs), added to the running m after Exp 235 (the exp233 in-sample cells are already in m and are not recounted).
