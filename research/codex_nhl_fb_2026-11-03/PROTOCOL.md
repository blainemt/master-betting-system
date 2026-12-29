# NHL and football experiment, 2026-11-03

This experiment lives entirely in this directory. Operational models, grading,
NBA calibration, combo construction, frozen lists and existing data are read only.
No orders, pushes, process restarts or deletions are part of any command here.

Before examining new test results, fix this procedure:

* Each feature uses dates strictly before the target date. Updates are batched by
  whole date. Current participants and confirmed goalies are issuance gates;
  actual target-game line combinations/starters never become historical inputs.
* NHL: lagged TOI level and variance, observed PP exposure/rank, lagged shift
  partners, opponent shot suppression, team goalie history, rest/back-to-backs.
  Missing split TOI is unknown, with a missing flag, never observed zero.
* NFL: lagged snaps, carries, targets, attempts, catch rate, yards/opportunity,
  scoring-event history, team opportunity and opponent production, plus rest.
  Anytime TD is a Bernoulli event and only More is eligible.
* A small regularized gradient boosting mean model augments the independently
  saved hierarchical baseline. Count distributions have training-only dispersion;
  saves/yards and game targets use signed empirical residuals. A monotone CDF
  correction fits exclusively on an earlier calibration season.
  NHL skater counts integrate three exposure scenarios with weights 1/4, 1/2,
  1/4 and training/lagged TOI CV (clipped 2–45%). Residual count dispersion
  subtracts the variance already explained by exposure. This explicit exposure
  mixture was added during implementation review to satisfy Blaine's TOI
  distribution rule; it is retained regardless of its comparative test score.
* Two chronological folds: fit through 2023 / calibrate 2024 / test 2025;
  fit through 2024 / calibrate 2025 / test 2026. The second fold is subsequent
  development evidence, since earlier repository research already inspected 2025.
  No model/hyperparameter selection based on either new fold's results.
* Report the hierarchical baseline on identical observations; also retain the
  earlier audit's unfavorable comparison to existing production v2. This is an
  isolated challenger, not an automatic production promotion.
* Evaluate fixed thresholds AND actual captured Dabble lines separately. Retain
  both offered sides, date before start, one earliest pregame board per
  player/stat/event/line, never invent Less. Fixed ladders are distribution tests,
  not proof of priced edge. Record failed identity/outcome joins and pushes.
* Reliability uses five-point buckets, particularly 60–75% and 75–95%; report
  unique games and game-cluster bootstrap uncertainty. Duplicate thresholds and
  opposite sides remain correlated observations, not independent bets.
  Live admission requires at least 100 exact-line observations and 30 games in
  each fold, with the entire 95% game-cluster calibration-error interval inside
  ±5 percentage points. This is equivalence evidence, not merely failure to
  reject a calibration error.
* Game models are independent of ask/market implied probability. Moneyline,
  spread/puck line, total, team totals, and football first-half targets are
  explicitly separate calibration families. First-half scores come from actual
  first/second quarter scores, never full-game scores divided by two.
* The scorer outputs model_p, raw_p, uncertainty/support, line/rules, quote
  timestamp, ask/assumed fees or Dabble entry break-even, and exclusion reasons.
  Missing/stale prices and unproven families remain visible and ineligible.
  A favorable calibration bucket is not an independent positive-return proof.

Interpret 57.735% only as the mathematical reference for two independent,
equal-probability legs at a 3x all-or-nothing payout. Actual Dabble entry
configuration controls break-even. Kalshi fees and multipliers are explicit
assumptions with a source, not a claim of fills or exact combo cost.
