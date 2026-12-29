#!/usr/bin/env python3
"""Build SCRIBD-B05 extraction deliverables (md + json) from hand-coded extraction of all 139 chunks."""
import json, re, os

ROOT = "/workspace/master-betting/research/freebuff_runs"
IDX = json.load(open(os.path.join(ROOT, "scribd_b05_index.json"), encoding="utf-8"))
# map chunk idx -> header info from the batch file (index json lacks url/title? it has them)
by_idx = {c["idx"]: c for c in IDX}

ITEMS = [
 dict(id="B05-01", chunks=[0], category="correlation",
  desc="Role-decoupled joint player-metric model: split multivariate rate/correlation structure into attacking+midfield and defensive blocks because forced cross-role correlations reflect team style, not player talent; highly zero-inflated low-frequency metrics violate linear symmetric joint-covariance assumptions. Posterior draws answer threshold queries P(metric >= X).",
  formula="Sigma_attmid and Sigma_def estimated separately; corr blocks shrunk (see B01-01 LKJ); exclusion rule: do not force correlation on structurally mutually exclusive metric pairs; threshold query = mean_draws 1[metric_draw >= x].",
  maps=["prop distribution","SGP/correlation","alt-leg probability"], label="PARTIAL",
  known_ref="Extends B01-01 (LKJ prior on cross-metric correlation) and hierarchical EB player models (FBQ-071, FBQ-257, FBQ-342).",
  impact="low-medium", testability="medium",
  notes="Doc reports ATT/MID KP-SCA association 0.81 vs DEF inter-metric 0.10-0.31; role pipelines preserve covariance coherence. Football metrics; transferable to same-player multi-stat bundles."),
 dict(id="B05-02", chunks=[1], category="validation",
  desc="Prospective test that separates genuine model edge from model miscalibration: an edge measured against current price is not evidence the price is wrong unless one conditions on the current price. Log live model forecasts before resolution; compare market pregame calibration vs model calibration; recalibration fixes scale but not ranking; test day-ahead edge on markets whose order book has not formed.",
  formula="Outcome regression controlling for price: y ~ a + b_model*logit(p_model) + b_market*logit(p_market) (or y ~ a + b_edge*(p_model - p_market) + b_market*p_market). Genuine edge requires b_model > 0 with the market price included; naive edge coefficient is omitted-variable biased. Also compare delta-Brier/log-loss and calibration slope of market vs model vs recalibrated model on shared events.",
  maps=["alt-leg probability","grading","validation"], label="NEW",
  known_ref="No conditional-on-price edge-vs-miscalibration test in MASTER (grep conditional on price=0, Mincer=0; single Polymarket mention is unrelated data gap). Related market-anchored residual models exist (FBQ-666 etc.) but not this audit.",
  impact="medium", testability="high",
  notes="Polymarket tennis Apr-Jun 2026: 5,498 resolved live ensemble forecasts; market calibrated before play, live ensembles not; clean rebuild restored calibration but ranked worse than market on 486 shared matches; day-ahead edge concentrated where order book not formed; no taker strategy has gross return significantly above zero."),
 dict(id="B05-03", chunks=[2], category="correlation",
  desc="Tail dependence coefficients for a bivariate copula: upper and lower limits measure asymptotic joint-extreme probability; Gaussian copula has zero tail dependence while t-copula has symmetric positive tail dependence.",
  formula="lambda_U = lim_{u->1-} P(V > u | U > u) = lim_{u->1-} [1 - 2u + C(u,u)]/(1-u); lambda_L = lim_{u->0+} C(u,u)/u; lambda in [0,1]; independence gives 0.",
  maps=["SGP/correlation"], label="KNOWN",
  known_ref="Copula tail dependence tested (FBQ-193, FBQ-287, FBQ-664; MASTER line ~2233 real tail dependence same-player only).",
  impact="low", testability="high", notes="Standard definition; elliptical copulas easy to simulate via Sklar."),
 dict(id="B05-04", chunks=[3], category="correlation",
  desc="Student-t copula analytic form and simulation: correlation matrix R with degrees of freedom nu; heavier joint tails than Gaussian; simulate multivariate t by normal vector scaled by sqrt(nu/chi2_nu).",
  formula="C(u,v) = t_{R,nu}(t_nu^{-1}(u), t_nu^{-1}(v)); simulate z ~ N(0,R), s ~ chi2_nu, y = z*sqrt(nu/s), u = t_nu(y).",
  maps=["SGP/correlation"], label="KNOWN",
  known_ref="Student-t copula tested (FBQ-193, FBQ-287, FBQ-664).",
  impact="low", testability="high", notes="nu<=2 gives undefined covariance; doc notes t-copula better for joint crashes."),
 dict(id="B05-05", chunks=[4], category="prop_distribution",
  desc="Counterfactual shot-quality model: XGBoost contextual goal-probability features plus hierarchical Bayesian latent player proficiency parameters; convergence diagnostics reported (R-hat, ESS, BFMI) and feature importance decomposition of shot geometry/obstruction.",
  formula="logit P(goal_i) = f_context(x_i) + u_player(i), u_player hierarchical; feature importance top terms: defenders in shot triangle 27.6%, distance 18.3%, angle 14.2%. Sampling diagnostics: R-hat < 1.1, bulk/tail ESS > 100, BFMI > 0.2.",
  maps=["prop distribution","feature"], label="PARTIAL",
  known_ref="Player/position-adjusted xG and hierarchical residual-over-market models exist (FBQ-001, FBQ-040, FBQ-206, FBQ-540); B01-19 same family. Soccer-specific.",
  impact="low", testability="low-medium", notes="MCMC diagnostics are standard practice; only transferable piece is latent-player adjustment on shot/event conversion."),
 dict(id="B05-06", chunks=[5,22], category="prop_distribution",
  desc="Hierarchical normal model posterior factorization with conjugate Normal-InvGamma prior; conditional conjugacy gives closed-form conditionals and simulation from marginal posterior of hyperparameters.",
  formula="p(theta,mu,tau2 | y) = prod_i p(theta_i | y_i, mu, tau2) * p(mu | y, tau2) * p(tau2 | y); mu | y,tau2 ~ N(ybar, (sigma^2+tau^2)/k); (sigma^2+tau^2) | y ~ InvGamma(k-3/2, (k-1)s^2/2); draw y* via theta_draw then likelihood.",
  maps=["prop distribution","calibration"], label="KNOWN",
  known_ref="Standard hierarchical EB models (FBQ-071, FBQ-213, FBQ-257, FBQ-342).",
  impact="low", testability="high", notes="Textbook derivation; posterior simulation recipe only."),
 dict(id="B05-07", chunks=[6], category="validation",
  desc="Bayesian model averaging inference by reversible-jump MCMC and stochastic search variable selection (SSVS): accept model move M->M* using marginal likelihood times prior ratio; SSVS Gibbs gives full conditional variable-inclusion probabilities; orthogonal designs give i.i.d. posterior model draws.",
  formula="alpha(M->M*) = min(1, [f(Y|M*)P(M*)]/[f(Y|M)P(M)]) = min(1, P(M*|Y)/P(M|Y)); SSVS: sample indicator gamma_j from its full conditional given Y and other indicators.",
  maps=["validation","model selection"], label="PARTIAL",
  known_ref="B01-07 BMA prior calibration; model stacking FBQ-220. This chunk adds RJMCMC/SSVS sampler details, not a new pricing idea.",
  impact="low", testability="medium", notes="Not useful for fixed-design GBDT anchors; mostly model-selection theory."),
 dict(id="B05-08", chunks=[7], category="ml_model",
  desc="Ensemble Q&A: bagging trains independent trees, boosting sequentially; equal-correlation ensemble variance has a correlation-dependent lower limit; stacking leakage from in-sample base predictions is a common overfitting cause; OOB error from omitted bootstrap observations.",
  formula="Var(ensemble) = rho*sigma^2 + (1-rho)*sigma^2/B (implied lower bound as B grows); P(obs omitted from bootstrap) = (1-1/n)^n -> e^{-1} ~ 0.368; OOB error = error on omitted observations.",
  maps=["ml_model"], label="KNOWN",
  known_ref="Bagging/boosting and stacking already covered (B01-12, B01-14, FBQ-220).",
  impact="low", testability="high", notes="Q&A format; confirms OOF-only stacking requirement."),
 dict(id="B05-09", chunks=[11], category="prop_distribution",
  desc="Baio & Blangiardo mixture prior for team strength: each team's attack and defence rating is drawn from one of three latent table-tier components via a team-specific Dirichlet mixture weight; group means are truncated normals (bottom: negative attack / positive defence; middle: zero; top: positive attack / negative defence); Student-t(4) components; sum-to-zero constraint on strengths.",
  formula="grp_att[t] ~ Categorical(p_att[t,1:3]); grp_def[t] ~ Categorical(p_def[t,1:3]); att_t ~ t_4(mu_att[grp], tau_att[grp]); def_t ~ t_4(mu_def[grp], tau_def[grp]); mu_att[1] in [-3,0], mu_att[2]=0, mu_att[3] in [0,3]; mu_def mirrored; p_att[t,] ~ Dirichlet(prior_t); att*_t = att_t - mean(att); def*_t = def_t - mean(def).",
  maps=["prop distribution","feature","alt-leg probability"], label="NEW",
  known_ref="No tier-mixture prior in MASTER (grep mixture prior=0). Hierarchical Gaussian/EB team models exist (FBQ-163, FBQ-166, B02-08/S02-03) but not this 3-group mixture prior.",
  impact="medium", testability="high",
  notes="WinBUGS code in chunk; prior on group memberships allows early-season teams to borrow strength from a tier rather than league mean. Football; transferable to NBA/NHL/NFL/NCAAB team strength (conference/tier prior)."),
 dict(id="B05-10", chunks=[12,13], category="feature",
  desc="Intransitive Bradley-Terry (ICBT) pairwise win model with home advantage: outcome probability depends on skill difference plus pairwise intransitivity terms; Bayesian hierarchical fit with RJMCMC; out-of-sample better than Bradley-Terry over nine MLB seasons. Blade-chest model gives a bilinear latent-style intransitivity form; draw extensions via ordered logit or a third 'draw' pseudo-team.",
  formula="p_ik = 1/(1+exp(-(theta_ik + gamma + r_i - r_k))), p_ki = 1-p_ik; gamma = common home edge; blade-chest variant logit(p_ij) = ||b_j - c_i||_2^2 - ||b_i - c_j||_2^2 + r_i - r_j (inner-product variant b_i.c_j - b_j.c_i + r_i - r_j).",
  maps=["feature","alt-leg probability","live cash-out"], label="NEW",
  known_ref="No intransitivity/Bradley-Terry pairwise model in MASTER (grep=0). Team-strength matchups exist (FBQ-166, FBQ-601) but not pairwise interaction matrix.",
  impact="low-medium", testability="high",
  notes="Could add matchup-specific features for team totals/spreads/win-prob; intransitivity may be small in NBA but testable on multi-season game logs."),
 dict(id="B05-11", chunks=[14], category="feature",
  desc="Injury-risk pipeline: recall-prioritized threshold tuning instead of default 0.5 (scan 0.05-0.95; rank by recall, then F2, then accuracy), risk-adjusted player selection score combining predicted availability with injury-risk penalty, and honest reporting of low-R2 availability proxy.",
  formula="SelectionScore = NormalizedAvailabilityPred * (1 - InjuryRiskPred); t* = argmax_t (Recall(t), F2(t), Acc(t)); F_beta = (1+beta^2)*Precision*Recall/(beta^2*Precision + Recall) with beta=2 for F2.",
  maps=["feature","ladder construction","sizing"], label="PARTIAL",
  known_ref="Minutes/availability hazard and injury/lineup lag models exist (FBQ-092, FBQ-114, GH-011, injury_lineup_lag_study); composite availability x (1-risk) score and recall-first threshold are variants.",
  impact="medium", testability="high",
  notes="False-negative asymmetry: missed injury-risk player is costlier than false positive. Availability regression R2 ~0.016 in doc, so call it a proxy, not a strong predictor."),
 dict(id="B05-12", chunks=[15], category="feature",
  desc="European basketball feature engineering: tournament-specific features (win %, point difference, Elo diff) updated dynamically after each game-day over trailing 365 days, plus phase dummies; min-max normalize all arithmetic features within each tournament to [0,1] instead of z-scores; report importance frequency across many models to handle multiplicity.",
  formula="x_scaled = (x - min(x))/(max(x) - min(x)) within tournament; z = (x - mean)/sd as alternative; feature importance frequency = (#models where variable selected)/(#models).",
  maps=["feature"], label="PARTIAL",
  known_ref="Team/league strength features and regime/phase indicators exist; normalization is standard preprocessing.",
  impact="low", testability="medium", notes="Doc says min-max outperformed z-scores for their tree/kNN models; no evidence this transfers to calibrated probability models."),
 dict(id="B05-13", chunks=[17,18], category="correlation",
  desc="Copula family closed forms used in a nonlinear-dependence comparison (Clayton, Frank, Gumbel, FGM, Gaussian, Student-t); Archimedean forms allow asymmetric tail dependence.",
  formula="Clayton (bivariate): C(u,v) = (u^{-theta} + v^{-theta} - 1)^{-1/theta}, theta>0, lower-tail dependence; Frank: C(u,v) = -theta^{-1} log(1 + (e^{-theta u}-1)(e^{-theta v}-1)/(e^{-theta}-1)), symmetric; Gumbel: C = exp(-[(-ln u)^theta + (-ln v)^theta]^{1/theta}), upper-tail.",
  maps=["SGP/correlation"], label="KNOWN",
  known_ref="Copula families already compared (FBQ-287, FBQ-435, FBQ-664; B01-05/B01-11/B01-34).",
  impact="low", testability="high", notes="Communications-RIS application; formulas are standard."),
 dict(id="B05-14", chunks=[19], category="prop_distribution",
  desc="Simulation-based ex-ante season inference: simulate remaining fixtures from first-half xG rates to get average predicted rank and title/top-4/relegation probabilities; mid-table teams show highest rank variability, top/bottom lowest; realized champion can be a tail outcome of a calibrated simulation.",
  formula="For each Monte Carlo draw s: sample future match goals from team xG rates, recompute table; report mean_s(rank_s), P(rank <= k) = share of draws; report rank SD by team tier.",
  maps=["prop distribution","grading","live cash-out"], label="PARTIAL",
  known_ref="Monte Carlo joint outcomes and live simulation exist; season-rank simulation is a presentation variant.",
  impact="low-medium", testability="medium", notes="Encourages reporting full distribution, not point forecasts; soccer league context."),
 dict(id="B05-15", chunks=[21], category="prop_distribution",
  desc="Bayesian parametric hazard with a single change-point for player scoring rate: smooth transition between an 'initial' and an 'eye-in' state rather than sudden jumps; priors constrain parameters to reflect sport knowledge.",
  formula="h(s) = h_eyein + (h_initial - h_eyein) * g(s - s*, width) with monotone transition g around change-point s*; likelihood product over innings of h(s) vs survival; Bayesian priors on h's, s*, width.",
  maps=["prop distribution","live cash-out"], label="PARTIAL",
  known_ref="Bayesian online change-point detection on minutes/usage exists (FBQ-067); hazard models widely used (MASTER hazard=64). This is a smooth change-point hazard variant.",
  impact="low", testability="medium", notes="Cricket batting; transferable to player role/usage ramps after return."),
 dict(id="B05-16", chunks=[27], category="pricing_rule",
  desc="Cointegrated pairs/relative-value framework: stationary spread of two assets with Kalman-updated hedge ratio; Ornstein-Uhlenbeck spread with mean-reversion speed theta, equilibrium mu and diffusion sigma; half-life = ln(2)/theta; trade when spread z-score crosses +/-2 and exit at z=0; multi-venue allocation.",
  formula="S_t = Y_t - beta*X_t - alpha ~ I(0); dS_t = theta*(mu - S_t)dt + sigma*dW_t; half-life = ln(2)/theta; Z_t = (S_t - mu)/sigma_S; enter if |Z| >= 2.0, exit at 0.",
  maps=["pricing_rule","feature","maker adverse selection"], label="PARTIAL",
  known_ref="Cross-venue basis / internal arbitrage tested (FBQ-670) and CLV/dispersion features exist; OU z-score reversion rule not directly in MASTER (grep Ornstein=0).",
  impact="low-medium", testability="medium",
  notes="Equity pairs trading; possible transfer: Kalshi ask minus real-vig consensus fair as spread, enter when z-score extreme, exit at 0. But taker ROI already negative in FBQ-670."),
 dict(id="B05-17", chunks=[28], category="prop_distribution",
  desc="Maher (1982) score model: independent Poisson with team attack/defence means; observed score differences show dependence so bivariate Poisson with shared component is used; estimated home-away score correlation about 0.2.",
  formula="Y_h = X_h + C, Y_a = X_a + C with independent Poissons; Cov = lambda_C; Corr = lambda_C / sqrt((lambda_h+lambda_C)(lambda_a+lambda_C)) ~ 0.2.",
  maps=["prop distribution","SGP/correlation"], label="KNOWN",
  known_ref="Bivariate Poisson / shared-component model tested (FBQ-385; B01-44; B05-17).",
  impact="low", testability="high", notes="Home/away attack strengths same across venues in doc; independence adequate marginally, bivariate needed for score differences."),
 dict(id="B05-18", chunks=[29], category="calibration",
  desc="Calibration toolkit for probabilistic models: perfect calibration is P(y=1|p)=p; reliability diagram and ECE; HBM shrinkage is native calibration but can underfit with sparse data; post-hoc isotonic regression (monotone PAVA, separate from training loop), temperature scaling on log-odds, Platt scaling (1D logistic).",
  formula="ECE = sum_b (n_b/N)*|acc_b - conf_b|; isotonic f = argmin_f monotone sum_i (y_i - f(p_i))^2 (PAVA); temperature p' = sigmoid(logit(p)/T); Platt p' = sigmoid(a*logit(p) + b).",
  maps=["calibration","grading"], label="KNOWN",
  known_ref="Extensive calibration work: FBQ-029, FBQ-152, FBQ-330, GH-008; Platt/isotonic/Beta/temperature all tested.",
  impact="low", testability="high", notes="Doc calls isotonic recommended for HBM post-hoc; MASTER found isotonic can hurt tail calibration OOS (FBQ-330), so validate."),
 dict(id="B05-19", chunks=[32], category="prop_distribution",
  desc="Bayesian win-rate estimation from small samples and regression to the mean: with sparse hands, posterior win rate is pulled toward population levels; as sample grows, posterior converges to observed rate.",
  formula="Posterior mean p_hat = (wins + alpha)/(n + alpha + beta); shrinkage weight n/(n + alpha + beta); regression-to-mean = shrink extreme observed rate toward prior mean.",
  maps=["prop distribution","alt-leg probability"], label="KNOWN",
  known_ref="Empirical-Bayes Beta-binomial shrinkage well covered (FBQ-213, FBQ-257, FBQ-323; B02/S02).",
  impact="low", testability="high", notes="Poker text OCR-garbled; concept only."),
 dict(id="B05-20", chunks=[35], category="pricing_rule",
  desc="Sharp-book price discovery hierarchy: sharp/market-making books release initial lines with lower vig and lower limits, accept sharp action, then refine lines; soft books copy refined prices. Sharp action acts as external validation.",
  formula="Qualitative: initial line -> sharp-book adjustment with low vig/limit -> consensus line copies. No closed-form in chunk.",
  maps=["pricing_rule","entry timing"], label="PARTIAL",
  known_ref="Market efficiency, vig and sharp-vs-retail studies exist (FBQ-068, FBQ-144, FBQ-221, FBQ-011).",
  impact="low", testability="medium", notes="Supports treating Pinnacle-like sharp consensus as anchor; chunk is notes/reference."),
 dict(id="B05-21", chunks=[45,47], category="prop_distribution",
  desc="Top-down hierarchical sports model (volleyball): set outcome Bernoulli with logit driven by set abilities and home advantage; points of the set loser modeled by truncated negative binomial/binomial/Poisson conditioned on set result; log mean depends on whether team lost the set and point-ability difference; weakly informative priors and sum-to-zero constraints; AR(1) dynamic abilities as extension; zero-inflated count extension for deuce points.",
  formula="W_g ~ Bernoulli(omega_g), logit(omega_g) = H_s + alpha_A - alpha_B; Y_g | W_g ~ NegBin(25, p_g) * I(Y_g <= 23) (or Bin/Pois); log gamma_g = mu + (1-W_g)*H_p + (beta_A - beta_B)*(1 - 2*W_g); alpha_t,beta_t ~ N(0,1); sum_t alpha_t = sum_t beta_t = 0.",
  maps=["prop distribution","alt-leg probability"], label="PARTIAL",
  known_ref="Hierarchical count/exposure models and AR(1) dynamic abilities exist (FBQ-054, FBQ-210, B02-08/S02-08); truncation is sport-specific variant.",
  impact="low-medium", testability="medium", notes="Right-truncated conditional count model; method transfers to capped/conditional props but volleyball is out of scope."),
 dict(id="B05-22", chunks=[48], category="sizing",
  desc="Bankroll basics: breakeven win percentage from American odds (-110 requires 52.38%); equal-win staking scales stake with odds (bet 110 to win 100 at -110, 160 at -160); flat staking differs from odds-scaled; avoid being barred.",
  formula="breakeven p = 1/decimal_odds = (odds-1)/odds; stake for target win W = W/(decimal_odds - 1); at -110, p = 110/210 = 0.5238.",
  maps=["sizing"], label="KNOWN",
  known_ref="B01-15 parlay payouts; Kelly/edge sizing (SLQ-002, GH-006, FBQ-199).",
  impact="low", testability="high", notes="Doc also states each-way/parlay basics and line-shopping; no new formula."),
 dict(id="B05-23", chunks=[49], category="feature",
  desc="Expected-threat defensive action value (xT/DAxT): action value equals change in expected-threat state value between consecutive events; defender score sums DAxT over defensive actions; validated against 2019 market value r=0.533; note possession adjustment because low-possession teams accumulate more defensive actions.",
  formula="C(s_i,a_i) = xT(s_{i+1}) - xT(s_i); DefenderScore = sum_actions DAxT; possession-normalized per-90 version suggested; validation corr(score, market value) = 0.533 (p=3.37e-6).",
  maps=["feature","live cash-out"], label="PARTIAL",
  known_ref="EPA/state-value and live state features exist (FBQ-028, FBQ-548, FBQ-586/590; B01-29).",
  impact="low", testability="medium", notes="Soccer event data; possession normalization caveat."),
 dict(id="B05-24", chunks=[56], category="prop_distribution",
  desc="PyMC hierarchical goals model: log-linear attack/defence strengths with home effect; sum-to-zero constraint vs corner constraint; intercept captures away baseline; exchangeable team effects with Gamma precision hyperprior; implementation notes.",
  formula="log(theta_home_g) = home + att_home + def_away; log(theta_away_g) = att_away + def_home; sum_t att_t = 0, sum_t def_t = 0; att_t ~ N(mu_att, tau_att); tau_att ~ Gamma(0.1,0.1).",
  maps=["prop distribution","alt-leg probability"], label="KNOWN",
  known_ref="Soccer hierarchical models reviewed in B02/S02-08 and MASTER (FBQ-163 etc.; Baio & Blangiardo, Maher).",
  impact="low", testability="high", notes="Implementation tweaks only; PyMC/numpy note."),
 dict(id="B05-25", chunks=[61,71], category="pricing_rule",
  desc="Odds-based mispricing exploitation (Kaunitz et al.): instead of building a forecasting model, use probability information implicit in bookmaker odds to find mispriced odds; profitable in 10-year closing-odds simulation, 6-month minute-by-minute odds, and 5-month real-money betting ($50 stakes, 6.2% return); bookmakers respond by limiting winning accounts ($1-$10 limits).",
  formula="Concept: construct cross-book consensus/synthetic probability from many bookmakers' implied odds; when one bookmaker's implied probability deviates from consensus, flag mispricing and bet the consensus side at the outlier book. Exact formula not present in chunk (intro/conclusion only).",
  maps=["pricing_rule","alt-leg probability","line selection"], label="PARTIAL",
  known_ref="Real-vig consensus_main, sharp-vs-retail and vig studies exist (FBQ-144, FBQ-221, GH-013); cross-book outlier/consensus rule is a variant.",
  impact="medium", testability="high", notes="Chunks only contain abstract, intro and conclusion; method details not in batch. Caution: closing-odds simulation is not live execution; bookmaker limits are real friction."),
 dict(id="B05-26", chunks=[63], category="pricing_rule",
  desc="Prediction-market structure facts: Kalshi market makers became professional after 2024 and retail takers lose; sports are the largest retail loss category; parlay share of NFL wagers rose from ~50% (2018) to 65-70% (2023); parlays deviate from fair prices and hold compounds; two profit routes: correct resolution or selling a position before resolution.",
  formula="No closed form in chunk. Implied: parlay payout = product of leg decimal odds * (1 - parlay_hold), with hold > sum of single-leg holds; selling before resolution is sale at bid < fair continuation value.",
  maps=["pricing_rule","ladder construction","live cash-out"], label="KNOWN",
  known_ref="Parlay payout/leg-count markup and hold studied (B01-15; FBQ-009, FBQ-062, FBQ-303); maker/taker and cash-out findings exist (FBQ-400, XRES-038, SLQ-073).",
  impact="low", testability="high", notes="Useful market-structure context; no implementable formula."),
 dict(id="B05-27", chunks=[69], category="pricing_rule",
  desc="Order imbalance and price pressure: contemporaneous share-based order imbalance positively predicts current returns; partly reverses on following days; effect strongest in smallest size tercile; consistent with liquidity-provider inventory/price-pressure story.",
  formula="Return regression: r_t = a + b*OIB_t + sum_l c_l*r_{t-l} + controls, b > 0, lag reversal c_l < 0; OIB = (buy volume - sell volume)/(total volume).",
  maps=["maker adverse selection","pricing_rule","feature"], label="PARTIAL",
  known_ref="Order-flow/queue imbalance and adverse-selection microstructure studies exist (FBQ-400, XRES-010, XRES-037; quant podcast depth-imbalance extraction); this is equity evidence.",
  impact="low", testability="medium", notes="Could test quote-time order-book imbalance for short-horizon Kalshi price moves; no order-book depth in derived files currently."),
 dict(id="B05-28", chunks=[77], category="strategy",
  desc="Game theory basics: maximin/minimax pure strategies, saddle point = pure Nash equilibrium, mixed strategies implement randomized choices via linear program; going first can be a disadvantage; value bounds coincide at saddle point.",
  formula="Row player: choose x in simplex maximizing min_j sum_i a_ij x_i; column player minimizes max_i; saddle point if max_x min_y = min_y max_x; mixed-strategy LP.",
  maps=["pricing_rule","strategy"], label="KNOWN",
  known_ref="Textbook zero-sum game theory; minimax/robust sizing ideas exist.",
  impact="low", testability="high", notes="No sports/betting application in chunk."),
 dict(id="B05-29", chunks=[78], category="pricing_rule",
  desc="Cartea-Jaimungal market-making model with alpha signal and inventory bound: quote at best bid/ask but do not quote both sides simultaneously; two binary controls l+ and l- decide whether to post bid and/or ask; trade arrivals are Poisson with baseline intensity theta plus up/down alpha components; price has Brownian part plus Poisson jumps with trade-size impact distribution F and limit-fill-probability distribution G.",
  formula="Controls l+, l- in {0,1}; inventory |Q| <= Q_max; intensities theta + alpha_buy, theta + alpha_sell; dP_t = sigma dW_t + jump integrals over Poisson random measures (F impact, G fill probability); choose l+/- to maximize expected utility subject to inventory bound.",
  maps=["maker/RFQ spread","pricing_rule","sizing"], label="PARTIAL",
  known_ref="Avellaneda-Stoikov RFQ requote/sizing (GH-009), maker fill simulator (FBQ-400), maker-vs-taker (XRES-038). Single-sided quoting control is a variant.",
  impact="low-medium", testability="medium", notes="Could inform maker requote policy (quote only one side near inventory cap); no closed-form in chunk."),
 dict(id="B05-30", chunks=[79,83], category="pricing_rule",
  desc="Market-making extensions: dealer-to-dealer hedging with impulse control/cointegrated assets, RFQ in addition to RFS, dark pool/LPB liquidity sources; Hawkes self-exciting order arrivals with exponential kernel (stays Markovian); Markov-modulated Poisson processes for a few liquidity states.",
  formula="Hawkes intensity lambda(t) = mu + sum_{t_i < t} alpha*exp(-beta*(t - t_i)); Markov-modulated Poisson: lambda(t) = lambda_{state(t)}; state transitions Markov chain.",
  maps=["maker adverse selection","live cash-out","pricing_rule"], label="PARTIAL",
  known_ref="Hawkes quote-revision velocity tested (FBQ-665, branching 0.04-0.06); regime features exist (FBQ-362, FBQ-472).",
  impact="low", testability="medium", notes="Slides; conceptual extensions, no sports application."),
 dict(id="B05-31", chunks=[80], category="prop_distribution",
  desc="Ordered probit match-result model with time-varying team strengths: team-strength parameters change significantly within a season; tests normality, heteroskedasticity and structural stability; questions whether good results build morale or complacency.",
  formula="P(Y <= j | x) = Phi(c_j - x'beta_t), j = home win/draw/away win; beta_t time-varying; structural-break and heteroskedasticity diagnostics.",
  maps=["prop distribution","feature"], label="PARTIAL",
  known_ref="AR(1) dynamic team abilities (B02-08/S02-08); drift/regime and motivation features studied (FBQ-163, FBQ-166, FBQ-702).",
  impact="low", testability="high", notes="Supports within-season drift; not a new estimator."),
 dict(id="B05-32", chunks=[81], category="calibration",
  desc="Bookmaker forecast-efficiency regression (Mincer-Zarnowitz style): inverse odds z_ij = 1/o_ij, implied probability = unobserved bookmaker belief p_ij + commission kappa_j; efficiency requires expected forecast error equal minus commission and no other information predicts error; regress error on home/away indicators, implied probability, match/time fixed effects and bookmaker intercepts to test draw bias and favourite-longshot bias.",
  formula="z_ij = 1/o_ij = p_ij + kappa_j; epsilon_ij = y_ij - z_ij; epsilon_ij = beta_h*h_ij + beta_a*a_ij + beta_z*z_ij + phi_{t(ij)} + alpha_j + v_ij; H0: E[epsilon] = -kappa_j and E[v | h,a,z,phi,alpha] = 0; tests use least squares.",
  maps=["calibration","pricing_rule","validation"], label="NEW",
  known_ref="No Mincer-Zarnowitz / bookmaker efficiency regression in MASTER (grep Mincer=0). De-vig methods and per-book Platt maps exist (XRES-006, GH-013) but not error-regression with outcome dummies and fixed effects.",
  impact="medium", testability="high",
  notes="English football online market, lower leagues; tests draw under-prediction and favourite-longshot bias. Transferable as a per-book bias/calibration feature on consensus_main panels."),
 dict(id="B05-33", chunks=[85], category="feature",
  desc="Finishing over/under-performance vs xG: goals minus xG per 90 (not cumulative) ranks profligacy; extreme over/under-performance regresses to mean (Haaland example: +7.35 goals / +0.24 per 90 last season, then reverted); suggests shrinking player finishing deltas.",
  formula="finishing_delta_90 = 90*(goals - xG)/minutes; future_expected_goals = xG_future + lambda*delta_90 with 0 < lambda < 1 estimated walk-forward (regression to mean).",
  maps=["feature","prop distribution"], label="PARTIAL",
  known_ref="Market-implied mean and EB shrinkage exist (FBQ-213, FBQ-257); no finishing/xG delta feature in MASTER (grep finishing=0).",
  impact="low-medium", testability="medium", notes="Soccer; transferable to NHL/NBA shot-making or save% over/under-performance shrinkage."),
 dict(id="B05-34", chunks=[92], category="pricing_rule",
  desc="Inventory-based market making (Ho-Stoll) and info-based models: specialist knows fair p*, quotes ask = p*+a and bid = p*-b, Poisson buy/sell arrivals decline with spread, maximizes expected utility of terminal wealth; spread widens with volatility, risk aversion, time horizon, trade size and inventory; quote mid skews with inventory. Doc also notes an Avellaneda-Stoikov crypto market maker was unprofitable before fees.",
  formula="Bid-ask spread S = a + b = 2*(A + lambda*q); midquote m* = p* - beta*I; lambda = 0.5*sigma^2*Z*T (A monopolization, I inventory, Z risk aversion, T horizon, q trade size, sigma volatility).",
  maps=["maker/RFQ spread","pricing_rule","sizing"], label="PARTIAL",
  known_ref="Ho-Stoll spread/skew in B01-31; Avellaneda-Stoikov RFQ requote (GH-009); maker simulator/adverse selection (FBQ-400, XRES-037/038).",
  impact="low-medium", testability="medium", notes="Supports widening quotes with inventory/volatility; A-S negative pre-fee evidence matches MASTER maker results."),
 dict(id="B05-35", chunks=[97], category="sizing",
  desc="Fractional Kelly trade-off: full Kelly maximizes long-run growth but has the widest bankroll spread (e.g., 88%-117% of starting bankroll in example); 50% and 30% Kelly cut variance a lot and raise probability of finishing in profit at small mean cost.",
  formula="General Kelly f* = (p*dec_odds - 1)/(dec_odds - 1) = (p*(b+1) - 1)/b with net odds b; fractional f = c*f*, c in {0.3, 0.5, 1}; growth g(f) = p*ln(1+b*f) + (1-p)*ln(1-f).",
  maps=["sizing"], label="KNOWN",
  known_ref="Kelly and fractional-Kelly sizing (SLQ-002, GH-006, FBQ-199, FBQ-655).",
  impact="low", testability="high", notes="Simulation illustrative; no new edge."),
 dict(id="B05-36", chunks=[98], category="pricing_rule",
  desc="Order-book allocation rules: price-time priority vs price/pro-rata matching where incoming market order is split across resting orders at the same price in proportion to order size; residual quantities stay on book; some markets derive execution price externally (midpoint).",
  formula="Pro-rata allocation: alloc_i = Q * q_i / sum_j q_j for orders at the same price level; residual_i = q_i - alloc_i; price-time variant fills oldest first.",
  maps=["maker fill simulation","pricing_rule"], label="PARTIAL",
  known_ref="Maker fill simulator uses price-time ask-cross rule (FBQ-400); pro-rata allocation tested in reservation allocation contexts (MASTER line ~2065); queue priority discussed.",
  impact="low", testability="high", notes="Relevant only if venue uses pro-rata matching; Kalshi is price-time priority so small impact."),
 dict(id="B05-37", chunks=[103], category="pricing_rule",
  desc="Glosten-Milgrom sequential-trade adverse-selection simulation: informed trader probability mu and noise buy/sell probability delta determine quote updates; bid = E[V|sell], ask = E[V|buy]; spreads decline over time as the market maker learns true value; price series is a martingale; order flow serially correlated; trade impact raises both bid and ask.",
  formula="P(V=H | buy) = mu*1 / (mu*1 + (1-mu)*delta) (informed always buy; noise buys with prob delta); ask = P(H|buy)*V_H + (1-P(H|buy))*V_L; bid analog with sell; spread shrinks with history. Chunk eq (17) is OCR-mangled; standard GM form shown.",
  maps=["maker adverse selection","pricing_rule","grading"], label="KNOWN",
  known_ref="Glosten-Milgrom and maker adverse selection (B01-30, FBQ-400, XRES-010, XRES-037).",
  impact="low", testability="high", notes="Simulation properties reinforce self-selection: fills occur when informed flow hits quotes; no new formula."),
 dict(id="B05-38", chunks=[134], category="live_cashout",
  desc="Empirical football goal-timing table: probability that a 0-0 score changes inside each 3-minute interval (2008-2011 data). Lowest change windows near 4-6 min (~2.4%) and 25-27 min (~4.0%); late intervals 88-90 min ~11.9%. Trading rule: open positions in low-hazard windows; if a goal is scored, hold about 20 more minutes because conditional chance of another goal within 20 minutes is ~36.4%; Under 2.5 price reverts after 20-30 goal-less minutes.",
  formula="p_change(interval) = P(score changes in [t, t+3] | score 0-0); hold rule: continue position until t_entry + 20; table values min ~2.4% (4-6 min), max ~12.3% (22-24 min).",
  maps=["live cash-out","entry timing","grading"], label="NEW",
  known_ref="No in-game event-hazard timing grid in MASTER (grep goal timing=0). Live cash-out DP states t=12/24/36 exist (FBQ-028) and 1H variance studies exist (FBQ-494, FBQ-627), but not empirical event-time hazard windows.",
  impact="low-medium", testability="medium",
  notes="Soccer Table 1/2 from 2008-2013 Betfair data; transfer requires event-timestamped play-by-play (NBA/NHL/NFL available) to build sport-specific hazard grids for live cash-out entry/exit timing."),
]

NOITEM = {
 8:"literature review of soccer ML; pi-ratings/PageRank+XGBoost and Bayesian-network team form already KNOWN",
 9:"reference list only; no extractable formula",
 10:"IPL XGBoost descriptive study; no transferable formula",
 16:"soccer scoring-model literature review (Poisson, Dixon-Coles, time-varying Poisson); covered by KNOWN Poisson items",
 20:"descriptive soccer xG comparison (GB vs logistic vs StatsBomb); no new formula",
 23:"ML sports outcome literature review; no new formula",
 24:"building-cost PCA study (out of domain; PCA orthogonalization x*=Wx+b with WW^T=I textbook)",
 25:"ML sports outcome review; no new formula",
 26:"building-cost ML study (out of domain)",
 30:"reference list for bookmaker profitability; no formula",
 31:"descriptive player/position-adjusted xG paper; no new formula",
 32:"OCR-garbled Bayesian poker win-rate example; shrinkage/regression-to-mean already KNOWN",
 33:"Korean copula lecture; duplicate textbook copula",
 34:"OCR-garbled slide deck; no extractable formula",
 36:"copula pairs-trading abstract; no formula",
 37:"football betting market efficiency literature note; no formula",
 38:"Liverpool model critique/commentary; no formula",
 39:"IPL XGBoost methods; no transferable formula",
 40:"emerging-market liquidity microstructure summary; no formula",
 41:"EPL match prediction student report; no new formula",
 42:"equity option delta-hedging frequency model; out of domain",
 43:"cricket XGBoost; out of domain",
 44:"sports analytics big-data commentary; no formula",
 46:"IPL ML report; out of domain",
 50:"EPL season walk-forward accuracy table; walk-forward already standard",
 51:"IPL prediction study; out of domain",
 52:"Pearson correlation shots-on-target vs goals; trivial/descriptive",
 53:"gambling market discussion; no formula",
 54:"cognitive sequence-learning trigram model; out of domain",
 55:"American option numerical methods; already covered in B01-20/21/22",
 57:"rating systems vs ML intro; no formula",
 58:"football outcome sampling study; no new formula",
 59:"pick-and-roll descriptive study; out of scope",
 60:"XGBoost leaf weight/gain formula; already captured in B01-14 and MASTER GBDT",
 62:"football ML methodology checklist; no formula",
 64:"arbitrage algorithmic trading survey; no formula",
 65:"FPL XGBoost; out of domain",
 66:"American option analytical approximations; covered by B01-20/21/22",
 67:"lecture logistic xG coefficients; no transferable new formula",
 68:"cricket ML project abstract; chronological split already standard",
 70:"navigation/recommendation text only; no content",
 72:"pick-and-roll coaching guide; out of scope",
 73:"Poisson soccer/hockey prediction paper; standard Poisson already KNOWN",
 74:"xG explainer; no formula",
 75:"student xG regression paper; small-sample descriptive",
 76:"narrative basketball match report; no data/formula",
 79:None, 82:"sports-league investing chart; no formula",
 83:None, 84:"Lehman binary options mechanics; standard binary payoffs KNOWN",
 86:"pick-and-roll drills; out of scope",
 87:"sports betting industry overview; no formula",
 88:"poker full-street game theory chapter; out of scope",
 89:"OCR-garbled basketball drill; no formula",
 90:"sports-betting limits commentary; no formula",
 91:"sentiment bias thesis references; no formula",
 93:"price-equalisation screen-comparison method; no formula",
 94:"OCR-garbled sportsbook rules; no extractable formula",
 95:"player-similarity presentation; descriptive",
 96:"binary options intro; no formula",
 99:"player-similarity presentation; descriptive",
 100:"prediction markets intro; no formula",
 101:"market microstructure clearing/settlement; no formula",
 102:"navigation/recommendation text only; no content",
 104:"pick-and-roll defense guide; out of scope",
 105:"matched-betting glossary; no formula",
 106:"defensive drills; out of scope",
 107:"binary options guide; no formula",
 108:"bagging/boosting tutorial; already B01-12/B01-14",
 109:"basketball history/rules; out of scope",
 110:"sports betting industry overview; no formula",
 111:"Nadex binary booklet; no formula",
 112:"OCR-garbled table; no readable formula",
 113:"horse-racing ratings narrative; out of scope",
 114:"Quotex binary patterns guide; no formula",
 115:"geometry of defensive positioning; out of scope",
 116:"Betfair lay-all tutorial; no formula",
 117:"OCR-garbled FX market-making text; no readable formula",
 118:"navigation/recommendation text only; no content",
 119:"punting physics; out of scope",
 120:"two-point coaching decision chart; no betting/pricing formula",
 121:"how-to-read-odds explainer; standard odds arithmetic KNOWN",
 122:"binary options basics; no formula",
 123:"binary options pattern guide; no formula",
 124:"read-and-react offense guide; out of scope",
 125:"OCR-garbled HF market-making paper; no readable formula",
 126:"binary options lesson; standard cash-or-nothing payoff KNOWN",
 127:"soccer xG study; covered by B01-19",
 128:"OCR-garbled reference list; no formula",
 129:"OCR-garbled HF market-making paper; no readable formula",
 130:"binary options pattern guide; no formula",
 131:"binary options pattern guide; no formula",
 132:"OCR-garbled logistic xG equation; soccer-specific, covered by B01-19",
 133:"read-and-react guide; out of scope",
 135:"read-and-react guide; out of scope",
 136:"basketball terminology; out of scope",
 137:"binary options licensing; no formula",
 138:"betting app rankings; no formula",
}

# fill item metadata from index
chunk_to_item = {}
for it in ITEMS:
    c0 = by_idx[it["chunks"][0]]
    it["doc_id"] = c0["id"]
    it["doc_title"] = c0["title"]
    it["doc_url"] = c0["url"]
    it["source_chunks"] = it["chunks"]
    for ch in it["chunks"]:
        chunk_to_item[ch] = it["id"]

# verify all chunks covered
for i in range(len(IDX)):
    if i not in chunk_to_item and i not in NOITEM:
        raise SystemExit(f"uncovered chunk {i}")

label_counts = {"NEW":0,"PARTIAL":0,"KNOWN":0}
for it in ITEMS:
    label_counts[it["label"]] += 1

RANKING = [
 dict(rank=1, item_id="B05-09", doc_id="1056544946#10",
  why="Tier-mixture prior gives early-season and sparse team-strength estimates a better prior than a single league mean and directly changes team-total/spread alt-leg probabilities. High testability on existing multi-season team game panels."),
 dict(rank=2, item_id="B05-02", doc_id="1095816330#0",
  why="Conditional-on-price edge audit is the cleanest way to stop treating model-market disagreement as edge when it is miscalibration; applies directly to current high-prob alt-leg selection and is fully testable on existing OOS leg panels/F3. Impact is via selection/guardrail rather than new signal."),
 dict(rank=3, item_id="B05-32", doc_id="1016072429#2",
  why="Per-book efficiency/debias regression can turn systematic book bias (draw/short-odd bias, bookmaker intercepts) into a de-vig feature for consensus_main; medium impact because matched-line miscalibration is small (GH-013 ECE 0.005); high testability."),
 dict(rank=4, item_id="B05-10", doc_id="1066791803#23",
  why="Pairwise intransitivity adds matchup-specific structure beyond scalar team strength for team markets/live win prob; low-medium impact for NBA/NHL but high testability on multi-season game logs."),
 dict(rank=5, item_id="B05-38", doc_id="198350451#1",
  why="Empirical in-game event-hazard windows give concrete live cash-out entry/exit timing (and hold-after-goal rule); low impact on pregame high-prob alt legs; medium testability because it needs event-timestamped play-by-play."),
]

TESTS = [
 dict(id="FOLLOWUP-1", source_item="B05-09",
  title="Tier-mixture prior for team strength on team-total/spread alt legs",
  hypothesis="Giving each team a latent tier membership with a 3-component mixture prior (Dirichlet weights, truncated-normal tier means for attack/defence, Student-t components, sum-to-zero) improves OOS probability calibration and high-prob alt-leg log-loss versus the current Gaussian hierarchical/EB team prior, especially in the first 10-15 games of a season.",
  data=["Existing multi-season team-game panels behind fs_* datasets and NBA/NHL/NFL/NCAAB walk-forward folds (real-vig consensus_main, no translated_main_fair rows)",
        "Dec-2026 F3 quote_time_log + results.jsonl with UTC->America/New_York ET slate_date joins (>=15 ET dates, >=23,000 legs coverage gate)",
        "Real Kalshi asks only for executable ROI; maker claims only via research/freebuff_runs/maker_fill_simulator.py on research/freebuff_runs/fbq404_work/shadow_sim.parquet"],
  design="Strict chronological walk-forward (F1 2023-24->2024-25; F2 2023-24..2024-25->2025-26; F3 Dec-2026 holdout). Fit team-strength model with baseline Gaussian hierarchical prior vs 3-tier mixture prior on train seasons; use posterior predictive team-total/spread probabilities for high-prob alt rungs. Pre-register early-season slice (games 1-15) and full-season slice. No refit on F3 inputs.",
  exact_oos_metric="Primary: date- and game-clustered delta-Brier (mixture minus baseline) on high-prob alt legs with chosen-side probability in [0.80, 0.99] for team totals/spreads; secondary delta-log-loss and calibration slope in 80-90% and 90%+ bands, plus early-season slice. Promotion gate: delta-Brier < 0 with 95% game- and date-clustered bootstrap CI upper bound < 0, BH q <= 0.05 and Holm p <= 0.05 across pre-registered cells. F3 executable check: post-fee ROI on real Kalshi asks with fee = ceil(0.07*p*(1-p)) and same coverage gate; report ROI as secondary, never claim synthetic-ask ROI."),
 dict(id="FOLLOWUP-2", source_item="B05-02",
  title="Conditional-on-market-price edge audit for high-probability alt legs",
  hypothesis="On held-out folds, most or all apparent model edge on high-probability alt legs disappears once the current market price is conditioned on; genuine incremental information exists only where the calibrated model coefficient on model logit is positive with the market price included, not where raw disagreement is largest.",
  data=["Existing walk-forward leg panels (NBA/NHL/NFL/NCAAB) and F3 Dec-2026 quote_time_log + results.jsonl with ET slate_date joins (>=15 ET dates, >=23,000 legs)",
        "Real-vig consensus_main and real Kalshi asks; never translated_main_fair rows; maker diagnostics only via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet"],
  design="On each train fold fit a legit calibration map for p_model (Platt/isotonic per pre-registered definition) and a market-only calibration map. On the test fold estimate outcome ~ a + b_model*logit(p_model_cal) + b_market*logit(p_market) (and interaction with price band 80-90/90-99) with game and date clustering; compare against market-only baseline. Pre-register calibration-only vs model-edge variants; exclude any feature derived from the same model probability used as market anchor.",
  exact_oos_metric="Primary: (a) date- and game-clustered delta-Brier of calibrated model vs market-only baseline on chosen-side p in [0.80, 0.99]; (b) b_model point estimate with 95% clustered CI. Gate: delta-Brier < 0 with both game- and date-clustered 95% CI upper bounds < 0, b_model 95% CI lower bound > 0, BH q <= 0.05 and Holm p <= 0.05 across pre-registered price bands; F3 real-ask post-fee ROI secondary only. A null result is a valid outcome (stop shipping edge claims built on raw disagreement)."),
 dict(id="FOLLOWUP-3", source_item="B05-32",
  title="Per-book efficiency (Mincer-Zarnowitz) regression as a de-vig debiasing feature",
  hypothesis="Bookmaker forecast errors regress on implied probability, outcome dummies and bookmaker/time fixed effects; estimating per-book bias on train folds and debiasing book implied probabilities improves consensus_main calibration and OOS Brier on high-probability alt legs versus current raw consensus and Platt recalibration.",
  data=["Existing derived odds panels (odds_hist-derived book frames behind consensus_main; open SQLite read-only URI only if needed, never write)",
        "F3 Dec-2026 quote_time_log + results.jsonl ET slate_date joins (>=15 ET dates, >=23,000 legs); real Kalshi asks for executable check; no translated_main_fair rows"],
  design="Walk-forward: on train seasons estimate epsilon_ij = y_ij - z_ij = beta_h*h_ij + beta_a*a_ij + beta_z*z_ij + phi_t + alpha_j + v_ij per sport/book (regularized shrinkage of bookmaker intercepts for sparse books); map each book's implied probability to a debiased probability; blend debiased book probabilities into real-vig consensus_main. Compare OOS against raw consensus and existing global Platt map on identical pre-registered cells. Report sign consistency of beta_z and draw/home effects across folds.",
  exact_oos_metric="Primary: date- and game-clustered delta-Brier (debiased consensus minus raw consensus, and minus existing Platt baseline) on high-prob alt legs (p in [0.80, 0.99]) and all legs; secondary delta-log-loss and calibration slope. Gate: delta-Brier < 0 with 95% game- and date-clustered CI upper bounds < 0, BH q <= 0.05 and Holm p <= 0.05; require bias coefficients stable in sign across F1/F2. F3 real-ask post-fee ROI secondary with fee = ceil(0.07*p*(1-p)); maker-priced claims require maker_fill_simulator.py on fbq404_work/shadow_sim.parquet."),
]

# Coverage records
coverage = []
for i, c in enumerate(IDX):
    rec = dict(chunk=i, doc_id=c["id"], title=c["title"], url=c["url"])
    if i in chunk_to_item:
        ids = [it["id"] for it in ITEMS if i in it["chunks"]]
        rec["status"]="extracted"; rec["items"]=ids; rec["note"]="items: " + ", ".join(ids)
    else:
        rec["status"]="no_extractable_item"; rec["items"]=[]; rec["note"]=NOITEM[i]
    coverage.append(rec)

out_json = dict(
 task="SCRIBD-B05",
 title="Scribd batch 05 extraction: implementable modeling/pricing ideas",
 generated="2026-12-26",
 source_batch="research/discovery/scribd_docs/corpus/freebuff_batches/batch_05.md",
 source_batch_chunks=len(IDX),
 unique_docs=len(set(c["id"].split("#")[0] for c in IDX)),
 comparison_sources=["research/freebuff_runs/MASTER_FINDINGS.md","research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md","research/freebuff_runs/queue/FBQ-666_decorrelation_disagreement_noise_floor_alt_anchors.json"],
 items_extracted=len(ITEMS),
 label_counts=label_counts,
 item_schema=dict(
   label="NEW = not in MASTER_FINDINGS and not a tested/queued variant; PARTIAL = variant/extension of something tested or queued; KNOWN = already in MASTER_FINDINGS/standard",
   maps_to=["alt-leg probability","prop distribution","SGP/correlation","ladder construction","live cash-out","sizing","grading"]),
 items=[dict(id=it["id"], doc_id=it["doc_id"], source_chunks=it["source_chunks"], category=it["category"],
   description=it["desc"], formula=it["formula"], maps_to=it["maps"], label=it["label"],
   known_ref=it["known_ref"], impact=it["impact"], testability=it["testability"], notes=it["notes"],
   doc_title=it["doc_title"], doc_url=it["doc_url"]) for it in ITEMS],
 ranking_new_items=RANKING,
 proposed_tests=TESTS,
 chunk_coverage=coverage,
)

open(os.path.join(ROOT,"scribd_b05_extraction.json"),"w",encoding="utf-8").write(json.dumps(out_json,indent=1,ensure_ascii=False))

# Markdown
L=[]
L.append("# Scribd batch 05 extraction: modeling, pricing and validation ideas (SCRIBD-B05)")
L.append("")
L.append("Date: 2026-12-26. Input: `research/discovery/scribd_docs/corpus/freebuff_batches/batch_05.md` (139 chunks from 114 unique Scribd documents). Compared against `research/freebuff_runs/MASTER_FINDINGS.md`, `research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md`, and queued study FBQ-666.")
L.append("")
L.append(f"Extracted **{len(ITEMS)} items**: KNOWN={label_counts['KNOWN']}, NEW={label_counts['NEW']}, PARTIAL={label_counts['PARTIAL']}. Chunks read: **139 / 139**; unique documents: **{len(set(c['id'].split('#')[0] for c in IDX))}**.")
L.append("")
L.append("Hygiene: read-only on all inputs; no protected SQLite DB/WAL/SHM, live process, :8787, production model, credential, bet/API or git commit/push touched. All outputs written only under `research/freebuff_runs/`. No raw prediction dumps created. Deliverable paths checked with `git ls-files --error-unmatch` before write (neither was tracked).")
L.append("")
L.append("## Labels")
L.append("- **NEW**: not in MASTER_FINDINGS and not a tested/queued variant.")
L.append("- **PARTIAL**: variant or extension of something tested/queued.")
L.append("- **KNOWN**: already in MASTER_FINDINGS or textbook/standard.")
L.append("")
L.append("## Ranked NEW items (impact on high-probability alt-leg hit rates / walk-forward testability)")
L.append("")
L.append("| Rank | Item | Doc | Why | Impact | Testability |")
L.append("|---|---|---|---|---|---|")
imp = {it["id"]: it for it in ITEMS}
for r in RANKING:
    it = imp[r["item_id"]]
    L.append(f"| {r['rank']} | {r['item_id']} | {r['doc_id']} | {r['why']} | {it['impact']} | {it['testability']} |")
L.append("")
L.append("## Proposed follow-up tests (max 3, exact OOS metric)")
L.append("")
for t in TESTS:
    L.append(f"### {t['id']} — {t['title']} (from {t['source_item']})")
    L.append(f"- **Hypothesis:** {t['hypothesis']}")
    L.append(f"- **Data:** {'; '.join(t['data'])}")
    L.append(f"- **Design:** {t['design']}")
    L.append(f"- **Exact OOS metric / gate:** {t['exact_oos_metric']}")
    L.append("")
L.append("## Extracted items")
L.append("")
for it in ITEMS:
    L.append(f"### {it['id']} — {it['doc_title']} [{it['doc_id']}]")
    L.append(f"- **URL:** {it['doc_url']}")
    L.append(f"- **Category:** {it['category']} | **Label:** **{it['label']}** | source chunk(s): {', '.join(str(x) for x in it['chunks'])}")
    L.append(f"- **Description:** {it['desc']}")
    L.append(f"- **Formula (plain notation):** {it['formula']}")
    L.append(f"- **Maps to:** {', '.join(it['maps'])}")
    L.append(f"- **Known reference / delta:** {it['known_ref']}")
    L.append(f"- **Impact / testability:** {it['impact']} / {it['testability']}")
    if it.get("notes"):
        L.append(f"- **Notes:** {it['notes']}")
    L.append("")
L.append("## Chunk coverage (all 139 chunks read)")
L.append("")
L.append("Chunks with no extractable item are listed with the reason. Every other chunk maps to one or more item IDs above. The JSON contains the same per-chunk coverage with URLs.")
L.append("")
L.append("| Chunk | Doc ID | Title | Status | Items / reason |")
L.append("|---|---|---|---|---|")
for rec in coverage:
    L.append(f"| {rec['chunk']} | {rec['doc_id']} | {rec['title']} | {rec['status']} | {rec['note']} |")
L.append("")
open(os.path.join(ROOT,"scribd_b05_extraction.md"),"w",encoding="utf-8").write("\n".join(L))
print("items:", len(ITEMS), "labels:", label_counts, "chunks:", len(coverage), "md lines:", len(L))
