# PREREG_minutes.md

Paper only. Written 2026-11-30 PT, before any outcome scoring in this folder. One declared look. No production change.

## Question

Can a hierarchical pregame minutes model (player, team, coach, rest, spread, blowout risk) reduce minutes error and, as a second score, reduce prop residual versus a de-vigged close, on games we can actually join to real Kalshi prop prices?

## Equations

Target: `M_i`, official minutes for player-game i (box score). Linear mixed model on the training player-games that have a recorded M_i and pregame features known before tip:

```
M_i = α + u_player[p] + u_team[t] + u_coach[c]
    + β_rest * rest_i + β_opp_rest * opp_rest_i
    + β_spread * spread_i + β_blowout * blowout_risk_i
    + β_home * home_i + ε_i
```

`u_*` are random intercepts, variance components estimated on train only (restricted ML if the library supports it; otherwise a regularized fixed-effect alternative with the same predictors, declared in the results if the mixed model cannot be fit). Predicted minutes on eval use only train-estimated parameters (unseen players shrink to the team/coach/global intercept as available).

Baseline minutes: (B1) the `proj_min` already stored on `k_legs` when present; (B2) the player's mean minutes on train games only, with global mean fallback.

If a named term has no local pregame data, drop it and mark that term blocked-no-data. Do not impute coaches or spreads from memory. Inventory at prereg time: `k_legs` has `proj_min` (NBA 45,540 non-null excluding barred), `blowout_high`, `rest`, `opp_rest`, `is_home`. `data/raw/nba_box/` has 148 local box JSON files (some history may have been archived to Drive). No coach file was found under `data/` or `models/` by name. Spread must be joined from a local pregame source (for example `data/game_lines`) with a timestamp before start; if that join cannot be authenticated, the spread term is blocked.

## Second score (prop residual)

For NBA prop legs in `k_legs` with a join to predicted minutes:

```
residual_close = y - π_close
```

where `π_close` is a de-vigged close of the same ticker/side. If a true close (last pregame mid or last pregame ask, documented) does not exist in local files, this second score is blocked-no-data. Do not pretend a T-6h `k_legs` ask is a close. A substitute "residual vs the k_legs ask" may be reported as non-evidence for the close question, labelled so.

A minutes-adjusted prop probability is out of scope for promotion in this prereg (that would be a new family of models). We only test whether minutes error on eval is lower than B1 and B2, and whether |residual_close| is associated with minutes error (descriptive Spearman, not a promotion gate).

## Windows

Player-games with box dates in 2026-11-06..2026-11-21 train, 2026-11-22..2026-11-27 eval. Do not use Nov 28-29 boxes to fit or choose. If local boxes do not cover the eval window, stop and mark the model blocked-no-data.

## Metrics

- Minutes MAE and RMSE, eval player-games, compared with B1 and B2. Game-clustered bootstrap B=2000, seed 20261135, 95% CI on MAE differences (candidate minus baseline). Negative favors the candidate.
- n players, n games, n with coach, n with spread, n with blowout, n with rest.
- Prop residual score only if π_close exists: mean residual, MAE of residual, by minutes-error quartile (descriptive).

Survive: eval MAE 95% CI vs both B1 and B2 entirely below 0, n_games >= 20, and every declared term either included or explicitly blocked. Promotion still requires a priced close residual improvement and n_days>=14, which this window does not have. Expect failure or a minutes-only statistical improvement that is not an edge vs Kalshi.

## Multiplicity

One fitted minutes model (the equation above, dropping blocked terms). No search over which terms to keep beyond the blocked-data rule. No alternative link functions.

## Hard rules

Same as the other preregs in this folder. Stay out of `research/alt_factors_2026-11-30/` (blowout/fatigue factors on alt lines are that track's job; we may use the `blowout_high` column already on `k_legs` only).
