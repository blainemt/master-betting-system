# Notes — modeling (read Nov 24 2026; catalog ids in LIT_CATALOG.csv)

## L045 Machine learning for sports betting: should model selection be based on accuracy or calibration? — Walsh, Joshi (2024)
- URL: https://arxiv.org/abs/2303.06021  · read via firecrawl_page
- Market: NBA moneyline
- Claim: Selecting models by calibration (ECE) instead of accuracy gave much higher betting returns (corrigendum 2025 trimmed magnitudes).
- Method / data: Model selection experiment, Kelly/fixed staking / NBA seasons
- Relevance to us: 5/5

## L050 Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula approach — (arXiv 2611.10152) (2026)
- URL: https://arxiv.org/html/2611.10152v1  · read via firecrawl_page
- Market: NBA player props / SGP
- Claim: Per-player Gaussian copula over pts/reb/ast (fit on prior games only) beats independence at all 27 threshold combos, with big gains at high joint thresholds; Gumbel/nonparametric no better.
- Method / data: Gaussian copula, rolling fit / ~22,000 player-games
- Relevance to us: 5/5

## L046 Accuracy Without Profit: A Statistical Evaluation of ML in EPL Betting — (Qeios) (2025)
- URL: https://www.qeios.com/read/7A61RS  · read via firecrawl_page
- Market: EPL 1X2
- Claim: XGBoost/LightGBM/RF with walk-forward validation are statistically distinct from odds (Diebold-Mariano) yet unprofitable vs market consensus.
- Method / data: Walk-forward, DM tests / EPL 2000-2021
- Relevance to us: 4/5

## L049 Forecast Sports Outcomes under Efficient Market Hypothesis (odds-to-probability) — (arXiv 2604.17194) (2026)
- URL: https://arxiv.org/abs/2604.17194  · read via firecrawl_page
- Market: multi
- Claim: Proposes odds-only and data-fitted conversions of odds to probabilities that beat proportional/Shin/power de-vig as a benchmark.
- Method / data: De-vig methods comparison / multi-sport odds
- Relevance to us: 4/5

## L057 Modeling Player and Team Performance in Basketball — Terner, Franks (2021)
- URL: https://doi.org/10.1146/annurev-statistics-040720-015536  · read via openalex_abstract
- Market: NBA
- Claim: Review: hierarchical shrinkage, spatial models, player tracking; small-sample shrinkage key for player rates.
- Method / data: Review / NBA
- Relevance to us: 4/5

## L060 How often does the best team win? A unified approach to understanding randomness in North American sport — Lopez, Matthews, Baumer (2018)
- URL: https://doi.org/10.1214/18-AOAS1165  · read via openalex_abstract
- Market: NBA/NFL/NHL/MLB
- Claim: State-space model on betting-market data: NBA most deterministic, NHL/MLB closest to coin flips; home advantage and team strength evolve within season.
- Method / data: Bayesian state-space on market lines / ~10 seasons, 4 leagues
- Relevance to us: 4/5

## L061 Estimating the competitive impact of rest differential in the NFL — (arXiv 2408.10867) (2024)
- URL: https://arxiv.org/pdf/2408.10867  · read via firecrawl_page
- Market: NFL
- Claim: Bye-week and mini-bye rest advantages now show no significant competitive edge; bye advantage declined after the 2011 CBA.
- Method / data: Bayesian state-space on outcomes and market data / NFL
- Relevance to us: 4/5

## L048 Sports prediction and betting models in the machine learning age: the case of tennis — Wilkens (2021)
- URL: (OpenAlex)  · read via openalex_abstract
- Market: tennis
- Claim: ML models barely beat bookmaker implied probabilities; no consistent profit.
- Method / data: Comparison of ML vs odds / tennis 2010-2019
- Relevance to us: 3/5

## L051 Uncertainty-Aware Machine Learning for NBA Forecasting in Digital Betting Markets — Montrucchio et al. (2026)
- URL: https://www.mdpi.com/2078-2489/17/1/56  · read via firecrawl_page
- Market: NBA moneyline
- Claim: MC-dropout RNN with shot-chart embeddings gives calibrated probabilities; uncertainty filters bets.
- Method / data: RNN + MC dropout vs XGBoost/logit / NBA seasons
- Relevance to us: 3/5

## L053 Expected by Whom? A Skill-Adjusted Expected Goals Model for NHL — (arXiv 2511.07703) (2025)
- URL: https://arxiv.org/html/2511.07703  · read via firecrawl_page
- Market: NHL
- Claim: LightGBM xG with shooter and goalie skill features improves shot-outcome prediction over location-only xG.
- Method / data: Gradient boosting, skill features / NHL spatiotemporal shots
- Relevance to us: 3/5

## L054 Modelling Association Football Scores and Inefficiencies in the Football Betting Market — Dixon, Coles (1997)
- URL: https://doi.org/10.1111/1467-9876.00065  · read via openalex_abstract
- Market: soccer
- Claim: Poisson with low-score dependence and time-decay weights; model-based betting strategy showed positive returns then.
- Method / data: Bivariate-ish Poisson + time decay / English league
- Relevance to us: 3/5

## L055 Analysis of sports data by using bivariate Poisson models — Karlis, Ntzoufras (2003)
- URL: https://doi.org/10.1111/1467-9884.00366  · read via openalex_abstract
- Market: soccer / water polo
- Claim: Bivariate Poisson with covariance term captures score correlation and draw inflation better than independent Poisson.
- Method / data: Bivariate Poisson / soccer
- Relevance to us: 3/5

## L056 Bayesian hierarchical model for the prediction of football results — Baio, Blangiardo (2010)
- URL: https://doi.org/10.1080/02664760802684177  · read via openalex_abstract
- Market: soccer
- Claim: Hierarchical priors shrink team attack/defence; mixture prior reduces overshrinkage.
- Method / data: Bayesian hierarchical Poisson / Serie A
- Relevance to us: 3/5

## L047 A Systematic Review of Machine Learning in Sports Betting — Galekwa et al. (2024)
- URL: https://arxiv.org/html/2410.21484v1  · read via firecrawl_page
- Market: multi
- Claim: Survey: most ML-betting papers lack OOS profitability vs closing odds and rarely report calibration.
- Method / data: Systematic review / literature
- Relevance to us: 2/5

## L052 Stacked ensemble model for NBA game outcome prediction — He, Choi (2025)
- URL: https://pmc.ncbi.nlm.nih.gov/articles/PMC12357926/  · read via openalex_abstract
- Market: NBA
- Claim: Stacking several base learners improves accuracy modestly over single models.
- Method / data: Stacking / NBA
- Relevance to us: 2/5

## L058 Estimating player contribution in hockey with regularized logistic regression — Gramacy, Jensen, Taddy (2013)
- URL: https://doi.org/10.1515/jqas-2012-0001  · read via openalex_abstract
- Market: NHL
- Claim: Regularized (lasso-style) regression separates player effects from teammates; heavy shrinkage needed.
- Method / data: Regularized logistic regression / NHL goals
- Relevance to us: 2/5

## L059 TrueSkill: A Bayesian Skill Rating System — Herbrich, Minka, Graepel (2007)
- URL: (NeurIPS 2006)  · read via openalex_abstract
- Market: ratings
- Claim: Gaussian belief over skill with uncertainty; updates by message passing; handles teams.
- Method / data: Bayesian rating / Xbox matches
- Relevance to us: 2/5
