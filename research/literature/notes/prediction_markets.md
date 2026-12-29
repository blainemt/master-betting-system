# Notes — prediction_markets (read Nov 24 2026; catalog ids in LIT_CATALOG.csv)

## L001 Makers and Takers: The Economics of the Kalshi Prediction Market — Bürgi, Deng, Whelan (2025)
- URL: https://www.ucd.ie/economics/t4media/WP2025_19.pdf  · read via firecrawl_page
- Market: Kalshi all (incl sports)
- Claim: Kalshi prices are informative and sharpen toward close but show a favorite-longshot bias: <10c contracts lose >60% of money; >50c contracts earn small positive returns; Makers (quote posters) outperform Takers, and the FLB pattern differs by side as their model predicts.
- Method / data: Transaction-level returns by price bucket, maker vs taker; simple model with fees + slightly optimistic makers / 300k+ Kalshi contracts 2021-2025
- Relevance to us: 5/5

## L002 Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets — Moshrefi (2026)
- URL: https://arxiv.org/html/2607.14430v1  · read via firecrawl_page
- Market: Kalshi sports moneylines + parlays
- Claim: Calibration depends on time-to-expiry: near-perfect mid-life, departs sharply near expiry (insurance-demand by losing holders). Cross-game Kalshi parlays are overpriced vs product of contemporaneous leg prices, growing with leg count (~3% per-leg multiplicative inflation in median); holds even for legs from well-calibrated TTE regime.
- Method / data: Calibration fits within TTE buckets; parlay price / product-of-legs ratio by leg count; isotonic curves / 23M Kalshi moneyline trades
- Relevance to us: 5/5

## L003 Why the Last Trade Is the Wrong Price: Measuring Favorite-Longshot Bias on Kalshi — Shah (2026)
- URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7658058  · read via firecrawl_page
- Market: Kalshi sports + weather
- Claim: Using the last trade grossly overstates FLB because game markets trade after the outcome is known and prices floor at 1c; FLB must be measured at a pregame timestamp.
- Method / data: Re-measurement of FLB with pre-resolution snapshots / 26,192 settled Kalshi markets
- Relevance to us: 5/5

## L004 Who Calibrates Markets? Evidence from Trader Micro-Data — Kagan, Baiocchi (Kalshi Research) (2026)
- URL: https://kalshi.com/research/kalshi-research-who-calibrates-markets.pdf  · read via firecrawl_page
- Market: Kalshi all
- Claim: Under strict FDR control only ~0.15% of takers forecast significantly better than the markets they trade against; a small skilled group drives price discovery.
- Method / data: Per-trader Brier skill score vs market, takers only, FDR threshold / >1B Kalshi trades Oct 2025-Sep 2026
- Relevance to us: 4/5

## L005 Domain-Specific Calibration Dynamics in Prediction Markets — (arXiv 2602.19520) (2026)
- URL: https://arxiv.org/html/2602.19520v1  · read via firecrawl_page
- Market: Kalshi + Polymarket by domain
- Claim: Calibration decomposes into horizon, domain, domain×horizon and trade-size effects (87% of variance). Sports are well calibrated at short-medium horizons (slope 0.90-1.10) but underconfident beyond one month; weather overconfident short-horizon.
- Method / data: Calibration-slope decomposition / 292M trades, 327k contracts
- Relevance to us: 4/5

## L006 Underreaction, salience, and hot-hand beliefs in sports prediction markets: Kalshi NBA and NFL — Lee, Lee, Lee (2026)
- URL: https://www.sciencedirect.com/science/article/abs/pii/S2214635026001218  · read via firecrawl_page
- Market: Kalshi NBA/NFL in-play
- Claim: Kalshi in-play prices underreact to scoring news (small and large shocks); highlight-like events price slower; runs carry no extra weight (no hot-hand overreaction); deviations exceed cost hurdles but no profit survives conservative costs.
- Method / data: Event-level tests vs play-by-play win-probability benchmark / 41.8M Kalshi transactions, 1,496 games
- Relevance to us: 4/5

## L007 The Favorite-Longshot Bias in Prediction Markets: Evidence from Polymarket — (arXiv 2609.12878) (2026)
- URL: https://arxiv.org/html/2609.12878v1  · read via firecrawl_page
- Market: Polymarket all
- Claim: Dollar-weighted: buys <10c lose 19.3c/$; buys >=90c earn 0.83c/$. Equal-weight: -6.3% vs +0.28%. Grouping by parent event can flip longshot sign: aggregation choice drives the conclusion.
- Method / data: Return by price bucket under several weighting schemes / 588M trades, 2.48M accounts
- Relevance to us: 4/5

## L010 Optimal Market Making in Prediction Markets — (arXiv 2607.17991) (2026)
- URL: https://arxiv.org/html/2607.17991v1  · read via firecrawl_page
- Market: binary event contracts
- Claim: Binary settlement makes optimal quoting differ from classical Avellaneda-Stoikov; inventory risk explodes near resolution, so quotes should widen/skew with time-to-expiry and inventory.
- Method / data: Stochastic control model for binary contracts / theory + sim
- Relevance to us: 4/5

## L014 Correlation-Aware Pricing of Combo Contracts: A Copula-Based Approach — Rashid (2026)
- URL: (OpenAlex)  · read via openalex_abstract
- Market: combos / parlays / prediction-market combos
- Claim: Naive independence pricing of combos is wrong when legs are dependent; copula-based joint pricing corrects the bias.
- Method / data: Copula pricing / sports combos
- Relevance to us: 4/5

## L008 The Anatomy of a Decentralized Prediction Market: Microstructure Evidence from the Polymarket Order Book — Dubach (2026)
- URL: https://arxiv.org/abs/2604.24366  · read via firecrawl_page
- Market: Polymarket
- Claim: Eight stylized facts on a preregistered 600-market panel incl. a longshot spread premium and depth closer to uniform than top-of-book.
- Method / data: Tick-level order book + on-chain trades; preregistered stratified panel / 30B book events / 52 days
- Relevance to us: 3/5

## L009 Arbitrage Analysis in Polymarket NBA Markets — Yang, Cheng et al. (2026)
- URL: https://arxiv.org/html/2605.00864v1  · read via firecrawl_page
- Market: Polymarket NBA
- Claim: Mispricings exist but last a median 3.6 s, concentrate in final minutes, and are capped by depth (76.9% of combinatorial opportunities executable at ~15 shares); median 101 bp.
- Method / data: Reconstructed LOB, arbitrage detection / 75M LOB snapshots, 173 NBA games
- Relevance to us: 3/5

## L012 Interpreting Prediction Market Prices as Probabilities — Wolfers, Zitzewitz (2006)
- URL: https://doi.org/10.3386/w12200  · read via openalex_abstract
- Market: prediction markets
- Claim: Under heterogeneous beliefs and log utility, prices approximate mean beliefs; deviations are systematic near the extremes (FLB-like).
- Method / data: Theory + calibration / various
- Relevance to us: 3/5

## L011 Toward Black-Scholes for Prediction Markets: A Unified Kernel — (arXiv 2510.15205) (2025)
- URL: https://arxiv.org/pdf/2510.15205  · read via firecrawl_page
- Market: prediction markets
- Claim: Proposes a logit-space stochastic kernel (belief volatility, jumps, cross-event dependence) for pricing/quoting event contracts.
- Method / data: Logit diffusion with jumps / theory
- Relevance to us: 2/5

## L013 Prediction Markets — Wolfers, Zitzewitz (2004)
- URL: https://doi.org/10.1257/0895330041371321  · read via openalex_abstract
- Market: prediction markets
- Claim: Prediction market prices aggregate information well and often beat polls/experts; known pathologies: thin markets, longshot bias.
- Method / data: Review / various
- Relevance to us: 2/5
