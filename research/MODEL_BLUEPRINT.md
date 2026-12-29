# Master model blueprint (Blaine, Nov 4 2026). Every Codex workstream builds toward this.

## The one equation that matters
A parlay of n legs pays about 1/prod(ask) and hits prod(p_true). Its expected value is prod(p_true/ask).
- If every leg is truly 97% and priced 90c, a 30-leg ticket pays about 24x and hits about 40%, so EV is about 9.4x the stake. Small per-leg edge compounds into a huge one.
- The same compounding destroys us when p is overstated. Nov 4: legs we called 85-93% were really about 70%, so 0.75^20 is about 0.3% and every ticket lost.
=> The ENTIRE game is (1) a p that is truly calibrated in the tail and (2) finding legs where ask < p_true. Payout size follows from leg count.

## Layer 1: Inputs (shared across sports)
- Availability and minutes/TOI/snaps/PA are the #1 error source. Model each player's playing-time distribution explicitly (injury status, rest, back-to-back, blowout risk, role changes, rookies via priors), timestamped so we know what was knowable at bet time.
- Team strength: Bayesian ratings with prior-season and roster-based priors, updated game by game, heavily shrunk early season (pace and efficiency regress).
- Context: rest, travel, altitude, weather (NFL/CFB/MLB), starting goalie/pitcher/QB confirmation, officials where useful.
- Market prices (Kalshi, sportsbook no-vig) are kept SEPARATE: a benchmark and optional feature for a blended variant, never silently mixed into the pure model p.

## Layer 2: One joint simulation per game (per sport engine)
Simulate each game about 10k times and read every market (ML, spreads, totals, team totals, every prop rung) from the SAME simulations, so legs are coherent and same-game correlations are correct.
- NBA: minutes x per-minute rates with overdispersed (neg. binomial) counts; team score SD about 11-12; game-script and blowout feedback to bench minutes.
- NHL: goalie-adjusted bivariate Poisson / shot-quality process; SOG from TOI x shot rate (neg. binomial).
- NFL / CFB: drive-level sim with QB, pace and weather; key numbers 3/7/10; CFB with huge talent gaps and heavy shrinkage.
- NCAAB: tempo-and-efficiency model over 360+ teams, strong priors, very wide early-season uncertainty.
- MLB (when it starts): plate-appearance sim from batter-vs-pitcher rates, park, weather, bullpen usage.
- Sample PARAMETER uncertainty (ratings, minutes, pace) in each simulation, not just outcome noise. Ignoring it is what makes tails overconfident.

## Layer 3: Calibration and certification (the gate)
- Out-of-time isotonic/Platt by sport x market family x side (over/under) x line distance from the median.
- A probability bucket (e.g. 95-97%, 97-99%) is CERTIFIED only when the out-of-sample Wilson lower bound is at least claimed p minus 2pp with enough N. Uncertified legs never go into real tickets.
- Certified buckets live in machine-readable files that ticket builders must read (e.g. research/gamelines_certified_buckets.json).

## Layer 4: Edge finding
- Edge = calibrated p minus (ask + fees). Require edge greater than the model's uncertainty margin.
- Hunts: lock alts (certified 97-99% legs priced 85-93c), coin flips (35-65c markets that are really 85%+ after triggers like news lag, live state or stale lines), maker orders (post below fair value), Kalshi vs sportsbook gaps, live near-certain spots.
- Track closing-line value (CLV) on everything. Sustained negative CLV means no real edge.

## Layer 5: Parlay construction
- Objective: maximize EV and the chance of a big hit subject to a target multiplier, using the joint sims for any same-game legs. Default 1-2 legs per game, independent games preferred (makers quote about 70-90% of posted with 1 leg/game vs about 22% when stacked).
- Blaine's structure every day: 2 overlapping SAFE tickets (30-50x+, all certified 85%+ legs) plus BIG tickets (100x+). Overlap means a shared core of the most certain legs with different satellites, so one miss doesn't sink everything.
- Report for every ticket: posted multiplier, expected executable multiplier, model hit chance, EV, and which legs are certified.

## Layer 6: Bankroll and scaling
- Singles and small combos with proven edge: fractional Kelly. Big parlays: a fixed small fraction of bankroll.
- Stakes rise only through promotion gates (N graded bets, CI-positive ROI, positive CLV). Blaine's rule: after a $100-200+ hit, move to $5-10.

## Layer 7: Feedback loop (never stops)
- Log every forecast at bet time with prices and later results; grade daily.
- Champion/challenger: a change is promoted only if it beats the current model out of sample on log loss, tail calibration and CLV.

## Simulation volume (Blaine, Nov 4 10:50 PM: simulate more games)
- Use at least 100k simulations per game for any leg rated 97%+ or any parlay joint probability; 10k is only for screening. A 99% claim needs enough sims that the Monte Carlo error is well under 0.3pp.
- Backtest on EVERY historical game we have, across all seasons and sports, not just recent weeks, and replay each past slate as if live (walk-forward) so certification N is as large as possible.
- Also simulate synthetic slates to stress-test parlay builders (how often 20/40/60/100-leg tickets hit under realistic miscalibration).
