# NHL and football model report for Blaine

Completed 2026-11-04 17:03 UTC. Model `nhl-football-role-v1`. Local research and paper scoring only.

**The new models improve the simple historical baseline, but they do not establish a profitable replacement for the existing production models.** NHL shots/points and the covered NFL props still lose or tie the saved production model on matched 2025 tests. Keep those incumbents. The useful additions here are explicit NHL goals/assists/saves coverage, independent game-line probabilities, real college first-half models, and a scorer that refuses unsupported or unavailable legs. No bets were placed.

**Which types look most promising?** In the captured Dabble replay, NHL points More and assists Less are worth continued paper tracking. NHL SOG Less is closer to its forecast than several football Less types. NFL receiving-yard, receptions and rushing-yard Less remain overconfident on offered lines. Goals Less can look easy in historical distributions, but is excluded whenever Dabble does not offer it. Goalie saves are thin and require a confirmed starter. None is certified for scaling stakes.

## What changed

NHL player models use lagged TOI level and variance, PP exposure/rank, earlier shared-shift partners, opponent shots allowed, club goalie save history, and back-to-backs. Skater count probabilities integrate three TOI scenarios rather than one TOI estimate; residual dispersion removes the variance already explained by that mixture. Missing PP/shift history stays unknown. Saves retain a signed empirical residual distribution that includes early exits in the starter population. Individual confirmed-goalie effects and target-game linemate changes have not been historically validated; confirmation gates scoring eligibility rather than creating an invented bump.

NFL props add lagged snaps, team opportunity, targets/carries/attempts, catch rate, yards per target/carry and role volatility. Anytime TD is a binary scoring event, excluding passing-TD credit, and More-only. These are conditional-on-playing models; no current roster alone is treated as confirmation. New/low-history players inherit the prior implementation’s position and prior-season hierarchy. College/draft scouting, current weather and injury-driven role changes remain gaps.

Game lines use independent lagged team scoring/allowance and Elo strength, with season regression and rest. Supported families are moneyline, spread/puck line, total and each team total. CFB also has separate first-half spread, total and team-total targets from actual quarter scores. NFL first-half output is withheld: recent calibration-season half-score coverage is missing. There is no market probability or Kalshi ask in a model feature. NHL full-game outcomes include official overtime/shootout final scoring.

## Chronological evidence

Fold 1 fits through season 2023, calibrates on 2024 and tests 2025. Fold 2 fits through 2024, calibrates on 2025 and tests 2026. NHL seasons use their starting year. Whole dates are held out of every player/team history until after prediction. Model parameters are fixed in source; no candidate is chosen because it won a new test. Earlier repository research already examined these seasons, so this is development evidence requiring a new prospective test.

Player log loss below averages the fixed threshold ladder, not just actively offered normal lines. Lower is better. These population results include low-volume players and easy thresholds. They cannot certify a normal-line edge.

| Sport | Stat | Test season | Threshold rows | Simple baseline LL | New LL | New Brier |
|---|---|---|---|---|---|---|
| NHL | assists | 2025 | 94460 | 0.3433 | 0.3371 | 0.1042 |
| NHL | assists | 2026 | 17710 | 0.3467 | 0.3384 | 0.1051 |
| NHL | goals | 2025 | 94460 | 0.2419 | 0.2366 | 0.0687 |
| NHL | goals | 2026 | 17710 | 0.2477 | 0.2414 | 0.0703 |
| NHL | points | 2025 | 94460 | 0.4351 | 0.4299 | 0.1393 |
| NHL | points | 2026 | 17710 | 0.4416 | 0.4336 | 0.1406 |
| NHL | goalie saves | 2025 | 7872 | 0.5808 | 0.5780 | 0.1964 |
| NHL | goalie saves | 2026 | 1470 | 0.5870 | 0.5808 | 0.1973 |
| NHL | SOG | 2025 | 188920 | 0.4733 | 0.4710 | 0.1548 |
| NHL | SOG | 2026 | 35420 | 0.4707 | 0.4666 | 0.1530 |
| NFL | anytime TD | 2025 | 6396 | 0.4408 | 0.4264 | 0.1348 |
| NFL | anytime TD | 2026 | 2735 | 0.4375 | 0.4208 | 0.1325 |
| NFL | passing yards | 2025 | 2076 | 0.5630 | 0.5478 | 0.1839 |
| NFL | passing yards | 2026 | 831 | 0.5730 | 0.5694 | 0.1932 |
| NFL | receiving yards | 2025 | 17112 | 0.3277 | 0.3232 | 0.0997 |
| NFL | receiving yards | 2026 | 7374 | 0.3374 | 0.3328 | 0.1037 |
| NFL | receptions | 2025 | 17112 | 0.3428 | 0.3365 | 0.1065 |
| NFL | receptions | 2026 | 7374 | 0.3519 | 0.3411 | 0.1080 |
| NFL | rushing yards | 2025 | 7251 | 0.3449 | 0.3415 | 0.1066 |
| NFL | rushing yards | 2026 | 2988 | 0.3353 | 0.3341 | 0.1054 |

[Raw versus calibrated losses](raw_vs_calibrated.json) also shows when the earlier-season CDF correction helps or hurts each later test. A fitted calibrator is not automatically a held-out improvement.

The stronger test is the same player, game, line and outcome against the existing saved production forecast:

| Sport | Stat | Matched rows | Production LL | New LL | Production − new LL 95% game CI |
|---|---|---|---|---|---|
| NHL | SOG | 141690 | 0.4463 | 0.4484 | [-0.0027, -0.0014] |
| NHL | points | 94460 | 0.4281 | 0.4299 | [-0.0026, -0.0009] |
| NFL | receptions | 3437 | 0.4280 | 0.4283 | [-0.0049, 0.0042] |
| NFL | receiving yards | 3437 | 0.4029 | 0.4112 | [-0.0142, -0.0028] |
| NFL | passing yards | 532 | 0.6609 | 0.6704 | [-0.0286, 0.0090] |
| NFL | rushing yards | 1447 | 0.4392 | 0.4449 | [-0.0164, 0.0048] |

A negative interval favors production. These results are why this directory does not silently replace operational models. Goals, assists, saves and football TDs lack a matching saved production benchmark here.

## Actual Dabble lines: More/Less versus break-even

The table uses the earliest captured offered line for each player/stat/game/side, then retains estimates in the requested 60–75% band. It is a retrospective replay of all such offers, not a record of selected bets or fills. Event start, both teams and opponent must match; only offered sides exist. All distinct-line results and five-point buckets are also retained in [dabble_metrics.json](dabble_metrics.json). Multiple players/markets in a game remain correlated. Intervals bootstrap whole games.

The comparison reference is 57.7%: the mathematical per-leg threshold for two equal, independent legs at an assumed 3× all-or-nothing payout. Actual Dabble payout, shields, boosts, ties and same-game adjustments control the entry’s break-even. No individual Dabble-leg ROI is invented.

| Sport | Stat | Side | N / games | Mean model p | Hit rate | 95% game CI | Hit − reference |
|---|---|---|---|---|---|---|---|
| NFL | anytime TD | More | 1 / 1 | 60.2% | 100.0% | — | +42.3pp |
| NFL | passing yards | Less | 2 / 2 | 68.2% | 100.0% | — | +42.3pp |
| NFL | receiving yards | Less | 72 / 13 | 66.8% | 55.6% | 42.7–65.4% | -2.2pp |
| NFL | receiving yards | More | 12 / 10 | 66.5% | 58.3% | 28.5–84.6% | +0.6pp |
| NFL | receptions | Less | 32 / 11 | 65.7% | 53.1% | 38.7–69.2% | -4.6pp |
| NFL | receptions | More | 11 / 9 | 66.5% | 72.7% | 53.8–100.0% | +15.0pp |
| NFL | rushing yards | Less | 26 / 12 | 67.6% | 46.2% | 30.0–62.5% | -11.6pp |
| NFL | rushing yards | More | 5 / 5 | 65.5% | 20.0% | 0.0–60.0% | -37.7pp |
| NHL | assists | Less | 344 / 40 | 68.1% | 65.4% | 60.8–70.2% | +7.7pp |
| NHL | goals | Less | 229 / 40 | 70.9% | 60.7% | 54.5–67.1% | +3.0pp |
| NHL | points | Less | 229 / 40 | 66.1% | 62.9% | 57.9–67.9% | +5.1pp |
| NHL | points | More | 59 / 30 | 62.4% | 81.4% | 70.4–91.2% | +23.6pp |
| NHL | goalie saves | Less | 15 / 14 | 64.6% | 80.0% | 62.5–93.3% | +22.3pp |
| NHL | goalie saves | More | 2 / 2 | 64.5% | 100.0% | — | +42.3pp |
| NHL | SOG | Less | 216 / 40 | 65.6% | 63.4% | 57.4–69.6% | +5.7pp |
| NHL | SOG | More | 23 / 17 | 62.9% | 60.9% | 38.1–80.0% | +3.1pp |

Tiny passing/saves/TD samples are uninformative. Positive retrospective results are candidates for forward tracking, not certified probabilities. In particular, an 80% realized result in a bucket forecast near 63% is not evidence that a new 80% prediction is calibrated. Anytime TD More raw-receipt replay: 189 offers / 12 games, mean p 22.2%, hit 27.5%.

All distinct offered settled sides: 8,500; integer pushes excluded: 0. Join/timing/coverage exclusions (raw repeated snapshot rows): `{"event/team/opponent mismatch": 1107, "future board rows": 624, "no unique played identity/date/stat row": 7135, "unsupported stat rows": 1500}`. Goal Less history applies only to players/boards that actually offered it.

## Game lines and Kalshi’s 75–95% band

The next table pools only 2026 test predictions in the requested band, across the fixed tested lines and both directions. Rows are correlated threshold events, not independent legs. “Hit” close to mean p supports a distribution; it says nothing about whether an ask is cheap. Exact-line, direction, season and five-point evidence is in [RELIABILITY.csv](RELIABILITY.csv) and [CALIBRATION.md](CALIBRATION.md).

| Sport | Family | N / games | Mean p | Hit | 95% game CI |
|---|---|---|---|---|---|
| NHL | MONEYLINE | 3 / 3 | 78.9% | 33.3% | — |
| NHL | SPREAD | 162 / 162 | 79.2% | 76.5% | 70.4–83.3% |
| NHL | TEAM_TOTAL_AWAY | 443 / 246 | 81.4% | 79.2% | 75.7–82.6% |
| NHL | TEAM_TOTAL_HOME | 452 / 246 | 80.8% | 79.9% | 76.6–82.9% |
| NHL | TOTAL | 505 / 246 | 83.7% | 85.7% | 82.3–89.5% |
| NFL | MONEYLINE | 15 / 15 | 77.8% | 86.7% | 66.7–100.0% |
| NFL | SPREAD | 338 / 121 | 84.3% | 86.4% | 82.1–90.7% |
| NFL | TEAM_TOTAL_AWAY | 249 / 121 | 84.9% | 83.1% | 78.6–87.4% |
| NFL | TEAM_TOTAL_HOME | 263 / 121 | 85.8% | 85.9% | 81.8–89.5% |
| NFL | TOTAL | 178 / 121 | 80.2% | 77.5% | 71.5–83.1% |
| CFB | 1H_SPREAD | 1694 / 602 | 86.0% | 85.8% | 83.8–87.8% |
| CFB | 1H_TEAM_TOTAL_AWAY | 917 / 548 | 84.7% | 84.0% | 81.2–86.8% |
| CFB | 1H_TEAM_TOTAL_HOME | 825 / 508 | 83.9% | 85.0% | 82.1–87.9% |
| CFB | 1H_TOTAL | 1015 / 602 | 84.5% | 86.8% | 84.7–88.9% |
| CFB | MONEYLINE | 305 / 305 | 86.3% | 83.0% | 78.7–86.9% |
| CFB | SPREAD | 1503 / 602 | 86.1% | 85.4% | 83.1–87.4% |
| CFB | TEAM_TOTAL_AWAY | 984 / 602 | 85.2% | 83.2% | 80.7–85.9% |
| CFB | TEAM_TOTAL_HOME | 986 / 602 | 85.3% | 85.4% | 82.9–87.7% |
| CFB | TOTAL | 1697 / 602 | 83.9% | 84.0% | 81.9–85.9% |

NHL moneyline calibration shifts between seasons and is not ready for promotion. CFB margin/spread and some first-half/total buckets have the most useful high-probability support, but MAC weekday subsets and exact prices are much thinner than the all-game sample. The independent Tuesday–Thursday MAC game counts are 23 in 2025 and 5 in 2026; that does not certify this week’s MACtion. [cfb_game_metrics.json](cfb_game_metrics.json) separates that subset from Saturdays. Newly final CFB summaries are captured locally rather than left out of the next-slate team history. No first-half target is obtained by halving the final score.

NHL requested over thresholds, on all 2026 test games:

| Over line | Games | Mean p | Hit | 95% game CI |
|---|---|---|---|---|
| 3.5 | 246 | 88.3% | 90.7% | 87.0–94.3% |
| 4.5 | 246 | 79.4% | 82.9% | 78.4–87.8% |
| 5.5 | 246 | 59.2% | 58.9% | 52.8–65.9% |

The separate game-lines/finals capture is read directly. Historical “close” fields fetched after a game are excluded from contemporaneous price proof. The Kalshi replay contains actual recorded pregame asks paired to final scores. Assumed general taker fees use a multiplier of 1 and centicent rounding, [per Kalshi’s official schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf). Series-specific fees, size/depth, fill slippage and combo maker pricing are not certified by these rows.

| Sport | Market | Side | N / games | Hit | Mean ask + fee | Mean net per $1 payout | 95% game CI |
|---|---|---|---|---|---|---|---|
| NFL | SPREAD | No | 342 / 14 | 69.0% | 74.1% | $-0.051 | [$-0.147, $+0.047] |
| NFL | SPREAD | Yes | 342 / 14 | 31.0% | 29.6% | $+0.014 | [$-0.083, $+0.110] |
| NFL | TOTAL | No | 266 / 14 | 50.8% | 51.9% | $-0.012 | [$-0.166, $+0.142] |
| NFL | TOTAL | Yes | 266 / 14 | 49.2% | 51.9% | $-0.027 | [$-0.181, $+0.128] |
| NHL | SPREAD | No | 200 / 50 | 75.0% | 78.2% | $-0.032 | [$-0.101, $+0.026] |
| NHL | SPREAD | Yes | 200 / 50 | 25.0% | 28.0% | $-0.030 | [$-0.087, $+0.036] |
| NHL | TOTAL | No | 450 / 50 | 35.8% | 57.3% | $-0.215 | [$-0.286, $-0.153] |
| NHL | TOTAL | Yes | 450 / 50 | 64.2% | 67.6% | $-0.034 | [$-0.104, $+0.041] |

No family has an independent positive-return certificate. There is no contemporaneous CFB ask/final join or historical Kalshi team-total/moneyline proof in this replay. Apparent screen edges on those types stay paper-only.

## Use in daily builds

Refresh the next slate and score it without touching the live app, recorder, frozen lists, existing real bets or combo builder:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_nhl_fb_2026-11-03/run.py --date 2026-11-04 --days 4 --refresh-public
```

Use the actual slate date. `--entry-break-even` may be supplied only when calculated from the real entry payout; its default is unknown. `scorer.py --offers FILE.json` also accepts normalized explicit offers on verified future schedule events. See [USAGE.md](USAGE.md) for schema and reproducibility.

The dated run scored 8,641 offers across 66 future games, with 1,088 passing exact-line calibration support and 0 passing the other preliminary screens. **0 qualify as proven betting edges.** These counts reflect the saved capture, not a promise that the quote is current when this report is read. [Dated CSV](scores_2026-11-04.csv) and [full compressed output](scores_2026-11-04.json.gz) include `model_p`, `raw_p`, team, offered side/line, exact Kalshi ticker/ask, fee assumption, edge, evidence and exclusions.

A bucket must have at least 100 exact-line observations and 30 games in each fold, with its entire 95% calibration-error interval inside ±5 percentage points. Quotes older than 30 minutes, missing goalie/participation confirmation, missing Dabble payout and large model/market disagreements fail their screens. Independent priced-edge proof is a separate gate; currently every new challenger row remains `eligible_for_daily_build=false`. Existing production models remain in place.

For daily paper builds, keep one leg per game to avoid treating correlated rows as independent and follow Blaine’s one-player-per-entry and one-points-prop-per-team rules. That is an integration instruction, not a new combo builder. Recheck actual goal-Less availability and confirmed goalies near start. Validate the paper selections prospectively, including line changes and entry payouts, before scaling.

Full rebuild: `python3 research/codex_nhl_fb_2026-11-03/run.py --date 2026-11-04 --days 4 --rebuild --refresh-public`. This needs the existing source caches; compact trusted-local model bundles and calibration support are committed for daily scoring. Full OOS rows and raw public receipts remain generated local artifacts with hashes. No deletions, pushes, trades, server restarts or recorder restarts are performed by these scripts.

Saved verification: 18 passed; all 58 compressed models loaded and produced finite predictions. [Verification record](VERIFICATION.json).
