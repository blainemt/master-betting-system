# NHL price-free model v2

Paper research. On 4,383 historical games, v2's log loss / Brier were **0.6710 / 0.2392**, compared with **0.6725 / 0.2398 for v1**, **0.6834 / 0.2446 for Elo** and **0.6903 / 0.2486 for the earlier-games home-win rate**. Lower is better. The small v2 improvement over v1 is uncertain: the paired 95% bootstrap intervals for the difference include zero, and neither comparison survives Holm correction. These are previously exposed historical games, not fresh validation.

Four December 4 forecasts were frozen at 03:20:19 PT, at least 12 hours before the first scheduled start. They are in `predictions_2026-12-04.jsonl`. They are not recommendations or bets. The forward plan is in `PREREG_NOTE.md`.

## What v2 adds and what is missing

V2 uses v1's pregame Elo, last-ten goal and shot form, days since the last game and back-to-back indicator, and the most recent prior starter's past save percentage as a proxy. It adds a ten-game all-situations shots-on-goal share, shrunk towards 50%, and approximate great-circle distance between the previous game's home arena and the next game's home arena. Travel uses approximate coordinates and assumes the home arena, so neutral sites, moves, and actual routes can be wrong. It does not infer actual flights. The unchanged raw team IDs split Arizona/Utah franchise history as in v1.

There is **no confirmed/probable game-day starter input, GSAx, 5v5 shot or xG share, special-teams feature, or injury feature**. MoneyPuck's public CSV request returned a data-license page, not CSV; the existing compact historical boxes do not contain the needed strength-state, xG, injury or historic pregame starter snapshots. Using the eventual starting goalie would leak information. Thus this is a limited v2, not the full requested feature set. The extra shot share is all situations, not Corsi or 5v5. Same-day information after the freeze is not included.

Historical games come from the v1 NHL schedule and box-score snapshot through December 2. All games on each date are featurized before that date updates any state. The v2 logistic model refits on earlier dates for each date. The Platt calibrator is fitted only to earlier out-of-sample v2 predictions and their outcomes, with at least 100 such games; the first 110 scored games are uncalibrated. The v1 comparison uses its saved original season-refit OOS probabilities, not a new v1 fit. Elo is the original fixed formula. The home baseline here refits daily, explaining its small difference from v1's published season-refit baseline. Today's training additionally uses the 12 completed December 3 NHL API box scores saved in `dec03_prior_boxes.json`. The model uses no market prices.

## Historical comparison

95% intervals resample entire games 2,000 times with a fixed seed. Differences are v2 minus comparator, so negative favors v2. Bootstrap two-sided tail probabilities are approximate; Holm adjusts the six shown metric/comparator tests together. Game resampling does not account for correlations across dates or shared teams. Each sample has one home-win outcome per game.

| Comparator | Metric | Difference | 95% interval | Holm p |
|---|---|---:|---:|---:|
| v1 | log loss | -0.00155 | [-0.00479, 0.00193] | 0.740 |
| v1 | Brier | -0.00058 | [-0.00197, 0.00091] | 0.740 |
| Elo | log loss | -0.01247 | [-0.01781, -0.00680] | 0.006 |
| Elo | Brier | -0.00545 | [-0.00791, -0.00291] | 0.006 |
| Home rate | log loss | -0.01937 | [-0.02493, -0.01396] | 0.006 |
| Home rate | Brier | -0.00939 | [-0.01203, -0.00685] | 0.006 |

Intervals are unadjusted; the p-values use the specified six-test Holm family. The historical sample and model choices have already been explored. These comparisons cannot establish an edge against a market.

Both-team-side calibration; each game contributes at most one side per listed bin:

| Probability | Sides | Mean predicted | Observed wins |
|---|---:|---:|---:|
| 70–80% | 227 | 73.0% | 77.5% |
| 80–90% | 21 | 84.2% | 81.0% |

The 80–90% bin is particularly small. This is descriptive, and the prior v1 bin behavior cannot be assumed to persist.

## Market coverage

The named as-of archive contains no NHL capture. The read-only `data/odds_hist.db` has NHL events, but its NHL `prop_lines` contain only `player_points` and `player_shots_on_goal`, with snapshots ending October 21, 2026. There is no game moneyline or game total in that table; its `events` table has no prices. Thus no timestamp-matched, de-vigged game market, closing comparison, executable ask, fee calculation, or paper ROI can be reported. No Kalshi call was made. This is a coverage finding for the inspected archives, not proof that no independent archive exists anywhere.

## First v1 assessment is pending

The v1 prereg defines its initial cohort as **all games in its first snapshot**, which has 12 games on December 3 and four on December 4. Although the 12 December 3 games are final, the four December 4 games have not started. The prereg requires waiting until the entire cohort settles; scoring just the 12 as the initial cohort would change that rule. The existing nine-game partial grade was already exposed and is not a final assessment. No v1 full-cohort score is claimed here.

A local cron entry schedules `score_v1_when_settled.py` at 07:45 PT on December 5–12, 2026. The script checks the independent named archives **before** loading outcomes, requires all 16 original games to be final with the same teams, then writes the initial scores, both-side calibration, outcomes, and its scored-look row. It fails closed for changed archives, postponed/cancelled games, or any mismatch, requiring manual prereg review. It does not handle the seven-day postponement and void rules automatically; if encountered it leaves the assessment pending. Its date gate prevents scoring in later years. The existing v1 PREREG and frozen forecasts remain unchanged. The look ledger contains a planned entry and records the previously exposed partial look.

## Reproduce and checks

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 backtest.py` regenerates `oos_predictions.csv` and `oos_results.json` from the existing v1 files. Run `python3 -m unittest discover -s . -p 'test_*.py' -v` in this folder for date isolation tests. `predict_today.py` refuses to overwrite a freeze, refuses an incomplete prior slate or started game, and writes only on December 4 PT. The data and code hashes are recorded in each frozen forecast. Source links: NHL [score endpoint](https://api-web.nhle.com/v1/score/2026-12-03) and [December 4 schedule](https://api-web.nhle.com/v1/schedule/2026-12-04).
