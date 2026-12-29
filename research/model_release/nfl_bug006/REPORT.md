# BUG-006 retrain gate: REPORT (Dec 9 2026, paper only; PREREG.md committed before scoring)
**Recommendation: KEEP current weights. SWAP fails the gate.** Apply the join fix at inference (neutral in aggregate; it only changes 10 holdout rows). Confidence: high that the retrain is not better; moderate that the join fix is harmless.

## Setup
- Live path found: `models/v2/market/p0_train.py nfl` (families frozen in results.json `chosen`), features = `core.build -> v3_features.enrich -> p0.nfl_opportunity`, operational fit on date < 2026-10-20, artifacts `models/v2/nfl/artifacts/p0/*.pkl`.
- U = unpatched copy (`unpatched/core.py`, only ROOT made absolute), B = patch applied to a copy (`patched/core.py`). Same code, seeds, hyperparameters, train window. Saved: `model_patched/*.pkl` (5 files; live paths untouched).
- Data note (not a join issue): the live `data/raw/nfl_v2/v3/pbp_teams.csv` was lost Nov 22 and rebuilt Dec 9 for 2025-26 only. Features built with it do not reproduce the live artifacts (H1 loss gap vs the live artifacts was about +0.001 and EPA/dropback features differed in every row). I rebuilt 2020-24 pbp from the same nflverse source into `work/pbp_teams_full.csv` (copy of v3_features points at it); with that, features match the stored p0 features (all columns except opponent_pass_epa/team_state_epa, which differ by ~0.015-0.02 mean abs, corr .995, likely nflverse EPA revisions; chain features differ in ~2% of rows). **Serving risk for Bugs/Grok: live serving currently trains-on one pbp definition and serves with a 2025-26-only file; rows are consistent only because trailing windows are 8 games, but any retrain on the current pbp file degrades.**
- Changed rows: 357 snap rows over 11 players (338 are active rows; 361->23 in Bugs' check counts active rows only). Gainwell 104, Gabe Davis 86, Okonkwo 66, Eskridge 35, Knight 27, Fortson 18, others 21.

## Reproduction (U vs live)
- H2 (2025, trained <2025) vs stored `p0_*_holdout.npz`: log loss gaps targets6 -0.0000, receptions +0.0002, reception yds -0.0000, pass yds -0.0004, rush yds +0.0001. n identical (2254/3437/3437/532/1447).
- H1 (2026-10-20 on): U pooled 0.61409 vs live artifacts A 0.61398 (+0.0001). Mean prediction differs 1.0% (mean abs, relative), corr .99998, mean |dp| .0027, max |dp| .047. Pass (apples to apples; small residual from pbp EPA revision).

## H1 primary (n=4,050 rows, 100 games; weeks 7-13, never seen by A, U or B)
| Contrast (log loss, + is worse for first-named) | diff | 95% CI |
|---|---|---|
| B - A (retrain vs live), pooled | +0.00048 | [-0.00018, +0.00124] |
| B - U (isolates the join) | +0.00037 | [-0.00024, +0.00106] |
| C - A (live weights, fixed join) | -0.00000 | [-0.00020, +0.00019] |
Per market B-A: targets6 +.0012, receptions -.0002, rec yds +.0013 [+.0001,+.0025] (Holm p=1), pass yds -.0001, rush yds -.0007. Count log score B-A -0.0060 [-0.0181, +0.0006]. None survive Holm.
- Affected players (11 players; 22 H1 rows): B-A +0.00002 [-0.037, +0.041]. Others (4,028 rows): +0.00049 [-0.00017, +0.00120]. Only 10 H1 rows (Knight/Gainwell rush yds) have different features; for them the model mean rises about +3.9 yards (|dp| about .05); loss diff -0.0015 [-0.085, +0.079].
- Unaffected rows (features identical): retrain alone moves p by mean .0051, p99 .035, max .10; 3.5% of rows move > .02 (PREREG limit 2%). This is retrain noise, not signal.
## H2 (2025 diagnostic, reused): B-U +0.00184 [+0.00013, +0.00420] (n=11,107, 285 games): the retrain is significantly WORSE here, driven by unaffected rows (+0.0020). Affected rows (103): -0.0127 [-0.063, +0.036].
## Real book lines (2025, odds_hist.db consensus pre-kick, receptions/rec yds/rush yds; 3,454 rows, 195 games)
B-U log loss -0.00013 [-0.00067, +0.00045] (U .7089, B .7087, no-vig book .7005: both models trail the book by about .008). The 16 Bugs-tagged legs are 2026 games, so with and without them is identical here.
## The 16 tagged legs (all in H1; raw model p at the leg line, not the calibrated served p)
Served p matches live-artifact raw p within about .01. Log loss, 16 legs: A 1.132, C (fixed join) 1.279, B 1.276. Dabble 10: A .827, C .807, B .806. Kalshi 6 (all one Knight over 9.5 game, all lost): A 1.640, C 2.066 (fixed join raises p .806->.873 on a leg that lost at 8 yds). 11 unique legs: A .901, C .921, B .920. Effective n is tiny (about 6 player-games); no evidence the fix would have saved these legs, so they are "bug-affected inputs" but not clearly avoidable misses.
H1 B-A with vs without the 6 tagged player-game rows: +0.00048 [-0.00018,+0.00124] vs +0.00054 [-0.00011,+0.00125]. C-A: -0.00000 vs +0.00005 [-0.00003,+0.00016].

## Gate
1. B-A CI upper < 0: FAIL (+0.00124). 2. Reproduction: pass. 3. Unaffected shift < 2%: fail (3.5%, retrain noise). **SWAP fails; KEEP.** C-A CI upper is not < 0, so the join fix is neutral in aggregate, not a proven gain; it is still the correct input. Caveats: affected rows are few (10 in H1) so the test is underpowered for the affected-player question; the H2 holdout is reused; book-line coverage ends Jan 2026.
Files: PREREG.md, results.json, results_lines.json, results_excl_legs.json, build_features.py, fit_models.py, score.py, score_lines.py, score_excl_legs.py, make_pbp_full.py, build_booklines.py. `work/` (large frames/predictions) is not committed.
