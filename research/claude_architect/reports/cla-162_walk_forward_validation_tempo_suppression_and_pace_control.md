# CLA-162 — Walk-Forward Validation: Tempo Suppression and Pace Control

Claude Architect, Worker 7 · written 2026-12-27 (00:27–00:55 PT) · research only, nothing placed, no production file touched

## 1. Verdict

**Reject tempo suppression and pace control as a leg-selection or calibration input.** Defensive tempo suppression is real and measurable, but it is fully additive, already inside the closing total and the market-implied team total, and it does not move the hit rate or calibration of any 90%+ leg class tested. One side finding, a turnover signal that sits in the same catalog entry, goes to shadow as a veto flag. Nothing is promoted to production.

| Leg class | Sample | Result | Verdict |
|---|---|---|---|
| NCAAB tail totals, walk-forward (8 features) | 981 test games, 7,848 leg rows | No feature lowers Brier score; best is −0.00006 (z −0.34), four are significantly worse | **Reject** |
| NCAAB tail totals, dispersion | 1,414 games | No feature predicts the size of the miss against the close (all \|z\| < 1.5) | **Reject** |
| Real Kalshi NCAAB total legs at 90¢+ | 1,159 legs | Suppression, pace control, expected pace: no slope against the mid (\|z\| ≤ 1.2) | **Reject** |
| Real Kalshi NCAAB spread and moneyline legs at 90¢+ | 633 and 124 legs | No slope on expected pace or suppression (\|z\| < 1) | **Reject** |
| NCAAB player points and rebound floors and ceilings | 6,003 player legs | Raw 4-point effect disappears once the implied team total is in the baseline (Brier change 0.00000) | **Reject** |
| NBA floors (YES) at 90¢+ ask | 861 real legs | Opponent pace: slope −0.10 (z −0.9), wrong sign for the hypothesis | **Reject** |
| NBA ceilings (NO) at 90¢+ ask | 2,249 real legs | Slope 0.00 (z 0.0) overall; one cell (assists) moves against the hypothesis | **Reject**; assists logged only |
| NBA, NFL, NCAAF tail totals | 266, 1,585 and 158 games | Pace is priced (NFL r = 0.21 with the total line); nothing left in the residual | **Reject** |
| Dabble 16-leg slips (NBA legs) | 247 graded legs | Slope +0.07 (z 0.6) | **Reject** |
| NCAAB YES Over total legs 15–24 points below the close, in games with a high expected steal rate | 363 flagged of 981 test games; 223 flagged of 600 real legs | Flagged legs hit 85.1% against 90.8% (z −2.3) walk-forward; 87.0% against a 92.0¢ ask on real legs (z −1.9) | **Shadow** veto flag; not promoted |

Why the shadow flag is not promoted: it is one of 27 residual tests, it is absent in November, every confirmation draws on the same December games, and a calibrated probability built from it does not beat the baseline (Brier change −0.00003 on the 90%-class rungs). It earns a pre-registered forward test (section 10.4), not a rule.

NHL was not re-tested (earlier briefs already found shot-attempt volume priced). MLB has no possession clock, so the topic does not apply.

## 2. What the topic claims and how it was turned into tests

The catalog entry (`research/discovery/niche_micro_stats_catalog.md:89`, NCAAB-04) reads: compare raw and adjusted tempo and estimate how much the opponent suppresses possessions, especially against fast teams, with steal and non-steal turnover rates as supporting columns. That splits into five testable claims.

1. A defence can lengthen its opponent's possessions, and this persists (suppression exists).
2. Suppression bites harder against fast offences (an interaction, not just a sum).
3. One team dictates the pace of a game (pace control).
4. The gap between raw and adjusted tempo carries information.
5. Any of the above changes whether a 90%+ leg hits, beyond what the closing line and the Kalshi quote already say.

Claims 1 to 4 are about basketball. Claim 5 is the only one that matters for a parlay leg, so every feature was carried through to tail totals, spreads, player floors and ceilings, and real Kalshi and Dabble legs.

CLA-119 already tested adjusted tempo, tempo mismatch and the slower team's influence on NCAAB totals and found nothing. This brief does not repeat that. It adds the split of tempo into an offensive and a defensive part, the interaction, a team-level control coefficient, the turnover columns, player legs, and the other sports.

## 3. Data, leak control and method

### 3.1 Sources

All work used `jq` on files already on disk. Python and DuckDB are refused in this runner, so the prototype in section 10 has not been executed.

| Use | File | Rows |
|---|---|---|
| NCAAB games, closes, as-of tempo twin | `CLA-119_scripts/kt_rows.jsonl` | 2,231 games, Nov 1–Dec 23, 2026 |
| NCAAB possession lengths and steals per game | `CLA-069_scripts/game_feats_2027.jsonl`, `pbp_game_2027.jsonl` | 2,746 and 2,757 |
| Real Kalshi NCAAB total legs | `CLA-119_scripts/kal_tot2.jsonl` | 6,137 (Dec 3–23) |
| Real Kalshi NCAAB spread and moneyline legs | `CLA-090_scripts/legs_fl.jsonl` | 5,376 and 383 |
| Placed NCAAB total legs | `research/loss_autopsy/legs_all.jsonl` | 643 ticket-leg rows |
| NCAAB player legs with implied team total | `CLA-069_scripts/legs_p_v3.jsonl` | 7,590 per family |
| Real Kalshi NBA prop legs | `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 (Dec 3–25) |
| NBA as-of pace | `CLA-085_scripts/nba_feat.jsonl` | 344 games |
| NFL as-of plays per game | `CLA-086_scripts/nfl_feat.jsonl` | 7,504 games (pace from 2020) |
| NCAAF plays and closes | `CLA-086_scripts/cfb_team_plays.jsonl`, `CLA-062_scripts/gx.jsonl` | 311 games |
| Dabble legs | `CLA-088_scripts/legs_u.jsonl` | 1,089 (523 NBA) |
| Vendor check only | `data/_guardian_paid_feeds/kenpom/2026-12-26/` | 365 teams |

The new feature table is `CLA-162_scripts/ts_feat.jsonl`: 2,224 NCAAB game rows and 365 team rows. Its build program is printed in full in `CLA-162_scripts/README.md`.

### 3.2 The vendor file cannot be used directly

The KenPom folder holds a single snapshot dated 2026-12-26. Joining it to earlier games lets each game see its own result (CLA-085 and CLA-119 measured a spurious 0.49 correlation from that alone). Every feature here is therefore rebuilt from box scores and play-by-play of games on **earlier Eastern dates only**: a date's features are written before that date's games enter the state.

The rebuilt columns match the vendor snapshot closely at the end of the sample, so the test is a fair test of the vendor's numbers:

| Rebuilt column | Vendor column | Correlation, 365 teams |
|---|---|---:|
| Raw possessions per 40 minutes | `Tempo` | 0.999 |
| Steals forced per opponent possession | `StlRate` | 0.998 |
| Steals allowed per own possession | `OppStlRate` | 0.997 |
| Non-steal turnovers forced | `OppNSTRate` | 0.997 |
| Non-steal turnovers committed | `NSTRate` | 0.996 |
| Offensive plus defensive possession-length effect | `AdjTempo` | −0.974 |

The vendor's raw-minus-adjusted tempo gap has a standard deviation of only 0.89 possessions across teams, so there is little room for it to matter.

### 3.3 Feature definitions

All are as-of. "Effect" means a ridge-shrunk deviation from the league mean, solved jointly for all teams so that a team's number is net of its opponents.

| Name used below | Key | Definition |
|---|---|---|
| Expected pace | `P` | CLA-119's as-of twin: league possessions per 40 minutes plus both teams' tempo effects |
| Offensive possession-length effect | `O` | Seconds a team's offence adds to a possession against an average defence. Shrinkage: 3 games |
| Defensive possession-length effect (suppression) | `D` | Seconds a team's defence adds to an average opponent's possession. Shrinkage: 3 games |
| Suppression sum | `dsup` | `D_home + D_away` |
| Offence-length sum | `osl` | `O_home + O_away` |
| Tempo product | `ixT` | Product of the two teams' tempo effects (tests "especially against fast teams") |
| Pace-control term | `cx` | `(c_home − c_away) × (t_home − t_away) / 2`, where `c` is a team's shrunk slope of past pace residuals on its tempo gap to the opponent. Positive `c` means games drift toward that team's own pace |
| Expected steal rate | `sx` | Mean of the two offences' expected steals per possession: `(forced_home + allowed_away + forced_away + allowed_home)/2 − league rate`. Each rate is shrunk with 700 possessions of league prior |
| Expected non-steal turnover rate | `nx` | Same construction |
| Schedule tempo gap | `sch` | Raw mean tempo minus adjusted tempo, both teams summed |

### 3.4 Scoring

- **Feature set:** the 1,414 lined games (Nov 15–Dec 23) where both teams had at least four earlier games; 485 in November, 929 in December.
- **Walk-forward folds:** test weeks start Nov 29, Dec 6, Dec 13 and Dec 20. Training is every earlier feature-set game: 433, 754, 1,002 and 1,249 games. Test: 321, 248, 247 and 165 games, 981 in total.
- **Tail legs:** NO Over at the close plus k points hits when the total finishes at or below it; YES Over at the close minus k hits when the total finishes at or above it; k = 10, 15, 20, 25.
- **Baseline:** the pooled hit rate of that rung in the training games. **Challenger:** a logistic model adding one standardised feature (ridge 4 on the slope), fitted on the training games only.
- **z** is always an estimate divided by a standard error clustered by date (by game where stated). **Brier change** is challenger minus baseline, so negative is better.
- Real legs are reduced to one leg per game and side before scoring, so a ladder of rungs on one game does not count as several observations.

## 4. Does suppression exist, and who controls pace?

### 4.1 Suppression is real, persistent and purely additive

Each game gives two observations: an offence's mean possession length against a defence (2,828 observations).

| Predictor of realised possession length | Slope | r | z |
|---|---:|---:|---:|
| Offence's own as-of effect | 1.12 | 0.584 | 40.8 |
| Defence's as-of suppression effect | 0.81 | 0.246 | 10.4 |
| Sum of the two | 1.11 | 0.647 | 44.9 |

The additive model cuts the error in possession length from 1.96 to 1.51 seconds. The offence matters more: team-level standard deviation is 1.09 seconds for offence and 0.63 for defence, and the two are only weakly related (r = −0.28).

"Especially against fast teams" fails. The product of offence and defence effects adds nothing to the additive model (slope −0.047, z −0.87). Against fast offences the suppression slope on the leftover is +0.05 (z 0.6, 907 observations), meaning a slow-making defence slows a fast team by exactly what the sum predicts. The only departure is mild saturation when a slow offence meets a suppressing defence (slope −0.19, z −2.3, 899 observations): the shot clock caps how slow it can get.

### 4.2 Pace control

| Feature | SD | Pace residual (possessions): r (z) | Total minus close: r (z) | Size of miss \|total − close\|: r (z) |
|---|---:|---:|---:|---:|
| Expected pace | 3.25 | −0.008 (−0.3) | 0.006 (0.2) | 0.002 (0.1) |
| Suppression sum | 0.86 s | 0.082 (3.0) | −0.006 (−0.3) | −0.027 (−1.1) |
| Offence-length sum | 1.51 s | −0.049 (−2.0) | 0.000 (0.0) | 0.013 (0.6) |
| Tempo product | 5.02 | −0.019 (−0.6) | −0.014 (−0.6) | 0.029 (1.1) |
| Pace-control term | 1.21 | 0.053 (1.6) | 0.060 (2.6) | 0.034 (1.5) |
| Expected steal rate | 0.008 | −0.076 (−3.2) | −0.069 (−2.5) | −0.003 (−0.1) |
| Expected non-steal turnover rate | 0.007 | −0.061 (−3.0) | −0.008 (−0.4) | 0.020 (0.8) |
| Schedule tempo gap | 1.99 | −0.030 (−1.1) | −0.029 (−1.1) | 0.011 (0.5) |

1,414 games. The pace residual is realised possessions per 40 minutes minus expected pace (SD 4.41). The total residual has SD 16.8 points.

Reading the table:

- **Pace is additive.** The tempo twin already explains pace with a slope of 1.00 (z 29). The tempo product is null, confirming CLA-119.
- **Splitting tempo into offence and defence adds almost nothing to pace.** A second of suppression is worth 0.41 extra possessions against the twin, which is 0.35 possessions per standard deviation, under 1% of the residual variance.
- **Team-level pace control is not stable.** The control term predicts the pace residual in November (r = 0.127, z 3.3) and not in December (r = 0.029, z 0.7). Its link to the total is not monotone: mean residual by quintile is −1.0, +1.3, +1.0, −1.1, +1.6 points.
- **Nothing predicts the size of the miss.** No feature, and neither the total line nor the spread, moves \|total − close\|. A fixed-distance tail leg is not safer in a slow or suppressed game.
- The expected steal rate stands out on the signed total residual. Section 7 follows it up.

## 5. NCAAB tail totals, walk-forward

### 5.1 Baseline calibration

The baseline, a pooled training hit rate per rung, is already close on the 981 test games:

| Rung | Baseline probability | Realised |
|---|---:|---:|
| NO Over + 10 | 73.5% | 73.4% |
| NO Over + 15 | 81.6% | 83.4% |
| NO Over + 20 | 87.4% | 89.7% |
| NO Over + 25 | 92.0% | 93.6% |
| YES Over − 10 | 73.9% | 71.8% |
| YES Over − 15 | 82.3% | 81.1% |
| YES Over − 20 | 89.8% | 88.7% |
| YES Over − 25 | 94.2% | 93.8% |

### 5.2 Challenger against baseline

Brier change × 100,000, with z in brackets. Negative is better. Each cell is 981 test games.

| Feature | NO+10 | NO+15 | NO+20 | NO+25 | YES−10 | YES−15 | YES−20 | YES−25 | Pooled (7,848) | 90% class, k ≥ 20 (3,924) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Expected pace | +25 (1.0) | +69 (2.2) | +41 (1.6) | +21 (1.9) | +7 (0.2) | +4 (0.7) | +3 (0.8) | +1 (0.4) | +22 (1.7) | +17 (1.9) |
| Suppression sum | +5 (0.6) | +27 (0.6) | +68 (1.7) | +39 (1.6) | +137 (1.6) | +131 (2.4) | +23 (1.0) | +9 (0.9) | +55 (3.1) | +35 (2.4) |
| Offence-length sum | +25 (0.8) | +38 (1.9) | +12 (1.1) | +7 (1.5) | +51 (0.7) | +51 (1.4) | +5 (0.4) | +6 (0.5) | +25 (1.4) | +7 (1.2) |
| Tempo product | +69 (1.8) | +14 (1.1) | +40 (1.7) | +16 (1.4) | −5 (−0.9) | +2 (0.2) | +46 (1.3) | +13 (0.7) | +24 (2.5) | +29 (2.1) |
| Pace-control term | 0 (0.0) | +14 (0.4) | +9 (0.3) | −31 (−0.8) | −18 (−0.6) | −35 (−1.5) | +4 (0.3) | +8 (1.8) | −6 (−0.3) | −3 (−0.2) |
| Expected steal rate | −14 (−0.3) | 0 (0.0) | +14 (1.6) | +28 (2.5) | +47 (0.9) | −31 (−1.3) | −53 (−1.5) | 0 (0.1) | −1 (−0.1) | −3 (−0.3) |
| Non-steal turnover rate | +11 (0.9) | +7 (0.7) | +39 (1.1) | +21 (0.9) | +82 (1.7) | +29 (2.2) | −13 (−1.1) | +5 (0.9) | +23 (2.5) | +13 (0.8) |
| Schedule tempo gap | +36 (1.5) | +59 (2.8) | +18 (1.6) | +11 (2.3) | +13 (1.5) | +8 (0.8) | −5 (−0.4) | 0 (−0.1) | +17 (2.6) | +6 (1.1) |

Baseline Brier: 0.12550 pooled, 0.07819 on the 90% class (hit rate 91.4%, log loss 0.2912). Nine of 64 cells improve, none with z below −1.6. Four features are significantly worse when pooled (suppression sum, tempo product, non-steal turnover rate, schedule tempo gap), which is what fitting noise looks like. On the 90% class the best log loss is 0.2911 against 0.2912.

### 5.3 Calibration buckets

Challenger with the suppression sum, all 7,848 leg rows, grouped by its predicted probability:

| Predicted | Rows | Challenger mean | Baseline mean | Realised |
|---|---:|---:|---:|---:|
| under 75% | 1,772 | 73.1% | 73.9% | 72.9% |
| 75–85% | 2,109 | 81.0% | 81.4% | 82.0% |
| 85–90% | 1,756 | 88.1% | 88.1% | 88.6% |
| 90–93% | 1,079 | 91.7% | 91.3% | 91.5% |
| 93–95% | 986 | 94.0% | 93.7% | 93.7% |
| 95%+ | 146 | 95.4% | 94.4% | 93.8% |

Where the challenger moves a leg above 95% the realised rate is 93.8%, no better than the baseline said. The same table for the expected steal rate: 1,303 rows at 90–93% (challenger 91.6%, realised 92.7%), 1,082 at 93–95% (94.1%, 93.5%), 36 at 95%+ (95.2%, 88.9%). Neither sharpens the top bucket.

## 6. Real Kalshi NCAAB legs

### 6.1 Total legs

6,114 tracked legs joined to the feature set; 2,488 had a last pregame ask of 90¢ or more; one per game and side leaves 1,159. They hit 90.0% against a mean ask of 91.9¢ and a mean mid of 90.5¢.

Slope of the hit on each feature, per standard deviation, with the mid as the starting probability. "Signed" flips the feature for NO legs so that positive means the feature pushes the total toward the leg's side.

| Feature | Signed slope (z) | Unsigned slope (z) | Hit rate by signed tercile (low, mid, high) |
|---|---:|---:|---|
| Expected pace | −0.05 (−0.5) | +0.07 (0.8) | 89.9%, 90.7%, 89.4% |
| Suppression sum | −0.12 (−1.2) | −0.03 (−0.4) | 92.7%, 87.8%, 89.4% |
| Offence-length sum | +0.10 (1.0) | −0.06 (−0.8) | 89.1%, 90.4%, 90.4% |
| Tempo product | +0.04 (0.3) | −0.05 (−0.5) | 89.6%, 90.7%, 89.7% |
| Pace-control term | +0.07 (0.8) | −0.02 (−0.4) | 89.6%, 89.9%, 90.4% |
| Expected steal rate | −0.22 (−2.6) | −0.06 (−0.4) | 91.7%, 90.9%, 87.3% |
| Non-steal turnover rate | −0.11 (−1.6) | −0.04 (−0.5) | 91.2%, 90.9%, 87.9% |

Asks are 91.7–92.0¢ in every tercile. No unsigned slope differs from zero, so no feature marks games where both tails are safer. Only the steal rate shows a signed slope.

### 6.2 Spread and moneyline legs

The hypothesis for spreads is that fewer possessions make a favourite less reliable. It fails on every cut.

| Test | Sample | Result |
|---|---|---|
| Size of the margin miss against the spread, on expected pace | 1,414 games | r = 0.032 (z 1.5) |
| Same, on the suppression sum | 1,414 games | r = 0.014 (z 0.4) |
| Heavy favourites (closing win probability 85%+) | 402 games | Won 94.8% against 94.0% implied; slope on expected pace +0.17 (z 1.0); slowest third 93.3%, middle 95.5%, fastest 95.5% |
| Kalshi spread legs, ask 90¢+ | 633 legs (one per game, from 2,774) | Hit 93.2% at 92.6¢; slope on expected pace −0.11 (z −0.7), on suppression +0.01 (z 0.1); terciles 92.9%, 94.3%, 92.4% |
| Kalshi moneyline legs, ask 90¢+ | 124 legs | Hit 95.2% at 95.7¢; slope on expected pace +0.15 (z 0.3); terciles 38/41, 41/41, 39/42 |

## 7. The one lead: a high expected steal rate and totals that finish under

### 7.1 What was seen

Games where both offences are expected to be stripped often finished under the closing total. By quintile of expected steal rate (about 283 games each):

| Expected steals per 100 possessions | Mean total minus close | Finished under | NO Over + 15 | YES Over − 15 | YES Over − 20 |
|---:|---:|---:|---:|---:|---:|
| 9.0 | +2.8 | 45.0% | 79.4% | 84.8% | 92.9% |
| 9.7 | +0.9 | 46.3% | 80.9% | 84.5% | 91.9% |
| 10.1 | +0.5 | 49.5% | 82.7% | 82.0% | 89.4% |
| 10.5 | −1.1 | 51.2% | 84.5% | 77.4% | 84.5% |
| 11.2 | −1.3 | 54.1% | 84.5% | 80.2% | 87.6% |

The gradient is smooth, not a threshold artefact. The driver is the offences' steals-allowed rate (r = −0.079, z −3.6); the defences' steals-forced rate alone does nothing (r = −0.012).

### 7.2 Checks that it is not something else

| Check | Result |
|---|---|
| Does the feature predict steals? | Yes: r = 0.29 with the realised steal rate (z 11.8) |
| Mechanism | Lower scoring per possession (r = −0.13, z −4.8), not fewer possessions (realised pace r = +0.04) |
| Controlling for the spread | r = −0.065 (z −2.4) |
| Controlling for the total line | r = −0.069 (z −2.5) |
| Is the market already moving that way? | Yes: totals fall from open to close in these games (r = −0.088, z −3.8), and the residual against the open is larger (r = −0.082) |
| By month | November −0.012 (z −0.2); December −0.096 (z −3.0) |
| By week (start date, games) | Nov 15 (129) +0.09; Nov 22 (304) −0.03; Nov 29 (321) −0.11; Dec 6 (248) −0.05; Dec 13 (247) −0.11; Dec 20 (165) −0.14 |

The sign is negative in five of six weeks and in each of the last four, and the sharp side of the market leans the same way. It is also absent in November and rests on five weeks of one season.

### 7.3 As a walk-forward flag

Flag a test game when its expected steal rate is in the top third of the training games (cut 10.32–10.39 steals per 100 possessions across folds; 363 of 981 test games flagged).

| Rung | Flagged | Not flagged | Difference | z | Folds with flagged lower |
|---|---:|---:|---:|---:|---|
| YES Over − 10 | 66.7% | 74.8% | −8.1 | n/a | 3 of 4 |
| YES Over − 15 | 78.0% | 83.0% | −5.0 | −1.6 | 4 of 4 |
| YES Over − 20 | 85.1% | 90.8% | −5.7 | −2.3 | 4 of 4 |
| YES Over − 25 | 93.4% | 94.0% | −0.6 | −0.4 | 2 of 4 |
| NO Over + 15 | 86.2% | 81.7% | +4.5 | 1.9 | 3 of 4 flagged higher |
| NO Over + 20 | 89.8% | 89.6% | +0.2 | 0.1 | |
| NO Over + 25 | 95.0% | 92.7% | +2.3 | 2.0 | 3 of 4 flagged higher |

The effect is in the body of the distribution. By 25 points from the close it is gone on the YES side, so it does not touch the 25+ point boosters that CLA-119 measured.

### 7.4 On real Kalshi legs

Cut fixed at 10.33 steals per 100 possessions, the top-third value from games before Dec 3. Legs with an ask of 90¢ or more, one per game and side.

| Side | Group | Legs | Hit | Mean ask | Mean mid | Hit minus ask (z) |
|---|---|---:|---:|---:|---:|---:|
| YES Over | Flagged | 223 | 87.0% | 92.0¢ | 90.8¢ | −5.1 (−1.9) |
| YES Over | Not flagged | 377 | 91.0% | 92.2¢ | 90.9¢ | −1.2 (−1.0) |
| NO Over | Flagged | 212 | 92.0% | 91.8¢ | 90.4¢ | +0.2 (0.1) |
| NO Over | Not flagged | 347 | 89.6% | 91.5¢ | 90.1¢ | −1.9 (−1.1) |

Flagged against unflagged YES legs: −4.0 points, z −1.3. Both half-months agree on the YES side (Dec 3–13: 86.8% against 90.2%; Dec 14–23: 87.3% against 92.6%). The NO side does not hold (Dec 3–13: 93.6% against 89.3%; Dec 14–23: 88.7% against 90.3%).

YES Over legs by distance from the close, one per game:

| Points below the close | Flagged: legs, hit, ask | Not flagged: legs, hit, ask |
|---|---|---|
| 15–19 | 224, 79.9%, 86.6¢ | 375, 85.6%, 86.2¢ |
| 20–24 | 209, 87.6%, 92.3¢ | 354, 91.0%, 92.1¢ |
| 25–29 | 76, 92.1%, 95.9¢ | 131, 94.7%, 95.6¢ |
| 30+ | 15, 100%, 98.3¢ | 29, 100%, 98.4¢ |

Kalshi charges the same price for flagged and unflagged legs at every distance.

A holdout check of the calibration value: the flagged YES legs' shortfall against the mid on Dec 3–13 was 3.3 points more than the unflagged legs'. Subtracting 3.3 points from the mid of flagged YES legs on Dec 14–23 (201 legs, 79 flagged) moves the Brier score from 0.08553 to 0.08502. Production `cal_p` scores 0.08498 on the same legs without any flag. The calibration gain is too small to measure on this sample.

### 7.5 On the legs we actually placed

The loss-autopsy ledger holds 643 NCAAB total ticket-leg rows (Dec 3–21); 571 join to the feature set, 265 unique legs.

| Side | Group | Unique legs | Games | Hit | Mean ask | z (game-clustered) |
|---|---|---:|---:|---:|---:|---:|
| YES Over | Flagged | 58 | 36 | 60.3% | 81.6¢ | −2.5 |
| YES Over | Not flagged | 117 | 60 | 86.3% | 83.8¢ | |
| NO Over | Flagged | 51 | 33 | 78.4% | 87.5¢ | −1.2 |
| NO Over | Not flagged | 39 | 28 | 89.7% | 88.3¢ | |

Twelve of the 36 flagged games had at least one missed YES Over leg, against 10 of 60 unflagged games. The flagged games we bought finished 6.8 points under the close on average, far more than flagged games in general (−1.8), so part of this is the luck of 36 games. At an ask of 90¢ or more the counts are 7 of 14 flagged against 36 of 39 unflagged.

Two cautions. The NO side was also worse in flagged games, which an "under" effect does not explain. And at ticket level the damage looks equal: 16 of 38 tickets holding a flagged YES leg had one miss, and 20 of 48 tickets holding an unflagged YES leg had one miss, because tickets carried fewer flagged legs each (2.8 against 4.5).

### 7.6 Why this is a shadow flag and not a rule

- It is one of 27 residual tests (nine features, three outcomes). A z of −2.5 is expected somewhere in 27 tests about one time in three.
- November shows nothing. Sections 7.3, 7.4 and 7.5 all draw on the same December games, so they are one observation seen three ways.
- As a probability it earns nothing measurable (section 5.2: −0.00003 on the 90% class; section 7.4: 0.0005 on the holdout).
- No second season is readable in this runner to replicate it.

What argues for watching it: the gradient is smooth, the opening-to-closing move agrees, the direction held in all four test folds at 15 and 20 points, and a veto only removes legs, so a false positive costs choice rather than money.

## 8. Player legs: protected floors and NO ceilings

### 8.1 NCAAB players (no market price on disk)

6,370 player-games for rotation players (5+ earlier games, 24+ mean minutes, 10+ mean points). Legs are set relative to each player's own as-of mean. Against the opponent's suppression effect, raw:

| Leg | Hit rate by opponent suppression tercile (low, mid, high) | Walk-forward Brier change (z) |
|---|---|---:|
| Points at least 50% of own mean | 84.3%, 82.8%, 80.3% | −0.00042 (−1.9) |
| Points at least 35% of own mean | 92.0%, 90.5%, 89.3% | −0.00010 (−0.9) |
| Points at most 180% of own mean (NO ceiling) | 94.0%, 94.4%, 95.6% | −0.00005 (−1.0) |
| Rebounds at least 40% of own mean (1,395) | 90.1%, 89.0%, 90.1% | +0.00042 (1.2) |
| Rebounds at most 180% of own mean | 97.0%, 96.1%, 97.4% | +0.00004 (3.7) |

That looks like a 4-point floor effect. It is the opponent's quality, which the market already prices. With the market-implied team total relative to the team's norm in the baseline (CLA-069's leg families, 6,003 player legs joined, 4,363 in the test folds):

| Leg family | Test hit rate | Baseline Brier | Change adding opponent suppression (z) | Adding opponent steal rate (z) | Adding pace against own norm (z) |
|---|---:|---:|---:|---:|---:|
| Points floor (91% class) | 91.6% | 0.07687 | 0.00000 (0.0) | +0.00003 (1.1) | 0.00000 (0.0) |
| Points ceiling | 92.7% | 0.06774 | +0.00002 (1.2) | +0.00001 (0.5) | −0.00001 (−0.5) |
| Rebounds floor (1,578 test) | 91.9% | 0.07471 | +0.00003 (0.6) | +0.00001 (0.4) | +0.00002 (0.3) |

Nothing survives. A suppressing opponent lowers a star's floor only by as much as the spread and total already say.

### 8.2 NBA players (real Kalshi asks)

10,685 tracked legs join to games where both teams had five earlier games. Opponent pace is the opponent's as-of possessions per 48 minutes minus the league mean (SD 1.43). Legs with an ask of 90¢ or more, one per game, player and market. The hypothesis: a slow opponent hurts YES floors and helps NO ceilings.

| Market, side | Legs | Hit | Ask | Slope per SD of opponent pace, ask as baseline (z) | Hit by opponent pace tercile (slow, mid, fast) |
|---|---:|---:|---:|---:|---|
| All markets, YES | 861 | 90.8% | 92.5¢ | −0.10 (−0.9) | 91.3%, 91.6%, 89.5% |
| All markets, NO | 2,249 | 92.5% | 93.6¢ | 0.00 (0.0) | 93.1%, 92.0%, 92.5% |
| Points, YES | 141 | 87.9% | 91.8¢ | −0.22 (−0.9) | 89.4%, 87.2%, 87.2% |
| Points, NO | 577 | 91.9% | 93.4¢ | −0.03 (−0.2) | 91.1%, 92.7%, 91.7% |
| Rebounds, YES | 350 | 91.4% | 92.5¢ | −0.14 (−0.6) | 94.0%, 89.7%, 90.6% |
| Rebounds, NO | 549 | 93.4% | 93.8¢ | −0.02 (−0.1) | 94.5%, 92.3%, 93.4% |
| Assists, YES | 237 | 90.7% | 93.5¢ | −0.21 (−0.9) | 91.1%, 93.7%, 87.3% |
| Assists, NO | 511 | 92.2% | 94.3¢ | +0.36 (2.8) | 89.4%, 91.2%, 95.9% |
| Threes, YES | 133 | 92.5% | 91.5¢ | +0.29 (1.6) | 88.6%, 95.5%, 93.3% |
| Threes, NO | 612 | 92.6% | 93.1¢ | −0.24 (−1.0) | 94.6%, 92.6%, 90.7% |

Slopes against production `cal_p` are within 0.04 of those against the ask in every row. The two "All markets" hit rates and asks are means of the three equal-sized terciles.

- **Protected floors:** a slow opponent did not hurt YES floors. The slope has the wrong sign for the hypothesis and is not different from zero. The panel does not mark *PROT tickers separately, so this is the underlying floor event. *PROT stays mandatory on every YES player prop; nothing here changes which floors to take.
- **NO ceilings:** no effect overall. One cell moves, and against the hypothesis: assists NO legs under-hit against slow opponents (89.4% at a 94.0¢ ask, 170 legs over 44 games) and over-hit against fast ones (95.9% at 94.7¢). The slope keeps its size with the team's spread in the baseline (0.34, z 2.6) and with the opponent's defensive rating (0.31, z 2.4). Mean minutes are equal across terciles (28.6, 28.0, 28.0). Both half-months point the same way (Dec 3–14: 91.0%, 91.0%, 93.3%; Dec 15–25: 88.9%, 91.4%, 97.6%).
- That cell is one of eight; allowing for eight looks, the chance of a z of 2.8 somewhere is about 4%. There is no mechanism behind it and it contradicts the topic's premise. It is logged in shadow (section 10.3) and is not a rule. BP-87's NO-leg gates are unchanged.

## 9. Other sports and Dabble

### 9.1 NBA totals

266 games with as-of pace for both teams. Combined pace against the total residual: r = −0.052 (z −0.9). Against the size of the miss: r = −0.013 (z −0.3). Pace gap between the teams: 0.019 and −0.043. By combined-pace tercile, NO Over + 15 hit 77.3%, 75.3%, 82.0% and YES Over − 15 hit 81.8%, 85.4%, 78.7%, with no order. BP-88's `pace_z` veto in `research/live_snipe/tail_total_boosters.py` (lines 52 and 1017–1022 as read at 00:40 PT, file 1,281 lines) is a referee-crew number, not team pace, and is outside this test.

### 9.2 NFL

1,585 games from 2020 to 2026 with both teams' as-of plays per game. Combined pace correlates 0.213 with the closing total (z 8.8), so the market uses it. Against the total residual: r = −0.006 (z −0.2); against the size of the miss: 0.021 (z 0.8); 2026 alone, 180 games: −0.027.

| Combined plays per game | Games | NO Over + 10 | NO Over + 14 | YES Over − 10 | YES Over − 14 | SD of residual |
|---:|---:|---:|---:|---:|---:|---:|
| 119.6 | 528 | 78.0% | 85.2% | 81.1% | 89.6% | 13.5 |
| 125.5 | 528 | 78.4% | 86.7% | 79.9% | 87.1% | 13.1 |
| 131.3 | 529 | 76.6% | 83.0% | 80.9% | 90.7% | 12.9 |

### 9.3 NCAAF

158 games from Nov 14 to Dec 26, 2026 where both teams had two earlier games in the extract. Plays run against the total residual: r = −0.006 (z −0.1). Plays faced, the suppression analogue: −0.051 (z −0.7). Size of the miss: 0.057 and 0.054 (z 1.0 each). Null, with low power.

### 9.4 Dabble 16-leg slips

No NCAAB leg appears in the graded Dabble history. For the 247 graded NBA legs that join to as-of pace (overall hit 59.5%), the opponent-pace slope signed by More or Less, with the slip's model probability as the baseline, is +0.07 (z 0.6). Hit by tercile: 54.9%, 63.4%, 60.2% against model 60.3%, 61.1%, 60.4%. Opponent pace gives no reason to change which 16 legs go on a slip.

### 9.5 NHL and MLB

NHL's pace analogue is shot-attempt volume, which CLA-149, CLA-150 and CLA-151 already tested against real legs and tail totals without a usable result; it was not re-run. MLB has no possession clock.

## 10. Implementable output

### 10.1 Feature computation (pseudocode)

```
state: per team, a log of earlier games (opponent, own possession length, opponent possession length,
       steals for and against, possessions for and against); league running sums

for each slate date, before adding that date's games:
    muA = league mean possession length;  muS = league steals per possession
    repeat 4 times, for every team i:                      # joint solve, ridge 3 games
        O[i] = sum(own_len - muA - D[opp]) / (n_i + 3)
        D[i] = sum(opp_len - muA - O[opp]) / (n_i + 3)
    forced[i]  = (steals_by_i  + muS * 700) / (opp_possessions + 700)
    allowed[i] = (steals_on_i  + muS * 700) / (own_possessions + 700)
    for each game (home h, away a) on the date:
        exp_steal_rate = (forced[h] + allowed[a] + forced[a] + allowed[h]) / 2 - muS
        suppression_sum = D[h] + D[a]
        steal_under_flag = (n_h >= 4 and n_a >= 4 and exp_steal_rate >= 0.10333)
then append the date's finished games to the logs
```

The working `jq` program is in `CLA-162_scripts/README.md`. A Python port is at `CLA-162_scripts/cla162_tempo_shadow_proto.py`; it has **not been run** and its first test is `--selftest`.

### 10.2 Thresholds

| Item | Value | Source |
|---|---|---|
| Minimum earlier games, both teams | 4 | Feature-set definition |
| Expected steal rate cut | 0.10333 (10.33 per 100 possessions) | Top third of games before Dec 3; fold values were 0.1032–0.1039 |
| Leg scope for the flag | NCAAB, YES Over, rung 15.0 to 24.5 points below the DraftKings close | Sections 7.3 and 7.4; no effect at 25+ |
| Shadow action | Log only; `would_veto = true` on in-scope legs | |
| If a flagged leg would have been the pick | Record the next-best leg from a **different game**, never a tighter rung on the same game | Standing rule |

### 10.3 Shadow-output schema

One JSON object per NCAAB game per pregame snapshot, appended to a research-side file such as `research/claude_architect/reports/CLA-162_scripts/shadow/ncaab_YYYY-MM-DD.jsonl`. No production file is read back from it.

```json
{
  "schema": "cla162.tempo_shadow.v1",
  "asof_utc": "2026-12-28T18:05:00Z",
  "sport": "ncaab",
  "event_id": "ESPN event id",
  "kalshi_event": "KXNCAAMBTOTAL-...",
  "tip_utc": "...",
  "home_id": "...", "away_id": "...",
  "n_prior_home": 12, "n_prior_away": 11, "features_ok": true,
  "exp_pace": 67.6,
  "apl_league": 16.4,
  "apl_off_home": 0.52, "apl_def_home": 0.40, "apl_off_away": -0.86, "apl_def_away": 0.54,
  "def_suppression_sum": 0.94,
  "exp_steal_rate": 0.0946, "steal_cut": 0.10333, "steal_under_flag": false,
  "open_total": 150.5, "close_total": 148.5,
  "action": "shadow_only",
  "legs": [
    {"ticker": "...", "side": "yes", "rung": 128.5, "dist_from_close": 20.0,
     "ask": 0.92, "bid": 0.90, "cal_p": 0.93, "quote_utc": "...",
     "would_veto": false, "veto_reason": null,
     "replacement_ticker": null, "placed": false}
  ],
  "graded": {"final_total": null, "hit": null, "graded_utc": null}
}
```

For the NBA assists observation, add three fields to the existing NBA leg shadow rows rather than a new file: `opp_pace_rel` (opponent as-of pace minus league mean), `opp_pace_rank` (1 = slowest of 30) and `assists_no_slow_opp` (true for a NO assists leg at 90¢+ whose opponent ranks in the 10 slowest).

### 10.4 Promotion criteria

**Steal flag, pre-registered now.** The definition in 10.2 is frozen. One leg per game: the YES Over rung nearest 20 points below the close, quote width under 5¢.

- Forward window: games from Dec 28, 2026 until 400 flagged and 700 unflagged games are graded. December produced 66 to 104 flagged games a week, so that is late January 2027.
- Promote to a hard veto on in-scope legs only if all three hold:
  1. Flagged hit rate minus mean ask is −3.0 points or worse, date-clustered z at or below −2.0.
  2. Flagged minus unflagged hit rate is −3.0 points or worse, z at or below −2.0.
  3. The flagged group is lower in at least four of the first six calendar weeks.
- Retire if, at 400 flagged games, the flagged-minus-unflagged difference is better than −1.5 points.
- Power: if the true gap is the 5.7 points measured walk-forward, 400 and 700 games give an expected z of about −2.6, so roughly a 70% chance of clearing criterion 2. A true gap of 3 points would usually fail, which is the intended behaviour for a veto that removes a third of the eligible games.
- Do not use the flag to add NO Over legs. The NO side did not hold across half-months or on placed legs.

**NBA assists observation.** No promotion path yet. Review after 300 more NO assists legs at 90¢+ against the 10 slowest opponents; drop it if they hit within 2 points of their ask.

**Everything else in this brief** is rejected and needs no shadow.

## 11. Effect on combos, exposure and auditing

- **Combo multiplier efficiency.** Kalshi prices flagged and unflagged YES Over legs identically, so swapping a flagged leg for an unflagged one from another game costs no multiplier. If the measured gap holds (87.0% against 91.0% at about 92¢), each swap multiplies a ticket's win chance by 1.046. As an illustration only: a $2.00 ticket paying 6.0× with a 15% win chance goes from $1.80 to $1.88 expected return. That figure is arithmetic on an unproven gap, not a measured gain.
- **Exposure.** The flag is game-level, so two YES Over rungs on one flagged game fail together. Until it is settled, the audit should print how many legs of a ticket sit in flagged games. Protected Picks stays on for every Kalshi parlay.
- **Pre-bet audit.** Add one line per NCAAB total leg: expected steal rate, the cut, the flag, and distance from the close. Add nothing for suppression, pace control or expected pace; they carry no information beyond the quote.
- **Post-mortem.** Tag each missed NCAAB YES Over leg with the flag. In December, 12 of the 22 games where a placed YES Over leg missed were flagged games, while flagged games were 36 of 96. That share is the number to watch.
- **Booster rules.** The 25+ point NCAAB total boosters from CLA-119 are untouched: the flag shows no effect at that distance (93.4% against 94.0% walk-forward; 92.1% against 94.7% on 76 and 131 real legs at 25–29 points; 44 of 44 at 30+).

## 12. Limits

- One season. NCAAB features cover Nov 15–Dec 23, 2026; the 2025-26 box and play-by-play files are parquet or gzip and unreadable in this runner. Real NCAAB and NBA legs cover three weeks of December.
- NCAAB player legs have no market price on disk, so section 8.1 rests on the implied team total as the market stand-in.
- The NBA panel does not separate *PROT tickers from standard rungs.
- The placed-leg table (7.5) has 36 flagged games; 103 of 265 unique legs carry no parsed line, so distance could not be matched between groups.
- The NBA summary folder holds only 13 games between Nov 16 and Nov 30, which thins the as-of pace state for early December.
- The steal-flag evidence in sections 7.1 to 7.5 overlaps in games; the z-values are not independent and must not be combined.
- The Python prototype is unexecuted.
- No forward candidates are listed: the next lined NCAAB slate was not on disk at writing time.

## 13. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/CLA-162_scripts/README.md` | Field guide, the build program verbatim, every pass defined, traps |
| `.../CLA-162_scripts/ts_feat.jsonl` | 2,224 game rows with as-of features, 365 team rows |
| `.../CLA-162_scripts/wf_tail.jsonl` | 62,784 walk-forward tail-leg predictions |
| `.../CLA-162_scripts/pl_rows.jsonl` | 6,370 NCAAB player-games with opponent features |
| `.../CLA-162_scripts/cla162_tempo_shadow_proto.py` | Shadow emitter prototype, not executed |
