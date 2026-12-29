# MR-44 PREREG — registry recert audit + market-rated / model-veto candidate (paper only)
Wed Dec 9 2026, written before any scoring in this folder. Model Researcher.

## Part 1 audit (no outcomes involved)
- Read registry.py / README / snapshot.json; run `probe_gate_dec09.py` (read-only build, master.db mode=ro, no freeze) against live v3,
  an in-memory v3 clone with a fresh window, the clone plus a certificate entry, and a synthetic fully-scoped row.
- Certify only if a release admits rows through the registry's own code with no edits to gate code, thresholds or dates.

## Candidate MKT-VETO-1 (spec only; scored on existing graded legs, NOT prospective)
- Rating probability = side ask at placement/tracker capture. Model may only veto: drop leg if model_p < ask − 0.03 (primary, V3).
  Secondary V5: model_p < ask − 0.05. No fitting; thresholds fixed here.
- Data: the MR-42 pooled set (`mr42_lib.pooled()` + `elig()`), graded legs with model_p and ask (leg_grades + tracker), sept–Dec 8.
- Metrics: hit − ask, fee-adjusted return y − ask − 0.07·ask·(1−ask), Brier (ask vs model_p).
- Inference: game-clustered bootstrap, 2000 draws, seed 20261203. Holm over {V3 vetoed−kept hit−ask, V5 vetoed−kept hit−ask}.
- Veto adds value only if vetoed − kept hit − ask has CI upper < 0 after Holm. Ask calibration reported as hit − ask with CI (all, ask ≥ .80).
- Even a pass cannot certify: the registry has no acceptance path (see REPORT). It would only justify a prospective prereg.

## Part 2 (IDEA-299)
- Read git history of data/iteration/cal_blend_v1.json. If live was set False for a measured gate failure, report it and stop (no replay).
