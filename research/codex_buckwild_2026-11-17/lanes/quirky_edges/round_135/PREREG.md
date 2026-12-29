# Round 135 preregistration — before outcomes

Paper only. Historical replay is development, not a fresh forward test: these NBA seasons have been repeatedly exposed. No sealed 2026–27, H_SPREAD, PREREG_R18F_NFL_QBREC or other holdout is read. The 2021–22 season is unavailable in this source. No model promotion is possible from this replay; a separately committed prospective test, before games, with timestamped sized native Kalshi asks and settlement is required.

## Split and provenance

Read only seasons 2022–2025 (season starting year) from `research/quirky_edges/data/nba_games_pbp.parquet` and `nba_joined.parquet`; 2022–23 and 2023–24 training, 2024–25 and 2025–26 separate validation. Regular season only. At least 100 training games and 100 games / 30 dates in each evaluation season. Join exact ID, season, normalized team names and date; reject inconsistent regulation and final scores. Histories update after whole game dates, reset every season, and require at least five prior valid games for each team. Target = full-game over closing total including overtime; pushes excluded. Five-game histories use regulation half FTA fields only; require all four nonnegative half-FTA fields and quarter scores for historical game validity. Source completion and historical availability are not certified.

## Fixed five original proposals

For each team's prior valid game, F1 = team first-half FTA, F2 = team second-half FTA, O1 and O2 opponent first- and second-half FTA. For each team calculate five-game mean unless otherwise stated. These are locally original feature specifications, not an assertion of global novelty. Both signs may win or lose; all tests two-sided.

1. **Offensive late shift:** sum across the two teams of mean(F2−F1). Late foul/bonus profile may raise or lower total.
2. **Defensive late shift:** sum across teams of mean(O2−O1). Late concession may lead to more scoring or a slower clock.
3. **Offense/defense late mismatch:** abs(home mean(F2−F1) − visitor mean(O2−O1)) + abs(visitor mean(F2−F1) − home mean(O2−O1)). Alignment or mismatch may move either way.
4. **Whistle timing instability:** sum across teams of population SD(F2−F1) across the five games. Volatility may signal more or fewer points.
5. **Recent late-whistle shock:** sum across teams of latest (F2−F1) minus the preceding four-game mean. Momentum or mean reversion may dominate.

Baseline predictors: no-vig over-probability logit from listed historical bookmaker close, quoted closing total, home spread, average team prior-five regulation game totals, and sum of teams' mean(F1+F2). Ridge logistic regression, standardized using training means/SD, penalty .01 on non-intercept slopes, intercept unpenalized. Fit one baseline and five separate challengers, same training and regularization; clip probabilities to [.001,.999]. Report log loss, Brier and calibration vs no-vig bookmaker baseline. These book prices are neither native Kalshi asks nor evidence of fills. The proxy is a historical diagnostic only; native-price economic gate is explicitly untested.

## Statistics and economics

Five predictive hypothesis tests plus five corresponding planned native-price economic slots fixed at p=1 when absent, family m=10 for BH and BY. Score log loss gain = baseline minus challenger; obtain 95% intervals via 10,000 date-cluster bootstrap draws and two-sided p via 20,000 date-cluster Rademacher sign flips (+1 correction). Dates cluster games; cross-date team dependence remains unresolved. A developmental lead requires pooled gain's lower CI >0, BY q<.10 and positive gain in BOTH evaluation seasons with minimum counts. Otherwise NOT_GO; even a lead cannot be promoted. Round 134 documented >=308 predictive tests (>=313 including both R126 versions): add the number actually performed, while the overall adaptive project-wide search is unknown.

For descriptive historical comparison only, convert bookmaker over and under American close prices into hypothetical binary prices. Choose at most one side per game using forecast less price less fee, requiring positive estimated edge; choose the larger edge. Per-contract profit = win − P − 0.07*P*(1−P), ROI = summed profit / summed P, and recompute with ask+1 cent and fee recomputed. Date-cluster bootstrap ROI intervals. These are not real Kalshi asks, executable orders, native paper fills or evidence of market profitability. Actual native ask ROI, native calibration and native log loss remain unknown absent independent evidence.

Paper 750x+ joint probabilities, maker-priced payouts, fills and hits are never fabricated. Gross chance required is 1/750 or 1/1000 before costs. Forward visiting-player assist and block work remains open at the existing >=150 legs and positive 90% LCB of hit-minus-mid/no-vig, with costs and proper quote custody. A single successful ticket would not validate a model.

## Boundaries

Work only in round_135, except authorized append-only shared logs when safe. Local candidate catalog and handoff do not mutate shared frozen or simultaneous lane files. Firecrawl's mandatory shared cache, credit accounting and hidden-instruction log cannot be written under the round-only boundary; do not bypass guard or silently change the shared collector. Online leads and current-season half lines are not tested unless separately authorized and captured within scope. The local scoreboard discloses all unknowns. Do not place bets, RFQs, orders or tickets.
