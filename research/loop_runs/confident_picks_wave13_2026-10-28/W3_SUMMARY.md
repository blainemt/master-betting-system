# Wave13 W3 — joint filter calibration

The ≥89% historical hit-rate claim is **not supported** for either NBA or NHL. No graded contract has all four numeric and captured-role conditions. This is absence of validating evidence, not proof that the true rate is below 89%.

- NBA lists: numeric joint 19/22; all 22 lack strict starter/confirmed-lineup evidence. Live v1: numeric joint 9/10; nine are team markets, one lacks role evidence. Confirmed cohort: 0.
- NHL: no numeric joint passes; confirmed cohort: 0.
- All available database captures/grades were read without a calendar cutoff, plus local live scans/finals and archived real Kalshi outcomes. Binary database event nights span October 20–23, 2026. Sources overlap and stay separate; no pooled trials. Forty-five conflicting list contracts were excluded; pick-log conflicts: zero.

`JOINT_CAL.md` explains the filter, per-league/source/timing counts and limitations. `research/cal89/wave13_joint.json` retains captures, coverage, grade inventory, role exclusions, hit rates and Wilson intervals. Confirmed-starter filtering applies to player props; team markets cannot supply starter evidence. No role evidence is inferred from final boxes.

Validation: `python3 -m research.cal89.wave13_joint`; `python3 -m pytest -q tests/test_cal89_wave13.py tests/test_cal89_wave11.py` — 9 passed. Tests cover boundaries, missing/nonboolean role evidence, ungraded exclusion, empty cohorts, league/source/timing separation, invalid numerics, and the confidence-bound support rule.

Research/tests only. No production threshold edits. No push.
