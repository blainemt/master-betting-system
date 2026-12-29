# Round 134 preregistration — before test results

Paper only. Hypothesis: the shape and variability of prior regulation quarter *team margins*, a proxy for how rotations or game scripts change competitive pressure, may add information to closing-book NBA full-game total probabilities in either direction. These are developmental tests on repeatedly exposed history, not independent forward evidence. No 2026–27, H_SPREAD or PREREG_R18F_NFL_QBREC data are accessed. No changes to frozen tests, live systems or source data.

## Data and split

Use existing `research/quirky_edges/data/nba_games_pbp.parquet` and `nba_joined.parquet`, season start years 2022–2025 only. Read parquet with season predicate and only necessary columns. Train on 2022–23 and 2023–24, evaluate separately on 2024–25 and 2025–26 (exposed), and pool for inference. 2026–27 is sealed: do not inspect. Full-game totals include overtime; only regulation quarters construct features. Require matched game ID, teams/date, score consistency, regular season, valid paired closing odds and line, and exclude pushes. Histories are computed before the odds join, with at least five prior same-season games per team, updated only after every game on a date has been scored. No forecast claims about historical availability of subsequent data revisions. Require >=100 training games and >=100 validation games and >=30 dates in each season.

## Five fixed original specifications

For team t and each of its preceding five games, let quarter margins m1…m4 be its own points minus the opponent's points, and define swing S=(m3+m4)−(m1+m2), alternating A=m1−m2+m3−m4, and closure C=m4−(m1+m2+m3)/3. H and V are the present home and visiting teams. No direction is chosen after observing results.

1. H five-game mean S minus V five-game mean S: relative second-half margin-shift mismatch.
2. Sum of the standard deviations of S for H and V: competitive-pressure swing instability.
3. Sum of absolute means of A for H and V: rotation-like alternating margin imprint.
4. Absolute difference between H and V five-game mean C: late-quarter closure mismatch.
5. Sum of H and V last-game C minus their respective prior-four mean C: abrupt margin-closure shift.

These five specifications are original to this round as combinations; exhaustive global novelty is not asserted. They may improve or worsen prediction. Fixed logistic baseline = no-vig paired closing-book over logit, closing total, home spread, and average H/V prior-five regulation game totals. Standardize on train, ridge penalty 0.01 on slopes, intercept unpenalized. Fit once on discovery and do not refit in validation. Fit each challenger separately by adding only its fixed feature. Target = full-game over (pushes removed); clip probabilities to [.001,.999]. Report base and book log loss, Brier and calibration on identical observations, and seasonal and pooled baseline-minus-challenger log-loss gains.

## Testing, economics, and gate

Family is ten fixed slots: five two-sided predictive tests and five native-price economic tests, unavailable tests assigned p=1. Date-cluster 20,000 Rademacher sign flips (+1 numerator/denominator), 10,000 date-cluster bootstrap 95% CIs, games on the same date grouped; report limitations of dependence between repeated teams across dates. Apply BH and BY to all 10. A developmental lead requires positive pooled gain, positive 95% lower bound, BY q<.10, and positive gain in each validation season meeting counts. Otherwise fixed specification NOT_GO. No retrospective lead can be promoted. Prior documented lower bound 303 predictive tests (308 counting both R126 versions); add five and state that wider family is unknown.

Descriptive only: convert paired American closing book prices to binary probabilities; select at most one side per game using larger positive predicted edge after fee. These are not native Kalshi asks or evidence of fills. For price P and win indicator Y, fee=0.07*P*(1−P), net=Y−P−fee, ROI=sum(net)/sum(P). Recalculate at P+0.01 and omit price >=1, use 10,000 date-cluster bootstrap ROI CIs. A native economics test requires an independently committed pregame forecast, matching pregame timestamped sized Kalshi ask and correct settlement; without those, mark unavailable and assign p=1. Real ask ROI, native calibration, and actual joint expected value remain unknown.

## Operational bounds

Only write under round_134. No Firecrawl guard or harvest if their mandatory shared-file writes violate that scope; never bypass budget or hidden-instruction safeguards. Keep local catalog and handoff for later ingestion. Report ticket construction/quote/settlement counts honestly and the 750x/1000x gross break-even rates, never invent fills. Test only after this file is committed locally. No promotion without a new prospective preregistered OOS test, 2026–27 sign check where authorized, native prices and standing gates.
