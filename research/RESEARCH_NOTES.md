# Master Betting App: Research Notes
Compiled Oct 20, 2026 (PT) by Grok Bot. Scope: MLB / NFL / NBA / NHL player props (Dabble pick'em, NHL SOG, NBA PTS/REB/AST/3PM, NFL targets/receptions/yards, MLB K/H/TB), game lines, parlays, priced against Kalshi and sportsbooks.

Note: author names are given only where they were confirmed from the source page or index. Two entries (EJSS 2020 back-to-backs, AOAS 2019 strike zone) list title/venue only because authors could not be confirmed.

**How sources were checked.** Every source below came up in a live web search, and its link was tested with curl on Oct 20, 2026. "OK" means HTTP 200. "Publisher blocks bots (403)" means the search engine indexed the page with the stated title and authors, but the publisher refuses scripted requests. The link works in a normal browser. Sources are marked **[Peer-reviewed]**, **[Preprint/working paper]**, or **[Practitioner]**. Practitioner blogs (Calibrated Sports, Upside, PFF, Binomial Basketball, etc.) have not been independently vetted. Treat their numbers as leads to re-test on our own data.

No citation here is invented. If a topic had no good academic source, the note says so.

---

## 1. Calibration over accuracy

**Walsh, C. & Joshi, A. "Machine learning for sports betting: should model selection be based on accuracy or calibration?"** Machine Learning with Applications 16 (2024) 100539; arXiv 2023. [Peer-reviewed]
- https://arxiv.org/abs/2303.06021 (OK)
- Corrigendum (2025): https://researchportal.bath.ac.uk/en/publications/corrigendum-to-machine-learning-for-sports-betting-should-model-s/ (OK)
- Takeaways:
  1. Pick models and hyperparameters by calibration (classwise ECE, Brier, log-loss), not by accuracy. On NBA games, calibration-selected models beat accuracy-selected ones.
  2. **Use the corrected numbers.** A feature-engineering bug inflated the original results. The corrected average ROI is −9.77% for calibration-selected models vs −26.78% for accuracy-selected ones. The best case is +23.13% vs +10.9%. Calibration still wins, but the average system *lost money*. Do not expect a profit just because a model is well calibrated.
  3. The corrigendum also changes "Kelly only works with a calibrated model" to "Kelly can fail even with a calibrated model." Pair calibration with shrunken stakes (see §8).

**Wunderlich, F. & Memmert, D. (2020). "Are betting returns a useful measure of accuracy in (sports) forecasting?"** International Journal of Forecasting 36(2):713–722. [Peer-reviewed]
- https://ideas.repec.org/a/eee/intfor/v36y2020i2p713-722.html (OK)
- Takeaways:
  1. Backtest ROI is a noisy and biased measure of forecast quality. Selective betting and plain luck can produce positive returns from a worse model. Rank models with proper scoring rules (log-loss, Brier, RPS, CRPS), and report ROI separately.
  2. Report bootstrap confidence intervals on ROI. Hundreds of bets are not enough to prove an edge.

## 2. The closing line, market efficiency, and props vs sides

**Pinnacle Betting Resources. "Using the closing line to test your skill in betting."** [Practitioner, from the sharp book itself]
- https://www.pinnacle.com/betting-resources/en/betting-strategy/using-the-closing-line-to-test-your-skill-in-betting/7e6jwjm5ykejuwkq (OK)
- Takeaway: Beating the de-vigged closing price is the standard way to test skill without waiting thousands of bets. Log closing prices for every pick.

**Buchdahl, J. "The Efficiency of the Pinnacle.com Closing Line"** (football-data.co.uk blog) [Practitioner]
- https://football-data.co.uk/blog/pinnacle_efficiency.php (OK)
- Takeaway: The ratio of the odds you got to the closing odds closely predicts your realised yield, minus the margin. Use (your price / no-vig close − 1) as the per-bet "expected yield" metric in the ledger.

**Unabated. "Getting Precise About Closing Line Value."** [Practitioner]
- https://unabated.com/post/getting-precise-about-closing-line-value (OK)
- Takeaways:
  1. CLV is reliable in efficient, liquid markets (NFL sides and totals). It is much less reliable in thin markets such as props, where the close is set with little sharp money.
  2. For props, judge mainly by calibration against outcomes and by CLV against the *sharpest available* reference, not the book's own close.

**Levitt, S. (2004). "Why are gambling markets organised so differently from financial markets?"** Economic Journal 114(495). [Peer-reviewed]
- https://pricetheory.uchicago.edu/levitt/Papers/LevittWhyAreGamblingMarkets2004.pdf (OK)
- Takeaway: Bookmakers deliberately shade lines toward popular-side biases (favourites, public teams) instead of balancing action. Expect systematic shading on the popular side, which for props is usually the over.

**Calibrated Sports. "Market calibration" study.** [Practitioner, unvetted]
- https://www.calibratedsports.com/studies/market-calibration (OK)
- Takeaway: Across about 44k NFL props, de-vigged closes implied the over hit about 48.8% of the time, but overs actually hit about 46.4%. That fits a public over-bias. **Test this on our own logged data.** If it holds, add a prior that leans toward unders and require more edge before taking an over.

**PFF. "NFL Betting 2022: Midseason player prop performance review."** [Practitioner]
- https://www.pff.com/news/nfl-betting-2022-midseason-player-prop-performance-review (OK)
- Takeaway: Receiving-yards unders, especially for running backs, did best in their tracking. Overs were hard to win. Books struggle to project usage and game script.

**Upside. "The Sharpest Sportsbook and Exchange, Graded on 27,579 Games."** [Practitioner, unvetted]
- https://upside.tools/research/sharpest-sportsbook-exchange (OK)
- Takeaway: Which book is sharpest can be measured. Build our own version: for each book or Kalshi, check how often its price moved toward the close and how log-loss compares at close. Then weight each book's no-vig price in the "market consensus" by that sharpness.

**Kaunitz, L., Zhong, S. & Kreiner, J. (2017). "Beating the bookies with their own numbers – and how the online sports betting market is rigged."** arXiv:1710.02824. [Preprint]
- https://arxiv.org/abs/1710.02824 (OK); code: https://github.com/Lisandro79/BeatTheBookie
- Takeaways:
  1. A pure market-consensus strategy made money in simulation and with real money (soccer). It takes the average implied probability across many books, minus a margin, and bets any book that is off by more than a threshold. This is the cheapest edge we can build, and it needs no model.
  2. Books limited the winning accounts quickly. Plan for limits, and keep a dollar-volume log per book.

**Bürgi, C., Deng, W. & Whelan, K. (2025). "Makers and Takers: The Economics of the Kalshi Prediction Market."** UCD WP2025_19 / CEPR DP20631 / SSRN 5502658. [Working paper]
- https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5502658 (publisher blocks bots, 403; indexed in search with this title and authors)
- Takeaways:
  1. Across 300k+ contracts, Kalshi shows a favourite-longshot bias. Cheap contracts underperform and expensive ones earn small positive returns. Don't treat a 10¢ Kalshi contract's price as its fair probability.
  2. Makers (resting limit orders) outperform takers. If Blaine trades on Kalshi, posting limit orders at the model's fair price beats crossing the spread.

**Kalshi fee schedule.** [Official]
- https://help.kalshi.com/en/articles/13823805-fees (OK). The PDF https://kalshi.com/docs/kalshi-fee-schedule.pdf was rate-limited (429) by curl. The search result showed the formula.
- Takeaway: Taker fee = ceil(0.07 × C × P × (1−P)), about 1.75¢ per contract at 50¢. Subtract it before computing edge on any Kalshi price. Fees are largest near 50¢.

## 3. Count and distribution models for player props

**Binomial Basketball. "Predicting Sensational Stats, pt 3."** [Practitioner]
- https://www.binomialbasketball.com/p/predicting-sensational-stats-pt-3 (OK)
- Takeaway: A hierarchical negative-binomial model for points, rebounds, and assists, with a minutes term and player effects pooled toward a population prior. It handles overdispersion and small samples better than Poisson or a normal fit.

**Efron & Morris style empirical Bayes; `ebbr` (D. Robinson).** [Practitioner/software implementing classic shrinkage]
- https://github.com/dgrtwo/ebbr (OK)
- Takeaway: Shrink every per-opportunity rate toward a prior using beta-binomial empirical Bayes. That covers hit rate per AB, K per batter faced, SOG per minute, and targets per route. The prior should depend on covariates (position, role). Without shrinkage, small samples produce false edges.

**Buttrey, Washburn & Price (2011). "Estimating NHL Scoring Rates."** JQAS 7(3). [Peer-reviewed]
- https://faculty.nps.edu/awashburn/docs/EstimatingNHLScoringRates.pdf (OK)
- Takeaway: Model events as a Poisson process with *separate rates by manpower state* (5v5, PP, PK) multiplied by time in each state. Apply the same idea to player SOG: SOG ≈ Σ_state (projected TOI_state × shot rate_state). This is the "minutes × rate" decomposition.

No peer-reviewed paper specifically on zero-inflated models for player props turned up. Use a zero-inflated or hurdle model only if our own residuals show excess zeros. Likely spots are MLB hits/TB for bench or low-AB batters and NBA 3PM for low-volume shooters. Pick by out-of-sample log-loss.

**Duan et al. (2019/2020). "NGBoost: Natural Gradient Boosting for Probabilistic Prediction."** ICML 2020; arXiv:1910.03225. [Peer-reviewed]
- https://arxiv.org/abs/1910.03225 (OK); code https://github.com/stanfordmlgroup/ngboost (OK)
- Takeaway: Boosting can output a full *distribution* (Poisson, NegBin via custom dist, Normal, LogNormal), not just a mean. Then P(over line) comes straight from the predicted distribution for any line Dabble or a book posts. An alternative is LightGBM/XGBoost with a Poisson or Tweedie objective plus a fitted dispersion parameter.

**Aalto thesis: "Using machine learning for player performance prediction in ice hockey games."** [Thesis]
- https://aaltodoc.aalto.fi/items/ee46d2e1-bd54-45dc-b396-55f3689bc539 (OK)
- Takeaway: XGBoost was the strongest general learner for NHL player stat prediction. Too many features hurt, so keep the feature set lean.

## 4. Gradient boosting vs GLMs, and validation

**Bunker, R. & Susnjak, T. (2022). "The Application of Machine Learning Techniques for Predicting Match Results in Team Sport: A Review."** JAIR 73:1285–1322. [Peer-reviewed]
- https://www.jair.org/index.php/jair/article/view/13509 (OK); arXiv https://arxiv.org/abs/1912.11762 (OK)
- Takeaways:
  1. Feature engineering matters more than which algorithm you pick. Always compare several model families on the same time-ordered split.
  2. Many published results leak future data. Use strict chronological (walk-forward) splits.

**Hubáček, O., Šourek, G. & Železný, F. (2019). "Learning to predict soccer results from relational data with gradient boosted trees."** Machine Learning 108. [Peer-reviewed]
- https://link.springer.com/article/10.1007/s10994-018-5704-6 (OK)
- Takeaway: The winning 2017 Soccer Prediction Challenge entry was rating features (pi-ratings) fed into gradient-boosted trees. Use the rating system as an *input* to boosting.

**Hubáček, Šourek & Železný (2022). "Forty years of score-based soccer match outcome prediction: an experimental review."** IMA J. Management Mathematics 33(1). [Peer-reviewed]
- https://academic.oup.com/imaman/article/33/1/1/6342916 (publisher blocks bots, 403; indexed)
- Takeaway: On a large dataset, simple Elo and Poisson models were nearly as good as elaborate ones. Use them as strong baselines, and promote a complex model only when it wins out of sample.

**Galekwa, Tshimula, Tajeuna & Kyamakya (2024). "A Systematic Review of Machine Learning in Sports Betting: Techniques, Challenges, and Future Directions."** arXiv:2410.21484. [Preprint]
- https://arxiv.org/abs/2410.21484 (OK)
- Takeaway: A broad survey useful for coverage. It flags data leakage, a lack of evaluation against odds, and non-stationarity as common failings. Use it as a checklist.

**Practical protocol, synthesised from the above.** This is our own design, not a single source.
- Walk-forward: train on seasons < S plus season S up to day d−1, predict day d, and roll forward. All features must be as of before the game.
- Primary metric: log-loss and Brier on P(over), computed at the *actual posted line*. Secondary: CLV, then ROI with a bootstrap CI.
- Calibrate after training: isotonic or Platt scaling fitted on a later time slice, never on the training data.
- Models to compare: GLM (Poisson/NegBin with offset log(minutes)), LightGBM (Poisson objective), NGBoost, and the market-only baseline. If the market-only baseline wins, our model has no edge yet.

## 5. Rating systems for game lines

**Stern, H. (1991). "On the probability of winning a football game."** The American Statistician 45(3). [Peer-reviewed]
- https://doi.org/10.1080/00031305.1991.10475798 (publisher blocks bots, 403; indexed)
- Takeaway: The NFL margin relative to the spread is roughly Normal(0, ~13.9). So P(win) = Φ(spread/σ). Use this to convert any spread to a moneyline probability, and refit σ for each league and era. NBA has a smaller σ; check against our data.

**Glickman, M. (1999). "Parameter estimation in large dynamic paired comparison experiments" (Glicko).** JRSS-C 48(3). [Peer-reviewed]
- https://www.glicko.net/research/glicko.pdf (OK)
- Takeaway: Ratings should carry an uncertainty (RD) that grows during inactivity, such as the offseason or a long injury. Use that uncertainty to shrink early-season and returning-player edges.

**Dixon, M. & Coles, S. (1997). "Modelling association football scores and inefficiencies in the football betting market."** JRSS-C 46(2):265–280. [Peer-reviewed]
- https://eprints.lancs.ac.uk/id/eprint/19492/ (OK; record page)
- Takeaways:
  1. Team attack and defence Poisson model with a home effect, fitted with time-decay weights so recent games count more. It showed positive betting returns vs bookmaker odds.
  2. The low-score dependence correction (ρ) is relevant to hockey, which also has low scores.

**Marek, Šedivá & Ťoupal (2014). "Modeling and prediction of ice hockey match results."** JQAS. [Peer-reviewed]
- https://doi.org/10.1515/jqas-2013-0129 (resolves; 202 from publisher CDN)
- Takeaway: Bivariate Poisson (and modified versions) carries over from soccer to hockey. Use it for NHL moneyline, puck line, and totals. Simulate from it for regulation vs OT outcomes and totals ladders.

**FiveThirtyEight. "How Our NBA Predictions Work."** [Practitioner/methodology]
- https://fivethirtyeight.com/features/how-our-nba-predictions-work/ (OK)
- Takeaway: Blend a player-based talent rating (adjusted for the current depth chart and injuries) with team Elo. Team ratings should change the moment availability changes, not only after results.

## 6. Market prices as features, and blending with the no-vig market

**Štrumbelj, E. (2014). "On determining probability forecasts from betting odds."** IJF 30(4). [Peer-reviewed]
- https://www.sciencedirect.com/science/article/abs/pii/S0169207014000533 (publisher blocks bots, 403; indexed). Python implementation of Shin: https://github.com/mberk/shin (OK)
- Takeaway: Shin's method recovers better probabilities from odds than simple proportional normalisation does. Use Shin (or power/odds-ratio) for de-vigging, not multiplicative.

**Buchdahl, J. "The Wisdom of the Crowd" (updated).** [Practitioner]
- https://football-data.co.uk/The_Wisdom_of_the_Crowd_updated.pdf (OK)
- Takeaway: Compares margin-removal methods. Odds-ratio and log/power did best at removing the favourite-longshot bias. Implement several and pick by log-loss on our logged closes.

**Satopää, V. et al. (2014). "Combining multiple probability predictions using a simple logit model."** IJF 30(2):344–356. [Peer-reviewed]
- https://ideas.repec.org/a/eee/intfor/v30y2014i2p344-356.html (OK); related: https://arxiv.org/abs/1406.2148 (OK)
- Takeaways:
  1. Combine forecasts in log-odds space: logit(p_final) = w·logit(p_model) + (1−w)·logit(p_market) (+ bias). Fit w on walk-forward data. For sides, w will likely be small (0.1–0.3); for props, it may be larger.
  2. Extremize (multiply the summed log-odds by a factor above 1) only when the sources carry *different* information.

**Hubáček, Šourek & Železný (2019). "Exploiting sports-betting market using machine learning."** IJF 35(2):783–796. [Peer-reviewed]
- https://ideas.repec.org/a/eee/intfor/v35y2019i2p783-796.html (OK)
- Takeaways:
  1. A model that copies the bookmaker can't profit after vig. They explicitly *decorrelate* model outputs from the odds, by not feeding odds in or by penalising correlation, and this improved NBA profits.
  2. Bet only when model confidence passes a threshold. Size bets with portfolio optimisation across simultaneous bets, not one at a time.
  3. Design tension with the log-odds blend: keep a *market-free* model for finding edges, and use the blended probability for sizing.

## 7. Correlation in same-game parlays

**Davis, Dawson & Krieger (2018). "Correlated Parlay Betting: An Analysis of Betting Market Profitability Scenarios in College Football."** Journal of Prediction Markets 12(2). [Peer-reviewed]
- https://www.ubplj.org/index.php/jpm/article/view/1562 (OK)
- Takeaway: Spread and total outcomes are positively correlated, for example a favourite covering with the over. So pricing a parlay as the plain product of leg probabilities is wrong. Books restrict obviously correlated combinations.

**Unabated. "Knowing The Limits Of Your Advantage: Both Bettors And Bookmakers" (SGPs).** [Practitioner]
- https://unabated.com/post/knowing-the-limits-of-same-game-parlays (OK)
- Takeaway: SGP correlation is hard for books to price, so they load in margin. Edges come from finding specific leg combinations where the book's correlation adjustment is wrong. Compare the same SGP across books.

**D'Urso, De Giovanni & Vitale (2022). "A Bayesian network to analyse basketball players' performances: a multivariate copula-based approach."** Annals of Operations Research. [Peer-reviewed]
- https://link.springer.com/article/10.1007/s10479-022-04871-5 (OK)
- Takeaway: Gaussian copulas can join non-Gaussian player stat marginals. A practical recipe for SGPs and Dabble entries: keep each leg's fitted NegBin/Poisson marginal, estimate the correlation of the PIT-transformed residuals from history (same player across stats; teammates; player vs game total), and Monte-Carlo the joint hit probability.

Practical note, our own: Dabble and pick'em payouts are fixed multipliers. Compare the joint probability from simulation against 1/multiplier to get EV per entry. Positive correlation between legs, such as a QB's passing yards with his WR's receiving yards, raises the joint probability above the product of the legs.

## 8. Bet sizing: Kelly under estimation error

**Baker, R. & McHale, I. (2013). "Optimal betting under parameter uncertainty: improving the Kelly criterion."** Decision Analysis 10(3):189–199. [Peer-reviewed]
- https://ideas.repec.org/a/inm/ordeca/v10y2013i3p189-199.html (OK)
- Takeaways:
  1. Shrink the Kelly stake by k* = e² / (e² + (b+1)²σ²), where e = (b+1)p̂ − 1 is the edge and σ² is the variance of p̂. Bigger uncertainty means a smaller bet.
  2. A rough rule: half-Kelly is right when the standard error of p̂ is about the size of your edge. For props, that is the usual case.

**MacLean, Thorp & Ziemba (2010). "Good and bad properties of the Kelly criterion" / "Long-term capital growth: the good and bad properties of the Kelly and fractional Kelly…"** [Peer-reviewed]
- https://www.stat.berkeley.edu/%7Ealdous/157/Papers/Good_Bad_Kelly.pdf (OK)
- Takeaway: Full Kelly brings big drawdowns, and betting above Kelly lowers growth while adding risk. Fractional Kelly trades a little growth for much more safety. Default to 0.25× Kelly, capped per bet and per day (the app's $50 daily cap fits).

## 9. League-specific features

### NBA
- **(2020). "Basketball performance is affected by the schedule congestion: NBA back-to-backs under the microscope."** European Journal of Sport Science 21(1). [Peer-reviewed] https://pubmed.ncbi.nlm.nih.gov/32172667/ (OK). Takeaway: Back-to-backs reduce performance, especially shooting efficiency. Include rest days, a B2B flag, and second-of-B2B-on-the-road.
- "Eastward Jet Lag is Associated with Impaired Performance and Game Outcome in the NBA" (PMC). https://pmc.ncbi.nlm.nih.gov/articles/PMC9245584/ (OK). Takeaway: Add time zones crossed eastward as a feature.
- **FiveThirtyEight NBA methodology** (above). Takeaway: Availability and depth-chart changes drive projections. When a high-usage teammate is out, redistribute his usage and minutes.
- Core features (synthesis): projected minutes (the biggest single driver), usage rate, team and opponent pace, opponent defensive rating vs position, rest/B2B/travel, injury status of teammates, and blowout risk from the spread (starters sit in blowouts).

### NHL
- **Buttrey et al. (2011)** (above). Takeaway: Split the rate by manpower state. SOG = EV TOI × EV shots/60 + PP TOI × PP shots/60.
- **Aalto thesis** (above). Takeaway: XGBoost with a lean feature set.
- Core features: projected EV/PP TOI, PP unit (PP1 vs PP2), shot-attempt (Corsi) rate per 60 shrunk toward a position prior, opponent shots-against per 60, the opposing goalie (for goals and points props), and score effects from the spread (trailing teams shoot more).

### NFL
- **PFF. "Refining 'Coach, I was open': a model comparing actual vs predicted target shares."** https://www.pff.com/news/nfl-refining-coach-i-was-open-a-model-comparing-actual-vs-predicted-target-shares (OK). Takeaway: A *predicted* target share from routes, alignment, and openness forecasts next week better than actual target share.
- **PFF. "Metrics that Matter: Yards per route run."** https://www.pff.com/news/fantasy-football-metrics-that-matter-yards-per-route-run (OK). Takeaway: Route-based rates (targets per route run, YPRR) multiplied by projected routes run (snap share × route participation × team pass attempts) beat raw volume averages.
- **nflverse / ffopportunity** (data). https://nflreadr.nflverse.com/reference/load_ff_opportunity.html (OK). Takeaway: There is free play-level expected-targets and expected-yards data, plus participation data (personnel and routes). Air yards come from load_pbp from 2024 on.
- Core features: team pass-rate over expected, projected plays (spread and total imply game script), snap share, route participation, target share, air-yards share/aDOT, opponent coverage, QB status, and weather (wind) for passing.

### MLB
- **Sloan SAC: "Predicting Major League Baseball Strikeout Rates from Differences in Velocity and Movement Among Player Pitch Types."** https://www.sloansportsconference.com/research-papers/predicting-major-league-baseball-strikeout-rates-from-differences-in-velocity-and-movement-among-player-pitch-types (OK). Takeaway: Pitch-level traits and pitch mix (velocity and movement differences between pitches) predict K%. Statcast stuff metrics stabilise faster than K% itself.
- **Baseball Prospectus. "Adjusted Called Strikes: Not All Strikes Are Created Equal."** https://www.baseballprospectus.com/news/article/71731/best-of-bp-2021-adjusted-called-strikes-not-all-strikes-are-created-equal/ (OK). Takeaway: Raw called-strike rate barely tracks K%. CSW% (called strikes plus whiffs) is much stronger, so use CSW% and whiff% as K-model inputs.
- **(2019) "Outline analyses of the called strike zone in MLB."** Annals of Applied Statistics. https://doi.org/10.1214/19-aoas1285 (OK). Takeaway: Umpire zones vary and shift over time, and that moves Ks and runs. Add the plate umpire's zone-size effect as a K and total feature once the umpire is known.
- Core K model (synthesis): K = expected batters faced (pitch-count and leash model) × P(K per PA). P(K per PA) combines pitcher K%/CSW% (shrunk) with each opposing lineup batter's K% by handedness (log5/odds-ratio), plus park and umpire. Hits and TB: P(hit per PA) × expected PAs by lineup slot, using pitcher contact quality, park factor, and platoon split.

---

## Top 10 techniques to implement, in priority order
1. **Proper-scoring walk-forward harness with a market-only baseline.** Log-loss and Brier at the posted line, with calibration plots, then CLV and bootstrap ROI. Wunderlich & Memmert 2020; Walsh & Joshi 2024 (+corrigendum); Bunker & Susnjak 2022.
2. **Better de-vig plus a sharpness-weighted consensus price.** Use Shin or power/odds-ratio instead of multiplicative, and subtract Kalshi fees. Štrumbelj 2014; Buchdahl Wisdom of the Crowd; Kalshi fees help page; Kaunitz et al. 2017.
3. **Minutes × rate count models.** NegBin/Poisson with a log-exposure offset (minutes, TOI by state, routes, batters faced), with rates shrunk by empirical Bayes. Buttrey et al. 2011; ebbr; Binomial Basketball.
4. **A distributional GBM.** LightGBM Poisson/Tweedie or NGBoost, giving P(over any line). Compare against the GLM by walk-forward log-loss. NGBoost (Duan et al.); Hubáček et al. 2019 (ML).
5. **Calibrate after training** (isotonic/Platt on a later slice), and select models by ECE and log-loss, not accuracy. Walsh & Joshi.
6. **Log-odds pooling of the model with the no-vig market**, fitting the weight per market type, and keep a market-free model for edge detection. Satopää et al. 2014; Hubáček et al. 2019 (IJF).
7. **Shrunken fractional Kelly.** Baker–McHale k*, about 0.25× Kelly default, with per-bet and daily caps. Baker & McHale 2013; MacLean, Thorp & Ziemba.
8. **Copula Monte-Carlo pricing for parlays and Dabble entries**, using empirical residual correlations. Davis et al. 2018; D'Urso et al. 2022; Unabated SGP article.
9. **Game-line engine.** Elo/Glicko ratings plus a Stern normal-margin model for NFL/NBA, and a bivariate Poisson with time decay for NHL (and MLB runs), fed as features to the GBM. Stern 1991; Glickman 1999; Dixon & Coles 1997; Marek et al. 2014; FiveThirtyEight.
10. **League feature packs plus an over-bias prior.** NBA rest/B2B/eastward travel and injury usage redistribution; NHL PP unit and TOI; NFL routes × TPRR; MLB CSW%/stuff, batters faced, and umpire. Then test whether overs are systematically overpriced in our own logs. NBA back-to-backs study (EJSS 2020); PMC jet-lag study; PFF; Sloan SAC K-rate paper; BP; AOAS strike-zone paper; Calibrated Sports; Levitt 2004.

Note on Kalshi (Bürgi, Deng & Whelan 2025): longshot contracts are overpriced and makers beat takers. Use limit orders and don't trust cheap Kalshi prices as fair probabilities.
