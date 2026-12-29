# Tail-strike calibration results (PREREG_TAIL_CAL.md)

Holdout 2025-07-01..2026-06-30; contracts {'nba|player_assists': 5913, 'nba|player_points': 6591, 'nba|player_rebounds': 6440, 'nba|player_threes': 5736, 'nhl|player_points': 1537, 'nhl|player_shots_on_goal': 1387}.

| League | Market | Distance (sd, signed; + = above main) | Strike-obs | Games | Mean predicted P(over) | Realized | Realized − predicted | 95% CI | Unreliable |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| nba | player_assists | [-2.5,-1.5) | 788 | 377 | 0.962 | 0.948 | -1.4pp | [-2.9, -0.0] |  |
| nba | player_assists | [-1.5,-1) | 4445 | 432 | 0.921 | 0.919 | -0.2pp | [-1.0, +0.7] |  |
| nba | player_assists | [-1,-0.5) | 5799 | 432 | 0.779 | 0.768 | -1.1pp | [-2.2, +0.0] |  |
| nba | player_assists | [-0.5,0) | 2313 | 431 | 0.662 | 0.668 | +0.6pp | [-1.4, +2.6] |  |
| nba | player_assists | [0,0.5) | 2313 | 431 | 0.345 | 0.335 | -1.1pp | [-2.8, +0.8] |  |
| nba | player_assists | [0.5,1) | 5987 | 432 | 0.243 | 0.227 | -1.6pp | [-2.6, -0.5] |  |
| nba | player_assists | [1,1.5) | 5553 | 432 | 0.133 | 0.120 | -1.3pp | [-2.2, -0.4] |  |
| nba | player_assists | [1.5,2.5) | 10237 | 432 | 0.051 | 0.051 | +0.1pp | [-0.4, +0.6] |  |
| nba | player_assists | [2.5,inf) | 659 | 337 | 0.024 | 0.036 | +1.3pp | [-0.1, +2.9] |  |
| nba | player_points | [-2.5,-1.5) | 1424 | 425 | 0.973 | 0.949 | -2.5pp | [-3.8, -1.2] | YES |
| nba | player_points | [-1.5,-1) | 17154 | 432 | 0.939 | 0.917 | -2.2pp | [-2.9, -1.5] | YES |
| nba | player_points | [-1,-0.5) | 21946 | 432 | 0.812 | 0.801 | -1.0pp | [-2.0, -0.1] |  |
| nba | player_points | [-0.5,0) | 18595 | 432 | 0.623 | 0.618 | -0.5pp | [-1.5, +0.6] |  |
| nba | player_points | [0,0.5) | 18595 | 432 | 0.387 | 0.360 | -2.7pp | [-3.6, -1.7] | YES |
| nba | player_points | [0.5,1) | 21946 | 432 | 0.243 | 0.202 | -4.0pp | [-4.9, -3.2] | YES |
| nba | player_points | [1,1.5) | 21901 | 432 | 0.135 | 0.100 | -3.5pp | [-4.2, -2.9] | YES |
| nba | player_points | [1.5,2.5) | 43194 | 432 | 0.053 | 0.029 | -2.5pp | [-2.8, -2.2] | YES |
| nba | player_points | [2.5,inf) | 5853 | 432 | 0.024 | 0.009 | -1.4pp | [-1.7, -1.1] |  |
| nba | player_rebounds | [-2.5,-1.5) | 1636 | 428 | 0.965 | 0.958 | -0.7pp | [-1.8, +0.2] |  |
| nba | player_rebounds | [-1.5,-1) | 7771 | 432 | 0.923 | 0.910 | -1.3pp | [-2.0, -0.6] |  |
| nba | player_rebounds | [-1,-0.5) | 7767 | 432 | 0.785 | 0.765 | -2.0pp | [-3.1, -1.0] | YES |
| nba | player_rebounds | [-0.5,0) | 4864 | 432 | 0.648 | 0.627 | -2.1pp | [-3.5, -0.6] | YES |
| nba | player_rebounds | [0,0.5) | 4864 | 432 | 0.349 | 0.336 | -1.3pp | [-2.6, -0.0] |  |
| nba | player_rebounds | [0.5,1) | 7770 | 432 | 0.239 | 0.227 | -1.2pp | [-2.2, -0.1] |  |
| nba | player_rebounds | [1,1.5) | 8024 | 432 | 0.129 | 0.120 | -0.9pp | [-1.6, -0.1] |  |
| nba | player_rebounds | [1.5,2.5) | 14602 | 432 | 0.049 | 0.043 | -0.6pp | [-1.0, -0.1] |  |
| nba | player_rebounds | [2.5,inf) | 468 | 284 | 0.023 | 0.036 | +1.3pp | [-0.1, +3.1] |  |
| nba | player_threes | [-2.5,-1.5) | 49 | 44 | 0.950 | 0.980 | +2.9pp | [-1.5, +5.2] |  |
| nba | player_threes | [-1.5,-1) | 1559 | 426 | 0.912 | 0.903 | -0.9pp | [-2.4, +0.5] |  |
| nba | player_threes | [-1,-0.5) | 4316 | 432 | 0.761 | 0.733 | -2.8pp | [-4.1, -1.5] | YES |
| nba | player_threes | [-0.5,0) | 256 | 190 | 0.657 | 0.645 | -1.3pp | [-7.0, +4.3] |  |
| nba | player_threes | [0,0.5) | 256 | 190 | 0.294 | 0.242 | -5.2pp | [-10.2, -0.1] | YES |
| nba | player_threes | [0.5,1) | 4807 | 432 | 0.244 | 0.233 | -1.0pp | [-2.1, +0.2] |  |
| nba | player_threes | [1,1.5) | 3752 | 432 | 0.140 | 0.130 | -1.0pp | [-2.0, -0.0] |  |
| nba | player_threes | [1.5,2.5) | 7023 | 432 | 0.055 | 0.052 | -0.2pp | [-0.8, +0.3] |  |
| nba | player_threes | [2.5,inf) | 1324 | 413 | 0.025 | 0.027 | +0.2pp | [-0.6, +1.1] |  |
| nhl | player_points | [-1,-0.5) | 68 | 49 | 0.732 | 0.618 | -11.4pp | [-22.8, +0.3] |  |
| nhl | player_points | [0.5,1) | 163 | 81 | 0.228 | 0.141 | -8.6pp | [-13.7, -3.1] | YES |
| nhl | player_points | [1,1.5) | 1216 | 92 | 0.149 | 0.145 | -0.4pp | [-2.8, +2.2] |  |
| nhl | player_points | [1.5,2.5) | 927 | 92 | 0.056 | 0.042 | -1.4pp | [-2.7, +0.1] |  |
| nhl | player_points | [2.5,inf) | 300 | 91 | 0.023 | 0.030 | +0.7pp | [-1.0, +2.7] |  |
| nhl | player_shots_on_goal | [-2.5,-1.5) | 54 | 42 | 0.955 | 0.963 | +0.8pp | [-5.0, +4.5] |  |
| nhl | player_shots_on_goal | [-1.5,-1) | 595 | 92 | 0.908 | 0.903 | -0.6pp | [-3.0, +1.8] |  |
| nhl | player_shots_on_goal | [-1,-0.5) | 1386 | 92 | 0.778 | 0.757 | -2.1pp | [-4.3, +0.0] |  |
| nhl | player_shots_on_goal | [-0.5,0) | 42 | 37 | 0.700 | 0.571 | -12.8pp | [-28.7, +3.0] |  |
| nhl | player_shots_on_goal | [0,0.5) | 42 | 37 | 0.329 | 0.238 | -9.1pp | [-21.1, +5.4] |  |
| nhl | player_shots_on_goal | [0.5,1) | 1386 | 92 | 0.272 | 0.263 | -0.9pp | [-2.9, +1.1] |  |
| nhl | player_shots_on_goal | [1,1.5) | 1199 | 92 | 0.135 | 0.106 | -2.9pp | [-4.6, -1.2] | YES |
| nhl | player_shots_on_goal | [1.5,2.5) | 1904 | 92 | 0.052 | 0.038 | -1.4pp | [-2.3, -0.5] |  |
| nhl | player_shots_on_goal | [2.5,inf) | 274 | 88 | 0.025 | 0.015 | -1.0pp | [-2.1, +0.4] |  |

## Reading (2026-10-21, ~13:05 PT)
- **NBA points:** the frozen NB, anchored to the main-line no-vig, **overstates P(over) on both sides of the main line**, out of sample.
  - Far over strikes, 0.5–1.5 sd above main (Kalshi "25+/30+" style YES): −3.5 to −4.0pp. For example, a predicted 24.3% hit 20.2% and a predicted 13.5% hit 10.0%.
  - Low thresholds, 1–2.5 sd below main (the "10+ points" style parlay legs): −2.2 to −2.5pp. A predicted 93.9% hit 91.7%.
- **Rebounds, threes, NHL SOG and NHL points** have smaller biases, mostly −1 to −3pp, and the same sign.
- **Consequence for the gap scanner and paper:kalshi_alt:** the ≥3–6pp YES gaps on longshot point overs seen in today's ladders (e.g. Gafford 15+, Thompson 25+) are about the size of this measured bias. Treat them as model artifacts until forward grading says otherwise. The frozen paper angle is unchanged, so it will show this.
- **Consequence for alt-line parlays:** a "95%" low-threshold leg is closer to 92–93%. On 12 legs that is 0.95^12 = 54% vs 0.925^12 = 39%. Leg probabilities for tickets should use the bias-corrected values in `models/lab/artifacts/kalshi_alt_tailcal.json`, applied to new registrations only.
