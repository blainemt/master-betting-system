# PREREG: other NCAAB factors vs real Kalshi asks

Frozen: 2026-12-01, America/Los_Angeles, before new fits or a sealed vs-ask look.

Paper only. Same custody and n_ask>0 rule as `PREREG_COACHING_PACE_TOTAL_ALTS.md`. Same official model, leak-free priors, walk-forward (fit 2024–26 to score 2027), seed **20261201**, 2,000 game-clustered bootstrap draws, candidate-minus-benchmark (negative is better). Look trigger: n_days >= 14 and unique games >= 200 (if 14 dates arrive first, take the look and say if n is short). BLOCKED until pre-tip capture is running. Already-exposed Nov 1–28 retrospective last-candles are an appendix only, not a promotion sample.

Do not run these as a fishing grid and then pick winners. Each factor below is pre-declared. Each is fit **alone**: `actual = a + b * official_mean + c * factor`. Late-game fouling remains NON-EVIDENCE (not constructible; no historical PBP / end-game FTA splits).

## Factors

### 1. rest / fatigue (fatigue_rest, and fatigue_travel as a companion)

Construction stays as in cbb_alt_coeffs PREREG: `fatigue_rest = home_rest_days − away_rest_days`, rest capped at 30, first game of a team's season dropped. `fatigue_travel = away_travel_miles − home_travel_miles` from the existing gazetteer + leak-free last-home-venue haversine; missing coords stay missing, not zero-filled.

**Sign handling (important):** the 2026-11-30 study pre-registered “more rest helps that team” and then measured the **opposite** slope vs actuals (2026 −0.2695 [−0.3481, −0.1979]; 2027 −0.3003 [−0.4014, −0.1970]). That opposite sign is already exposed. This prereg does **not** flip the hypothesis on the same games and call it a confirmation.

Declared test on the **new** T0 ask sample:

- Primary: two-sided. Report the OOS slope and whether the 95% CI excludes 0, without requiring the original “rest helps” sign.
- Secondary, pre-declared because the opposite association already exists: a confirmation that the new-sample vs-actuals slope is again negative (more rest, lower next home margin). This is a sign check vs actuals, not an edge.
- Promotion metric is still Brier/logloss of the adjusted p vs the real Kalshi ask on **spread** (primary market for a margin factor) and, separately, on winner. Totals are a secondary cell only.

Do not fit a new rest coefficient on the sealed ask window. The coefficient comes from earlier seasons only.

### 2. hot streaks / recent form (form_l3)

Last 3 prior finals: team-signed (`actual_margin − raw_margin`) mean; factor = home_l3 − away_l3; require 3 prior finals per side.

Declared sign: continuation (hotter recent residual → positive next residual / higher P(home)).

Primary market: winner and spread asks. Totals secondary. Prior vs-actuals slope was small and positive in all windows, but 2027 RMSE was worse than baseline and prices were not beaten. This look is vs real asks only.

### 3. matchup (matchup_three)

`home_3PAr * away_3P%_allowed + away_3PAr * home_3P%_allowed`, each from ≥2 prior boxed games.

Declared sign: more threes against weaker 3P defense → higher totals.

Primary market: Kalshi totals and alt totals. Spreads are off-target for this factor and are not a pass gate.

Prior OOS RMSE did not stably improve, and 2027 vs-ask did not win. Still test once against T0 asks because the mechanism is a total, which is the least-bad official Brier gap vs the ask (~+0.0065 in the exposed replay).

### 4. other coach tendencies (blowout rest, foul tendency)

`coaching_blowout_rest` (prior final was a win by ≥20; margin factor = away_flag − home_flag; total factor = home_flag + away_flag). Declared sign: after a blowout win that team underperforms next margin, and combined flags lower the total.

`coaching_foul_tendency`: prior boxed FTA per estimated possession, ≥2 prior games/side; factor = home_fta_rate + away_fta_rate. Declared sign: higher combined FTA tendency → higher totals.

Primary markets: blowout-rest vs spread and total asks; foul-tendency vs total asks. Prior results were unstable (blowout-rest CIs on slope included 0; foul-tendency slope was negative, against the declared sign, and 2027 RMSE did not improve). Same rule as rest: do not silently flip signs on exposed data. Two-sided slope on the new sample; promotion only if adj p beats the ask.

## Shared pass / fail

On each factor's primary market(s), n_ask>0 only:

- **PASS vs ask:** Brier(adj)−Brier(ask) and logloss(adj)−logloss(ask) both have 95% CI upper bound < 0. Still not a bet authorization.
- **FAIL / kill that factor:** Brier(adj)−Brier(ask) 95% CI lower bound > 0.
- **OPEN:** mixed or CI includes 0.
- **BLOCKED / NON-EVIDENCE:** no pre-tip capture, retrospective-only asks, or n too small.

A factor that only beats official baseline RMSE vs actuals, but not the ask, is an association. It is not an edge.

## Confidence going in

Low that any of these beats the Kalshi ask. High that rest’s opposite-sign vs-actuals association is real enough to re-check (CIs already excluded 0 in 2025–2027). Moderate that form_l3’s small continuation slope may repeat and still lose to the ask. Low that matchup_three or blowout-rest is a stable OOS improvement.
