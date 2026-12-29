# PREREG — NFL alt-line distribution angle `paper:nfl_alt_dist`

Registered 2026-10-21 (PT) before any venue price is compared with any outcome and before the
engine-selection backtest is run. Follows `nfl_situ` (0/207 survivors), whose one lead was:
realized home-margin residual SD 12.2–12.8 since 2015 (12.18 in 2025–26) and fat key-number mass,
versus the 13.5–13.9 Normal often used for alt ladders.

## 1. Engine (frozen by the selection rule in §2)
Source: nflverse `games.csv` (`data/raw/nfl_games.csv`), all game types, completed games only, played
strictly before the decision date (walk-forward). Window: the 8 prior seasons plus completed games
of the current season. Spread `s` = nflverse `spread_line` convention (home expected margin, +home fav).

Candidates, each giving P(home margin = m | s) and P(total = t | L) on integers:
- **K (kernel-empirical, discrete)**: weights w_i = exp(-(s_i - s)^2 / (2 h^2)), h = 1.0 point;
  spread side symmetrized by adding every game mirrored (s,m) -> (-s,-m). If effective N
  (sum w)^2/sum w^2 < 400, h doubles until it is >= 400. pmf = 0.97 * weighted counts +
  0.03 * discretized Normal(s, 12.5) (spread) / Normal(L, 13.0) (total) for tail support.
  Totals: same kernel on total_line, no mirroring.
- **R (residual-empirical)**: the `nfl_situ` baseline — unconditional residual (outcome - line)
  empirical, P(outcome > x) = smooth_gt(r, x - line).
- **N (Normal)**: Normal(s, sigma_hat) with sigma_hat = residual SD of the window.
Key numbers 3/7/10 are handled by K's discrete empirical mass (not Normal).

## 2. Engine selection (pre-specified; held-out seasons untouched)
Walk-forward by season, test seasons 2015–2024 (training = 8 prior seasons). For each game, binary
outcomes at half-point strikes x in line ± {0.5, 1.5, …, 17.5} (spread: home margin > x;
total: total > x). Metric: mean per-game strike log loss. Choose the candidate with the lowest
mean; ties within 0.0005 go to the simpler (N < R < K). 2025–26 seasons are reported separately
as a confirmation only and cannot change the choice. One choice per market (spread, total).

## 3. Venue implied dispersion (measurement, not a test)
- Venues: Kalshi `KXNFLSPREAD` / `KXNFLTOTAL` ladders (public API and the app's captured
  quotes); The Odds API `alternate_spreads`, `alternate_totals` (+ main `spreads`, `totals`),
  region `us`, current events within 7 days. Budget <= 300 Odds API credits in this round in total
  (including §5), and never let `x-requests-remaining` fall below 10,000 (checked from headers before
  every call).
- Probabilities: sportsbooks — pairwise multiplicative no-vig at each point (both sides required);
  Kalshi — mid = ask - (ask-bid)/2.
- Fit per (game, venue): z_j = Phi^-1(1 - p_j) regressed on strike x_j (p_j in [0.03, 0.97],
  >= 4 strikes): z = (x - mu)/sigma. Report median sigma by venue and by book, and the same fit
  applied to our engine's probabilities at the same strikes (apples-to-apples), and compare with the
  realized residual SD (12.2–12.8).

## 4. Forward paper angle `paper:nfl_alt_dist`
- Decision window: pregame only, T-90m to T-5m before kickoff, first run in the window per event
  (frozen via `edge_log.log_legs`; graded by the normal pick_tracking/close pipeline).
- Anchor: median main line among non-Kalshi sportsbooks in `quotes` at decision (selection-signed
  spread converted to home margin); fallback = Kalshi ladder 50% crossing (flag `anchor:kalshi`).
  No juice adjustment of the anchor (v1).
- Our p: frozen engine (§2) at the anchor, for the exact strike.
- Venue break-even: Kalshi YES ask + Kalshi quadratic taker fee (`models.lab.kalshi_alt.fee`); for
  sportsbooks, median American price across books offering that exact line, converted to 1/decimal.
  Quotes must be fetched within the last 20 minutes and pregame.
- Bet rule: p_ours - break_even >= 0.05, break_even in [0.05, 0.95]. All qualifying strikes are
  logged (flags carry strike distance from anchor); analysis clusters by game.
- Flags: `paper:nfl_alt_dist`, `paper only`, `engine:<K|R|N>-<version>`, `anchor:<source>`,
  `dist:<|x - anchor|>`.
- **Evaluation** (first look at N >= 200 legs and >= 30 games; no peeking at ROI before):
  go = ROI game-clustered bootstrap 95% CI lower bound > 0 AND CLV (our-side Kalshi mid at T-5m
  vs decision ask) win-rate CI excluding 50%. Kill = ROI CI upper bound < 0 at N >= 400.
  Also report the gap buckets 5–10 / 10–20 / 20+ points (realized vs our p vs break-even, Wilson CIs).

## 5. Optional historical check (only if §3 leaves credits)
Odds API historical event odds, `alternate_spreads`, region `us`, snapshot = 60 min before kickoff,
2025 regular season weeks 12 then 13 in kickoff order, at most 20 events (cost 10/event + listing).
Test: per game, mean strike log loss of our engine (fit before the game) vs the median-book no-vig
price; plus simulated §4 bet rule at median-book price. Expected underpowered (<= 20 games):
descriptive only; it cannot promote or kill the angle.

## 6. Forecast-wind totals test (registered now, run later)
NWS (api.weather.gov, User-Agent with contact) hourly forecast for outdoor/retractable venues at
T-48h, T-24h, T-6h, kickoff-hour wind speed and gusts saved to `data/raw/nfl_factors/nws/`.
Test (run once N >= 120 outdoor games with a T-24h forecast): residual (total - closing total_line)
on T-24h forecast wind (mph, continuous) and the indicator wind >= 15 mph; one-sided (higher wind
-> lower total residual); game-clustered bootstrap; alpha 0.05; plus the same with the T-6h
forecast as secondary. Also checks whether the closing total already absorbs the forecast:
regress the T-48h->close total move on forecast wind.

## 7. Integration
`game_model.py` NFL spreads use the frozen engine (mean from the Elo-GLM win prob, as now) instead
of Normal 13.5; labelled "empirical spread-conditioned pmf". Exposed as
`nfl_factors.alt_dist.prob(market, selection, line, anchor, asof)` for the architecture v2 worker.

## Amendment A1 — 2026-10-21 ~13:45 PT (after the §2 run and the §3 venue snapshot; before any venue-vs-outcome data exists)
§2 picked R (spread) and N (total). A historical (2015–26, outcomes only, no venue prices) key-number
check shows R and an unsmoothed variant R0 put ~4% mass on margin = line for spread-3 games vs 11.6%
realized (n=250), i.e. R does not represent key numbers, which this angle is explicitly about; K's loss
came from noisy tails at h=1/neff 400. The §3 snapshot also showed the only +4–5 pt "edges" sit next to
3-point anchors, where this bias acts. Added candidates, same §2 metric, seasons, and rule:
- R0: unsmoothed residual ecdf.
- K8: K with neff >= 1500.
- B: 0.5*K8 + 0.5*R (pmf/probability average).
Tie order for "simpler": N < R0 < R < K < K8 < B. 2025–26 is still confirmation only. This is the last
engine change before the forward test; any later change starts a new angle version.
