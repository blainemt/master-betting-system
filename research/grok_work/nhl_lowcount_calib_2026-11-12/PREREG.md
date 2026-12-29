# NHL low-count under recalibration — pre-registration (written 2026-11-12 ~20:55 PT, before fitting or looking at test-period calibration)
Motivation: Dabble NHL "Less 0.5 points" legs went 2/5 on Nov 12 vs ~68% market; low-count unders may be overconfident.
Data: served NHL forecasts data/predictions/nhl_DATE.json (model nhl-p0-cv-selected, top-level 'pmf'), outcomes data/raw/nhl_box; leak guard
generated < game startTimeUTC (build.py → rows.json). Skaters who played only.
Targets (Dabble/Kalshi alt lines): P(points=0), P(points<=1), P(SOG<=1), P(SOG<=2), P(SOG<=3).
Method: per target, Platt recalibration logit(q)=a+b*logit(p) fit by max likelihood on TRAIN dates <= 2026-11-04 only.
TEST: dates 2026-11-05..2026-11-11 (later dates appended as a 2nd confirm when boxes land). No refits on test.
Primary: pooled over the 5 targets, LL(recal) - LL(current) on TEST, game-cluster bootstrap (2000, seed 7), success iff CI upper < 0.
Promote (to the serving recommendation, not auto-applied) only on success; also report per-target and calibration-by-bucket for P(points=0).
Paper only; no bets.
