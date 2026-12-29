# Round 125 — NBA assists coefficients, exploratory

## Head-coach review

Round 124's college player matchup interaction worsened both scores slightly and did not survive Holm correction; its exposed sample has no verified prices. A different unfinished player-prop target deserves a clean walk-forward study, but unpriced score improvements still do not establish a ticket edge.

## NEEDS_FORWARD_DATA — three small improvements

On the exposed 2021–22 NBA season, back-to-back, recent assists form, and opponent assists allowed each improved log loss and Brier versus the same simple prior-player baseline after Holm adjustment across eight planned comparisons. Coaching could not be estimated: no dated historical coach source was established. This tests manufactured 2+ and 5+ assist thresholds conditional on the player appearing; YES and NO are complements and are counted once. The player-form and back-to-back evaluations covered **36,388 threshold events in 913 games**, the matchup 36,342 events in 912 games, across five monthly folds from December through April. November initialized fitting. A two-day boundary excludes previous-day scores from model features and training at fold starts.

Each difference is candidate minus baseline; negative is better. Intervals are unadjusted 95% game-cluster bootstrap intervals; p-values are Holm adjusted over the eight planned family-by-metric comparisons, including unavailable coaching.

| Term | Log-loss difference [95% CI] | Holm p | Brier difference [95% CI] | Holm p |
|---|---:|---:|---:|---:|
| Back-to-back | −0.000477 [−0.000823, −0.000131] | 0.0280 | −0.000178 [−0.000307, −0.000048] | 0.0280 |
| Recent assist form | −0.000128 [−0.000172, −0.000089] | 0.0040 | −0.000048 [−0.000065, −0.000031] | 0.0040 |
| Opponent assists allowed | −0.000589 [−0.000912, −0.000257] | 0.0040 | −0.000209 [−0.000346, −0.000075] | 0.0100 |
| Coaching | unavailable | — | unavailable | — |

The common baseline for back-to-back and form had log loss **0.420592**, Brier **0.136862**. The matchup-specific baseline was **0.420162 / 0.136744** because one game lacked a feature. The final-fold logit coefficients were **−0.1791** for back-to-back (training-game-bootstrap 95% CI **[−0.2322, −0.1362]**), **+0.1170** for form (**[+0.0837, +0.1524]**), and **+0.2014** for matchup (**[+0.1414, +0.2564]**), each with 200 successful refits. These are conditional, ridge-shrunk associations, not causal or direct probability-point changes. All fold coefficients and counts are in [results.json](results.json).

## Limits and next drill

The source is retrospective; receipt times, scoring corrections, complete boxes, actual lineups, and pregame participation are not authenticated. The back-to-back flag derives from recorded appearances, and opponent assists allowed conflates defense, pace, opponent quality, scorekeeping, and incomplete player records. The simple normal baseline is not an opponent-aware market model. Score intervals condition on fitted predictions and do not account for repeated players, teams, dates, all training uncertainty, or the wider adaptive search. The season is exposed rather than independently blind. A result stronger than this requires a separate, eligible, timestamped, priced cohort and a stronger baseline, subject to all existing gates and look caps.

No matched asks, fills, fees or actual contract settlement were available, so market log loss, +1-cent stress, paper ROI, calibrated selected-leg probability and 750x+ ticket EV are unknown. No ticket was created or graded and no model was promoted or wired.

## Custody and verification

The [preregistration](PREREG.md) was committed as `d22269998`, then the planned look was appended to the shared ledger before historical data were downloaded or loaded. The [scorer and synthetic tests](study.py) were committed as `c1ab333e2` before the single run; four tests passed for timing isolation, game mapping, complementary probabilities, fitting, fold boundary and Holm arithmetic. The [look records](LOOK_RECORDS.jsonl) preserve the planned and scored entries; unrelated shared-ledger changes were left untouched and the shared ledger remains uncommitted. The results field named `source_selected_rows_sha256` actually contains the SHA-256 of the **whole downloaded source file**, not selected rows; the archived file is preserved. This is the first identified look in each new assists family and first on the 2021–22 sample, without resetting any other family or sample cap. No sealed cohort, forward gate, as-of fit, live database, real-bet file, placement code, or protected process was accessed.
