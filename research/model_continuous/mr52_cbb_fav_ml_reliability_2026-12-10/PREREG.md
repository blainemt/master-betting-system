# MR-52 PREREG: CBB model favorite moneyline reliability (IDEA-346, V-346a)
Written 2026-12-10 before any hit rate, log loss or calibration number was computed. Paper only. Requested by Ideas run 131.
Pre-scoring looks (no outcomes used): column list, row counts, coverage counts of closing lines, and that model `p_home_win` is approximately Normal(mean_margin, sd_margin) with sd_margin about 11.73 (15.5 early season).

## Question
Is OUR model's CBB win probability overconfident for favorites at 0.75+ in past seasons (2025, 2026; season = end year)? Would a spread-implied win probability be a better replacement?

## Data (read-only)
- Model: `data/cbb/oos_predictions.parquet` (12,592 finals; seasons 2025, 2026), columns `p_home_win`, `mean_margin`, `sd_margin`, `home_score`, `away_score`, `start_utc`. Treated as out of sample as given by Ideas; I do not re-verify its walk-forward construction.
- Close: `data/cbb/closing_lines.parquet`. Moneyline row per game = scout284 rule: drop rows with null home_ml or away_ml, sort by `priority`, keep the first row per `game_id`. Closing spread = `home_spread` from the best-priority row with non-null home_spread (may differ from the ML row; stated).
- Finals/outcome: from the oos file itself (home_score > away_score; ties do not occur in CBB).
- Tip date and phase: `start_utc` converted to America/Los_Angeles. Nov-Dec = months 11,12. Jan-Mar = months 1,2,3. April games are reported only in per-season totals ("all phases"), never in a phase row.

## Definitions
- Favorite side = the side to which the MODEL gives p >= 0.75. pf = max(p_home_win, 1 - p_home_win) when >= 0.75. Outcome fw = 1 if that side won.
- Bands (by model pf): 0.75-0.85, 0.85-0.92, 0.92+ (upper bound inclusive of 1).
- hit-minus-p = mean(fw - p) over the set, where p is the model pf (or the alternative p named).
- Spread-implied (a): p_fav = Phi(fav_margin / sd), fav_margin = mean_margin signed to the favorite side. sd by tip month (Pacific): Nov-Dec 11.55 (as given by Ideas citing scout #280; I did not verify it), Jan-Feb 11.01, Mar and Apr 10.9 (as given by Ideas, "about 10.9"). Sensitivity (a2): sd fitted leave-one-season-out per phase (Nov-Dec, Jan-Feb, Mar-Apr) as sqrt(mean((margin - mean_margin)^2)) over ALL games of the other season in that phase.
- Market benchmark (a'): same Phi form with closing home_spread (fav margin = -home_spread signed to the favorite), same sd by month.
- Power de-vig close (b): implied p from American home_ml and away_ml, solve k with ph^k + pa^k = 1 by root finding on [0.1, 5]; p_home = ph^k, fav-side probability by the model's favorite side. Quality filter: raw overround ph + pa in [0.99, 1.25], else the row is dropped from close comparisons (count reported). Note scout284's bisection started at k=1, which cannot handle overround < 1; mine is the strict version.
- Log loss = mean of -(y ln p + (1-y) ln(1-p)), p clipped to [1e-6, 1-1e-6]. Differences are (model - alternative); positive means the alternative is better.
- Evaluation set F (comparisons): model-favorite games with BOTH a valid power close and a closing spread (complete case) so every probability is scored on the same games. Set A (all games): all games with valid close and spread, scored on the home-win outcome with p_home (model, (a), (a'), (b)).
- Decision set D (for overconfidence): ALL model favorites at 0.75+ in Nov-Dec pooled across 2025 and 2026 (no close required). Model p only.

## Bootstrap
Date-clustered (Pacific tip date), resample dates with replacement within the group, B = 2000, numpy default_rng seed 20261210, percentile 95% CI. Used for hit-minus-p, mean p, and log loss differences. Per-group seeds derived by drawing sequentially from one generator in a fixed group order (listed in the script).

## Decision rules (from Ideas, fixed)
1. IDEA-346 overconfidence is REAL only if, on set D, hit-minus-model-p <= -0.03 AND the 95% CI upper bound < 0. Per-season Nov-Dec and per-band numbers are reported as context, not as part of the rule. If the pooled rule fails but both seasons separately meet it, I will say so but still label the verdict NOT REAL by the rule.
2. SWITCH to spread-implied (a) only if (log loss of model - log loss of (a)) >= 0.002 in BOTH seasons on set F. (a2), (a') and set A are reported but do not drive the verdict. Bootstrap CIs are reported; the rule as given by Ideas is on point estimates, and I will state whether CIs exclude 0.
3. Everything else descriptive. No parameter is tuned on outcomes. No threshold is changed after seeing results.

## 2027 descriptive check (labelled NOT independent: same model family, includes games Ideas/scouts already looked at)
`research/cbb_track_2026-11-30/shadow/forecasts.jsonl`: per game_id, the latest record with observed_at < start_utc, pacific_date >= 2026-12-01. Join finals from `data/cbb/games.parquet` (final == True, season 2027, home_score vs away_score). Favorite = shadow p_home_win side >= 0.75. Report n, hit, mean p, hit-minus-p with date-clustered bootstrap CI, per-band, and for the same games the power close p (same rule, season 2027) and (a) using shadow mean_margin with sd 11.55. Note the shadow model (`cbb_track_travel_v1`) has a travel adjustment, so it is not identical to the oos model. Whatever finals exist at run time are used; the max included tip time is recorded.

## V-346a (NBA)
Requires an NBA out-of-sample win-probability file with finals AND closing moneylines for past seasons. Search locations: data/game_lines.db (game_lines is_close), data/_guardian_close_capture/nba, research/data_guardian/close_three_tier_nba_2026-27.csv, models/v2/games/artifacts/nba_h2h_cv.csv (+ ODDS_SOURCES.md), research/gamelines_rebuild_2026_11_04/nba_walkforward_*.parquet. If no file has both, the V-346a market comparison is SKIPPED and stated. As a clearly labelled descriptive extra (not the V-346a test), report the model-only hit-minus-p for NBA ML favorites >= 0.75 from the walkforward file's `p` (eligible_oos, 2024 and 2025 start-year seasons), Oct-Dec vs Jan-Apr.

## Outputs
results.json, REPORT.md (counterarguments first, confidence levels, all numbers from output), second-pass independent re-derivation `verify.py` with its output compared to results.json. Scripts: run.py.
