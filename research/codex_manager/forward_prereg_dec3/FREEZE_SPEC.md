# Forward-preregistered coefficient + equation tests (frozen Dec 2 2026 ~3:45 PM PT, before any Dec 3 tip)
Owner: Codex Manager. Approved by Blaine ("Whatever you think is Best", Dec 2 3:31 PM PT) as the redirect for freed lane slots.
Executed by lanes `alt_line_coeffs` and `quant_equations` (lanes/<lane>/MISSION.md point here). Paper only. No bets/orders. Commit locally only.

## Rules that make this forward-valid
1. FORM FREEZE: the formula, direction(s), parameters (or the exact fitting rule + training window) and the scoring metric for each test below are fixed by this file's git commit. Do not change them after the first Dec 3 tip. Add new variants only as NEW test IDs in a later spec (counts toward the family correction).
2. SAMPLE: only games/legs with scheduled tip >= 2026-12-03 00:00 PT, features computed from data published BEFORE tip (no lookahead; log feature timestamp). Fit any coefficient on data < 2026-12-03 only. Score after settlement, game-clustered.
3. LOOK LEDGER: sample ids `fwd_dec3_altcoef` and `fwd_dec3_quant` are NEW. Register each look with `research/model_continuous/look_ledger.py` (register_look) BEFORE reading results; closed at 3 looks, report Holm-adjusted. The closed samples (cbb_dec1_shadow, nba_points_84sides, player_tail_cap) get NO new variants.
4. EMBARGOES: do not read or reuse outputs of r191/209/202/213/217 (sealed to Dec 8), r223 (sealed to Dec 11 noon PT), r101/r119 (sealed to Dec 22), the alt-line cohort R803 (sealed to Dec 18), or the Firecrawl forward holdout (sealed to Dec 21). Never invent r119_independent_schedule.json.
5. FIRST scoring look no earlier than Dec 4 noon PT (>= 1 full day of settled games) and only if n >= 150 settled legs/games per test; otherwise write NEEDS_FORWARD_DATA. No tuning on early results.
6. Metric & hurdle for every test: paired Brier and log-loss vs the Kalshi ask-implied probability at decision time (decision lead >= 30 min before tip), plus paper ROI at ask + exact fee (0.07*P*(1-P)) + 1c stress. GO only if the Holm-adjusted 95% CI for improvement excludes 0 on BOTH Brier and ROI. Report both YES and NO sides. Never invent numbers.
7. DB access read-only (file:...?mode=ro). No recursive scans of data/ or *.db*. Small extracts into the lane folder.

## Family A — alt-line coefficient tests (lane alt_line_coeffs); 8 tests (4 factors x 2 sides), Holm family size = 8
Base: current calibrated NBA alt-line leg probability (alt spreads / totals / player-rung legs priced 0.60-0.95 ask). Each factor enters as ONE multiplicative logit shift: logit(p') = logit(p_base) + beta*z, z = standardized feature, beta fit on pre-Dec-3 data with L2 ridge (lambda=1.0), sign NOT constrained.
- A1 coaching: head-coach tendency z = coach's rolling 20-game mean of (starters' minutes in games decided by <=8) minus league mean; plus coach's ATS/total-over rate vs close in the last 30 games (z-scored, equal weight).
- A2 fatigue: z = 0.5*B2B flag + 0.3*(games in last 6 days - 3) + 0.2*road-trip game number, for the player's/team's side of the leg.
- A3 hot streak: z = player's last-5-game average residual vs his 30-game average on the leg's stat, divided by his 30-game SD (cap |z|<=2.5); team-level for spread/totals legs = last-5 margin residual vs rating.
- A4 matchup: z = opponent's defensive allowance to the player's position/stat over last 15 games vs league mean (player legs); opponent pace x team pace vs league for totals legs; opponent rating gap residual for spreads.
Each factor is tested on YES-side and NO-side legs separately (8 tests).

## Family B — quant equation tests (lane quant_equations); 7 tests (B1,B2,B3,B4,B5a,B5b,B6), Holm family size = 7
Each equation is a fixed closed-form probability transform applied to the Kalshi ask/mid or model p at decision time; no fitting beyond the stated constants.
- B1 Kelly-edge shrink: p' = ask + 0.5*(p_model_cal - ask) (half-way shrink toward market); test whether p' beats p_model_cal and the ask in Brier/log loss.
- B2 favorite-longshot (Shin-style) correction: p' = ask^g / (ask^g + (1-ask)^g) with g = 1.08 for ask>=0.5 and g = 0.92 for ask<0.5 (fixed constants).
- B3 vig/fee-adjusted fair price: p' = ask - fee(ask) - 0.5*(ask - bid) ; test whether the bid-ask-midpoint-minus-fee price is better calibrated than the raw ask.
- B4 Poisson-binomial parlay joint: compare independence product vs Gaussian-copula joint (rho = 0.15 same-game, 0 across games) for realized hit rate of 3-leg combos built from legs with ask 0.75-0.95; metric is joint-probability log score.
- B5 time-to-tip 2-hour move: p' = ask + k*(mid_t - mid_(t-2h)); B5a uses k = -0.25 (fade), B5b uses k = +0.25 (follow); both pre-declared.
- B6 overdispersion floor: for player-prop legs, replace Poisson/normal tail with negative binomial having variance = mean*(1+0.15*mean); test tail calibration for model p in 0.70-0.90 and >0.90 (the overconfidence bands) on legs with no prior look.
