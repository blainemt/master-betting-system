# MR-51 PREREG — does a trailing mean of the model's own recent CBB total misses improve mean_total? (IDEA-342, Ideas run 129, Strategy Lab Exp 294)
Written Dec 10 2026 ~1:10 AM PT, committed BEFORE any residual (actual − mean_total, actual − close), k, shift or score is computed. PAPER ONLY. Read-only on data/cbb/oos_predictions.parquet (and closing_lines.parquet for the close join check). No data/ file modified. Executed by the Model Researcher in plain python3 (Codex unavailable). Round 450 and IDEA-211 untouched.

## Already looked at (schema and coverage only, no outcome-based quantity)
oos_predictions.parquet: 12,592 rows, all final, unique game_id; season 2025 = 6,292 games (2024-11-04 to 2025-04-08), season 2026 = 6,300 games (2025-11-03 to 2026-04-07). Columns used: game_id, season, start_utc, home_score, away_score, mean_total, sd_total (sd_total range 16.71–17.81, mean 16.98; no missing values in mean_total/sd_total/scores), total (the close). The file's `total` equals the closing_lines.parquet lowest-`priority` row total for every game that has one (0 mismatches); the close is present for 91.6% of 2025 games and 91.0% of 2026 games. I did NOT look at the mean of (actual − mean_total), its by-night structure, or any score before this commit. A 2027 (in-progress) season is not in the file and is not used.
Caveat: I did not audit how oos_predictions were generated (walk-forward vs fixed-train); "out of sample" is inherited from the file name and the Exp 294 spec. The tests below are held-out in the *k/shift fitting* sense only (leave-one-season-out), not necessarily in the model-training sense.

## Definitions
actual a = home_score + away_score (includes overtime). Model residual e = a − mean_total. Close residual r = a − total (close games only).
Night = tip date in America/Los_Angeles computed from start_utc (Exp 294 definition). A "game-night" is a distinct night with ≥1 game in that season. All nights are used (no minimum game count for scoring); minimum-history rule below handles thin windows.
Weights: each game gets weight 1/sd_total² in all fitting steps (this is the exact normal-likelihood weight for mean parameters with the file sd).

## Rolling feature (strictly causal)
For a game on night t in season S and window w ∈ {3, 7, 14}: x_w = game-weighted (equal weight per game, not per night) mean of e over all games in the w most recent game-nights strictly before t in season S. The night-t games' own residuals and later nights are never used. If those prior w game-nights contain < 30 games in total (early season, or fewer than w prior nights exist and the count is < 30), the game is "no history": x_w is set to 0 (M2) and the rolling term is switched off (M3). Windows never cross seasons. A fully expanding variant (all prior game-nights in the season, same ≥30-game rule) is run as a descriptive arm "ALL", w = ∞.
Note on timing realism: night t−1 games tipping late Pacific end before the earliest night-t tip; no same-night information is used.

## Arms (all Normal(mean_arm, sd_total_g), the SAME per-game sd_total from the file for every arm; no sd refit)
- M0: mean_total.
- M1: mean_total + s, s = weighted mean of e over the TRAINING season (leave-one-season-out: the held-out season is the other of 2025/2026). This is the realistic season-level shift: it is known before the held-out season starts.
- M2_w (w=3,7,14): mean_total + k_w · x_w, k_w = Σ_g wt·x·e / Σ_g wt·x² on the training season (closed form = argmin of training normal NLL with sd fixed; no intercept; "no history" rows have x=0). No clipping of k; k reported.
- M3_w (w=3,7,14): mean_total + s + k'_w · (x_w − s), "no history" rows get x_w := s (term off); k'_w = Σ wt (x−s)(e−s) / Σ wt (x−s)² on training. This is "M1 plus the rolling term beyond the shift".
Descriptive, NOT part of the keep rule (counted in the multiplicity tally): M1o = mean_total + the held-out season's OWN weighted mean e (oracle, uses the held-out outcome, upper bound for what any season-level shift could do); M2_ALL and M3_ALL (expanding window); and a fitted-sd sensitivity (each arm's sd = a single scalar, training-season RMS of its own residual, applied as sd_total_g · scalar... exact: scalar c = sqrt(Σ wt·(a−mean_arm)² / Σ wt·... implemented as c = sqrt(mean over training of ((a−mean_arm)/sd_total_g)²), predictive sd = c·sd_total_g).
Counted comparisons: M2_{3,7,14}, M3_{3,7,14} = 6 arms × 2 comparators (M0, M1) × 2 seasons; plus descriptive arms.

## Metric
Per-game negative log density of actual under the arm's Normal, in nats. Improvement of arm X vs comparator Y = mean over held-out games of (NLL_Y − NLL_X); positive = X better. Normal CRPS reported as optional secondary (same sign convention). Held-out: season 2025 scored with parameters fit on 2026; season 2026 scored with parameters fit on 2025; pooled = all 12,592 games each with its own LOSO fit. CIs: night-clustered bootstrap (resample (season, night) clusters with replacement; B = 2000; seed 20261210; percentile 95%). Per-arm training-fit values (s, k) reported.

## Keep rule (made precise; Ideas' ≥0.001 in both seasons, vs M0 AND vs M1)
An arm X ∈ {M2_w, M3_w} PASSES the spec rule iff the point improvement is ≥ 0.001 nats in BOTH 2025 and 2026 versus M0 AND ≥ 0.001 nats in BOTH seasons versus M1. IDEA-342 = KEEP only if some arm passes the spec rule AND (strict add-on, because 6 arms were tried) its pooled night-clustered 95% CI for improvement vs M1 has lower bound > 0. If the spec rule passes but the CI includes 0 → reported "MARGINAL" and is a DROP for promotion. If M1 alone beats M0 by ≥ 0.001 in both seasons that is a finding about the season shift (reported), not a rolling-term win. No promotion to live is made by this paper round either way.
Interpretation guardrail (Scout #278): any gain closes part of the gap to the close; it does not by itself create an edge vs the market. Reported: held-out NLL of the close (C0 = Normal(close, sd_total_g); C1 = Normal(close, training RMS of a−close), both on the close-available subset) vs M0 and each arm on that same subset, and "share of the M0→C0 gap closed" = (NLL_M0 − NLL_X)/(NLL_M0 − NLL_C0) when NLL_M0 − NLL_C0 > 0.

## Secondary check: does the trailing mean predict the next residual at all?
For w ∈ {3,7,14}, on games with history: OLS of the game residual on x_w with a separate intercept per season (equivalent to season-demeaning), slope b with SE clustered by night (CR1). Reported per season and pooled, for the model residual e (all games) and for the close residual r (close games, x computed from r with the same rules). Night-level sensitivity: regress night mean residual (game-weighted) on the trailing w-night mean with season intercepts, weighted by games per night, Newey–West HAC SE with lag w. Compare with Scout #278's 7-day close slope +0.006 (se 0.099). A slope of 1 would mean a pure persistent regime; 0 means no persistence. This check does not enter the keep rule.

## Variant V-342a (NBA totals)
Run only if an NBA totals out-of-sample prediction file with a model mean total and final scores exists. Searched before this commit: data/ (predictions, nba_1q, nba_factors, iteration, projection_cache), research tree for `mean_total`. Found only Elo win-probability game files, player prop caches and the NBA 1Q work; no NBA game-total mean_total out-of-sample file located. Planned result: SKIPPED, no file. (If one is found later in the run, it will be added by a dated addendum before scoring it.)

## Counterarguments stated up front
1. Exp 294's night overdispersion R can be produced by slow within-season drift or by the season-level shift (MR-50) with no genuine one-night shock; M1 and M3 control the shift, and an expanding-window arm is in the descriptive set for drift.
2. Scout #278: close residuals do not persist day to day (slope +0.006, se 0.099). If the model residual persists but the close residual does not, that means the model has a correctable bias that the market already removed — the gain would at best reproduce the close's calendar/level information, not beat it.
3. With only two seasons, the LOSO "training" season is a single draw; k and s are noisy, and held-out improvements of 0.001 nats are within game-level noise for ~6,300 games.
4. The model residual may already be calibrated in level in-season if oos_predictions were recalibrated on rolling data; then there is nothing to shift.
5. Six arms are tried; the strict add-on and the multiplicity tally are the guard. m (counted arm×comparator×season cells) = 6×2×2 = 24 plus 8 descriptive cells.
