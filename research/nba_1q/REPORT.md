# NBA first-quarter points and rebounds — RESEARCH

Default off (`NBA_1Q_MODEL=1` explicitly enables research inference). No app/server integration, no wagers, no changes to frozen lists or real bets.

## Data and accounting

Public ESPN summary play-by-play (`https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=ID`), local full summaries plus `data/nba_factors/summary_slim/` joined to `data/raw/nba_box/`. Slim scoring flags are reconstructed from successful-shot text and score increments. Full summaries take precedence. New fetches are cached only in `data/nba_1q/summary/`; refresh is sequential, at most one request per 1.1 seconds. The Oct 21–30 scoreboard audit downloaded 35 missing completed summaries. Existing historical coverage is regular-season focused; this is not a claim of every NBA postseason game.

Coverage: 3,772 games, 81,132 player-games, 2023-10-24 through 2026-10-30 (ESPN UTC calendar dates). Points mismatch: **0.2206%** (179); rebounds mismatch: **0.7297%** (592). Both exceed 99% agreement. Parse errors: 0.

Validation compares all-period derived player totals against full-game box scores, not Q1 versus full-game totals. Rebounds require an athlete participant and exact Offensive/Defensive Rebound type; team/deadball rebounds are excluded. Residual discrepancies can reflect ESPN attribution corrections. Games with any scoring attribution mismatch are excluded from modeling; rebound discrepancies are reported rather than silently rewritten. Starters initialize the Q1 floor, substitutions credit elapsed minutes to the outgoing player, and remaining players are credited to the horn. This is an estimate without official stint reconciliation. Assists use the second participant on successful assisted shots. Pace is FGA + 0.44 FTA + TOV, a proxy rather than exact possessions.

Derived data: `data/nba_1q/player_q1.pkl`. UTC date batching is conservative: features use dates strictly earlier than the target date, including no same-day updates. No full-game prediction cache was assumed to be point-in-time. Instead, rolling last-5/10 full-game expectations are the pregame projection and baseline line proxy. Historical realized starter flag and minutes are used only as prior-game inputs; current-game role is used only for evaluation strata.

## Frozen design and forward splits

- train: 2023-11-02–2025-04-13; 49,071 player-games / 2,380 games.
- calibration: 2025-10-21–2025-12-31; 9,372 player-games / 444 games.
- test: 2026-01-01–2026-10-30; 16,173 player-games / 766 games.

At least five prior player games are required for evaluation. There is no survivor filter based on future games, but these results are conditional on playing and do not model DNP/void risk. The last complete season is split into early calibration and later holdout, as explicitly allowed by this task; it is not a wholly untouched full-season holdout. Current-season results are also separated in the metrics artifact. Data-accounting bugs were corrected before the final rerun; no model hyperparameters were tuned to holdout outcomes.

Features: rolling Q1/full-game form, shrunk player Q1 share with historical position priors, expected starter rate and Q1/full-game minutes, prior team pace and opponent Q1 scoring/rebound allowance, home/away and rest. Position priors are pooled across roles; expected starter/minutes features provide role conditioning. Opponent rebound allowance is an empirical player-rebound proxy, not a rebound-chance tracking statistic.

Families fixed before evaluation: Poisson GLM, histogram Poisson boosting, XGBoost Poisson, LightGBM Poisson, empirical count classifier (ExtraTrees), and equal-probability GLM/empirical/LightGBM ensemble. The empirical count distribution preserves 0/2/3-point lumpiness and models zero mass directly. Parametric families use training-only variance/mean dispersion (not separately fit by role; role enters their mean). Seed 20261030, two training threads. Family selection uses raw nearest-strike log loss on calibration data only; isotonic calibration is fitted only there. Both selected families are empirical. There is no subsequent test-driven rescue of the failed ladder calibrator.

Baseline: mean = 0.27 × rolling full-game expectation; NB variance/mean 2.4 for points, 1.3 for rebounds. Nearest strike = floor(baseline mean)+0.5, bounded to 0.5–12.5; ladder = all half-point strikes through mean+3, capped at 12.5. One over label per strike is scored; Less is its exact complement, so Brier/log loss are identical for the two sides. Ladder rows within a player-game are correlated and do not represent independent bets.

## Out-of-sample metrics

| Stat / lines / role | Family | n | Brier | Log loss | ECE (10 bins) |
|---|---|---:|---:|---:|---:|
| points / nearest / all | baseline | 16,173 | 0.23118 | 0.65387 | 0.00798 |
| points / nearest / all | model | 16,173 | 0.22328 | 0.64159 | 0.00973 |
| points / nearest / starters | baseline | 7,613 | 0.25749 | 0.70907 | 0.07226 |
| points / nearest / starters | model | 7,613 | 0.25554 | 0.71887 | 0.05526 |
| points / nearest / bench | baseline | 8,560 | 0.20778 | 0.60478 | 0.07934 |
| points / nearest / bench | model | 8,560 | 0.19459 | 0.57286 | 0.03384 |
| points / nearest / 2025-26_holdout | baseline | 14,754 | 0.23180 | 0.65508 | 0.00520 |
| points / nearest / 2025-26_holdout | model | 14,754 | 0.22396 | 0.64352 | 0.01595 |
| points / nearest / 2026-27_to_date | baseline | 1,419 | 0.22467 | 0.64130 | 0.06885 |
| points / nearest / 2026-27_to_date | model | 1,419 | 0.21625 | 0.62157 | 0.05990 |
| points / ladder / all | baseline | 103,038 | 0.18319 | 0.54754 | 0.02633 |
| points / ladder / all | model | 103,038 | 0.18480 | 0.89842 | 0.05055 |
| points / ladder / starters | baseline | 56,874 | 0.19556 | 0.57868 | 0.04460 |
| points / ladder / starters | model | 56,874 | 0.20586 | 1.09758 | 0.09158 |
| points / ladder / bench | baseline | 46,164 | 0.16796 | 0.50918 | 0.07725 |
| points / ladder / bench | model | 46,164 | 0.15886 | 0.65305 | 0.03404 |
| points / ladder / 2025-26_holdout | baseline | 93,394 | 0.18331 | 0.54762 | 0.02547 |
| points / ladder / 2025-26_holdout | model | 93,394 | 0.18488 | 0.88560 | 0.05263 |
| points / ladder / 2026-27_to_date | baseline | 9,644 | 0.18209 | 0.54675 | 0.07343 |
| points / ladder / 2026-27_to_date | model | 9,644 | 0.18397 | 1.02262 | 0.07030 |
| rebounds / nearest / all | baseline | 16,173 | 0.22535 | 0.64112 | 0.00671 |
| rebounds / nearest / all | model | 16,173 | 0.22125 | 0.63549 | 0.01928 |
| rebounds / nearest / starters | baseline | 7,613 | 0.24830 | 0.69084 | 0.07649 |
| rebounds / nearest / starters | model | 7,613 | 0.24914 | 0.70140 | 0.06647 |
| rebounds / nearest / bench | baseline | 8,560 | 0.20494 | 0.59690 | 0.07586 |
| rebounds / nearest / bench | model | 8,560 | 0.19645 | 0.57687 | 0.02667 |
| rebounds / nearest / 2025-26_holdout | baseline | 14,754 | 0.22506 | 0.64043 | 0.00690 |
| rebounds / nearest / 2025-26_holdout | model | 14,754 | 0.22141 | 0.63542 | 0.02202 |
| rebounds / nearest / 2026-27_to_date | baseline | 1,419 | 0.22841 | 0.64827 | 0.02428 |
| rebounds / nearest / 2026-27_to_date | model | 1,419 | 0.21961 | 0.63626 | 0.04066 |
| rebounds / ladder / all | baseline | 74,144 | 0.11878 | 0.37345 | 0.00682 |
| rebounds / ladder / all | model | 74,144 | 0.12042 | 0.56366 | 0.02803 |
| rebounds / ladder / starters | baseline | 37,251 | 0.13981 | 0.43345 | 0.02987 |
| rebounds / ladder / starters | model | 37,251 | 0.14457 | 0.71474 | 0.05330 |
| rebounds / ladder / bench | baseline | 36,893 | 0.09754 | 0.31288 | 0.04045 |
| rebounds / ladder / bench | model | 36,893 | 0.09605 | 0.41111 | 0.01924 |
| rebounds / ladder / 2025-26_holdout | baseline | 67,538 | 0.11835 | 0.37245 | 0.00620 |
| rebounds / ladder / 2025-26_holdout | model | 67,538 | 0.12009 | 0.56012 | 0.02856 |
| rebounds / ladder / 2026-27_to_date | baseline | 6,606 | 0.12308 | 0.38375 | 0.02293 |
| rebounds / ladder / 2026-27_to_date | model | 6,606 | 0.12386 | 0.59983 | 0.03548 |

## Confident tail (one preferred side per strike, p ≥ 60%)

| Stat / lines / role | Family | Tail n | Share | Mean claim | Hit rate |
|---|---|---:|---:|---:|---:|
| points / nearest / all | baseline | 8,314 | 51.41% | 66.14% | 66.53% |
| points / nearest / all | model | 8,797 | 54.39% | 71.35% | 69.84% |
| points / nearest / starters | baseline | 2,907 | 38.18% | 63.37% | 51.87% |
| points / nearest / starters | model | 2,546 | 33.44% | 65.75% | 53.97% |
| points / nearest / bench | baseline | 5,407 | 63.17% | 67.63% | 74.40% |
| points / nearest / bench | model | 6,251 | 73.03% | 73.63% | 76.31% |
| points / ladder / all | baseline | 85,023 | 82.52% | 79.40% | 76.78% |
| points / ladder / all | model | 79,619 | 77.27% | 84.32% | 79.02% |
| points / ladder / starters | baseline | 46,176 | 81.19% | 78.37% | 74.55% |
| points / ladder / starters | model | 42,713 | 75.10% | 84.98% | 75.33% |
| points / ladder / bench | baseline | 38,847 | 84.15% | 80.63% | 79.42% |
| points / ladder / bench | model | 36,906 | 79.95% | 83.54% | 83.28% |
| rebounds / nearest / all | baseline | 8,197 | 50.68% | 68.94% | 69.99% |
| rebounds / nearest / all | model | 10,158 | 62.81% | 70.92% | 69.66% |
| rebounds / nearest / starters | baseline | 3,375 | 44.33% | 66.30% | 58.93% |
| rebounds / nearest / starters | model | 4,123 | 54.16% | 66.53% | 60.00% |
| rebounds / nearest / bench | baseline | 4,822 | 56.33% | 70.78% | 77.73% |
| rebounds / nearest / bench | model | 6,035 | 70.50% | 73.91% | 76.26% |
| rebounds / ladder / all | baseline | 65,394 | 88.20% | 86.08% | 86.65% |
| rebounds / ladder / all | model | 66,582 | 89.80% | 89.35% | 86.57% |
| rebounds / ladder / starters | baseline | 32,455 | 87.13% | 84.14% | 83.47% |
| rebounds / ladder / starters | model | 33,172 | 89.05% | 87.99% | 83.09% |
| rebounds / ladder / bench | baseline | 32,939 | 89.28% | 87.99% | 89.79% |
| rebounds / ladder / bench | model | 33,410 | 90.56% | 90.70% | 90.03% |

## Reliability (nearest strike, all players)

| Stat | Family | Probability bin | n | Mean probability | Observed over rate |
|---|---|---|---:|---:|---:|
| points | baseline | 0.0–0.1 | 71 | 0.066 | 0.042 |
| points | baseline | 0.1–0.2 | 229 | 0.160 | 0.135 |
| points | baseline | 0.2–0.3 | 1,300 | 0.268 | 0.258 |
| points | baseline | 0.3–0.4 | 6,714 | 0.361 | 0.359 |
| points | baseline | 0.4–0.5 | 7,859 | 0.440 | 0.428 |
| points | model | 0.0–0.1 | 321 | 0.049 | 0.072 |
| points | model | 0.1–0.2 | 1,939 | 0.152 | 0.183 |
| points | model | 0.2–0.3 | 1,198 | 0.249 | 0.270 |
| points | model | 0.3–0.4 | 5,285 | 0.359 | 0.366 |
| points | model | 0.4–0.5 | 5,857 | 0.454 | 0.456 |
| points | model | 0.5–0.6 | 1,519 | 0.523 | 0.527 |
| points | model | 0.6–0.7 | 12 | 0.666 | 0.917 |
| points | model | 0.7–0.8 | 3 | 0.775 | 1.000 |
| points | model | 0.8–0.9 | 1 | 0.812 | 0.000 |
| points | model | 0.9–1.0 | 22 | 1.000 | 0.636 |
| rebounds | baseline | 0.0–0.1 | 161 | 0.065 | 0.075 |
| rebounds | baseline | 0.1–0.2 | 550 | 0.157 | 0.136 |
| rebounds | baseline | 0.2–0.3 | 2,319 | 0.270 | 0.251 |
| rebounds | baseline | 0.3–0.4 | 5,167 | 0.353 | 0.347 |
| rebounds | baseline | 0.4–0.5 | 4,621 | 0.449 | 0.449 |
| rebounds | baseline | 0.5–0.6 | 3,355 | 0.541 | 0.546 |
| rebounds | model | 0.0–0.1 | 670 | 0.068 | 0.085 |
| rebounds | model | 0.1–0.2 | 946 | 0.142 | 0.166 |
| rebounds | model | 0.2–0.3 | 1,948 | 0.244 | 0.264 |
| rebounds | model | 0.3–0.4 | 5,674 | 0.348 | 0.356 |
| rebounds | model | 0.4–0.5 | 3,627 | 0.435 | 0.478 |
| rebounds | model | 0.5–0.6 | 2,521 | 0.535 | 0.545 |
| rebounds | model | 0.6–0.7 | 665 | 0.642 | 0.650 |
| rebounds | model | 0.7–0.8 | 113 | 0.701 | 0.673 |
| rebounds | model | 0.9–1.0 | 9 | 0.997 | 0.556 |

Full role/ladder reliability bins and family calibration scores are in `metrics.json`. Paired date-cluster bootstrap (1,000 resamples) baseline minus model log-loss intervals:

- points: [0.004984528267244909, 0.018494333427903437]; shuffled-training-label GLM calibration log loss 0.79812.
- rebounds: [-0.0010785761188205928, 0.011353489570770231]; shuffled-training-label GLM calibration log loss 0.72856.

Leakage checks: assert every feature max date < target date; same-game label mutation test including starters/minutes; shuffled training labels evaluated only on calibration data. The >0.03 nearest-strike log-loss gain trigger for dropping the most important feature was not reached. Importance is saved for inspection. We do not claim the shuffled count GLM must be 0.693: outcome base rates vary by strike.

## Decision and calibration standard

**RESEARCH for both stats.** Nearest-strike Brier and log loss improve, but calibration fitted only at nearest strikes fails badly across the ladder, including extreme isotonic outputs. That is a substantive failure, not evidence of a betting edge. No model was retuned after observing it.

`data/iteration/list_model_calibration.md` requires official graded lists, model-source rows, one grade per unique leg, and pushes excluded. `docs/architecture/MODEL_V2.md` additionally requires proven OOS gap buckets with N ≥ 200 (`top_lists.py:PROVEN_N`) and a 95% lower confidence bound exceeding mean break-even. Synthetic historical strikes do not satisfy that standard; no actual historical Dabble-strike or prospective official-list record exists here. Aggregate tail hit rates do not certify individual high-probability bins. Thus neither stat can be promoted even if its nearest-strike score improves.

## Commands and operations

```bash
python3 scripts/dabble_1q_capture.py                  # one shot; returns if daemon owns lock
python3 scripts/dabble_1q_capture.py --loop           # foreground daily loop
python3 -m models.v2.nba_1q.refresh --start 2026-10-21 --end 2026-10-30
python3 -m models.v2.nba_1q.data
python3 -m models.v2.nba_1q.train
python3 -m models.v2.nba_1q.report
NBA_1Q_MODEL=1 python3 -m models.v2.nba_1q.predict --date 2026-10-30
python3 -m models.v2.nba_1q.grade --poll --commit-final
python3 -m pytest -q tests/test_nba_1q.py
kill "$(cat data/nba_1q/capture.pid)"                 # stop only this capture daemon
kill "$(cat data/nba_1q/grade.pid)"                   # stop only this grader
```

The capture daemon has a nonblocking advisory lock, PID in `data/nba_1q/capture.pid`, and log in `capture.log`. It wakes every 20 minutes during 10:00–19:30 America/Los_Angeles, daily. Only future advertised starts without actualStart or a live/closed fixture state are ingested. Each JSONL selection retains raw market/selection/price, UTC capture time, fixture and matchup identity. All snapshots remain; `lines/DATE_last_pregame.json` marks the latest valid snapshot per fixture/player/stat/side (older strikes are superseded). This is last observed pregame, not guaranteed closing line. Raw fixture responses are separately cached. Capture retains every first-quarter market type, while probabilities support points/rebounds only. The daemon does not restart itself after machine reboot.

Research prediction output is `data/nba_1q/predictions/DATE.json`, matching captured lines and retaining unmatched/unsupported statuses. Current matchup context is resolved where the local scoreboard and latest team agree; otherwise the latest-known team/opponent is used with an explicit warning. Current roster changes, injuries and confirmed lineup changes remain unverified. No live app integration.

Tonight's grading uses final ESPN summaries, polls every 10 minutes until 23:30 PT, and writes `GRADE_2026-10-30.md` plus machine-readable grades. With `--commit-final`, it makes a local commit of only that grade document after all five finals (or at the deadline); its hash is written to `data/nba_1q/grade_commit.txt`. This does not push. Pending and unmatched players remain explicit; no inferred wins. The preliminary Shannon selection was marked skip and is excluded. Research probabilities for tonight use only prior dates and are sanity checks, not OOS evidence.

Next: collect prospective strikes and confirmed lineups; reconcile ESPN rebound revisions and substitution stints; preregister a ladder-aware calibration design on a new earlier fold and reserve a fresh holdout before attempting promotion. Daily raw capture and fetched summaries can grow; runtime artifacts and large caches remain untracked. Nothing touches the server, recorder, other workers, real bets or frozen lists.

Capture PID at report generation: 789338. Verify with `ps -p 789338 -o pid,args`.
