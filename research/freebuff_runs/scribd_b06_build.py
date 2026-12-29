#!/usr/bin/env python3
"""Build scribd_b06_extraction.json and validate chunk coverage (0..138)."""
import json, os, re

ROOT = "/workspace/master-betting"
BATCH = os.path.join(ROOT, "research/discovery/scribd_docs/corpus/freebuff_batches/batch_06.md")
OUT_JSON = os.path.join(ROOT, "research/freebuff_runs/scribd_b06_extraction.json")

text = open(BATCH, encoding="utf-8").read()
parts = re.split(r"\n## \[", text)
chunks_meta = []
for p in parts[1:]:
    m = re.match(r"([^\]]+)\]\s*(.*)\nurl:\s*(\S+)\s*\|\s*bucket:\s*([^|]+)\|\s*score:\s*([\d.]+)\s*\|\s*formula_density:\s*([\d.]+)\s*\|\s*master_overlap:\s*([\d.]+)\n(.*)", p, re.S)
    cid, title, url, bucket, score, fd, ov, body = m.groups()
    chunks_meta.append({"ref": cid.strip(), "doc_id": cid.strip().split("#")[0], "title": title.strip(),
                        "url": url.strip(), "bucket": bucket.strip()})
N = len(chunks_meta)
assert N == 139, N

def docs_for(indices):
    out, seen = [], set()
    for i in indices:
        c = chunks_meta[i]
        key = (c["doc_id"], c["url"])
        if key in seen:
            for d in out:
                if (d["doc_id"], d["url"]) == key:
                    if c["ref"] not in d["chunk_refs"]:
                        d["chunk_refs"].append(c["ref"])
                    if i not in d["chunk_indices"]:
                        d["chunk_indices"].append(i)
            continue
        seen.add(key)
        out.append({"doc_id": c["doc_id"], "url": c["url"], "doc_title": c["title"],
                    "chunk_indices": [i], "chunk_refs": [c["ref"]]})
    return out

ITEMS = [
 dict(id="S06-01", title="Hierarchical lognormal player-parameter prior reconstructed from per-player posteriors",
  description="Empirical-Bayes hierarchy learns the between-player spread of a per-player parameter from all players; hyperparameters are estimated by post-processing individual-player posterior samples instead of joint MCMC.",
  formula="mu_parent_i ~ LogNormal(nu, sigma^2); nu ~ Uniform(1,100); sigma ~ Uniform(0,10); C_i ~ Beta(1,2); D_i ~ Beta(1,5); p(nu,sigma | {D_i}) proportional to p(nu,sigma) * product_i E[ f(mu_parent_i|nu,sigma) / pi(mu_parent_i) ]; per-player posterior expectations give the pooled prior for each player.",
  mapping=["alt-leg probability","prop distribution"], label="PARTIAL",
  master_ref="FBQ-213 (hierarchical EB low-sample props), FBQ-257 (EB-ZINB player shape), FBQ-039 (EB random-effects filter cells), FBQ-342 (hierarchical player effects).",
  note="Variant of the existing hierarchical EB shrinkage stack; the specific lognormal hyperprior reconstruction from individual posteriors is not separately certified.",
  chunk_indices=[1]),
 dict(id="S06-02", title="Probability-calibration toolbox: Platt, isotonic PAV, Brier, 10-bin ECE with CV calibration fitting",
  description="Post-hoc calibration pipeline comparing sigmoid (Platt) scaling, non-parametric isotonic Pool-Adjacent-Violators, Brier score and 10-bin Expected Calibration Error under stratified K-fold CV.",
  formula="Platt: p_cal = sigmoid(a*score + b); isotonic: non-decreasing step fit by PAV minimizing squared error; Brier = mean (p_hat - y)^2; ECE = sum_b (n_b/N) * |mean p_hat_b - mean y_b| over 10 bins.",
  mapping=["calibration/validation"], label="KNOWN",
  master_ref="FBQ-029 (calibration methods sweep: Beta/Platt/temperature, Venn-Abers p0/isotonic, ECE), FBQ-033 (real-ask calibration map), GH-008 (conformal/Venn-Abers coverage gate).",
  note="Textbook calibration methods already implemented and evaluated.",
  chunk_indices=[12]),
 dict(id="S06-03", title="Compound Poisson + Skellam jump model for in-play odds path with Monte Carlo forecast",
  description="Pre-kickoff last-traded odds path modelled as a compound Poisson process with Skellam-distributed jump sizes; intensity from trade count per minute, jump parameters by MLE, 10,000-path Monte Carlo forecast of the final 10 minutes.",
  formula="v_hat = N_jumps / T (jumps per minute); each jump ~ Skellam(lambda1, lambda2) (difference of two Poissons); simulate 10,000 paths over horizon h to get mean, quantiles, P(jump>0) and P(jump<0); train on 80 min pre-tip, test on final 10 min before kickoff.",
  mapping=["live cash-out","execution/maker fills"], label="PARTIAL",
  master_ref="FBQ-195 (Skellam & ZINB tail equations), FBQ-223 (continuous-time inhomogeneous Skellam scoring), FBQ-558 (NHL zero-inflated Skellam), FBQ-007 (live pricing and cash-out), FBQ-028 (survival/hazard cash-out policy).",
  note="Skellam is known for scoring rates and cash-out DP is built; applying a compound-Poisson Skellam jump process to the odds-trajectory/quote path for live cash-out is a variant not yet tested.",
  chunk_indices=[15]),
 dict(id="S06-04", title="Multinomial-logit market-efficiency test with parametric-bootstrap size control",
  description="Tests multi-outcome probability forecasts with multinomial-logit LR/Wald/LM statistics; parametric bootstrap (NB=100 to 10,000) shows independent binary logits are oversized while multinomial logit holds nominal size.",
  formula="simulate y_b ~ Multinomial(N_B, P_hat) for b=1..NB; estimate multinomial logit on each bootstrap sample; compute LR, Wald, LM statistics with asymptotic chi-square p-values; empirical rejection rate at 1/5/10% should match nominal; multinomial logit fits p_k = exp(X beta_k)/sum_j exp(X beta_j) versus independent binary logits.",
  mapping=["calibration/validation","alt-leg probability"], label="NEW",
  master_ref="No multinomial-logit efficiency test with parametric-bootstrap size control in MASTER_FINDINGS; nearest are binary Brier/log-loss calibration (FBQ-011, FBQ-033) and clustered bootstrap CIs (FBQ-019/FBQ-011).",
  note="Generalises the binary efficiency check to multi-outcome/multi-bin calibration and adds a bootstrap critical-value gate; testable on existing walk-forward panels as a recalibration layer.",
  chunk_indices=[26]),
 dict(id="S06-05", title="Zero-inflated Poisson / truncated negative binomial with ability-difference linear predictors for p0 and lambda",
  description="Bayesian ZIP / zero-inflated truncated-negative-binomial count model where zero-inflation and rate depend on covariate ability differences; DIC selection and posterior-predictive checks.",
  formula="Y_g = O_g + W_g*Y_Bg + (1-W_g)*Y_Ag; O_g ~ ZIPoisson(p0_g, lambda_g); logit(p0_g) = m + delta*(alpha_A - alpha_B) + gamma*(beta_A - beta_B); log(lambda_g) = eta; delta,gamma ~ N(0,1); eta ~ half-Normal(0,10^2); ZIP truncated-NB selected by DIC; PPC compares posterior-predicted vs observed frequencies.",
  mapping=["prop distribution","alt-leg probability"], label="PARTIAL",
  master_ref="FBQ-023 (ZINB/Hurdle/quantile alt rungs), FBQ-035 (coherent ZINB/Hurdle ladder), FBQ-108 (ZINB vs translated-fair by blowout regime), FBQ-195 (Skellam/ZINB extreme tails), FBQ-232 (3PM zero-inflated NO rungs).",
  note="Variant adding covariate-dependent zero-inflation (logit p0) and rate (log lambda) linear predictors plus truncated-NB tail; not separately tested vs existing ZINB/Hurdle.",
  chunk_indices=[29]),
 dict(id="S06-06", title="Monte Carlo season simulation with 5th-95th percentile posterior-predictive intervals and shrinkage check",
  description="Simulate many seasons from a hierarchical model and compare observed team totals to simulated 5-95% intervals; high-scoring teams sit near the upper simulated bound, showing shrinkage of extremes toward the mean.",
  formula="for s=1..S simulate season outcomes; for each team compute q05, median, q95 of simulated points/goals-for/goals-against; compare observed value to interval; relative_upper = q95 - median, relative_lower = median - q05; large observed-minus-median signals shrinkage.",
  mapping=["prop distribution","calibration/validation"], label="PARTIAL",
  master_ref="FBQ-194, FBQ-213 (hierarchical Bayesian player models), FBQ-016/FBQ-048 (slate simulations), FBQ-007 (cash-out simulation).",
  note="Standard posterior-predictive simulation variant; useful as a shrinkage diagnostic rather than new pricing logic.",
  chunk_indices=[40]),
 dict(id="S06-07", title="Prediction-market vs sportsbook parity and parlay hold comparison",
  description="Descriptive comparison showing Kalshi and FanDuel implied probabilities track within a small margin; reported multi-leg parlay holds about 26.4% Kalshi, 23.9% DraftKings, 24.9% FanDuel, with FanDuel as a Kalshi parlay liquidity provider.",
  formula="implied probability = 1/odds; parity check: |p_Kalshi - p_sportsbook| small over time; parlay hold = 1 - product(fair leg probs) / product(offered prices) or reported percentage margin (~24-26%).",
  mapping=["SGP/correlation","pricing"], label="KNOWN",
  master_ref="FBQ-018 (Dabble vs Kalshi hold/gap), FBQ-034 (fee drag by price band, maker vs taker), FBQ-009/FBQ-032 (parlay price construction and RFQ tax).",
  note="Market-context confirmation of already-modelled parlay hold/RFQ tax; no new formula.",
  chunk_indices=[51]),
 dict(id="S06-08", title="Odds-to-probability conversion, vig decomposition and proportional normalization",
  description="Bookmaker implied probability p_i = 1/o_i includes commission kappa_i > 0; proportional odds normalization divides inverse odds by their sum and assumes the margin is allocated proportionately.",
  formula="p_i = 1/o_i; bookmaker forecast p_i = E(y_i|I_i) + kappa_i (kappa_i>0); normalized p_i_norm = (1/o_i) / sum_j (1/o_j); forecast error eps_i = y_i - p_i has expectation -kappa_i under efficiency.",
  mapping=["alt-leg probability","calibration/validation"], label="KNOWN",
  master_ref="FBQ-011 (book calibration, leave-one-book-out consensus, under-bias decomposition), FBQ-033 (real-ask calibration map), GH-003 (cross-book closing under-bias).",
  note="Already the basis of consensus_main/vig handling; the paper's critique of proportional normalization is a reminder to test margin-removal variants.",
  chunk_indices=[60]),
 dict(id="S06-09", title="Bookmaker consensus (average odds / wisdom of crowds) as aggregate probability predictor",
  description="Average odds across many bookmakers is treated as an ensemble prediction that outperforms individual books; bookmakers adjust prices from demand flow and limit winning accounts.",
  formula="p_consensus = aggregate_i(p_i) across books (average odds or average implied probability, optionally vig-normalized); ensemble error shrinks versus single-book error as the number of independent books increases.",
  mapping=["alt-leg probability","grading"], label="KNOWN",
  master_ref="FBQ-011 (leave-one-book-out consensus and under-bias), GH-003, FBQ-019 (market timing regimes), consensus_main throughout F1/F2.",
  note="Consensus bookmaker baseline is already core; no new estimator surfaced.",
  chunk_indices=[61]),
 dict(id="S06-10", title="Stackelberg bookmaker pricing with overround, Kelly bettors and belief-dispersion SOSD",
  description="Equilibrium model of a bookmaker facing Kelly-optimal bettors with heterogeneous beliefs; optimal prices with overround must deviate from the bookmaker's own belief, and more dispersed bettor beliefs increase bookmaker profit.",
  formula="overround a+b > 1; optimal prices satisfy 1 - b* < g < a* where g is bookmaker belief; profit lower bound u* >= (g - E[p_t])^2; second-order stochastic dominance SOSD: F1 >=_SOSD F2 iff integral_0^Z F1(z)dz <= integral_0^Z F2(z)dz for all Z in (0,1).",
  mapping=["pricing","sizing"], label="NEW",
  master_ref="No Stackelberg/SOSD pricing model in MASTER_FINDINGS; nearest are FBQ-011 (book calibration/under-bias), FBQ-034 (fee drag), FBQ-012 (bankroll sizing), FBQ-018 (parlay hold).",
  note="New market-structure theory explaining favourite-longshot bias and hold from belief dispersion; testable only through observable proxies (cross-book dispersion, overround split), not a direct leg generator.",
  chunk_indices=[62]),
 dict(id="S06-11", title="Inventory-based market-making spread decomposition and midpoint skew",
  description="Dealer spread separates adverse-selection/information cost from inventory cost; quote midpoint shifts with inventory while spread is independent of inventory in the basic model.",
  formula="spread S = a + b = 2*(A + lambda*q); midpoint m = (ask+bid)/2 = p* - beta*I; ask = m + S/2; bid = m - S/2; inventory I tilts the quote midpoint away from fundamental p*.",
  mapping=["live cash-out","execution/maker fills"], label="PARTIAL",
  master_ref="GH-009 (binary Avellaneda-Stoikov inventory/adverse-selection requote policy), FBQ-646 (A-S skewed maker cancel-replace), FBQ-218 (passive quote toxicity filter), maker_fill_simulator.",
  note="Variant of the existing A-S inventory/uncertainty maker model; explicit spread decomposition is useful framing for live cash-out and maker quotes.",
  chunk_indices=[64]),
 dict(id="S06-12", title="Sequential-trade Bayesian value updating from buy/sell order flow (PIN-style)",
  description="Market-maker updates the probability of a high asset value from the direction of order flow; conditional probabilities combine informed and noise-trader arrival rates.",
  formula="P(v=vH | buy) = P(buy|vH)*theta / [P(buy|vH)*theta + P(buy|vL)*(1-theta)]; with P(buy|vH)=mu+(1-mu)*gamma, P(buy|vL)=(1-mu)*gamma, P(v=vH|buy) = mu*theta / [mu*theta + (1-mu)*gamma] (example 5/8); E[v|buy] = P(vH|buy)*vH + (1-P(vH|buy))*vL.",
  mapping=["live cash-out","execution/maker fills"], label="PARTIAL",
  master_ref="FBQ-218 (passive quote toxicity filter), FBQ-253 (ask-gap and toxicity-aware dynamic execution router), FBQ-040 lineage (adverse-selection markouts), GH-009 (A-S requote policy).",
  note="Sequential-trade Bayesian value update is a theoretical cousin of the existing toxicity/markout features; no new tradeable feature without order-flow labels.",
  chunk_indices=[23]),
 dict(id="S06-13", title="Digital (binary) option pricing D*exp(-r*tau)*N(d2) and digital-strike ladder",
  description="Path-independent binary payoff paying fixed Q if spot ends above strike; Black-Scholes value is discounted normal probability; a series of digital strikes approximates a full density.",
  formula="payoff = Q if S_T > K else 0 (call) or Q if S_T < K else 0 (put); value = Q*exp(-r*tau)*N(d2) with d2 = [ln(S/K) + (r - q - sigma^2/2)*tau] / (sigma*sqrt(tau)); digital ladder: sum_k Q_k*exp(-r*tau)*N(d2_k) approximates a distribution over strikes.",
  mapping=["live cash-out","pricing"], label="PARTIAL",
  master_ref="FBQ-007 (live pricing and cash-out), FBQ-028 (survival/hazard live cash-out policy).",
  note="Trading a Kalshi/SGP binary as a digital option on a latent game-state diffusion is a closed-form variant of the existing cash-out DP; no direct test in MASTER.",
  chunk_indices=[89,112]),
 dict(id="S06-14", title="Market-making fill probability from order-book shape and inventory-penalized quoting",
  description="Limit-order fill probability depends on quote depth delta through a flexible non-increasing order-book shape function; optimisation maximises expected terminal wealth minus an inventory penalty.",
  formula="fill probability h(delta) in [0,1], non-increasing and twice differentiable in depth delta; depth vector kappa controls shape; inventory q_t = N-_t - N+_t; choose buy/sell depths delta_+, delta_- to maximise E[terminal wealth] - Phi*inventory penalty; alpha_t short-term drift `influential order` probability p.",
  mapping=["execution/maker fills","live cash-out"], label="PARTIAL",
  master_ref="FBQ-646 (Poisson quote-arrival / A-S skewed maker cancel-replace policy), GH-009 (binary A-S fair value and fractional Kelly), maker_fill_simulator (FBQ-400).",
  note="Order-book-shape fill-probability variant of existing maker fill/adverse-selection simulation.",
  chunk_indices=[117]),
 dict(id="S06-15", title="Dirichlet-multinomial Bayesian updating of multi-outcome probabilities",
  description="Dirichlet prior over win/draw/loss probabilities updated by outcome counts to a Dirichlet posterior predictive; used to compare Bayesian and Kelly betting strategies.",
  formula="p ~ Dirichlet(alpha_win, alpha_draw, alpha_loss); observing counts c gives p|D ~ Dirichlet(alpha + c); posterior predictive p(x=e|D) = (alpha_e + c_e)/(sum_j alpha_j + N); online updates absorb each new match count c_e.",
  mapping=["alt-leg probability","prop distribution"], label="PARTIAL",
  master_ref="FBQ-651 (compound Dirichlet-Multinomial FFT for PTS components), FBQ-213/FBQ-257 (Beta/EB shrinkage), FBQ-095 (Dirichlet calibration).",
  note="Dirichlet-multinomial updating is already used for multinomial component counts; applying it to match/prop outcome buckets is a variant of Beta-binomial EB.",
  chunk_indices=[131]),
 dict(id="S06-16", title="Survival copula for joint exceedance probabilities",
  description="Joint survival probability of two variables written via marginal survivals and a copula on the survival margins; useful for same-game under/over or NO-stack correlation.",
  formula="S(t1,t2) = Pr(T1>t1, T2>t2) = S1(t1) + S2(t2) - 1 + C(1 - S1(t1), 1 - S2(t2)); survival copula C_bar(u1,u2) = u1 + u2 - 1 + C(1-u1, 1-u2).",
  mapping=["SGP/correlation"], label="KNOWN",
  master_ref="FBQ-069 (same-game under-shock tail copula), FBQ-119/FBQ-193/FBQ-221/FBQ-376 (copula/parlay dependence), FBQ-048 (cross-game slate latent factor), GH-007.",
  note="Standard survival-copula identity; same-player tail dependence already tested.",
  chunk_indices=[5]),
 dict(id="S06-17", title="Copula families, Kendall-tau inversion, tail dependence and PSD correlation repair",
  description="Gaussian, Student-t, Gumbel, Clayton, Frank and Joe copulas; Kendall tau inversion to dependence parameter; Gaussian has zero tail dependence for rho<1 while t-copula has symmetric tail dependence; PSD repair by diagonal scaling.",
  formula="C_Gauss(u,v)=Phi_Sigma(Phi^-1(u),Phi^-1(v)); t-copula adds df nu with tail lambda_L=lambda_U=2*t_{nu+1}(-sqrt((nu+1)(1-rho)/(1+rho))); Gumbel C=exp(-[(-ln u)^theta+(-ln v)^theta]^(1/theta)); Clayton C=(u^-theta+v^-theta-1)^(-1/theta); Frank/Archimedean C=psi^-1(psi(u)+psi(v)); rho = sin(pi*tau/2) from Kendall tau; PSD fix: A_ij <- A_ij/sqrt(A_ii*A_jj).",
  mapping=["SGP/correlation"], label="KNOWN",
  master_ref="FBQ-069, FBQ-119, FBQ-193, FBQ-221, FBQ-376, FBQ-048, GH-007; same-player tail dependence restricted to NO Clayton ~0.45-0.48 / YES t nu=3 ~0.14-0.15.",
  note="Copula theory already explored in depth; no new dependence family beyond what is in MASTER.",
  chunk_indices=[0,2,3,4,7,8,9,19,36,52]),
 dict(id="S06-18", title="Monte Carlo consistency acceptance test for dependence fits (+/-2 SE on Kendall tau and Spearman rho)",
  description="Validation gate: simulated dependence statistics from a fitted copula must fall within two standard errors of empirical Kendall tau and Spearman rho, else reject the family.",
  formula="accept if |tau_model - tau_hat| < 2*SE(tau_hat) and |rho_S,model - rho_S,hat| < 2*SE(rho_hat); tau = 4*integral C dC - 1; rho_S = 12*integral u*v dC - 3 (computed by Monte Carlo from fitted copula).",
  mapping=["calibration/validation","SGP/correlation"], label="PARTIAL",
  master_ref="FBQ-069/FBQ-119/FBQ-193 (copula fit/tail dependence), FBQ-048 (latent factor validation); no explicit +/-2SE Monte Carlo consistency gate in MASTER.",
  note="Cheap validation add-on to existing copula fits; not a new pricing formula.",
  chunk_indices=[2]),
 dict(id="S06-19", title="Liquidity and order-flow toxicity metrics: VPIN, effective/realized spread, Amihud, Roll",
  description="Liquidity/toxicity formulas computed from tick data or daily volume; useful for measuring execution cost and adverse selection in thin prop markets.",
  formula="VPIN = sum |V_buy - V_sell| / (n * V_total); effective spread ES = 2*|P_trade - Midpoint|; realized spread RS = 2*D*(P_trade - Midpoint_{t+tau}); Amihud ILLIQ = |R_{i,d}| / DVol_{i,d}; Roll spread = 2*sqrt(-Cov(Delta P_t, Delta P_{t-1})); matching FIFO vs pro-rata and order types (iceberg, IOC, post-only).",
  mapping=["execution/maker fills","live cash-out"], label="PARTIAL",
  master_ref="FBQ-218 (passive quote toxicity filter with cross-book dispersion features), FBQ-253 (toxicity-aware dynamic execution router), FBQ-040 lineage (maker adverse-selection markouts), maker_fill_simulator (FBQ-400).",
  note="VPIN/realized-spread formulas are not explicitly in MASTER, but the toxicity/markout concept and features are already tested; needs tick-level Kalshi trade data to add value.",
  chunk_indices=[33]),
 dict(id="S06-20", title="Hierarchical Bayesian logistic regression with group-specific intercepts and slopes (player/position grouping)",
  description="Bayesian logistic model where coefficients vary by group (player, position); baseline logit(p) with distance/angle interactions plus grouped terms; Bayesian hierarchical priors improve small-sample robustness.",
  formula="logit(p_i) = beta0 + beta1*distance + beta2*angle + beta3*(distance*angle) + ... ; grouped form logit(p_ik) = beta0_k + sum_j beta_jk * X_ji; k=1..K groups; beta_jk ~ Normal(mu_j, sigma_j^2) with hyperpriors; group-specific intercepts and slopes.",
  mapping=["prop distribution","alt-leg probability"], label="KNOWN",
  master_ref="FBQ-194, FBQ-213, FBQ-257, FBQ-342 (hierarchical Bayesian player/position effects), FBQ-027 lineage (xG logistic models).",
  note="Hierarchical Bayesian grouped logistic is already the modelling family in use for props/xG.",
  chunk_indices=[27]),
 dict(id="S06-21", title="Ensemble soft voting and XGBoost additive second-order training with leaf regularization",
  description="Soft voting averages predicted probabilities across models; XGBoost adds trees sequentially with a second-order Taylor expansion of the loss and L2 leaf-weight regularization.",
  formula="soft vote p = (1/M) sum_m p_m; additive training yhat^(t) = yhat^(t-1) + f_t(x); loss approx = sum_i [g_i f_t(x_i) + 0.5*h_i f_t(x_i)^2] + Omega(f_t), Omega = gamma*T + 0.5*lambda*sum_j w_j^2; g_i, h_i first/second derivatives of loss at yhat^(t-1).",
  mapping=["prop distribution","calibration/validation"], label="KNOWN",
  master_ref="FBQ-040 (sklearn MLP + HistGBDT/LightGBM residual-over-market-logit sweep), FBQ-025 (deep tabular vs GBDT), FBQ-220 (multi-family model stack), FBQ-077 (leak-free offset-GBDT).",
  note="Already the standard model family; no new method.",
  chunk_indices=[72,91]),
 dict(id="S06-22", title="Betting-market equilibrium with bettor belief dispersion, overround and favourite-longshot bias",
  description="Monopoly/oligopoly model where bettors have heterogeneous beliefs around true probability; bookmaker sets favourite/longshot odds to maximise profit, generating overround and favourite-longshot bias; predicted bet volumes differ by outcome type.",
  formula="bettor beliefs ~ N(mu, sigma^2) around true win probability; bookmaker chooses odds O to maximise expected profit under demand; overround = sum_j (1/O_j) - 1 > 0; loss rate by favourite/longshot/draw derived from truncated belief distribution; Cournot variant demand D = 1 - (1/O - p + sigma)/... (equilibrium price spreads).",
  mapping=["pricing","calibration/validation"], label="PARTIAL",
  master_ref="FBQ-011 (book calibration and under-bias decomposition), GH-003 (cross-book closing under-bias), FBQ-019 (market timing regimes), FBQ-034 (fee drag).",
  note="Empirical favourite-longshot/overround pattern already known; equilibrium derivation is theory rather than a new estimator.",
  chunk_indices=[47,55]),
 dict(id="S06-23", title="Maher independent/bivariate Poisson soccer score model with attack/defence strengths",
  description="Poisson score model with team-specific attack and defence parameters; independent Poisson describes scores reasonably, bivariate Poisson adds a small home-away score correlation; observed vs expected frequency goodness-of-fit.",
  formula="X_home ~ Poisson(lambda_h), X_away ~ Poisson(lambda_a), lambda_h = alpha_home*beta_away*gamma (home adv); compare observed vs expected frequency per goal count; bivariate Poisson decomposes X_home=Z1+Z3, X_away=Z2+Z3 with Cov(X_home,X_away)=lambda_3; Poisson slightly narrower than observed -> NB wider alternative.",
  mapping=["prop distribution","SGP/correlation"], label="KNOWN",
  master_ref="FBQ-023 (ZINB/Hurdle/quantile count models), FBQ-195/FBQ-223/FBQ-558 (Skellam/Poisson scoring), FBQ-003/FBQ-013 (same-game score correlation).",
  note="Classic Poisson/bivariate-Poisson score model; already superseded by ZINB/Skellam/NB count models.",
  chunk_indices=[38,42]),
]

# assemble items
for it in ITEMS:
    it["docs"] = docs_for(it["chunk_indices"])
    it["urls"] = sorted({d["url"] for d in it["docs"]})
# order keys like b02
KEY_ORDER = ["id","title","description","formula","mapping","label","master_ref","note","docs","chunk_indices","urls"]
ITEMS = [{k: it[k] for k in KEY_ORDER} for it in ITEMS]

# coverage classification
all_idx = set(range(N))
mapped = sorted({i for it in ITEMS for i in it["chunk_indices"]})
unreadable = [85, 92, 122]
noise = sorted([24,28,43,44,54,59,66,69,70,73,86,95,96,97,100,105,107,108,118,119,120,121,123,126,130,134,136,137])
low = sorted(all_idx - set(mapped) - set(unreadable) - set(noise))
assert set(mapped) | set(unreadable) | set(noise) | set(low) == all_idx
assert not (set(mapped) & set(unreadable)) and not (set(mapped) & set(noise)) and not (set(mapped) & set(low))

disp = [None] * N
for i in mapped:
    ids = [it["id"] for it in ITEMS if i in it["chunk_indices"]]
    disp[i] = "mapped:" + ",".join(ids)
for i in low: disp[i] = "low_relevance_background"
for i in noise: disp[i] = "noise_or_out_of_scope"
for i in unreadable: disp[i] = "unreadable"

unique_docs = sorted({c["doc_id"] for c in chunks_meta})
labels = [it["label"] for it in ITEMS]
label_counts = {"KNOWN": labels.count("KNOWN"), "NEW": labels.count("NEW"), "PARTIAL": labels.count("PARTIAL")}

new_ranked = [
 dict(rank=1, item_id="S06-04", label="NEW",
   title="Multinomial-logit market-efficiency test with parametric-bootstrap size control",
   expected_impact_on_high_prob_alt_legs="Medium: a multinomial-logit recalibration layer on rung probability bins can correct slope/intercept and mild over/under-bias on 90-99% legs, but cannot create edge where the market anchor is already best.",
   testability_on_existing_walk_forward="High: reuses existing F1/F2 alt-rung walk-forward panels and F3 Dec-2026 real-ask legs; only adds a bin-level multinomial-logit recalibration layer and bootstrap critical values.",
   rationale="Distinct from binary calibration sweeps (FBQ-029/FBQ-033): adds multi-bin/multi-outcome specification tests with parametric-bootstrap size control and a formal gate against size-distorted independent-logit tests."),
 dict(rank=2, item_id="S06-10", label="NEW",
   title="Stackelberg bookmaker pricing with overround, Kelly bettors and belief-dispersion SOSD",
   expected_impact_on_high_prob_alt_legs="Low-Medium: explains why high-prob favourites may be underpriced relative to longshots; usable as an overround/dispersion feature, but the structural parameters are not identified from our data.",
   testability_on_existing_walk_forward="Low-Medium: no bettor-belief/volume data; only observable proxies (cross-book odds dispersion, overround split) can be tested on existing walk-forward panels.",
   rationale="New theory not present in MASTER_FINDINGS, but the testable part reduces to margin-removal and dispersion-conditioned calibration, which overlaps FBQ-011/GH-003."),
]
for r in new_ranked:
    r2 = {k: r[k] for k in ["rank","item_id","label","title","expected_impact_on_high_prob_alt_legs","testability_on_existing_walk_forward","rationale"]}
    r.clear(); r.update(r2)

tests = [
 dict(rank=1, item_id="S06-04", item_label="NEW",
   title="Multinomial-logit recalibration layer with parametric-bootstrap size-controlled efficiency test",
   hypothesis="A multinomial-logit recalibration layer on binned alt-rung probabilities (plus parametric-bootstrap LR/Wald/LM size checks) improves OOS calibration of high-probability alt legs vs raw model probabilities and market anchor, without the size distortion of independent binary logit tests.",
   data="F1/F2 NBA/NHL/NFL player-prop walk-forward panels (existing fs_* parquets, Nov 28-29 excluded, zero gid overlap); F3 Dec-2026 real Kalshi alt legs (quote_time_log + results.jsonl, ET slate_date, coverage gate >=15 dates and >=23k legs, exact ceil taker fee, real-vig consensus_main / real asks only, translated_main_fair used=0).",
   design="Bin alt-rung predictions into (say) 10 probability bins x side; fit multinomial logit on train folds only; run parametric bootstrap NB in {100, 500, 2000, 10000} to verify empirical size of LR/Wald/LM at 1/5/10%; compare multinomial-logit vs independent binary logit; B=2000 date- and game-clustered bootstrap; BH+Holm; frozen_evaluator + blind_recompute; delete intermediate prediction dumps.",
   exact_oos_metric="OOS date- and game-clustered delta-Brier and delta-log-loss on alternate rungs (all rungs and 90-99% tail) vs raw model probabilities and vs B1_market_close; empirical bootstrap size within +/-1pp of nominal; require improvement in both F1 and F2 with BH q<=0.05; F3 real-ask dBrier vs Kalshi mid and post-fee ROI on real asks with coverage gate PASS.",
   decision_rule="Promote only if both folds beat raw and market, size control is nominal, and F3 is non-negative; no EDGE without real-ask ROI CI>0."),
 dict(rank=2, item_id="S06-10", item_label="NEW",
   title="Overround/dispersion-conditioned margin removal (testable proxy for Stackelberg/SOSD pricing)",
   hypothesis="When cross-book odds dispersion and overround are high, the favourite-longshot margin split widens; a dispersion-conditioned margin-removal model improves high-prob alt-leg calibration vs proportional normalization.",
   data="F1/F2 real-vig consensus_main panels and F3 Dec-2026 real Kalshi asks; ET slate_date joins, Nov 28-29 excluded, coverage gate >=15 dates and >=23k legs, exact fee, translated_main_fair used=0.",
   design="Compute cross-book implied-probability dispersion (SD across books) and overround a+b-1; compare proportional normalization vs favourite/longshot margin-split (power/logit/Shin-style) fitted on train folds; condition 90-99% alt legs on dispersion/overround terciles; B=2000 date/game-clustered bootstrap; BH+Holm; frozen_evaluator + blind_recompute.",
   exact_oos_metric="OOS date/game-clustered delta-Brier and delta-log-loss on alt rungs (all and 90-99% tail) vs proportional-normalized consensus and vs raw consensus; calibration slope/intercept and ECE by dispersion tercile; require both F1 and F2 improvements with BH q<=0.05; F3 real-ask dBrier and post-fee ROI with coverage gate PASS.",
   decision_rule="Promote margin-removal/dispersion model only if it beats proportional normalization in both folds and F3 is non-negative; no EDGE without real-ask ROI CI>0."),
 dict(rank=3, item_id="S06-05", item_label="PARTIAL",
   title="Covariate zero-inflation ZIP/truncated-NB distribution for high-prob count alt rungs",
   hypothesis="Allowing covariate-dependent zero-inflation logit(p0) and rate log(lambda) (role/usage/opponent ability differences) with a truncated-NB tail improves 90-99% alt-rung calibration vs the existing ZINB/Hurdle baseline.",
   data="F1/F2 NBA/NHL count props (points, rebounds, assists, 3PM, SOG, goals) 2023-24 to 2025-26; F3 Dec-2026 real Kalshi alt legs; ET slate_date, Nov 28-29 excluded, coverage gate >=15 dates and >=23k legs, exact fee, real-vig/real asks only.",
   design="Fit ZIP and zero-inflated truncated-NB per stat on train folds with causal role/usage/opponent differences in logit(p0) and log(lambda); keep NB2/Hurdle and FBQ-023 ZINB as baselines; map to rung probabilities; posterior-predictive check; monotonicity check; B=2000 date/game-clustered bootstrap; BH+Holm; frozen_evaluator + blind_recompute; delete intermediate prediction dumps.",
   exact_oos_metric="OOS date/game-clustered delta-Brier and delta-log-loss on alt rungs (all and 90-99% tail) vs FBQ-023 ZINB/Hurdle baseline; zero adjacent-rung monotonicity violations; require both F1 and F2 improvements with BH q<=0.05; F3 real-ask dBrier vs Kalshi mid and post-fee ROI with coverage gate PASS.",
   decision_rule="Promote only if both folds beat ZINB/Hurdle with monotonic coherence and PPC pass; no EDGE without real-ask ROI CI>0."),
]

out = {
 "task_id": "SCRIBD-B06",
 "title": "Scribd batch 06 extraction (modeling/pricing ideas for alt-leg parlay/prop system)",
 "date": "2026-12-26",
 "inputs": {
   "batch": "research/discovery/scribd_docs/corpus/freebuff_batches/batch_06.md",
   "chunks": N,
   "unique_docs": len(unique_docs),
   "compared_against": ["research/freebuff_runs/MASTER_FINDINGS.md",
                        "research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md"],
 },
 "method": "Read all 139 chunks (condensed digest plus full reads of formula-dense chunks); extracted concrete formulas, distributions, pricing rules, features and calibration/validation methods; labeled each vs MASTER_FINDINGS; ranked NEW items; proposed at most 3 follow-up tests with exact OOS metrics. Read-only: no protected DBs opened, no SQLite, no live processes, no credentials, no git commit/push.",
 "mapping_keys": ["alt-leg probability","prop distribution","SGP/correlation","ladder construction","live cash-out","sizing","grading","calibration/validation","execution/maker fills","market timing","other"],
 "label_counts": label_counts,
 "coverage": {
   "chunks_total": N,
   "unique_docs": len(unique_docs),
   "substantive_chunks_mapped_to_items": len(mapped),
   "low_relevance_chunks": low,
   "noise_or_out_of_scope_chunks": noise,
   "unreadable_chunks": unreadable,
   "chunk_disposition": disp,
   "note": "Every chunk 0..138 has a disposition in chunk_disposition. LOW = sports/ML/microstructure background with no new testable item; NOISE = tactics/playbooks/EMG/binary-option basics/crypto-bot/content-only pages; mapped = linked to items above (a chunk may map to more than one item, e.g. [2] to S06-17 and S06-18).",
 },
 "items": ITEMS,
 "new_items_ranked": new_ranked,
 "proposed_tests": tests,
 "guardrails": [
   "Research only; no protected DBs touched; no SQLite opened.",
   "No synthetic-ask ROI claims: any test must use real-vig consensus_main (F1/F2) and real Kalshi asks (F3); translated_main_fair rows are probability-only and never used for ROI.",
   "ET slate_date joins for box-score/quote data; full F3 coverage gate (>=15 ET dates, >=23k legs) required.",
   "Maker-priced ROI/EDGE claims require maker_fill_simulator.py on research/freebuff_runs/fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).",
   "Target reports were checked with git ls-files --error-unmatch: both absent/untracked before writing.",
   "No long copyrighted passages reproduced; formulas rewritten in plain notation.",
 ],
 "notes": [
   "Batch 06 is dominated by copulas, market microstructure, soccer match models, generic ML/calibration tutorials and binary-options/coaching noise already covered by MASTER_FINDINGS.",
   "Only 2 NEW items: S06-04 (multinomial-logit efficiency test with bootstrap size control) and S06-10 (Stackelberg/SOSD bookmaker pricing theory). Neither is a certified EDGE; both are extraction labels vs MASTER_FINDINGS.",
   "Proposed test 3 uses the highest-impact PARTIAL item (covariate zero-inflation ZIP/truncated-NB) because it is directly testable on existing walk-forward alt-rung data.",
 ],
}
json.dump(out, open(OUT_JSON, "w"), indent=1)
print("items:", len(ITEMS), "labels:", label_counts)
print("unique_docs:", len(unique_docs), "mapped_chunks:", len(mapped), "low:", len(low), "noise:", len(noise), "unreadable:", len(unreadable))
print("covered all:", len(set(mapped)|set(low)|set(noise)|set(unreadable)) == N, "dispositions:", len(disp))
print("wrote", OUT_JSON, os.path.getsize(OUT_JSON), "bytes")
