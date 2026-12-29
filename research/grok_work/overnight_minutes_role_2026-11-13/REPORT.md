# Overnight 2026-11-13 (~01:20 PT): minutes surprise + role-player legs (Grok Bot, no Codex, paper only)
Data: NBA frozen panels Nov 11 (1,917 rows) + Nov 12 (849 rows; LeBron voided), ESPN boxes. Script run.py, output result.json. No refits of served models. No frozen lists or real_bets touched.

## Q1 diagnostic: minutes residuals (actual − projected)
- Nov 11: 114 players, mean +0.49, RMSE 5.61, 58.8% within ±4 min. Nov 12: 52 players, mean +2.10, RMSE 8.10, 46.2% within ±4 (DET@WSH 2OT and the late PHI outs).
- Legs that pass the ticket rules (both model and Kalshi ≥75%, gap <8 pts), split by the minutes surprise: played ≥6 min MORE than projected: n=233, hit 79.4% vs model 87.8% / ask 89.9%. Within ±6: hit 90.9%. Played ≥6 fewer: 89.1%. Overtime and over-projection minutes bust the unders, which most of these legs are. This is diagnostic only, since minutes aren't known pregame.

## Q2 OOS test: role-player shrink toward market (fit Nov 11, test Nov 12)
- Fit k (logit weight on model): role (<24 proj min) 0.20, starter 0.00 (i.e. the market).
- Nov 12 LL: model 0.5196, market 0.5112, shrink 0.5121. shrink − market +0.0009 [+0.0003, +0.0017]. FAIL, not promoted. The shrink beats the raw model, but the market alone is still best on props.

## Q3 exploratory: ticket-rule legs, role vs starter (pooled Nov 11+12, game-clustered)
- All selected n=1,200: hit 88.5% vs model 87.2% / ask 89.6%.
- Role (<24 proj min) n=277: hit 86.3% vs ask 90.6%; hit − ask −4.3pp [−8.7, −0.9].
- Starters n=923: hit 89.2% vs ask 89.3%; −0.1pp [−3.2, +2.4].
- Post-hoc on the same two nights, so NOT a rule change. Pre-registered below.

## PREREG (sealed 2026-11-13 ~01:25 PT, before any Nov 13 outcomes)
H_role: Among NBA legs passing the current Kalshi ticket rules, legs on players with projected_minutes < 24 hit below their Kalshi ask. Test on the Nov 13–16 frozen panels (or whatever NBA dates are frozen first, ≥150 role legs). Pass iff the pooled hit − ask game-clustered 95% CI is < 0 AND the role-minus-starter (hit − ask) difference CI is < 0. If it passes, the rule becomes: exclude NBA prop legs with projected_minutes < 24 from Kalshi tickets. If it fails, record the null.
