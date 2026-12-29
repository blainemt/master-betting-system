# Notes — backtesting (read Nov 24 2026; catalog ids in LIT_CATALOG.csv)

## L069 The Probability of Backtest Overfitting — Bailey, Borwein, López de Prado, Zhu (2016)
- URL: https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf  · read via firecrawl_page
- Market: methodology
- Claim: Hold-out is unreliable when many configurations are tried; CSCV estimates PBO = probability the in-sample best is below median OOS.
- Method / data: Combinatorially symmetric cross-validation / sims
- Relevance to us: 5/5

## L070 The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality — Bailey, López de Prado (2014)
- URL: https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf  · read via firecrawl_page
- Market: methodology
- Claim: Adjust the best Sharpe for number of trials, their variance, skew/kurtosis and sample length; report trial counts.
- Method / data: DSR formula / theory
- Relevance to us: 5/5

## L072 ...and the Cross-Section of Expected Returns — Harvey, Liu, Zhu (2016)
- URL: https://people.duke.edu/~charvey/Research/Published_Papers/P118_and_the_cross.PDF  · read via firecrawl_page
- Market: methodology (finance)
- Claim: After hundreds of tested factors, a new factor needs t>3.0; use Bonferroni/Holm/BHY across ALL tests ever tried.
- Method / data: Multiple-testing framework / 316 factors
- Relevance to us: 5/5

## L074 SAFFRON: an adaptive algorithm for online control of the false discovery rate — Ramdas, Zrnic, Wainwright, Jordan (2018)
- URL: (ICML)  · read via openalex_abstract
- Market: methodology
- Claim: Online FDR (alpha-investing/LORD/SAFFRON) controls FDR over an unbounded stream of tests arriving over time.
- Method / data: Online FDR / -
- Relevance to us: 5/5

## L076 Leakage in data mining: Formulation, detection, and avoidance — Kaufman, Rosset, Perlich, Stitelman (2012)
- URL: https://doi.org/10.1145/2382577.2382579  · read via openalex_abstract
- Market: methodology
- Claim: Leakage via features/labels available only after prediction time is pervasive; enforce "learn-predict separation" by timestamp.
- Method / data: Taxonomy + case studies / -
- Relevance to us: 5/5

## L071 Pseudo-Mathematics and Financial Charlatanism: Backtest Overfitting — Bailey, Borwein, López de Prado, Zhu (2014)
- URL: (OpenAlex)  · read via openalex_abstract
- Market: methodology
- Claim: Minimum backtest length grows with number of configurations tried; most published backtests overfit.
- Method / data: MinBTL / theory
- Relevance to us: 4/5

## L073 The control of the false discovery rate in multiple testing under dependency — Benjamini, Yekutieli (2001)
- URL: https://doi.org/10.1214/aos/1013699998  · read via openalex_abstract
- Market: methodology
- Claim: BH valid under PRDS; BY (divide by harmonic sum) valid under arbitrary dependence.
- Method / data: FDR theory / -
- Relevance to us: 4/5

## L079 A Reality Check for Data Snooping — White (2000)
- URL: https://doi.org/10.1111/1468-0262.00152  · read via openalex_abstract
- Market: methodology
- Claim: Bootstrap test of whether the best of many rules beats a benchmark, accounting for search.
- Method / data: Stationary bootstrap / -
- Relevance to us: 4/5

## L075 On the use of cross-validation for time series predictor evaluation — Bergmeir, Benítez (2012)
- URL: https://doi.org/10.1016/j.ins.2011.12.028  · read via openalex_abstract
- Market: methodology
- Claim: Blocked CV for time series; standard shuffled CV can be optimistic with dependence.
- Method / data: Empirical comparison / -
- Relevance to us: 3/5

## L077 A survey on concept drift adaptation — Gama et al. (2014)
- URL: https://doi.org/10.1145/2523813  · read via openalex_abstract
- Market: methodology
- Claim: Drift detection (DDM, ADWIN) and windowing/reweighting for non-stationary streams.
- Method / data: Survey / -
- Relevance to us: 3/5

## L078 Bayesian Online Changepoint Detection — Adams, MacKay (2007)
- URL: https://arxiv.org/abs/0710.3742  · read via openalex_abstract
- Market: methodology
- Claim: Run-length posterior gives online regime-change detection.
- Method / data: BOCD / -
- Relevance to us: 3/5

## L080 How Bad Sports Betting Research Can Lead to Bad Sports Betting Regulations — Walker (2025)
- URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5490526  · read via firecrawl_page
- Market: methodology/policy
- Claim: Methodological weaknesses (causal claims from correlational data) are common in sports-betting research.
- Method / data: Critical review / literature
- Relevance to us: 1/5
