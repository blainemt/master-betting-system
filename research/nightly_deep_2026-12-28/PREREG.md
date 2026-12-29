# Nightly deep 2026-12-28 — PREREG

## Part A: evaluation and calibration
Evaluate settled data through 2026-12-27 PT with the same filters as 2026-12-27: last live pre-tip tracker quote per ticker and side; placed legs deduplicated by ticker and side. Preserve existing settlement results. For tracker tickers without a result, fetch native public Kalshi settlements; include only binary yes/no settled markets. Scalar, void, and open markets are excluded.

Calibration form: q = ask + w*(served_p - ask), w on a 0 to 1 grid of 0.01, minimizing log loss.
- First apply last night's frozen_calibration_candidates.json unchanged to rows newly settled since last night and to Dec 27.
- Refit a cell only if it has newly settled rows and at least 30 total rows. Daily walk-forward uses only earlier dates, at least 3 dates and 30 rows. Cells without new data carry forward last night's candidate.
- Cells: NBA served >=95%, NFL served 80–90%, NBA/NHL spreads, totals and team totals, CFB. Game-line series pool main and alternate rungs; price bands (ask <=20%, 20–80%, >=80%) are secondary proxies for off-main rungs.
- Freeze refits for future dates. All candidates are paper only.
- Promotion to SHADOW_PAPER requires the V5 gate: at least 100 games and 30 dates per cell after freeze, both Brier and log-loss confidence intervals below zero, and Holm p<0.05. Short current-season windows cannot by themselves certify promotion.
- Degradation flag: a cohort whose game-clustered 95% CI for model-minus-ask Brier is entirely above zero, or a material worsening versus last night. Flag only; no live changes.

ROI uses one contract per leg and fee ceil(0.07*p*(1-p)*100)/100. Edge legs: probability > ask + fee.

## Part B: CBB transfer and returning-player production priors
Backlog: P15 / B-FORM-06 / X-27, applied to the CBB priority gap B-DAT-08. Two-sided hypothesis.

Selection: the NHL goalie-pull/empty-net hypothesis queued in 4583ea0a9 was already tested on NHL spreads and totals by nightly_deep_2026-12-04, and on NHL props in rounds 512, 519, 522 and 524. CBB is the sport where the served model loses most to Kalshi.

Novelty: searched git history, IDEA_QUEUE.md, LOOK_LEDGER.jsonl, NEGATIVE_RESULTS.md, MASTER_FINDINGS.md and the backlog for transfer-player and prior-season player production tests. Existing CBB models use returning-minute share only; no prior test of opponent-adjusted prior-season production carried by transfer players was found.

Hypothesis: the market under- or over-weights the previous-season quality of a college team's current rotation, particularly incoming transfers, beyond returning-minute continuity. The effect may be stronger early in the season.

### Features (strictly earlier Pacific game days)
- Player production: Hollinger Game Score per 40 minutes = (PTS + 0.4 FGM − 0.7 FGA − 0.4 (FTA − FTM) + 0.7 OREB + 0.3 DREB + STL + 0.7 AST + 0.7 BLK − 0.4 PF − TOV) × 40 / minutes.
- Previous-season player value: previous season's Game Score shrunk toward 8 per 40 with 200 minutes, plus 0.25 × that player's previous primary team's shrunk average scoring margin (5 games shrinkage). Primary team = team with most minutes.
- Current rotation: the team's last 5 games in the current season. Weight each player by minutes played in those games.
- Classify players as returning (previous primary team is current team), transfer (previous primary team differs), or unknown (no previous-season record).
- Controls: transfer minutes share; returning minutes share; unknown minutes share is the complement.
- New features: transfer contribution = sum over transfers of minute share × (previous value − 8)/10; returning contribution = same for returning players; production gap = sum over known players of minute share × (previous value − current-season shrunk Game Score per 40)/10. Each also multiplied by early-season weight 8/(8 + team's current-season games).
- No current-day or future game enters features. A perturbation check must confirm this.

### Folds
Season ending years. 2022–23 supplies player history only.
1. Train 2023–24, test 2024–25.
2. Train 2023–24 through 2024–25, test 2025–26.
3. Train 2023–24 through 2025–26, test 2026–27 through 2026-12-27.
Assert zero game overlap. Exclude CBB games on 2026-11-29 from all training and scoring to preserve the November 29 holdout; do not open Round 450 capture data.

### Models
- Historical targets: home win, home cover against closing spread, over against closing total, using no-vig bookmaker closing probabilities. Exclude pushes. Missing odds use -110/-110 only if the line exists.
- Baseline: L2 logistic regression (C=1) on logit(market), Elo difference, and control features (differences for margin markets, sums for totals). Challenger adds the new features. Also report raw market.
- Secondary fixed nonlinear challenger: histogram gradient boosting residual-free model is not used; instead fit a histogram gradient boosting classifier on the same challenger inputs with fixed settings (max_depth=3, max_iter=100, learning_rate=0.05, min_samples_leaf=100, l2_regularization=10, random_state=20261228). This is secondary and cannot rescue a failed primary test.
- Real Kalshi: last pregame quote per ticker from research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet, plus forward-tracker CBB legs for later dates. Apply the fold's frozen bookmaker-trained models to Kalshi midpoint. For 2026–27, a secondary Kalshi-native fit trains on 2025–26 Kalshi contracts only.
- Kalshi orientation must agree with final scores; report and exclude mismatches.

### Decision
Primary tests: challenger minus baseline log loss for moneyline, spread and total, pooled across the three historical folds, and pooled Kalshi challenger minus baseline log loss. Holm correction across these four tests. Game- and date-clustered bootstrap 95% CIs, 2,000 draws.
A shadow candidate requires: challenger improves both log loss and Brier in at least two of three historical folds and pooled; pooled historical Holm p<0.05; pooled real-Kalshi challenger beats both calibrated baseline and Kalshi ask on log loss and Brier; positive fee-inclusive ROI on real Kalshi asks. Any winner is at most SHADOW_PAPER and needs Blaine's approval. NCAAB remains excluded from live betting.
Fees: ceil(0.07*p*(1-p)*100)/100 per contract. Select a side when predicted probability exceeds ask + fee.
Freeze models fitted on 2023–24 through 2025–26 for comparison and future paper use.
