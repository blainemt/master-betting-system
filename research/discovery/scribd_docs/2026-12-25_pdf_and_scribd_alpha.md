# Attached PDF + Scribd sweep: modeling and pricing ideas (Dec 25, 2026)

Prepared ~11:59 PM PT, Dec 25, 2026. Sources: Blaine's attached PDF (parsed with poppler) and a Firecrawl sweep of scribd.com across four buckets (betting/props, ML, advanced stats, implementation blueprints) plus the adjacent domains Blaine added (actuarial copulas, binary options / early exercise, Markov possession sims, multivariate Kelly, coaching playbooks, return-to-play workload).
Hygiene: raw PDF text stayed in /tmp only; nothing copyrighted is reproduced here beyond short formula descriptions. No protected DBs touched.

## 1. The attached PDF

| Field | Value |
|---|---|
| Title | Statistical Modelling for Sports Scientists: Practical Introduction Using R (Part 1) |
| Author | Mladen Jovanović (Faculty of Sport and Physical Education, Belgrade) |
| Version | Pre-print, Version 6, uploaded Oct 17, 2019; SportRxiv doi:10.31236/osf.io/dnq3m |
| Pages | 104 (letter) |
| Subject | Sport-science statistics, not betting. Three tasks: description, prediction, causal inference; frequentist NHST, minimum-effect tests, magnitude-based inference, Bayesian grid approximation, bootstrap; measurement error. |

Structure: 1 Introduction; 2 Three classes of tasks (2.1 Description, 2.2 Prediction: overfitting, cross-validation, bias-variance, interpretability, magnitude-based prediction estimators; 2.3 Causal inference: counterfactuals, RCTs, responders vs non-responders, counterfactual predictions, ergodicity); 3 Statistical inference; 4 Measurement error (4.1 individual changes using SESOI and TE); 5 Conclusion. The conclusion says Part 2 covers applied sport-science problems and "bootstrap magnitude based predictions"; Part 2 is not in this file.

Honest scope note: the PDF has no betting, pricing, parlay, or sportsbook content, and no hierarchical/copula/simulation pricing. Its R usage is base R plus caret, boot, ggplot2, pwr. It is a methods-thinking document.

### Ideas extracted, with a verdict on whether each is worth implementing

| # | Idea from PDF | Formula / rule (described) | Verdict for our system |
|---|---|---|---|
| 1 | Smallest effect size of interest (SESOI) and equivalence | Equivalence = share of residuals inside the +/-SESOI band; SESOI-to-RMSE ratio | **Worth a cheap test.** For alt legs the natural SESOI is the distance from our projected stat to the rung, in units of the player's own SD. Rank anchor legs by P(outcome clears rung by a margin) rather than by point-estimate edge. Mostly a re-expression of tail probability, so expect a modest gain at best. |
| 2 | Typical error (TE) and error propagation | TE = SD of test-retest differences / sqrt(2); change-score noise = sqrt(2) x TE | **Useful framing, partly new.** Treat box-score inputs (minutes, usage) as noisy measurements. A player's game-to-game SD split into "true role change" vs "noise" tells us how much to shrink recent-form moves. Empirical-Bayes shrinkage already does most of this; the new piece is estimating each player's own noise floor from consecutive-game differences. |
| 3 | Individual change probability vs SESOI given TE | Probability that the true change is lower / trivial / higher, using a normal centered on the observed change with SD = sqrt(2) x TE | **Testable as an injury/role-change filter.** Example: a minutes jump after a teammate injury is only "real" if it clears the player's noise band. Could cut false role-spike legs. |
| 4 | Cross-validated magnitude-based prediction metrics | cvRMSE, SESOI-to-cvRMSE, cvEquivalence; training metrics are optimistic | Already do walk-forward OOS. No change. |
| 5 | Overfitting, bias-variance, regularization (ridge/lasso/elastic net) | Prediction error = bias^2 + variance + irreducible error | Textbook; already covered. |
| 6 | Model-based responder residuals | Standardized residual = (predicted - observed) / cvRMSE; flag if residual exceeds SESOI | **Good for post-mortems.** Nightly grading can rank misses by standardized residual so "model was wrong" is separated from "variance". Cheap to add to the grading loop. |
| 7 | Counterfactual predictions | Flip a treatment/feature and re-predict for the same individual (PDP/ICE style) | Already requested for cashed-out slips. Supports "what if starter sat" checks; nothing new mathematically. |
| 8 | Ergodicity | Group-level effects do not automatically apply to individuals | **Conceptual support** for player-specific and coach-specific parameters (e.g., per-coach blowout pull thresholds) instead of league averages. |
| 9 | Bayesian grid approximation, priors, MAP/HDI | Discrete posterior over a grid | Teaching device. Not worth R or a rewrite. |
| 10 | Bootstrap | Resample to get uncertainty | Already used in our CI work. |

### R vs Python
Nothing in this PDF needs R. caret/elastic-net, boot, and grid Bayes all have Python equivalents (scikit-learn, NumPy resampling). Keep Python + DuckDB. R stays optional only for SportsDataverse parquet pulls (readable directly from DuckDB) and brms-style hierarchical prototypes.

## 2. Scribd sweep (Firecrawl)

20 searches restricted to scribd.com, 16 document pages scraped. Scribd served substantial text for most academic papers and technical docs; book uploads were partial previews. "Download to read ad-free" prompts appear but did not block the text that was returned.

### Top documents

| Document | URL | What it is | Readable? | Signal |
|---|---|---|---|---|
| The Logic of Sports Betting (Ed Miller & Matthew Davidow) | https://www.scribd.com/document/558620857/The-Logic-of-Sports-Betting | Book on market making, hold, parlays, derivatives, props | Partial preview: TOC plus early chapters through Multiway Markets. Parlay, derivatives, and props chapters not in the returned text | Medium. Core point: look for "virgin" derivative/prop markets that sharp money has not picked over; parlays compound hold. |
| Algorithmic Trading: Finance vs Sports (Goodacre & Schlagman, UCL, 2024) | https://www.scribd.com/document/830789239/ssrn-4910378 | Exchange microstructure: in-play delays, suspensions, drifts, jumps, volatility, greening/hedging | Largely readable | Medium for live cash-out: price jumps at scoring events and volatility rising late; supports stoppage-timed cash-out and logging feed age. |
| Exploiting sports-betting market using machine learning (Hubacek, Sourek, Zelezny, IJF 2019) | https://www.scribd.com/document/549474587/Ijf-Manuscript | NBA 2007-2014 forecasting; loss adds a penalty for correlation with bookmaker odds; portfolio-style staking | Readable | **High.** Decorrelation: a model that just reproduces the market has no edge. Train on the residual vs market and reward disagreement that is right. |
| Bayesian hierarchical models for predicting individual performance in soccer (Egidi & Gabry, JQAS 2018) | https://www.scribd.com/document/679590561/Bayesian-hierarchical-models-for-predicting-individual-performance-in-soccer | Player / position / team hierarchical autoregressive models in Stan, posterior predictive checks | Readable | Medium. Partial pooling across player, position, team for sparse players. |
| Athlete rating with dynamic linear models and monotone transforms (arXiv 2205.10746) | https://www.scribd.com/document/882364534/2205-10746v3 | Time-varying strength via Kalman-style DLM with monotone spline for non-normal scores | Readable | Medium-low. Dynamic team/player strength; skewed scores handled by transform. |
| Simulating a basketball match with a homogeneous Markov model (IJF 2012) | https://www.scribd.com/document/267315072/Simulating-a-basketball-match-with-a-homogeneous-Markov-model-and-forecasting-the-outcome | ~30-state possession Markov chain from NBA play-by-play; forecasts comparable to logit, ratings, bookmaker odds | Readable | Medium. Possession simulation gives joint score/margin distributions and live win paths; forecasts only matched the market. |
| Modeling basketball points per possession (Parker, 2010) | https://www.scribd.com/document/538467238/Modeling-Basketball-s-Points-per-Possession-With-Application-to-Predicting-the-Outcome-of-College-Basketball-Games | PPP is bimodal at 0 and 2; Poisson/NB fit poorly; multinomial logistic needed | Readable | Medium-low. Don't model possession scoring with Poisson; use categorical outcomes. |
| Multivariate Kelly criterion, model-free (Duineveld) | https://www.scribd.com/document/369089573/kelly-multi-asset | Kelly for many simultaneous bets using mean and covariance of excess returns; fractional Kelly | Readable | Medium for sizing many correlated tickets; less relevant while stakes are fixed at $5. |
| Dixon & Coles (1997) | https://www.scribd.com/doc/69862061/DixonColes-Betting | Poisson goals model with low-score dependence and time decay | Mostly preview/description | Low new signal; standard. |
| Sentinel Football technical guide | https://www.scribd.com/document/1073772708/Sentinel-Football-Technical-Guide | Python blueprint: Elo + Dixon-Coles-style Poisson + XGBoost ensemble, isotonic calibration, Shin margin removal, confidence multipliers | Readable | Medium. Confidence haircut when component models disagree, data is stale, or lineups are unconfirmed. |
| Sports Betting Analysis Framework v3 | https://www.scribd.com/document/1073774471/Sports-Betting-Analysis-Framework-v3 | Checklist prompt: motivation/standings, rest, travel, lineup uncertainty, "skip is a valid decision" | Readable | Low-medium. Matches Blaine's standings/motivation idea; no formulas. |
| NBA prop summary 2026-10-23/24 | https://www.scribd.com/document/1092683672/nba-prop-summary-2026-10-23-24 | Third-party prop sheet with minutes estimates, 80% modeled ranges, break-even odds | Readable | Low. Shows competitors publish modeled ranges; nothing to copy. |
| Distributional regression review (Klein) | https://www.scribd.com/document/854386787/Distributional-Regression-Klein | GAMLSS, quantile and transformation models for full conditional distributions | Readable | Medium. Supports modeling the whole prop distribution (skew, tails) rather than the mean. We already have NB2 distributional and quantile models (FBQ-054, FBQ-023). |
| Bivariate copulas in actuarial science (exercises) | https://www.scribd.com/document/796755667/Copulas-Exercises | Gumbel-Hougaard upper-tail dependence | Readable | Low new signal. Asymmetric tail copulas already queued (FBQ-664). |
| Binary options lesson | https://www.scribd.com/document/896071445/Financial-Engineering-Lesson-3-Binary-options | Cash-or-nothing payoffs | Readable | Low. A Kalshi contract is a cash-or-nothing binary; early exercise doesn't apply to holding a binary, cash-out is a sale at the bid. Our cash-out DP already frames this. |
| Bayesian Inference in Sports Betting (ssrn-4929557) | https://www.scribd.com/document/882362993/ssrn-4929557 | Short overview | Readable but generic | Low. |

Other hits, not scraped, lower priority: Multivariate/optimal Kelly for win-draw-loss (https://www.scribd.com/document/175184181/Optimal-Betting-Strategy-Win-Draw-Loss), Bayesian statistics meets sports review (https://www.scribd.com/document/498470412/15590410-Journal-of-Quantitative-Analysis-in-Sports-Bayesian-statistics-meets-sports-a-comprehensive-review), gradient boosting and calibration (https://www.scribd.com/document/925282736/Gradient-Boosting), ACWR critique "time to dismiss ACWR" (https://www.scribd.com/document/877151614/What-Role-Do-Chronic-Workloads-Play-in-the-Acute-to-Chronic-Workload-Ratio-Time-to-Dismiss-ACWR-and-Its-Underlying-Theory-Sports-Medicine-51-3-58).

### Adjacent buckets, filtered
- Actuarial copulas: upper/lower tail dependence is real theory, but we already tested copulas (FBQ-069, FBQ-119, date-latent copula deployable fix) and have FBQ-664 queued. No new task.
- Binary options / early exercise: cash-out of a binary is optimal-stopping on the sale price vs hold value. Already built as cash-out DP (MASTER_FINDINGS live cash-out section). No new task.
- Markov possession simulation: useful for live paths and joint margins, but forecasts only matched bookmaker odds. Candidate later for live cash-out state values, not a pregame edge.
- Multivariate Kelly: relevant only when stakes scale beyond fixed $5.
- Coaching playbooks: descriptive scheme documents, no quantitative content surfaced.
- Return-to-play workload: the ACWR literature on Scribd is largely critical of ACWR. Do not build an ACWR feature; use minutes restrictions / ramp-up game counts instead if anything.

## 3. What is actually worth implementing (needle-movers vs basics)

Worth testing:
1. **Market-decorrelation objective** (Hubacek et al.): add a penalty for correlation with the Kalshi/market-implied probability, or train directly on outcome minus market probability, and check whether disagreement legs beat market-agreeing legs OOS on alt rungs.
2. **Ensemble disagreement haircut** (Sentinel): when our component models (market-anchored, stat model, simulation) disagree on a leg, lower its confidence or drop it from anchor ladders. Also haircut stale injury/lineup inputs.
3. **Player-specific noise floor from consecutive-game differences** (PDF typical error): TE_player = SD(diff of consecutive games)/sqrt(2). Treat recent form or post-injury minutes jumps smaller than the noise band as noise; shrink them harder.
4. **Standardized-residual post-mortem** (PDF): grade each leg by (actual - projected)/cvRMSE so misses split into model error vs variance.
5. **SESOI-style margin ranking** (PDF): prefer alt anchors whose projection clears the rung by a margin large relative to the player's SD.

Already done or textbook, skip: cross-validation, regularization, bootstrap, plain Bayesian updating, Gaussian copulas, NB2 distributional counts, quantile models, cash-out DP, Dixon-Coles.

## 4. Queued follow-up
See research/freebuff_runs/queue/ for the task JSON and prompt written with this report.
