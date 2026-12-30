# Round 595 prereg correction — one-row-per-game dedupe after the outcome join

**Written:** 2026-12-29 ~10:45 PT, after the first off-box scoring job failed at a panel-uniqueness assertion **before any model fit, prediction or look metric**, and before rerunning the job. No look result had been computed at the time of this correction.

## What happened

1. The frozen PREREG (`PREREG.md`) matched Odds API `game_snapshots` NFL moneyline events to `data/raw/nfl_games.csv` by (home abbr, away abbr) and `|gameday − pt_date| <= 1` or `|gameday − utc_date| <= 1`.
2. The join matched **811** events before dedupe (3 exact score ties later dropped: `2026_15_BAL_PIT`, `2025_04_GB_DAL`, `2026_05_NYG_WAS`), leaving **808** non-tie rows. Two Odds API event IDs (`3d8f0d24b1f3852b8c1abc29fa0f3cd3` with 2 qualifying snapshots / 6 books, and `d555bf749139691c613e4aec350592c1` with 45 pregame snapshots / 24 close books) both matched the same `nfl_games.csv` game `2024_09_IND_MIN` (MIN 21, IND 13, PT 2024-11-03).
3. The worker asserted `d["event_id"].is_unique and d["gid"].is_unique` and stopped (exit 1) before writing any panel, prediction, fit or look metric. The failed-run stdout log printed aggregate join counts only (including `y_ones = 432` before the dedupe and the match counts). No look factor, fit, ΔBrier, CI or p value was computed before this correction.

## Frozen correction (applied before any scoring)

- **One row per matched NFL game.** If more than one Odds API `event_id` matches the same `nfl_games.csv` `game_id`, keep the event with the **largest number of qualifying pregame snapshots (`n_snapshots_qual`)**, then the **largest number of distinct books (`n_books_all`)**, then the **lexicographically smallest `event_id`**. Drop the others and report them.
- Applied to the single duplicate observed: keep `d555bf749139691c613e4aec350592c1` (45 pregame snapshots, 24 close books), drop `3d8f0d24b1f3852b8c1abc29fa0f3cd3` (6 qualifying snapshots, 6 close books). The dropped copy had the same `y = 1` (MIN 21 > IND 13), so the dedupe reduces panel rows by 1 and `y_ones` by 1 (808 → **807** panel rows; 432 → **431** `y_ones`).
- Every other rule in `PREREG.md` is unchanged: same source, quote processing, factors, folds, baseline/challenger models, 3 looks, cluster-bootstrap seed (20261305 + look index), Holm, shape criterion, leakage guard and 0-promotion rule.
- **Expected post-correction counts (verified from scoring metadata, no look tuning):** panel **807** events/games (one row per game); seasons 2024: 285, 2025: 284, 2026: 238; **17** unmatched events (unplayed late Dec 2026 / Jan 2027 games not yet in `nfl_games.csv` plus the dropped duplicate event, conservation 807 + 3 ties + 17 unmatched = 827), **3** ties dropped, **1** duplicate-match dropped from the 810 matched rows, 0 score-conflict `game_id`s, 0 multi-game windows, `y_ones` **431**; `2026_16_NYG_DET` scores DET 17 / NYG 10 confirmed against round 593.
