# New place_combo per-leg gate passes legs with no edge; cal_p is biased up on exactly the legs it passes

Date: 2026-12-01 (Pass 9, ~10:40 AM PT America/Los_Angeles). Owner: Bet Placer (gate), Model Researcher / Codex Manager (alt_ladder leg_prob w). Confidence: **moderate** (in-sample-ish paper data, CIs span 0 on EV; the cal_p bias is consistent across train/OOS halves and leagues).

## Claim
scripts/place_combo.py (9686a7f08) gates each leg with engine.alt_ladder.cal_prob: for nba/nhl props cal_p = w*model + (1-w)*ask (w = 0.13 NBA, 0.35 NHL; w = 0 for NFL and all game lines, so those can never pass). The per-leg rule cal_p >= ask + fee + $0.01 therefore admits a NBA prop only when model - ask >= ~0.15 and an NHL prop when model - ask >= ~0.055. w was fit on all legs (slates < Nov 9), not on the selected tail. Exp 80 already showed the top-edge tercile is ~8 pts overconfident. Selecting on the blend's edge re-imports that winner's curse into cal_p, and the ticket rule Pi(cal_p) x contracts / all-in >= 1.05 multiplies the bias across legs.

## Evidence (re-derived, read-only, copies in /workspace/scratch/blindspots_2026-12-01/p9/)
Data: the same 62,442 graded non-void paper-trial legs Exp 80 uses (data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades_*.json.gz, 11-06..11-28). The rule was applied with the repo's own cal_prob, kalshi_taker_fee and placer_gate.MARGIN = 0.01. Game-clustered bootstrap, 2,000 reps.

| Set | n | games | hit | cal_p | ask | hit - cal_p | EV/contract (y - ask - fee), 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|
| All legs | 62,442 | 279 | .4476 | .4604 | .4628 | -1.28 pts | -2.79c [-2.90, -2.68] |
| **Gate-pass** | **856** | 210 | .4241 | .4584 | .4272 | **-3.43 pts** | **-1.70c [-5.50, +1.80]** |
| pass NBA | 511 | 117 | .2896 | .3379 | .3081 | -4.83 pts | -3.21c [-7.67, +1.06] |
| pass NHL | 345 | 93 | .6232 | .6368 | .6036 | -1.36 pts | +0.54c [-5.41, +6.45] |
| pass 11-21..11-28 | 458 | 99 | .4825 | .5073 | .4749 | -2.47 pts | -0.64c [-4.64, +3.57] |
| pass 11-06..11-20 | 398 | 111 | .3568 | .4022 | .3723 | -4.54 pts | -2.91c [-8.84, +3.12] |
| pass, ask >= .50 | 309 | 128 | .7055 | .7068 | .6747 | -0.13 pts | +1.64c [-3.39, +6.74] |

Read: 1.4% of legs pass. As a group they hit below their own ask (42.4% vs 42.7%), so there's no measured edge. cal_p overstates the hit rate by 3.4 pts, mostly in sub-50c NBA props (4.8 pts, about 16% relative at a 0.30 hit rate). Only the ask >= .50 subset is calibrated, and its edge CI still spans 0.

Exp 80 check (survives): 87.9% of its rows are mirror legs (both sides of a ticker on the same day). Recomputed one side at a time, OOS T3 y - p_model is -9.65 pts on YES (n 3,292) and -7.71 pts on NO (n 6,007). The shortfall isn't a mirror artifact.

## Money at stake
Every future combo through place_combo, since it's now the mandated entry point. The QUOTE_EV_CHECK showed none of the 18 historical tickets clear 1.05 at the real quote, so the gate is strict in practice. Any ticket that does clear it, though, will tend to be built from sub-50c NBA props whose cal_p is inflated: about 5% relative per leg, compounding to about 30% on a 7-leg product. That's enough to turn a true ~0.8x ticket into an apparent 1.05x. Bankroll today is about $6.34, so the dollar exposure is small now but scales with every stake.

## Reproduction
python3 /workspace/scratch/blindspots_2026-12-01/p9/load.py && python3 /workspace/scratch/blindspots_2026-12-01/p9/gate.py (run from repo root). mirror.py covers the Exp 80 check.

## Concrete test (Bet Placer + Model Researcher)
1. Fit a selected-set w: refit w on legs that already pass the gate at the current w (train < 11-21), then evaluate the hit - cal_p shortfall on 11-21..11-28. Pass condition: |hit - cal_p| CI includes 0 on gate-passing legs.
2. Until then, add one line to place_combo: refuse legs with ask < 0.50, or use cal_p = ask for any leg whose model - ask exceeds the train T3 cut. Then rerun tests/test_place_combo.py.
3. Report the gate-pass EV table above per week as part of the daily calibration monitor (still frozen on Nov 5 files, per pass 8 and R922).

