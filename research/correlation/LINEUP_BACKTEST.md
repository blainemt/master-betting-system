# Lineup / minutes-TOI flag backtest (Correlation Analyst, Dec 9 2026 PT)

**Verdict: no usable signal yet. Every flag is tentative; none passes the fit-then-test check, and most cells have fewer than 30 legs.** Do not turn any of this into a Bet Placer rule.

## Data and method
- Legs: graded NBA props (pts, reb, ast, threes) and NHL props (pts, goal) from the Forward Tracker plus real tickets, Dec 3–8 (ticket-date, ET). Only legs with a calibrated p and a player we could map from ticker (team + jersey + last name) to a player id: 3,295 eligible legs: NBA 2,484 (874 YES, 1,610 NO) in 20 games (7 in the fit window, 13 in the test window), NHL 811 (796 NO, only 15 YES, so only NO is tested) in 48 games (28 fit, 20 test); 319 further legs were unmapped or had fewer than 10 prior games.
- Pre-game minutes/TOI: NBA from ESPN game logs (`site.web.api.espn.com .../athletes/<id>/gamelog`, 202 players); NHL from local `data/raw/nhl_box` TOI (whole season). Only games dated before the leg's game count. recent-5 mean vs the baseline of all earlier games (excluding those 5), "drop" = (baseline - recent5) / baseline; baseline >= 15 min (NBA) / 10 min (NHL); needs >= 10 prior games.
- Teammate flags: `teammate_newly_out` = a rotation teammate (prior average >= 24 NBA minutes / 17:00 NHL TOI, >= 8 games) who played >= 3 of the team's last 5 games but did not play in this game; `teammate_returning` = rotation teammate who missed >= 4 of the last 5 and played. These come from the played/absent record in the box logs, i.e. they are an after-the-fact stand-in for what the official injury report would have shown (archived pre-game ESPN injury snapshots exist only for Dec 3, 4, 7, 8, and official PDF editions were archived mainly for Dec 8), so they are an upper bound on what a live feed would know and still show nothing.
- Metric: excess = actual hit rate - mean calibrated p of the flagged legs; 95% CI from a game-clustered bootstrap (400 draws). Fit = Dec 3–5, test = Dec 6–8. Flag would be "overrating" if YES legs show negative excess (or NO legs positive) when the minutes drop.
- Script: `lineup_backtest.py` (phases map / fetch / test); full table: `lineup_signal_tests.csv` (also thresholds 25% and complements).

## Results (excess = hit - calibrated p)
### NBA YES legs
| Flag | Fit Dec 3–5: n / games / excess (95% CI) | Test Dec 6–8: n / games / excess (95% CI) |
|---|---|---|
| all_legs | 329 / 7 / +0.004 (-0.031 to +0.047) | 545 / 13 / +0.002 (-0.030 to +0.040) |
| drop>=10% | 9 / 5 / +0.225 (+0.190 to +0.268) | 17 / 8 / -0.018 (-0.340 to +0.166) |
| drop>=15% | 2 / 2 / +0.277 (+0.269 to +0.286) | 8 / 5 / -0.145 (-0.606 to +0.204) |
| drop>=20% | 1 / 1 / +0.269 (+0.269 to +0.269) | 4 / 2 / -0.258 (-0.721 to +0.206) |
| teammate_newly_out | 25 / 1 / -0.101 (-0.101 to -0.101) | 108 / 6 / -0.044 (-0.188 to +0.096) |
| no_teammate_newly_out | 304 / 7 / +0.013 (-0.032 to +0.054) | 437 / 13 / +0.013 (-0.020 to +0.050) |
| teammate_returning | 0 | 19 / 1 / +0.091 (+0.091 to +0.091) |

### NBA NO legs
| Flag | Fit Dec 3–5: n / games / excess (95% CI) | Test Dec 6–8: n / games / excess (95% CI) |
|---|---|---|
| all_legs | 594 / 7 / -0.015 (-0.067 to +0.026) | 1016 / 13 / -0.005 (-0.036 to +0.021) |
| drop>=10% | 26 / 5 / -0.140 (-0.354 to +0.153) | 45 / 8 / +0.060 (-0.017 to +0.121) |
| drop>=15% | 13 / 3 / -0.146 (-0.800 to +0.149) | 21 / 5 / +0.056 (-0.147 to +0.166) |
| drop>=20% | 9 / 2 / -0.269 (-0.800 to +0.156) | 9 / 2 / +0.026 (-0.084 to +0.164) |
| teammate_newly_out | 47 / 1 / -0.010 (-0.010 to -0.010) | 193 / 6 / +0.024 (-0.035 to +0.093) |
| no_teammate_newly_out | 547 / 7 / -0.016 (-0.063 to +0.027) | 823 / 13 / -0.012 (-0.048 to +0.019) |
| teammate_returning | 0 | 38 / 1 / -0.025 (-0.025 to -0.025) |

### NHL NO legs
| Flag | Fit Dec 3–5: n / games / excess (95% CI) | Test Dec 6–8: n / games / excess (95% CI) |
|---|---|---|
| all_legs | 476 / 28 / -0.032 (-0.088 to +0.019) | 320 / 20 / -0.023 (-0.067 to +0.022) |
| drop>=10% | 46 / 21 / +0.027 (-0.079 to +0.129) | 20 / 11 / +0.142 (+0.025 to +0.222) |
| drop>=15% | 14 / 9 / -0.051 (-0.289 to +0.156) | 5 / 4 / +0.169 (+0.123 to +0.249) |
| drop>=20% | 3 / 3 / -0.225 (-0.864 to +0.123) | 1 / 1 / +0.261 (+0.261 to +0.261) |
| teammate_newly_out | 164 / 14 / -0.059 (-0.161 to +0.007) | 37 / 4 / +0.029 (-0.014 to +0.066) |
| no_teammate_newly_out | 312 / 24 / -0.018 (-0.087 to +0.048) | 283 / 20 / -0.029 (-0.078 to +0.021) |
| teammate_returning | 41 / 4 / -0.015 (-0.152 to +0.122) | 18 / 2 / +0.089 (+0.042 to +0.147) |

## Reading
- Minutes/TOI-drop flags are rare (NBA >= 15% drop: 2 fit + 8 test YES legs, 13 + 21 NO legs). Fit and test point in opposite directions in the NBA (YES: +0.28 fit, -0.15 test; NO: -0.15 fit, +0.06 test) with CIs spanning zero. NHL points NO with >= 10% TOI drop: +0.03 (46 legs) fit, +0.14 (20 legs, CI +0.02 to +0.21) test: the direction the idea predicts (NO hits more when TOI falls) but 20 legs in 11 games is not evidence. Call it tentative, unproven.
- Teammate newly out: NBA YES legs run below calibrated p in both halves (-0.10 on 25 legs in 1 game; -0.04 on 108 legs in 6 games, CI -0.19 to +0.10), the direction the idea predicts, but the CIs include 0 and the fit sample is one game. NHL points NO flips sign (-0.06 fit, +0.03 test). Not a rule.
- Calibration side note (not a flag): NHL points NO legs hit 0.81 vs calibrated 0.84 in both halves (excess -0.03 and -0.02, CIs include 0); NBA legs are within +/-0.02 of calibrated p.
- What would settle it: live snapshots from `lineup_toi_logger.py` before every slate for ~4 weeks (target >= 100 flagged legs per side across >= 30 games), joined to Forward Tracker legs by `date|game|team|player`.
