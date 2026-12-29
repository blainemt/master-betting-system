# Round 531 — Leak-correction addendum (written before scoring the corrected challenger)

**Date:** 2026-12-26 PT / after the original PREREG.md scoring run
**Status:** correction of the pre-registered challenger in `PREREG.md`.

## What was found (provenance only, before re-scoring)

The original challenger feature list included `route_proxy_prior` (last item of `PRIOR_FORM` in
`score_round531.py`). In `research/freebuff_runs/fs_nfl_build.py`:

```
base['route_proxy_prior'] = base['snap_pct'] * base['team_pass_rate_ewm5']
```

`snap_pct` on that row is the **target game's** snap share (merged from the target game's
`snap_counts`/`raw` row); only `team_pass_rate_ewm5` is prior-timed (`shift(1).ewm(5)`).
Verified in `fs_nfl_contracts_features.parquet`: `route_proxy_prior == snap_pct *
team_pass_rate_ewm5` on **100%** (41,038/41,038) of rows, and `route_proxy_prior !=
route_proxy_last` on 99.995% of rows. Therefore `route_proxy_prior` uses post-game (or
in-game) information from the game whose prop outcome `y` is being predicted, and the
original PREREG statement that every challenger feature was strictly prior-timed was
incorrect for that one column.

The other `route_proxy_*` features (`route_proxy_last`, `_ewm5`, `_ewm10`, `_ma3`) are
`shift(1)`/EWM/rolling transforms of `route_proxy`, so they use **prior** games only and
remain eligible. All other challenger features were audited in `fs_nfl_build.py`: the
remaining `*_last/ewm5/ewm10/ma3` columns are built from `groupby('pid')[stat].shift(1)`;
market/context columns are pregame (`market_p`, `line`, `modal`, `alt_dir`, spread, total,
weather, rest, position). No other current-game column is in the challenger list.

## Corrected specification (otherwise identical to PREREG.md)

- Same data: `research/freebuff_runs/fs_nfl_contracts_features.parquet` (41,038 rows, 561
  games, seasons 2023–2025), same markets, same two chronological folds (train 2023 → test
  2024; train 2023–24 → test 2025), same baseline (calibrated market logit `y ~ 1 +
  logit(market_p) + line + is_wr + is_te + is_rb`).
- **Challenger = the PREREG LightGBM challenger with the single column
  `route_proxy_prior` removed.** All hyperparameters, seed, features and preprocessing are
  unchanged.
- Same 3 endpoints, same 2,000-draw game-cluster bootstrap (seed 20261235), same Holm
  family of 3: pooled test ΔBrier (challenger − baseline) for `player_receptions`,
  `player_reception_yds`, `player_rush_yds`. Negative = challenger better.
- New sample id `nfl_gbdt_nonlinear_residual_fs_wf_2023_2025_leakfix` (3 looks planned,
  separate from the already-registered leaking-spec looks under
  `nfl_gbdt_nonlinear_residual_fs_wf_2023_2025`). All looks are registered for the audit
  trail.
- Decision unchanged: **no promotion** regardless of result (bookmaker closing proxy, not
  Kalshi asks; exposed diagnostic only).
