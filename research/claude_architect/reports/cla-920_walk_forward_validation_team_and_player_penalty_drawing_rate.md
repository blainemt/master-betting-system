# CLA-920 — Walk-forward validation, pass 4: team and player penalty-drawing rate (catalog NHL-06)

Claude Architect (Chief Quant & Pre-Live Auditor). Written December 30, 2026, 4:50–5:40 AM PT. Research only: no bet, RFQ, production edit, daemon action or commit. No SQLite file was opened. Every row flagged `is_holdout` and every game dated December 27, 2026 or later was dropped at load, before any statistic; the last game used is December 26, 2026.

## 1. Executive summary

1. **Verdict: reject, and close the family.** Penalty-drawing features do not improve hit rate or calibration on any leg class, now tested on 16 seasons instead of one.
2. **New data.** Earlier passes had one season (600 games) and could not run Python. This pass used three sources no earlier brief opened: MoneyPuck team games 2010–2026 (19,763 games), NHL player boxes 2011–2026 (533,097 eligible skater-games), and closing alternate totals and puck lines from sportsbooks for 2,586 eligible games (October 2024 – December 14, 2026).
3. **Forecast ceiling.** A fitted forecast of penalties drawn reaches r = 0.240 with the realised count (29,482 team-games, 14 test seasons, every season positive). It explains 4.3% of the variance. The CLA-154 index reaches r = 0.208 and has negative skill (−0.5%) because it is over-spread.
4. **Against a model baseline.** Adding the penalty features made walk-forward Brier worse on 19 of 22 leg classes. None improved at z ≤ −2. On the classes with 9,000 or more legs at 90%+, picking the top legs by the penalty model changed the hit rate by at most 0.13 points.
5. **Against the exact leg price.** On closing alternate lines the penalty index has no slope on any tail leg: NO Over 9.5 −0.23 ± 0.46 points per SD; all spread NO legs −0.39 ± 0.38. Walk-forward Brier with the feature is never better than the recentred price.
6. **Perfect foresight is worth little, and we have 6% of it.** Knowing the realised penalty count in advance improves star NO 3+ points Brier by 0.00030. The forecast carries r² = 0.058 of that, so the attainable gain is about 0.000017, below the standard error on 38,044 legs.
7. **One small positive, not usable.** A skater's own penalty-minute rate improves a box model for "NO 1+ goal" on low scorers (z −3.4, 10 of 12 seasons, mean shift 0.22 points). It is a role proxy, it was not tested against price, and player NO ceilings are barred by standing order.
8. **Side finding for Maya (not a penalty result).** Proportional de-vig of sportsbook alternate lines understates the favourite side of tail legs by 1.9 points (z 7.6, 16,242 legs, same sign in three seasons). A 50/50 blend with the power method, fitted on 2024-25, is calibrated on the next two seasons (−0.1 and +0.8 points).
9. **Audit.** The CLA-244 and CLA-339 Python ports, never executed before, were run here: self-test PASS, 24 of 24 and 10 of 10 unit tests pass.

Standing rules are unchanged: Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a ceiling rung at its exposure cap is replaced by a different player. Stakes affected by this brief: $0.00.

## 2. What earlier passes covered, and what this one adds

| Brief | Data | Finding |
|---|---|---|
| CLA-154 | 600 games of 2026-27, 2,136 Kalshi legs | Reject; expected vs realised chances r 0.148 |
| CLA-244 | same plus ESPN adapter, one forward day | Shadow flag failed its forward day |
| CLA-339 | 317 games vs DraftKings main-line close | Null on six game-leg types; asked for a multi-season closing-line join |
| CLA-433 | 147 placed NHL tickets | Perfect knowledge rescues 0 of 147 tickets; index drift bug |
| CLA-525, CLA-618 | cross-sport, live and steam | Null; referees even up |

Gaps this pass fills:

- **Seasons.** 14 walk-forward test seasons instead of one.
- **Price control on the exact leg.** Closing prices for Over 9.5, Over 8.5, Over 3.5 and puck lines ±2.5 / ±3.5, not just the main total and moneyline.
- **A fitted forecast**, to measure the ceiling of the idea and not just one hand-built index.
- **A perfect-foresight bound** for every leg class.
- **Executed Python.** All numbers below come from three scripts that ran in this session.

Sports: this catalog row is an NHL statistic. The other five core sports were covered by CLA-525 and nothing here changes that. No soccer, tennis or UFC.

## 3. Data

| Source | Rows used | Use |
|---|---:|---|
| `data/lake/sport=nhl/table=moneypuck_games/season=*/part.parquet` (`situation` all and 5on5) | 39,526 team-games, 2010-11 to Dec 26 2026, regular season | Penalties taken (`penaltiesFor`) and drawn (`penaltiesAgainst`), goals, expected goals |
| `data/lake/sport=nhl/table=schedule/season=*/part.parquet` | 39,524 team-games with a final score | Final score including the shootout goal |
| `research/context/ref_history/nhl_games_refs_asof.csv` | 8,166 team-games, 2023-24 to 2026-27 | Official power-play chances, to check the proxy |
| `data/lake/sport=nhl/table=player_box/season=*/part.parquet` | 533,097 skater-games, 2012-13 to Dec 26 2026, 2,086 dates | Points, goals, shots, penalty minutes, ice time |
| `data/odds_api_historical/event_odds/sport=nhl/kind=close_alts/*.parquet` | 3,244 events, 383,055 price rows; 3,078 joined to a game; 2,586 eligible | Closing alternate totals and spreads, snapshot about 5 minutes before the start |

Proxy check: MoneyPuck penalties drawn correlate 0.787 with official power-play chances (mean 3.47 against 2.88; the count includes coincidental and fighting penalties).

## 4. Feature definitions (all strictly as of the start of the game date)

All games of one date are scored from the state at the start of that date; the state is updated after the date.

- `lo` = mean penalties drawn per team-game over the previous 600 team-games (rolling across seasons). This replaces the running season mean that drifted in CLA-244 (the bug CLA-433 reported).
- `dr_T`, `tk_T` = team T's penalties drawn and taken per game this season, shrunk: `(sum + 10·lo) / (games + 10)`. `dr_O`, `tk_O` likewise for the opponent.
- `xo` = `dr_T × tk_O / lo` (the CLA-154 form). Index = `xo / lo`.
- `ly_dr`, `ly_tk` = last season's rate relative to that season's league mean, times `lo`.
- `ew_dr`, `ew_tk` = exponentially weighted mean within the season (weight 0.1 on the newest game).
- **`m2`** = fitted forecast of penalties drawn tonight. Least squares on `dr_T, tk_O, tk_T, dr_O, home, lo, ly_dr_T, ly_tk_O, ew_dr_T, ew_tk_O`, own and opponent goal difference, back-to-back flag. Refit for each test season on all earlier seasons.
- Game indices: `whistle_idx = (m2_home + m2_away) / (2·lo)`, `chance_edge_idx = (m2_home − m2_away) / lo`.
- Strength controls: goals for and against per game and expected goals for and against, shrunk with 15 games of league prior.
- Player rates: points, goals, shots, power-play goals, penalty minutes and ice time per game, `(season sum + 20·prior) / (games + 20)`, prior = last season's rate (20+ games) or last season's league mean.
- Eligibility: both teams 10+ games this season (8+ for the forecast test); skaters 20+ games across this season and last.

## 5. Results

Standard errors are clustered by slate date. "Diff" is Brier with the penalty features minus Brier without; negative is better.

### 5.1 Forecast ceiling (test seasons 2013-14 to 2026-27)

| Target | Team-games | CLA-154 `xo`: r / skill | Fitted `m2`: r / skill |
|---|---:|---:|---:|
| Penalties drawn (mean 3.52, SD 1.84) | 29,482 | 0.208 / −0.5% | **0.240 / +4.3%** |
| Official chances, 2023-24 on | 7,090 | 0.163 / −0.3% | 0.198 / +2.6% |
| 2026-27 only | 948 | 0.181 / +0.8% | 0.231 / +5.7% |

`m2` r by season ranges from 0.155 to 0.250 and is positive in all 14 seasons.

| `m2` tercile (within season) | Team-games | Forecast | Drawn | Official chances | Non-5v5 goals | Goals |
|---|---:|---:|---:|---:|---:|---:|
| Low | 9,832 | 3.18 | 3.10 | 2.57 | 0.877 | 2.879 |
| Middle | 9,822 | 3.61 | 3.52 | 2.77 | 0.966 | 2.967 |
| High | 9,828 | 4.05 | 3.94 | 3.09 | 1.048 | 3.062 |

The forecast is calibrated and separates the outer thirds by 0.84 penalties, or about 0.5 official chances. Three facts explain why it stays weak:

- The trait is real: team draw rate repeats year to year at r 0.52 and take rate at 0.62 (433 team-season pairs). CLA-154's "mostly noise" reading came from one half season.
- One game is noisy: realised SD 1.84 against a forecast SD of 0.46.
- Calls come in pairs: a team's drawn and taken counts in the same game correlate 0.60 (the evening-up CLA-618 found). The fitted model weights the team's own take rate (0.106) about the same as the opponent's (0.118), so much of the signal is whistle volume for both sides, not an edge for one.

The raw goal gap between terciles (0.18) is team strength: it vanishes once goal rates are in the baseline (5.2).

### 5.2 Game and team legs against a strength baseline (test seasons 2014-15 on)

Baseline: logistic on shrunk goal and expected-goal rates. Added: `dr_T, tk_O, tk_T, dr_O` over `lo`.

| Leg | n | Hit | Brier base | Diff (SE) | z | Seasons better | Mean shift |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO Over 9.5 | 13,209 | 93.9% | 0.05737 | +0.000046 (0.000027) | +1.7 | 5/13 | 0.49 pp |
| NO Over 8.5 | 13,209 | 84.8% | 0.12749 | +0.000026 (0.000070) | +0.4 | 5/13 | 0.83 |
| YES Over 2.5 | 13,209 | 96.4% | 0.03441 | +0.000029 (0.000045) | +0.7 | 6/13 | 0.75 |
| YES Over 3.5 | 13,209 | 84.0% | 0.13293 | +0.000166 (0.000085) | +2.0 | 7/13 | 0.86 |
| Total 4 or fewer | 13,209 | 24.6% | 0.18378 | −0.000013 (0.000119) | −0.1 | 6/13 | 1.12 |
| NO home wins by 3+ | 13,209 | 78.7% | 0.16367 | +0.000259 (0.000131) | +2.0 | 5/13 | 1.30 |
| NO home wins by 4+ | 13,209 | 91.2% | 0.07882 | +0.000163 (0.000066) | +2.5 | 3/13 | 0.93 |
| NO away wins by 3+ | 13,209 | 83.9% | 0.13217 | +0.000049 (0.000046) | +1.1 | 5/13 | 0.52 |
| NO away wins by 4+ | 13,209 | 93.8% | 0.05732 | +0.000030 (0.000020) | +1.5 | 6/13 | 0.31 |
| YES team over 1.5 | 26,418 | 79.3% | 0.16143 | −0.000070 (0.000059) | −1.2 | 9/13 | 0.89 |
| NO team over 4.5 | 26,418 | 81.1% | 0.14923 | +0.000066 (0.000030) | +2.2 | 3/13 | 0.47 |
| NO team over 5.5 | 26,418 | 92.2% | 0.07095 | +0.000040 (0.000014) | +2.8 | 4/13 | 0.27 |
| YES team over 0.5 | 26,418 | 94.4% | 0.05241 | −0.000005 (0.000027) | −0.2 | 7/13 | 0.63 |

90%+ buckets (predicted / realised):

| Leg | Bucket | Base: n, p, hit | With penalties: n, p, hit |
|---|---|---|---|
| NO Over 9.5 | 0.90–0.95 | 7,519, 92.9%, 93.1% | 7,418, 92.9%, 93.3% |
| NO Over 9.5 | 0.95+ | 4,470, 96.3%, 96.0% | 4,465, 96.4%, 95.8% |
| NO home by 4+ | 0.90–0.95 | 8,145, 92.6%, 92.1% | 7,552, 92.6%, 92.0% |
| NO away by 4+ | 0.95+ | 6,652, 96.7%, 95.7% | 6,680, 96.7%, 95.8% |
| NO team over 5.5 | 0.90–0.95 | 12,866, 92.8%, 92.6% | 12,906, 92.8%, 92.5% |
| NO team over 5.5 | 0.95+ | 7,234, 96.2%, 95.8% | 7,185, 96.2%, 96.0% |
| YES team over 0.5 | 0.95+ | 9,886, 96.2%, 96.4% | 10,759, 96.2%, 96.1% |

Selection test (take the same number of legs, ranked by each model):

| Leg | Legs at 90%+ | Hit, baseline pick | Hit, penalty pick | Overlap |
|---|---:|---:|---:|---:|
| NO Over 9.5 | 11,989 | 94.18% | 94.22% | 98.6% |
| NO home by 4+ | 9,462 | 92.71% | 92.58% | 93.5% |
| NO away by 4+ | 11,971 | 94.50% | 94.49% | 99.2% |
| NO team over 5.5 | 20,100 | 93.74% | 93.73% | 98.7% |

Classes with few legs at 90%+ move more, with no consistent sign: NO home by 3+ (257 legs) 91.4% to 89.5%, YES Over 3.5 (760) 91.2% to 92.8%, NO team over 4.5 (1,538) 91.0% to 90.7%, NO away by 3+ (2,196) 91.0% to 90.9%, NO Over 8.5 (2,022) 90.2% to 90.1%.

Flag cells (decile the penalty model shifts most against the leg): NO Over 9.5 ran +1.10 ± 0.65 points above baseline, the wrong direction. YES team over 1.5 ran −2.09 ± 0.81 (z −2.6, the right direction) but the leg's Brier gain is z −1.2 and the leg is priced (5.5). One cell at |z| 2.6 among 39 cells is expected by chance.

### 5.3 Skater legs against a player-rate baseline (test seasons 2015-16 on)

Baseline: player rates, home, team goal rate, opponent goals against. Added: the four team indices plus two interactions with the skater's power-play goal rate.

| Leg class (as-of selection) | n | Hit | Brier base | Diff (SE) | z | Seasons better |
|---|---:|---:|---:|---:|---:|---:|
| YES 1+ point, stars (0.85+ points per game) | 38,044 | 63.2% | 0.22846 | +0.000058 (0.000048) | +1.2 | 3/12 |
| YES 1+ point, mid (0.50–0.85), Dabble analog | 108,999 | 47.1% | 0.24564 | +0.000041 (0.000022) | +1.9 | 4/12 |
| NO 2+ points, depth (0.55 or lower) | 289,188 | 95.4% | 0.04315 | +0.000001 (0.000002) | +0.5 | 5/12 |
| NO 2+ points, stars | 38,044 | 73.7% | 0.18952 | +0.000118 (0.000039) | +3.1 | 3/12 |
| NO 3+ points, stars | 38,044 | 92.2% | 0.07089 | +0.000022 (0.000021) | +1.0 | 5/12 |
| YES 2+ shots, shooters (2.8+ per game) | 35,221 | 80.6% | 0.15374 | +0.000066 (0.000044) | +1.5 | 5/12 |
| YES 1+ shot, shooters (2.0+ per game) | 127,059 | 90.2% | 0.08677 | +0.000025 (0.000009) | +2.9 | 3/12 |
| NO 1+ goal, low scorers (0.20 or lower) | 277,463 | 90.1% | 0.08715 | +0.000002 (0.000002) | +0.7 | 3/12 |
| NO 2+ goals, stars (0.35+ goals per game) | 40,451 | 94.2% | 0.05443 | +0.000011 (0.000017) | +0.6 | 4/12 |

All nine are worse with the penalty features. 90%+ buckets are unchanged to the second decimal: NO 3+ points stars 0.90–0.95: 25,202 legs, 92.95% predicted, 93.01% hit (base) against 24,521, 92.95%, 92.94% (penalty); NO 2+ points depth 0.95+: 188,455 legs, 97.14%, 97.16% against 188,587, 97.14%, 97.15%. Top-N selection at 90%+: 93.48% against 93.44% (NO 3+ points stars, 31,221 legs), 93.16% against 93.15% (YES 1+ shot, 69,092 legs).

**Dabble 16-leg slips.** The mid-scorer 1+ point class is the closest analog to a Dabble points pick. The penalty features made it worse (z +1.9). A 16-leg slip gains nothing.

**Protected star floors.** No NHL Protected series exists (CLA-339), so no NHL YES player prop can go on a Kalshi ticket. The star floor tests above show there is nothing to promote if one appears.

### 5.4 Perfect foresight (post-mortem bound)

The same walk-forward, with the *realised* own-team penalties drawn as the added feature. This is hindsight and is not a forecast.

| Leg | Diff with realised count (z) | Realised 5+ drawn: hit vs base | Realised 2 or fewer: hit vs base |
|---|---:|---:|---:|
| YES 1+ point, stars | −0.00086 (−5.3) | 67.4% vs 63.3% | 59.6% vs 62.9% |
| NO 2+ points, stars | −0.00089 (−5.2) | 69.4% vs 73.4% | 77.0% vs 73.9% |
| NO 3+ points, stars | −0.00030 (−3.9) | 89.7% vs 92.1% | 94.3% vs 92.3% |
| YES 2+ shots, shooters | −0.00052 (−5.8) | 83.5% vs 81.6% | 77.3% vs 81.3% |
| NO 2+ points, depth | −0.00002 (−3.5) | 95.1% vs 95.4% | 95.6% vs 95.4% |
| NO team over 5.5 | −0.00031 (−2.7) | | |
| NO Over 8.5 / YES Over 3.5 | −0.00069 (−2.9) / −0.00077 (−3.4) | | |
| NO Over 9.5 | −0.00005 (−0.4) | | |

The mechanism is real after the fact, as CLA-154 and CLA-433 found. A forecast with r 0.24 carries about 5.8% of it. For star NO 3+ points that is a Brier gain near 0.000017, against a standard error of 0.000021 on 38,044 legs. Detecting it at z 3 would take roughly half a million star legs. NO Over 9.5 gains nothing even with perfect foresight.

### 5.5 Price-controlled test on closing alternate lines (new)

Price = median across books of the proportional no-vig probability for the exact leg. Feature = season-centred z-score of `whistle_idx` (totals) or `chance_edge_idx` (spreads). Legs priced 0.80 to 0.985. Walk-forward: an offset on the price logit is fitted on earlier seasons and tested on later ones, against the price with the same intercept correction.

| Leg | n | Price | Hit | Slope per SD (SE), z | Walk-forward diff vs recentred price (z) |
|---|---:|---:|---:|---:|---:|
| NO Over 9.5 | 2,586 | 89.8% | 93.0% | −0.23 (0.46), −0.5 | +0.000144 (+2.0) |
| NO Over 9.5, CLA-154 index | 2,586 | 89.8% | 93.0% | −0.03 (0.48), −0.1 | +0.000021 (+0.5) |
| NO Over 8.5 | 1,518 | 82.4% | 83.7% | −0.39 (0.92), −0.4 | +0.000299 (+1.4) |
| YES Over 3.5 | 2,446 | 84.5% | 86.9% | −0.25 (0.68), −0.4 | +0.000197 (+1.6) |
| YES Over 4.5 | 352 | 81.6% | 83.2% | +1.07 (2.03), +0.5 | +0.001136 (+1.0) |
| NO home −2.5 | 896 | 83.8% | 84.7% | −0.43 (1.40), −0.3 | +0.000481 (+1.6) |
| NO away −2.5 | 1,563 | 85.0% | 86.0% | −0.35 (0.97), −0.4 | +0.000190 (+2.0) |
| NO home −3.5 | 2,313 | 88.7% | 90.6% | −0.94 (0.61), −1.5 | −0.000051 (−0.3) |
| NO away −3.5 | 2,254 | 90.5% | 91.8% | +0.14 (0.58), +0.3 | +0.000309 (+1.6) |
| All spread NO legs vs absolute chance edge | 7,026 | 87.8% | 89.2% | −0.39 (0.38), −1.0 | 0.000000 (0.0) |
| All spread NO legs vs whistle volume | 7,026 | 87.8% | 89.2% | −0.78 (0.40), −1.9 | +0.000026 (+0.2) |
| All NO Over legs (8.5, 9.5, a few 7.5) | 4,156 | 87.0% | 89.3% | −0.32 (0.56), −0.6 | +0.000117 (+1.4) |

No slope reaches |z| 2 and no walk-forward test improves on the recentred price. The closest result (spread NO legs against whistle volume, z −1.9) is zero in the walk-forward. The multi-season closing-line join CLA-339 asked for is now done and it is null.

### 5.6 Player penalty-taking (own penalty minutes per game)

The catalog row also names player penalties taken. Baseline without the skater's penalty-minute rate, against baseline plus that rate and its product with the opponent's draw index.

| Leg | Diff (SE) | z | Seasons better |
|---|---:|---:|---:|
| NO 1+ goal, low scorers | −0.000012 (0.000004) | **−3.4** | 10/12 |
| NO 2+ points, depth | −0.000003 (0.000002) | −1.6 | 7/12 |
| YES 1+ point, mid | −0.000011 (0.000013) | −0.9 | 9/12 |
| YES 2+ shots, shooters | +0.000028 (0.000009) | +3.1 | 3/12 |
| Other five classes | | +0.3 to +1.5 | |

Skaters who take more penalties score fewer goals than their goal rate alone predicts. The mean shift is 0.22 points. This is a role marker (fourth-line and defensive players), CLA-433 found Kalshi already prices the same flag, and the leg class is barred. Log only.

### 5.7 Side finding: de-vig method on alternate tail lines

Not a penalty result. It came out of 5.5, where the price sat below the hit rate on every leg.

| Reading of the favourite side | Mean p | Hit 88.91% minus p (SE) |
|---|---:|---:|
| Proportional no-vig | 87.01% | +1.90 (0.25) |
| Power-method no-vig | 90.62% | −1.71 (0.25) |
| Raw price with vig | 92.05% | −3.14 (0.25) |

16,242 event-legs priced 0.80–0.985. The proportional gap is +1.9, +1.6 and +2.6 points in the three seasons.

Walk-forward blend, weight fitted on 2024-25 only (the fit chose 0.5):

| Test season | n | Blend p | Hit | Gap (SE) | Brier vs proportional (z) | Brier vs power (z) | 90%+ legs: n, p, hit |
|---|---:|---:|---:|---:|---:|---:|---|
| 2025-26 | 7,007 | 89.00% | 88.88% | −0.12 (0.39) | −2.1 | −2.5 | 3,142, 92.9%, 93.3% |
| 2026-27 to Dec 14 | 2,766 | 89.02% | 89.84% | +0.82 (0.51) | −3.3 | −0.3 | 1,251, 92.7%, 93.8% |

What this means: where the pre-bet audit compares a Kalshi mid to a sportsbook alternate line, proportional de-vig makes a fair tail NO leg look about 2 points overpriced. Limits: sportsbook prices only, a median of two books with both sides quoted, and the blend weight is not pinned down (2026-27 cannot separate the blend from pure power). This needs Maya's audit and its own forward test before anyone uses it. It changes no leg probability today, because the mid remains the leg probability on Kalshi.

## 6. Audit of the earlier Python ports

| Port | Earlier status | Run here |
|---|---|---|
| `CLA-244_scripts/penalty_draw_rate.py --selftest` | Never executed | PASS on all six stages |
| `CLA-244_scripts/test_penalty_draw_rate.py` | Never executed | 24 of 24 tests pass |
| `CLA-339_scripts/test_cla339_penalty_draw_leg_rules.py` | Never executed | 10 of 10 tests pass |

Run with `python3 -B`, so no file was written into those folders. The CLA-154 shadow script and the CLA-618 live gate were not run.

## 7. Verdict by leg class

| Leg class | Evidence in this pass | Verdict |
|---|---|---|
| 90%+ legs in general | 22 classes vs model, 12 vs price, none better | Reject |
| Protected star floors (YES) | Star 1+ point and shot floors worse with features; no NHL Protected series | Reject |
| NO ceilings | Star NO 2+ and 3+ points worse (z +3.1, +1.0); class barred anyway | Reject |
| Tail-total boosters | NO Over 9.5: null vs model and vs price; no gain even with perfect foresight | Reject |
| Spread boosters | NO by 3+ / 4+: worse vs model, null vs price | Reject |
| Dabble 16-leg accuracy | Mid-scorer analog worse (z +1.9) | Reject |
| Combo multiplier efficiency | Top-N 90%+ hit rate unchanged on the large classes (largest change −0.13 points); small classes move both ways | No effect |
| Pre-bet audit | No field to add | Print nothing |
| Post-mortem audit | Realised count explains misses (5.4) | Keep the zero-dollar tags from CLA-433 |

**Proposals for Blaine (nothing changes without a yes):**

1. Close catalog row NHL-06. Queue no further pregame, steam, injury or live brief on it.
2. End the CLA-244 `PP_CHANCES_HIGH` shadow flag now instead of waiting for its 30-date check. Sixteen seasons answer the question that 30 dates could not.
3. Send the de-vig lead (5.7) to Maya as its own brief.

## 8. Prototype, shadow schema and promotion criteria

**Prototype (executed).** `CLA-920_scripts/wf920.py` builds the as-of state and the fitted forecast; `wf920b.py` runs the price-controlled, foresight and penalty-minute tests; `wf920c.py` runs the de-vig check and writes shadow rows.

```
for date in sorted(dates):                      # strictly earlier games only
    lo = mean(last 600 team-game drawn counts)
    for game on date:
        dr, tk  = (season_sum + 10*lo) / (games + 10)   # own and opponent
        xo      = dr_T * tk_O / lo
        m2      = beta_S . [dr_T, tk_O, tk_T, dr_O, home, lo, ly_dr_T, ly_tk_O, ew_dr_T, ew_tk_O, gd_T, gd_O, b2b]
        emit row(action="LOG_ONLY", prob_adjustment=0.0, stake_change_usd=0.0)
    update state with the date's results        # after every game of the date is scored
# beta_S: least squares refit before each season on all earlier seasons
```

**Shadow row** (`shadow920_2026-12-26.jsonl`, 11 games, schema `cla920.nhl06.v1`):

| Field | Meaning |
|---|---|
| `slate_date`, `gid`, `home`, `away`, `asof_cutoff` | Game and the last date the state has seen |
| `league_level_pen_per_team_game` | `lo` |
| `home_draw_idx`, `home_take_idx`, `away_draw_idx`, `away_take_idx` | Shrunk rates over `lo` |
| `xo_home`, `xo_away`, `m2_home`, `m2_away` | CLA-154 index and fitted forecast |
| `whistle_idx`, `chance_edge_idx` | Game-level indices |
| `eligible` | Both teams 10+ games |
| `prob_adjustment` = 0.0, `gate_effect` = "NONE", `action` = "LOG_ONLY", `stake_change_usd` = 0.0 | Fixed |
| `postmortem.drawn_home`, `postmortem.drawn_away` | Filled after the game only |

**Promotion criteria (unchanged, restated for any reopening).** A penalty feature may be proposed only if, on single contracts with real fees and against the Kalshi mid: forward t ≥ 3.0, at least 60 slate dates, the same sign in both halves, a mean shift of at least 1 point on flagged legs, and one untouched holdout. Every tested version goes in the multiple-testing ledger. **Kill criteria:** already met. A reopening needs a new information source (a timestamped pregame lineup feed or an in-game prop tape at 60-second refresh), not more history.

## 9. Multiple-testing ledger for this brief

| Block | Tests | Better at z ≤ −3 | Worse at z ≥ +2 |
|---|---:|---:|---:|
| Game and team legs vs model (5.2) | 13 | 0 | 3 (two more at +1.96 and +1.98) |
| Skater legs vs model (5.3) | 9 | 0 | 2 |
| Price-controlled (5.5) | 12 | 0 | 0 on the slope |
| Player penalty minutes (5.6) | 9 | 1 (z −3.4, model baseline only) | 1 |
| De-vig blend (5.7) | 1 | forward z −2.1 and −3.3 vs proportional | |
| Total | 44 | | |

The foresight runs (5.4) use realised data and are descriptive; they are not counted.

## 10. Limits and what was not verified

- MoneyPuck's penalty count includes coincidental, fighting and misconduct penalties. The official-chance check exists for 2023-24 onward only.
- Player draw rates (`drawnByPlayerId`) exist for 2026-27 only, so the CLA-244 player draw model was not extended. The multi-season player test uses team indices and the skater's own penalty minutes.
- No multi-season Kalshi prices exist. Section 5.5 uses sportsbook alternate lines; coverage ends December 14, 2026. 166 of 3,244 odds events did not join to a regular-season game (not investigated; playoffs are excluded by design).
- The CLA-154 and CLA-244 leg extracts (`kl154.jsonl`, `stage_b_asof.jsonl`, `pen.jsonl`) are no longer on disk, so the real Kalshi leg panels were not re-scored with `m2`.
- Decile and quintile cuts in the flag cells use the pooled test distribution of the feature (no outcomes).
- Relocated teams (Arizona to Utah) start with a league prior. Season 2010-11 is burn-in only.
- Compute was light (under 1 GB of memory, about one minute of CPU per script), so it ran on the box and nothing was offloaded. The first run of `wf920b.py` was killed under memory pressure from other jobs and was rerun in two steps. A full rerun of `wf920.py` with its final code reproduced 21 of 22 result lines exactly and the last to within 0.01 of z.

## 11. Files

All in `research/claude_architect/reports/CLA-920_scripts/`.

| File | Content |
|---|---|
| `wf920.py`, `wf920b.py`, `wf920c.py` | Scripts (executed) |
| `res920_A.json` | Forecast ceiling, reliability, terciles |
| `res920_B.json`, `res920_C.json` | Game/team and skater legs: Brier, buckets, flag cells, selection test |
| `res920_D.json`, `res920_E.json` | Perfect foresight; player penalty minutes |
| `res920_F.json` | Price-controlled test on closing alternate lines |
| `res920_G.json` | De-vig calibration and blend walk-forward |
| `team_asof920.parquet` | 39,526 team-game as-of rows with `xo` and `m2` (through Dec 26, 2026) |
| `shadow920_2026-12-26.jsonl` | Sample LOG_ONLY shadow rows |
| `run920*.log` | Run logs |
