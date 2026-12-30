# Nightly deep 2026-12-30 — PREREG

## Part A: evaluation and calibration
Evaluate settled data through 2026-12-29 PT with the same filters as 2026-12-28: last live pre-tip tracker quote per ticker and side; placed legs deduplicated by ticker and side. Preserve Dec 28 settlement results, then add current forward-tracker results and placed-leg grades. For tracker tickers without a result, fetch native public Kalshi settlements (3 concurrent requests). Restrict to binary settled results.

Sports: NBA, NHL, NFL, MLB, CFB, CBB. Report any sport with no eligible rows. Compare cumulative and newly settled results with Dec 28, separately for each sport.

Delta = model minus Kalshi ask for Brier and log loss; 1,000 game-cluster bootstrap draws, 95% CI. Positive delta means the model is worse.
ROI uses one contract per leg and fee ceil(0.07*p*(1-p)*100)/100. Edge legs: probability > ask + fee.

Calibration form: q = ask + w*(served_p - ask), w on a 0 to 1 grid of 0.01, minimizing log loss.
- First apply Dec 28 frozen_calibration_candidates.json unchanged to rows newly settled since Dec 28 and to Dec 29.
- Refit a cell only if it has newly settled rows and at least 30 total rows. Daily walk-forward uses only earlier dates, at least 3 dates and 30 rows. Cells without new data carry forward the Dec 28 candidate.
- Cells: NBA served >=95%, NFL served 80–90%, NBA/NHL spreads, totals and team totals, CFB. Game-line series pool main and alternate rungs; price bands (ask <=20%, 20–80%, >=80%) are secondary proxies for off-main rungs.
- Freeze refits for future dates. All candidates are paper only.
- Promotion to SHADOW_PAPER requires the V5 gate: at least 100 games and 30 dates per cell after freeze, both Brier and log-loss confidence intervals below zero, and Holm p<0.05. Short current-season windows cannot by themselves certify promotion.

Degradation flag: a cohort whose game-clustered 95% CI for model-minus-ask Brier is entirely above zero, or a material worsening versus Dec 28 (cumulative ΔBrier increase of at least 0.0002, or loss of a previously significant advantage). Rollback only through the project's normal scripts and only if a specific live change is isolated as the cause. GB-206 and GB-208 were committed after the Dec 29 slate (Dec 30), and Batch 22 is not treated as live unless evidence shows it served Dec 29; report retrospective diagnostics only.

The new experiment will be preregistered in a separate commit before its scoring.

## Part B: CBB position-specific defensive matchups
Backlog: B-MAT-01 / B-MAT-02 (specific matchups; defense-vs-position), applied to CBB game lines under B-DAT-08. Two-sided hypothesis.

Novelty: searched preregistrations, reports, IDEA_QUEUE.md, NEGATIVE_RESULTS.md, MASTER_FINDINGS.md, ALL_TIME_IDEAS_INVENTORY.md, REPEATED_AS_NEW.md, the backlog, nightly_deep_* and git history. Prior defense-vs-position tests concern NBA and NFL player props (FBQ-166 and others). Prior CBB tests cover referee crews, tempo mismatch, games-played dispersion, height/physicality, three-point attack versus three-point defense, travel/rest, form, continuity, and Dec 28 transfer production. No prior CBB test was found of the positional composition of a team's current rotation against the opponent's position-specific scoring, rebounding and turnover residuals.

Hypothesis: a CBB team gains or loses points, rebounds or possessions when its rotation concentrates those actions in positions against which today's opponent has performed unusually poorly or well. The market may under- or over-price this specific matchup; the effect may differ early in the season.

### Features (strictly earlier Pacific game days)
- Data: data/cbb games, closing lines and player boxes for seasons 2022–23 through 2026–27. Positions: guards, forwards, centers. A player's position comes from earlier recorded appearances.
- Each team has exponentially weighted offense by statistic (points, rebounds, turnovers) and position, decay 0.90 per game, shrunk toward the running league mean with 3 games.
- A defense's residual for a game is the opponent's actual statistic by position minus that opponent's pregame expectation. Defense residuals decay 0.95 per game and shrink with 5 games.
- At each new season, team offense and defense states retain 40%; player statistics retain 60%; Elo regresses 25% toward 1500.
- Current rotation: last 5 team games with player boxes. Weight each player by minutes times the player's shrunk per-minute rate for that statistic, then sum into position shares.
- Controls per offense-defense direction: team's expected points; opponent's overall defensive residuals for points, rebounds and turnovers (opponent turnovers are forced turnovers).
- New features: for each statistic, current rotation's weighted defensive residual minus the defensive residual weighted by league position shares. Add each feature multiplied by 8/(8+minimum games played this season by either team). Total 6 new features.
- Margin markets use home minus away; totals use sums. No current-day or future game enters features. Perturbation check required.

### Folds and models
1. Train 2023–24, test 2024–25.
2. Train 2023–24 through 2024–25, test 2025–26.
3. Train 2023–24 through 2025–26, test 2026–27 through 2026-12-29.
2022–23 is warm-up only. Assert zero game overlap, including across markets. Exclude CBB games on 2026-11-29 from training and scoring; do not open Round 450 capture data.

Historical targets: home win, home cover against closing spread, over against closing total, using no-vig bookmaker closing probabilities. Exclude pushes. Missing spread/total odds use -110/-110 only if the line exists.
Baseline: L2 logistic regression (C=1) on logit(market), Elo difference, and controls. Challenger adds the new features. Fixed secondary histogram gradient boosting challenger (max_depth=3, max_iter=100, learning_rate=0.05, min_samples_leaf=100, l2_regularization=10, random_state=20261230) cannot rescue a failed primary test.

### Real Kalshi
Last pregame quote per ticker from research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet; then additional contracts from research/ncaab/capture/settled_last_pretip.parquet only when native Kalshi binary settlement exists; then remaining forward-tracker CBB contracts. Apply each fold's frozen bookmaker-trained models to Kalshi midpoint. Secondary Kalshi-native fit trains on 2025–26 Kalshi contracts and tests 2026–27. Exclude outcomes inconsistent with final scores. Historical Kalshi data are exposed, not a sealed holdout.

### Decision
Primary tests: challenger minus baseline log loss for moneyline, spread and total, pooled across historical folds, and pooled Kalshi challenger minus baseline log loss. Holm correction across four tests. Game- and date-clustered bootstrap 95% CIs, 2,000 draws.
A winner requires: challenger improves both log loss and Brier in at least two of three historical folds and pooled; pooled historical Holm p<0.05; pooled real-Kalshi challenger beats both calibrated baseline and Kalshi ask on log loss and Brier; positive fee-inclusive ROI on real Kalshi asks. Only a winner proceeds through the normal promotion path and its approval requirements. Otherwise promote nothing.
Fee: ceil(0.07*p*(1-p)*100)/100 per contract. Select a side when predicted probability exceeds ask + fee.
Freeze models fitted through 2025–26.

## Part C: forward score of Dec 28 frozen experiment
Apply research/nightly_deep_2026-12-28/frozen_experiment.json unchanged to native-settled real Kalshi CBB contracts for games on 2026-12-28 and 2026-12-29 PT. Exclude every game present in Dec 28 CBB historical data through 2026-12-27. Report challenger versus baseline and versus Kalshi ask, and fee-inclusive ROI. No refit.

## Execution amendment
The first new-experiment run retrieved captured-contract settlements one event at a time and stalled under Kalshi rate limits. It was cancelled before any experiment result was returned. The rerun requests the same native public Kalshi settlements in batches of 60 tickers. Features, folds, cohorts and decision rules are unchanged.
