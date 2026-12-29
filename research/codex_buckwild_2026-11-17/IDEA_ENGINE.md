# Idea engine (Blaine, Nov 22 9:08 PM PT: "think like a genius, a million ideas to make this better")
Every round, BEFORE picking a hypothesis:
1. Brainstorm 25+ NEW, distinct ideas (not already in IDEAS_BANK.md or FEATURE_LOG.md). Think from first principles and contrarian angles: where is the market structurally wrong, slow, lazy or biased? What do market makers price badly (tails, correlations, settlement rules, news timing, low-liquidity props, new markets)? What do other domains (finance microstructure, weather forecasting, insurance, poker, quant arbitrage) teach? What data do we have that the market ignores?
2. Score each 1-5 on: expected edge size, testability with our data now, speed to result, scalability (volume of bets). Append all to IDEAS_BANK.md with scores and date.
3. Test the top-scoring untested idea (preregister, OOS, after fees). Log the outcome in FEATURE_LOG.md.
Seed directions: cross-market arbitrage (props vs team totals vs spreads), ladder shape vs fitted distributions, stale-quote sniping after injury news, favorite-longshot bias per price bucket, Kalshi vs sharp-book gaps, settlement/void quirks, combo pricing vs Frechet bounds, liquidity-time-of-day effects, maker inventory skew, new-market mispricing, referee/weather/rest signals, NO-side tail rungs, portfolio construction and Kelly variants.

## SCIENTIFIC METHOD RULE (Blaine, Nov 22 — applies to EVERY idea)
- Never assume a direction. Every hypothesis is stated two-sided (could push over OR under, up OR down) with the competing mechanisms written out.
- Preregister before testing: metric, direction-agnostic test, sample, held-out window, pass bar (lower bound > 0 after fees at real fill prices).
- Test on out-of-sample games only; report effect size + confidence interval, including nulls. Log every test (wins and nulls) in FEATURE_LOG.md.
- Control for confounders (game total, spread, pace, role, dome/home) and multiple testing (many ideas -> stricter bar / holdout replication).
- Only promote what replicates on new games; the market decides, not intuition.

## EXTRAPOLATION RULE (Blaine, Nov 22) — every round, autonomously
- For EACH Blaine idea (weather, travel/rest, byes, blowouts/garbage time, play types, game lines, correlation/safer-together, scale-up NO strategy): generate >=5 extensions/variants/opposites (second-order effects, interactions, other sports, other markets, the reverse direction).
- Plus >=10 wholly original ideas per round (new data sources, math methods, market-microstructure angles, execution tricks).
- Score, add to IDEAS_BANK.md, test the top untested ones under the SCIENTIFIC METHOD RULE. Never wait for prompting; never idle.

## NEW EQUATIONS / METHODS QUEUE (Blaine, Nov 22) — rotate through every round
- Count/stat distributions: negative binomial, zero-inflated, Conway-Maxwell-Poisson, skew-normal/gamma for yardage tails; compare tail calibration at high rungs.
- Bayesian hierarchical shrinkage (player->team->league) with time-decay weights; Kalman/state-space for evolving player means.
- Dependence: Gaussian/t/Clayton/Gumbel copulas for combo joint probability; estimate pairwise tail dependence by pair type.
- Gradient-boosted / quantile models with isotonic or beta calibration; conformal intervals.
- Monte Carlo game-script simulation (drive/possession level) to price whole tickets jointly.
- Fractional Kelly using posterior uncertainty (not point estimate); drawdown-constrained sizing.
- Promotion only if it beats incumbent on held-out log-loss/Brier AND realized ROI at real fills.

## ACCURACY RULE (Blaine Nov 22): for ALL choices (sim count — 10k is a floor, adaptive to convergence, 100k+ for high rungs/long tickets — methods, data, features), choose whatever is most accurate on held-out games (log-loss/Brier/calibration + real-fill ROI).

## HUMAN-FACTORS COACHING LENS (Blaine Nov 22) — every brainstorm must include
- Players: fatigue, travel, motivation (contract year, revenge game, milestones, tanking, nothing to play for), nerves/primetime, pressure, personal events, rookie walls.
- Coaches: aggressiveness, running up score vs pulling starters, 4th-down tendencies, rotation habits, rest management.
- Officials: crew tendencies.
- Bettors/markets: biases (overs, stars, recency, longshots), herd moves, when crowd is sharp vs wrong, maker behavior.
Turn each into a two-sided, preregistered, OOS test.

## STEP 0 EVERY ROUND (Blaine Nov 22 "basically you become me"): run COACH_AS_BLAINE.md first — write COACH_PROMPTS.md in Blaine's voice, then answer and test them.
