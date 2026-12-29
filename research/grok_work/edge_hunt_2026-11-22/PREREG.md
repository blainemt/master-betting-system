# Edge-hunt preregistrations (frozen Sun Nov 22 2026, 11:10 AM PT, before any of the cohorts below start)
Paper only. No orders, no RFQs. Grader: grade_forward.py (Kalshi public settlement; ESPN public box scores). Deletes nothing.

## P1 — NFL "floor-fail" longshot NO (lead from ladder_calib.py retro scan)
Retro (last pregame Kalshi quote <=6h before kickoff, Oct 28–Nov 21, cost = ask + 0.07*P*(1-P)):
- NO at 10–30c on rungs where YES is the favorite: discovery (<Nov 13) 10–20c n=230 hit 20.9% vs ask 15.4% (ROI +28.2%), 20–30c n=324 hit 28.4% vs 24.4% (ROI +10.5%);
  holdout (Nov 13–21) 10–20c n=225 hit 17.8% vs ask 15.0% (ROI +11.6%), 20–30c n=297 hit 27.9% vs 24.5% (ROI +8.4%).
- Mirror: YES "floors" at 75%+ ask are overpriced: n=999, hit 79.2% vs ask 83.1%, ROI −5.8% (z −3.8). Avoid them on tickets.
Forward cohort: every NFL Kalshi player-prop / SPREAD / TOTAL ladder ticker with kickoff >= 2026-11-22T21:00Z through 2026-12-08,
last pregame quote within 6h of kickoff, NO ask in [0.10, 0.30). One leg per ticker. Hypothesis: hit rate > cost.
Go rule: n >= 200 AND ROI at ask+fee > 0 AND one-sided 90% lower bound of (hit − cost) > 0 with player-game clustered SE.
Diagnostics to log (not part of go rule): share of NO hits from inactive/DNP players (possible settlement quirk), displayed size.

## P2 — NFL sacks model vs Dabble no-vig (sacks_model.py; walk-forward 2025–26 calibration n=16,285, Brier 0.091,
model>=85% bucket predicted 94.1% vs hit 94.6%)
Forward cohort: legs frozen in sacks_forward_20261122_1108.json (1:05 PM PT and later kickoffs) plus later frozen files whose
frozen time precedes kickoff. Test A: legs with model_less − dabble_novig >= 5pp hit more often than dabble no-vig implies
(mean hit − mean novig > 0). Test B: model Brier < no-vig Brier on all frozen legs.
Go rule (A): n >= 100 legs, one-sided 90% lower bound of (hit − novig) > 0, then re-check against the actual Dabble payout table.

## P3 — NFL 75%+ eligible legs (parent-reported 56/59, ~+9.9% ROI at ask; retro, not reproduced here)
The market-only baseline above shows NO-side 75–99c legs at −0.8% ROI (n=4,543) and YES floors at −5.8%, so any edge must come
from the model's selection. Codex: reproduce 56/59 with model probabilities and forward-test it on the same forward window as P1.
