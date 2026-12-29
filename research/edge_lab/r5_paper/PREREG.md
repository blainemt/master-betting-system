# R5-03 prospective frozen PAPER replication

Registered before any new observation or outcome is read. Default OFF; research ledger only.
The adjacent frozen_model.json copies R5-03 candidate and nuisance coefficients, scaling,
and earlier-season training dates verbatim from results_r5.json. Never refit or retune.

Eligible games must start after this registration commit and have UTC game date >=2026-10-30.
Only certified regular-season NHL player_points half-integer modal contracts, >=2 valid
sportsbook books synchronized with the same player/event modal player_shots_on_goal quotes
at identical per-book timestamps. Use R5 latest-safe-book, modal-strike and paired-book
median no-vig conventions; latest quotes <=start-5min. Require live capture within five
minutes of the newest retained quote, all quotes <=capture<start. Missing identity,
regular-status, played grades, or synchrony means abstain, never inferred zero.

Candidate features: log(points_line+.5), log((SOG_line+.5)/(points_line+.5)),
logit(auxiliary median paired no-vig Over). Frozen train standardization, clip z to
[-5,5]; logit(p)=logit(target median paired no-vig)+intercept+z*coefficients.
Choose side maximizing p_side*d_median-1 (tie Over), require EV>=.03 and
abs(p-p0)>=.03. Replicate observed Under policy: record only if that exact selected
side is Under; never convert an Over selection to Under. Prices are lower observed
median actual decimal on each side at the original modal strike. One player/event,
first eligible capture, immutable forecast/price receipts, no historical backfill.
DNP/missing pending; confirmed void excluded. No live hooks or picks.

Run capture explicitly with --paper; otherwise disabled. Grade scans only already frozen
ledger entries against local completed regular-game boxes, on each newly graded date;
repeat runs are idempotent. Grades are separate from immutable entry receipts. Grade after
daily free box-cache refresh using `python3 research/edge_lab/r5_paper.py grade`.
No paid calls. New future observations must be frozen by capture before grading.

Stop new entries at first grading batch reaching BOTH >=200 settled bets and >=100 games;
one batch overshoot allowed. No interim inferential decisions. At that single review,
ROI>0 and logloss/Brier gain over frozen calibration must all have 95% lower CIs>0;
9,999 whole-game PCG64 draws, fixed seeds 20261030,31,32. Report raw-book comparisons
descriptively. Frozen all-eligible forecasts provide the proper-score cohort, not just
winning/selected bets. No independent close/live forecast means no live promotion even
if paper gates pass. Interim displays are descriptive only; no repeated significance
checks, extension, or unpausing without a new preregistration. Integrity faults stop capture.
