# Preregistration: NBA blowout-minutes adjustment and teammate-availability mixtures (paper only)

Registered by NBA Specialist on Wednesday Dec 16 2026, about 5:25 PM PT, **before** any December box score was fetched or any outcome was joined. Requested by Grok Bot (relayed). Paper only: no model in use, protected DB (master.db, snapshots.db, odds_hist.db, pm.db), recorder, :8787 app, forever2.sh, git-tracked source or live placement is touched. Code lives in `research/nba_specialist/blowout_mixture/`.

## Inventory done before registration (no outcomes looked at)

- Forecasts: archived pregame snapshots `data/predictions/nba_2026-12-*.json` (model_version `nba-p0-cv-selected`). Each player row carries a full per-market PMF, `projected_minutes`, `injury_status` (as of `injury_fetched_at`), `forecast_built_at`, `game_tip_utc`, and blowout fields (`blowout_spread`, `blowout_total`, `blowout_prob`, `blowout_source`, `blowout_asof`). **`pregame_starter` is null in every December row** (0 of all rows in every snapshot inspected).
- Legs: `data/leg_prob_sidecar.jsonl`, kind=snapshot, sport=nba: Kalshi alt-strike props (KXNBAPTS / REB / AST / 3PT), with ticker, side, model_p, cal_p, ask, bid, computed_at, tip, game_id (ESPN event id) and model_generated. After keeping the latest snapshot per (ticker, side) strictly before tip: **6,261 legs**, tips Dec 4–8 and Dec 10–13 2026 PT (9 dates; no Dec 9 legs). 4,037 NO legs; 1,722 NO legs with raw model_p in [0.85, 0.95) across 45 games.
- Provenance check: each leg's `model_generated` matches the `generated` stamp of exactly one archived prediction file; recomputing P(NO) from that file's PMF reproduces the logged model_p to within 5.1e-5 on all 6,018 legs first matched (all 6,261 match after the position-suffix fix). So the baseline is the actual served raw distribution.
- Outcomes: not yet joined. Local `data/raw/nba_v2/box` covers only part of the December games, so final ESPN summaries will be fetched (public site API, paper-only grading) into `research/nba_specialist/blowout_mixture/cache/summary/`.

## Common rules

- Unit: one Kalshi leg (ticker, side), latest snapshot before tip, baseline p = P(side) recomputed from the matched snapshot PMF (equals logged raw model_p). Kalshi strike k means YES = stat >= k, NO = stat <= k-1.
- Adjusted probabilities are produced by scaling the stat distribution's mean (the same mean-scaling the engine uses in `engine.blowout.adjust_projection`): P(X_scaled < k) = P(X < (k - 0.5)/s + 0.5) with linear CDF interpolation.
- Exclusions (counted and reported): game not final in the ESPN summary, missing summary, player not found in the box, player did not play (0 minutes / DNP; Kalshi void handling is not modeled). No other filtering.
- Scoring on raw model p (pre-calibration), since both adjustments act before calibration. Probabilities clipped to [1e-4, 1-1e-4] for log loss.
- Metrics: log loss, Brier, hit rate, mean p, calibration gap = actual hit rate - mean predicted p, by band of **baseline** p: 85–87.5, 87.5–90, 90–92.5, 92.5–95% (same rows for both arms, so comparisons are paired). Paired deltas (adjusted - baseline; negative = better). 95% CIs from a game-clustered bootstrap (resample ESPN game_id with replacement), B = 2000, seed 20261216, percentile intervals.
- Slices: (1) PRIMARY: NO legs with baseline p in [0.85, 0.95); (2) all legs (both sides); (3) for blowout also |spread| buckets <5, 5–9.5, >=10, and for mixture the subset of primary legs with at least one material Q/DTD teammate.
- Walk-forward by game date (PT tip date). Dates in order: Dec 4, 5, 6, 7, 8, 10, 11, 12, 13. Held-out = last 20% of dates = **Dec 12 and Dec 13**. Neither method fits anything on outcomes from the same or later dates.

## Test 1: blowout-minutes adjustment

H1: scaling the stat mean by adjusted/projected minutes, with starter minutes -L*P15 and bench +G*P15 (P15 = P(|margin| >= 15) from the pregame spread, normal SD 12*sqrt(total/225)), lowers paired log loss and Brier.

- Formal test under the original Oct 21 prereg (`research/blowout/PREREG.md`): requires an explicit pregame starter role. Since `pregame_starter` is null everywhere, the formal eligible row count is expected to be 0 and will be reported as such (not evaluable, not negative).
- Exploratory proxy (registered now, **cannot promote by itself**): starter := one of the top 5 `projected_minutes` among non-Out players of that team in the same snapshot. Variants A (L=6, G=3) and B (L=8, G=4). P15 = the snapshot's own `blowout_prob`, used only if `blowout_asof` is before tip. Legs without a spread get no adjustment and are reported separately.
- "Closing spread" caveat: the spread used is the latest recorded main line at forecast time (`blowout_asof`), which may be minutes to hours before tip; it is not guaranteed to be the closing line.

## Test 2: teammate-availability mixture

H2: for player i, mixing "teammate plays" and "teammate sits" projections weighted by an out-of-sample play probability lowers log loss / Brier on 85–95% NO legs, mostly in the subset with a Q/DTD teammate.

- Material teammates: same team, same snapshot, status in {Questionable, Day-To-Day, Doubtful, Game Time Decision}, projected_minutes >= 15; at most the 3 with the highest projected minutes.
- The baseline already treats these teammates as playing (the model zeroes only explicit OUT). So "plays" = baseline PMF.
- "Sits" = mean scaled by s = 1 + rho * mu_j / sum(mu_k), where mu is the model mean of the same market and the sum runs over same-team players in the snapshot with status not Out/Suspension and projected minutes > 0, excluding j. Multiple sitting teammates multiply their factors. Primary rho = 0.5; sensitivities rho = 0.25 and 1.0 (not fitted; reported as sensitivity only).
- Play probability q by status, walk-forward: Beta posterior mean from history rows dated strictly before the leg date. History rows = every player with that status in the canonical pregame file `data/predictions/nba_<date>.json` from Nov 1 2026 onward, outcome = played (> 0 minutes) in the final ESPN box. Priors (assumption, documented as such): Questionable 0.50, Day-To-Day 0.70, Doubtful 0.20, GTD 0.60, each with prior strength 10. Sensitivity: fixed q = 0.3, 0.5, 0.7 for all statuses.
- Teammates assumed independent; enumerate all 2^m play/sit combinations.

## Pass / promotion criteria (both tests)

PROMOTE only if all hold on the held-out dates (Dec 12–13), primary slice: paired delta log loss < 0 and delta Brier < 0 with both 95% upper bounds < 0; at least 100 held-out games and 5 distinct dates in the evaluated set (carried over from the Oct 21 prereg); no baseline-p band's |calibration gap| worsens by more than 1 point; and, for Test 1, an explicit pregame starter role (the proxy can never promote). Also needs a fresh out-of-sample holdout on new slates before tickets use it (Coach rule, Dec 16).

KEEP OFF if the evaluated data are adequate and the delta CI excludes improvement or shows harm. NEEDS MORE LOGGING if gates on data volume or required fields fail. Expected outcome stated before running: the 100-held-out-game gate is expected to fail (the 9 dates have far fewer than 100 games in the last 2 dates), so the most likely verdict is NEEDS MORE LOGGING with a directional diagnostic.
