# PREREG — IDEA-97: NCAAB moneyline favourite 0.93-0.99 as filler instead of NBA/NHL 0.90-0.99 props

Frozen 2026-11-30 (~22:20 PT), before any Dec 1 2026 game starts and before any forward outcome exists. Strategy Lab. PAPER ONLY:
no bets, no RFQs, no builder / place.py / live-model change. Adopting the filler in production needs Blaine's approval after the look.

## Claim
Break-even, not edge: a CBB moneyline favourite bought at 0.93-0.99 loses no more than about 1 pt per leg after fees, and is no worse than
the NBA/NHL 0.90-0.99 prop legs it would replace.

## Counterargument (stated first)
- The band was picked after scanning about 7 GAME price bands in Exp 48 (IDEA-66). The Nov 2026 cells span 0:
  0.93-0.96 +2.13 [−2.15, +4.99] (n 144 sides, 77 games); 0.96-0.99 +0.25 [−1.23, +1.26] (n 420, 215 games). Those used the rounded
  ceil fee, counted both the YES favourite and the NO underdog sides, and the window ran to 2026-11-28 19:00Z.
- 2025-26 historical tier: 0.96-0.99 −0.57 [−1.86, +0.58], 0.93-0.96 −0.38, 0.90-0.93 +0.96. No band has an LCB90 above 0.
- One upset in a 0.97 leg costs about 32 legs' worth of edge, so 300 games is still noisy (SE about 1 pt).
- The CBB GAME book is wide early (Exp 53: open median spread 18c), so the leg is only buyable close to tip.

## Universe and leg rule (forward only)
- Series KXNCAAMBGAME. Games with an ESPN scheduled start S on or after 2026-12-01 00:00 PT. Settled result yes/no only (voids counted
  and excluded).
- Snapshot (same rule as the prop comparator, Exp 43): the hourly candle with the largest end <= T = S − 2 h, which must end in
  [T − 60 min, T]; market open before T. Valid quote: 0 < yes_bid <= yes_ask < 1.
- Leg: the team market whose YES ask is in [0.93, 0.99] and whose spread yes_ask − yes_bid <= 0.06. One leg per game: if both team
  markets qualified (should not happen), take the higher ask. a = yes_ask, y = 1 if that team wins.
- Size is NOT in the candle data, so no size filter is applied (stated limitation).
- Secondary (reported, not decisive): the same rule at the last hourly candle before S.

## Metric
r = (y − a − 0.07·a·(1 − a)) × 100 pts per leg (unrounded fee, as IDEA-97 specifies); rounded ceil(7a(1−a)) cents reported as a sensitivity.
Game-clustered bootstrap (one leg per game, so a game resample), B = 2000, seed 97: 95% CI and one-sided 90% LCB (10th percentile).
Benchmark: NBA/NHL prop sides with ask in [0.90, 0.99] in the same forward window, graded by the IDEA-96 grader
(exp56_forward_prop_grader.py, Exp 43 rule). Report delta = r_CBB − r_props with independent game-cluster bootstraps.
Signal vs actual (price-free) is reported separately: hit rate vs mean ask, calibration slope of y on ask.

## One look
At the first date D at which the forward CBB set has n_days >= 14 AND n_games >= 300. Counting legs/games before D is allowed; reading
outcomes before D is not. Print date_min, date_max, n_days, n_games (IDEA-56). If D has not occurred by 2027-02-15, report TOO SHORT
and stop.

## Verdicts (fixed now)
- BREAK-EVEN SUPPORTED: one-sided 90% LCB of r_CBB >= −1.0 pt.
- NOT WORSE THAN PROPS: the 95% CI of delta (CBB − props) has lower bound >= −1.0 pt. BEATS PROPS: lower bound > 0.
- EDGE is claimed only if LCB90 > 0 (not expected; not the claim).
- Anything else: FAILED. No band, spread or snapshot change after seeing outcomes.

## Historical fillability (no outcomes used)
See exp55_idea97_fillability.py / exp55_idea97_fillability.json: share of Nov 2026 GAME favourites (last ask 0.93-0.99) with spread <= 6c at
the first listed hour vs at the last pregame candle. Size >= 10 cannot be checked from the candle data. The 2026-11-25 listing snapshot
(listing_times/api_summary.json) has a size metric by listing age, not by time to tip.
