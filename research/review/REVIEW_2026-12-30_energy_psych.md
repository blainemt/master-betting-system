# Manager Review: Player Energy & Psychology shadow model (2026-12-30)

Reviewer: Analysis Manager (The Auditor). Reviewed Dec 30-31 2026, finished about 12:30 AM PT Dec 31.
Reviewed: commit \`38978b02b\`: \`research/energy_psych/\` (SUMMARY.md, summary.json, validation_report.json, multiple_testing_ledger.jsonl, features.py, validate.py, shadow_scorer.py, load_response.py, shadow_legs_2026-12-30.jsonl, tracker.jsonl).
Checklist: \`research/review/ANALYSIS_REVIEW_CHECKLIST.md\`. Style reference: \`REVIEW_2026-12-30_causal.md\`.
Added scope from Blaine: hot hand across the board (section 7) and recent form across the board (section 8), both measured against the market line.
Reviewer scratch scripts and tables (not committed): \`/workspace/review_energy_psych_1230/\`. Databases opened read-only. No bets placed. No code changed. Holdout (Dec 28 2026 - Feb 25 2027) not used: every evaluation filters \`game_date < 2026-12-28\`.

## Verdict: FAIL

Do not report the energy/psych findings as validated, and do not move anything from this module toward live.

- The headline "main-line" lifts (NBA 50.64% -> 54.97%, NFL 47.84% -> 54.20%, and the other four sports) are measured against **each player's own prior 15-game median**, not a sportsbook or Kalshi line. Re-run against real pregame market lines, no feature block beats the market. Most blocks make log loss slightly worse.
- The big single-feature lifts (rotation trust +15.68pp NBA, +13.86pp NFL) are real against the player median and disappear against the market line (NBA points market residual -0.87pp).
- The "B2B paradox solved" claim is not supported as reported. The ledger's own all-side test is +0.56pp with a CI that crosses zero. The summary quotes only the YES side, which is also not significant. The +1.10 minutes / +0.78 points mechanism is conditioned on playing and is concentrated in vacated minutes when stars sit.
- The shadow scorer barely scores anything: 853 of 869 legs get zero features, and the 16 it touches are spreads, team totals and a moneyline adjusted with weights trained to predict whether a player beats his own median. It writes telemetry by hand instead of through \`research.telemetry.emit\`.
- Hot hand and recent form: against the market, the only signal that survives multiple-testing correction is **NFL receiving mean reversion** (hot receivers go over less than the market implies). Everything else is priced in, or is a small, uncorrected, unstable split.

Corrected summary to use until the report is revised: "Energy, rest, rotation and form features predict whether a player beats his own recent median, but sportsbook and Kalshi lines already price them. Against market lines, no energy/psych, hot-hand or form block improves log loss. The one corrected signal is that NFL receivers coming off hot short-term form go over their receiving-yards line less often than the market implies (about -7pp top vs bottom quartile). The shadow scorer does not yet compute player pregame features, so it cannot be graded forward."

## Data integrity

- Pre-holdout rows rebuilt from the module's own builders: NBA 95,462 (2023-10-24 to 2026-12-27), NHL 183,322, NFL 32,027, NCAAB 246,818, MLB 19,438 (2022-04-07 to 2025-09-28), NCAAF 37,698. Holdout rows exist in the built tables (NBA 94, NHL 268, NCAAB 614, NCAAF 4) and are filtered out before validation. OK.
- NCAAF: 75.2% of rows have a null \`team_abbr\`, and the core groups by \`team_abbr\`, so those rows get no history. All 7,820 NCAAF evaluation rows have an abbreviation, so the NCAAF result covers only that subset. Disclose this.
- Same-day duplicates: NBA 52 player-dates (All-Star), NCAAB 7, MLB 322 (doubleheaders). MLB doubleheader order is not guaranteed because sorting is by date only. Minor.
- Forecast dedup keeps the first of (league, market, player, date, line) across model versions in undefined order (13,667 cross-model duplicates). Forecast \`game_date\` is the UTC date while box dates are local. The reviewer deduped preferring v2 and joined on the ET date with a UTC fallback.
- Market sources used by the reviewer:
  - \`data/odds_hist.db\` \`prop_lines\`: sportsbook props, latest snapshot per book with \`snapshot_ts < commence_time\`, median no-vig across books, main line = consensus no-vig closest to 0.5. Matched: NBA points 20,110, rebounds 19,899, assists 18,673, threes 17,934; NFL receiving yards 6,856, receptions 6,468, rush yards 3,227; NHL SOG 6,086, points 7,006. Pushes (10) dropped.
  - \`master.db\` \`forecasts\` \`nv_prob\` (no-vig market P(over)), current season: 12,466 rows with a market probability.
  - Game lines: NCAAB closing lines (38k team-games), NFL nflverse closing lines (2015+), NBA ESPN closing 2023-24, current-season NBA/NHL consensus from \`game_lines.db\`, NCAAF ESPN closing lines 2023-2024 (3,662 team-games).
  - No MLB betting lines were found anywhere on the box.

## 1. Baselines: the "main-line" target is the player median (changes a conclusion)

\`y_over_med = stat > prior_stat_median\` (shifted 15-game median), with \`base_p_50 = 0.50\`. Reported walk-forward lifts vs that target: NBA +4.33pp (n=81,131), NFL +6.37pp (n=24,135), MLB +3.27pp, NCAAF +2.20pp, NCAAB +2.15pp, NHL +2.04pp. These reproduce, but they answer "does the player beat his own median", not "does the model beat the market".

Walk-forward market-offset logistic, logit(p) = logit(market) + Xw, compared with a recalibrated market on the same out-of-sample rows. Delta log loss vs recalibrated market; positive = worse. Game-cluster bootstrap CIs.

| Source | Sport / market | n OOS | Market log loss | Hot hand | Form (L3/5/10 vs season/career, load) | Energy/psych | All |
|---|---|---|---|---|---|---|---|
| odds_hist | NBA assists | 11,225 | 0.68434 | +0.00041 | +0.00043 | +0.00031 | +0.00020 |
| odds_hist | NBA points | 12,066 | 0.69250 | +0.00027 | +0.00092* | +0.00063* | +0.00123* |
| odds_hist | NBA rebounds | 11,989 | 0.68628 | +0.00004 | +0.00003 | +0.00023 | +0.00027 |
| odds_hist | NBA threes | 10,786 | 0.67191 | +0.00121* | +0.00119* | +0.00139* | +0.00126* |
| odds_hist | NFL receiving yards | 4,215 | 0.69296 | -0.00158 [-0.00377, +0.00035] | -0.00018 | -0.00166 [-0.00385, +0.00027] | -0.00001 |
| odds_hist | NFL receptions | 3,895 | 0.68152 | -0.00109 | -0.00099 | -0.00073 | -0.00054 |
| odds_hist | NFL rush yards | 1,949 | 0.68899 | +0.00003 | -0.00012 | +0.00040 | +0.00015 |
| odds_hist | NHL points | 4,215 | 0.65621 | +0.00100 | +0.00258 | +0.00136 | +0.00320 |
| odds_hist | NHL SOG | 3,668 | 0.68607 | +0.00107 | +0.00429* | +0.00192 | +0.00532* |
| master nv | ALL props | 7,669 | 0.68258 (Brier 0.24475) | +0.00102 | +0.00254* | +0.00296* | |

\* CI excludes zero on the worse side. Market Brier by market: NBA assists 0.24563, points 0.24968, rebounds 0.24658, threes 0.23965; NFL receiving yards 0.24991, receptions 0.24423, rush yards 0.24812; NHL points 0.23222, SOG 0.24647.

- Nothing beats the market significantly. NFL receiving is the only place with a negative (better) point estimate, and its CI crosses zero.
- Current-season master forecasts, pooled: our model's own \`prob\` has log loss 0.72060 vs market 0.68258 (+0.0380, CI +0.018 to +0.060), with side accuracy about 55.7% for both. With our model probability as the offset, energy/psych (+0.006) and form (+0.004) still do not help. This matches the module's own forecast walk-forward: NBA all props -0.84pp (CI -4.29 to +2.50), NHL -0.52pp, NFL +0.94pp (CI -2.95 to +5.31).

Median vs market contrast, same rows, top vs bottom quartile:

| Sport / stat | Feature | Lift vs player median | Market residual gap (over - market p) |
|---|---|---|---|
| NBA points | rotation_trust_delta | +15.81pp | -0.87pp |
| NBA points | load_trend | +15.72pp | -0.96pp |
| NBA points | acwr_7_28 | +8.61pp | -0.32pp |
| NBA points | hot hand | +4.56pp | +0.11pp |
| NBA rebounds | rotation_trust_delta | +16.97pp | -2.09pp |
| NFL receptions | rotation_trust_delta | +18.97pp | +0.30pp |

The minutes/rotation features mostly predict the player's level relative to his own median, which the market line already reflects.

## 2. Leakage (rotation_trust_delta, acwr_7_28, hot_hand_eb)

- Recomputed \`hot_hand_eb\` and \`rotation_trust_delta\` from strictly prior rows (shift(1) before rolling). Match with stored values: NBA, NHL, NCAAB 100%; NFL (scrimmage yards, snaps) 100%; MLB 100%; NCAAF 100% when grouped by \`team_abbr\` as the builder does. **No same-game or future-game leak found.**
- Correlation of rotation_trust_delta with same-game load is 0.16 NBA, 0.03 NHL, 0.16 NFL, 0.20 NCAAB, consistent with persistence, not leakage.
- \`acwr_7_28\` uses strictly prior time-window sums (code inspection).
- \`wf_player_b2b_beta\` updates only after each row is scored, so it uses prior games only. \`player_load_curves.json\` EB betas are fit on all pre-holdout data: fine for forward shadow use after the cutoff, in-sample if applied to pre-holdout games.
- Quartile thresholds in the ledger are computed on the whole evaluation sample, not walk-forward. Mild, disclosed here.
- Side bug in the scorer: for NO legs the delta sign is flipped except when base_prob >= 0.80 for NBA/NHL, so the same feature moves NO legs differently depending on price.

## 3. B2B (changes a conclusion)

- Ledger, all sides, Kalshi 85%+: B2B 92.24% (n=451, 44 games) vs non-B2B 91.68% (n=1,898). Difference +0.56pp, CI [-2.32, +3.25], p=0.68.
- Summary quotes YES only: 93.89% (n=180, 25 games) vs 90.17% (n=753). Recomputed difference +3.72pp, CI [-0.42, +8.24], p=0.103. NO goes the other way: 91.14% vs 92.66%, -1.52pp, CI [-5.2, +1.9].
- The Kalshi \`team\` field is missing on these legs, so the module's B2B flag is the max over both teams parsed from the game code. It is game-level, not the player's team.
- Player-level recheck, NBA 85%+ legs, player parsed from ticker (75.2% matched):
  - Player played the previous day, YES: 97.87% (n=94, 19 games) vs 90.69% (n=580). +7.18pp, CI [+2.97, +10.63], p=0.001.
  - Player's team on B2B, YES: 96.26% vs 90.09%, +6.17pp, CI [+0.79, +10.28].
  - NO: -2.32pp and -0.85pp, not significant.
  - Mean ask 0.924 vs 0.918, so part of the gap is price. This is a post-hoc subgroup found during review, 19 games, and needs BH and forward shadow confirmation. Not a live rule.
- Survivorship: the +1.096 min and +0.784 pts reproduce on played-only rows.
  - Including DNPs, rotation players (prior average >= 15 min) sit 9.45% on the second night of a team B2B vs 8.11% otherwise; mean minutes including DNP 23.85 vs 23.88.
  - Stars (prior average >= 30 min) sit 6.51% on B2B vs 4.16%.
  - Non-stars who played: B2B with a star out +3.25 min and +2.72 pts vs prior; B2B with no star out +0.375 min; non-B2B with a star out +1.72 min.
  - So the gain is concentrated in vacated minutes when stars sit, conditioned on playing. Whether the star's absence was known before tip was not separated. "Solved" is overstated. Pregame version to test: teammate ruled out on the injury report x B2B x non-star role.

## 4. Multiple testing

- Ledger: 81 tests, 41 BH passes, 35 NULL_OR_DEAD, 5 WEAK_UNCORRECTED. Recomputed BH matches 41. Counts are correct.
- Composition: 63 of 81 tests are against the player median, 14 against forecasts, 4 on Kalshi 85%+ alts. Passes: 37 median, 4 forecast, 0 Kalshi. A BH pass here mostly means "predicts beating own median".
- Bootstrap p-values are floored at 1/401 = 0.002494; 32 tests sit at the floor, so q-values there are not resolved.
- \`cluster_bootstrap_diff\` resamples treated and control clusters independently, so games shared by both groups are not paired. \`n_games_eff\` adds the two groups' game counts and double-counts shared games. Player-level clustering is ignored.
- Reviewer's added market tests, BH across them:
  - Prop splits vs market (hot hand, form, load, rotation, ACWR, B2B; odds_hist + master nv): 188 tests, 24 with CI excluding 0, **3 survive BH**: NFL receiving yards f5_career (-8.14pp), f3_career (-7.25pp), hot hand (-7.45pp).
  - Opponent-adjusted form, role, rate and defense tests: 153 tests, 0 survive BH.
  - Combined 341 prop tests: same 3 survive.
  - Team form vs spread/total, including NCAAF: 108 tests, 9 with CI excluding 0, **0 survive BH**.

## 5. MLB freshness

- MLB features are team-level runs_for from retrosheet/gold team features, which end 2025-09-28. The 2026 MLB schedule exists with scores (2,957 games), but team features for 2026 were not built. Not acceptable for scoring 2027 games as is; ingest 2026 before the next MLB season (about March 2027).
- The MLB "altitude" pass (+19.21pp, 69.08% vs 49.87% over own median, n=304) is entirely visiting teams at Colorado. Visitors at Coors score 6.36 runs vs 4.40 elsewhere. That is the Coors run environment, which totals price, not a fatigue effect. No MLB lines were available to test it against the market.

## 6. Shadow scorer and telemetry

- 869 candidate legs scored; 853 have \`features_used = 0\`. 16 have a nonzero delta, max |delta| 0.00072, mean_abs_delta_prob 0.00001. Every row's reason reads "no_active_energy_psych_factors" because contributions under 0.01 are not listed.
- The touched legs are NBA/NHL spreads, first-half spreads, team totals and a moneyline (for example KXNBA1HSPREAD LAC), adjusted about -0.0006 with box-model weights trained on the player-median target. Wrong target for these markets.
- Live context builds only NBA/NHL team rest, B2B and travel. Player features (rotation, ACWR, hot hand, form) are never computed live.
- \`bp = lg.get("best_p") or lg.get("model_p") or lg.get("market_implied_p")\` falls back to the market price. All 90 \`prot_prop\` legs in the current pool have \`prob_source = NO_MODEL_P\`, so props would be scored from the market price.
- 521 legs had no \`game_tip_utc\`; UTC dates push evening games to the next day (2027-01-01 for 228 rows).
- Live travel uses the current game's home team as the destination even when the team is away.
- Telemetry: one line written by hand to \`research/telemetry/energy_psych_events.jsonl\` with event type \`energy_psych_shadow_run\`, which is not an allowed type. It does not call \`research.telemetry.emit\` and does not land in \`research/telemetry/events/YYYY-MM-DD.jsonl\`.
- No module outside \`research/energy_psych/\` imports it, so nothing is wired into live placement. Shadow-only in practice.
- The Kalshi 85%+ walk-forward for the weight block the scorer selects when base_prob >= 0.80 (NBA/NHL): lift 0.0, log loss worse by +0.00224.

Required scorer fixes (not applied by the reviewer):
1. Emit through \`from research.telemetry import emit\`, as \`model_run\`, with the module name in the payload.
2. Never fall back to \`market_implied_p\`; mark legs without a model probability as unscored.
3. Do not apply player-median box weights to spreads, totals or moneylines.
4. Compute player pregame features (rotation, ACWR, stat-specific hot hand, L3/5/10 form, role trend) from box data strictly before the game's local date.
5. Use the local game date, and fix the away-team travel destination.
6. Grade shadow output against the market line and the ask, not the player median.

## 7. Hot hand across the board (Blaine scope)

**Definition.** \`hot_hand_eb = 0.25 * raw_z\`, where raw_z = (L3 stat mean - shifted expanding mean) / (sd / sqrt(3)). It uses strictly prior games (section 2).

**Shrinkage is not empirical Bayes.** The 0.25 is a fixed constant, the same for every sport and stat, not an estimated reliability. Because it is a positive constant, quartile splits equal the raw streak z. The reliability of the L3 streak (slope of the next game's deviation on the streak) is NBA points 0.395, NCAAB points 0.345, NFL scrimmage yards 0.354, NCAAF team points 0.206, NHL SOG 0.109, MLB team runs 0.060. A real EB shrink would differ a lot by sport: NHL and MLB streaks carry little signal about the next game.

**Stat mismatch.** The model's \`hot_hand_eb\` is computed on one stat per sport (NBA points, NHL SOG, NFL scrimmage yards, MLB team runs, NCAAF team points), not on the stat of each prop. The reviewer computed a stat-specific version (\`hot_hand_eb_stat\`) for the market tests below.

**Ledger, vs player median:** NBA +4.48pp, NFL +7.87pp, NCAAB +8.35pp (momentum); NHL -8.58pp, MLB -7.99pp (mean reversion); NCAAF +3.73pp (not passed). Forecast tests: NHL +10.95pp passed, NBA +7.0pp not passed. These are median-relative.

**Against the market line** (residual gap = (over - market p) in top quartile minus bottom quartile; negative = hot players go over less than the market implies):

| Source | Sport / stat | Hot-hand residual gap | 95% CI | Reading |
|---|---|---|---|---|
| odds_hist | NBA points | +0.11pp | [-1.94, +2.13] | priced in |
| odds_hist | NBA rebounds | -0.19pp | [-2.43, +1.97] | priced in |
| odds_hist | NBA assists | -0.25pp | [-2.13, +1.70] | priced in |
| odds_hist | NBA threes | +0.55pp | [-1.42, +2.51] | priced in |
| odds_hist | NFL receiving yards | **-7.45pp** | [-10.68, -3.86] | mean reversion / market overreaction; survives BH |
| odds_hist | NFL receptions | -3.70pp | [-6.87, -0.37] | same direction; not BH |
| odds_hist | NFL rush yards | -0.94pp | [-5.10, +4.43] | priced in |
| odds_hist | NHL points | +0.26pp | [-3.09, +3.55] | priced in |
| odds_hist | NHL SOG | -0.81pp | [-4.34, +2.80] | priced in |
| master nv | NBA assists / points / rebounds / threes | +3.80 / +2.21 / +3.05 / +2.32pp | all cross 0 | not significant |
| master nv | NFL receptions | -10.21pp | [-22.54, +1.84] | same direction as odds_hist, small n |
| master nv | NHL points / SOG | +2.65 / +0.05pp | cross 0 | priced in |

**YES vs NO side** (odds_hist, relative to each market's overall over-minus-market rate):
- NFL receiving yards, hot top quartile: over hits 4.61% below market, so YES (over) on hot receivers is -5.06pp vs the market's baseline and NO (under) on hot receivers is +5.06pp. Cold bottom quartile: over hits 2.78% above market, so YES on cold receivers is +2.33pp.
- NFL receptions, hot: YES -2.13pp, NO +2.13pp. Cold: YES +1.66pp.
- NBA and NHL hot-hand side gaps are within +/-0.7pp.
- Current-season master nv is noisier: NFL receptions hot YES -7.52pp (n=92); NHL points hot YES +1.23pp.

**Team-level streaks** (spread cover and totals vs closing/consensus lines):
- NCAAB closing: team hot points -1.66pp cover (CI -3.05 to -0.26); win/loss streak -1.45pp (CI crosses 0). Small fade.
- NFL closing: team hot margin -0.44pp, streak -1.63pp, neither significant.
- NBA 2023-24 closing and current: streak -2.78pp and -3.86pp, not significant.
- NHL current: streak +2.26pp, not significant.
- NCAAF closing: streak -0.94pp spread, -8.00pp totals over (CI crosses 0).
- No team streak beats the market after BH.

**Where it is real, where it reverts, and what the market prices.** Against the player median, hot hand looks like momentum in NBA, NFL and NCAAB and reversion in NHL and MLB. Against the market, NBA and NHL hot hands are priced in. NFL receiving hot hands revert relative to the line: the line moves more with short-term receiving form than outcomes do (section 8). NHL and MLB reversion vs own median is not evidence of a market edge. No hot-hand signal supports riding momentum against the market.

## 8. Recent form across the board (Blaine scope)

All features use strictly prior games: L3/L5/L10 means shifted by one game, season-to-date and career (expanding) baselines shifted by one game. Form = recent mean minus baseline.

**Does the line already follow form?** Regression of the market line, and of the actual stat, on the season average plus (recent mean - season average). Coefficient on recent form:

| Source | Sport / stat | n | L3: line / outcome | L5: line / outcome | L10: line / outcome | Reading |
|---|---|---|---|---|---|---|
| odds_hist | NBA assists | 17,585 | 0.232 / 0.215 | 0.326 / 0.305 | 0.485 / 0.410 | line follows form fully, slight overreaction at L10 |
| odds_hist | NBA points | 18,977 | 0.240 / 0.225 | 0.328 / 0.304 | 0.447 / 0.417 | priced, slight overreaction |
| odds_hist | NBA rebounds | 18,759 | 0.227 / 0.223 | 0.310 / 0.284 | 0.448 / 0.396 | priced, slight overreaction |
| odds_hist | NBA threes | 16,893 | 0.137 / 0.119 | 0.197 / 0.163 | 0.327 / 0.245 | overreaction |
| odds_hist | NFL receiving yards | 5,134 | 0.136 / 0.048 | 0.294 / 0.115 | 0.538 / 0.574 | **clear overreaction at L3/L5** |
| odds_hist | NFL receptions | 4,882 | 0.203 / 0.170 | 0.351 / 0.330 | 0.451 / 0.555 | slight overreaction short, underreaction at L10 |
| odds_hist | NFL rush yards | 2,341 | 0.194 / 0.285 | 0.305 / 0.304 | 0.421 / 0.467 | slight underreaction |
| odds_hist | NHL points | 6,583 | 0.002 / 0.030 | 0.014 / 0.036 | 0.063 / 0.177 | line barely moves (0.5 lines dominate) |
| odds_hist | NHL SOG | 5,734 | 0.046 / 0.028 | 0.101 / 0.089 | 0.302 / 0.258 | priced |
| master nv | NHL points | 2,413 | -0.033 / 0.032 | -0.032 / 0.109 | -0.101 / -0.014 | line does not follow form |

**Form vs market, by stat** (residual gap top vs bottom quartile):
- NBA: assists f10_career -2.69pp (CI -5.08 to -0.59, not BH). Points, rebounds, threes form gaps within about +/-2pp, none significant. Priced in.
- NFL receiving yards: f3_season -5.02, f5_season -4.59, f3_career -7.25 (BH), f5_career -8.14 (BH), f10_career -4.21pp. Overreaction to short form.
- NFL receptions: f3_career -3.33, f5_career -5.71pp (CI excludes 0, BH q about 0.052 combined). Same direction.
- NFL rush yards: nothing significant.
- NHL points and SOG: nothing significant in odds_hist. Current-season master nv shows NHL points f5_season +6.47pp, but that conflicts with odds_hist (-1.63pp) and does not survive BH.
- master nv NBA rebounds f3_season +7.55pp and NFL receptions f10_season +17.4pp (n about 93) are unstable and not BH.

**Minutes / usage / snaps / TOI trend and role changes:**
- NBA rebounds: load_trend -2.11pp (CI -4.13 to -0.22), load_trend_season -2.65pp (CI -4.81 to -0.77), rotation_trust_delta -2.09pp. Players whose minutes rose go over rebounds less than the market implies: slight market overreaction to role gains. Not BH.
- NBA threes: load_trend -2.36pp (CI -4.23 to -0.02), not BH.
- Role change (last game load vs L10 load) and per-minute rate form: no BH survivors. NBA rebounds role L3 vs season -2.65pp (odds_hist), but master nv shows +6.33pp, conflicting.
- NFL snaps trend: nothing significant. NHL TOI trend: NHL SOG load_trend -6.11pp in master nv only, not BH.

**Opponent-adjusted form** (each prior game's stat divided by the opponent's prior defensive allowance relative to league, then L3/5/10 vs season):
- NFL receiving yards: adjusted f3 -4.72pp, adjusted f5 -4.63pp, rate form -4.75pp. Same overreaction as raw form; adjustment does not add anything.
- NBA: adjusted form gaps within about +/-2pp, none significant.
- Opponent defense today (\`def_rel\`): NBA threes +3.69pp (CI +1.61 to +5.78), NBA assists +1.91pp. Players facing weaker defenses go over slightly more than the market implies. Not BH.
- Strength of defenses recently faced: NFL rush yards +6.09pp, NHL SOG -3.42pp. Not BH.
- NHL points adjusted f5 +6.07pp in master nv only. Not BH.

**Team form vs spread and total:**
- NCAAB closing: pts_f3_season -1.57pp and pts_f5_season -1.49pp cover (small fade). Totals nothing.
- NFL closing: margin_f5_season +3.60pp cover (CI +0.12 to +7.79). Momentum hypothesis only.
- NHL current (934 team-games): margin_f5_season +8.55pp (CI +0.20 to +18.33), opponent-adjusted margin_f5 difference +12.82pp (CI +1.80 to +25.33). Small sample, hypothesis only.
- NCAAF closing (2023-2024): totals pts_f3_season -8.41pp over (CI -15.73 to -1.29). Spreads nothing.
- NBA: nothing significant. Totals: nothing significant in NBA, NHL, NFL, NCAAB.
- None survive BH.

**YES vs NO side, form** (odds_hist, vs each market's baseline):
- NFL receiving yards f5_career: hot YES -4.64pp / NO +4.64pp; cold YES +3.49pp.
- NFL receptions f5_career: hot YES -3.51pp; cold YES +1.96pp.
- NBA load trend, rebounds: rising minutes YES -0.74pp; falling minutes YES +1.21pp. Threes: falling minutes YES +1.79pp.
- NBA form side gaps within about +/-1pp.

**Sports without player-prop market lines** (reported vs own prior median only, not a market test):
- NCAAB players vs own median: points hot hand +8.35pp, load trend +12.34pp; rebounds hot +6.08pp, load trend +11.95pp; assists hot +3.05pp; threes hot -0.44pp. Same median-relative pattern as the module. NCAAB team spreads show form priced or slightly overpriced.
- MLB team margin vs own median: hot margin -11.72pp, margin_f5_season -10.57pp, streak -10.91pp (mean reversion). No MLB market lines to test.
- NCAAF team margin vs own median: mixed, within +/-6pp. Against NCAAF closing lines, only the totals L3 fade above stands out, and it fails BH.

**Which form signals beat the market, and which are priced in:**
- Beats the market after BH: NFL receiving yards short-term form and hot hand, in the fade direction (NO/under on hot receivers, YES/over on cold receivers). Shadow hypothesis only.
- Directional but not BH: NFL receptions short form fade; NBA rebounds and threes minutes-trend fade; NBA threes facing weak defenses; NFL margin_f5 momentum; NHL current margin form; NCAAB scoring-form fade; NCAAF totals L3 fade.
- Already priced in: NBA points/rebounds/assists/threes hot hand and L3/L5/L10 form; NHL points and SOG form; NFL rush yards form; NBA and NHL team form on spreads and totals.

## 9. Feature disposition

Stay in shadow testing only, graded against market lines:
- NFL receiving yards/receptions short-term form and stat-specific hot hand, fade direction.
- NBA rebounds/threes minutes-trend fade.
- Player-level NBA B2B YES (post-hoc, 19 games).
- Teammate-out x B2B vacated minutes, pregame injury-report version.
- NFL and NHL margin_f5 team form (not BH).

Dead for market purposes (median-relative only, or null):
- rotation_trust_delta and load trend as a general edge, acwr_7_28, NBA/NHL/NCAAB hot hand as momentum, revenge games, milestones, MLB altitude as an energy effect, raw travel miles.

Nothing is fit to move toward live. Promotion needs the scorer fixes in section 6, then forward shadow grading against the market and the ask on pre-registered samples with game-cluster CIs and BH.

## 10. Checklist coverage and missing items

- Baselines: headline lifts use the player median, not the market (must-fix).
- Leakage: none found in the reviewed features; holdout excluded.
- Statistics: BH counts correct, but the family is mostly median tests; clustering is unpaired and player clustering ignored; p-value floor.
- Sports causality: B2B mechanism is partly right (vacated minutes) but conditioned on playing and on availability known before tip not separated.
- Shadow vs live: shadow-only in practice, but the scorer does not compute player features and misuses market price as base probability.
- Telemetry: not through \`emit\`.

## Required fixes

1. Relabel every "main-line" result as "vs player prior median" and report market-relative log loss, Brier and residual gaps.
2. Rewrite the B2B claim: all-side difference not significant; YES-only not significant at game level; player-level YES result is post-hoc; minutes gain conditioned on playing and vacated minutes.
3. Replace the fixed 0.25 hot-hand shrink with sport/stat reliability, and compute hot hand on each prop's own stat.
4. Fix the shadow scorer and telemetry (section 6).
5. Build MLB 2026 team features before next season; disclose NCAAF abbreviation coverage.
6. Use paired game-cluster bootstrap and count shared games once.
