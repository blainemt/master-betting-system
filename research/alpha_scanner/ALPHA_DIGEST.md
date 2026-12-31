# Alpha Digest - 24/7 Zero-Grok Alpha Information Scanner

Append-only log. Only top-decile scored hits per scan cycle appear here. Hypothesis stubs for audit live in `candidates/`. Nothing here is EDGE; every item is PENDING AUDIT.

## Cycle 1 - 2026-12-27 22:20 PST

Jobs: 17 status rows (15 ok, 2 failed) - raw 335, new after dedupe 273, hard-rejected 49, top-decile kept 12 - 128.1s
Sources: arxiv 3/3, github 3/3, gnews 4/4, hn 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(model:403); pullpush(model:0)
1. **8.49** [Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach](https://arxiv.org/abs/2611.10152v2) - `arxiv` - nov 0.50 / test 1.00 / rel 1.00
   - What is the probability that LeBron James records at least 27 points, 7 rebounds, and 7 assists tonight? While an interesting statistical question by itself, the rise of sports betting and multi-leg parlays has made answering this question increasingly relevan
   - concepts: copula, joint distribution | candidate: `candidates/CAND-20261227-modeling-joint-distribution-box-score-statistics.md`

2. **8.30** [Decomposing Crowd Wisdom: Domain-Specific Calibration Dynamics in Prediction Markets](https://arxiv.org/abs/2602.19520v2) - `arxiv` - nov 0.43 / test 1.00 / rel 1.00
   - Prediction market prices are often read as probabilities, but this reading requires calibration. Using 353 million trades across 429,000 binary contracts on Kalshi and Polymarket, this paper measures how calibration varies with event domain, time-to-resolution
   - concepts: calibration | candidate: `candidates/CAND-20261227-decomposing-crowd-wisdom-domain-specific-calibration.md`

3. **8.13** [WFord26/BetTrack](https://github.com/WFord26/BetTrack) - `github` - nov 0.51 / test 0.88 / rel 1.00
   - FastMCP server providing sports betting odds and ESPN data to Claude Desktop. Features player props, live scores, visual artifacts, and optional React dashboard for bet tracking. | topics: betting, claude-desktop, espn, fastmcp, mcp, mlb, model-context-protoco
   - concepts: player props | candidate: `candidates/CAND-20261227-wford26-bettrack.md`

4. **7.96** [Machine learning for sports betting: should model selection be based on accuracy or calibration?](https://arxiv.org/abs/2303.06021v4) - `arxiv` - nov 0.42 / test 0.92 / rel 1.00
   - Sports betting's recent federal legalisation in the USA coincides with the golden age of machine learning. If bettors can leverage data to reliably predict the probability of an outcome, they can recognise when the bookmaker's odds are in their favour. As spor
   - concepts: calibration

5. **7.90** [OpenMarket: A Synchronized Polymarket-Binance Dataset for High-Frequency Prediction-Market Research](https://arxiv.org/abs/2607.26245v1) - `arxiv` - nov 0.47 / test 1.00 / rel 0.85
   - OpenMarket began as an attempt to trade Polymarket's BTC 15-minute binary markets against Binance BTC/USDT order flow. The attempt did not produce a tradable edge: out-of-sample, a walk-forward logistic model over 43 microstructure features does not beat, and 
   - concepts: market microstructure, order book

6. **7.90** [PolySwarm: A Multi-Agent Large Language Model Framework for Prediction Market Trading and Latency Arbitrage](https://arxiv.org/abs/2604.03888v1) - `arxiv` - nov 0.50 / test 1.00 / rel 0.83
   - This paper presents PolySwarm, a novel multi-agent large language model (LLM) framework designed for real-time prediction market trading and latency arbitrage on decentralized platforms such as Polymarket. PolySwarm deploys a swarm of 50 diverse LLM personas t
   - concepts: bayesian updating, arbitrage

7. **7.55** [Polymarket-v1 Database](https://arxiv.org/abs/2606.04217v2) - `arxiv` - nov 0.47 / test 0.90 / rel 0.85
   - We introduce the Polymarket-v1 Database: the complete on-chain trade archive of Polymarket's first-generation CTF Exchange on Polygon, spanning 2022-11-21 to 2026-04-28 and covering the full contract lifecycle from first settlement to natural termination. The 
   - concepts: market microstructure

8. **7.54** [Update on the model I've been building — 6 years of backtest dev, ~2 months live so far](https://www.reddit.com/r/algobetting/comments/1topaf8/update_on_the_model_ive_been_building_6_years_of/) - `reddit` - nov 0.18 / test 1.00 / rel 1.00
   - Spent a long time building a systematic model for sports markets —portfolio of rules-based strategies, each targeting a specific structural inefficiency (correlation mispricing in parlays, over-bias in totals, HFA decay, etc.). Every strategy went thesis-first
   - concepts: closing line value, correlation

9. **7.39** [Market Attention and Information Quality in On-Chain Prediction Markets: Evidence from Polymarket](https://arxiv.org/abs/2610.37669v1) - `arxiv` - nov 0.48 / test 0.86 / rel 0.83
   - This paper asks whether the leading on-chain prediction market, Polymarket, behaves more as an information market, in which monetary stakes compress dispersed beliefs into a price that tracks the truth, or more as an attention market, in which capital flows to

10. **7.32** [Combinatorial Arbitrage in Prediction Markets](https://arxiv.org/abs/2610.23517v5) - `arxiv` - nov 0.54 / test 0.79 / rel 0.83
   - We develop a framework to identify arbitrage opportunities across logically related prediction-market contracts. We prove that prices outside the convex hull of admissible payoff vectors admit arbitrage and identify optimal arbitrage portfolios through integer
   - concepts: arbitrage

11. **7.27** [parlayparlor/nba-prop-prediction-model](https://github.com/parlayparlor/nba-prop-prediction-model) - `github` - nov 0.42 / test 0.86 / rel 0.85
   - An NBA player props prediction tool using Python and nba_api to calculate averages and project stats.
   - concepts: player props

## Cycle 2 - 2026-12-27 22:21 PST

Jobs: 8 run (7 ok, 1 failed) - raw 93, new after dedupe 64, hard-rejected 18, top-decile kept 7 - 18.9s
Sources: arxiv 4/4, github 0/1, gnews 1/1, hn 1/1, pullpush 1/1
Failed jobs: github(nfl betting model:403)
1. **8.36** [Been grinding on this MLB ensemble model (HGB, RF, XGBoost) with ~85 features across 4 time windows, Statcast integration, player props, the whole thing. Open sourced the whole repo including the DB and trained weights. https://github.com/companygondu-cyber/MLB-SYSTEM-ig-montecarlopicks](https://www.reddit.com/r/algobetting/comments/1u8opiu/been_grinding_on_this_mlb_ensemble_model_hgb_rf/) - `reddit` - nov 0.45 / test 1.00 / rel 1.00
   - Problem is it's barely above 50% in backtest and live has been inconsistent. The codebase is a mess of late-night experiments and I know there's data leakage in the backtest (ELO/H2H computed on full dataset before train/test split) so the numbers are probably
   - concepts: player props, injury, lineup | candidate: `candidates/CAND-20261227-grinding-mlb-ensemble-model-hgb-rf.md`

2. **7.09** [Thoughts on the SmartStake MLB Sharp Books Data Study - claiming Pinnacle soft?](https://www.reddit.com/r/algobetting/comments/1v10cdw/thoughts_on_the_smartstake_mlb_sharp_books_data/) - `reddit` - nov 0.41 / test 0.68 / rel 1.00
   - Came across this article from SmartStake on sports betting twitter that has gotten a decent amount of attention. They looked at MLB player prop odds movement across all major bookmakers updated by the minute to try and answer what books are actually sharp. The
   - concepts: player props | candidate: `candidates/CAND-20261227-thoughts-smartstake-mlb-sharp-books-data.md`

3. **5.11** [Is there ANYWHERE to get historical NFL player props back to 2020 at consumer pricing?](https://www.reddit.com/r/algobetting/comments/1vg9nlt/is_there_anywhere_to_get_historical_nfl_player/) - `reddit` - nov 0.34 / test 0.32 / rel 0.85
   - Listen, I know it's been asked a lot. I know the odds API (which is a great API choice by the way) has historical player props, but it's only back to 2023. I'm just wondering if anyone has come across any sort of source that has player props back to at least 2
   - concepts: player props

4. **4.83** [Question about vig for player props](https://www.reddit.com/r/algobetting/comments/1vwcle4/question_about_vig_for_player_props/) - `reddit` - nov 0.54 / test 0.00 / rel 0.92
   - New to this space, just understanding the mechanics of vig, is there a way to see the amount of vig for each sports book rather than just guessing? Specifically for NFL markets. Any advice would be ideal
   - concepts: player props

## Cycle 3 - 2026-12-28 07:28 PST

Jobs: 16 run (12 ok, 4 failed) - raw 207, new after dedupe 166, hard-rejected 23, top-decile kept 12 - 141.5s
Sources: arxiv 3/3, github 3/3, gnews 3/3, hn 2/2, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:0); reddit_direct(closing line:403); pullpush(closing line:0)

1. **6.89** [ParlayMarket: Automated Market Making for Parlay-style Joint Contracts](https://arxiv.org/abs/2603.22596v3) - `arxiv` - nov 0.47 / test 0.56 / rel 1.00
   - Prediction markets are powerful mechanisms for information aggregation, but existing designs are optimized for single-event contracts. Traders frequently express beliefs about joint outcomes - sports parlays, conditional forecasts, multi-scenario financial bet
   - concepts: correlation, market making | candidate: `candidates/CAND-20261228-parlaymarket-automated-market-making-parlay-style.md`
2. **6.89** [The Value of Graph-based Encoding in NBA Salary Prediction](https://arxiv.org/abs/2603.05671v1) - `arxiv` - nov 0.55 / test 1.00 / rel 0.50
   - Market valuations for professional athletes is a difficult problem, given the amount of variability in performance and location from year to year. In the National Basketball Association (NBA), a straightforward way to address this problem is to build a tabular
   - candidate: `candidates/CAND-20261228-value-graph-based-encoding-nba-salary.md`
3. **6.87** [droher/boxball](https://github.com/droher/boxball) - `github` - nov 0.87 / test 1.00 / rel 0.22
   - Prebuilt Docker images with Retrosheet's complete baseball history data for many analytical frameworks. Includes Postgres, cstore_fdw, MySQL, SQLite, Clickhouse, Drill, Parquet, and CSV. | topics: apache-drill, baseball, baseballdatabank, clickhouse, column-st
4. **6.85** [I made a historical sports backtesting tool using play-by-play data and live market prices. Open to feedback.](https://www.reddit.com/r/algobetting/comments/1x3mmdl/i_made_a_historical_sports_backtesting_tool_using/) - `reddit` - nov 0.14 / test 0.84 / rel 1.00
   - I'm working on sports analytics backtesting tool for my platform, which processes play-by-play data, scores, and each team's implied win probability based on moneyline prices across multiple prediction markets. The idea is that you can go back to any past game
   - concepts: win probability | candidate: `candidates/CAND-20261228-i-made-historical-sports-backtesting-tool.md`
5. **6.59** [Spent a chunk of my betting profits on historical data to build my own model — where do I actually start?](https://www.reddit.com/r/algobetting/comments/1vxjrvw/spent_a_chunk_of_my_betting_profits_on_historical/) - `reddit` - nov 0.35 / test 0.93 / rel 0.65
   - After years of betting off gut reads and other people's plays, I finally put real money into licensed historical data (odds, results, public betting splits, team stats going back several seasons) so I can test my own angles instead of trusting anyone else's he
6. **6.53** [Posterior Computation over Mixture Structures for Two-Tier Bayesian Copula Models of Player Roles](https://arxiv.org/abs/2612.03168v1) - `arxiv` - nov 0.57 / test 0.61 / rel 0.77
   - Basketball analysts increasingly group players into roles inferred from statistics rather than listed positions. Existing clusterings let size and career stage shape these roles: a seven-footer's rebounding or a rookie's inefficiency can define one. We propose
   - concepts: copula, bayesian updating
7. **6.41** [timothyf/baseball-data-lab](https://github.com/timothyf/baseball-data-lab) - `github` - nov 0.72 / test 1.00 / rel 0.22
   - A Python application and library that generates comprehensive advanced stat summary sheets for MLB players, customizable by year, providing in-depth analysis and visualizations. It can also be used as a library module, enabling users to develop their own featu
8. **6.27** [justinjjlee/NHL-Analytics](https://github.com/justinjjlee/NHL-Analytics) - `github` - nov 0.68 / test 0.99 / rel 0.22
   - Data science analyses delving into National Hockey League (NHL) ice hockey statistics | topics: bayesian-inference, bayesian-optimization, hidden-markov-model, hockey-analytics, julia, julia-language, machine-learning, nhl, nhl-data, python, sports, sports-ana
   - concepts: bayesian updating
9. **6.17** [etweisberg/mlb-mcp](https://github.com/etweisberg/mlb-mcp) - `github` - nov 0.71 / test 0.94 / rel 0.22
   - MCP server for advanced baseball analytics (statcast, fangraphs, baseball reference, mlb stats API) | topics: baseball-analytics, baseball-data, baseball-statistics, fangraphs, mcp, mcp-client, mcp-server, mlb-stats-api, statcast
10. **6.08** [sportsdataverse/cfbfastR](https://github.com/sportsdataverse/cfbfastR) - `github` - nov 0.69 / test 0.81 / rel 0.33
   - An R package to quickly obtain clean and tidy college football play by play data | topics: cfb-data, college-football, college-football-players, collegefootballdata-api, espn, football, football-api, football-data, football-scores, footballdata, ncaaf, r, rsta
11. **5.99** [Anipaleja/NHL-Outcome-Predictor-ML](https://github.com/Anipaleja/NHL-Outcome-Predictor-ML) - `github` - nov 0.34 / test 1.00 / rel 0.42
   - Predicts NHL game outcomes using custom ML and neural network models. Features data preprocessing, label encoding, feature scaling, model evaluation, and a custom deep learning architecture. Built for real-world sports analytics and performance. | topics: ai, 
12. **5.92** [CourtMotion: Learning Event-Driven Motion Representations from Skeletal Data for Basketball](https://arxiv.org/abs/2512.01478v2) - `arxiv` - nov 0.55 / test 1.00 / rel 0.22
   - This paper presents CourtMotion, a spatiotemporal modeling framework for analyzing and predicting game events and plays as they develop in professional basketball. Anticipating basketball events requires understanding both physical motion patterns and their se

## Cycle 4 - 2026-12-28 08:00 PST

Jobs: 16 run (12 ok, 4 failed) - raw 263, new after dedupe 222, hard-rejected 17, top-decile kept 12 - 155.4s
Sources: arxiv 4/4, github 3/3, gnews 4/4, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(sharp:403); pullpush(sharp:429); reddit_direct(sports:403); pullpush(sports:0)

1. **8.02** [Synpath-ai/synpath](https://github.com/Synpath-ai/synpath) - `github` - nov 0.53 / test 0.99 / rel 0.85
   - One open-source API for prediction markets. Trade Kalshi, Polymarket, Polymarket US and Opinion with one Python SDK: unified market data, smart order routing across venues, and advanced order types. Plus tick-level Kalshi order book history. | topics: algorith
   - concepts: order book | candidate: `candidates/CAND-20261228-synpath-ai-synpath.md`
2. **7.87** [The Impacts of Increasingly Complex Matchup Models on Baseball Win Probability](https://arxiv.org/abs/2511.17733v1) - `arxiv` - nov 0.53 / test 0.79 / rel 1.00
   - Baseball is a game of strategic decisions including bullpen usage, pinch-hitting and intentional walks. Managers must adjust their strategies based on the changing state of the game in order to give their team the best chance of winning. In this thesis, we inv
   - concepts: bayesian updating, usage, win probability | candidate: `candidates/CAND-20261228-impacts-increasingly-complex-matchup-models-baseball.md`
3. **7.83** [braedonsaunders/homerun](https://github.com/braedonsaunders/homerun) - `github` - nov 0.54 / test 1.00 / rel 1.00
   - Open-source prediction market trading platform for Polymarket & Kalshi. Write full Python strategies & data sources, backtest them, then paper or live trade. 25+ built-in strategies, copy trading, AI scoring, real-time dashboard. One-click setup. | topics: ai-
   - concepts: arbitrage | candidate: `candidates/CAND-20261228-braedonsaunders-homerun.md`
4. **7.55** [YichengYang-Ethan/oracle3-prediction-market-agent](https://github.com/YichengYang-Ethan/oracle3-prediction-market-agent) - `github` - nov 0.45 / test 1.00 / rel 1.00
   - Oracle3: open-source trading engine and MCP server for prediction markets. Finds fee-adjusted no-arbitrage violations across related event contracts and trades them live on Kalshi, Polymarket and Solana, or on paper, under pre-trade risk limits. 13 MCP tools, 
   - concepts: market microstructure, arbitrage
5. **7.54** [Exploring the Difficulty of Estimating Win Probability: A Simulation Study](https://arxiv.org/abs/2406.16171v5) - `arxiv` - nov 0.55 / test 1.00 / rel 0.68
   - Estimating win probability is one of the classic modeling tasks of sports analytics. Many widely used win probability estimators use machine learning to fit the relationship between a binary win/loss outcome variable and certain game-state variables. To illust
   - concepts: win probability
6. **7.26** [gtg7784/dr-manhattan-ts](https://github.com/gtg7784/dr-manhattan-ts) - `github` - nov 0.63 / test 0.70 / rel 0.83
   - A CCXT-style unified API for prediction markets (Polymarket, Limitless, Opinion, Kalshi, Predict.fun) with Typescript | topics: arbitrage, ccxt, kalshi, limitless, opinion, polymarket, predictfun, prediction, prediction-market, prediction-market-arbitrage, pre
   - concepts: arbitrage
7. **7.04** [Quantifying and Predicting Pitch Sequence Effectiveness Using Visual Deception Metrics](https://arxiv.org/abs/2610.35714v1) - `arxiv` - nov 0.69 / test 1.00 / rel 0.42
   - Pitcher performance is influenced not only by individual pitch characteristics, but also by the relationship and sequencing between consecutive pitches. In this study, we construct a sequence-level framework using MLB Statcast data from 2021-2025 to quantify t
8. **6.79** [guzus/dr-manhattan](https://github.com/guzus/dr-manhattan) - `github` - nov 0.32 / test 0.83 / rel 0.83
   - CCXT for prediction markets · #1 Open Source for Market-making, Trading, Data Analysis on Polymarket & Kalshi & Limitless & Opinion & Predictfun & etc | topics: arbitrage, kalshi, limitless, market-making, opinion, polymarket, prediction-markets
   - concepts: arbitrage
9. **6.68** [tarpboi/Prediction-Markets-Trading-Bot-Toolkits](https://github.com/tarpboi/Prediction-Markets-Trading-Bot-Toolkits) - `github` - nov 0.62 / test 0.54 / rel 0.83
   - Rust trading bots for prediction markets — Predict.fun, Polymarket, Kalshi, Limitless. Copy Trading is production-ready; nine more strategies in development on the same execution core. Dry-run by default, self-custody, MIT. Polymarket trading bot Polymarket co
   - concepts: arbitrage
10. **6.60** [Bayesian estimation of in-game home team win probability for Division-I FBS college football](https://arxiv.org/abs/2207.13747v1) - `arxiv` - nov 0.33 / test 0.97 / rel 0.63
   - Maddox, et al. [9, 10] establish Bayesian methods for estimating home-team in-game win probability for college and NBA basketball. This paper introduces a Bayesian approach for estimating in-game home-team win probability for Division-I FBS college (American) 
   - concepts: bayesian updating, win probability
11. **6.34** [Data-driven modelling of low-dimensional dynamical structures underlying complex full-body human movement](https://arxiv.org/abs/2602.11492v1) - `arxiv` - nov 0.69 / test 1.00 / rel 0.22
   - One of the central challenges in the study of human motor control and learning is the degrees-of-freedom problem. Although the dynamical systems approach (DSA) has provided valuable insights into addressing this issue, its application has largely been confined
12. **6.33** [pmxt-dev/pmxt](https://github.com/pmxt-dev/pmxt) - `github` - nov 0.36 / test 0.67 / rel 0.83
   - CCXT for prediction markets. PMXT is a unified API for trading on Polymarket, Kalshi, and more. | topics: algotrading, arbitrage, ccxt, kalshi, market-data, polymarket, prediction-markets, unified-api
   - concepts: arbitrage

## Cycle 5 - 2026-12-28 08:35 PST

Jobs: 17 run (10 ok, 7 failed) - raw 195, new after dedupe 150, hard-rejected 26, top-decile kept 12 - 266.8s
Sources: arxiv 3/3, github 3/3, gnews 4/5, pullpush 0/3, reddit_direct 0/3
Failed jobs: gnews(site:substack.com sports betting model:429); reddit_direct(microstructure:403); pullpush(microstructure:429); reddit_direct(sports:403); pullpush(sports:0); reddit_direct(arbitrage:403)

1. **7.45** [adamrajkotwala/machine-learning-parlay-generator](https://github.com/adamrajkotwala/machine-learning-parlay-generator) - `github` - nov 0.47 / test 0.72 / rel 1.00
   - Scraping and cleaning NBA data, then training a model to accurately predict NBA props, while taking into consideration a variety of potential correlations that may affect a player's performance. These results will be used to asses risk in common sports betting
   - candidate: `candidates/CAND-20261228-adamrajkotwala-machine-learning-parlay-generator.md`
2. **6.60** [Political Leanings in Web3 Betting: Decoding the Interplay of Political and Profitable Motives](https://arxiv.org/abs/2407.14844v1) - `arxiv` - nov 0.58 / test 0.99 / rel 0.40
   - Harnessing the transparent blockchain user behavior data, we construct the Political Betting Leaning Score (PBLS) to measure political leanings based on betting within Web3 prediction markets. Focusing on Polymarket and starting from the 2024 U.S. Presidential
   - candidate: `candidates/CAND-20261228-political-leanings-web3-betting-decoding-interplay.md`
3. **6.47** [yzRobo/draftkings_api_explorer: Python GUI application that retrieves and displays NFL data from the DraftKings API. It is designed to help users easily extract and organize betting market information, such as Regular Season Wins, Awards, Player Props, and](https://news.google.com/rss/articles/CBMiXkFVX3lxTE44V0k4aUxnSDQ2Qm9idE1YRFRPcFdOMk4yYlhkN243V284NHFMQnRyUkxGLXRheGgzZmxlMkhZZjZyUXR2T29qV2Y3WFNTT3QwTDBiZ2ZOVzdnR1NKSmc?oc=5) - `gnews` - nov 0.38 / test 0.64 / rel 0.88
   - yzRobo/draftkings_api_explorer: Python GUI application that retrieves and displays NFL data from the DraftKings API. It is designed to help users easily extract and organize betting market information, such as Regular Season Wins, Awards, Player Props, and Git
   - concepts: player props | via followup:dataset:Been grinding on this MLB ensemble model (HGB, RF, XGBoost) wit | candidate: `candidates/CAND-20261228-yzrobo-draftkings-api-explorer-python-gui.md`
4. **6.31** [OpticOdds — independent third-party profile of a public API surface, by API Evangelist. OpticOdds Sports Betting API offers real-time betting odds for main lines, player props, alternate markets, injury data, schedules, ranking, scores and more for sports betting](https://news.google.com/rss/articles/CBMiVkFVX3lxTE0zZUR2TlhUQ0NJMHE2WHVucjBEd3BBYm1vYXJTTmc1Y08yRkFNYjFINFJQQ0tPZmRackkwZzgtR3VwUng1ajh1R082RUhqVkZHT3dsMnd3?oc=5) - `gnews` - nov 0.18 / test 0.64 / rel 1.00
   - OpticOdds — independent third-party profile of a public API surface, by API Evangelist. OpticOdds Sports Betting API offers real-time betting odds for main lines, player props, alternate markets, injury data, schedules, ranking, scores and more for sports bett
   - concepts: player props, injury | via followup:dataset:Been grinding on this MLB ensemble model (HGB, RF, XGBoost) wit
5. **6.12** [cpsanzone/nba-player-projection-backtester](https://github.com/cpsanzone/nba-player-projection-backtester) - `github` - nov 0.17 / test 0.78 / rel 0.83
   - Monte Carlo simulation engine validating parlay correlation edges (39% ROI) against implied market probabilities.
   - concepts: correlation
6. **6.11** [yangzhou-tysportsanalytics/nba-point-in-time-availability-benchmark](https://github.com/yangzhou-tysportsanalytics/nba-point-in-time-availability-benchmark) - `github` - nov 0.52 / test 0.86 / rel 0.43
   - Point-in-time NBA player availability: what the official injury report said before tip-off, kept apart from what happened after. Game-level benchmark, a rebuild path from public sources, and the result files behind every number in the paper. | topics: benchmar
   - concepts: injury
7. **6.10** [woodywu226/GridironIQ](https://github.com/woodywu226/GridironIQ) - `github` - nov 0.20 / test 0.74 / rel 0.83
   - An NFL analytics and predictive modeling project that transforms historical game data into pregame insights, evaluates win probabilities, and explores correlation-aware parlay strategies through machine learning, statistical analysis, and backtesting.
   - concepts: correlation
8. **5.98** [Aneudys082102/Paralytics](https://github.com/Aneudys082102/Paralytics) - `github` - nov 0.30 / test 0.90 / rel 0.55
   - A personal project of mine which is uses historical data and statistical modeling to estimate parlay probabilities, analyze correlations, and identify potential value in sportsbook odds.
9. **5.96** [High-frequency market-making with inventory constraints and directional bets](https://arxiv.org/abs/1206.4810v1) - `arxiv` - nov 0.58 / test 0.54 / rel 0.67
   - In this paper we extend the market-making models with inventory constraints of Avellaneda and Stoikov ("High-frequency trading in a limit-order book", Quantitative Finance Vol.8 No.3 2008) and Gueant, Lehalle and Fernandez-Tapia ("Dealing with inventory risk",
   - concepts: order book
10. **5.88** [SalimHabbal/NFL-Betting-Advisor](https://github.com/SalimHabbal/NFL-Betting-Advisor) - `github` - nov 0.45 / test 0.29 / rel 1.00
   - NFL Parlay Advisor is a Python tool that evaluates NFL parlays by converting American odds to implied probabilities, applying injury and team-strength adjustments, accounting for leg correlation, and computing expected value to surface potential +EV bets.
   - concepts: correlation, injury
11. **5.87** [josedv82/airball_api](https://github.com/josedv82/airball_api) - `github` - nov 0.53 / test 0.47 / rel 0.75
   - API for the Airball R package: schedule, travel, rest, player-load and injury report data for NBA team. Powers my NBA schedule Density and its Meta Rayban-Display glasses app. | topics: api, apinba, nba-analytic, plumber, r
   - concepts: injury, travel, rest
12. **5.84** [chall405405-gif/Parallax](https://github.com/chall405405-gif/Parallax) - `github` - nov 0.44 / test 0.29 / rel 1.00
   - Parallax is an independent sports analytics and odds-calculation SaaS platform. Subscribers pay monthly or annually for AI-assisted market probability breakdowns, no-vig fair odds calculators, parlay correlation checks, and personal performance tracking. Paral
   - concepts: correlation, no-vig

## Cycle 6 - 2026-12-28 09:08 PST

Jobs: 16 run (9 ok, 7 failed) - raw 186, new after dedupe 147, hard-rejected 9, top-decile kept 12 - 175.9s
Sources: arxiv 3/5, github 2/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: arxiv(au:"Vikram Krishnamurthy":0); reddit_direct(player props model:403); pullpush(player props model:0); reddit_direct(pace:403); pullpush(pace:0); arxiv(all:kalshi OR all:polymarket:429)

1. **5.92** [cmartinez131/umpire-batter-analytics-api](https://github.com/cmartinez131/umpire-batter-analytics-api) - `github` - nov 0.82 / test 0.49 / rel 0.50
   - FastAPI service for unique MLB Analytics Metrics (Veteran Presence & Umpire Batter Rapport). Containerized with Docker and deployed on AWS Elastic Beanstalk. Parquet files are read from AWS S3.
   - concepts: umpire | candidate: `candidates/CAND-20261228-cmartinez131-umpire-batter-analytics-api.md`
2. **5.69** [JCode-Art/AI-Umpire](https://github.com/JCode-Art/AI-Umpire) - `github` - nov 0.51 / test 0.49 / rel 0.70
   - A passion project combining baseball, AI, and data analytics. Using Python, I analyze player and team performance, visualize statistics, and explore machine learning to identify trends and make predictions. Built to strengthen my skills in data science, softwa
   - concepts: umpire
3. **5.40** [[Dr. Nirav Pandya M.D) We studied every NBA Achilles tear from 2014-2025 (19 players) to find out what happens in the games right before the injury. The finding: minutes played spiked significantly in the 10-15 games before rupture — even though season-long workload looked totally normal.](https://www.reddit.com/r/nba/comments/1va7ip2/dr_nirav_pandya_md_we_studied_every_nba_achilles/) - `reddit` - nov 0.52 / test 0.48 / rel 0.62
   - 7 Achilles tears in 2024-25 alone. 3 of those tears occurred in the playoffs. This is a real, growing problem in the league. [Via his Threads account](https://www.threads.com/@drnkpandya/post/DbY6FmmgYx3/new-research-we-studied-every-nba-achilles-tear-from-pla
   - concepts: injury, minutes
4. **5.32** [NBA disputes study that links Achilles injuries to increased playing time](https://www.reddit.com/r/nba/comments/1ven7l9/nba_disputes_study_that_links_achilles_injuries/) - `reddit` - nov 0.49 / test 0.48 / rel 0.62
   - Link: [https://www.nytimes.com/athletic/7489290/2026/08/03/nba-achilles-study-playing-time-debate/?unlocked\_article\_code=1.2lA.\_M60.fLk4xeon6ZXE&source=athletic\_user\_shared\_gift\_article\_copylink&smid=url-share-ta](https://www.nytimes.com/athletic/74892
   - concepts: injury, minutes
5. **5.27** [The Performance of Betting Lines for Predicting the Outcome of NFL Games](https://arxiv.org/abs/1211.4000v1) - `arxiv` - nov 0.33 / test 0.51 / rel 0.72
   - We investigated the performance of the collective intelligence of NFL fans predicting the outcome of games as realized through the Vegas betting lines. Using data from 2560 games (all post-expansion, regular- and post-season games from 2002-2011), we investiga
   - concepts: closing line
6. **5.27** [chaodahao/AI-Basketball-Referee](https://github.com/chaodahao/AI-Basketball-Referee) - `github` - nov 1.00 / test 0.15 / rel 0.50
   - 基于Yolov8的AI篮球走步、二运违例判罚
   - concepts: referee
7. **5.02** [boyleerock/Basketball-referees-foul-gesture-recognition-system](https://github.com/boyleerock/Basketball-referees-foul-gesture-recognition-system) - `github` - nov 0.67 / test 0.36 / rel 0.50
   - 我將實際的籃球比賽影片作為資料，以YOLOv5追蹤裁判位置，再針對籃球常見的四種犯規(阻擋、推人、拉手、進攻犯規)以mediapipe擷取身體結點，透過KNN model trainnig，最後結合完成裁判追蹤及犯規手勢辨識的系統。 | topics: basketball, basketball-referee, foul, object-detection, object-tracking, yolov5
   - concepts: referee
8. **5.01** [Danny4277/sabr-2027-abs-umpire-bias](https://github.com/Danny4277/sabr-2027-abs-umpire-bias) - `github` - nov 0.64 / test 0.60 / rel 0.28
   - Three pilot studies on slider development with Statcast data: forecasting, flight physics, and personalized recommendations (SABR 2027 Analytics Conference)
   - concepts: umpire
9. **4.98** [Tridhatri/Automating-Basketball-Referee](https://github.com/Tridhatri/Automating-Basketball-Referee) - `github` - nov 0.67 / test 0.15 / rel 0.70
   - Often basketball referees make controversial decisions in crucial games. Especially in the cases of travel detection and double dribbling. Using computer vision , we can achieve this task of detection and send a signal indicating the foul
   - concepts: referee, travel
10. **4.90** [ayushpai/AI-Basketball-Referee](https://github.com/ayushpai/AI-Basketball-Referee) - `github` - nov 0.67 / test 0.33 / rel 0.50
   - AI Basketball Referee | topics: ai, basketball, computer-vision, object-detection, pose-estimation, yolov8
   - concepts: referee
11. **4.76** [johnathanmcphilbin/Fair-or-Foul](https://github.com/johnathanmcphilbin/Fair-or-Foul) - `github` - nov 0.56 / test 0.72 / rel 0.50
   - Python-based system for analysing youth sports referee decisions. Includes computer vision for call detection, data processing, and statistical analysis to identify patterns of potential bias. Supports basketball, soccer, and martial arts with modular code for
   - concepts: referee
12. **4.57** [RyanSavoia/umpire-json-api](https://github.com/RyanSavoia/umpire-json-api) - `github` - nov 0.54 / test 0.56 / rel 0.28
   - Scrapes Swish Analytics umpire data and serves it as JSON
   - concepts: umpire

## Cycle 7 - 2026-12-28 09:41 PST

Jobs: 17 run (11 ok, 6 failed) - raw 205, new after dedupe 142, hard-rejected 40, top-decile kept 12 - 189.6s
Sources: arxiv 4/4, github 3/3, gnews 4/4, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:0); reddit_direct(injury:403); pullpush(injury:0); reddit_direct(goalie:403); pullpush(goalie:429)

1. **8.82** [ZeroSwap: Data-driven Optimal Market Making in DeFi](https://arxiv.org/abs/2310.09413v3) - `arxiv` - nov 0.61 / test 1.00 / rel 1.00
   - Automated Market Makers (AMMs) are major centers of matching liquidity supply and demand in Decentralized Finance. Their functioning relies primarily on the presence of liquidity providers (LPs) incentivized to invest their assets into a liquidity pool. Howeve
   - concepts: market microstructure, bayesian updating, market making, arbitrage | via followup:author:ParlayMarket: Automated Market Making for Parlay-style Joint Con | candidate: `candidates/CAND-20261228-zeroswap-data-driven-optimal-market-making.md`
2. **7.65** [Jon-Becker/prediction-market-analysis](https://github.com/Jon-Becker/prediction-market-analysis) - `github` - nov 0.39 / test 1.00 / rel 0.85
   - A framework for collecting and analyzing prediction market data, including the largest publicly available dataset of Polymarket and Kalshi market and trade data. | topics: data, data-science, datasets, kalshi, polymarket, prediction-markets, statistics
   - candidate: `candidates/CAND-20261228-jon-becker-prediction-market-analysis.md`
3. **7.36** [MirageGiri/SportsProps](https://github.com/MirageGiri/SportsProps) - `github` - nov 0.24 / test 1.00 / rel 0.90
   - Calibrated NFL prediction engine. Possession-level Monte Carlo simulation, player prop distributions, walk-forward validation across 2018 to 2025, and a tool-calling chat layer.
   - concepts: player props | candidate: `candidates/CAND-20261228-miragegiri-sportsprops.md`
4. **6.97** [dexorynlabs/polymarket-trading-bots](https://github.com/dexorynlabs/polymarket-trading-bots) - `github` - nov 0.52 / test 0.54 / rel 1.00
   - Five production-grade Polymarket trading bots in one repo: copy trading bot Polymarket–Kalshi arbitrage, market maker, 1 & 99 cent snipers. Python & Rust. Polymarket arbitrage Bot Polymarket market maker Bot Polymarket arbitrage bot Polymarket trading bot poly
   - concepts: arbitrage
5. **6.56** [Simulating MLB Seasons using Bayesian Inference and Random Walks](https://arxiv.org/abs/2505.05120v1) - `arxiv` - nov 0.50 / test 1.00 / rel 0.45
   - As a dedicated follower of sports statistics and with the MLB season beginning in late March, I set out to predict how many wins each team would accumulate by the end of the 162 game season. The goal was to build a simulation framework capable of forecasting t
   - concepts: bayesian updating, win probability
6. **6.56** [kachence/polymm](https://github.com/kachence/polymm) - `github` - nov 0.39 / test 0.54 / rel 1.00
   - A Polymarket sports market-making / arbitrage bot in Python - de-vig sportsbook odds, quote, hedge. The retired code behind a public $5k wallet. | topics: algorithmic-trading, arbitrage, arbitrage-bot, market-making, market-making-bot, polymarket, polymarket-a
   - concepts: arbitrage
7. **6.53** [NFL step-and-turn: A generative framework for evaluating player movement in American football](https://arxiv.org/abs/2603.17866v3) - `arxiv` - nov 0.53 / test 1.00 / rel 0.42
   - In sports analytics, player tracking data have driven significant advancements in the task of player evaluation. We present a novel generative framework for evaluating the observed frame-by-frame player positioning against a distribution of hypothetical altern
   - concepts: bayesian updating
8. **6.10** [huberco/polymarket-sports-trading-bot](https://github.com/huberco/polymarket-sports-trading-bot) - `github` - nov 0.81 / test 0.35 / rel 0.93
   - polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymarket trading bot polymar
   - concepts: arbitrage
9. **6.03** [Bayesian Nonparametric Estimation for Point Processes with Spatial Homogeneity: A Spatial Analysis of NBA Shot Locations](https://arxiv.org/abs/2011.11178v1) - `arxiv` - nov 0.59 / test 1.00 / rel 0.22
   - Basketball shot location data provide valuable summary information regarding players to coaches, sports analysts, fans, statisticians, as well as players themselves. Represented by spatial points, such data are naturally analyzed with spatial point process mod
   - concepts: bayesian updating
10. **5.96** [What Influences the Field Goal Attempts of Professional Players? Analysis of Basketball Shot Charts via Log Gaussian Cox Processes with Spatially Varying Coefficients](https://arxiv.org/abs/2503.02137v1) - `arxiv` - nov 0.57 / test 0.81 / rel 0.40
   - Basketball shot charts provide valuable information regarding local patterns of in-game performance to coaches, players, sports analysts, and statisticians. The spatial patterns of where shots were attempted and whether the shots were successful suggest option
   - concepts: bayesian updating
11. **5.92** [tigusigalpa/depthfeed-go](https://github.com/tigusigalpa/depthfeed-go) - `github` - nov 0.62 / test 0.70 / rel 0.68
   - An idiomatic Go client for the DepthFeed v3 prediction-market API — typed REST coverage for Polymarket, Kalshi, Limitless, Binance, and sports, plus live WebSocket streaming, SSE parsing, and HMAC webhook verification. Features retry/backoff, cursor pagination
   - concepts: rest
12. **5.46** [Expected Hypothetical Completion Probability](https://arxiv.org/abs/1910.12337v1) - `arxiv` - nov 0.40 / test 1.00 / rel 0.22
   - Using high-resolution player tracking data made available by the National Football League (NFL) for their 2019 Big Data Bowl competition, we introduce the Expected Hypothetical Completion Probability (EHCP), a objective framework for evaluating plays. At the h
   - concepts: bayesian updating

## Cycle 8 - 2026-12-28 10:24 PST

Jobs: 16 run (12 ok, 4 failed) - raw 271, new after dedupe 196, hard-rejected 29, top-decile kept 12 - 156.3s
Sources: arxiv 2/2, github 1/1, gnews 8/8, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(player props:403); pullpush(player props:0); reddit_direct(umpire:403); pullpush(umpire:0)

1. **7.45** [Jon-Becker/prediction-market-analysis: A framework for collecting and analyzing prediction market data, including the largest publicly available dataset of Polymarket and Kalshi market and trade data.](https://news.google.com/rss/articles/CBMiZ0FVX3lxTE9qWFBWOGZnZ2VYVkNCLTVhX0gtTV9fQXIzYVJObnF0TjM4M3p6WURqLTJnRnNZU2kwSUFzdWNMUEdPTExMWTc4UlJLNnNHMmg1N0F0NG50N3pxeXprZERNWmlwUXI2M28?oc=5) - `gnews` - nov 0.32 / test 1.00 / rel 0.85
   - Jon-Becker/prediction-market-analysis: A framework for collecting and analyzing prediction market data, including the largest publicly available dataset of Polymarket and Kalshi market and trade data. GitHub
   - candidate: `candidates/CAND-20261228-jon-becker-prediction-market-analysis-framework.md`
2. **7.35** [braedonsaunders/homerun: Open-source prediction market trading platform for Polymarket & Kalshi. Write full Python strategies & data sources, backtest them, then paper or live trade. 25+ built-in strategies, copy trading, AI scoring, real-time dashboard. One-c](https://news.google.com/rss/articles/CBMiVEFVX3lxTFA2QmNvaHdCX3pJVDhUTjZ0QWZQZzlaUDBGVEdFQm1MVVRxN3hEQWRja2ZUTkRMdUlndU05WGR1SlZDTGk2N2NfTjExVFQ3ZGVnVDFScQ?oc=5) - `gnews` - nov 0.29 / test 1.00 / rel 0.85
   - braedonsaunders/homerun: Open-source prediction market trading platform for Polymarket & Kalshi. Write full Python strategies & data sources, backtest them, then paper or live trade. 25+ built-in strategies, copy trading, AI scoring, real-time dashboard. One-c
   - candidate: `candidates/CAND-20261228-braedonsaunders-homerun-open-source-prediction-marke.md`
3. **6.75** [dexorynlabs/polymarket-trading-bots: Five production-grade Polymarket trading bots in one repo: copy trading bot Polymarket–Kalshi arbitrage, market maker, 1 & 99 cent snipers. Python & Rust. Polymarket arbitrage Bot Polymarket market maker Bot Polymark](https://news.google.com/rss/articles/CBMiZEFVX3lxTE5xMElxRWwzMVBHbUQzNzEwRE93TkRpZVpIbVBfZmVCMk4xR2tlaUxENEV2UXg2SldNdXNTX2lmZC02Mk5WaTNEd1otZFNLY21XS0xkdVRsTWt3SVIyc3Z4U1llT1o?oc=5) - `gnews` - nov 0.52 / test 0.52 / rel 0.97
   - dexorynlabs/polymarket-trading-bots: Five production-grade Polymarket trading bots in one repo: copy trading bot Polymarket–Kalshi arbitrage, market maker, 1 & 99 cent snipers. Python & Rust. Polymarket arbitrage Bot Polymarket market maker Bot Polymark GitHub
   - concepts: arbitrage | candidate: `candidates/CAND-20261228-dexorynlabs-polymarket-trading-bots-five-production.md`
4. **6.75** [WFord26/BetTrack: FastMCP server providing sports betting odds and ESPN data to Claude Desktop. Features player props, live scores, visual artifacts, and optional React dashboard for bet tracking.](https://news.google.com/rss/articles/CBMiS0FVX3lxTE81bVo1VUczbGJQMTNublZqdTVuUm9ldXEyaDRFZkZSRjdhUWxrdjExYWg3S1U2MDdZTG1Pa3VGaGx6VE5HLTVDUTFHMA?oc=5) - `gnews` - nov 0.33 / test 0.68 / rel 0.97
   - WFord26/BetTrack: FastMCP server providing sports betting odds and ESPN data to Claude Desktop. Features player props, live scores, visual artifacts, and optional React dashboard for bet tracking. GitHub
   - concepts: player props
5. **6.50** [YichengYang-Ethan/oracle3-prediction-market-agent: Oracle3: open-source trading engine and MCP server for prediction markets. Finds fee-adjusted no-arbitrage violations across related event contracts and trades them live on Kalshi, Polymarket and Solan](https://news.google.com/rss/articles/CBMid0FVX3lxTE1tMEtoVVFHMG01UC12TThkcEhrbVdTVmtUVUxuSHJMeHpjQThzbDlNMHcxY1VzZUpENHhnM2hKQlJjN1hNTWlFcWozQ05nWTlWSmNFWVQ4VE5tWW1mUUJWdnIwNjZZbmhZSmxFaDBQVzlFYnNmanZZ?oc=5) - `gnews` - nov 0.22 / test 0.84 / rel 0.83
   - YichengYang-Ethan/oracle3-prediction-market-agent: Oracle3: open-source trading engine and MCP server for prediction markets. Finds fee-adjusted no-arbitrage violations across related event contracts and trades them live on Kalshi, Polymarket and Solan GitHub
   - concepts: arbitrage
6. **6.34** [Forecast Sports Outcomes under Efficient Market Hypothesis: Theoretical and Experimental Analysis of Odds-Only and Generalised Linear Models](https://arxiv.org/abs/2604.17194v1) - `arxiv` - nov 0.40 / test 1.00 / rel 0.47
   - Converting betting odds into accurate outcome probabilities is a fundamental challenge in order to use betting odds as a benchmark for sports forecasting and market efficiency analysis. In this study, we propose two methods to overcome the limitations of exist
7. **6.21** [Explaining Basketball Shot Classifications with Grad-CAM: An Investigation of Shortcut Reliance with Spatiotemporal Correlations](https://arxiv.org/abs/2610.33263v1) - `arxiv` - nov 0.75 / test 0.92 / rel 0.22
   - Basketball action recognition is used in high-stakes scenarios to inform such tasks as specialized coaching, yet the evidence used by its deep-learning models is poorly understood. This paper investigates whether there is evidence that an R(2+1)D-18 model trai
   - via followup:dataset:ParlayMarket: Automated Market Making for Parlay-style Joint Co
8. **6.18** [seang1121/ncaab-MarchMadness-Trend-analysis](https://github.com/seang1121/ncaab-MarchMadness-Trend-analysis) - `github` - nov 0.64 / test 1.00 / rel 0.22
   - March Madness bracket predictor — 5-model ensemble, 14-year backtest, 77% accuracy. Generates optimized brackets with Monte Carlo simulation. | topics: bracket-predictor, college-basketball, data-analysis, ensemble-model, march-madness, monte-carlo, ncaab, pyt
9. **6.12** [digsallday/Beating-the-House-Identifying-Inefficiencies-in-Sports-Betting-Markets](https://github.com/digsallday/Beating-the-House-Identifying-Inefficiencies-in-Sports-Betting-Markets) - `github` - nov 0.49 / test 0.60 / rel 0.73
   - Inefficient markets allow investors to consistently outperform the market. In order to demonstrate that inefficiencies exist in sports betting markets, we created a betting algorithm that generates above market returns for the NFL, NBA, NCAAF, and NCAAB bettin
10. **5.88** [sswadkar/kalshi-interface: FastAPI-based trading dashboard and REST API for interacting with Kalshi’s prediction markets. Includes automated polling of market data, open positions, and resting orders — plus endpoints for placing, canceling, and tracking trad](https://news.google.com/rss/articles/CBMiV0FVX3lxTFBrY1ljYUkwV0lfUVZRY1gzd3V0VHlNOW1FZURLa0lnM1pjUUt6VU1FVDdYYkt6OEFOMXVTUzNXd2N5aXNqTzN2YUdXMlp0NjAtZ3FSOTN2dw?oc=5) - `gnews` - nov 0.51 / test 0.84 / rel 0.40
   - sswadkar/kalshi-interface: FastAPI-based trading dashboard and REST API for interacting with Kalshi’s prediction markets. Includes automated polling of market data, open positions, and resting orders — plus endpoints for placing, canceling, and tracking trad G
   - concepts: rest
11. **5.83** [LuciferForge/polymarket-odds-scanner: Find mispriced sports markets on Polymarket by comparing against real sportsbook odds from ESPN. Free, no API key needed. NHL systematically overpriced (10-17% edges). 5%+ edge signals = 100% win rate.](https://news.google.com/rss/articles/CBMiZkFVX3lxTFBPeUVsY2t0azBsTlZqV1Myal9WbnBHelVaamI4SkowX0hoN0tIWVc5RFZlcktvTG5SeDY0SVJlMGxNVGs4OHN6VmVSQ0d6RjVqalJISHFRSjBKTjhJd1BfM2Joa2txdw?oc=5) - `gnews` - nov 0.22 / test 0.48 / rel 1.00
   - LuciferForge/polymarket-odds-scanner: Find mispriced sports markets on Polymarket by comparing against real sportsbook odds from ESPN. Free, no API key needed. NHL systematically overpriced (10-17% edges). 5%+ edge signals = 100% win rate. GitHub
12. **5.64** [austron24/kalshi-cli: A command-line interface for the Kalshi prediction market API](https://news.google.com/rss/articles/CBMiUEFVX3lxTE9GdTUtdEFEM0JldkdwZGdDUE1CYWtOVVVzbTZIazJyN1NqOVZYM0hBRC1pNG52Qk9YNVVhdmQ5OW8yMVJtUi0wXzF0UFh5NVlz?oc=5) - `gnews` - nov 0.42 / test 0.68 / rel 0.57
   - austron24/kalshi-cli: A command-line interface for the Kalshi prediction market API GitHub

## Cycle 9 - 2026-12-28 11:11 PST

Jobs: 14 run (14 ok, 0 failed) - raw 197, new after dedupe 171, hard-rejected 20, top-decile kept 3 - 7.3s
Sources: arxiv 1/1, gnews 13/13

1. **4.29** [Penguins vs. Sharks Prediction: NHL Win Probability Model – Nov. 11](https://news.google.com/rss/articles/CBMiqgFBVV95cUxOX3dOVm5qd3ZPVWZneEVjcFNnamVPZU5scVQxTUx3ZGNrNkwxdFdPdkZuV19Na0oxTmhZT1Y5bmU3cVBKLUNzOE1UTERvaWlpeXlSYnRvdWJwRUdQRmJocVdfb1Y0bldEMlZ3Y0dZVWxXeTZudGhWUWJBZW16TFdMX2hXbXdDbUZQNXdVUGRVNFZhVnhHYzMzcWxwMDR1NjVTNzdNdmh3T3BHQQ?oc=5) - `gnews` - nov 0.42 / test 0.41 / rel 0.45
   - Penguins vs. Sharks Prediction: NHL Win Probability Model – Nov. 11 BetMGM US
   - concepts: win probability
2. **4.29** [Rangers vs. Canucks Prediction: NHL Win Probability Model – Nov. 13](https://news.google.com/rss/articles/CBMiqgFBVV95cUxNbjZIWVBrUEhJOHdULVJnckYwZDlsR1dsNWpyS2VqdDJFMXhlS3lMVmxpMjhrNGh6WExsMEdWd2xadnkzN1A3Skg0UGhfdFVwVVVVeHIyVlJtRVRPSGY1eTlfWlAwaDZQTV9GMWc0S3R0VkpoUGpSQlJMdzNBenpwUW1fR20xV2s3WkZrbnNpZ19IM3N1b1RuYU11TWpoeXFkRGdqRU9KVnB2Zw?oc=5) - `gnews` - nov 0.42 / test 0.41 / rel 0.45
   - Rangers vs. Canucks Prediction: NHL Win Probability Model – Nov. 13 BetMGM US
   - concepts: win probability
3. **4.27** [NBA names Kalshi and Polymarket preferred prediction markets](https://news.google.com/rss/articles/CBMieEFVX3lxTE9lZDNxeVZ0RjdjNksya05WeS1hUVpTY0xoUU0yQzVCUkVzRlBFdVdKSURlQmxHbUtZNHhMdUxmTUNFeVhyR3FjSjZkRFQtZHd4UUZMbVZwaGY3UGNrUmg3Q2ktVHc1cEV6UzVjMXZWOWZXUGtubDRsTw?oc=5) - `gnews` - nov 0.28 / test 0.20 / rel 0.78
   - NBA names Kalshi and Polymarket preferred prediction markets Insider Sport

## Cycle 10 - 2026-12-28 11:47 PST

Jobs: 14 run (14 ok, 0 failed) - raw 209, new after dedupe 152, hard-rejected 42, top-decile kept 5 - 7.4s
Sources: gnews 14/14

1. **7.67** [Synpath-ai/synpath: One open-source API for prediction markets. Trade Kalshi, Polymarket, Polymarket US and Opinion with one Python SDK: unified market data, smart order routing across venues, and advanced order types. Plus tick-level Kalshi order book](https://news.google.com/rss/articles/CBMiTkFVX3lxTFBiRnJTeElETFlnc2tMQ0p4Ti1mTzFRZ1pBN1dpb1BCQTJ0ZU44OWxVbFhLbU1Kdy0weXFfTm13SDVTYTlyN29fYjZNQ0dIQQ?oc=5) - `gnews` - nov 0.40 / test 1.00 / rel 0.85
   - Synpath-ai/synpath: One open-source API for prediction markets. Trade Kalshi, Polymarket, Polymarket US and Opinion with one Python SDK: unified market data, smart order routing across venues, and advanced order types. Plus tick-level Kalshi order book GitHub
   - concepts: order book | via followup:author:Synpath-ai/synpath | candidate: `candidates/CAND-20261228-synpath-ai-synpath-one-open-source.md`
2. **6.04** [droher/boxball: Prebuilt Docker images with Retrosheet's complete baseball history data for many analytical frameworks. Includes Postgres, cstore_fdw, MySQL, SQLite, Clickhouse, Drill, Parquet, and CSV.](https://news.google.com/rss/articles/CBMiSEFVX3lxTE5nXzRBMVQxLXhVU0lzZEZfbWRwcm9xNXdITzhXRDN3Z2hWVWhmeHpuY3VraUFPZ0Q3QmhNMVhvSjRQTEw5RVVKYw?oc=5) - `gnews` - nov 0.78 / test 0.84 / rel 0.22
   - droher/boxball: Prebuilt Docker images with Retrosheet's complete baseball history data for many analytical frameworks. Includes Postgres, cstore_fdw, MySQL, SQLite, Clickhouse, Drill, Parquet, and CSV. GitHub
   - via followup:author:droher/boxball
3. **4.62** [Kalshi prediction market data earns vote of confidence in Fed paper](https://news.google.com/rss/articles/CBMib0FVX3lxTFBGOFA4dlcyN1M5bVgzQ19wQkFESFJmdmJmeGtiQnphSGJhVHFUQjh5OE5JNzZsbURTSEFPcUticmRtM0tQMkNCTGhJbGFnYTIyNThKbXd3VUFDUUU1a0dJRHpObnhpNTVkdHRQSlE0bw?oc=5) - `gnews` - nov 0.23 / test 0.55 / rel 0.57
   - Kalshi prediction market data earns vote of confidence in Fed paper Axios
4. **4.35** [How Are Same Game Parlay Odds Calculated? 9 SGPs, 9 Underpays](https://news.google.com/rss/articles/CBMikwFBVV95cUxOUlJRcU1vSWJ0c3dieDJUNWRVUmNZcmV6TEZpMUduZy1CR0hJZGxBWUJOWUpsNFl2dHhYal9XTW5uWVg2Zm1zLWRqM2JMdUhJWTg5QzNhWWJoUUVwMERhMF9ORFVmVVZOczJqSkRxdnVPMWFPTXI0a0dMNWttN2pFU0NidjVxdlFnUE93a2ppZWdxYmc?oc=5) - `gnews` - nov 0.34 / test 0.00 / rel 0.95
   - How Are Same Game Parlay Odds Calculated? 9 SGPs, 9 Underpays OddsShopper
   - concepts: same game parlay
5. **4.20** [DraftKings' Mispriced Same Game Parlay Highlights Bigger Concerns For Sports Betting Industry](https://news.google.com/rss/articles/CBMihwFBVV95cUxOSS1Ua05Pd1VHa19aTEtGa1BvZENmNHJIaWhtOWtTeURwVlliaHZqZFVoT1VFX0FXQ2ZiVlctWFI0UWEyWHZramE1bmNaUGhaRHFPWWlKWV9IYVlMY0ZMT1hkZXVOWWVmcWZ0V2V1NjBuUGVNb0NnZU9EcWRDSmxXblJMMUNtWFk?oc=5) - `gnews` - nov 0.23 / test 0.00 / rel 1.00
   - DraftKings' Mispriced Same Game Parlay Highlights Bigger Concerns For Sports Betting Industry Action Network
   - concepts: same game parlay

## Cycle 11 - 2026-12-28 12:23 PST

Jobs: 15 run (13 ok, 2 failed) - raw 265, new after dedupe 99, hard-rejected 35, top-decile kept 8 - 58.1s
Sources: arxiv 1/1, github 1/1, gnews 10/10, hn 1/1, pullpush 0/1, reddit_direct 0/1
Failed jobs: reddit_direct(model:403); pullpush(model:0)

1. **5.29** [[Polymarket) CLOB /orderbook-history endpoint no longer returns data (affects PolymarketDataLoader)](https://news.google.com/rss/articles/CBMibkFVX3lxTE9yNzdHVTJmaFZ4ejU5YUN5T0lYVVAzVEVqZ21PemNHS3JWMERBOV9PRFZGUUJoSmlsTVRrUmFqVGE2Y0QyUndiNHJtTE5iZW1CNXR2TG10RC1PN2NtNHB4bTJNbVFpenVkVHM4RWdR?oc=5) - `gnews` - nov 0.54 / test 0.48 / rel 0.57
   - [Polymarket] CLOB /orderbook-history endpoint no longer returns data (affects PolymarketDataLoader) GitHub
   - concepts: order book | via followup:dataset:Synpath-ai/synpath
2. **4.95** [AlvinHon/orderbook-cs: An example API server in ASP.NET C# that implements order book](https://news.google.com/rss/articles/CBMiUkFVX3lxTE9aMm9OT0x3U2hVRGNMQlZyWUIzdnB6S1c3bHFuTzB5NU1DcHplRVYyakhXc21aZ2tEOHZNeWNlYmMxZVpMUnJNT3dkWE1TZmlnLXc?oc=5) - `gnews` - nov 0.42 / test 0.48 / rel 0.57
   - AlvinHon/orderbook-cs: An example API server in ASP.NET C# that implements order book GitHub
   - concepts: order book | via followup:dataset:Synpath-ai/synpath
3. **4.68** [Prediction market parlays: How to build a same game parlay on ProphetX with no extra fees](https://news.google.com/rss/articles/CBMi2wFBVV95cUxNQUpqaGJHUVJKMEFrdW5OblJsRjZ1RENZdFZUMGdPelFZQVFKUjhBdlFBM0lvaUhDTGRxdGFIYUNNZFptQ3duLUxOMlIxVmM2cjFjZzFoQTFHZUJmeXEyTlJXLXJsaVNWY2FFZ29IejJpZXBHYVljMFFkSXBMWjdNdFREUXdoY0I0eTVMUzQ0SmU0T2Y4OG56YTRDRTJERXdabmo1RU03blJlMlMxTkg2Y3Q4alZYbTlWWDMwdEhXOUFXMjVoYzdVQ3RMcWZ1d1J4Rjd4UE9FVnBudDQ?oc=5) - `gnews` - nov 0.16 / test 0.20 / rel 1.00
   - Prediction market parlays: How to build a same game parlay on ProphetX with no extra fees Sporting News
   - concepts: same game parlay
4. **4.64** [alpacahq/example-hftish: Example Order Book Imbalance Algorithm](https://news.google.com/rss/articles/CBMiVEFVX3lxTE9UWS15c25ZSDZwTVNlcldHbmF0UC1sQzd1eGVMVndYcExkSW9QSzhiZm5UdFVEQzQwUU13WC1HRGcyR0lnZllGLTVUdzR5SWJkY1JjWg?oc=5) - `gnews` - nov 0.57 / test 0.55 / rel 0.28
   - alpacahq/example-hftish: Example Order Book Imbalance Algorithm GitHub
   - concepts: order book | via followup:dataset:Synpath-ai/synpath
5. **4.59** [TLOB: A Novel Transformer Model with Dual Attention for Stock Price Trend Prediction with Limit Order Book Data](https://news.google.com/rss/articles/CBMiUEFVX3lxTE43MnUybF9aZnpYemZRQ3N2bld0LTBNV3R5ejNzeHZ6NDJJR3NWdWh3ajBBWHdMcGhqc0tPcXljcGx2NkxydXFMbkI5SkNuUmhk?oc=5) - `gnews` - nov 0.16 / test 0.89 / rel 0.28
   - TLOB: A Novel Transformer Model with Dual Attention for Stock Price Trend Prediction with Limit Order Book Data GitHub
   - concepts: order book | via followup:dataset:Synpath-ai/synpath
6. **4.44** [Who is Scott Foster? 30-year NBA referee who was involved in 2007 match fixing scandal under the scanner again | Hindustan Times](https://news.google.com/rss/articles/CBMiigJBVV95cUxOREwtV2xLYnhWSjFyV3A5d3FGSzd1SmItVVZHZHRfWXo4YWNxUVBvQkJVU1oxaG9GczljaFJHcVVoSThiQkxlZVVYeFBPTGJ5aktnUTF6bzBTY2dhR29kQkV2bDZQSkRnU2VIZFNZRFJrWWI3cVFSMy1fUFpLUC1MZ1RxV2FDQ0tjQjZlbklmZTA3c2xmeTNiUkk2VnZidkFfaDhBOGhSbGZwMU1GSFdadS1iWnJUN0d2OC1JWHg1R2x5ZkQtX2MxNUJpNGFiYkZwR0tLaEpyaVUxaVo5aHMyeHludXB3WGlINmtFQWQzcHVhUVQwTHNzZ3M5ZERmanVZSDBpNkJTZnl5Z9IBjwJBVV95cUxPOTZsMjRpdEp0WmlfMnc4clNiSjJpXzJvNzdUWGtfRThqT3VhLUJ0WXp6SXBKcUZjaTZudG5SSE5xcGNTSzV2elhRdVU1NG1lZ2RiVHNncHFRX1RzcnpOcjY4OXlCRlJyM0pyZmJHeFVzVEJlc3Jxay1nM01RSTVVeVgyLUNGcHhSNDBfbW82UlVlaEdQR1lnSDFtTlhzVzdCcVpSY2hBdFZGWHpqcF83MlNkZ3lwdlhEdExOelRKaWVJQkZaaTZnQ09wTkx4c01zUGFZcERqQ2tFQzFCYTFnOEdfd2U4RlFHczZQWGVJZzYzLXdJaVdNNHo4OW5EdlE5ZlZueUkwSDdJbmJPelFV?oc=5) - `gnews` - nov 0.90 / test 0.00 / rel 0.50
   - Who is Scott Foster? 30-year NBA referee who was involved in 2007 match fixing scandal under the scanner again | Hindustan Times Hindustan Times
   - concepts: referee
7. **4.34** [NFL Sunday Night Football Same Game Parlay: Buccaneers vs. Bears](https://news.google.com/rss/articles/CBMiogFBVV95cUxOMFRhWDV3X1RMTnNmMHBfclAyVWlfejllT0RYMjR6aGZ5U3dROUc1b2N6MXdZYzM1QWpOZGZ6T19KUm1qSGx4YlRFUkpVN24zWDdBd2RYYmxqX21hNllxOEg4UUpnbDhNTjIza19MVTB3dWRQYVl4Y2xUS2JsTXJRbmNCVDlnaWJMOUVVZG5ocFVFOUxrOElaWHcyYUo5RmVSOHfSAacBQVVfeXFMTTlQa09ZSjRNbmIzMlk3R1lXczhoRHZzZkZLZWVyc2c1RnE4UjFtcWowTkF5czlxcS1salhpaXV0aDdzVHpPZElSNGhucDBxV2lLN0g3MkF5NWVHbkd4aXJFTWFkMnRXeFFud3cxRXlJUzVRWDFoREV1UnFUTWZJQUJ2MjZPZndaTE8xMlMzSkVhYU5IOG1kcS1qdFpWdlhaQWNmWVFKNFE?oc=5) - `gnews` - nov 0.28 / test 0.00 / rel 1.00
   - NFL Sunday Night Football Same Game Parlay: Buccaneers vs. Bears BettingPros
   - concepts: same game parlay
8. **4.34** [Falcons vs Packers SGP – Get a Correlated +375 Same-Game Parlay for TNF](https://news.google.com/rss/articles/CBMisgFBVV95cUxOMUljRXR1UFh6cW9PWjc3cXdIaGx5S2JSWXQtS1BFR19JMzJDZkVzVWdyZHZkaVBFdFN3SWJrUUZCalh0Z0d4enUxZkNCaklBVTdKaUQzRVB6M1VINEQzY2FfOTdJc2NWRHdCX1N2ZEFSZGhraXZBS2Y2d3JTanFNQkZpbWpNd0dKelNyLXJwTFgtTG5qcFVETC1KRXhGLUNLaDJrRzU5cTF0ejdqeE5rLW1n?oc=5) - `gnews` - nov 0.28 / test 0.00 / rel 1.00
   - Falcons vs Packers SGP – Get a Correlated +375 Same-Game Parlay for TNF Sports Betting Dime
   - concepts: same game parlay

## Cycle 12 - 2026-12-28 13:11 PST

Jobs: 15 run (13 ok, 2 failed) - raw 211, new after dedupe 12, hard-rejected 2, top-decile kept 2 - 94.4s
Sources: arxiv 5/5, github 3/3, gnews 2/2, hn 2/2, pullpush 1/2, reddit_direct 0/1
Failed jobs: reddit_direct(closing line:403); pullpush(closing line:0)

1. **6.19** [alexmueller07/nfl-betting-prediction](https://github.com/alexmueller07/nfl-betting-prediction) - `github` - nov 0.41 / test 1.00 / rel 0.42
   - NFL Machine Learning Prediction Bot | A comprehensive ML system that predicts NFL game outcomes using historical data and real-time APIs. Features dual models for win/loss classification and score regression, integrating TheSportsDB, The Odds API, and OpenWeat
   - candidate: `candidates/CAND-20261228-alexmueller07-nfl-betting-prediction.md`
2. **6.16** [Gamblers Learn from Experience](https://arxiv.org/abs/2011.00432v2) - `arxiv` - nov 0.49 / test 0.81 / rel 0.53
   - Mobile phone-based sports betting has exploded in popularity in many African countries. Commentators worry that low-ability gamblers will not learn from experience, and may rely on debt to gamble. Using data on financial transactions for over 50 000 Kenyan sma
   - concepts: bayesian updating | via followup:dataset:The Impacts of Increasingly Complex Matchup Models on Baseball  | candidate: `candidates/CAND-20261228-gamblers-learn-experience.md`

## Cycle 13 - 2026-12-28 13:56 PST

Jobs: 17 run (11 ok, 6 failed) - raw 151, new after dedupe 4, hard-rejected 0, top-decile kept 0 - 191.7s
Sources: arxiv 2/2, github 2/2, gnews 4/4, hn 3/3, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(player props:403); pullpush(player props:0); reddit_direct(backtest:403); pullpush(backtest:0); reddit_direct(player props model:403); pullpush(player props model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 14 - 2026-12-28 14:28 PST

Jobs: 16 run (12 ok, 4 failed) - raw 227, new after dedupe 38, hard-rejected 3, top-decile kept 3 - 103.5s
Sources: arxiv 4/4, github 3/3, gnews 4/4, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(sharp:403); pullpush(sharp:0); reddit_direct(sports:403); pullpush(sports:429)

1. **5.99** [I built an iPhone app that treats MLB home runs like their own sport. I think the next step is “RedZone for HR bettors” — am I onto something or overbuilding it?](https://www.reddit.com/r/sportsbook/comments/1v6gb6b/i_built_an_iphone_app_that_treats_mlb_home_runs/) - `reddit` - nov 0.41 / test 0.45 / rel 0.92
   - I’m a huge baseball/data nerd, and I started building this because I was constantly bouncing between different apps for **scores, Statcast, home runs, player props, sportsbook prices, and the players I actually cared about.** The original idea was simple: # Tr
   - concepts: player props
2. **4.38** [What is considered a good CLV percentage](https://www.reddit.com/r/sportsbook/comments/1mifb9b/what_is_considered_a_good_clv_percentage/) - `reddit` - nov 0.29 / test 0.00 / rel 1.00
   - Hello, I’m new to advantaged sports betting but am looking to do top down betting. I’ve had some decent success using circa lines for baseball and getting clv at other books before they close their line. But these are very small edges like .5%. My best so far 
   - concepts: closing line, closing line value
3. **4.27** [I Backtested 640,000+ Outcomes to See Which Australian Bookmaker Prices Markets Best](https://www.reddit.com/r/sportsbook/comments/1rkliyc/i_backtested_640000_outcomes_to_see_which/) - `reddit` - nov 0.46 / test 0.36 / rel 0.47
   - **TL;DR** * Naive edge betting vs sharp markets lost -5.8% overall. * Asian handicaps (1.5–2.5 odds, 3%+ edge) showed +10% ROI. * Match odds longshots were a disaster (-11.7% ROI). * BTTS markets are barely better than coin flips (Brier \~0.25). * Extreme tota

## Cycle 15 - 2026-12-28 15:02 PST

Jobs: 17 run (11 ok, 6 failed) - raw 165, new after dedupe 18, hard-rejected 3, top-decile kept 0 - 252.0s
Sources: arxiv 3/3, github 3/3, gnews 5/5, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(arbitrage:403); pullpush(arbitrage:0); reddit_direct(microstructure:403); pullpush(microstructure:0); reddit_direct(sports:403); pullpush(sports:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 16 - 2026-12-28 15:34 PST

Jobs: 15 run (13 ok, 2 failed) - raw 230, new after dedupe 57, hard-rejected 0, top-decile kept 1 - 110.8s
Sources: arxiv 3/3, github 3/3, gnews 5/5, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(arbitrage:403); pullpush(arbitrage:429)

1. **5.62** [Free AI tool for NBA analysis — live DraftKings odds, injury reports, player props and Poisson model](https://www.reddit.com/r/nba/comments/1s22nv5/free_ai_tool_for_nba_analysis_live_draftkings/) - `reddit` - nov 0.00 / test 0.61 / rel 1.00
   - [removed]
   - concepts: player props, injury

## Cycle 17 - 2026-12-28 16:05 PST

Jobs: 14 run (14 ok, 0 failed) - raw 279, new after dedupe 82, hard-rejected 9, top-decile kept 9 - 75.3s
Sources: arxiv 3/3, github 3/3, gnews 5/5, pullpush 3/3

1. **7.54** [DanielTomaro13/sportsdata-agents](https://github.com/DanielTomaro13/sportsdata-agents) - `github` - nov 0.37 / test 1.00 / rel 0.83
   - Free, open-source agentic sports-data workbench — 32 specialist agents over live odds + stats from 64 providers: value & arbitrage detection, backtesting with CLV, live monitors, racing, fantasy. Can place bets under a policy you set; defaults to paper, stakes
   - concepts: closing line value, arbitrage | candidate: `candidates/CAND-20261228-danieltomaro13-sportsdata-agents.md`
2. **5.73** [The Reliability Horizon: A Temporal Stress Test for Forecast Recalibration](https://arxiv.org/abs/2612.37000v1) - `arxiv` - nov 0.52 / test 0.36 / rel 0.83
   - Recalibration that helps retrospectively can fail once deployed. We introduce the reliability horizon, a deployment protocol that requires a calibration gain to survive three checks: a balanced audit across lead times, utility guardrails, and independent tempo
   - concepts: calibration
3. **5.54** [sparegk/smart-odds](https://github.com/sparegk/smart-odds) - `github` - nov 0.52 / test 0.53 / rel 0.62
   - A sports-betting intelligence platform for football, built to model match probabilities, compare bookmaker prices, detect explainable value and arbitrage, validate strategies with leakage-safe backtesting. | topics: backtesting, data-engineering, fastapi, foot
   - concepts: arbitrage
4. **5.09** [From Single-Actor Environments to Multi-Actor Event Worlds: Can LLMs Be Event World Models?](https://arxiv.org/abs/2610.30488v1) - `arxiv` - nov 0.50 / test 0.74 / rel 0.28
   - World models help agents assess the consequences of their actions before acting. Many real systems, however, involve multiple actors who make their own decisions, can evolve even when the agent takes no action, and are only partially observed through event log
5. **5.04** [Measuring Trade Direction in a Prediction Market: Settlement Ground Truth and Trading-Cost Measurement on Polymarket](https://arxiv.org/abs/2610.06412v1) - `arxiv` - nov 0.57 / test 0.35 / rel 0.83
   - Trade-sign errors can change measured trading costs even when classification accuracy is high. We validate the side of Polymarket's public trade prints against the taker leg of each print's on-chain settlement. On twelve selected days between April and August 
6. **4.97** [Time-Varying Favorite-Longshot Bias in Polymarket Weather Markets](https://arxiv.org/abs/2610.13593v1) - `arxiv` - nov 0.50 / test 0.51 / rel 0.48
   - Prediction-market prices combine traders' judgments about future outcomes, but their errors may be concentrated in particular price ranges and change as settlement approaches. Prior cross-category evidence shows that Polymarket weather markets have larger pric
   - concepts: weather
7. **4.57** [Do Your Own Research: Learning to Forecast by Learning to Search](https://arxiv.org/abs/2610.01955v1) - `arxiv` - nov 0.46 / test 0.63 / rel 0.28
   - Outcome-based reinforcement learning can train language models to forecast real-world events, but prior forecasting work either freezes research context before training or deploys agentic research only at test time, so the skill of gathering evidence is never 
8. **4.53** [Nesvilab/DIA-Umpire: Computational analysis for mass spectrometry-based proteomics data](https://news.google.com/rss/articles/CBMiT0FVX3lxTE02dXBMVU9BMGd1LXFfdTBKTE1YbU0xLUh5eUVNQTlFb0NwcDNjcVI3XzZ6M3pKRjNVQnVCekNZcGxCZDhHZk9GRk51TU15LVk?oc=5) - `gnews` - nov 0.62 / test 0.48 / rel 0.28
   - Nesvilab/DIA-Umpire: Computational analysis for mass spectrometry-based proteomics data GitHub
   - concepts: umpire | via followup:dataset:cmartinez131/umpire-batter-analytics-api
9. **4.53** [cctsou/DIA-Umpire: Computational analysis for mass spectrometry-based proteomics data](https://news.google.com/rss/articles/CBMiTEFVX3lxTE1sMmFwMXFnWVVtZDQtbUVXWHRyRG9iZDl0MzVuMjhncmZrY3F5RzV1WWEzWm1FNUZyb0FGMnJfeDllb3RmMHJsTXM5b24?oc=5) - `gnews` - nov 0.62 / test 0.48 / rel 0.28
   - cctsou/DIA-Umpire: Computational analysis for mass spectrometry-based proteomics data GitHub
   - concepts: umpire | via followup:dataset:cmartinez131/umpire-batter-analytics-api

## Cycle 18 - 2026-12-28 16:38 PST

Jobs: 15 run (13 ok, 2 failed) - raw 252, new after dedupe 85, hard-rejected 0, top-decile kept 3 - 159.7s
Sources: arxiv 3/3, github 2/2, gnews 5/5, pullpush 3/4, reddit_direct 0/1
Failed jobs: reddit_direct(player props:403); pullpush(player props:0)

1. **6.62** [Adaptive Curves for Optimally Efficient Market Making](https://arxiv.org/abs/2406.13794v2) - `arxiv` - nov 0.62 / test 0.36 / rel 1.00
   - Automated Market Makers (AMMs) are essential in Decentralized Finance (DeFi) as they match liquidity supply with demand. They function through liquidity providers (LPs) who deposit assets into liquidity pools. However, the asset trading prices in these pools o
   - concepts: market microstructure, market making, arbitrage | via followup:author:ZeroSwap: Data-driven Optimal Market Making in DeFi
2. **5.37** [Sports betting is getting so bad I’m literally betting on politics now instead](https://www.reddit.com/r/hockey/comments/1p8lnki/sports_betting_is_getting_so_bad_im_literally/) - `reddit` - nov 0.43 / test 0.16 / rel 1.00
   - Been betting nhl for 4 years. Used to be able to find decent edges on player props, some totals, occasional spread value. Now? Absolute disaster. Books limit you after like 3 winning bets, odds are trash, everything moves before you can get down. So i started 
   - concepts: player props, weather
3. **4.35** [[Baugh) Spencer Martin has a lower-body injury and is day-to-day. Rangers goalie depth chart is: Shesterkin — left tonight's game, Korpisalo — lower-body injury not skating yet, Garand, Martin — lower-body injury day-to-day, Tung.](https://www.reddit.com/r/hockey/comments/1x239bh/baugh_spencer_martin_has_a_lowerbody_injury_and/) - `reddit` - nov 0.67 / test 0.00 / rel 0.67
   - https://i.redd.it/uvfhs78zqjuh1.png
   - concepts: injury

## Cycle 19 - 2026-12-28 17:10 PST

Jobs: 14 run (14 ok, 0 failed) - raw 274, new after dedupe 9, hard-rejected 3, top-decile kept 1 - 8.7s
Sources: arxiv 1/1, gnews 13/13

1. **6.68** [PredictionMarketBench: A SWE-bench-Style Framework for Backtesting Trading Agents on Prediction Markets](https://arxiv.org/abs/2602.00133v1) - `arxiv` - nov 0.41 / test 1.00 / rel 0.90
   - Prediction markets offer a natural testbed for trading agents: contracts have binary payoffs, prices can be interpreted as probabilities, and realized performance depends critically on market microstructure, fees, and settlement risk. We introduce PredictionMa
   - concepts: market microstructure | via followup:dataset:ZeroSwap: Data-driven Optimal Market Making in DeFi | candidate: `candidates/CAND-20261228-predictionmarketbench-swe-bench-style-framework-back.md`

## Cycle 20 - 2026-12-28 17:40 PST

Jobs: 14 run (14 ok, 0 failed) - raw 227, new after dedupe 31, hard-rejected 2, top-decile kept 0 - 7.0s
Sources: gnews 14/14

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 21 - 2026-12-28 18:10 PST

Jobs: 14 run (14 ok, 0 failed) - raw 249, new after dedupe 33, hard-rejected 2, top-decile kept 2 - 7.5s
Sources: arxiv 1/1, gnews 13/13

1. **4.52** [Add poly-edge: Polymarket negRisk Arbitrage & CLOB Execution Verifier (CLI + MCP + Telegram Bot)](https://news.google.com/rss/articles/CBMiZ0FVX3lxTE1DajlybHlqeG1JSVJnTURsNWl1ZkU3bzIwU3cxRmozd1M0OWYwemdKNG5MTlpHaEo0MUtHcTZsdGdxdFNqUF9YWXpIT2UzRTdYT2JHck5IWVJVWFo3TWI4cGZCb05ydDA?oc=5) - `gnews` - nov 0.49 / test 0.32 / rel 0.55
   - Add poly-edge: Polymarket negRisk Arbitrage & CLOB Execution Verifier (CLI + MCP + Telegram Bot) GitHub
   - concepts: arbitrage | via followup:dataset:dexorynlabs/polymarket-trading-bots
2. **4.23** [dexorynlabs/polymarket-copy-trading-bot: Polymarket copy trading bot: mirror top traders' wallets in real time. Multi-wallet, predictions & perps, web dashboard, dry-run mode, live-tested with real on-chain PnL proof. Open source, Python. Good Polymarket Cop](https://news.google.com/rss/articles/CBMiakFVX3lxTE9jczMzQ0xRRFNPZHNwdmtSMUxpRjZLN1ZvSEU1Rm5vRFlXenF3VHpZX011T0RKWXpQUUo4QnkxZFFmam40NHN2RWs5RlVUUHFLV0VTcGs4R25EMU5kTW1HMlBkdndjWm81R3c?oc=5) - `gnews` - nov 0.33 / test 0.64 / rel 0.28
   - dexorynlabs/polymarket-copy-trading-bot: Polymarket copy trading bot: mirror top traders' wallets in real time. Multi-wallet, predictions & perps, web dashboard, dry-run mode, live-tested with real on-chain PnL proof. Open source, Python. Good Polymarket Cop G
   - via followup:author:dexorynlabs/polymarket-trading-bots

## Cycle 22 - 2026-12-28 18:42 PST

Jobs: 16 run (10 ok, 6 failed) - raw 175, new after dedupe 8, hard-rejected 1, top-decile kept 0 - 122.5s
Sources: arxiv 3/3, github 2/3, gnews 2/3, hn 2/2, pullpush 1/3, reddit_direct 0/2
Failed jobs: github(sports betting model:403); reddit_direct(model:403); pullpush(model:0); gnews(site:scribd.com parlay correlation:429); reddit_direct(parlay:403); pullpush(parlay:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 23 - 2026-12-28 19:18 PST

Jobs: 16 run (12 ok, 4 failed) - raw 179, new after dedupe 3, hard-rejected 0, top-decile kept 0 - 125.0s
Sources: arxiv 3/3, github 2/2, gnews 4/4, hn 3/3, pullpush 0/2, reddit_direct 0/2
Failed jobs: reddit_direct(player props:403); pullpush(player props:0); reddit_direct(backtest:403); pullpush(backtest:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 24 - 2026-12-28 19:50 PST

Jobs: 15 run (13 ok, 2 failed) - raw 207, new after dedupe 26, hard-rejected 4, top-decile kept 0 - 120.3s
Sources: arxiv 3/3, github 3/3, gnews 4/4, hn 1/1, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 25 - 2026-12-28 20:22 PST

Jobs: 15 run (13 ok, 2 failed) - raw 213, new after dedupe 23, hard-rejected 7, top-decile kept 2 - 95.6s
Sources: arxiv 3/3, github 3/3, gnews 5/5, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(arbitrage:403); pullpush(arbitrage:0)

1. **7.27** [Daily Kalshi Market Microstructure for BTC Hourly](https://www.reddit.com/r/Kalshi/comments/1peklrv/daily_kalshi_market_microstructure_for_btc_hourly/) - `reddit` - nov 0.34 / test 0.79 / rel 1.00
   - Hello people of Reddit **Some findings from today’s data (Dec 4):** **Total markets scanned:** 35,520 rows **Possible outcomes labeled:** \~90% **Distribution today:** * YES: 45.4% * NO: 44.4% * UNKNOWN (unsettled during collection): \~10% **Calibration (p\_mo
   - concepts: market microstructure, calibration | candidate: `candidates/CAND-20261228-daily-kalshi-market-microstructure-btc-hourly.md`
2. **5.07** [Question about passive limit orders on Kalshi / adverse selection](https://www.reddit.com/r/Kalshi/comments/1vlx9l1/question_about_passive_limit_orders_on_kalshi/) - `reddit` - nov 0.29 / test 0.20 / rel 1.00
   - I'm interested in getting some opinions from people who actually trade prediction markets, sports markets, or other limit-order-based markets. I've been experimenting with Kalshi NBA/WNBA player props (points, rebounds, assists). My general approach is: * Use 
   - concepts: player props, minutes

## Cycle 26 - 2026-12-28 20:57 PST

Jobs: 16 run (11 ok, 5 failed) - raw 167, new after dedupe 15, hard-rejected 1, top-decile kept 0 - 284.4s
Sources: arxiv 4/4, github 3/3, gnews 3/3, pullpush 1/3, pullpush_author 0/1, reddit_direct 0/2
Failed jobs: pullpush_author(BingBongLive:exc); reddit_direct(sports:403); pullpush(sports:0); reddit_direct(arbitrage:403); pullpush(arbitrage:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 27 - 2026-12-28 21:32 PST

Jobs: 15 run (11 ok, 4 failed) - raw 206, new after dedupe 9, hard-rejected 4, top-decile kept 0 - 308.7s
Sources: arxiv 3/3, github 3/3, gnews 3/4, pullpush 2/3, pullpush_author 0/1, reddit_direct 0/1
Failed jobs: pullpush_author(AdAccomplished3140:0); reddit_direct(pace:403); pullpush(pace:0); gnews(site:medium.com parlay correlation:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 28 - 2026-12-28 22:04 PST

Jobs: 15 run (11 ok, 4 failed) - raw 231, new after dedupe 34, hard-rejected 4, top-decile kept 4 - 108.7s
Sources: arxiv 1/3, github 3/3, gnews 5/5, pullpush 2/3, reddit_direct 0/1
Failed jobs: arxiv(all:Bayesian AND all:sports AND all:prediction:429); reddit_direct(goalie:403); pullpush(goalie:429); arxiv(all:betting AND all:"market efficiency":429)

1. **5.23** [Arbitrage sports betting as code: an arbitrage betting calculator, an odds feed scanner and an operator side arber flagger in Python.](https://news.google.com/rss/articles/CBMiaEFVX3lxTE9fd25QLS1lQksyNU1RVHIwN0VyVzYzZllYVUdEUjE4WUVESndDQ1U3MV9KcVBsV0g0RDJiQWFKSlg1RkNIcXJKNUQtUmNDdXhjQU5OX1NkXzNPTWJwZU1SbGkxeEZBM3Jj?oc=5) - `gnews` - nov 0.34 / test 0.52 / rel 0.68
   - Arbitrage sports betting as code: an arbitrage betting calculator, an odds feed scanner and an operator side arber flagger in Python. GitHub
   - concepts: arbitrage | via followup:dataset:DanielTomaro13/sportsdata-agents
2. **5.01** [mattleonard16/nflalgorithm: NFL Algorithm started end of may](https://news.google.com/rss/articles/CBMiWEFVX3lxTFBBS0p6cHVOWW5MbUxzQlRXNWs1bUVDYlhBSlNsVVd2b21xbURYb1JadTRzX0RNLU9YOW04ZlVPbkppdjVKM0xZZU1WU3UyUlNUOUZDTWx4NVQ?oc=5) - `gnews` - nov 0.77 / test 0.55 / rel 0.22
   - mattleonard16/nflalgorithm: NFL Algorithm started end of may GitHub
   - via followup:dataset:DanielTomaro13/sportsdata-agents
3. **4.73** [mmoore07129/mlb-kalshi-bot: Production MLB moneyline bot for Kalshi. Pinnacle-primary fair-value sourcing, XGBoost veto, live on a DigitalOcean droplet.](https://news.google.com/rss/articles/CBMiWEFVX3lxTE1YXzNPWmRjY3B5bU1BeFhkcWxUTXowRUplaW1xWV84Umhra0RDVFAtem1RanNzRlN2NTRyaVFjMVBWU0hicy02dkNkXzhGWS12UXFDWjkzUFE?oc=5) - `gnews` - nov 0.42 / test 0.32 / rel 0.67
   - mmoore07129/mlb-kalshi-bot: Production MLB moneyline bot for Kalshi. Pinnacle-primary fair-value sourcing, XGBoost veto, live on a DigitalOcean droplet. GitHub
   - via followup:dataset:DanielTomaro13/sportsdata-agents
4. **4.44** [JackBeerman/swarm: Research: what a fast, cheap classification model (TypeSafe's Jev) is good for inside a real decision system, tested on Polymarket prediction markets with Claude for research. Shadow-first; findings in docs/FINDINGS.md. Not advice.](https://news.google.com/rss/articles/CBMiTEFVX3lxTE5ZcWljQXR0LVVEY2w0TlJ5eFE4VllmRmZWeHlkdUlyXzlvREZkREQxRm1hdlBqMzVNamhmRDlzNWtUcENHNURoMG9MX1k?oc=5) - `gnews` - nov 0.15 / test 0.86 / rel 0.28
   - JackBeerman/swarm: Research: what a fast, cheap classification model (TypeSafe's Jev) is good for inside a real decision system, tested on Polymarket prediction markets with Claude for research. Shadow-first; findings in docs/FINDINGS.md. Not advice. GitHub
   - via followup:dataset:DanielTomaro13/sportsdata-agents

## Cycle 29 - 2026-12-28 22:36 PST

Jobs: 15 run (13 ok, 2 failed) - raw 253, new after dedupe 27, hard-rejected 2, top-decile kept 3 - 110.3s
Sources: arxiv 2/2, gnews 10/10, pullpush 1/2, reddit_direct 0/1
Failed jobs: reddit_direct(player props:403); pullpush(player props:429)

1. **4.70** [Challenge or Pass? A Dynamic Policy for MLB's Automated Ball-Strike System](https://arxiv.org/abs/2610.39452v1) - `arxiv` - nov 0.10 / test 0.81 / rel 0.45
   - Under Major League Baseball's automated ball-strike (ABS) challenge system, players must weigh the value of overturning a call against the risk of losing a challenge they may need later. We develop a policy that values an overturn through its effect on expecte
   - concepts: bayesian updating | via followup:dataset:The Reliability Horizon: A Temporal Stress Test for Forecast Re
2. **4.46** [Support-Constrained Local Randomizers for Robust Private Distribution Learning](https://arxiv.org/abs/2611.30812v1) - `arxiv` - nov 0.43 / test 0.69 / rel 0.22
   - Local differential privacy protects users before data collection, but full-support randomizers can be wasteful on ordered, metric, or semantic alphabets. We study support-constrained local randomizers for robust private discrete learning. Restricting reports t
   - via followup:dataset:The Reliability Horizon: A Temporal Stress Test for Forecast Re
3. **4.33** [TriBet: Relative E-values for Online Machine-generated Text Detection](https://arxiv.org/abs/2612.09335v1) - `arxiv` - nov 0.34 / test 0.56 / rel 0.38
   - To ensure a formal guarantee that fully human-written text streams are not falsely accused as machine-generated text (MGT), the online betting framework (e-values) has been successfully applied on various existing detectors. However, current two-sample e-value
   - concepts: calibration | via followup:dataset:The Reliability Horizon: A Temporal Stress Test for Forecast Re

## Cycle 30 - 2026-12-28 23:06 PST

Jobs: 14 run (12 ok, 2 failed) - raw 239, new after dedupe 8, hard-rejected 6, top-decile kept 0 - 19.9s
Sources: arxiv 0/1, gnews 12/13
Failed jobs: arxiv(au:"Avi Arora":429); gnews(closing line value betting research:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 31 - 2026-12-28 23:37 PST

Jobs: 14 run (13 ok, 1 failed) - raw 192, new after dedupe 34, hard-rejected 1, top-decile kept 4 - 22.9s
Sources: gnews 13/13, pullpush_author 0/1
Failed jobs: pullpush_author(OdinEyeData:exc)

1. **6.21** [C++20 limit order book simulator modeling real-time market microstructure. Features multi-threaded matching engine, microsecond latency, and Python bindings for quantitative finance research and trading strategy analysis.](https://news.google.com/rss/articles/CBMiX0FVX3lxTE9GZWZFWW15QjZYWDduZDRyRGczVF9jU1h0ck5RdzNPbDJoVlRJWHk1eU1WOU1jd2piZnBHUFJkUGtxYUxPT256VkhhSlNQWm12LTRzSXBSVi1MVGVwNzFn?oc=5) - `gnews` - nov 0.00 / test 0.86 / rel 0.92
   - C++20 limit order book simulator modeling real-time market microstructure. Features multi-threaded matching engine, microsecond latency, and Python bindings for quantitative finance research and trading strategy analysis. GitHub
   - concepts: market microstructure, order book | via followup:dataset:Daily Kalshi Market Microstructure for BTC Hourly | candidate: `candidates/CAND-20261228-c-20-limit-order-book-simulator.md`
2. **5.65** [fiquant/marketsimulator: The project simulates a generic agent based market model. The aim is to explore intimately, by simulation, the process of price formation and the market microstructure.](https://news.google.com/rss/articles/CBMiVEFVX3lxTE5TU0RxRnhQemw2dkZYTG1iSHhBLUNvbFU2QXJOWVBSS3NHVDV3OEJ5MGp1WFhuT1UwRy1SS2JXdHVDV2Q5aGNiQUVfd2dJUWVSTDFtaA?oc=5) - `gnews` - nov 0.19 / test 0.82 / rel 0.63
   - fiquant/marketsimulator: The project simulates a generic agent based market model. The aim is to explore intimately, by simulation, the process of price formation and the market microstructure. GitHub
   - concepts: market microstructure | via followup:dataset:Daily Kalshi Market Microstructure for BTC Hourly
3. **5.49** [philippdubach/polymarket-microstructure: Replication package for 'The Anatomy of a Decentralized Prediction Market: Microstructure Evidence from the Polymarket Order Book.' Eight stylized facts on a pre-registered 600-market panel plus a methodological re](https://news.google.com/rss/articles/CBMiakFVX3lxTE5zUUQ2SHJwb3dJQjY2V2V5dWxkWkZaOVk5aVNjbFFuUnZkWjQ2ZWNDZkc2ck11amVUajBZa3pRNXd3NzExRzhYY0FMYVJBSGFBZTBnTVphSTJVR0xKM05wUThvUFhLUEc1cUE?oc=5) - `gnews` - nov 0.06 / test 0.52 / rel 1.00
   - philippdubach/polymarket-microstructure: Replication package for 'The Anatomy of a Decentralized Prediction Market: Microstructure Evidence from the Polymarket Order Book.' Eight stylized facts on a pre-registered 600-market panel plus a methodological re GitH
   - concepts: market microstructure, order book | via followup:dataset:Daily Kalshi Market Microstructure for BTC Hourly
4. **5.04** [Python Implementation of the Jump Detection Algorithm as described in the Paper "Jumps in Equilibrium Prices and Market Microstructure Noise" by Suzanne S. Lee and Per A. Mykland](https://news.google.com/rss/articles/CBMiZ0FVX3lxTE9FSlJ1TGRQcnN5bWhYNTFOWGxNVUd0V18xMU90V2NkM2luZ0FiUzFvWFdZOFNwbUpGQmpHMGFEQUY2TzFwNU92d0pDdE5yejJqcllSSkxZZkhGYmVaM0hJOXdkalFJd1k?oc=5) - `gnews` - nov 0.07 / test 0.75 / rel 0.63
   - Python Implementation of the Jump Detection Algorithm as described in the Paper "Jumps in Equilibrium Prices and Market Microstructure Noise" by Suzanne S. Lee and Per A. Mykland GitHub
   - concepts: market microstructure | via followup:dataset:Daily Kalshi Market Microstructure for BTC Hourly

## Cycle 32 - 2026-12-29 00:09 PST

Jobs: 13 run (9 ok, 4 failed) - raw 184, new after dedupe 2, hard-rejected 1, top-decile kept 0 - 155.2s
Sources: arxiv 0/2, github 2/2, gnews 4/4, hn 2/2, pullpush 1/2, reddit_direct 0/1
Failed jobs: arxiv(all:"sports betting":429); reddit_direct(model:403); pullpush(model:0); arxiv(all:"prediction markets":0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 33 - 2026-12-29 05:02 PST

Jobs: 13 run (11 ok, 2 failed) - raw 207, new after dedupe 18, hard-rejected 1, top-decile kept 0 - 65.6s
Sources: arxiv 3/3, github 2/2, gnews 3/3, hn 2/2, pullpush 1/2, reddit_direct 0/1
Failed jobs: reddit_direct(closing line:403); pullpush(closing line:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 34 - 2026-12-29 06:14 PST

Jobs: 14 run (10 ok, 4 failed) - raw 184, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 133.8s
Sources: arxiv 2/2, github 3/3, gnews 2/2, hn 2/2, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(backtest:403); pullpush(backtest:0); reddit_direct(player props model:403); pullpush(player props model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 35 - 2026-12-29 07:33 PST

Jobs: 14 run (9 ok, 5 failed) - raw 198, new after dedupe 3, hard-rejected 0, top-decile kept 0 - 136.9s
Sources: arxiv 3/3, github 2/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(sharp:403); pullpush(sharp:0); github(polymarket bot:403); reddit_direct(sports:403); pullpush(sports:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 36 - 2026-12-29 08:05 PST

Jobs: 14 run (10 ok, 4 failed) - raw 190, new after dedupe 24, hard-rejected 3, top-decile kept 3 - 152.4s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(microstructure:403); pullpush(microstructure:0); reddit_direct(sports:403); pullpush(sports:0)

1. **7.41** [Does anyone need historic orderbook depth?](https://www.reddit.com/r/Polymarket/comments/1wniact/does_anyone_need_historic_orderbook_depth/) - `reddit` - nov 0.14 / test 1.00 / rel 1.00
   - Hey all, We recently got a data distribution license from Polymarket meaning we can distribute and sell data such as processing websocket information, creating our own Data API's and Websockets, and historic orderbook depthI wanted to reach out to see if this 
   - concepts: order book, arbitrage | candidate: `candidates/CAND-20261229-anyone-need-historic-orderbook-depth.md`
2. **4.49** [I’m a non-coder who built a live Polymarket bot from scratch — 63.6% win rate after 85+ real trades, live dashboard to watch (honest progress thread)](https://www.reddit.com/r/Polymarket/comments/1tpxkct/im_a_noncoder_who_built_a_live_polymarket_bot/) - `reddit` - nov 0.09 / test 0.38 / rel 0.83
   - Im an entrepreneur with minimal coding experience. Not a developer, not a quant. I built this anyway. Let me know if you want to watch it run live. It took a few months from idea to launch while wondering what the hell I got myself into. Someone on Reddit help
   - concepts: arbitrage
3. **4.41** [Interesting strategy: A trader buys both YES and NO on the same market](https://www.reddit.com/r/Polymarket/comments/1v85bps/interesting_strategy_a_trader_buys_both_yes_and/) - `reddit` - nov 0.18 / test 0.32 / rel 0.78
   - I came across one of the more unusual Polymarket strategies recently.This trader has a very large winning position in their history, yet their year-to-date profit is surprisingly small. After checking the wallet, the reason became clear: instead of trying to p
   - concepts: arbitrage

## Cycle 37 - 2026-12-29 08:38 PST

Jobs: 13 run (9 ok, 4 failed) - raw 174, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 157.7s
Sources: arxiv 0/3, github 3/3, gnews 3/3, pullpush 3/3, pullpush_author 0/1
Failed jobs: pullpush_author(No-Chemistry327:exc); arxiv(all:"closing line" AND (all:sports OR all:betting OR all:sportsbook OR all:basketball OR a:429); arxiv(all:calibration AND all:sports:429); arxiv(all:kalshi OR all:polymarket:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 38 - 2026-12-29 09:14 PST

Jobs: 14 run (10 ok, 4 failed) - raw 220, new after dedupe 5, hard-rejected 2, top-decile kept 0 - 196.5s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:0); reddit_direct(injury:403); pullpush(injury:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 39 - 2026-12-29 09:50 PST

Jobs: 15 run (9 ok, 6 failed) - raw 220, new after dedupe 12, hard-rejected 0, top-decile kept 0 - 316.3s
Sources: arxiv 1/1, github 1/1, gnews 7/7, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(player props:403); pullpush(player props:429); reddit_direct(umpire:403); pullpush(umpire:0); reddit_direct(player props:403); pullpush(player props:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 40 - 2026-12-29 10:20 PST

Jobs: 12 run (12 ok, 0 failed) - raw 171, new after dedupe 8, hard-rejected 1, top-decile kept 0 - 6.0s
Sources: gnews 12/12

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 41 - 2026-12-29 10:50 PST

Jobs: 12 run (12 ok, 0 failed) - raw 189, new after dedupe 5, hard-rejected 8, top-decile kept 0 - 6.0s
Sources: gnews 12/12

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 42 - 2026-12-29 11:32 PST

Jobs: 13 run (11 ok, 2 failed) - raw 239, new after dedupe 5, hard-rejected 3, top-decile kept 0 - 54.9s
Sources: arxiv 1/1, github 1/1, gnews 8/8, hn 1/1, pullpush 0/1, reddit_direct 0/1
Failed jobs: reddit_direct(model:403); pullpush(model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 43 - 2026-12-29 12:10 PST

Jobs: 14 run (10 ok, 4 failed) - raw 180, new after dedupe 3, hard-rejected 0, top-decile kept 0 - 138.0s
Sources: arxiv 3/3, github 3/3, gnews 2/2, hn 2/2, pullpush 0/2, reddit_direct 0/2
Failed jobs: reddit_direct(parlay:403); pullpush(parlay:0); reddit_direct(closing line:403); pullpush(closing line:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 44 - 2026-12-29 12:46 PST

Jobs: 15 run (9 ok, 6 failed) - raw 151, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 159.3s
Sources: arxiv 2/2, github 2/2, gnews 2/2, hn 3/3, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(player props:403); pullpush(player props:0); reddit_direct(backtest:403); pullpush(backtest:0); reddit_direct(player props model:403); pullpush(player props model:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 45 - 2026-12-29 13:26 PST

Jobs: 14 run (10 ok, 4 failed) - raw 208, new after dedupe 1, hard-rejected 1, top-decile kept 0 - 217.1s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(closing line:403); pullpush(closing line:429); reddit_direct(sports:403); pullpush(sports:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 46 - 2026-12-29 14:09 PST

Jobs: 14 run (10 ok, 4 failed) - raw 168, new after dedupe 3, hard-rejected 1, top-decile kept 0 - 211.3s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(arbitrage:403); pullpush(arbitrage:0); reddit_direct(sports:403); pullpush(sports:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 47 - 2026-12-29 14:42 PST

Jobs: 15 run (8 ok, 7 failed) - raw 141, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 160.1s
Sources: arxiv 3/3, github 3/3, gnews 2/3, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(arbitrage:403); pullpush(arbitrage:0); gnews(site:substack.com sports analytics betting:429); reddit_direct(player props model:403); pullpush(player props model:0); reddit_direct(pace:403)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 48 - 2026-12-29 15:13 PST

Jobs: 13 run (11 ok, 2 failed) - raw 222, new after dedupe 5, hard-rejected 0, top-decile kept 0 - 84.2s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(injury minutes:403); pullpush(injury minutes:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 49 - 2026-12-29 15:46 PST

Jobs: 16 run (7 ok, 9 failed) - raw 157, new after dedupe 3, hard-rejected 0, top-decile kept 0 - 155.7s
Sources: arxiv 2/2, github 1/2, gnews 4/4, pullpush 0/4, reddit_direct 0/4
Failed jobs: reddit_direct(goalie:403); pullpush(goalie:0); github(ncaab model:403); reddit_direct(player props:403); pullpush(player props:429); reddit_direct(umpire:403)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 50 - 2026-12-29 16:16 PST

Jobs: 12 run (11 ok, 1 failed) - raw 248, new after dedupe 2, hard-rejected 0, top-decile kept 0 - 6.2s
Sources: gnews 11/12
Failed jobs: gnews(BetBash sports betting analytics:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 51 - 2026-12-29 16:46 PST

Jobs: 12 run (12 ok, 0 failed) - raw 203, new after dedupe 13, hard-rejected 4, top-decile kept 0 - 6.3s
Sources: gnews 12/12

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 52 - 2026-12-29 17:22 PST

Jobs: 12 run (12 ok, 0 failed) - raw 214, new after dedupe 2, hard-rejected 2, top-decile kept 0 - 8.5s
Sources: arxiv 1/1, gnews 11/11

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 53 - 2026-12-29 17:53 PST

Jobs: 12 run (12 ok, 0 failed) - raw 253, new after dedupe 10, hard-rejected 7, top-decile kept 1 - 32.2s
Sources: arxiv 2/2, github 3/3, gnews 2/2, hn 2/2, pullpush 3/3

1. **5.16** [KBO win-probability modeling — 2025 OOS results and a separate 2026 historical replay](https://www.reddit.com/r/algobetting/comments/1wzkube/kbo_winprobability_modeling_2025_oos_results_and/) - `reddit` - nov 0.05 / test 1.00 / rel 0.43
   - I’m the developer behind CIKADA, a KBO baseball analytics and community site. I wanted to share the evaluation results and get feedback from people working on sports probability models. The site brings together game schedules, matchup win probabilities, starti

## Cycle 54 - 2026-12-29 18:25 PST

Jobs: 14 run (10 ok, 4 failed) - raw 177, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 119.3s
Sources: arxiv 2/2, github 2/2, gnews 3/3, hn 3/3, pullpush 0/2, reddit_direct 0/2
Failed jobs: reddit_direct(player props:403); pullpush(player props:0); reddit_direct(backtest:403); pullpush(backtest:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 55 - 2026-12-29 18:57 PST

Jobs: 12 run (12 ok, 0 failed) - raw 222, new after dedupe 19, hard-rejected 1, top-decile kept 2 - 47.7s
Sources: arxiv 3/3, github 3/3, gnews 2/2, hn 1/1, pullpush 3/3

1. **5.44** [[Free tool) Built an NFL prediction + player props site — six-factor model, real bookmaker odds, live scores](https://www.reddit.com/r/sportsbook/comments/1wqna2n/free_tool_built_an_nfl_prediction_player_props/) - `reddit` - nov 0.00 / test 0.55 / rel 1.00
   - [removed]
   - concepts: player props
2. **4.95** [MLB Betting Primer (2017) - /u/duncanbishop24](https://www.reddit.com/r/sportsbook/comments/62t2a4/mlb_betting_primer_2017_uduncanbishop24/) - `reddit` - nov 0.20 / test 0.34 / rel 0.90
   - This is meant to be an introduction to statistics, players, analysis, etc for betting on MLB. [2016 MLB Primer - I basically copy/pasted that one here and updated with more stuff. Mostly just a giant karma grab](https://www.reddit.com/r/sportsbook/comments/4cz
   - concepts: lineup, weather

## Cycle 56 - 2026-12-29 19:30 PST

Jobs: 13 run (11 ok, 2 failed) - raw 212, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 115.4s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(sports:403); pullpush(sports:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 57 - 2026-12-29 20:03 PST

Jobs: 14 run (7 ok, 7 failed) - raw 95, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 156.5s
Sources: arxiv 1/3, github 3/3, gnews 2/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: arxiv(all:copula AND all:sports:0); reddit_direct(sports:403); pullpush(sports:0); arxiv(all:"in-game" AND all:"win probability":429); reddit_direct(arbitrage:403); pullpush(arbitrage:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 58 - 2026-12-29 20:35 PST

Jobs: 13 run (10 ok, 3 failed) - raw 220, new after dedupe 1, hard-rejected 2, top-decile kept 0 - 131.9s
Sources: arxiv 2/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: arxiv(all:kalshi OR all:polymarket:0); reddit_direct(player props model:403); pullpush(player props model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 59 - 2026-12-29 21:12 PST

Jobs: 15 run (6 ok, 9 failed) - raw 120, new after dedupe 0, hard-rejected 4, top-decile kept 0 - 337.3s
Sources: arxiv 0/3, github 3/3, gnews 3/3, pullpush 0/3, reddit_direct 0/3
Failed jobs: arxiv(all:Bayesian AND all:sports AND all:prediction:429); reddit_direct(injury:403); pullpush(injury:0); arxiv(all:"Monte Carlo" AND all:sports:0); reddit_direct(goalie:403); pullpush(goalie:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 60 - 2026-12-29 21:43 PST

Jobs: 13 run (11 ok, 2 failed) - raw 226, new after dedupe 13, hard-rejected 0, top-decile kept 1 - 65.0s
Sources: gnews 10/10, pullpush 1/2, reddit_direct 0/1
Failed jobs: reddit_direct(umpire:403); pullpush(umpire:0)

1. **4.71** [komako-workshop/digital-oracle: Don't read news. Read market prices. Open-source macro & real-world price atlas + zero-dep MCP server for AI agents — 34 keyless live feeds (Polymarket, Kalshi, FRED, CFTC, GPU & LLM prices, Shanghai gold premium, sh](https://news.google.com/rss/articles/CBMiXkFVX3lxTE1ucGRBU09GNXVlX3hSSVNObDh2TEQxdmUzQWxBVDVkN1hpVFpZYVdCcmFpbzR1UjZlSHVDQjh2Y19paE5GeU16VTZqaF9FZ1hGSFdHS2xqWnBTWnk5VGc?oc=5) - `gnews` - nov 0.16 / test 0.64 / rel 0.57
   - komako-workshop/digital-oracle: Don't read news. Read market prices. Open-source macro & real-world price atlas + zero-dep MCP server for AI agents — 34 keyless live feeds (Polymarket, Kalshi, FRED, CFTC, GPU & LLM prices, Shanghai gold premium, sh GitHub

## Cycle 61 - 2026-12-29 22:13 PST

Jobs: 12 run (12 ok, 0 failed) - raw 267, new after dedupe 5, hard-rejected 0, top-decile kept 0 - 9.2s
Sources: gnews 12/12

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 62 - 2026-12-29 22:43 PST

Jobs: 12 run (12 ok, 0 failed) - raw 166, new after dedupe 2, hard-rejected 1, top-decile kept 0 - 6.5s
Sources: gnews 12/12

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 63 - 2026-12-29 23:15 PST

Jobs: 13 run (9 ok, 4 failed) - raw 182, new after dedupe 1, hard-rejected 2, top-decile kept 0 - 98.5s
Sources: arxiv 0/2, github 2/2, gnews 4/4, hn 2/2, pullpush 1/2, reddit_direct 0/1
Failed jobs: arxiv(all:"sports betting":429); arxiv(all:"prediction markets":429); reddit_direct(parlay:403); pullpush(parlay:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 64 - 2026-12-29 23:51 PST

Jobs: 13 run (11 ok, 2 failed) - raw 207, new after dedupe 1, hard-rejected 1, top-decile kept 0 - 243.5s
Sources: arxiv 3/3, github 2/2, gnews 3/3, hn 2/2, pullpush 1/2, reddit_direct 0/1
Failed jobs: reddit_direct(player props:403); pullpush(player props:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 65 - 2026-12-30 00:23 PST

Jobs: 13 run (10 ok, 3 failed) - raw 199, new after dedupe 2, hard-rejected 0, top-decile kept 0 - 111.5s
Sources: arxiv 2/2, github 2/3, gnews 2/2, hn 2/2, pullpush 2/3, reddit_direct 0/1
Failed jobs: github(baseball analytics:403); reddit_direct(player props model:403); pullpush(player props model:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 66 - 2026-12-30 00:54 PST

Jobs: 12 run (10 ok, 2 failed) - raw 218, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 46.6s
Sources: arxiv 3/3, github 2/3, gnews 2/3, pullpush 3/3
Failed jobs: gnews(site:papers.ssrn.com parlay:429); github(prediction market arbitrage:403)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 67 - 2026-12-30 01:30 PST

Jobs: 13 run (11 ok, 2 failed) - raw 193, new after dedupe 2, hard-rejected 0, top-decile kept 0 - 277.8s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(sports:403); pullpush(sports:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 68 - 2026-12-30 02:06 PST

Jobs: 15 run (9 ok, 6 failed) - raw 171, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 315.6s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:429); reddit_direct(pace:403); pullpush(pace:429); reddit_direct(injury minutes:403); pullpush(injury minutes:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 69 - 2026-12-30 02:37 PST

Jobs: 13 run (11 ok, 2 failed) - raw 222, new after dedupe 3, hard-rejected 1, top-decile kept 0 - 91.9s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(goalie:403); pullpush(goalie:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 70 - 2026-12-30 03:10 PST

Jobs: 13 run (9 ok, 4 failed) - raw 212, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 124.7s
Sources: arxiv 1/1, github 1/1, gnews 5/7, pullpush 2/3, reddit_direct 0/1
Failed jobs: gnews(site:youtube.com sports analytics sharp betting:503); reddit_direct(player props:403); pullpush(player props:0); gnews(site:github.com player props prediction:503)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 71 - 2026-12-30 03:40 PST

Jobs: 12 run (9 ok, 3 failed) - raw 107, new after dedupe 4, hard-rejected 0, top-decile kept 0 - 19.1s
Sources: gnews 9/12
Failed jobs: gnews(BetBash sports betting analytics:503); gnews(hockey goalie fatigue model:503); gnews(Polymarket sports market efficiency:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 72 - 2026-12-30 04:26 PST

Jobs: 12 run (11 ok, 1 failed) - raw 188, new after dedupe 3, hard-rejected 0, top-decile kept 0 - 14.1s
Sources: gnews 11/12
Failed jobs: gnews(sports betting exchange microstructure writeup:503)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 73 - 2026-12-30 04:57 PST

Jobs: 12 run (12 ok, 0 failed) - raw 264, new after dedupe 4, hard-rejected 1, top-decile kept 0 - 25.7s
Sources: arxiv 1/1, github 1/1, gnews 8/8, hn 1/1, pullpush 1/1

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 74 - 2026-12-30 05:47 PST

Jobs: 12 run (12 ok, 0 failed) - raw 230, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 101.1s
Sources: arxiv 3/3, github 3/3, gnews 2/2, hn 2/2, pullpush 2/2

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 75 - 2026-12-30 06:19 PST

Jobs: 14 run (10 ok, 4 failed) - raw 171, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 128.9s
Sources: arxiv 2/2, github 2/2, gnews 2/2, hn 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(player props:403); pullpush(player props:0); reddit_direct(backtest:403); pullpush(backtest:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 76 - 2026-12-30 06:51 PST

Jobs: 12 run (12 ok, 0 failed) - raw 258, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 71.7s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 3/3

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 77 - 2026-12-30 07:25 PST

Jobs: 14 run (9 ok, 5 failed) - raw 158, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 254.4s
Sources: arxiv 3/3, github 2/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: github(prediction market arbitrage:403); reddit_direct(arbitrage:403); pullpush(arbitrage:429); reddit_direct(sports:403); pullpush(sports:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 78 - 2026-12-30 07:57 PST

Jobs: 13 run (11 ok, 2 failed) - raw 200, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 68.1s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(arbitrage:403); pullpush(arbitrage:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 79 - 2026-12-30 08:28 PST

Jobs: 13 run (9 ok, 4 failed) - raw 162, new after dedupe 1, hard-rejected 0, top-decile kept 1 - 80.4s
Sources: arxiv 3/3, github 3/3, gnews 1/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: gnews(site:medium.com parlay correlation:429); reddit_direct(injury minutes:403); pullpush(injury minutes:429); gnews(site:youtube.com NBA player prop model:429)

1. **4.25** [NBA Player Props Today (Monday 1/23/23) | Expert Sports Betting Model NBA Bets & Predictions](https://news.google.com/rss/articles/CBMiVkFVX3lxTE9UOGxIYnlEYlppb3RfU0ZqZmJBcktGNXh3Q0ZCSU9SNGlNcXJ1eU1jZEsyZGg2SnM2YU16ZWw5NkxSTnNPRFNJakV4Vkc4OXI4N19seF9R?oc=5) - `gnews` - nov 0.00 / test 0.21 / rel 1.00
   - NBA Player Props Today (Monday 1/23/23) | Expert Sports Betting Model NBA Bets & Predictions YouTube
   - concepts: player props

## Cycle 80 - 2026-12-30 09:01 PST

Jobs: 15 run (8 ok, 7 failed) - raw 182, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 194.7s
Sources: arxiv 2/2, github 1/2, gnews 4/4, pullpush 1/4, reddit_direct 0/3
Failed jobs: github(player props prediction:403); reddit_direct(goalie:403); pullpush(goalie:0); reddit_direct(player props:403); pullpush(player props:0); reddit_direct(player props:403)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 81 - 2026-12-30 09:31 PST

Jobs: 12 run (9 ok, 3 failed) - raw 219, new after dedupe 2, hard-rejected 0, top-decile kept 0 - 6.3s
Sources: gnews 9/12
Failed jobs: gnews(site:github.com player props prediction:429); gnews(Unabated sports betting research:429); gnews(NBA prop model backtest:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 82 - 2026-12-30 10:01 PST

Jobs: 12 run (11 ok, 1 failed) - raw 188, new after dedupe 4, hard-rejected 3, top-decile kept 0 - 5.9s
Sources: gnews 11/12
Failed jobs: gnews(first quarter pace mismatch NBA:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 83 - 2026-12-30 10:32 PST

Jobs: 12 run (10 ok, 2 failed) - raw 173, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 6.6s
Sources: arxiv 1/1, gnews 9/11
Failed jobs: gnews(backup goalie fatigue NHL:429); gnews(beat writer injury report projection model:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 84 - 2026-12-30 11:03 PST

Jobs: 13 run (11 ok, 2 failed) - raw 230, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 91.2s
Sources: arxiv 2/2, github 3/3, gnews 2/2, hn 2/2, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(model:403); pullpush(model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 85 - 2026-12-30 11:34 PST

Jobs: 12 run (12 ok, 0 failed) - raw 227, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 26.1s
Sources: arxiv 2/2, github 2/2, gnews 3/3, hn 3/3, pullpush 2/2

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 86 - 2026-12-30 12:08 PST

Jobs: 14 run (9 ok, 5 failed) - raw 147, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 164.3s
Sources: arxiv 3/3, github 3/3, gnews 1/2, hn 1/1, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:0); gnews(site:papers.ssrn.com sports betting:429); reddit_direct(closing line:403); pullpush(closing line:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 87 - 2026-12-30 12:40 PST

Jobs: 15 run (9 ok, 6 failed) - raw 184, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 124.9s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(sports:403); pullpush(sports:0); reddit_direct(arbitrage:403); pullpush(arbitrage:429); reddit_direct(microstructure:403); pullpush(microstructure:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 88 - 2026-12-30 13:23 PST

Jobs: 14 run (10 ok, 4 failed) - raw 177, new after dedupe 22, hard-rejected 4, top-decile kept 0 - 361.9s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(arbitrage:403); pullpush(arbitrage:0); reddit_direct(player props model:403); pullpush(player props model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 89 - 2026-12-30 13:54 PST

Jobs: 13 run (11 ok, 2 failed) - raw 245, new after dedupe 3, hard-rejected 1, top-decile kept 0 - 71.4s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 90 - 2026-12-30 14:27 PST

Jobs: 14 run (10 ok, 4 failed) - raw 197, new after dedupe 4, hard-rejected 3, top-decile kept 0 - 168.5s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 1/3, reddit_direct 0/2
Failed jobs: reddit_direct(injury:403); pullpush(injury:0); reddit_direct(player props:403); pullpush(player props:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 91 - 2026-12-30 14:58 PST

Jobs: 14 run (10 ok, 4 failed) - raw 197, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 87.5s
Sources: gnews 10/10, pullpush 0/2, reddit_direct 0/2
Failed jobs: reddit_direct(umpire:403); pullpush(umpire:429); reddit_direct(player props:403); pullpush(player props:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 92 - 2026-12-30 15:28 PST

Jobs: 12 run (12 ok, 0 failed) - raw 266, new after dedupe 3, hard-rejected 0, top-decile kept 0 - 6.5s
Sources: gnews 12/12

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 93 - 2026-12-30 15:58 PST

Jobs: 12 run (12 ok, 0 failed) - raw 168, new after dedupe 3, hard-rejected 0, top-decile kept 0 - 6.0s
Sources: gnews 12/12

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 94 - 2026-12-30 16:28 PST

Jobs: 12 run (12 ok, 0 failed) - raw 257, new after dedupe 4, hard-rejected 0, top-decile kept 0 - 12.7s
Sources: arxiv 2/2, github 2/2, gnews 4/4, hn 2/2, pullpush 2/2

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 95 - 2026-12-30 17:02 PST

Jobs: 14 run (9 ok, 5 failed) - raw 182, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 193.5s
Sources: arxiv 2/3, github 2/2, gnews 3/3, hn 2/2, pullpush 0/2, reddit_direct 0/2
Failed jobs: reddit_direct(closing line:403); pullpush(closing line:0); arxiv(all:"player prop" OR all:"player props":0); reddit_direct(player props:403); pullpush(player props:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 96 - 2026-12-30 17:33 PST

Jobs: 13 run (10 ok, 3 failed) - raw 179, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 91.9s
Sources: arxiv 1/2, github 3/3, gnews 2/2, hn 2/2, pullpush 2/3, reddit_direct 0/1
Failed jobs: arxiv(all:basketball AND all:prediction:429); reddit_direct(closing line:403); pullpush(closing line:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 97 - 2026-12-30 18:04 PST

Jobs: 12 run (12 ok, 0 failed) - raw 258, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 71.3s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 3/3

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 98 - 2026-12-30 18:35 PST

Jobs: 12 run (12 ok, 0 failed) - raw 218, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 51.9s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 3/3

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 99 - 2026-12-30 19:06 PST

Jobs: 12 run (12 ok, 0 failed) - raw 225, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 43.7s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 3/3

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 100 - 2026-12-30 19:38 PST

Jobs: 13 run (10 ok, 3 failed) - raw 235, new after dedupe 4, hard-rejected 1, top-decile kept 0 - 93.7s
Sources: arxiv 3/3, github 2/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(player props model:403); pullpush(player props model:0); github(player props prediction:403)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 101 - 2026-12-30 20:09 PST

Jobs: 13 run (11 ok, 2 failed) - raw 272, new after dedupe 4, hard-rejected 0, top-decile kept 0 - 88.2s
Sources: arxiv 1/1, github 1/1, gnews 7/7, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(player props:403); pullpush(player props:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 102 - 2026-12-30 20:40 PST

Jobs: 12 run (11 ok, 1 failed) - raw 169, new after dedupe 18, hard-rejected 0, top-decile kept 0 - 6.0s
Sources: gnews 11/12
Failed jobs: gnews(NBA prop model backtest:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 103 - 2026-12-30 21:10 PST

Jobs: 12 run (11 ok, 1 failed) - raw 175, new after dedupe 0, hard-rejected 1, top-decile kept 0 - 5.9s
Sources: gnews 11/12
Failed jobs: gnews(weather travel rest NFL betting:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 104 - 2026-12-30 21:40 PST

Jobs: 12 run (11 ok, 1 failed) - raw 246, new after dedupe 2, hard-rejected 0, top-decile kept 0 - 25.0s
Sources: arxiv 1/1, github 1/1, gnews 7/8, hn 1/1, pullpush 1/1
Failed jobs: gnews(umpire tendency baseball betting:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 105 - 2026-12-30 22:11 PST

Jobs: 12 run (12 ok, 0 failed) - raw 230, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 56.9s
Sources: arxiv 3/3, github 3/3, gnews 2/2, hn 2/2, pullpush 2/2

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 106 - 2026-12-30 22:45 PST

Jobs: 13 run (11 ok, 2 failed) - raw 196, new after dedupe 2, hard-rejected 0, top-decile kept 1 - 218.0s
Sources: arxiv 2/2, github 2/2, gnews 2/2, hn 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(backtest:403); pullpush(backtest:0)

1. **4.41** [brgilly16/NHL-Prediction-Model](https://github.com/brgilly16/NHL-Prediction-Model) - `github` - nov 0.05 / test 1.00 / rel 0.22
   - An NHL prediction model built using Claude Code that uses the power scores from the NHL_Analytics project repo and many other features to predict game outcomes.

## Cycle 107 - 2026-12-30 23:18 PST

Jobs: 15 run (7 ok, 8 failed) - raw 143, new after dedupe 1, hard-rejected 0, top-decile kept 0 - 219.2s
Sources: arxiv 3/3, github 2/3, gnews 2/3, pullpush 0/3, reddit_direct 0/3
Failed jobs: reddit_direct(closing line:403); pullpush(closing line:429); gnews(site:papers.ssrn.com prediction market:429); github(kalshi api:403); reddit_direct(sharp:403); pullpush(sharp:429)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 108 - 2026-12-30 23:51 PST

Jobs: 13 run (11 ok, 2 failed) - raw 193, new after dedupe 2, hard-rejected 0, top-decile kept 0 - 166.9s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(sports:403); pullpush(sports:0)

_No item cleared the top-decile relevance/score floor this cycle._


## Cycle 109 - 2026-12-31 00:23 PST

Jobs: 13 run (11 ok, 2 failed) - raw 200, new after dedupe 0, hard-rejected 0, top-decile kept 0 - 83.9s
Sources: arxiv 3/3, github 3/3, gnews 3/3, pullpush 2/3, reddit_direct 0/1
Failed jobs: reddit_direct(pace:403); pullpush(pace:0)

_No item cleared the top-decile relevance/score floor this cycle._


