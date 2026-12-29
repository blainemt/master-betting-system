# Exp 175 PREREG — scout-2026-12-03-172 NBA 3PM floor: shrunk-NB vs naive Poisson on the 2026-27 holdout (Dec 3 2026 ~8:10 PM PT)

Hypothesis (Web Research Scout, commit dae7e70e2): for NBA 3PM floors (1+/2+ threes), naive Poisson on prior-10 3PA x long-run 3P% overrates high-volume starters; shrunk-NB fixes it.

Frozen model (fit by scout on 2023-24, NOT refit here):
- lambda_naive = p_3pa10 * p_3p_long
- lambda_shrunk = (0.594 * p_3pa10 + 0.414 * tpa_expanding_mean) * p_3p_long, NB with var/mean 1.163
- p_3pa10 = mean 3PA of the prior 10 non-DNP games; tpa_expanding_mean = mean 3PA over all prior non-DNP games since 2023-24; p_3p_long = (prior 3PM + 200*0.362)/(prior 3PA + 200) (reproduces the feature file to MAE 0.002); min_ewm10 = EWM(halflife 5) of prior minutes (reproduces the file's first rows exactly). History chains across seasons from data/nba_factors/player_features.pkl (2023-24..2025-26); 2026-27 box scores fetched read-only from the public ESPN summary API.

Holdout: 2026-27 regular season, games final Oct 20 - Dec 2 2026 (Dec 3 not final). Universe as scout: non-DNP, min_ewm10 >= 28, n_prior >= 10. (Filtering on non-DNP is look-ahead, same as the scout's tables; DNP legs settle scalar per H14.)

Kill rules (either kills):
K1: shrunk-NB P(1+) >= 0.80 bin: |mean pred - hit rate| > 1.5 pp.
K2: shrunk-NB log loss (1+ and 2+, each) not lower than naive Poisson.
Also reported (not kill): 2+ P>=0.80 bin, P>=0.90 bins, naive Poisson bin gaps; 95% CIs by bootstrap over game dates (2,000 resamples, seed 175).
Not testable: comparison with our production threes model P (prediction cache ends Oct 2026) and with Kalshi 3PM asks (no 3PM ask history joined here). So a pass is a calibration fix, not a betting edge.
m: +2 non-grid cells (K1, K2).
