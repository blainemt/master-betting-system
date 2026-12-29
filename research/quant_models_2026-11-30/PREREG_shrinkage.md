# PREREG_shrinkage.md

Paper only. Written 2026-11-30 PT, before any outcome scoring in this folder. One declared look on the evaluation window. No production change. Frozen R_prod is not edited.

## Question

Does an explicit Bayesian / logit-normal shrinkage of the model's player-rate probability toward the market ask beat both the ask itself and the frozen R_prod rule, on Brier, log loss, and hit-minus-ask by band, using real timed Kalshi asks?

## Counter-case

R_prod already shrinks toward the ask (NBA prop 0.13/0.87, NHL 0.35/0.65, NFL and game lines ask-only; model_p >= 0.95 → ask). Strategy Lab Exp 39C reported an ask-anchored leg_prob essentially tying the ask (Brier +0.00014). A shrinkage model only matters if it beats the ask itself, not merely the raw model.

## Equations

Market prior: `π_i = ask_i`. `k_legs` has no bid, so we cannot form a classical de-vig mid. Label "ask prior, not classically de-vigged". Kalshi fees are applied only in the fee-adjusted hit-minus-ask secondary metric, not inside the probability model.

Frozen R_prod (baseline, not fitted):

```
if model_p is missing or model_p >= 0.95 or w <= 0:  p = ask
else:  p = w * model_p + (1-w) * ask
```

with frozen `w` in `{nba|prop: 0.13, nhl|prop: 0.35, else: 0}`. Family is `prop` if `family` starts with `player_` or otherwise matches props; `SPREAD`/`TOTAL` are game lines (`w=0`).

Linear-probability shrinkage (S-lin), same cap rule as frozen:

```
p = w_hat * model_p + (1-w_hat) * ask    if model_p < 0.95 and present
p = ask                                   otherwise
```

`w_hat` is fitted. Clip p to (1e-6, 1-1e-6).

Logit-normal shrinkage (S-logit), market prior on the logit scale:

```
logit(p) = logit(ask) + (1-λ) * (logit(model_p) - logit(ask))
         = (1-λ) * logit(model_p) + λ * logit(ask)
```

with `λ ∈ [0,1]`. Same 0.95 cap: if model_p >= 0.95 or missing, p = ask (λ effectively 1). This is a Gaussian (logit-normal) posterior mean when the prior and the model "likelihood" are logistic-Gaussian with precision ratio λ:(1-λ).

Beta-binomial hierarchical (S-beta), optional only if S-lin and S-logit are scored first and time remains; still counts as a look if run:

Prior `p ~ Beta(κ*ask, κ*(1-ask))` with `κ>0`. Treat the model as a pseudo-count of `n_m` trials with `n_m * model_p` successes. Posterior mean:

```
p = (κ*ask + n_m*model_p) / (κ + n_m)
```

Identifiability: we fit a single ratio `r = n_m / (κ + n_m)` on train (equivalent to S-lin). Therefore S-beta is NOT a separate look unless we put a hierarchical prior on κ by league or family and use a real count `n_m` (for example prior-game attempts). If a real `n_m` cannot be joined from local files, do not run S-beta and mark it blocked-no-data. Do not invent counts.

## Parameters and fitting

Looks (count these):

- S1: one global `w_hat` in [0,1] for S-lin, fit by minimizing train log loss, cap rule frozen. Grid or bounded scalar optimizer; declare grid `w = 0, 0.01, ..., 1.00` (101 points). Seed unused. This is 1 look.
- S2: `w_hat` fitted separately on train for each cell in `{nba|prop, nhl|prop, nfl|prop, nba|game, nhl|game, nfl|game}` that has at least 200 train legs; cells under 200 use the global S1 weight. Same grid. This is 1 look.
- S3: one global `λ` for S-logit, grid `λ = 0, 0.01, ..., 1.00`, train log loss, same cap. 1 look.
- S4: per-cell `λ` as in S2. 1 look.

Baselines, not looks: raw `model_p` (with cap at 0.95 replaced by ask, and also raw uncapped as a diagnostic only), ask, frozen R_prod.

No other features, no extra interactions, no peeking at eval to choose the grid.

## Windows

Same as `PREREG_joint_copula.md`: train 2026-11-06..2026-11-21, eval 2026-11-22..2026-11-27, barred 2026-11-28 and 2026-11-29. Eval is 6 days (IDEA-56 fail). Promotion impossible this round.

## Sample

`research/mass_search/data/k_legs.parquet`, all complete rows excluding barred days: 59,874 legs, 261 games, timed asks (`tts_h > 0`), `ask` in (0, 0.90], `model_p` and `y` present. Train 38,708; eval 21,166.

Ticker families: player_points, player_rebounds, player_threes, player_points_rebounds_assists, player_assists, player_reception_yds, player_receptions, player_rush_yds, SPREAD, TOTAL, player_pass_yds. Leagues NBA/NHL/NFL.

No 0.90-0.99 asks: that band is blocked-no-data. The 0.90 exact bucket (n=887 excluding barred, not split here) may be reported as a descriptive band but is not a fitted cell.

## Metrics (eval)

Primary: log loss and Brier versus ask and versus R_prod. Differences (candidate minus baseline) with game-clustered bootstrap B=2000, seed 20261133, 95% percentile CI. Negative is better for the candidate.

Secondary: hit minus ask in percentage points, and fee-adjusted `r = (y - ask - 0.07*ask*(1-ask))*100`, by band `[0.05,0.50), [0.50,0.70), [0.70,0.80), [0.80,0.90],` overall, and by league×family. Same bootstrap. Not used to pick among S1-S4 except as a report.

Kill / survive:

- A candidate survives only if, on eval, both log loss and Brier differences versus the ask have 95% CI entirely below 0, AND both differences versus frozen R_prod have 95% CI entirely below 0, and n_ask > 0.
- Otherwise it failed. Beating the raw model only does not count.
- Promotion additionally requires n_days >= 14 on eval, which this window does not have. So even a statistical survivor is not promoted.

## Multiplicity

Four fitted looks (S1-S4) if all run; fewer if a cell is empty. Report all. Do not add unofficial weights.

## Hard rules

Same as the joint prereg. Do not change `data/engine/alt_ladder_v1.json` or `engine/alt_ladder.py`.
