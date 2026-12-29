# MR-52 REPORT: CBB model favorite (p >= 0.75) moneyline reliability (IDEA-346, V-346a)
Paper only. PREREG.md committed before scoring. All numbers below are copied from results.json (run.py), extra.json (exploratory) or verify_output.txt.

## Verdicts
- **IDEA-346 model overconfidence in past Nov-Dec: NOT REAL.** On the decision set (all model favorites >= 0.75, Nov-Dec, 2025+2026, n=3276) hit-minus-model-p is +1.5 [+0.2, +2.7] pp. The model is slightly UNDERconfident there. The rule needed <= -3.0 with CI upper < 0. Confidence: high.
- **SWITCH to spread-implied (model mean_margin, Normal, Ideas' sd): NO.** Log loss gain vs model on the favorite complete-case set: 2025 +0.0009, 2026 -0.0007; the rule needs >= +0.002 in both. Confidence: high.
- **Unrequested finding (past Jan-Mar): the model IS overconfident on 0.75+ favorites there.** Hit-minus-model-p -5.8 [-7.2, -4.3] pp (n=3403); both seasons' CIs are below 0. Power-de-vigged close on the same games is calibrated (-0.3 [-1.8, +1.1]). Confidence: high that it exists in the past data; this was not part of the preregistered rule.
- **2027 descriptive (not independent, 9 tip dates): model favorites are short.** See below. Confidence: low.
- **V-346a (NBA): skipped.** No NBA out-of-sample win-probability file with finals and closing moneylines for past seasons exists on the box (searched below). Model-only descriptive shown, not a V-346a test.

## Counterarguments first (against my own verdicts)
1. The preregistered rule is on past Nov-Dec, but the live worry is 2027 Nov-Dec. The rule passes (no overconfidence) while the 2027 sample says the model is short. Both can be true if 2027 is a regime shift (rosters, travel adjustment, early-season rating scale). A "NOT REAL" verdict is about past seasons only and must not be read as "the live model is fine".
2. The model's own scale errors flip sign by phase (exploratory, extra.json): the slope of actual margin on mean_margin is 1.12 and 1.13 in Nov-Dec (2025, 2026) but 0.79 and 0.72 in Jan-Mar. A Nov-Dec reading of "not overconfident" is therefore partly an accident of the sd the model uses in Nov-Dec (13.65 average, wider than the 11.55 Ideas gave). It says nothing about whether the mean is right.
3. The complete-case set F (valid close and spread) holds 1929 of 3276 Nov-Dec model favorites. The favorites without a usable close are mostly 0.92+ mismatches (1752 in D vs 527 in F). Comparisons against the close are made on a different, more competitive population than the decision set.
4. Ideas' sd values (11.55, 11.01, 10.9) were used as given; I did not verify scout #280. They look like market-residual sds. The model's own residual sd around mean_margin was 13.9 and 14.2 in Nov-Dec and 11.5 and 11.6 in Jan-Mar, so the "spread-implied" arm in Nov-Dec is a sharper (narrower-sd) transform of the same mean. Its Nov-Dec gain (+0.0093 [+0.0014, +0.0189] in 2025) is a dispersion effect, not new information, and flips to a loss in Jan-Mar.
5. The phase split is by calendar tip month in Pacific time, not by games played, and the oos file's out-of-sample construction was taken as given.
6. The power de-vig close beats the model by a lot (+0.0375 [+0.0302, +0.0447] pooled), but the close uses information (injuries, lineups, sharp money) that arrives after our model's cutoff. It is a ceiling benchmark, not evidence that our favorites are mispriced.

## Data and definitions (see PREREG.md)
oos rows 12592 (2025: 6292, 2026: 6300); games with valid power close and closing spread: 11145; games with an ML row: 11171; dropped by the overround filter: 0; with closing spread: 11476. Model p_home_win matches Normal(mean_margin/sd_margin) to within 0.0071. Bootstrap: date-clustered, B=2000, seed 20261210, 95% percentile. Columns: hit = favorite win rate; model p; spread-implied p (a, mean_margin, Ideas' sd); closing-spread p (a', same sd); power close p (b). hmp = hit minus p in percentage points.

## Decision set D: model favorites >= 0.75, model p only (no close needed)
| group | n | dates | hit % | model p % | hit - model p (pp) |
|---|---|---|---|---|---|
| Nov-Dec pooled | 3276 | 111 | 92.3 | 90.8 | +1.5 [+0.2, +2.7] |
| Nov-Dec 2025 | 1549 | 55 | 92.4 | 90.7 | +1.7 [-0.4, +3.6] |
| Nov-Dec 2026 | 1727 | 56 | 92.2 | 91.0 | +1.3 [-0.3, +2.8] |
| Jan-Mar pooled | 3403 | 174 | 81.1 | 86.9 | -5.8 [-7.2, -4.3] |
| Jan-Mar 2025 | 1673 | 88 | 82.1 | 86.7 | -4.6 [-7.1, -2.3] |
| Jan-Mar 2026 | 1730 | 86 | 80.1 | 87.1 | -7.0 [-8.7, -5.3] |
| all phases pooled | 6681 | 287 | 86.6 | 88.8 | -2.2 [-3.4, -1.1] |
| all phases 2025 | 3223 | 144 | 87.0 | 88.6 | -1.6 [-3.5, +0.2] |
| all phases 2026 | 3458 | 143 | 86.2 | 89.0 | -2.9 [-4.3, -1.4] |

### Bands on D (hit - model p, pp)
| group | 0.75-0.85 | 0.85-0.92 | 0.92+ |
|---|---|---|---|
| Nov-Dec pooled | 874: +0.7 [-2.5, +3.8] | 650: +3.8 [+1.4, +5.9] | 1752: +1.0 [+0.2, +1.7] |
| Nov-Dec 2025 | 437: +1.0 [-3.5, +5.0] | 290: +4.0 [-0.2, +7.5] | 822: +1.3 [-0.2, +2.3] |
| Nov-Dec 2026 | 437: +0.4 [-4.1, +4.8] | 360: +3.6 [+0.7, +6.3] | 930: +0.8 [-0.2, +1.6] |
| Jan-Mar pooled | 1470: -5.8 [-8.3, -3.3] | 952: -7.5 [-10.1, -5.1] | 981: -4.1 [-5.7, -2.7] |
| Jan-Mar 2025 | 753: -6.1 [-9.7, -2.2] | 445: -4.2 [-7.6, -0.8] | 475: -2.7 [-5.0, -0.6] |
| Jan-Mar 2026 | 717: -5.6 [-8.7, -2.4] | 507: -10.5 [-13.7, -7.1] | 506: -5.4 [-7.3, -3.5] |
| all phases pooled | 2346: -3.4 [-5.4, -1.5] | 1602: -2.9 [-4.9, -1.0] | 2733: -0.8 [-1.7, -0.1] |
| all phases 2025 | 1191: -3.5 [-6.3, -0.5] | 735: -0.9 [-3.9, +1.9] | 1297: -0.2 [-1.5, +1.0] |
| all phases 2026 | 1155: -3.3 [-6.1, -0.6] | 867: -4.6 [-7.2, -2.1] | 1436: -1.4 [-2.6, -0.4] |

## Key table: favorite complete-case set F (same games, all probabilities)
| group | n | hit % | model p % | spread-implied p % (a) | closing-spread p % (a') | power close p % (b) | hit - model p | hit - power close p |
|---|---|---|---|---|---|---|---|---|
| Nov-Dec 2025 | 922 | 87.5 | 86.3 | 88.2 | 85.9 | 87.8 | +1.2 [-1.9, +4.4] | -0.3 [-2.6, +2.0] |
| Nov-Dec 2026 | 1007 | 87.5 | 87.2 | 88.9 | 86.2 | 88.0 | +0.3 [-2.1, +2.8] | -0.5 [-2.4, +1.2] |
| Nov-Dec pooled | 1929 | 87.5 | 86.8 | 88.6 | 86.1 | 87.9 | +0.7 [-1.3, +2.7] | -0.4 [-1.9, +1.0] |
| Jan-Mar 2025 | 1657 | 82.0 | 86.6 | 87.4 | 80.3 | 81.9 | -4.6 [-7.0, -2.2] | +0.1 [-2.2, +2.4] |
| Jan-Mar 2026 | 1712 | 80.0 | 87.0 | 87.8 | 79.7 | 80.7 | -7.0 [-8.8, -5.3] | -0.8 [-2.6, +1.0] |
| Jan-Mar pooled | 3369 | 81.0 | 86.8 | 87.6 | 80.0 | 81.3 | -5.8 [-7.3, -4.4] | -0.3 [-1.8, +1.1] |
| all phases 2025 | 2580 | 84.0 | 86.5 | 87.7 | 82.3 | 84.0 | -2.5 [-4.5, -0.5] | +0.0 [-1.7, +1.8] |
| all phases 2026 | 2720 | 82.8 | 87.1 | 88.2 | 82.1 | 83.4 | -4.3 [-5.8, -2.7] | -0.7 [-2.0, +0.6] |
| all phases pooled | 5300 | 83.4 | 86.8 | 87.9 | 82.2 | 83.7 | -3.4 [-4.7, -2.1] | -0.3 [-1.4, +0.7] |

### Bands on F: hit - model p (pp) with n
| group | 0.75-0.85 | 0.85-0.92 | 0.92+ |
|---|---|---|---|
| Nov-Dec 2025 | 433: +0.9 [-3.5, +5.2] | 257: +3.3 [-0.7, +7.3] | 232: -0.5 [-4.9, +2.8] |
| Nov-Dec 2026 | 413: -0.0 [-4.6, +4.3] | 299: +2.1 [-1.2, +5.3] | 295: -1.0 [-3.6, +1.5] |
| Nov-Dec pooled | 846: +0.4 [-2.8, +3.5] | 556: +2.7 [-0.0, +5.0] | 527: -0.8 [-3.2, +1.4] |
| Jan-Mar 2025 | 752: -6.1 [-9.9, -2.4] | 444: -4.2 [-7.8, -0.9] | 461: -2.4 [-4.9, -0.3] |
| Jan-Mar 2026 | 714: -5.6 [-8.7, -2.5] | 506: -10.5 [-13.6, -7.4] | 492: -5.6 [-7.6, -3.6] |
| Jan-Mar pooled | 1466: -5.8 [-8.3, -3.5] | 950: -7.6 [-10.1, -5.1] | 953: -4.1 [-5.7, -2.6] |
| all phases 2025 | 1186: -3.5 [-6.7, -0.6] | 701: -1.5 [-4.3, +1.3] | 693: -1.8 [-3.9, +0.2] |
| all phases 2026 | 1128: -3.5 [-6.1, -0.8] | 805: -5.8 [-8.7, -3.3] | 787: -3.9 [-5.5, -2.3] |
| all phases pooled | 2314: -3.5 [-5.5, -1.5] | 1506: -3.8 [-5.8, -1.8] | 1480: -2.9 [-4.2, -1.6] |

### Bands on F: hit - power close p (pp) with n
| group | 0.75-0.85 | 0.85-0.92 | 0.92+ |
|---|---|---|---|
| Nov-Dec 2025 | 433: -0.7 [-3.8, +2.4] | 257: +0.5 [-3.1, +3.6] | 232: -0.4 [-4.7, +2.8] |
| Nov-Dec 2026 | 413: -1.9 [-5.4, +1.2] | 299: +0.6 [-2.5, +3.8] | 295: +0.3 [-2.1, +2.6] |
| Nov-Dec pooled | 846: -1.3 [-3.7, +1.0] | 556: +0.5 [-1.9, +2.7] | 527: +0.0 [-2.4, +2.0] |
| Jan-Mar 2025 | 752: -0.3 [-3.9, +3.1] | 444: +0.4 [-3.3, +3.7] | 461: +0.6 [-1.8, +2.8] |
| Jan-Mar 2026 | 714: +1.3 [-1.9, +4.4] | 506: -3.5 [-6.7, -0.2] | 492: -0.9 [-2.9, +1.0] |
| Jan-Mar pooled | 1466: +0.5 [-1.8, +2.8] | 950: -1.7 [-4.3, +0.8] | 953: -0.2 [-1.7, +1.3] |
| all phases 2025 | 1186: -0.4 [-2.9, +2.1] | 701: +0.4 [-2.1, +3.0] | 693: +0.3 [-1.8, +2.2] |
| all phases 2026 | 1128: +0.1 [-2.2, +2.5] | 805: -2.0 [-4.5, +0.3] | 787: -0.5 [-2.0, +1.0] |
| all phases pooled | 2314: -0.1 [-1.9, +1.6] | 1506: -0.9 [-2.7, +1.0] | 1480: -0.1 [-1.4, +1.1] |

## Log loss on favorite set F (lower is better; diff = model minus alternative, positive = alternative better)
| group | model | (a) spread-implied | (a') closing spread | (b) power close | model-(a) [CI] | model-(a2 fitted sd) | model-(b) [CI] |
|---|---|---|---|---|---|---|---|
| Nov-Dec 2025 | 0.3530 | 0.3437 | 0.3057 | 0.3001 | +0.0093 [+0.0014, +0.0189] | -0.0002 | +0.0530 [+0.0351, +0.0721] |
| Nov-Dec 2026 | 0.3554 | 0.3460 | 0.3132 | 0.3107 | +0.0094 [+0.0042, +0.0156] | +0.0056 | +0.0447 [+0.0292, +0.0598] |
| Nov-Dec pooled | 0.3543 | 0.3449 | 0.3096 | 0.3056 | +0.0094 [+0.0042, +0.0146] | +0.0028 | +0.0486 [+0.0366, +0.0600] |
| Jan-Mar 2025 | 0.4538 | 0.4577 | 0.4318 | 0.4306 | -0.0039 [-0.0059, -0.0020] | +0.0028 | +0.0232 [+0.0112, +0.0367] |
| Jan-Mar 2026 | 0.5047 | 0.5114 | 0.4664 | 0.4659 | -0.0067 [-0.0084, -0.0052] | +0.0023 | +0.0387 [+0.0269, +0.0507] |
| Jan-Mar pooled | 0.4797 | 0.4850 | 0.4494 | 0.4486 | -0.0053 [-0.0067, -0.0041] | +0.0026 | +0.0311 [+0.0219, +0.0405] |
| all phases 2025 | 0.4177 | 0.4168 | 0.3866 | 0.3839 | +0.0009 [-0.0026, +0.0049] | +0.0017 | +0.0338 [+0.0226, +0.0453] |
| all phases 2026 | 0.4493 | 0.4501 | 0.4096 | 0.4084 | -0.0007 [-0.0034, +0.0025] | +0.0035 | +0.0409 [+0.0315, +0.0504] |
| all phases pooled | 0.4339 | 0.4339 | 0.3984 | 0.3965 | +0.0000 [-0.0020, +0.0024] | +0.0026 | +0.0375 [+0.0302, +0.0447] |

## Log loss on all games (set A, home-win outcome, same valid-close games)
| group | n | model | (a) | (a') | (b) | model-(a) [CI] | model-(b) [CI] |
|---|---|---|---|---|---|---|---|
| Nov-Dec 2025 | 2045 | 0.5174 | 0.5118 | 0.4804 | 0.4790 | +0.0056 [+0.0013, +0.0104] | +0.0384 [+0.0259, +0.0508] |
| Nov-Dec 2026 | 1967 | 0.4972 | 0.4900 | 0.4499 | 0.4490 | +0.0073 [+0.0034, +0.0116] | +0.0482 [+0.0334, +0.0633] |
| Nov-Dec pooled | 4012 | 0.5075 | 0.5011 | 0.4654 | 0.4643 | +0.0064 [+0.0033, +0.0096] | +0.0432 [+0.0334, +0.0528] |
| Jan-Mar 2025 | 3584 | 0.5637 | 0.5656 | 0.5464 | 0.5461 | -0.0019 [-0.0029, -0.0010] | +0.0176 [+0.0107, +0.0246] |
| Jan-Mar 2026 | 3519 | 0.5970 | 0.6009 | 0.5726 | 0.5716 | -0.0039 [-0.0047, -0.0031] | +0.0254 [+0.0180, +0.0326] |
| Jan-Mar pooled | 7103 | 0.5802 | 0.5831 | 0.5594 | 0.5588 | -0.0029 [-0.0036, -0.0023] | +0.0215 [+0.0166, +0.0265] |
| all phases 2025 | 5646 | 0.5472 | 0.5465 | 0.5227 | 0.5220 | +0.0008 [-0.0011, +0.0030] | +0.0252 [+0.0189, +0.0325] |
| all phases 2026 | 5499 | 0.5613 | 0.5612 | 0.5287 | 0.5277 | +0.0001 [-0.0017, +0.0023] | +0.0335 [+0.0262, +0.0416] |
| all phases pooled | 11145 | 0.5542 | 0.5537 | 0.5257 | 0.5248 | +0.0004 [-0.0009, +0.0019] | +0.0293 [+0.0241, +0.0345] |

Fitted-sd sensitivity (a2, leave-one-season-out sd per phase: 2025_ND 14.43, 2025_JF 11.79, 2025_MA 11.76, 2026_ND 14.14, 2026_JF 11.68, 2026_MA 10.96): model-(a2) on F all phases is +0.0017 (2025) and +0.0035 (2026); only 2026 clears 0.002, so it also fails the both-seasons rule (and it was not the preregistered switch candidate).

## Exploratory (NOT preregistered): why Jan-Mar favorites run short
Regression of actual home margin on model mean_margin (all games), from extra.json:

| season_phase | n | slope | mean residual (pts) | residual sd | mean sd_margin used | fav mean predicted margin | fav mean actual margin |
|---|---|---|---|---|---|---|---|
| 2025_JM | 3600 | 0.786 | -1.41 | 11.45 | 11.74 | 13.99 | 10.62 |
| 2025_ND | 2675 | 1.121 | +2.61 | 13.90 | 13.65 | 21.31 | 24.64 |
| 2026_JM | 3541 | 0.717 | -2.07 | 11.60 | 11.74 | 14.31 | 9.73 |
| 2026_ND | 2746 | 1.134 | +2.36 | 14.24 | 13.66 | 21.71 | 24.74 |

Slope < 1 in Jan-Mar means mean_margin is too extreme in the second half of the season, so favorites' margins (and win probabilities) are inflated. Slope > 1 in Nov-Dec means it is too compressed. A phase-dependent shrinkage of mean_margin toward the market spread is the natural follow-up (a new idea, not tested here).

## 2027 shadow check (descriptive; NOT independent: same model family with a travel adjustment, scouts already looked at these games)
Latest pre-tip shadow forecast per game, pacific date >= 2026-12-01, finals from games.parquet. Latest game included starts 2026-12-10 04:59:00+00:00 (UTC). 478 games joined to finals; favorites >= 0.75: 287 on 9 dates.
| set | n | hit % | model p % | hit - model p | spread-implied p % | power close p % | hit - power close | log loss model / (a) / (b) |
|---|---|---|---|---|---|---|---|---|
| all shadow favorites | 287 | 87.8 | 91.7 | -3.9 [-6.6, -0.7] | 91.8 | n/a | n/a | 0.3088 / 0.3064 / n/a |
| favorites with valid close | 182 | 80.8 | 87.4 | -6.7 [-10.7, -1.8] | 87.4 | 82.7 | -2.0 [-6.5, +2.4] | 0.4813 / 0.4809 / 0.4239 |
| band 0.75-0.85, valid close | 78 | 75.6 | 80.0 | -4.4 [-10.6, +0.5] | 79.9 | 74.9 | +0.7 [-7.6, +6.0] | 0.5649 / 0.5645 / 0.5498 |
| band 0.85-0.92, valid close | 43 | 74.4 | 88.1 | -13.6 [-31.4, +1.6] | 88.0 | 81.0 | -6.6 [-22.7, +5.7] | 0.6238 / 0.6226 / 0.4648 |
| band 0.92+, valid close | 61 | 91.8 | 96.5 | -4.7 [-10.8, +3.5] | 96.5 | 93.9 | -2.1 [-7.7, +5.8] | 0.2741 / 0.2740 / 0.2342 |

Reading: 2027 favorites are running -3.9 [-6.6, -0.7] pp below model p (all) and -6.7 [-10.7, -1.8] pp on the games with a close, where the power close itself is -2.0 [-6.5, +2.4] pp. That agrees in sign with scout #283 but is the opposite sign of the past-season Nov-Dec result (+1.5 [+0.2, +2.7]). With 9 dates the CIs are wide and the 0.85-0.92 band alone (43 games) is dominated by a few slates. Confidence: low.

## V-346a (NBA)
Searched: data/game_lines.db (NBA has closing rows only for season 2026-27: 28 per market, 2026-11-14 to 2026-12-08, no past seasons); data/_guardian_close_capture/nba and research/data_guardian/close_three_tier_nba_2026-27.csv (2026-27 only); models/v2/games/artifacts/nba_h2h_cv.csv (market p and model CV through 2025-06-22 but its ODDS_SOURCES.md says NBA closes end 2021-22 and none located for 2025-26; I did not audit whether its 2024-25 rows are out-of-sample or carry real closes, and its source notes say closes were located only through 2021-22, so I did not use it); research/gamelines_rebuild_2026_11_04/nba_walkforward_*.parquet (out-of-sample model ML p with finals for the 2024 and 2025 start-year seasons, but no closing moneylines). No file has an out-of-sample model p, finals and closing moneylines for past seasons, so the V-346a market comparison is SKIPPED.

Descriptive extra only (walkforward ML `p`, eligible_oos, favorites p >= 0.75; hit - p in pp):
| group | n | hit % | model p % | hit - p |
|---|---|---|---|---|
| Oct-Dec pooled | 225 | 78.2 | 81.9 | -3.7 [-9.6, +1.7] |
| Oct-Dec 2024-25 | 105 | 81.9 | 81.3 | +0.6 [-7.9, +8.4] |
| Oct-Dec 2025-26 | 120 | 75.0 | 82.4 | -7.4 [-15.2, -0.4] |
| Jan-Apr pooled | 304 | 82.9 | 81.6 | +1.3 [-3.6, +5.4] |
| Jan-Apr 2024-25 | 148 | 82.4 | 81.4 | +1.1 [-5.1, +6.9] |
| Jan-Apr 2025-26 | 156 | 83.3 | 81.9 | +1.4 [-5.4, +7.4] |
| all pooled | 529 | 80.9 | 81.8 | -0.8 [-4.4, +2.4] |

These do not meet the -3 pp with CI below 0 bar in any pooled group (only one single-season Oct-Dec cell has a CI below 0, and it is one of nine cells). No NBA verdict beyond: skipped.

## Independent second pass
verify.py (plain-python loops, math.erf, bisection de-vig, separate bootstrap with seed 7 and B=4000) reproduces all 13 headline point estimates to 1e-6 (see verify_output.txt) and the same two verdicts. Its Nov-Dec decision-set CI is [+0.18, +2.67] pp vs [+0.19, +2.70] in results.json.

## What this means for the live Dec 3-8 shortfall
The past-season model data does not support the idea that our favorites are overconfident in Nov-Dec, and spread-implied probabilities from the same mean do not help overall. The problem in past data sits in Jan-Mar, where mean_margin is too extreme. The 2027 shortfall is real in the descriptive sample but not explained by past Nov-Dec behavior, so it needs the settled 2027 games, not a switch.
