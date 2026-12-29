# Master Betting App: Research Review (Papers and Methods)

Compiled 2026-10-20 for the MLB / NFL / NBA / NHL master app (`/workspace/master-betting`).
Every link below was opened or returned by a search during this review. Where I could only read an abstract or summary (paywalled), the entry says so. No profitability claims are made for our app. The literature mostly says the markets are hard to beat, and it shows where the remaining edges tend to live.

---

## 0. The short version

1. **Optimize and select models on calibration and proper scores (log loss / Brier / CRPS), not accuracy.** The paper everyone cites for this (Walsh & Joshi) was **corrected in 2025**. After the fix, the calibration-selected system still beat the accuracy-selected one, but the *average* ROI was **−9.8% vs −26.8%**, and eighth-Kelly **lost money in both**. Calibration is necessary. It is not sufficient.
2. **The closing line is the yardstick.** The odds-you-got divided by closing no-vig odds tracks realized yield almost 1:1 (Buchdahl / football-data, 87,960 Pinnacle price pairs). Track CLV on every pick. It is the fastest signal we will get that a model has an edge, long before P/L means anything.
3. **Use market prices as a prior, then model the residual.** Odds beat most statistical models (Forrest et al. 2005; Wunderlich & Memmert 2018). The edge comes from information the line has not absorbed yet (injuries, minutes, lineups, role changes) and from deliberately *decorrelating* from the book (Hubáček et al. 2019; Hubáček & Šír 2023).
4. **Player props are where retail-accessible edge most plausibly exists.** Lower limits, many lines, and books that appear to under-price volatility (large-scale NBA prop analysis). Model them as **distributions**: minutes × per-minute rate, then a count distribution (negative binomial / Poisson-binomial), with **Bayesian / padding shrinkage**.
5. **Remove vig with Shin or power, not multiplicative.** Shin beats basic normalization across many bookmaker/sport pairs (Štrumbelj 2014). The power method is comparable or better (Clarke et al. 2017).
6. **Kalshi:** taker fee = 0.07·P·(1−P) per contract (≈1.75¢ at 50¢), and there is a favorite-longshot bias (contracts under 10¢ lose more than 60%). Sports moneylines are well calibrated mid-life but **badly miscalibrated in the last ~10–30 minutes**, and **cross-game parlays are over-priced, growing with leg count** (Moshrefi 2026).
7. **Parlays and pick'em:** Dabble All-In needs about **57.7% per leg for 2 picks** and **≈55% for 3–6 picks** (when legs are independent). Whelan (2026) shows long parlays are rarely utility-optimal even *with* an edge. Same-game correlation is the one place a parlay can be +EV, and only when you model the joint distribution better than the book does.
8. **Backtest like a quant:** walk-forward only, as-of feature snapshots, one locked test season, report CLV, log loss, and ROI with **bootstrap CIs**, and correct for the number of variants tried (White's Reality Check / Hansen SPA / Deflated Sharpe / PBO). Seemingly significant "edges" show up by chance in efficient markets (Winkelmann et al. 2024).

---

## 1. Player prop modeling (count outcomes)

### 1.1 Sources

| # | Citation | Link | Takeaway |
|---|---|---|---|
| P1 | Medvedovsky, K. (2020). *NBA Stabilization Rates and the Padding Approach* (blog) | https://kmedved.com/2020/08/06/nba-stabilization-rates-and-the-padding-approach/ | Project a rate as (made + X·league_avg)/(att + X), with a constant pad X fit to predict rest-of-season (e.g. 3P% pad ≈ 240 attempts). Minutes are very stable and +/- is very noisy. Fitted on ~750K player-game rows since 2001. A Beta prior gives the same result and adds intervals. **This is the cheapest high-value shrinkage we can add.** |
| P2 | Jensen, McShane & Wyner (2009). *Hierarchical Bayesian Modeling of Hitting Performance in Baseball*, Bayesian Analysis (arXiv:0902.1360) | https://arxiv.org/abs/0902.1360 | Hierarchical model using past performance, age, position, and park. A mixture prior shrinks elite players *less* toward the mean, which improves prediction, especially for young players. The template for "shrink, but not the stars". |
| P3 | Egidi & Gabry (2018). *Bayesian hierarchical models for predicting individual performance in soccer*, JQAS 14(3) | https://doi.org/10.1515/jqas-2017-0066 | Hierarchical player-rating models with missing-data handling and out-of-sample checks (abstract read). Supports partial pooling across players, positions, and teams. |
| P4 | Carleton-style split-half reliability, explained by FanGraphs, *When Samples Become Reliable* | https://blogs.fangraphs.com/when-samples-become-reliable/ | The .70 reliability cutoff is arbitrary, and reliability rises continuously. Baseball K% stabilizes in about 60–70 PA, walks in about 120–170, and BABIP needs 800–2000 BIP. Use these as prior strengths. |
| P5 | Tango, *Marcel* projection system (Baseball-Reference explainer) | https://www.baseball-reference.com/about/marcels.shtml | Weights the last 3 seasons 5/4/3, regresses toward league average with about 1,200 PA of padding, then adds an age adjustment. "The minimum competent projection." It is our MLB baseline to beat. |
| P6 | Healey, G. (2015). *Modeling the Probability of a Strikeout for a Batter/Pitcher Matchup*, IEEE TKDE | https://doi.org/10.1109/tkde.2015.2416735 | Models each PA as Bernoulli. Log5 is biased, and a constrained logistic model with batter–pitcher interactions does better (abstract read). Pitcher Ks = sum of heterogeneous Bernoullis (Poisson-binomial), not plain Poisson. |
| P7 | FanGraphs RotoGraphs, *wPDI & CSW: Strikeout Rate*; Pitcher List, *CSW Rate* | https://fantasy.fangraphs.com/wpdi-csw-strikeout-rate/ · https://pitcherlist.com/csw-rate-an-intro-to-an-important-new-metric/ | CSW% (called strikes + whiffs per pitch) explains about 67–72% of the variance in pitcher K%, more than SwStr% alone. It is usable after roughly 10 starts. A top input for pitcher K props. |
| P8 | Martin, E. P. *Predicting MLB Strikeout Rates from Differences in Velocity and Movement Among Pitch Types*, MIT Sloan SAC | https://www.sloansportsconference.com/research-papers/predicting-major-league-baseball-strikeout-rates-from-differences-in-velocity-and-movement-among-player-pitch-types | 2.5M PITCHf/x pitches. Max velocity and strike rate are the top predictors of K%, then max and range of vertical movement. Median absolute error 2.47 pp. |
| P9 | Thorrez, C. *27/7/7 LeBron* (overdispersion analysis) | https://cthorrez.github.io/lebron_27_7_7/index.html | Example: LeBron points mean 27.15, variance 62.6, so heavily overdispersed. Rebounds and assists are closer to Poisson. Use NB for points and check REB/AST per player. |
| P10 | Binomial Basketball, *Predicting Sensational Stats pt 3* | https://www.binomialbasketball.com/p/predicting-sensational-stats-pt-3 | Hierarchical negative-binomial model for NBA stat lines (PTS/REB/AST). Practitioner template. |
| P11 | opisthokonta.net, *Underdispersed Poisson alternatives…*; Bayesian bivariate CMP (arXiv:2409.17129) | https://opisthokonta.net/?p=1210 · https://arxiv.org/html/2409.17129v1 | Conway–Maxwell–Poisson handles **under**dispersion (variance < mean), which NB cannot. Low-count props (blocks, steals, goals) can be underdispersed. Test the dispersion before choosing a family. |
| P12 | Aalto thesis, *Using machine learning for player performance prediction in ice hockey games* | https://aaltodoc.aalto.fi/items/ee46d2e1-bd54-45dc-b396-55f3689bc539 | XGBoost on rolling features was the best of the tested models for NHL skater SOG and overfit least. Filtering by TOI hurt. Supports a GBDT mean model plus a count distribution. |
| P13 | Duan et al. (2019). *NGBoost: Natural Gradient Boosting for Probabilistic Prediction*, ICML (arXiv:1910.03225) | https://arxiv.org/abs/1910.03225 | Boosts **all** distribution parameters (for example NB mean *and* dispersion) under a proper scoring rule. The paper explicitly names negative-binomial boosting for counts. This is how to get a GBDT that outputs a calibrated over/under probability directly. |
| P14 | Riordan, J. *Analyzing Volatility and the Efficiency of Sportsbooks* (807,720 NBA prop lines, 13 books) | https://medium.com/@jriordan1/analyzing-volatility-and-the-efficiency-of-sportsbooks-725b1e958575 | Practitioner analysis. Finds little relationship between player volatility and the prop vig or line, which suggests books price the *median* and under-price the *tails*. Not peer-reviewed, so treat it as a hypothesis to test with our own snapshots. |
| P15 | databallr WOWY; Thinking Basketball WOWY | https://databallr.com/wowy · https://thinkingbasketball.net/2016/08/24/i-historical-impact-wowy-score-update/ | With-or-without-you splits. When a starter sits, his minutes and usage go to identifiable teammates. Injury-driven redistribution is the most commonly cited source of prop edge. |
| P16 | nflverse `load_ff_opportunity` (expected fantasy opportunity) | https://nflreadr.nflverse.com/reference/load_ff_opportunity.html | Free per-play expected targets, carries, and yards. Better inputs than raw target counts. |
| P17 | PFF, *Refining "Coach, I was open"* (target share) and *Yards per route run* | https://www.pff.com/news/nfl-refining-coach-i-was-open-a-model-comparing-actual-vs-predicted-target-shares · https://www.pff.com/news/fantasy-football-metrics-that-matter-yards-per-route-run | Routes run and target share per route are more stable and predictive than raw targets. Receiving props = routes × targets/route × yards/target. |
| P18 | PFF (2022), *Midseason player prop performance review*; Moneydawg (2026), *NFL props: do books overprice overs?* | https://www.pff.com/news/nfl-betting-2022-midseason-player-prop-performance-review · https://moneydawg.io/research/backtests~nfl_props_bias~FINDINGS.md | Evidence for a structural **"over" bias** in props is weak to mixed. Passing-yard and RB receiving unders did well in 2020–22. A 2026 five-week sample found only rushing unders significant. Small samples, so don't hard-code "bet unders". Use it as a feature or prior. |

### 1.2 Feature lists per prop type (what to build)

**General structure for every prop:** `P(stat > line) = Σ_k P(k)` from a count distribution whose mean = **opportunity × rate**, where opportunity (minutes, TOI, routes, PA, batters faced) has its **own** model. Shrink rates with padding or a hierarchical model, and fit dispersion per stat (and per player when the sample allows). Add the market line as an anchor (see §4).

**NBA points / rebounds / assists / threes / PRA**
- *Opportunity:* projected minutes (last-N minutes, season minutes, starter flag, rest/B2B, blowout risk from spread, foul-trouble rate, injury-report status of self and teammates, minutes restriction flags).
- *Rate:* per-36 or per-possession usage%, FGA/36, 3PA/36, FTA/36, TS%, REB% (OREB%/DREB% separately), AST%, potential assists, touches. Each is shrunk with padding (P1).
- *Context:* team pace and opponent pace (possessions), opponent defensive rating by position, opponent REB% allowed, opponent 3PA allowed, home/away, travel, altitude (DEN), game total and spread from market.
- *Teammate state:* WOWY usage/minutes redistribution when a teammate is OUT or GTD (P15). Count of rotation players out.
- *Distribution:* NB for PTS (overdispersed). Check REB/AST/3PM per player (P9, P11). 3PM = Binomial(3PA, shrunk 3P%) mixed over a 3PA distribution.

**NHL shots on goal / points / goals**
- *Opportunity:* projected TOI split into EV TOI and PP TOI, line/PP unit (PP1 vs PP2), position (D vs F).
- *Rate:* individual shot attempts per 60 (iCF/60) and on-target rate, shrunk. Recent vs season split.
- *Context:* opponent shot attempts allowed per 60, opponent PK frequency (PIM drawn), score-effects proxy (spread/total), back-to-back, goalie quality (for goals/points), home scorer bias in SOG counting (arena effects are a known issue, so include an arena fixed effect).
- *Distribution:* NB or Poisson on SOG (our current Poisson beat the baseline, so now test NB and an arena effect). Goals ~ Poisson(shots × shrunk sh%). Points need teammate correlation.

**NFL receptions / targets / receiving yards / rushing yards / passing yards**
- *Opportunity:* routes run per dropback, snap share, team pass rate over expectation (PROE), projected team plays (pace × game script from spread/total), dropbacks.
- *Rate:* targets per route run (TPRR), aDOT, air-yards share, catch rate over expected, YAC/rec. For RBs, carry share and goal-line share. For QBs, completion % over expected, yards/attempt, sack rate.
- *Context:* opponent coverage/pass defense EPA, opponent man/zone rate, weather (wind, precip), dome, injuries to teammates (WR1 out means targets redistribute), QB change.
- *Distribution:* receptions = Binomial(targets, catch rate) over a targets distribution (NB). Yards are heavy-tailed, so use a lognormal/gamma mixture or simulate from per-target yards (our ridge receiving-yards model lost to the baseline; distribution shape is a likely culprit). Our WR 6+ targets model should be recast as a **targets distribution** so it can price any line (4.5, 5.5, 6.5).

**MLB pitcher strikeouts / batter hits / total bases**
- *Pitcher Ks:* expected batters faced (pitch-count leash, recent pitch counts, team bullpen usage, days rest) × per-PA K probability from a **log5/logistic matchup** (P6) using shrunk pitcher K% (or CSW%, SwStr%, velocity, P7/P8) and the opposing lineup's K% by handedness. Then umpire zone, park, and weather. Distribution = **Poisson-binomial** over the projected lineup.
- *Batter hits / TB:* expected PA by lineup slot (≈4.6 for leadoff down to ≈3.8 for 9th) × per-PA outcome probabilities (1B/2B/3B/HR/BB/K) from shrunk rates (Marcel + Statcast xwOBA, barrel%, hard-hit%), vs pitcher handedness, park factors by outcome, weather (temperature, wind), and the opposing starter vs bullpen split by inning. Simulate the PA sequence and read off P(H ≥ 1), P(TB ≥ 2).

---

## 2. Game outcome models

| # | Citation | Link | Takeaway |
|---|---|---|---|
| G1 | FiveThirtyEight, *How We Calculate NBA Elo Ratings* (archived) | https://web.archive.org/web/20150523164940/https:/fivethirtyeight.com/features/how-we-calculate-nba-elo-ratings/ | K=20, home 100 Elo, MOV multiplier `(MOV+3)^0.8 / (7.5 + 0.006·elo_diff)`. The denominator corrects autocorrelation so favorites don't inflate. Season carryover is regressed toward the mean. A cheap baseline for all leagues. |
| G2 | Glickman, M. (1999). *Parameter Estimation in Large Dynamic Paired Comparison Experiments* (Glicko), JRSS-C 48(3) | https://www.glicko.net/research/glicko.pdf | Dynamic Bradley–Terry with a rating deviation (RD) that grows with inactivity and shrinks with games. Gives **uncertainty**, which feeds Kelly shrinkage (§3). |
| G3 | Glickman & Stern (1998). *A State-Space Model for NFL Scores*, JASA 93(441) | https://glicko.net/research/nfl.pdf | AR(1) time-varying team strength plus home field, fitted by MCMC on 1988–93. It was *slightly* better than the Vegas spread on the final 110 games of 1993. The canonical NFL margin model. |
| G4 | Dixon & Coles (1997). *Modelling Association Football Scores and Inefficiencies in the Football Betting Market*, JRSS-C 46(2) | https://academic.oup.com/jrsssc/article-abstract/46/2/265/6990546 | Poisson attack/defense ratings, low-score correction ρ, and time decay. A positive betting return in 1995–96. The template for NHL goal models (regulation goals) with an OT/SO layer. |
| G5 | Marek, Šedivá & Ťoupal (2014). *Modeling and prediction of ice hockey match results*, JQAS | https://www.degruyterbrill.com/document/doi/10.1515/jqas-2013-0129/html | Compares Poisson-family models (including bivariate and Skellam-type) for hockey scores (abstract read). Bivariate correlation helps exact scores and totals but cancels out in the goal difference. |
| G6 | Washburn et al., *Estimating NHL Scoring Rates* (NPS) | https://calhoun.nps.edu/server/api/core/bitstreams/c6c66e79-b7b1-49ae-b59b-bd3f689464db/content | Team scoring-rate estimation for NHL Poisson models, including late-game empty-net effects (abstract and summary read). |
| G7 | Lopez, Matthews & Baumer (2018). *How often does the best team win?*, Annals of Applied Statistics (arXiv:1701.05976) | https://arxiv.org/abs/1701.05976 | Uses betting-market-implied strengths. The better team wins a neutral game about **67% (NBA), 64% (NFL), 57% (NHL), 56% (MLB)**. NHL and MLB game lines are near coin flips, so game-line edges there are thin and props/derivatives matter more. |
| G8 | Hubáček, Šourek & Železný (2019). *Learning to predict soccer results from relational data with gradient boosted trees*, Machine Learning 108 | https://link.springer.com/article/10.1007/s10994-018-5704-6 | Won the 2017 Soccer Prediction Challenge with **XGBoost on rating features** (pi-ratings, PageRank). The winning pattern is ratings as features, then GBDT. |
| G9 | Hubáček, Šourek & Železný (2022). *Forty years of score-based soccer match outcome prediction: an experimental review*, IMA J. Mgmt Math 33(1) | https://academic.oup.com/imaman/article/33/1/1/6342916 | Top rating/score models perform about the same. Score-only models have hit a ceiling, so gains must come from new information (lineups, xG, injuries). |
| G10 | Bunker & Thabtah (2019). *A machine learning framework for sport result prediction*, Applied Computing & Informatics | https://doi.org/10.1016/j.aci.2017.09.005 | Framework paper. **Don't use shuffled k-fold CV on time-ordered sports data**, use chronological splits. |
| G11 | Bunker & Susnjak (2019). *The Application of ML Techniques for Predicting Results in Team Sport: A Review* (arXiv:1912.11762) | https://arxiv.org/abs/1912.11762 | Review of 31 studies. Feature engineering matters more than the algorithm, ANNs are not consistently better, and many studies leak via shuffled CV. Benchmark against odds. |
| G12 | Ouyang et al. (2024). *Integration of XGBoost and SHAP for NBA game outcome prediction*, PLOS ONE | https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0307478 | XGBoost best and LightGBM close on 2021–23 NBA data, but it used **10-fold CV rather than walk-forward**, so treat the headline accuracy as optimistic. A good example of what *not* to copy methodologically. |
| G13 | Galekwa et al. (2024). *A Systematic Review of ML in Sports Betting* (arXiv:2410.21484) | https://arxiv.org/abs/2410.21484 | Broad review of 219 papers. Most report accuracy, few report calibration or ROI against real closing prices. Useful mainly as a bibliography. |
| G14 | nflverse/nflfastR EP & WP models (Baldwin), `data-raw/MODELS.R` | https://github.com/nflverse/nflfastR/blob/master/data-raw/MODELS.R | Open-source XGBoost expected points and win probability models. Team EPA/play (offense and defense, pass and rush split) is the standard NFL team-strength feature. |

**Recommended game-model stack (all leagues):** (1) a rating layer (Elo with MOV correction, or Glicko with RD) → (2) GBDT (LightGBM/XGBoost) on ratings + rest/travel + injuries/lineups + market features, predicting **margin** (spread) and **total** as distributions, plus win prob → (3) a calibration layer (isotonic or Platt on a held-out season) → (4) a blend with the no-vig market (§4). NHL: Poisson/Skellam on regulation goals with team attack/defense, goalie, and PP/PK terms, plus an OT coin-flip-ish layer. MLB: starting-pitcher-driven run model (Poisson/NB runs, or a PA simulation), with F5 lines driven almost entirely by the starters.

---

## 3. Calibration vs accuracy; Kelly sizing

| # | Citation | Link | Takeaway |
|---|---|---|---|
| C1 | Walsh & Joshi (2024). *Machine learning for sports betting: Should model selection be based on accuracy or calibration?*, Machine Learning with Applications 16 (arXiv:2303.06021) | https://arxiv.org/abs/2303.06021 | NBA, models trained on several seasons and tested on 2018/19 with published odds. Original claim: calibration-selected ROI **+34.7% vs −35.2%** for accuracy-selected. |
| C1b | **Walsh & Joshi (2025). Corrigendum**, MLWA 19, 100627 | https://researchportal.bath.ac.uk/en/publications/corrigendum-to-machine-learning-for-sports-betting-should-model-s/ | **Feature-engineering bugs fixed.** Corrected: average ROI **−9.77% (calibration) vs −26.78% (accuracy)**. Best case +23.1% vs +10.9%, both fixed-stake. Eighth-Kelly ended **−42.7% and −64.5%**. Their highlight changed to "**Kelly betting can fail even with a well-calibrated model**." Lesson: calibration beats accuracy, but one test season is noise, and Kelly on a mis-estimated edge is dangerous. |
| C2 | Gneiting & Raftery (2007). *Strictly Proper Scoring Rules, Prediction, and Estimation*, JASA 102(477) | https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf | Log score and Brier are strictly proper for binary outcomes, and CRPS for continuous ones. Train and select on these. |
| C3 | Wheatcroft / Constantinou & Fenton (RPS debate), JQAS | https://doi.org/10.1515/jqas-2019-0089 | The case against RPS: the ignorance (log) score identifies better forecasts more reliably than RPS or Brier. Use **log loss** as the primary metric. |
| C4 | Wunderlich & Memmert (2020). *Are betting returns a useful measure of accuracy in (sports) forecasting?*, IJF 36(2) | https://ideas.repec.org/a/eee/intfor/v36y2020i2p713-722.html | Positive betting returns can arise systematically or by chance *without* better accuracy. Treat ROI as a profitability measure, not a model-quality metric. Evaluate both. |
| C5 | Baker & McHale (2013). *Optimal Betting Under Parameter Uncertainty: Improving the Kelly Criterion*, Decision Analysis 10(3) | https://pubsonline.informs.org/doi/10.1287/deca.2013.0271 · [PDF](https://www.researchgate.net/profile/Rose-Baker-6/publication/262425087_Optimal_Betting_Under_Parameter_Uncertainty_Improving_the_Kelly_Criterion/links/54abd3ea0cf2ce2df669133d/Optimal-Betting-Under-Parameter-Uncertainty-Improving-the-Kelly-Criterion.pdf) | When p is estimated with standard error σ, shrink Kelly by `k* = e² / (e² + (b+1)²σ²)` where `e=(b+1)p̂−1`. Example: p̂=0.6, b=1.1, σ=0.1 gives k*≈0.73. **Implement this instead of a fixed fraction.** |
| C6 | MacLean, Thorp & Ziemba (2010). *Good and bad properties of the Kelly criterion* | https://www.stat.berkeley.edu/%7Ealdous/157/Papers/Good_Bad_Kelly.pdf | Full Kelly maximizes long-run growth but brings huge drawdowns and is very sensitive to errors in the mean. Fractional Kelly trades growth for safety. |
| C7 | Whitrow (2007). *Algorithms for optimal allocation of bets on many simultaneous events*, JRSS-C 56(5) | https://academic.oup.com/jrsssc/article/56/5/607/7113514 | For many same-day bets, solve joint log-utility. With many bets, stakes scale with edge (p − 1/odds). Use for slates with 10+ plays. |
| C8 | Snowberg & Wolfers (2010). *Explaining the Favorite–Long Shot Bias*, JPE 118(4) (NBER w15923) | https://www.nber.org/papers/w15923 | FLB is best explained by misperception of small probabilities. Longshots are systematically over-bet, so be extra skeptical of model "edges" on longshots. |

**App rule set:** select and early-stop on out-of-sample log loss. Show reliability diagrams and ECE per market. Recalibrate (isotonic/Platt) on a rolling held-out window. Stake = min(Baker–McHale-shrunk Kelly, ¼ Kelly, per-bet cap, daily cap). For a simultaneous slate, use Whitrow-style joint optimization or simply scale down by the number of correlated bets.

---

## 4. Market efficiency, CLV, no-vig, using market odds as features

| # | Citation | Link | Takeaway |
|---|---|---|---|
| M1 | Shin, H. S. (1991). *Optimal Betting Odds against Insider Traders*, Economic Journal 101 | https://ideas.repec.org/a/ecj/econjl/v101y1991i408p1179-85.html | Bookmakers facing insiders price via a square-root rule, so odds understate favorites and overstate longshots. This is the basis of Shin de-vigging. |
| M2 | Štrumbelj, E. (2014). *On determining probability forecasts from betting odds*, IJF 30(4) | https://www.sciencedirect.com/science/article/abs/pii/S0169207014000533 | Shin probabilities beat basic normalization and regression models for *all* bookmaker/sport pairs tested. The advantage shrinks in bigger, sharper markets. Exchanges are not always the best source. |
| M3 | Clarke, Kovalchik & Ingram (2017). *Adjusting Bookmaker's Odds to Allow for Overround*, Am. J. Sports Science | https://doi.org/10.11648/j.ajss.20170506.12 | **Power method** p_i^k with k chosen so the sum is 1. Adjusts longshots more. Generally beats multiplicative and is comparable to or better than Shin. Simple and stays in [0,1]. |
| M4 | Meier, J. B. `implied` R package vignette | https://www.stat.math.ethz.ch/CRAN/web/packages/implied/vignettes/introduction.html | Reference implementations of basic, Shin, balanced-book, power, additive, odds-ratio, and other methods. Port the formulas. (Python: https://github.com/mberk/shin) |
| M5 | Hegarty & Whelan (2025). *Estimating expected loss rates in betting markets: theory and evidence*, Applied Economics | https://www.tandfonline.com/doi/full/10.1080/00036846.2025.2507979 | Overround understates the bettor's average expected loss when FLB exists (soccer 8.7% actual vs 7.1% implied, tennis 7.5% vs 5.4%). Longshot sides carry most of the vig. |
| M6 | Buchdahl, J. (2016). *The Efficiency of the Pinnacle.com Closing Line* (football-data.co.uk) | https://www.football-data.co.uk/blog/pinnacle_efficiency.php | 87,960 pre-close/close Pinnacle pairs. The ratio of odds taken to closing odds predicts realized yield with slope ≈1.00. **CLV is a valid, low-variance proxy for EV.** |
| M7 | Pinnacle, *Using the closing line to test your skill in betting*; Unabated, *Getting precise about CLV* | https://www.pinnacle.com/betting-resources/en/betting-strategy/using-the-closing-line-to-test-your-skill-in-betting/7e6jwjm5ykejuwkq · https://unabated.com/post/getting-precise-about-closing-line-value | Measure CLV against **no-vig** close from a sharp source, in probability space, and aggregate over many bets. |
| M8 | Levitt, S. (2004). *Why are gambling markets organised so differently from financial markets?*, Economic Journal 114 | https://pricetheory.uchicago.edu/levitt/Papers/LevittWhyAreGamblingMarkets2004.pdf | NFL books don't balance action. They shade lines to exploit bettor preference for favorites and road teams, which earns 20–30% more than balanced books. Public-side shading is real. |
| M9 | Moskowitz, T. (2021). *Asset Pricing and Sports Betting*, Journal of Finance 76(6) | https://onlinelibrary.wiley.com/doi/10.1111/jofi.13082 | Over 100K contracts, 4 sports. Momentum and (weaker) value effects in line moves, consistent with delayed overreaction, but **too small to beat transaction costs**. Don't build a strategy on line-move momentum alone. |
| M10 | Forrest, Goddard & Simmons (2005). *Odds-setters as forecasters*, IJF 21(3) | https://doi.org/10.1016/j.ijforecast.2005.03.003 | Bookmaker odds beat a strong statistical model, and got better over time. Market odds are the benchmark to beat. |
| M11 | Wunderlich & Memmert (2018). *The Betting Odds Rating System*, PLOS ONE | https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0198668 | An Elo updated from **pre-match odds** beats Elo from goals, which beats Elo from results, but the odds themselves are still best. Market-implied ratings make an excellent feature. |
| M12 | Hubáček, Šourek & Železný (2019). *Exploiting sports-betting market using machine learning*, IJF 35(2) | http://ida.felk.cvut.cz/zelezny/pubs/ijf.2019.pdf | NBA 2007–14. Add a loss term that **decorrelates** model predictions from bookmaker probabilities, then portfolio-optimize the stakes. Positive profit, and decorrelation plus confidence filtering helped. Bunker & Susnjak note they recommend *not* feeding odds as an input when the goal is beating the book. |
| M13 | Hubáček & Šír (2023). *Beating the market with a bad predictive model*, IJF 39(2) (arXiv:2010.12508) | https://arxiv.org/abs/2010.12508 | Proves you can profit with a model *less* accurate than the market if it is decorrelated and you are selective (taker chooses bets). Justifies "residual vs market" modeling. |
| M14 | Kaunitz, Zhong & Kreiner (2017). *Beating the bookies with their own numbers* (arXiv:1710.02824) | https://arxiv.org/abs/1710.02824 | Bet when one book's odds exceed the consensus-implied fair price. Profitable in simulation and in 5 months of real money, then **accounts were limited**. Line-shopping against consensus works, and soft books will limit you. |
| M15 | Winkelmann, Ötting, Deutscher & Makarewicz (2024). *Are Betting Markets Inefficient? Evidence From Simulations and Real Data*, J. Sports Economics 25(1) | https://journals.sagepub.com/doi/full/10.1177/15270025231204997 | Simulations show "significant" inefficiencies arise by chance in efficient markets, especially with season-by-season testing. Real inefficiencies are short-lived and not systematic. |
| M16 | Woodland & Woodland (1994, 2011): reverse FLB in MLB and NHL moneylines | https://doi.org/10.1111/j.1540-6261.1994.tb04429.x · https://journals.sagepub.com/doi/10.1177/1527002510368792 | MLB showed a **reverse** FLB (favorites over-bet, dogs under-bet). In the NHL it was profitable on dogs for only ~3 seasons, then it vanished. Direction of FLB is market-specific, so estimate it from our own data. |
| M17 | Paul & Weinbach (2002), *NBA totals 1995–2002*; *NBA Gambling Inefficiencies: A Second Look* (Sport Journal); Girdner et al. (2013), *Early-season NBA O/U bias*, JPM | https://econpapers.repec.org/paper/aplwpaper/02-10.htm · https://thesportjournal.org/article/nba-gambling-inefficiencies-a-second-look/ · https://ubplj.org/index.php/jpm/article/view/601 | NBA sides and totals are largely efficient. Overs get over-bet at high totals but not profitably after vig. Week-1 unders hit 58.2% in 2009–12, a likely-stale anomaly worth monitoring only. |

**How to use market odds as features (consensus from M10–M14):** don't feed raw odds into a model whose goal is to beat those same odds and then judge it on accuracy, because it will just learn the line. Instead, (a) use the **no-vig consensus of sharp books** as the prior, (b) model the *residual* (our info minus market info) with features the market may under-weight (injury timing, minutes, lineups), or train with a decorrelation penalty (M12), and (c) bet only when model − market > threshold, sized by uncertainty. For props, the sharpest available consensus line is a strong anchor: final p = blend(market_novig, model) with a weight learned on held-out CLV and log loss.

---

## 5. Parlays, same-game parlays, DFS pick'em break-evens

| # | Citation | Link | Takeaway |
|---|---|---|---|
| D1 | Whelan, K. (2026). *The Parlay Puzzle: Expected Utility and Multi-Leg Betting*, UCD WP2026_10 | https://www.ucd.ie/economics/t4media/WP2026_10.pdf | Under CRRA utility, even with a real edge, legs with win prob < 1/3 should be bet separately, and for 1/3–1/2 at most 2 legs. Typical 5-leg parlays violate expected-utility maximization. |
| D2 | Moshrefi, N. (2026). *Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets* (arXiv:2607.14430) | https://arxiv.org/abs/2607.14430 | 23M Kalshi moneyline trades (NBA/NHL/MLB). Cross-game parlays are priced at the leg product at 2–4 legs but **over-priced by about 3% per extra leg in the median** beyond 5 (1.22× at 10 legs). A parlay priced at 0.30 wins about 24%. |
| D3 | Shackleford, M. *Same-Game Parlays: The Mathematics of Correlation* (Wizard of Odds) | https://wizardofodds.com/article/same-game-parlays-the-mathematics-of-correlation/ | SGP fair price needs the joint probability. Positive correlation raises the joint hit rate, books shorten payouts, and their hold is usually well above single-leg vig. |
| D4 | iGaming Times, *Correlation, Same-Game Parlays and Simulation* | https://igaming-times.com/learning/betting-models-and-pricing/correlation-and-bet-builders | Industry practice: event-level simulation or empirical joint frequencies, with a Gaussian copula as a fallback (it misses tail dependence). |
| D5 | Unabated (2026). *Knowing the limits of your advantage* (SGPs) | https://unabated.com/post/knowing-the-limits-of-same-game-parlays | SGPs are hard to price and carry high hold. They can be beatable by bettors who model correlation and react to news (the Draymond Green example). |
| D6 | SkegBets, *Pick'em payout math: Power vs Flex*; OddSightSeer, *PrizePicks vs Underdog break-even per leg (2026)* | https://www.skegbets.com/learn/pick-em-payout-math · https://oddsightseer.com/blog/prizepicks-vs-underdog-break-even-per-leg/ | PrizePicks 2-pick Power at 3× needs 57.74%/leg. 5-Flex (10/2/0.4) needs about 54.3%. Underdog 2-pick at 3.5× needs 53.5%, and 5-Flex (10/2.5) 54.7%. |
| D7 | Ballislife, *Dabble payouts* (updated 2026-09-28; **verify in-app, payouts change by state**) | https://ballislife.com/betting/reviews/dabble/payouts/ | US Dabble All-In: 2→3×, 3→6×, 4→10×, 5→20×, 6→35×, 7→60×, 8→100× … 12→1000×. Hedge: 3 (2.5/1.25), 4 (5/1.5), 5 (10/1.5/0.4), 6 (25/1.5/0.4) … Pushes drop the leg. AU payouts differ (2→3.2×, 3→6.5×) per the Dabble AU help center: https://helpdesk.dabble.com.au/en/articles/10253411-pick-em |

**Dabble break-even per leg (my calculation from D7's table, independent legs with equal p):**

| Entry | Payout | Break-even p/leg |
|---|---|---|
| All-In 2 | 3× | **57.7%** |
| All-In 3 | 6× | **55.0%** |
| All-In 4 | 10× | 56.2% |
| All-In 5 | 20× | **54.9%** |
| All-In 6 | 35× | 55.3% |
| All-In 7 | 60× | 55.7% |
| All-In 8 | 100× | 56.2% |
| Hedge 3 | 2.5 / 1.25 | 57.4% |
| Hedge 4 | 5 / 1.5 | 56.9% |
| Hedge 5 | 10 / 1.5 / 0.4 | 55.8% |
| Hedge 6 | 25 / 1.5 / 0.4 | **54.9%** |

The cheapest Dabble structures are All-In 3, All-In 5, and Hedge 6 (≈55%/leg). The 2-pick needs 57.7%, a bar few prop models clear reliably. A sportsbook prop at −110 needs 52.4%. Pick'em only makes sense when our per-leg probability is well above ~55%, **or** when legs are positively correlated (same game, for example a QB over and his WR1 over), which pick'em pays as if independent. That correlation is the structural edge in DFS pick'em, and many sites restrict those combos.

---

## 6. Prediction markets (Kalshi)

| # | Citation | Link | Takeaway |
|---|---|---|---|
| K1 | Bürgi, Deng & Whelan (2025). *Makers and Takers: The Economics of the Kalshi Prediction Market*, UCD WP2025_19 / CEPR DP20631 / SSRN 5502658 | https://www.karlwhelan.com/Papers/Kalshi.pdf · https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5502658 | Over 300K contract prices since 2021. Prices are informative and get more accurate toward close, but show a **favorite-longshot bias**: <10¢ contracts lose >60%, and >50¢ (especially >70¢) earn small positive post-fee returns. Average pre-fee return −20% and post-fee −22%, with **takers** bearing the losses. The taker fee in their sample = **$0.07·P·(1−P)** per contract, rounded up (≈1.77% of price at 50¢). Maker fees began after April 2025. |
| K2 | Kalshi Fee Schedule (PDF) / Help Center *Fees* | https://kalshi.com/docs/kalshi-fee-schedule.pdf · https://help.kalshi.com/en/articles/13823805-fees | Taker fee = round_up(M·0.07·C·P·(1−P)). Some sports series also carry maker fees (≈0.0175 coefficient per secondary sources) and series multipliers M, so check per series. (The PDF is behind a bot-check for automated fetches. The formula is confirmed by K1 and the help center.) |
| K3 | Moshrefi (2026) (see D2) | https://arxiv.org/abs/2607.14430 | Sports moneylines are well calibrated 30–240 min before close and miscalibrated in the final 10 min (step-like, Platt slope 1.6 NBA to 4.6 NHL) and somewhat in the long-before-game bucket. Treat Kalshi prices as probabilities **only mid-life**, and never use near-expiry prices as "fair". |

**Fee-adjusted break-even on Kalshi (taker):** need p > P + 0.07·P·(1−P): 10¢→10.6%, 30¢→31.5%, **50¢→51.75%**, 70¢→71.5%, 90¢→90.6%. Posting resting (maker) orders avoids or reduces fees and captures the spread. Makers earn the FLB premium (K1).

---

## 7. Backtesting methodology

| # | Citation | Link | Takeaway |
|---|---|---|---|
| B1 | White, H. (2000). *A Reality Check for Data Snooping*, Econometrica 68(5) | https://users.ssc.wisc.edu/~behansen/718/White2000.pdf | When you try many model or strategy variants, test whether the *best* beats the benchmark using a bootstrap over the whole search. |
| B2 | Hansen, P. R. (2005). *A Test for Superior Predictive Ability*, JBES 23(4) | https://doi.org/10.1198/073500105000000063 | Studentized and more powerful than White's test, and less hurt by many bad variants. Use SPA when comparing our model zoo against the market. |
| B3 | Bailey, Borwein, López de Prado & Zhu (2017). *The Probability of Backtest Overfitting*, J. Computational Finance | https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf | CSCV: split into S blocks, evaluate all half/half combos, and PBO = share where the in-sample best is below the out-of-sample median. Report PBO for strategy selection. |
| B4 | Bailey & López de Prado (2014). *The Deflated Sharpe Ratio* | https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf | Adjusts the significance of a backtest's Sharpe/ROI for the number of trials, skew/kurtosis, and sample length. Log every variant we try. |
| B5 | Winkelmann et al. (2024) (M15); Wunderlich & Memmert (2020) (C4) | see above | In efficient markets, random strategies look significant per-season. Profit is not a model-accuracy metric. |
| B6 | Bunker & Thabtah (2019); Bunker & Susnjak (2019) (G10, G11) | see above | Chronological splits only. Shuffled CV leaks the future. |
| B7 | Clegg & Cartlidge (2025). *Not feeling the buzz: Correction study of mispricing and inefficiency in online sportsbooks*, IJF 41(2) (arXiv:2306.01740) | https://arxiv.org/abs/2306.01740 | Replication of Ramirez et al. (2023, tennis): the reported profits came mostly from **one bad Bet365 odds entry**. Once it was corrected, most profit vanished, and extending the test to 2023 showed none. **Data-error audits and out-of-period replication are mandatory.** |

**Backtest protocol for the app:**
1. **As-of feature store.** Every feature is computed only from data timestamped before the forecast lock time (our forecasts lock 150 min pre-game, so injuries announced later must be excluded). Store the snapshot hash (we already keep receipts).
2. **Walk-forward:** train on seasons ≤ t−1 (+ current season to date), predict the next day or week, roll forward. Tune hyperparameters with an inner walk-forward. **Lock a final holdout season** and touch it once.
3. **Metrics per market:** log loss, Brier, ECE + reliability plot, CRPS for counts, **CLV vs no-vig close** (mean and % positive), ROI at *actual available* prices after vig/fees, max drawdown, bet count.
4. **Uncertainty:** block bootstrap by date (games on the same day are correlated) for 95% CIs on ROI, CLV, and log-loss differences vs market. Report the number needed for significance.
5. **Multiple testing:** keep a trial log of every variant. Apply White RC / Hansen SPA to the best-vs-market comparison, and report the Deflated Sharpe and PBO.
6. **Benchmarks:** no-vig market (Shin/power) as the primary bar, then Marcel/padding baselines, then the current model.
7. **Leakage traps to test for:** closing lines used as features for opening-line bets, season-level aggregates that include the target game, player-ID joins that pull future team or role, DNP handling (void vs zero), and stat corrections after the fact.

---

## 8. What to implement in our app (ranked by expected impact)

### All leagues (shared infrastructure first)
1. **Shin + power no-vig** for every two- and three-way market and every prop. Replace multiplicative. Show the consensus no-vig of the sharpest available books as "fair". (M2, M3, M4)
2. **CLV tracking as the primary health metric.** Model probability vs no-vig close, bet price vs close, by market and league. Already partially present, so extend it to model forecasts (not just placed bets). (M6, M7)
3. **Calibration layer + reliability dashboard** in Model Lab. Isotonic/Platt fitted on rolling held-out data, model selection on log loss. (C1/C1b, C2, C3)
4. **Market-anchored blending.** final_p = σ(w·logit(model) + (1−w)·logit(market_novig) + b), with w learned walk-forward. Add a decorrelation option (M12, M13). Bet only when the edge > threshold that covers fees, after shrinkage.
5. **Baker–McHale shrunk Kelly with a ¼-Kelly cap** and per-bet and daily caps, using model uncertainty (bootstrap or posterior σ). Show the suggested stake, not just edge. (C5, C6, C7)
6. **Walk-forward backtest harness** with an as-of feature store, block-bootstrap CIs, a trial log, SPA/Deflated-Sharpe reporting, and a locked holdout. (B1–B6)
7. **Kalshi fee- and time-aware pricing.** Fee-adjusted break-even, ignore prices within 30 min of close as "fair", flag <15¢ longshots as FLB-prone, and show the maker vs taker price. (K1–K3)
8. **Parlay/Dabble EV engine.** Per-leg break-even table, joint probability via Monte Carlo from the prop distributions with an empirical correlation matrix (same game), and a warning when legs < 55% or when the structure is dominated (Whelan rule). (D1–D7)

### NBA (in season; biggest daily slate)
1. **Minutes model** (separate from rate): rest, B2B, starter flag, spread-implied blowout risk, injury status of self and teammates, WOWY redistribution. Highest expected impact, since minutes errors dominate prop errors. (P1, P15)
2. **Padding/hierarchical shrinkage on per-minute rates** (PTS, REB, AST, 3PA, 3P%), with Medvedovsky pad values as priors. (P1)
3. **NB with per-stat dispersion (NGBoost-NB or GBDT mean + fitted NB size).** Check REB/AST/3PM for under- or overdispersion. (P9, P11, P13)
4. **Opponent and pace context:** possessions (team + opp pace, spread/total), opponent positional defense, REB% allowed.
5. **Injury-news timing:** re-forecast when the injury report changes, and log the market reaction (CLV on news is the core edge).
6. **Game model:** Elo-MOV + GBDT on ratings, rest, travel, and injuries → margin/total distributions, blended with the market. Expect small edges. (G1, G7, M17)

### NHL (in season)
1. **TOI split (EV/PP) model + PP1/PP2 unit flags** feeding SOG. Biggest lever for SOG props. (P12)
2. **Switch the SOG distribution test to NB, and add an arena (scorer) effect and opponent shots-allowed/60.** Shrink iCF/60 and on-target %.
3. **Goalie-confirmed game model:** Poisson/Skellam regulation goals with team attack/defense + starting goalie GSAx + PP/PK, plus an OT layer. Re-forecast on goalie confirmation. (G4, G5, G6)
4. **Points/assists props** via simulation of team goals × player share of on-ice points.
5. NHL moneylines are near coin flips (57% better-team rate), so focus edge-hunting on props and totals. (G7, M16)

### NFL (in season)
1. **Recast the WR 6+ targets model as a full targets distribution:** routes × TPRR × team dropbacks (pace × PROE × game script from spread/total). It then prices any receptions or targets line, and receptions = Binomial(targets, catch rate). (P16, P17)
2. **Receiving and rushing yards as heavy-tailed distributions** (simulate per-target and per-carry yards), replacing the ridge point models that lost to the baseline.
3. **QB passing yards:** dropbacks × YPA (shrunk, opponent-adjusted EPA) × weather (wind) with a gamma/lognormal distribution. Watch for passing-yard-under tendencies, but don't hard-code them. (P18)
4. **Teammate-injury redistribution** (WR1/TE out leads to target-share reallocation).
5. **Game model:** EPA/play-based ratings (nflfastR) + Glicko-style uncertainty + market blend. NFL sides are among the sharpest markets. (G3, G14, M8)

### MLB (off-season now; build for 2027)
1. **Pitcher K props:** Poisson-binomial over the projected lineup, with per-PA K prob from a logistic/log5 matchup (pitcher K%/CSW%/velocity vs batter K% by handedness), expected batters faced from leash and pitch counts, plus umpire and park. (P6, P7, P8)
2. **Marcel/padding baselines** for all batter rates, then a Statcast-quality layer (xwOBA, barrel%, hard-hit%). (P4, P5)
3. **Hits/TB props via a PA simulator** (expected PA by lineup slot, park factors by outcome, weather, starter vs bullpen split).
4. **F5 lines** from the starting-pitcher run model. Full-game lines add the bullpen and lineup. Watch for reverse FLB on moneylines. (M16)
5. **Lineup-confirmation re-forecast** (lineups post about 2–4 h pre-game, which is a key information edge for props).

---

## 9. Caveats
- Several highly cited "profitable" papers (Walsh & Joshi, Ramirez et al.) were later corrected. One-season profits are weak evidence (M15, B7).
- Player-prop efficiency evidence is mostly practitioner or vendor analysis, not peer-reviewed. Our own saved odds snapshots (Kalshi/ESPN every 20 min, Odds API) will be the real test set.
- Soft sportsbooks limit winning accounts (M14). Pick'em sites and Kalshi have different payout and fee rules, which change. Re-verify Dabble payouts in-app.
- No source here shows a durable edge on NFL/NBA sides or totals for public models. Expected edges are largest in props, news-reaction timing, and correlation pricing.
