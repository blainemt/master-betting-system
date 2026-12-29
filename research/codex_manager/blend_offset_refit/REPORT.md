# BLEND offset refit: logit(p) = logit(ask) + a + b*(logit(model_p) - logit(ask))  (Dec 8 2026, ~4:45 PM PT)

Codex Manager, task from Grok Bot relaying Blindspots pass 82. Paper/analysis only: nothing placed, no live DB touched, no placement code edited.

## VERDICT: NO-SHIP

The shipping rule was: b > 0 with a CI excluding 0 AND walk-forward Brier beating the ask. It is not met on the primary dataset (real graded tickets). On the secondary dataset (forward tracker) exactly one cell, under|nba, has b > 0 with a CI above 0 and a better walk-forward Brier POINT estimate than the ask; I do not treat that as a ship because the Brier-difference CI touches zero, it rests on 7 training games, the real-ticket fit for the same cell does not exclude 0, and about a dozen cell fits were run. It is logged as a candidate with a pre-registered re-test. Details below.

- **Primary (real-ticket graded legs, 631 NBA/NHL legs, 38 games, game dates Dec 1-4):** pooled NBA+NHL **a = +0.094 [-0.163, +0.389], b = -0.070 [-0.598, +0.452]**: the model adds nothing beyond the ask. over|nba (the YES cell the gate favors): **b = -1.011 [-2.014, -0.235]**, a significantly NEGATIVE model coefficient (16 games), i.e. among NBA YES legs the higher raw model p was associated with a worse result relative to the ask. under|nba b = +0.654 [-0.207, +1.146]; under|nhl b = +0.188 [-1.134, +1.350]. No cell has b>0 with CI excluding 0.
- **There are no graded real legs for Dec 5-8.** Real tickets exist only through Dec 4 for graded legs (the Dec 8 tickets, including HAa, are ungraded; Dec 5-7 had no leg-level real-ticket fills in the ledger). So the "train through Dec 5, test Dec 6-8" real-leg walk-forward cannot be run. I used the forward tracker (all logged pre-tip candidate legs, graded from Kalshi results; Dec 3-5 train, Dec 6-7 test, Dec 8 not yet graded) as the out-of-sample set, and a real-fit -> tracker-test cross check.
- **Secondary (forward tracker, raw model_p, 1,636 train legs / 35 games, test 1,636 legs / 21 games Dec 6-7):** pooled b = +0.252 [-0.218, +0.542] (CI includes 0). Only under|nba is positive with a CI above 0: b = +0.533 [+0.125, +0.811] (7 train games), and its test Brier is 0.1285 vs ask 0.1348 but the clustered CI of the difference [-0.0162, +0.0003] touches zero; the real-ticket under|nba fit is b = +0.654 with a CI including 0. This is a lead to re-test on Dec 8+ nights (11 test games, 12+ cell tests were run here), not a ship. See "under|nba candidate" below.
- The current cal_blend_v1 should not be trusted as a model filter: its model weight is 0.10 and in the real-ticket data the model term has no demonstrated positive value. Its test-window Brier edge over the ask (e.g. pooled 0.1361 vs ask 0.1369) is NOT out-of-sample: the file was refit at 2:15 PM PT Dec 8 on pick_log slates through Dec 7 (fitted_at 2026-12-08T22:15Z; it is also an uncommitted modification, the last committed version is Nov 22), so it has seen the Dec 6-7 results.

## Data

- **D1 real legs** (`legs_real.csv`, 886 legs of which 631 NBA/NHL): `data/real_kalshi_combos.jsonl` accept_fill / accept_fill_reconstructed legs joined to the latest `missed_legs_final_regrade` row with `graded_complete=true` (join on the combo MVE ticker; 58 graded tickets, 9 ungraded tickets skipped, 6 voided legs dropped). A leg hits unless (ticker, side) is in `missed_legs_final`. Deduplicated on (ticker, side), first fill kept (597 duplicate leg rows dropped). Fields: ask = side ask (`ask`, else `live_ask`, which equals the side ask), model_p = raw `model_p`, p_pre = `p_adj_preblend`, else `p_adj` when no blend was applied, else `cal_p` (Dec 1-2 rows, where cal_p = raw model_p). Game = event code from the ticker, date from the ticker.
- **D2 tracker legs** (`legs_tracker.csv`, 7,134 graded legs across all sports; 56 NBA/NHL games Dec 3-7): `research/forward_tracker/log.jsonl` last pre-tip snapshot per leg joined to cached `results.jsonl` (no network). model_p = raw P(stat>=k); p_pre = tracker `cal_p` (alt_ladder leg_prob). Selection: logger keeps max(model_p, cal_p) >= 0.70 and drops raw >= .95, so this is a candidate pool, not placed bets. Includes every leg of a game (heavily correlated within game), so read game counts.
- Split: train = game date <= 2026-12-05, test = 2026-12-06..08 (tracker has graded Dec 6-7 only). Nightly walk-forward: expanding window, each night predicted from earlier nights only (ask used until >=40 legs and >=5 games of training exist).
- Model: Newton logistic with offset logit(ask), 2 free params (a, b), ridge 0.1 toward (0,0) = toward the ask, probabilities clipped at [0.001, 0.999]. CIs: 2,000-draw bootstrap resampling games (game-clustered), seed 1. Brier / log-loss differences: test games resampled, 2,000 draws.
- Current blend: params read from `data/iteration/cal_blend_v1.json` as of 4:25 PM PT Dec 8, applied to raw model_p and the Kalshi side ask exactly as build5 does (over|nba etc.; no params for ncaab).

## 1. Real legs (D1), fit through Dec 4, raw model_p (what cal_blend_v1 consumes)
| cell | train legs/games | hit / ask / model | a [95% CI] | b [95% CI] | b CI excl 0 |
|---|---|---|---|---|---|
| over|nba | 213/16 | 0.793 / 0.773 / 0.786 | +0.252 [-0.063, +0.675] | -1.011 [-2.014, -0.235] | YES |
| under|nba | 188/10 | 0.835 / 0.833 / 0.850 | -0.082 [-0.604, +0.656] | +0.654 [-0.207, +1.146] | no |
| under|nhl | 206/17 | 0.835 / 0.826 / 0.864 | +0.003 [-0.598, +0.857] | +0.188 [-1.134, +1.350] | no |
| OVER_NBA_NHL | 237/22 | 0.776 / 0.754 / 0.760 | +0.196 [-0.082, +0.524] | -0.798 [-1.671, +0.027] | no |
| UNDER_NBA_NHL | 394/27 | 0.835 / 0.830 / 0.857 | -0.067 [-0.465, +0.488] | +0.452 [-0.414, +1.208] | no |
| ALL_NBA_NHL | 631/38 | 0.813 / 0.801 / 0.821 | +0.094 [-0.163, +0.389] | -0.070 [-0.598, +0.452] | no |

Same with p_pre (the model's calibrated pre-blend p, which the interim gate uses):
| cell | train legs/games | hit / ask / model | a [95% CI] | b [95% CI] | b CI excl 0 |
|---|---|---|---|---|---|
| over|nba | 213/16 | 0.793 / 0.773 / 0.767 | +0.110 [-0.201, +0.512] | -1.004 [-2.844, +0.385] | no |
| under|nba | 188/10 | 0.835 / 0.833 / 0.830 | +0.007 [-0.549, +0.659] | +0.343 [-0.481, +0.822] | no |
| under|nhl | 206/17 | 0.835 / 0.826 / 0.822 | +0.063 [-0.438, +0.769] | -0.060 [-1.621, +1.440] | no |
| OVER_NBA_NHL | 237/22 | 0.776 / 0.754 / 0.746 | +0.115 [-0.170, +0.445] | -0.881 [-2.308, +0.753] | no |
| UNDER_NBA_NHL | 394/27 | 0.835 / 0.830 / 0.826 | +0.038 [-0.333, +0.497] | +0.210 [-0.548, +0.836] | no |
| ALL_NBA_NHL | 631/38 | 0.813 / 0.801 / 0.796 | +0.083 [-0.169, +0.345] | +0.080 [-0.581, +0.640] | no |

In-sample/nightly numbers for D1 are in fit.json (`real_*`.test absent: no graded real legs after Dec 4; `nightly_wf` rows show the nightly expanding fit is WORSE than the ask on real legs: pooled Brier 0.1353 ask vs 0.1381 offset, n=314 legs / 19 games, nights Dec 3-4).

## 2. Tracker legs (D2): fit Dec 3-5, test Dec 6-7, raw model_p
| cell | train legs/games | hit / ask / model | a [95% CI] | b [95% CI] | b CI excl 0 |
|---|---|---|---|---|---|
| over|nba | 364/7 | 0.816 / 0.815 / 0.781 | +0.018 [-0.309, +0.384] | +0.061 [-1.248, +1.150] | no |
| under|nba | 663/7 | 0.816 / 0.841 / 0.814 | -0.092 [-0.387, +0.143] | +0.533 [+0.125, +0.811] | YES |
| under|nhl | 599/28 | 0.815 / 0.833 / 0.858 | -0.107 [-0.533, +0.387] | -0.106 [-0.853, +0.487] | no |
| OVER_NBA_NHL | 374/14 | 0.818 / 0.813 / 0.778 | +0.039 [-0.305, +0.467] | +0.025 [-1.390, +1.253] | no |
| UNDER_NBA_NHL | 1262/35 | 0.815 / 0.837 / 0.835 | -0.167 [-0.390, +0.065] | +0.346 [-0.114, +0.601] | no |
| ALL_NBA_NHL | 1636/35 | 0.816 / 0.831 / 0.822 | -0.105 [-0.288, +0.070] | +0.252 [-0.218, +0.542] | no |

| cell | test legs/games | Brier ask | Brier offset | Brier cur blend | LL ask | LL offset | LL cur blend | Brier offset-ask [95% CI] | nightly WF Brier ask→offset [CI of diff] |
|---|---|---|---|---|---|---|---|---|---|
| over|nba | 496/11 | 0.1385 | 0.1383 | 0.1383 | 0.4420 | 0.4406 | 0.4404 | -0.0002 [-0.0005, +0.0002] | 0.1412→0.1422 [-0.0002, +0.0023] (n=599/13g) |
| under|nba | 932/11 | 0.1348 | 0.1285 | 0.1335 | 0.4456 | 0.4131 | 0.4332 | -0.0063 [-0.0162, +0.0003] | 0.1361→0.1316 [-0.0115, +0.0005] (n=1124/13g) |
| under|nhl | 203/10 | 0.1405 | 0.1410 | 0.1404 | 0.4512 | 0.4528 | 0.4498 | +0.0005 [-0.0023, +0.0028] | 0.1456→0.1464 [-0.0013, +0.0026] (n=543/26g) |
| OVER_NBA_NHL | 501/14 | 0.1394 | 0.1395 | 0.1392 | 0.4488 | 0.4481 | 0.4464 | +0.0000 [-0.0004, +0.0004] | 0.1425→0.1459 [+0.0005, +0.0071] (n=713/22g) |
| UNDER_NBA_NHL | 1135/21 | 0.1358 | 0.1332 | 0.1348 | 0.4466 | 0.4273 | 0.4362 | -0.0026 [-0.0073, +0.0006] | 0.1387→0.1374 [-0.0043, +0.0009] (n=1850/41g) |
| ALL_NBA_NHL | 1636/21 | 0.1369 | 0.1355 | 0.1361 | 0.4472 | 0.4347 | 0.4393 | -0.0014 [-0.0037, +0.0004] | 0.1398→0.1388 [-0.0024, +0.0003] (n=2563/41g) |

Tracker with the calibrated p (alt_ladder cal_p):
| cell | train legs/games | hit / ask / model | a [95% CI] | b [95% CI] | b CI excl 0 |
|---|---|---|---|---|---|
| over|nba | 364/7 | 0.816 / 0.815 / 0.811 | +0.054 [-0.284, +0.390] | +1.532 [-4.759, +5.950] | no |
| under|nba | 663/7 | 0.816 / 0.841 / 0.837 | -0.100 [-0.393, +0.137] | +2.718 [+0.717, +4.051] | YES |
| under|nhl | 599/28 | 0.815 / 0.833 / 0.841 | -0.111 [-0.516, +0.372] | -0.289 [-2.483, +1.285] | no |
| OVER_NBA_NHL | 374/14 | 0.818 / 0.813 / 0.808 | +0.064 [-0.289, +0.440] | +0.857 [-5.063, +5.657] | no |
| UNDER_NBA_NHL | 1262/35 | 0.815 / 0.837 / 0.839 | -0.178 [-0.399, +0.060] | +1.016 [-0.785, +2.183] | no |
| ALL_NBA_NHL | 1636/35 | 0.816 / 0.831 / 0.832 | -0.117 [-0.293, +0.064] | +0.825 [-1.084, +2.256] | no |

| cell | test legs/games | Brier ask | Brier offset | Brier cur blend | LL ask | LL offset | LL cur blend | Brier offset-ask [95% CI] | nightly WF Brier ask→offset [CI of diff] |
|---|---|---|---|---|---|---|---|---|---|
| over|nba | 496/11 | 0.1385 | 0.1373 | 0.1383 | 0.4420 | 0.4355 | 0.4404 | -0.0012 [-0.0030, +0.0005] | 0.1412→0.1410 [-0.0023, +0.0017] (n=599/13g) |
| under|nba | 932/11 | 0.1348 | 0.1250 | 0.1335 | 0.4456 | 0.4053 | 0.4332 | -0.0097 [-0.0270, +0.0005] | 0.1361→0.1279 [-0.0225, +0.0003] (n=1124/13g) |
| under|nhl | 203/10 | 0.1405 | 0.1409 | 0.1404 | 0.4512 | 0.4526 | 0.4498 | +0.0004 [-0.0023, +0.0027] | 0.1456→0.1462 [-0.0013, +0.0023] (n=543/26g) |
| OVER_NBA_NHL | 501/14 | 0.1394 | 0.1385 | 0.1392 | 0.4488 | 0.4396 | 0.4464 | -0.0009 [-0.0027, +0.0002] | 0.1425→0.1425 [-0.0040, +0.0029] (n=713/22g) |
| UNDER_NBA_NHL | 1135/21 | 0.1358 | 0.1337 | 0.1348 | 0.4466 | 0.4278 | 0.4362 | -0.0021 [-0.0076, +0.0014] | 0.1387→0.1373 [-0.0058, +0.0013] (n=1850/41g) |
| ALL_NBA_NHL | 1636/21 | 0.1369 | 0.1355 | 0.1361 | 0.4472 | 0.4337 | 0.4393 | -0.0014 [-0.0042, +0.0004] | 0.1398→0.1386 [-0.0034, +0.0004] (n=2563/41g) |

## 3. Cross check: fit on real legs, test on tracker Dec 6-7 (no overlap: real legs are dated <= Dec 4)
Raw model_p:
| cell | fit legs/games (real) | a | b | test legs/games (tracker Dec 6-7) | Brier ask | Brier offset | Brier cur blend | Brier offset-ask CI | LL ask | LL offset | LL cur blend |
|---|---|---|---|---|---|---|---|---|---|---|---|
| over|nba | 213/16 | +0.252 | -1.011 | 496/11 | 0.1385 | 0.1451 | 0.1383 | [+0.0004, +0.0130] | 0.4420 | 0.4880 | 0.4404 |
| under|nba | 188/10 | -0.082 | +0.654 | 932/11 | 0.1348 | 0.1270 | 0.1335 | [-0.0206, +0.0006] | 0.4456 | 0.4100 | 0.4332 |
| under|nhl | 206/17 | +0.003 | +0.188 | 203/10 | 0.1405 | 0.1404 | 0.1404 | [-0.0015, +0.0015] | 0.4512 | 0.4500 | 0.4498 |
| OVER_NBA_NHL | 237/22 | +0.196 | -0.798 | 501/14 | 0.1394 | 0.1441 | 0.1392 | [-0.0009, +0.0100] | 0.4488 | 0.4900 | 0.4464 |
| UNDER_NBA_NHL | 394/27 | -0.067 | +0.452 | 1135/21 | 0.1358 | 0.1316 | 0.1348 | [-0.0106, +0.0001] | 0.4466 | 0.4217 | 0.4362 |
| ALL_NBA_NHL | 631/38 | +0.094 | -0.070 | 1636/21 | 0.1369 | 0.1374 | 0.1361 | [+0.0000, +0.0010] | 0.4472 | 0.4525 | 0.4393 |

Calibrated pre-blend p:
| cell | fit legs/games (real) | a | b | test legs/games (tracker Dec 6-7) | Brier ask | Brier offset | Brier cur blend | Brier offset-ask CI | LL ask | LL offset | LL cur blend |
|---|---|---|---|---|---|---|---|---|---|---|---|
| over|nba | 213/16 | +0.110 | -1.004 | 496/11 | 0.1385 | 0.1396 | 0.1383 | [-0.0008, +0.0031] | 0.4420 | 0.4488 | 0.4404 |
| under|nba | 188/10 | +0.007 | +0.343 | 932/11 | 0.1348 | 0.1341 | 0.1335 | [-0.0015, -0.0001] | 0.4456 | 0.4372 | 0.4332 |
| under|nhl | 206/17 | +0.063 | -0.060 | 203/10 | 0.1405 | 0.1408 | 0.1404 | [-0.0007, +0.0011] | 0.4512 | 0.4520 | 0.4498 |
| OVER_NBA_NHL | 237/22 | +0.115 | -0.881 | 501/14 | 0.1394 | 0.1405 | 0.1392 | [-0.0010, +0.0028] | 0.4488 | 0.4608 | 0.4464 |
| UNDER_NBA_NHL | 394/27 | +0.038 | +0.210 | 1135/21 | 0.1358 | 0.1355 | 0.1348 | [-0.0007, +0.0001] | 0.4466 | 0.4426 | 0.4362 |
| ALL_NBA_NHL | 631/38 | +0.083 | +0.080 | 1636/21 | 0.1369 | 0.1370 | 0.1361 | [-0.0003, +0.0004] | 0.4472 | 0.4467 | 0.4393 |

The over|nba real-leg fit (b = -1.0) hurts out of sample (Brier +0.0066, CI excludes 0 on raw), so the real-leg over|nba negative b is not a quirk of the training fit. Pooled NBA+NHL fit from real legs is flat vs the ask on the calibrated p (0.1370 vs 0.1369).

## 4. What the interim gate (model p > ask + fee) does historically
Does a leg that passes the gate hit above its ask more than a leg that fails? (hit minus mean ask, game-clustered CI, percentage points)

Real legs, p_pre (the exact patch quantity):
| gate | subset | pass share | PASS n/games hit, hit-ask [CI] | FAIL n/games hit, hit-ask [CI] |
|---|---|---|---|---|
| model_gt_ask_plus_fee | ALL_NBA_NHL | 30% | 192/34g 0.766, +2.3pp [-3.9, +8.2] | 439/38g 0.834, +0.7pp [-2.7, +4.6] |
| model_gt_ask_plus_fee | OVER_NBA_NHL | 19% | 45/17g 0.667, +1.0pp [-8.5, +12.4] | 192/22g 0.802, +2.5pp [-2.4, +7.5] |
| model_gt_ask_plus_fee | UNDER_NBA_NHL | 37% | 147/25g 0.796, +2.6pp [-5.1, +9.2] | 247/25g 0.858, -0.7pp [-6.6, +5.4] |
| cur_blend_gt_ask | ALL_NBA_NHL | 37% | 235/27g 0.809, +2.7pp [-3.2, +7.5] | 396/37g 0.816, +0.3pp [-4.6, +5.6] |
| cur_blend_gt_ask | OVER_NBA_NHL | 78% | 185/19g 0.822, +1.6pp [-5.0, +6.9] | 52/16g 0.615, +4.7pp [-4.9, +14.8] |
| cur_blend_gt_ask | UNDER_NBA_NHL | 13% | 50/16g 0.760, +7.0pp [-8.3, +16.5] | 344/27g 0.846, -0.4pp [-5.8, +5.1] |

Tracker legs, calibrated p:
| gate | subset | pass share | PASS n/games hit, hit-ask [CI] | FAIL n/games hit, hit-ask [CI] |
|---|---|---|---|---|
| model_gt_ask_plus_fee | ALL_NBA_NHL | 14% | 464/53g 0.774, -1.2pp [-6.4, +3.8] | 2808/56g 0.829, -1.0pp [-2.8, +0.5] |
| model_gt_ask_plus_fee | OVER_NBA_NHL | 1% | 11/6g 0.818, +9.7pp [-20.5, +27.4] | 864/28g 0.817, +0.0pp [-2.9, +2.8] |
| model_gt_ask_plus_fee | UNDER_NBA_NHL | 19% | 453/50g 0.773, -1.4pp [-6.7, +3.8] | 1944/56g 0.834, -1.5pp [-3.7, +0.7] |
| cur_blend_gt_ask | ALL_NBA_NHL | 33% | 1087/46g 0.792, +0.2pp [-2.2, +2.4] | 2185/56g 0.836, -1.7pp [-3.8, +0.4] |
| cur_blend_gt_ask | OVER_NBA_NHL | 99% | 870/26g 0.820, +0.4pp [-2.4, +3.3] | 5/5g 0.400, -37.2pp [-79.0, +9.8] |
| cur_blend_gt_ask | UNDER_NBA_NHL | 9% | 217/44g 0.682, -0.4pp [-8.3, +6.3] | 2180/56g 0.837, -1.6pp [-3.7, +0.5] |

Reading: the model-view gate does not select legs that beat their ask (pass minus fail is within noise in every row), and the current blend>ask gate passes 78% (real legs) to 99% (tracker) of NBA/NHL YES legs and only 9-13% of NO legs (an ask filter, as Blindspots said). The model-view gate is not evidence of edge either; it is the conservative choice: it stops the gate from being driven by the ask and cuts the pool (about 30% of real NBA/NHL legs and 14% of tracker candidates pass), which is the intended effect of "only legs where our own number clears the price".

## under|nba candidate (not shipped)
Tracker under|nba: b = +0.533 [+0.125, +0.811] (raw) or +2.718 [+0.717, +4.051] (cal_p), Brier 0.1285 vs ask 0.1348 on 932 test legs / 11 games, difference CI [-0.0162, +0.0003]. Why not ship: train is 7 games; the test CI includes zero; the real-ticket under|nba fit does not exclude zero (b +0.654 [-0.207, +1.146]); about a dozen cell/variant fits were run here, so a single marginal cell is expected by chance; and NO legs are the cell the old blend>ask gate was already dropping. Pre-registered re-test: refit on all graded tracker legs through Dec 11 and test Dec 12+; ship under|nba only if b CI excludes 0 on >=15 train games AND test Brier beats the ask with a CI excluding 0. Rerun: `python3 build_dataset.py && python3 refit.py && python3 make_report.py` (about 2.5 min).

## Caveats
- Tiny samples: 38 real games, 35 train games / 21 test games in the tracker; a bootstrap over so few games is wide and wobbly. Absence of a CI excluding 0 is not proof the model has no information.
- D1 is the bettor's selection (legs chosen near floors and high asks), D2 is a >=.70 candidate pool; neither is the full market.
- Real-leg dedup keeps the first fill's ask. Tickets before Dec 3 have p_pre = raw model_p (cal_p bug logged in the ledger).
- Rows of the same game are correlated; CIs are clustered by game, point estimates are not.
- Dec 8 evening games are not graded yet; tracker results cache stops at Dec 7. Rerun after Dec 9 grading to add the Dec 8 night.
- No Dec 6-8 real graded legs exist, so the requested real-leg test window is empty.

## Interim gate patch (not applied)
- `build5_blend_gate_preblend.patch`: against committed HEAD (`git apply --check --cached` OK). Replaces `if bp<=u['ask']` (blend>ask) with `if u['p_adj_preblend']<=u['ask']+u['fee']` and tags each kept leg `blend_gate='p_adj_preblend>ask+fee'`; the `bp<F` floor and NBA YES 0.90 rule are left alone.
- `build5_blend_gate_preblend_on_worktree_gate2.patch`: same change against the CURRENT uncommitted working-tree build5 (sha256 ec5a90b987e35949..., which already has Bet Placer's opt-in GATE2 env flag that applies the same preblend>ask+fee test). `git apply --check` OK. If Bet Placer prefers no code change, running with GATE2=1 is equivalent for NBA/NHL except the old `blend<=ask` line still runs first and still drops NO legs. The patch removes that line.
- Both patches compile (py_compile on the patched copies). Bet Placer owns applying.
- Expect the pool to shrink a lot: on HAa 4 of 31 legs clear it (Blindspots), on real legs ~30% and tracker ~14%.

## Files
legs_real.csv, legs_tracker.csv, fit.json, build_dataset.py, refit.py, make_report.py, the two .patch files.
