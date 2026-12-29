# FBQ-AC1228-4: NHL Coach Goalie-Pull Aggressiveness x Close-Game Shock

**Verdict: NO EDGE / NOT DEPLOYABLE**  
**Run date:** 2026-12-28  
**Research only:** no orders, trading APIs, live-model edits, protected database access, or git push.

## Executive result

The hypothesis was not promoted. A causal, multi-season goalie-pull extraction was completed, but the coach-specific prior did not beat the league baseline on pull propensity and only improved pull-time RMSE by about 0.7 seconds. The real-Kalshi NHL quote evidence available to this lane does not establish positive fee-adjusted ROI for totals or puck-line/spread rungs, and no Dec-2026 F3 team-total series is present. The maker simulation is adverse-selection negative, so it cannot rescue the taker result.

The next branch that could beat this result is a **state-conditional hazard model**, not a raw coach dummy: coach prior x pregame projected margin x goalie confirmation x score-state transition, trained on game-level outcomes with coach changes handled as dated regimes. It needs a fresh full-season real-Kalshi panel before any edge claim.

## Data and leakage controls

- PBP cache: 4,395 NHL games / 8,790 team-games, 2023-10-10 through 2026-12-03, covering multiple seasons rather than a two-week sample.
- Coach timeline: dated team-to-coach intervals. PBP timestamps were converted from UTC to `America/New_York` ET dates before joins.
- Pregame quote artifacts: real bid/ask snapshots and settled results only. Synthetic `translated_main_fair` rows were not used for ROI or EDGE claims.
- Existing F3 audit: 1,507 NHL real-Kalshi tickers, 118 games, 16 ET dates (2026-12-03 through 2026-12-22). Global quote/result coverage passed the 15-date / 23k-leg audit in the existing NHL F3 work, but the coach-specific live capture is not a new 15-date panel.
- Market availability: the F3 artifacts contain `KXNHLTOTAL` and `KXNHLSPREAD`; no F3 NHL team-total series was available. Spread is the available puck-line proxy.
- Holdout: Dec. 27, 2026 onward was not opened.

## Causal coach-prior stage

Agent37 ran `stage1_pbp_priors.py` on the exported PBP and coach files. Priors for each game used only PBP games with strictly earlier ET dates.

| Target | Coach model | League model | Result |
|---|---:|---:|---|
| Pull in trailing P3 state, Brier | 0.13157 | 0.13087 | Coach worse by 0.00070 |
| Pull in trailing P3 state, log loss | 0.43307 | 0.43105 | Coach worse |
| First pull remaining seconds, RMSE | 412.89 | 413.62 | 0.73-second improvement |
| First pull remaining seconds, MAE | 336.56 | 338.07 | 1.50-second improvement |

The pull-time improvement is economically negligible and its clustered intervals are wide. The extracted sample contained 1,644 empty-net goals; mean first-pull time was 295.9 seconds remaining. The pull propensity statistic was not stable enough to support coach-level tail pricing.

The generated leaderboard is diagnostic only. Its earliest-row selection leaves some coaches with zero prior eligible games; it was not used to select tickets or claim a coach ranking.

## Real-Kalshi benchmark evidence

The nearest prior NHL real-ask evaluation (`FBQ-592`, using the same real-vig F3 family and the mandatory 15+ date global coverage audit) reported:

| Market | Arm | n | Dates | Hit rate | Mean ask | Taker ROI ceiling |
|---|---|---:|---:|---:|---:|---:|
| Total | Coach / all valid | 1,666 | 16 | 0.4958 | 0.5010 | -4.16% |
| Spread/puck-line proxy | Coach / all valid | 943 | 16 | 0.4995 | 0.5048 | -4.33% |

Those are reference results from the existing frozen NHL study, not synthetic-ask claims and not a claim that this run independently re-fit a production model. They show why this lane cannot call a coach pull feature an edge without a fresh, joined, out-of-sample quote panel. Game-clustered and date-clustered intervals in that work remained negative; multiple-testing correction did not produce a deployable coach edge.

## Mandatory maker adverse-selection simulation

`maker_fill_simulator.py` was run against `fbq404_work/shadow_sim.parquet` as required. The NHL rows are `KXNHLPTS` shadow rows, not the game-total/spread F3 panel, so these results are a fill diagnostic and **not** a maker ROI claim for totals or puck lines.

| Passive limit | n | Fills | Fill rate | Hit all | Hit filled | Adverse vs all | Fee-adjusted fill ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bid | 564 | 97 | 17.20% | 50.00% | 35.05% | -14.95 pp | -15.32% |
| Bid + 1 cent, passive-capped | 564 | 179 | 31.74% | 50.00% | 41.90% | -8.10 pp | -6.02% |

The bid adverse-selection 95% CIs were `[-24.33, -3.85]` pp by game and `[-28.38, -4.93]` pp by ET date. Bid+1c was less bad but still negative point ROI; its date-clustered ROI interval included zero. No maker-priced EDGE claim is made.

## Model classes and promotion status

The requested gradient-boosting and count/Bayesian comparison was not promoted because the available task bundle lacks a clean, full F3 coach-feature-to-real-ask joined panel. Running those model classes on the incomplete panel would create a false precision result. The causal prior stage and existing NHL hazard/count work are useful diagnostics, but they do not satisfy the promotion gate of positive real-ask fee-adjusted ROI, game/date-clustered 95% CI, BH correction, and forward `t >= 3.0`.

No `EDGE=True`, taker ROI, or maker ROI conclusion is based on `fs_parlay_legs.parquet` or `translated_main_fair`.

## Why it missed and next branch

1. Coach identity contributes little once the score-state and market baseline are known; raw coach shrinkage was slightly worse than league propensity.
2. Empty-net goals are rare and conditional on a late score state. Pregame projected close-game probability is therefore a weak proxy unless it is coupled to a calibrated score-margin hazard.
3. Coach changes and sparse coach histories make raw coach cells unstable; the diagnostic leaderboard also exposed a row-selection issue that must be fixed before coach ranking.
4. The F3 market inventory lacks team totals and does not provide a clean, coach-feature-joined 15-date evaluation for this exact hypothesis.
5. Passive fills select against the bettor, with adverse selection larger than the apparent price discount.

Next branch: rebuild a game-level model with a causal, date-aware coach regime; projected pregame margin and total; confirmed goalie; team pull/down-two priors; and an explicit empty-net goal count component. Compare a league baseline, Kalshi mid, Bayesian count/hazard model, and LightGBM/XGBoost/CatBoost only on a complete real-ask panel. Require full F3 coverage, exact Kalshi fees, game/date bootstrap CIs, BH across all looks, and a forward `t >= 3.0` before any promotion.

## Reproducibility and files

- Inputs: `research/freebuff_runs/fbq_ac1228_4_work/inputs/`
- Causal script: `research/freebuff_runs/fbq_ac1228_4_work/stage1_pbp_priors.py`
- Agent37 outputs: `research/freebuff_runs/fbq_ac1228_4_work/outputs/stage1_success/000/output/`
- Maker check: `research/freebuff_runs/fbq_ac1228_4_work/run_maker_check.py`
- Maker metrics: `research/freebuff_runs/fbq_ac1228_4_work/outputs/maker_check.json`
- Related real-ask reference: `fbq592_live_nhl_p3_one_goal_game_coach_pull_time_over.md`
