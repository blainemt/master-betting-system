# CLA-140 — Walk-Forward Validation: Potential assists and assist-to-pass %

**Worker:** Claude Architect (Worker 2) · **Run:** 2026-12-26, 22:59–23:23 PT · **Catalog item:** NBA-03 (`research/discovery/niche_micro_stats_catalog.md:57`)
**Scope:** NBA only. The statistic does not exist for NFL, NHL, NCAAB, NCAAF or MLB (section 12). No soccer, tennis, UFC or other sport appears anywhere in this report.
**Status of this work:** research and shadow specification only. No production file was edited, no database was opened, no bet, RFQ, commit or push was made.

---

## 1. Verdict

**Reject.** Potential assists and assist-to-pass %, in the only form that can be built from files on disk, do not improve the hit rate or calibration of 90%+ assists legs, protected floors, NO ceilings or tail-total boosters. Do not add them to the probability model, the pre-placement gate, leg selection, the Dabble slip builder or the booster filter.

Keep one thing: the **post-mortem split** of an assists miss into volume, teammate conversion and assist share (section 11). It is descriptive, costs nothing, and answers "why did this floor die" in the loss autopsy.

| Use | Result on 2026-27 data | Decision |
|---|---|---|
| YES floors at 90%+ (model ladder, 678 legs) | Hit rate 95.6% / 96.5% / 95.6% across conversion-luck terciles; no arm lowers Brier by more than 0.0002 | Reject |
| NO ceilings at 90–98% (model ladder, 3,171 legs) | Hit rate 94.5% / 94.5% / 94.8% across terciles; every arm ties or worsens Brier | Reject |
| Real Kalshi assists legs at ask 0.90+ (696 legs, 15 dates) | Direction-signed slope +0.7 ± 0.8 (last 10) and −1.2 ± 1.0 (last 20) points per SD | Reject |
| Placed *PROT assists floors (85 graded, 4 dates) | 10 of 13 misses fell on Dec 21; the twin did not single them out (5 "hot", 3 "cold" among the 8 it could score) | No rule; keep *PROT |
| Dabble assists legs (36 joined) | 13 of 27 unders, 7 of 9 overs; no pattern by twin | No change to 16-leg slips |
| Tail-total boosters (188 games) | Total minus close moves −0.07 ± 0.35 points per point of team shooting luck | Reject |
| Post-mortem audit | Floor misses are 72% share, 19% volume, 7% conversion | Adopt as shadow fields |

"±" is one standard error clustered by slate date throughout. "Points" on a hit rate means percentage points.

Three facts carry the verdict:

1. **The true statistic is not on disk.** `data/raw/nba_tracking/` holds only an archive notice, a repo-wide search finds no file with potential assists or passes made, and web access is withheld from this runner. Everything below tests play-by-play **twins**, defined in section 3.
2. **The mechanism is real but tiny.** Assists inflated by hot teammate shooting do come back down: next-game assists minus the 20-game mean falls 1.31 ± 0.42 assists per assist of 20-game conversion luck. But that luck has a standard deviation of 0.09 assists per game, which is 0.2% of next-game variance.
3. **The ceiling on any gain is under one point per leg.** Fully correcting for conversion luck moves a 93% leg by 0.3 to 0.6 points for a one-SD case and under 0.8 points at the 90th percentile. Detecting a 0.5-point difference at 93% needs about 41,000 legs per group; 696 exist.

---

## 2. What was tested and what could not be

### 2.1 Data reality

| Source | Path | Used for | Limits |
|---|---|---|---|
| ESPN summaries, 2026-27 | `data/raw/nba_v2/summary/*.json` (344 games, Oct 20 – Dec 25) | Box lines, play-by-play shots with shooter and assister, substitutions | One season, 49 dates. No passes, no touches, no shot-quality tags |
| Real Kalshi NBA leg panel | `CLA-053_scripts/nba_panel_box.jsonl` | 2,581 assists legs (911 YES, 1,670 NO) with ask, bid, production calibrated probability, result | Dec 3 – 25, 15 dates after the join |
| Placed *PROT legs | `CLA-102_scripts/prot_yes_joined.jsonl` | 87 assists *PROT legs | Four dates (Dec 21, 22, 23, 25) |
| Dabble graded legs | `CLA-088_scripts/legs_u.jsonl` | 122 graded NBA assist-family legs | Only 56 fall inside the feature window |
| NBA game table | `CLA-085_scripts/nba_feat.jsonl` | Closing total, final total | ESPN pick-center close, not audited against a book |
| Vendor snapshot | `CLA-093_scripts/feed_players.jsonl` | Same-date cross-check of the twins | One snapshot dated Dec 26; never used as a feature |
| NBA Stats tracking (`leaguedashptstats`, `boxscoreplayertrackv3`) | not on disk | — | Could not be tested |

The catalog's primary source for NBA-03 is the NBA Stats passing endpoint. It has never been archived here: `data/raw/nba_tracking/` contains one file, `ARCHIVED_TO_DRIVE.md`, and CLA-067 already recorded that the earlier collection stopped on timeouts. This runner also withholds web tools on purpose, so no fetch was attempted.

**Consequence.** A null for a twin is not automatically a null for the tracked statistic. Section 10 bounds what the tracked statistic could add at best, and the bound is small enough that the verdict would very likely survive the real feed. That last sentence is an inference from the variance budget, not a measurement.

### 2.2 Method

- Every feature for a game uses only that player's and that team's **earlier** games in the same season.
- Walk-forward: the 35 feature dates are cut into five blocks of seven dates. Block 0 (Nov 4 – 10) only trains. Each later block is scored by a model fit on all earlier blocks. Test dates run Nov 11 – Dec 25 (28 dates).
- Standard errors are clustered by slate date. Real-leg panels are filtered to quotes under 5 cents wide, because wide quotes overstate hit rates.
- Tools: Python and DuckDB are refused in this runner, so every number comes from single-line `jq` programs recorded in `CLA-140_scripts/README.md`. The Python prototype beside it was written but could not be executed.

---

## 3. Feature definitions

All sums run over the player's earlier games. Shot types: **3** = three-point attempt, **R** = layup or dunk, **M** = any other two. Putbacks and tip shots are excluded because no pass precedes them.

For a window `W` of earlier games and shot type `t`:

- `A_t(W)` — assists the player recorded on made shots of type `t`.
- `TA_t(W)`, `TM_t(W)` — teammates' attempts and makes of type `t` **while the player was on the floor** (his own shots excluded). Lineups are tracked from substitutions.

| Feature | Formula | Meaning |
|---|---|---|
| Potential-assist twin | `PA(W) = Σ_t A_t(W) × TA_t(W) / TM_t(W)` | Assists divided by on-floor teammate FG% for that shot type. Assumes his share of teammates' misses equals his share of their makes |
| `pa36` | `36 × PA(last 20) / minutes(last 20)` | Potential assists per 36 minutes |
| Expected teammate FG% | `xFG_t = (TM_t(all earlier) + 150 × league_t) / (TA_t(all earlier) + 150)` | "Expected shooters on the floor": season-to-date on-floor teammate FG%, shrunk toward the league rate as of that date |
| `conv20`, `xconv` | `A(20) / PA(20)` and `Σ_t PA_t(20) × xFG_t / PA(20)` | Realised and expected assist conversion |
| `luck20`, `luck10`, `luck5` | `(A(N) − Σ_t PA_t(N) × xFG_t) / games` | Assists per game owed to teammates shooting above (positive) or below (negative) expectation |
| De-lucked mean | `m20 − luck20` | 20-game assist mean at normal teammate shooting |
| `a2p` (assist-to-pass twin) | `A / (A + FGA + 0.44 × FTA + TOV)` over the last 20 | Share of the player's terminal actions that are assists. Passes are not in the play-by-play, so this stands in for assists per pass |
| `ash` | `A(20) / TM(20)` | Assist share of on-floor teammate makes |
| `mix3` | `A_3(20) / A(20)` | Share of assists that are on threes |

Eligibility: 8+ earlier games and a 20-game mean of 12+ minutes. That gives 3,633 player-games, 339 players, 35 dates.

Distribution (10th / 33rd / 50th / 67th / 90th percentile):

| Feature | P10 | P33 | P50 | P67 | P90 |
|---|---:|---:|---:|---:|---:|
| `luck10` (assists per game) | −0.114 | −0.023 | 0.012 | 0.050 | 0.161 |
| `luck20` | −0.089 | −0.019 | 0.003 | 0.028 | 0.089 |
| `conv20` | 0.391 | 0.428 | 0.442 | 0.459 | 0.491 |
| `xconv` | 0.401 | 0.429 | 0.442 | 0.456 | 0.482 |
| `pa36` | 3.65 | 5.71 | 7.41 | 9.71 | 15.30 |
| `a2p` | 0.100 | 0.145 | 0.173 | 0.201 | 0.277 |
| 20-game assist mean | 0.85 | 1.55 | 2.11 | 3.00 | 5.54 |

---

## 4. Are the twins sound measurements?

### 4.1 Extract checks

| Check | Result |
|---|---|
| Player-games extracted | 7,578 in 344 games |
| On-floor minutes within one minute of the box score | 7,542 (99.5%) |
| Play-by-play assists equal box assists | 7,543 player-games (99.5%); 18,081 vs 18,084 in total |
| Assists by made-shot type | 7,803 threes (43.2%), 6,919 layups or dunks (38.3%), 3,359 other twos (18.6%) |
| On-floor teammate FG% | threes 35.1%, layups or dunks 62.8%, other twos 44.3% (putbacks and tips 57.0%, excluded) |

### 4.2 Agreement with the paid passing fields (same-date cross-check only)

Each player's latest feature row against the Dec 26 vendor snapshot, players averaging 15+ minutes:

| Vendor field | Twin | Correlation | n |
|---|---|---:|---:|
| Cleaning the Glass `AST%` | `ash` | 0.987 | 297 |
| Cleaning the Glass `AST:Usg` | `a2p` | 0.954 | 297 |
| Basketball Index Passing Creation Volume | `pa36` | 0.927 | 292 |
| Basketball Index Passing Creation Volume | plain assists per 36 | 0.923 | 292 |
| Basketball Index Playmaking Talent | `pa36` | 0.705 | 292 |

The twins reproduce the paid volume fields. They also show the central problem: **`pa36` and plain assists per 36 correlate at 0.985.** Dividing assists by teammate FG% barely reorders players, so a potential-assist rate carries almost no information that the assist rate does not.

### 4.3 Predictive content of the twin mean

| Predictor of tonight's assists | Correlation | Usable before tip? |
|---|---:|---|
| 20-game assist mean | 0.6930 | Yes |
| De-lucked mean (`m20 − luck20`) | 0.6940 | Yes |
| Prior share × tonight's on-floor teammate attempts × expected FG% | 0.753 | No (uses tonight's lineups and shots) |
| Prior share × tonight's on-floor teammate makes | 0.782 | No |

Removing conversion luck from the history lifts the correlation by 0.001. The last two rows are not features; they show that what would help is knowing tonight's minutes and shot volume, which is a minutes and rotation question, not a passing one.

---

## 5. Does assist conversion luck regress?

Yes. This is the one positive finding, and it is why the idea sounds right.

Next-game assists minus the 20-game mean, by tercile (1,211 player-games each):

| Tercile | By `luck10` | By `luck20` |
|---|---:|---:|
| Cold teammates (lowest third) | +0.156 ± 0.052 | +0.172 ± 0.053 |
| Middle | +0.126 ± 0.046 | +0.093 ± 0.043 |
| Hot teammates (highest third) | −0.062 ± 0.049 | −0.045 ± 0.058 |

Slope of that residual on luck (assists per assist of luck):

| Window | All players (3,633) | Creators, mean 5+ assists (497) |
|---|---:|---:|
| Last 20 | −1.31 ± 0.42 | −1.65 ± 0.75 |
| Last 10 | −0.65 ± 0.26 | −0.74 ± 0.48 |
| Last 5 | −0.52 ± 0.17 | — |

A slope of −1 means the luck vanishes completely next game. The 20-game value is consistent with that. Scaling the mean by tonight's realised minutes leaves the slopes at −1.10 ± 0.40 and −0.51 ± 0.25, so this is not a minutes effect. Teammate conversion itself barely persists: tonight's on-floor teammate FG% rises 0.21 ± 0.14 per unit of the prior 20-game conversion gap.

So the hot third and the cold third differ by about 0.22 assists next game. Sections 6 and 7 ask whether 0.22 assists is enough to move a 90%+ leg. It is not.

---

## 6. Walk-forward test on assists ladders

Rungs 2, 4, 6, 8, 10, 12, 14 (the Kalshi ladder). Two regions:

- **YES-floor region:** rung at least one assist below the 20-game mean.
- **NO-ceiling region:** rung 2 to 9 assists above the 20-game mean.

**Base model:** logistic on `z = (rung − 0.5 − m20) / sqrt(m20 + 1)`, `z²`, `ln(m20 + 1)`, last-3 minus last-20 minutes, mean minutes, assist dispersion, and start share. Ridge 0.5, seven Newton steps.

**Arms:** base plus one standardised twin (`luck20`, `luck10`, conversion gap, `a2p`, `mix3`); the base shape recomputed on the de-lucked mean; and base plus four twins together.

### 6.1 YES floors

1,593 out-of-fold legs from 1,034 player-games on 28 dates; 87.3% hit. Training sizes by fold: 306, 747, 1,071, 1,453.

| Arm | Brier | Change vs base | Log loss |
|---|---:|---:|---:|
| Base | 0.1035 ± 0.0055 | — | 0.3447 |
| + `luck20` | 0.1036 | +0.0001 ± 0.0005 | 0.3445 |
| + `luck10` | 0.1039 | +0.0004 ± 0.0005 | 0.3451 |
| + conversion gap | 0.1035 | 0.0000 ± 0.0005 | 0.3443 |
| + `a2p` | 0.1037 | +0.0002 ± 0.0002 | 0.3454 |
| + `mix3` | 0.1039 | +0.0005 ± 0.0004 | 0.3465 |
| De-lucked mean | 0.1033 | −0.0002 ± 0.0001 | 0.3437 |
| + four twins | 0.1048 | +0.0013 ± 0.0006 | 0.3484 |

Lower is better. The de-lucked mean is the only arm on the right side, by 0.0002. Adding all four twins makes the model measurably worse.

Calibration of the base model, with the mean prediction of the four-twin arm in the same buckets:

| Base probability | Legs | Mean base p | Mean four-twin p | Hit rate |
|---|---:|---:|---:|---:|
| under 0.70 | 53 | 0.653 | 0.648 | 0.698 ± 0.066 |
| 0.70 – 0.80 | 255 | 0.764 | 0.762 | 0.745 ± 0.032 |
| 0.80 – 0.90 | 607 | 0.854 | 0.856 | 0.847 ± 0.015 |
| 0.90 – 0.95 | 347 | 0.925 | 0.925 | 0.928 ± 0.017 |
| 0.95 and up | 331 | 0.971 | 0.972 | 0.991 ± 0.007 |

By rung: 2+ 89.1% (1,034 legs, predicted 89.3%), 4+ 85.9% (419, 85.3%), 6+ 80.7% (119, 80.0%), 8+ 66.7% (21, 72.9%).

**The 90%+ zone** (base probability 0.90 or higher, 678 legs, 226 per tercile):

| Twin | Lowest third | Middle third | Highest third |
|---|---|---|---|
| `luck10` (cuts 0.021, 0.190) | 95.6% (+1.2 ± 1.5) | 96.5% (+1.7 ± 1.4) | 95.6% (+0.3 ± 1.3) |
| `luck20` (cuts 0.019, 0.103) | 95.6% (+1.2 ± 1.4) | 95.1% (+0.6 ± 1.3) | 96.9% (+1.5 ± 1.3) |
| Conversion gap | 95.6% (+1.1 ± 1.4) | 95.1% (+0.4 ± 1.3) | 96.9% (+1.8 ± 1.3) |
| `a2p` (cuts 0.211, 0.270) | 95.1% (+1.3 ± 1.7) | 96.0% (+1.2 ± 1.4) | 96.5% (+0.8 ± 1.0) |
| `mix3` (cuts 0.386, 0.455) | 96.0% (+0.9 ± 1.5) | 97.3% (+2.4 ± 0.9) | 94.3% (0.0 ± 1.6) |

Each cell is the hit rate, then hit rate minus mean base probability in points. No twin produces a monotone pattern or a gap beyond two standard errors that survives a look at its neighbours.

Extreme flags in the 80%+ zone: hot teammates (`luck10` ≥ 0.20) 318 legs, 91.8% hit, +0.1 ± 1.6 against base. Cold teammates (`luck10` ≤ −0.15) 123 legs, 94.3% hit, +4.0 ± 2.2. The cold result leans the way regression predicts and is not significant.

### 6.2 NO ceilings

10,875 out-of-fold legs from 3,083 player-games on 28 dates; the rung was reached on 4.0%. Training sizes by fold: 1,942, 4,802, 6,958, 9,529.

| Arm | Brier | Change vs base | Log loss |
|---|---:|---:|---:|
| Base | 0.0354 ± 0.0017 | — | 0.1331 |
| + `luck20` | 0.0355 | +0.0001 ± 0.0001 | 0.1334 |
| + `luck10` | 0.0356 | +0.0002 ± 0.0001 | 0.1338 |
| + conversion gap | 0.0356 | +0.0001 ± 0.0001 | 0.1333 |
| + `a2p` | 0.0355 | 0.0000 | 0.1333 |
| + `mix3` | 0.0354 | 0.0000 | 0.1332 |
| De-lucked mean | 0.0354 | 0.0000 | 0.1331 |
| + four twins | 0.0357 | +0.0003 ± 0.0002 | 0.1343 |

Calibration of the base model's NO probability:

| NO probability | Legs | Mean NO p | NO hit rate |
|---|---:|---:|---:|
| under 0.70 | 19 | 0.676 | 0.684 ± 0.133 |
| 0.70 – 0.80 | 278 | 0.767 | 0.788 ± 0.023 |
| 0.80 – 0.90 | 1,320 | 0.859 | 0.862 ± 0.011 |
| 0.90 – 0.95 | 1,467 | 0.928 | 0.922 ± 0.007 |
| 0.95 – 0.98 | 1,704 | 0.967 | 0.967 ± 0.004 |
| 0.98 and up | 6,087 | 0.995 | 0.997 ± 0.001 |

By rung (NO hit rate, predicted in brackets): 4+ 90.9% (90.5%), 6+ 95.3% (94.9%), 8+ 96.8% (96.8%), 10+ 97.8% (97.9%), 12+ 97.2% (97.3%), 14+ 98.1% (97.7%).

**The 90–98% NO zone** (3,171 legs, about 1,057 per tercile):

| Twin | Lowest third | Middle third | Highest third |
|---|---|---|---|
| `luck10` (cuts −0.020, 0.063) | 94.5% (−0.4 ± 0.6) | 94.5% (−0.5 ± 0.7) | 94.8% (0.0 ± 0.6) |
| `luck20` (cuts −0.015, 0.032) | 94.4% (−0.5 ± 0.7) | 94.9% (0.0 ± 0.6) | 94.5% (−0.3 ± 0.6) |
| Conversion gap | 94.4% (−0.6 ± 0.7) | 95.1% (+0.2 ± 0.6) | 94.3% (−0.5 ± 0.7) |
| `a2p` (cuts 0.156, 0.210) | 93.5% (−1.5 ± 0.8) | 95.7% (+0.8 ± 0.6) | 94.7% (−0.2 ± 0.6) |
| `mix3` (cuts 0.385, 0.484) | 94.4% (−0.6 ± 0.9) | 95.2% (+0.4 ± 0.6) | 94.2% (−0.7 ± 0.8) |

Three hit rates within 0.3 points of each other for both luck measures. The low-`a2p` cell is 1.5 points under its prediction (about 1.9 standard errors) but the pattern is not monotone and it is one of roughly 90 comparisons in this report.

Extreme flags in the 80–98% NO zone: hot teammates 442 legs, 90.7% NO hit, −0.5 ± 1.6; cold teammates 326 legs, 94.5%, +2.2 ± 1.2. The cold result runs **against** regression here (cold teammates should rebound and break ceilings more often).

### 6.3 Fitted weights

The weight on each luck measure is negative in every fold in both regions (hot teammates, fewer assists), which matches section 5:

| Region | `luck20` weight per SD, folds 1–4 | `luck10` weight per SD, folds 1–4 |
|---|---|---|
| Floors | −0.22, −0.25, −0.28, −0.16 | −0.27, −0.32, −0.26, −0.20 |
| Ceilings | −0.30, −0.23, −0.17, −0.14 | −0.38, −0.25, −0.11, −0.12 |

The folds share training data, so eight matching signs are not eight confirmations. The ceiling weights halve as data accumulates, and none of it shows up out of fold. The `a2p` and `mix3` weights change sign between folds.

---

## 7. Real Kalshi assists legs

2,581 assists legs in the panel; 2,012 join to a feature row; 1,928 have a quote under 5 cents wide (676 YES, 1,252 NO) on 15 dates, Dec 3 – 25.

### 7.1 Calibration of the asks (context)

| Side | Ask band | Legs | Mean ask | Hit rate | Production calibrated p |
|---|---|---:|---:|---:|---:|
| YES | 0.50 – 0.80 | 229 | 0.727 | 0.764 | 0.724 |
| YES | 0.80 – 0.90 | 225 | 0.850 | 0.849 | 0.843 |
| YES | 0.90 – 0.95 | 136 | 0.918 | 0.890 | 0.912 |
| YES | 0.95 and up | 86 | 0.963 | 0.977 | 0.957 |
| NO | 0.50 – 0.80 | 321 | 0.723 | 0.735 | 0.725 |
| NO | 0.80 – 0.90 | 451 | 0.849 | 0.818 | 0.845 |
| NO | 0.90 – 0.95 | 247 | 0.920 | 0.899 | 0.916 |
| NO | 0.95 and up | 227 | 0.967 | 0.956 | 0.962 |

At asks of 0.90 and up, YES legs hit 92.3% against a 93.6% mean ask (−1.2 ± 1.3, 222 legs) and NO legs hit 92.6% against 94.3% (−1.7 ± 0.6, 474 legs). The NO shortfall repeats CLA-109. The production calibrated probability tracks the ask within a point in every band, so it is not an independent check. The 10+ NO rung hit 76.6% against an 83.6% ask (94 legs).

### 7.2 Do the twins separate winners from losers at the ask?

Hit rate minus ask, by twin tercile, **asks of 0.90 and up**:

| Side | Twin | Lowest third | Middle third | Highest third |
|---|---|---|---|---|
| YES (74 per cell) | `luck10` | 93.2% (−0.4 ± 3.0) | 94.6% (+0.7 ± 2.2) | 89.2% (−4.0 ± 2.7) |
| YES | `luck20` | 89.2% (−4.5 ± 3.7) | 94.6% (+1.5 ± 2.4) | 93.2% (−0.7 ± 2.9) |
| YES | `a2p` | 91.9% (−1.7 ± 3.7) | 93.2% (−0.1 ± 2.7) | 91.9% (−1.8 ± 2.0) |
| NO (158 per cell) | `luck10` | 92.4% (−1.9 ± 1.5) | 92.4% (−2.1 ± 1.4) | 93.0% (−1.0 ± 1.8) |
| NO | `luck20` | 91.8% (−2.2 ± 2.1) | 93.7% (−0.9 ± 1.7) | 92.4% (−1.9 ± 2.2) |
| NO | `a2p` | 93.0% (−1.9 ± 2.0) | 92.4% (−2.0 ± 1.4) | 92.4% (−1.1 ± 2.4) |

The two luck windows disagree with each other on YES legs (hot is worst on the 10-game measure, cold is worst on the 20-game measure). Nothing is significant.

Slopes of `hit − ask` per standard deviation of the twin (luck measures scaled by `sqrt(m20 + 1)` and clipped at ±3 SD; `a2p` unclipped):

| Panel | Legs | `luck10` | `luck20` | `a2p` |
|---|---:|---:|---:|---:|
| YES, all asks | 676 | +1.1 ± 0.8 | +4.3 ± 1.3 | −1.3 ± 1.9 |
| YES, ask 0.90+ | 222 | −2.2 ± 1.7 | +3.1 ± 2.6 | −0.3 ± 2.4 |
| NO, all asks | 1,252 | −1.1 ± 1.3 | −3.1 ± 1.7 | −1.4 ± 1.5 |
| NO, ask 0.90+ | 474 | −0.1 ± 1.2 | +0.7 ± 2.0 | −0.5 ± 2.0 |

Values are points of hit rate per SD.

**Direction-signed test.** Flip the sign of luck on YES legs so that a positive slope always means "hot teammate shooting regresses, as the hypothesis says":

| Panel | Legs | `luck10` | `luck20` |
|---|---:|---:|---:|
| All asks | 1,928 | −1.3 ± 0.8 | −3.7 ± 1.1 |
| Ask 0.90+ | 696 | +0.7 ± 0.8 | −1.2 ± 1.0 |
| Ask under 0.90 | 1,232 | — | −5.1 ± 1.5 |
| All asks, through Dec 11 | 753 | — | −4.5 ± 1.6 |
| All asks, after Dec 11 | 1,175 | — | −3.0 ± 1.4 |

Against the market the 20-game measure points the **wrong way**: players whose teammates have been shooting hot went on to record more assists than the ask implied, not fewer. It is confined to asks under 0.90 and is null in the 90%+ zone. Three cautions before reading it as a signal in the opposite direction:

- The high-luck group is 185 legs from only 23 players (mean 5.9 assists); the low-luck group is 114 legs from 20 players. Date clustering does not correct for the same players recurring.
- The expected FG% is shrunk toward the league, so on a team of good shooters part of "luck" is lasting teammate quality.
- It fails the chronological test below.

### 7.3 Fit on the first half, score on the second

Slope fit on the 8 dates through Dec 11 (753 legs), then applied as an adjustment to the ask on the 7 later dates (1,175 legs):

| Probability | Brier, all test legs | Change vs ask | Ask 0.90+ (435 legs) | Ask under 0.90 (740 legs) |
|---|---:|---:|---:|---:|
| Ask | 0.1243 ± 0.0071 | — | 0.0710 | 0.1556 |
| Production calibrated p | 0.1245 | — | — | — |
| Ask + fitted `luck20` adjustment | — | −0.0003 ± 0.0006 | +0.0006 ± 0.0006 | −0.0009 ± 0.0008 |
| Ask + fitted `luck10` adjustment | — | +0.0002 ± 0.0006 | +0.0009 ± 0.0005 | — |
| Ask + hypothesis-direction shift of 0.4 points per SD | — | +0.0001 ± 0.0001 | — | — |

No adjustment improves on the raw ask, and in the 90%+ zone both fitted adjustments are worse.

### 7.4 Flags at asks of 0.90 and up

| Flag | Legs | Hit rate | Hit minus ask |
|---|---:|---:|---:|
| YES with hot teammates (`luck10` ≥ 0.20) | 42 | 88.1% | −4.8 ± 3.5 |
| NO with cold teammates (`luck10` ≤ −0.10) | 55 | 96.4% | +1.6 ± 2.1 |
| NO with hot teammates (`luck10` ≥ 0.20) | 54 | 92.6% | −0.8 ± 3.4 |

The first row is the hypothesis in its purest form: a 90%+ YES floor on a player riding hot teammates. Five misses in 42. It is 1.4 standard errors from zero and is logged as a shadow flag (section 13), not acted on.

---

## 8. Placed *PROT floors and Dabble legs

### 8.1 Placed assists *PROT legs

87 unique placed legs, 2 void, 85 graded: **72 hit (84.7%) against a mean ask of 0.893.**

| Rung | Legs | Hit | Mean ask |
|---|---:|---:|---:|
| 2+ | 55 | 43 (78.2%) | 0.895 |
| 4+ | 24 | 23 (95.8%) | 0.899 |
| 6+ | 6 | 6 | 0.851 |

| Slate date | Legs | Hit | Miss | Void |
|---|---:|---:|---:|---:|
| Dec 21 | 49 | 38 | 10 | 1 |
| Dec 22 | 5 | 4 | 1 | 0 |
| Dec 23 | 26 | 24 | 1 | 1 |
| Dec 25 | 7 | 6 | 1 | 0 |

Ten of the 13 misses are 2+ rungs on Dec 21. I checked the eight that have box scores on disk: the grades are right (for example 0 assists in 36 minutes, 0 in 29, 0 in 32). Four dates is one bad night plus three ordinary ones, not a calibration estimate.

The eight Dec 21 misses, split by the method in section 11 (assists relative to the 20-game mean):

| Player key | Ask | Mean | Actual | Minutes vs mean | Volume | Conversion | Share | `luck10` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BADEBAYO | 0.86 | 3.25 | 0 | 1.08 | +0.24 | −0.19 | −3.25 | +0.01 |
| ZWILLIAMSON | 0.81 | 3.00 | 0 | 0.86 | +0.13 | −0.37 | −2.80 | −0.21 |
| JMCDANIELS | 0.91 | 4.35 | 0 | 0.92 | −0.55 | +0.16 | −3.95 | −0.20 |
| BBURRIES | 0.91 | 3.00 | 1 | 1.33 | +1.10 | −0.67 | −2.45 | +0.21 |
| QGRIMES | 0.75 | 2.85 | 0 | 0.67 | −0.72 | −0.26 | −1.81 | −0.01 |
| JRANDLE | 0.94 | 4.40 | 1 | 0.65 | −1.93 | +0.31 | −1.75 | +0.11 |
| CBRAUN | 0.75 | 2.42 | 1 | 0.57 | −0.92 | +0.40 | −0.86 | +0.11 |
| ADOSUNMU | 0.91 | 3.00 | 1 | 0.70 | −0.59 | −0.77 | −0.67 | +0.15 |
| **Mean of 8 misses** | | | | 0.85 | −0.41 | −0.17 | −2.19 | |
| Mean of 39 hits | | | | 1.06 | +0.19 | −0.01 | +0.81 | |

49 of the 85 graded legs join to a feature row (41 hits, 8 misses); the rest are players with fewer than 8 earlier games or games not on disk. The split table uses a plainer name key that matches 47 of the 49.

Four of the eight played 70% or less of their usual minutes. Teammate shooting cost them 0.17 assists on average. The twin's pre-game reading was "hot" (positive `luck10`) for five and "cold" for three, so it would not have removed these legs. By `luck10` band, all joined legs: below 0.02, 13 of 17 hit; 0.02 to 0.15, 12 of 15; 0.15 and up, 16 of 17. The hottest band did best, the opposite of the hypothesis, on a sample that proves nothing.

**What this says about protected floors.** A 2+ assists floor fails because the player's own assist count collapses (share) or his minutes do. Neither is a teammate-conversion event. *PROT stays mandatory on every YES player prop; nothing here argues otherwise, and the clause is what paid on these.

### 8.2 Dabble assist-family legs

122 graded NBA legs (assists 77, points + rebounds + assists 33, rebounds + assists 8, points + assists 4). 56 fall inside the feature window.

| Stat | Side | Legs | Hit | Hot (`luck10` ≥ 0.05) | Cold (`luck10` ≤ −0.02) |
|---|---|---:|---:|---|---|
| Assists | Less | 27 | 13 (48%) | 4 of 9 | 8 of 15 |
| Assists | More | 9 | 7 | 6 of 7 | 0 of 1 |
| Combination stats | Less | 5 | 3 | 1 of 2 | 2 of 3 (all others) |
| Combination stats | More | 15 | 8 | 1 of 4 | 7 of 11 (all others) |

The 27 assists unders carried a mean model probability of 0.64 and hit 48%; that gap is a Dabble-engine matter already covered by CLA-111 and has no pattern by twin. Too few legs to say more. A 16-leg slip is unchanged by this work.

---

## 9. Tail-total boosters

The team-level version of the idea: if a team's recent shooting has run above its season rate, is the game total more likely to land far from the close?

Per team with 10+ earlier games: `luck = 3 × (3PA per game, last 10) × (3P% last 10 − 3P% season) + 2 × (2PA per game, last 10) × (2P% last 10 − 2P% season)`, in points per game. Game value = home + away. Also the two teams' summed season assist rate (assists per made field goal) as a ball-movement measure. 188 games on 30 dates.

| Tercile of combined shooting luck | Games | Total minus close | Over by 15+ | Under by 15+ |
|---|---:|---:|---:|---:|
| Cold (below −0.64) | 62 | +1.0 ± 2.1 | 22.6% ± 5.8 | 19.4% ± 4.8 |
| Middle | 63 | +3.6 ± 1.9 | 28.6% ± 4.9 | 14.3% ± 3.4 |
| Hot (above +1.60) | 63 | +0.8 ± 1.6 | 20.6% ± 3.3 | 14.3% ± 5.0 |
| All | 188 | +1.8 ± 1.1 | 23.9% ± 2.3 | 16.0% ± 2.8 |

| Tercile of combined assist rate | Games | Total minus close | Over by 15+ | Under by 15+ |
|---|---:|---:|---:|---:|
| Low (below 1.288) | 62 | +3.9 ± 2.3 | 25.8% ± 5.3 | 12.9% ± 5.7 |
| Middle | 63 | +1.3 ± 1.6 | 25.4% ± 3.7 | 15.9% ± 4.3 |
| High (above 1.330) | 63 | +0.3 ± 1.9 | 20.6% ± 4.0 | 19.0% ± 5.1 |

Slopes: total minus close moves −0.07 ± 0.35 points per point of shooting luck (the luck has an SD of 2.9 points), and −1.7 ± 1.0 points per 0.05 of assist rate. Neither is distinguishable from zero and no tail rate differs between terciles by more than its error. The closing total already contains recent shooting. **No booster filter.**

---

## 10. Why the effect cannot be large, and what the real feed could add

### 10.1 Variance budget for one game of assists

| Component | Variance (all players) | Share | Creators, mean 5+ |
|---|---:|---:|---:|
| Tonight's assists minus the 20-game mean | 3.55 | 100% | 7.83 |
| Tonight: assist share of teammate makes | 2.65 | 75% | 5.34 |
| Tonight: on-floor teammate attempts (minutes, pace) | 0.60 | 17% | 1.39 |
| Tonight: teammate conversion | 0.35 | 10% | 1.11 |
| Sampling error of the 20-game mean (about mean / 20) | 0.21 | 6% | — |
| Conversion luck inside the 20-game mean (`luck20`) | 0.008 | 0.2% | 0.022 |

The three "tonight" rows sum to 3.60 against 3.55; their covariances are small.

A potential-assist feature can only repair the last row. It is 0.2% of what decides a leg. Three quarters of the variance is whether tonight's makes happen to come off this player's passes, which no pre-game passing statistic foresees.

### 10.2 The largest shift a perfect correction could make

The fitted weight on `z` is −0.85 for floors and −1.41 for ceilings (fold 4). For a creator averaging 6.5 assists, one SD of `luck20` is 0.147 assists per game, which moves `z` by 0.054:

| Case | Floor at 93% | NO ceiling at 93% |
|---|---:|---:|
| One SD of `luck20`, full regression | 0.30 points | 0.49 points |
| Same, at the measured slope of 1.31 | 0.39 points | 0.65 points |
| 90th-percentile creator on `luck10` (+0.36 at the measured slope of 0.65) | 0.47 points | 0.79 points |

So even where the feature is at its strongest, the right correction is under one point on a 93% leg. In dollars: on a $4.98 ticket at a 50x multiple with a 2% chance of cashing, moving one leg from 93.0% to 93.5% raises the expected return by about $0.03.

To see a 0.5-point difference between two groups of 93% legs at conventional power takes about 41,000 legs per group (`2 × (1.96 + 0.84)² × 0.93 × 0.07 / 0.005²`), before allowing for clustering. The real panel has 696 legs at asks of 0.90 and up. This test could never have confirmed the effect at its true size; what it can do, and did, is rule out an effect large enough to act on.

### 10.3 Upper bound for the tracked statistic (inference, not measured)

A true potential-assist count sees the passes that led to misses, which the twin cannot. Its best case is a more precise estimate of the player's rate: about 2.3 potential assists per assist means the 20-game mean's sampling variance falls from roughly 0.21 to roughly 0.09. That removes about 3% of next-game variance, or 1.7% of the predictive standard deviation, which moves a 93% leg by about 0.3 points. Shrinking the 20-game mean toward the season mean buys the same precision for free.

Passes made could in principle flag a role change sooner than assists do. That is the one channel this report cannot bound, and it is the only reason to look again if the feed is ever archived (section 13.5).

---

## 11. Post-mortem split (the part worth keeping)

For a settled assists leg, with the player's prior share `s_t = A_t(20) / TM_t(20)` and tonight's on-floor teammate attempts `ta_t` and makes `tm_t`:

```
expected_from_attempts = Σ_t s_t × ta_t × xFG_t
expected_from_makes    = Σ_t s_t × tm_t

volume     = expected_from_attempts − (m20 − luck20)   teammates took more or fewer shots with him on the floor
conversion = expected_from_makes − expected_from_attempts   they made more or fewer of them than expected
share      = assists − expected_from_makes             he assisted more or fewer of the makes than his prior share
base       = −luck20                                   the prior mean was itself inflated or deflated

volume + conversion + share + base = assists − m20     (exact)
```

Measured on the walk-forward legs:

| Group | Legs | Assists minus mean | Volume | Conversion | Share | Minutes vs mean | Largest part: share / volume / conversion |
|---|---:|---:|---:|---:|---:|---:|---|
| Floor misses, base p 0.90+ | 28 | −4.53 | −0.85 | −0.33 | −3.28 | 0.87 | 23 / 4 / 1 |
| Floor hits, base p 0.90+ | 650 | +0.30 | −0.04 | +0.22 | +0.19 | 1.02 | — |
| All floor-region misses | 202 | −3.36 | −0.68 | −0.24 | −2.40 | 0.90 | 153 / 42 / 7 |
| Ceiling busts, NO p 0.90–0.98 | 171 | +4.46 | +0.58 | +0.38 | +3.52 | 1.23 | 164 / 2 / 5 |
| Ceiling holds, NO p 0.90–0.98 | 3,000 | −0.19 | −0.01 | +0.04 | −0.21 | 1.02 | — |
| All ceiling busts, NO p 0.75+ | 418 | +4.15 | +0.58 | +0.43 | +3.15 | 1.20 | 376 / 17 / 25 |

Reading it:

- **A dead 90%+ assists floor is a share event 72% of the time by size** (−3.28 of −4.53), a volume event 19% and a conversion event 7%. A quarter of the 28 missed floors played under 80% of their usual minutes. Across all 28, teammates shot 42.3% with the player on the floor against 45.3% expected.
- **A ceiling bust is the mirror image:** 79% share, 13% volume, 9% conversion. Half of the busts played more than 115% of their usual minutes, and on-floor teammates shot 49.9% against 44.3% expected. Hot teammates help a bust along but rarely cause one.
- For the loss autopsy this replaces "teammates went cold" as a default explanation. It was the main driver in 1 of 28 high-confidence floor misses.

---

## 12. Effect on each priority in the brief

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Twins do not rank 90%+ assists floors. Floors die on share and minutes. *PROT assists floors hit 72 of 85, with 10 of 13 misses on one date | No change. *PROT stays mandatory on every YES player prop; Protected Picks stay enabled on every Kalshi parlay |
| Right-tail breakouts | Ceiling busts are 79% share. No twin predicts them; cold-teammate players busted **less** (+2.2 ± 1.2), against the hypothesis | No YES tilt, no NO veto |
| NO ceilings | Brier unchanged or worse in every arm. Real NO legs at 0.90+ run 1.7 points under the ask regardless of twin tercile | No change. If a safer ceiling rung is at its exposure cap, switch to a different player as the standing rule says; the twins give no ranking among replacements |
| Independent tail-total and spread boosters | Team shooting luck and assist rate do not move the total against the close | No booster filter |
| Dabble 16-leg accuracy | 36 joined assists legs, no pattern | No change; slips stay at exactly 16 legs |
| Combo multiplier efficiency | Best case under one point on one leg, about $0.03 on a $4.98 ticket | Not worth a model term |
| Pre-bet audit | Nothing to check before placement | None |
| Post-mortem audit | Volume / conversion / share split is exact and informative | Adopt as shadow fields (section 13) |

**Other core sports.** NFL, NCAAF and MLB have no assist statistic. NHL play-by-play credits assists only on goals, with no shot assists or passes, so there is no potential-assist analogue to build. NCAAB play-by-play (`data/cbb/summaries`) was not examined for on-floor counts because no NCAAB assists legs are placed. Nothing was tested outside the NBA and nothing is proposed.

A text search of `research/live_snipe/preplacement_gate.py` for "assist" and "KXNBAAST" during this run found no assists-specific rule, so there is no gate threshold for these features to interact with.

---

## 13. Implementable output

### 13.1 What to build

A shadow logger and post-mortem annotator. It writes rows; it never changes a probability, a stake, a leg list or a gate decision.

- Prototype: `research/claude_architect/reports/CLA-140_scripts/cla140_potential_assist_twin.py` (lineup tracker, twin features, post-mortem split, shadow row, `--selftest`). **It has not been executed**; the runner refused Python. Run the self-test and diff `--build` output against `feat140.jsonl` before trusting it.
- Reference implementation that did run: the three `jq` programs in `CLA-140_scripts/README.md` sections 1–3.

### 13.2 Pseudocode

```
for each NBA slate date D, before first tip:
    rows   = per-player on-floor counts for every game with tip < D      # game_counts()
    league = on-floor teammate FG% by shot type over rows                # league_rates()
    for each assists leg under consideration (YES or NO, *PROT or not):
        hist = that player's rows, oldest first
        f    = features(hist, league)          # None if < 8 games or < 12 mean minutes
        write shadow_row(leg, f)               # action is always "none"

after settlement:
    for each shadow row with a final box score:
        tonight = that player's row for the game
        append postmortem(f, tonight)          # pm_vol, pm_conv, pm_share, pm_class
```

### 13.3 Thresholds (shadow labels only)

| Label | Rule | Share of 90%+ real legs | Result so far |
|---|---|---:|---|
| `flag_hot_conv` | `luck10 ≥ 0.20` | 42 of 222 YES, 54 of 474 NO | YES −4.8 ± 3.5; NO −0.8 ± 3.4 |
| `flag_cold_conv` | `luck10 ≤ −0.15` (the real-leg table in 7.4 used −0.10) | 55 of 474 NO at −0.10 | NO +1.6 ± 2.1 |
| `pm_class` | Largest of `|pm_vol|`, `|pm_conv|`, `|pm_share|` | — | Section 11 |

Constants: window 20 games; short windows 10 and 5; minimum 8 earlier games and 12 mean minutes; shrinkage 150 attempts per shot type; putbacks and tips excluded.

### 13.4 Shadow-output schema

One JSON object per line, file `data/shadow/cla140_pa_twin/<slate_date>.jsonl` (path is a suggestion; nothing was created).

| Field | Type | Written | Note |
|---|---|---|---|
| `schema` | string | pre-game | `cla140_pa_twin_v1` |
| `ts_utc`, `slate_date` | string | pre-game | `ts_utc` must precede tip |
| `sport`, `stat` | string | pre-game | `NBA`, `assists` |
| `ticker`, `player_id`, `player`, `team`, `opp` | string | pre-game | ESPN athlete id |
| `rung`, `side`, `is_prot` | int, string, bool | pre-game | `is_prot` true for every YES player prop |
| `ask`, `bid`, `width` | float | pre-game | Analyse only `width < 0.05` |
| `twin_status` | string | pre-game | `ok` or `no_features` |
| `n_prior`, `n20`, `m20`, `min20`, `r36` | number | pre-game | Baselines |
| `pa36_tw`, `conv20_tw`, `xconv_tw` | float | pre-game | Potential-assist twin and conversion |
| `luck20_tw`, `luck10_tw`, `luck5_tw`, `mu_delucked` | float | pre-game | Conversion luck, de-lucked mean |
| `a2p_tw`, `ash_tw`, `mix3_tw` | float | pre-game | Assist-to-pass twin, assist share, three-point mix |
| `flag_hot_conv`, `flag_cold_conv` | bool | pre-game | Labels only |
| `action` | string | pre-game | Always `none` |
| `result`, `ast`, `min` | number | post-game | Settlement |
| `pm_total`, `pm_vol`, `pm_conv`, `pm_share`, `pm_base`, `pm_min_ratio`, `pm_class` | number, string | post-game | Section 11 |

### 13.5 Promotion criteria

The twins are rejected. They, or a true tracked feed, may be re-proposed only if **all** of the following hold, stated in advance:

1. **Data.** 40 or more slate dates with every feature stamped before tip. For a tracked feed, daily archives with fetch times; a single end-of-period snapshot does not count.
2. **Ladder.** The de-lucked arm lowers out-of-fold Brier in both regions at base probability 0.90+, each by 0.0010 or more with a date-clustered paired z of −2.5 or beyond, and the 0.90+ calibration gap does not widen.
3. **Real legs.** On 1,500 or more assists legs with ask 0.90+ and quote width under 5 cents (696 today), flagged legs trail unflagged legs by 3 points or more in hit-minus-ask, z of 2.5 or beyond, same sign in both chronological halves, and still significant with errors clustered by player.
4. **Action limits.** A promoted rule may only skip a leg and substitute a different player. It may never drop to a tighter rung, remove *PROT, disable Protected Picks, or shorten a Dabble slip from 16 legs.

**Stop rule.** After 30 further dates, if the direction-signed slope at ask 0.90+ is still inside ±1 point per SD, stop writing the two flags and keep only the post-mortem fields.

Criterion 3 is deliberately hard to meet: section 10.2 says the true effect is under one point, so a 3-point gap would mean the mechanism is something other than conversion luck, which is exactly what would be worth knowing.

---

## 14. Limitations

1. **Twins, not the tracked statistic.** Potential assists here are assists divided by on-floor teammate FG%. Passes that led to misses by a specific shooter are invisible, and so is every pass that did not end in a shot. The assist-to-pass twin has no pass count at all.
2. **One season, 35 feature dates, 15 real-leg dates.** Standard errors with 15 clusters are themselves imprecise.
3. **Player concentration.** Luck is measured in assists per game, so creators fill both tails. The real-leg contrast in 7.2 rests on about 23 players per tail.
4. **"Expected shooters" is season-to-date, not tonight's lineup.** A proper version would weight tonight's expected rotation by each teammate's own shooting. Given section 10.1 that refinement targets 0.2% of the variance and was not built.
5. **Lineup inference.** Period-start lineups are inferred from first appearances; 0.5% of player-games are more than a minute off the box score.
6. **Closing totals** in section 9 are ESPN pick-center values and were not audited against a book.
7. **Multiple comparisons.** About 90 cells and slopes are shown. Two or three beyond two standard errors is what chance delivers.
8. **The Python prototype is unexecuted.**

---

## 15. Reproduction

Everything is under `research/claude_architect/reports/CLA-140_scripts/`:

| File | Content |
|---|---|
| `README.md` | Field guide, the exact `jq` programs, checks and traps |
| `ev140.jsonl`, `pg140.jsonl` | Event extract and per-player on-floor counts (344 games, 7,578 player-games) |
| `feat140.jsonl` | Strictly-prior twin features (3,636 rows) |
| `oof_floor.jsonl`, `oof_ceil.jsonl` | Fold weights and out-of-fold rung probabilities |
| `legs140.jsonl`, `prot140.jsonl` | Real Kalshi assists legs and placed *PROT legs joined to the twins |
| `cla140_potential_assist_twin.py` | Unexecuted Python port |

Inputs read: `data/raw/nba_v2/summary/*.json`; extracts from CLA-053, CLA-085, CLA-088, CLA-093 and CLA-102. No SQLite database, parquet file or network source was opened. No production file was touched.
