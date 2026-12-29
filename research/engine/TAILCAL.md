# TAILCAL — are the served model's 80/90/95% legs real?

Prereg: research/engine/PREREG_TAILCAL.md. Season A = 2024-25 (calibrator fit), season B = 2025-26 (out of sample). Served production distribution applied to out-of-fold means. Ladder = every half-point strike (alt/Kalshi/Dabble tails); actual = strikes books really hung (data/odds_hist.db). Hit = how often the more-likely side won. Rows within one player-game are dependent (ladder rows especially); N is not independent bets.

## Summary — before vs after calibration, season B (2025-26, out of sample; fit on 2024-25)

Cells are claimed probability → observed hit rate (N rows) for the more-likely side. "Ladder" = every half-point strike
(alt-style tails; strikes not chosen by a book). "Actual" = strikes books really hung. "After" = the calibrator exposed
to top_lists (market_blend when a no-vig fair exists at the strike, else book_strike); at actual strikes the honest
calibrators almost never claim 80%+, which is the finding.

| Market | Set | 80–90 raw claim→hit (N) | 90–95 raw | 95+ raw | 80–90 after | 90–95 after | 95+ after | After method |
|---|---|---|---|---|---|---|---|---|
| nba|player_points | ladder | 85.4%→86.2% (138909) | 92.7%→93.7% (119025) | 99.1%→99.3% (795935) | 85.4%→85.9% (131296) | 92.7%→93.0% (105678) | 99.3%→99.3% (815688) | beta |
| nba|player_points | actual | 83.5%→67.9% (667) | 91.5%→69.0% (29) | 95.4%→25.0% (4) | — (0) | — (0) | — (0) | market_blend |
| nba|player_rebounds | ladder | 85.4%→85.9% (54106) | 92.7%→93.1% (44464) | 99.2%→99.2% (326250) | 85.4%→86.1% (54198) | 92.7%→93.2% (44003) | 99.2%→99.2% (325253) | beta |
| nba|player_rebounds | actual | 83.7%→64.5% (361) | 92.0%→80.0% (35) | 96.4%→58.8% (17) | 80.6%→100.0% (1) | — (0) | — (0) | market_blend |
| nba|player_assists | ladder | 85.4%→85.6% (36705) | 92.7%→93.0% (29663) | 99.3%→99.2% (236137) | 85.4%→85.6% (36139) | 92.7%→93.0% (29084) | 99.3%→99.2% (236962) | beta |
| nba|player_assists | actual | 83.4%→70.5% (264) | 92.4%→56.5% (23) | 97.0%→60.0% (5) | 80.4%→0.0% (1) | — (0) | — (0) | market_blend |
| nba|player_threes | ladder | 85.3%→85.5% (23191) | 92.7%→93.0% (19170) | 99.3%→99.3% (165637) | 85.3%→85.6% (23015) | 92.7%→93.0% (18848) | 99.3%→99.3% (165637) | beta |
| nba|player_threes | actual | 83.1%→67.0% (179) | 92.0%→50.0% (18) | 96.7%→100.0% (2) | 81.2%→82.6% (23) | — (0) | — (0) | market_blend |
| nhl|player_shots_on_goal | ladder | 85.3%→85.0% (46209) | 92.7%→92.5% (35444) | 99.4%→99.3% (321771) | 85.3%→85.0% (46503) | 92.7%→92.5% (35995) | 99.4%→99.3% (321349) | beta |
| nhl|player_shots_on_goal | actual | — (0) | — (0) | — (0) | — (0) | — (0) | — (0) | market_blend |
| nhl|player_points | ladder | 84.9%→84.5% (20064) | 92.9%→93.0% (15448) | 99.4%→99.4% (198449) | 84.9%→84.4% (19885) | 92.9%→92.9% (15206) | 99.4%→99.4% (198834) | beta |
| nhl|player_points | actual | — (0) | — (0) | — (0) | — (0) | — (0) | — (0) | beta |

**Reading.** The served distributions are calibrated across the full ladder (tail error < 1 pt even at 95%+), so the
distribution shape is fine. At strikes books actually hang, the same model claiming 80–95% wins ~50–70%: line
placement carries information the model lacks (selection effect). Model weight once the market is known (a in
y ~ a·logit(p_model) + b·logit(p_market) + c): NBA points .04, rebounds .13, assists .22, threes −.04; NHL SOG .23.
The model adds a little beyond the market only for NBA assists/rebounds and NHL SOG. Rows within a player-game are
dependent; N is not independent bets.

## nba|player_points (v3_glm_availability) — ladder calibrator accepted; exposed at book strikes: book_strike, market_blend

**ladder strikes, season B (N=1309734)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 76286 | 55.0% | 55.1% | 55.0% | 55.2% | 55.6% | 55.5% |
| 0.60-0.70 | 82150 | 65.1% | 65.2% | 65.1% | 65.5% | 65.8% | 66.1% |
| 0.70-0.80 | 97429 | 75.2% | 75.7% | 75.2% | 75.9% | 75.5% | 76.1% |
| 0.80-0.90 | 138909 | 85.4% | 86.2% | 85.4% | 85.9% | 85.6% | 86.0% |
| 0.90-0.95 | 119025 | 92.7% | 93.7% | 92.7% | 93.0% | 92.7% | 92.8% |
| 0.95-1.00 | 795935 | 99.1% | 99.3% | 99.3% | 99.3% | 99.2% | 99.2% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 163635 | 61.4% | 61.1% | 60.9% | 61.2% |
| 0.5-1 | 160123 | 77.8% | 78.6% | 78.1% | 78.6% |
| 1-2 | 265361 | 92.7% | 93.2% | 92.9% | 93.2% |
| 2-inf | 720615 | 99.3% | 99.6% | 99.6% | 99.6% |

**actual strikes, season B (N=16749)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 7759 | 54.8% | 52.2% | 54.7% | 51.8% | 55.2% | 52.1% |
| 0.60-0.70 | 5280 | 64.6% | 57.6% | 64.5% | 59.0% | 65.2% | 58.9% |
| 0.70-0.80 | 3010 | 74.1% | 67.4% | 74.1% | 66.5% | 74.3% | 66.5% |
| 0.80-0.90 | 667 | 83.5% | 67.9% | 83.7% | 67.5% | 83.9% | 68.3% |
| 0.90-0.95 | 29 | 91.5% | 69.0% | 91.9% | 74.1% | 92.0% | 72.9% |
| 0.95-1.00 | 4 | 95.4% | 25.0% | 96.9% | 25.0% | 96.2% | 28.6% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 14065 | 59.8% | 55.7% | 58.9% | 55.1% |
| 0.5-1 | 2472 | 76.2% | 65.7% | 76.0% | 65.7% |
| 1-2 | 209 | 87.7% | 67.5% | 88.8% | 67.5% |
| 2-inf | 3 | 95.5% | 33.3% | 97.0% | 33.3% |

| Side bucket | Book-strike cal p | hit | Market-blend p | hit | Market no-vig p | hit |
|---|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 53.1% (16080) | 56.7% | 53.0% (11636) | 53.3% | 52.6% (11719) | 53.3% |
| 0.60-0.70 | 62.3% (660) | 69.5% | 68.0% (2470) | 68.5% | 67.4% (4877) | 70.5% |
| 0.70-0.80 | 72.2% (9) | 33.3% | 71.5% (2643) | 72.0% | 70.3% (153) | 68.0% |
| 0.80-0.90 | — (0) | — | — (0) | — | — (0) | — |
| 0.90-0.95 | — (0) | — | — (0) | — | — (0) | — |
| 0.95-1.00 | — (0) | — | — (0) | — | — (0) | — |

Log loss (season B actual strikes): raw 0.6853, market 0.6657, book_strike 0.6800, market_blend 0.6649

Accepted: ladder=True, book_strike=True, market_blend=True; market_blend coef (logit model, logit market, const) = [0.03883402321841423, 1.0410224715207643, -0.05247966180930352]

## nba|player_rebounds (v3_lightgbm_availability) — ladder calibrator not needed (ladder already calibrated); exposed at book strikes: book_strike, market_blend

**ladder strikes, season B (N=528122)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 31081 | 55.0% | 55.1% | 55.0% | 55.1% | 55.3% | 55.2% |
| 0.60-0.70 | 33274 | 65.1% | 65.2% | 65.1% | 65.5% | 65.0% | 65.2% |
| 0.70-0.80 | 38947 | 75.2% | 75.3% | 75.2% | 75.6% | 75.1% | 75.2% |
| 0.80-0.90 | 54106 | 85.4% | 85.9% | 85.4% | 86.1% | 85.5% | 86.1% |
| 0.90-0.95 | 44464 | 92.7% | 93.1% | 92.7% | 93.2% | 92.7% | 93.1% |
| 0.95-1.00 | 326250 | 99.2% | 99.2% | 99.2% | 99.2% | 99.2% | 99.2% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 63359 | 60.6% | 60.9% | 60.4% | 60.9% |
| 0.5-1 | 63202 | 77.3% | 77.4% | 77.0% | 77.4% |
| 1-2 | 103309 | 92.3% | 92.5% | 92.1% | 92.5% |
| 2-inf | 298252 | 99.4% | 99.5% | 99.5% | 99.5% |

**actual strikes, season B (N=10888)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 5386 | 54.9% | 53.2% | 54.9% | 53.2% | 55.1% | 53.4% |
| 0.60-0.70 | 3559 | 64.5% | 60.0% | 64.5% | 60.2% | 64.4% | 59.6% |
| 0.70-0.80 | 1530 | 74.0% | 64.1% | 74.0% | 64.0% | 74.1% | 64.4% |
| 0.80-0.90 | 361 | 83.7% | 64.5% | 83.7% | 64.3% | 83.8% | 64.2% |
| 0.90-0.95 | 35 | 92.0% | 80.0% | 92.0% | 80.6% | 92.2% | 78.4% |
| 0.95-1.00 | 17 | 96.4% | 58.8% | 96.5% | 58.8% | 96.5% | 58.8% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 9242 | 59.2% | 56.4% | 59.1% | 56.4% |
| 0.5-1 | 1468 | 75.2% | 62.3% | 75.0% | 62.3% |
| 1-2 | 168 | 88.4% | 69.0% | 88.4% | 69.0% |
| 2-inf | 10 | 97.1% | 60.0% | 97.1% | 60.0% |

| Side bucket | Book-strike cal p | hit | Market-blend p | hit | Market no-vig p | hit |
|---|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 54.4% (10006) | 57.0% | 55.0% (6688) | 53.6% | 54.7% (7869) | 55.5% |
| 0.60-0.70 | 61.8% (869) | 64.4% | 64.4% (2812) | 63.5% | 65.0% (2951) | 66.3% |
| 0.70-0.80 | 72.6% (12) | 66.7% | 72.9% (1387) | 69.6% | 70.4% (68) | 70.6% |
| 0.80-0.90 | 82.4% (1) | 100.0% | 80.6% (1) | 100.0% | — (0) | — |
| 0.90-0.95 | — (0) | — | — (0) | — | — (0) | — |
| 0.95-1.00 | — (0) | — | — (0) | — | — (0) | — |

Log loss (season B actual strikes): raw 0.6882, market 0.6711, book_strike 0.6794, market_blend 0.6705

Accepted: ladder=False, book_strike=True, market_blend=True; market_blend coef (logit model, logit market, const) = [0.13071548488294948, 1.1050484246799415, -0.03167396496496575]

## nba|player_assists (v3_glm_availability) — ladder calibrator not needed (ladder already calibrated); exposed at book strikes: book_strike, market_blend

**ladder strikes, season B (N=375259)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 22031 | 55.0% | 55.1% | 55.0% | 55.1% | 54.5% | 54.9% |
| 0.60-0.70 | 23529 | 65.1% | 64.7% | 65.1% | 64.9% | 65.2% | 64.8% |
| 0.70-0.80 | 27194 | 75.1% | 75.1% | 75.1% | 75.1% | 76.0% | 75.7% |
| 0.80-0.90 | 36705 | 85.4% | 85.6% | 85.4% | 85.6% | 85.7% | 85.6% |
| 0.90-0.95 | 29663 | 92.7% | 93.0% | 92.7% | 93.0% | 92.6% | 92.7% |
| 0.95-1.00 | 236137 | 99.3% | 99.2% | 99.3% | 99.2% | 99.2% | 99.2% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 45477 | 60.9% | 60.8% | 60.9% | 60.8% |
| 0.5-1 | 43438 | 77.2% | 77.1% | 77.0% | 77.1% |
| 1-2 | 65038 | 92.0% | 92.2% | 92.0% | 92.2% |
| 2-inf | 221306 | 99.4% | 99.4% | 99.5% | 99.4% |

**actual strikes, season B (N=8684)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 4192 | 54.8% | 53.7% | 54.9% | 54.0% | 54.5% | 53.8% |
| 0.60-0.70 | 3021 | 64.5% | 58.9% | 64.5% | 58.6% | 64.7% | 58.7% |
| 0.70-0.80 | 1179 | 74.0% | 64.1% | 74.0% | 64.3% | 75.3% | 64.5% |
| 0.80-0.90 | 264 | 83.4% | 70.5% | 83.5% | 70.0% | 84.5% | 70.9% |
| 0.90-0.95 | 23 | 92.4% | 56.5% | 92.3% | 56.0% | 92.4% | 56.0% |
| 0.95-1.00 | 5 | 97.0% | 60.0% | 96.8% | 66.7% | 97.0% | 66.7% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 7297 | 59.3% | 56.4% | 59.3% | 56.4% |
| 0.5-1 | 1284 | 74.1% | 63.0% | 74.0% | 63.0% |
| 1-2 | 99 | 88.3% | 66.7% | 88.5% | 66.7% |
| 2-inf | 4 | 97.5% | 50.0% | 97.6% | 50.0% |

| Side bucket | Book-strike cal p | hit | Market-blend p | hit | Market no-vig p | hit |
|---|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 54.4% (6974) | 55.7% | 55.0% (5289) | 55.4% | 55.1% (6031) | 56.2% |
| 0.60-0.70 | 63.2% (1588) | 63.6% | 64.3% (2882) | 63.3% | 64.1% (2625) | 64.9% |
| 0.70-0.80 | 73.0% (114) | 68.4% | 72.1% (512) | 70.3% | 70.3% (28) | 75.0% |
| 0.80-0.90 | 83.0% (7) | 85.7% | 80.4% (1) | 0.0% | — (0) | — |
| 0.90-0.95 | 90.5% (1) | 0.0% | — (0) | — | — (0) | — |
| 0.95-1.00 | — (0) | — | — (0) | — | — (0) | — |

Log loss (season B actual strikes): raw 0.6876, market 0.6716, book_strike 0.6784, market_blend 0.6708

Accepted: ladder=False, book_strike=True, market_blend=True; market_blend coef (logit model, logit market, const) = [0.21510028251631697, 0.8419315341007355, -0.050242940232286204]

## nba|player_threes (v3_lightgbm_availability) — ladder calibrator not needed (ladder already calibrated); exposed at book strikes: book_strike, market_blend

**ladder strikes, season B (N=255107)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 14073 | 55.1% | 55.3% | 55.1% | 55.4% | 54.9% | 54.7% |
| 0.60-0.70 | 15622 | 65.1% | 64.6% | 65.1% | 64.8% | 64.7% | 64.2% |
| 0.70-0.80 | 17414 | 75.2% | 75.1% | 75.2% | 75.4% | 74.1% | 75.0% |
| 0.80-0.90 | 23191 | 85.3% | 85.5% | 85.3% | 85.6% | 85.1% | 85.1% |
| 0.90-0.95 | 19170 | 92.7% | 93.0% | 92.7% | 93.0% | 92.3% | 92.7% |
| 0.95-1.00 | 165637 | 99.3% | 99.3% | 99.3% | 99.3% | 99.2% | 99.3% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 30792 | 61.7% | 61.9% | 61.6% | 61.9% |
| 0.5-1 | 27736 | 77.4% | 77.0% | 77.2% | 77.0% |
| 1-2 | 35407 | 91.4% | 91.7% | 91.3% | 91.7% |
| 2-inf | 161172 | 99.4% | 99.4% | 99.4% | 99.4% |

**actual strikes, season B (N=7358)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 3272 | 54.9% | 54.2% | 54.9% | 54.3% | 54.8% | 53.8% |
| 0.60-0.70 | 2687 | 64.5% | 60.9% | 64.5% | 60.9% | 64.2% | 60.8% |
| 0.70-0.80 | 1200 | 74.0% | 69.3% | 74.0% | 69.7% | 73.5% | 69.2% |
| 0.80-0.90 | 179 | 83.1% | 67.0% | 83.1% | 66.5% | 83.1% | 67.2% |
| 0.90-0.95 | 18 | 92.0% | 50.0% | 92.0% | 50.0% | 91.9% | 50.0% |
| 0.95-1.00 | 2 | 96.7% | 100.0% | 96.8% | 100.0% | 96.7% | 100.0% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 6173 | 60.2% | 58.5% | 60.1% | 58.5% |
| 0.5-1 | 1155 | 73.0% | 64.6% | 72.8% | 64.6% |
| 1-2 | 29 | 89.2% | 55.2% | 89.1% | 55.2% |
| 2-inf | 1 | 97.1% | 100.0% | 97.1% | 100.0% |

| Side bucket | Book-strike cal p | hit | Market-blend p | hit | Market no-vig p | hit |
|---|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 54.8% (5003) | 55.5% | 55.2% (3591) | 53.5% | 55.3% (4016) | 54.4% |
| 0.60-0.70 | 63.7% (2219) | 66.6% | 64.5% (3033) | 63.9% | 64.1% (3245) | 66.3% |
| 0.70-0.80 | 72.9% (131) | 64.9% | 72.0% (711) | 73.0% | 74.4% (97) | 77.3% |
| 0.80-0.90 | 82.5% (5) | 40.0% | 81.2% (23) | 82.6% | — (0) | — |
| 0.90-0.95 | — (0) | — | — (0) | — | — (0) | — |
| 0.95-1.00 | — (0) | — | — (0) | — | — (0) | — |

Log loss (season B actual strikes): raw 0.6738, market 0.6634, book_strike 0.6697, market_blend 0.6625

Accepted: ladder=False, book_strike=True, market_blend=True; market_blend coef (logit model, logit market, const) = [-0.03945098767759556, 1.1236733917555926, -0.09996686915149375]

## nhl|player_shots_on_goal (v3_glm) — ladder calibrator not needed (ladder already calibrated); exposed at book strikes: market_blend

**ladder strikes, season B (N=504433)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 29491 | 55.1% | 55.7% | 55.1% | 55.6% | 55.4% | 55.7% |
| 0.60-0.70 | 34026 | 65.1% | 64.5% | 65.1% | 64.4% | 65.3% | 64.5% |
| 0.70-0.80 | 37492 | 75.1% | 75.2% | 75.1% | 75.1% | 74.5% | 74.8% |
| 0.80-0.90 | 46209 | 85.3% | 85.0% | 85.3% | 85.0% | 85.1% | 84.8% |
| 0.90-0.95 | 35444 | 92.7% | 92.5% | 92.7% | 92.5% | 92.5% | 92.1% |
| 0.95-1.00 | 321771 | 99.4% | 99.3% | 99.4% | 99.3% | 99.3% | 99.3% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 60368 | 60.8% | 60.8% | 60.9% | 60.8% |
| 0.5-1 | 61199 | 76.5% | 76.4% | 76.6% | 76.4% |
| 1-2 | 71068 | 91.2% | 91.0% | 91.2% | 91.0% |
| 2-inf | 311798 | 99.5% | 99.5% | 99.5% | 99.5% |

**actual strikes, season B (N=1527)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 1064 | 54.7% | 54.3% | 54.7% | 54.2% | 55.0% | 55.0% |
| 0.60-0.70 | 434 | 63.6% | 62.0% | 63.6% | 62.1% | 63.9% | 59.9% |
| 0.70-0.80 | 29 | 72.7% | 62.1% | 72.6% | 62.5% | 71.8% | 68.9% |
| 0.80-0.90 | 0 | — | — | — | — | — | — |
| 0.90-0.95 | 0 | — | — | — | — | — | — |
| 0.95-1.00 | 0 | — | — | — | — | — | — |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 1486 | 57.3% | 56.7% | 57.4% | 56.7% |
| 0.5-1 | 41 | 69.2% | 56.1% | 69.2% | 56.1% |
| 1-2 | 0 | — | — | — | — |
| 2-inf | 0 | — | — | — | — |

| Side bucket | Book-strike cal p | hit | Market-blend p | hit | Market no-vig p | hit |
|---|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 54.0% (1406) | 55.7% | 54.6% (1296) | 54.6% | 54.8% (1173) | 53.3% |
| 0.60-0.70 | 62.3% (120) | 68.3% | 61.8% (230) | 66.5% | 61.5% (353) | 67.7% |
| 0.70-0.80 | 71.0% (1) | 100.0% | 73.1% (1) | 100.0% | 79.6% (1) | 100.0% |
| 0.80-0.90 | — (0) | — | — (0) | — | — (0) | — |
| 0.90-0.95 | — (0) | — | — (0) | — | — (0) | — |
| 0.95-1.00 | — (0) | — | — (0) | — | — (0) | — |

Log loss (season B actual strikes): raw 0.6794, market 0.6781, book_strike 0.6806, market_blend 0.6780

Accepted: ladder=False, book_strike=False, market_blend=True; market_blend coef (logit model, logit market, const) = [0.23288330868992727, 0.600457042583253, -0.08037528807494392]

## nhl|player_points (v3_glm) — ladder calibrator not needed (ladder already calibrated); exposed at book strikes: none

**ladder strikes, season B (N=277422)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 12870 | 55.0% | 56.1% | 55.1% | 56.2% | 54.8% | 55.2% |
| 0.60-0.70 | 12816 | 65.1% | 65.8% | 65.1% | 65.8% | 64.8% | 65.1% |
| 0.70-0.80 | 17775 | 75.3% | 75.4% | 75.3% | 75.5% | 74.3% | 74.7% |
| 0.80-0.90 | 20064 | 84.9% | 84.5% | 84.9% | 84.4% | 84.5% | 83.8% |
| 0.90-0.95 | 15448 | 92.9% | 93.0% | 92.9% | 92.9% | 93.2% | 93.4% |
| 0.95-1.00 | 198449 | 99.4% | 99.4% | 99.4% | 99.4% | 99.4% | 99.4% |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 35244 | 64.2% | 64.7% | 64.1% | 64.8% |
| 0.5-1 | 20997 | 80.1% | 79.9% | 80.1% | 79.9% |
| 1-2 | 25929 | 91.8% | 91.8% | 91.9% | 91.8% |
| 2-inf | 195252 | 99.4% | 99.4% | 99.5% | 99.4% |

**actual strikes, season B (N=1566)**

| Side bucket | N | Raw p | Raw hit | Beta p | Beta hit | Isotonic p | Iso hit |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 881 | 55.1% | 54.5% | 55.2% | 54.8% | 54.9% | 53.2% |
| 0.60-0.70 | 571 | 64.0% | 62.5% | 64.1% | 62.1% | 63.7% | 62.3% |
| 0.70-0.80 | 114 | 73.0% | 71.1% | 72.9% | 71.9% | 73.0% | 70.2% |
| 0.80-0.90 | 0 | — | — | — | — | 80.6% | 50.0% |
| 0.90-0.95 | 0 | — | — | — | — | — | — |
| 0.95-1.00 | 0 | — | — | — | — | — | — |

| Strike distance (sd) | N | Raw p | Hit | Beta p | Hit |
|---|---:|---:|---:|---:|---:|
| 0-0.5 | 1440 | 59.0% | 58.5% | 59.0% | 58.5% |
| 0.5-1 | 126 | 67.9% | 60.3% | 68.4% | 60.3% |
| 1-2 | 0 | — | — | — | — |
| 2-inf | 0 | — | — | — | — |

| Side bucket | Book-strike cal p | hit | Market-blend p | hit | Market no-vig p | hit |
|---|---:|---:|---:|---:|---:|---:|
| 0.50-0.60 | 55.0% (1108) | 55.6% | 55.3% (1015) | 53.0% | 55.4% (905) | 51.6% |
| 0.60-0.70 | 63.5% (441) | 65.8% | 63.3% (547) | 65.6% | 63.8% (640) | 65.0% |
| 0.70-0.80 | 71.4% (17) | 64.7% | 71.1% (4) | 100.0% | 71.2% (21) | 71.4% |
| 0.80-0.90 | — (0) | — | — (0) | — | — (0) | — |
| 0.90-0.95 | — (0) | — | — (0) | — | — (0) | — |
| 0.95-1.00 | — (0) | — | — (0) | — | — (0) | — |

Log loss (season B actual strikes): raw 0.6706, market 0.6713, book_strike 0.6722, market_blend 0.6708

Accepted: ladder=False, book_strike=False, market_blend=False; market_blend coef (logit model, logit market, const) = [0.3253114028316786, 0.5669823541528447, 0.010079313459655525]
