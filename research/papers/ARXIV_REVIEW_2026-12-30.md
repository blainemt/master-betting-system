# arXiv review for the betting system — Dec 30, 2026

Requested by Blaine at 6:31 PM PT. Research only: no live changes, no bets. The linked paper was read in full (HTML). Several related papers below were already noted elsewhere in the repo; those entries say so and describe what has or hasn't been tested. Effort estimates are for a shadow implementation. All expected effects are hypotheses to measure.

## Common test protocol

- Use only games and quotes from before the sealed Dec 28, 2026–Feb 25, 2027 holdout. Filter at load time to Eastern slate dates through **Dec 26, 2026**, matching the existing conservative cutoff in `DATA_MODEL.md` / `build_feature_mart.py`. Exclude any ticket or label whose settlement depends on a later event.
- Walk forward in weekly expanding folds: train the base model on earlier data, fit calibration on a subsequent out-of-sample window, then score the next week. Repeat across all six sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Use only features and prices timestamped before the decision time, matched to the 4:30 AM and 3:25 PM PT ladder runs.
- Keep every current leg rule: side-first on the main ~50/50 line, then the high-percentage alt in that direction; forward-recalibrated model probability at least 85% and at least ask + fee; ask between 0.85 and 0.95. Allow teammates and different stats for the same player; never two lines on the same player and stat.
- Weight alternate rungs so one player-stat or game doesn't dominate. Cluster confidence intervals by slate day and resample whole games; compare variants as paired differences on the same slates. Preregister variants and apply Benjamini–Hochberg q ≤ 0.05.
- Do not run forward grading during the holdout. Freeze successful candidates as shadow models and give each one a single evaluation after the holdout ends, or when the holdout is otherwise released. Heavy compute uses remaining Runpod credit, then Agent37.

## 1. Linked paper: When Backtests Lie

**[When Backtests Lie: Execution Assumptions in Learned Market Making](https://arxiv.org/abs/2612.42444)** — Sunny Zhang, Katherine Shaw, Manas Kohli, Bosco Yu. Dec 26, 2026. Five-page workshop paper (AAAI-27 workshops).

**What it does.** The authors replay 95 sessions of detailed order-book data for E-mini S&P 500 futures to test automated market-making strategies. A single misread data-feed convention gave simulated orders "phantom" fills that could not have happened. These were only 2–5% of fills, but they were very favorable: one strategy looked like +$4.8k per day and was actually −$2.3k per day. A popular open-source simulator made the same mistake by default. After the fix, the two simulators agreed on 99.94% of fills, and none of the tested passive strategies had a positive gross edge. Changing the execution assumptions changed results more than changing the strategy. Gradient-boosted trees were no better than a simple ridge forecast. A pre-registered holdout did not catch the bug, because the same faulty fill rule applied to fresh data too.

Their recommended checks: report every backtest under a default and a strict fill rule; replay fixed decisions through a second, independent engine; model order and cancellation delays separately; cluster standard errors by day, and use day-paired differences when comparing two execution models.

**Does it help?** Moderately, and only for execution. It contains no sports prediction method. Kalshi parlays are filled through RFQs rather than the futures queue the paper studies, so its specific bug doesn't transfer. The evaluation method transfers directly to the gap between posted and filled payouts: this afternoon the posted 31-leg ticket was offered at 48.8x and filled near 23x.

**What we'd build.**
- A ticket-level execution ledger: initial displayed payout, every RFQ quote, accepted fill, fees, timestamps, leg count, sports, and overlap between legs.
- Three versions of every ladder replay with identical picks: (a) product of leg prices, (b) initial RFQ quote, (c) strict, meaning actual fill including fees, or a conservative predicted fill learned from earlier actual fills.
- An independent second scorer for a fixed set of scripted tickets, checking payout, fees, voids, and Protected Picks settlement.
- Per-ticket evaluation, including overlap across the five ladder tickets. The paper's cross-market signal looked good per order and lost money once the whole policy was constrained; likewise, good individual legs don't guarantee a good ladder if several tickets share the same legs.

**Expected effect.** No gain in game prediction. More honest replay ROI and fewer ladders that miss their target tier after filling.

**Test.** Weekly walk-forward over pre-holdout tickets in `data/real_kalshi_combos.jsonl` and saved RFQ logs. Report median and 90th-percentile errors between each payout estimate and the actual fill, by leg count, plus replayed profit or loss in dollars under all three rules. Alert if the default and strict versions rank two builders differently.

## 2. Related papers

### A. Kalshi parlay markup

**[Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets](https://arxiv.org/abs/2607.14430)** — Niusha Moshrefi, Jul 2026. *Already cited in `research/PAPERS_REVIEW.md`.*

- **What it does.** Uses 23 million Kalshi moneyline trades. Single-leg prices are well calibrated mid-life but less so well before games and near settlement. Across 12,639 cross-game parlays, the median parlay price matched the product of leg prices for 2–4 legs, then rose to 1.07× at 8 legs, 1.22× at 10, and 1.31× at 11, roughly 3% more per additional leg.
- **Apply to.** Ladder builder and RFQ stage. Fit our own ridge regression for log(filled combo price / product of contemporaneous leg asks), using leg count, shared-game pairs, sport mix, liquidity, quote age, and fee-inclusive cost. Have the builder rank candidate tickets by predicted **filled** payout and by joint probability times that payout. Add time-to-start buckets to calibration separately for the morning and afternoon runs.
- **Expected effect.** Better ordering of the 50x–1000x tiers and higher realized payout for the same set of eligible legs. It won't remove the markup itself. Our 20–30-leg tickets are well beyond the paper's sample, so fit on our own records.
- **Test.** Fit on weeks before each test week; compare mean absolute log error against a flat haircut and against the unadjusted product. Replay both builders on the same eligible legs and compare predicted filled payouts, confirming only where saved quotes exist for those exact combinations. Otherwise limit conclusions to the prediction error.

### B. Joint distribution of player stats

**[Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach](https://arxiv.org/abs/2611.10152)** — Kenny Watts, Nov 2026. *Already noted in `research/alexandria_methods_2026-11-10.md`; earlier small copula tests were inconclusive or not promoted (`research/NEGATIVE_RESULTS.md`).*

- **What it does.** Keeps each NBA player's own distribution for points, rebounds, and assists, and links them with a Gaussian copula fitted only on previous games. Over about 22,000 player observations it beat independence in all 27 threshold combinations tested. It also gives probabilities for combinations a player rarely recorded. It covers starters only, uses played games with nonzero minutes, and doesn't add pregame context.
- **Apply to.** One simulator per game. Draw game pace and both teams' scores, then period scores, then player minutes, then each player's stats. Derive moneyline, spread, total, team totals, period lines, and player props from the same draws. Keep our existing contextual marginal models rather than the paper's raw empirical ones. Shrink correlations from player → position/role → sport. Include DNP and blowout scenarios as separate minutes states.
- **Expected effect.** Extends calibrated coverage from ~24% of Kalshi markets to more NBA stats (steals, blocks, turnovers), NHL shots, points and assists, college team totals, and period lines. Gives accurate joint probabilities for same-player and same-team legs, which are allowed when they are different stats. Earlier work found, for example, NBA same-player points YES and threes YES to be strongly dependent (`research/correlation/README.md`).
- **Test.** Weekly walk-forward. Start with NBA and NHL, then the other sports. Score marginal CRPS and log loss for each market, joints for pairs and full tickets against independent products and the current pairwise correlation rules, and coherence (e.g., alternate lines must be monotonic). Count newly covered markets whose probability passes the unchanged gates.

### C. Hierarchical calibration

**[Hierarchical Calibration via Graph Regularization](https://arxiv.org/abs/2612.17083)** — Yik Lun Kei, Jørgen E. Harmse, Marcus Tylutki, Yan Gao. Dec 16, 2026. *Previous exploratory test: scout #335.*

- **What it does.** Calibrates probabilities across a hierarchy of groups. Each group can correct low and high predictions with different slopes, while penalties pull small groups toward their parent groups. The mapping is constrained to preserve the ranking of the original scores within a group. Experiments are simulations and advertising-style data, not sports.
- **Our earlier result.** Scout #335 (fit through early December, tested Dec 5–10) found a small overall log-loss gain on all legs, 0.4265 → 0.4233, concentrated in college basketball; NBA and NHL high-confidence legs got slightly worse. The authors' paper is therefore a known idea that needs a larger retest, not a new one.
- **Apply to.** The recalibration step just before the leg gate. Build a hierarchy: all sports → sport → market family (moneyline, spread, total, period, player stat) → YES/NO, with a separate slope above 85%. Add a lead-time adjustment for 4:30 AM versus 3:25 PM only if it helps.
- **Expected effect.** More honest 85–95% probabilities, especially for NBA's strongest picks and for sparse markets. Some overconfident legs will drop out and some underconfident legs will qualify. It won't create new predictive information.
- **Test.** Extend scout #335 to several seasons of out-of-sample predictions. Score bins 85–88%, 88–92%, and 92–100% separately, by sport and market, counting one representative rung per market as well as all rungs.

### D. Turning point forecasts into better distributions

**[Probabilistic forecasting via post-processing prediction errors: In- or out-of-sample?](https://arxiv.org/abs/2608.10620)** — Piotr Zaborowski, Arkadiusz Lipiecki, Fotios Petropoulos, Rafał Weron. Aug 2026.

- **What it does.** Takes ordinary point forecasts and builds predictive distributions from their errors, using historical simulation, conformal prediction, quantile regression, or time-varying variance. On 14,407 monthly M4 series, all variants improved on a Gaussian built from in-sample residuals, by up to 4.6% in CRPS. Surprisingly, calibrating on in-sample residuals often worked better in that study; our test should still compare the two rather than assume it.
- **Apply to.** Spread and total models in all six sports, plus period lines. Model the **difference from the market line** with a regularized baseline, then attach a distribution whose width depends on pregame uncertainty: injuries, rest, pace matchup, blowout risk. Use basketball-specific continuous or discretized distributions, and count distributions for NHL and MLB, with football key numbers retained.
- **Expected effect.** Better-priced alternate spreads and totals. Reshaping the distribution alone will mostly change calibration; reaching 75% on main spreads and totals would also require better point forecasts. Report both separately.
- **Test.** Weekly walk-forward for each sport. Compare the current distribution, a fixed empirical residual distribution, and the context-dependent one, on the same base forecasts. Metrics: main-line accuracy, CRPS, and log loss at 85–95% alternate lines.

### E. Measuring information beyond the market

**[Does a Structural Model Add Anything to the Closing Price?](https://arxiv.org/abs/2608.11505)** — Yannik Pitcan, Aug 2026. *Already tested as a logarithmic opinion pool; see `research/methods_literature_2026-11-10.md`.*

- **What it does.** Over 19 Serie A seasons, a Dixon-Coles soccer model was somewhat better calibrated than the market but less informative. A logarithmic pool gave it zero weight against the closing price, although its variants carried information relative to each other.
- **Apply to.** Promotion checks for every new spread, total, and prop model. Fit a pool of our model and the **decision-time** Kalshi or no-vig sportsbook probability, and estimate the weight on our model. Also test whether the change in market price from 4:30 AM to 3:25 PM adds information.
- **Related evidence:** **[Sorting, Not Calibration](https://arxiv.org/abs/2612.19068)** (Krishnan et al., 2026) found that eight language models trailed prediction markets mainly because they sorted outcomes worse, and that different models often made the same mistakes. Scout #354 found a similar pattern in our own Dec 3–13 data: 1,839 legs where our probability was at least 80% and at least 3 points above the mid averaged 91.0% predicted, hit 81.8%, and had an average mid of 82.2%.
- **Expected effect.** Fewer false "edges" among legs that appear to beat ask + fee, and a clearer signal about which new features (lineups, minutes, KenPom updates) are worth adding. Market prices remain a benchmark or input; every leg still needs our own model's probability.
- **Test.** Fit pooling weights on past weeks and score the next week by sport and market. Decompose Brier score into calibration error and discrimination. A new feature set passes only if it improves discrimination and its pooling weight is consistently above zero.

### F. Tabular foundation models for sparse markets

**[TabICL: A Tabular Foundation Model for In-Context Learning on Large Data](https://arxiv.org/abs/2502.05564)** — Jingang Qu et al., 2025. *Already used internally: GH-010 tested TabICLv2 on NCAAB high-confidence legs and reported better calibration, but coaching notes say it had not been wired into a shadow pipeline.*

- **What it does.** A pretrained transformer predicts directly from a table of examples without training a new model. The original paper covers classification; later versions extend this family.
- **Apply to.** Uncovered or thin markets: NHL props, NCAAF and NFL markets with few games, NCAAB team totals. Supply standardized features (normalized recent rate, expected minutes or ice time, opponent, rest, line distance) and predict whether the outcome clears each line. Compare against ridge and gradient boosting on the same features.
- **Expected effect.** Faster coverage of new market types with usable probabilities. Internal notes recorded TabICL inference as much slower than boosted trees, so it may be best distilled into a simpler model.
- **Test.** Walk forward on three target families, using only earlier games as context. Compare log loss, main-line accuracy, number of distinct markets passing the gate, and inference time per slate.

### G. LLM agents with different evidence

**[Diverse Evidence, Better Forecasts: Multi-Agent Deliberation Under Information Asymmetry](https://arxiv.org/abs/2607.01661)** — Yuante Li, Yicheng Tao, Kate Zhang, Taozhi Wang. Jul 2026.

- **What it does.** Finds that LLM agents given identical evidence tend to herd. Giving each agent a shared pool plus its own distinct evidence reduced correlated errors. On two forecasting benchmarks, this beat the strongest baseline by 13% and 18% in Brier score.
- **Related evidence:** **[Information Specialization and Constrained Synthesis in Multi-Agent LLM Forecasting](https://arxiv.org/abs/2609.12495)** (Sep 2026) ran a live study of 56 World Cup matches. A news specialist covering injuries and tactics was useful, but adding critic and meta-agent stages added little. **[FIELD](https://arxiv.org/abs/2612.23783)** (Dec 2026) froze language-model forecasts before 232 football, basketball, and baseball events; final winners were easier for the models than score distributions.
- **Apply to.** The existing Spool shadow test, which reported forecasts within 0.8–2.5 cents of the Kalshi mid. Hide prices from all agents. Give separate agents injuries and lineups, matchup and pace stats, and officiating, travel and weather. Use a simple learned weighted average instead of extra debate rounds, and keep one control arm with the current setup.
- **Expected effect.** More independent forecasts for markets our statistical models don't cover. Treat LLM output as a feature or a candidate model that must itself pass calibration.
- **Test.** Use only timestamped pregame snapshots from before the holdout, and be aware that an LLM may remember past games. Prefer anonymized inputs, and consider the result exploratory if the model could have seen those games. Keep within the existing $20 Spool cap. Compare Brier score, main-line accuracy, and error correlation between agents.

### H. Football scoring and complementary units

**[Partially Regularized Ordinal Regression to Adjust Teams' Scoring for Strength of Schedule and Complementary Unit Performance in American Football](https://arxiv.org/abs/2506.03057)** — Andrey Skripnikov, Sujit Sivadanam. Jun 2025. *Seen previously by the paper scout and skipped as a general rating method (`research/scout/FINDINGS.md`).*

- **What it does.** Models drive-level scoring in NFL and FBS college football. It adjusts fully for strength of schedule and includes how defense and special teams set up the offense, for example through turnovers and starting field position. Adding these features improved out-of-sample predictions. The data are older (NFL 2009–2017, FBS 2014–2020).
- **Apply to.** NFL and NCAAF spreads, totals, team totals, and bowl games. Build rolling pregame ratings for offense, defense, expected drives, starting field position, and turnover rates, adjusted for opponents. Simulate drives to produce a score distribution. Analogous possession-based features could use KenPom tempo and efficiency for NCAAB.
- **Expected effect.** Small improvement in football spread and total forecasts, and more consistent team-total probabilities for the same game.
- **Test.** Walk forward by season and then by week. Add the adjusted ratings to the current football baseline and compare spread and total accuracy, CRPS, and log loss against the baseline and against a version with unadjusted ratings.

## 3. Ranking by expected payoff versus effort

| Rank | Idea | Source | Bottleneck addressed | Payoff | Effort |
|---|---|---|---|---|---|
| 1 | Execution-aware ladder builder: predict filled combo payout | [2607.14430](https://arxiv.org/abs/2607.14430), [2612.42444](https://arxiv.org/abs/2612.42444) | Posted vs. filled payout | High | Low, about 1–2 days |
| 2 | One joint game simulator for game lines, periods, and props | [2611.10152](https://arxiv.org/abs/2611.10152) | Coverage, correlation, consistency | Very high | Medium-high, about 1 week for NBA + NHL |
| 3 | Hierarchical calibration focused on 85–95% | [2612.17083](https://arxiv.org/abs/2612.17083) | Calibration, sparse-market coverage | Medium-high | Low, about 1–2 days |
| 4 | Context-dependent error distributions for spreads and totals | [2608.10620](https://arxiv.org/abs/2608.10620) | Spreads and totals | Medium-high | Medium |
| 5 | Market-increment and discrimination checks before promotion | [2608.11505](https://arxiv.org/abs/2608.11505), [2612.19068](https://arxiv.org/abs/2612.19068) | False edges, overconfidence | Medium | Low |
| 6 | TabICL for thin or uncovered markets | [2502.05564](https://arxiv.org/abs/2502.05564) | Coverage | Medium | Medium |
| 7 | Split evidence across LLM forecasting agents | [2607.01661](https://arxiv.org/abs/2607.01661) | Coverage | Low-medium | Low-medium |
| 8 | Opponent-adjusted complementary football ratings | [2506.03057](https://arxiv.org/abs/2506.03057) | NFL/NCAAF spreads and totals | Low-medium | Medium |

Items 3 and 5 are cheaper than item 2; item 2 is ranked above them because it is the only one that addresses coverage, correlation, and several market types together. Items 1 and 3 can run alongside it.

## 4. Test plans for the top 3

**1. Execution-aware ladder builder.** Build a read-only extract of pre-holdout tickets and RFQs (through Dec 26, 2026 ET), keeping the displayed payout, each quote, the actual fill, and fees. Fit a weekly walk-forward ridge regression predicting log of the filled, fee-adjusted combo price relative to the product of the legs' contemporaneous asks, with separate terms for leg count, same-game dependence, sport mix, and quote age. Compare it with no adjustment and with a single flat haircut, using median absolute log error. Then replay historical slates with the current builder and a shadow builder that assigns tiers using predicted filled payouts, keeping eligible legs and all hard gates identical. Score both under strict fills, and independently recompute ten scripted tickets to verify payout and settlement logic. Promote to a frozen candidate if filled-payout prediction error falls by at least 20%, tier inversions decrease, and neither predicted joint hit rate nor expected dollars gets worse. Where alternative tickets have no saved historical quote, report only the prediction metrics and don't assume a fill.

**2. Joint game simulator.** For NBA and NHL, keep the current contextual forecasts for team scores and player stats and connect them in a weekly walk-forward simulation: shared pace, team scores, period scores, minutes or ice time, then player statistics. Fill currently uncovered stats with simple hierarchical count models that use the same minutes and pace draws. Fit and shrink correlations using only earlier games, and compare against independence, the existing correlation rules, and current marginal models on the following week. Measure marginal log loss and CRPS, main-line accuracy for spreads and totals, pair and whole-ticket log loss, and the number of distinct markets per slate that pass all side-first, 85%, and ask-plus-fee rules. Promote to a frozen candidate if it adds at least 10 distinct qualifying markets per average slate across the two sports, marginal log loss worsens by no more than 0.001, and ticket log loss improves with a day-clustered 95% interval above zero; then extend the same design to NCAAB, NFL, NCAAF, and MLB.

**3. Hierarchical calibration.** Take out-of-sample base predictions from earlier seasons through Dec 26, 2026 ET. Each week, fit a monotone calibration map with separate slopes below and above 85%, shrinking each market and side toward its sport and each sport toward the pooled fit, and score the next week against the current forward recalibration. Report log loss and observed-minus-predicted rates in the 85–88%, 88–92%, and 92–100% bins, calibration of the specific legs the ladder builder would select, and the number of distinct qualifying markets. Require the improvement to hold separately for the morning and afternoon decision times, and log every variant for the multiple-testing correction. Promote only sport-level or pooled versions whose overall log loss improves and whose selected 85–95% legs are no more than 2 percentage points overconfident; this avoids repeating the earlier exploratory result, where the gain came almost entirely from college basketball.

Nothing in this review reads or evaluates holdout outcomes.
