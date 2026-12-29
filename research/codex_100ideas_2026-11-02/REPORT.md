# 2,500 ideas and the November 2 real-line model study

**No new model version is promoted.** A validation-selected calibrator beat raw probabilities but lost to the calibrated probabilities actually captured in production. A second search against that stronger incumbent also failed its final gate. Game-line and prior challengers show some favorable point estimates, with insufficient independent proof. No tested bet type is established here as a trustworthy 80%+ anchor.

[IDEAS.md](IDEAS.md) contains exactly **2,500** scoped, testable ideas across 50 themes. [ranking.csv](ranking.csv) ranks all ideas by expected impact × ease. [test_ledger.csv](test_ledger.csv) contains every baseline-specific result. [tomorrow_plan.json](tomorrow_plan.json) gives the **November 3, 2026 PT** plan. All analysis was performed in this Codex session; independent local scripts ran in parallel. No subagents or external research agents were used.

## Ranking and coverage

The catalogue has 500 authored interventions, each scoped to five different forecast/decision tasks. These are distinct intervention/outcome hypotheses, not 2,500 independent algorithms. All intervention/target pairs are structurally deduplicated. Impact 1–5 × ease 1–5 is an ex ante heuristic, not a measured financial return. Top-priority work covered identity/settlement, timing, calibration, near-misses, selection and game lines. Rookie/role priors received a separate strict-line replication.

**135 historical test configurations** were defined: 40 calibration forms, 40 retention rules, 36 sport-specific game-model variants, 16 combo policies and three fixed prior challengers. Calibration and retention rules were replayed against raw and captured-incumbent baselines. The full ledger has 227 rows, including 12 additional blocked CFB game variants. The 40 raw calibration forms produced 39 distinct prediction vectors. Only 13/16 combo policies could form a final-period ticket. Thirty-six conditional bankroll scenarios are separate simulations, not OOS betting evidence. Rows, buckets and duplicate predictions are not independent experiments.

## Strict real-line gate and design

The read-only inventory starts with 112,512 pick-log rows. **5,168 distinct contracts across 110 games and seven dates** survive: a real timestamped exact-strike quote or prior Dabble board, issuance before start, a valid frozen local-model probability, and actual statistics agreeing with the binary saved grade. Pushes, voids, ungraded rows, integer Kalshi rule ambiguity, synthetic targets6, post-start forecasts and duplicate captures are excluded. All November 2 incident outcomes are excluded.

The Dabble label/dabble_line field does not alone prove an offered Dabble line: legacy logging populates it from the row line. The retained cohort has 536 exact-venue quotes, 1,877 prior historical-board matches, and 2,755 exact reference-book lines. Reference-book evidence proves the LINE, not Dabble/Kalshi execution: those rows have venue_verified=False, no executable venue cost and no venue-ROI claim. Other stores—15,110 forecasts, 1,065 list snapshots, 2,779 list grades, settlement and ticket rows—are inventoried separately in [history_inventory.json](history_inventory.json); benchmark lines and repeated lists are not silently added as executable observations.

Development ends October 26; validation is October 27–29; the final block is October 30–November 1. Each UTC issuance day's fits use only issues and grades strictly before its midnight. The final block has **2,323 contracts, 51 games and three dates**. Whole-game and whole-date bootstrap intervals preserve dependence. One portable forecast candidate is selected on validation; final results cannot nominate a replacement.

The initial raw-baseline result was inspected before the stronger captured-cal_p comparator was audited. The second pass is disclosed as a continuation. This repository has already investigated these dates, so the blocks are chronological OOS diagnostics, not a pristine external lockbox. Every final incumbent probability matches its saved capture receipt, with fitted_at before issuance. That verifies the comparator and fit timestamp, not every record in its original training corpus.

## Forecast result and production decision

| Final probability | N | Brier | Log loss | ECE |
|---|---:|---:|---:|---:|
| Archived raw model | 2323 | 0.24871 | 0.69355 | 7.99% |
| Captured calibrated incumbent | 2323 | 0.24006 | 0.67372 | 3.34% |
| Raw C21: recency-weighted Platt | 2323 | 0.24064 | 0.67409 | 2.68% |
| Incumbent C06: residual temperature | 2323 | 0.24273 | 0.67847 | 5.91% |

C21 improved raw Brier by 0.00807 and raw log loss by 0.01946. It nevertheless worsens captured-incumbent Brier by 0.00057 and log loss by 0.00037. Raw-baseline date/game intervals exclude zero, while the 80-way multiplicity sensitivity includes zero. Raw improvement cannot justify replacing a better calibrated incumbent. NBA raw log loss slightly regressed; NBA rebounds are a material weak cell. NHL and NFL account for most raw-score improvement.

C06 was the validation nominee against the incumbent. It worsens final Brier by 0.00267 and log loss by 0.00475, fails ECE and subgroup gates, and has a game-cluster interval spanning zero. Both nominees are dropped. No final-period winner is substituted.

**Production now:** existing serving models and calibration remain in place. No new version flag is activated or registered. The failed prototype remains a non-imported research artifact, [rejected_runtime.py](rejected_runtime.py), with PROMOTED=False. There are no remaining changes to engine/cal_blend.py, scripts/best20.py or unders_list.py. Withholding a failed version follows the instruction to keep only OOS improvements.

Full sport/stat/side/bucket/evidence tables are [final_calibration.csv](final_calibration.csv), [calibration_buckets.csv](calibration_buckets.csv), and [incumbent_calibration_buckets.csv](incumbent_calibration_buckets.csv).

### Tested calibration forms

Deltas are candidate minus baseline on identical final contracts. All are DROP: only validation nominees could pass promotion, and neither did.

| ID | Idea | Raw ΔBrier / ΔLL | Incumbent ΔBrier / ΔLL | Incumbent ECE | Decision |
|---|---|---:|---:|---:|---|
| C01 | Flatten log odds by a fixed 0.8 temperature weight | -0.00375 / -0.01012 | -0.00055 / -0.00187 | 3.40% | DROP |
| C02 | Shrink selected-side probability 20% toward 0.5 | -0.00422 / -0.01151 | -0.00063 / -0.00229 | 3.53% | DROP |
| C03 | Cap only extreme selected-side probabilities at 0.95 | -0.00002 / -0.00033 | -0.00002 / -0.00035 | 3.34% | DROP |
| C04 | Winsor both probability tails to [0.02,0.98] | 0.00000 / 0.00001 | 0.00000 / 0.00001 | 3.34% | DROP |
| C05 | Fit a pooled monotone logistic recalibration | -0.00824 / -0.01978 | 0.00054 / 0.00041 | 2.92% | DROP |
| C06 | Fit slope only, retaining the model 50% crossing | -0.00585 / -0.01499 | 0.00267 / 0.00475 | 5.91% | DROP |
| C07 | Fit calibration intercept with log-odds slope fixed to one | -0.00021 / -0.00035 | -0.00005 / -0.00011 | 2.99% | DROP |
| C08 | Fit separate low-tail and high-tail beta calibration slopes | -0.00835 / -0.02003 | 0.00038 / 0.00009 | 2.73% | DROP |
| C09 | Fit monotone nonparametric isotonic calibration | -0.00750 / -0.01825 | 0.00069 / 0.00066 | 3.09% | DROP |
| C10 | Fit sport-specific logistic calibrators with pooled fallback | -0.00762 / -0.01840 | 0.00104 / 0.00144 | 3.13% | DROP |
| C11 | Fit statistic-specific logistic calibrators with pooled fallback | -0.00687 / -0.01676 | 0.00142 / 0.00222 | 3.24% | DROP |
| C12 | Fit sport-by-statistic logistic calibrators | -0.00693 / -0.01690 | 0.00140 / 0.00216 | 2.98% | DROP |
| C13 | Fit separate More and Less calibration | -0.00848 / -0.02025 | 0.00019 / -0.00030 | 3.26% | DROP |
| C14 | Fit venue-specific selected-side calibration | -0.00841 / -0.02012 | 0.00045 / 0.00024 | 2.99% | DROP |
| C15 | Fit sport-by-side calibration | -0.00857 / -0.02023 | -0.00010 / -0.00088 | 4.02% | DROP |
| C16 | Fit statistic-by-side calibration | -0.00756 / -0.01812 | 0.00039 / 0.00007 | 4.09% | DROP |
| C17 | Fit a continuous two-slope map at probability 0.8 | -0.00815 / -0.01955 | 0.00045 / 0.00021 | 2.77% | DROP |
| C18 | Fit logit plus a quadratic logit correction | -0.00827 / -0.01985 | 0.00053 / 0.00040 | 2.82% | DROP |
| C19 | Equalize total training weight per event | -0.00804 / -0.01944 | 0.00069 / 0.00069 | 3.29% | DROP |
| C20 | Equalize total training weight per outcome date | -0.00823 / -0.01980 | 0.00047 / 0.00026 | 3.07% | DROP |
| C21 | Exponentially downweight old training grades by a seven-day half-life | -0.00807 / -0.01946 | 0.00072 / 0.00084 | 2.83% | DROP |
| C22 | Average calibrators from five event-bootstrap training resamples | -0.00828 / -0.01989 | 0.00044 / 0.00021 | 3.04% | DROP |
| C23 | Shrink empirical decile outcomes toward the mean model forecast | -0.00826 / -0.02018 | -0.00012 / -0.00103 | 2.18% | DROP |
| C24 | Estimate partially pooled sport-by-decile bias | -0.00335 / -0.00783 | 0.00301 / 0.00726 | 2.90% | DROP |
| C25 | Estimate partially pooled stat-by-decile bias | -0.00319 / -0.00790 | 0.00253 / 0.00571 | 3.73% | DROP |
| C26 | Calibrate Over probabilities then complement for Less | -0.00590 / -0.01506 | 0.00251 / 0.00442 | 6.23% | DROP |
| C27 | Blend 25% exact-strike book no-vig with 75% model probability | -0.00553 / -0.01413 | -0.00177 / -0.00494 | 3.17% | DROP |
| C28 | Blend 25% book no-vig in log-odds space | -0.00493 / -0.01239 | -0.00144 / -0.00396 | 3.07% | DROP |
| C29 | Use exact-strike book no-vig as a diagnostic benchmark | -0.01008 / -0.02136 | -0.00206 / -0.00300 | 2.30% | DROP |
| C30 | Learn a nonnegative model/book logistic blend | -0.01067 / -0.02459 | -0.00245 / -0.00527 | 2.51% | DROP |
| C31 | Fit a model logit plus a model/book disagreement correction | -0.01072 / -0.02458 | -0.00252 / -0.00537 | 2.40% | DROP |
| C32 | Fit separate sparse and established-history calibration | -0.00910 / -0.02169 | -0.00061 / -0.00207 | 3.48% | DROP |
| C33 | Fit separate known versus unknown history coverage maps | -0.00910 / -0.02169 | -0.00061 / -0.00207 | 3.48% | DROP |
| C34 | Fit separate single-book and multi-book calibration | -0.00812 / -0.01964 | 0.00064 / 0.00055 | 2.47% | DROP |
| C35 | Fit separate fresh, stale, and missing-quote-time calibration | -0.00868 / -0.02075 | 0.00148 / 0.00241 | 2.83% | DROP |
| C36 | Fit separate near-start and early-board calibration | -0.00819 / -0.01969 | 0.00056 / 0.00045 | 2.90% | DROP |
| C37 | Fit separate book-central and high-certainty rung calibration | -0.00827 / -0.01986 | 0.00054 / 0.00042 | 2.83% | DROP |
| C38 | Take the median of Platt, beta and identity forecasts | -0.00835 / -0.02003 | 0.00038 / 0.00009 | 2.73% | DROP |
| C39 | Average isotonic, beta and Platt forecasts | -0.00820 / -0.01969 | 0.00040 / 0.00010 | 2.88% | DROP |
| C40 | Fit a logistic map minimizing Brier rather than log loss | -0.00837 / -0.02009 | 0.00034 / 0.00001 | 2.78% | DROP |

### Tested retention rules

These use incumbent probabilities. Paired forecast-score deltas are zero on retained contracts because probabilities are unchanged. Different retained hit rates reflect selection/coverage, not proven forecast or execution improvement. Empty final cells are blocked.

| ID | Idea | Retained / 2323 | Hit rate | Paired ΔBrier / ΔLL | Decision |
|---|---|---:|---:|---:|---|
| S01 | Require raw selected-side probability >=80% | 65 | 81.54% | 0.00000 / 0.00000 | PAPER_ONLY |
| S02 | Require raw selected-side probability >=85% | 41 | 82.93% | 0.00000 / 0.00000 | PAPER_ONLY |
| S03 | Require raw selected-side probability >=90% | 17 | 82.35% | 0.00000 / 0.00000 | PAPER_ONLY |
| S04 | Remove goals, touchdown and three-pointer legs | 2108 | 57.83% | 0.00000 / 0.00000 | PAPER_ONLY |
| S05 | Remove multi-stat summed props | 2010 | 58.01% | 0.00000 / 0.00000 | PAPER_ONLY |
| S06 | Require two independent quoted books | 938 | 59.70% | 0.00000 / 0.00000 | PAPER_ONLY |
| S07 | Exclude stored stale-line, injury and news-warning flags | 618 | 57.77% | 0.00000 / 0.00000 | PAPER_ONLY |
| S08 | Require at least ten documented prior appearances | 0 | — | — / — | BLOCKED_NO_ELIGIBLE_ROWS |
| S09 | Require documented prior-history coverage | 1529 | 57.29% | 0.00000 / 0.00000 | PAPER_ONLY |
| S10 | Require exact matching quote no older than fifteen minutes | 232 | 57.33% | 0.00000 / 0.00000 | PAPER_ONLY |
| S11 | Require exact matching quote no older than five minutes | 182 | 58.79% | 0.00000 / 0.00000 | PAPER_ONLY |
| S12 | Remove model/book gaps exceeding ten percentage points | 1884 | 58.07% | 0.00000 / 0.00000 | PAPER_ONLY |
| S13 | Remove model/book gaps exceeding twenty percentage points | 1994 | 57.77% | 0.00000 / 0.00000 | PAPER_ONLY |
| S14 | Require the book to give the selected side at least 55% | 861 | 64.81% | 0.00000 / 0.00000 | PAPER_ONLY |
| S15 | Require model minus recorded contract cost >=3 percentage points | 379 | 58.05% | 0.00000 / 0.00000 | PAPER_ONLY |
| S16 | Require model/cost gap between 3 and 15 percentage points | 243 | 49.79% | 0.00000 / 0.00000 | PAPER_ONLY |
| S17 | Require model and no-vig book to favor the selected side | 1441 | 62.25% | 0.00000 / 0.00000 | PAPER_ONLY |
| S18 | Require book probability between 35% and 65% for normal-line research | 1831 | 56.96% | 0.00000 / 0.00000 | PAPER_ONLY |
| S19 | Use only recorded high-certainty rungs with book probability >=80% | 73 | 82.19% | 0.00000 / 0.00000 | PAPER_ONLY |
| S20 | Remove half-point and one-and-half-point count props | 1779 | 57.56% | 0.00000 / 0.00000 | PAPER_ONLY |
| S21 | Require line within one documented forecast SD of its mean | 78 | 62.82% | 0.00000 / 0.00000 | PAPER_ONLY |
| S22 | Issue only within two hours before scheduled start | 459 | 57.30% | 0.00000 / 0.00000 | PAPER_ONLY |
| S23 | Reject forecasts issued more than twenty-four hours before start | 2310 | 57.32% | 0.00000 / 0.00000 | PAPER_ONLY |
| S24 | Use More only; do not silently reverse the archived selected side | 1092 | 51.92% | 0.00000 / 0.00000 | PAPER_ONLY |
| S25 | Use Less only; report coverage and fixed-side outcomes | 1231 | 62.14% | 0.00000 / 0.00000 | PAPER_ONLY |
| S26 | Remove NHL goal contracts while retaining other NHL markets | 2323 | 57.34% | 0.00000 / 0.00000 | PAPER_ONLY |
| S27 | Remove NBA points contracts while retaining other NBA markets | 1921 | 58.51% | 0.00000 / 0.00000 | PAPER_ONLY |
| S28 | Remove NBA three-pointer contracts while retaining other NBA markets | 2108 | 57.83% | 0.00000 / 0.00000 | PAPER_ONLY |
| S29 | Require past sport/stat overprediction <=5 percentage points | 1991 | 57.51% | 0.00000 / 0.00000 | PAPER_ONLY |
| S30 | Require a past sport/stat 80% bucket Wilson lower bound >=80% | 0 | — | — / — | BLOCKED_NO_ELIGIBLE_ROWS |
| S31 | Require past venue overprediction <=5 percentage points | 2132 | 57.50% | 0.00000 / 0.00000 | PAPER_ONLY |
| S32 | Exclude players with documented repeated excess busts in past grades | 2199 | 57.16% | 0.00000 / 0.00000 | PAPER_ONLY |
| S33 | Keep one highest-probability contract per game-date | 248 | 60.89% | 0.00000 / 0.00000 | PAPER_ONLY |
| S34 | Keep one highest-probability contract per player/game | 1315 | 58.33% | 0.00000 / 0.00000 | PAPER_ONLY |
| S35 | Cap exposure at two contracts per game-date | 427 | 62.06% | 0.00000 / 0.00000 | PAPER_ONLY |
| S36 | Keep one contract per statistic/game-date | 513 | 60.62% | 0.00000 / 0.00000 | PAPER_ONLY |
| S37 | Require positive raw edge after assumed general Kalshi taker fee | 418 | 57.66% | 0.00000 / 0.00000 | PAPER_ONLY |
| S38 | Require a captured price and model/price discrepancy <=20 points | 330 | 51.52% | 0.00000 / 0.00000 | PAPER_ONLY |
| S39 | Remove all touchdown markets pending certified distribution tests | 2323 | 57.34% | 0.00000 / 0.00000 | PAPER_ONLY |
| S40 | Require trailing decile empirical success lower bound above 80% | 0 | — | — / — | BLOCKED_NO_ELIGIBLE_ROWS |

## Game lines: ML, spread, total and team totals

The team-score models use official prior score histories, not SBR histories or retired NBA/NHL artifacts. Ridge means train through 2023; 2024–25 score residuals define tails. Evaluation requires observed_pregame captures with two actual prices, retrieval before start, and matching finals. Related strikes remain correlated and are clustered by game; integer pushes are conditioned out.

| Sport | Joined real contracts | Games | ML / spread / total | Team total / live |
|---|---:|---:|---|---|
| NBA | 88 | 20 | 20 / 30 / 38 | 0 / 0 certified |
| NHL | 89 | 29 | 29 / 31 / 29 | 0 / 0 certified |
| NFL | 33 | 11 | 11 / 11 / 11 | 0 / 0 certified |
| CFB | 0 | 0 | 0 / 0 / 0 | 0 / 0 certified |

Six otherwise strict NFL contracts lack an exact official feature/final join. CFB lacks certified historical line timing. The historical game-line store has no team-total contracts, and live quote/state synchronization is absent. These are blocked, not synthetic evaluation opportunities.

| ID | Idea | N | ΔBrier | ΔLog loss | Game-cluster ΔLL 95% | Decision |
|---|---|---:|---:|---:|---|---|
| G01:nba | Ridge expected scores rather than recent score means | 88 | -0.01678 | -0.03579 | [-0.10452192135943163, 0.0279583605332086] | DROP: insufficient proof |
| G02:nba | Use empirical joint score residuals instead of Normal tails | 88 | -0.01711 | -0.03613 | [-0.09687335556521588, 0.01855838572127723] | DROP: insufficient proof |
| G03:nba | Use Student t residuals with five degrees of freedom | 88 | -0.01646 | -0.03543 | [-0.1090259934950859, 0.03401893245357087] | DROP: insufficient proof |
| G04:nba | Downweight score training seasons before 2023 | 88 | -0.01678 | -0.03579 | [-0.10452192135943163, 0.0279583605332086] | DROP: insufficient proof |
| G05:nba | Winsorize score residuals before estimating variance | 88 | -0.01684 | -0.03609 | [-0.10474375347468026, 0.02860204569335686] | DROP: insufficient proof |
| G06:nba | Scale margin/total variance by forecast pace | 88 | -0.01680 | -0.03576 | [-0.10421751876579106, 0.027436688552508453] | DROP: insufficient proof |
| G07:nba | Add prior home/away scoring splits | 88 | 0.00916 | 0.02001 | [-0.0905712038795363, 0.12493150915878962] | DROP: insufficient proof |
| G08:nba | Add team rest-day and back-to-back indicators | 88 | -0.01262 | -0.02687 | [-0.09429307305176386, 0.034925724776939504] | DROP: insufficient proof |
| G09:nba | Retain last-season score priors through the first ten games | 88 | 0.00562 | 0.01118 | [-0.03626608518266925, 0.05662919411720719] | DROP: insufficient proof |
| G10:nba | Average recent-mean, Gaussian ridge and empirical ridge probabilities | 88 | -0.01361 | -0.02830 | [-0.07280824651105204, 0.01181472597568993] | DROP: insufficient proof |
| G11:nba | Use Poisson score differences/totals with learned mean scores | 88 | -0.01651 | -0.03506 | [-0.10483041305694146, 0.028780914196486884] | DROP: insufficient proof |
| G12:nba | Mix 90% Gaussian score residuals with 10% double-variance residuals | 88 | -0.01671 | -0.03553 | [-0.10354884831749395, 0.027400540001196627] | DROP: insufficient proof |
| G01:nhl | Ridge expected scores rather than recent score means | 89 | -0.00415 | -0.00953 | [-0.025917386364961065, 0.007039800443408198] | DROP: insufficient proof |
| G02:nhl | Use empirical joint score residuals instead of Normal tails | 89 | -0.00307 | -0.00761 | [-0.030556215693558805, 0.014564662638569419] | DROP: insufficient proof |
| G03:nhl | Use Student t residuals with five degrees of freedom | 89 | -0.00200 | -0.00469 | [-0.02441299128785001, 0.01513896258559491] | DROP: insufficient proof |
| G04:nhl | Downweight score training seasons before 2023 | 89 | -0.00415 | -0.00953 | [-0.025917386364961065, 0.007039800443408198] | DROP: insufficient proof |
| G05:nhl | Winsorize score residuals before estimating variance | 89 | -0.00381 | -0.00880 | [-0.025347876709688022, 0.008080081032723126] | DROP: insufficient proof |
| G06:nhl | Scale margin/total variance by forecast pace | 89 | -0.00434 | -0.00997 | [-0.02650957253451411, 0.006739401224191528] | DROP: insufficient proof |
| G07:nhl | Add prior home/away scoring splits | 89 | -0.00395 | -0.00863 | [-0.03916236976091821, 0.022177617591207295] | DROP: insufficient proof |
| G08:nhl | Add team rest-day and back-to-back indicators | 89 | -0.00710 | -0.01611 | [-0.039324057906956714, 0.0069349699334388774] | DROP: insufficient proof |
| G09:nhl | Retain last-season score priors through the first ten games | 89 | -0.00279 | -0.00570 | [-0.017063853782915955, 0.005166923030524189] | DROP: insufficient proof |
| G10:nhl | Average recent-mean, Gaussian ridge and empirical ridge probabilities | 89 | -0.00305 | -0.00711 | [-0.019507074027588146, 0.004963441697867196] | DROP: insufficient proof |
| G11:nhl | Use Poisson score differences/totals with learned mean scores | 89 | -0.00237 | -0.00592 | [-0.020326754733175755, 0.008629041830066289] | DROP: insufficient proof |
| G12:nhl | Mix 90% Gaussian score residuals with 10% double-variance residuals | 89 | -0.00434 | -0.00996 | [-0.026429794841625266, 0.006756280626270064] | DROP: insufficient proof |
| G01:nfl | Ridge expected scores rather than recent score means | 33 | -0.02721 | -0.05593 | [-0.11484882356376805, 0.010126544919798393] | DROP: insufficient proof |
| G02:nfl | Use empirical joint score residuals instead of Normal tails | 33 | -0.02722 | -0.05613 | [-0.11688336538827733, 0.017057848791058643] | DROP: insufficient proof |
| G03:nfl | Use Student t residuals with five degrees of freedom | 33 | -0.02885 | -0.05957 | [-0.1251365211280409, 0.021093393600970727] | DROP: insufficient proof |
| G04:nfl | Downweight score training seasons before 2023 | 33 | -0.02779 | -0.05696 | [-0.11487870104012095, 0.009814401201637105] | DROP: insufficient proof |
| G05:nfl | Winsorize score residuals before estimating variance | 33 | -0.02750 | -0.05659 | [-0.11628424218285423, 0.012467242934911534] | DROP: insufficient proof |
| G06:nfl | Scale margin/total variance by forecast pace | 33 | -0.02763 | -0.05691 | [-0.11542218784350612, 0.008084029361095535] | DROP: insufficient proof |
| G07:nfl | Add prior home/away scoring splits | 33 | -0.03698 | -0.07642 | [-0.14099156609568125, -0.00528852907196592] | DROP: insufficient proof |
| G08:nfl | Add team rest-day and back-to-back indicators | 33 | -0.02870 | -0.05946 | [-0.11367457219241901, 0.001980150810685736] | DROP: insufficient proof |
| G09:nfl | Retain last-season score priors through the first ten games | 33 | -0.00977 | -0.01986 | [-0.05434349153555528, 0.01799710531013583] | DROP: insufficient proof |
| G10:nfl | Average recent-mean, Gaussian ridge and empirical ridge probabilities | 33 | -0.02036 | -0.04170 | [-0.08325888551589661, 0.005048868462825074] | DROP: insufficient proof |
| G11:nfl | Use Poisson score differences/totals with learned mean scores | 33 | -0.02970 | -0.06105 | [-0.15740732848684122, 0.07284280284196465] | DROP: insufficient proof |
| G12:nfl | Mix 90% Gaussian score residuals with 10% double-variance residuals | 33 | -0.02691 | -0.05525 | [-0.11317194852938359, 0.009226513638714564] | DROP: insufficient proof |

All 12 CFB variants are BLOCKED. G04 equals G01 where the available training season has equal weights; this no-op is not independent improvement. Fixed G01 improves point estimates in NBA/NHL/NFL, but each game-cluster interval crosses zero. None is promoted or certified at 80%+. [game_results.json](game_results.json) contains market-specific Brier/logloss/ECE.

## Rookie, prior-season and exposure models

Existing fixed challengers were joined by exact pick ID to the strict-line cohort. Captured calibration coefficients must reproduce the incumbent before being applied unchanged to challenger raw p. This compares underlying projection changes through the same production calibration. No challenger was refitted or tuned here; earlier training/cutoff/promotion restrictions remain.

| Challenger | Final N | ΔBrier | ΔLog loss | Game-cluster ΔLL 95% | Decision |
|---|---:|---:|---:|---|---|
| P01_nba_hierarchy | 1371 | -0.00011 | -0.00013 | [-0.002018975885723163, 0.0018232036093469392] | DROP: no independent proof |
| P02_nhl_prior | 403 | 0.00066 | 0.00141 | [-0.0007647118344496075, 0.0036686502268640227] | DROP: no independent proof |
| P03_nfl_prior | 262 | -0.00558 | -0.00811 | [-0.08250623260952783, 0.05949931433467896] | DROP: no independent proof |

The NBA hierarchy/attempts model has a tiny favorable point estimate, NHL regresses, and NFL has a wide interval. None supplies promotion proof. College/draft translation requires genuine as-of inputs; low same-season N is not proof of a rookie. Minutes restrictions, role mixtures and attempts-versus-accuracy modeling remain priority prospective work. Stat-level results and exclusions are in [prior_results.json](prior_results.json).

## Near-misses, busts and complete combos

**Placed-ticket baseline: 0 wins / 19 definite losses**, across three overlapping dates. Seven tickets had only one to three known failed legs. Twelve other leg occurrences remained pending in the earlier settlement snapshot, but every ticket already had a loss. The 165 unique ticker/side contracts contain 161 binary settled outcomes; repeated legs count once in bust attribution. These are not 19 independent nights.

| Leg type / side | Unique settled N | Bust rate | Issued expected bust | Excess bust |
|---|---:|---:|---:|---:|
| KXNBA3PT / no | 16 | 37.50% | 26.68% | 10.82% |
| KXNBA3PT / yes | 14 | 21.43% | 22.41% | -0.98% |
| KXNBAAST / no | 4 | 0.00% | 35.78% | -35.78% |
| KXNBAAST / yes | 22 | 4.55% | 17.87% | -13.32% |
| KXNBAPTS / no | 2 | 0.00% | 46.36% | -46.36% |
| KXNBAPTS / yes | 21 | 19.05% | 18.82% | 0.23% |
| KXNBAREB / no | 1 | 100.00% | 47.74% | 52.26% |
| KXNBAREB / yes | 22 | 9.09% | 18.55% | -9.46% |
| KXNFLPASSYDS / yes | 7 | 14.29% | 20.24% | -5.95% |
| KXNFLRECYDS / yes | 33 | 27.27% | 18.89% | 8.38% |
| KXNFLRSHYDS / yes | 9 | 33.33% | 19.52% | 13.81% |
| KXNFLTD / yes | 10 | 50.00% | 41.20% | 8.80% |

NBA threes NO and NFL receiving/rushing yards YES show excess busts, with small correlated samples. NBA assists YES hit 21/22, but its descriptive Wilson lower bound is about 78.2%, before game clustering. That is a useful lead, not an established 80% category.

The allocation replay rebuilds complete nine-leg tickets at fixed 09:30/14:00 PT clocks, using already-issued unstarted real-line contracts, one player per game, and book p in 35–65%. This is a normal-line proxy, not certified main-line or Kalshi availability. Baseline ranks raw p; policies rebuild all nine legs. Both baseline and every formed final counterfactual ticket hit zero. Historical RFQs do not exist for these tickets, so there is no obtainable payout, EV or ROI claim.

| Policy | Idea | Qualified final windows | Hits | Paired hit-rate delta | Game legs | Decision |
|---|---|---:|---:|---:|---:|---|
| K00 | Raw-probability nine-leg baseline | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K01 | Rank by the validation-selected prequential calibrator | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K02 | Cap model-book disagreement at fifteen points | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K03 | Require multiple independent book quotes | 4 | 0 | 0.00% | 0 | PAPER_ONLY |
| K04 | Require a matching quote no older than fifteen minutes | 2 | 0 | 0.00% | 0 | PAPER_ONLY |
| K05 | Exclude explicit stale/news/injury warnings | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K06 | Remove NBA threes before rebuilding nine legs | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K07 | Remove NBA PRA before rebuilding nine legs | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K08 | Require all nine legs to have calibrated probability >=80% | 0 | 0 | — | 0 | BLOCKED_NO_TICKET |
| K09 | Require all nine legs to have calibrated probability >=65% | 1 | 0 | 0.00% | 0 | PAPER_ONLY |
| K10 | Use at most one leg per game | 5 | 0 | 0.00% | 0 | PAPER_ONLY |
| K11 | Use at most two legs per game | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K12 | Allow independently forecast ML/spread/total legs among props | 6 | 0 | 0.00% | 23 | PAPER_ONLY |
| K13 | Require a positive Frechet all-hit lower bound | 0 | 0 | — | 0 | BLOCKED_NO_TICKET |
| K14 | Drop cells with excess busts in prior settled grades | 6 | 0 | 0.00% | 0 | PAPER_ONLY |
| K15 | Require a trailing empirical 95% hit-rate lower bound >=80% | 0 | 0 | — | 0 | BLOCKED_NO_TICKET |
| K16 | Use at most one instance of a stat per game | 6 | 0 | 0.00% | 0 | PAPER_ONLY |

The mixed builder used 23 game-line legs across six final tickets and achieved 0/6. High-confidence/Frechet policies often form no ticket. No failed leg is deleted after the fact to create a claimed hit, and no weak leg is added to force a payout target.

## Which cells are trustworthy at 80%+?

**None is established here.** The reporting gate requires 200 held-out rows, 30 games, five dates, a 95% hit-rate lower bound ≥80%, and a game-cluster calibration-error interval entirely within ±5 points. This is a cell-specific calibration standard, not a guarantee for every player or rung of a stat.

| Cell with incumbent/model p ≥80% | N | Observed hit | Games | Status |
|---|---:|---:|---:|---|
| prop: nba player_points over | 1 | 100.00% | 1 | NOT CERTIFIED |
| prop: nba player_rebounds over | 1 | 100.00% | 1 | NOT CERTIFIED |
| prop: nba player_rebounds under | 44 | 95.45% | 16 | NOT CERTIFIED |
| prop: nfl player_reception_yds under | 1 | 0.00% | 1 | NOT CERTIFIED |
| prop: nfl player_receptions under | 15 | 46.67% | 7 | NOT CERTIFIED |
| prop: nfl player_rush_yds over | 3 | 66.67% | 3 | NOT CERTIFIED |
| game: nba moneyline model_favored | 2 | 100.00% | 2 | NOT CERTIFIED |

The tempting rebound Less cell hit 42/44 but is too small/concentrated to establish a general 80% anchor. NFL reception high-confidence outcomes are poor. Every zero-row cell, including CFB, live and team-total validation, is listed in [eighty_percent_cells.csv](eighty_percent_cells.csv). Neither the 19 placed tickets nor the fixed-size replay establishes an 80% combo system.

## Bankroll and scaling

The present evidence-gated stake is **$0**. [bankroll_results.json](bankroll_results.json) has 36 conditional scenarios: twelve policies, negative/zero/positive assumed edge, 90 hypothetical nights, $10 starting cash and whole-contract affordability. A 500x pre-fee quote plus illustrative general taker fee is an assumption, not measured true edge or a return forecast. Hypothetical tickets are independent; historical overlapping tickets are not resampled as independent wagers.

After a $100–$200 hit, protect half the profit before reconsidering risk. Scale only with positive lower bounds on realized net ROI and exact-contract CLV across independent dates, validated joint probabilities, and adequate liquidity. Use at most quarter Kelly, 1% per ticket and 3% per day; round down to affordable contracts. A $5 stake needs at least $500 active bankroll under the 1% cap; $10 needs $1,000, before Kelly/uncertainty lowers stakes further. Large stakes require new capacity/slippage proof. One memorable win cannot bypass these gates.

## November 3 plan: normal-line Kalshi and Dabble

The official planning snapshots show **11 NHL games and two FBS games**, no NBA or NFL games. November 3 is the absolute next date relative to the dated prompt; it became today during the session. Refresh the schedule before use.

| PT start | Sport | Game |
|---|---|---|
| 4:00 PM PT | NHL | Utah Mammoth at Toronto Maple Leafs |
| 4:00 PM PT | NHL | Winnipeg Jets at Montreal Canadiens |
| 4:00 PM PT | NHL | Detroit Red Wings at Tampa Bay Lightning |
| 4:00 PM PT | NHL | St. Louis Blues at New York Rangers |
| 4:00 PM PT | NHL | Minnesota Wild at Philadelphia Flyers |
| 4:00 PM PT | NHL | Vegas Golden Knights at Pittsburgh Penguins |
| 4:00 PM PT | NHL | Dallas Stars at Washington Capitals |
| 4:00 PM PT | NHL | Colorado Avalanche at Columbus Blue Jackets |
| 4:00 PM PT | CFB | Ohio Bobcats at Akron Zips |
| 4:30 PM PT | NHL | Edmonton Oilers at New Jersey Devils |
| 5:00 PM PT | NHL | Carolina Hurricanes at Nashville Predators |
| 5:00 PM PT | CFB | Buffalo Bulls at Miami (OH) RedHawks |
| 6:00 PM PT | NHL | Anaheim Ducks at Vancouver Canucks |


Public GETs confirm ML/spread/total/team-total series: KXNBAGAME / KXNBASPREAD / KXNBATOTAL / KXNBATEAMTOTAL; KXNHLGAME / KXNHLSPREAD / KXNHLTOTAL / KXNHLTEAMTOTAL; KXNFLGAME / KXNFLSPREAD / KXNFLTOTAL / KXNFLTEAMTOTAL; KXNCAAFGAME / KXNCAAFSPREAD / KXNCAAFTOTAL / KXNCAAFTEAMTOTAL.

The KXMVECROSSCATEGORY-R GET lists 3,260 associated events. Of 144 November 3 markets in bounded discovery, 84 have listed event membership. All 62 initially discovered NHL ML/spread/total markets are listed. Standalone series existence does not establish current combo membership for a team-total market. [tomorrow_game_markets.json](tomorrow_game_markets.json) contains exact tickers, events, side constraints and membership flags. Queries cover at most the first 100 open markets per series, not all markets. No RFQ, market creation, order or wager was submitted.

1. **09:00 PT:** refresh schedules, official injuries, starters/goalies and restrictions. Freeze incumbent version and feature timestamps. Prioritize NHL shots/points exposure, ML/puck-line/total capture, and genuine CFB/team-total evidence.
2. **12:00 PT:** capture actual Dabble and paired normal-line books. Exclude unavailable, moved or unverified strikes. Produce a watchlist with player, team, line, side, calibrated p, uncertainty and start time.
3. **T−60:** refresh lineups. Compare game-line replacements with props under the same quality gate. Build fewer normal legs only when the joint model and actual RFQ support **250–1000x after fees**; standalone ask products do not establish a combo payout.
4. **T−15:** refresh collection membership, event/side limits, exact rules, fees and maker quote depth. Require positive conservative joint edge and a risk budget. Present evidence yields **NO QUALIFIED KALSHI TICKET / $0 stake**.
5. **Dabble:** require 16 distinct players; max one points prop per team; touchdowns More only; today's PT games only; group by game in tip-off order. Verify the actual board and entry-specific payout table. Fewer than 16 qualified players means a watchlist and **NO QUALIFIED 16-PICK SLIP**. CFB requires a genuinely offered board market.
6. **Live:** paper only until synchronized quote/state receipts and held-out calibration exist. After finals, append research grades, CLV and bust attribution; preserve frozen lists and real-bet receipts.

The official [combo rules](https://help.kalshi.com/en/articles/13823820-combos) describe distinct RFQ pricing and scalar/DNP payouts. The [fee schedule](https://kalshi.com/fee-schedule) and [official PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) distinguish taker and applicable maker fees; resting orders are not assumed universally free. These were retrieved with the Firecrawl skill and saved in [official_kalshi_sources.json](official_kalshi_sources.json).

## Verification and reproduction

The targeted suite passes **32 tests** covering time/identity gates, real-line evidence, captured-incumbent receipts, no-push masses, same-date leakage, fixed-leg counts, failed-version safety and existing calibration regressions. A fixture field-name error was corrected; no model was altered to fit test outcomes. Matplotlib is unavailable, so standalone CSV/JSON tables carry all scientific results.

From the repository root:

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_100ideas_2026-11-02/run_study.py
python3 -m pytest -q research/codex_100ideas_2026-11-02/test_study.py tests/test_cal_blend.py
~~~

Default reproduction uses frozen extracts and saved GET receipts. Refresh is separate and may change coverage. No production default/version is changed; no service/recorder restart, push or wager is part of this work. This task did not write frozen lists or real-bet files. [protected_verification.json](protected_verification.json) records hashes and concurrent changes in the shared workspace; such external changes are not reverted. The local commit contains only this task directory. [COMPLETION.json](COMPLETION.json) records final validation and status.
