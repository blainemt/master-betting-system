# STRATEGY UNIVERSE (Blaine Nov 22 2026) — every strategy family gets a preregistered OOS test; rotate continuously
1. Model-vs-market disagreement (overs AND unders; singles then parlays).
2. NO-side high-rung safety combos (current P4 forward test).
3. Correlated same-script stacks (blowout, shootout, bad-weather run-heavy, low-total grind) where combo pricing assumes too-little correlation.
4. Negatively-correlated / hedge-shaped tickets (one script covers the other) for lower variance.
5. Line-movement / CLV: bet early on numbers we expect to move; or follow sharp moves on slow Kalshi markets (stale-quote sniping vs books).
6. Injury/news-lag: teammate-out usage bumps, late scratches, before Kalshi reprices.
7. Cross-market arbitrage/inconsistency: Kalshi rung ladder monotonicity, prop vs game-line consistency (team total vs sum of player props), Kalshi vs DK/FanDuel/Dabble.
8. Public flow — TWO-SIDED: sometimes fade (star/primetime/longshot bias), sometimes FOLLOW (crowd can be sharp: info, injuries, mismatches). Learn which conditions predict each (bet size, timing, sharp-vs-public split, line moving with/against tickets). Never default-fade.
9. Market-making / limit orders on Kalshi (earn spread, maker fees) instead of taking.
10. Alt-line ladder value: find rungs where implied curve is mispriced vs our distribution (tails).
11. Game lines: ML/spread/total/team totals/1H/quarters via simulator.
12. Live/in-game is excluded (pregame-only rule) — but use in-game data to study script effects.
13. Situational: rest/travel/bye/back-to-back, weather, altitude, referee crews, divisional/rivalry, lookahead/letdown spots.
14. Low-variance compounding (~1-2x tickets, high hit rate) vs barbell (mostly safe + small lottery tickets) — compare bankroll growth via simulation (Kelly fractions, drawdown).
15. Ensemble/meta: only bet when multiple independent models agree; confidence-weighted sizing.
16. Sport/season timing: early-season mispricing (stale priors), late-season motivation/tanking, rookies.
Rules: SCIENTIFIC METHOD, EXTRAPOLATION, ACCURACY rules in IDEA_ENGINE.md apply. Log every test in FEATURE_LOG.md.

## MODEL-FIRST RULE (Blaine Nov 22): every bet decision comes from our model/algorithm. Strategy families above are hypotheses; public flow, line moves, market prices are model INPUTS kept only if they improve OOS accuracy. No hard-coded heuristics.
