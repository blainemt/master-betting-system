# Price-free NHL game model: walk-forward results

Paper research only. Lower log loss and Brier are better; the market was not consulted. These retrospective results do not establish an edge against a closing price.

## Data and design

5,695 completed regular-season games from 2022-10-07 through 2026-12-02; season counts: {2022: 1312, 2023: 1312, 2024: 1312, 2025: 1312, 2026: 447}. Local NHL boxes supplemented by public NHL schedule and box-score results. All games in a date are featurized before any of that date is incorporated. The first season warms up features and trains the first scored season.
Logistic win model and Poisson total model (regularized, fixed specification) are fit on all earlier seasons only at each season boundary. Team state updates daily within the scored season. Features: Elo (K=20; 50 home points), 10-game goal and shot form shrunk by five prior games, rest and back-to-back, and save percentage of each team’s most recent prior starter, shrunk by 500 shots at .900. There is no actual game-day starting goalie input; this is a lagged proxy, not confirmation. Shot volume is not an xG estimate; no xG or travel feed was available. Raw NHL team IDs reset the Arizona/Utah franchise state at its 2024 and 2025 ID changes; this is a known rating and form limitation. No odds or prices enter.
Outcomes use NHL final score including overtime and the official one-goal shootout adjustment. Poisson is fit directly to final total goals, so totals are not derived from independent team goals and may be miscalibrated by the shootout convention. P(under) is one minus P(over) at these half-goal thresholds.
Listed closed ledger samples concern NBA/CBB/NFL or player-prop tails, not this game-level NHL result sample. The historical analysis is retrospective and exploratory, not a virgin prospective holdout.

## Moneyline scores

| Season | Games | Model log loss / Brier | Home-rate log loss / Brier | Plain Elo log loss / Brier |
|---|---:|---:|---:|---:|
| 2023-24 | 1312 | 0.6687 / 0.2374 | 0.6904 / 0.2486 | 0.6719 / 0.2391 |
| 2024-25 | 1312 | 0.6612 / 0.2347 | 0.6871 / 0.2470 | 0.6751 / 0.2407 |
| 2025-26 | 1312 | 0.6917 / 0.2491 | 0.6930 / 0.2499 | 0.7035 / 0.2542 |
| 2026-27 | 447 | 0.6609 / 0.2345 | 0.6934 / 0.2501 | 0.6827 / 0.2444 |
| All OOS | 4383 | 0.6725 / 0.2398 | 0.6905 / 0.2487 | 0.6834 / 0.2446 |

Home-rate baseline is each training set’s empirical home win fraction. Plain Elo is the fixed pregame Elo formula with home advantage; no fitting on test outcomes.

## Moneyline calibration: both team sides

One side per game can enter each bin; both sides together are complementary and not independent. Wilson intervals are descriptive, treating games as independent; small bins are very uncertain.

| Forecast bin | Sides | Mean forecast | Wins | Hit rate | 95% Wilson interval |
|---|---:|---:|---:|---:|---:|
| 0%–10% | 7 | 8.5% | 2 | 28.6% | 8.2%–64.1% |
| 10%–20% | 135 | 16.7% | 30 | 22.2% | 16.0%–29.9% |
| 20%–30% | 549 | 26.0% | 171 | 31.1% | 27.4%–35.1% |
| 30%–40% | 1429 | 35.5% | 570 | 39.9% | 37.4%–42.5% |
| 40%–50% | 2263 | 45.2% | 1060 | 46.8% | 44.8%–48.9% |
| 50%–60% | 2263 | 54.8% | 1203 | 53.2% | 51.1%–55.2% |
| 60%–70% | 1429 | 64.5% | 859 | 60.1% | 57.5%–62.6% |
| 70%–80% | 549 | 74.0% | 378 | 68.9% | 64.9%–72.6% |
| 80%–90% | 135 | 83.3% | 105 | 77.8% | 70.1%–84.0% |
| 90%–100% | 7 | 91.5% | 5 | 71.4% | 35.9%–91.8% |

## Total-goals probabilities

| Season | Line | Games | Observed over | Poisson log loss / Brier | Earlier-season rate log loss / Brier |
|---|---|---:|---:|---:|---:|
| 2023-24 | 5.5 | 1312 | 57.3% | 0.6874 / 0.2469 | 0.6836 / 0.2452 |
| 2023-24 | 6.5 | 1312 | 45.7% | 0.6951 / 0.2510 | 0.6913 / 0.2491 |
| 2024-25 | 5.5 | 1312 | 53.7% | 0.6900 / 0.2484 | 0.6951 / 0.2509 |
| 2024-25 | 6.5 | 1312 | 42.3% | 0.6802 / 0.2436 | 0.6861 / 0.2465 |
| 2025-26 | 5.5 | 1312 | 57.3% | 0.6833 / 0.2451 | 0.6824 / 0.2447 |
| 2025-26 | 6.5 | 1312 | 46.9% | 0.7003 / 0.2534 | 0.6915 / 0.2492 |
| 2026-27 | 5.5 | 447 | 58.2% | 0.6803 / 0.2436 | 0.6800 / 0.2435 |
| 2026-27 | 6.5 | 447 | 47.9% | 0.7008 / 0.2537 | 0.6930 / 0.2499 |
| All OOS | 5.5 | 4383 | 56.3% | 0.6862 / 0.2465 | 0.6863 / 0.2466 |
| All OOS | 6.5 | 4383 | 45.2% | 0.6928 / 0.2498 | 0.6900 / 0.2484 |

## Total calibration: over probabilities

| Line | Forecast bin | Games | Mean forecast | Observed over |
|---|---|---:|---:|---:|
| 5.5 | 40%–50% | 36 | 48.4% | 50.0% |
| 5.5 | 50%–60% | 3500 | 56.4% | 56.1% |
| 5.5 | 60%–70% | 827 | 62.5% | 58.2% |
| 5.5 | 70%–80% | 20 | 71.4% | 40.0% |
| 6.5 | 20%–30% | 2 | 29.6% | 0.0% |
| 6.5 | 30%–40% | 1484 | 38.1% | 42.5% |
| 6.5 | 40%–50% | 2768 | 42.9% | 46.9% |
| 6.5 | 50%–60% | 128 | 52.7% | 40.6% |
| 6.5 | 60%–70% | 1 | 61.2% | 100.0% |

## Reproduce

`python3 fetch_data.py` refreshes the compact public results snapshot (network required); `python3 score.py` scores it; `python3 -m unittest -v test_model.py` checks temporal isolation. `predict_today.py` creates a timestamped paper cohort. Python packages: numpy, scipy, scikit-learn.

The game-level database starts in 2022; the early season has cold-start team and goalie priors. In-season schedule corrections or missing API records can affect coverage. OOS model choices were specified before examining these scores, but data and research choices are still exploratory.

The first, immutable Dec 3 forward snapshot was produced before scheduled next-day rest was added to the generator. All four Dec 4 games include at least one team playing on Dec 3, so their captured forecasts use too-long rest for five such teams (SJS, NYI, CHI, BUF, SEA). Keep those forecasts as originally recorded for the preregistered cohort. The generator now counts a known prior scheduled game for rest/back-to-back without using its result; other form, Elo and goalie features still use completed prior-date games only. Tomorrow's forecast is a snapshot as of today, not an updated forecast after today's games.
