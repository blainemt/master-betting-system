# Same-team latent factor at ticket level (Grok Bot, paper only). Result: NULL
Follow-up to sameteam_logo NEXT TEST. Scored 3-leg distinct-player same-team "all hit" tickets (yes side, model marginals),
Nov 5 + Nov 9 saved graded menus, leave-one-game-out (10 games, 496 tickets, seed 11), params grid-fit on the other 9 games.
Pre-stated success: mixture (hot/cold team-game factor) beats constant-rho one-factor, CI excl 0, >=7/10 wins. -> success=false.
- Held-out logloss: independence 0.2107, constant rho 0.2134, mixture 0.2144 (mix-const +0.0010, CI -0.0004..+0.0025; 4/10 wins).
- Actual all-hit 6.0% vs predicted 6.4% (ind) / 7.2% (const) / 7.5% (mix). Adding positive correlation makes it worse because the
  marginals themselves are overconfident on these legs; game heterogeneity is real (one game 23% hit vs 4.9% predicted, others 0%)
  but not predictable from a fitted factor on 10 games.
- Implication: don't inflate same-team ticket probabilities with a correlation boost on model marginals; marginal calibration first.
FROZEN for Nov 10 disjoint grade (fit on all 10 games): const rho=0.08; mix rho=0.10, w=0.15, scale=2.5. Grade with same run.py logic.
No bets; Kalshi paused.
