# Round 31841 — NHL v3 5-on-5 shot-attempt feature

## Head-coach review

The NHL v2 report was candid about its limits: it beat Elo and a home-rate baseline, but its small gain over v1 was uncertain, and it had no confirmed-starter or 5-on-5 feature. The December 4 frozen forecasts are already graded (v1's 16-game cohort on Dec 5; v2's four-game cohort on Dec 9), so there was no open forecast grade to close. This round tested one missing feature on the exposed historical archive. The comparison still has no timestamped market prices, so it cannot answer whether the candidate is useful at an ask.

## Result

The candidate's point estimates were slightly better than frozen v2, but neither proper-score difference survived the predeclared two-test Holm family. Both game-clustered intervals include zero. **No feature survives; no promotion.**

| Game-weighted score | Frozen v2 | v3 | v3 − v2 (95% game-bootstrap CI) | Holm-adjusted p |
|---|---:|---:|---:|---:|
| Log loss | 0.670637 | 0.669955 | −0.000683 [−0.002722, +0.001348] | 1.000 |
| Brier | 0.239068 | 0.238749 | −0.000319 [−0.001289, +0.000661] | 1.000 |

The v3 addition was the home-minus-away difference in each team's prior 5-on-5 unblocked shot-attempt share, using at most its previous ten regular-season games. The attempt-share coefficient was positive in all 511 daily folds: median **+0.1615 log-odds per training standard deviation**, 5th–95th percentile **[+0.1313, +0.2306]**, with final-fold coefficient **+0.1531**. This is a descriptive fitted association, not a separate significance test; its consistency did not translate into a detectable proper-score improvement.

## Walk-forward and coverage

The fixed paired sample starts from the v2 OOS file: 4,383 game predictions over 2023-10-10–2026-12-02. All 4,383 IDs matched a regular-season PBP record, with no date or winner mismatches. PBP history gave both teams at least five prior games for 4,288 predictions. The first 501 eligible rows were warm-up training; the remaining **3,787 test games** ran from **2024-01-03 through 2026-12-02** over **511 game dates**.

For every date, team form was computed before updating from that date's games. A standardized L2 logistic model (`C=1.0`) fit only earlier eligible games, with frozen v2 logit and attempt-share differential as its two predictors. Each test date was scored as a group. Confidence intervals resampled games 5,000 times (seed 31841); Holm correction covered log loss and Brier. The PBP scan found 4,395 cached files, 4,383 completed regular-season games through the cutoff, and no attempt events with a missing team owner.

This is temporal walk-forward evaluation on exposed seasons and outcomes, not a blind forward confirmation. The NHL PBP was fetched retrospectively and may be revised, so historical date isolation does not prove that the same feature values were known before each game. Bootstrap intervals also do not account for shared teams or date dependence. Matched market log loss, executable ask, fees, ROI and parlay EV are unavailable in these price-free files.

## Feature proposal

Keep the 5-on-5 attempt-share differential as a research candidate, but do not wire it in from this result. A useful next NHL v3 test would add (1) timestamped expected-starter goalie information, (2) 5-on-5 expected-goal or shot-location quality, and (3) injuries or lineup availability, provided each input is archived before puck drop. The current compact PBP drops shot coordinates and the historical files do not establish as-of starter or injury availability. Test those only on a fresh registered sample with source timestamps; this 4,383-game sample is now closed at its conservative third look.

## Registration and reproduction

The protocol and planned look were committed before scoring (`0da1607a9`, with the registration linked in `2c845ee7f`). The look is family index 1 and the final sample-level look 3/3; do not reuse this sample for another feature or window. Both settled frozen-forecast grades were already present in the NHL ledger, so this round opened no forward cohort.

Reproduce with:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_31841/study.py
```

Inputs were read from saved CSV/PBP files only. No database, API, sealed cohort, protected process, placement code, or real-bet data was accessed. No bets were placed and no model or production behavior was changed.
