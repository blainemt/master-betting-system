#!/usr/bin/env python3
"""Build SCRIBD-B07 extraction JSON and markdown (research-only, no DB access)."""
import json, os

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research/freebuff_runs")
idx = json.load(open(os.path.join(RUN, "scribd_b07_index.json")))

def meta(chunk_indices):
    docs, urls, titles = [], [], []
    for i in chunk_indices:
        c = idx[i]
        doc = c["id"].split("#")[0]
        if doc not in docs:
            docs.append(doc)
        if c["url"] not in urls:
            urls.append(c["url"])
        if c["title"] not in titles:
            titles.append(c["title"])
    return docs, urls, titles

items_raw = [
 dict(id="S07-01", chunks=[2], label="KNOWN",
  title="Gaussian/t-copula simulation by Cholesky and inverse-CDF; Archimedean sampling by Laplace-Stieltjes",
  description="Simulation recipe for Gaussian, t and Archimedean copulas: draw a correlated multivariate normal vector with Cholesky, apply probability-integral transforms to uniform margins, then inverse marginal CDFs; Archimedean copulas simulated through the Laplace-Stieltjes transform of the generator.",
  formula="Σ = L L^T; Z = L ε, ε ~ N(0,I); U = (Φ(Z_1),...,Φ(Z_m)); X = (F_1^-1(U_1),...,F_m^-1(U_m)); t-copula: X ~ t_ν(0,Σ), U_j = t_ν CDF of X_j; Archimedean: sample V from Laplace-Stieltjes inverse of generator φ, then X_j = φ^-1(-ln(U_j)/V).",
  maps_to=["SGP/correlation"],
  master_reference="MASTER copula studies: FBQ-069 under-shock tail copula, FBQ-119 survival-Clayton, FBQ-193 t-copula, FBQ-221, FBQ-376; copula sampling is standard."),
 dict(id="S07-02", chunks=[5], label="PARTIAL",
  title="One-year rolling feature window and mid-season/playoff temporal validation splits (European basketball)",
  description="Pregame predictors for each game use only results from the 365 days before that game. The last season is held out, with extra mid-season and playoff temporal splits; features are narrowed by Pearson correlation with score difference; target is binary home-win probability.",
  formula="π_i = P(Y_i=1) = P(home win); features f_i = aggregate of games in [t_i - 365d, t_i); select top-k features by corr(f, score_diff); tune on seasons k-3..k-1; evaluate on last season, mid-season train and playoff train.",
  maps_to=["alt-leg probability", "calibration/validation"],
  master_reference="MASTER walk-forward validation, rolling/expanding calibrators (FBQ-043), player matchup/usage feature studies (PPA-002, FBQ-052)."),
 dict(id="S07-03", chunks=[8], label="KNOWN",
  title="Scaled MAD feature normalization and Brier score evaluation",
  description="Robust feature scaling by scaled median absolute deviation and Brier score as the probability forecast metric for multi-class or binary outcomes.",
  formula="x_norm = (x - median(x)) / median(|x - median(x)|); Brier = (1/N) Σ_n Σ_k (p_nk - y_nk)^2 with y Kronecker delta; binary Brier = (1/N) Σ_n (p_n - y_n)^2.",
  maps_to=["calibration/validation", "other"],
  master_reference="MASTER Brier-score evaluation is used throughout (1124 mentions); MAD scaling is generic preprocessing."),
 dict(id="S07-04", chunks=[9], label="NEW",
  title="Correlated-model ensemble variance and effective independent model count",
  description="Variance of the average of L model predictions with individual variance σ² and pairwise prediction correlation ρ. Diversity reduces only the second term; correlated models cap the gain at ρσ². Gives an effective independent model count for weighting/diagnostics.",
  formula="Var(mean_L) = σ² [ρ + (1-ρ)/L]; Var -> ρσ² as L -> ∞; effective independent count L_eff = 1 / [ρ + (1-ρ)/L]; general form Var = w^T Σ w for weights w.",
  maps_to=["calibration/validation", "alt-leg probability"],
  master_reference="MASTER has residual ensembles and stacking (FBQ-004, residual ensemble, stacking studies), but no pairwise prediction-correlation variance diagnostic or effective-L weighting."),
 dict(id="S07-05", chunks=[10], label="PARTIAL",
  title="Train on balanced data, calibrate on the true-prior distribution; class-imbalance correction distorts probabilities",
  description="Class-imbalance correction can make probabilities too high. The proposed workflow trains on balanced data but fits the post-hoc calibrator (Platt/isotonic/Bayesian binning) on a sample that reflects the true inference prevalence.",
  formula="Train p_bal(x) on balanced sample; fit calibrator c on true-prior calibration set: p_true(x) = c(p_bal(x)); evaluate Brier/ECE on true prior; avoid applying inverse-prevalence adjustment after calibration.",
  maps_to=["calibration/validation"],
  master_reference="MASTER calibration sweep FBQ-029 (Beta/Platt/temperature/isotonic/Venn-Abers), covariate-shift weighting FBQ-056; prior-shift separation is a variant."),
 dict(id="S07-06", chunks=[12], label="KNOWN",
  title="Isotonic vs Platt/sigmoid calibration: Brier/ECE gain vs log-loss boundary penalty",
  description="Isotonic regression can lower Brier score and ECE but assign near-extreme probabilities that strongly penalize log-loss on outliers. Platt/sigmoid calibration optimizes log-likelihood and is more stable for extreme errors.",
  formula="isotonic: monotone f minimizing Σ_i (y_i - f(p_i))²; Platt: p_cal = 1/[1+exp(-(a logit(p)+b))]; log-loss = -(1/N) Σ [y ln p_cal + (1-y) ln(1-p_cal)]; ECE = Σ_b (n_b/N)|hit_b - mean_p_b|.",
  maps_to=["calibration/validation"],
  master_reference="MASTER FBQ-029 calibration methods sweep; Platt/isotonic/temperature/Venn-Abers results already recorded."),
 dict(id="S07-07", chunks=[13], label="PARTIAL",
  title="Lasso-selected hierarchical Bayesian random-slopes model (college football point differential)",
  description="Bayesian hierarchical model for point differential with lasso/elastic-net preselected covariates and random slopes/precision; compares glmnet, random forest, nearest neighbors, neural net and XGBoost.",
  formula="y_ij ~ Normal(μ + x_ij β + α_j + b_j x_ij, σ²); priors on α_j, b_j, σ²; λ penalty pre-selects x; point-differential predictive distribution.",
  maps_to=["alt-leg probability", "prop distribution"],
  master_reference="MASTER hierarchical Bayesian models, GBDT/residual models (FBQ-001, FBQ-040, FBQ-025); random-slopes variant."),
 dict(id="S07-08", chunks=[14], label="PARTIAL",
  title="Dynamic copula with ARFIMA long-range dependence in the copula parameter",
  description="Time-varying copula parameter follows a fractionally integrated evolution equation (Patton-style AR(1) extended with ARFIMA terms); long-memory dependence detected from autocorrelation of uniform transforms.",
  formula="U_t = F_t(X_t); h(θ_t) = ω + Σ_k φ_k Δ^d u_{t-k}, d ∈ (0,0.5); diagnostic E[(U_t - 1/2)(U_{t-k} - 1/2)] decays like k^(2d-1).",
  maps_to=["SGP/correlation"],
  master_reference="MASTER date-latent copula DEPLOYABLE FIX (SLQ-006, FBQ-062 lineage) and time-static copula studies; no ARFIMA copula parameter fit. Same idea as SCRIBD-B03 S03-04."),
 dict(id="S07-09", chunks=[15], label="NEW",
  title="Yeo-Johnson-transformed dynamic linear athlete rating model (LM-T)",
  description="Athlete scores are modeled through a Yeo-Johnson power transform with estimated skew parameter λ, latent player ability follows a dynamic linear/random-walk state across rating periods, game-centered scores, hyperparameter recovery checked by simulation.",
  formula="T_λ(y) = ((y+1)^λ - 1)/λ for y >= 0; T_λ(y) = -((1-y)^(2-λ) - 1)/(2-λ) for y < 0; λ=1 identity. Latent θ_{i,t} = θ_{i,t-1} + w η_{i,t}; observed game score y_{g,i} = T_λ^-1(θ_{i,t} + game_center_g + ε_{g,i}); estimate (w, λ, σ²) by posterior mean; simulate 50 datasets across n_tg=2/10/50 to check recovery.",
  maps_to=["prop distribution", "alt-leg probability", "calibration/validation"],
  master_reference="MASTER has hierarchical/Skellam/NB2/GBM prop models and skew studies (FBQ-079), but no Yeo-Johnson transform or LM-T dynamic rating model."),
 dict(id="S07-10", chunks=[17], label="PARTIAL",
  title="Beta-binomial regression empirical-Bayes shrinkage toward exposure trend",
  description="Fit a beta-binomial regression for the prior mean as a function of exposure and estimate dispersion. Per-player prior parameters come from the fitted trend; posterior updates use successes and trials. Low-exposure players shrink toward the trend rather than the global mean.",
  formula="μ_i = g(x_i) from beta-binomial regression; σ0 dispersion; α0_i = μ_i/σ0; β0_i = (1-μ_i)/σ0; α1_i = α0_i + H_i; β1_i = β0_i + AB_i - H_i; EB estimate = α1_i/(α1_i+β1_i).",
  maps_to=["prop distribution", "calibration/validation", "grading"],
  master_reference="MASTER FBQ-039 EB/random-effects shrinkage with date/game intercepts and FBQ-057 Tweedie/James-Stein; exposure-trend beta-binomial variant."),
 dict(id="S07-11", chunks=[18], label="PARTIAL",
  title="Hierarchical Bayesian player-rating model with missing observations and posterior predictive checks",
  description="Hierarchical models for individual player ratings; explicitly models missing observations; Stan/MCMC sampling; graphical posterior predictive checks; out-of-sample predictions on the second half of the season using the first half as training.",
  formula="y_it ~ Normal(θ_i + covariates, σ²); θ_i ~ N(μ_θ, τ²); missing y_it modeled as latent; posterior predictive p(y_rep | y) compared to observed; OOS second-half prediction.",
  maps_to=["prop distribution", "calibration/validation"],
  master_reference="MASTER hierarchical Bayesian work and player-shift studies (PPA-002, PPA-003, PPA-004); missing-data variant."),
 dict(id="S07-12", chunks=[24], label="PARTIAL",
  title="Multinomial-logit joint test of betting-market efficiency / probability unbiasedness",
  description="One multinomial logit model over home/draw/away tests whether implicit probabilities are unbiased jointly, instead of three separate binary logits; Monte Carlo compares LR, Wald and Lagrange-multiplier small-sample properties and power.",
  formula="Multinomial logit: log[p_ij / p_i,ref] = α_j + β_j logit(π_ij) (or outcome-specific); H0: β=1 and α=0 jointly; test via LR/Wald/LM; simulate size and power under varying inefficiency and sample size.",
  maps_to=["calibration/validation", "grading"],
  master_reference="MASTER calibration and market-efficiency tests; joint multinomial-logit unbiasedness test is a variant of existing calibration-slope checks."),
 dict(id="S07-13", chunks=[30], label="PARTIAL",
  title="Compound Poisson-Skellam process for pre-kickoff odds ticks",
  description="Pre-kickoff odds tick changes modeled as a compound Poisson process with Skellam-distributed positive/negative jump sizes. Three parameters per match are estimated from a training series; 10,000 Monte Carlo paths forecast the last 10 minutes before kickoff.",
  formula="X_t = Σ_{i=1}^{N_t} Y_i, N_t ~ Poisson(v), Y_i ~ Skellam(λ1,λ2); P(Y=k) = exp(-(λ1+λ2)) (λ1/λ2)^(k/2) I_|k|(2√(λ1λ2)); estimate (v, λ1, λ2) per match; simulate 10,000 paths over 10 min to get tick-change distribution.",
  maps_to=["live cash-out", "market timing"],
  master_reference="MASTER Skellam models (FBQ-195 tails, FBQ-435 bivariate ZINB-Skellam, FBQ-558/660 NHL Skellam); compound-Poisson time evolution duplicates SCRIBD-B03 S03-14."),
 dict(id="S07-14", chunks=[39, 70], label="KNOWN",
  title="Average-odds consensus mispricing strategy and account-limit reality",
  description="Use the average (or consensus) of bookmaker odds as the probability estimate, then bet when an offered price exceeds consensus-implied fair odds. Profitable in historical closing-odds and small real-money samples; winning accounts get limited or banned.",
  formula="p_fair = normalize_b(1/O_b) using consensus odds; value if O_offered > 1/p_fair; realized ROI = mean((O-1) if win else -1); fixed stake per bet; account limits constrain scaling.",
  maps_to=["alt-leg probability", "market timing", "sizing"],
  master_reference="MASTER consensus/leave-one-book-out de-vig (FBQ-011), sharp line signals, market timing (FBQ-019), closing-line under-bias (GH-003)."),
 dict(id="S07-15", chunks=[40, 68], label="NEW",
  title="Unanticipated investor sentiment: line moves with sentiment but does not predict outcomes",
  description="Testable hypotheses from behavioral betting literature: betting lines move in the direction of investor sentiment; sentiment-driven line moves do not predict outcomes; closing lines incorporate more sentiment than opening lines; sentiment effects are bounded by arbitrage transaction costs; non-sentiment line changes are informative.",
  formula="ΔLine_t = β Sentiment_t + controls; H1 β>0; H2 outcome predictability of sentiment-driven move ≈ 0 after closing line; compare opening vs closing sentiment loading; bound |sentiment price effect| <= transaction cost; hierarchical joint test of all hypotheses.",
  maps_to=["market timing", "alt-leg probability"],
  master_reference="MASTER has sharp-line signals, line movement and closing-line studies, but no sentiment/public-bet decomposition (sentiment count 0). Testability depends on a public-sentiment proxy."),
 dict(id="S07-16", chunks=[45], label="PARTIAL",
  title="Digital option price N(d2) vs vanilla delta N(d1): strike convexity, pin risk and call-spread replication",
  description="Binary call price equals discounted N(d2), while vanilla call delta is discounted N(d1); they coincide only as Tσ -> 0. Binary delta behaves like vanilla gamma and explodes near the strike into expiry; skew adjustment via a tight call-spread derivative with respect to strike.",
  formula="binary call c = exp(-rT) N(d2); vanilla call C = S N(d1) - K exp(-rT) N(d2); d1 = d2 + σ√T; delta_vanilla = exp(-rT) N(d1); digital price ≈ [C(K) - C(K+ΔK)]/ΔK as ΔK -> 0; with skew c = ∂C/∂K + (∂C/∂σ)(∂σ/∂K).",
  maps_to=["ladder construction", "live cash-out", "other"],
  master_reference="MASTER XRES-007 Breeden-Litzenberger Kalshi prop-ladder implied bin distributions and monotonicity; cash-out DP; pin/gamma framing is an interpretive addition."),
 dict(id="S07-17", chunks=[47, 44, 74, 106], label="KNOWN",
  title="American-option early-exercise simulation (Longstaff-Schwartz) and jump-diffusion boundary",
  description="Value American-style early exercise by simulation with regression-estimated continuation values; jump diffusion raises the early-exercise boundary; reviews binomial, finite-difference/Crank-Nicolson and simulation methods. Early-exercise premium depends on jumps.",
  formula="V_t = max(g_t, E[V_{t+1} | state_t]) estimated by regression on basis functions (Longstaff-Schwartz); jump diffusion dS/S = (r - λk)dt + σ dW + (J-1)dN; free boundary where continuation = immediate exercise.",
  maps_to=["live cash-out"],
  master_reference="MASTER cash-out DP and optimal stopping (FBQ-007, FBQ-028, FBQ-212); jump-diffusion boundary is a variant."),
 dict(id="S07-18", chunks=[52, 56], label="PARTIAL",
  title="Market-structure bookmaker odds: overround and favorite-longshot from bettor disagreement",
  description="Bookmaker sets odds from true probability p, dispersion of bettor beliefs σ, and cost/margin μ. Overround rises nearly one-for-one with σ; the model predicts favorite-longshot bias and draw-specific loss rates; compared with Shin's outsider model.",
  formula="Two-outcome overround R = 1/O_F + 1/O_L - 1 = [√(p(p+σ)) + √((1-p)(1-p+σ))]/(1-μ) - 1; Shin ratio O_F/O_L = √((1-p)/p); observed R=6.9% implies σ≈0.06; invert R and odds for fair p; three-outcome version solved numerically.",
  maps_to=["alt-leg probability", "calibration/validation"],
  master_reference="MASTER Shin de-vig, proportional/additive/power/odds-ratio/side-specific de-vig and overround calibration (FBQ-011, GH-003); disagreement-σ structural model is a variant."),
 dict(id="S07-19", chunks=[58], label="PARTIAL",
  title="Negative-binomial/Poisson context adjustment for team offensive counts",
  description="Count regression for team offensive output (shots, corners) with score context, red-card differential, home advantage and team quality proxied by pre-match betting odds; produces context-adjusted output for fair comparison.",
  formula="log E[y_i] = log(exposure_i) + β0 + β1 score_state_i + β2 red_diff_i + β3 home_i + β4 logit(p_prematch_i); y_i ~ NB2(μ_i, α) or Poisson(μ_i); adjust by subtracting context terms.",
  maps_to=["prop distribution", "grading"],
  master_reference="MASTER game-script/blowout/pace regimes (FBQ-015, FBQ-061) and context features; NB/Poisson context-adjustment variant."),
 dict(id="S07-20", chunks=[71, 78, 82], label="PARTIAL",
  title="Stacked Random Forest combining preview-text features, Dixon-Coles and bookmaker probabilities",
  description="Tokenize preview articles into sentence vectors allocated to home/away/no team, aggregate team vectors, and stack them with Dixon-Coles and bookmaker outcome probabilities (9 features) in a Random Forest; text features add about 7% accuracy in the reported experiment.",
  formula="Allocation a = (f(sentence), argmax_team P(team|sentence)); V(team)=Σ sentence vectors assigned to team; X=[μ·V(home), V(away), p_DC(home/draw/away), p_book(home/draw/away)]; RF φ(X)=y.",
  maps_to=["alt-leg probability"],
  master_reference="MASTER stacking/ensembles (FBQ-004, residual ensembles) and market-anchored models; text-feature stack is a variant."),
 dict(id="S07-21", chunks=[81, 104], label="NEW",
  title="Huang-Stoll three-way bid-ask spread decomposition (adverse selection, inventory, order processing)",
  description="Decompose the traded spread into adverse-selection α, inventory β and order-processing 1-α-β components plus trade-reversal probability π, by simultaneously estimating trade-indicator and quote-change equations. Quote reversals and negative serial correlation identify the inventory component.",
  formula="Q_t ∈ {-1,+1} trade indicator; trade reversal prob π gives E[Q_{t-1} | Q_{t-2}] = (1 - 2π) Q_{t-2}; traded spread S; quote-change equation ΔM_t = f(α, β, Q_{t-1}, Q_{t-2}, ε_t) and trade-price equation ΔP_t = g(...); simultaneous estimation yields S, α, β, 1-α-β and π. Inventory quote adjustment depends on actual trades, not trade surprises.",
  maps_to=["execution/maker fills", "live cash-out"],
  master_reference="MASTER adverse-selection markout, maker_fill_simulator, A-S inventory RFQ requote (GH-009), PIN features; no structural Huang-Stoll spread decomposition from quote/trade changes."),
 dict(id="S07-22", chunks=[85, 99], label="KNOWN",
  title="Hold/break-even reciprocal, Kelly sizing and early-edge timing on soft books",
  description="Decimal odds reciprocal gives break-even probability and the sum minus one gives hold. Kelly gives growth-optimal fraction; flat vs proportional staking discussed. Soft books sharpen near kickoff, so recommended edges are taken early; one trade per game controls variance.",
  formula="break-even_i = 1/O_i; hold = Σ_i 1/O_i - 1; Kelly f* = (p O - 1)/(O - 1) for decimal odds O; flat stake or fixed bankroll fraction; edge decays as books sharpen before kickoff.",
  maps_to=["sizing", "market timing"],
  master_reference="MASTER Kelly/fractional Kelly (SLQ-002), timing regimes (FBQ-019), parlay hold and break-even tables; standard."),
 dict(id="S07-23", chunks=[88, 90], label="PARTIAL",
  title="Kyle lambda and PIN adverse-selection spread widening",
  description="Multi-period Kyle model with noise and informed order flow: price change equals λ times net order flow; λ is price impact; higher probability of informed trading widens spread; adverse selection acts as a tax on uninformed traders.",
  formula="Δu_n ~ N(0, σ_u² Δt); informed Δx_n = β_n (v - p_{n-1})/N; Δp_n = λ_n (Δx_n + Δu_n); λ_n solves cubic (1 - λ_n² σ_u² Δt / Σ_n)(1 - α_n λ_n) = 1/2; reduced form P_t = P_{t-1} + λ Q_t + ε_t; PIN ↑ => spread ↑.",
  maps_to=["execution/maker fills", "market timing"],
  master_reference="MASTER adverse-selection markout and A-S inventory RFQ requote (GH-009), PIN features; structural Kyle variant."),
 dict(id="S07-24", chunks=[108], label="PARTIAL",
  title="Favorite-longshot bias varies with bettor information, motivation and transaction costs",
  description="Literature review of a heterogeneous-bettor model in which favourite-longshot bias differs by information level, gambling motivation and transaction costs; tests across racetrack, off-track and telephone bettor groups.",
  formula="FLB = p_implied - p_realized > 0 by odds decile; group differences regressed on information/motivation/transaction-cost proxies; longshot overpricing and favorite underpricing by price band.",
  maps_to=["alt-leg probability", "calibration/validation"],
  master_reference="MASTER has no favorite-longshot correction; FLB probability-decile correction was already extracted as NEW in SCRIBD-B03 S03-12 (not yet in MASTER). Batch-07 chunk adds only literature context."),
 dict(id="S07-25", chunks=[117], label="PARTIAL",
  title="39-state possession transition matrix with absorbing states and convergence validation",
  description="Markov transition matrix over 39 possession states including absorbing goal/end states; matrix powers give state probabilities after n steps until absorption converges; validate with 1000 bootstrap samples and 5-fold cross-validation and compare expected vs actual P(goal|state).",
  formula="P_ab = P(state_t=b | state_t=a); absorbing states P_aa=1, P_ab=0 for b≠a; π_n = π_0 P^n; iterate until ||π_n - π_{n-1}|| < ε (reported n≈20); bootstrap 1000 resamples; 5-fold CV.",
  maps_to=["prop distribution", "live cash-out"],
  master_reference="MASTER Markov game-state simulation (FBQ simulation family S3), possession/live cash-out DP (FBQ-007, FBQ-028); 39-state possession variant."),
 dict(id="S07-26", chunks=[125, 132], label="PARTIAL",
  title="Shin-implied probabilities + empirical Bayes/Kelly over odds history (partially encoded text)",
  description="Document text is partly legible through a glyph substitution. It applies Shin's model to bookmaker odds to get implied probabilities, uses empirical Bayes over matches/rounds, and applies Kelly staking; notes bookmaker margins and favourite-longshot patterns.",
  formula="Shin implied p_i(z) normalized from odds with insider fraction z; EV = Σ_i p_i(z) O_i - 1 > 0; Kelly f* = (p O - 1)/(O - 1); empirical Bayes posterior over z/round parameters from odds history.",
  maps_to=["alt-leg probability", "sizing"],
  master_reference="MASTER Shin de-vig (14 mentions) and Kelly (SLQ-002); combined empirical-Bayes variant is standard."),
]

items = []
for it in items_raw:
    docs, urls, titles = meta(it["chunks"])
    items.append({
        "id": it["id"],
        "chunk_indices": it["chunks"],
        "doc_ids": docs,
        "urls": urls,
        "title": it["title"],
        "description": it["description"],
        "formula": it["formula"],
        "maps_to": it["maps_to"],
        "label": it["label"],
        "master_reference": it["master_reference"],
    })

new_items_ranked = [
    {"rank": 1, "item_id": "S07-04", "label": "NEW",
     "title": "Correlated-model ensemble variance and effective independent model count",
     "expected_impact_on_high_prob_alt_legs": "Medium: quantifies how much ensemble variance remains after averaging correlated models (ρσ² floor) and supports de-weighting redundant families in tail calibration; direct effect on 90-99% alt-leg probabilities is likely modest but testable.",
     "testability_on_existing_walk_forward": "High: only needs existing F1/F2 component-model predictions and F3 real-ask quotes; pairwise residual correlation can be estimated on train folds with ET slate-date joins.",
     "rationale": "Not in MASTER_FINDINGS: existing work uses residual ensembles/stacking but does not estimate pairwise prediction correlation or effective model count; formula gives a concrete reweighting/uncertainty diagnostic."},
    {"rank": 2, "item_id": "S07-09", "label": "NEW",
     "title": "Yeo-Johnson-transformed dynamic linear athlete rating model",
     "expected_impact_on_high_prob_alt_legs": "Medium: estimating player-specific skew and time-varying ability could improve upper-tail PMFs used for 90-99% alt rungs, especially for skewed count/points props; expected gain is tail-localized.",
     "testability_on_existing_walk_forward": "Medium-high: player box-score inputs and walk-forward folds exist; needs a new per-player latent-state fit plus rung-PMF simulation, then scoring against F1/F2 and F3 real asks.",
     "rationale": "Not in MASTER_FINDINGS (no Yeo-Johnson transform or LM-T dynamic rating); MASTER has NB2/ZINB/Skellam/hierarchical models but not this skew-transform state-space model."},
    {"rank": 3, "item_id": "S07-21", "label": "NEW",
     "title": "Huang-Stoll three-way bid-ask spread decomposition",
     "expected_impact_on_high_prob_alt_legs": "Low-to-medium: primarily execution/maker and live cash-out timing, not pregame hit rate; could reduce adverse-selection cost on maker fills and improve quote placement.",
     "testability_on_existing_walk_forward": "Medium: needs signed trade/quote series in quote_time_log and shadow_sim; maker claims must use FBQ-400 maker_fill_simulator.py on fbq404_work/shadow_sim.parquet.",
     "rationale": "Not in MASTER_FINDINGS (no Huang-Stoll structural spread decomposition); MASTER has markout/PIN/A-S requote diagnostics."},
    {"rank": 4, "item_id": "S07-15", "label": "NEW",
     "title": "Unanticipated investor sentiment line-movement hypotheses",
     "expected_impact_on_high_prob_alt_legs": "Low-to-medium: if sentiment-driven moves are noise, fading them could improve leg selection and fair-probability estimates; effect likely small after vig/fees.",
     "testability_on_existing_walk_forward": "Low-medium: needs a credible public-sentiment/public-betting proxy; quote_time_log line movement alone is not a clean sentiment measure.",
     "rationale": "Not in MASTER_FINDINGS (no sentiment features/hypotheses); testability is the limiting factor."},
]

proposed_tests = [
    {"rank": 1, "item_id": "S07-04", "item_label": "NEW",
     "title": "Correlation-adjusted ensemble variance / effective model count for high-prob alt calibration",
     "hypothesis": "Using pairwise error correlation ρ among component models to de-weight redundant families and calibrate ensemble uncertainty improves 90-99% alt-leg probability calibration and hit-rate reliability versus the current equal-weight ensemble.",
     "data": "F1 (train 2023-24 -> test 2024-25) and F2 (train 2023-24..2024-25 -> test 2025-26) component-model predictions from existing derived files; F3 Dec-2026 real Kalshi asks from multi-date quote_time_log + results.jsonl with ET slate_date (exclude Nov 28-29; coverage gate >=15 ET dates and >=23k legs). No protected DBs; no SQLite.",
     "design": "On each train fold, estimate pairwise residual correlation matrix Σ of component predictions and compute Var(mean)=σ²[ρ+(1-ρ)/L] and L_eff=1/[ρ+(1-ρ)/L]. Compare equal-weight, correlation-deweighted (w ∝ Σ^-1 1 or inverse-variance with correlation) and L_eff-scaled ensembles. Fit tail calibrator only on train-fold real-vig consensus_main; score held-out folds and F3 real asks. B=2000 game/date clustered bootstrap; BH+Holm over the pre-registered arms; no synthetic-ask ROI claims (translated_main_fair never used for ROI).",
     "exact_oos_metric": "Paired delta-Brier and delta-log-loss on p>=0.90 and 0.90-0.99 alt rungs, plus change in high-prob alt-leg hit rate vs unadjusted baseline, on F1 and F2; and F3 real-ask post-fee taker ROI with 95% date-clustered CI (coverage gate PASS). Require improvement in both folds with BH q<=0.05 and non-negative F3 real-ask ROI; no EDGE without real-ask ROI CI > 0.",
     "decision_rule": "Promote as DEPLOYABLE FIX only if both folds improve with corrected significance and F3 real-ask post-fee ROI is non-negative; otherwise report as calibration diagnostic only. No ROI/EDGE claim from synthetic/translated_main_fair rows."},
    {"rank": 2, "item_id": "S07-09", "item_label": "NEW",
     "title": "Yeo-Johnson skew-transformed dynamic athlete rating for prop rung PMFs",
     "hypothesis": "A per-player dynamic linear rating with an estimated Yeo-Johnson skew parameter λ produces better-calibrated upper-tail PMFs for 90-99% alt rungs than NB2/ZINB/market-anchor baselines.",
     "data": "F1/F2 NBA/NHL prop outcomes from existing derived walk-forward files (train 2023-24/2024-25, test 2025-26; ET slate_date joins only); F3 Dec-2026 real Kalshi asks from multi-date quote_time_log + results.jsonl (exclude Nov 28-29; coverage gate >=15 ET dates and >=23k legs). No protected DBs; no SQLite.",
     "design": "Fit λ and player random-walk ability dynamics on train fold only; generate rung PMFs by simulation (>=10k draws per player-game) with game-centering; compare against frozen NB2/ZINB and market-anchor baselines. Evaluate on held-out F1/F2 and F3 real asks; B=2000 game/date clustered bootstrap; BH+Holm; any maker-priced claim must use maker_fill_simulator.py on fbq404_work/shadow_sim.parquet with strict min ask <= L at bid and bid+1c and adverse-selection haircut.",
     "exact_oos_metric": "Paired delta-Brier and delta-log-loss on p>=0.90 and 0.90-0.99 alt rungs and tail ECE on F1/F2, plus F3 real-ask post-fee taker ROI with 95% date-clustered CI (coverage gate PASS). Require both folds improve with BH q<=0.05 and non-negative F3 real-ask ROI; no synthetic-ask ROI claims.",
     "decision_rule": "Promote as distributional DEPLOYABLE FIX only if both folds improve with corrected significance and F3 real-ask post-fee ROI is non-negative; no EDGE without real-ask ROI CI > 0."},
    {"rank": 3, "item_id": "S07-21", "item_label": "NEW",
     "title": "Huang-Stoll spread decomposition for maker/adverse-selection timing",
     "hypothesis": "Estimating adverse-selection α, inventory β, order-processing 1-α-β and trade-reversal π from quote/trade changes improves prediction of post-fill markout and maker quote placement versus a baseline fill-conditioned policy.",
     "data": "F3 Dec-2026 multi-date quote_time_log with ET slate_date (exclude Nov 28-29; coverage gate >=15 ET dates and >=23k legs); shadow_sim.parquet for maker fill simulation; real Kalshi asks only for ROI; no protected DBs; do not look for raw shadow_quotes.db.",
     "design": "Construct signed trade indicator Q_t and midpoint changes from train dates only; estimate α, β, π simultaneously from trade-reversal and quote-change equations; use α/π to gate maker quote placement and cash-out timing. Evaluate fills with maker_fill_simulator.py against research/freebuff_runs/fbq404_work/shadow_sim.parquet using strict min ask <= L at bid and bid+1c. B=2000 date-clustered bootstrap; BH+Holm; report descriptive-only if coverage gate fails.",
     "exact_oos_metric": "OOS log-loss and Brier for next-quote direction and |Δp|>=2pp, plus fill-conditional post-fee maker ROI/edge from maker_fill_simulator.py with the empirical adverse-selection haircut included; require coverage gate PASS (>=15 ET dates, >=23k legs) and improvement after adverse-selection simulation. No pregame alt-leg ROI/EDGE claim.",
     "decision_rule": "Promote only as execution/timing diagnostic if both markout prediction and fill-conditional maker metrics improve after adverse-selection simulation; otherwise stop and report diagnostic only."},
]

item_chunks = sorted({c for it in items for c in it["chunk_indices"]})
low = [0,1,3,4,6,7,20,21,22,23,26,27,28,29,32,33,35,41,42,46,48,49,50,53,54,57,59,62,63,64,65,66,67,72,73,75,77,84,86,93,96,98,103,105,109,113,114,119,124,127,129,136,138]
noise = [11,16,19,25,31,36,37,38,43,51,55,60,61,69,76,79,80,83,87,89,91,92,95,97,100,101,102,107,111,112,115,116,118,120,121,122,126,128,130,134,135,137]
garbled = [34,94,110,123,131,133]
all_assigned = item_chunks + low + noise + garbled
assert len(all_assigned) == 139, (len(all_assigned), sorted(set(range(139)) - set(all_assigned)), [x for x in set(all_assigned) if all_assigned.count(x) > 1])
assert len(set(all_assigned)) == 139

chunk_disposition = {}
for it in items:
    for c in it["chunk_indices"]:
        chunk_disposition[str(c)] = it["id"]
for c in low:
    chunk_disposition[str(c)] = "LOW"
for c in noise:
    chunk_disposition[str(c)] = "NOISE"
for c in garbled:
    chunk_disposition[str(c)] = "GARBLED"

label_counts = {}
for it in items:
    label_counts[it["label"]] = label_counts.get(it["label"], 0) + 1

doc_ids = {it["id"]: it["doc_ids"] for it in items}
unique_docs = sorted({c["id"].split("#")[0] for c in idx})

out = {
    "task_id": "SCRIBD-B07",
    "title": "Scribd batch 07 extraction: implementable modeling/pricing ideas",
    "date": "2026-12-26",
    "inputs": {
        "batch": "research/discovery/scribd_docs/corpus/freebuff_batches/batch_07.md",
        "chunks": 139,
        "unique_docs": len(unique_docs),
        "compared_against": [
            "research/freebuff_runs/MASTER_FINDINGS.md",
            "research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md",
        ],
    },
    "method": "Read all 139 batch_07 chunks (condensed digest plus full-text raw reads of formula-dense and relevant chunks); extracted concrete formulas, distributions, pricing rules, features and calibration/validation methods; labeled each vs MASTER_FINDINGS.md; ranked NEW items; proposed at most 3 follow-up tests with exact OOS metrics. Read-only: no protected DBs opened, no SQLite, no live processes, no credentials, no git commit/push.",
    "mapping_keys": ["alt-leg probability", "prop distribution", "SGP/correlation", "ladder construction", "live cash-out", "sizing", "grading", "calibration/validation", "execution/maker fills", "market timing", "other"],
    "label_counts": label_counts,
    "coverage": {
        "chunks_total": 139,
        "unique_docs": len(unique_docs),
        "substantive_chunks_mapped_to_items": len(item_chunks),
        "low_relevance_chunks": low,
        "noise_or_out_of_scope_chunks": noise,
        "garbled_or_unreadable_chunks": garbled,
        "chunk_disposition": chunk_disposition,
    },
    "items": items,
    "new_items_ranked": new_items_ranked,
    "proposed_tests": proposed_tests,
    "guardrails": [
        "Research only; no protected DBs touched; no SQLite opened; no live processes or trading APIs; no git commit/push.",
        "No synthetic-ask ROI claims: any test uses real-vig consensus_main (F1/F2) and real Kalshi asks (F3); translated_main_fair rows are probability-only and never used for ROI.",
        "ET slate_date joins for box-score/quote data; full F3 coverage gate (>=15 ET dates, >=23k legs) required; Nov 28-29 excluded.",
        "Maker-priced ROI/EDGE claims require maker_fill_simulator.py on research/freebuff_runs/fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c), with adverse-selection haircut included.",
        "Target reports were checked with git ls-files --error-unmatch and were absent/untracked before writing.",
        "No long copyrighted passages reproduced; formulas rewritten in plain notation.",
        "No item is a certified EDGE; all labels are extraction labels vs MASTER_FINDINGS, not trading verdicts.",
    ],
    "notes": [
        "Unique parsed document ids: 113 (task text said 118 pre-filtered docs); 139 chunks.",
        "Most of batch_07 is soccer-match prediction, generic ML/calibration notes, binary-options material, coaching playbooks and garbled PDFs already covered by MASTER_FINDINGS; 16 PARTIAL and 6 KNOWN items.",
        "The 4 NEW items are S07-04 (correlated-model ensemble variance / effective model count), S07-09 (Yeo-Johnson dynamic athlete rating model), S07-15 (investor-sentiment line-movement hypotheses) and S07-21 (Huang-Stoll three-way spread decomposition).",
        "Two NEW-looking items are duplicates of earlier batches not yet in MASTER: S07-13 compound Poisson-Skellam duplicates SCRIBD-B03 S03-14; S07-24 favorite-longshot bias duplicates SCRIBD-B03 S03-12 (labelled PARTIAL here because batch-07 adds only literature context).",
        "Chunks 34, 110, 123, 131, 133 are garbled/private-font encoded. Chunks 125/132 use a glyph-substitution encoding and are only partly legible; S07-26 is inferred from the legible math and words and marked PARTIAL.",
        "No item is a certified EDGE; all labels are extraction labels vs MASTER_FINDINGS, not trading verdicts.",
    ],
}

json_path = os.path.join(RUN, "scribd_b07_extraction.json")
json.dump(out, open(json_path, "w"), indent=1)
print("wrote", json_path, "items", len(items), "labels", label_counts)

# Markdown
def esc(x):
    return str(x).replace("|", "\\|").replace("\n", " ")

lines = []
lines.append("# Scribd batch 07 extraction (SCRIBD-B07)\n")
lines.append(f"Date: 2026-12-26. Input: `research/discovery/scribd_docs/corpus/freebuff_batches/batch_07.md` (139 chunks; {len(unique_docs)} unique document ids parsed). Compared against `research/freebuff_runs/MASTER_FINDINGS.md` and `research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md`.\n")
lines.append("Method: read all 139 chunks (condensed digest plus full raw reads of formula-dense/relevant chunks); extracted formulas, distributions, pricing rules, features and calibration/validation methods; labeled each vs MASTER_FINDINGS; ranked NEW items; proposed at most 3 follow-up tests with exact OOS metrics. Read-only: no protected DBs opened, no SQLite, no live processes, no credentials, no git commit/push. Target files were checked with `git ls-files --error-unmatch` and did not exist/tracked before writing.\n")
lines.append("\n## 1. Coverage\n")
lines.append(f"- Chunks read: **139 / 139**; unique parsed documents: **{len(unique_docs)}**.")
lines.append(f"- Substantive chunks mapped to extracted items: **{len(item_chunks)}**.")
lines.append(f"- Low-relevance background chunks: {len(low)} (indices: {', '.join(map(str, low))}).")
lines.append(f"- Noise / out-of-scope chunks: {len(noise)} (indices: {', '.join(map(str, noise))}).")
lines.append(f"- Garbled / unreadable chunks: {len(garbled)} (indices: {', '.join(map(str, garbled))}); chunks 125/132 are partly legible glyph-substitution text and are mapped to S07-26.")
lines.append("- Chunk 0..138 dispositions are recorded in the JSON `coverage.chunk_disposition`.")
lines.append(f"\nLabel counts: **NEW={label_counts.get('NEW',0)}, PARTIAL={label_counts.get('PARTIAL',0)}, KNOWN={label_counts.get('KNOWN',0)}**.\n")
lines.append("\n## 2. Extracted items\n")
lines.append("| ID | Doc id / URL | Item (description) | Formula (plain notation) | Maps to | Label | MASTER reference |")
lines.append("|---|---|---|---|---|---|---|")
for it in items:
    urlstr = "; ".join(it["urls"])
    lines.append("| " + " | ".join([
        it["id"],
        f"{esc(', '.join(it['doc_ids']))} — {esc(urlstr)}",
        f"**{esc(it['title'])}**: {esc(it['description'])}",
        esc(it["formula"]),
        esc(", ".join(it["maps_to"])),
        f"**{it['label']}**",
        esc(it["master_reference"]),
    ]) + " |")
lines.append("\n## 3. NEW items ranked\n")
lines.append("Ranked by expected impact on high-probability alt-leg hit rates and testability on existing walk-forward data.\n")
for r in new_items_ranked:
    lines.append(f"{r['rank']}. **{r['item_id']} — {r['title']}** (NEW)")
    lines.append(f"   - Expected impact: {r['expected_impact_on_high_prob_alt_legs']}")
    lines.append(f"   - Testability: {r['testability_on_existing_walk_forward']}")
    lines.append(f"   - Rationale: {r['rationale']}")
lines.append("\n## 4. Proposed follow-up tests (at most 3)\n")
for t in proposed_tests:
    lines.append(f"### Test {t['rank']} ({t['item_label']}, {t['item_id']}): {t['title']}\n")
    lines.append(f"- **Hypothesis:** {t['hypothesis']}")
    lines.append(f"- **Data:** {t['data']}")
    lines.append(f"- **Design:** {t['design']}")
    lines.append(f"- **Exact OOS metric:** {t['exact_oos_metric']}")
    lines.append(f"- **Decision rule:** {t['decision_rule']}\n")
lines.append("\n## 5. Guardrails and caveats\n")
for g in out["guardrails"]:
    lines.append(f"- {g}")
lines.append("- Coverage: 38 substantive chunks -> 26 items (" + str(label_counts) + "); low/noise/garbled chunks listed in Section 1 and JSON.")
lines.append("- Unique parsed doc ids: 113 (task text said 118 pre-filtered docs); 139 chunks parsed cleanly with 0 parse failures.")
lines.append("- JSON companion: `research/freebuff_runs/scribd_b07_extraction.json`.\n")

md_path = os.path.join(RUN, "scribd_b07_extraction.md")
open(md_path, "w").write("\n".join(lines))
print("wrote", md_path, "lines", len(lines))
