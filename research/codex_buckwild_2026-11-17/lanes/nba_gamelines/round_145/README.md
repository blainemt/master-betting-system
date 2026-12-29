# Offline team-score scaffold

`team_score.py` contains an unvalidated recency-weighted ridge fit for two team scores: offense effects, opponent-defense effects, home advantage and a signed rest difference. A shared bivariate normal sample supports strict-binary moneyline (`home_margin` strike 0), alternate margin, full-game total and team-total tails, as well as joint event calculations. Use at least 10,000 draws. YES means strictly greater than the strike and NO is its complement.

The `fit` input is an iterable of dictionaries with `game_id`, `home_team`, `away_team`, timezone-aware `start`, `available_at`, integer `home_score`, integer `away_score` and `home_rest_minus_away`. Provide `asof` no later than 2026-08-01 UTC. Every record must be actually available strictly before `asof` and before the protected cutoff. The module rejects duplicate game IDs, unknown teams at prediction, malformed timestamps, nonfinal ties and invalid inputs. A caller must independently establish that timestamps are authentic publication times and that features were knowable at the forecast time; this library cannot establish those facts.

```python
from team_score import fit, simulate, ladder
model = fit(historical_training_rows, '2026-08-01T00:00:00Z')
scores = simulate(model, 'HOME', 'AWAY', rest_difference=0, seed=145)
result = ladder(scores, 'total', [210.5, 220.5, 230.5])
```

This is a research scaffold: no real input was fit in this round, no input provenance, injuries, pace, travel, sportsbook consensus or changing rosters were integrated, and the covariance is in-sample rather than calibrated. The continuous, unbounded score distribution can produce nonphysical scores and does not model discrete margins, pushes, voids, overtime treatment or exact contract rules. Monte Carlo tails can be zero or one and must not be used directly in log-loss or extreme-probability claims. No native prices, depth, settlements, future game-date checks, forecasts or actual fills are acquired here. Nothing makes this a watch, an eligible preregistered test, or a betting system. It must not be used for decisions until independent prospective testing, timestamp custody, contract matching, calibrated uncertainty and authenticated execution are complete.

Run the synthetic software checks with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_team_score`. These tests use fabricated games only and are not evidence of NBA forecast performance.
