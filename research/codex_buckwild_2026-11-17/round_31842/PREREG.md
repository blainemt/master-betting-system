# R31842 — NBA in-game clock state vs no-clock baseline

**Frozen before scoring, 2026-12-10 PT.** This is one exposed historical, paper-only look from the Dec 8 queue. No rows from Dec 5 onward are eligible; the Dec 5–18 live residual cohort remains excluded. The question is whether adding in-game time, period and a last-event-team possession proxy improves the probability of the listed home team winning, beyond the current score difference and a pregame spread.

## Candidate shortlist

1. **Selected:** add time remaining, period, score-by-time interaction and a last-event-team proxy to a no-clock in-game home-win model. The static ESPN archive has the required state and spread fields through Dec 4, so this is now scoreable without the live database or sealed capture.
2. Estimate quote repricing after a possession change from high-frequency live snapshots. Defer: the current game-line tape is sparse and its forward window is embargoed.
3. Refit coaching, fatigue, hot-streak and matchup terms on point-in-time alt-line captures. Defer: the capture preregistration requires 30 distinct slates; the Dec 8 review found at most 15 league-date files.
4. Recalibrate 70–90% player-line forecasts by market and side. Defer: the Dec 3 report already completed this queue item and saved a research-only log-odds offset candidate.
5. Add confirmed goalies, expected-goal quality or timestamped lineup availability to the NHL game model. Defer: R31841 tested the available 5v5 attempt-share feature; its sample is closed and the archive lacks these as-of inputs.

Candidate 1 is selected because it is the first unfinished, now-data-complete queue item and directly tests whether clock information adds value after controlling for the pregame spread and score.

## Sample and eligibility

- Source: existing static files in `data/raw/nba_v2/summary/*.json`; no SQLite database, network request or live capture is used.
- Include completed NBA games with an event date strictly before `2026-12-05`, a parseable DraftKings `pickcenter.pointSpread.home.close.line`, non-tied final score, and valid PBP score, clock, period and event-team fields for two snapshots in each regulation quarter.
- For each quarter, select the last PBP event at or above 9:00 remaining and the last event at or above 3:00 remaining. The clock counts down, so these states are at or just before the fixed time mark. Use the scores and event team attached to that event only. Do not use a later play to repair a missing state.
- The outcome is whether the listed home team wins the completed game, including overtime. Exclude ties, missing final labels, invalid spreads, or games missing any of the eight states. Games on a date are kept together.
- The event team is only a **possession proxy**: the archive records the team credited with the selected PBP event, not an explicit possession field. This proxy is required for the candidate and must be described as unverified possession.
- This is an exposed historical archive and the spread is a retrospectively stored close. The archive does not establish when ESPN received each play or line. The test is temporal walk-forward arithmetic, not proof of executable live forecasts.

## Fixed models and walk-forward protocol

- For every target date, fit only on eligible games whose event date is earlier. Hold all games from a date out together. Start scoring only once at least 75 earlier games are available. Stop if fewer than 100 test games remain.
- Each game contributes eight states. Training rows receive weight `1/8`, so each game has total weight 1. Standardize predictors separately within each training fold and fit L2 logistic regression (`C=1.0`, `solver=lbfgs`, `max_iter=2000`). No tuning, recalibration or threshold selection.
- Pregame expected home margin is the negative of the signed home close-spread line (`home -1.5` maps to `+1.5` expected home margin). Current margin is home score minus away score.
- **No-clock baseline:** pregame expected home margin and current margin only.
- **Clock candidate:** the same two inputs, plus total regulation seconds remaining / 2,880, quarter indicators for Q2–Q4, the last-event-team home indicator, and current margin × remaining-time fraction.
- Clip probabilities to `[0.001, 0.999]` only for scoring. The candidate has no live market input and no execution or ROI claim.

## Endpoints and decision rule

- For each game, average its eight state-level natural-log loss and Brier scores; then average games equally. Report candidate minus no-clock baseline, where negative favors the candidate.
- Compute percentile 95% confidence intervals by resampling whole games 10,000 times (seed `31842`). Compute centered two-sided bootstrap p-values and Holm-adjust the two primary comparisons (log loss and Brier). Report adjusted p-values only.
- Flag the clock candidate as surviving this screen only if both score differences are negative and both Holm-adjusted p-values are below 0.05. This exposed historical look cannot promote or wire any model.
- For the running scoreboard, report descriptive calibration at the Q4 3:00 snapshot only: mean predicted home-win probability versus the observed home-win rate, game-weighted, with no separate significance claim.
- Report market log loss, executable ask, fees, ROI and combo EV as unavailable. Do not use or report any Dec 5+ outcome.

## Ledger and limits

Shared ledger search found no registered NBA live-clock family. The existing exhausted NBA Elo/form/rest/travel family is a different feature idea and is not reopened here. Register this distinct family as `nba|live_state_home_win|clock_period_possession_spread` before scoring; it has a three-look cap and this is look 1. The result remains exploratory because the data are exposed, one-season, retrospectively collected, and the possession variable is a proxy.
