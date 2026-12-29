#!/usr/bin/env python3
"""Emit SCRIBD-B04 extraction report (md + json)."""
import json, os, re, sys

OUT_MD = "research/freebuff_runs/scribd_b04_extraction.md"
OUT_JSON = "research/freebuff_runs/scribd_b04_extraction.json"

for p in (OUT_MD, OUT_JSON):
    if os.path.exists(p):
        sys.exit(f"Refusing to overwrite existing {p}")

# Batch chunk inventory (for unique doc count / metadata)
text = open("research/discovery/scribd_docs/corpus/freebuff_batches/batch_04.md", encoding="utf-8").read()
parts = re.split(r"\n## \[", text)
chunks_meta = []
for p in parts[1:]:
    m = re.match(r"([^\]]+)\]\s*(.*)\nurl:\s*(\S+)\s*\|\s*bucket:\s*([^|]+)\|\s*score:\s*([\d.]+)\s*\|\s*formula_density:\s*([\d.]+)\s*\|\s*master_overlap:\s*([\d.]+)\n(.*)", p, re.S)
    if not m:
        chunks_meta.append({"ref": "?", "doc": "?", "url": "", "title": "?"})
        continue
    cid, title, url, bucket, score, fd, ov, body = m.groups()
    chunks_meta.append({"ref": cid.strip(), "doc": cid.split("#")[0].strip(), "url": url.strip(), "title": title.strip()})

assert len(chunks_meta) == 139, len(chunks_meta)
unique_docs = len({c["doc"] for c in chunks_meta})

ITEMS = [
    {
        "id": "S04-01",
        "title": "Simulation-based joint-tail exceedance ratio vs independence benchmark",
        "chunks": [0],
        "docs": [{"doc_id": "868762658", "chunk_ref": "868762658#11", "url": "https://www.scribd.com/document/868762658/Modeling-Asymmetric-Tail-Risk-with-a-Copula-GARCH-model"}],
        "description": "Fit a copula to two outcome series, draw joint uniforms, map through the marginals, re-estimate each series' 5% quantile inside the simulated world, and compare the joint-breach rate with the independence benchmark (example 0.0163 vs 0.0025 = 6.5x).",
        "formula": "Draw (u_j,v_j) ~ C_hat_theta for j=1..N; x_j=F1^-1(u_j), y_j=F2^-1(v_j); q1=quantile_0.05(x), q2=quantile_0.05(y); J=P_hat(x<=q1 and y<=q2); ratio R=J/(0.05*0.05); R>2 flags tail dependence.",
        "mapping": ["SGP/correlation", "grading"],
        "label": "PARTIAL",
        "master_ref": "FBQ-069, FBQ-193, FBQ-664, FBQ-376 (copula/tail-dependence tests).",
        "note": "New only as a diagnostic using in-simulation quantiles and an exceedance ratio; static/parametric copula dependence is already tested and unstable."
    },
    {
        "id": "S04-02",
        "title": "Dynamic copula parameter via ARFIMA on a cross-product proxy",
        "chunks": [4],
        "docs": [{"doc_id": "835021147", "chunk_ref": "835021147#10", "url": "https://www.scribd.com/document/835021147/DynamicCopulas"}],
        "description": "Model a time-varying copula dependence parameter by fitting an ARFIMA(p,d,q) process to a latent cross-product proxy; the fitted path gives a noise-free correlation path and k-step-ahead dependence forecasts; a t-copula df controls tail dependence.",
        "formula": "z1,z2 = standardized residuals; proxy_t=z1_t*z2_t; fit ARFIMA(p,d,q) -> proxy_hat_t; rho_hat_t=g(proxy_hat_t); maximize copula log-likelihood over the evolution; forecast rho_hat_(t+k); t-copula df nu controls tail dependence (smaller nu = stronger tail dependence).",
        "mapping": ["SGP/correlation", "live cash-out"],
        "label": "NEW",
        "master_ref": "No dynamic/ARFIMA copula in MASTER; nearest static copula work FBQ-069, FBQ-193, FBQ-664, FBQ-376, FBQ-048.",
        "note": "Prior static copula parameters were unstable; time variation adds estimation risk."
    },
    {
        "id": "S04-03",
        "title": "Hierarchical Bayesian cross-context translation with LKJ covariance and HDI coverage validation",
        "chunks": [5],
        "docs": [{"doc_id": "1098830831", "chunk_ref": "1098830831#0", "url": "https://www.scribd.com/document/1098830831/Hierarchical-Bayesian-Modeling-of-Cross-League-Per-pdf"}],
        "description": "Separate league/team/age components for player-metric translation in a multivariate hierarchical model with an LKJ prior on metric correlation; validate with held-out 90% HDI empirical coverage (near nominal) and R-hat convergence.",
        "formula": "y_(i,m)=alpha_m+league_(l(i),m)+team_(t(i),m)+age_(a(i),m)+eps_(i,m); Sigma~LKJ(eta); coverage=#(y_i in 90% HDI)/n; R-hat<=1.005.",
        "mapping": ["prop distribution", "calibration/validation"],
        "label": "PARTIAL",
        "master_ref": "FBQ-039, FBQ-366 (hierarchical EB), FBQ-194/FBQ-213 (partial pooling); MASTER has conformal/coverage gates but no HDI-coverage check.",
        "note": "Domain is soccer transfers; useful only as an interval-coverage validation template."
    },
    {
        "id": "S04-04",
        "title": "Bayesian model averaging with Occam's window and MC^3",
        "chunks": [6],
        "docs": [{"doc_id": "371664882", "chunk_ref": "371664882#34", "url": "https://www.scribd.com/document/371664882/statsci-1"}],
        "description": "Average predictions across candidate models weighted by posterior model probabilities; prune weak models with Occam's window and sample large model spaces with MC^3.",
        "formula": "P(Delta|D)=sum_(k in A) P(Delta|M_k,D)*P(M_k|D); Occam window A={k: max_l P(M_l|D)/P(M_k|D)<=20}; MC^3 Markov chain has equilibrium P(M_k|D).",
        "mapping": ["prop distribution", "calibration/validation"],
        "label": "NEW",
        "master_ref": "Absent from MASTER; duplicate of SCRIBD-B02 S02-04 (do not double-count).",
        "note": "Already surfaced in batch 02; kept for completeness and not re-proposed."
    },
    {
        "id": "S04-05",
        "title": "Price-controlled forecast-encompassing edge regression with clustered SEs",
        "chunks": [12, 27],
        "docs": [
            {"doc_id": "1095816330", "chunk_ref": "1095816330#39", "url": "https://www.scribd.com/document/1095816330/ssrn-7550440-pdf"},
            {"doc_id": "1095816330", "chunk_ref": "1095816330#8", "url": "https://www.scribd.com/document/1095816330/ssrn-7550440-pdf"}
        ],
        "description": "Regress the realized outcome (or de-vigged closing probability) on market price and model edge (model minus market) and test whether the edge coefficient is >0 controlling for price; algebraically equivalent to a market+model regression; use WLS with p(1-p) weights and match/game-clustered SEs; report raw/proportional/Shin de-vig variants.",
        "formula": "e_i=p_hat_i-p_mid_i; y_i=alpha+beta_mid*p_mid_i+beta_edge*e_i+eps_i (WLS weight 1/[p_mid_i(1-p_mid_i)]); test beta_edge>0 with cluster-robust SE; equivalence beta_edge_D=beta_model_B and beta_mid_D=beta_mid_B+beta_model_B.",
        "mapping": ["calibration/validation", "alt-leg probability", "pricing rule"],
        "label": "NEW",
        "master_ref": "No forecast-encompassing test in MASTER; nearest residual-over-market models FBQ-040/FBQ-077, Shin devig XRES-006, calibration maps FBQ-033.",
        "note": "Validation gate; does not add direct hit-rate lift."
    },
    {
        "id": "S04-06",
        "title": "Wrapper-quote filter and pre-resolution anchor timing",
        "chunks": [27, 12],
        "docs": [
            {"doc_id": "1095816330", "chunk_ref": "1095816330#8", "url": "https://www.scribd.com/document/1095816330/ssrn-7550440-pdf"},
            {"doc_id": "1095816330", "chunk_ref": "1095816330#39", "url": "https://www.scribd.com/document/1095816330/ssrn-7550440-pdf"}
        ],
        "description": "Drop two-sided quotes whose spread is so wide that the mid has no information about the outcome (posted before trading starts; example median wrapper spread 0.55 and wrapper AUC 0.506); test pre-resolution anchor timing (last mid before start vs anchors 0.25/0.5 h earlier).",
        "formula": "wrapper if (ask-bid)>=W (example W=0.55); keep quote if spread<W and time_to_start>=0; anchor variants T0=last mid with hours_to_start>=0 vs p_pre at 0.25/0.5 h earlier; compare OOS Brier/log-loss and AUC with vs without wrapper rows.",
        "mapping": ["pricing rule", "calibration/validation", "grading"],
        "label": "NEW",
        "master_ref": "MASTER has stale-quote tests (FBQ-155) and a 5c spread filter (FBQ-448); no wrapper-quote AUC filter or pre-resolution anchor sensitivity.",
        "note": "Targets noisy early quotes in thin alt markets."
    },
    {
        "id": "S04-07",
        "title": "Insider-share expected-profit-maximizing bookmaker pricing (Shin family)",
        "chunks": [60],
        "docs": [{"doc_id": "671622909", "chunk_ref": "671622909#8", "url": "https://www.scribd.com/document/671622909/04-betting-odds-and-theory-EN"}],
        "description": "Bookmaker maximizes expected profit with an informed-bettor share z; quotes are proportional to sqrt(z*p_i+(1-z)*p_i^2) under a probability-sum constraint; Shin (1993) is the special case R=0, alpha=1.",
        "formula": "expected stake on i = p_i(1-z)+z with z=alpha*z*; y_i=sqrt(z*p_i+(1-z)*p_i^2); pi_i=beta* * y_i/sum_j y_j; sum_j pi_j<=beta*; solve z from observed quotes.",
        "mapping": ["alt-leg probability", "pricing rule"],
        "label": "PARTIAL",
        "master_ref": "XRES-006, FBQ-011, FBQ-260, GH-013 (Shin de-vig variants); expected-profit-max version not separately tested.",
        "note": "Asymmetric margin allocation across favorite/longshot bands; variant of known Shin."
    },
    {
        "id": "S04-08",
        "title": "KL-advantage strategy diagnostic and dataset-level evaluation",
        "chunks": [18, 24],
        "docs": [
            {"doc_id": "713883630", "chunk_ref": "713883630#19", "url": "https://www.scribd.com/document/713883630/Sports-betting-strategies-IMAJMM-Review"},
            {"doc_id": "713883630", "chunk_ref": "713883630#10", "url": "https://www.scribd.com/document/713883630/Sports-betting-strategies-IMAJMM-Review"}
        ],
        "description": "Measure player/model vs bookmaker skill by KL (cross-entropy) advantage, with expected Kelly growth proportional to the KL advantage; evaluation table includes dataset size, book/model accuracy, outcome count, odds range, margin, and delta-KL; exchange commission and simultaneous-bet variants.",
        "formula": "delta_KL=E_p[log(p_hat/q_book)] (or cross-entropy difference); Kelly growth ~ delta_KL; commission-adjusted exchange Kelly formula; multiple simultaneous bets via joint log-utility.",
        "mapping": ["sizing", "calibration/validation"],
        "label": "PARTIAL",
        "master_ref": "XRES-008 (KL-divergence leg ranking vs raw edge, no edge), FBQ-012/SLQ-002/SLQ-004 Kelly, FBQ-358 multivariate Kelly.",
        "note": "delta_KL as an ex-ante growth diagnostic; no new sizing rule."
    },
    {
        "id": "S04-09",
        "title": "Event-weighted TrueSkill player ratings",
        "chunks": [25, 37],
        "docs": [
            {"doc_id": "672678101", "chunk_ref": "672678101#19", "url": "https://www.scribd.com/document/672678101/Justin-Dastous-Research-Paper"},
            {"doc_id": "672678101", "chunk_ref": "672678101#30", "url": "https://www.scribd.com/document/672678101/Justin-Dastous-Research-Paper"}
        ],
        "description": "Update player skill per on-ice event rather than per game; weight each event by its probability of leading to a goal; hockey implementation uses NHL play-by-play 2018-2022 with priors mu0=100, sigma0=100/8, beta=sigma0/2; event-level ratings are more stable than game-level.",
        "formula": "performance p_i ~ N(mu_i, sigma_i^2+beta^2); event weight w_e ~ P(goal next | event e); update (mu_i,sigma_i) per event with weight w_e; mu0=100, sigma0=12.5.",
        "mapping": ["prop distribution", "feature (player skill)"],
        "label": "PARTIAL",
        "master_ref": "PPA-004 (NHL two-stage TOI + Corsi/Fenwick + PP1) and FBQ-052 (player-opponent matchup); TrueSkill/event-weighted ratings absent.",
        "note": "Feature candidate for NHL points/SOG props; needs event-level PBP."
    },
    {
        "id": "S04-10",
        "title": "Distance-dependent Chinese restaurant process with recency decay and hierarchical backoff",
        "chunks": [42],
        "docs": [{"doc_id": "1098601551", "chunk_ref": "1098601551#10", "url": "https://www.scribd.com/document/1098601551/HierarchicalBayesian-pdf"}],
        "description": "Cluster sequential categorical events with an exponential recency decay; the hierarchical version backs off to shorter history contexts; used as a nonparametric prior for next-event prediction.",
        "formula": "P(join cluster c) proportional to decayed cluster mass exp(-lambda*distance); k_t ~ ddHDP(alpha*|u_t|, lambda*|u_t|, G_pi(u_t), D); pi(u_t)=one-element-shorter suffix of context u_t.",
        "mapping": ["prop distribution", "feature"],
        "label": "NEW",
        "master_ref": "No CRP/recency-decay clustering in MASTER; nearest FBQ-092/FBQ-106 hazard role persistence and FBQ-039 EB shrinkage.",
        "note": "Speculative; low expected lift on alt-leg probability."
    },
    {
        "id": "S04-11",
        "title": "Portfolio variance via correlation matrix and tail-risk capital",
        "chunks": [52],
        "docs": [{"doc_id": "890723443", "chunk_ref": "890723443#30", "url": "https://www.scribd.com/document/890723443/Dominic-Cortis-Betting-Markets-Defining-Odds-Restrictions-Exploring-Market-Inefficiencies-and-Measuring-Bookmaker-Solvency"}],
        "description": "Portfolio variance from a correlation matrix and per-bet standard deviations; normal approximation for aggregated P&L; compare VaR with Expected Shortfall beyond VaR; solvency threshold example E[profit]>=4.5*SD.",
        "formula": "Var(Pi)=s^T C s where s_j=sqrt(Var_j); Pi~N(E[Pi], Var(Pi)); ES=E[loss | loss>VaR]; require E[profit]/SD>=k (example k=4.5).",
        "mapping": ["sizing", "SGP/correlation", "grading"],
        "label": "PARTIAL",
        "master_ref": "FBQ-358 residual covariance + multivariate Kelly (NO EDGE), FBQ-016 cross-sport portfolio correlation.",
        "note": "Standard risk aggregation; ES vs VaR not separately used in grading."
    },
    {
        "id": "S04-12",
        "title": "Bid-ask spread regression on turnover and realized volatility",
        "chunks": [56],
        "docs": [{"doc_id": "1076683694", "chunk_ref": "1076683694#5", "url": "https://www.scribd.com/document/1076683694/ssrn-2621373"}],
        "description": "Cross-sectional spread model from turnover and annualized realized volatility; example signs: volume negative, volatility positive.",
        "formula": "S_i=alpha+beta1*V_i+beta2*sigma_i+eps_i; S_i=(ask-bid)/mid; V_i=turnover; sigma_i=annualized realized SD of daily returns.",
        "mapping": ["pricing rule", "live cash-out", "maker/RFQ cost"],
        "label": "PARTIAL",
        "master_ref": "FBQ-310 depth-conditioned RFQ haircut, FBQ-034 fee drag, FBQ-646 maker cancel-replace.",
        "note": "Simple quote-width forecaster; could proxy Kalshi spread where volume/volatility exist."
    },
    {
        "id": "S04-13",
        "title": "Heteroskedastic WLS payout-bias regression with fixed effects and forecast encompassing",
        "chunks": [67, 65, 89, 96],
        "docs": [
            {"doc_id": "1060202014", "chunk_ref": "1060202014#8", "url": "https://www.scribd.com/document/1060202014/IJF-copy"},
            {"doc_id": "372419905", "chunk_ref": "372419905#7", "url": "https://www.scribd.com/document/372419905/Report"},
            {"doc_id": "1016072429", "chunk_ref": "1016072429#3", "url": "https://www.scribd.com/document/1016072429/Information-Prices-and-Efficiency-in-an-Online-Betting-Market"},
            {"doc_id": "372419905", "chunk_ref": "372419905#1", "url": "https://www.scribd.com/document/372419905/Report"}
        ],
        "description": "Test favourite-longshot bias and efficiency with inverse-variance WLS, league/season/price-decile fixed effects, and match-clustered SEs; cross-book encompassing regression tests whether other books' / a model's probabilities explain residuals of a book.",
        "formula": "Pi_ijk=sum_j a_j*L_j+sum_k b_k*S_k+sum_n g_n*D_n+v_ijk; WLS weight 1/[O^2*p(1-p)]; efficiency H0: beta_h=beta_a=beta_z=0; encompassing: resid_ij=alpha_j+beta_hj*h_ij+beta_aj*a_ij+beta_zj*z_ij+sum_(k!=j) beta_kj*z_ik+phi_t+eta_ij, cluster by match.",
        "mapping": ["calibration/validation", "pricing rule"],
        "label": "PARTIAL",
        "master_ref": "FBQ-011, FBQ-033 (price-band calibration), FBQ-068/FBQ-079 (over/under bias), FBQ-087 (line movement); encompassing piece overlaps S04-05.",
        "note": "Bias regression is a variant of current price-band calibration; WLS/cluster recipe is textbook."
    },
    {
        "id": "S04-14",
        "title": "Binned KL-divergence calibration loss and residual-entropy diagnostic",
        "chunks": [68],
        "docs": [{"doc_id": "1048086555", "chunk_ref": "1048086555#4", "url": "https://www.scribd.com/document/1048086555/Model-calibration"}],
        "description": "Train calibrator f(p_raw) by minimizing sample-weighted KL divergence between empirical bin hit rate and mean calibrated probability in each bin; consider spline, GP, or small-NN calibrators; residual-entropy consistency across bins as a diagnostic.",
        "formula": "P_hat(Y=1|B_k)=N_(k,1)/N_k; Phat_cal(B_k)=(1/N_k)*sum_(j in B_k) f(p_raw,j); L_cal=sum_k (N_k/N)*[P_hat*log(P_hat/Phat_cal)+(1-P_hat)*log((1-P_hat)/(1-Phat_cal))].",
        "mapping": ["calibration/validation"],
        "label": "PARTIAL",
        "master_ref": "FBQ-029 calibration sweep, FBQ-231/FBQ-330 Beta/Platt/Venn-Abers/Spline calibrators, FBQ-054 quantile; binned KL objective not separately tested.",
        "note": "Expected small gain over current ECE/Brier-selected calibrators."
    },
    {
        "id": "S04-15",
        "title": "Win-probability bin calibration and predicted-margin SD vs market line",
        "chunks": [71],
        "docs": [{"doc_id": "821939461", "chunk_ref": "821939461#0", "url": "https://www.scribd.com/document/821939461/Kiss-Ell-2017"}],
        "description": "Compare model win-probability bins against realized win rates (example >=60%, >=80%, >=85%); compare model margin SD with the Vegas line SD.",
        "formula": "bin calibration = observed win rate vs mean p_hat per bin; report SD(predicted margin) vs SD(Vegas line).",
        "mapping": ["calibration/validation", "grading"],
        "label": "KNOWN",
        "master_ref": "FBQ-011, FBQ-029, FBQ-033 calibration maps; FBQ-040 Brier vs market."
    },
    {
        "id": "S04-16",
        "title": "Inventory-limited market making and Avellaneda-Stoikov with alpha-driven intensities",
        "chunks": [81, 95],
        "docs": [
            {"doc_id": "880576889", "chunk_ref": "880576889#3", "url": "https://www.scribd.com/document/880576889/Market-Making-Models-VertoxQuant-1"},
            {"doc_id": "694645969", "chunk_ref": "694645969#17", "url": "https://www.scribd.com/document/694645969/slides-Market-Microstructure-2"}
        ],
        "description": "Market maker with an inventory limit Q maximizes CARA utility over bid/ask quotes; arrival intensities decay with quote distance; alpha shifts buy/sell Poisson intensities; trend and impact extensions.",
        "formula": "lambda_buy(delta)=A*exp(-k*delta); lambda_sell analog; max E[-exp(-gamma*X_T)] s.t. |q|<=Q; optimal quotes via matrix M; alpha model: Poisson intensities mu_t^+ and mu_t^- depend on alpha.",
        "mapping": ["maker/quotes", "live cash-out"],
        "label": "KNOWN",
        "master_ref": "FBQ-646 (Poisson quote arrival / A-S skewed maker cancel-replace), GH-009 (inventory/adverse-selection RFQ requote policy), maker studies."
    },
    {
        "id": "S04-17",
        "title": "Multivariate Kelly for mutually exclusive outcomes with exchange commission",
        "chunks": [92, 100],
        "docs": [
            {"doc_id": "175184181", "chunk_ref": "175184181#1", "url": "https://www.scribd.com/document/175184181/Optimal-Betting-Strategy-Win-Draw-Loss"},
            {"doc_id": "175184181", "chunk_ref": "175184181#3", "url": "https://www.scribd.com/document/175184181/Optimal-Betting-Strategy-Win-Draw-Loss"}
        ],
        "description": "Joint log-utility stakes for two correlated bets on the same market (win vs draw-or-win) increase expected profit at fixed exposure even when one branch is individually -EV; Commission-adjusted exchange Kelly formula.",
        "formula": "single f*=(M*p-1)/(M-1); joint f solves d/df_j E[log(1+sum_l f_l*r_l)]=0; exchange commission t adjusts payout to (1-t); example: $1,000 bankroll, p=(0.60,0.25,0.15), joint solution B0=0.1357, L0=0.0643.",
        "mapping": ["sizing", "SGP construction"],
        "label": "PARTIAL",
        "master_ref": "FBQ-358 multivariate Kelly governance (NO EDGE), FBQ-012, SLQ-002, SLQ-004.",
        "note": "Relevant when stakes scale beyond fixed $5; illustrates hedging within a correlated market."
    },
    {
        "id": "S04-18",
        "title": "Implementation shortfall execution benchmark",
        "chunks": [49],
        "docs": [{"doc_id": "1065260861", "chunk_ref": "1065260861#3", "url": "https://www.scribd.com/document/1065260861/Institutional-Algorithmic-Trading-and-Market-Microstructure-Framework"}],
        "description": "Execution-quality metric comparing average fill price to decision price in basis points, signed by buy/sell.",
        "formula": "IS=[S*(P_avg-P_0)/P_0]*10000 bps, S=+1 buy, S=-1 sell.",
        "mapping": ["grading", "execution"],
        "label": "PARTIAL",
        "master_ref": "XRES-010 fill markout, FBQ-034 fee drag, FBQ-448 spread filter; explicit decision-price IS absent.",
        "note": "Metric only; no expected hit-rate lift."
    },
    {
        "id": "S04-19",
        "title": "Investor-sentiment and predicted-vs-actual line-movement features",
        "chunks": [53, 57, 90],
        "docs": [
            {"doc_id": "719598315", "chunk_ref": "719598315#18", "url": "https://www.scribd.com/document/719598315/1997-Identifying-Investor-Sentiment"},
            {"doc_id": "719598315", "chunk_ref": "719598315#26", "url": "https://www.scribd.com/document/719598315/1997-Identifying-Investor-Sentiment"},
            {"doc_id": "750713453", "chunk_ref": "750713453#14", "url": "https://www.scribd.com/document/750713453/Sportsbetting-sentiment-research"}
        ],
        "description": "Fan-sentiment (Facebook likes) and streak/revenge features explain bookmaker implied probabilities; distinguish bets against predicted line movement from actual line movement (which embeds injury/weather news).",
        "formula": "implied_prob ~ f(win%, point diff, likes difference, rest, prior matchup); compare returns on bets against predicted vs actual line changes.",
        "mapping": ["feature", "live cash-out"],
        "label": "PARTIAL",
        "master_ref": "FBQ-087 (open-to-close movement), FBQ-019 (market timing), FBQ-155 (steam vs stale quote), FBQ-020 (schedule/rest)."
    },
    {
        "id": "S04-20",
        "title": "Conditional spread-streak inefficiency strategies",
        "chunks": [62],
        "docs": [{"doc_id": "402614380", "chunk_ref": "402614380#24", "url": "https://www.scribd.com/document/402614380/Betting-Markets-123009"}],
        "description": "Conditional strategies in college football: bet home teams that beat the spread; fade teams that lost to the spread in prior weeks; tests of market inefficiency.",
        "formula": "streak/sign indicator from prior ATS result; compare returns against unconditional home/favorite baselines.",
        "mapping": ["feature"],
        "label": "PARTIAL",
        "master_ref": "FBQ-020, FBQ-061, FBQ-088 schedule/context/game-script features.",
        "note": "Indicator-only feature; overlaps existing form/rest features."
    },
    {
        "id": "S04-21",
        "title": "Count distributions (NB2/ZINB, bivariate Poisson) and mixture correction of hierarchical overshrinkage",
        "chunks": [1, 2, 8, 11, 13, 22, 33],
        "docs": [
            {"doc_id": "1070509000", "chunk_ref": "1070509000#1", "url": "https://www.scribd.com/document/1070509000/2405-10247v3"},
            {"doc_id": "751717181", "chunk_ref": "751717181#1", "url": "https://www.scribd.com/document/751717181/Bayesian-hierarchical"},
            {"doc_id": "850087159", "chunk_ref": "850087159#7", "url": "https://www.scribd.com/document/850087159/impact-of-video-abstract"},
            {"doc_id": "1039316416", "chunk_ref": "1039316416#23", "url": "https://www.scribd.com/document/1039316416/Predictions-of-european-basketball-match"},
            {"doc_id": "751717181", "chunk_ref": "751717181#5", "url": "https://www.scribd.com/document/751717181/Bayesian-hierarchical"},
            {"doc_id": "1056544946", "chunk_ref": "1056544946#0", "url": "https://www.scribd.com/document/1056544946/Baio-Blangiardo-2010-Bayesian-Hierarchical-Model-for-the-Prediction-of-Football-Results"},
            {"doc_id": "661327621", "chunk_ref": "661327621#20", "url": "https://www.scribd.com/document/661327621/Scoring-Probability"}
        ],
        "description": "Choose negative binomial / zero-inflated NB when count variance exceeds the mean; bivariate Poisson with a shared component models score dependence; a mixture model reduces hierarchical overshrinkage of extreme effects.",
        "formula": "NB2 Var=mu+alpha*mu^2; ZINB P(y)=pi*1[y=0]+(1-pi)*NB(y); bivariate Poisson Y1=X1+X3, Y2=X2+X3, Cov=lam3; mixture prior theta_i ~ sum_k w_k*N(mu_k,tau_k^2).",
        "mapping": ["prop distribution", "alt-leg probability"],
        "label": "KNOWN",
        "master_ref": "FBQ-035, FBQ-054, FBQ-108, FBQ-385 (NB2/ZINB/bivariate Poisson), FBQ-039 (hierarchical EB).",
        "note": "Mixture-prior overshrinkage correction not separately tested, but standard hierarchical EB lineage."
    },
    {
        "id": "S04-22",
        "title": "Binary/digital payoff and American-option optimal stopping for cash-out",
        "chunks": [20, 26, 36, 59, 78, 98, 106, 110],
        "docs": [
            {"doc_id": "997083672", "chunk_ref": "997083672#10", "url": "https://www.scribd.com/document/997083672/American-Option-Pricing"},
            {"doc_id": "636664159", "chunk_ref": "636664159#0", "url": "https://www.scribd.com/document/636664159/Untitled"},
            {"doc_id": "1020944023", "chunk_ref": "1020944023#2", "url": "https://www.scribd.com/document/1020944023/Valuing-American-Options-by-Simulation"},
            {"doc_id": "963963906", "chunk_ref": "963963906#3", "url": "https://www.scribd.com/document/963963906/Bjerksund-Stensland-Closed-form-valuation-of-american-option"},
            {"doc_id": "997083672", "chunk_ref": "997083672#2", "url": "https://www.scribd.com/document/997083672/American-Option-Pricing"},
            {"doc_id": "321520260", "chunk_ref": "321520260#3", "url": "https://www.scribd.com/document/321520260/Digital-Options"},
            {"doc_id": "332629194", "chunk_ref": "332629194#0", "url": "https://www.scribd.com/document/332629194/Digital-Option"},
            {"doc_id": "896071445", "chunk_ref": "896071445#0", "url": "https://www.scribd.com/document/896071445/Financial-Engineering-Lesson-3-Binary-options"}
        ],
        "description": "Kalshi contract is a cash-or-nothing binary; cash-out is an early-exercise/sale decision; value via LSMC, binomial trees, or closed-form Bjerksund-Stensland approximations.",
        "formula": "digital payoff D*1[S_T>K]; optimal stopping V_t=max(exercise_t, E[exp(-r*dt)*V_(t+dt)]); LSMC regresses discounted continuation value on basis functions of state.",
        "mapping": ["live cash-out", "pricing"],
        "label": "KNOWN",
        "master_ref": "FBQ-007 (live pricing and cash-out), cash-out DP in MASTER; binary-options framing in 2026-12-25 alpha note.",
        "note": "No new formula for binary Kalshi contracts."
    },
    {
        "id": "S04-23",
        "title": "In-game time-interval goal hazard for live under/over trading",
        "chunks": [134],
        "docs": [{"doc_id": "198350451", "chunk_ref": "198350451#0", "url": "https://www.scribd.com/document/198350451/Short-Term-Betfair-Football-Trading-Modelling"}],
        "description": "Historical goal timing in 2-minute intervals gives the probability that a 0-0 score survives; low-hazard intervals are used for short-term back/lay under 2.5 trades.",
        "formula": "P(no goal in [t1,t2] | 0-0 at t1)=exp(-integral_(t1)^(t2) lam(s) ds) estimated from goal-time histogram; select intervals with hazard <4%.",
        "mapping": ["live cash-out"],
        "label": "KNOWN",
        "master_ref": "FBQ-028 survival/hazard equations for live cash-out, FBQ-007.",
        "note": "Soccer-specific; simple version of existing hazard pipeline."
    },
    {
        "id": "S04-24",
        "title": "Sports model evaluation metrics and non-stationarity caution",
        "chunks": [15, 38, 46],
        "docs": [
            {"doc_id": "826092315", "chunk_ref": "826092315#42", "url": "https://www.scribd.com/document/826092315/Methodology-and-evaluation-in-sports-analytics-challenges-approaches-and-lessons-learned"},
            {"doc_id": "665160273", "chunk_ref": "665160273#12", "url": "https://www.scribd.com/document/665160273/Sports-Eval-Ebem"},
            {"doc_id": "665160273", "chunk_ref": "665160273#6", "url": "https://www.scribd.com/document/665160273/Sports-Eval-Ebem"}
        ],
        "description": "Reliability diagrams, Brier score, log-loss, and ECE for probability models; non-stationarity means data older than one or two seasons may not be relevant.",
        "formula": "reliability diagram observed vs predicted bin; Brier=(1/N)*sum(p_i-y_i)^2; logloss=-(1/N)*sum[y*log p+(1-y)*log(1-p)]; ECE=sum_k (N_k/N)*|acc_k-conf_k|.",
        "mapping": ["calibration/validation"],
        "label": "KNOWN",
        "master_ref": "FBQ-011, FBQ-029, FBQ-040, FBQ-043, FBQ-056."
    },
    {
        "id": "S04-25",
        "title": "Odds movement forecasting with last-traded-only data limitation",
        "chunks": [21],
        "docs": [{"doc_id": "1055199054", "chunk_ref": "1055199054#4", "url": "https://www.scribd.com/document/1055199054/Full-Text-01"}],
        "description": "Free-tier exchange data gives only last traded price at 1-minute intervals, not best offers; research gap on forecasting odds movement (dynamic Skellam in horse racing).",
        "formula": "data limitation: last_trade_t at 1-min grid; no bid/ask; forecast delta odds (Skellam model in cited horse-racing work).",
        "mapping": ["feature", "calibration/validation"],
        "label": "PARTIAL",
        "master_ref": "FBQ-087 (open-to-close move regimes), FBQ-155 (steam vs stale quote), FBQ-019 (market timing).",
        "note": "Data-quality caveat rather than a formula."
    },
    {
        "id": "S04-26",
        "title": "Copula families: Gaussian/t, Clayton, Gumbel-Hougaard, survival copula and tail dependence",
        "chunks": [14, 17, 29, 32],
        "docs": [
            {"doc_id": "796755667", "chunk_ref": "796755667#3", "url": "https://www.scribd.com/document/796755667/Copulas-Exercises"},
            {"doc_id": "854868493", "chunk_ref": "854868493#6", "url": "https://www.scribd.com/document/854868493/Performance-Analysis-of-RIS-Assisted-Communication-With-Direct-Link-A-New-Copula-Application"},
            {"doc_id": "1011476753", "chunk_ref": "1011476753#1", "url": "https://www.scribd.com/document/1011476753/Copula"},
            {"doc_id": "796755667", "chunk_ref": "796755667#0", "url": "https://www.scribd.com/document/796755667/Copulas-Exercises"}
        ],
        "description": "Exercise sheets define Gaussian, Student-t, Clayton, Gumbel-Hougaard and survival copulas, upper/lower tail dependence, and Archimedean generator properties.",
        "formula": "Gaussian C(u,v)=Phi_Sigma(Phi^-1(u),Phi^-1(v)); t-copula with df nu; Clayton C=(u^-theta+v^-theta-1)^(-1/theta); Gumbel C=exp(-[(-ln u)^theta+(-ln v)^theta]^(1/theta)); survival copula C_hat(u,v)=u+v-1+C(1-u,1-v).",
        "mapping": ["SGP/correlation"],
        "label": "KNOWN",
        "master_ref": "FBQ-069, FBQ-119, FBQ-193, FBQ-376, FBQ-664."
    }
]

# Chunk dispositions (all 139)
DISP = {
 0:"S04-01",1:"S04-21",2:"S04-21",3:"LOW",4:"S04-02",5:"S04-03",6:"S04-04",7:"LOW",8:"S04-21",9:"LOW",
 10:"LOW",11:"S04-21",12:"S04-05",13:"S04-21",14:"S04-26",15:"S04-24",16:"LOW",17:"S04-26",18:"S04-08",19:"LOW",
 20:"S04-22",21:"S04-25",22:"S04-21",23:"LOW",24:"S04-08",25:"S04-09",26:"S04-22",27:"S04-06",28:"LOW",29:"S04-26",
 30:"LOW",31:"LOW",32:"S04-26",33:"S04-21",34:"UNREADABLE",35:"LOW",36:"S04-22",37:"S04-09",38:"S04-24",39:"LOW",
 40:"NOISE",41:"LOW",42:"S04-10",43:"NOISE",44:"LOW",45:"NOISE",46:"S04-24",47:"NOISE",48:"LOW",49:"S04-18",
 50:"LOW",51:"LOW",52:"S04-11",53:"S04-19",54:"LOW",55:"LOW",56:"S04-12",57:"S04-19",58:"LOW",59:"S04-22",
 60:"S04-07",61:"LOW",62:"S04-20",63:"LOW",64:"NOISE",65:"S04-13",66:"LOW",67:"S04-13",68:"S04-14",69:"NOISE",
 70:"LOW",71:"S04-15",72:"NOISE",73:"LOW",74:"NOISE",75:"LOW",76:"NOISE",77:"NOISE",78:"S04-22",79:"LOW",
 80:"NOISE",81:"S04-16",82:"LOW",83:"LOW",84:"NOISE",85:"NOISE",86:"NOISE",87:"LOW",88:"NOISE",89:"S04-13",
 90:"S04-19",91:"NOISE",92:"S04-17",93:"LOW",94:"LOW",95:"S04-16",96:"S04-13",97:"NOISE",98:"S04-22",99:"NOISE",
 100:"S04-17",101:"NOISE",102:"NOISE",103:"UNREADABLE",104:"LOW",105:"NOISE",106:"S04-22",107:"NOISE",108:"LOW",
 109:"NOISE",110:"S04-22",111:"NOISE",112:"NOISE",113:"NOISE",114:"NOISE",115:"LOW",116:"LOW",117:"LOW",
 118:"LOW",119:"NOISE",120:"UNREADABLE",121:"NOISE",122:"LOW",123:"NOISE",124:"NOISE",125:"NOISE",126:"NOISE",
 127:"NOISE",128:"UNREADABLE",129:"NOISE",130:"NOISE",131:"LOW",132:"NOISE",133:"NOISE",134:"S04-23",135:"NOISE",
 136:"NOISE",137:"NOISE",138:"NOISE"
}
assert sorted(DISP.keys()) == list(range(139))
item_ids = [x["id"] for x in ITEMS]
for v in DISP.values():
    assert v in item_ids or v in ("LOW", "NOISE", "UNREADABLE"), v

subst = [i for i,v in DISP.items() if v.startswith("S04")]
low = [i for i,v in DISP.items() if v == "LOW"]
noise = [i for i,v in DISP.items() if v == "NOISE"]
unreadable = [i for i,v in DISP.items() if v == "UNREADABLE"]
label_counts = {k: sum(1 for x in ITEMS if x["label"] == k) for k in ("NEW", "PARTIAL", "KNOWN")}

NEW_RANKED = [
    {
        "rank": 1,
        "item_id": "S04-06",
        "label": "NEW",
        "title": "Wrapper-quote filter and pre-resolution anchor timing",
        "expected_impact_on_high_prob_alt_legs": "Medium: removing pre-trade wrapper quotes and choosing the right pre-resolution anchor can remove noisy early prices that distort high-probability alt-leg calibration; no direct alpha if the market is already sharp.",
        "testability_on_existing_walk_forward": "High: F1/F2 alt-leg panels and F3 Dec-2026 real Kalshi quote_time_log + results.jsonl already contain quote timestamps/two-sided quotes and outcomes.",
        "why": "Concrete filter (spread threshold / AUC diagnostic) with a direct calibration and hit-rate metric; absent from MASTER despite stale/spread-filter lineage."
    },
    {
        "rank": 2,
        "item_id": "S04-05",
        "label": "NEW",
        "title": "Price-controlled forecast-encompassing edge regression",
        "expected_impact_on_high_prob_alt_legs": "Medium: a gate that rejects model edges that merely re-express the market price prevents false promotion of high-probability legs; indirect lift via better leg selection.",
        "testability_on_existing_walk_forward": "High: run on existing F1/F2/F3 leg predictions and outcomes with ET-date/game clustering; no new data needed.",
        "why": "Adds an incremental-information test controlling for price; MASTER has residual-over-market models but no encompassing test."
    },
    {
        "rank": 3,
        "item_id": "S04-04",
        "label": "NEW",
        "title": "Bayesian model averaging with Occam's window (duplicate of SCRIBD-B02 S02-04)",
        "expected_impact_on_high_prob_alt_legs": "Medium: weighting multiple distribution families by posterior model probability could improve tail calibration.",
        "testability_on_existing_walk_forward": "High: existing frozen family predictions are reusable.",
        "why": "Already extracted and queued by batch 02; kept in ranking for completeness, not re-proposed."
    },
    {
        "rank": 4,
        "item_id": "S04-02",
        "label": "NEW",
        "title": "Dynamic copula parameter via ARFIMA on cross-product proxy",
        "expected_impact_on_high_prob_alt_legs": "Low-medium: time-varying tail dependence could improve joint pricing of same-game high-prob stacks, but static copula gains were not significant and extra parameters add risk.",
        "testability_on_existing_walk_forward": "Medium: same-game pair outcomes exist in F1/F2; F3 real-ask combos exist, though combo sample is limited.",
        "why": "Method is concrete and fits existing SGP pair panels; low prior probability of clearing gates."
    },
    {
        "rank": 5,
        "item_id": "S04-10",
        "label": "NEW",
        "title": "Distance-dependent Chinese restaurant process with recency decay",
        "expected_impact_on_high_prob_alt_legs": "Low: context/role clustering is indirect and likely already captured by hazard role-persistence features.",
        "testability_on_existing_walk_forward": "Low-medium: requires sequential context features not in the current alt-leg panel.",
        "why": "Speculative nonparametric prior; out of main path."
    }
]

TESTS = [
    {
        "rank": 1,
        "item_id": "S04-06",
        "item_label": "NEW",
        "title": "Wrapper-quote filter + pre-resolution anchor timing on high-probability alt legs",
        "hypothesis": "Excluding pre-trade two-sided quotes whose spread is so wide that the mid is uninformative (wrapper quotes), and anchoring at the last mid before start rather than 0.25/0.5 h earlier, improves calibration and fee-adjusted selection of high-probability alt legs versus the current all-quote baseline.",
        "data": "F1/F2 walk-forward alt-leg panels using real-vig consensus_main (never translated_main_fair); F3 Dec-2026 real Kalshi legs from quote_time_log + results.jsonl with UTC->America/New_York ET slate_date joins, DNP excluded, Nov 28-29 excluded, exact ceil taker fee, coverage gate >=15 ET dates and >=23k legs; real-vig consensus_main and real Kalshi asks only.",
        "design": "Pre-register a fixed grid of wrapper thresholds W in {0.30, 0.40, 0.50, 0.55} and anchor offsets 0, 0.25, 0.5 h. For each leg/slate, compare baseline (current quote selection/anchor) vs variants that drop rows with (ask-bid)>=W before tip and variants re-anchored earlier. Score outcomes OOS; B=2000 game- and ET-date-clustered bootstrap; BH+Holm over full grid; run frozen_evaluator and blind_recompute; delete intermediate prediction dumps.",
        "exact_oos_metric": "Primary: date- and game-clustered delta-Brier and delta-log-loss on high-probability alt legs (p_prior>=0.90) versus current baseline, plus top-K (K=10/20 per slate) hit-rate change; require negative delta-Brier in both F1 and F2 with BH q<=0.05 across all cells. Secondary: F3 real-ask post-fee taker ROI and hit rate vs baseline (maker claims only via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet, diagnostic if <15 dates). Coverage gate PASS required.",
        "decision_rule": "Promote a DEPLOYABLE FIX only if both folds improve with corrected significance and F3 is non-negative; no EDGE without real-ask ROI CI>0."
    },
    {
        "rank": 2,
        "item_id": "S04-05",
        "item_label": "NEW",
        "title": "Price-controlled forecast-encompassing gate for high-probability alt-leg models",
        "hypothesis": "A candidate model's edge (model probability minus market mid) contains incremental information beyond the market price; beta_edge>0 controlling for price on OOS outcomes, and positive-edge legs beat market-agreeing legs.",
        "data": "Same F1/F2/F3 panels and coverage gate as Test 1; ET slate_date joins; real-vig consensus_main and real Kalshi asks; exact fees; Nov 28-29 and DNP excluded; synthetic fair rows never used for ROI.",
        "design": "For each frozen candidate model/feature variant, form e=p_model-p_ask_mid and fit OOS WLS y ~ p_ask_mid + e with weights p(1-p) and game/ET-date cluster-robust SEs (equivalently market+model regression). Compare to a market-only baseline; run over the registered candidate family with BH+Holm; frozen_evaluator + blind_recompute; delete temporary prediction dumps.",
        "exact_oos_metric": "Primary: OOS beta_edge with game/ET-date cluster-robust 95% CI (require lower bound >0 in both F1 and F2) and date-clustered delta-Brier/delta-log-loss vs market-only in 90-99% tail legs (BH q<=0.05). Secondary: F3 real-ask post-fee taker ROI and hit rate on positive-edge legs; coverage gate PASS required.",
        "decision_rule": "Candidate qualifies for forward promotion only if beta_edge CI>0 in both folds and tail calibration improves; no EDGE without F3 real-ask ROI CI>0."
    },
    {
        "rank": 3,
        "item_id": "S04-02",
        "item_label": "NEW",
        "title": "Dynamic ARFIMA copula vs static copula and independence for same-game high-prob stacks",
        "hypothesis": "A time-varying copula dependence parameter forecast by ARFIMA on a residual cross-product improves joint hit-probability calibration of same-game K=2..5 high-probability alt-leg stacks versus a static train-fit copula and independence.",
        "data": "F1/F2 same-game leg pairs/stacks from the walk-forward alt-leg panel; F3 Dec-2026 real Kalshi same-game combos from quote_time_log + results.jsonl with ET slate_date joins, coverage gate, exact fees, real-vig/real asks only.",
        "design": "On train folds only, fit ARFIMA(p,d,q) to rolling standardized-residual cross-products and build rho_t path; price joint P via Gaussian/t copula with time-varying rho_t; compare against static train-fit copula and independence; B=2000 game/ET-date clustered bootstrap; BH+Holm; frozen_evaluator + blind_recompute; delete intermediate prediction dumps.",
        "exact_oos_metric": "Primary: date- and game-clustered delta-joint-Brier and delta-joint-log-loss vs static copula and independence on same-game high-probability alt stacks (each leg p>=0.80) in F1 and F2; require improvement in both folds with BH q<=0.05. Secondary: F3 real-ask post-fee taker ROI and joint hit rate vs static/independence; coverage gate PASS required.",
        "decision_rule": "Promote only if joint calibration improves in both folds and F3 is non-negative; no EDGE without real-ask ROI CI>0."
    }
]

sections = []
sections.append("# Scribd batch 04 extraction (SCRIBD-B04)\n")
sections.append("Date: 2026-12-26. Input: `research/discovery/scribd_docs/corpus/freebuff_batches/batch_04.md` (139 pre-filtered chunks from 119 Scribd documents; batch header/index says 118/119: the file itself contains 119 unique doc ids and index.json reports 119). Compared against `research/freebuff_runs/MASTER_FINDINGS.md` and `research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md`.\n")
sections.append("Method: parsed all 139 chunks with a local digest scanner; read the condensed digest of every chunk and full raw text of the formula-dense/relevant chunks; extracted concrete formulas, distributions, pricing rules, features, and calibration/validation methods; labeled each vs MASTER_FINDINGS; ranked NEW items; proposed at most 3 follow-up tests with exact OOS metrics. Read-only: no protected DBs opened, no SQLite, no live processes, no credentials, no git commit/push. Deliverables were checked with `git ls-files --error-unmatch` and were absent/untracked before writing.\n")
sections.append("## 1. Coverage\n")
sections.append(f"- Chunks read: **139 / 139**; unique documents: **{unique_docs}**.")
sections.append(f"- Substantive chunks mapped to extracted items: **{len(subst)}**.")
sections.append(f"- Low-relevance background chunks: **{len(low)}** (indices: {', '.join(map(str, low))}).")
sections.append(f"- Noise / out-of-scope chunks: **{len(noise)}** (indices: {', '.join(map(str, noise))}).")
sections.append(f"- Unreadable chunks (garbled OCR or custom glyph encoding): **{len(unreadable)}** (indices: {', '.join(map(str, unreadable))}).")
sections.append("- Chunk 0..138 dispositions are recorded in the JSON `coverage.chunk_disposition`.")
sections.append(f"- Label counts: KNOWN={label_counts['KNOWN']}, NEW={label_counts['NEW']}, PARTIAL={label_counts['PARTIAL']}.\n")
sections.append("\n## 2. Extracted items\n")
sections.append("| ID | Doc id / URL (chunk) | Item (description) | Formula (plain notation) | Maps to | Label | MASTER reference |")
sections.append("|---|---|---|---|---|---|---|")

def esc(s):
    return s.replace("|", "\\|").replace("\n", " ")

ref_to_idx = {c["ref"]: i for i, c in enumerate(chunks_meta)}
for it in ITEMS:
    doccell = "; ".join(f"{d['doc_id']} chunk {ref_to_idx.get(d['chunk_ref'], '?')} (ref {d['chunk_ref']}) {d['url']}" for d in it["docs"])
    desc = f"**{it['title']}**: {it['description']}"
    row = f"| {it['id']} | {esc(doccell)} | {esc(desc)} | {esc(it['formula'])} | {esc(', '.join(it['mapping']))} | **{it['label']}** | {esc(it['master_ref'])} |"
    sections.append(row)

sections.append("\n## 3. Ranking of NEW items\n")
sections.append("Ranked by expected impact on high-probability alt-leg hit rates and testability on existing walk-forward data.\n")
sections.append("| Rank | ID | Item | Expected impact on high-prob alt legs | Testability on existing walk-forward | Rationale |")
sections.append("|---|---|---|---|---|---|")
for r in NEW_RANKED:
    sections.append(f"| {r['rank']} | {r['item_id']} | {esc(r['title'])} | {esc(r['expected_impact_on_high_prob_alt_legs'])} | {esc(r['testability_on_existing_walk_forward'])} | {esc(r['why'])} |")

sections.append("\n## 4. Proposed follow-up tests (max 3)\n")
for t in TESTS:
    sections.append(f"### Test {t['rank']} (NEW, {t['item_id']}): {t['title']}\n")
    sections.append(f"- **Hypothesis:** {t['hypothesis']}")
    sections.append(f"- **Data:** {t['data']}")
    sections.append(f"- **Design:** {t['design']}")
    sections.append(f"- **Exact OOS metric:** {t['exact_oos_metric']}")
    sections.append(f"- **Decision rule:** {t['decision_rule']}\n")

sections.append("## 5. Guardrails and caveats\n")
sections.append("- Research only; no protected DBs touched; no SQLite opened; no live process, port 8787, production model file, bet or trading API touched.")
sections.append("- No synthetic-ask ROI claims: any follow-up test must use real-vig consensus_main (F1/F2) and real Kalshi asks (F3); translated_main_fair rows are probability-only and never used for ROI.")
sections.append("- ET slate_date joins for box-score/quote data (never raw UTC timestamp slicing); full F3 coverage gate (>=15 ET dates, >=23k legs) required.")
sections.append("- Any maker-priced ROI/EDGE claim must run maker_fill_simulator.py against research/freebuff_runs/fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c); raw shadow_quotes.db is not required.")
sections.append("- Target reports checked with `git ls-files --error-unmatch`; both absent/untracked before writing; no existing git-tracked report was modified.")
sections.append("- No long copyrighted passages were reproduced; formulas are rewritten in plain notation.")
sections.append(f"- Coverage: {len(subst)} substantive chunks -> {len(ITEMS)} items ({label_counts}); low/noise/unreadable chunks are listed in Section 1 and JSON.")
sections.append("- No item is a certified EDGE; all labels are extraction labels vs MASTER_FINDINGS, not trading verdicts. BMA (S04-04) is a cross-batch duplicate of SCRIBD-B02 S02-04.\n")
sections.append("JSON companion: `research/freebuff_runs/scribd_b04_extraction.json`.\n")

open(OUT_MD, "w", encoding="utf-8").write("\n".join(sections))

J = {
    "task_id": "SCRIBD-B04",
    "title": "Scribd batch 04 extraction: implementable modeling/pricing ideas",
    "date": "2026-12-26",
    "inputs": {
        "batch": "research/discovery/scribd_docs/corpus/freebuff_batches/batch_04.md",
        "chunks": 139,
        "unique_docs": unique_docs,
        "compared_against": [
            "research/freebuff_runs/MASTER_FINDINGS.md",
            "research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md"
        ]
    },
    "method": "Parsed all 139 chunks with local digest scripts; read condensed digest of every chunk and full raw text of formula-dense/relevant chunks; extracted formulas, distributions, pricing rules, features and calibration/validation methods; labeled NEW/PARTIAL/KNOWN vs MASTER_FINDINGS; ranked NEW items; proposed 3 follow-up tests with exact OOS metrics. All deliverables written only inside research/freebuff_runs/.",
    "mapping_keys": ["alt-leg probability", "prop distribution", "SGP/correlation", "ladder construction", "live cash-out", "sizing", "grading"],
    "label_counts": label_counts,
    "coverage": {
        "chunks_total": 139,
        "unique_docs": unique_docs,
        "substantive_chunks_mapped_to_items": len(subst),
        "substantive_chunk_indices": subst,
        "low_relevance_chunks": low,
        "noise_or_out_of_scope_chunks": noise,
        "unreadable_chunks": unreadable,
        "chunk_disposition": {str(i): DISP[i] for i in range(139)}
    },
    "items": ITEMS,
    "new_items_ranked": NEW_RANKED,
    "proposed_tests": TESTS,
    "guardrails": [
        "Research only; no protected DBs (master.db, odds_hist.db, pm.db, snapshots.db, WAL/SHM) opened or modified; no SQLite, live processes, port 8787, production models, bets/APIs, credentials, or git commit/push.",
        "No synthetic-ask ROI claims: use real-vig consensus_main (F1/F2) and real Kalshi asks (F3) only; translated_main_fair rows never used for ROI.",
        "ET slate_date joins for box-score/quote data; full F3 coverage gate (>=15 ET dates, >=23k legs) required; never single-date real_kalshi_combos.jsonl alone.",
        "Any maker-priced ROI/EDGE claim must use maker_fill_simulator.py against research/freebuff_runs/fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).",
        "No-overwrite guard: target reports absent/untracked at git ls-files --error-unmatch before writing; no existing git-tracked report modified.",
        "No long copyrighted passages reproduced; formulas rewritten in plain notation."
    ],
    "notes": [
        "Batch 04 is dominated by soccer/football analytics, finance/microstructure and binary-option material; only a small subset maps directly to US high-probability alt-leg props.",
        "BMA (S04-04) is NEW vs MASTER but duplicates SCRIBD-B02 S02-04 and is not re-proposed.",
        "Unreadable chunks are 34 (garbled symbols), 103 (garbled OCR), 120 and 128 (custom glyph encoding)."
    ],
    "hygiene": "Read-only review of batch_04.md; only helper scripts and the two deliverables written under research/freebuff_runs/; no SQLite opened; no protected/credential files read; no git commit or push."
}
open(OUT_JSON, "w", encoding="utf-8").write(json.dumps(J, indent=1, ensure_ascii=False))

print("unique_docs", unique_docs)
print("items", len(ITEMS), "labels", label_counts)
print("subst", len(subst), "low", len(low), "noise", len(noise), "unreadable", len(unreadable))
print("wrote", OUT_MD, OUT_JSON)
