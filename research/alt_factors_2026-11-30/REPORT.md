# NBA alt-game-line factors: paper research, 2026-11-30

**Recommendation: promote nothing.** The only family with a complete primary holdout test, schedule fatigue (F2), did not improve on B0 reliably. Its joint OOS Gaussian log-score gain was −0.00484 per outcome per game (game-bootstrap 95% CI −0.01318 to +0.00377; positive favors F2). The other three registered joint models are blocked OOS by missing continuous prior-game box/PBP histories. No family passed Q-A, so the preregistration stops Q-B; there is no evidence here that any factor is priced in or unpriced.

Confidence: **moderate** in the reported calculation and the decision not to promote; **low** in any broad conclusion about the factors themselves, because three OOS models are blocked and the one tested model covers schedule fatigue, not player minutes load. This is paper research, not an order or a production recommendation.

## Sample and method

Training used **3,434 games** from 2023-11-14 through 2026-04-12 after prior-history and complete-feature requirements. The primary holdout has **242 games**, 2026-10-23 through 2026-11-30 PT, excluding November 28–29. Each Q-A observation is one game, so effective n is 3,434 and 242 games respectively; there are no duplicate team-date rows in the training source and no excluded dates in the scored holdout. Neutral-site games and games without the required prior histories are excluded. The training window contains only 2023–24 through 2025–26; the 2026–27 schedule supplies schedule facts only. No 2026–27 outcome is used in a prediction fit, a threshold, or a family choice. Holdout outcomes are used only to evaluate frozen predictions and estimate their OOS effect.

B0 uses home and away pregame exponentially weighted scoring-for and scoring-against ratings, plus an intercept. Training ratings are built from prior games. Holdout ratings are frozen from the training period. The available stored trailing columns were **not** taken at face value: their builder shrinks toward a full-store league mean, so this study rebuilds the historical rates from strictly prior team games without that future-informed prior. Rest, back-to-back, schedule density, travel, time-zone shift, and altitude are derived from the historical store and the target-season schedule. Individual player minutes load is blocked because continuous prior boxes and an as-of roster cannot be established for the holdout. Q4 starter-minute labels are full-game starter minutes conditional on the Q4 score, not actual fourth-quarter minutes; they are imperfect proxies for coaching habits.

The fixed family specifications, preprocessing, score formulas and data provenance are in [IMPLEMENTATION.md](IMPLEMENTATION.md) and [study.py](study.py). F4's four interactions are tested jointly, not selected individually. The Q-A primary score is the average of margin and total Gaussian log-score improvements over B0, using B0's fixed training residual scales. Positive means better; zero means no improvement. The point-estimate checks independently reconstruct RMSE and log-score gains from the parquet artifacts. CIs use **2,000 game-cluster bootstrap resamples**, seed 20261130; they condition on the fitted prediction models and do not capture model-refitting uncertainty. The run reproduced the same results JSON byte-for-byte.

## Q-A: is the factor real?

The in-sample effect below is the calibration slope on the fitted family prediction increment over B0, controlling for the B0 prediction. One unit means one predicted point of incremental margin or total. These in-sample slopes are mechanically 1 in a least-squares fit to the same data, so their bootstrap intervals are descriptive and **not independent evidence of signal**. For F2 the same slope is evaluated on frozen OOS predictions. Parentheses are raw 95% game-bootstrap CIs; RMSE gain is in points and positive favors the family model.

| Family | In-sample margin effect | In-sample total effect | In-sample joint log-score gain vs B0 | Primary OOS effect and gain |
|---|---:|---:|---:|---|
| **F1 coaching tendencies** | 1.000 (0.544, 1.427) | 1.000 (0.757, 1.229) | +0.00694 (+0.00406, +0.00972) | **Blocked-no-data.** Continuous pregame pace, rotation and Q4 habit history cannot be reconstructed over the holdout. No OOS effect or CI. |
| **F2 schedule fatigue** | 1.000 (0.689, 1.292) | 1.000 (0.480, 1.521) | +0.00437 (+0.00206, +0.00654) | **Tested; not real under the preregistered score rule.** See below. Minutes load itself is blocked. |
| **F3 garbage/blowout risk** | 1.000 (−0.899, 2.949) | 1.000 (−0.170, 2.154) | +0.00028 (−0.00028, +0.00083) | **Blocked-no-data.** Prior garbage-time/PBP history is incomplete. No OOS effect or CI. |
| **F4 fixed interactions, joint** | 1.000 (0.682, 1.290) | 1.000 (0.519, 1.480) | +0.00410 (+0.00191, +0.00623) | **Blocked-no-data.** Pace, rotation and leading/rest interaction inputs are incomplete; the four-interaction joint model cannot be reconstructed. No OOS effect or CI. |

For F2, OOS margin effect is **−0.104** (95% CI **−1.344 to +1.188**) and total effect is **−0.897** (95% CI **−3.194 to +1.685**). Neither excludes zero. The OOS margin RMSE gain is **−0.100 points** (95% CI **−0.299 to +0.111**); total RMSE gain is **−0.037 points** (95% CI **−0.174 to +0.087**). The joint log-score CI also includes zero, so the preregistered kill rule applies. Its two-sided bootstrap p-value is **0.258**. Only one confirmatory family-level Q-A test was runnable and no Q-B test ran, so Bonferroni over the tests actually run leaves the adjusted p-value **0.258**. The raw CIs above are not multiplicity-adjusted.

For completeness, in-sample margin/total RMSE gains, respectively, were F1 **+0.040** (0.004, 0.076) / **+0.209** (0.107, 0.303); F2 **+0.097** (0.037, 0.155) / **+0.037** (−0.001, 0.075); F3 **+0.002** (−0.007, 0.011) / **+0.008** (−0.010, 0.025); and F4 **+0.085** (0.031, 0.135) / **+0.044** (0.002, 0.086). These are fitted-sample comparisons, not promotion evidence.

## Q-B: is it priced in?

| Family | Q-B status | n_ask actually scored | Brier / log loss vs ask and R_prod | Hit minus ask / residual CI | Label |
|---|---|---:|---|---|---|
| F1 | OOS Q-A blocked | 0 | Not evaluated | Not evaluated | No priced-in question |
| F2 | Q-A CI includes zero; preregistered stop | 0 | Not evaluated | Not evaluated | No priced-in question |
| F3 | OOS Q-A blocked | 0 | Not evaluated | Not evaluated | No priced-in question |
| F4 | OOS Q-A blocked | 0 | Not evaluated | Not evaluated | No priced-in question |

There are **11,151 candidate eligible timed asks across 140 completed primary-holdout games** with F2 schedule and baseline inputs: 5,688 spread legs across 135 games and 5,463 total legs across 133 games. These are overlapping game sets. The price-only inventory takes the last quote at least 15 minutes before start per `leg_key`, then requires 0.03 < ask < 0.97; the chosen quote start agrees with the scoreboard start for every candidate. These counts are availability, **not Q-B scored sample sizes**. Unequal numbers of legs per game give a cluster-size Kish count of **110.84 games**; this is a concentration diagnostic, not a measured outcome-correlation adjustment. Any inference would resample whole games with all their rungs, never individual rungs.

Frozen **R_prod = ask** for `nba|game`, so its Brier and log loss would equal the ask's exactly on the same rows; neither was calculated here. The qualifying **75%+ band** contains 2,390 candidate asks across 92 games, but its hit rate, mean ask and hit-minus-ask were not scored because Q-B was stopped. The historical Nov 23 TEST benchmark remains descriptive context only: 559 NBA game rungs across 27 games, hit 0.806798 and mean ask 0.868912. It is not a promotion gate and is not directly comparable to this unscored candidate inventory.

## Blocked items and audit trail

Team-total markets, official timeout habits, clock-specific late-game fouling, and analogous NFL/NHL factor families are **blocked-no-data**, as registered. F1, F3, and F4 have historical training results only; no partial substitute is presented as their registered holdout model. F2 excludes minutes load and uses schedule fatigue only. The holdout price coverage is narrower than the game-level holdout, and the model omits real-time roster/injury information; the scored null cannot establish that all forms of fatigue have no effect.

Machine-readable outputs are [results.json](results.json), [verification.json](verification.json), [fitted_models.json](fitted_models.json), [training_games.parquet](training_games.parquet), and [games_scored.parquet](games_scored.parquet). [verify_outputs.py](verify_outputs.py) reconciles game counts, exclusions, eligible quote starts and reported score point estimates. The preregistration remains unchanged at commit `c8dfe0fec921cbeb32fd166991e9b56323204ec7`. No bets, RFQs, production changes or promotion are authorized by this result.

## Amendment 1 addendum — separate from the F1–F4 verdict

The separately preregistered 3-in-4 far-Over look met its numerical paper success rule: 1,132 asks in 84 games, fee-adjusted hit minus ask **−0.0697** with a game-clustered 95% CI **[−0.1247, −0.0081]**. The 3-in-4 flag's game-total and main-controlled residual intervals include zero; this does not establish a factor-specific edge given the main number. Keep the exact look on paper for prospective replication, with no betting or production promotion. Confidence: moderate, including the limitation that prior-game completion is approximated by a four-hour buffer.

Late-game fouling and true pace by lead/trail remain blocked by missing event PBP; the starter-minutes look is **TOO SHORT** at 11 primary dates; trailing pace has no OOS main-controlled effect and its alt step is not run; injury return is **blocked-join**. See [Amendment 1 results](AMENDMENT_1_RESULTS.md) for methods, full numbers, and limitations. This addendum does not change the original F1–F4 verdict.
