# CLA-166: Walk-forward validation — pitch-type chase vs opponent O-swing % (MLB-02)

## Executive summary

- **Verdict: REJECT** as a selector, tilt or veto for 90%+ legs, protected floors, NO ceilings and tail-total boosters. One narrow item goes to shadow: pitcher **walks** ladders.
- Pitch type, count and per-batter chase exist on disk for one day only (2025-07-04). What could be tested over four seasons is the aggregate version: the chase a starter induces against the chase the opposing team gives, rebuilt from pitcher-game counts with an identity twin (pitcher-game correlation with truth 0.90, team-game 0.94 on the one pitch-level day).
- Test: 19,171 starts 2023–2026, test seasons 2024, 2025, 2026 (14,389 starts), strictly prior-date features, seven nested models, 504,000 rung rows, plus 28,034 real 2026 Kalshi strikeout legs with pre-game quotes.
- Adding chase (main effects and the pitcher × opponent product) made Brier **worse** on strikeouts (+1.8e-4, z 5.1), outs, hits allowed and earned runs. Hit rates of 90%+ legs did not move: strikeout floors 94.11% before, 94.07–94.12% after; NO ceilings 97.31% before, 97.28–97.30% after.
- On real Kalshi legs the chase slope against the mid is zero or wrong-signed. YES floors in the top chase-match third hit 91.7% against a 92.7c ask; the bottom third hit 93.7% against 92.4c.
- Right-tail strikeout games do become more frequent as chase match rises (8+ strikeouts: 10.0% in the lowest fifth, 17.8% in the highest), but the strikeout-rate baseline already predicts it (10.3% and 18.7%).
- Tail totals: no Brier gain over the closing-line model on four tail legs (3,967 test games).
- Walks are the exception: on top of zone, swing and whiff rates the chase twin cut walk-ladder Brier by 3.4e-4 (z −4.0), same sign in all three test seasons. It did not change the 23,012 NO walk ceilings (95.79% to 95.86%).
- Trap found: the twin's league level jumps in 2026 (32.7% against 28.6–29.7%) because the called-strike pattern changed. Uncentred, 86% of 2026 legs land in the "high chase" third. All headline numbers use as-of season centring.

Labels used below: **[V]** verified by a run in this session, **[H]** hypothesis or reading, **[U]** could not verify.

---

## 1. What is on disk, and what is not

| Need for MLB-02 (catalog row, `research/discovery/niche_micro_stats_catalog.md:98`) | On disk | Source |
|---|---|---|
| Pitch-level rows with `pitch_type`, `zone`, `balls`, `strikes` | One day, 4,424 pitches (2025-07-04) | `research/mlb_specialist/samples/sc.csv` |
| Pitcher-game counts 2023–2026 | Yes, 82,990 regular-season rows. No pitch type, no out-of-zone swing column | `research/freebuff_runs/fbq529_work/sc_agg/pg_*.parquet`, built by `fetch_statcast_agg.py:35-40,53-54` |
| Batter-game counts | Pitches, PA, K, whiff, swing by pitcher hand only. No zone | same script, line 57 |
| Specialist aggregates with `oswing` | Not on disk (`research/mlb_specialist/data/sc_agg` is empty); the script keeps `oswing` per pitcher but no pitch type per zone (`scripts/agg_statcast.py:17,33`) | [V] |
| Starter box lines, lineups, plate umpire | Yes | `fbq529_work/box_starters_*.parquet`, `games_*.parquet` |
| Real Kalshi strikeout quotes | Yes, 31,815 ticker rows for 2026 with pre-game bid and ask | `fbq529_work/kalshi_k_quotes.parquet` |
| MLB closing totals | 2023 to Aug 2025, cleaned | `research/claude_architect/reports/CLA-121_scripts/feat.jsonl` |

Consequence: the **pitch-type**, **count-standardised** and **lineup-weighted** parts of MLB-02 cannot be walk-forward tested from this box. CLA-070 §4.2 measured them on the one day (chase 22% on four-seamers to 35% on sliders; two strikes add 18 points). This brief tests the part that can be rebuilt for four seasons: pitcher-level induced chase against opponent team chase.

Python with pandas and scikit-learn ran in this session, so the zstd parquet files were readable. No database was opened. No network call was made.

## 2. The chase twin

### 2.1 Identity

The aggregates hold, per pitcher-game: `swing`, `iz_pitch`, `oz_pitch`, `iz_called`, `oz_called`. Out-of-zone swings are missing. They follow from one assumption:

```
in-zone takes        = iz_called / r            r = share of in-zone takes called strikes
in-zone swings       = iz_pitch − iz_called / r
out-of-zone swings   = swing − in-zone swings   (twin, "osw_hat")
chase                = osw_hat / oz_pitch
```

`r = 0.8670` from the pitch-level day: 665 called strikes and 102 called balls on 767 in-zone takes [V]. Game-level values are not clipped, so sums stay unbiased.

### 2.2 Check against truth (one day) [V]

| Unit | n | Correlation of counts | Correlation of rates | RMSE of rate | SD of true rate |
|---|---|---|---|---|---|
| Pitcher-game, 30+ out-of-zone pitches | 28 | 0.899 | 0.897 | 3.6 pts | 7.0 pts |
| Pitcher-game, all | 121 | 0.983 | 0.887 | 8.8 pts | 16.8 pts |
| Team batting game | 30 | 0.950 | 0.941 | 2.0 pts | 6.1 pts |

League chase on the day is 611 / 2,127 = 28.73%; the twin matches exactly because `r` comes from the same day. One day cannot show whether some pitchers carry a persistent bias (edge-of-zone pitchers get more in-zone balls) [U].

### 2.3 Team mapping

Relievers have no team in the aggregates. Each pitcher-game is assigned to whichever of the two clubs appears more often in his six neighbouring appearances on each side. On the 19,248 rows where the side is known (starters) the rule agrees 99.85% of the time; 0.26% of all pitches stay unassigned and are dropped from team sums [V].

### 2.4 The 2026 level shift (trap) [V]

| Season | League twin chase | Zone share | In-zone called share | Out-of-zone called rate |
|---|---|---|---|---|
| 2023 | 29.7% | 48.8% | 0.293 | 4.03% |
| 2024 | 29.5% | 49.3% | 0.288 | 4.22% |
| 2025 | 28.6% | 50.4% | 0.290 | 3.25% |
| 2026 | 32.7% | 47.3% | 0.310 | 2.83% |

Three independent ratios move together in 2026, so the called-strike pattern changed and a fixed `r` overstates 2026 chase. Moving `r` by ±0.04 moves the league level by ∓1.5 points. The cause (a rule or zone-definition change) is not verified here [U].

Effect on features: raw 2026 feature means were +0.075 (pitcher) and +0.087 (opponent) logit against about zero before. With cut points from 2023–2025, 24,212 of 28,034 Kalshi legs fell in the top third. Fix used for every headline number: subtract the as-of mean of the feature over all starts earlier in the same season (60 pseudo-starts at zero). Residual 2026 means: +0.030 and +0.037. The uncentred pass is kept as a sensitivity (`results.json`); its conclusions are the same.

### 2.5 What the twin measures [V]

| Quantity | Value |
|---|---|
| Pitcher season-to-season correlation (338 pairs, 600+ out-of-zone pitches) | chase twin 0.30; strikeout rate 0.72 |
| Team season-to-season correlation (90 pairs) | chase twin 0.30; strikeout rate 0.61 |
| SD across pitcher-seasons / team-seasons | 3.4 pts / 2.4 pts |
| Pitcher chase vs own K rate, whiff rate, zone rate | 0.40, 0.37, −0.22 |
| Opponent chase vs team swing rate, walk rate, K rate, whiff rate | 0.70, −0.58, −0.06, 0.07 |

Reading [H]: a team that chases is mostly a team that swings and does not walk. It is almost unrelated to how often the team strikes out, which explains why "chase pitcher against chasing lineup" does not move strikeout legs. The low persistence is partly twin noise and partly the 2026 shift.

## 3. Feature definitions (exact)

All counts are sums over games on **earlier dates** only. Prior seasons are carried with weights 0.5 and 0.25 for pitchers, 0.35 for teams. Shrink targets use the previous season's league rate.

```
shr(x, n; q, m)  = (x + m·q) / (n + m)
dev(x, n; q, m)  = logit(shr) − logit(q)

f_pch  = dev(osw_hat_p, oz_pitch_p; q_chase, 400)      # chase the starter induces
f_och  = dev(osw_hat_o, oz_pitch_o; q_chase, 1500)     # chase the opposing team gives (all pitchers faced)
f_och_h = same, restricted to pitchers of the starter's hand
f_pch, f_och  -= as-of season mean over earlier starts  # centring, §2.4
f_x    = f_pch × f_och                                 # match term
ch_sum = f_pch + f_och                                 # bucket key ("chase match")
```

Baselines:

- **B0** (box only): pitcher K rate (m 150 PA), pitcher walk rate (200), expected batters faced (mean of earlier starts, 4 pseudo-starts at 22.5), opponent K rate (600), opponent walk rate (600), home.
- **B1** = B0 + pitcher whiff per swing (300), pitcher zone rate (500), opponent whiff per swing (1500), opponent swing rate (3000).

Arms: B0C (B0 + `f_pch`, `f_och`), B0CI (+ `f_x`), B1C, B1CI, B0CIh (opponent chase by hand).

Model: one logistic regression per rung per fold, features standardised on the training seasons. Folds: train 2023 → test 2024; train 2023–24 → test 2025; train 2023–25 → test 2026. Standard errors are clustered by date. Bucket cut points come from the training seasons only.

Legs: a **floor** is YES at a rung the baseline rates 0.90 or higher; a **ceiling** is NO at a rung the baseline rates 0.10 or lower.

## 4. Results on outcome ladders [V]

Positive ΔBrier means the arm is worse than its baseline. Units are 1e-4.

### 4.1 All rungs

| Market (rung rows) | B0C − B0 | B0CI − B0 | B1 − B0 | B1C − B1 | B1CI − B1 |
|---|---|---|---|---|---|
| Strikeouts 2+…12+ (158,279) | +1.57 (z 5.1) | +1.83 (z 5.1) | −1.61 (z −2.4) | +1.03 (z 3.0) | +1.36 (z 3.4) |
| Outs 9+…21+ (71,945) | — | +1.14 (z 2.7) | — | — | +0.12 (z 0.3) |
| Walks 1+…5+ (71,945) | +0.29 (z 0.5) | +0.50 (z 0.8) | −0.76 (z −0.8) | **−3.40 (z −4.0)** | **−3.21 (z −3.8)** |
| Hits allowed 2+…9+ (115,112) | — | +1.34 (z 2.4) | — | — | +1.34 (z 3.6) |
| Earned runs 1+…6+ (86,334) | — | +0.23 (z 0.4) | — | — | +0.59 (z 1.5) |

By test season, B0CI − B0 on strikeouts: 2024 +4.33 (z 4.6), 2025 +0.35 (z 1.2), 2026 +0.81 (z 2.2). Never better.
By test season, B1CI − B1 on walks: 2024 −2.48 (z −1.7), 2025 −4.10 (z −3.1), 2026 −3.05 (z −1.9). Better every year.
Outs flips sign by year (2024 +3.00, 2025 −1.64, 2026 +2.07), so no stable effect.

Whiff, zone and swing rates (B1) help strikeouts. Chase on top of them does not.

### 4.2 90%+ legs: realised hit rate and calibration

Own selection = legs each model itself rates 90%+. Equal count = each model's N most confident legs, N fixed at the B0 count.

| Leg class | Model | n | Predicted | Hit | Equal-count hit |
|---|---|---|---|---|---|
| Strikeout YES floors | B0 | 14,101 | 93.92% | 94.11% | 94.11% |
| | B0CI | 14,055 | 93.91% | 94.12% | 94.07% |
| | B1 | 13,955 | 93.92% | 94.23% | 94.16% |
| | B1CI | 13,971 | 93.94% | 94.17% | 94.10% |
| Strikeout NO ceilings | B0 | 60,518 | 96.99% | 97.31% | 97.31% |
| | B0CI | 60,635 | 97.01% | 97.28% | 97.30% |
| | B1 | 61,422 | 97.05% | 97.18% | 97.28% |
| | B1CI | 61,663 | 97.06% | 97.15% | 97.26% |
| Outs YES floors | B0 / B0CI | 16,733 / 16,759 | 94.66 / 94.68% | 94.77 / 94.78% | 94.77 / 94.80% |
| Outs NO ceilings | B0 / B0CI | 7,450 / 7,161 | 93.61 / 93.63% | 93.70 / 93.95% | 93.70 / 93.76% |
| Hits-allowed YES floors | B0 / B0CI | 16,982 / 17,351 | 94.37 / 94.43% | 94.26 / 94.16% | 94.26 / 94.24% |
| Hits-allowed NO ceilings | B0 / B0CI | 17,168 / 16,729 | 93.64 / 93.63% | 94.23 / 94.22% | 94.23 / 94.15% |
| Earned-run NO ceilings | B0 / B0CI | 10,846 / 10,799 | 92.22 / 92.26% | 93.24 / 93.06% | 93.24 / 93.05% |
| Walk NO ceilings | B1 / B1C / B1CI | 23,012 (equal count) | — | — | 95.79 / 95.86 / 95.88% |
| Walk YES floors (1+ walks) | B1 / B1C / B1CI | 552 (equal count) | — | — | 88.2 / 91.1 / 91.3% |

Brier on the B0 lock set: strikeout floors B0CI +0.48 (z 2.3), ceilings +0.33 (z 3.6). Both worse.

The largest equal-count change in a class with thousands of legs is 0.09 point. The standard error of a hit rate at n = 14,101 is 0.2 point. The 552 walk floors moved 2.9 points on about 16 changed outcomes, which is not a result yet.

### 4.3 Bucket tables: strikeout legs on the B0 lock set

Residual = hit − predicted, in points.

**YES floors by fifth of chase match (`ch_sum`), low to high**

| Fifth | n | Predicted | Hit | Residual (z) |
|---|---|---|---|---|
| 1 | 1,642 | 93.2% | 93.8% | +0.7 (1.0) |
| 2 | 2,461 | 93.6% | 93.6% | −0.1 (−0.1) |
| 3 | 2,448 | 93.7% | 93.7% | −0.1 (−0.1) |
| 4 | 3,080 | 93.9% | 94.0% | +0.1 (0.2) |
| 5 | 4,470 | 94.4% | 94.8% | +0.4 (1.1) |

**YES floors by opponent chase third**: low 3,992 legs 94.8% (+0.8, z 2.2); middle 5,040 legs 93.9% (0.0); high 5,069 legs 93.7% (−0.1). The only lean is toward **low**-chase opponents, the reverse of the hypothesis.

**YES floors, 3 × 3 cells (pitcher third × opponent third)**: high pitcher × low opponent 1,931 legs 95.8% vs 94.5% (+1.3, z 2.4); high × high 2,817 legs 94.1% vs 94.3% (−0.1); low × high 996 legs 92.0% vs 93.0% (−1.0, z −1.1). One cell of nine above z 2, in the unpredicted direction.

**NO ceilings by fifth of chase match**: residuals +0.1, +0.3, +0.5 (z 2.5), +0.2, +0.5 (z 2.7) on 11,341 to 13,054 legs each. No slope. High × high cell: 8,712 legs, 97.5% vs 96.8% (+0.7, z 2.7). A "blow-up veto" for chase-match starts would have removed legs that hit more often than predicted.

**Protected star floors** (starter K rate in the training top quarter, strikeout YES floors): B0 6,142 legs, predicted 94.60%, hit 95.41%; B0CI 6,144 legs, hit 95.52%. By opponent chase third: low 1,678 legs 96.1%; middle 2,126 legs 95.2%; high 2,338 legs 95.1%. Star floors are no safer against chasing teams.

### 4.4 Right-tail breakouts

YES rate at high strikeout rungs by fifth of chase match (2024–2026, 14,389 starts):

| Rung | Fifth 1 | Fifth 2 | Fifth 3 | Fifth 4 | Fifth 5 | B0CI − B0 |
|---|---|---|---|---|---|---|
| 8+ realised | 10.0% | 13.3% | 12.4% | 15.0% | 17.8% | +1.79 (z 2.6) |
| 8+ B0 predicted | 10.3% | 13.0% | 13.8% | 14.8% | 18.7% | |
| 9+ realised | 4.7% | 7.0% | 7.3% | 8.5% | 10.5% | +1.26 (z 1.9) |
| 9+ B0 predicted | 5.5% | 7.2% | 7.7% | 8.5% | 11.2% | |
| 10+ realised | 2.6% | 2.9% | 3.4% | 4.6% | 5.3% | +0.37 (z 1.1) |
| 10+ B0 predicted | 2.8% | 3.7% | 3.9% | 4.3% | 5.8% | |

The raw gradient is real and fully explained by the starter's strikeout rate. In the top fifth the baseline is slightly too high, not too low. No breakout tilt.

## 5. Real Kalshi strikeout legs, 2026 [V]

31,815 quote rows; 31,310 matched to a starter by game and name; 28,034 kept (bid and ask present, width 5c or less, quote stamped before first pitch). 184 dates, 2026-03-25 to 2026-09-27. Cut points from 2023–2025.

| Class | Group | n | Ask | Mid | Hit | Hit − mid (z) |
|---|---|---|---|---|---|---|
| YES floors (ask 90c+) | all | 2,072 | 92.6 | 91.5 | 92.1% | +0.7 (1.1) |
| | chase match low | 239 | 92.4 | 91.3 | 93.7% | +2.5 (1.6) |
| | middle | 513 | 92.6 | 91.4 | 92.6% | +1.2 (1.1) |
| | high | 1,320 | 92.7 | 91.5 | 91.7% | +0.1 (0.2) |
| | opponent chase low / mid / high | 345 / 559 / 1,168 | 92.7 / 92.8 / 92.5 | | 93.9 / 92.1 / 91.6% | +2.4 / +0.6 / +0.2 |
| NO ceilings (NO ask 90c+) | all | 5,552 | 94.2 | 93.2 | 92.1% | −1.0 (−2.4) |
| | chase match low | 718 | 94.4 | 93.3 | 92.9% | −0.4 (−0.4) |
| | middle | 1,500 | 94.2 | 93.1 | 91.5% | −1.6 (−1.9) |
| | high | 3,334 | 94.2 | 93.2 | 92.3% | −0.9 (−1.6) |

Logistic slope of the outcome on each feature with the mid as offset (per SD, date-clustered):

| Set | `f_pch` | `f_och` | `f_x` | `ch_sum` |
|---|---|---|---|---|
| All 28,034 legs | −0.015 (SE 0.028) | −0.033 (0.031) | +0.009 (0.030) | −0.031 (0.029) |
| YES floors | −0.083 (0.077) | −0.079 (0.083) | −0.027 (0.076) | −0.113 (0.080) |
| NO ceilings | +0.002 (0.062) | −0.023 (0.068) | +0.017 (0.058) | −0.011 (0.063) |

Within-2026 walk-forward (fit on Mar 25–Jun 24, score 15,284 legs from Jun 25): mid plus the three chase terms is worse than the mid by 6.65e-4 Brier (SE 3.42) overall and by 2.84e-4 (SE 1.33) on 1,202 floors; on 2,809 ceilings the change is −0.06e-4 (SE 1.26).

Model against market on 27,933 legs: Brier mid 0.16167, B0 0.16790, B0CI 0.16800, B1 0.16758, B1CI 0.16777. The mid beats every model; each chase arm is worse than its base.

Two things already known and seen again: NO ceilings hit about 2 points below the NO ask (9+ rung: 1,429 legs, 90.8% against 94.4c), and YES floors hit about half a point below the ask. Chase does not explain or sort either gap.

## 6. Tail totals [V]

Games with a clean close and both starters in the table: 6,306 (2023–2025). Test games: 3,967 (2024 and 2025). Market model M = closing total, no-vig over price, whole-number flag. Chase inputs: sum over both sides of `ch_sum` and of `f_x`.

| Leg | Hit rate | M+chase − M | Low / mid / high chase third: hit (market-model predicted) |
|---|---|---|---|
| NO Over, 5.5+ above close | 88.83% | +0.47 (z 0.5) | 87.8 (87.9) / 89.2 (88.1) / 89.8 (88.2) |
| NO Over, 7.5+ above close | 93.65% | −0.21 (z −1.4) | 92.8 (93.8) / 93.3 (94.0) / 95.4 (94.2) |
| YES Over, 4.5+ below close | 90.27% | +1.19 (z 1.7) | 89.1 (89.5) / 90.7 (89.9) / 91.4 (90.1) |
| YES Over, 5.5+ below close | 95.29% | +1.45 (z 2.5) | 94.9 (94.4) / 95.6 (94.7) / 95.4 (94.8) |

In the top chase third both NO Over legs hit 1.2 to 1.7 points above the market model (z 1.7 and 1.8, 1,044 games). Twelve cells were read and none clears z 2, and the fitted model gains nothing. Not a booster input. It can ride as a shadow tag at no cost.

## 7. Impact on the brief's priorities

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES) | Star strikeout floors 95.41% before, 95.52% after; no safer against chasing teams | No change |
| Right-tail breakouts | Gradient exists, baseline already prices it | No tilt |
| NO ceilings | 97.31% to 97.28%; chase-match cell hits above prediction | No veto |
| Tail-total and spread boosters | No Brier gain over the close | No input; shadow tag only |
| Dabble 16-leg accuracy | Per-leg change within ±0.05 point. At 94% per leg a 16-leg slip survives 37.2%; ±0.05 point per leg moves that by ±0.3 point | No change |
| Combo multiplier efficiency | No leg-probability gain, so no multiplier gain | No change |
| Pre-bet / post-mortem audit | Useful as a descriptive tag for walks only | Shadow |

Standing rules are unaffected: Protected Picks stay on, *PROT stays on every YES player prop, Dabble slips stay at 16 legs, and a capped ceiling rung is replaced by a different player.

## 8. Shadow specification (walks only, plus a free tag)

### 8.1 Prototype

```python
# inputs: pitcher-game counts strictly before the game date (swing, iz_pitch, iz_called, oz_pitch, pitches, pa, bb)
R_IZ = 0.867                     # re-estimate each season from any pitch-level sample; see 8.3

def osw_hat(swing, iz_pitch, iz_called, r=R_IZ):
    return swing - (iz_pitch - iz_called / r)

def dev(x, n, q, m):
    p = min(max((x + m * q) / (n + m), 0.005), 0.995)
    return logit(p) - logit(q)

f_pch = dev(sum_osw_p, sum_oz_p, q_chase_prev_season, 400) - season_mean_to_date_p
f_och = dev(sum_osw_o, sum_oz_o, q_chase_prev_season, 1500) - season_mean_to_date_o
ch_sum, f_x = f_pch + f_och, f_pch * f_och

# walks arm only: p_walk_rung = logistic(B1 features + f_pch + f_och), refit each season on all earlier seasons
```

Working code: `CLA-166_scripts/cla166_wf.py` (run with the argument `centre`), executed in this session.

### 8.2 Shadow-output schema (one row per starter per slate)

| Field | Type | Note |
|---|---|---|
| `game_pk`, `pitcher_id`, `opp_team_id`, `asof_ts` | int, int, int, ISO time | `asof_ts` before first pitch |
| `oz_pitch_p`, `oz_pitch_o` | float | weighted prior out-of-zone pitches (sample size) |
| `chase_p`, `chase_o` | float | shrunk twin rates |
| `f_pch`, `f_och`, `f_x`, `ch_sum` | float | centred logit deviations |
| `r_iz_used`, `season_centre_p`, `season_centre_o` | float | audit of the level correction |
| `p_bb_rung_base`, `p_bb_rung_chase` | object | walk rung probabilities under B1 and B1C |
| `ch_third` | 0/1/2 | tag only; never gates a leg |
| `source` | string | `twin_v1` now; `pitch_level_v1` when real data lands |

No field is read by any gate, placer or builder.

### 8.3 Promotion criteria

Walks arm, all required:
1. A real priced walks market joined (Kalshi or Dabble pitcher walks); none was verified on disk in this session [U].
2. 150+ slate dates and 1,500+ priced legs at 90c+ with quote width under 5c.
3. Offset slope against the mid positive with z of 2.5 or more, same sign in both halves of the sample.
4. Hit rate of the selected 90%+ legs at least 1.0 point above the unselected ones at the same ask, date-clustered z of 2 or more.
5. `r_iz_used` re-estimated for the season in play, with the league twin level within 1 point of a pitch-level reference.

Pass probability if the true effect is zero: about 0.6% for criterion 3 alone (one-sided z 2.5), lower jointly.

Strikeout, outs, hits, earned-run and total legs: no promotion path for the twin. Reopen only with pitch-level data (pitch type, zone, count, batter) for 2023–2026 on disk. Then build the count-standardised, lineup-weighted feature from CLA-070 §6.2 and require strikeout Brier −1.0e-4 or better against B1 in every test season, floor and ceiling hit rates not lower, and a non-negative offset slope on Kalshi legs.

## 9. Limits and what was not verified

- **Pitch type, count state and per-batter chase were not tested.** The twin is pitcher-level and team-level. A null here bounds the aggregate version; the full MLB-02 feature could still carry signal the aggregate washes out [H].
- The twin rests on one day for `r` and for its truth check. The 2026 shift shows `r` is not constant across seasons.
- Lineup strength is the team's season-to-date average, not the posted lineup.
- Rows are actual starters; openers and bulk pitchers are included as they occurred.
- Kalshi prices are the pre-game candle fields in the quotes file; depth and fill size are unknown.
- Model coefficients by fold are saved (`wf_coefs_c.jsonl`) but were not inspected.
- Tail totals stop in August 2025; no 2026 closes are on disk.
- A memory note for later sessions could not be saved: the folder guard allows writes only under `research/claude_architect/reports`.

## Appendix: files

All under `research/claude_architect/reports/CLA-166_scripts/`.

| File | Content |
|---|---|
| `cla166_wf.py` | Twin, team mapping, as-of features, walk-forward ladders, Kalshi join. Argument `centre` writes the `_c` files |
| `cla166_totals.py` | Tail-total check against the CLA-121 game table |
| `show.py`, `show_c.txt` | Table printer and its output for the centred pass |
| `results_c.json`, `results.json`, `results_totals.json` | All numbers in this report (centred, uncentred, totals) |
| `starts_feat_c.parquet` | 19,171 starts with as-of features and outcomes |
| `wf_rows_c.parquet` | Rung-level walk-forward predictions for seven models |
| `kalshi_k_legs_2026_c.parquet` | 28,034 real strikeout legs with quotes, result, features, model probabilities |
| `wf_coefs_c.jsonl` | Standardised coefficients by fold and rung |
