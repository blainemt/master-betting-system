
## 3. Beyond XGBoost & Plain Monte Carlo — 7 Advanced Model Families to Benchmark (Dec 27, 2026)
Devon's Alpha & Simulation Team must systematically benchmark these model families on Agent37 (200 GB RAM) & Runpod GPU (strictly `max_date <= 2026-12-26`, exact Kalshi fees, Maya FDR audit):
1. **Vine & Student-t Copulas** (tail-dependence joint pricing for positive-correlation parlays & RFQ haircut arb).
2. **Distributional / Quantile GBDTs (`CatBoost`, `LightGBM`, `NGBoost`) + Conformal Prediction** (calibrated 5th/10th/15th percentile floor bounds for 85–95%+ `*PROT` props).
3. **Hierarchical Bayesian / Kalman State-Space Models** (dynamic player/team/goalie/pitcher form with uncertainty shrinkage).
4. **Survival & Hazard Models (Cox / Weibull)** (Q4 blowout benching hazard, foul-trouble hazard, pitcher-pull / pitch-count decay, NHL goalie-pull timing).
5. **Lineup & Matchup Graph Neural Networks (GNNs)** (usage/assist/shot redistribution when a starter or key defender is OUT; Runpod GPU).
6. **Possession-Level Markov & Hawkes Point-Process Simulators** (play-by-play scoring runs, 1Q/1H scripts, live cash-out curves).
7. **Convex Kelly / CVaR Portfolio Optimizer (`cvxpy`)** (joint 5-ticket daily ladder diversification + $10 compounding rollover-ladder sizing).
