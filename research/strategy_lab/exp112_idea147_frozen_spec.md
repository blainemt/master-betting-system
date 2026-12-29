# Exp 112 — IDEA-147 frozen confirmatory look (exploratory spec, not a formal prereg)

Frozen: 2026-12-02 12:12 AM PT (America/Los_Angeles).
Renumbered 2026-12-02 ~12:25 AM PT from Exp 109 → Exp 112 because Exp 109 was already used for IDEA-149 (`b3aa0c54e`) before this freeze was committed.
Status: FROZEN / not yet scoreable. Exploratory / unregistered (8 formal preregs remain open; this is **not** entered in the formal prereg registry). Paper only. No builder or placer change. No rule is adopted from this document.

## What is frozen

- Script (byte-identical snapshot): `research/strategy_lab/exp112_idea147_frozen_overlap.py`
- Origin script: `research/strategy_lab/exp108_idea145_overlap.py` (Exp 108 / IDEA-145)
- Origin commit of that script: `dc2d386901433231baebafef6d2cebfd9372deea`
- Git blob: `a7da9744e04d72a5dacc2e586c0a8742bfd9a007`
- SHA-256: `5af05fda22d744a541f907db265392562444ac3c926a4b24603bfb53f15e76f9`
- RNG seed: **145** (same as Exp 108)
- Do **not** re-pick shape, ask band, leg count, overlap definition, matching tolerance, or seed.

## Single look

- Window: 14 new **included** nights starting 2026-12-02 (America/Los_Angeles).
- An included night is one that passes the frozen Exp 108 construction gates (eligible NBA/NHL legs in the frozen ask/model_p bands, ≥9 eligible games, overlap vs disjoint sets matched to EV_TOL=0.10). Nights that fail those gates are skipped and do not count toward the 14.
- Score exactly once, after the 14th included night is graded. No interim peeks, no shape retunes, no seed changes.
- Nov 28-29 outcomes are not used to pick or retune anything. The original Exp 108 Nov 6-27 window is closed and is not re-analyzed here.

## Frozen metric (identical to Exp 108)

- Equalization: `eq_EV = prod(model_p) / prod(ask)` on each 6-leg ticket (cal_p was not on paper-trial graded legs at freeze time; if cal_p later appears on the new nights' grades, still use the frozen eq_EV definition for the confirmatory look so the test stays comparable).
- Shape: 6-leg tickets, 2 legs per game, 3 games per ticket, K=3 tickets.
- Overlap arm: 2-game core + 3 unique thirds (every pair shares exactly 2 games).
- Disjoint arm: 9 distinct games, 3 triples.
- Metric: P(at least one ticket hits), disjoint vs overlap, at matched eq_EV.
- Inference: night-clustered bootstrap, B=5000, seed=145, 95% percentile CI on ΔP = P_disjoint − P_overlap and on relative gain (P_disjoint − P_overlap) / P_overlap.
- A hard max-1-shared-game rule is **not** adopted from Exp 108 and is **not** adopted from this freeze. Exp 108 CI already includes 0: ΔP [0.00, 0.50], relative gain [0.00, 1.33]. This look may only be scored against the same predeclared bar (relative gain ≥ 0.20 **and** the night-clustered CI excluding 0, n_days ≥ 14). Even a future pass does not rewrite Exp 108.

## Paper-only candidate tiebreak (not a hard rule, not a shape change)

If two otherwise eligible ticket sets (or two tickets inside a slate) differ by less than **0.01 in cal_EV** (or, if cal_EV is missing, in the frozen eq_EV), a fewer-shared-games preference may be recorded as a **paper-only candidate tiebreak**. It is not a standing construction rule, not a hard max-1-shared-game constraint, and must not be used to retune the frozen overlap-vs-disjoint look. At most, after the 14-night look is scored, this tiebreak may be described as a separate exploratory note.

## IDEA-56

The eventual verdict must print date_min, date_max, n_days, n_games on the 14 included nights. n_days < 14 = TOO SHORT (should not happen if the look waits for 14 included nights). If fewer than 14 includable nights exist when this spec is next opened, the look stays unscored.

## Current state at freeze

It is 2026-12-02 12:12 AM PT. Night Dec 2 has not been graded. Included-night count toward the 14: 0. Verdict today: **FROZEN / NOT YET SCOREABLE**.

---
## Addendum 2026-12-02 7:40 AM PT (Blindspots pass 30; no change to the frozen rule)
Paper-trial leg_grades written after 524a0cac8 (6:34 AM PT) may carry saturated model_p served as 0.99/0.01, which passes the frozen band 0.001<model_p<0.999. The frozen script and hash are untouched. At the single look, report as a SENSITIVITY row (not the verdict) the same overlap result with every leg dropped where model_p_raw>=0.999 or <=0.001 (or, if the grade lacks model_p_raw, model_p exactly 0.99 or 0.01), plus the count of such legs in the eligible set. If the primary and sensitivity verdicts differ, the look is reported as saturation-sensitive.
Exp 119 (UNSCOREABLE) and Exps 103/113/118/120 do not read the 7:08 AM k_legs rebuild for any verdict. Exp 93 and 43 used earlier k_legs; their numbers are unchanged and were not re-run.
