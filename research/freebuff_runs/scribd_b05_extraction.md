# Scribd batch 05 extraction: modeling, pricing and validation ideas (SCRIBD-B05)

Date: 2026-12-26. Input: `research/discovery/scribd_docs/corpus/freebuff_batches/batch_05.md` (139 chunks from 114 unique Scribd documents). Compared against `research/freebuff_runs/MASTER_FINDINGS.md`, `research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md`, and queued study FBQ-666.

Extracted **38 items**: KNOWN=14, NEW=5, PARTIAL=19. Chunks read: **139 / 139**; unique documents: **114**.

Hygiene: read-only on all inputs; no protected SQLite DB/WAL/SHM, live process, :8787, production model, credential, bet/API or git commit/push touched. All outputs written only under `research/freebuff_runs/`. No raw prediction dumps created. Deliverable paths checked with `git ls-files --error-unmatch` before write (neither was tracked).

## Labels
- **NEW**: not in MASTER_FINDINGS and not a tested/queued variant.
- **PARTIAL**: variant or extension of something tested/queued.
- **KNOWN**: already in MASTER_FINDINGS or textbook/standard.

## Ranked NEW items (impact on high-probability alt-leg hit rates / walk-forward testability)

| Rank | Item | Doc | Why | Impact | Testability |
|---|---|---|---|---|---|
| 1 | B05-09 | 1056544946#10 | Tier-mixture prior gives early-season and sparse team-strength estimates a better prior than a single league mean and directly changes team-total/spread alt-leg probabilities. High testability on existing multi-season team game panels. | medium | high |
| 2 | B05-02 | 1095816330#0 | Conditional-on-price edge audit is the cleanest way to stop treating model-market disagreement as edge when it is miscalibration; applies directly to current high-prob alt-leg selection and is fully testable on existing OOS leg panels/F3. Impact is via selection/guardrail rather than new signal. | medium | high |
| 3 | B05-32 | 1016072429#2 | Per-book efficiency/debias regression can turn systematic book bias (draw/short-odd bias, bookmaker intercepts) into a de-vig feature for consensus_main; medium impact because matched-line miscalibration is small (GH-013 ECE 0.005); high testability. | medium | high |
| 4 | B05-10 | 1066791803#23 | Pairwise intransitivity adds matchup-specific structure beyond scalar team strength for team markets/live win prob; low-medium impact for NBA/NHL but high testability on multi-season game logs. | low-medium | high |
| 5 | B05-38 | 198350451#1 | Empirical in-game event-hazard windows give concrete live cash-out entry/exit timing (and hold-after-goal rule); low impact on pregame high-prob alt legs; medium testability because it needs event-timestamped play-by-play. | low-medium | medium |

## Proposed follow-up tests (max 3, exact OOS metric)

### FOLLOWUP-1 — Tier-mixture prior for team strength on team-total/spread alt legs (from B05-09)
- **Hypothesis:** Giving each team a latent tier membership with a 3-component mixture prior (Dirichlet weights, truncated-normal tier means for attack/defence, Student-t components, sum-to-zero) improves OOS probability calibration and high-prob alt-leg log-loss versus the current Gaussian hierarchical/EB team prior, especially in the first 10-15 games of a season.
- **Data:** Existing multi-season team-game panels behind fs_* datasets and NBA/NHL/NFL/NCAAB walk-forward folds (real-vig consensus_main, no translated_main_fair rows); Dec-2026 F3 quote_time_log + results.jsonl with UTC->America/New_York ET slate_date joins (>=15 ET dates, >=23,000 legs coverage gate); Real Kalshi asks only for executable ROI; maker claims only via research/freebuff_runs/maker_fill_simulator.py on research/freebuff_runs/fbq404_work/shadow_sim.parquet
- **Design:** Strict chronological walk-forward (F1 2023-24->2024-25; F2 2023-24..2024-25->2025-26; F3 Dec-2026 holdout). Fit team-strength model with baseline Gaussian hierarchical prior vs 3-tier mixture prior on train seasons; use posterior predictive team-total/spread probabilities for high-prob alt rungs. Pre-register early-season slice (games 1-15) and full-season slice. No refit on F3 inputs.
- **Exact OOS metric / gate:** Primary: date- and game-clustered delta-Brier (mixture minus baseline) on high-prob alt legs with chosen-side probability in [0.80, 0.99] for team totals/spreads; secondary delta-log-loss and calibration slope in 80-90% and 90%+ bands, plus early-season slice. Promotion gate: delta-Brier < 0 with 95% game- and date-clustered bootstrap CI upper bound < 0, BH q <= 0.05 and Holm p <= 0.05 across pre-registered cells. F3 executable check: post-fee ROI on real Kalshi asks with fee = ceil(0.07*p*(1-p)) and same coverage gate; report ROI as secondary, never claim synthetic-ask ROI.

### FOLLOWUP-2 — Conditional-on-market-price edge audit for high-probability alt legs (from B05-02)
- **Hypothesis:** On held-out folds, most or all apparent model edge on high-probability alt legs disappears once the current market price is conditioned on; genuine incremental information exists only where the calibrated model coefficient on model logit is positive with the market price included, not where raw disagreement is largest.
- **Data:** Existing walk-forward leg panels (NBA/NHL/NFL/NCAAB) and F3 Dec-2026 quote_time_log + results.jsonl with ET slate_date joins (>=15 ET dates, >=23,000 legs); Real-vig consensus_main and real Kalshi asks; never translated_main_fair rows; maker diagnostics only via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
- **Design:** On each train fold fit a legit calibration map for p_model (Platt/isotonic per pre-registered definition) and a market-only calibration map. On the test fold estimate outcome ~ a + b_model*logit(p_model_cal) + b_market*logit(p_market) (and interaction with price band 80-90/90-99) with game and date clustering; compare against market-only baseline. Pre-register calibration-only vs model-edge variants; exclude any feature derived from the same model probability used as market anchor.
- **Exact OOS metric / gate:** Primary: (a) date- and game-clustered delta-Brier of calibrated model vs market-only baseline on chosen-side p in [0.80, 0.99]; (b) b_model point estimate with 95% clustered CI. Gate: delta-Brier < 0 with both game- and date-clustered 95% CI upper bounds < 0, b_model 95% CI lower bound > 0, BH q <= 0.05 and Holm p <= 0.05 across pre-registered price bands; F3 real-ask post-fee ROI secondary only. A null result is a valid outcome (stop shipping edge claims built on raw disagreement).

### FOLLOWUP-3 — Per-book efficiency (Mincer-Zarnowitz) regression as a de-vig debiasing feature (from B05-32)
- **Hypothesis:** Bookmaker forecast errors regress on implied probability, outcome dummies and bookmaker/time fixed effects; estimating per-book bias on train folds and debiasing book implied probabilities improves consensus_main calibration and OOS Brier on high-probability alt legs versus current raw consensus and Platt recalibration.
- **Data:** Existing derived odds panels (odds_hist-derived book frames behind consensus_main; open SQLite read-only URI only if needed, never write); F3 Dec-2026 quote_time_log + results.jsonl ET slate_date joins (>=15 ET dates, >=23,000 legs); real Kalshi asks for executable check; no translated_main_fair rows
- **Design:** Walk-forward: on train seasons estimate epsilon_ij = y_ij - z_ij = beta_h*h_ij + beta_a*a_ij + beta_z*z_ij + phi_t + alpha_j + v_ij per sport/book (regularized shrinkage of bookmaker intercepts for sparse books); map each book's implied probability to a debiased probability; blend debiased book probabilities into real-vig consensus_main. Compare OOS against raw consensus and existing global Platt map on identical pre-registered cells. Report sign consistency of beta_z and draw/home effects across folds.
- **Exact OOS metric / gate:** Primary: date- and game-clustered delta-Brier (debiased consensus minus raw consensus, and minus existing Platt baseline) on high-prob alt legs (p in [0.80, 0.99]) and all legs; secondary delta-log-loss and calibration slope. Gate: delta-Brier < 0 with 95% game- and date-clustered CI upper bounds < 0, BH q <= 0.05 and Holm p <= 0.05; require bias coefficients stable in sign across F1/F2. F3 real-ask post-fee ROI secondary with fee = ceil(0.07*p*(1-p)); maker-priced claims require maker_fill_simulator.py on fbq404_work/shadow_sim.parquet.

## Extracted items

### B05-01 — Hierarchical\_Bayesian\_Modeling\_of\_Cross-League\_Per.pdf [1098830831#13]
- **URL:** https://www.scribd.com/document/1098830831/Hierarchical-Bayesian-Modeling-of-Cross-League-Per-pdf
- **Category:** correlation | **Label:** **PARTIAL** | source chunk(s): 0
- **Description:** Role-decoupled joint player-metric model: split multivariate rate/correlation structure into attacking+midfield and defensive blocks because forced cross-role correlations reflect team style, not player talent; highly zero-inflated low-frequency metrics violate linear symmetric joint-covariance assumptions. Posterior draws answer threshold queries P(metric >= X).
- **Formula (plain notation):** Sigma_attmid and Sigma_def estimated separately; corr blocks shrunk (see B01-01 LKJ); exclusion rule: do not force correlation on structurally mutually exclusive metric pairs; threshold query = mean_draws 1[metric_draw >= x].
- **Maps to:** prop distribution, SGP/correlation, alt-leg probability
- **Known reference / delta:** Extends B01-01 (LKJ prior on cross-metric correlation) and hierarchical EB player models (FBQ-071, FBQ-257, FBQ-342).
- **Impact / testability:** low-medium / medium
- **Notes:** Doc reports ATT/MID KP-SCA association 0.81 vs DEF inter-metric 0.10-0.31; role pipelines preserve covariance coherence. Football metrics; transferable to same-player multi-stat bundles.

### B05-02 — ssrn-7550440.pdf [1095816330#0]
- **URL:** https://www.scribd.com/document/1095816330/ssrn-7550440-pdf
- **Category:** validation | **Label:** **NEW** | source chunk(s): 1
- **Description:** Prospective test that separates genuine model edge from model miscalibration: an edge measured against current price is not evidence the price is wrong unless one conditions on the current price. Log live model forecasts before resolution; compare market pregame calibration vs model calibration; recalibration fixes scale but not ranking; test day-ahead edge on markets whose order book has not formed.
- **Formula (plain notation):** Outcome regression controlling for price: y ~ a + b_model*logit(p_model) + b_market*logit(p_market) (or y ~ a + b_edge*(p_model - p_market) + b_market*p_market). Genuine edge requires b_model > 0 with the market price included; naive edge coefficient is omitted-variable biased. Also compare delta-Brier/log-loss and calibration slope of market vs model vs recalibrated model on shared events.
- **Maps to:** alt-leg probability, grading, validation
- **Known reference / delta:** No conditional-on-price edge-vs-miscalibration test in MASTER (grep conditional on price=0, Mincer=0; single Polymarket mention is unrelated data gap). Related market-anchored residual models exist (FBQ-666 etc.) but not this audit.
- **Impact / testability:** medium / high
- **Notes:** Polymarket tennis Apr-Jun 2026: 5,498 resolved live ensemble forecasts; market calibrated before play, live ensembles not; clean rebuild restored calibration but ranked worse than market on 486 shared matches; day-ahead edge concentrated where order book not formed; no taker strategy has gross return significantly above zero.

### B05-03 — Copula Functions in Risk Management [55975833#3]
- **URL:** https://www.scribd.com/document/55975833/Applying-Copula-Function-to-Risk-Management
- **Category:** correlation | **Label:** **KNOWN** | source chunk(s): 2
- **Description:** Tail dependence coefficients for a bivariate copula: upper and lower limits measure asymptotic joint-extreme probability; Gaussian copula has zero tail dependence while t-copula has symmetric positive tail dependence.
- **Formula (plain notation):** lambda_U = lim_{u->1-} P(V > u | U > u) = lim_{u->1-} [1 - 2u + C(u,u)]/(1-u); lambda_L = lim_{u->0+} C(u,u)/u; lambda in [0,1]; independence gives 0.
- **Maps to:** SGP/correlation
- **Known reference / delta:** Copula tail dependence tested (FBQ-193, FBQ-287, FBQ-664; MASTER line ~2233 real tail dependence same-player only).
- **Impact / testability:** low / high
- **Notes:** Standard definition; elliptical copulas easy to simulate via Sklar.

### B05-04 — Copula Functions in Risk Management [55975833#5]
- **URL:** https://www.scribd.com/document/55975833/Applying-Copula-Function-to-Risk-Management
- **Category:** correlation | **Label:** **KNOWN** | source chunk(s): 3
- **Description:** Student-t copula analytic form and simulation: correlation matrix R with degrees of freedom nu; heavier joint tails than Gaussian; simulate multivariate t by normal vector scaled by sqrt(nu/chi2_nu).
- **Formula (plain notation):** C(u,v) = t_{R,nu}(t_nu^{-1}(u), t_nu^{-1}(v)); simulate z ~ N(0,R), s ~ chi2_nu, y = z*sqrt(nu/s), u = t_nu(y).
- **Maps to:** SGP/correlation
- **Known reference / delta:** Student-t copula tested (FBQ-193, FBQ-287, FBQ-664).
- **Impact / testability:** low / high
- **Notes:** nu<=2 gives undefined covariance; doc notes t-copula better for joint crashes.

### B05-05 — What if They Took the Shot - A Hierarchical Bayesian Framework for Counterfactual Expected Goals [1078985102#11]
- **URL:** https://www.scribd.com/document/1078985102/What-if-They-Took-the-Shot-A-Hierarchical-Bayesian-Framework-for-Counterfactual-Expected-Goals
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk(s): 4
- **Description:** Counterfactual shot-quality model: XGBoost contextual goal-probability features plus hierarchical Bayesian latent player proficiency parameters; convergence diagnostics reported (R-hat, ESS, BFMI) and feature importance decomposition of shot geometry/obstruction.
- **Formula (plain notation):** logit P(goal_i) = f_context(x_i) + u_player(i), u_player hierarchical; feature importance top terms: defenders in shot triangle 27.6%, distance 18.3%, angle 14.2%. Sampling diagnostics: R-hat < 1.1, bulk/tail ESS > 100, BFMI > 0.2.
- **Maps to:** prop distribution, feature
- **Known reference / delta:** Player/position-adjusted xG and hierarchical residual-over-market models exist (FBQ-001, FBQ-040, FBQ-206, FBQ-540); B01-19 same family. Soccer-specific.
- **Impact / testability:** low / low-medium
- **Notes:** MCMC diagnostics are standard practice; only transferable piece is latent-player adjustment on shot/event conversion.

### B05-06 — Hierarchical Models in Bayesian Analysis [822083518#2]
- **URL:** https://www.scribd.com/document/822083518/Hierarchical-Models
- **Category:** prop_distribution | **Label:** **KNOWN** | source chunk(s): 5, 22
- **Description:** Hierarchical normal model posterior factorization with conjugate Normal-InvGamma prior; conditional conjugacy gives closed-form conditionals and simulation from marginal posterior of hyperparameters.
- **Formula (plain notation):** p(theta,mu,tau2 | y) = prod_i p(theta_i | y_i, mu, tau2) * p(mu | y, tau2) * p(tau2 | y); mu | y,tau2 ~ N(ybar, (sigma^2+tau^2)/k); (sigma^2+tau^2) | y ~ InvGamma(k-3/2, (k-1)s^2/2); draw y* via theta_draw then likelihood.
- **Maps to:** prop distribution, calibration
- **Known reference / delta:** Standard hierarchical EB models (FBQ-071, FBQ-213, FBQ-257, FBQ-342).
- **Impact / testability:** low / high
- **Notes:** Textbook derivation; posterior simulation recipe only.

### B05-07 — Bayesian Model Averaging Explained [371664882#36]
- **URL:** https://www.scribd.com/document/371664882/statsci-1
- **Category:** validation | **Label:** **PARTIAL** | source chunk(s): 6
- **Description:** Bayesian model averaging inference by reversible-jump MCMC and stochastic search variable selection (SSVS): accept model move M->M* using marginal likelihood times prior ratio; SSVS Gibbs gives full conditional variable-inclusion probabilities; orthogonal designs give i.i.d. posterior model draws.
- **Formula (plain notation):** alpha(M->M*) = min(1, [f(Y|M*)P(M*)]/[f(Y|M)P(M)]) = min(1, P(M*|Y)/P(M|Y)); SSVS: sample indicator gamma_j from its full conditional given Y and other indicators.
- **Maps to:** validation, model selection
- **Known reference / delta:** B01-07 BMA prior calibration; model stacking FBQ-220. This chunk adds RJMCMC/SSVS sampler details, not a new pricing idea.
- **Impact / testability:** low / medium
- **Notes:** Not useful for fixed-design GBDT anchors; mostly model-selection theory.

### B05-08 — ML\_Day\_09.pdf [1101907389#13]
- **URL:** https://www.scribd.com/document/1101907389/ML-Day-09-pdf
- **Category:** ml_model | **Label:** **KNOWN** | source chunk(s): 7
- **Description:** Ensemble Q&A: bagging trains independent trees, boosting sequentially; equal-correlation ensemble variance has a correlation-dependent lower limit; stacking leakage from in-sample base predictions is a common overfitting cause; OOB error from omitted bootstrap observations.
- **Formula (plain notation):** Var(ensemble) = rho*sigma^2 + (1-rho)*sigma^2/B (implied lower bound as B grows); P(obs omitted from bootstrap) = (1-1/n)^n -> e^{-1} ~ 0.368; OOB error = error on omitted observations.
- **Maps to:** ml_model
- **Known reference / delta:** Bagging/boosting and stacking already covered (B01-12, B01-14, FBQ-220).
- **Impact / testability:** low / high
- **Notes:** Q&A format; confirms OOF-only stacking requirement.

### B05-09 — Baio & Blangiardo (2010) - Bayesian Hierarchical Model For The Prediction of Football Results [1056544946#10]
- **URL:** https://www.scribd.com/document/1056544946/Baio-Blangiardo-2010-Bayesian-Hierarchical-Model-for-the-Prediction-of-Football-Results
- **Category:** prop_distribution | **Label:** **NEW** | source chunk(s): 11
- **Description:** Baio & Blangiardo mixture prior for team strength: each team's attack and defence rating is drawn from one of three latent table-tier components via a team-specific Dirichlet mixture weight; group means are truncated normals (bottom: negative attack / positive defence; middle: zero; top: positive attack / negative defence); Student-t(4) components; sum-to-zero constraint on strengths.
- **Formula (plain notation):** grp_att[t] ~ Categorical(p_att[t,1:3]); grp_def[t] ~ Categorical(p_def[t,1:3]); att_t ~ t_4(mu_att[grp], tau_att[grp]); def_t ~ t_4(mu_def[grp], tau_def[grp]); mu_att[1] in [-3,0], mu_att[2]=0, mu_att[3] in [0,3]; mu_def mirrored; p_att[t,] ~ Dirichlet(prior_t); att*_t = att_t - mean(att); def*_t = def_t - mean(def).
- **Maps to:** prop distribution, feature, alt-leg probability
- **Known reference / delta:** No tier-mixture prior in MASTER (grep mixture prior=0). Hierarchical Gaussian/EB team models exist (FBQ-163, FBQ-166, B02-08/S02-03) but not this 3-group mixture prior.
- **Impact / testability:** medium / high
- **Notes:** WinBUGS code in chunk; prior on group memberships allows early-season teams to borrow strength from a tier rather than league mean. Football; transferable to NBA/NHL/NFL/NCAAB team strength (conference/tier prior).

### B05-10 — Modeling Intransitivity in Pairwise Comparisons With Application To Baseball Data [1066791803#23]
- **URL:** https://www.scribd.com/document/1066791803/Modeling-Intransitivity-in-Pairwise-Comparisons-With-Application-to-Baseball-Data
- **Category:** feature | **Label:** **NEW** | source chunk(s): 12, 13
- **Description:** Intransitive Bradley-Terry (ICBT) pairwise win model with home advantage: outcome probability depends on skill difference plus pairwise intransitivity terms; Bayesian hierarchical fit with RJMCMC; out-of-sample better than Bradley-Terry over nine MLB seasons. Blade-chest model gives a bilinear latent-style intransitivity form; draw extensions via ordered logit or a third 'draw' pseudo-team.
- **Formula (plain notation):** p_ik = 1/(1+exp(-(theta_ik + gamma + r_i - r_k))), p_ki = 1-p_ik; gamma = common home edge; blade-chest variant logit(p_ij) = ||b_j - c_i||_2^2 - ||b_i - c_j||_2^2 + r_i - r_j (inner-product variant b_i.c_j - b_j.c_i + r_i - r_j).
- **Maps to:** feature, alt-leg probability, live cash-out
- **Known reference / delta:** No intransitivity/Bradley-Terry pairwise model in MASTER (grep=0). Team-strength matchups exist (FBQ-166, FBQ-601) but not pairwise interaction matrix.
- **Impact / testability:** low-medium / high
- **Notes:** Could add matchup-specific features for team totals/spreads/win-prob; intransitivity may be small in NBA but testable on multi-season game logs.

### B05-11 — Important Things Completed in Code Implementation [1037685321#1]
- **URL:** https://www.scribd.com/document/1037685321/Important-Things-Completed-in-Code-Implementation
- **Category:** feature | **Label:** **PARTIAL** | source chunk(s): 14
- **Description:** Injury-risk pipeline: recall-prioritized threshold tuning instead of default 0.5 (scan 0.05-0.95; rank by recall, then F2, then accuracy), risk-adjusted player selection score combining predicted availability with injury-risk penalty, and honest reporting of low-R2 availability proxy.
- **Formula (plain notation):** SelectionScore = NormalizedAvailabilityPred * (1 - InjuryRiskPred); t* = argmax_t (Recall(t), F2(t), Acc(t)); F_beta = (1+beta^2)*Precision*Recall/(beta^2*Precision + Recall) with beta=2 for F2.
- **Maps to:** feature, ladder construction, sizing
- **Known reference / delta:** Minutes/availability hazard and injury/lineup lag models exist (FBQ-092, FBQ-114, GH-011, injury_lineup_lag_study); composite availability x (1-risk) score and recall-first threshold are variants.
- **Impact / testability:** medium / high
- **Notes:** False-negative asymmetry: missed injury-risk player is costlier than false positive. Availability regression R2 ~0.016 in doc, so call it a proxy, not a strong predictor.

### B05-12 — Predictions of European Basketball Match [1039316416#10]
- **URL:** https://www.scribd.com/document/1039316416/Predictions-of-european-basketball-match
- **Category:** feature | **Label:** **PARTIAL** | source chunk(s): 15
- **Description:** European basketball feature engineering: tournament-specific features (win %, point difference, Elo diff) updated dynamically after each game-day over trailing 365 days, plus phase dummies; min-max normalize all arithmetic features within each tournament to [0,1] instead of z-scores; report importance frequency across many models to handle multiplicity.
- **Formula (plain notation):** x_scaled = (x - min(x))/(max(x) - min(x)) within tournament; z = (x - mean)/sd as alternative; feature importance frequency = (#models where variable selected)/(#models).
- **Maps to:** feature
- **Known reference / delta:** Team/league strength features and regime/phase indicators exist; normalization is standard preprocessing.
- **Impact / testability:** low / medium
- **Notes:** Doc says min-max outperformed z-scores for their tree/kNN models; no evidence this transfers to calibrated probability models.

### B05-13 — RIS Communication Performance Analysis [854868493#17]
- **URL:** https://www.scribd.com/document/854868493/Performance-Analysis-of-RIS-Assisted-Communication-With-Direct-Link-A-New-Copula-Application
- **Category:** correlation | **Label:** **KNOWN** | source chunk(s): 17, 18
- **Description:** Copula family closed forms used in a nonlinear-dependence comparison (Clayton, Frank, Gumbel, FGM, Gaussian, Student-t); Archimedean forms allow asymmetric tail dependence.
- **Formula (plain notation):** Clayton (bivariate): C(u,v) = (u^{-theta} + v^{-theta} - 1)^{-1/theta}, theta>0, lower-tail dependence; Frank: C(u,v) = -theta^{-1} log(1 + (e^{-theta u}-1)(e^{-theta v}-1)/(e^{-theta}-1)), symmetric; Gumbel: C = exp(-[(-ln u)^theta + (-ln v)^theta]^{1/theta}), upper-tail.
- **Maps to:** SGP/correlation
- **Known reference / delta:** Copula families already compared (FBQ-287, FBQ-435, FBQ-664; B01-05/B01-11/B01-34).
- **Impact / testability:** low / high
- **Notes:** Communications-RIS application; formulas are standard.

### B05-14 — 2602.15673v1 [1070509002#12]
- **URL:** https://www.scribd.com/document/1070509002/2602-15673v1
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk(s): 19
- **Description:** Simulation-based ex-ante season inference: simulate remaining fixtures from first-half xG rates to get average predicted rank and title/top-4/relegation probabilities; mid-table teams show highest rank variability, top/bottom lowest; realized champion can be a tail outcome of a calibrated simulation.
- **Formula (plain notation):** For each Monte Carlo draw s: sample future match goals from team xG rates, recompute table; report mean_s(rank_s), P(rank <= k) = share of draws; report rank SD by team tier.
- **Maps to:** prop distribution, grading, live cash-out
- **Known reference / delta:** Monte Carlo joint outcomes and live simulation exist; season-rank simulation is a presentation variant.
- **Impact / testability:** low-medium / medium
- **Notes:** Encourages reporting full distribution, not point forecasts; soccer league context.

### B05-15 — Bayesian Analysis of Test Cricket Batsmen [786622242#2]
- **URL:** https://www.scribd.com/document/786622242/1609-04078v2-1
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk(s): 21
- **Description:** Bayesian parametric hazard with a single change-point for player scoring rate: smooth transition between an 'initial' and an 'eye-in' state rather than sudden jumps; priors constrain parameters to reflect sport knowledge.
- **Formula (plain notation):** h(s) = h_eyein + (h_initial - h_eyein) * g(s - s*, width) with monotone transition g around change-point s*; likelihood product over innings of h(s) vs survival; Bayesian priors on h's, s*, width.
- **Maps to:** prop distribution, live cash-out
- **Known reference / delta:** Bayesian online change-point detection on minutes/usage exists (FBQ-067); hazard models widely used (MASTER hazard=64). This is a smooth change-point hazard variant.
- **Impact / testability:** low / medium
- **Notes:** Cricket batting; transferable to player role/usage ramps after return.

### B05-16 — Institutional Algorithmic Trading and Market Microstructure Framework [1065260861#2]
- **URL:** https://www.scribd.com/document/1065260861/Institutional-Algorithmic-Trading-and-Market-Microstructure-Framework
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 27
- **Description:** Cointegrated pairs/relative-value framework: stationary spread of two assets with Kalman-updated hedge ratio; Ornstein-Uhlenbeck spread with mean-reversion speed theta, equilibrium mu and diffusion sigma; half-life = ln(2)/theta; trade when spread z-score crosses +/-2 and exit at z=0; multi-venue allocation.
- **Formula (plain notation):** S_t = Y_t - beta*X_t - alpha ~ I(0); dS_t = theta*(mu - S_t)dt + sigma*dW_t; half-life = ln(2)/theta; Z_t = (S_t - mu)/sigma_S; enter if |Z| >= 2.0, exit at 0.
- **Maps to:** pricing_rule, feature, maker adverse selection
- **Known reference / delta:** Cross-venue basis / internal arbitrage tested (FBQ-670) and CLV/dispersion features exist; OU z-score reversion rule not directly in MASTER (grep Ornstein=0).
- **Impact / testability:** low-medium / medium
- **Notes:** Equity pairs trading; possible transfer: Kalshi ask minus real-vig consensus fair as spread, enter when z-score extreme, exit at 0. But taker ROI already negative in FBQ-670.

### B05-17 — Maher 1982 Poisson Model for Soccer Scores [414405327#8]
- **URL:** https://www.scribd.com/document/414405327/maher-pdf
- **Category:** prop_distribution | **Label:** **KNOWN** | source chunk(s): 28
- **Description:** Maher (1982) score model: independent Poisson with team attack/defence means; observed score differences show dependence so bivariate Poisson with shared component is used; estimated home-away score correlation about 0.2.
- **Formula (plain notation):** Y_h = X_h + C, Y_a = X_a + C with independent Poissons; Cov = lambda_C; Corr = lambda_C / sqrt((lambda_h+lambda_C)(lambda_a+lambda_C)) ~ 0.2.
- **Maps to:** prop distribution, SGP/correlation
- **Known reference / delta:** Bivariate Poisson / shared-component model tested (FBQ-385; B01-44; B05-17).
- **Impact / testability:** low / high
- **Notes:** Home/away attack strengths same across venues in doc; independence adequate marginally, bivariate needed for score differences.

### B05-18 — Calibration [1059902505#0]
- **URL:** https://www.scribd.com/document/1059902505/Calibration
- **Category:** calibration | **Label:** **KNOWN** | source chunk(s): 29
- **Description:** Calibration toolkit for probabilistic models: perfect calibration is P(y=1|p)=p; reliability diagram and ECE; HBM shrinkage is native calibration but can underfit with sparse data; post-hoc isotonic regression (monotone PAVA, separate from training loop), temperature scaling on log-odds, Platt scaling (1D logistic).
- **Formula (plain notation):** ECE = sum_b (n_b/N)*|acc_b - conf_b|; isotonic f = argmin_f monotone sum_i (y_i - f(p_i))^2 (PAVA); temperature p' = sigmoid(logit(p)/T); Platt p' = sigmoid(a*logit(p) + b).
- **Maps to:** calibration, grading
- **Known reference / delta:** Extensive calibration work: FBQ-029, FBQ-152, FBQ-330, GH-008; Platt/isotonic/Beta/temperature all tested.
- **Impact / testability:** low / high
- **Notes:** Doc calls isotonic recommended for HBM post-hoc; MASTER found isotonic can hurt tail calibration OOS (FBQ-330), so validate.

### B05-19 — The Mathematics of Poker [306239095#48]
- **URL:** https://www.scribd.com/doc/306239095/The-Mathematics-of-Poker
- **Category:** prop_distribution | **Label:** **KNOWN** | source chunk(s): 32
- **Description:** Bayesian win-rate estimation from small samples and regression to the mean: with sparse hands, posterior win rate is pulled toward population levels; as sample grows, posterior converges to observed rate.
- **Formula (plain notation):** Posterior mean p_hat = (wins + alpha)/(n + alpha + beta); shrinkage weight n/(n + alpha + beta); regression-to-mean = shrink extreme observed rate toward prior mean.
- **Maps to:** prop distribution, alt-leg probability
- **Known reference / delta:** Empirical-Bayes Beta-binomial shrinkage well covered (FBQ-213, FBQ-257, FBQ-323; B02/S02).
- **Impact / testability:** low / high
- **Notes:** Poker text OCR-garbled; concept only.

### B05-20 — Bookmaker Profitability Through Odds [927587026#5]
- **URL:** https://www.scribd.com/document/927587026/Notes-250528-111358
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 35
- **Description:** Sharp-book price discovery hierarchy: sharp/market-making books release initial lines with lower vig and lower limits, accept sharp action, then refine lines; soft books copy refined prices. Sharp action acts as external validation.
- **Formula (plain notation):** Qualitative: initial line -> sharp-book adjustment with low vig/limit -> consensus line copies. No closed-form in chunk.
- **Maps to:** pricing_rule, entry timing
- **Known reference / delta:** Market efficiency, vig and sharp-vs-retail studies exist (FBQ-068, FBQ-144, FBQ-221, FBQ-011).
- **Impact / testability:** low / medium
- **Notes:** Supports treating Pinnacle-like sharp consensus as anchor; chunk is notes/reference.

### B05-21 — Egidi\_Modelling volleyball data (1) [1069805391#1]
- **URL:** https://www.scribd.com/document/1069805391/Egidi-Modelling-volleyball-data-1
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk(s): 45, 47
- **Description:** Top-down hierarchical sports model (volleyball): set outcome Bernoulli with logit driven by set abilities and home advantage; points of the set loser modeled by truncated negative binomial/binomial/Poisson conditioned on set result; log mean depends on whether team lost the set and point-ability difference; weakly informative priors and sum-to-zero constraints; AR(1) dynamic abilities as extension; zero-inflated count extension for deuce points.
- **Formula (plain notation):** W_g ~ Bernoulli(omega_g), logit(omega_g) = H_s + alpha_A - alpha_B; Y_g | W_g ~ NegBin(25, p_g) * I(Y_g <= 23) (or Bin/Pois); log gamma_g = mu + (1-W_g)*H_p + (beta_A - beta_B)*(1 - 2*W_g); alpha_t,beta_t ~ N(0,1); sum_t alpha_t = sum_t beta_t = 0.
- **Maps to:** prop distribution, alt-leg probability
- **Known reference / delta:** Hierarchical count/exposure models and AR(1) dynamic abilities exist (FBQ-054, FBQ-210, B02-08/S02-08); truncation is sport-specific variant.
- **Impact / testability:** low-medium / medium
- **Notes:** Right-truncated conditional count model; method transfers to capped/conditional props but volleyball is out of scope.

### B05-22 — Sharp Sports Betting PDF [1029114641#2]
- **URL:** https://www.scribd.com/document/1029114641/Sharp-Sports-Betting-PDF
- **Category:** sizing | **Label:** **KNOWN** | source chunk(s): 48
- **Description:** Bankroll basics: breakeven win percentage from American odds (-110 requires 52.38%); equal-win staking scales stake with odds (bet 110 to win 100 at -110, 160 at -160); flat staking differs from odds-scaled; avoid being barred.
- **Formula (plain notation):** breakeven p = 1/decimal_odds = (odds-1)/odds; stake for target win W = W/(decimal_odds - 1); at -110, p = 110/210 = 0.5238.
- **Maps to:** sizing
- **Known reference / delta:** B01-15 parlay payouts; Kelly/edge sizing (SLQ-002, GH-006, FBQ-199).
- **Impact / testability:** low / high
- **Notes:** Doc also states each-way/parlay basics and line-shopping; no new formula.

### B05-23 — What Happened Next? Using Deep Learning To Value Defensive Actions in Football Event-Data [704994999#11]
- **URL:** https://www.scribd.com/document/704994999/2106-01786
- **Category:** feature | **Label:** **PARTIAL** | source chunk(s): 49
- **Description:** Expected-threat defensive action value (xT/DAxT): action value equals change in expected-threat state value between consecutive events; defender score sums DAxT over defensive actions; validated against 2019 market value r=0.533; note possession adjustment because low-possession teams accumulate more defensive actions.
- **Formula (plain notation):** C(s_i,a_i) = xT(s_{i+1}) - xT(s_i); DefenderScore = sum_actions DAxT; possession-normalized per-90 version suggested; validation corr(score, market value) = 0.533 (p=3.37e-6).
- **Maps to:** feature, live cash-out
- **Known reference / delta:** EPA/state-value and live state features exist (FBQ-028, FBQ-548, FBQ-586/590; B01-29).
- **Impact / testability:** low / medium
- **Notes:** Soccer event data; possession normalization caveat.

### B05-24 — A Hierarchical Bayesian Model [352256118#2]
- **URL:** https://www.scribd.com/document/352256118/A-Hierarchical-Bayesian-Model
- **Category:** prop_distribution | **Label:** **KNOWN** | source chunk(s): 56
- **Description:** PyMC hierarchical goals model: log-linear attack/defence strengths with home effect; sum-to-zero constraint vs corner constraint; intercept captures away baseline; exchangeable team effects with Gamma precision hyperprior; implementation notes.
- **Formula (plain notation):** log(theta_home_g) = home + att_home + def_away; log(theta_away_g) = att_away + def_home; sum_t att_t = 0, sum_t def_t = 0; att_t ~ N(mu_att, tau_att); tau_att ~ Gamma(0.1,0.1).
- **Maps to:** prop distribution, alt-leg probability
- **Known reference / delta:** Soccer hierarchical models reviewed in B02/S02-08 and MASTER (FBQ-163 etc.; Baio & Blangiardo, Maher).
- **Impact / testability:** low / high
- **Notes:** Implementation tweaks only; PyMC/numpy note.

### B05-25 — Beating Bookies with Their Odds [376696761#0]
- **URL:** https://www.scribd.com/document/376696761/Beating-the-Bookies-With-Their-Own-Numbers-And-How-the-Online-Sports-Betting-Market-is-Rigged
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 61, 71
- **Description:** Odds-based mispricing exploitation (Kaunitz et al.): instead of building a forecasting model, use probability information implicit in bookmaker odds to find mispriced odds; profitable in 10-year closing-odds simulation, 6-month minute-by-minute odds, and 5-month real-money betting ($50 stakes, 6.2% return); bookmakers respond by limiting winning accounts ($1-$10 limits).
- **Formula (plain notation):** Concept: construct cross-book consensus/synthetic probability from many bookmakers' implied odds; when one bookmaker's implied probability deviates from consensus, flag mispricing and bet the consensus side at the outlier book. Exact formula not present in chunk (intro/conclusion only).
- **Maps to:** pricing_rule, alt-leg probability, line selection
- **Known reference / delta:** Real-vig consensus_main, sharp-vs-retail and vig studies exist (FBQ-144, FBQ-221, GH-013); cross-book outlier/consensus rule is a variant.
- **Impact / testability:** medium / high
- **Notes:** Chunks only contain abstract, intro and conclusion; method details not in batch. Caution: closing-odds simulation is not live execution; bookmaker limits are real friction.

### B05-26 — JP Morgan - The Wages of Sin Sports Betting.pdf [1107293593#17]
- **URL:** https://www.scribd.com/document/1107293593/JP-Morgan-The-Wages-of-Sin-Sports-Betting-pdf
- **Category:** pricing_rule | **Label:** **KNOWN** | source chunk(s): 63
- **Description:** Prediction-market structure facts: Kalshi market makers became professional after 2024 and retail takers lose; sports are the largest retail loss category; parlay share of NFL wagers rose from ~50% (2018) to 65-70% (2023); parlays deviate from fair prices and hold compounds; two profit routes: correct resolution or selling a position before resolution.
- **Formula (plain notation):** No closed form in chunk. Implied: parlay payout = product of leg decimal odds * (1 - parlay_hold), with hold > sum of single-leg holds; selling before resolution is sale at bid < fair continuation value.
- **Maps to:** pricing_rule, ladder construction, live cash-out
- **Known reference / delta:** Parlay payout/leg-count markup and hold studied (B01-15; FBQ-009, FBQ-062, FBQ-303); maker/taker and cash-out findings exist (FBQ-400, XRES-038, SLQ-073).
- **Impact / testability:** low / high
- **Notes:** Useful market-structure context; no implementable formula.

### B05-27 — Order Imbalance and Stock Returns Analysis [900689279#15]
- **URL:** https://www.scribd.com/document/900689279/Bachelor-Majorin-Justus-2022
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 69
- **Description:** Order imbalance and price pressure: contemporaneous share-based order imbalance positively predicts current returns; partly reverses on following days; effect strongest in smallest size tercile; consistent with liquidity-provider inventory/price-pressure story.
- **Formula (plain notation):** Return regression: r_t = a + b*OIB_t + sum_l c_l*r_{t-l} + controls, b > 0, lag reversal c_l < 0; OIB = (buy volume - sell volume)/(total volume).
- **Maps to:** maker adverse selection, pricing_rule, feature
- **Known reference / delta:** Order-flow/queue imbalance and adverse-selection microstructure studies exist (FBQ-400, XRES-010, XRES-037; quant podcast depth-imbalance extraction); this is equity evidence.
- **Impact / testability:** low / medium
- **Notes:** Could test quote-time order-book imbalance for short-horizon Kalshi price moves; no order-book depth in derived files currently.

### B05-28 — Overview of Game Theory Concepts [710373647#7]
- **URL:** https://www.scribd.com/document/710373647/Game-Theory-SOL
- **Category:** strategy | **Label:** **KNOWN** | source chunk(s): 77
- **Description:** Game theory basics: maximin/minimax pure strategies, saddle point = pure Nash equilibrium, mixed strategies implement randomized choices via linear program; going first can be a disadvantage; value bounds coincide at saddle point.
- **Formula (plain notation):** Row player: choose x in simplex maximizing min_j sum_i a_ij x_i; column player minimizes max_i; saddle point if max_x min_y = min_y max_x; mixed-strategy LP.
- **Maps to:** pricing_rule, strategy
- **Known reference / delta:** Textbook zero-sum game theory; minimax/robust sizing ideas exist.
- **Impact / testability:** low / high
- **Notes:** No sports/betting application in chunk.

### B05-29 — Overview of Market Making Models [880576889#4]
- **URL:** https://www.scribd.com/document/880576889/Market-Making-Models-VertoxQuant-1
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 78
- **Description:** Cartea-Jaimungal market-making model with alpha signal and inventory bound: quote at best bid/ask but do not quote both sides simultaneously; two binary controls l+ and l- decide whether to post bid and/or ask; trade arrivals are Poisson with baseline intensity theta plus up/down alpha components; price has Brownian part plus Poisson jumps with trade-size impact distribution F and limit-fill-probability distribution G.
- **Formula (plain notation):** Controls l+, l- in {0,1}; inventory |Q| <= Q_max; intensities theta + alpha_buy, theta + alpha_sell; dP_t = sigma dW_t + jump integrals over Poisson random measures (F impact, G fill probability); choose l+/- to maximize expected utility subject to inventory bound.
- **Maps to:** maker/RFQ spread, pricing_rule, sizing
- **Known reference / delta:** Avellaneda-Stoikov RFQ requote/sizing (GH-009), maker fill simulator (FBQ-400), maker-vs-taker (XRES-038). Single-sided quoting control is a variant.
- **Impact / testability:** low-medium / medium
- **Notes:** Could inform maker requote policy (quote only one side near inventory cap); no closed-form in chunk.

### B05-30 — Market Making Insights by Olivier Guéant [694645969#11]
- **URL:** https://www.scribd.com/document/694645969/slides-Market-Microstructure-2
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 79, 83
- **Description:** Market-making extensions: dealer-to-dealer hedging with impulse control/cointegrated assets, RFQ in addition to RFS, dark pool/LPB liquidity sources; Hawkes self-exciting order arrivals with exponential kernel (stays Markovian); Markov-modulated Poisson processes for a few liquidity states.
- **Formula (plain notation):** Hawkes intensity lambda(t) = mu + sum_{t_i < t} alpha*exp(-beta*(t - t_i)); Markov-modulated Poisson: lambda(t) = lambda_{state(t)}; state transitions Markov chain.
- **Maps to:** maker adverse selection, live cash-out, pricing_rule
- **Known reference / delta:** Hawkes quote-revision velocity tested (FBQ-665, branching 0.04-0.06); regime features exist (FBQ-362, FBQ-472).
- **Impact / testability:** low / medium
- **Notes:** Slides; conceptual extensions, no sports application.

### B05-31 — Football Match Results Modeling and Betting Insights [480840567#9]
- **URL:** https://www.scribd.com/document/480840567/MLITT-THESIS-pdf
- **Category:** prop_distribution | **Label:** **PARTIAL** | source chunk(s): 80
- **Description:** Ordered probit match-result model with time-varying team strengths: team-strength parameters change significantly within a season; tests normality, heteroskedasticity and structural stability; questions whether good results build morale or complacency.
- **Formula (plain notation):** P(Y <= j | x) = Phi(c_j - x'beta_t), j = home win/draw/away win; beta_t time-varying; structural-break and heteroskedasticity diagnostics.
- **Maps to:** prop distribution, feature
- **Known reference / delta:** AR(1) dynamic team abilities (B02-08/S02-08); drift/regime and motivation features studied (FBQ-163, FBQ-166, FBQ-702).
- **Impact / testability:** low / high
- **Notes:** Supports within-season drift; not a new estimator.

### B05-32 — Information, Prices and Efficiency in An Online Betting Market [1016072429#2]
- **URL:** https://www.scribd.com/document/1016072429/Information-Prices-and-Efficiency-in-an-Online-Betting-Market
- **Category:** calibration | **Label:** **NEW** | source chunk(s): 81
- **Description:** Bookmaker forecast-efficiency regression (Mincer-Zarnowitz style): inverse odds z_ij = 1/o_ij, implied probability = unobserved bookmaker belief p_ij + commission kappa_j; efficiency requires expected forecast error equal minus commission and no other information predicts error; regress error on home/away indicators, implied probability, match/time fixed effects and bookmaker intercepts to test draw bias and favourite-longshot bias.
- **Formula (plain notation):** z_ij = 1/o_ij = p_ij + kappa_j; epsilon_ij = y_ij - z_ij; epsilon_ij = beta_h*h_ij + beta_a*a_ij + beta_z*z_ij + phi_{t(ij)} + alpha_j + v_ij; H0: E[epsilon] = -kappa_j and E[v | h,a,z,phi,alpha] = 0; tests use least squares.
- **Maps to:** calibration, pricing_rule, validation
- **Known reference / delta:** No Mincer-Zarnowitz / bookmaker efficiency regression in MASTER (grep Mincer=0). De-vig methods and per-book Platt maps exist (XRES-006, GH-013) but not error-regression with outcome dummies and fixed effects.
- **Impact / testability:** medium / high
- **Notes:** English football online market, lower leagues; tests draw under-prediction and favourite-longshot bias. Transferable as a per-book bias/calibration feature on consensus_main panels.

### B05-33 — Analyzing Bad Finishing in Football [742921163#0]
- **URL:** https://www.scribd.com/document/742921163/Is-Good-and-Bad-Finishing-Contagious
- **Category:** feature | **Label:** **PARTIAL** | source chunk(s): 85
- **Description:** Finishing over/under-performance vs xG: goals minus xG per 90 (not cumulative) ranks profligacy; extreme over/under-performance regresses to mean (Haaland example: +7.35 goals / +0.24 per 90 last season, then reverted); suggests shrinking player finishing deltas.
- **Formula (plain notation):** finishing_delta_90 = 90*(goals - xG)/minutes; future_expected_goals = xG_future + lambda*delta_90 with 0 < lambda < 1 estimated walk-forward (regression to mean).
- **Maps to:** feature, prop distribution
- **Known reference / delta:** Market-implied mean and EB shrinkage exist (FBQ-213, FBQ-257); no finishing/xG delta feature in MASTER (grep finishing=0).
- **Impact / testability:** low-medium / medium
- **Notes:** Soccer; transferable to NHL/NBA shot-making or save% over/under-performance shrinkage.

### B05-34 — Overview of Market Making Models [880576889#2]
- **URL:** https://www.scribd.com/document/880576889/Market-Making-Models-VertoxQuant-1
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 92
- **Description:** Inventory-based market making (Ho-Stoll) and info-based models: specialist knows fair p*, quotes ask = p*+a and bid = p*-b, Poisson buy/sell arrivals decline with spread, maximizes expected utility of terminal wealth; spread widens with volatility, risk aversion, time horizon, trade size and inventory; quote mid skews with inventory. Doc also notes an Avellaneda-Stoikov crypto market maker was unprofitable before fees.
- **Formula (plain notation):** Bid-ask spread S = a + b = 2*(A + lambda*q); midquote m* = p* - beta*I; lambda = 0.5*sigma^2*Z*T (A monopolization, I inventory, Z risk aversion, T horizon, q trade size, sigma volatility).
- **Maps to:** maker/RFQ spread, pricing_rule, sizing
- **Known reference / delta:** Ho-Stoll spread/skew in B01-31; Avellaneda-Stoikov RFQ requote (GH-009); maker simulator/adverse selection (FBQ-400, XRES-037/038).
- **Impact / testability:** low-medium / medium
- **Notes:** Supports widening quotes with inventory/volatility; A-S negative pre-fee evidence matches MASTER maker results.

### B05-35 — Value Betting Strategies Explained [596435689#4]
- **URL:** https://www.scribd.com/document/596435689/Strategy-in-Value-Betting
- **Category:** sizing | **Label:** **KNOWN** | source chunk(s): 97
- **Description:** Fractional Kelly trade-off: full Kelly maximizes long-run growth but has the widest bankroll spread (e.g., 88%-117% of starting bankroll in example); 50% and 30% Kelly cut variance a lot and raise probability of finishing in profit at small mean cost.
- **Formula (plain notation):** General Kelly f* = (p*dec_odds - 1)/(dec_odds - 1) = (p*(b+1) - 1)/b with net odds b; fractional f = c*f*, c in {0.3, 0.5, 1}; growth g(f) = p*ln(1+b*f) + (1-p)*ln(1-f).
- **Maps to:** sizing
- **Known reference / delta:** Kelly and fractional-Kelly sizing (SLQ-002, GH-006, FBQ-199, FBQ-655).
- **Impact / testability:** low / high
- **Notes:** Simulation illustrative; no new edge.

### B05-36 — Market Microstructure [988687426#12]
- **URL:** https://www.scribd.com/document/988687426/Market-Microstructure
- **Category:** pricing_rule | **Label:** **PARTIAL** | source chunk(s): 98
- **Description:** Order-book allocation rules: price-time priority vs price/pro-rata matching where incoming market order is split across resting orders at the same price in proportion to order size; residual quantities stay on book; some markets derive execution price externally (midpoint).
- **Formula (plain notation):** Pro-rata allocation: alloc_i = Q * q_i / sum_j q_j for orders at the same price level; residual_i = q_i - alloc_i; price-time variant fills oldest first.
- **Maps to:** maker fill simulation, pricing_rule
- **Known reference / delta:** Maker fill simulator uses price-time ask-cross rule (FBQ-400); pro-rata allocation tested in reservation allocation contexts (MASTER line ~2065); queue priority discussed.
- **Impact / testability:** low / high
- **Notes:** Relevant only if venue uses pro-rata matching; Kalshi is price-time priority so small impact.

### B05-37 — Market Microstructure Tutorial Overview [72222520#3]
- **URL:** https://www.scribd.com/document/72222520/Micro-Structure-Tutorial
- **Category:** pricing_rule | **Label:** **KNOWN** | source chunk(s): 103
- **Description:** Glosten-Milgrom sequential-trade adverse-selection simulation: informed trader probability mu and noise buy/sell probability delta determine quote updates; bid = E[V|sell], ask = E[V|buy]; spreads decline over time as the market maker learns true value; price series is a martingale; order flow serially correlated; trade impact raises both bid and ask.
- **Formula (plain notation):** P(V=H | buy) = mu*1 / (mu*1 + (1-mu)*delta) (informed always buy; noise buys with prob delta); ask = P(H|buy)*V_H + (1-P(H|buy))*V_L; bid analog with sell; spread shrinks with history. Chunk eq (17) is OCR-mangled; standard GM form shown.
- **Maps to:** maker adverse selection, pricing_rule, grading
- **Known reference / delta:** Glosten-Milgrom and maker adverse selection (B01-30, FBQ-400, XRES-010, XRES-037).
- **Impact / testability:** low / high
- **Notes:** Simulation properties reinforce self-selection: fills occur when informed flow hits quotes; no new formula.

### B05-38 — Betfair Football Trading Strategies [198350451#1]
- **URL:** https://www.scribd.com/document/198350451/Short-Term-Betfair-Football-Trading-Modelling
- **Category:** live_cashout | **Label:** **NEW** | source chunk(s): 134
- **Description:** Empirical football goal-timing table: probability that a 0-0 score changes inside each 3-minute interval (2008-2011 data). Lowest change windows near 4-6 min (~2.4%) and 25-27 min (~4.0%); late intervals 88-90 min ~11.9%. Trading rule: open positions in low-hazard windows; if a goal is scored, hold about 20 more minutes because conditional chance of another goal within 20 minutes is ~36.4%; Under 2.5 price reverts after 20-30 goal-less minutes.
- **Formula (plain notation):** p_change(interval) = P(score changes in [t, t+3] | score 0-0); hold rule: continue position until t_entry + 20; table values min ~2.4% (4-6 min), max ~12.3% (22-24 min).
- **Maps to:** live cash-out, entry timing, grading
- **Known reference / delta:** No in-game event-hazard timing grid in MASTER (grep goal timing=0). Live cash-out DP states t=12/24/36 exist (FBQ-028) and 1H variance studies exist (FBQ-494, FBQ-627), but not empirical event-time hazard windows.
- **Impact / testability:** low-medium / medium
- **Notes:** Soccer Table 1/2 from 2008-2013 Betfair data; transfer requires event-timestamped play-by-play (NBA/NHL/NFL available) to build sport-specific hazard grids for live cash-out entry/exit timing.

## Chunk coverage (all 139 chunks read)

Chunks with no extractable item are listed with the reason. Every other chunk maps to one or more item IDs above. The JSON contains the same per-chunk coverage with URLs.

| Chunk | Doc ID | Title | Status | Items / reason |
|---|---|---|---|---|
| 0 | 1098830831#13 | Hierarchical\_Bayesian\_Modeling\_of\_Cross-League\_Per.pdf | extracted | items: B05-01 |
| 1 | 1095816330#0 | ssrn-7550440.pdf | extracted | items: B05-02 |
| 2 | 55975833#3 | Copula Functions in Risk Management | extracted | items: B05-03 |
| 3 | 55975833#5 | Copula Functions in Risk Management | extracted | items: B05-04 |
| 4 | 1078985102#11 | What if They Took the Shot - A Hierarchical Bayesian Framework for Counterfactual Expected Goals | extracted | items: B05-05 |
| 5 | 822083518#2 | Hierarchical Models in Bayesian Analysis | extracted | items: B05-06 |
| 6 | 371664882#36 | Bayesian Model Averaging Explained | extracted | items: B05-07 |
| 7 | 1101907389#13 | ML\_Day\_09.pdf | extracted | items: B05-08 |
| 8 | 1099552369#5 | Machine Learning for Soccer Match Result Prediction.pdf | no_extractable_item | literature review of soccer ML; pi-ratings/PageRank+XGBoost and Bayesian-network team form already KNOWN |
| 9 | 826092315#43 | Sports Analytics: Methodology & Evaluation Challenges | no_extractable_item | reference list only; no extractable formula |
| 10 | 934912657#5 | IPL Match Outcome Prediction Using ML | no_extractable_item | IPL XGBoost descriptive study; no transferable formula |
| 11 | 1056544946#10 | Baio & Blangiardo (2010) - Bayesian Hierarchical Model For The Prediction of Football Results | extracted | items: B05-09 |
| 12 | 1066791803#23 | Modeling Intransitivity in Pairwise Comparisons With Application To Baseball Data | extracted | items: B05-10 |
| 13 | 1066791803#4 | Modeling Intransitivity in Pairwise Comparisons With Application To Baseball Data | extracted | items: B05-10 |
| 14 | 1037685321#1 | Important Things Completed in Code Implementation | extracted | items: B05-11 |
| 15 | 1039316416#10 | Predictions of European Basketball Match | extracted | items: B05-12 |
| 16 | 1101120060#2 | 77039393.pdf | no_extractable_item | soccer scoring-model literature review (Poisson, Dixon-Coles, time-varying Poisson); covered by KNOWN Poisson items |
| 17 | 854868493#17 | RIS Communication Performance Analysis | extracted | items: B05-13 |
| 18 | 854868493#9 | RIS Communication Performance Analysis | extracted | items: B05-13 |
| 19 | 1070509002#12 | 2602.15673v1 | extracted | items: B05-14 |
| 20 | 1078984949#9 | A Machine Learning Approach for Player and Position Adjusted Expected Goals in Football (Soccer) | no_extractable_item | descriptive soccer xG comparison (GB vs logistic vs StatsBomb); no new formula |
| 21 | 786622242#2 | Bayesian Analysis of Test Cricket Batsmen | extracted | items: B05-15 |
| 22 | 822083518#4 | Hierarchical Models in Bayesian Analysis | extracted | items: B05-06 |
| 23 | 629678973#13 | Machine Learning in Sports Outcome Prediction | no_extractable_item | ML sports outcome literature review; no new formula |
| 24 | 850893250#8 | Machine Learning for Building Cost Optimization | no_extractable_item | building-cost PCA study (out of domain; PCA orthogonalization x*=Wx+b with WW^T=I textbook) |
| 25 | 629678973#6 | Machine Learning in Sports Outcome Prediction | no_extractable_item | ML sports outcome review; no new formula |
| 26 | 850893250#22 | Machine Learning for Building Cost Optimization | no_extractable_item | building-cost ML study (out of domain) |
| 27 | 1065260861#2 | Institutional Algorithmic Trading and Market Microstructure Framework | extracted | items: B05-16 |
| 28 | 414405327#8 | Maher 1982 Poisson Model for Soccer Scores | extracted | items: B05-17 |
| 29 | 1059902505#0 | Calibration | extracted | items: B05-18 |
| 30 | 927587026#15 | Bookmaker Profitability Through Odds | no_extractable_item | reference list for bookmaker profitability; no formula |
| 31 | 1078984949#6 | A Machine Learning Approach for Player and Position Adjusted Expected Goals in Football (Soccer) | no_extractable_item | descriptive player/position-adjusted xG paper; no new formula |
| 32 | 306239095#48 | The Mathematics of Poker | extracted | items: B05-19 |
| 33 | 209038938#0 | Copulas 함수의소개 | no_extractable_item | Korean copula lecture; duplicate textbook copula |
| 34 | 1057582670#1 | Barca Sports Analytics Summit PDF | no_extractable_item | OCR-garbled slide deck; no extractable formula |
| 35 | 927587026#5 | Bookmaker Profitability Through Odds | extracted | items: B05-20 |
| 36 | 237870822#1 | Copula-Based Pairs Trading Strategy | no_extractable_item | copula pairs-trading abstract; no formula |
| 37 | 1055615193#1 | Efficiency of Online Football Betting Markets | no_extractable_item | football betting market efficiency literature note; no formula |
| 38 | 911423083#4 | Liverpool Model: Data-Driven Sports Strategy | no_extractable_item | Liverpool model critique/commentary; no formula |
| 39 | 934912657#4 | IPL Match Outcome Prediction Using ML | no_extractable_item | IPL XGBoost methods; no transferable formula |
| 40 | 1076683694#8 | ssrn-2621373 | no_extractable_item | emerging-market liquidity microstructure summary; no formula |
| 41 | 346927681#3 | EPL Match Outcome Prediction Insights | no_extractable_item | EPL match prediction student report; no new formula |
| 42 | 1069618256#36 | ssrn-4633451 | no_extractable_item | equity option delta-hedging frequency model; out of domain |
| 43 | 959293313#0 | Cricket Match Outcome Prediction with XGBoost | no_extractable_item | cricket XGBoost; out of domain |
| 44 | 982366552#14 | Sports Analytics in the Big Data Era | no_extractable_item | sports analytics big-data commentary; no formula |
| 45 | 1069805391#1 | Egidi\_Modelling volleyball data (1) | extracted | items: B05-21 |
| 46 | 934912657#6 | IPL Match Outcome Prediction Using ML | no_extractable_item | IPL ML report; out of domain |
| 47 | 1069805391#0 | Egidi\_Modelling volleyball data (1) | extracted | items: B05-21 |
| 48 | 1029114641#2 | Sharp Sports Betting PDF | extracted | items: B05-22 |
| 49 | 704994999#11 | What Happened Next? Using Deep Learning To Value Defensive Actions in Football Event-Data | extracted | items: B05-23 |
| 50 | 941679382#6 | EPL Winner Predictions with Machine Learning | no_extractable_item | EPL season walk-forward accuracy table; walk-forward already standard |
| 51 | 1037517202#1 | Predicting IPL Match Outcomes Using Machine Learning Techniques | no_extractable_item | IPL prediction study; out of domain |
| 52 | 782086975#7 | Shots on Target vs Goals Scored Analysis | no_extractable_item | Pearson correlation shots-on-target vs goals; trivial/descriptive |
| 53 | 1042045192#22 | AnalysOfGambling - How Do Markets Work | no_extractable_item | gambling market discussion; no formula |
| 54 | 1098601551#4 | ()HierarchicalBayesian.pdf | no_extractable_item | cognitive sequence-learning trigram model; out of domain |
| 55 | 953918617#4 | American Options Pricing Techniques | no_extractable_item | American option numerical methods; already covered in B01-20/21/22 |
| 56 | 352256118#2 | A Hierarchical Bayesian Model | extracted | items: B05-24 |
| 57 | 855745417#0 | AI Models for Sports Prediction Analysis | no_extractable_item | rating systems vs ML intro; no formula |
| 58 | 1055781508#7 | Predicting Football Match Outcomes | no_extractable_item | football outcome sampling study; no new formula |
| 59 | 994119865#4 | Theefficacyof High Pickand Rollinrelationtothedefencesreactionanditseffectontheresultofthegame | no_extractable_item | pick-and-roll descriptive study; out of scope |
| 60 | 1059947896#2 | XGBoost in ML | no_extractable_item | XGBoost leaf weight/gain formula; already captured in B01-14 and MASTER GBDT |
| 61 | 376696761#0 | Beating Bookies with Their Odds | extracted | items: B05-25 |
| 62 | 703565802#2 | Machine Learning in Football Analysis | no_extractable_item | football ML methodology checklist; no formula |
| 63 | 1107293593#17 | JP Morgan - The Wages of Sin Sports Betting.pdf | extracted | items: B05-26 |
| 64 | 125626106#45 | Arbitrage & Algorthmic Trading | no_extractable_item | arbitrage algorithmic trading survey; no formula |
| 65 | 738727874#1 | FPL Performance Prediction Using XGBoost | no_extractable_item | FPL XGBoost; out of domain |
| 66 | 953918617#10 | American Options Pricing Techniques | no_extractable_item | American option analytical approximations; covered by B01-20/21/22 |
| 67 | 1104982443#1 | Lecture\_4.pdf | no_extractable_item | lecture logistic xG coefficients; no transferable new formula |
| 68 | 1072784408#1 | ML Project Abstract (2) | no_extractable_item | cricket ML project abstract; chronological split already standard |
| 69 | 900689279#15 | Order Imbalance and Stock Returns Analysis | extracted | items: B05-27 |
| 70 | 1104985057#2 | Lecture\_7.pdf | no_extractable_item | navigation/recommendation text only; no content |
| 71 | 363773318#15 | Beating Bookmakers with Odds Exploitation | extracted | items: B05-25 |
| 72 | 542103346#0 | Effective Pick and Roll Strategies | no_extractable_item | pick-and-roll coaching guide; out of scope |
| 73 | 1104105105#0 | Predicting\_outcome\_of\_sports\_competitions\_using\_poisson\_distribution (1).pdf | no_extractable_item | Poisson soccer/hockey prediction paper; standard Poisson already KNOWN |
| 74 | 980987052#3 | Expected Goals: Revolutionizing Soccer Analytics | no_extractable_item | xG explainer; no formula |
| 75 | 1076878440#9 | Math IA Final\_Saransh | no_extractable_item | student xG regression paper; small-sample descriptive |
| 76 | 1075110457#5 | Basketball Detailed Report | no_extractable_item | narrative basketball match report; no data/formula |
| 77 | 710373647#7 | Overview of Game Theory Concepts | extracted | items: B05-28 |
| 78 | 880576889#4 | Overview of Market Making Models | extracted | items: B05-29 |
| 79 | 694645969#11 | Market Making Insights by Olivier Guéant | extracted | items: B05-30 |
| 80 | 480840567#9 | Football Match Results Modeling and Betting Insights | extracted | items: B05-31 |
| 81 | 1016072429#2 | Information, Prices and Efficiency in An Online Betting Market | extracted | items: B05-32 |
| 82 | 740805982#42 | Investing in Sports Leagues: Trends & Insights | no_extractable_item | sports-league investing chart; no formula |
| 83 | 694645969#0 | Market Making Insights by Olivier Guéant | extracted | items: B05-30 |
| 84 | 118373683#2 | Lehman Brothers Listed Binary Options | no_extractable_item | Lehman binary options mechanics; standard binary payoffs KNOWN |
| 85 | 742921163#0 | Analyzing Bad Finishing in Football | extracted | items: B05-33 |
| 86 | 542103346#9 | Effective Pick and Roll Strategies | no_extractable_item | pick-and-roll drills; out of scope |
| 87 | 787039736#14 | Sports Betting Industry Overview | no_extractable_item | sports betting industry overview; no formula |
| 88 | 357939178#0 | The Mathematics of Poker Parte 2 | no_extractable_item | poker full-street game theory chapter; out of scope |
| 89 | 492421982#0 | PNR React Drill for Basketball Training | no_extractable_item | OCR-garbled basketball drill; no formula |
| 90 | 727227872#22 | Mastering Profitable Sports Betting | no_extractable_item | sports-betting limits commentary; no formula |
| 91 | 959282724#47 | Sentiment Bias in Tennis Betting Market | no_extractable_item | sentiment bias thesis references; no formula |
| 92 | 880576889#2 | Overview of Market Making Models | extracted | items: B05-34 |
| 93 | 934946478#17 | Dynamic Odds in Betting Strategy | no_extractable_item | price-equalisation screen-comparison method; no formula |
| 94 | 852547961#28 | Sportsbook Betting Rules Overview | no_extractable_item | OCR-garbled sportsbook rules; no extractable formula |
| 95 | 724884614#1 | Messi Performance Analysis and Replacement | no_extractable_item | player-similarity presentation; descriptive |
| 96 | 102628372#1 | Banc De Binary: A Comprehensive Guide | no_extractable_item | binary options intro; no formula |
| 97 | 596435689#4 | Value Betting Strategies Explained | extracted | items: B05-35 |
| 98 | 988687426#12 | Market Microstructure | extracted | items: B05-36 |
| 99 | 724884614#0 | Messi Performance Analysis and Replacement | no_extractable_item | player-similarity presentation; descriptive |
| 100 | 267265684#1 | Price Manipulation PM | no_extractable_item | prediction markets intro; no formula |
| 101 | 988687426#15 | Market Microstructure | no_extractable_item | market microstructure clearing/settlement; no formula |
| 102 | 1104982443#2 | Lecture\_4.pdf | no_extractable_item | navigation/recommendation text only; no content |
| 103 | 72222520#3 | Market Microstructure Tutorial Overview | extracted | items: B05-37 |
| 104 | 48364513#1 | Strategies for Defending Pick and Roll | no_extractable_item | pick-and-roll defense guide; out of scope |
| 105 | 356371202#8 | ABC of Matched Betting Terms | no_extractable_item | matched-betting glossary; no formula |
| 106 | 754534780#5 | Defensive Basketball Drills Guide | no_extractable_item | defensive drills; out of scope |
| 107 | 318305778#6 | A-Z Guide to Binary Options Trading | no_extractable_item | binary options guide; no formula |
| 108 | 906633313#1 | Bagging and Boosting Explained | no_extractable_item | bagging/boosting tutorial; already B01-12/B01-14 |
| 109 | 720206602#0 | History and Rules of Basketball | no_extractable_item | basketball history/rules; out of scope |
| 110 | 787039736#11 | Sports Betting Industry Overview | no_extractable_item | sports betting industry overview; no formula |
| 111 | 338351126#6 | Future of Binary Options Trading | no_extractable_item | Nadex binary booklet; no formula |
| 112 | 981658320#9 | Machine Learning for Football Predictions | no_extractable_item | OCR-garbled table; no readable formula |
| 113 | 891895856#17 | Betting Strategies for Profits | no_extractable_item | horse-racing ratings narrative; out of scope |
| 114 | 641694031#1 | Quotex Binary Trading Strategies Guide | no_extractable_item | Quotex binary patterns guide; no formula |
| 115 | 996114045#5 | Extended Essay | no_extractable_item | geometry of defensive positioning; out of scope |
| 116 | 365833853#9 | 10 Secrets of The Betting Exchanges: by James Baker | no_extractable_item | Betfair lay-all tutorial; no formula |
| 117 | 467007843#3 | FX Market Making: Inventory & Risk Management | no_extractable_item | OCR-garbled FX market-making text; no readable formula |
| 118 | 636664159#3 | Digital Options: Pricing and Greeks | no_extractable_item | navigation/recommendation text only; no content |
| 119 | 185904143#3 | Physics of Football Punting Analysis | no_extractable_item | punting physics; out of scope |
| 120 | 43468180#0 | Two Point Conversion Management Chart | no_extractable_item | two-point coaching decision chart; no betting/pricing formula |
| 121 | 848764737#1 | How to Read Sports Betting Odds | no_extractable_item | how-to-read-odds explainer; standard odds arithmetic KNOWN |
| 122 | 674529501#1 | Understanding Binary Options Basics | no_extractable_item | binary options basics; no formula |
| 123 | 1046997279#1 | Binary Options Sure Shot Patterns Guide | no_extractable_item | binary options pattern guide; no formula |
| 124 | 547121827#4 | Read and React Basketball Offense Guide | no_extractable_item | read-and-react offense guide; out of scope |
| 125 | 461604707#30 | High Frequency Market Making Model | no_extractable_item | OCR-garbled HF market-making paper; no readable formula |
| 126 | 896071445#2 | Understanding Binary Options Basics | no_extractable_item | binary options lesson; standard cash-or-nothing payoff KNOWN |
| 127 | 651716099#0 | Calculating xG from Shot Locations | no_extractable_item | soccer xG study; covered by B01-19 |
| 128 | 498470412#23 | (15590410 - Journal of Quantitative Analysis in Sports) Bayesian Statistics Meets Sports A Comprehensive Review | no_extractable_item | OCR-garbled reference list; no formula |
| 129 | 461604707#26 | High Frequency Market Making Model | no_extractable_item | OCR-garbled HF market-making paper; no readable formula |
| 130 | 1046997279#0 | Binary Options Sure Shot Patterns Guide | no_extractable_item | binary options pattern guide; no formula |
| 131 | 1046997279#3 | Binary Options Sure Shot Patterns Guide | no_extractable_item | binary options pattern guide; no formula |
| 132 | 651716099#9 | Calculating xG from Shot Locations | no_extractable_item | OCR-garbled logistic xG equation; soccer-specific, covered by B01-19 |
| 133 | 547121827#0 | Read and React Basketball Offense Guide | no_extractable_item | read-and-react guide; out of scope |
| 134 | 198350451#1 | Betfair Football Trading Strategies | extracted | items: B05-38 |
| 135 | 547121827#1 | Read and React Basketball Offense Guide | no_extractable_item | read-and-react guide; out of scope |
| 136 | 510849536#2 | Basketball Defense Terminologies Explained | no_extractable_item | basketball terminology; out of scope |
| 137 | 102235984#2 | Binary Options: Licensing and Business Models | no_extractable_item | binary options licensing; no formula |
| 138 | 1033162731#1 | US Sports Betting Apps Tested Scored and Ranked 1H25 | no_extractable_item | betting app rankings; no formula |
