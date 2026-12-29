# MODEL_V2 core

Offline Python modules; numpy/pandas/scipy required except `venue.py`, which
uses only the standard library. No network or Odds API calls.

- `venue.py`: one-contract Kalshi rounded general taker cost, cash-risk EV,
  sportsbook implied probabilities, multiplicative gross parlay payout and
  venue contract descriptions from `break_even_table()`. Kalshi cost at .50
  is .52. Actual series fees and combo quotes govern executable trades.
  `dabble_leg_break_even(over, under)` returns the conservative eligible
  no-vig Over proxy or `None`, **not an entry break-even probability**. Both
  decimal quotes must pass the standard-proxy filter in
  `docs/DABBLE_PRICING.md`. Dabble/PrizePicks require actual entry schedules;
  proxy leg prices must not be multiplied into a ticket payout.
- `feature_store.py`: `FeatureStore(sport, stat, cache_dir=...)` loads local
  predictions/scored DataFrames. `asof(date, kind='predictions')` returns games
  through the supplied date with history timestamps strictly before game
  start (`game_start`, falling back conservatively to midnight `date`).
  Missing history is excluded. Returned columns are identities, history
  timestamps and an explicit historical-feature allowlist; outcomes and
  current-game box statistics are excluded. This is a historical game cutoff,
  not a cache-version time-travel API. `register_feature(name, func,
  available_at)` requires a timestamp column valid on every source row and
  rejects missing/equal/later timestamps. Functions receive only the safe
  frame; they are trusted to honor their declared provenance, including any
  external state they access. `audit()` asserts no raw timestamp violations
  and reports feature names, availability coverage and dates. No timestamp
  audit can establish the provenance of upstream feature calculations.
- `sim.py`: `simulate(legs, n=200000, seed=None, correlations=None,
  team_totals=None)` accepts dictionaries with `mu`, `r`, `line` for NB
  counts (variance `mu + mu**2/r`), or `dist='normal'`, `mu`, `sigma`, `line`
  for yards. `side` defaults to `over`. Relationship metadata is `sport`,
  `game`, `pid`, `team`, `opp`, `stat`. Fitted league-level latent Gaussian
  rhos come from `data/parlay_corr_v1.json`: SP, TM-S/TM-D, OP-S/OP-D, GT,
  XG. Missing fits are zero with explicit pair flags; same-player same-stat
  ladders share a physical draw and must declare identical parameters.
  Correlations undergo eigenvalue clipping and diagonal normalization, with
  a repair flag. These are empirical copula assumptions, not causal team
  mechanics. `correlations={}` supplies an unfitted zero-rho baseline.
  Output contains boolean `hits` (draws × legs), physical `values`, `p_all`,
  `p_k` indexed by exact hit count, analytic/simulated marginals, Monte Carlo
  standard errors, correlation matrix and diagnostics. Integer pushes are
  non-hits; caller must supply separate settlement logic for voids/refunds.
  NB here is unconditional, unlike the push-conditional probability function
  in `models/projection_v4/metrics.py`. Half-line markets avoid that difference.
  `alt_ladder(leg, strikes)` returns monotone strict-over probabilities.
  A `p` field instead requests a calibrated binary copula marginal; its
  physical value is unavailable and cannot enter a team total.
  Optional `team_totals=[{'name': ..., 'players': [column indices],
  'residual': {'mu': ..., 'r': ...}, 'line': ..., 'side': 'over'}]` sums
  distinct player draws in the same game/team/additive stat and an independent
  residual for omitted players. Normal residuals use `sigma` and
  `dist='normal'`. Output `team_totals` contains draws and `team_hits` contains
  optional threshold indicators sharing those exact player outcomes. The
  caller must select additive units and nonnegative residuals for counts;
  assists/points in hockey cannot be equated to team goals. No possessions,
  fixed roster minutes, team-score calibration or game margin is inferred.
- `parlay.py`: `construct_ticket(candidates, bankroll, target_legs=10, k=1,
  fractional_kelly=.25, day_exposure=0, n=200000, seed=0)` accepts candidate
  dictionaries with calibrated `p`, probability uncertainty `sd`, gross
  multiplicative `decimal` price and simulator metadata. Supported ticket
  lengths are 10/12/16. Sizing uses `max(0,p-k*sd)` in joint scenarios. Greedy
  additions must satisfy `P(B|A)*D_new/D > 1`; eligible additions are ranked
  by capped expected log wealth. This is a heuristic search, not a global
  combinatorial optimum. More than two legs per game require known rhos for
  every selected pair in that game. Duplicate player/stat representations
  are rejected. Prices must be executable multiplicative all-hit prices;
  same-game venue repricing requires a separate quoted-payoff adapter.
  Return is explicit `status='no bet'` with zero stake for nonpositive EV,
  unavailable ticket length or exhausted exposure. A bet includes chosen
  legs, lower probabilities, dollar stake/EV, P(win), P(lose entire stake),
  expected log wealth/growth and dollar EV sensitivity when every lower
  marginal drops another .02 using shared random draws. Stake is quarter
  Kelly by default, capped at 1% of bankroll and remaining 3% day budget.
  `day_exposure` is dollars, not a fraction; callers must update it after
  reserving each ticket. Binary-ticket sizing uses its simulated all-hit
  probability; `size_portfolio(shared_scenario_wins, payouts, bankroll, ...)`
  jointly optimizes simultaneous tickets before fractioning and capping.
  Prior exposure reserves budget but its unknown returns are not modeled;
  include existing tickets in shared scenarios for a true slate objective.
  `size_portfolio` returns total dollar EV and probability every ticket loses.
  Rare long-ticket wins have substantial Monte Carlo error: zero observed
  hits lead to no bet, and simulation estimates are not evidence of an edge.


- `tailcal.py`: `python3 -m engine.tailcal` evaluates served tails on a full
  half-point ladder and actual book strikes; fits on 2024–25, evaluates on
  2025–26, and writes `research/engine/TAILCAL.md` and
  `data/engine/tail_calibrator.json`. Dependent ladder rows are not independent bets.
- `tail_runtime.py`: stdlib `adjust(...)` applies exact-strike market-blend
  calibration, otherwise book-strike calibration, conservative league proxy,
  or explicitly flagged raw probability. Returns raw, `p_if_plays`,
  `play_prob`, method/source and `prob = play_prob * p_if_plays` for top-list
  ranking. NBA combo proxy maps are heuristics, not fitted combo calibrators;
  NHL points, NFL and game lines remain raw-uncalibrated.
- `injury_hist.py`: `python3 -m engine.injury_hist` reads cached official NBA
  5 PM ET injury reports and ESPN boxes, writing `data/engine/play_prob.json`.
  Reports appearance (minutes > 0) by status, separating G League assignments.
  The optional `fetch` command downloads reports; the no-argument build is
  offline and does not modify the raw cache. Runtime Available/active/not-listed
  statuses use P(play)=1; the empirical Available row is descriptive.

Other workers can call these modules from `engine/harness.py`'s
`harness.evaluate_bets`; this module does not import or alter that harness.
Feed calibrated, earlier-only marginals and actual prices into ticket
construction; keep realized outcomes only in the evaluation/grading layer.

Validation: the default interpreter lacks pytest. An existing offline copy
works without installation or network access:

```sh
PYTHONPATH=/tmp/mb-test-deps PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q tests/test_engine_core.py
```

Eight tests pass: venue math, analytic marginal/independence checks, PSD,
ladder/player/team coherence, negative-EV refusal, positive ticket risk caps,
shared-loss portfolio sizing, and leaking-feature rejection.

Raw-cache leakage audit, October 21, 2026: **fails** with 63 equal-date
history rows in each NBA prediction cache, 252 file-row violations in total.
These rows are excluded by `asof()`; scored caches have zero violations.
Missing timestamps count as unavailable coverage rather than confirmed
leakage. Cache correction is outside the six permitted files; this audit
intentionally reports the source problem and exits 1 instead of claiming
zero violations. Output of `python3 -m engine.feature_store --audit`:

```text
nba_assists_predictions.pkl: rows=97559 violations=63 coverage=0.9941 unavailable=513 dates=2023-10-24..2026-10-20
nba_assists_scored.pkl: rows=23804 violations=0 coverage=1.0000 unavailable=0 dates=2023-11-01..2026-04-12
nba_points_predictions.pkl: rows=97559 violations=63 coverage=0.9941 unavailable=513 dates=2023-10-24..2026-10-20
nba_points_scored.pkl: rows=41805 violations=0 coverage=1.0000 unavailable=0 dates=2023-11-01..2026-04-12
nba_rebounds_predictions.pkl: rows=97559 violations=63 coverage=0.9941 unavailable=513 dates=2023-10-24..2026-10-20
nba_rebounds_scored.pkl: rows=28616 violations=0 coverage=1.0000 unavailable=0 dates=2023-11-01..2026-04-12
nba_threes_predictions.pkl: rows=97559 violations=63 coverage=0.9941 unavailable=513 dates=2023-10-24..2026-10-20
nba_threes_scored.pkl: rows=21013 violations=0 coverage=1.0000 unavailable=0 dates=2023-11-01..2026-04-12
nfl_receiving_yards_predictions.pkl: rows=113847 violations=0 coverage=0.9909 unavailable=1031 dates=2020-09-10..2026-10-19
nfl_receiving_yards_scored.pkl: rows=21145 violations=0 coverage=1.0000 unavailable=0 dates=2023-09-07..2026-01-04
nfl_receptions_predictions.pkl: rows=113847 violations=0 coverage=0.9909 unavailable=1031 dates=2020-09-10..2026-10-19
nfl_receptions_scored.pkl: rows=9788 violations=0 coverage=1.0000 unavailable=0 dates=2023-09-07..2026-01-04
nfl_rushing_yards_predictions.pkl: rows=113847 violations=0 coverage=0.9909 unavailable=1031 dates=2020-09-10..2026-10-19
nfl_rushing_yards_scored.pkl: rows=10105 violations=0 coverage=1.0000 unavailable=0 dates=2023-09-07..2026-01-04
nhl_points_predictions.pkl: rows=147005 violations=0 coverage=0.9960 unavailable=590 dates=2023-10-10..2026-10-20
nhl_points_scored.pkl: rows=7379 violations=0 coverage=1.0000 unavailable=0 dates=2023-11-02..2026-10-20
nhl_sog_predictions.pkl: rows=147005 violations=0 coverage=0.9960 unavailable=590 dates=2023-10-10..2026-10-20
nhl_sog_scored.pkl: rows=6556 violations=0 coverage=1.0000 unavailable=0 dates=2023-11-02..2026-10-20
FAIL: 252 raw-cache timestamp violations; asof() excludes these rows.
```
