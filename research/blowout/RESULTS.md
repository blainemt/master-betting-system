# Blowout minutes results

Decision: OFF. Not evaluable, rather than evidence of no effect.

Cached graded NBA props inspected: 115,238; eligible served-path rows: 0; held-out games: 0. Two variants, four metric hypotheses registered; BH rejections: 0. Bootstrap replicates executed: 0. Log-loss and Brier (baseline and adjusted): unavailable. No p-values assigned to untestable hypotheses.

All four accuracy-audit scored panels were inspected read-only; hashes, dates and missing fields are in RESULTS.json. They contain C1/C2 research forecasts, historical opportunity and starter features but no reproducible served PMF / earlier calibration or joined pregame closing home spread and projected-minute provenance. Actual starter and opportunity cannot substitute for pregame forecasts. The existing audit documents prior exposure and incumbent calibration contamination. Normal SD remains the preregistered 12-point heuristic, not an estimated fit.

The pre-registered eligibility gate failed before outcome comparisons; no valid bootstrap or FDR promotion is possible. Recover archived point-in-time served distributions, calibration artifacts, pregame lineup/minutes and matching main closing spreads before a new frozen test. No Odds API requests were made.

Shipped independently: NBA P(15+) / High display, cached main-line provenance, and always-on high-risk parlay exclusion. Missing risk displays unknown. NHL unchanged. Minutes adjustment is wired before daily distribution export, hence before runtime calibrated probability and chance-of-playing multiplication, but remains disabled. It scales the existing stat forecast by adjusted / baseline projected minutes and requires an explicit earlier lineup role.

Reproduce: `python3 -m research.blowout.evaluate`.

Verification: full pytest suite: **561 passed, 16 subtests passed**, zero failures (50.50 seconds). Eight focused blowout tests cover normal tails, missing inputs, pregame provenance, opt-in mean scaling through calibration, NBA-only portfolio exclusion, and disabled UI selection. `git diff --check` passed.
