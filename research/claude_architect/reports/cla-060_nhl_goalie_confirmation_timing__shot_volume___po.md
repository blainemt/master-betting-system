# CLA-060: NHL goalie-confirmation timing, shot volume and power-play correlation for safe skater legs

- **Author:** Claude Architect (Worker 3). **Date:** 2026-12-26 PT. **Type:** research and specification only.
- **Nothing was changed outside `research/claude_architect/reports/`.** No SQLite database was opened, no production file was edited, no daemon was touched, no bet was placed, nothing was pushed.
- **Labels:** **[M]** measured in this session from local files; **[R]** read from an existing repo artifact; **[D]** arithmetic on measured values; **[H]** proposal, not tested forward.
- **Tooling limit:** Python and DuckDB were refused in this session, so every number was computed with inline `jq`. The odds parquet under `data/odds_api_historical/` is zstd-compressed and could not be read, so **no sportsbook line enters this report**; prices are Kalshi quotes from the forward tracker. The gzip DailyFaceoff team pages (`data/raw/lineups/dailyfaceoff/*/*.html.gz`) and the goalie pre-tip store (`data/nhl_goalie_pretip.sqlite3`) were also out of reach.
- **Code references** are to `research/live_snipe/preplacement_gate.py` at 3,975 lines (last commit `c1f2c529b`, BP-87).

## 0. Verdict

1. **Waiting matters, but because of price, not goalies.** On 876 NO 2+ points legs quoted both early and late, the NO ask was 3.5 ± 0.4 points lower in the last three hours than six or more hours out. The expected goalie-related cost of placing early is about 0.1 to 0.2 points per leg. **[M]**
2. **Near puck drop the DailyFaceoff label is reliable.** At about T-55 minutes, 59 of 60 named starters started: Confirmed 40 of 40, Likely 13 of 14, Unconfirmed 6 of 6. The one miss was a Likely goalie on a team playing a back-to-back. **[M]**
3. **Early projections change about one time in ten.** 6 of 60 team-sides changed their named goalie between the first snapshot of the day and T-55, and 3 of 22 projections for the Dec 26 slate changed between Dec 23 to 25 and game-day noon. **[M]**
4. **A goalie change moves a skater leg very little on average.** When a team's usual No.1 did not start, opposing top-tier skaters had 2+ points in 21.8% of games against 22.0% when he did (difference −0.5 ± 1.5 points). The average swap is worth 0.055 expected goals. **[M]**
5. **Goalie quality matters more than the starter/backup label.** Against the weakest 6% of starts by pre-game save quality, top-tier skaters reached 2+ points 5.8 ± 3.1 points more often than their own season rate, and 2.1 ± 1.1 points less often against the better half. **[M]**
6. **Teammates' big games cluster.** Two top-tier teammates both reach 2+ points 1.55 times as often as independence implies (phi 0.17 ± 0.03, Gaussian-copula rho about 0.28). For two skaters on the same power-play unit the rho is about 0.30. Opposing skaters are slightly negative (ratio 0.85, rho about −0.08). **[M]**
7. **For NO legs that clustering cuts both ways.** A same-team stack is more likely to hit in full than the product of its legs, and also more likely to miss twice. Which one matters depends on the ticket format (§6). **[D]**
8. **Power-play volume is the largest in-game driver and cannot be forecast.** Power-play-unit skaters reached 2+ points in 16% of games with two or fewer team power-play shots and 29% with six or more, yet a team's power-play shots correlate only 0.10 with its own average in other games. **[M]**
9. **The current gate is stricter than the evidence requires.** BP-85(b) needs both goalies Confirmed; only 16 of 38 games (42%) met that at T-55. That rule is the owner's instruction of Dec 26 and stays as is until the owner decides. §7 gives a measured alternative. **[M] [H]**
10. **Nothing here is an edge claim.** After the 3.5-point saving, late-priced NO 2+ legs returned +2.2 ± 1.7 points before fees on legs the model had already selected. That is not distinguishable from zero.

## 1. Data and method

### 1.1 Sources read

| Source | Content | Used for |
|---|---|---|
| `research/nhl/near_tip/nhl_near_tip_2026-12-{17,18,21,22,26}.json` | Goalie name, status, status timestamp, flips, per game at about T-55 | §2 |
| `research/nhl/pregame_*/dfo_*.html` (8 saved pages) | DailyFaceoff `__NEXT_DATA__` for Dec 9, 17 and 26 | §2.3 |
| `data/raw/nhl_box/*.json` | 482 box scores, Oct 16 to Dec 22, 2026 (481 usable) | §3, §5 |
| `research/nhl/goalie_features_cache/goalie_games_*.json` | 6,804 goalie game rows, three seasons | §2.4, §3 |
| `data/_guardian_paid_feeds/evolving_hockey/2026-12-26/` | Skater GAR, even-strength RAPM, goalie GAR | §3.1, §5.4 |
| `research/forward_tracker/log.jsonl`, `results.jsonl` | 11.6k Kalshi NHL points-leg quotes, Dec 3 to 26 | §4 |
| `research/loss_autopsy/legs_all.jsonl` | 1,815 graded placed NHL ticket-legs with placement lead | §4.4 |
| `research/nhl/oos_goalie_ptsno_2026-12-17/`, `oos_goalie_b2b_2026-12-24/` | Earlier leg-level goalie tests | §3.4 |

One box file (`2026020449`) has no skater rows and was dropped. 28 of 964 team-sides have no starter flag; the goalie with the most minutes was used there.

### 1.2 Definitions

- **Tiers.** Season points per game over the 2026-27 box sample, minimum 10 games. The tiers use the full sample, so they are in-sample labels.

| Tier | Points per game | Players | Skater-games | P(1+) | P(2+) | P(3+) |
|---|---|---:|---:|---:|---:|---:|
| A | 0.90 or more | 69 | 1,888 | 68.6% | 31.2% | 10.0% |
| B | 0.60 to 0.90 | 112 | 3,053 | 52.9% | 16.1% | 3.5% |
| C | 0.35 to 0.60 | 182 | 4,628 | 37.4% | 7.2% | 1.0% |
| D | under 0.35 | 312 | 7,177 | 19.4% | 2.0% | 0.15% |

- **Residual.** For a skater-game, the indicator (for example "2+ points") minus that skater's own season rate. Averaging residuals over a group removes player mix.
- **Pair statistics.** For two skaters in the same game with season rates r1 and r2: ratio = observed joint count / Σ r1·r2, and phi = (joint − Σ r1·r2) / Σ √(r1(1−r1)·r2(1−r2)).
- **Standard errors** are game-clustered: per-game sums are treated as the independent units. "± x" is one standard error unless a 95% interval is stated.
- **Rolling No.1.** The goalie with the most starts in the team's previous 10 games (at least 5 required). This uses only information available before the game.
- **Pre-game goalie quality.** Goals against per shot over all earlier games in the three-season log, shrunk toward the league rate with a 600-shot prior.

## 2. Confirmation status and timing

### 2.1 Accuracy of the label near puck drop [M]

The sidecar snapshots were taken 35 to 58 minutes before puck drop on the graded dates. Each named goalie was compared with the starter in the box score.

| Status at about T-55 | Sides | Named goalie started | Error rate, Wilson 95% |
|---|---:|---:|---|
| Confirmed | 40 | 40 | 0% to 8.8% |
| Likely | 14 | 13 | 1.3% to 31.5% |
| Unconfirmed | 6 | 6 | 0% to 39% |
| All | 60 | 59 | 0.3% to 8.9% |

- The miss: Dec 22, Toronto. Stolarz was Likely; Bobrovsky started. Toronto was on a back-to-back.
- Three of the six Unconfirmed sides were also on a back-to-back, and all six named goalies started.
- A separate page saved Dec 9 at 15:39 PT (21 to 171 minutes before the three games) had four Confirmed and two Likely; all six started.
- One apparent mismatch (Vancouver, Dec 21) was an accent difference in the name and was counted as correct.

### 2.2 When confirmations arrive [M]

For 76 team-sides (38 games, including the ungraded Dec 26 slate), the table shows how long before puck drop the status shown at T-55 had last been updated.

| Last status update before puck drop | Sides | Share |
|---|---:|---:|
| 6 hours or more (6 of these the day before) | 57 | 75% |
| 3 to 6 hours | 4 | 5% |
| 1 to 3 hours | 9 | 12% |
| No status by the T-55 snapshot | 6 | 8% |

- Final status mix: Confirmed 51 (67%), Likely 19 (25%), Unconfirmed 6 (8%).
- The median Confirmed status was posted 7.4 hours before puck drop, which is the morning skate for a 4 PM PT game.
- The timestamp is the last update, so an earlier Likely may have been overwritten by a later Confirmed. The table is a lower bound on how early the information existed.

### 2.3 How often earlier projections change [M]

| Comparison | Sides | Named goalie changed | Wilson 95% |
|---|---:|---:|---|
| First snapshot of the slate to T-55 (Dec 17 to 22) | 60 | 6 (10.0%) | 4.7% to 20.1% |
| Dec 23 to 25 projection to game-day noon (Dec 26 slate) | 22 | 3 (13.6%) | 4.7% to 33.3% |
| T-55 to actual starter | 60 | 1 (1.7%) | 0.3% to 8.9% |

- All six same-day changes replaced an Unconfirmed projection with a Confirmed goalie, and all six new goalies started.
- Four were detected four to five hours out. Two were detected at T-56 and T-57; the new status had been posted 71 minutes before puck drop in both.
- On Dec 9 one side changed twice in a day (San Jose: Askarov, then Nedeljkovic at 09:35, then Askarov, who started).
- The Dec 26 changes are not graded against starters because those games had not finished.
- The same-day count is what the sidecar logged between its successive snapshots. The time of each day's first snapshot is not stored in the files read, so "first snapshot" means the earliest one the sidecar compared against, not a fixed clock time.

### 2.4 How predictable is the starter with no goalie page [M]

5,968 team-games, 2024-25 to Dec 22, 2026.

| Situation | Team-games | Rolling No.1 started |
|---|---:|---:|
| All | 5,968 | 55.9% |
| No back-to-back | 4,100 | 62.1% |
| First game of a back-to-back | 929 | 55.0% |
| Second game of a back-to-back | 939 | 29.4% (26.6% to 32.4%) |

- The previous game's starter started again in 47.4% of games outside second legs and 7.2% on a second leg.
- Even when the No.1 had started 8 or more of the last 10, he started 72.9% with no back-to-back and 20.6% on a second leg.
- By season the overall rate was 58.2%, 54.1% and 54.6%.

So a model that assumes "the No.1 starts" is wrong about 44% of the time overall, 38% with no back-to-back, and about 70% on a second leg. The goalie page removes most of that: its early projection is wrong about 10% of the time and its T-55 label under 2%.

## 3. What a goalie change is worth to a skater leg

### 3.1 Goals [M]

| Measure | Value |
|---|---|
| Goals charged to goalies per team-game, rolling No.1 started (n = 3,335) | 2.823, save rate .8977 |
| Same, another goalie started (n = 2,633) | 2.923, save rate .8954 |
| Difference | +0.10 goals (standard error about 0.045 **[D]**) |
| Pre-game quality gap, actual starter minus rolling No.1, when they differ | +0.0020 goals per shot, SD 0.0085 |
| Same in goals at 27.5 shots | +0.055 on average, SD 0.23, mean absolute 0.19 **[D]** |
| 10th to 90th percentile of starter pre-game quality | 0.0917 to 0.1086 per shot, 0.46 goals per game **[D]** |

Evolving-Hockey season-to-date goalie GAR tells the same story with more noise: the team's leading goalie by minutes holds 61% of the ice time and is ahead of the rest by 0.33 goals per 60 minutes on average (SD across teams 0.70; ahead on 23 of 32 teams). That gap is in-sample and inflated, because the goalie who plays better gets more starts.

### 3.2 Skater outcomes by pre-game goalie context [M]

2026-27, 481 games. "Residual" is in probability points. A and B tiers are pooled as "top", C and D as "depth".

| Opposing starter | Tier | Skater-games | P(2+) | 2+ residual | P(1+) | 1+ residual | Team goals |
|---|---|---:|---:|---:|---:|---:|---:|
| Rolling No.1 | top | 2,672 | 21.97% | +0.23 ± 1.05 | 59.2% | +0.49 ± 1.12 | 3.28 |
| Not the No.1 | top | 2,269 | 21.77% | −0.27 ± 1.05 | 58.5% | −0.58 ± 1.28 | 3.27 |
| Rolling No.1 | depth | 6,414 | 4.07% | −0.07 ± 0.30 | 26.7% | +0.19 ± 0.75 | 3.15 |
| Not the No.1 | depth | 5,391 | 4.04% | +0.08 ± 0.31 | 26.2% | −0.23 ± 0.80 | 3.15 |
| Team on second leg of back-to-back | top | 679 | 21.80% | −0.45 ± 2.10 | 58.9% | +0.06 ± 2.25 | 3.37 |
| Pre-game quality: best 47% | top | 2,299 | 19.88% | −2.05 ± 1.07 | 57.8% | −1.15 ± 1.21 | 3.11 |
| Pre-game quality: middle 47% | top | 2,284 | 22.94% | +1.17 ± 1.06 | 59.5% | +0.80 ± 1.28 | 3.41 |
| Pre-game quality: worst 6% | top | 358 | 27.93% | +5.75 ± 3.06 | 61.7% | +2.30 ± 3.10 | 3.48 |
| Pre-game quality: best 47% | depth | 5,470 | 3.58% | −0.48 ± 0.30 | 25.6% | −0.77 ± 0.77 | 2.98 |
| Pre-game quality: middle 47% | depth | 5,472 | 4.62% | +0.56 ± 0.33 | 27.4% | +0.86 ± 0.83 | 3.30 |

- **The starter/backup label carries no measurable signal.** The top-tier 2+ difference is −0.5 ± 1.5 points.
- **Quality carries some.** Best half against middle: 3.2 ± 1.5 points for top-tier 2+ and 1.0 ± 0.45 for depth.
- The quality cut points (0.1008 and 0.1116 goals per shot) fall at the 47th and 94th percentile of skater rows. They were not tuned.

### 3.3 Sensitivity of a leg to expected team goals [D]

From the measured rate at each team-goal count, weighted by a Poisson with mean 3.18. The top bucket is "6 or more", so these are slight underestimates.

| Tier | P(2+) change per expected team goal | P(1+) change per expected team goal |
|---|---:|---:|
| A | 11.0 points | 10.7 points |
| B | 7.5 points | 9.6 points |
| C | 3.6 points | 9.0 points |
| D | 1.0 points | 5.2 points |

Applied to §3.1:

| Event | Goals | 2+ leg, tier A | 2+ leg, tier B | 2+ leg, tier C |
|---|---:|---:|---:|---:|
| Average swap away from the No.1 | 0.055 | 0.6 | 0.4 | 0.2 |
| Typical absolute swap | 0.19 | 2.1 | 1.4 | 0.7 |
| 10th to 90th percentile goalie | 0.46 | 5.1 | 3.5 | 1.7 |

This agrees with CLA-013 §0 item 3 (about 0.1 goals, 0.5 to 1 point on a leg) and now rests on measured data.

### 3.4 Earlier leg-level tests in the repo [R]

`research/nhl/oos_goalie_b2b_2026-12-24/results.json`, NO points legs at model probability 80 to 97%:

| Contrast | Discovery | Holdout | Forward |
|---|---|---|---|
| Opposing backup minus opposing starter, bias difference | −0.18 (−2.13 to 1.53) | +1.12 (−1.89 to 4.34) | +1.13 (−4.49 to 7.47) |
| Weak minus strong opposing goalie, bias difference | −2.76 (−5.23 to −0.35) | −2.34 (−6.62 to 2.10) | −3.69 (−11.73 to 4.87) |

Same reading as §3.2: no backup effect, and a quality effect of roughly 2 to 3 points with a consistent sign. The two analyses share the same season, so they are not independent confirmations.

### 3.5 A trap worth recording [M]

A first pass labelled each team's No.1 as "most starts over the whole season" and goalie quality as the full-season save rate. It showed top-tier skaters 2.2 points more likely to reach 2+ against a backup, and a 13-point spread across quality thirds. Both labels include the game being scored, and both select on performance. The pre-game versions in §3.2 shrink those to −0.5 and about 3 points. **Any goalie feature must be built from games before the one being predicted.**

## 4. Price timing: placing early or waiting

### 4.1 Same legs, early and late [M]

Forward tracker, Kalshi NHL points legs, Dec 3 to 26. 2,136 legs have a yes/no result. The tracker first logs a leg a median 9.8 hours before puck drop and last logs it a median 1.0 hour before.

All graded legs:

| Market | Legs | Games | Hit rate | First ask | Last ask | Model p | Calibrated p |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO 2+ | 1,553 | 99 | 84.8% ± 1.3 | .872 | .842 | .871 | .852 |
| NO 3+ | 242 | 90 | 86.8% | .934 | .904 | .926 | .912 |
| NO 1+ | 287 | 91 | 67.6% | .730 | .713 | .724 | .717 |
| YES 1+ | 54 | 35 | 72.2% | .808 | .804 | .596 | .731 |

Paired subset for NO 2+: first quote 6 or more hours out (mean 10.1), last quote within 3 hours (mean 1.3). 876 legs, 79 games.

| Measure | Early | Late |
|---|---:|---:|
| Change in NO ask | | −3.51 ± 0.40 points |
| Hit rate minus ask | −1.28 ± 1.68 | +2.24 ± 1.66 |
| Kalshi taker fee, 0.07·p·(1−p) | 0.75 | 0.94 |
| Hit rate minus ask minus fee **[D]** | −2.0 | +1.3 |

- On a wider set (first quote 6 or more hours out, n = 1,140) the ask was lower at the last quote on 77% of legs and higher on 9%. The NO bid rose from .809 to .820, so most of the move is the spread closing (5.9 points to 1.8).
- The late price is also slightly better informed. NO 2+ log loss is 0.4074 at the first mid, 0.4023 at the last mid and 0.4078 for the model. The mid fell 0.8 points on legs that went on to hit and 1.3 on legs that missed.
- **The served model is overconfident on these legs:** .871 against a hit rate of .848, and .926 against .868 on NO 3+. The calibrated value (.852) is close. This matches the −1.7 point bias in the earlier out-of-sample study **[R]**.
- Where the market disagrees most the model is worst: NO 2+ legs with a late ask under .80 hit 70.6% against a model value of .797 (n = 371).

**Cost of early placement on a ticket [D].** The ratio of early to late ask is .8709 / .8362 = 1.0415 per leg. For six NHL NO legs priced as a product that is 1.276: the early ticket costs 28% more for the same legs.

Caveats: these are top-of-book quotes with unknown depth; combo tickets are priced by RFQ, not by the single-leg book; the tracker only logs legs that pass its model floor.

### 4.2 What the market does on a goalie change [M]

Dec 17 had four changes of named starter, all confirmed between 07:50 and 10:15 PT. The table shows the move in the NO 2+ mid, first quote to last quote, for skaters facing the new goalie.

| Skaters | Change | Legs | NO mid move |
|---|---|---:|---:|
| Calgary | Vasilevskiy to Hildeby | 8 | −2.19 points |
| Los Angeles | Silovs to Murashov | 8 | −1.44 |
| Seattle | Greaves to Talbot | 7 | −1.14 |
| Edmonton | Oettinger to DeSmith | 4 | −0.88 |
| All four | | 27 | −1.50 |
| Same dates, no change | | 209 | +0.04 |

- 26 of the 27 legs were first quoted before the new status was posted.
- The market moved 0.9 to 2.2 points against an early NO holder. That is the same size as the typical absolute effect in §3.3 (1.4 to 2.1 points for tiers B and A), so the move looks about right in scale.
- 26 of 27 legs hit, which says nothing at this sample size.
- The two late changes (Dec 18 Detroit, Dec 22 Boston) had no graded NO 2+ legs on the facing skaters.

### 4.3 Outcomes by status [M]

NO 2+ legs on the sidecar dates, by the opposing goalie's status at T-55:

| Opposing goalie | Legs | Games | Hit rate | Last ask |
|---|---:|---:|---:|---:|
| Confirmed | 139 | 12 | 87.1% | .850 |
| Likely | 63 | 7 | 92.1% | .839 |
| Unconfirmed | 34 | 4 | 85.3% | .838 |

No difference can be read from 236 legs in 19 games. On these dates 91 of 202 legs were first quoted before the opposing goalie's status timestamp, and 192 of 202 last quotes came after it.

### 4.4 Placed tickets by lead time [M]

`legs_all.jsonl`, NHL rows, Dec 1 to 22: 1,815 graded ticket-legs on 118 tickets (795 distinct legs).

| Placement lead | Ticket-legs | Hit rate | Mean ask |
|---|---:|---:|---:|
| Under 1 hour (includes in-game adds) | 512 | 82.4% | .857 |
| 1 to 3 hours | 415 | 88.0% | .835 |
| 3 to 6 hours | 669 | 86.3% | .878 |
| 6 hours or more | 206 | 89.8% | .883 |

The same legs repeat across tickets and the market mix differs by bucket, so the hit rates are not comparable. The ask pattern is consistent with §4.1: the cheapest asks were paid 1 to 3 hours out.

### 4.5 Budget per NO 2+ leg [D]

Probability points for a tier B skater (about an 84% leg). Tier A values in brackets.

| Item | Size | Basis |
|---|---:|---|
| Early ask premium | 3.5 ± 0.4 | §4.1 |
| Model overconfidence if `model_p` is used | 2.3 | §4.1 |
| Opposing goalie in the weak tail | 2 to 6 | §3.2, §3.4 |
| Taker fee | 0.8 to 0.9 | §4.1 |
| Goalie change after an early placement: 10% × 1.4 [2.1] | 0.14 [0.21], sign unknown | §2.3, §3.3 |
| Goalie change after T-55 with a Likely label: 7% × 1.4 [2.1] | 0.10 [0.15], sign unknown | §2.1, §3.3 |
| Market move when a change does happen | 0.9 to 2.2 | §4.2 |

The goalie-change lines are small because both factors are small. They are unsigned: a change toward a better goalie helps a NO leg. The risk is one-sided only when the named goalie is the stronger of the pair.

## 5. Correlation estimates

### 5.1 Team level [M]

962 team-games.

| Quantity | Mean | SD |
|---|---:|---:|
| Goals | 3.18 | 1.76 |
| Shots on goal | 27.5 | 6.25 |
| Power-play shots | 4.05 | 2.89 |
| Power-play goals | 0.65 | 0.79 |
| Penalty minutes | 8.8 | 7.3 |

Power-play goals are 20.4% of goals; 16.1% of power-play shots score.

| Pair | Correlation |
|---|---:|
| Goals and own shots | +0.19 |
| Goals and opponent goals | −0.10 |
| Shots and opponent shots | −0.22 |
| Total goals and total shots in the game | +0.18 |
| Goals and own power-play shots | +0.16 |
| Power-play goals and power-play shots | +0.44 |
| Non-power-play goals and power-play shots | −0.04 |
| Shots and own power-play shots | +0.37 |
| Power-play shots for and against | +0.11 |
| Penalty minutes, team and opponent | +0.73 |
| Power-play shots and opponent penalty minutes | +0.40 |

| Team power-play shots | Team-games | Goals | Power-play goals |
|---|---:|---:|---:|
| 0 to 2 | 328 | 2.90 | 0.30 |
| 3 to 4 | 277 | 3.12 | 0.61 |
| 5 to 6 | 172 | 3.36 | 0.81 |
| 7 or more | 185 | 3.62 | 1.20 |

Team goals by thirds of the team's shot total: 2.84 in the lowest third (up to 25 shots), 3.15 in the middle third (25 to 30), 3.56 in the top third (30 or more).

Readings:
- Shot volume is a weak driver of goals (0.19). Opposing shot totals move against each other (−0.22), which is the score effect: the trailing team shoots more.
- Penalties come in pairs (0.73), but that barely carries into power-play shots (0.11), because matching penalties create no power play.
- The extra goals in high power-play games are power-play goals: from the lowest to the highest bucket, power-play goals rise by 0.90 and total goals by 0.72.

### 5.2 Skater level [M]

P(2+ points) by game context, with the residual against the skater's own season rate in brackets.

| Tier | Team shots 25 or fewer | 26 to 30 | 31 or more | Team PP shots 0 to 2 | 3 to 5 | 6 or more |
|---|---:|---:|---:|---:|---:|---:|
| A | 27.6% (−4.7) | 29.3% (−1.1) | 36.4% (+5.6) | 25.7% (−6.1) | 28.5% (−2.1) | 41.0% (+9.6) |
| B | 15.2% (−0.6) | 13.3% (−2.8) | 20.0% (+3.4) | 11.7% (−4.2) | 16.9% (+0.7) | 20.8% (+4.4) |
| C | 6.1% (−1.2) | 8.1% (+0.9) | 7.8% (+0.6) | 6.5% (−0.6) | 7.5% (+0.1) | 7.9% (+0.6) |
| D | 1.8% (−0.2) | 1.7% (−0.4) | 2.7% (+0.6) | 2.3% (+0.3) | 1.8% (−0.3) | 2.0% (+0.1) |

P(1+ point) for the same buckets: tier A 66.0 / 68.9 / 70.9 by shots and 65.0 / 67.8 / 73.6 by power-play shots; tier B 48.4 / 52.6 / 58.4 and 45.3 / 53.4 / 61.9.

P(2+) by team goals:

| Team goals | 0 or 1 | 2 | 3 | 4 | 5 | 6 or more |
|---|---:|---:|---:|---:|---:|---:|
| A | 0% | 12.6% | 29.7% | 43.7% | 48.3% | 64.0% |
| B | 0% | 4.3% | 13.1% | 23.5% | 28.9% | 44.8% |
| C | 0% | 1.6% | 6.1% | 8.5% | 14.8% | 22.0% |
| D | 0% | 0.7% | 1.3% | 2.6% | 5.5% | 5.2% |

Correlations over 4,941 tier A and B skater-games (residuals against the skater's own average):

| Pair | Correlation |
|---|---:|
| Points and own shots | +0.23 |
| Points and team goals | +0.48 |
| Points and team power-play shots | +0.12 |
| Points and team shots | +0.08 |
| Own shots and team shots | +0.31 |
| Own shots and team power-play shots | +0.20 |
| Ice time and team power-play shots | +0.14 |
| Points and own ice time | 0.00 |

Home and away make no difference for tier A (31.3% and 31.1%); tier B is 17.6% at home and 14.6% away.

### 5.3 Pairs [M]

"Joint" is the count of games in which both skaters had 2+ points.

Teammates:

| Tiers | Pairs | Joint | Expected | Ratio | phi (2+) | phi (1+) | Copula rho (2+) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A, A | 1,797 | 271 | 169.8 | 1.60 | +0.279 ± 0.065 | +0.212 ± 0.094 | 0.43 |
| A, B | 5,234 | 397 | 265.5 | 1.50 | +0.153 | +0.160 | 0.27 |
| A, C | 8,394 | 233 | 188.2 | 1.24 | +0.049 | +0.102 | 0.11 |
| B, B | 4,284 | 182 | 113.7 | 1.60 | +0.121 | +0.104 | 0.23 |
| B, C | 14,721 | 262 | 169.6 | 1.54 | +0.071 | +0.091 | 0.17 |
| C, C | 9,994 | 91 | 49.0 | 1.86 | +0.073 | +0.124 | 0.20 |
| A, D | 13,973 | 107 | 84.8 | 1.26 | +0.040 | +0.019 | |
| B, D | 21,460 | 82 | 68.6 | 1.20 | +0.020 | +0.035 | |
| A or B with A or B | 11,315 | 850 | 549.1 | 1.55 | +0.168 ± 0.029 | +0.145 ± 0.045 | 0.28 |

Opponents:

| Tiers | Pairs | Joint | Expected | Ratio | phi (2+) | phi (1+) | Copula rho (2+) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A, A | 1,757 | 142 | 171.1 | 0.83 | −0.081 ± 0.058 | −0.181 ± 0.106 | −0.13 |
| A, B | 6,083 | 249 | 305.6 | 0.81 | −0.057 | −0.054 | −0.11 |
| A, C | 9,168 | 184 | 205.5 | 0.90 | −0.021 | −0.043 | |
| B, B | 4,798 | 121 | 124.4 | 0.97 | −0.006 | −0.007 | |
| B, C | 14,580 | 163 | 169.8 | 0.96 | −0.005 | +0.003 | |
| A or B with A or B | 12,638 | 512 | 601.1 | 0.85 | −0.045 ± 0.024 | −0.051 ± 0.049 | −0.08 |

- The copula rho is the Gaussian-copula (tetrachoric) value that reproduces the ratio at the tier's average rate. It is the number a copula ticket pricer needs.
- The teammate effect is clear (pooled phi is 5.7 standard errors from zero). The opponent effect is 1.8 standard errors: treat it as "zero to slightly negative".
- For depth pairs the ratio is large but the events are rare, so the phi is small.
- Shot counts co-move far less than points: the covariance of two tier A teammates' shot residuals is 0.12 shots², a correlation of roughly 0.04 **[D]**; for opponents it is zero.

**Against earlier repo studies [R].** FBQ-101 found a residual correlation of 0.110 for same-unit pairs and 0.040 otherwise, with a joint-to-product ratio of 1.16. FBQ-015 found +0.060 for same-team NO pairs and FBQ-003 a lift of 0.3 to 1.1%. Those are smaller than the values here. Two reasons are likely: they measure dependence left over after a model or market price that already contains game context, and they pool all skaters, where depth pairs dominate (phi 0.02 to 0.04 here as well). The two sets were not reconciled row by row.

### 5.4 Power-play units [M]

No line chart was readable, so the unit is a proxy: on each team, the five skaters with the most estimated power-play minutes per game from the Evolving-Hockey files ((all-situations minutes − even-strength minutes) / games, halved for skaters who also carry penalty-kill value, minimum 1.0). That gives 160 skaters with a median of 3.4 minutes; 146 matched to tier A to C players in the box scores. The proxy was not checked against real line charts.

Teammate pairs among tiers A to C:

| Pair | Pairs | Ratio (2+) | phi (2+) | phi (1+) | Copula rho |
|---|---:|---:|---:|---:|---:|
| Both on the unit | 6,618 | 1.60 | +0.189 ± 0.033 | +0.171 ± 0.047 | 0.30 |
| One on the unit | 22,942 | 1.42 | +0.085 ± 0.019 | +0.096 ± 0.032 | 0.16 |
| Neither | 14,864 | 1.56 | +0.074 ± 0.022 | +0.117 ± 0.035 | |

Outcomes by team power-play shots:

| Group | 0 to 2 | 3 to 5 | 6 or more |
|---|---:|---:|---:|
| Unit skaters, P(2+) | 16.3% | 20.9% | 28.9% |
| Unit skaters, own-rate expectation | 20.7% | 21.5% | 22.3% |
| Unit skaters, P(1+) | 50.9% | 56.7% | 66.3% |
| Other tier A to C skaters, P(2+) | 8.1% | 10.5% | 12.0% |
| Other tier A to C skaters, P(1+) | 39.2% | 42.9% | 45.2% |

Unit skaters swing 12.6 points in P(2+) across power-play volume; others swing 3.9. Power-play volume is the common factor behind the higher same-unit correlation.

### 5.5 How misses cluster [M]

Count of tier A to C skaters with 2+ points:

| Unit | Mean | Variance observed | Variance if independent | Ratio |
|---|---:|---:|---:|---:|
| Team-game | 1.47 | 2.15 | 1.14 | 1.88 |
| Game (both teams) | 2.94 | 4.03 | 2.28 | 1.77 |

- 37.6% of team-games had none and 3.7% had five or more.
- The game-level ratio is below the team-level ratio because opponents offset each other slightly.
- For 1+ point events the team-level ratio is 2.07.
- The tracker agrees: across 99 games, NO 2+ misses per game had variance 4.04 against 1.99 implied by the asks (ratio 2.03).

### 5.6 Mixed sides [M]

For ordered tier A or B teammate pairs (22,630), "skater i has 1+ and teammate j has under 2" happened 43.4% of the time against a product of 45.9%. A YES 1+ leg and a teammate's NO 2+ leg are negatively dependent by about 2.5 points.

### 5.7 What can be known before the game [M]

| Quantity in the game | Correlation with team's average in its other games | With opponent's average allowed in its other games |
|---|---:|---:|
| Power-play shots | 0.10 | 0.11 |
| Shots on goal | 0.24 | 0.25 |
| Goals | 0.09 | |

Shot volume is partly forecastable from both teams' tendencies. Power-play volume is close to noise before the game. It should be treated as a shared risk factor, not a selection signal.

## 6. What this means for a ticket [D]

One-factor Gaussian copula, K same-team NO legs, each with hit probability q.

| K | q | rho | All hit | Exactly one miss | Two or more misses |
|---:|---:|---:|---:|---:|---:|
| 2 | 0.84 | 0 | 70.6% | 26.9% | 2.6% |
| 2 | 0.84 | 0.25 | 72.2% | 23.6% | 4.2% |
| 3 | 0.84 | 0 | 59.3% | 33.9% | 6.9% |
| 3 | 0.84 | 0.25 | 63.2% | 27.1% | 9.7% |
| 4 | 0.84 | 0 | 49.8% | 37.9% | 12.3% |
| 4 | 0.84 | 0.25 | 56.0% | 28.7% | 15.3% |
| 4 | 0.84 | 0.35 | 58.5% | 25.3% | 16.2% |
| 6 | 0.84 | 0 | 35.1% | 40.2% | 24.7% |
| 6 | 0.84 | 0.25 | 45.4% | 28.9% | 25.7% |
| 4 | 0.90 | 0 | 65.6% | 29.2% | 5.2% |
| 4 | 0.90 | 0.25 | 69.6% | 22.6% | 7.8% |
| 6 | 0.90 | 0 | 53.1% | 35.4% | 11.4% |
| 6 | 0.90 | 0.25 | 60.6% | 25.2% | 14.2% |

Two measured pairs for scale: two tier A teammates' NO 2+ legs both hit 53.1% against a product of 47.3%; two tier B teammates 71.9% against 70.4%. Two opposing tier A skaters: 45.7% against 47.3%.

- **All-or-nothing tickets.** A same-team NO stack hits in full more often than the product of its legs: 4 legs at 84% go from 49.8% to about 56%. If the ticket is priced near the product, the stack is underpriced for the buyer. Whether Kalshi RFQ quotes already include this was not tested, because no combo quotes were read.
- **One-miss-allowed tickets.** The stack turns single misses into double misses: 4 legs at 84% go from 12.3% to about 15 to 16% for two or more misses. Spreading the same legs across games removes that.
- **Bankroll.** One game going badly takes all the stacked legs with it. The variance ratio of about 1.9 per team is the number to size against.

## 7. Proposed leg rules [H]

All thresholds below come from the measurements above. None has been tested forward. They are a specification for shadow logging, and BP-85 stays in force unchanged until the owner decides otherwise.

**Rule 1. Placement window.** NHL skater legs are priced and placed between T-90 and T-20 minutes. No NHL NO ask quoted more than 3 hours before puck drop is lifted. Basis: 3.5 ± 0.4 points per leg (§4.1). BP-85(a) already enforces T-90.

**Rule 2. Goalie status, evaluated per leg on the opposing goalie.**

| Opposing goalie at placement | Treatment |
|---|---|
| Confirmed | Eligible |
| Likely, team not on a back-to-back, no late change in the game | Eligible |
| Likely, team on either leg of a back-to-back | Treat as Unconfirmed |
| Unconfirmed or Unknown inside T-45 | Eligible only for tier C or D skaters (sensitivity 3.6 points per goal or less). Not eligible for tier A or B |
| Named goalie changed inside T-120 | Both teams' tier A and B legs dropped for that game; reprice the rest |

Basis: Confirmed 40 of 40, Likely 13 of 14 with the miss on a back-to-back, second-leg starter rate 29% (§2.1, §2.4).

**Rule 3. BP-85(b) for the owner's decision.** "Both goalies Confirmed" passed 16 of 38 games at T-55. "No Unconfirmed side" passed 32 of 38. Rule 2 would pass about the same 32 less the Likely-on-back-to-back games. The measured cost of accepting Likely is one wrong name in 14 (interval 1% to 32%), worth about 0.1 to 0.15 points per affected leg (§4.5). The current rule is the safer choice while the Likely sample is this small. A fair trigger to revisit it: 100 graded Likely sides with an error rate under 10%.

**Rule 4. Never assume the No.1.** If no goalie page is available, treat every NHL game as Unconfirmed. The rolling No.1 starts 62% without a back-to-back and 29% on a second leg (§2.4).

**Rule 5. Price the goalie by quality, not by label.** Compute pre-game goals against per shot with a 600-shot prior from games before the one being priced. Shadow adjustments for NO 2+ legs on tier A and B skaters: +2 points to the NO probability against the better half, −1 against the middle, and no NO 2+ legs against the weakest 6% (0.1116 per shot or worse). Basis: §3.2 and §3.4. These stay in shadow until a forward sample of 300 legs per bucket agrees in sign.

**Rule 6. Use the calibrated probability.** `model_p` ran 2.3 points high on NO 2+ and 5.8 high on NO 3+ (§4.1). The served model has no goalie input (CLA-013 §1.4), so goalie status cannot change it. Gate on `cal_p`, and skip NO 2+ legs whose late ask is under .80 unless the model value is independently supported (hit rate 70.6% against model .797).

**Rule 7. Same-team NO stacks.**

| Ticket format | Cap |
|---|---|
| All-or-nothing | At most 3 NO 2+ legs per team and 4 per game |
| One miss allowed | At most 2 per team, and at most one pair from the same power-play unit |

Use rho 0.30 for two skaters on the same unit, 0.25 for other tier A or B teammates, 0.15 when one is tier C, and 0 for depth pairs when pricing the ticket (§5.3, §5.4).

**Rule 8. Opponents.** Price NO legs on opposing teams as independent. The measured rho is −0.08 and not clearly different from zero. Do not treat opponents as a hedge.

**Rule 9. Mixed sides.** A YES 1+ leg and a teammate's NO 2+ leg on the same ticket take a 2.5-point haircut on the pair, or are not combined (§5.6).

**Rule 10. Power-play volume.** Do not select legs on a power-play forecast (correlation 0.10). Do count power-play-unit skaters on one team as a single shared exposure under Rule 7.

**Rule 11. Shot volume.** Team shot matchups are usable in the mean (correlation about 0.25 from each side). Between the lowest and highest team-shot buckets a 2+ leg moves about 10 points for tier A and 4 for tier B (§5.2). A pre-game shot forecast with a correlation of 0.25 can capture only a fraction of that, on the order of 1 to 2 points **[D, rough]**.

**Rule 12. Spread.** Skip a leg whose bid-ask spread is over 3 points at placement. The median late spread was 1.8 points; a wide spread late usually means a stale quote.

## 8. Limits

- **Small confirmation sample.** 60 graded sides over four dates, 6 changes, and 4 changed games with priced legs. The Likely error rate is known only to within 1% to 32%.
- **One page source.** Statuses are DailyFaceoff labels as captured by the sidecar. The status time is the last update, not the first.
- **One season for skaters.** 481 games. Tiers and player rates are in-sample. Pair ratios carry a small downward bias of a few percent from using in-sample rates.
- **No line charts.** The power-play unit is a proxy from season minutes and was not verified.
- **No sportsbook prices.** The odds parquet could not be read, so nothing here is measured against a sharp closing line.
- **Kalshi top-of-book only.** No depth, no combo RFQ quotes. The tracker logs only legs passing its model floor, so hit rates are for a selected set.
- **Placed-ticket rows repeat legs** across tickets and mix markets (§4.4).
- **The sensitivity table** conditions on realized team goals and truncates at six, so it understates slightly.

## 9. What to capture next [H]

1. **Export the pre-tip goalie log.** `scripts/nhl_goalie_pretip.py` writes insert-only snapshots to `data/nhl_goalie_pretip.sqlite3`. A daily read-only export to JSONL would turn §2 from 60 sides into every game of the season, with status by minute to puck drop.
2. **Log goalie status on every leg at placement:** opposing goalie, status, status timestamp, back-to-back flag, pre-game quality. Then §4.3 can be read at scale.
3. **Parse the saved DailyFaceoff team pages** (20 dates on disk) for real power-play units and rerun §5.4.
4. **Capture combo RFQ quotes** for same-team NO stacks next to the product of single-leg asks. That is the only way to learn whether §6 is already priced.
5. **Rerun §3.2 with the full three-season skater history** once the offloaded `nhl_v2` files are restored (CLA-013 §1.2).

## 10. Reproduction

Extracts are in `research/claude_architect/reports/CLA-060_scripts/`; `README.md` there lists how each was built and which pass produced each table.

| File | Rows | Content |
|---|---:|---|
| `games.jsonl` | 482 | One row per game: teams, score, shots, goalies (starter flag, minutes, shots and goals against by strength), skaters |
| `sg.jsonl` | 17,316 | One row per skater-game with season rates, tier and game context |
| `goalie_games.jsonl` | 6,804 | Flattened three-season goalie log |
| `gctx.jsonl` | 5,968 | Per team-game: actual starter, rolling No.1, back-to-back flag, pre-game quality |
| `sc_sides.jsonl` | 76 | Sidecar goalie status per team-side |
| `dfo_pages.jsonl` | 61 | Saved DailyFaceoff page rows |
| `ft_legs.jsonl`, `ft_rows.jsonl`, `ft_results.jsonl` | 2,461 / 11,663 / 2,149 | Tracker legs (first and last pre-tip quote), raw rows, results |
