# Modeling methods for high-confidence, well-calibrated picks

Compiled 2026-10-21 (PT). Scope: **which modeling methods have documented out-of-sample (OOS) evidence of matching or beating
closing lines**, what data each needs, and how it would plug into this repo. Count-family math, calibration formulas,
copula/Fréchet math, parlay pricing and Kelly live in [STRATEGY_AND_MATH.md](STRATEGY_AND_MATH.md) and
[PARLAY_MATH_DEEP.md](PARLAY_MATH_DEEP.md); sport factors in `FACTORS_*.md`. This file does not repeat them.

Every source below was opened or returned by a search during this review (2026-10-21) unless marked *(from
research/PAPERS_REVIEW.md)*. "Evidence grade": **A** peer-reviewed OOS test against market prices; **B** peer-reviewed OOS
forecast-accuracy test without (or with weak) price test; **C** practitioner/technical report with a described OOS protocol;
**D** claim without an auditable protocol. Nothing here is a profit guarantee.

## 0. Bottom line (strongest counterargument first)

**The counterargument:** no public, peer-reviewed study shows a statistical player-prop model beating *closing* prop prices
after vig at scale. The strongest academic positives (Benter; Lessmann et al.; Hubáček et al.) are horse racing or
team markets, mostly from older or softer markets, and the authors who report profits also report getting limited
(Kaunitz et al.). Our own 870+ pre-registered tests on ~830k real closing prop quotes found **no** model that beats the
median-book close (research/NEGATIVE_RESULTS.md, research/projection/RESULTS.md). Confidence that retail-data models
*alone* beat prop closes: **low (~15%)**.

What the evidence does support (ranked by how much it should change what we build):

1. **Use the market as the prior and model only the residual** (Benter 1994; Egidi et al. 2018; Hubáček & Šír 2023). The
   fitted model weight in such blends is usually small (Fourth & Value 2026: 5% on moneylines, 0% on spreads/totals). Our
   C2 blend matched this: +0.1–0.2% log loss. Grade A/B. **Already in repo (C2); this round tests a heteroscedastic
   version (MAB).**
2. **Selection matters more than average accuracy.** A model worse than the market can still profit if it is
   decorrelated from the book *and* the bettor picks spots (Hubáček & Šír 2023, IJF, proof + empirical). Confidence
   thresholds helped only at moderate levels in Hubáček et al. (2019) and hurt at extreme ones. Grade A. **Tested
   this round (selective prediction).**
3. **Calibration-based model selection beats accuracy-based, but does not create an edge.** Walsh & Joshi's corrected
   numbers: average ROI −9.77% (calibration) vs −26.78% (accuracy). Both lose. Grade B.
4. **Overdispersed count distributions (NB) fit sports counts better than Poisson OOS**, and raw model tails are
   **overconfident**: Fourth & Value fitted logit slopes of 0.75–0.83 for points markets, meaning probabilities had to be
   pulled toward 50%. Grade B/C. Practical consequence: never trust an uncalibrated 80%+ leg.
5. **CLV is the validation metric**, with ~1/10 the noise of P/L (Buchdahl). A 2% CLV edge is detectable in ~70 bets vs
   ~6,800 for P/L at even money. Grade B/C.
6. **Injury/lineup news is where closing lines get their information**; academic work finds *opening* lines err when a
   player is absent but **closing** lines do not (Dare, Dennis & Paul 2015). The edge, if any, is speed, not modeling.
   Grade A (team markets).

## 1. Method-by-method evidence

| # | Method | Best OOS evidence (grade) | What it found | Data needs | Repo status |
|---|---|---|---|---|---|
| 1 | Market-anchored combination (line as prior; Benter two-stage logit) | Benter 1994 (C, self-reported multi-year live use); Egidi, Pauli & Torelli 2018, *Statistical Modelling* (B); Wunderlich & Memmert 2018 PLOS ONE (B); Fourth & Value FV-2026-05 (C) | Combining a fundamental model with public odds beats either alone; odds carry most weight. FV fitted 5% model weight for NBA moneylines | No-vig consensus at decision time + model probability; separate held-out fit sample | C2 (fixed-weight logistic) shipped in v4: +0.1–0.2% LL. **MAB (heteroscedastic, mean-space) tested in M1** |
| 2 | Decorrelation + selective betting | Hubáček, Šourek & Železný 2019 IJF (A, NBA, positive profit); Hubáček & Šír 2023 IJF (A, theory + data) | Train to differ from the book; bet only where model and market disagree in a reliable way; moderate confidence thresholds helped, extreme ones hurt | Market probabilities for the decorrelation loss; many games | Not implemented as a loss term. Selection layers tested in M1 |
| 3 | Hierarchical / empirical-Bayes shrinkage of player rates | Jensen, McShane & Wyner 2009 (B, held-out HR prediction improved) *(PAPERS_REVIEW)*; Medvedovsky padding (C) *(PAPERS_REVIEW)*; DARKO (C: time-decay + Kalman filter + GBDT) | Shrinking low-sample rates improves held-out rate forecasts; stars should shrink less (mixture prior) | Player-game history with exposure; position/role pools | EB rate in v4 (`rate_eb`); no mixture prior; no state-space filter |
| 4 | Count distributions: NB, zero-inflated/hurdle, CMP | Higgs & Stavness 2021 *Sci. Rep.* (B: NB ≥ Poisson on PSIS-LOO, clearly better where overdispersed); opisthokonta CMP backtests (C: CMP beat Poisson in EPL, ≈ in Bundesliga); FV-2026-05 (C: NB κ=5.4 for points, ~Poisson for turnovers) | Family choice matters at the tails; the gain is in log score, not ROI | Box scores; dispersion fitted on earlier OOF residuals | NB + empirical EDF in v4; no ZI/hurdle/CMP. Low priority: v4 distribution error was small next to mean error |
| 5 | Quantile / distributional regression (NGBoost, LightGBMLSS, CQR) | Duan et al. 2019 ICML (B, UCI benchmarks); März & Kneib 2022 arXiv:2204.00778 (B, benchmarks); no sports-market OOS test found | Lets dispersion vary by player/context (e.g. volatile role players) instead of one alpha per market | Same as mean model; more rows (two models) | **DGB (two-stage LightGBM mean + variance, NB/Normal) tested in M1** |
| 6 | Opportunity (minutes/TOI/targets) models | FV-2026-05 (C: minutes model beat per-game averages by 0.079 nats/appearance for points); our v4 (oracle opportunity removes 25–30% of NBA MSE, 74% NFL receptions, ~0 NHL) | Opportunity is the largest controllable error in NBA/NFL | Lagged minutes/snaps/routes; projected lineups (forward only) | v4 EWMA/ridge/XGB; XGB best but only 1–2.5% RMSE gain |
| 7 | Injury / lineup news models | Dare, Dennis & Paul 2015 *Finance Research Letters* (A): open lines err on absences, close does not; Simon 2024 *Management Science* (A, MLB real-time lines: negative autocorrelation = overreaction; quality drops in final 90 min before weekend day games) | Edge is timing, measured against the *close* | Timestamped news + timestamped quotes | News-lag tracker live (research/edge_lab/PREREG_NEWS_LAG.md); WOWY usage redistribution tested (VACATED_USAGE_RESULTS.md) |
| 8 | Ensembles / stacking | Lessmann, Sung, Johnson & Ma 2012 *EJOR* (A, horse racing: stacking +20.31% OOS vs +10.84% benchmark; simple averaging −8.44%) | Stacking diverse strong models can beat averaging; averaging weak models can lose | Several genuinely different base models with OOF predictions | v4 components exist; ensemble *agreement* used as a selection score in M1 |
| 9 | Calibration (Platt, isotonic, beta, Venn–Abers, conformal) | Kull et al. 2017 AISTATS / 2017 EJS (B: beta calibration never worst, often best; beats logistic on log loss); Vovk & Petej 2014 UAI (B: Venn–Abers beats Platt/isotonic on UCI); Walsh & Joshi 2024 + 2025 corrigendum (B) | Calibration fixes overconfident tails; it cannot add information | Held-out earlier predictions only | Platt/isotonic in v2; beta/Venn–Abers not implemented |
| 10 | Selective prediction / abstention | Geifman & El-Yaniv 2017 NeurIPS (B: risk–coverage control); Szabadváry et al. 2025 arXiv:2506.21802 (B: conformal reject option with error-rate guarantees); Ziyin et al. 2019 NeurIPS "Deep Gamblers" (B) | You can trade coverage for accuracy *of the model's own errors*; nothing guarantees accuracy relative to a price | Calibration split; confidence score | **Tested in M1 (conformal, ensemble agreement, sharpness, model–market agreement)** |
| 11 | Copula / simulation for multi-leg correlation | FV-2026-05 (C: Gaussian copula on gamma minutes multipliers for combined markets); math in STRATEGY_AND_MATH | Shared minutes drive most same-player correlation; Gaussian copula misses tail dependence | Joint residuals from earlier seasons | `picks.py:joint_prob` (latent Gaussian); parlay lab measuring dependence (other worker) |
| 12 | CLV-based validation (how syndicates and academics confirm an edge) | Buchdahl 2016 (87,960 Pinnacle pairs, slope ≈1.00) *(PAPERS_REVIEW)*; Buchdahl via Pinnacle Odds Dropper (CLV σ≈0.10 vs P/L σ≈1.00); Unabated; Winkelmann et al. 2024 J. Sports Econ. (A: chance "inefficiencies" in efficient markets) *(PAPERS_REVIEW)* | Measure against no-vig sharp close; correct for multiple tests; season-by-season tests manufacture false positives | Timestamped pick price + close | CLV logging + per-angle scorecards in place; BH FDR used everywhere |

### Claims we checked and do **not** trust
- **Zenodo 2026 "two-tier NBA prop system" (doi:10.5281/zenodo.19077986):** claims 16–28% *average monthly* ROI over five
  months OOS with "zero selection bias". Grade D: no price source, no CLV, markets dropped after seeing negative OOS
  results (that is selection bias). Treat as marketing.
- **GitHub "edge-nba"** reports 88% accuracy on *synthesized* lines. Synthetic lines are not prices; the author says
  props are near coin flips. Not evidence.
- **Walsh & Joshi's original +34.69% ROI** is superseded by the 2025 corrigendum (feature-engineering errors).

## 2. Market-anchored Bayesian modeling (the "line as prior" family)

**Idea.** The no-vig closing line implies a distribution for the stat. Treat it as the prior; your model is a noisy
measurement; the posterior mean is a precision-weighted mix. Benter's version is a second-stage logit on
`[ln p_public, ln p_model]` fitted on a separate sample (datagolf-hosted Benter 1994 PDF). Egidi et al. make each team's
scoring rate a convex combination of a historical-data rate and the odds-implied rate inside a hierarchical Poisson model.

**What the evidence says about weights.** In every OOS fit we found, the market gets most of the weight: FV-2026-05 put
5% on its model for NBA moneylines and 0% for spreads/totals; our C2 coefficients produced only +0.1–0.2% log loss.
That means a market-anchored model **cannot** produce many high-confidence disagreements. It produces small, frequent
adjustments, too small for −110 vig unless the residual signal is concentrated in identifiable spots.

**The untested lever (MAB, tested in M1).** The weight should not be constant: trust the model more when it is reliable
(stable role, many prior games, low component disagreement) and less after a role change or missed game. That is a
heteroscedastic Bayes update. Implementation: invert the market into an implied mean (NB bisection for counts; Normal
quantile for yards), then fit `mu_post = mu_mkt + w(x)(mu_model − mu_mkt) + b` with `w = sigmoid(θ·x)` by maximum
likelihood on earlier seasons. Data: what v4 already caches.

## 3. Selective prediction: what it can and cannot do

**Mechanism.** Conformal and selective-classification methods guarantee that the *model's own* error rate on accepted
cases is controlled (Geifman & El-Yaniv; Szabadváry et al.). In betting, the relevant error is relative to the price,
and the price already reflects most of what the model knows. Selection can only help if the confidence score picks
cases where the **market** is wrong, not just where the model is sure.

**Adverse-selection warning.** The largest model–market disagreements are disproportionately model errors (a
practitioner calibration analysis found a monotone calibration gap growing with disagreement; PropGolf blog, grade C).
This is the winner's curse. A good selective score must be roughly *orthogonal* to |model − market|, or explicitly
corrected for it.

**Four confidence scores worth testing** (pre-registered in research/projection/PREREG_METHODS.md):
- conformal confidence that the line lies outside the model's prediction interval (normalized split conformal; CQR is
  the quantile variant, Romano, Patterson & Candès 2019);
- ensemble agreement: every component model picks the same side and the spread between them is small;
- sharpness: the model's distribution sits far from the line;
- model–market agreement: market and model both favour the side, model at least as confident (this is exactly the
  "most likely to hit" leg filter big parlays use).

## 4. Distributional boosting (NGBoost / LightGBMLSS)

Both fit every parameter of a distribution with boosting under a proper score (Duan et al.; März & Kneib). NGBoost
names NB boosting for counts. Neither paper tests sports markets. LightGBMLSS needs PyTorch (not installed; pip is
blocked by PEP 668 here). The cheap equivalent used in M1: LightGBM mean (Poisson/L2) + a second LightGBM on out-of-fold
squared residuals (gamma objective) → per-row variance → NB alpha or Normal sigma. Expected benefit: better tails for
volatile players. Expected risk: variance models overfit; calibration still required.

## 5. Injury/lineup and opportunity models

The repo's own decomposition (research/projection/RESULTS.md) is the most relevant evidence we have: if realized minutes
were known, NBA points MSE would drop ~30% and NFL receptions MSE ~74%; NHL SOG ~3%. Books see injury news and projected
lineups before close; past box scores do not. So the payoff is in **forward-captured** projected minutes/lineups and news
timing (RotoWire/DFO captures and the news-lag tracker already run), not in more historical modeling. Dare, Dennis & Paul
(2015) is the cautionary result: absences move lines enough that **no closing-line strategy** profited.

## 6. Validation standard (what a syndicate-grade "yes" looks like)

1. Freeze the forecast and the price at decision time (done: pregame freeze).
2. Score against the no-vig sharp close: CLV in probability space, aggregated over many bets (Unabated; Pinnacle).
3. Use proper scores (log loss) for model quality and ROI for profitability separately; positive ROI can occur by
   chance without better accuracy (Wunderlich & Memmert 2020 IJF *(PAPERS_REVIEW)*).
4. Correct for the number of tests (BH/FDR here); single-season "significant" results arise in efficient markets
   (Winkelmann et al. 2024).
5. Cluster uncertainty by game (props from one game are correlated).
6. Expect limits if it works (Kaunitz et al. 2017 *(PAPERS_REVIEW)*).

## 7. Implementation notes for this repo

- Inputs available offline: `data/projection_cache/*_scored.pkl` (v4 as-of means, dispersion, components, market p,
  median-book decimal prices, outcomes) and `*_predictions.pkl` panels. No Odds API spend is needed for any method here.
- Beta calibration is a two-feature logistic regression on `ln p` and `−ln(1−p)` (Kull et al.); add it before any
  probability enters the Top 50 ranking, fitted on earlier OOF predictions only.
- For big parlays, the useful output is a **calibrated** probability per leg in the 70–95% band plus the joint
  correction; the parlay lab (other worker) owns the joint part.

## 8. Repository test results (round M1, 2026-10-21)

Pre-registered in research/projection/PREREG_METHODS.md (commit 386903c) before any result; full tables in
research/projection/RESULTS_METHODS.md. Walk-forward by season, median-book prices, game-clustered bootstrap, BH over 342.
**Result: 0 of 342 tests passed.** S/P seasons were seen by earlier work, so they are not blind.

| Method | Markets | Season P result | Replication (S / fresh F) | Verdict |
|---|---|---|---|---|
| B1 market-anchored heteroscedastic Bayes | 9 | Δlogloss +0.00% to +0.08% (8/9), CIs include 0; NHL points +0.48% [+0.20, +0.75] | NHL points S −9.9%, F −0.15% | No edge; market keeps the weight |
| B2 two-stage LightGBM mean+variance (market-free) | 9 | −0.9% to −55% log loss vs market | same sign | Worse than market; implementation defects logged |
| Selective: conformal confidence | 27 cells/base | pooled 25% slice ROI −2.7% (B0), +0.1% (B1, 562 bets), −3.5% (B2) | — | NO-GO |
| Selective: ensemble agreement | 27 cells/base | −1.6% / −0.4% / −1.0%; best cell NFL receptions B2 top 5% +14.1% [+2.5, +25.8], 202 bets, q=.23 | S −0.9% | NO-GO (fails FDR and replication) |
| Selective: sharpness | 27 cells/base | −2.9% / −1.7% / −1.2% | — | NO-GO |
| Selective: model–market agreement | 27 cells/base | −2.0% / +0.25% (646 bets) / −0.5%; no legs in 70–95% band on modal lines | — | NO-GO |

What this adds to the literature review: selective prediction does what the theory says it can (subsets move from
the ~−4.5% vig toward break-even), but none of the four confidence scores found a slice that beats the median price
out of sample. With the closing line as the benchmark, the remaining edge has to come from information the close
does not have yet (news timing, forward-captured projected minutes/lineups), not from a cleverer model of past box scores.

## Sources (opened or returned in this review)

- Benter, W. (1994). Computer Based Horse Race Handicapping and Wagering Systems: A Report. https://datagolf.com/static/blogs/benter_paper.pdf · doi:10.1142/9789812819192_0019
- Egidi, L., Pauli, F., Torelli, N. (2018). Combining historical data and bookmakers' odds in modelling football scores. *Statistical Modelling*. https://doi.org/10.1177/1471082x18798414 · arXiv:1802.08848
- Wunderlich, F., Memmert, D. (2018). The Betting Odds Rating System. *PLOS ONE*. https://doi.org/10.1371/journal.pone.0198668
- Hubáček, O., Šourek, G., Železný, F. (2019). Exploiting sports-betting market using machine learning. *IJF* 35. http://ida.felk.cvut.cz/zelezny/pubs/ijf.2019.pdf
- Hubáček, O., Šír, G. (2023). Beating the market with a bad predictive model. *IJF* 39(2). https://doi.org/10.1016/j.ijforecast.2022.02.001 · arXiv:2010.12508
- Fourth & Value Research Group (2026). FV-2026-05 NBA Forecasting and Market Pricing (technical report, not peer reviewed). https://fourthandvalue.com/research/nba-forecasting-and-market-pricing.pdf
- Walsh, C., Joshi, A. (2024). Machine learning for sports betting: accuracy or calibration? *MLWA* 16; Corrigendum (2025) MLWA 19. https://arxiv.org/abs/2303.06021 · https://doi.org/10.1016/j.mlwa.2025.100627
- März, A., Kneib, T. (2022). Distributional Gradient Boosting Machines. arXiv:2204.00778. LightGBMLSS: https://statmixedml.github.io/LightGBMLSS/
- Duan, T. et al. (2020). NGBoost. ICML. https://proceedings.mlr.press/v119/duan20a.html
- Higgs, N., Stavness, I. (2021). Bayesian analysis of home advantage in North American professional sports. *Sci. Rep.* 11. https://www.nature.com/articles/s41598-021-93533-w
- opisthokonta.net, Underdispersed Poisson alternatives; Which model is the best? https://opisthokonta.net/?p=1210 · https://opisthokonta.net/?p=1548
- Kull, M., Silva Filho, T., Flach, P. (2017). Beta calibration. AISTATS. https://proceedings.mlr.press/v54/kull17a.html ; Beyond sigmoids, *EJS*. https://doi.org/10.1214/17-ejs1338si
- Vovk, V., Petej, I. (2014). Venn–Abers Predictors. UAI. https://arxiv.org/abs/1211.0025
- Romano, Y., Patterson, E., Candès, E. (2019). Conformalized Quantile Regression. arXiv:1905.03222
- Szabadváry, J. H. et al. (2025). Classification with Reject Option via Conformal Prediction. arXiv:2506.21802
- Geifman, Y., El-Yaniv, R. (2017). Selective Classification for Deep Neural Networks. NeurIPS. arXiv:1705.08500
- Ziyin, L. et al. (2019). Deep Gamblers: Learning to Abstain with Portfolio Theory. NeurIPS. arXiv:1907.00208
- Lessmann, S., Sung, M.-C., Johnson, J., Ma, T. (2012). A new methodology for generating and combining statistical forecasting models to enhance competitive event prediction. *EJOR* 218(1). https://doi.org/10.1016/j.ejor.2011.10.032
- Dare, W., Dennis, S., Paul, R. (2015). Player absence and betting lines in the NBA. *Finance Research Letters* 13. https://doi.org/10.1016/j.frl.2015.02.004
- Simon, J. (2024). Inefficient Forecasts at the Sportsbook: An Analysis of Real-Time Betting Line Movement. *Management Science* 70(12). https://doi.org/10.1287/mnsc.2022.00456
- Chanchani, S. (2024). Measuring Sportsbook Accuracy: NFL Player Props (OddsJam quant challenge write-up; 12,624 paired closing props; Pinnacle sharpest, power devig best). https://shaanchanchani.github.io/articles/sportsbook-props
- Buchdahl, J., CLV demystified (Pinnacle Odds Dropper interview). https://www.pinnacleoddsdropper.com/blog/closing-line-value--clv-demystified-by-expert-joseph-buchdahl ; Unabated, Getting precise about CLV. https://unabated.com/post/getting-precise-about-closing-line-value
- DARKO methodology. https://www.darko.app/about
- PropGolf, What model calibration means, and where ours is wrong (practitioner). https://www.propgolf.app/blog/golf-model-calibration
- Not trusted (see §1): Zenodo doi:10.5281/zenodo.19077986; https://github.com/LeSingh1/edge-nba
