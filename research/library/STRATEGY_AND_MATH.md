# Strategy and math: market efficiency, parlays, bankrolls, calibration, and honest testing

Research date: October 21, 2026. Scope: NFL/NBA/NHL props and game lines; transferable MLB lessons. **No betting edge is established for this app by this document.** Confidence refers to the stated conclusion, not the chance a ticket wins.

Citation convention: `[Sxx]` identifies the complete author/year/title/venue/verified URL in **Sources**. `[Lxx]` identifies inspected repository evidence. `[C]` identifies original, reproducible calculations in this document, using the equations and external methodological sources cited alongside them. Calculated examples are assumptions, not measured sportsbook effects. Dollar stakes are **$10 and $100**, and the simulation starts at **$1,000**; these are explicit choices because the brief's dollar amounts were truncated. All numerical tables labeled `[C]` are computed examples, not externally reported findings.

## Findings that survive scrutiny

| Conclusion | Confidence | What the evidence actually establishes |
|---|---|---|
| Sharp, same-contract, margin-free closing prices are a useful skill benchmark. | High for the benchmark; Medium for transport to props | Buchdahl's soccer evidence supports the relationship between price advantage and returns; it does not certify every prop close. A bettor can also influence a thin close. [S01,S02] |
| A sportsbook need not balance its book. | High | Levitt documents profit-maximizing exposure and bettor-preference shading. This does not imply a profitable automatic contrarian strategy. [S03] |
| Props are plausible research targets, but “props are easier than sides” is not a quantified universal result. | Medium | Practitioner prop studies suggest candidate weaknesses; no matched, current, executable comparison across our sports establishes a universal excess return. [S06,S07,L02,L03] |
| Long parlays multiply both pricing errors and model errors. | High | This follows from joint probability and payout algebra. Positive EV and acceptable bankroll risk are separate tests. [C; S12,S18,S19,S40] |
| Correlation does not create value unless the payout fails to charge for it. | High | Compare the actual quote with the actual joint probability. Positive dependence can increase hit probability while the quoted payout decreases enough to erase the advantage. [C; S14,S40] |
| Calibration matters for probability-based staking and does not guarantee profit. | High | The corrected Walsh–Joshi experiment reports negative average returns under both model-selection methods. An imperfectly calibrated model can still identify some profitable bets; blanket logical necessity would be too strong. [S22,S23] |
| Reusing an inspected holdout does not create fresh confirmation. | High | Local projection and angle studies explicitly disclose reuse, selection, and execution limitations. Multiplicity adjustments cannot repair chronology or unavailable prices. [L02–L05; S30,S32,S33,S34] |

## What the repository already established

Read and build on these files; do not recycle their hypotheses as discoveries:

| Local citation | Inspected evidence | Implication |
|---|---|---|
| L01 | `research/PAPERS_REVIEW.md`; `research/STRATEGY_CONCLUSIONS.md` | Reuse the CLV, consensus, calibration, payout-distribution, and uncertainty framework. Re-check external links and schedules. The earlier review's Moshrefi timing wording conflates game start with game end; its older Dabble payout examples also differ from the live help page. [S08,S16] |
| L02 | `research/NEGATIVE_RESULTS.md`, searched for calibration, CLV, distributions, leakage, and multiple testing | Rejected and unconfirmed tests remain rejected or unconfirmed. A residual relationship on pseudo-lines is not executable profit. |
| L03 | `research/edge_lab/HYPOTHESES.md`, `HYPOTHESES_R2.md`, `HYPOTHESES_GAMES.md`; corresponding `RESULTS.md`, `RESULTS_R2.md`, `RESULTS_GAMES.md` | Preserve preregistration, family definitions, price policy, and rejected/underpowered status. Main-price and best-price sensitivity are different experiments. |
| L04 | `research/projection/RESULTS.md` | Chronological refits and distribution fitting exist, but historical primary blocks are disclosed as non-blind; interpolated median odds need not be executable. |
| L05 | `models/pick_tracking.py:close_for`, `summary`, `paper_review` | Same-capture paired closes, proper scores, event-clustered diagnostics, and forward paper gates exist. `prob_clv` is close no-vig probability minus entry **market** no-vig probability; it is not itself entry-odds EV. |
| L06 | `picks.py:true_prob`, `_decimal`, `rank_legs`, `joint_prob`, `parlay_decimal`, `entry_ev`, `rollover_plan` | Blending, uncertainty-shrunk fractional Kelly, Gaussian latent dependence, payout distributions, and rollover simulations exist. Availability is not evidence of profitable calibration. |

Code usage below means **implementation found**, including research code. It does not mean deployed, enabled, validated, or profitable. “No” means no implementation found by targeted searches over `models/`, `models/projection_v4/`, `models/nhl_r2/`, `models/v2/`, `edge_lab/`, `feeds/`, `recorder/`, and `picks.py`.

## Exact data sources and cost conventions

The factor tables use these data keys. Each expands to the exact source and cost here; there are no implied paid historical datasets. “Free collection” means public requests or local computation without a quoted subscription charge, excluding engineering/storage; it does not promise unlimited access or historical completeness.

| Key | Exact dataset / endpoint / local record | Cost and limitation |
|---|---|---|
| Q | Local `line_snapshot`, immutable raw receipts, and pick settlement records; `recorder/sources.py:Sources.espn_odds`, `feeds/parsers.py:parse`; ESPN `GET /apis/site/v2/sports/{sport}/{league}/scoreboard?dates=YYYYMMDD` and `/summary?event={id}`. A fetched NBA example is [S39]. Direct provider URL builders are `feeds/__init__.py:urls`. | Free collection where accessible; complete past prop ladders, limits, accepted stake, and historical executable quotes are **not** guaranteed. No verified vendor monthly quote found. |
| K | Kalshi `GET /trade-api/v2/markets/trades`; pair with orderbook, market rules, close time, fee/series metadata, and actual fills. [S35] | Public market-data collection; no subscription price stated on cited endpoint. Trading costs are separate and series-dependent. [S10] |
| P | Polymarket CLOB `GET /prices-history`, token identifier and timestamps; combine with live bid/ask/depth, event grouping, resolution and fills. [S36] | Public data endpoint; no subscription price stated there. Do not infer zero trading cost or executable size from a price-history point. |
| H | NHL `GET /v1/gamecenter/{gameId}/boxscore`, including player SOG and TOI; fetched official example [S38]. Strength-state features additionally require play-by-play and shifts, as implemented in `models/nhl_r2/fetch.py:pbp`, `shifts`. | Free box-score collection. No paid monthly tier quoted; availability and timestamp integrity must be measured. |
| F | nflverse `nflreadr::load_player_stats(seasons, summary_level="week")`. [S37] | Open-source/public collection. Player-week outcomes; not a substitute for timestamped prop odds or injury news. |
| M | Local forecast probabilities, outcomes, splits, and trial registry; `models/pick_tracking.py`, `models/projection_v4/`, `models/angles/`, `edge_lab/` | Local computation; no additional data subscription. Evaluate as-of records, not regenerated forecasts with revised data. |
| E | Actual entry slip: accepted total-return multiplier, all hit/miss payouts, fees, cap, void/reboot and correlation rules. Current public schedules [S15,S16]. | Public help pages; stake and platform charges are separate. Entry quote governs; schedule alone cannot price customized picks. |

## Market efficiency and documented weaknesses: factor inventory

The finest **supported** segmentation is below. A role, arena, strength state, spread, weather, or rest bucket not quantified in a cited study must remain “no quantified evidence found”; this topic has no defensible universal adjustment for those buckets.

| Factor | Finest granularity supported | Effect size from sources | Priced by market? + evidence | Exact data / cost | Used in our code? | Confidence |
|---|---|---|---|---|---|---|
| Closing-line efficiency | Soccer result prices, identical selection and contract; pre-close versus close | Study uses **87,960** price pairs and finds a near-linear relationship between closing-price advantage and returns; not a causal estimate for our props. [S01] | **Yes/Partly:** close aggregates information, but efficiency is a hypothesis, not an identity. [S01,S02] | Q; free collection, history incomplete | Yes: `models/pick_tracking.py:close_for`, `summary` | High/Medium |
| Opening versus closing | Opener definition must distinguish first sharp quote from first quote captured | Effect size not quantified in sources for NFL/NBA/NHL prop openers after fees. Early information advantage is not an automatic betting rule. [S01,S02,L03] | **Partly:** repricing is observable; no portable opener premium established | Q; free prospective collection | Partial: receipts/capture times in `recorder/sources.py:Sources.get`; explicit opening-efficiency estimator: No | Medium |
| Limits/capacity | Event × market × time × account | Effect size not quantified in sources; Pinnacle says maximum limits vary and are dynamic. [S41] | **Unknown:** low limits can signal uncertainty but do not quantify mispricing | Q plus accepted-slip maximum stake; no verified monthly historical limits feed | No automatic limit-quality model found | Medium |
| Bettor-preference shading | NFL sides; favorite/underdog and home/away | Historical shading raises bookmaker gross profit margins an estimated **20–30% relative to balancing action**; this is not bettors' ROI or a current portable adjustment. [S03] | **Yes:** part of bookmaker profit optimization | Q; public collection; betting-volume feed not present | No direct bet-volume shading model found | High mechanism; Low current edge |
| Cross-book outlier | Same event, player, threshold, side, rules, and timestamp | Kaunitz et al. document a consensus-outlier strategy and restrictions on successful accounts; effect size not quantified here from abstract-only access. [S04] | **Partly:** outlier opportunities can be corrected or limited | Q; free prospective collection; executable stakes needed | Yes: `edge_lab/r2.py:price`, `forecast`; `feeds/parsers.py:parse` | Medium |
| Favorite–longshot bias | Horse win and compound pools; probability/odds buckets | Historical horse returns: odds **100/1 or longer ≈−61%**, random selection **−23%**, favorites **−5.5%**. Favorites still lose; no universal NFL/NBA/NHL effect size. [S05] | **Partly:** prices reflect bias; fixed de-vig normalization need not recover truth | Q; free collection | Partial: `models/pick_tracking.py:close_for` uses proportional normalization; universal bias correction: No | High historical; Low transfer |
| Props versus sides/totals | NBA points, rebounds, assists, made threes; NFL passing/receiving/rushing | NBA practitioner sample: **807,720** lines across **13** books; no clean matched causal estimate that props are universally less efficient than sides. [S06] | **Unknown:** research target, not demonstrated blanket advantage | Q + M; free collection; proprietary study data unavailable | Yes: `models/v2/nba/modeling.py:evaluate`; `edge_lab/games.py`; no universal prop premium | Medium/Low |
| NBA volatility versus vig | Separately PTS/REB/AST/3PM and book | Weak volatility–vig relationship in practitioner work; effect size not quantified as tradable tail ROI. Absence of such correlation does **not** prove a wrongly shaped distribution. [S06] | **Unknown:** median pricing can coexist with correctly priced tails | Q + M; free collection | Partial: `models/v2/nba/modeling.py:dispersion`; `models/projection_v4/run.py:distribution` | Low edge claim |
| NFL passing-yard unders | Passing yards; historical sample starting in **2020**, reviewed **2022** [S07] | Directional profitable historical aggregate; portable ROI and confidence interval not established from accessible text. Effect size not quantified in sources as a comparable ROI. [S07] | **Partly/Unknown:** retrospective result does not establish current residual | Q + F; free collection | Evaluated as a market: `models/v2/nfl/train_eval.py`; automatic blind-under rule: No | Low current edge |
| NFL RB receiving / WR role | RB receiving; WR depth/route rank; favorite/underdog game script | PFF describes unders and usage misestimation; exact comparable role × odds × script effect size not quantified in accessible text. [S07] | **Partly:** source discusses expectation errors, not a persistent rule | Q + F; free; exact historical routes may need another feed | Partial: `models/projection_v4/run.py:opportunity_table`; no verified PFF-subgroup betting rule | Low |
| NFL low yardage thresholds | Receiving **10–19** yards; rushing **0–9** yards [S07] | Historical directional under result; effect size not quantified as standardized ROI; no extrapolation to adjacent buckets [S07] | **Unknown** current | Q + F; free outcomes; original price sample unavailable | Partial: contract ladders in `edge_lab/r2.py:ladder`; specific bucket rule: No | Low |
| Alternate-line pricing | Same player/stat, every strike; side and push rules; sport and period separately | Main-line quote plus a distribution yields alternate probabilities; a main median alone does not identify variance/skew/tails. No quantified universal tail edge. [S13,C] | **Partly:** derivation tools explicitly translate a main quote; book-specific algorithms are proprietary [S13] | Q exact ladders + M; free collection | Yes: `edge_lab/r2.py:ladder`; `models/v2/nba/modeling.py:sf` | High math; Low inefficiency |
| Same-game dependence | Same player, teammates, opponents; shared minutes/TOI/script/news | Effect size not quantified universally; actual joint quote and conditional outcome distribution required [S14,S40] | **Yes/Partly:** books adjust payouts; a universal “correlation tax” percentage is unsupported [S14] | Q + E + H/F; free collection; exact quote required | Yes: `picks.py:_correlation`, `joint_prob`, `parlay_decimal`, `entry_ev` | High mechanism |
| Kalshi maker/taker bias | Execution side × price bucket × event horizon | Authors document favorite–longshot and maker/taker return differences; not a free arbitrage and not a prop-specific estimate. [S09] | **Partly:** bid/ask, adverse selection and fees explain part of the observed return | K; public data; trading fees [S10] | Partial: `picks.py:_decimal`; maker execution/adverse-selection model: No | Medium |
| Kalshi end-of-game calibration | TTE buckets **[0,10), [10,30), [30,90), [90,240), [240,∞)** minutes [S08] | Middle buckets near calibrated; sharp distortion nearest expiry. **Expiry is game-end trading close, not tip-off/puck drop.** [S08] | **Partly:** conditional distortion reported; not a verified net execution strategy | K; public data + fees | No TTE-specific recalibrator found | Medium preprint |
| Kalshi cross-game combo markup | Each leg TTE **30–240 min**; leg counts separately [S08] | Median execution-price / leg-product: **2: .991; 3: .995; 4: .999; 5: 1.005; 6: 1.013; 7: 1.037; 8: 1.066; 9: 1.105; 10: 1.223; 11: 1.305**. Last cells have **57/12** observations at **10/11** legs. [S08, Table I] | **Yes:** observed markup; asynchronous last trades are not executable simultaneous asks | K + E; fees additional | Partial: `picks.py:parlay_decimal` accepts combo quote; measured markup model: No | Medium; Low sparse tails |
| Kalshi fee drag | Series multiplier, maker/taker, order size, actual rounding | General taker **0.07·M·C·P(1−P)**; maker coefficient **0.0175**, maker default multiplier **0**, taker default **1**. [S10] | **Yes:** explicit fee schedule, not probability distortion | K + E; fee schedule [S10] | Partial: `picks.py:_decimal` hardcodes unrounded general taker formula; no full series/maker treatment there | High |
| Polymarket FLB | Trade-weighted versus contract/event-weighted; domain; tails | Below **$0.10** purchases lose **19.3¢/$**; at least **$0.90** earn **0.83¢/$**. Equal-contract versus parent-event longshot returns change from **−6.3¢/$** to **+4.1¢/$**; two-sided pattern absent in Sports. Abstract only. [S11] | **Partly:** weighting/domain matters; pooled crypto/politics result is not a sports edge | P; public data, actual fees and fills additional | No Polymarket-specific model found | Medium descriptive; Low sports edge |
| Pick'em schedule / caps / voids | Platform × state/product × accepted entry × stake × hit count | See calculated schedule tables below. Public payouts are conditional; correlated entries can change them. [S15,S16,C] | **Yes:** payout schedule and entry conditions are the price | E; public pages, paid stake | Yes: `picks.py:load_dabble_payouts`, `entry_ev`; table freshness must be audited | High math; Medium schedule applicability |

**Closing-line calculation [High].** For identical binary contracts, write entry decimal return `d`, closing fair probability `p_c`, and closing fair decimal `d_c=1/p_c`. Then `CLV_EV = d*p_c−1 = d/d_c−1`. With an assumed entry **2.10** and fair close **2.00**, the proxy is **+5%**. If close probability is wrong, this is not true EV. For two quoted sides, proportional no-vig is `q_i / Σq_i`; it is a convention, not proof of unbiasedness. Never compare an over at a different threshold without translating the full distribution. Store both price CLV and line movement. [C; S01,S02,S40; L05]

**A correction to the earlier review [High].** Buchdahl's article explicitly says its plotted odds ratios did **not** remove Pinnacle's margin. It reports slope approximately **1.00** and an offset between predicted and observed yields due to that margin. This supports a strong relationship, not literal equality between a raw quoted-odds ratio and true expected return. Use margin-free probabilities for the practical EV proxy above. [S01]

**Opening lines [Medium].** More subsequent information makes a close a useful benchmark, but the first quote seen by our recorder is not necessarily a market opener. News can invalidate an early estimate; late information unavailable at entry cannot be a backtest feature. Measure executable opener-to-close changes by book and market before claiming a timing edge. [S01,S02,L03,L04]

**Alt-line inference [High math; Low universal edge].** For integer count `X`, over threshold `t` has `p=1−F(floor(t))`. For a continuous margin, use a fitted conditional CDF; for key-number sports, retain point masses. A quote at the median fixes neither variance nor shape. One coherent pricing workflow is: fit a sport/stat distribution to historical residuals and main-line information; integrate at every alternate strike; apply side-specific margin and limits. This is a mathematical construction consistent with derivative calculators, **not a verified description of every bookmaker's internal engine**. Thin tails may be wrong in either direction. Fit separate count families and validate the exact thresholds; do not infer tail mispricing from CV versus vig alone. [C; S06,S13,S26–S28]

### Prediction-market fees versus sportsbook vig: a like-for-like example

For a Kalshi contract paying **$1**, buy price `P`, and per-contract fee `f`, expected profit is `p−P−f`, return on cash spent is `p/(P+f)−1`, and break-even is `p=P+f`. The general fee coefficient is **0.07**, not a flat **7%** of stake. With the schedule's **100-contract** order examples and default taker multiplier, the following calculations divide the quoted total fee by the contract count. They exclude spread, slippage and additional intermediary charges. [C; S10]

| Contract price P | Schedule fee for 100 contracts | Per-contract all-in cost / p break-even | ROI if true p equals P |
|---|---|---|---|
| $0.10 | $0.63 | $0.1063 / 10.63% | −5.9266% |
| $0.30 | $1.47 | $0.3147 / 31.47% | −4.6711% |
| $0.50 | $1.75 | $0.5175 / 51.75% | −3.3816% |
| $0.70 | $1.47 | $0.7147 / 71.47% | −2.0568% |
| $0.90 | $0.63 | $0.9063 / 90.63% | −0.6951% |

Every value is `[C; S10]`. At the assumed true **50%** probability, the middle example's expected loss on cash is **3.3816%**, versus **4.5455%** for a **−110** sportsbook wager. This comparison is conditional on identical settlement exposure and those actual prices; it is not a finding that prediction markets are universally cheaper. The fee is **1.75¢ per contract**, **3.5% of the quoted 50¢ price**, and a different percentage of all-in cash. Small-order rounding, series multipliers and wider asks can change the comparison. Use actual fee quotes because the PDF's rounding wording and example table are not completely transparent about precision. [C; S10]

## Parlay math and the price of a high hit rate

All calculations in this section are `[C]`, elementary probability applied to the parlay framework in [S12,S40]. Assume settled win/loss legs, independent unless stated, decimal returns including the stake, no caps/fees/promos/voids, and actual executable product pricing. Let true leg probability be `p_i`, decimal return `d_i`, joint hit probability `J`, total return `D` and stake `s`:

```text
D = product(d_i)                 only when the quote really pays the product
J = product(p_i)                 only under independence
EV_dollars = s*(J*D - 1)
effective_expected_loss = 1 - J*D
if every p_i*d_i = 1-h:         expected return fraction = (1-h)^n
                               effective loss = 1-(1-h)^n
```

Here `h` is an **expected loss fraction on each stake under true p**, not raw overround. At symmetric **−110**, `d=21/11`, true `p=.5` implies `h=1/22=4.5455%`; raw two-way overround is **4.7619%**. Confusing these produces the wrong compounded hold. [C; S12]

### Compounded hold tables

The alternate prices below are **illustrative heavily juiced quotes, not an empirically established “typical” schedule**. Prices alone do not determine hold: each assumed true probability is stated. Every cell is `[C; S12]`.

| Legs | −110; true p=.50 | −350; true p=.75 | −500; true p=.80 | −650; true p=.85 |
| --- | --- | --- | --- | --- |
| 2 | 8.88% | 7.02% | 7.84% | 3.81% |
| 4 | 16.98% | 13.54% | 15.07% | 7.47% |
| 6 | 24.36% | 19.60% | 21.72% | 11.00% |
| 10 | 37.20% | 30.49% | 33.52% | 17.65% |
| 12 | 42.78% | 35.36% | 38.73% | 20.79% |
| 16 | 52.49% | 44.12% | 47.96% | 26.71% |

At a true leg success rate **.80**, a **−400** leg is fair, whereas **−500** has expected return **.96** per dollar. A long chain of “safe” favorites can therefore be expensive. A more negative American price does not automatically mean greater hold; compare `p*d`. [C; S12]

### How much edge is required?

With `D=A*d^n`, where `A` is a total payout adjustment, equal independent legs break even at `p_BE=1/(d*A^(1/n))`. Without an extra adjustment, per-leg break-even is **52.381% at −110 regardless of leg count**. Any strictly positive per-leg net edge gives positive product EV; there is no additional mathematical minimum merely because there are more legs. Statistical confidence and tolerable variance are the difficult parts. [C; S12]

| Legs | p BE at −110; A=1 | Per-leg return lift to offset A=.90 | Ticket ROI at +2%/leg; A=1 | Expected profit $10 | Expected profit $100 |
| --- | --- | --- | --- | --- | --- |
| 10 | 52.381% | 1.0592% | 21.8994% | $2.19 | $21.90 |
| 12 | 52.381% | 0.8819% | 26.8242% | $2.68 | $26.82 |
| 16 | 52.381% | 0.6607% | 37.2786% | $3.73 | $37.28 |

In that table, “+2% edge” means **2% expected ROI per leg at the offered odds**, so `p*d=1.02`; it does not mean a probability increase of two percentage points. At **−110**, this requires `p=53.4286%`, an increase of **1.0476 percentage points** over break-even. A total payout haircut of **10%** requires an extra per-leg return advantage `(.9)^(-1/n)−1`; use the actual haircut, not a guessed standard tax. [C; S12]

**Dollar example [High math].** Suppose **12** independent legs have true `p=.816` and each pays fair-baseline `.80` odds, `d=1.25`. Then `J=.816^12≈.087153`, `D=1.25^12≈14.551915`, and ROI is **26.8242%**. A **$10** ticket wins net **$135.52** or loses **$10**, with expectation **+$2.68**; a **$100** ticket wins net **$1,355.19** or loses **$100**, with expectation **+$26.82**. These are assumed edges, not observed app performance. [C; S12,S18]

**Fragility [High math].** If actual leg probabilities are instead **.80**, that ticket is fair; if **.78**, its expected return is `(.78/.80)^12`, ROI approximately **−26.20%**. Shared model bias repeats across legs. Independence of game results does not make probability-estimation errors independent. [C; S12,S19]

### Correlation, Fréchet bounds, copulas, and the SGP “tax”

For arbitrary Bernoulli legs, `max(0,Σp_i−(n−1)) ≤ J ≤ min(p_i)` (intersection/Fréchet bounds). Thus identical **.80** marginals across **10** legs permit `J` anywhere from **0 to .80**, while independence gives **.107374**. Marginals do not price a parlay. For a pair, `P(A∩B)=p_A*p_B+rho_Bernoulli*sqrt(p_A(1−p_A)p_B(1−p_B))`; feasible correlations are restricted by the marginals. [C; S40]

Gaussian copula: draw `Z~N(0,R)` and let leg `i` win when `Z_i≤Phi^-1(p_i)`. Estimate `J` from joint simulations or the multivariate normal CDF. Latent normal correlation is **not** raw outcome correlation. The matrix must be positive semidefinite; a Gaussian copula does not generally capture asymptotic tail dependence. It can miss shared injury, overtime, pace, weather or rotation shocks. Sport-level generative simulation is preferable when these mechanisms are observable. [S40; L06]

Illustrative pair: `p_A=p_B=.60`, independent `J=.36`, Bernoulli correlation **.25** gives `J=.42`. Fair decimal return drops from **2.777778** to **2.380952**. If the actual SGP quote is **2.10**, its expected loss is `1−.42*2.10=11.8%`. The reduction from an independent payout includes a legitimate correlation correction; only the residual discount relative to fair joint pricing is margin. There is no universal SGP tax percentage supported here. [C; S14,S40]

Code audit: `picks.py:joint_prob` uses latent Gaussian thresholds and shrinks invalid matrices toward independence. It reports sampling error, not parameter uncertainty. `parlay_decimal` can multiply single-leg prices while setting `sgp_price_unknown`; **a flagged product is not an executable SGP quote**. `_decimal` omits series-specific Kalshi multipliers, maker distinctions and exact order rounding. These limitations must be accounted for when interpreting outputs; no code was changed. [L06,S10,S40]

## Pick'em: exact payouts, break-even, and the cap

For an all-hit-only total-return multiplier `M`, equal independent legs require `p=M^(-1/n)`. For a hedge/flex schedule `M_k` paid when exactly `k` legs miss, expected return is `Σ_k C(n,k)*(1−p)^k*p^(n−k)*M_k`; solve this equal to **1**. Unequal legs require the Poisson-binomial miss distribution, not a binomial with the average hit rate. Correlated legs require the full joint miss-count distribution. [C; S15,S16,S40]

The live Dabble schedule differs from the older secondary table in `PAPERS_REVIEW.md`. PrizePicks' current page distinguishes **leaderboard wins** from **minimum guarantees**; the calculations below use its stated minimum-guarantee schedules, not leaderboard ranking probabilities. Exact in-app terms, discounted picks and correlated adjustments govern. [S15,S16]

| Entry | Legs | Total-return multipliers by misses, beginning at no misses | Independent equal-p break-even | Input source; all roots C |
| --- | --- | --- | --- | --- |
| Dabble All-In | 2 | 3× | 57.7350% | S16 |
| Dabble All-In | 3 | 6× | 55.0321% | S16 |
| Dabble All-In | 4 | 10× | 56.2341% | S16 |
| Dabble All-In | 5 | 20× | 54.9280% | S16 |
| Dabble All-In | 6 | 40× | 54.0742% | S16 |
| Dabble All-In | 7 | 80× | 53.4724% | S16 |
| Dabble All-In | 8 | 150× | 53.4550% | S16 |
| Dabble All-In | 9 | 275× | 53.5751% | S16 |
| Dabble All-In | 10 | 500× | 53.7159% | S16 |
| Dabble All-In | 11 | 1000× | 53.3670% | S16 |
| Dabble All-In | 12 | 1500× | 54.3658% | S16 |
| PrizePicks minimum Power | 2 | 3× | 57.7350% | S15 |
| PrizePicks minimum Power | 3 | 6× | 55.0321% | S15 |
| PrizePicks minimum Power | 4 | 10× | 56.2341% | S15 |
| PrizePicks minimum Power | 5 | 20× | 54.9280% | S15 |
| PrizePicks minimum Power | 6 | 37.5× | 54.6590% | S15 |
| Dabble Hedge | 3 | 2.5 / 1.25 | 57.4281% | S16 |
| Dabble Hedge | 4 | 5 / 1.5 | 56.8902% | S16 |
| Dabble Hedge | 5 | 10 / 1.5 / 0.4 | 55.8287% | S16 |
| Dabble Hedge | 6 | 25 / 1.5 / 0.4 | 54.9239% | S16 |
| Dabble Hedge | 7 | 35 / 2.5 / 1 | 55.3578% | S16 |
| Dabble Hedge | 8 | 50 / 5 / 1.5 | 55.6631% | S16 |
| Dabble Hedge | 9 | 50 / 10 / 2 / 0.4 | 56.1520% | S16 |
| Dabble Hedge | 10 | 75 / 15 / 4 / 0.4 | 56.0581% | S16 |
| Dabble Hedge | 11 | 125 / 20 / 5 / 1 | 56.5163% | S16 |
| Dabble Hedge | 12 | 250 / 40 / 7.5 / 1 | 56.0698% | S16 |
| Dabble Hedge | 13 | 500 / 100 / 25 / 3 / 0.5 | 52.7617% | S16 |
| Dabble Hedge | 14 | 1000 / 100 / 25 / 5 / 1.5 / 0.5 | 53.3838% | S16 |
| Dabble Hedge | 15 | 2500 / 200 / 50 / 5 / 2 / 0.5 | 53.1039% | S16 |
| Dabble Hedge | 16 | 10000 / 250 / 20 / 8 / 3 / 1 / 0.5 | 52.9160% | S16 |
| PrizePicks minimum Flex | 2 | 2 / 0.5 | 61.8034% | S15 |
| PrizePicks minimum Flex | 3 | 3 / 1 | 57.7350% | S15 |
| PrizePicks minimum Flex | 4 | 6 / 1.5 | 55.0321% | S15 |
| PrizePicks minimum Flex | 5 | 10 / 2 / 0.4 | 54.2525% | S15 |
| PrizePicks minimum Flex | 6 | 25 / 2 / 0.4 | 54.2060% | S15 |
| Dabble Hedge; conditional cap at $10 | 16 | 5000.0 / 250.0 / 20.0 / 8.0 / 3.0 / 1.0 / 0.5 | 53.9603% | C; cap unverified |
| Dabble Hedge; conditional cap at $100 | 16 | 500.0 / 250.0 / 20.0 / 8.0 / 3.0 / 1.0 / 0.5 | 55.5059% | C; cap unverified |

**Cap sensitivity [High math; conditional rule].** The repository applies a **$50,000** Dabble cap, and the earlier strategy review attributes that to the rules. The rules URL could not be re-opened successfully in this run, so this document does **not** independently verify the cap as current official policy. Treat the following as an explicitly conditional example: if the actual slip caps returns at **$50,000**, a stated **10,000×** top tier has effective multiplier **5,000× at $10**, **500× at $100**, and its full multiplier only at stakes at most **$5**. Recompute every payout tier as `min(s*M_k,cap)/s`; do not truncate only the headline EV after calculation. [C; S16; L01,L06]

For the published **16-pick Hedge** schedule, the table includes both uncapped and those conditional capped cases. No public **16-pick All-In** schedule was found on the cited Dabble page; do not invent one. A largest payout is not a best growth rate. [C; S16,S19]

## Bankroll math, ticket variance, and simulations actually run

| Factor | Finest granularity | Effect size / calculation | Priced by market? + evidence | Exact data / cost | Used in code? | Confidence |
|---|---|---|---|---|---|---|
| Compounded hold | Actual leg prices and true probabilities, actual total-return quote | `1−product(p_i*d_i)` under independence and product pricing; numerical table above [C; S12] | **Yes:** contained in payout; actual hold requires true joint probability | Q + E; free collection | Yes: `picks.py:parlay_decimal`, `entry_ev` | High math |
| Correlation and tail dependence | Shared player/game/state; latent versus outcome correlation; whole portfolio | Fréchet range and joint calculations above; no universal correlation adjustment [C; S40] | **Partly:** SGP quote can price within-ticket dependence; cross-ticket exposure remains | Q + H/F + M; free | Yes: `picks.py:joint_prob`; portfolio-wide expected-utility optimizer: No | High math; Medium fitted dependence |
| Full Kelly | Exact binary ticket payout and calibrated joint probability | `(J*D−1)/(D−1)`; dollar examples below [C; S18] | **No:** the market does not choose a bettor's bankroll exposure; utility assumptions are personal | E + M; local/free | Single-leg sizing: `picks.py:rank_legs`; entry log growth: `entry_ev` | High conditional math |
| Fractional Kelly / uncertainty | Per ticket and overlapping portfolio; probability uncertainty | Exposure reduced by chosen fraction; no universally optimal fraction under misspecification [S19] | **Unknown:** uncertainty may be in price, not necessarily our estimate | M; local/free | Yes: `picks.py:uncertainty_components`, `rank_legs` | High method |
| Variance / droughts | Stake × joint probability × actual payout; all-hit versus hedge | `s²D²J(1−J)` and independent drought `(1−J)^N`; tables below [C; S40] | **Yes/Partly:** payout determines payoff dispersion; market does not determine tolerance | E + M; local/free | `picks.py:entry_ev` returns payout distribution; `rollover_plan` simulates sequences | High math |
| Practical ruin / drawdown | Fixed dollars versus fixed fraction; actual minimum stake and stop rule | Simulated below; effect sizes are scenario-specific, not app performance [C; S18,S19] | **No:** bankroll path is a bettor-level consequence | M + E; local/free | Partial: `picks.py:rollover_plan`; exact fixed-dollar experiment below is original research | High conditional math |
| Payout truncation | Stake × every miss-count tier × actual cap | Replace each return multiplier by `min(s*M_k,cap)/s`; conditional examples above [C] | **Yes:** actual cap is part of the price; current cap unverified here | E; public schedule; slip required | Yes: `picks.py:entry_ev` applies a cap | High math; Low current cap verification |

### Kelly derivation and fractional Kelly

For a binary ticket with net odds `b=D−1`, known joint hit probability `J` and bankroll fraction `f`, expected log growth is `g(f)=J*log(1+bf)+(1−J)*log(1−f)`. Differentiate, set `g'=0`, and use concavity to obtain `f*=(J*D−1)/(D−1)`, floored at **0** for a long-only bettor. This assumes a repeatedly available price, known probabilities, and the entire portfolio accounted for. [C; S18,S19]

Fractional Kelly uses `c*f*`, with `0<c<1`. It sacrifices model-implied growth to reduce exposure; it does not turn a negative edge positive. Uncertainty should shrink `J` or the bet allocation, and repeated shared exposures should be optimized jointly. In local code, `rank_legs` uses an uncertainty-shrunk quarter-Kelly calculation; this is a staking implementation, not proof the input edge is real. [S19; L06]

For the **12-leg .816** example above and **$1,000** bankroll, full Kelly is approximately **$19.79**, quarter Kelly **$4.95**. At the same per-leg ROI but **.75** fair-baseline legs, a **16-leg** ticket's full Kelly is approximately **$3.77**, quarter Kelly **$0.94**. The ticket can have higher percentage EV while its correct stake becomes smaller. [C; S18,S19]

### Exact variance and zero-hit probability

Net ticket profit is `X=s*(D*I−1)`, `I~Bernoulli(J)`. Therefore `E[X]=s*(JD−1)`, `Var(X)=s²*D²*J*(1−J)`, `SD(X)=s*D*sqrt(J*(1−J))`. For independent tickets, `P(no all-hit wins in N)=(1−J)^N`, and fixed-stake cumulative SD without stopping is `sqrt(N)*SD(X)`. Ticket overlap invalidates that last independence simplification. A losing hedge ticket may still return money, so use its full payout distribution instead. [C; S18,S40]

The following fair-baseline table assumes each leg pays `1/q`, with true per-leg probability either `q` or `1.02*q`. The latter is a **relative lift giving +2% per-leg ROI**. These are favorable controlled scenarios with no sportsbook margin, payout cuts, fees or overlap. SD is in dollars for a **$10** ticket; multiply by **10** for a **$100** ticket and by **100** for its variance. [C; S18,S40]

| q | Legs | Per-leg ROI | D | J | Variance $² at $10 | SD $10 | SD $100 | Zero wins in 100 | Zero wins in 1000 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.75 | 10 | 0% | 17.7577 | 5.6314% | 1675.77 | $40.94 | $409.36 | 0.30393% | 6.7257e-24% |
| 0.75 | 10 | 2% | 17.7577 | 6.8646% | 2016.06 | $44.90 | $449.01 | 0.081561% | 1.3027e-29% |
| 0.75 | 12 | 0% | 31.5693 | 3.1676% | 3056.93 | $55.29 | $552.90 | 3.9999% | 1.0484e-12% |
| 0.75 | 12 | 2% | 31.5693 | 4.0173% | 3842.91 | $61.99 | $619.91 | 1.6569% | 1.559e-16% |
| 0.75 | 16 | 0% | 99.7746 | 1.0023% | 9877.46 | $99.39 | $993.85 | 36.52% | 0.0042197% |
| 0.75 | 16 | 2% | 99.7746 | 1.3759% | 13508.45 | $116.23 | $1162.26 | 25.021% | 9.6185e-05% |
| 0.80 | 10 | 0% | 9.3132 | 10.7374% | 831.32 | $28.83 | $288.33 | 0.0011667% | 4.6714e-48% |
| 0.80 | 10 | 2% | 9.3132 | 13.0889% | 986.68 | $31.41 | $314.11 | 8.0825e-05% | 1.1898e-59% |
| 0.80 | 12 | 0% | 14.5519 | 6.8719% | 1355.19 | $36.81 | $368.13 | 0.080919% | 1.2037e-29% |
| 0.80 | 12 | 2% | 14.5519 | 8.7153% | 1684.69 | $41.04 | $410.45 | 0.01096% | 2.5005e-38% |
| 0.80 | 16 | 0% | 35.5271 | 2.8147% | 3452.71 | $58.76 | $587.60 | 5.7549% | 3.9843e-11% |
| 0.80 | 16 | 2% | 35.5271 | 3.8640% | 4688.66 | $68.47 | $684.74 | 1.9435% | 7.6883e-16% |
| 0.85 | 10 | 0% | 5.0794 | 19.6874% | 407.94 | $20.20 | $201.97 | 3.0085e-08% | 6.0739e-94% |
| 0.85 | 10 | 2% | 5.0794 | 23.9989% | 470.58 | $21.69 | $216.93 | 1.2078e-10% | 6.6068e-118% |
| 0.85 | 12 | 0% | 7.0303 | 14.2242% | 603.03 | $24.56 | $245.57 | 2.1702e-05% | 2.3169e-65% |
| 0.85 | 12 | 2% | 7.0303 | 18.0397% | 730.77 | $27.03 | $270.33 | 2.2928e-07% | 4.0139e-85% |
| 0.85 | 16 | 0% | 13.4678 | 7.4251% | 1246.78 | $35.31 | $353.10 | 0.044599% | 3.1132e-32% |
| 0.85 | 16 | 2% | 13.4678 | 10.1931% | 1660.39 | $40.75 | $407.48 | 0.0021428% | 2.0407e-45% |

### Monte Carlo design

Actual Python/NumPy execution, not an invented simulation: **20,000 paths per scenario**, seed **20261021**, **1,000 scheduled tickets per path**, initial bankroll **<redacted>**, fixed stake **$10**. Within and across tickets, results are independent; every scenario resets the seed for comparable random draws. Stop permanently when bankroll falls below **$10**; no deposits, borrowing, or reduced stakes. “Ruin” is this practical inability to fund the next ticket, not a proof of infinite-horizon mathematical ruin. Peak-to-trough drawdown includes starting capital. All settings and outputs are original calculations `[C]` using Bernoulli payoffs and bankroll accounting [S18,S19].

A path stopped before the horizon places fewer tickets, so mean ending bankroll is **not** `1000+1000*10*ROI`. No fees, margin, input-probability uncertainty, shared-leg exposure, bet limits or payout caps are modeled. Real portfolios can be worse. MC event-frequency standard error is at most approximately **0.354 percentage points** with these paths; rounded zero means no occurrences in this finite run, not impossible. [C; S18,S19,S40]

| q | Legs | Per-leg ROI | Mean end | Median end | 5th / 95th percentile end | Ruin | DD at least 50% | Median max DD |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.75 | 10 | 0% | $992.28 | $589.17 | $0.93 / $3,075.25 | 43.910% | 85.095% | 90.57% |
| 0.75 | 10 | 2% | $3,071.85 | $3,075.25 | $5.77 / $5,561.34 | 8.055% | 44.470% | 46.51% |
| 0.75 | 12 | 0% | $995.33 | $8.46 | $1.09 / $3,943.41 | 56.460% | 90.820% | 99.33% |
| 0.75 | 12 | 2% | $3,347.90 | $3,627.72 | $2.62 / $7,100.34 | 18.100% | 61.855% | 58.74% |
| 0.75 | 16 | 0% | $973.41 | $5.49 | $0.00 / $5,966.18 | 76.085% | 96.180% | 99.79% |
| 0.75 | 16 | 2% | $3,346.88 | $1,975.20 | $0.00 / $10,954.91 | 48.040% | 84.280% | 96.00% |
| 0.80 | 10 | 0% | $997.15 | $965.15 | $1.93 / $2,455.27 | 26.650% | 73.380% | 70.93% |
| 0.80 | 10 | 2% | $3,172.68 | $3,200.33 | $1,523.95 / $4,788.23 | 0.710% | 14.505% | 30.28% |
| 0.80 | 12 | 0% | $994.60 | $749.78 | $1.42 / $2,932.57 | 38.710% | 81.865% | 84.31% |
| 0.80 | 12 | 2% | $3,625.90 | $3,660.17 | $1,331.86 / $5,842.95 | 2.635% | 26.250% | 36.76% |
| 0.80 | 16 | 0% | $1,003.08 | $6.90 | $0.00 / $4,145.04 | 58.465% | 91.545% | 99.47% |
| 0.80 | 16 | 2% | $4,353.06 | $4,500.31 | $1.63 / $8,408.30 | 13.700% | 54.620% | 53.11% |
| 0.85 | 10 | 0% | $993.61 | $1,006.38 | $4.62 / $2,024.80 | 11.450% | 56.530% | 54.49% |
| 0.85 | 10 | 2% | $3,185.07 | $3,190.51 | $2,073.05 / $4,307.98 | 0.000% | 1.145% | 18.76% |
| 0.85 | 12 | 0% | $996.09 | $983.00 | $3.02 / $2,318.76 | 19.760% | 66.595% | 62.91% |
| 0.85 | 12 | 2% | $3,671.62 | $3,654.51 | $2,318.76 / $5,060.57 | 0.025% | 2.845% | 21.55% |
| 0.85 | 16 | 0% | $992.42 | $831.51 | $1.46 / $2,851.68 | 37.070% | 80.815% | 81.99% |
| 0.85 | 16 | 2% | $4,707.34 | $4,737.17 | $2,582.32 / $6,892.02 | 0.435% | 11.720% | 28.26% |

**Interpretation [High conditional math; Low real-world extrapolation].** Even with an assumed genuine edge, long tickets can go broke before their rare wins arrive. Without an edge, a fair expected bankroll coexists with frequent practical ruin because the distribution is skewed. This is why expected dollars alone are insufficient. The simulation's edge scenario deliberately grants accurate probabilities; it does not validate them. [C; S18,S19]

Fractional bankroll betting with `f<1` and positive initial wealth cannot hit exactly zero in a finite sequence of idealized win/loss updates, but can fall below any practical minimum. Fixed-dollar betting can exhaust cash. Classical even-money gambler's-ruin formulas do not apply unchanged to asymmetric, capped, variable-odds parlays. Use the actual payout distribution and stopping rule. [C; S18,S19]

### Reproduction code

This is the core simulation executed for the preceding table. It needs NumPy and reproduces scenario order and quantiles; it writes no files. Formula tables use the equations shown above and SciPy's documented distributions. [C; S26,S27]

```python
import numpy as np

for q in (.75, .80, .85):
    for n in (10, 12, 16):
        for edge in (0., .02):
            rng = np.random.default_rng(20261021)
            D, J = q**(-n), (q*(1+edge))**n
            bank = np.full(20000, 1000.)
            peak, max_dd = bank.copy(), np.zeros(20000)
            for _ in range(1000):
                active = bank >= 10
                bank += active*10*(D*(rng.random(20000) < J)-1)
                peak = np.maximum(peak, bank)
                max_dd = np.maximum(max_dd, 1-bank/peak)
            print(q, n, edge, bank.mean(),
                  np.quantile(bank, [.50, .05, .95]),
                  np.mean(bank < 10), np.mean(max_dd >= .5),
                  np.median(max_dd))
```

## Calibration, updating, and count distributions

### Calibration and shrinkage factor inventory

| Factor | Finest granularity | Effect size / mathematical effect | Priced by market? + evidence | Exact data / cost | Used in code? | Confidence |
|---|---|---|---|---|---|---|
| Reliability | Sport × stat × threshold × forecast horizon × probability range; role only with enough independent events | Ideal `E[Y\|p]=p`; no universal subgroup calibration benefit quantified [S20,S21] | **Unknown:** market also needs conditional calibration [S08,S11] | M + Q; local/free | Yes: `models/pick_tracking.py:summary`; `edge_lab/r2.py:scores` | High |
| Brier and log loss | Proper scores at exact contract; count log score for full PMF | Formula below; no automatic ROI conversion [S20] | **Partly:** evaluates market and model, not a priced handicap | M; local/free | Yes: `models/v2/nba/modeling.py:evaluate`; `models/v2/nhl/core.py:evaluate` | High |
| Platt versus isotonic | Time-held-out recalibration; per stat/family if support allows | Platt sigmoid is low-dimensional; isotonic is monotone and flexible but can overfit sparse samples; no portable ROI lift [S21] | **Unknown** | M; local/free | Yes: `models/v2/nhl/core.py` imports isotonic; `models/nhl_r2/run.py:calibrate`; `edge_lab/r2.py:ladder` also uses isotonic for ladder coherence, a different task | High method |
| Corrected calibration study | NBA model selection by accuracy versus calibration | Corrected average ROI **−9.77% vs −26.78%**; best **+23.13% vs +10.9%**, respectively calibration/accuracy. Original averages **+34.69% vs −35.17%** are superseded. [S22,S23] | **Unknown:** one experimental comparison, not proof of market inefficiency | M + Q; local/free; original experimental odds differ | Proper-score selection exists; exact study replication: No | High correction; Low transport |
| Empirical Bayes | Player rate × exposure × exchangeable role/position pool | Pool noisy estimates toward a learned group mean; no universal sports ROI effect size [S24] | **Partly/Unknown:** books may also pool; residual must be tested | H/F/M; free collection | Yes: `models/projection_v4/fit.py:walkforward` computes the empirical-Bayes rate | High method |
| Padding | Separate shooting/conversion/rate statistics; fit prior strength on earlier data | `(made+pad*league_rate)/(attempts+pad)`; no fixed all-stat pad supported [S25] | **Unknown** incremental price edge | H/F/M; free collection | Yes: `models/v2/nba/train_eval.py` documents league shrinkage; `picks.py:true_prob` blends probabilities, which is different | High method |
| Beta-binomial updating | Binomial success per opportunity; player and role pool | Posterior and predictive equations below; predictive variance includes parameter uncertainty [C; S24] | **Unknown** | H/F/M; free collection; reconstruct attempts where needed | No explicit beta-binomial predictive implementation found in searched Python | High math |
| Poisson count | NHL SOG/goals; NBA count markets checked individually | Mean=variance; worked SOG threshold below [S26,C] | **Unknown:** a model family is not evidence of mispricing | H + Q; free collection | Yes: `models/v2/nhl/core.py:probs`; `models/v2/nba/modeling.py:sf` | High math |
| Negative binomial | Same player/stat/threshold, exposure and role; dispersion fitted on earlier residuals | `Var=mu+mu²/r`; can change either side of a given line [S27,C] | **Partly/Unknown:** source of distributional difference, not proven net edge | H + Q + M; free collection | Yes: `models/v2/nba/modeling.py:dispersion`; `models/projection_v4/run.py:distribution` | High math |
| Zero inflation | Structural inactive/no-opportunity state versus count process; platform DNP rules | `P(0)=pi+(1−pi)*P_count(0)`; sporting effect size not quantified in sources [C; S26,S27] | **Unknown:** non-participation may void rather than lose | H/F + E; free collection | No explicit zero-inflated family found | Medium model choice |
| COM-Poisson | Stat × role × opportunity; especially demonstrated underdispersion | Can represent under- and overdispersion; no role/stat-specific betting effect quantified here [S28] | **Unknown** | H/F/M; free collection | No COM-Poisson implementation found | High distribution; Low edge |

**Reliability [High].** Plot mean forecast probability against observed hit rate with independent-event uncertainty bars and bin counts; retain separate near-threshold/longshot strata and forecast horizons. Brier is `mean((p−y)^2)` for this binary convention; log loss is `−mean(y log p+(1−y)log(1−p))`. Smaller is better. A constant base-rate forecast can be calibrated but uninformative; sharpness and discrimination matter too. ECE depends on binning, so it is a diagnostic rather than the sole selection objective. Score **all** eligible contracts and separately the selected betting subset. [S20,S21; L05]

Platt recalibration can be written `p_cal=logistic(a+b*logit(p))`; isotonic learns a monotone mapping. Fit the calibrator on predictions made out of sample using only earlier observations. Recalibrating on the betting test sample leaks outcomes. Also distinguish reliability calibration from enforcing monotonically decreasing over probabilities along an alt ladder. [S21; L03,L04]

**Correction [High].** Walsh–Joshi's corrigendum attributes the changed results to feature-engineering errors. Its corrected eighth-Kelly examples also lost money. The evidence supports evaluating calibration, not marketing a profit guarantee or choosing a fractional Kelly coefficient from the original headline. [S23]

**Bayesian update [High math].** If player conversion probability `theta~Beta(a,b)` and observed successes are `k` in `m` opportunities, posterior is `Beta(a+k,b+m−k)`, posterior mean `(a+k)/(a+b+m)`. With prior mean `mu0` and strength `w=a+b`, this is `(k+w*mu0)/(m+w)`. For future opportunities `T`, predictive successes are beta-binomial with mean `T*A/(A+B)` and variance `T*A*B*(A+B+T)/((A+B)^2*(A+B+1))`, where `A=a+k`, `B=b+m−k`. These formulas follow from conditional expectation/variance; they are not an empirical betting-return claim. [C; S24,S25]

Hypothetical prior `Beta(30,70)`, observed **8 makes in 20 attempts** gives posterior `Beta(38,82)`, mean **31.6667%**, versus raw **40%**. Future **10** attempts have mean **3.1667** and predictive variance approximately **2.3248**, exceeding plug-in binomial variance approximately **2.1639**. Pool by sensible exposure/role groups and fit strength on earlier data; an abrupt role change needs an opportunity update rather than blind stationarity. [C; S24,S25]

### Count-family example: over 2.5 SOG at mean 2.8

These are assumed distributions, not fitted NHL parameters. Use `P(X≥3)=1−P(0)−P(1)−P(2)`. Under NB size `r`, SciPy success parameter is `r/(r+mu)`; some code calls `alpha=1/r` the dispersion, so record the convention. [C; S26,S27]

| Assumed family | Mean | Variance | P(over 2.5 SOG) | Fair decimal over |
| --- | --- | --- | --- | --- |
| Poisson | 2.8 | 2.8 | 0.53054632 | 1.884850 |
| NB, r=5 | 2.8 | 4.368 | 0.48827447 | 2.048028 |
| NB, r=2 | 2.8 | 6.720 | 0.44661458 | 2.239067 |

The more dispersed NB example gives **lower**, not higher, probability just above this mean. It puts more mass into zero/low counts and farther tails; “NB means bet every over” is wrong. For a zero-inflated model with the **same unconditional mean**, increase the nonzero-component mean to `mu/(1−pi)` before comparing; otherwise the comparison changes both mean and shape. Structural absences need a settlement layer because a void is not a zero-stat losing bet. [C; S26,S27; S15,S16]

COM-Poisson has PMF proportional to `lambda^k/(k!)^nu`, normalized by an infinite sum. `nu=1` is Poisson, `nu>1` tends toward underdispersion and `nu<1` toward overdispersion; `lambda` is generally not the mean. Fit a mean-parameterized version or solve the normalization/moment relationship. NBA points and PRA are sums of differently valued events, so a generic count family is an approximation; validate threshold calibration rather than picking a family by sport name. [S28; L04]

## Testing pitfalls and how much evidence a small edge needs

| Factor | Finest granularity | Effect size / requirement | Priced by market? + evidence | Exact data / cost | Used in code? | Confidence |
|---|---|---|---|---|---|---|
| Multiple hypotheses / BH | All tried feature × stat × side × threshold × odds × horizon × staking variants in declared family | Sort p-values; take largest `k` with `p_(k)≤k*q/m`. FDR controls expected false-discovery proportion under appropriate assumptions, not each winner's chance of being false. [S29] | **Unknown/not a market price:** research-selection bias | M trial registry; local/free | Yes: `models/angles/harness.py:bh`; `models/projection_v4/run.py:finalize` | High |
| White Reality Check | Entire strategy search versus fixed benchmark, resampled dependence blocks | Bootstrap maximum performance statistic; effect size not quantified for our app [S30] | **Unknown:** inference procedure | M; local/free | No explicit Reality Check implementation found | High |
| Hansen SPA | Studentized benchmark-relative loss differences across strategies | Superior-predictive-ability testing; no numerical app result claimed; bibliographic/summary access only [S31] | **Unknown:** inference procedure | M; local/free | No SPA implementation found | Medium access-limited |
| Deflated Sharpe | Trial count/correlation, sample length, skew and kurtosis | Correct significance for selection and non-normality; not a replacement for the original trial history [S32] | **Unknown:** inference procedure | M; local/free | No DSR implementation found | High method |
| PBO | Strategy selection across data-block partitions | Estimate how often in-sample winner ranks poorly out of sample; CSCV diagnostic is not a substitute for chronological forward deployment [S33] | **Unknown:** inference procedure | M; local/free | No PBO/CSCV implementation found | High method |
| Look-ahead | Feature/quote/news **available-at**, received-at and prediction lock, not only event date | Zero tolerance for post-lock information; no universal ROI inflation estimate [L04; S23,S30] | **Unknown:** contaminated research is not an edge | Q + M receipts; local/free | Partial safeguards: `recorder/sources.py:Sources.get`; `models/projection_v4/run.py:provenance`; known caveats in L04 | High |
| Survivorship | Closed accounts, scratched players, missing quotes, delisted markets, canceled/voided tickets | No universal numerical adjustment; retain eligible universe and reason codes [S04,S34,L03] | **Unknown** | Q + E + M; local/free | Partial: `edge_lab/r2.py:restore_ungraded`; no complete book/account-survival history found | High |
| Best-book selection | Contemporaneous reachable quote, same strike/rules, available stake; reference excludes target book | Winner's curse/stale quote and bad odds can manufacture profit; correction study attributes a prior result to an erroneous outlier bet [S34] | **Partly:** real price shopping can help, unavailable quotes cannot [S04,S34] | Q + E; free capture; accepted fills necessary | Yes sensitivity: `edge_lab/r2.py:price(best=...)`; execution guarantee: No | High |
| Shared-game and overlapping tickets | Player/game/date/underlying outcome cluster, not quote rows | Independent sample formulas below understate requirements when outcomes overlap [C; S40] | **Partly:** joint exposure can be priced within SGP; cross-ticket risk remains | Q + M; local/free | Yes event clusters: `models/pick_tracking.py:summary`; correlations `models/angles/correlations.py:estimate` | High |
| Optional stopping | Repeated dashboards, rolling windows, threshold changes | Fixed-horizon test or prespecified sequential method; no universal numerical penalty [S30,S32] | **Unknown** | M; local/free | Partial: `models/pick_tracking.py:paper_review` fixes paper gates; general anytime-valid inference: No | High |

**Detecting 2% ROI at −110 [High conditional calculation].** Assume independent, identical, executable **−110** bets, no pushes, fixed stake, no model selection, one prespecified test. Under zero ROI, `p0=1/(21/11)=.523809524`; at **+2%** ROI, `p1=1.02/(21/11)=.534285714`. This is only **.010476190** absolute hit-rate improvement. With significance **5%** and power **80%**, the normal-approximation planning equation is: [C; S17 for normal quantiles; S30 for selection caveat]

```text
N = ceil(((z_alpha*sqrt(p0*(1-p0))
          + z_power*sqrt(p1*(1-p1))) / (p1-p0))**2)
one-sided: z_alpha = Phi^-1(.95)
two-sided: z_alpha = Phi^-1(.975)
z_power = Phi^-1(.80)
```

Actual computed requirements: **14,040** independent bets one-sided; **17,826** two-sided. These detect positive ROI versus zero ROI, not a difference from a fair coin and not a difference from the sportsbook's built-in losing expectation. Exact discrete power may differ slightly. At constant **$10** stakes, scheduled turnover is **$140,400 / $178,260** respectively. These are sample-size implications, not a required or recommended betting budget. [C; S30]

For equal clusters of size `m` with common within-cluster outcome correlation `rho`, a planning design effect is `1+(m−1)*rho`; unequal weights, odds and cross-cluster dependence require direct block simulation or clustered inference. Counting quotes on both sides, alternate strikes, or different books as independent wins is false precision. Long-parlay return skew makes simple Gaussian ROI intervals especially fragile. [C; S40,S32]

**Practical protocol [High].** Freeze the target universe, price/fee/settlement policy, feature availability and benchmark. Train and calibrate only on earlier records; keep a truly untouched future block; record every variant. Report proper-score lift against same-contract consensus, CLV, accepted-stake ROI, event/date-clustered intervals, and concentration in largest winners. Use a full-search test where selecting the best strategy, not just a marginal p-value. Retain missing/voided/unexecutable candidates with explicit exclusions. A reused historical block stays exploratory regardless of a favorable corrected p-value. [S20,S29,S30,S32–S34; L02–L05]

## Big-parlay takeaways

| Takeaway | Confidence |
|---|---|
| High leg accuracy is irrelevant without price: use the actual joint probability and accepted total payout. | High — probability algebra [C; S12,S40] |
| A genuine positive per-leg edge can compound into positive ticket EV; hold and shared estimation bias compound too. | High — conditional math, no claim the app has that edge [C; S12,S19] |
| Longer tickets generally require smaller dollar Kelly allocations at comparable per-leg advantages when the joint win becomes rare. Minimum stakes can make the desired allocation impossible. | High conditional math [C; S18,S19] |
| Correlation should change fair payout. Calling every payout reduction a tax mistakes fair repricing for margin. | High [C; S14,S40] |
| There is no verified general “alt-line tail exploit,” “always bet unders,” or “props beat sides” rule across these sports. | Medium — available evidence is market-specific and often retrospective [S06,S07,L02–L04] |
| Kalshi combo markup evidence is worth testing with actual asks, fees, matched timestamps and independent events. Sparse long-leg cells do not justify extrapolation to larger tickets. | Medium/Low — preprint and execution limitations [S08,S10] |
| Pick'em entry size must be optimized from the full live payout distribution, correlation rules and actual cap. Neither the largest multiplier nor a historical help-page table determines the best entry. | High math; Medium platform applicability [C; S15,S16] |
| Treat profitable long-parlay simulations as conditional stress tests. They grant a known edge and omit the hardest task: proving probabilities are accurate enough in the selected tails. | High [C; S19,S20,S23] |

## Sources

Every external URL below was successfully opened with the live web tool or fetched with HTTP success during this run. “Abstract only” means conclusions were restricted to accessible abstracts/summaries; source resolution is not a claim to have read paywalled full text. Publication years identify the work; undated live documentation is labeled access-year. Failed links are not presented as verified sources. `[C]`: Codex (2026), *Original strategy-and-math calculations and Monte Carlo*, this repository research note, equations/tables/reproduction code above; computational inputs are explicitly assumed and source methods are cited inline. Local sources `[L01–L06]` are identified above and were read/searched locally.

| ID | Author(s), year, title, venue, URL | Verification note |
|---|---|---|
| S01 | Joseph Buchdahl (2016), *Using Pinnacle.com's Closing Line to Predict Profits*, Football-Data. https://www.football-data.co.uk/blog/pinnacle_efficiency.php | Opened full article; page browser title differs from displayed article heading. |
| S02 | Joseph Buchdahl (2019), *Using the closing line to test your skill in betting*, Pinnacle Betting Resources. https://www.pinnacle.com/betting-resources/en/betting-strategy/using-the-closing-line-to-test-your-skill-in-betting/7e6jwjm5ykejuwkq | HTTP 200; search-indexed article text read; browser rendering mostly an iframe. Partial indexed text only. |
| S03 | Steven D. Levitt (2004), *Why Are Gambling Markets Organised So Differently from Financial Markets?*, Economic Journal. https://www.stat.berkeley.edu/~aldous/157/Papers/Levitt_Gambling_2004.pdf | Opened full PDF. |
| S04 | Lisandro Kaunitz, Shenjun Zhong, Javier Kreiner (2017), *Beating the bookies with their own numbers—and how the online sports betting market is rigged*, arXiv. https://arxiv.org/abs/1710.02824 | Opened; abstract only. |
| S05 | Erik Snowberg, Justin Wolfers (2010), *Explaining the Favorite-Longshot Bias: Is It Risk-Love or Misperceptions?*, NBER working paper, subsequently Journal of Political Economy. https://tile.loc.gov/storage-services/master/gdc/gdcebookspublic/20/10/65/59/68/2010655968/2010655968.pdf | Opened full NBER paper via Library of Congress mirror. |
| S06 | Jonathan Riordan (2025), *Analyzing Volatility and the Efficiency of Sportsbooks*, Medium practitioner analysis. https://medium.com/@jriordan1/analyzing-volatility-and-the-efficiency-of-sportsbooks-725b1e958575 | Opened article text; unreviewed practitioner evidence. |
| S07 | Ben Brown (2022), *NFL Betting 2022: Midseason player prop performance review*, PFF. https://www.pff.com/news/nfl-betting-2022-midseason-player-prop-performance-review | Opened text; image tables not transcribed; no invented ROI denominators. |
| S08 | Niusha Moshrefi (2026), *Prices, Probabilities, and Parlays: Systematic Bias in Sports Prediction Markets*, arXiv preprint. https://arxiv.org/html/2607.14430v1 | Opened full HTML, including TTE definition and Table I. |
| S09 | Constantin Bürgi, Wanying Deng, Karl Whelan (2025; live manuscript), *Makers and Takers: The Economics of the Kalshi Prediction Market*, UCD/author working paper. https://www.karlwhelan.com/Papers/Kalshi.pdf | Opened full PDF; live manuscript may incorporate revisions. |
| S10 | Kalshi (2026), *Fee Schedule for July 2026—July 7 update*, official exchange schedule. https://kalshi.com/docs/kalshi-fee-schedule.pdf | Opened full PDF, general/maker formulas and fee table. Apply current series and actual charged rounding. |
| S11 | Marcos Cardozo, José Ignacio Rivero-Wildemauwe (2026), *The Favorite-Longshot Bias in Prediction Markets: Evidence from Polymarket*, arXiv preprint. https://arxiv.org/abs/2609.12878 | Opened; abstract only. |
| S12 | Karl Whelan (2026), *The Parlay Puzzle: Expected Utility and Multi-Leg Betting*, UCD working paper. https://www.ucd.ie/economics/t4media/WP2026_10.pdf | Opened full PDF. Utility conclusions depend on the paper's assumptions; no universal cutoff asserted here. |
| S13 | Unabated (2026), *When Using Unabated's Tools—Avoid These 5 Common Mistakes*, practitioner documentation. https://www.unabated.com/post/using-unabated-tools-avoid-these-common-mistakes | Opened; sport/period-specific derivative-pricing cautions. |
| S14 | Jack Andrews (2026 page date), *Knowing The Limits Of Your Advantage: Both Bettors And Bookmakers*, Unabated. https://www.unabated.com/post/knowing-the-limits-of-same-game-parlays | Opened article; page date is not the date of the historical incident discussed. |
| S15 | PrizePicks (2026, updated October 19), *Potential Outcomes*, official help center. https://www.prizepicks.com/help-center/potential-outcomes | Opened current leaderboard and minimum-guarantee schedules; product differences apply. |
| S16 | Dabble (2026, September 3), *Payout Calculations for Voided or Adjusted Picks*, official Fantasy Help Center. https://help.dabblefantasy.com/en/articles/12124973-payout-calculations-for-voided-or-adjusted-picks | Opened full All-In and Hedge tables through largest listed entry. Separate cap rule not reverified. |
| S17 | SciPy contributors (live documentation, accessed 2026), *scipy.stats.norm*, SciPy manual. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.norm.html | Opened normal CDF and inverse-CDF reference; used for sample-size quantiles. |
| S18 | J. L. Kelly Jr. (1956), *A New Interpretation of Information Rate*, Bell System Technical Journal. https://www.kiv.zcu.cz/~vavra/zti/KELLY.PDF | Opened full reproduced paper. |
| S19 | Leonard C. MacLean, Edward O. Thorp, William T. Ziemba (2010), *Good and bad properties of the Kelly criterion*, author manuscript. https://www.stat.berkeley.edu/~aldous/157/Papers/Good_Bad_Kelly.pdf | Opened full PDF. |
| S20 | Tilmann Gneiting, Adrian E. Raftery (2007), *Strictly Proper Scoring Rules, Prediction, and Estimation*, Journal of the American Statistical Association. https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf | HTTP 200 PDF fetched and text extracted/read; web rendering timed out. |
| S21 | Alexandru Niculescu-Mizil, Rich Caruana (2005), *Predicting Good Probabilities With Supervised Learning*, ICML. https://icml.cc/Conferences/2005/proceedings/papers/079_GoodProbabilities_NiculescuMizilCaruana.pdf | Opened full PDF. |
| S22 | Conor Walsh, Alok Joshi (2024), *Machine learning for sports betting: should model selection be based on accuracy or calibration?*, Machine Learning with Applications; arXiv manuscript. https://arxiv.org/abs/2303.06021 | Opened; abstract only; original findings superseded where corrected. |
| S23 | Conor Walsh, Alok Joshi (2025), *Corrigendum to “Machine learning for sports betting: should model selection be based on accuracy or calibration?”*, Machine Learning with Applications. https://researchportal.bath.ac.uk/en/publications/corrigendum-to-machine-learning-for-sports-betting-should-model-s/ | Opened university-hosted correction text, including corrected returns. |
| S24 | Bradley Efron, Carl N. Morris (1974), *Data Analysis Using Stein's Estimator and Its Generalizations*, RAND R-1394-OEO; precursor to their JASA paper (1975). https://www.rand.org/pubs/reports/R1394.html | Opened official report summary only (abstract only). Original beta-binomial derivations here are labeled calculations, not quoted report results. |
| S25 | Kostya Medvedovsky (2020), *NBA Stabilization Rates and the Padding Approach*, author's blog. https://kmedved.com/2020/08/06/nba-stabilization-rates-and-the-padding-approach/ | Opened full article. |
| S26 | SciPy contributors (live documentation, accessed 2026), *scipy.stats.poisson*, SciPy manual. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.poisson.html | Opened PMF/API reference. |
| S27 | SciPy contributors (live documentation, accessed 2026), *scipy.stats.nbinom*, SciPy manual. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.nbinom.html | Opened PMF and mean/dispersion parameterization. |
| S28 | Galit Shmueli, Thomas P. Minka, Joseph B. Kadane, Sharad Borle, Peter Boatwright (2005), *A useful distribution for fitting discrete data: revival of the Conway–Maxwell–Poisson distribution*, JRSS Series C. https://ics.uci.edu/~johnsong/papers/Shmueli%20et.%20al%20-%20A%20Useful%20Distribution%20for%20Fitting%20Discrete%20Data%20%28revival%20of%20the%20Conway-Maxwell-Poisson%20distribution%29.pdf | Opened full PDF. |
| S29 | Yoav Benjamini, Yosef Hochberg (1995), *Controlling the False Discovery Rate: A Practical and Powerful Approach to Multiple Testing*, JRSS Series B. https://cris.tau.ac.il/en/publications/controlling-the-false-discovery-rate-a-practical-and-powerful-app-2/ | Opened institutional record; abstract only. |
| S30 | Halbert White (2000), *A Reality Check for Data Snooping*, Econometrica. https://users.ssc.wisc.edu/~behansen/718/White2000.pdf | Opened full PDF. |
| S31 | Peter Reinhard Hansen (2005), *A Test for Superior Predictive Ability*, Journal of Business & Economic Statistics. https://cir.nii.ac.jp/crid/1362544419392843904?lang=en | Opened bibliographic record only; publisher full text blocked. No numerical findings attributed to unread full text. |
| S32 | David H. Bailey, Marcos López de Prado (2014), *The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting and Non-Normality*, Journal of Portfolio Management / author manuscript. https://www.davidhbailey.com/dhbpapers/deflated-sharpe.pdf | Opened full PDF. |
| S33 | David H. Bailey, Jonathan M. Borwein, Marcos López de Prado, Qiji Jim Zhu (2015 manuscript; 2017 journal publication), *The Probability of Backtest Overfitting*, Journal of Computational Finance. https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf | Opened full author manuscript. |
| S34 | Lawrence Clegg, John Cartlidge (2025 journal publication; 2024 revised preprint), *Not feeling the buzz: Correction study of mispricing and inefficiency in online sportsbooks*, International Journal of Forecasting. https://arxiv.org/abs/2306.01740 | Opened; abstract only. |
| S35 | Kalshi (live documentation, accessed 2026), *Get Trades*, official API documentation. https://docs.kalshi.com/api-reference/market/get-trades | Opened endpoint reference. |
| S36 | Polymarket (live documentation, accessed 2026), *Get prices history*, official API documentation. https://docs.polymarket.com/developers/CLOB/timeseries | Opened; redirects to current prices-history API reference. |
| S37 | nflverse/nflreadr contributors (live documentation, accessed 2026), *Load Player Level Stats*, nflreadr reference. https://nflreadr.nflverse.com/reference/load_player_stats.html | Opened function reference. |
| S38 | National Hockey League (official historical game data; accessed 2026), *Gamecenter boxscore*, NHL public JSON API. https://api-web.nhle.com/v1/gamecenter/2024020001/boxscore | Opened JSON successfully. Sample verifies fields/access, not completeness of all games. |
| S39 | ESPN (official historical scoreboard; accessed 2026), *NBA scoreboard*, public JSON API. https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20251022 | HTTP 200 JSON fetched. Sample verifies access, not historical prop coverage. |
| S40 | Paul Embrechts, Alexander McNeil, Daniel Straumann (2002), *Correlation and Dependency in Risk Management: Properties and Pitfalls*, in Risk Management: Value at Risk and Beyond / author manuscript. https://people.math.ethz.ch/~embrecht/ftp/pitfalls.pdf | Opened full author PDF; dependence/copula reference, not empirical sports evidence. |
| S41 | Pinnacle (2026), *What are the minimum and maximum limits for sports betting?*, official Help Center. https://support.pinnacle.bet/hc/en-us/articles/44970587605137-What-are-the-minimum-and-maximum-limits-for-sports-betting | Opened/search-indexed official article; dynamic maximum limits, not a fixed market cap. |

Verified external sources: **41**. Local evidence and original calculations are additional, not included in that count.
