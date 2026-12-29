# Scribd batch 01 extraction: modeling, pricing and validation ideas

Task: **SCRIBD-B01** (research discovery). Source: `research/discovery/scribd_docs/corpus/freebuff_batches/batch_01.md` (140 chunks from 120 unique documents). Compared against `research/freebuff_runs/MASTER_FINDINGS.md` and `research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md`. Date: 2026-12-26.

Extracted **44 items**: KNOWN=17, NEW=3, PARTIAL=24.

Hygiene: read-only on all inputs; no protected SQLite DB/WAL/SHM, live process, :8787, production model, credentials, bets/APIs or git commit/push touched. No raw prediction dumps created.

## Labels
- **NEW**: not in MASTER_FINDINGS and not a tested/queued variant.
- **PARTIAL**: variant or extension of something tested/queued.
- **KNOWN**: already in MASTER_FINDINGS or textbook/standard.

## Ranked NEW items (impact on high-probability alt-leg hit rate / walk-forward testability)

| Rank | Item | Doc | Why | Impact | Testability |
|---|---|---|---|---|---|
| 1 | B01-27 | 665160273#9 | Highest expected impact on high-prob alt-leg hit rates: minutes/usage/role inputs are the noisiest leg features and this supplies an OOS reliability weight/screen. Highly testable on existing multi-season player panels. | high | high |
| 2 | B01-01 | 1098830831#8 | LKJ shrinkage of the cross-metric correlation matrix can stabilise sparse-player rate estimates and same-player cross-stat correlations; medium-high impact, medium testability (needs hierarchical fit on existing box-score panels). | medium-high | medium |
| 3 | B01-06 | 37574913#3 | Tail-dependence L/R/J curve diagnostic with simulation bands gives a direct, cheap pre-test of which copula fits same-player/teammate/opponent tails; medium impact on SGP joint calibration, high testability. | medium | high |
| 4 | B01-26 | 1050370107#1 | GNN team-match graph is the only new part (soft-voting stacking already in FBQ-220); low impact on prop alt-leg hit rates, medium testability. | low | medium |

## Proposed follow-up tests (max 3)

### FOLLOWUP-1 — Reliability-screen and shrinkage gate for high-probability alt legs (from B01-27)
- **Hypothesis:** Screening/shrinking player features by split-half reliability and within-season bootstrap stability, with a >=900-minute (or >=10-game) two-period eligibility floor, improves high-probability alt-leg calibration and joint survival versus the current feature set.
- **Data:** Existing player-season/box-score panels behind fs_* datasets and NCAAB/NBA/NHL/NFL walk-forward leg panels; Dec-2026 F3 quote_time_log + results.jsonl with ET slate_date joins (>=15 ET dates, >=23,000 legs); Real-vig consensus_main book probabilities and real Kalshi asks only; never translated_main_fair rows; maker diagnostic only via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
- **Design:** Strict chronological season walk-forward (F1 2023-24->2024-25; F2 2023-24..2024-25->2025-26; F3 Dec-2026 holdout). Compute per-player/stat split-half correlation and within-season bootstrap variance from prior seasons; drop or shrink features below reliability threshold and test an eligibility floor. Compare baseline market-anchored model vs reliability-weighted model on identical pre-registered cells.
- **Exact OOS metric / gate:** Primary: date- and game-clustered delta-Brier (reliability model minus baseline) on high-probability alt legs (chosen-side p in [0.80, 0.99]); secondary delta-log-loss and calibration slope in 80-90% and 90%+ bands. Promotion gate: delta-Brier < 0 with 95% game- and date-clustered bootstrap CI upper bound < 0, BH q<=0.05 and Holm p<=0.05 across pre-registered variants. F3 executable check: post-fee ROI on real Kalshi asks (fee = ceil(0.07*p*(1-p))) with same coverage gate; no synthetic-ask ROI claims.

### FOLLOWUP-2 — LKJ hierarchical multi-metric player ability and correlation shrinkage (from B01-01)
- **Hypothesis:** A hierarchical player-metric model with LKJ(eta=3) prior on the cross-metric correlation matrix, HalfNormal scales and soft minutes weights (w=m/(m+450)) improves sparse-player high-prob alt-leg probabilities and same-player cross-stat SGP joint probabilities versus current independent/hierarchical-EB baselines.
- **Data:** Multi-season NBA/NHL/NFL player box-score and play-by-play derived panels (existing fs_* / odds_hist read-only inputs); Same-player cross-stat pair legs from corr_legs.parquet / existing pair folds; F3 real-vig consensus_main + real Kalshi asks (>=15 ET dates, >=23,000 legs); ET slate_date joins; Nov 28-29 excluded; no translated_main_fair rows
- **Design:** Fit hierarchical count/rate model with and without LKJ prior and soft minutes weights on training seasons; compare on held-out season and F3. Evaluate marginal alt rungs for sparse players (<=5 games or <300 prior minutes) and K=2..5 same-player OO/UU bundles using current independent/Gaussian/Student-t baselines.
- **Exact OOS metric / gate:** Primary: date- and game-clustered delta-log-loss per leg (marginal high-prob alt rungs) and delta bundle log-score at K=2..5 same-player OO/UU pairs (model minus baseline). Secondary delta-Brier and tail calibration error in 85-95% band. Gate: 95% clustered CI upper bound < 0 on F1, F2 and F3 coverage-passing sample, BH q<=0.05, Holm p<=0.05, and F3 real-ask post-fee ROI reported as secondary only.

### FOLLOWUP-3 — Tail-dependence curve (L/R/J) and AIC/concordance copula selection for same-player SGP pairs (from B01-06)
- **Hypothesis:** Selecting the copula family per pair type (same-player, teammate, opponent) using empirical lower/upper/chi-bar/J tail curves with simulation bands plus AIC/concordance, instead of a fixed default copula, improves OOS joint-tail calibration on high-probability alt SGP pairs.
- **Data:** Matched pair-level outcome data behind corr_legs.parquet / existing pair folds (real-vig consensus_main probabilities); F3 quote_time_log + results.jsonl ET slate_date joins (>=15 ET dates, >=23,000 legs) for executable secondary check; Real Kalshi asks only for ROI; maker-priced diagnostic requires maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
- **Design:** On each training fold compute empirical L/R/J tail curves and compare Gaussian, Student-t (nu grid), Clayton, Gumbel, Frank, Joe and rotated variants by AIC and concordance; pick one family per pair-type/rung, refit on training fold, and evaluate on the next season/F3 against the current default (independence/Gaussian/Student-t/Clayton as pre-registered baselines).
- **Exact OOS metric / gate:** Primary: date- and game-clustered delta-log-loss and delta-Brier on same-player/teammate/opponent OO and UU high-probability pairs vs current default, with tail-rung miss-rate calibration in 85-95% band. Gate: 95% clustered CI upper bound < 0 and BH q<=0.05 / Holm p<=0.05 across pre-registered pair types and copulas; F3 real-ask post-fee ROI secondary with >=15 ET dates / >=23k legs coverage gate.

## Extracted items

### B01-01 — Hierarchical_Bayesian_Modeling_of_Cross-League_Per.pdf [1098830831#8]
- **URL:** https://www.scribd.com/document/1098830831/Hierarchical-Bayesian-Modeling-of-Cross-League-Per-pdf
- **Category:** correlation | **Label:** **NEW** | source chunk 1
- **Description:** Hierarchical Bayesian model of player role metrics uses an LKJ prior on the correlation matrix of metric rates, Cholesky parameterisation and HalfNormal marginal scales to borrow strength across sparse players without over-learning transient tactical patterns.
- **Formula (plain notation):** Sigma = L L^T (Cholesky); corr(Sigma) ~ LKJ(eta=3); marginal scales ~ HalfNormal(0.3); posterior via NUTS/HMC.
- **Maps to:** prop distribution, SGP/correlation, alt-leg probability
- **Known reference / delta:** MASTER has hierarchical EB player models (FBQ-071, FBQ-257, FBQ-342) but no LKJ/Cholesky joint metric prior.
- **Impact / testability:** medium-high / medium
- **Notes:** Doc reports ATT/MID metrics correlate 0.81 (KP-SCA) vs DEF 0.10-0.31; eta=3 shrinks extreme correlations.

### B01-02 — Hierarchical_Bayesian_Modeling_of_Cross-League_Per.pdf [1098830831#8]
- **URL:** https://www.scribd.com/document/1098830831/Hierarchical-Bayesian-Modeling-of-Cross-League-Per-pdf
- **Category:** feature | **Label:** **PARTIAL** | source chunk 1
- **Description:** Soft minutes-played weighting downweights players with small source-season exposure instead of a hard cutoff.
- **Formula (plain notation):** w_i = m_i / (m_i + 450); sensitivity checked over 270-900 minutes.
- **Maps to:** prop distribution, feature weighting, alt-leg probability
- **Known reference / delta:** Minutes features and exposure-offset NB (queued GH-015) already exist; soft-threshold form is a variant.
- **Impact / testability:** medium / high
- **Notes:** 450 min ~ five full 90s.

### B01-03 — First-Principles Market Microstructure & Nasdaq-100 Strategy Design.pdf [1107232563#1]
- **URL:** https://www.scribd.com/document/1107232563/First-Principles-Market-Microstructure-Nasdaq-100-Strategy-Design-pdf
- **Category:** sizing | **Label:** **PARTIAL** | source chunk 2
- **Description:** Volatility-regime risk throttling and execution-friction gates: cut per-trade risk when short-term volatility exceeds a multiple of the baseline, and reject entries when spread is large relative to stop distance or volume is thin.
- **Formula (plain notation):** If sigma_5d > 1.25*sigma_60d then risk = r * sigma_60d/sigma_5d, else r; entry only if bid-ask < 0.10*stop_distance and RVOL >= 1.3 (or range >= 1.2x 14-day median).
- **Maps to:** sizing, execution filter
- **Known reference / delta:** Drawdown governors and regime sizing (FBQ-012, FBQ-352, SLQ-002, SLQ-032); spread gates (FBQ-285, FBQ-607).
- **Impact / testability:** medium / medium
- **Notes:** Equity-index context; transferable as a stake throttle scalar.

### B01-04 — First-Principles Market Microstructure & Nasdaq-100 Strategy Design.pdf [1107232563#1]
- **URL:** https://www.scribd.com/document/1107232563/First-Principles-Market-Microstructure-Nasdaq-100-Strategy-Design-pdf
- **Category:** validation | **Label:** **KNOWN** | source chunk 2
- **Description:** Validation protocol: hold out the most recent 30% untouched, run rolling walk-forward, require a stable parameter plateau across +/-20-50% neighbourhoods, and stress OOS returns by 1000+ random reshuffles to estimate tail drawdown.
- **Formula (plain notation):** E = W*AvgR_win - (1-W)*AvgR_loss; take 95th percentile max drawdown over 1000+ reshuffled OOS return sequences.
- **Maps to:** grading, validation, sizing
- **Known reference / delta:** Walk-forward, parameter sweeps and bootstrap/reshuffle drawdown already standard (FBQ-012, SLQ-022, FBQ-038).
- **Impact / testability:** low / high

### B01-05 — Joint Tail Risk in Equity Markets Analysis [868762658#10]
- **URL:** https://www.scribd.com/document/868762658/Modeling-Asymmetric-Tail-Risk-with-a-Copula-GARCH-model
- **Category:** correlation | **Label:** **PARTIAL** | source chunk 3
- **Description:** Copula model selection for joint tails by AIC plus visual/concordance checks: Gaussian has zero tail dependence, Student-t has symmetric tail dependence controlled by degrees of freedom, Clayton has lower-tail dependence, Gumbel/Joe upper-tail, Frank symmetric and shallow.
- **Formula (plain notation):** Gaussian lambda_L=lambda_U=0; Student-t lambda_L=lambda_U>0 falling with nu; Clayton lambda_L>0, lambda_U=0; Gumbel/Joe lambda_U>0; Frank lambda_L=lambda_U=0.
- **Maps to:** SGP/correlation, alt-leg probability
- **Known reference / delta:** Copula models already tested (FBQ-287, FBQ-664); KDE-contour + concordance selection diagnostic is the new part.
- **Impact / testability:** medium / high
- **Notes:** In equity example Student-t ranked first by AIC; Clayton suggested as downside stress-test.

### B01-06 — Copulas: Examples and Alternatives [37574913#3]
- **URL:** https://www.scribd.com/document/37574913/Copulas-and-Their-Alternatives
- **Category:** validation | **Label:** **NEW** | source chunk 4
- **Description:** Compare empirical and fitted copulas using lower-tail, upper-tail, chi-bar and J descriptive functions, with simulation-based confidence bands around the fitted functions.
- **Formula (plain notation):** Compute empirical tail-dependence curves from (u,v) pairs; simulate 500 pairs from each fitted copula; compare curves and form simulation envelopes (doc names L/R tail functions and J function; closed forms not shown in chunk).
- **Maps to:** SGP/correlation, validation
- **Known reference / delta:** No L/R/J tail-curve simulation diagnostic found in MASTER; copula parameter tests exist (FBQ-287/664).
- **Impact / testability:** medium / high
- **Notes:** Doc example: HRT copula loglik 84 vs Gumbel 77 vs Frank 50 on windstorm losses.

### B01-07 — Bayesian Model Averaging Explained [371664882#38]
- **URL:** https://www.scribd.com/document/371664882/statsci-1
- **Category:** calibration | **Label:** **PARTIAL** | source chunk 5
- **Description:** Bayesian model averaging prior calibration: RIC-like priors when n < p^2, BIC-like otherwise; empirical-Bayes hyperparameters avoid prior-data conflict; AIC-calibrated priors underperform BIC/RIC in cited simulations.
- **Formula (plain notation):** Model-averaged estimate = sum_m P(M_m|Y) * estimate_m; P(M_m|Y) proportional to marginal likelihood with BIC/RIC-calibrated priors.
- **Maps to:** model selection, calibration
- **Known reference / delta:** Model stacking/ensemble (FBQ-220) and meta-labeling exist; formal BMA not found in MASTER.
- **Impact / testability:** low / medium

### B01-08 — Introduction to Copulas in Finance [711921206#11]
- **URL:** https://www.scribd.com/document/711921206/Introduction-to-Copula-in-Finance-with-Python-and-R-1705992786
- **Category:** validation | **Label:** **KNOWN** | source chunk 6
- **Description:** Copula estimation by joint MLE or two-stage inference-for-margins (IFM), with AIC/BIC/LR and copula simulation for validation.
- **Formula (plain notation):** loglik = sum_i [log c(F1(x1i),...,Fd(xdi);theta) + sum_j log f_j(xji;alpha_j)]; IFM estimates alpha_j first, then theta from pseudo-observations.
- **Maps to:** SGP/correlation, validation
- **Known reference / delta:** Copulas fit and compared across studies (FBQ-287, FBQ-435, FBQ-664).
- **Impact / testability:** low / high

### B01-09 — (Pravin K. Trivedi, David M. Zimmer) Copula Modeling For Practioners [312554625#23]
- **URL:** https://www.scribd.com/document/312554625/Pravin-K-Trivedi-David-M-Zimmer-Copula-Modeling-for-Practioners-BookSee-org
- **Category:** validation | **Label:** **PARTIAL** | source chunk 7
- **Description:** Transform raw outcomes to uniform margins by probability integral transform, then compare empirical copula scatter/level curves against parametric copulas calibrated to a common Kendall tau.
- **Formula (plain notation):** u_j = F_j(x_j); y_j = Phi^{-1}(u_j); set theta so Kendall rho_tau(y1,y2)=0.7 across Gaussian, t, Clayton, Gumbel, Frank, FGM.
- **Maps to:** SGP/correlation, validation
- **Known reference / delta:** Standard copula diagnostics; rank-correlation fits used in copula studies.
- **Impact / testability:** low / high

### B01-10 — Bookmaker Profitability Through Odds [927587026#3]
- **URL:** https://www.scribd.com/document/927587026/Notes-250528-111358
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk 10
- **Description:** Bookmaker overround summary: implied probabilities sum above 1, margins rise with number of outcomes and with time to event, and fall toward event as certainty increases; low-margin bookmaker benchmark ~1.5%.
- **Formula (plain notation):** overround = sum_i (1/odds_i) - 1; implied prob = 1/decimal_odds; illustrative 8% overround on 3-way market.
- **Maps to:** pricing, entry timing, calibration
- **Known reference / delta:** Time-to-tip calibration and vig map exist (FBQ-137, DISC-001, FBQ-144).
- **Impact / testability:** medium / high
- **Notes:** Supports earlier entry when vig is higher; check against our fee/vig decomposition.

### B01-11 — Copula Techniques in Dependency Modelling [82865554#6]
- **URL:** https://www.scribd.com/document/82865554/Modelling-Copulas-Good-Example
- **Category:** correlation | **Label:** **KNOWN** | source chunk 11
- **Description:** t-copula with degrees of freedom nu controls tail dependence: nu=100 approximates Gaussian, nu=3 raises tail dependence, nu=1 gives Cauchy; Frank copula is symmetric with weak tail dependence.
- **Formula (plain notation):** T_{rho,nu}(u,v) = t_{rho,nu}(t_nu^{-1}(u), t_nu^{-1}(v)).
- **Maps to:** SGP/correlation
- **Known reference / delta:** Student-t copula tested (FBQ-193, FBQ-287, FBQ-664).
- **Impact / testability:** low / high

### B01-12 — ML_Day_09.pdf [1101907389#2]
- **URL:** https://www.scribd.com/document/1101907389/ML-Day-09-pdf
- **Category:** ml_model | **Label:** **KNOWN** | source chunk 12
- **Description:** Random-forest out-of-bag sample fraction and Extra-Trees random split thresholds as variance-reduction controls.
- **Formula (plain notation):** P(not selected in n draws) = (1 - 1/n)^n -> e^{-1} ~ 0.368; Extra Trees picks random thresholds before choosing the best.
- **Maps to:** ML model
- **Known reference / delta:** GBDT/forest models already in FBQ-006/205/220/340 etc.
- **Impact / testability:** low / high

### B01-13 — Ensemble Learning Model Techniques [839907722#12]
- **URL:** https://www.scribd.com/document/839907722/UNIT-5-ML-notes
- **Category:** probability | **Label:** **KNOWN** | source chunk 13
- **Description:** Bayesian-network joint distribution factorisation into conditional probability tables; example computes a 5-variable joint probability.
- **Formula (plain notation):** P(X1,...,Xn) = prod_i P(Xi | parents(Xi)); example 0.75*0.91*0.001*0.998*0.999 = 0.00068045.
- **Maps to:** joint probability
- **Known reference / delta:** Joint probability modeled via copulas/containment (FBQ-435, FBQ-622, FBQ-625).
- **Impact / testability:** low / low
- **Notes:** No sports-specific network in chunk.

### B01-14 — ML_Day_09.pdf [1101907389#6]
- **URL:** https://www.scribd.com/document/1101907389/ML-Day-09-pdf
- **Category:** ml_model | **Label:** **KNOWN** | source chunk 17
- **Description:** XGBoost leaf weights and split gain with L2 regularisation; LightGBM histogram splits, leaf-wise growth, GOSS and EFB.
- **Formula (plain notation):** w* = -G/(H+lambda); gain = 0.5*[G_L^2/(H_L+lambda) + G_R^2/(H_R+lambda) - G^2/(H+lambda)] - gamma.
- **Maps to:** ML model
- **Known reference / delta:** GBDT custom objectives and model families (FBQ-030, FBQ-205, FBQ-220, FBQ-340).
- **Impact / testability:** low / high

### B01-15 — Sharp Sports Betting PDF [1029114641#8]
- **URL:** https://www.scribd.com/document/1029114641/Sharp-Sports-Betting-PDF
- **Category:** ladder_construction | **Label:** **KNOWN** | source chunk 23
- **Description:** Parlay payout schedule and push rule: off-the-board two-, three- and four-team payouts degrade with leg count; a push removes that leg; correlated parlays are restricted by books.
- **Formula (plain notation):** Approx payouts: 2-team ~ $2.60 per $1; 3-team ~ 6:1; 4-team ~ 10:1 vs ~12:1 fair; push -> (K-1)-leg payout.
- **Maps to:** ladder construction, pricing
- **Known reference / delta:** Parlay payout/leg-count markup and construction studied (FBQ-009, FBQ-062, FBQ-303, DISC-002/003).
- **Impact / testability:** low / high

### B01-16 — Model Calibration [1048086555#2]
- **URL:** https://www.scribd.com/document/1048086555/Model-calibration
- **Category:** calibration | **Label:** **KNOWN** | source chunk 24
- **Description:** Calibration vs discrimination trade-off; ECE and Brier decomposition; information-theoretic calibration objectives such as binned KL divergence between predicted and empirical distributions.
- **Formula (plain notation):** ECE = sum_b (n_b/N)*|acc_b - conf_b|; calibration objective = sum_b n_b/N * KL(p_bin || p_observed_bin).
- **Maps to:** calibration, grading
- **Known reference / delta:** Calibration sweeps and tail calibration (FBQ-029, FBQ-152, FBQ-657, FBQ-664).
- **Impact / testability:** low / high

### B01-17 — Profitable Football Betting Strategies [58307386#22]
- **URL:** https://www.scribd.com/doc/58307386/Creating-a-Profitable-Betting-Strategy-for-Football-by-Using-Statistical-Modelling
- **Category:** sizing | **Label:** **KNOWN** | source chunk 27
- **Description:** Kelly criterion derivation for an even-money biased bet: optimal bankroll fraction equals the edge; log-wealth maximisation.
- **Formula (plain notation):** f* = p - q = 2p - 1 (even money); maximize E[log(B(1+f))] over f.
- **Maps to:** sizing
- **Known reference / delta:** Kelly sizing and edge-uncertainty Kelly (SLQ-002, GH-006, FBQ-199, FBQ-655).
- **Impact / testability:** low / high

### B01-18 — A Bayesian Approach for Determining Player Abilities in Football.pdf [1098835149#6]
- **URL:** https://www.scribd.com/document/1098835149/A-Bayesian-Approach-for-Determining-Player-Abilities-in-Football-pdf
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk 28
- **Description:** Player event counts modeled as Poisson with exposure fraction equal to minutes played / 90; interacting event types share player ability random effects; home effect and Kronecker-delta structure.
- **Formula (plain notation):** X_{e,i,k} ~ Poisson(pi_{i,k} * lambda_{e,i,k}); pi_{i,k} = minutes/90 in [0,1]; log lambda = event intercept + player random effect + home effect + grouping terms.
- **Maps to:** prop distribution, alt-leg probability
- **Known reference / delta:** Exposure-offset NB is queued in GH-015; market-implied mean offsets and minutes features exist (FBQ-054, FBQ-093, FBQ-257).
- **Impact / testability:** high / high
- **Notes:** Separating exposure-clock (minutes) from rate lets us convolve minutes uncertainty into alt rungs instead of plugging point minutes.

### B01-19 — Bayesian xG Model for Player Impact [688790708#5]
- **URL:** https://www.scribd.com/document/688790708/Bayes-xG-Player-and-Position-Correction-on-Expected-Goals-xG-using-Bayesian-Hierarchical-Approach
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk 31
- **Description:** Bayesian hierarchical logistic xG (shot-goal probability) with player and position random-effect corrections on the baseline logistic model.
- **Formula (plain notation):** logit(p_i) = beta0 + sum_j beta_j X_ji; hierarchical priors on player/position adjustments.
- **Maps to:** prop distribution, feature
- **Known reference / delta:** Residual-over-market-logit and shot-profile models exist (FBQ-001, FBQ-040, FBQ-206, FBQ-540); soccer xG out of direct scope.
- **Impact / testability:** low / medium
- **Notes:** Transferable to NHL shot-goal / NBA shot-quality conversion only.

### B01-20 — Valuing American Options by Simulation [1020944023#9]
- **URL:** https://www.scribd.com/document/1020944023/Valuing-American-Options-by-Simulation
- **Category:** live_cashout | **Label:** **PARTIAL** | source chunk 49
- **Description:** Least-squares Monte Carlo (Longstaff-Schwartz) optimal stopping for American-style payoffs: backward induction regressing continuation value on basis functions of state using only in-the-money paths.
- **Formula (plain notation):** V_k(x) = max(g_k(x), E[e^{-r*dt} V_{k+1}(X_{k+1}) | X_k=x]); fit continuation expectation by least squares on in-the-money simulated paths; repeat t_K -> t_1.
- **Maps to:** live cash-out
- **Known reference / delta:** Cash-out DP / fitted-Q Ridge at t=12/24/36 exists (FBQ-028); LSM pathwise regression is a simulation variant.
- **Impact / testability:** low / medium
- **Notes:** Scales to multi-leg state without a grid; needs simulated state paths and (for edge) live quote panel.

### B01-21 — American Options Pricing Techniques [953918617#6]
- **URL:** https://www.scribd.com/document/953918617/Pricing-American-Options-an-Important-Fu
- **Category:** live_cashout | **Label:** **KNOWN** | source chunk 43
- **Description:** American option early exercise via binomial lattice compares intrinsic value to continuation value at each node; least-squares Monte Carlo is the high-dimensional alternative to lattice/PDE.
- **Formula (plain notation):** At each step exercise if intrinsic >= continuation value; V = sup over stopping times of discounted payoff.
- **Maps to:** live cash-out
- **Known reference / delta:** Optimal-stopping cash-out DP (FBQ-028, FBQ-007).
- **Impact / testability:** low / medium

### B01-22 — Closed Form American Option Valuation [963963906#1]
- **URL:** https://www.scribd.com/document/963963906/Bjerksund-Stensland-Closed-form-valuation-of-american-option
- **Category:** live_cashout | **Label:** **PARTIAL** | source chunk 91
- **Description:** Snell-envelope definition of American option value and closed-form approximation with a flat early-exercise boundary.
- **Formula (plain notation):** C(S,K,T) = sup_{tau in [0,T]} E[e^{-r*tau} (S_tau - K)^+].
- **Maps to:** live cash-out
- **Known reference / delta:** Cash-out DP (FBQ-028).
- **Impact / testability:** low / medium

### B01-23 — Experimental Review of Betting Strategies [713883630#20]
- **URL:** https://www.scribd.com/document/713883630/Sports-betting-strategies-IMAJMM-Review
- **Category:** model_objective | **Label:** **PARTIAL** | source chunk 36
- **Description:** Evaluate betting models in KL-disadvantage relative to the bookmaker, using closing Pinnacle odds and parallel markets (10 simultaneous games); a model that only matches the market has no edge.
- **Formula (plain notation):** KL(p_outcome || p_bookmaker); compare model log-loss/accuracy against bookmaker; sequential bankroll simulation over parallel rounds.
- **Maps to:** alt-leg probability, model training
- **Known reference / delta:** Alpha doc lists market-decorrelation objective and FBQ-666 is queued; KL leg ranking XRES-008 exists.
- **Impact / testability:** high / high
- **Notes:** Already flagged in alpha doc; not new.

### B01-24 — 1A3A8EFD72A14288A6C6448A02ECFA24.pdf [1092287869#6]
- **URL:** https://www.scribd.com/document/1092287869/1A3A8EFD72A14288A6C6448A02ECFA24-pdf
- **Category:** feature | **Label:** **PARTIAL** | source chunk 38
- **Description:** Composite team performance index built as a weighted sum of per-match metrics where weights come from Random-Forest feature importance and conceded metrics carry negative signs.
- **Formula (plain notation):** HTPI/ATPI = sum_m w_m * metric_m; w_m from RF importance; w_m < 0 for conceded goals metrics.
- **Maps to:** alt-leg probability, feature
- **Known reference / delta:** Team/opponent efficiency and matchup features widely studied (FBQ-166, FBQ-410, FBQ-601).
- **Impact / testability:** low / high

### B01-25 — College Football Betting Market Inefficiency [402614380#19]
- **URL:** https://www.scribd.com/document/402614380/Betting-Markets-123009
- **Category:** feature | **Label:** **PARTIAL** | source chunk 71
- **Description:** Betting lines show short-term memory of beating the spread, but that memory does not predict future ATS profitability.
- **Formula (plain notation):** line_next = line_base + 0.08..0.11 * (actual_margin - spread); next-week ATS result independent of prior beat.
- **Maps to:** market-movement feature
- **Known reference / delta:** Market overreaction/CLV studies (FBQ-087, FBQ-380, XRES-016, FBQ-684).
- **Impact / testability:** low / high

### B01-26 — Ai Club DC Hackathon-2 [1050370107#1]
- **URL:** https://www.scribd.com/document/1050370107/Ai-Club-Dc-Hackathon-2
- **Category:** ml_model | **Label:** **PARTIAL** | source chunk 101
- **Description:** Two-level stacking: gradient-optimised soft-voting weights minimising cross-entropy, then a context-conditioned level-2 XGBoost/NN meta-learner; graph neural network over team-match edges for relational chemistry; sequential walk-forward updates.
- **Formula (plain notation):** p_ens = sum_i omega_i p_i, omega* = argmin CE(y, sum_i omega_i p_i); level-2 g(p_1..p_m, context); GNN node embeddings from match graph.
- **Maps to:** model stacking
- **Known reference / delta:** Convex OOF stacking weights exist (FBQ-220); GNN match-graph part not in MASTER.
- **Impact / testability:** low / medium
- **Notes:** Only GNN relational graph is new; soft-voting weights already covered by FBQ-220.

### B01-27 — Sports Eval Ebem [665160273#9]
- **URL:** https://www.scribd.com/document/665160273/Sports-Eval-Ebem
- **Category:** validation | **Label:** **NEW** | source chunk 55
- **Description:** Indicator reliability evaluation: split-half correlation between disjoint data halves and within-season bootstrap variance distinguishing context/skill change; minimum 900 minutes in consecutive seasons; minutes-played is least reliable; omitting rare variable events (shots) raises reliability.
- **Formula (plain notation):** r_split = corr(I_halfA, I_halfB); stability = Var_bootstrap(I within season); eligibility >= 900 min (~10 games) in both periods; context caveats: injury-return games cluster, schedule strength uneven, aging effects.
- **Maps to:** feature selection/shrinkage, prop distribution, grading
- **Known reference / delta:** No split-half/within-season bootstrap reliability screen found in MASTER (grep split-half=0, within-season bootstrap=0); player reliability alt study is ticket-history based, not feature reliability.
- **Impact / testability:** high / high
- **Notes:** Reliability weight/screen for usage/minutes/role features feeding high-prob alt legs; downweight unreliable features or shrink recent-form spikes.

### B01-28 — Tactical Adjustments in Soccer Analysis [893062534#5]
- **URL:** https://www.scribd.com/document/893062534/e-1875399-x-347646
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk 57
- **Description:** Negative-binomial rate model for shots in a game segment with log(time-spent) offset, score-differential dummies (d=+/-1..+/-9), red-card and win-probability differentials and home factor; BIC stepwise selection; project performance back to tied baseline d=0.
- **Formula (plain notation):** log mu_i = log(TimeSpent_i) + sum_{d=+/-1..+/-9} gamma_d * 1[score_diff=d] + beta1*RedCardDiff + beta2*WinProbDiff + beta3*Home; Y_i ~ NegBin(mu_i, omega); stepwise selection by BIC.
- **Maps to:** prop distribution, alt-leg probability, game-script conditioning
- **Known reference / delta:** Blowout/garbage-time regime features exist (FBQ-088, FBQ-108, FBQ-169, FBQ-270, FBQ-362, FBQ-472) but not this rate-offset tied-baseline projection.
- **Impact / testability:** medium-high / high
- **Notes:** Directly addresses under-alt tails in blowouts.

### B01-29 — Sports Eval Ebem [665160273#4]
- **URL:** https://www.scribd.com/document/665160273/Sports-Eval-Ebem
- **Category:** feature | **Label:** **PARTIAL** | source chunk 54
- **Description:** Game-state value / expected-points-added style feature: value of an action is the change in state value between consecutive states, where state value is scoring probability or win probability.
- **Formula (plain notation):** C(s_i, a_i) = V(s_{i+1}) - V(s_i); V(s) = P(score next | s) or in-game win probability.
- **Maps to:** live cash-out, feature
- **Known reference / delta:** EPA-style features and live state value appear in FBQ-028, FBQ-548, FBQ-586/590; EPA keyword in MASTER.
- **Impact / testability:** low / medium

### B01-30 — Microstructure of Financial Markets Analysis [339004309#5]
- **URL:** https://www.scribd.com/document/339004309/8763-dejongrindislidesChapter2345-pdf
- **Category:** pricing_rule | **Label:** **KNOWN** | source chunk 58
- **Description:** Glosten-Milgrom adverse-selection quoting: ask equals expected value conditional on a buy, bid conditional on a sell; quote updates via Bayes rule on order direction.
- **Formula (plain notation):** ask = E[v|buy], bid = E[v|sell]; P(v=v_H|buy) = P(buy|v_H)P(v_H)/P(buy).
- **Maps to:** maker adverse selection, pricing
- **Known reference / delta:** Maker fill adverse-selection simulator and toxicity studies (FBQ-400, FBQ-252, FBQ-342, XRES-010, XRES-037).
- **Impact / testability:** low / high

### B01-31 — Microstructure of Financial Markets Analysis [339004309#0]
- **URL:** https://www.scribd.com/document/339004309/8763-dejongrindislidesChapter2345-pdf
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk 76
- **Description:** Cross-sectional bid-ask spread regression and Ho-Stoll inventory quote skew: spread rises with volatility/volume terms and price level term 1/p; inventory shifts both quotes; spread grows with volatility and order size.
- **Formula (plain notation):** s = beta0 + beta1*ln(M) + beta2*(1/p) + beta3*sigma + beta4*ln(V); ask = p* - beta*I + (A + lambda*q), bid = p* - beta*I - (A + lambda*q), lambda = (1/2)*sigma^2*Z*T.
- **Maps to:** maker/RFQ spread model, sizing
- **Known reference / delta:** RFQ markup by price band/leg count and maker execution studies (FBQ-455, FBQ-682, XRES-021, XRES-038).
- **Impact / testability:** medium / medium
- **Notes:** Useful feature family for expected RFQ haircut; Ho-Stoll is classic microstructure.

### B01-32 — 04 - Betting Odds and Theory EN [671622909#17]
- **URL:** https://www.scribd.com/document/671622909/04-betting-odds-and-theory-EN
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk 69
- **Description:** Bookmaker optimal pricing with informed and uninformed bettors: liability conditional on winning and risk-neutral optimum set quoted probabilities proportional to public beliefs under the overround constraint.
- **Formula (plain notation):** V(pi) = 1 - sum_i p_i^2*(1-z)/pi_i; first-order optimum pi_i = p_i / beta* with sum_i pi_i <= beta*; z relates to informed share and signal quality.
- **Maps to:** pricing, market interpretation
- **Known reference / delta:** Vig/adverse-selection and sharp-vs-retail studies (FBQ-068, FBQ-144, FBQ-221).
- **Impact / testability:** low / low

### B01-33 — Market Microstructure Tutorial Overview [72222520#4]
- **URL:** https://www.scribd.com/document/72222520/Micro-Structure-Tutorial
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk 83
- **Description:** Kyle (1985) one-period model: informed trader submits linear order in value, market maker sets linear price in total order; informed profit quadratic in order size.
- **Formula (plain notation):** v ~ N(p0, Sigma0); u ~ N(0, sigma_u^2); x = beta*(v - p0); y = x + u; p = lambda*y + mu; profit = (v - p)*x.
- **Maps to:** maker adverse selection, pricing
- **Known reference / delta:** Adverse-selection/microstructure theory under maker studies (FBQ-400, XRES-010).
- **Impact / testability:** low / low

### B01-34 — Introduction to Copulas and Their Functions [62075409#1]
- **URL:** https://www.scribd.com/doc/62075409/Copulas
- **Category:** correlation | **Label:** **KNOWN** | source chunk 62
- **Description:** Bivariate digital (cash-or-nothing) price under a copula equals the joint CDF at the two strikes; Student-t copula uses inverse t-marginals.
- **Formula (plain notation):** P(X<=K1, Y<=K2) = C(F1(K1), F2(K2)); T_{rho,nu}(u,v) = t_{rho,nu}(t_nu^{-1}(u), t_nu^{-1}(v)).
- **Maps to:** SGP/correlation, joint probability
- **Known reference / delta:** Copula joint probability and containment SGP studied (FBQ-435, FBQ-622, FBQ-625, FBQ-664).
- **Impact / testability:** medium / high

### B01-35 — Betting_Decoded_Guide.pdf [1092820728#16]
- **URL:** https://www.scribd.com/document/1092820728/Betting-Decoded-Guide-pdf
- **Category:** pricing_rule | **Label:** **KNOWN** | source chunk 73
- **Description:** Same-game multiple (Bet Builder) is priced as a correlated combined price with extra hidden margin; cash out and partial cash out settle below fair value because margin is embedded; edit-bet reprices.
- **Formula (plain notation):** Combined payout = bookmaker correlated price (not product of legs); cashout offer < fair continuation value by embedded margin.
- **Maps to:** SGP pricing, live cash-out
- **Known reference / delta:** SGP/RFQ pricing, containment and cash-out studies (FBQ-621, FBQ-623, FBQ-650, SLQ-073).
- **Impact / testability:** medium / high

### B01-36 — Betting_Decoded_Guide.pdf [1092820728#13]
- **URL:** https://www.scribd.com/document/1092820728/Betting-Decoded-Guide-pdf
- **Category:** pricing_rule | **Label:** **KNOWN** | source chunk 65
- **Description:** Odds formats and overround arithmetic; fixed-odds vs exchange vs parimutuel structures.
- **Formula (plain notation):** p_implied = 1/odds_decimal; overround = sum_i p_implied_i - 1; example 108% sum -> 8% margin.
- **Maps to:** pricing, calibration
- **Known reference / delta:** Standard de-vig and fee accounting across MASTER.
- **Impact / testability:** low / high

### B01-37 — Over/Under Betting Insights in Football [934978451#4]
- **URL:** https://www.scribd.com/document/934978451/Selection-Tool-Columns-Guide
- **Category:** feature | **Label:** **PARTIAL** | source chunk 113
- **Description:** Football totals selection-tool features: rank-difference "magic number" between home attack and away defence, BTTS last-8 rate, and team goal standard deviation for correct-score trading.
- **Formula (plain notation):** magic = (home_attack_rank - away_defence_rank) + (away_attack_rank - home_defence_rank); ideal |magic| <= 3.5.
- **Maps to:** feature, totals
- **Known reference / delta:** Team matchup and totals features extensively studied (FBQ-166, FBQ-601, FBQ-694); soccer-specific rank form low transfer.
- **Impact / testability:** low / medium

### B01-38 — Over/Under Betting Insights in Football [934978451#1]
- **URL:** https://www.scribd.com/document/934978451/Selection-Tool-Columns-Guide
- **Category:** feature | **Label:** **PARTIAL** | source chunk 128
- **Description:** First-half vs second-half goal ratio over last 8 games and season FHG/SHG ratio as half-split tendency feature.
- **Formula (plain notation):** FHG_share = FHG / (FHG + SHG); last-8 share counts games with a first-half goal.
- **Maps to:** feature, half markets
- **Known reference / delta:** 1Q/1H variance scaling and live half studies (FBQ-494, FBQ-627, SLQ-059).
- **Impact / testability:** low / high

### B01-39 — ESPN's QBR: Analytics in NFL Ratings [582918497#1]
- **URL:** https://www.scribd.com/document/582918497/QBR-Lessons
- **Category:** feature | **Label:** **PARTIAL** | source chunk 103
- **Description:** ESPN QBR-style opponent-adjusted, situation-weighted expected-points metric: weights plays by down, distance, score, clock; adjusts for opponent, sacks, penalties, fumbles; first-down and two-minute drill weighting; garbage-time relief and negative-play cap.
- **Formula (plain notation):** OCR-garbled; readable structure only: QB rating = opponent-adjusted EPA aggregated with situation weights and negative-play/garbage-time adjustments; no clean closed form recoverable.
- **Maps to:** feature, grading
- **Known reference / delta:** EPA/game-script features in FBQ-548, FBQ-591, FBQ-617; opponent-adjusted EPA not explicit in MASTER.
- **Impact / testability:** low-medium / low
- **Notes:** Low confidence: chunk text is badly encoded; use only as qualitative feature checklist.

### B01-40 — Optimal Betting in Win-Draw-Loss Markets [175184181#0]
- **URL:** https://www.scribd.com/document/175184181/Optimal-Betting-Strategy-Win-Draw-Loss
- **Category:** sizing | **Label:** **KNOWN** | source chunk 81
- **Description:** Optimal exchange betting in win-draw-loss markets extends Kelly to back and lay simultaneously; draw-no-bet is optimal only in a narrow band.
- **Formula (plain notation):** Choose back/lay stakes to maximize E[log(wealth)] over 3 outcomes, accounting for correlated back and lay exposure.
- **Maps to:** sizing, correlated tickets
- **Known reference / delta:** Kelly and correlated exposure sizing (SLQ-002, SLQ-013, FBQ-535, GH-006).
- **Impact / testability:** low / low

### B01-41 — Leveraging Crowd Wisdom in Football Betting [375761816#1]
- **URL:** https://www.scribd.com/document/375761816/The-Wisdom-of-the-Crowd-Updated
- **Category:** calibration | **Label:** **KNOWN** | source chunk 68
- **Description:** Betting-exchange volume-weighted implied probabilities match realized outcome frequencies almost perfectly (r=0.995 across 52,411 matches); bookmaker odds move to balance liability.
- **Formula (plain notation):** corr(implied_prob, realized_win_rate) ~ 0.995 after removing margin; price discovery through order flow.
- **Maps to:** market efficiency baseline
- **Known reference / delta:** Market efficiency / no-vig baseline used throughout MASTER (FBQ-011, GH-003, FBQ-144).
- **Impact / testability:** low / high

### B01-42 — Digital Options Strategy Overview [321520260#7]
- **URL:** https://www.scribd.com/document/321520260/Digital-Options
- **Category:** pricing_rule | **Label:** **KNOWN** | source chunk 90
- **Description:** Digital option pricing and Greeks: cash-or-nothing call equals discounted risk-neutral digital probability; asset-or-nothing via d1.
- **Formula (plain notation):** Digital call = e^{-r*tau} N(d2); asset-or-nothing call = S e^{-q*tau} N(d1), d1 = d2 + sigma*sqrt(tau).
- **Maps to:** pricing, binary contract fair value
- **Known reference / delta:** Kalshi contract fair value / fee models across MASTER.
- **Impact / testability:** low / high

### B01-43 — Market Microstructure Problem Set 1 [841655202#1]
- **URL:** https://www.scribd.com/document/841655202/ps1
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk 119
- **Description:** Microstructure spread estimators and Glosten-Milgrom with imperfect signal accuracy rho and informed probability pi; Roll model variant with mid-price executions probability 1-lambda; quoted vs effective vs realized spread.
- **Formula (plain notation):** effective spread = 2*|trade_price - mid|; realized spread = 2*sign*(trade_price - mid_{t+Delta}); GM spread grows with informed share and signal accuracy rho.
- **Maps to:** maker adverse selection, grading
- **Known reference / delta:** Effective/realized spread and markout analysis in XRES-010, FBQ-442, FBQ-684.
- **Impact / testability:** low / high

### B01-44 — Tactical Adjustments in Soccer Analysis [893062534#2]
- **URL:** https://www.scribd.com/document/893062534/e-1875399-x-347646
- **Category:** correlation | **Label:** **PARTIAL** | source chunk 48
- **Description:** Team scoring and conceding modeled jointly with bivariate dependence (and opponent-strength plus complementary-unit adjustments); game-state value approximated by scoring/win-probability change.
- **Formula (plain notation):** Model (scored, conceded) with a bivariate goal distribution; adjust goals for opponent strength and for contributions of the complementary player unit; state value C(s_i,a_i)=V(s_{i+1})-V(s_i).
- **Maps to:** prop distribution, SGP/correlation, alt-leg probability
- **Known reference / delta:** Bivariate ZINB/Skellam and team-total copula studies exist (FBQ-292, FBQ-312, FBQ-385, FBQ-435, FBQ-598); chunk 48 is soccer-specific.
- **Impact / testability:** low / medium
- **Notes:** Opponent-strength + complementary-unit adjustment is a light feature idea for team totals/spreads.

## Chunk coverage (all 140 chunks read)

Chunks with no extractable item are listed below with the reason; all other chunks map to one or more item IDs above. The JSON contains the same coverage list per chunk with URLs.

| Chunk | Doc ID | Title | Status | Items / reason |
|---|---|---|---|---|
| 1 | 1098830831#8 | Hierarchical_Bayesian_Modeling_of_Cross-League_Per.pdf | extracted | items: B01-01, B01-02 |
| 2 | 1107232563#1 | First-Principles Market Microstructure & Nasdaq-100 Strategy Design.pd | extracted | items: B01-03, B01-04 |
| 3 | 868762658#10 | Joint Tail Risk in Equity Markets Analysis | extracted | items: B01-05 |
| 4 | 37574913#3 | Copulas: Examples and Alternatives | extracted | items: B01-06 |
| 5 | 371664882#38 | Bayesian Model Averaging Explained | extracted | items: B01-07 |
| 6 | 711921206#11 | Introduction to Copulas in Finance | extracted | items: B01-08 |
| 7 | 312554625#23 | (Pravin K. Trivedi, David M. Zimmer) Copula Modeling For Practioners | extracted | items: B01-09 |
| 8 | 441673635#0 | Copulas in Financial Data Analysis | no item | basic/duplicate copula lecture; copula families and IFM already captured in B01-05/B01-08 |
| 9 | 734804884#42 | Soccer Analytics | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 10 | 927587026#3 | Bookmaker Profitability Through Odds | extracted | items: B01-10 |
| 11 | 82865554#6 | Copula Techniques in Dependency Modelling | extracted | items: B01-11 |
| 12 | 1101907389#2 | ML_Day_09.pdf | extracted | items: B01-12 |
| 13 | 839907722#12 | Ensemble Learning Model Techniques | extracted | items: B01-13 |
| 14 | 855745417#9 | AI Models for Sports Prediction Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 15 | 405590818#11 | Sports Analytics: Transforming Strategy | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 16 | 1066791803#24 | Modeling Intransitivity in Pairwise Comparisons With Application To Ba | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 17 | 1101907389#6 | ML_Day_09.pdf | extracted | items: B01-14 |
| 18 | 916539766#14 | NFL Match Outcome Prediction with ML | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 19 | 998810553#0 | Copula-Based Methods For Multivariate Time Series | no item | basic/duplicate copula lecture; copula families and IFM already captured in B01-05/B01-08 |
| 20 | 283219060#13 | High Frequency Market Microstructure Insights | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 21 | 237870822#12 | Copula-Based Pairs Trading Strategy | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 22 | 812681110#16 | Predict Volleyball Winners | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 23 | 1029114641#8 | Sharp Sports Betting PDF | extracted | items: B01-15 |
| 24 | 1048086555#2 | Model Calibration | extracted | items: B01-16 |
| 25 | 1099552369#10 | Machine Learning for Soccer Match Result Prediction.pdf | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 26 | 1076683694#1 | ssrn-2621373 | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 27 | 58307386#22 | Profitable Football Betting Strategies | extracted | items: B01-17 |
| 28 | 1098835149#6 | A Bayesian Approach for Determining Player Abilities in Football.pdf | extracted | items: B01-18 |
| 29 | 830789239#25 | Algorithmic Trading: Finance vs. Sports | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 30 | 750060672#19 | Data Science Impact on Football Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 31 | 688790708#5 | Bayesian xG Model for Player Impact | extracted | items: B01-19 |
| 32 | 857145695#0 | Mathematics in Sports Analytics | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 33 | 1020944023#3 | Valuing American Options by Simulation | no item | same Longstaff-Schwartz paper as B01-20 (chunk 50); method captured in B01-20 |
| 34 | 792237445#4 | EPL Match Outcome Prediction Using ML | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 35 | 792237445#3 | EPL Match Outcome Prediction Using ML | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 36 | 713883630#20 | Experimental Review of Betting Strategies | extracted | items: B01-23 |
| 37 | 718627686#3 | XGBoost: Boosting Techniques Explained | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 38 | 1092287869#6 | 1A3A8EFD72A14288A6C6448A02ECFA24.pdf | extracted | items: B01-24 |
| 39 | 850087159#15 | Impact of Video Abstract | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 40 | 934912645#4 | IPL Match Outcome Prediction with XGBoost | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 41 | 1107293593#20 | JP Morgan - The Wages of Sin Sports Betting.pdf | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 42 | 904711810#9 | Machine Learning in Soccer Betting Review | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 43 | 953918617#6 | American Options Pricing Techniques | extracted | items: B01-21 |
| 44 | 827850194#6 | Football Match Prediction Models Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 45 | 661327621#11 | Goal Scoring Probability Model in Soccer | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 46 | 376696761#15 | Beating Bookies with Their Odds | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 47 | 1039036236#2 | ML Mid | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 48 | 893062534#2 | Tactical Adjustments in Soccer Analysis | extracted | items: B01-44 |
| 49 | 1020944023#9 | Valuing American Options by Simulation | extracted | items: B01-20 |
| 50 | 958691993#0 | UEFA Champions League 2025/26 Predictions | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 51 | 661327621#2 | Goal Scoring Probability Model in Soccer | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 52 | 831818697#45 | Football Analytics: Current Trends | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 53 | 850087159#8 | Impact of Video Abstract | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 54 | 665160273#4 | Sports Eval Ebem | extracted | items: B01-29 |
| 55 | 665160273#9 | Sports Eval Ebem | extracted | items: B01-27 |
| 56 | 374745234#4 | Sports Analytics - Davernport PDF | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 57 | 893062534#5 | Tactical Adjustments in Soccer Analysis | extracted | items: B01-28 |
| 58 | 339004309#5 | Microstructure of Financial Markets Analysis | extracted | items: B01-30 |
| 59 | 831818697#2 | Football Analytics: Current Trends | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 60 | 980987052#8 | Expected Goals: Revolutionizing Soccer Analytics | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 61 | 1016072429#8 | Information, Prices and Efficiency in An Online Betting Market | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 62 | 62075409#1 | Introduction to Copulas and Their Functions | extracted | items: B01-34 |
| 63 | 721538396#14 | AI Bot Trading For Beginners (Plus Premium Bot) The Ultimate Guide To  | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 64 | 842253665#3 | ML Metrics for League of Legends Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 65 | 1092820728#13 | Betting_Decoded_Guide.pdf | extracted | items: B01-36 |
| 66 | 375761816#5 | Leveraging Crowd Wisdom in Football Betting | no item | same document as B01-41; qualitative price-discovery narrative only |
| 67 | 363773318#12 | Beating Bookmakers with Odds Exploitation | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 68 | 375761816#1 | Leveraging Crowd Wisdom in Football Betting | extracted | items: B01-41 |
| 69 | 671622909#17 | 04 - Betting Odds and Theory EN | extracted | items: B01-32 |
| 70 | 795327897#2 | Ensemble Learning and Random Forests Guide | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 71 | 402614380#19 | College Football Betting Market Inefficiency | extracted | items: B01-25 |
| 72 | 1037517202#3 | Predicting IPL Match Outcomes Using Machine Learning Techniques | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 73 | 1092820728#16 | Betting_Decoded_Guide.pdf | extracted | items: B01-35 |
| 74 | 837071321#0 | Boosting and Stacking in Ensemble Methods | no item | textbook boosting/stacking description; captured in B01-14/B01-26 |
| 75 | 405590818#0 | Sports Analytics: Transforming Strategy | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 76 | 339004309#0 | Microstructure of Financial Markets Analysis | extracted | items: B01-31 |
| 77 | 745493924#1 | Sports Betting Odds and Profit Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 78 | 241486546#11 | Simplifying Binary Options Trading | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 79 | 740805982#29 | Investing in Sports Leagues: Trends & Insights | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 80 | 26112491#42 | Youth Development in Pick-and-Roll | no item | coaching playbook; qualitative tactics only, no pricing/probability model |
| 81 | 175184181#0 | Optimal Betting in Win-Draw-Loss Markets | extracted | items: B01-40 |
| 82 | 382752456#0 | Optimal Betting Strategy Win Draw Loss | no item | same win-draw-loss Kelly paper as B01-40; duplicate |
| 83 | 72222520#4 | Market Microstructure Tutorial Overview | extracted | items: B01-33 |
| 84 | 953758863#3 | Decision Trees and Ensemble Learning Guide | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 85 | 911423083#0 | Liverpool Model: Data-Driven Sports Strategy | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 86 | 819141989#2 | FBA Video Analysis in Football Course | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 87 | 963963906#11 | Closed Form American Option Valuation | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 88 | 891833573#19 | Sports Betting Strategies Explained | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 89 | 374745234#29 | Sports Analytics - Davernport PDF | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 90 | 321520260#7 | Digital Options Strategy Overview | extracted | items: B01-42 |
| 91 | 963963906#1 | Closed Form American Option Valuation | extracted | items: B01-22 |
| 92 | 356371202#9 | ABC of Matched Betting Terms | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 93 | 742921163#2 | Analyzing Bad Finishing in Football | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 94 | 78444046#45 | Comprehensive Sports Betting Guide | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 95 | 405590818#2 | Sports Analytics: Transforming Strategy | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 96 | 26112491#10 | Youth Development in Pick-and-Roll | no item | coaching playbook; qualitative tactics only, no pricing/probability model |
| 97 | 1019141524#3 | Digital Option | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 98 | 703565802#1 | Machine Learning in Football Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 99 | 787751057#5 | American Option Pricing Techniques | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 100 | 720206602#5 | History and Rules of Basketball | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 101 | 1050370107#1 | Ai Club DC Hackathon-2 | extracted | items: B01-26 |
| 102 | 503974638#0 | Dick Bennett Defensive Concepts 2 | no item | coaching playbook; qualitative tactics only, no pricing/probability model |
| 103 | 582918497#1 | ESPN's QBR: Analytics in NFL Ratings | extracted | items: B01-39 |
| 104 | 1033162731#0 | US Sports Betting Apps Tested Scored and Ranked 1H25 | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 105 | 784910049#0 | NFL Pass Attempt Prediction Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 106 | 869388333#1 | Understanding Market Microstructure | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 107 | 1072452432#1 | 02_Sports_Betting_Analysis-1 | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 108 | 155134758#17 | Ultimate Binary Options e Book | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 109 | 30906572#1 | Understanding Game Theory Concepts | no item | general trading/game-theory or non-sport material; no new prop-system method |
| 110 | 615024820#2 | Game Theory in Trading Algorithms | no item | general trading/game-theory or non-sport material; no new prop-system method |
| 111 | 202297038#8 | NCAA Ball Screen Concepts Explained | no item | coaching playbook; qualitative tactics only, no pricing/probability model |
| 112 | 788320343#3 | Premier League 2023-2024 Player Stats | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 113 | 934978451#4 | Over/Under Betting Insights in Football | extracted | items: B01-37 |
| 114 | 745493924#2 | Sports Betting Odds and Profit Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 115 | 561777613#2 | SDQL Manual for NFL Analysis | no item | OCR-garbled text; no recoverable formula or method |
| 116 | 1100624028#1 | substitution.pdf | no item | OCR-garbled text; no recoverable formula or method |
| 117 | 13019008#13 | Making A Fortune From Fixed Odds Financial Trading | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 118 | 822824666#29 | Betaminic Guide 1 Winning Sports Betting Strategies PDF For Referrals | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 119 | 841655202#1 | Market Microstructure Problem Set 1 | extracted | items: B01-43 |
| 120 | 470165503#29 | 5-Madhavan FAJ 2002 Market Microstructure - A Practitioners Guide | no item | OCR-garbled text; no recoverable formula or method |
| 121 | 174955239#12 | Dynamic Full Ring Poker Beyond The Basics | no item | general trading/game-theory or non-sport material; no new prop-system method |
| 122 | 170526486#0 | Fixed Odds Sports Betting (Gnv64) | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 123 | 980425496#4 | Carbon Markets: Pricing and Policy Insights | no item | general trading/game-theory or non-sport material; no new prop-system method |
| 124 | 552066087#21 | Data Analytics in Football: Liverpool F.C. | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 125 | 339003411#2 | Market Microstructure Models Overview | no item | Glosten-Milgrom/Kyle lecture slides (partly garbled); captured in B01-30/B01-33 |
| 126 | 683875955#2 | Billy Donovan's Offensive Strategy Insights | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 127 | 882882360#1 | Sports Betting Market Growth Analysis | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 128 | 934978451#1 | Over/Under Betting Insights in Football | extracted | items: B01-38 |
| 129 | 700347262#8 | XGBoost vs Random Forest: A Comparative Study | no item | no transferable formula, distribution, pricing rule or validation method (descriptive, literature-review, garbled OCR, or out-of-scope sport) |
| 130 | 506509659#15 | Nike Basketball Clinic: Defensive Strategies | no item | coaching playbook; qualitative tactics only, no pricing/probability model |
| 131 | 673763549#2 | Price Action Pattern 3.0 With Option Strategy 2.0 | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 132 | 470165503#23 | 5-Madhavan FAJ 2002 Market Microstructure - A Practitioners Guide | no item | OCR-garbled text; no recoverable formula or method |
| 133 | 563160638#3 | Bayesian Network for Football Predictions | no item | OCR-garbled text; no recoverable formula or method |
| 134 | 339003411#1 | Market Microstructure Models Overview | no item | Glosten-Milgrom/Kyle lecture slides (partly garbled); captured in B01-30/B01-33 |
| 135 | 995028137#0 | Binary Options Price Action Full Course Beginner | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 136 | 194600163#0 | Match-Up Zone Defense Strategies | no item | coaching playbook; qualitative tactics only, no pricing/probability model |
| 137 | 617474236#3 | 41 High Series Against Man Defense | no item | coaching playbook; qualitative tactics only, no pricing/probability model |
| 138 | 674529501#0 | Understanding Binary Options Basics | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 139 | 808385236#1 | Pocket Option Trading Strategies Guide | no item | retail binary-options / glossary material; no transferable formula beyond known binary-payoff arithmetic |
| 140 | 367970831#2 | Advanced Basketball Playbook | no item | coaching playbook; qualitative tactics only, no pricing/probability model |

## Caveats
- Chunk text is PDF-extracted and some chunks (ESP QBR, SDQL, Bayesian network football, Madhavan/substitution) are OCR-garbled; B01-39 is explicitly low-confidence and garbled chunks with no recoverable formula are listed as no_extractable_item.
- No long copyrighted passages reproduced; formulas are paraphrased/re-expressed in own notation.
- Soccer/hockey-style xG, coaching playbooks, binary-options courses and basketball playbooks were read but yielded no new executable item for our NBA/NHL/NFL prop/alt-leg system.
- Market-decorrelation objective (B01-23) was already surfaced in the alpha document and queued as FBQ-666, so it is labeled PARTIAL not NEW.

