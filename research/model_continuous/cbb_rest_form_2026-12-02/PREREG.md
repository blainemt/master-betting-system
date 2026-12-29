# PREREG — CBB rest / short-rest / recent-form / travel round (paper only)

Written 2026-12-02 ~9:40 PM PT, BEFORE any model fit, outcome-based scoring, or Kalshi/closing-line join was run.
The only things executed before this file: inspection of schemas/counts, and `build_sample.py`, which uses dates and
`final` status only (no outcome, no Kalshi, no close) to define the sample and the split date. Its output is
`sample_split.json` (committed with this file). The Kalshi price file and the closing lines have NOT been opened for values.

## Question
Do rest, short rest, recent form and travel add out-of-sample skill for the CBB home-win probability (and for margin)
beyond team strength + home court?

## Data (all read-only; nothing written under data/cbb)
- `data/cbb/features.parquet`: price-free pregame v1 ratings forecast `raw_margin` (home-minus-away points; includes home court and neutral
  handling), scores, neutral flag, Pacific `game_day`. Seasons 2024-2027 (ending-year convention); season 2023 is used only as history for rest/travel/form.
- `data/cbb/games.parquet`: all finals (incl. opponents outside features) for rest-day history.
- `data/cbb/schedule_2023..2027.parquet`: venue city/state, neutral_site, for travel.
- Gazetteer (free static): `research/cbb_track_2026-11-30/data/city_geocode_coverage.csv` (GeoNames cities15000, already in repo);
  fallback GeoNames cities1000 (downloaded once, receipt in `data/gazetteer_receipt.json`); and a 7-entry manual patch of venue cities
  neither file resolves (Moon Township PA, South Easton MA, Maui HI, Lorman MS, Greenview SC, Lake Buena Vista FL, Wilkes Barre Township PA; approximate public coordinates, see `common.py`).

## Sample
Final games, season >= 2024, Pacific game_day <= 2026-11-28 (strictly before T0 2026-11-29 00:25:44 PST, so no sealed/paper-capture
game is touched), with both rest and travel computable. Games with a visiting team that has no recorded prior home venue (teams that never host in the data, typically non-D1) or an unresolvable venue are EXCLUDED from every model identically; the count is reported (9.4% at pre-registration: 1,919 of 20,415).

## Features (all as-of strictly earlier Pacific game days; sign = home minus away)
Baseline M0 inputs: `raw_margin`, `neutral` (team strength + home court).
- REST group: `rest_diff` = min(days since last final game, 7) home - away (no prior game in history => 7 after cap); `short_diff` = 1[days since last game <= 2] home - away.
- FORM group: `form_diff` = home form - away form; team form = sum of its last up-to-5 same-season game residuals / (k+3) (k = games available, 0 if none);
  residual (team view) = clip(actual margin - b0 * raw_margin, +-25), b0 = through-origin OLS slope of margin on raw_margin fit on TRAIN only.
  **N = 5, shrink 3, winsor 25 — fixed, no other N tried.**
- TRAVEL group: `travel_diff` = (away miles - home miles)/1000. Miles = haversine from a team's usual home (venue city of its last strictly-earlier non-neutral home game) to this game's venue; home team in a non-neutral game = 0. Neutral sites assign miles to both teams.
Not used: time-zone shift, altitude, 3-in-5 flag (IDEA-92 stays sealed-window-only), win-rate form, other N.

## Split (frozen; chronological by date, never random)
Unique Pacific dates in the sample = 474 (2023-11-06 .. 2026-11-28). Train = first 70% of dates = 331 dates, game_day <= 2025-12-04 (n=12,877).
Test = last 143 dates, 2025-12-05 .. 2026-11-28 (n=5,619). `score.py` asserts these equal `sample_split.json`.
NOTE: the test window includes Nov 1-28 2026, a window on which earlier rounds already looked at rest/travel diagnostics (IDEA-92 residual vs Kalshi, `cbb_track_2026-11-30`). It is therefore OOS relative to training but not a virgin sample for those two factors; stated up front.

## Models (no tuning beyond this grid)
- Home win: L2 logistic regression on standardized inputs. C in {0.01, 0.1, 1, 10} chosen per model by log loss on the last 20% of TRAIN dates (fit on first 80%), then refit on all train.
- Margin (home minus away): ridge on standardized inputs, alpha in {1, 10, 100, 1000} chosen the same way by MSE.
- Variants fitted: M0 (baseline), M_all (base + rest + form + travel), M_rest, M_form, M_travel (base + one group). That is the full variant list: 5 models x 2 targets. Nothing else is fit.

## Metrics and CIs
- Test Brier and log loss (probabilities clipped to [1e-6, 1-1e-6]) for home win; test RMSE for margin. Delta = candidate minus M0; negative = candidate better.
- Game-clustered bootstrap, 2,000 draws, seed 20261203 (one set of resampled test games shared across all deltas). Percentile 95% CIs.
- Coefficients: M_all logit and ridge coefficients (per 1 SD and per raw unit) from the all-train fit with fixed C/alpha, 95% percentile CI from 2,000 bootstrap resamples of TRAIN games (same seed stream).

## Look ledger and multiple comparisons (pre-declared family)
Primary test sample id `cbb_restform_20251205_20261128_homewin_test`, family of 9 looks registered in `research/model_continuous/LOOK_LEDGER.jsonl`
via `look_ledger.register_look`: M_all Brier, M_all logloss, M_all margin-RMSE; M_rest / M_form / M_travel Brier and logloss each. Holm-adjusted via `look_ledger.holm_adjust`.
This sample will be CLOSED after the round (9 looks > 3); no new variant on it. A feature group counts as "OOS-supported" only if its Holm-adjusted CI for BOTH Brier and logloss excludes 0 in the good direction AND its M_all coefficient CI excludes 0. Even then it is only a forward-test candidate.

## Kalshi price comparison
Only where real Kalshi YES asks observed before tip exist for TEST-window games: `research/cbb_track_2026-11-30/data/scored_contracts.parquet`, family `winner`, phases `development` (2025-26 hourly pre-start candles) and `replay_2026` (Nov 2026), requiring 0 < bid <= ask < 1, game_day <= 2026-11-28. These are pre-start candle asks, but my model p for them was never logged before tip, so this is an EXPOSED diagnostic, not held-out OOS under `holdout_2026-11-29/PREREG.md` rule 3. Side mapped by ticker suffix = team abbreviation. Metrics: Brier and logloss, model minus ask, M_all and M0 each, game-clustered bootstrap (same seed/draws). Registered as 4 looks on sample `cbb_restform_kalshi_pretip_winner_dec2025_nov2026`. The sealed NCAAB look (>=14 Pacific dates, earliest ~Dec 14) and the paper-capture holdout (`research/ncaab/capture`, `research/cbb_track_2026-11-30/shadow`) are NOT opened. If zero asks match, state "edge vs Kalshi price: not measurable, n_ask=0".
Held-out (T0-style) n_ask for this model = 0 by construction.

## Bookmaker diagnostic (clearly NOT Kalshi)
`data/cbb/closing_lines.parquet` (phase explicit_close, retrospective provider closes) on test games: OLS slope of close residual r = margin + home_spread on the OOS margin adjustment adj = pred_margin(M_all) - pred_margin(M0), game-clustered bootstrap 95% CI (2,000 draws, same seed). Slope ~0 = priced in; ~1 = book missed what features capture. 1 look on sample `cbb_restform_bookclose_diag_dec2025_nov2026`. Not Kalshi evidence; no bookmaker number is used as a Kalshi stand-in.

## Verdict rule
Promote nothing unless the existing promotion rule is met (OOS winner vs the Kalshi ask on held-out n_ask, CI excluding 0). It cannot be met this round (held-out n_ask = 0). Report plain confidence levels. Missing data goes to IDEA_QUEUE.md as queue items.
