# Round 133 preregistration — frozen before outcomes

Paper only. A developmental predictive test of five new round-specific NBA quarter-profile specifications, not proof of a globally novel idea or of an executable edge. Related single-prior-game quarter tests exist in quirky rounds 34–37 and 55; R132 tested different prior-five half-profile features. No sealed data are opened, including 2026–27, H_SPREAD and PREREG_R18F_NFL_QBREC. Reused 2024–25 and 2025–26 are exposed research seasons, not independent forward evidence. Promotion requires a fresh prospective preregistration before the games, native sized Kalshi asks and the standing promotion gates.

## Discovery, validation, and sealed period

Use only NBA regular-season source rows labeled season 2022–2025 (start year). Seasons 2022–23 and 2023–24 are training/discovery; fixed separate validation seasons 2024–25 and 2025–26. 2026–27 is sealed and not read. At least 100 valid training observations, and 100 games and 30 dates per validation season, are required for a lead. The 2022–23 book odds may be missing: report source coverage, not substitute other seasons. Only games with valid paired closing-book odds, line and final scores are scored; pushes are excluded, logged. Normalize the known team abbreviations and demand matching IDs, date, teams and regulation-versus-final consistency. Histories use at least five prior same-season games, built from PBP before price joining and updated only after an entire prior date, so no same-day lookahead. Scores are regulation quarters; game totals settle using final scores including overtime.

## Five hypotheses and model

For each prior game, let Q1–Q4 denote combined quarter points. Let A = Q1−Q2+Q3−Q4 and L = Q4−(Q1+Q2+Q3)/3. Each team's recent five games are used, home H and away V. Examine both directions via signed fitted coefficients and two-sided tests, without choosing a direction after observing outcomes.

1. Sum of each team's mean A (recurring rotation alternation).
2. Home mean L minus visitor mean L (asymmetric late scoring rhythm).
3. Sum of each team's standard deviation of L (late-game pace instability).
4. Absolute difference of the teams' absolute mean A (rotation-rhythm mismatch).
5. Sum across teams of latest A minus the preceding-four mean A (recent rotation rhythm change).

Fixed baseline: standardized book no-vig over logit, quoted closing total, home spread, mean of both teams' prior-five regulation total. Fit logistic regression with intercept and ridge penalty .01 on squared standardized slopes, no penalty on intercept; fit once in discovery and test unchanged in each validation season. Fit each challenger separately with one feature added, same penalty and baseline. Scoring is over vs under final full-game total. Log loss gain = baseline minus challenger; report Brier, log loss and calibration for baseline, challenger and no-vig book. Clipping 0.001–0.999. Baseline includes a sharp market proxy; it is not a native Kalshi price.

## Inference and economics

Ten preregistered test slots: five predictive gains and five corresponding economic forward tests. For each gain, 20,000 two-sided independent date-cluster Rademacher sign-flips, +1 numerator and denominator; 10,000 date-cluster bootstrap draws for 95% confidence intervals. Dates encompass games; dependence across dates from repeated teams is unresolved. Native priced economics unavailable => all five economic p-values = 1. Correct the full family of ten with BH and BY; report both and exact count. A developmental lead requires pooled gain > 0, lower 95% CI > 0, BY q < .10, and positive gain with minimum counts in both validation seasons. If not, NOT_GO for that fixed specification. A lead is still not a promotion, irrespective of historical outcomes. Cumulative documented lower bound: round 132 reported 298 predictive tests, or 303 including both versions of round 126; report +5 and note wider research selection is unknown.

For transparency only, convert the listed over and under American book prices to hypothetical binary prices; no claim that these are Kalshi asks or are executable. Select at most one side per game if forecast minus converted price minus fee is positive; choose larger edge. For binary price P and settled win Y, net return per contract = Y−P−0.07*P*(1−P); ROI is sum net / sum P. Recompute at P+0.01 and drop prices >=1; use 10,000 date-cluster bootstrap draws for ROI intervals. No economic hypothesis is accepted on converted prices. Exact closing-time provenance and depth are unverified. Native ask, executable depth, and feature-specific independent forecasts are required for actual ROI or calibration against Kalshi.

## Audit and reporting

Keep all artifacts in round 133; do not modify shared catalogs, playbook, preregs or protected services. Round-specific catalog identifies five ORIGINAL candidate specifications, without a global novelty assertion. Document unavailable Firecrawl research if its mandatory guard and logging would write outside scope; do not bypass the credit-floor guard. Report model-vs-market, calibration and at-ask ROI as unknown when native evidence is absent; maintain a local scoreboard entry and append to the permitted shared SCOREBOARD if safe. Report paper 750x+ constructions, prices, joint chance and hits truthfully. Do not infer paper fills or create orders or RFQs.
