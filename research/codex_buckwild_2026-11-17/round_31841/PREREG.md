# NHL v3 5-on-5 attempt-share walk-forward

Registered for Round 31841 on 2026-12-10 PT, before scoring this candidate. Paper research only.

## Hypothesis and scope

Adding each team's recent 5-on-5 unblocked shot-attempt share to the price-free NHL v2 home-win forecast will improve both log loss and Brier score on a chronological, game-level walk-forward. The only candidate feature is prior 5-on-5 unblocked attempt-share differential. This is one fixed v3 candidate; no feature search or threshold tuning is allowed.

The v1 and v2 December 3–4 frozen forecast assessments are already graded. This look addresses the uncompleted v3 feature test. It uses the same exposed historical NHL season sample already used by the price-free v2 and Round 31839 NHL pace analyses. For the sample-level ledger count, those two prior examinations count as look 1 and look 2; this is the third and final look on that sample. The feature family is new: `NHL × home win × prior 5-on-5 unblocked attempt-share differential`.

## Fixed data and eligibility

- Baseline forecasts and labels: `research/codex_manager/builds/2026-12-04_nhl_v2/oos_predictions.csv` (`id`, `date`, `win`, and frozen walk-forward `v2` probability).
- State source: existing regular-season files in `research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`; no fetches or database access.
- Keep v2 OOS rows dated through 2026-12-02 PT/UTC game date that have a matching NHL PBP regular-season game.
- For each prior game, count `shot-on-goal`, `goal`, and `missed-shot` events with `situationCode == "1551"` for the event owner team. These are unblocked attempts in the stored full-goalie 5-on-5 state. Do not count blocked shots because the stored event owner is the blocking team.
- Before each target game date, compute each team's attempt share from its previous at most 10 regular-season games: `(5v5 attempts for + 0.5) / (5v5 attempts for + 5v5 attempts against + 1)`. The candidate feature is home share minus away share. No target-date or later game enters this state. Require at least five prior PBP games for both teams; this inclusion rule depends only on prior data.
- A target date is scored only after at least 500 eligible earlier games are available for fitting. All games on a date are predicted together, before any same-date outcomes update training or team state.
- Stop without an effect claim if fewer than 200 games remain in the fixed paired test set after the above rules.

## Frozen model and comparisons

For each eligible target date, fit a fresh `StandardScaler` plus L2 logistic regression (`solver="lbfgs"`, `C=1.0`, `random_state=31841`) on eligible earlier games only. Predict home win using exactly two predictors: `logit(v2 probability)` and the prior 5-on-5 attempt-share differential. The comparator is the unchanged v2 probability for the identical games. Do not refit v2, tune `C`, recalibrate from the current/future date, add features, or use the target game's PBP to construct its feature.

The two primary comparisons are v3 minus v2 game-weighted log loss and Brier score; negative favors v3. Compute 95% paired confidence intervals and two-sided bootstrap p-values from 5,000 game-cluster bootstrap draws (seed 31841), then Holm-adjust the two p-values together. Report only Holm-adjusted p-values. Also report the fitted attempt-share coefficient across walk-forward folds as a descriptive stability summary, not as a separate significance test.

## Decision and limitations

The candidate survives this exploratory screen only if both proper-score differences are negative and both Holm-adjusted p-values are below 0.05. Even if it survives, do not promote or wire it: the historical PBP is retrospective and may be revised, the seasons and outcomes were previously exposed, and no matched executable market prices or fees are available in this source. Report market log loss, ask-level ROI, and combo EV as unavailable. State that game bootstrap intervals do not address shared-team or date dependence.

Potential future features to investigate separately are timestamped pregame goalie confirmation, historical 5-on-5 expected-goal/shot-location quality, and injury/lineup availability. None is part of this look because the archived data do not establish those inputs as known before each historical game.
