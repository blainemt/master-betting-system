# Game-line experiments

This run does not establish a profitable edge over closing markets. NFL model coefficients and held-out log-loss improvements are inconclusive; NBA/NHL historical closing prices stop in June 2022, so their 2025-26 market/blend/betting holdout is unavailable. An unavailable holdout is not a positive result.

Run from repository root:

```bash
python3 models/v2/games/fetch.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 models/v2/games/train_eval.py
python3 models/v2/games/report.py
python3 models/v2/games/predict_daily.py --date 2026-10-21
```

`train_eval.py` is a complete fixed experiment: do not rerun it to tune against the saved holdout. `report.py` only summarizes already saved metrics; it does not re-evaluate predictions. Required libraries: requests, numpy, pandas, scipy, scikit-learn, xgboost and lightgbm.

## Design

The user game-line specification replaces CONTRACT.md's player-count targets and distribution scoring. The contract's expanding-window, strict date cutoff, holdout and honesty rules remain in effect. Existing v1 league models predict player props, so there is no compatible v1 game baseline to invent. Elo is the declared game baseline. Logistic GLM, XGBoost, LightGBM and an equal probability ensemble are compared. Simpler models are selected whenever CV log loss favors them.

Elo includes log margin of victory, a favorite adjustment, home advantage and 75% season retention. K and home advantage are selected using only the first three seasons; retention is fixed. Point-in-time features are Elo difference, rest (capped at 14 days), back-to-back status, prior-20 points scored/allowed and win fraction, plus neutral venue. Those are per-game scoring rates, not possession-adjusted ratings. Closing handicap/total is included only as the target's threshold. Moneyline is never a team feature. Teams are snapshotted together before any results from that date update ratings or rolling histories.

CV is expanding by season, beginning after the three early seasons. The last complete season, NFL 2025 and NBA/NHL 2025-26, is excluded from every family, coefficient, threshold and hyperparameter choice. Only chosen family and Elo baseline holdout metrics are reported. Pool coefficients are trained on earlier season out-of-fold model probabilities; final coefficients use pre-holdout out-of-fold probabilities. The model coefficient b is conditional on a freely fitted market coefficient and intercept, so a blend improvement can also reflect market recalibration.

Daily output uses the saved Elo parameters and prior completed results. Its `model` field accurately says `elo`; it does not deploy an unverified market blend. Retrospective selected GLMs and trees are saved in artifacts for inspection. NFL recent history comes from the supplied schedule snapshot; NBA/NHL are refreshed from cached public endpoints. A stale NFL snapshot limits future forecasts after this run.

## Forecast scores

Lower is better. Asterisk identifies CV choice. Market rows may have fewer games; blend_analysis contains the directly comparable paired subset. Only chosen family and Elo are scored on the holdout; market/blend also scored where closing prices exist. No comparable v1 game forecast exists.

| League | Market | Family | CV n | CV log loss | CV Brier | Holdout n | Holdout log loss |
|---|---|---|---:|---:|---:|---:|---:|
| NFL | h2h | elo | 6200 | 0.6338 | 0.2218 | 284 | 0.6448 |
| NFL | h2h | glm * | 6200 | 0.6316 | 0.2209 | 284 | 0.6455 |
| NFL | h2h | xgb | 6200 | 0.6357 | 0.2226 | — | — |
| NFL | h2h | lgbm | 6200 | 0.6360 | 0.2227 | — | — |
| NFL | h2h | ensemble | 6200 | 0.6334 | 0.2216 | — | — |
| NFL | h2h | market | 4997 | 0.6096 | 0.2111 | 284 | 0.6070 |
| NFL | h2h | blend | 4777 | 0.6093 | 0.2108 | 284 | 0.6080 |
| NFL | spreads | elo * | 6049 | 0.6932 | 0.2500 | 284 | 0.6952 |
| NFL | spreads | glm | 6049 | 0.6953 | 0.2510 | — | — |
| NFL | spreads | xgb | 6049 | 0.6962 | 0.2515 | — | — |
| NFL | spreads | lgbm | 6049 | 0.6963 | 0.2516 | — | — |
| NFL | spreads | ensemble | 6049 | 0.6952 | 0.2510 | — | — |
| NFL | spreads | market | 6049 | 0.6934 | 0.2501 | 284 | 0.6922 |
| NFL | spreads | blend | 5787 | 0.6937 | 0.2503 | 284 | 0.6941 |
| NFL | totals | elo * | 6119 | 0.6935 | 0.2502 | 285 | 0.6954 |
| NFL | totals | glm | 6119 | 0.6944 | 0.2506 | — | — |
| NFL | totals | xgb | 6119 | 0.6954 | 0.2511 | — | — |
| NFL | totals | lgbm | 6119 | 0.6957 | 0.2512 | — | — |
| NFL | totals | ensemble | 6119 | 0.6946 | 0.2507 | — | — |
| NFL | totals | market | 6119 | 0.6933 | 0.2501 | 285 | 0.6936 |
| NFL | totals | blend | 5855 | 0.6937 | 0.2503 | 285 | 0.6938 |
| NBA | h2h | elo | 14132 | 0.6224 | 0.2166 | 1319 | 0.6056 |
| NBA | h2h | glm * | 14132 | 0.6188 | 0.2150 | 1319 | 0.6036 |
| NBA | h2h | xgb | 14132 | 0.6214 | 0.2163 | — | — |
| NBA | h2h | lgbm | 14132 | 0.6211 | 0.2162 | — | — |
| NBA | h2h | ensemble | 14132 | 0.6194 | 0.2154 | — | — |
| NBA | h2h | market | 10182 | 0.5967 | 0.2055 | — | — |
| NBA | h2h | blend | 8872 | 0.6002 | 0.2069 | — | — |
| NBA | spreads | elo * | 9263 | 0.6934 | 0.2501 | — | — |
| NBA | spreads | glm | 9263 | 0.6940 | 0.2504 | — | — |
| NBA | spreads | xgb | 9263 | 0.6946 | 0.2507 | — | — |
| NBA | spreads | lgbm | 9263 | 0.6948 | 0.2508 | — | — |
| NBA | spreads | ensemble | 9263 | 0.6939 | 0.2504 | — | — |
| NBA | spreads | market | 9263 | 0.6931 | 0.2500 | — | — |
| NBA | spreads | blend | 8064 | 0.6932 | 0.2500 | — | — |
| NBA | totals | elo * | 9301 | 0.6938 | 0.2503 | — | — |
| NBA | totals | glm | 9301 | 0.6944 | 0.2506 | — | — |
| NBA | totals | xgb | 9301 | 0.6948 | 0.2508 | — | — |
| NBA | totals | lgbm | 9301 | 0.6945 | 0.2507 | — | — |
| NBA | totals | ensemble | 9301 | 0.6941 | 0.2505 | — | — |
| NBA | totals | market | 9301 | 0.6931 | 0.2500 | — | — |
| NBA | totals | blend | 8095 | 0.6935 | 0.2502 | — | — |
| NHL | h2h | elo | 14421 | 0.6718 | 0.2395 | 1394 | 0.6926 |
| NHL | h2h | glm * | 14421 | 0.6703 | 0.2388 | 1394 | 0.6886 |
| NHL | h2h | xgb | 14421 | 0.6721 | 0.2397 | — | — |
| NHL | h2h | lgbm | 14421 | 0.6720 | 0.2396 | — | — |
| NHL | h2h | ensemble | 14421 | 0.6710 | 0.2391 | — | — |
| NHL | h2h | market | 10221 | 0.6673 | 0.2374 | — | — |
| NHL | h2h | blend | 8903 | 0.6676 | 0.2375 | — | — |
| NHL | spreads | elo * | 8903 | 0.6476 | 0.2276 | — | — |
| NHL | spreads | glm | 8903 | 0.6486 | 0.2280 | — | — |
| NHL | spreads | xgb | 8903 | 0.6491 | 0.2283 | — | — |
| NHL | spreads | lgbm | 8903 | 0.6484 | 0.2280 | — | — |
| NHL | spreads | ensemble | 8903 | 0.6479 | 0.2277 | — | — |
| NHL | spreads | market | 8903 | 0.6415 | 0.2248 | — | — |
| NHL | spreads | blend | 7583 | 0.6445 | 0.2262 | — | — |
| NHL | totals | elo | 9395 | 0.6942 | 0.2505 | — | — |
| NHL | totals | glm | 9395 | 0.6952 | 0.2510 | — | — |
| NHL | totals | xgb | 9395 | 0.6929 | 0.2499 | — | — |
| NHL | totals | lgbm * | 9395 | 0.6929 | 0.2499 | — | — |
| NHL | totals | ensemble | 9395 | 0.6930 | 0.2499 | — | — |
| NHL | totals | market | 9395 | 0.6931 | 0.2500 | — | — |
| NHL | totals | blend | 8229 | 0.6927 | 0.2498 | — | — |

## Information beyond the market

Positive improvement means blend beats market; intervals are date-clustered 95% bootstrap CIs (1,000 resamples). b intervals use 250 date-clustered coefficient refits. Coefficients are fit on pre-holdout OOF forecasts. CV blend scores are themselves season-forward. Intervals do not account for family selection or multiple testing.

| League | Market | Split | b [95% CI] | Market log loss | Blend log loss | Improvement [95% CI] |
|---|---|---|---:|---:|---:|---:|
| NFL | h2h | cv | 0.066 [-0.070, 0.226] | 0.6068 | 0.6093 | -0.0024 [-0.0047, -0.0003] |
| NFL | h2h | holdout | 0.066 [-0.070, 0.226] | 0.6070 | 0.6080 | -0.0011 [-0.0039, 0.0017] |
| NFL | spreads | cv | 0.358 [-0.289, 0.976] | 0.6934 | 0.6937 | -0.0003 [-0.0013, 0.0009] |
| NFL | spreads | holdout | 0.358 [-0.289, 0.976] | 0.6922 | 0.6941 | -0.0019 [-0.0049, 0.0015] |
| NFL | totals | cv | 0.279 [-0.306, 1.013] | 0.6933 | 0.6937 | -0.0004 [-0.0013, 0.0005] |
| NFL | totals | holdout | 0.279 [-0.306, 1.013] | 0.6936 | 0.6938 | -0.0002 [-0.0027, 0.0027] |
| NBA | h2h | cv | 0.027 [-0.084, 0.132] | 0.5999 | 0.6002 | -0.0003 [-0.0006, 0.0001] |
| NBA | spreads | cv | -1.146 [-2.775, 0.775] | 0.6931 | 0.6932 | -0.0000 [-0.0003, 0.0003] |
| NBA | totals | cv | 0.001 [-0.592, 0.600] | 0.6931 | 0.6935 | -0.0003 [-0.0010, 0.0003] |
| NHL | h2h | cv | 0.144 [-0.054, 0.343] | 0.6676 | 0.6676 | -0.0000 [-0.0005, 0.0005] |
| NHL | spreads | cv | 0.033 [-0.152, 0.233] | 0.6438 | 0.6445 | -0.0007 [-0.0012, -0.0002] |
| NHL | totals | cv | 0.672 [0.366, 0.973] | 0.6931 | 0.6927 | 0.0004 [-0.0005, 0.0013] |

## Betting simulation

Edges are probability minus implied probability at the actual available side price. Threshold maximizes CV ROI among 2/4/6/8/10 percentage points with at least 50 bets, otherwise 10%. Because the threshold is selected and summarized on the same CV seasons, CV ROI is optimistic and descriptive. Holdout thresholds are frozen. Pushes count toward stakes/bets with zero return. Missing spread/total juice assumes -110; moneylines are never synthesized. NHL archive zero puck-line placeholders and implausible values are rejected; valid nonzero puck lines are used where available. Flat drawdown uses units; Kelly results start from a bankroll of one, staking quarter Kelly capped at 2% per bet. Same-date bets share the day's initial bankroll. Zero bets means undefined ROI, shown as a dash.

| League | Market | Split | Threshold | Bets | Flat ROI | ROI 95% CI | Flat max DD | Quarter-Kelly return | Kelly max DD |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| NFL | h2h | cv | 6% | 170 | -4.93% | [-29.42%, 19.12%] | 21.99u | -23.67% | 37.83% |
| NFL | h2h | holdout | 6% | 0 | — | — | 0.00u | 0.00% | 0.00% |
| NFL | spreads | cv | 2% | 541 | -0.53% | [-8.06%, 7.87%] | 22.34u | -23.84% | 33.47% |
| NFL | spreads | holdout | 2% | 0 | — | — | 0.00u | 0.00% | 0.00% |
| NFL | totals | cv | 2% | 495 | -1.03% | [-9.72%, 7.39%] | 20.51u | -19.84% | 28.93% |
| NFL | totals | holdout | 2% | 0 | — | — | 0.00u | 0.00% | 0.00% |
| NBA | h2h | cv | 10% | 0 | — | — | 0.00u | 0.00% | 0.00% |
| NBA | spreads | cv | 10% | 0 | — | — | 0.00u | 0.00% | 0.00% |
| NBA | totals | cv | 2% | 88 | 3.10% | [-14.04%, 21.25%] | 8.64u | 3.86% | 9.56% |
| NHL | h2h | cv | 10% | 0 | — | — | 0.00u | 0.00% | 0.00% |
| NHL | spreads | cv | 2% | 110 | -17.40% | [-35.81%, 3.37%] | 25.19u | -19.56% | 27.29% |
| NHL | totals | cv | 2% | 287 | 3.23% | [-7.53%, 13.79%] | 18.82u | 16.09% | 27.62% |

## Leakage and limitations

All stored feature-as-of dates are asserted strictly before each game date, rather than merely sampled. A separate score perturbation test verifies that same-date results do not alter another same-date forecast. No same-game box scores are inputs. Shuffled-label logistic sanity results and base-rate log loss are stored per market. A >0.03 log-loss gain over Elo triggers a dominant standardized-GLM-feature removal diagnostic. Calibration tables use ten probability bins and are in results.json. Pushes and tied moneylines are omitted from binary scores and model training, but included as zero-return simulated bets.

Archive validation found swapped spread/total values. NBA handicaps outside ±40 and totals outside [100,350] are rejected; NHL zero handicaps, handicaps outside ±3 and totals outside [2,15] are rejected. The affected NBA spread/total CV evaluations were recomputed after this data correction; no moneyline holdout was re-evaluated and no spread/total holdout odds exist to revisit. Closing provenance is source-level: nfldata documentation and explicit archive closing fields. Individual quote timestamps, book identity, stale prices, execution limits and upstream data rights cannot be independently verified. NFL franchise code changes can reset team history; no travel, injuries or lineups are modeled. There is no possession adjustment. Missing-price seasons cannot support market or betting claims. A synthetic symmetric -110 spread/total market probability is 0.5, not a reconstructed bookmaker forecast. NHL ambiguous one-sided total juice is ignored. Calibration and bootstrap diagnostics are descriptive and not a guarantee of profit.

See [ODDS_SOURCES.md](ODDS_SOURCES.md) for every attempted source, license caveats and coverage. Raw responses remain cached; results and saved models are reproducible from those snapshots. No repository files outside the assigned output/data directories were edited.
