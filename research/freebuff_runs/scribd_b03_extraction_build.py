#!/usr/bin/env python3
"""Build SCRIBD-B03 extraction deliverables (md + json) from batch_03 chunks."""
import json, re, os, collections

R = "/workspace/master-betting/research/freebuff_runs"
BATCH = "/workspace/master-betting/research/discovery/scribd_docs/corpus/freebuff_batches/batch_03.md"
chunks_path = os.path.join(R, "_scb03_chunks.json")
if os.path.exists(chunks_path):
    chunks = json.load(open(chunks_path, encoding="utf-8"))
else:
    txt = open(BATCH, encoding="utf-8", errors="replace").read()
    parts = re.split(r"\n## \[", txt)
    chunks = []
    for part in parts[1:]:
        head, _, body = part.partition("\n")
        m = re.match(r"([^\]]+)\] (.*)", head)
        chunks.append({"ref": m.group(1), "title": m.group(2),
                       "body": body.split("\n")})

# doc metadata
docmeta = {}
for c in chunks:
    did = c["ref"].split("#")[0]
    if did not in docmeta:
        url = ""
        bucket = ""
        for l in c["body"][:5]:
            if l.startswith("url:"):
                seg = l.split("|")
                url = seg[0].replace("url:", "").strip()
                mb = re.search(r"bucket:\s*([^|]+)", l)
                if mb:
                    bucket = mb.group(1).strip()
                break
        docmeta[did] = {"doc_id": did, "url": url, "doc_title": c["title"].strip()}

def docs_for(indices):
    seen = {}
    for i in indices:
        c = chunks[i]
        did = c["ref"].split("#")[0]
        if did not in seen:
            d = dict(docmeta[did])
            d["chunk_indices"] = []
            d["chunk_refs"] = []
            seen[did] = d
        seen[did]["chunk_indices"].append(i)
        seen[did]["chunk_refs"].append(c["ref"])
    return list(seen.values())

def item(sid, title, desc, formula, mapping, label, master_ref, indices, note):
    dd = docs_for(indices)
    return {
        "id": sid, "title": title, "description": desc, "formula": formula,
        "mapping": mapping, "label": label, "master_ref": master_ref,
        "note": note, "docs": dd, "chunk_indices": indices,
        "urls": [d["url"] for d in dd if d["url"]],
    }

items = [
 item("S03-01",
  "Order-flow imbalance impact ratio, stop/take-profit clustering and intraday U-shaped volume",
  "Short-horizon price changes scale with net order-flow imbalance (OFI) divided by resting depth; take-profit limit orders cluster at round numbers and prior extremes while stop clusters amplify fat-tail cascades; institutional flow follows a U-shaped intraday curve with opening-range and closing windows.",
  "P_k ~ OFI_k / D, where P_k is short-horizon price change, OFI_k is net bid/ask additions, cancellations and executions, D is resting limit-order depth; opening-range edge window 9:30-11:00 ET; volume ~1.5x midday at open and close; time-of-day bucketed filters.",
  ["execution/maker fills", "market timing"],
  "PARTIAL",
  "FBQ-562 (Kalshi top-of-book depth-ratio OBI), FBQ-274 (quote-update velocity and line-jump forensics), FBQ-216/FBQ-218, XRES-010 adverse-selection markout.",
  [0],
  "OFI normalized by depth and round-number clustering are variants of tested OBI/velocity features; intraday session buckets are not separately tested on Kalshi quote logs."),
 item("S03-02",
  "Copula family selection by AIC and vine pair-copula trees",
  "Choose the copula family per pair by AIC; for 3+ variables nest bivariate pair copulas in a vine (C-vine star or D-vine path) with one copula per edge; simulate joint outcomes from the fitted vine.",
  "AIC = -2 logL + 2p; C(u1,...,ud) = product over vine edges of bivariate pair copulas on conditional transforms; d=3 example: C(u1,u2,u3) = C12(u1,u2) * C13|2(F(u1|u2), F(u3|u2)).",
  ["SGP/correlation"],
  "KNOWN",
  "MASTER C-Vine (star)/D-Vine (path) pair-copula study with per-edge family selection (Clayton/Gumbel/Gaussian/Frank) by train AIC with shrinkage toward independence; FBQ-069, FBQ-119, FBQ-193, FBQ-221, FBQ-376, FBQ-048, GH-007.",
  [14],
  "Vine copula and AIC family selection already covered in MASTER."),
 item("S03-03",
  "Gaussian/t/Clayton/Gumbel/Frank copulas, tail-dependence limits and Kendall-tau inversion",
  "Bivariate copula formulas and dependence measures: Gaussian has zero tail dependence; t-copula has symmetric upper/lower tail dependence; Clayton has lower-tail, Gumbel has upper-tail dependence; Frank is symmetric with weak tails; Kendall tau maps to correlation; VaR/ES underestimated when Gaussian copula is assumed for heavy-tailed data.",
  "C_Gumbel = exp(-[(-ln u)^theta + (-ln v)^theta]^(1/theta)), theta>=1; C_Clayton = (u^-theta + v^-theta - 1)^(-1/theta), theta>0; C_Frank = -(1/theta) ln[1 + (e^-theta u - 1)(e^-theta v - 1)/(e^-theta - 1)]; lambda_U = lim_{u->1} (1 - 2u + C(u,u))/(1-u); lambda_L = lim_{u->0} C(u,u)/u; t-copula lambda_U = lambda_L = 2 * t_{nu+1}(-sqrt((nu+1)(1-rho)/(1+rho))); rho = sin(pi*tau/2).",
  ["SGP/correlation"],
  "KNOWN",
  "FBQ-069 (under-shock tail copula), FBQ-119 (survival-Clayton), FBQ-193 (t-copula), FBQ-221, FBQ-376; MASTER tail-dependence results: same-player only, NO Clayton lambda_L~0.45, YES t nu=3 lambda~0.14.",
  [3, 4, 5, 6, 27],
  "Textbook forms and tail dependence already tested; no new SGP estimator."),
 item("S03-04",
  "Dynamic copula with ARFIMA long-range dependence in the copula parameter",
  "Time-varying copula parameter follows a fractionally integrated evolution equation extending the Patton AR(1) copula-parameter dynamics; cross-products of uniform transforms detect long-memory dependence; estimate by ML.",
  "U_t = F_t(X_t, W_t); h(theta_t) = omega + sum_k phi_k Delta^d u_{t-k}, d in (0,0.5); long-memory diagnostic from E[(U_t - 1/2)(U_{t-k} - 1/2)] decaying as k^(2d-1).",
  ["SGP/correlation"],
  "PARTIAL",
  "Date-latent copula DEPLOYABLE FIX (SLQ-006, FBQ-062 lineage) and time-static copula-family studies; no time-varying/ARFIMA copula parameter fit in MASTER.",
  [7],
  "Variant of date-latent/time-varying dependence; ARFIMA long-memory extension untested; with daily pair panels the fractional parameter is likely weakly identified."),
 item("S03-05",
  "Truncated negative binomial point-difference model with zero inflation and posterior-predictive league reconstruction",
  "Model set point differences with a truncated negative binomial and a zero-inflated component for extra points; validate by replicating full league ranks and points from posterior predictive draws and comparing to observed.",
  "y_g = points_A - points_B; truncated NB PMF on y>-inf plus ZIP component for extra points; posterior predictive check: draw s=1..S results from p(y|D), reconstruct league table, compare simulated vs observed ranks/points.",
  ["prop distribution", "calibration/validation"],
  "PARTIAL",
  "ZINB/Hurdle models (FBQ-035, FBQ-108, FBQ-195, FBQ-232) and posterior predictive checks; truncated NB variant and league-reconstruction check not separately certified; volleyball out of scope.",
  [8],
  "Usable as a validation-design idea (joint simulation of slate-level aggregate outcomes); no volleyball alt-leg panel."),
 item("S03-06",
  "Bayesian hierarchical GLMM with informative position and player priors",
  "Hierarchical logistic model for binary player-event (goal) status with position and player random effects, weakly informative Normal priors (sigma=5), Bernoulli likelihood, MCMC sampling with burn-in and acceptance diagnostics.",
  "logit Pr(goal_i) = alpha0 + alpha_pos + alpha_player + ...; alpha_pos in {ST:2, AM:1, M:0, D:-2}; alpha_player in {2,0}; alpha ~ Normal(alpha_prior, 5^2); Bernoulli likelihood; 4 chains x 1500 draws, 250 burn.",
  ["prop distribution", "alt-leg probability"],
  "KNOWN",
  "FBQ-194 (hierarchical minutes x per-minute rate), FBQ-213 (hierarchical EB low-sample props), FBQ-257 (EB-ZINB player shape), FBQ-342, FBQ-323.",
  [12],
  "Standard hierarchical GLMM design; position/player priors already covered by EB/hierarchical player models."),
 item("S03-07",
  "Bayesian network forecast with elicited subjective conditional-probability nodes",
  "Directed Bayesian belief network combines data-estimated nodes with subjective/expert CPT nodes (form, injuries, lineup, motivation); evaluate forecast accuracy vs bookmaker and trade only where model-vs-market discrepancy >=5%.",
  "P(X1,...,Xk) = product_i P(X_i | parents(X_i)); CPTs from historical frequency or expert elicitation; match probabilities on home/draw/away; trade filter: p_model - p_market >= 0.05; Brier comparison vs bookmaker.",
  ["alt-leg probability", "calibration/validation"],
  "NEW",
  "No Bayesian network in MASTER (0 matches); nearest: GH-004 dependence-adjusted Bayesian fusion, FBQ-220 multi-family stack, FBQ-152 Platt/Beta calibration.",
  [25],
  "Novel part is subjective CPT elicitation, which has no historical panel; a data-learned BN structure is equivalent to a graphical model feature stack and untested here."),
 item("S03-08",
  "Bayes theorem, posterior predictive distribution and Jeffreys prior",
  "Bayes-rule posterior, prior/posterior predictive integrals and default Jeffreys prior for Bayesian updating.",
  "p(theta|y) = p(y|theta) p(theta) / int p(y|theta') p(theta') dtheta'; p(y_new|y) = int p(y_new|theta) p(theta|y) dtheta; p(y_new) = int p(y_new|theta) p(theta) dtheta.",
  ["prop distribution"],
  "KNOWN",
  "Hierarchical EB and Bayesian models throughout (FBQ-213, FBQ-257, FBQ-342); FBQ-064 mixture-SPRT.",
  [10, 18, 20],
  "Textbook Bayesian inference."),
 item("S03-09",
  "Multinomial-logit betting-market efficiency test (LM/LR) conditional on implicit probabilities",
  "Fit multinomial (and outcome-specific binary) logit of match outcome on log implicit/bookmaker probabilities; test H0 that the market is informationally efficient (intercept 0, slope 1); LM test most powerful vs LR/Wald in Monte Carlo; apply to any single model's probability forecasts as a rationality check.",
  "q_i,j = (1/o_i,j) normalized to implicit probabilities; P_i,j = exp(alpha_j + beta_j ln q_i,j) / sum_k exp(alpha_k + beta_k ln q_i,k); H0: alpha_j=0, beta_j=1; LR_IL,j = 2[l_j(phi_hat_j) - l_j(phi_tilde_j)] ~ chi2_2; LR_IL,sum ~ chi2_6; LM = score^2/info.",
  ["calibration/validation", "alt-leg probability"],
  "PARTIAL",
  "Phase-specific logistic recalibration of logit(fair), FBQ-152 (Platt/Beta), calibration-vs-accuracy studies (S02-16); no explicit LM market-efficiency test in MASTER.",
  [16, 23],
  "For binary alt legs, the logit efficiency test reduces to intercept/slope recalibration checks already run; value is adding a formal LM power comparison and outcome-level joint test."),
 item("S03-10",
  "Hierarchical binomial home-win model with team attack/defence and home-advantage factor",
  "Hierarchical Bayesian model where home win ~ Binomial(p) and logit(p) depends on team ability, opponent ability and a home-advantage term; prior odds home:draw:away = 2:1:1.",
  "y_i ~ Binomial(1, p_i); logit(p_i) = alpha_home + theta_home(i) - theta_away(i); prior ratio P(home):P(draw):P(away) = 2:1:1; hierarchical priors on team abilities.",
  ["prop distribution"],
  "KNOWN",
  "Team-strength/Elo/spread models (FBQ-163, FBQ-166, FBQ-167, FBQ-168; Elo 73 hits); hierarchical attack/defence models FBQ-385.",
  [32],
  "Basic hierarchical home-win model; no new pricing feature."),
 item("S03-11",
  "Informative lognormal and beta priors for player ability and scoring rate",
  "Bayesian cricket batsman model with lognormal(25, 0.75) prior for eye-in batting ability and beta(1,2)/beta(1,5) priors for bounded transition parameters.",
  "theta_eye ~ LogNormal(25, 0.75^2) (median ~25, width 0.75); p_transition ~ Beta(1,2), Beta(1,5); posterior proportional to prior * likelihood.",
  ["prop distribution"],
  "KNOWN",
  "Informative priors and Bayesian player models FBQ-194, FBQ-213, FBQ-257; out-of-scope sport.",
  [15],
  "No formula beyond standard informative priors; sport out of scope."),
 item("S03-12",
  "Favorite-longshot bias by probability decile and bet-popularity ranking",
  "Favorite-longshot bias: bets at short odds win more often than implied, longshots less often; estimate payout/return by probability decile with WLS; popularity rank of a selection also correlates with win-percentage residual (behavioural bias); normalize implied probabilities 1/o_i before decile analysis; average margin falls from open to close.",
  "q_i=1/o_i; p_i=q_i/sum(q); decile d from rank(p_i) in 10 equal-depth bins; WLS: payout_i = alpha + sum_d delta_d 1[decile=d] + beta_draw + gamma_away + eps; compare observed win frequency by decile vs implied; popularity-quartile win% table; open->close margin change.",
  ["alt-leg probability", "calibration/validation"],
  "NEW",
  "No explicit favorite-longshot bias study in MASTER (longshot mentions are ruin simulations; de-vig residual studies FBQ-068 and calibration studies FBQ-030/113/152 touch the same residual but do not fit probability-decile bias corrections).",
  [47, 62, 65, 82],
  "Testable directly on F1/F2 real-vig consensus_main and F3 real Kalshi asks; main risk is that Kalshi high-prob alt legs sit near 0.90-0.99 where favorite bias is small and fee-dominated."),
 item("S03-13",
  "Smoothness-regularized calibrators, Dirichlet-process adaptive binning and KL-minimal calibration",
  "Conjectural calibration designs: penalize entropy/spikiness of calibrator derivative; adaptive binning via Dirichlet-process mixture splitting/merging by information gain/KL; choose calibrator minimizing KL(P(Y|X)||P_cal(X)) and preserving mutual information.",
  "L_cal + lambda * H(f'(x)) where H is entropy of derivative; adaptive bins via DP mixture with split/merge criterion delta KL or information gain; minimize D_KL(P(Y=1|X) || P_cal(X)); maximize I(Y; P_cal | P_raw) subject to monotonicity.",
  ["calibration/validation"],
  "NEW",
  "Platt/Beta/isotonic calibration (FBQ-152, FBQ-231, FBQ-033), Venn-Abers and OOF-selected isotonic; no entropy-regularized smooth calibrator or DP-adaptive binning.",
  [30],
  "Only conjecture-level text (no results); low implementation cost to test a monotone spline with curvature penalty for 90%+ tail calibration."),
 item("S03-14",
  "Compound Poisson process with Skellam-distributed jump sizes for odds movements",
  "Model log-odds movements on a betting exchange as a compound Poisson process: jumps arrive at Poisson intensity and jump sizes are Skellam (difference of two Poissons); fit by MLE; use to detect subtle market trends or absence of movement; forecasting was very uncertain.",
  "Delta Y_t = Y_t - Y_{t-} = sum_{k=1..N_t} J_k; N_t ~ Poisson(lambda*Delta t); J_k ~ Skellam(mu1, mu2) with P(J=j)=e^{-(mu1+mu2)} (mu1/mu2)^{j/2} I_j(2*sqrt(mu1*mu2)); fit (lambda, mu1, mu2) by MLE; no-jump probability = e^{-lambda*Delta t}.",
  ["market timing", "live cash-out", "execution/maker fills"],
  "NEW",
  "No compound Poisson/Skellam odds-process model in MASTER (Skellam in MASTER is score-difference distribution FBQ-195); nearest: FBQ-274 quote velocity and line-jump forensics, FBQ-155/FBQ-234 steam/CLV.",
  [38],
  "Own paper reports weak forecasting power; more useful as jump/no-jump hazard diagnostic for stale-quote or post-news quote delays than as a directional predictor."),
 item("S03-15",
  "Volume-weighted micro-price and multi-level order-book imbalance",
  "Micro-price weights best bid/ask by opposite-side depth to estimate immediate fair value; OBI sums bid and ask depth over K levels and normalizes to [-1,1]; strong bid stack implies high probability of upward tick over 10-50ms, heavy ask stack implies downward.",
  "P_micro = P_bid*V_ask/(V_bid+V_ask) + P_ask*V_bid/(V_bid+V_ask); OBI = (sum_{k=1..K} V_bid_k - sum_{k=1..K} V_ask_k)/(sum V_bid_k + sum V_ask_k); OBI +0.6..+1.0 -> upward pressure, -1.0..-0.6 -> downward.",
  ["execution/maker fills", "market timing"],
  "PARTIAL",
  "FBQ-562 (Kalshi top-of-book depth-ratio OBI), FBQ-274 (quote velocity), FBQ-481/SLQ-048 (adverse-selection strata), FBQ-400 maker fill simulator.",
  [92, 98],
  "Opposite-side volume weighting and K-level sum are variants of existing top-of-book OBI; Kalshi quote logs may not carry full depth levels so only top-of-book variant is testable."),
 item("S03-16",
  "VPIN volume-synchronized probability of toxic flow with percentile risk thresholds",
  "VPIN estimates order-flow toxicity from buy/sell volume imbalance within equal-volume buckets rather than time buckets; thresholds at 50th/80th/90th percentile widen spreads, cut size, pull quotes or liquidate inventory; spikes precede liquidity collapses.",
  "VPIN = [sum_{tau=1..N} |V_tau^B - V_tau^S|]/(N*V); buckets of volume V; V_tau^B, V_tau^S classified by Lee-Ready or normal decomposition; regime: >80th pct -> pull quotes/passive; >90th pct -> circuit breaker.",
  ["execution/maker fills", "live cash-out"],
  "NEW",
  "No VPIN in MASTER; adverse selection measured by XRES-010 markout and FBQ-400 maker fill simulator; OBI studies FBQ-562/SLQ-048 are static-depth, not volume-bucket toxicity.",
  [92, 98],
  "Needs signed trade volume; current derived Kalshi quote logs are quote-only, so testability is low unless trade prints exist in shadow_sim.parquet or quote logs."),
 item("S03-17",
  "Almgren-Chriss optimal liquidation trajectory with temporary/permanent impact and inventory risk",
  "Optimal execution schedule minimizing expected cost plus risk-aversion penalty; deterministic trajectory is hyperbolic-sine shaped; higher risk aversion or volatility front-loads trading; inventory aversion cost for market makers.",
  "S_t = S_0 + sigma*W_t - gamma*(X_0-X_t) - eta*v_t; U(x)=E[x]+lambda*V[x]; X_j=[sinh(kappa(T-t_j))/sinh(kappa*T)]*X_0; kappa ~ [(lambda*sigma^2/eta)(1+gamma*tau/(2*eta))]^0.5.",
  ["execution/maker fills", "sizing"],
  "PARTIAL",
  "Fixed $5 stakes and maker fill simulator FBQ-400/XRES-010/XRES-037; no execution-schedule optimizer needed at current size.",
  [92, 125],
  "Out of scope for sizing at fixed $5; only the inventory-risk framing maps loosely to maker quote management."),
 item("S03-18",
  "Per-minute event-rate Poisson/NB GLM conditioned on score differential, red cards and win-probability differential",
  "Model per-minute rates of shots/corners as Poisson and NB GLM with score differential as dummy categories (0=tied baseline), linear red-card differential, linear win-probability differential, home indicator; split matches into state intervals.",
  "log(E[rate_it]) = beta0 + sum_s delta_s 1[score_diff=s] + beta_red*red_diff + beta_wp*wp_diff + beta_home*home + log(minutes); NB GLM adds dispersion alpha; rate = events per minute.",
  ["live cash-out", "prop distribution"],
  "PARTIAL",
  "FBQ-015 (pace/total/blowout-margin correlation regimes), FBQ-028 (live survival/hazard), XRES-036 (NBA halftime live total), FBQ-224 2H margin model.",
  [63],
  "Game-state-conditioned per-minute rates are a specific live feature set; soccer focus and no soccer PBP panel, but the design applies to NBA/NHL state intervals."),
 item("S03-19",
  "Ridge-adjusted plus-minus (RAPM) player coefficients with cross-validated penalty",
  "Linear regression of plus-minus outcome on player indicator columns with L2 penalty keeps correlated teammate/opponent coefficients stable and shrinks sparse players to league average; interpreted as a Gaussian prior centered at zero; choose lambda by CV.",
  "min_beta sum_i (Y_i - beta0 - sum_j beta_j X_ij)^2 + lambda*sum_j beta_j^2; beta_j shrinks toward 0; lambda chosen by cross-validation; X_ij=1 if player j is on court/ice in stint i.",
  ["prop distribution", "alt-leg probability"],
  "PARTIAL",
  "EB/hierarchical player models FBQ-213, FBQ-257, FBQ-342; PPA-002 teammate on/off redistribution, PPA-004 TOI+Corsi/Fenwick; Ridge regularization appears in model fitting but no RAPM player-effect feature.",
  [72],
  "Variant of player-effect shrinkage for feature generation; needs stint-level plus-minus data (NBA PBP/lineup inputs) not currently used in alt-leg panels."),
 item("S03-20",
  "Fenwick and Corsi on-ice shot differential metrics",
  "Fenwick counts unblocked shot attempts for/against at 5v5; Corsi includes blocked attempts; convert to percentages; exclusive of goaltender and power-play context.",
  "Corsi% = CF/(CF+CA); Fenwick For FF=unblocked shots for, FA=unblocked shots against; Fenwick% = FF/(FF+FA); example 8 for, 2 against -> +6, 75%; Corsi 7/10=70%.",
  ["prop distribution"],
  "KNOWN",
  "PPA-004 NHL two-stage TOI + Corsi/Fenwick + PP1/line redistribution.",
  [68],
  "Already certified/tested in PPA-004."),
 item("S03-21",
  "Fatigue index, goalkeeper form index, sharp-move threshold and confidence-score matrix",
  "Heuristic framework: fatigue score from travel distance and starter minutes; goalkeeper form ratio saves/90 vs xG faced/90; sharp-money flag for 3% odds shift in <2h; value gap p_model*odds - 1 >0.15; confidence bands combining five metric groups; fixed 3.5% bankroll stake.",
  "fatigue = (travel_km/100) + (starter_minutes/90); GK_form = (saves/90)/(xG_faced/90); value_gap = p_model*decimal_odds - 1; sharp if |Delta p| >= 3% in <120 min; stake = 3.5% bankroll at gap ~0.18.",
  ["alt-leg probability", "market timing", "sizing"],
  "PARTIAL",
  "FBQ-168 (NBA motivation/schedule context: rest, travel), FBQ-232 (B2B/rest fatigue x opponent 3PA), FBQ-155/FBQ-234 (steam/CLV), EV/edge sizing studies SLQ-002/FBQ-143/FBQ-199.",
  [45],
  "Heuristic composite without validation; components are variants of tested schedule/steam/EV features; confidence matrix not calibrated."),
 item("S03-22",
  "Expected value, overround/hold and implied probability; target lower-hold derivative markets",
  "EV per unit stake from win probability and decimal odds; implied probability 1/o; sum of implied probabilities is overround and overround/(1+overround) is bookmaker hold; avoid tightly-priced main markets and use derivative markets with lower hold.",
  "EV = p*payoff - (1-p)*stake; implied p_i=1/o_i; overround = sum_i(1/o_i) - 1; hold = (sum q_i - 1)/sum q_i; EV_model = p_model*o - 1.",
  ["sizing", "alt-leg probability"],
  "KNOWN",
  "S02-11, S02-12; de-vig/Shin studies FBQ-260; FBQ-068; derivative/alt-leg focus throughout.",
  [34, 50, 66, 89, 90],
  "Textbook; examples include overround 104.76% -> hold 4.5%."),
 item("S03-23",
  "Fractional and distributionally robust Kelly, CVaR tail bound and mean-variance equivalence under elliptical returns",
  "Kelly fraction for binary/multi-outcome bets with fractional scaling to limit estimation error; CVaR of belief distribution lower-bounds expected utility; elliptical (including Student-t heavy tails) utility depends only on mean and variance; mean-variance equivalence holds when mean-variance optimizer matches utility optimizer for some kappa.",
  "f* = (b*p-q)/b; f = c*f*, c=0.25-0.125; CVaR_alpha(Z) = min_rho [rho + E[(Z-rho)_+]/alpha]; Student-t generator g(s) ~ (nu+s)^-(n+nu)/2; MVE: argmax_h E[u(w0+h'r)] = argmax_h{E[w_T] - (kappa/2)V[w_T]} for some kappa>0.",
  ["sizing"],
  "PARTIAL",
  "FBQ-229 (CVaR/correlation-aware slate Kelly, NO EDGE), FBQ-143, FBQ-199, SLQ-002, Kelly studies; fixed $5 stakes limit MVE relevance.",
  [37, 49, 53],
  "CVaR/Kelly tested; elliptical MVE and distributionally robust Kelly untested but low priority at fixed stake."),
 item("S03-24",
  "Log-loss and XGBoost objective, leaf weight, similarity and split gain",
  "Binary log-loss as proper scoring rule; XGBoost second-order Taylor objective with gradient/hessian; optimal leaf weight, node similarity and split gain with L1/L2 regularization.",
  "LogLoss = -(1/N) sum [y_i ln p_i + (1-y_i) ln(1-p_i)]; Obj = sum_i [g_i f_t(x_i) + (1/2) h_i f_t(x_i)^2] + gamma*T + (lambda/2) sum_j w_j^2; w_j* = -sum_{i in I_j} g_i/(sum h_i + lambda); gain = 0.5[(sum_L g)^2/(sum_L h+lambda) + (sum_R g)^2/(sum_R h+lambda) - (sum g)^2/(sum h+lambda)] - gamma.",
  ["prop distribution"],
  "KNOWN",
  "GBDT/LightGBM/XGBoost prop models (FBQ-040, FBQ-077, FBQ-220); Brier/log-loss evaluation throughout.",
  [52, 61],
  "Textbook GBDT math."),
 item("S03-25",
  "Histogram binning, Platt scaling and isotonic calibration",
  "Three calibration methods: equal-width histogram binning with ceil(sqrt(N)) bins, parametric Platt logistic scaling, and nonparametric monotone isotonic regression; evaluate on a separate calibration set.",
  "bins = ceil(sqrt(N)); bin width = (max-min)/bins; Platt p_cal = 1/(1+exp(-(a*f(x)+b))); isotonic p_cal = monotone non-decreasing step fit minimizing squared error on calibration set.",
  ["calibration/validation"],
  "KNOWN",
  "FBQ-152 (Platt/Beta), FBQ-231, FBQ-033, FBQ-215; Venn-Abers/isotonic; OOF-selected isotonic.",
  [57],
  "Already tested widely."),
 item("S03-26",
  "Gaussian mixture density model and EM for probabilistic model blending",
  "Mixture of Gaussians with per-component mean/covariance/weight, fit by EM; use GMM density to blend predictions of several classifiers into a probabilistic ensemble and quantify uncertainty.",
  "p(x) = sum_{k=1..K} pi_k N(x|mu_k, Sigma_k), sum pi_k=1; EM: E-step responsibilities r_ik = pi_k N_k / sum_l pi_l N_l; M-step update pi_k, mu_k, Sigma_k; blend via calibrated probability density.",
  ["prop distribution", "calibration/validation"],
  "PARTIAL",
  "FBQ-361/FBQ-363 (2-comp and 3-comp minutes GMM mixtures), GMM in MASTER; reference FBQ-389.",
  [75],
  "Variant of tested mixture models; EM blending of classifier probabilities is not separately certified."),
 item("S03-27",
  "Cash-or-nothing binary payoff and digital call price from lognormal CDF",
  "Binary option pays fixed amount if underlying ends above strike; with lognormal underlying the digital call price is the risk-neutral probability of finishing in the money.",
  "Payoff = D*1[S_T > K]; digital call price = D*N(d2), d2 = [ln(S0/K) + (r - sigma^2/2)T]/(sigma*sqrt(T)); Kalshi contract is cash-or-nothing binary; cash-out is sale at bid rather than early exercise.",
  ["live cash-out", "alt-leg probability"],
  "KNOWN",
  "S02-15; FBQ-007 (live pricing and cash-out DP), FBQ-212, FBQ-028.",
  [64],
  "Standard binary mapping already covered."),
 item("S03-28",
  "Kyle/Glosten-Milgrom information-based microstructure and PIN adverse selection",
  "Dealer quotes linear in order flow in Kyle model; sequential Glosten-Milgrom model with informed traders arriving with probability mu and liquidity traders 1-mu; market maker faces adverse selection and sets bid/ask to break even against informed flow; PIN measures informed-trade share.",
  "Kyle: p = lambda*z + mu, lambda* = sigma_v/(2*sigma_u), insider x* = (v-mu)/(2*lambda); Glosten-Milgrom sequential: bid = Pr(v=v_L|sell)v_L + Pr(v=v_H|sell)v_H, ask = Pr(v=v_H|buy)v_H + Pr(v=v_L|buy)v_L; informed share mu.",
  ["execution/maker fills", "live cash-out"],
  "PARTIAL",
  "FBQ-400 maker fill simulator, XRES-010 adverse-selection markout, GH-009, FBQ-481/SLQ-048 adverse-selection strata, FBQ-562/SLQ-048 OBI.",
  [79],
  "Theory framework for maker adverse selection already measured empirically; no direct new feature except perhaps PIN-style informed-flow mixture on top-of-book quote revisions."),
 item("S03-29",
  "Poisson and bivariate Poisson match-goal probabilities",
  "Independent Poisson team goal counts and bivariate Poisson with shared component for positive covariance; compute P(score i-j), totals, and use average goals with home/away defence to set rates.",
  "P(X=k) = e^-lambda lambda^k/k!; P(h,a) = Pois_h(h)*Pois_a(a); bivariate: Y1=X1+X3, Y2=X2+X3, X~Poisson(lambda); Cov(Y1,Y2)=lambda3; P(i,j)= e^{-(lambda1+lambda2+lambda3)} sum_{k=0..min(i,j)} lambda1^{i-k} lambda2^{j-k} lambda3^k/[(i-k)!(j-k)!k!].",
  ["prop distribution", "SGP/correlation"],
  "KNOWN",
  "FBQ-385 (bivariate Poisson + zero-inflated shared-PP-event model; NO EDGE); NB2/ZINB models FBQ-035/FBQ-054.",
  [78],
  "Already tested (no edge)."),
 item("S03-30",
  "Pi-ratings with result-emphasized rating updates and form factor",
  "Team rating updates after each match according to expected vs observed result with margin dampened (more weight on result than goal difference); enhanced version adds a form factor; four rating features (home/away attack/defence) feed a Bayesian network.",
  "rating update Delta R = k*(result - expected_result) with f(margin) dampened; form factor term updates via EWMA of recent residuals; home/away attack/defence ratings as inputs.",
  ["alt-leg probability", "prop distribution"],
  "PARTIAL",
  "Elo/rating/team-strength features (Elo 73 hits; FBQ-163/FBQ-166/FBQ-167/FBQ-168 schedule/form/context); soccer-focused.",
  [2],
  "Variant of Elo/rating features; no new formula details in chunk (description only)."),
 item("S03-31",
  "Additive team ability plus home-court advantage spread model and residual injury information test",
  "Regress point margin on team ability indicators plus home-court constant; use residual variance to test whether injury news moves spreads; example home-court advantage 3.573 points, team ability range Dallas +6.55 to Denver -8.62, high R-squared.",
  "margin_i = beta0 + alpha_home + alpha_away + gamma*home_court + eps_i; home_court = 3.573 points (example); predicted spread = alpha_home - alpha_away + gamma; test if injury news explains residual eps.",
  ["alt-leg probability", "ladder construction"],
  "PARTIAL",
  "Spread/margin models and injury/lineup lag studies (injury lineup lag study, FBQ-014); additive ability ratings overlap Elo; no point-spread decomposition in MASTER.",
  [56],
  "Variant of additive team-strength/spread modeling; residual injury-information test overlaps injury lag study."),
 item("S03-32",
  "Mean +/- SD likely goal range for home and away teams",
  "Football selection tool computes likely range of home/away goals as rounded mean +/- one SD (e.g., 0-2 goals), from team average goals; used with minute-window goal shares.",
  "range_home = [round(mu_H - sigma_H), round(mu_H + sigma_H)]; range_away = [round(mu_A - sigma_A), round(mu_A + sigma_A)]; example mu +/- sigma yields 0-2 home and 0-2 away.",
  ["prop distribution", "alt-leg probability"],
  "PARTIAL",
  "Same document as S02-10 (minute-window Lay Over 3.5 filter); simple normal interval overlaps NB2/quantile distributional models FBQ-023/FBQ-054; no soccer alt-leg panel.",
  [118],
  "Low incremental value: mean +/- SD interval is a coarse normal approximation to distributions already modeled at rung level."),
 item("S03-33",
  "Brier score vs bettor profit correlation, odds restrictions and miscalibration as alternative edge explanation",
  "Examines odds by outcome, bettor losses per unit bet by odds bin, correlation of Brier scores with profits and observed proportions; notes model miscalibration is rarely tested as an alternative explanation for apparent edge, arguing betting model selection should prioritize calibration over accuracy.",
  "Brier = (1/N) sum (p_i - y_i)^2; profit_i = stake*(o_i*1[y_i=1] - 1); Corr(Brier, profit) and Corr(Brier, observed frequency) across odds bins.",
  ["calibration/validation", "grading"],
  "PARTIAL",
  "Calibration-vs-accuracy studies S02-16, FBQ-030/FBQ-113/FBQ-231; Brier/ECE used throughout; miscalibration-as-edge caution not explicitly a study.",
  [21, 40],
  "Diagnostic/monitoring overlap; no new pricing rule."),
 item("S03-34",
  "Generic ensemble/fusion classifier stacking (hierarchical multi-classifier and soft voting)",
  "Textbook descriptions of voting, bagging, boosting and stacking; hierarchical fusion connects multiple base classifiers in series/parallel; soft voting averages class probabilities.",
  "soft vote p = mean_k p_k(x); stacking meta-model g(p_1(x),...,p_K(x)); bagging average over bootstrap; boosting stagewise residual fit.",
  ["prop distribution", "calibration/validation"],
  "KNOWN",
  "FBQ-220 (multi-family stack), ensembles throughout; GH-004 fusion.",
  [41, 46, 83],
  "Textbook ensemble methods."),
 item("S03-35",
  "Price equalisation / exchange arbitrage windows and open-to-close margin compression",
  "Exchange/price-equalisation rules: back runners showing price equalisation or in-arb at 2.0-5.0 odds; arbitrage windows short (median ~41 min); profit margin decreases from open to close; no-lose back-then-lay hedge stake adjustment.",
  "back at o_back, lay at o_lay later; equal-profit lay stake S_lay = S_back*o_back/o_lay; combined odds = 1/sum(1/o_j); margin_open - margin_close > 0 on average.",
  ["market timing", "live cash-out"],
  "KNOWN",
  "FBQ-155/FBQ-234/FBQ-087/FBQ-019 (steam, arbitrage, CLV); hedge/Dabble hedge EV study; closing line value studies.",
  [87, 116],
  "Horseracing-specific colour; general hedge/arbitrage and CLV ideas already tested."),
]

# chunk dispositions 0..138
disp = {}
def setd(idx, val):
    for i in idx:
        disp[i] = val
setd([0], "S03-01"); setd([1], "LOW"); setd([2], "S03-30")
setd([3,4,5,6,27], "S03-03"); setd([7], "S03-04"); setd([8], "S03-05")
setd([9], "NOISE"); setd([10,18,20], "S03-08"); setd([11], "NOISE")
setd([12], "S03-06"); setd([13], "LOW"); setd([14], "S03-02"); setd([15], "S03-11")
setd([16,23], "S03-09"); setd([17], "LOW"); setd([19], "NOISE"); setd([21], "S03-33")
setd([22], "NOISE"); setd([24], "LOW"); setd([25], "S03-07"); setd([26], "LOW")
setd([28], "NOISE"); setd([29], "LOW"); setd([30], "S03-13"); setd([31], "NOISE")
setd([32], "S03-10"); setd([33], "NOISE"); setd([34], "S03-22"); setd([35], "LOW")
setd([36], "LOW"); setd([37], "S03-23"); setd([38], "S03-14"); setd([39], "NOISE")
setd([40], "S03-33"); setd([41], "S03-34"); setd([42], "NOISE"); setd([43], "NOISE")
setd([44], "NOISE"); setd([45], "S03-21"); setd([46], "S03-34"); setd([47], "S03-12")
setd([48], "LOW"); setd([49], "S03-23"); setd([50], "S03-22"); setd([51], "NOISE")
setd([52], "S03-24"); setd([53], "S03-23"); setd([54], "LOW"); setd([55], "NOISE")
setd([56], "S03-31"); setd([57], "S03-25"); setd([58], "LOW"); setd([59], "NOISE")
setd([60], "NOISE"); setd([61], "S03-24"); setd([62], "S03-12"); setd([63], "S03-18")
setd([64], "S03-27"); setd([65], "S03-12"); setd([66], "S03-22"); setd([67], "UNREADABLE")
setd([68], "S03-20"); setd([69], "NOISE"); setd([70], "NOISE"); setd([71], "NOISE")
setd([72], "S03-19"); setd([73], "NOISE"); setd([74], "NOISE"); setd([75], "S03-26")
setd([76], "NOISE"); setd([77], "LOW"); setd([78], "S03-29"); setd([79], "S03-28")
setd([80], "LOW"); setd([81], "LOW"); setd([82], "S03-12"); setd([83], "S03-34")
setd([84], "LOW"); setd([85], "NOISE"); setd([86], "NOISE"); setd([87], "S03-35")
setd([88], "LOW"); setd([89], "S03-22"); setd([90], "S03-22"); setd([91], "NOISE")
setd([92], "S03-15"); setd([93], "NOISE"); setd([94], "NOISE"); setd([95], "NOISE")
setd([96], "NOISE"); setd([97], "NOISE"); setd([98], "S03-15"); setd([99], "NOISE")
setd([100], "NOISE"); setd([101], "NOISE"); setd([102], "NOISE"); setd([103], "NOISE")
setd([104], "LOW"); setd([105], "LOW"); setd([106], "NOISE"); setd([107], "NOISE")
setd([108], "LOW"); setd([109], "NOISE"); setd([110], "NOISE"); setd([111], "NOISE")
setd([112], "NOISE"); setd([113], "NOISE"); setd([114], "NOISE"); setd([115], "NOISE")
setd([116], "S03-35"); setd([117], "LOW"); setd([118], "S03-32"); setd([119], "NOISE")
setd([120], "NOISE"); setd([121], "NOISE"); setd([122], "NOISE"); setd([123], "NOISE")
setd([124], "NOISE"); setd([125], "S03-17"); setd([126], "NOISE"); setd([127], "NOISE")
setd([128], "NOISE"); setd([129], "LOW"); setd([130], "NOISE"); setd([131], "LOW")
setd([132], "NOISE"); setd([133], "NOISE"); setd([134], "LOW"); setd([135], "NOISE")
setd([136], "NOISE"); setd([137], "NOISE"); setd([138], "NOISE")

assert len(chunks) == 139, len(chunks)
assert set(disp.keys()) == set(range(139)), (len(disp), sorted(set(range(139))-set(disp.keys())))

low = sorted(i for i in disp if disp[i] == "LOW")
noise = sorted(i for i in disp if disp[i] == "NOISE")
unread = sorted(i for i in disp if disp[i] == "UNREADABLE")
mapped = sorted(i for i in disp if disp[i].startswith("S03-"))
assert set(mapped) == set(i for it in items for i in it["chunk_indices"]), (set(mapped) ^ set(i for it in items for i in it["chunk_indices"]))

label_counts = dict(collections.Counter(it["label"] for it in items))
unique_docs = len({c["ref"].split("#")[0] for c in chunks})

new_ranked = [
 {"rank": 1, "item_id": "S03-12", "label": "NEW",
  "title": "Favorite-longshot bias probability-decile correction",
  "expected_impact_on_high_prob_alt_legs": "Medium: direct probability-band bias correction can shift 0.90-0.99 alt-leg hit probabilities by the bias size; favorite-longshot bias is usually small at short odds and fee-dominated, so expect modest gains at best.",
  "testability_on_existing_walk_forward": "High: fit decile shifts on train-fold real-vig consensus_main; score on existing F1/F2 alt panels and F3 real Kalshi asks; only existing derived files needed.",
  "rationale": "No favorite-longshot study or probability-decile calibration correction in MASTER; overlaps de-vig residual and calibration work only at the margin."},
 {"rank": 2, "item_id": "S03-13", "label": "NEW",
  "title": "Smoothness-regularized / Bayesian adaptive tail calibrator",
  "expected_impact_on_high_prob_alt_legs": "Medium: smoother monotone calibrators target 90-99% tail ECE without the jagged overfit of unregularized isotonic; cannot create edge where market anchor is already best.",
  "testability_on_existing_walk_forward": "High: reuse frozen F1/F2 alt-leg predictions and F3 real-ask legs; compare against existing Platt/beta/isotonic calibrators; no new raw data.",
  "rationale": "Conjecture-level in the source, but the regularized-monotone and DP-adaptive-binning variants are distinct from current calibrators and cheap to test."},
 {"rank": 3, "item_id": "S03-14", "label": "NEW",
  "title": "Compound Poisson-Skellam odds-movement process",
  "expected_impact_on_high_prob_alt_legs": "Low-Medium: does not directly change altitude hit rates; useful for stale-quote/jump hazards and maker/cash-out timing if jumps are predictable.",
  "testability_on_existing_walk_forward": "Medium: needs quote_time_log multi-date quote series (>=15 ET dates, >=23k legs gate); paper itself reports weak forecast power, so likely only a no-jump diagnostic.",
  "rationale": "MASTER has quote velocity and discrete line-jump forensics (FBQ-274) but no compound-Poisson/Skellam jump-intensity model."},
 {"rank": 4, "item_id": "S03-07", "label": "NEW",
  "title": "Bayesian network with elicited subjective CPT nodes",
  "expected_impact_on_high_prob_alt_legs": "Unknown/Low: the published gain comes from expert subjective inputs (injuries, motivation, lineup) absent from historical panels; a data-only BN is a re-parameterized feature stack.",
  "testability_on_existing_walk_forward": "Low: no historical expert/sentiment CPT panel; would need new pregame expert input collection before any walk-forward test.",
  "rationale": "No Bayesian network in MASTER, but the testable part (data-learned CPTs) largely duplicates fusion/stack models already tested (GH-004, FBQ-220)."},
 {"rank": 5, "item_id": "S03-16", "label": "NEW",
  "title": "VPIN volume-synchronized toxic-flow metric",
  "expected_impact_on_high_prob_alt_legs": "Low: impacts maker fill/cash-out policy, not pregame alt-leg hit rates; only indirect effect through execution cost.",
  "testability_on_existing_walk_forward": "Low: requires signed trade volume in equal-volume buckets; existing Kalshi derived logs are quote-only, unless shadow_sim.parquet holds trade prints with enough depth.",
  "rationale": "MASTER measures adverse selection via markout and maker fill simulator (XRES-010, FBQ-400, FBQ-481); VPIN is a new metric but data-constrained."},
]

proposed_tests = [
 {
  "rank": 1, "item_id": "S03-13", "item_label": "NEW",
  "title": "Smoothness-regularized / Bayesian adaptive tail calibrator vs current Platt/Beta/isotonic calibrators",
  "hypothesis": "A monotone calibrator with curvature/entropy penalty (L_cal + lambda*H(f')) or DP-adaptive binning improves 90-99% tail calibration and does not degrade full-range Brier vs current Platt/Beta/isotonic calibrators.",
  "data": "F1 (train 2023-24 -> test 2024-25) and F2 (train 2023-24..2024-25 -> test 2025-26) from existing family predictions; F3 Dec-2026 real Kalshi from quote_time_log + results.jsonl (ET slate_date joins, Nov 28-29 excluded, DNP excluded via ET box-score joins, spread <= 0.05, exact ceil fee, coverage gate >= 15 ET dates and >= 23k legs; real-vig consensus_main only, translated_main_fair rows used=0 for ROI).",
  "design": "Freeze existing predictions; fit calibrators on train folds only (entropy-penalized monotone spline and DP-adaptive binning vs Platt/Beta/isotonic baselines); score OOS; B=2000 game- and ET-date clustered bootstrap; BH+Holm across all registered cells; frozen_evaluator and blind_recompute; delete intermediate prediction dumps.",
  "exact_oos_metric": "Primary: date- and game-clustered delta-Brier and delta-log-loss on high-prob tail legs (p_prior >= 0.90) vs the best existing calibrator, negative in both F1 and F2 with BH q <= 0.05 (Holm reported). Secondary: 90-99% tail ECE; F3 real-ask delta-Brier vs Kalshi mid and post-fee taker ROI on real asks (coverage gate PASS). Maker claims only via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic if <15 dates).",
  "decision_rule": "Promote DEPLOYABLE FIX only if both F1 and F2 improve with corrected significance and F3 is non-negative; no EDGE without real-ask ROI CI > 0."
 },
 {
  "rank": 2, "item_id": "S03-12", "item_label": "NEW",
  "title": "Probability-decile favorite-longshot bias correction for high-probability alt legs",
  "hypothesis": "Estimating and removing probability-band favorite-longshot bias from market-implied probabilities improves high-probability alt-leg hit-rate calibration (especially 0.90-0.99 rungs) without degrading full-range Brier.",
  "data": "F1/F2 walk-forward alt-leg panels with real-vig consensus_main probabilities; F3 Dec-2026 real Kalshi asks from quote_time_log + results.jsonl (ET slate_date joins, Nov 28-29 excluded, DNP excluded via ET box-score joins, spread <= 0.05, exact ceil fee, coverage gate >= 15 ET dates and >= 23k legs; translated_main_fair used=0 for ROI).",
  "design": "Fit probability-decile bias shifts (or smoothed monotone bias curve) on train folds only with shrinkage toward identity without in-sample leakage; compare against unadjusted market anchor; B=2000 clustered bootstrap; BH+Holm across registered cells; frozen_evaluator + blind_recompute; report F3 real-ask ROI separately from probability calibration.",
  "exact_oos_metric": "OOS date- and game-clustered delta-Brier and delta-log-loss on p >= 0.90 and 0.90-0.99 alt rungs, plus change in high-prob alt-leg hit rate vs unadjusted baseline; require improvement in both F1 and F2 with BH q <= 0.05 and non-negative F3 real-ask post-fee taker ROI CI; coverage gate PASS. No ROI claim from synthetic/translated_main_fair rows.",
  "decision_rule": "Promote DEPLOYABLE FIX only if both folds improve with corrected significance and F3 is non-negative; no EDGE without real-ask ROI CI > 0."
 },
 {
  "rank": 3, "item_id": "S03-14", "item_label": "NEW",
  "title": "Compound Poisson-Skellam odds-movement jump/no-jump process for maker and cash-out timing",
  "hypothesis": "A compound-Poisson-Skellam fit to log-odds changes predicts no-jump vs jump (|delta_p| >= 2pp) better than the empirical base rate and can gate maker quote/cash-out timing.",
  "data": "F3 Dec-2026 multi-date quote_time_log quotes with ET slate_date (exclude Nov 28-29, coverage gate >= 15 ET dates and >= 23k legs); shadow_sim.parquet for maker fill simulation; real Kalshi asks only for ROI; no protected DBs.",
  "design": "Fit Poisson jump intensity and Skellam jump-size parameters on train dates only; predict no-jump and |delta_p| >= 2pp hazard before next quote or tip; compare with empirical base rate; evaluate whether jump-conditioned quotes improve fill/cash-out policy; B=2000 date-clustered bootstrap; BH+Holm; maker claims only via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet using strict min ask <= L at bid and bid+1c; diagnostic only if coverage gate fails.",
  "exact_oos_metric": "OOS log-loss and Brier of jump/no-jump and |delta_p| >= 2pp prediction vs base rate on held-out ET dates, plus fill-conditional post-fee maker ROI/edge from maker_fill_simulator.py on shadow_sim.parquet (with adverse-selection haircut included); require calibration improvement with BH q <= 0.05 and coverage gate PASS (>=15 ET dates, >=23k legs). If coverage fails, report descriptive-only and stop.",
  "decision_rule": "Promote only as execution/timing diagnostic if both calibration and maker fill-conditional metrics improve after adverse-selection simulation; no pregame alt-leg ROI or EDGE claim."
 },
]

report = {
 "task_id": "SCRIBD-B03",
 "title": "Scribd batch 03 extraction: implementable modeling/pricing ideas",
 "date": "2026-12-26",
 "inputs": {
   "batch": "research/discovery/scribd_docs/corpus/freebuff_batches/batch_03.md",
   "chunks": len(chunks),
   "unique_docs": unique_docs,
   "compared_against": [
     "research/freebuff_runs/MASTER_FINDINGS.md",
     "research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md"
   ]
 },
 "method": "Read all 139 chunks (condensed digest scanner plus targeted raw reads of formula-dense chunks and manual review of low/noise chunks); extracted concrete formulas, distributions, pricing rules, features, and calibration/validation methods; labeled relative to MASTER_FINDINGS.md; ranked NEW items; proposed at most 3 follow-up tests with exact OOS metrics. Read-only: no protected DBs opened, no SQLite, no live processes, no credentials, no git commit/push.",
 "mapping_keys": ["alt-leg probability", "prop distribution", "SGP/correlation", "ladder construction", "live cash-out", "sizing", "grading", "calibration/validation", "execution/maker fills", "market timing", "other"],
 "label_counts": label_counts,
 "coverage": {
   "chunks_total": len(chunks),
   "unique_docs": unique_docs,
   "substantive_chunks_mapped_to_items": len(mapped),
   "low_relevance_chunks": low,
   "noise_or_out_of_scope_chunks": noise,
   "unreadable_chunks": unread,
   "chunk_disposition": {str(k): disp[k] for k in sorted(disp)},
 },
 "items": items,
 "new_items_ranked": new_ranked,
 "proposed_tests": proposed_tests,
 "guardrails": [
   "Research only; no protected DBs touched; no SQLite opened; no live processes or trading APIs; no git commit/push.",
   "No synthetic-ask ROI claims: any test uses real-vig consensus_main (F1/F2) and real Kalshi asks (F3); translated_main_fair rows are probability-only and never used for ROI.",
   "ET slate_date joins for box-score/quote data; full F3 coverage gate (>=15 ET dates, >=23k legs) required; Nov 28-29 excluded.",
   "Maker-priced ROI/EDGE claims require maker_fill_simulator.py on research/freebuff_runs/fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).",
   "Target reports were checked with git ls-files --error-unmatch: both absent/untracked before writing.",
   "No long copyrighted passages reproduced; formulas rewritten in plain notation.",
 ],
 "notes": [
   "Most of batch_03 is soccer/basketball coaching, binary-options ebooks, copula textbooks and generic ML/CV material already covered by MASTER_FINDINGS; 16 PARTIAL and 14 KNOWN items.",
   "The 5 NEW items are S03-07 (expert-CPT Bayesian network), S03-12 (favorite-longshot probability-decile bias correction), S03-13 (smoothness-regularized / DP-adaptive calibrator), S03-14 (compound Poisson-Skellam odds jumps) and S03-16 (VPIN flow toxicity).",
   "Chunk 67 (substitution.pdf) uses a private-use glyph font and is not reliably readable; chunk 30 calibration text is conjecture-level only.",
   "Unique doc count from parsed chunk headers is 121 (batch header says 139 chunks; task text says 120 documents).",
 ]
}

out_json = os.path.join(R, "scribd_b03_extraction.json")
out_md = os.path.join(R, "scribd_b03_extraction.md")
json.dump(report, open(out_json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

# markdown
L = []
L.append("# Scribd batch 03 extraction (SCRIBD-B03)\n")
L.append("Date: 2026-12-26. Input: `research/discovery/scribd_docs/corpus/freebuff_batches/batch_03.md` (139 chunks; 121 unique document ids parsed). Compared against `research/freebuff_runs/MASTER_FINDINGS.md` and `research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md`.\n")
L.append("Method: read all 139 chunks (condensed digest plus targeted raw reads of formula-dense chunks); extracted concrete formulas, distributions, pricing rules, features and calibration/validation methods; labeled each vs MASTER_FINDINGS; ranked NEW items; proposed at most 3 follow-up tests with exact OOS metrics. Read-only: no protected DBs opened, no SQLite, no live processes, no credentials, no git commit/push. Target files were checked with `git ls-files --error-unmatch` and did not exist/tracked before writing.\n")
L.append("\n## 1. Coverage\n")
L.append(f"- Chunks read: **{len(chunks)} / {len(chunks)}**; unique documents: **{unique_docs}**.")
L.append(f"- Substantive chunks mapped to extracted items: **{len(mapped)}**.")
L.append(f"- Low-relevance background chunks: {len(low)} (indices: {', '.join(map(str, low)) if low else 'none'}).")
L.append(f"- Noise / out-of-scope chunks: {len(noise)} (indices: {', '.join(map(str, noise)) if noise else 'none'}).")
L.append(f"- Unreadable chunk: {unread} (`substitution.pdf`, private-use glyph encoding).")
L.append("- Chunk 0..138 dispositions are recorded in the JSON `coverage.chunk_disposition`.\n")
L.append(f"Label counts: NEW={label_counts.get('NEW',0)}, PARTIAL={label_counts.get('PARTIAL',0)}, KNOWN={label_counts.get('KNOWN',0)}.\n")
L.append("\n## 2. Extracted items\n")
L.append("| ID | Doc id / URL | Item (description) | Formula (plain notation) | Maps to | Label | MASTER reference |")
L.append("|---|---|---|---|---|---|---|")
for it in items:
    docstr = "; ".join(f"{d['doc_id']} (chunk {','.join(map(str,d['chunk_indices']))}) {d['url']}" for d in it["docs"])
    desc = it["title"] + ": " + it["description"]
    L.append(f"| {it['id']} | {docstr} | {desc} | {it['formula']} | {', '.join(it['mapping'])} | **{it['label']}** | {it['master_ref']} |")
L.append("\n\n## 3. NEW items ranked by expected impact on high-probability alt-leg hit rates and testability\n")
L.append("| Rank | Item | Doc | Expected impact on high-prob alt-leg hit rates | Testability on existing walk-forward data | Rationale |")
L.append("|---|---|---|---|---|---|")
for r in new_ranked:
    it = next(x for x in items if x["id"] == r["item_id"])
    doc = "; ".join(d["doc_id"] for d in it["docs"])
    L.append(f"| {r['rank']} | {r['item_id']} {r['title']} | {doc} | {r['expected_impact_on_high_prob_alt_legs']} | {r['testability_on_existing_walk_forward']} | {r['rationale']} |")
L.append("\nBottom line: the most testable in-scope NEW ideas are **S03-12 (favorite-longshot probability-decile bias correction)** and **S03-13 (smoothness-regularized / Bayesian adaptive tail calibrator)**. **S03-14 (compound Poisson-Skellam odds jumps)** is a timing/maker diagnostic. **S03-07 (expert-CPT Bayesian network)** and **S03-16 (VPIN)** are data-constrained on current derived inputs. Most batch content is KNOWN or PARTIAL because MASTER_FINDINGS already covers copulas/vines, ZINB/hurdle, hierarchical EB, Platt/isotonic, de-vig/Shin, Kelly/CVaR, cash-out DP, maker adverse selection and calibration/Brier work.\n")
L.append("\n## 4. Proposed follow-up tests (at most 3, exact OOS metric)\n")
for t in proposed_tests:
    L.append(f"### Test {t['rank']} ({t['item_label']}, {t['item_id']}): {t['title']}\n")
    L.append(f"- **Hypothesis:** {t['hypothesis']}")
    L.append(f"- **Data:** {t['data']}")
    L.append(f"- **Design:** {t['design']}")
    L.append(f"- **Exact OOS metric:** {t['exact_oos_metric']}")
    L.append(f"- **Decision rule:** {t['decision_rule']}\n")
L.append("\n## 5. Guardrails and caveats\n")
for g in report["guardrails"]:
    L.append(f"- {g}")
L.append(f"- Coverage: {len(mapped)} substantive chunks -> {len(items)} items ({label_counts}); low/noise/unreadable chunks listed in Section 1 and JSON.")
L.append("- No item is a certified EDGE; all labels are extraction labels vs MASTER_FINDINGS, not trading verdicts.")
L.append("\nJSON companion: `research/freebuff_runs/scribd_b03_extraction.json`.\n")
open(out_md, "w", encoding="utf-8").write("\n".join(L))
print("wrote", out_json, out_md)
print("items", len(items), "labels", label_counts, "mapped_chunks", len(mapped), "low", len(low), "noise", len(noise), "unreadable", len(unread))
