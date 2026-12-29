# CLA-164 — Walk-forward validation: charted transition and half-court possession types

Worker 4, 2026-12-27. Research and spec only. Nothing here was wired, placed, committed or pushed. No SQLite file was opened. No production file was edited.

## 0. Read this first

**Verdict: reject.** Possession-type features (transition off steals, transition off misses, early offence, late-clock half court, and the points per possession of each) do not improve hit rate or calibration on any leg class we trade. **Do not build a scraper for charted possession data.** Log one shadow row per team-game at zero dollars (§12). Change no rung, gate, veto or stake.

**What the brief asked and what could be answered.** Catalog row NCAAB-06 is "charted transition and half-court possession types", sourced from Barttorvik, CBB Analytics or Synergy, marked NEEDS SCRAPER, with the instruction "use only if free play-by-play reconstruction is too noisy". No charted file exists on disk (§2). So the question this report answers is the one the catalog poses: **is the free reconstruction too noisy, and would a cleaner label change any leg decision?** I built the closest free twin, a six-type possession classifier on ESPN play-by-play, tested it walk-forward, and then bounded what a perfect label could add.

**What was run.**

| Block | Size | Baseline probability |
|---|---|---|
| Possession classifier | 2,757 NCAAB games of 2026-27, 386,548 possessions | n/a |
| As-of feature table | 2,226 D1-vs-D1 games; 1,416 lined games where both teams had 4+ earlier D1 games (Nov 15–Dec 23) | n/a |
| Tail totals at the close (NO Over +15/20/25, YES Over −15/20/25) | 1,260 test games, 31 test dates | walk-forward logistic on total and spread |
| Alt spreads at the close (favourite or underdog given 10 or 15 points) | 1,260 test games | walk-forward logistic on spread and total |
| Team-total floors and ceilings (±10, ±14 from the implied team total) | 2,520 test team-games | walk-forward logistic on implied total and spread |
| Player floors, ceilings and More/Less (synthetic rungs) | 6,732 test player-games; 2,445 for "stars" (prior mean 14+ points) | walk-forward logistic on the player baseline, spread, implied team total |
| Real Kalshi NCAAB legs | 10,752 tracked legs joined (10,491 with a quote under 5¢ wide), 19 dates, Dec 3–23 | last pre-game Kalshi mid |

**What was not run, and why.**

| Not run | Reason |
|---|---|
| True charted data (Synergy, CBB Analytics, Barttorvik, hoop-math) | Not on disk. Web access is withheld in this runner and scraping is outside a research brief |
| NBA | No charted possession file either: the Cleaning the Glass snapshot holds four-factor and shot-location tables only. CLA-163 ran the NBA timing twin the same night and rejected it |
| NFL, NHL, NCAAF, MLB | The quantity does not exist in those sports |
| Seasons before 2026-27 | Only this season's play-by-play is readable here (`data/cbb/summaries`); earlier seasons are in parquet |
| Dabble NCAAB legs | None exist: the 1,089 unique graded Dabble legs are NBA 523, NHL 451, NFL 109, NCAAF 6 [M]. A More/Less proxy at the player's prior mean stands in |
| Kalshi NCAAB player props and `*PROT` legs | The tracked NCAAB panel holds moneyline, spread and total markets only [M]. Protected floors are tested on synthetic player rungs |
| Python or DuckDB | Both refused in this runner. Every number comes from inline `jq`. The Python file in §13 was written and never executed |

**Labels.** [M] measured in this run. [C] computed from measured values. [V] read from another report. [U] background knowledge not verified here.

## 1. Bottom line

1. **No charted source is on disk, for any sport.** A name search of `data/` and `research/` for Barttorvik, Synergy, hoop-math, CBB Analytics and ShotQuality hits notes and idea lists only [M]. The KenPom snapshot has no transition or possession-type column, and the Cleaning the Glass snapshot has no transition or half-court file [M].
2. **The free twin splits possessions into six types that behave as charted types should.** Transition off a steal is 7.1% of possessions at 1.336 points each; transition off a defensive rebound is 17.6% at 1.141; late-clock half court is 25.5% at 1.004 [M].
3. **The twin is not too noisy.** Team transition share has split-half reliability 0.71 (0.83 after Spearman-Brown) on 12 games; late-clock share 0.82 (0.90); half-court points per possession 0.66 (0.79) [M]. Binomial sampling alone caps transition-share reliability at 0.87 [C], so better labelling could recover at most 4 points of reliability.
4. **Splitting efficiency by type adds nothing to predicting a game.** Type-mix expected points per possession predicts the realised value with RMSE 0.1525; the plain aggregate does it with 0.1518 [M]. The two predictions correlate 0.9935. Half-court efficiency and overall efficiency correlate 0.975 across teams [M]: they are one number.
5. **The closing line already holds every feature.** Eleven team features against the team-points residual: all correlations inside ±0.035 on 2,832 team-games [M].
6. **Walk-forward, nothing improves.** Of 176 feature-by-family tests, 137 raised the Brier score and 39 lowered it. One of the 39 cleared two standard errors; 28 of the 137 did. On the nine families that hit 90%+, the mean change was +0.0001 (worse). No test reached the promotion bar of −0.0005 [M].
7. **Real Kalshi legs at 90¢+: null against the mid.** On 2,105 spread legs and 1,976 total legs, no feature lowered the walk-forward Brier score by two standard errors; 14 of the 36 tests on 90¢+ groups raised it by two [M].
8. **Protected star floors: one small association, and it is tempo.** Star points floors hit 1.0 point less per SD of expected late-clock share (z = −2.0, 2,669 legs, market-implied team total in the baseline) [M]. Late-clock share correlates −0.74 with transition share [M]. The implied Brier gain is 0.0001, a fifth of the bar [C].
9. **One lead, and it is not a charting construct.** Totals fell short of the close in games with high expected steal-transition share from Dec 3 on (−1.75 points per SD, z = −3.3) but not before (−0.28, z = −0.3) [M]. Steal-transition share correlates 0.90 with plain steal share [M], so a box-score steal rate carries it. CLA-162 logged the same lead from the steal rate directly and pre-registered its forward test [V]. I add one cell to that test (§9) and nothing else.
10. **Even a perfect forecast of the possession mix would not reach the bar.** A charted feature would need a slope of 0.30 logit per SD on a 92% leg to gain 0.0005 Brier [C]. The largest out-of-sample slope the twin showed on a 90%+ game or team family is 0.13 [M]. Closing that gap needs reliability to rise 5.5-fold [C]; the twin is already at 0.35–0.90.

**Decision.** Reject NCAAB-06 as a probability input, gate, veto or booster. Close the scraper item. Keep the shadow row of §12. Dollar impact of this brief: $0 staked, $0 changed.

## 2. What "charted" means and what is on disk

| Source | What it would give | On disk? |
|---|---|---|
| Synergy, CBB Analytics | Video-charted play types: transition, pick-and-roll, post-up, isolation, spot-up, cut, putback, with frequency and points per possession | No [M] |
| Barttorvik, hoop-math | Transition and half-court splits. To my knowledge these are derived from play-by-play timing, the same raw material as the twin [U] | No [M] |
| KenPom snapshot, 2026-12-26 | `summary27`, `offense27`, `defense27`, `misc27`, `height27`, `pointdist27` | Yes, but no possession-type column [M] |
| Cleaning the Glass snapshot, 2026-12-26 (NBA) | Four factors, shot frequency and accuracy, summary, player tables | Yes, but no transition or half-court file [M] |
| ESPN play-by-play, `data/cbb/summaries/*.json` | Every play with period, clock, team, type, score value and text | Yes: 2,757 games [M] |

Two consequences. First, the twin cannot be scored against a charted label, so "fidelity" is argued from reliability, from sampling theory and from a ceiling test (§10), not from a direct comparison. Second, the nearest external check on a timing rule of this kind is in the NBA: CLA-163 found that rebuilt transition points correlate 0.76 with official fast-break points per team-game, and that team transition share correlates 0.85 with the team's fast-break share of points [V].

Sibling briefs the same night: CLA-163 tested possession length and transition frequency (catalog row NCAAB-05) and rejected it; CLA-162 tested tempo suppression and steal rates (NCAAB-04) and rejected it with one shadow flag. This report covers what they did not: the split into types, efficiency by type, and the case for or against paying for a cleaner label.

## 3. Data and sample

| Item | Value |
|---|---|
| Play-by-play files read | 2,757 final games, 2026-11-01 to 2026-12-23 [M] |
| Team-games classified | 5,494; 386,548 possessions [M] |
| Game table (dates, teams, DraftKings close, scores) | `CLA-044_scripts/analysis_2027.jsonl` [V] |
| D1-vs-D1 games with 40+ reconstructed possessions per team | 2,226 [M] |
| Lined games where both teams had 4+ earlier D1 games | 1,416 (2,832 team-games), first on 2026-11-15; mean 7.9 earlier games per team [M] |
| Overtime share in that set | 5.4% (kept; legs settle with overtime) [M] |
| SD of total minus close; of margin minus spread | 16.77; 11.74 points [M] |
| Player rows | CLA-069's qualifying players (8+ prior mean points, 24+ prior mean minutes, starter in 60%+ of games) [V] |
| Real Kalshi legs | `CLA-090_scripts/legs_fl.jsonl`: 11,919 tracked NCAAB legs; 10,752 joined to features (90.2%) [M] |

The transition count here equals CLA-069's 10-second count team by team (r = 1.000 on 367 teams) [M], so the two tables agree where they overlap.

## 4. The possession-type twin

### 4.1 Classifier

Events kept: shots (not blocks), free throws, turnovers, offensive rebounds, defensive rebounds, steals. A steal recorded before its turnover at the same second is swapped behind it. A possession ends when the team with the next kept event differs, or the period changes.

Each possession gets a **start** and a **first-action time**:

- Start `L`: opens with a steal. Start `D`: opens with a defensive rebound. Start `M`: the previous possession ended on a made shot or made free throw. Start `P`: opens a period. Start `X`: anything else (dead-ball turnover, foul, out of bounds).
- First-action time: seconds from the start to the first shot, free throw or turnover. For `L` and `D` the clock starts at the steal or rebound; otherwise at the previous possession's last event.

| Type | Rule | Meaning |
|---|---|---|
| `TS` | start `L`, first action ≤ 10 s | Transition off a steal |
| `TD` | start `D`, first action ≤ 10 s | Transition off a defensive rebound |
| `EM` | start `M`, first action ≤ 10 s | Early offence after an opponent score |
| `HE` | start `P` or `X`, first action ≤ 10 s | Early action after a dead ball |
| `HM` | first action 11–20 s (any start, or a live start slower than 10 s) | Half court, middle of the clock |
| `HL` | first action > 20 s | Half court, late clock |
| `U` | no shot, free throw or turnover recorded | End-of-period holds |

Transition = `TS + TD`. Half court = everything else. The first action is also tagged: turnover, free throw, three, rim attempt (layup, dunk, tip) or two-point jumper.

### 4.2 What the types look like [M]

All 5,494 team-games.

| Type | Possessions | Share | Points per possession | First action a turnover | First action free throws | First shot a three | First shot at the rim | First shot a two-point jumper |
|---|---|---|---|---|---|---|---|---|
| `TS` | 27,561 | 7.1% | 1.336 | 11.3% | 14.0% | 19.6% | 50.1% | 5.1% |
| `TD` | 67,887 | 17.6% | 1.141 | 16.6% | 14.7% | 30.7% | 29.1% | 8.9% |
| `EM` | 23,254 | 6.0% | 1.022 | 23.9% | 19.7% | 28.2% | 20.5% | 7.7% |
| `HE` | 8,398 | 2.2% | 1.031 | 24.4% | 21.7% | 24.6% | 20.7% | 8.7% |
| `HM` | 157,833 | 40.8% | 1.060 | 16.3% | 9.6% | 33.1% | 24.6% | 16.4% |
| `HL` | 98,421 | 25.5% | 1.004 | 14.2% | 7.6% | 32.4% | 23.5% | 22.4% |
| `U` | 3,194 | 0.8% | 0 | — | — | — | — | — |

The pattern is the one a charting service reports: steal transition ends at the rim half the time and is worth a third of a point more than a late-clock set; late-clock possessions end in two-point jumpers most often. Pooled, transition is 24.7% of possessions at 1.197 points; everything else is 1.026 [C].

### 4.3 What the twin cannot see

- Half-court play types (pick-and-roll, post-up, isolation, spot-up). Play-by-play has no such field.
- Shot-creation text is scorer-dependent. In one game the home scorer tagged 11 of 67 shots "pullup", "step back" or similar; the visitors' 67 shots had none [M]. I extracted those tags and did not use them.
- Whether the defence was set. A slow push after a rebound is `HM` here; a charter might call it transition.

## 5. Feature definitions

All features for a game on Eastern date D use games on dates strictly before D. League rates `L` are running totals over the same earlier games. A team needs 4+ earlier D1 games.

**Team as-of rates.** `shrink(num, den, k, L) = (num + k·L) / (den + k)`. Shares use k = 150 possessions; points per possession use k = 225.

| Field | Numerator / denominator | k |
|---|---|---|
| `tr_o`, `tr_d` | transition possessions / possessions (own offence; allowed) | 150 |
| `ts_o`, `ts_d` | `TS` possessions / possessions | 150 |
| `hl_o`, `hl_d` | `HL` possessions / possessions | 150 |
| `pt_o`, `pt_d` | transition points / transition possessions | 225 |
| `ph_o`, `ph_d` | half-court points / half-court possessions | 225 |
| `pp_o`, `pp_d` | points / possessions | 225 |
| `hto_o`, `hto_d` | half-court possessions whose first action is a turnover / half-court possessions | 150 |
| `hr_o`, `hr_d` | half-court first shots at the rim / half-court first shots | 150 |
| `pace` | (own + opponent possessions) / (2 × games) | none |

**Matchup features**, offence S against defence O. Each is additive: `x = x_o(S) + x_d(O) − L.x`.

| Feature | Formula | Reading |
|---|---|---|
| `tr`, `ts`, `hl` | additive | Expected transition, steal-transition and late-clock shares |
| `pt`, `ph`, `pp` | additive | Expected points per possession: transition, half court, all |
| `hto`, `hr` | additive | Expected half-court turnover rate and rim share |
| `mixpp` | `tr·pt + (1 − tr)·ph` | Type-mix expected points per possession |
| `mixd` | `mixpp − pp` | What the type split adds beyond aggregate efficiency |
| `tdep` | `tr_o·pt_o / pp_o` | Share of the offence's points that come in transition |
| `deny` | `(tr_o(S) − L.tr)·(L.tr − tr_d(O))` | Transition-dependent offence against a transition-denying defence |

Game-level features average the two sides (`tr`, `ts`, `hl`, `pt`, `ph`, `tdep`), or sum them (`mixd`, `deny`); `gap` is the mean of `pt − ph`. Spread legs use favourite-minus-underdog differences (`d_tr`, `d_ts`, `d_hl`, `d_mixd`, `d_ph`, `d_pt`, `d_tdep`, `d_deny`).

Feature spread across the 2,832 team-games [M]: `tr` SD 0.044, `ts` 0.0195, `hl` 0.064, `pt` 0.064, `ph` 0.094, `mixd` 0.0185 points per possession (about 1.3 points a game at 68 possessions [C]), `tdep` 0.035.

## 6. Measurement quality

### 6.1 Reliability [M]

Odd-numbered games against even-numbered games, pooled rates, 365 teams with 8+ D1 games (12.2 on average). SB is the Spearman-Brown value for the full sample.

| Rate | Split-half r | SB | Mean | SD across teams |
|---|---|---|---|---|
| Transition share, offence | 0.709 | 0.830 | 0.234 | 0.041 |
| Steal-transition share | 0.587 | 0.740 | 0.067 | 0.018 |
| Rebound-transition share | 0.701 | 0.825 | 0.167 | 0.032 |
| Late-clock share | 0.818 | 0.900 | 0.272 | 0.066 |
| Transition points per possession | 0.343 | 0.511 | 1.179 | 0.116 |
| Half-court points per possession | 0.655 | 0.792 | 1.038 | 0.104 |
| All points per possession | 0.710 | 0.831 | 1.071 | 0.102 |
| Transition share of points | 0.600 | 0.750 | 0.258 | 0.045 |
| Half-court turnover rate | 0.399 | 0.570 | 0.160 | 0.024 |
| Half-court rim share | 0.530 | 0.693 | 0.326 | 0.049 |
| Transition share allowed | 0.520 | 0.684 | 0.236 | 0.033 |
| Steal-transition share allowed | 0.353 | 0.522 | 0.068 | 0.014 |
| Late-clock share forced | 0.379 | 0.549 | 0.268 | 0.039 |
| Transition points per possession allowed | 0.210 | 0.347 | 1.186 | 0.105 |
| Half-court points per possession allowed | 0.525 | 0.688 | 1.044 | 0.091 |
| All points per possession allowed | 0.582 | 0.736 | 1.077 | 0.088 |

CLA-069 reported 0.534 for transition share on a sample that included games against non-D1 opponents [V]. Restricting to D1 games raises it to 0.709.

**How much of the missing reliability is labelling?** A team with 12 games has about 816 possessions. Pure binomial sampling of a 0.234 share over 816 possessions has variance 0.00022; the observed between-team variance is 0.00168. Sampling alone therefore caps reliability at 0.87 [C]. The observed value is 0.83. Labelling error plus real game-to-game variation together cost 4 points. The same sum gives a cap of 0.76 against an observed 0.74 for steal-transition share and 0.94 against 0.90 for late-clock share [C]. **A charted label adds no possessions; it can only close that 2–4 point gap.**

### 6.2 Redundancy [M]

Correlations of full-sample team rates, 365 teams.

| Pair | r |
|---|---|
| Half-court points per possession, all points per possession | 0.975 |
| Same pair, allowed | 0.967 |
| Transition share of points, transition share | 0.933 |
| Transition share, rebound-transition share | 0.909 |
| Transition share, late-clock share | −0.744 |
| Transition share, steal-transition share | 0.646 |
| Steal-transition share, rebound-transition share | 0.269 |
| Transition points per possession, half-court points per possession | 0.632 |
| Steal-transition share, plain steal-start share (367 teams) | 0.899 |
| Rebound-transition share, defensive-rebound-start share | 0.489 |

Three constructs survive: tempo (transition share and its mirror, late-clock share), aggregate efficiency, and steal rate. Steal transition and rebound transition are nearly independent of each other, which is the one thing the type split shows that a single transition number hides. Teams convert 68.3% of steals into a first action within 10 seconds (SD 7.6 points across teams) and 50.6% of defensive rebounds (SD 7.7) [M].

### 6.3 Do as-of features predict the realised game? [M]

2,832 team-games.

| Realised quantity | r, additive expectation | r, own rate only | r, opponent rate only |
|---|---|---|---|
| Transition share | 0.534 | 0.427 | 0.292 |
| Steal-transition share | 0.345 | 0.323 | 0.148 |
| Late-clock share | 0.588 | 0.570 | 0.192 |
| Transition points per possession | 0.165 | 0.141 | 0.080 |
| Half-court points per possession | 0.468 | 0.383 | 0.254 |
| All points per possession | 0.536 | 0.427 | 0.289 |
| Half-court turnover rate | 0.345 | 0.190 | 0.289 |
| Half-court rim share | 0.387 | 0.259 | 0.295 |

The mix is predictable (29–35% of variance). Transition efficiency is not (3%).

### 6.4 Does splitting by type predict scoring better? [M]

| Predictor of realised points per possession | RMSE | r |
|---|---|---|
| League mean | 0.1798 | — |
| Aggregate: `pp` | 0.1518 | 0.536 |
| Type mix: `mixpp` | 0.1525 | 0.534 |

`mixpp` and `pp` correlate 0.9935. The increment `mixd` correlates 0.023 with the aggregate model's error (one standard error is 0.019). **This is the central measurement of the report: knowing how a team's possessions divide between transition and half court, and how efficient each part is, predicts its scoring no better than knowing its overall efficiency.**

## 7. Does the closing line already hold it? [M]

Correlation with the residual against the DraftKings close. One unclustered standard error is 0.019 for team rows and 0.027 for game rows.

| Team feature | r with team points minus implied total | r with its absolute value |
|---|---|---|
| `tr` | +0.004 | +0.002 |
| `ts` | −0.035 | −0.007 |
| `hl` | −0.012 | −0.007 |
| `pt` | +0.002 | −0.014 |
| `ph` | +0.017 | +0.014 |
| `pp` | +0.013 | +0.006 |
| `mixd` | −0.000 | +0.013 |
| `tdep` | −0.011 | −0.012 |
| `deny` | +0.016 | +0.013 |
| `hto` | −0.026 | +0.005 |
| `hr` | +0.031 | −0.025 |

| Game feature | r with total minus close | r with its absolute value |
|---|---|---|
| `tr` | −0.030 | −0.004 |
| `ts` | −0.065 | −0.017 |
| `hl` | +0.008 | −0.003 |
| `mixd` | +0.014 | +0.026 |
| `tdep` | −0.020 | −0.031 |
| `deny` | +0.036 | +0.055 |
| `gap` | −0.023 | −0.019 |

Margin against the spread, eight difference features: all between −0.038 and +0.042, and their absolute-value versions between −0.039 and +0.040.

Two cells of 52 pass two unclustered standard errors (`ts` on the total, `deny` on the absolute total error); chance predicts two or three. The absolute-value columns matter for tail legs: a feature that widened the miss distribution would lower the hit rate of both NO Over and YES Over tails. None does. This repeats CLA-162's finding that nothing predicts the size of the miss [V].

## 8. Leg backtest

### 8.1 Families

`rt` = final total minus closing total. `rm` = favourite's margin minus the closing spread. `r` = team points minus implied team total (`ou/2 − spread/2` for that side).

| Family | Leg wins when | Pipeline it stands for | Test n | Hit rate in test |
|---|---|---|---|---|
| `NO_OVER_15/20/25` | `rt < k` | Tail-total booster, NO side | 1,260 | 83.0 / 88.8 / 93.1% |
| `YES_OVER_15/20/25` | `rt > −k` | Tail-total booster, YES side | 1,260 | 80.7 / 88.6 / 93.9% |
| `FAV_ALT_10/15` | `rm > −k` | Alt-spread booster, favourite given k | 1,260 | 80.7 / 91.0% |
| `DOG_ALT_10/15` | `rm < k` | Alt-spread booster, underdog given k | 1,260 | 81.3 / 88.7% |
| `T_FL_10/14` | `r > −k` | Team-total floor | 2,520 | 82.3 / 91.1% |
| `T_CE_10/14` | `r < k` | Team-total NO ceiling | 2,520 | 83.9 / 91.8% |
| `P_PTS_FL40` | points ≥ floor(0.4 × prior mean) | Protected player floor | 6,732 | 91.0% |
| `P_STAR_FL40` | same, prior mean 14+ points | Protected star floor | 2,445 | 92.7% |
| `P_PTS_CE15` | points ≤ ceil(prior mean + 1.5 × SD) | NO ceiling, right-tail breakout | 6,732 | 92.6% |
| `P_REB_FL50` | rebounds ≥ floor(0.5 × prior mean), mean 5+ | Protected rebound floor | 2,409 | 90.7% |
| `P_PTS_MORE` | points > prior mean rounded to 0.5 | Dabble More/Less proxy | 6,548 | 44.1% |

Player rungs follow CLA-069's definitions so results are comparable [V].

### 8.2 Method

- **Folds.** Test windows Nov 23–Dec 2, Dec 3–12, Dec 13–23. Training is every earlier row (156, 602 and 1,004 games).
- **Baseline.** A logistic model on the controls in §0's table, fitted on the training rows only.
- **Feature test.** An offset logistic: `logit(p) = baseline logit + a + β·z`, with `z` the feature standardised on training rows, `a` and `β` fitted on training rows. One feature at a time.
- **Scores.** Test-row Brier for baseline and augmented model; the difference with a date-clustered standard error (31 test dates); hit rate and baseline probability by tercile, with tercile cuts taken from training rows.
- **Promotion bar, fixed before looking:** Brier change ≤ −0.0005 with clustered z ≤ −2 on a family that hits 90%+.

The baseline is conservative in the test window (for example 91.4% stated against 93.1% realised on `NO_OVER_25`) because November tails were fatter than December's. Both models share that baseline, so the comparison is fair, but the baseline probabilities in the tables below should not be read as calibrated prices.

### 8.3 All 176 tests [M]

| Group | Tests | Brier lower | Lower by 2+ SE | Higher by 2+ SE | Mean Brier change |
|---|---|---|---|---|---|
| NO Over tails | 27 | 4 | 0 | 4 | +0.00042 |
| YES Over tails | 27 | 4 | 0 | 5 | +0.00032 |
| Favourite alt spreads | 16 | 5 | 0 | 0 | +0.00009 |
| Underdog alt spreads | 16 | 5 | 0 | 1 | +0.00020 |
| Team floors and ceilings | 40 | 4 | 0 | 11 | +0.00026 |
| Player families | 50 | 17 | 1 | 7 | +0.00008 |
| **All** | **176** | **39** | **1** | **28** | — |
| Families hitting 90%+ | 86 | 26 | 1 | — | +0.00010 |

The largest improvement anywhere is −0.00047 (`d_mixd` on `FAV_ALT_10`, z = −1.2), on a family that hits 81%. The one test past two standard errors is `mixd` on `P_STAR_FL40` at −0.00023, half the bar, with its sign opposite to the mechanism (a positive type-mix increment lowered the floor hit rate).

### 8.4 Families that hit 90%+ [M]

Brier change from adding each feature; negative is better. z in brackets where |z| ≥ 1.5.

| Family (base Brier) | Best feature | Worst feature | Features lowering Brier |
|---|---|---|---|
| `NO_OVER_25` (0.0646) | `hl` −0.00004 | `ts` +0.00116 | 2 of 9 |
| `YES_OVER_25` (0.0576) | `hl`, `ph` −0.00001 | `ts` +0.00024 | 2 of 9 |
| `FAV_ALT_15` (0.0845) | `d_mixd` −0.00005 | `d_ph` +0.00043 | 2 of 8 |
| `T_FL_14` (0.0812) | `pt` −0.00006 | `deny` +0.00136 (z 2.2) | 4 of 10 |
| `T_CE_14` (0.0756) | `mixd`, `hr` +0.00004 | `tr` +0.00047 (z 2.8) | 0 of 10 |
| `P_PTS_FL40` (0.0813) | `hl` −0.00006 (z −1.6) | `ph` +0.00015 (z 2.8) | 3 of 10 |
| `P_STAR_FL40` (0.0687) | `pt` −0.00035 (z −1.7) | `ph` +0.00051 (z 3.3) | 4 of 10 |
| `P_PTS_CE15` (0.0687) | `hl`, `pt` −0.00007 (z −2.0, −1.0) | `hto` +0.00014 | 3 of 10 |
| `P_REB_FL50` (0.0849) | `hto` −0.00021 (z −2.0) | `deny` +0.00030 | 6 of 10 |

### 8.5 Bucket tables, test window [M]

Hit rate by tercile of the feature (cuts from training rows). "Base" is the walk-forward baseline probability for the same legs.

| Family | Feature | Low tercile: n, hit, base | Middle: n, hit, base | High: n, hit, base |
|---|---|---|---|---|
| `NO_OVER_25` | `tr` | 470, 92.6%, 90.9% | 412, 92.0%, 91.4% | 378, 95.0%, 92.0% |
| `NO_OVER_25` | `mixd` | 410, 94.9%, 91.6% | 445, 92.4%, 91.6% | 405, 92.1%, 91.0% |
| `YES_OVER_25` | `tr` | 470, 95.1%, 94.2% | 412, 92.7%, 94.3% | 378, 93.7%, 94.5% |
| `YES_OVER_25` | `ts` | 491, 94.1%, 94.3% | 403, 94.5%, 94.3% | 366, 92.9%, 94.2% |
| `FAV_ALT_15` | `d_tr` | 394, 90.4%, 86.6% | 489, 90.6%, 86.5% | 377, 92.3%, 87.1% |
| `T_FL_14` | `tr` | 900, 91.0%, 91.9% | 831, 90.4%, 91.2% | 789, 92.0%, 90.3% |
| `T_CE_14` | `tr` | 900, 92.2%, 90.9% | 831, 91.6%, 91.0% | 789, 91.5%, 91.3% |
| `P_STAR_FL40` | `tr` | 788, 90.7%, 92.0% | 821, 92.9%, 92.4% | 836, 94.3%, 91.9% |
| `P_STAR_FL40` | `hl` | 837, 93.9%, 91.7% | 804, 93.8%, 92.5% | 804, 90.3%, 92.1% |
| `P_PTS_FL40` | `tr` | 2,301, 88.8%, 89.4% | 2,261, 91.1%, 91.0% | 2,170, 93.2%, 92.3% |
| `P_PTS_CE15` | `tr` | 2,301, 93.4%, 92.0% | 2,261, 91.9%, 91.1% | 2,170, 92.5%, 89.8% |
| `P_PTS_MORE` | `tr` | 2,242, 42.6%, 42.0% | 2,205, 43.3%, 45.4% | 2,101, 46.5%, 49.7% |

The star-floor rows are the only ones with a gradient the baseline does not follow: 90.7% to 94.3% across transition terciles, and 93.9% to 90.3% across late-clock terciles. §8.6 tests whether that survives a proper control.

### 8.6 Protected floors with the market-implied team total in the baseline [M]

CLA-069 and CLA-162 both found that a raw tempo effect on player floors disappears once the baseline holds `imp_rel`, the market-implied team total minus the team's own prior scoring average [V]. I refitted the player families on all rows with controls (player baseline, signed spread, `imp_rel`) plus one feature, with date-clustered sandwich errors.

| Family (n, hit) | `tr` | `hl` | `pt` | `ph` | `mixd` | `ts` |
|---|---|---|---|---|---|---|
| `P_STAR_FL40` (2,669, 92.7%) | +0.91 (1.4) | −1.01 (−2.0) | +1.10 (1.6) | +0.01 (0.0) | −0.86 (−1.2) | −0.13 (−0.3) |
| `P_PTS_FL40` (7,294, 91.0%) | +0.49 (1.6) | −0.65 (−2.1) | +0.80 (1.9) | +0.25 (0.5) | −0.87 (−1.9) | −0.28 (−0.8) |
| `P_PTS_CE15` (7,294, 92.4%) | −0.07 (−0.2) | +0.44 (1.3) | +0.35 (1.0) | −1.01 (−2.8) | −0.32 (−0.9) | +0.48 (1.4) |
| `P_PTS_MORE` (7,095, 44.3%) | −0.35 (−0.5) | −0.45 (−0.7) | −0.44 (−0.6) | +1.03 (1.3) | 0.00 (0.0) | −0.30 (−0.4) |

Cells are percentage points of hit rate per SD of the feature, with z in brackets.

- **Floors.** Late-clock share costs 0.65 to 1.0 points per SD at z ≈ −2.0. The star rows are a subset of the all-player rows, so these are one finding, not two. With 24 tests, the Bonferroni cut is |z| ≥ 3.1; the largest value is 2.8.
- **Size.** A slope of 0.149 logit per SD on a 92.7% leg is worth 0.0001 Brier [C]. The walk-forward gain was −0.00004 to −0.00006 (§8.4). The bar is 0.0005.
- **Construct.** Late-clock share is tempo: r = −0.74 with transition share [M], and CLA-069 measured r = −0.82 between transition share and possession length [V]. It belongs to NCAAB-05, which CLA-163 rejected on real legs [V].
- **Ceilings.** The `ph` effect (ceilings fail more against a soft half-court defence) is aggregate efficiency: `ph` and `pp` correlate 0.975. Walk-forward it made the Brier score worse (+0.00013, z = 2.7).
- **More/Less.** Nothing.

### 8.7 Dabble 16-leg accuracy

There are no NCAAB legs in any graded Dabble table [M]. On the More/Less proxy, nine of ten features raised the walk-forward Brier score (by up to 0.00094); the tenth, late-clock share, lowered it by 0.0001 at z = −0.4 [M]. The refit above is null. Nothing here supports choosing or ranking a Dabble leg. Slips stay at exactly 16 legs.

## 9. Real Kalshi legs at executable prices

10,491 tracked legs with a quote under 5¢ wide and a mid strictly between 1¢ and 99¢, Dec 3–23. Features are centred on the as-of league value and signed by side, so a positive value always means "the feature favours this leg if more transition, more points or more of the named quantity helps it". The baseline is the last pre-game mid.

### 9.1 Calibration of the baseline [M]

| Group | Legs | Games | Hit | Mid | Ask | Brier, mid | Brier, production `cal_p` |
|---|---|---|---|---|---|---|---|
| Totals, all | 5,895 | 645 | 83.0% | 82.6% | 83.7% | 0.1303 | 0.1374 |
| Totals, mid ≥ 90¢ | 1,976 | 613 | 92.5% | 92.9% | 94.2% | 0.0689 | 0.0711 |
| NO Over, mid ≥ 90¢ | 941 | 465 | 92.9% | 93.1% | 94.5% | 0.0658 | 0.0696 |
| YES Over, mid ≥ 90¢ | 1,035 | 570 | 92.2% | 92.8% | 94.1% | 0.0717 | 0.0725 |
| Spreads, all | 4,286 | 611 | 85.3% | 84.4% | 85.3% | 0.1085 | 0.1195 |
| Spreads, mid ≥ 90¢ | 2,105 | 586 | 95.4% | 95.1% | 96.2% | 0.0433 | 0.0492 |
| Moneylines | 310 | 310 | 78.4% | 78.5% | 79.0% | 0.1371 | 0.1556 |

The mid is calibrated within half a point in every group and beats `cal_p` in every group. The ask runs 1.1 to 1.7 points above the realised rate on 90¢+ legs. This matches CLA-103 and CLA-119 [V].

### 9.2 Does any feature improve on the mid? [M]

Two tests per feature and group: a score test for `β = 0` in the offset model (clustered on 19 dates, so compare with t on 18 degrees of freedom: 2.10 at 5%, 2.88 at 1%), and a walk-forward Brier change (train on earlier dates, test on Dec 10–16 and Dec 17–23).

| Group | Features with score \|t\| ≥ 2.10 | Features lowering walk-forward Brier | Lower by 2+ SE | Higher by 2+ SE |
|---|---|---|---|---|
| Totals, all | none | 5 of 9, all ≤ 0.00016 | 0 | 0 |
| Totals, mid ≥ 90¢ | `ts` (−2.19) | 2 of 9 | 0 | 3 |
| NO Over, mid ≥ 90¢ | `tr` (−2.38), `ts` (−2.66), `tdep` (−2.54) | 4 of 9 | 0 | 3 |
| YES Over, mid ≥ 90¢ | none | 0 of 9 | 0 | 8 |
| Spreads, all | none | 2 of 9 | 0 | 0 |
| Spreads, mid ≥ 90¢ | `tr` (+2.14) | 6 of 9, all ≤ 0.00018 | 0 | 0 |
| Moneylines | none | 3 of 9 | 0 | 0 |
| **All** | **5 of 63** | **22 of 63** | **0** | **14** |

Chance alone predicts about three score tests past 2.10. No walk-forward test improved on the mid by two standard errors, and 14 made it worse.

### 9.3 Bucket tables on 90¢+ legs [M]

Terciles of the side-signed, centred feature within each group.

| Group | Feature | Low: n, hit, mid, ask | Middle: n, hit, mid, ask | High: n, hit, mid, ask |
|---|---|---|---|---|
| Totals 90¢+ | `tr` | 659, 94.7%, 92.5%, 93.8% | 662, 91.5%, 93.1%, 94.4% | 655, 91.3%, 93.2%, 94.5% |
| Totals 90¢+ | `ts` | 661, 95.2%, 92.9%, 94.2% | 658, 94.1%, 93.1%, 94.4% | 657, 88.3%, 92.9%, 94.2% |
| NO Over 90¢+ | `ts` | 314, 98.1%, 93.2%, 94.5% | 316, 92.4%, 93.2%, 94.6% | 311, 88.1%, 93.0%, 94.3% |
| YES Over 90¢+ | `ts` | 346, 92.5%, 92.6%, 93.9% | 345, 95.7%, 93.0%, 94.2% | 344, 88.4%, 92.8%, 94.0% |
| Spreads 90¢+ | `tr` | 703, 95.3%, 94.9%, 96.1% | 702, 94.0%, 95.0%, 96.1% | 700, 96.9%, 95.2%, 96.3% |
| Spreads 90¢+ | `hl` | 704, 96.7%, 95.2%, 96.2% | 703, 94.7%, 95.1%, 96.2% | 698, 94.7%, 94.9%, 96.1% |
| Spreads 90¢+ | `mixd` | 703, 96.7%, 95.1%, 96.2% | 702, 94.6%, 95.2%, 96.2% | 700, 94.9%, 94.9%, 96.1% |

**Combo multiplier efficiency.** A feature helps the multiplier only if a cell hits above its ask. For transition share, late-clock share, both efficiency terms and the type-mix increment, no tercile on any 90¢+ group beats its ask by more than one point. The only cells that do are the steal-transition cells on NO Over legs, covered next.

### 9.4 The steal-transition lead, with its full audit trail

**What showed up.** On NO Over legs at 90¢+, the third with the most expected steal transition (signed-low tercile) hit 98.1% against a 94.5¢ ask; the third with the least hit 88.1% against 94.3¢ [M].

**Why it is not promoted.**

1. *It is confined to December.* Slope of total-minus-close on the standardised game feature, date-clustered [M]:

| Period | Games | Points per SD | z |
|---|---|---|---|
| Nov 15–Dec 2 | 602 | −0.28 | −0.3 |
| Dec 3–23 | 814 | −1.75 | −3.3 |
| All | 1,416 | −1.10 | −2.0 |

2. *At the closing line it is not monotone and it reverses in November* [M]. Buckets use fixed cuts on the centred game feature (≤ −0.005, between, ≥ +0.005).

| Period | Expected steal transition | Games | Mean total minus close | NO Over +20 | NO Over +25 | YES Over −20 | YES Over −25 |
|---|---|---|---|---|---|---|---|
| Nov 15–Dec 2 | Low | 192 | +0.84 | 88.5% | 93.2% | 90.1% | 94.3% |
| Nov 15–Dec 2 | Middle | 200 | +0.76 | 88.5% | 92.5% | 91.5% | 94.5% |
| Nov 15–Dec 2 | High | 210 | +1.28 | 85.2% | 89.0% | 88.6% | 95.2% |
| Dec 3–23 | Low | 280 | +1.68 | 87.5% | 90.7% | 91.1% | 93.9% |
| Dec 3–23 | Middle | 254 | +0.10 | 90.9% | 96.9% | 89.4% | 94.1% |
| Dec 3–23 | High | 280 | −2.23 | 89.6% | 93.9% | 85.0% | 92.5% |

3. *The real-leg sample is the same December games,* so it is not independent of row 2 of the first table.
4. *It is one of nine game features tested on several outcomes.* Its best real-leg score statistic is 2.66 on 18 degrees of freedom. A Bonferroni cut for nine features alone is about 3.2.
5. *The YES side does not agree week to week* [M]:

| Week | NO Over 90¢+, high-steal games: n, hit, ask | NO Over 90¢+, low-steal games: n, hit, ask | YES Over 90¢+, high-steal games: n, hit, ask | YES Over 90¢+, low-steal games: n, hit, ask |
|---|---|---|---|---|
| Dec 3–9 | 146, 98.6%, 94.7% | 149, 92.6%, 94.8% | 149, 80.5%, 94.0% | 163, 92.0%, 94.0% |
| Dec 10–16 | 96, 97.9%, 94.6% | 78, 87.2%, 94.3% | 127, 96.9%, 94.3% | 77, 88.3%, 93.8% |
| Dec 17–23 | 84, 97.6%, 93.7% | 72, 77.8%, 93.5% | 82, 91.5%, 93.9% | 95, 95.8%, 93.8% |

Cells in this table use tercile cuts from all 90¢+ total legs pooled (centred game feature ≤ −0.0045 or ≥ +0.0056), so their counts differ slightly from §9.3, where cuts are taken within each side.

One leg per game, NO side: 164 high-steal games hit 98.2% at a 94.9¢ ask; 150 low-steal games hit 89.3% at 94.6¢ [M].

6. *It is not a charting construct.* Team steal-transition share correlates 0.899 with the plain share of possessions that start with a steal [M]. A box-score steal rate carries the lead, and CLA-162 found it from the steal rate directly: games with high expected steal rate finished under the close in December (r = −0.096) and not in November (−0.012) [V].

**What I recommend.** Do not open a second forward test. CLA-162 §10.4 already pre-registered one on the steal-rate flag (400 flagged and 700 unflagged games) [V]. Add one cell to it: **NO Over legs at 90¢+ in flagged games**, pass if the hit rate exceeds the ask by 1.5 points with the Wilson 95% lower bound above the ask on 300+ one-per-game legs across at least two calendar months. What it would be worth if real: at a 94.9¢ ask and a 98.2% hit rate, $100 staked buys 105.4 contracts and expects +$3.48; at the mid-implied 93.6% it expects −$1.37 [C]. The sign of the dollar value depends entirely on whether December persists, which is why it stays at $0.

## 10. Would a charted label change the answer?

### 10.1 The ceiling from perfect foresight [M]

Suppose we knew the game's realised possession mix before tip. This is far more than any pre-game source could give, and it is contaminated in our favour: missed shots create both transition chances and low totals.

| Realised quantity | r with total minus close | r with its absolute value |
|---|---|---|
| Game transition share | −0.085 | −0.057 |
| Game steal-transition share | −0.051 | −0.096 |
| Game late-clock share | −0.189 | +0.009 |
| Possessions | +0.398 | +0.116 |

| Tercile of realised late-clock share | Games | Mean total minus close | NO Over +25 | YES Over −25 |
|---|---|---|---|---|
| Low | 488 | +3.66 | 89.5% | 97.5% |
| Middle | 457 | +0.55 | 91.9% | 92.8% |
| High | 471 | −3.35 | 97.0% | 91.5% |

| Tercile of realised transition share | Games | Mean total minus close | NO Over +25 | YES Over −25 |
|---|---|---|---|---|
| Low | 473 | +1.98 | 90.7% | 94.1% |
| Middle | 477 | +0.51 | 92.5% | 95.4% |
| High | 466 | −1.56 | 95.3% | 92.5% |

Perfect foresight of the realised transition share explains 0.7% of the variance in the total's miss. Pre-game features explain 29% of the variance in that share (§6.3). Even if the whole relation were causal, a pre-game transition feature could reach r ≈ 0.085 × 0.534 = 0.045 with the miss [C], which is 0.2% of its variance. Possessions, the quantity the market already prices through the total, is five times stronger than any mix variable.

### 10.2 The fidelity bar [C]

For a leg with hit rate `p`, a feature with logit slope `β` per SD lowers the Brier score by about `[p(1 − p)]²·β²`.

| Quantity | Value |
|---|---|
| Brier gain required (promotion bar) | 0.0005 |
| `[p(1 − p)]²` at p = 0.92 | 0.00542 |
| Slope required | 0.30 logit per SD (2.2 points of hit rate per SD) |
| Largest out-of-sample slope on a 90%+ game or team family (§8) | 0.13 (`hr` on `T_FL_14`; `hl` on `NO_OVER_25` is 0.12) [M] |
| Multiplier needed | 2.3× |
| Reliability gain needed (multiplier squared) | 5.5× |
| Best multiplier a perfect label can give, `1/√SB` | 1.05 (`hl`), 1.10 (`tr`), 1.12 (`ph`), 1.16 (`ts`), 1.40 (transition efficiency), 1.70 (transition efficiency allowed) |

A slope scales with the square root of reliability. To lift 0.13 to 0.30 the label would need 5.5 times the twin's reliability. The twin's reliabilities are 0.35 to 0.90, so the largest possible ratio is 2.9, and that is for transition efficiency allowed, whose measured slopes are near zero. For the share features the ratio available is 1.1 to 1.4.

**The closest case is the star floor.** Before the market-implied team total entered the baseline, the harness showed one-step slopes up to 0.26 on that family [M]; with it, the largest are 0.161 on `pt` (z = 1.6) and 0.149 on `hl` (z = −2.0) (§8.6). The bar at p = 0.927 is 0.33 logit per SD [C]. Perfect reliability takes `hl` to 0.157, worth 0.00011 Brier. For `pt`, the generous multiplier of 1.40 to 1.70 gives 0.23 to 0.27, still short, and that slope is not distinguishable from zero. Transition efficiency is also the feature a charted label helps least: its low reliability comes from having about 190 transition possessions per team, not from mislabelled ones.

### 10.3 What only a charted source could add

Play types inside the half court. Nothing in this report tests them, because play-by-play cannot see them. That is a different hypothesis from "the twin is too noisy", and the evidence against it is indirect: half-court efficiency as a whole adds nothing beyond aggregate efficiency (r = 0.975; §6.4), and the closing line already absorbs aggregate efficiency (§7). A play-type split would have to find leg-relevant variance that neither the aggregate nor the market holds. I would not pay for a feed on that prior.

## 11. Verdict by use

| Use | Evidence | Verdict |
|---|---|---|
| Protected star floors (`*PROT` YES props) | 2,669 star legs: late-clock share −1.0 point per SD, z = −2.0, worth 0.0001 Brier; a tempo construct. No Kalshi NCAAB player props exist to test at real prices | **Reject.** No floor rung changes. `*PROT` stays mandatory on every YES player prop |
| Right-tail breakouts and NO ceilings | `P_PTS_CE15`: one in-sample effect from aggregate efficiency (z = −2.8), worse walk-forward. `T_CE_14`: 0 of 10 features lowered Brier | **Reject** |
| Tail-total boosters | 54 walk-forward tests, 8 lowered Brier, none by 2 SE. Real legs 90¢+: no walk-forward gain on the mid. No feature predicts the size of the miss | **Reject.** One steal-rate lead passed to CLA-162's forward test |
| Alt-spread boosters | 32 walk-forward tests, largest gain −0.00047 at z = −1.2. Real spread legs 90¢+: all changes within ±0.0002 | **Reject** |
| Dabble 16-leg accuracy | No NCAAB Dabble legs on disk. Proxy: nine of ten features worse, the tenth better by 0.0001 | **Reject.** Slips stay at exactly 16 legs |
| Combo multiplier efficiency | No cell beats its ask by more than one point except the steal cells | **Reject** |
| Pre-bet and post-mortem audit | The shadow row is cheap and its inputs are already computed | **Shadow** (§12) |
| Scraper for Barttorvik, Synergy or CBB Analytics | Twin reliability 0.74–0.90 on shares; sampling noise, not labelling, is the limit; fidelity bar unreachable | **Do not build** |

This agrees with CLA-069 ("a charted-transition scraper is not justified") and CLA-163 ("reject") [V], and adds the type-level evidence and the ceiling they did not compute.

## 12. Shadow-output schema

Proposed file: `research/shadow/ncaab_ptype_shadow.jsonl` (not created). One row per team per game, written when the pre-bet audit runs. Zero dollars; `action` is always `"none"`.

| Field | Type | Definition |
|---|---|---|
| `ts_utc` | string | Write time |
| `source` | string | `"espn_pbp_ptype_twin_v1"` |
| `game_id`, `date_et` | string | ESPN event id; Eastern date |
| `team_id`, `opp_id`, `is_home` | string, string, bool | ESPN team ids |
| `g_prior_team`, `g_prior_opp` | int | Earlier D1 games behind each side's rates; row is written only if both ≥ 4 |
| `n_poss_prior_team`, `n_poss_prior_opp` | int | Possession denominators |
| `asof_max_date` | string | Latest game date used; must be before `date_et` |
| `tr_exp`, `ts_exp`, `hl_exp` | float | Matchup shares (§5) |
| `pt_exp`, `ph_exp`, `pp_exp` | float | Matchup points per possession |
| `mixd`, `tdep`, `deny` | float | §5 |
| `L_tr`, `L_ts`, `L_hl` | float | League as-of values used for centring |
| `g_ts_c`, `g_hl_c`, `g_tr_c` | float | Game mean of both sides minus the league value |
| `flag_late_clock` | bool | `hl_exp − L_hl ≥ 0.064` (one SD; §5) |
| `flag_steal_env` | string | `"high"` if `g_ts_c ≥ 0.005`, `"low"` if `≤ −0.005`, else `"mid"` (cuts from §9.4) |
| `ou_close`, `spread_close` | float | For the post-mortem join |
| `action` | string | `"none"` |

Post-mortem use: when an NCAAB total or spread leg busts, tag the ticket row with `flag_steal_env` and `flag_late_clock` so the forward test accumulates without anyone having to rebuild the features.

## 13. Pseudocode and prototype

```
for each final game, in order of Eastern date:
    events = plays filtered to shot / free throw / turnover / off reb / def reb / steal
    swap a steal that precedes its own turnover at the same second
    for each run of events by one team within one period:      # one possession
        start = L if it opens with a steal, D if a defensive rebound,
                M if the previous possession ended on a make, P at a period start, else X
        t0    = time of the steal or rebound (L, D) or of the previous possession's last event
        first = time of first shot / free throw / turnover minus t0
        type  = U  if first is missing or negative
                TS if start == L and first <= 10
                TD if start == D and first <= 10
                EM if start == M and first <= 10
                HE if first <= 10
                HM if first <= 20
                HL otherwise
        add 1 possession and its points to (team, type)

for each date D, before updating with D's games:
    L       = league totals over all earlier D1 games
    f(team) = shrunk rates from the team's earlier D1 games (k = 150 shares, 225 PPP); skip if < 4 games
    m(S, O) = f_o(S) + f_d(O) - L           for tr, ts, hl, pt, ph, pp
    mixd    = tr*pt + (1 - tr)*ph - pp
    write one shadow row per side
```

Files beside this report, in `research/claude_architect/reports/CLA-164_scripts/`:

| File | Content |
|---|---|
| `README.md` | Run order, row formats and the exact `jq` programs for the classifier, the feature table and the walk-forward harness |
| `cla164_ptype_shadow.py` | Python version of the classifier and the as-of feature builder that writes the §12 rows. **Never executed** (Python is refused in this runner); treat it as a specification |
| `ptype_game_2027.jsonl` | 2,757 games: per team, per type, counts of possessions, points and first-action kinds; per-team shot tallies |
| `game_ptype_feats.jsonl` | 2,226 D1 games with as-of team rates, matchup features, league values and realised counts |
| `legs.jsonl`, `legs_p2.jsonl` | Synthetic leg rows (19 families); player rows re-keyed with `imp_rel` |
| `wf.jsonl` | 176 walk-forward results with tercile tables |
| `player_full_fit.jsonl` | §8.6 refit |
| `kal_legs.jsonl`, `kal_tests.jsonl` | Real Kalshi legs joined to features; §9 results |

## 14. Promotion and rejection criteria

**Rejected now.** Every feature in §5 as a probability input, gate, veto, booster filter or stake modifier. The charted-data scraper.

**What would reopen it.** All of the following, on forward data only:

1. At least 3,000 graded real legs at a mid of 90¢ or more, quote under 5¢ wide, across 40+ slate dates and two calendar months.
2. Walk-forward Brier change against the mid of −0.0005 or better, with date-clustered z ≤ −2.5.
3. The same sign in each calendar month.
4. For a flag used to pick legs: the flagged cell hits above its ask by 1.5 points, with the Wilson 95% lower bound above the ask, on 300+ one-per-game legs.
5. For a flag used as a veto: the flagged cell hits below its mid by 3 points with the Wilson upper bound below the mid, and removing it does not force a tighter rung. If a safer ceiling rung is at its exposure cap, the builder switches to a different player; it never drops to a tighter rung.

**What would justify buying charted data.** A forward shadow in which `hl_exp` or `tr_exp` reaches a slope of 0.20 logit per SD or more on 90¢+ legs (two-thirds of the bar), so that a realistic reliability gain could close the rest. Today the largest slope is 0.13 and unstable in sign across families.

**Kill rule for the shadow columns.** Drop them after 60 slate dates if no feature reaches |z| ≥ 2 against the mid on 90¢+ legs.

## 15. Standing constraints

- Scope is the six core sports. This report touches NCAAB only; the quantity does not exist outside basketball.
- Every Kalshi parlay keeps Protected Picks enabled. `*PROT` stays mandatory on every YES player prop.
- Dabble slips are always exactly 16 legs.
- If a safer ceiling rung is at its exposure cap, switch to a different player. Never drop to a tighter rung.
- Leg hit probability and calibration come before quote value. Nothing here trades calibration for price.
- Stakes are in dollars. This brief changes $0.
- Research only: no production edit, no bet, no RFQ, no daemon restart, no commit, no push, no SQLite file opened.

## 16. Limits

- **One season, 39 days of features.** The first training fold has 156 games. November tails were fatter than December's, so the walk-forward baseline understates December hit rates by 1 to 4 points. Feature tests are relative to that same baseline.
- **No charted comparison.** Twin fidelity is argued from reliability, a binomial bound and a ceiling test. If a charted label measured a different construct from the timing rule (not just a cleaner one), these bounds would not cover it. §10.3 says what that construct would be.
- **Synthetic player rungs.** Kalshi lists no NCAAB player props in our panel, so protected floors were tested at rungs defined from the player's own history, with a model baseline in place of a price.
- **Early-clock rule.** `EM` uses 10 seconds here; CLA-069 used 7 seconds and counted 2.6% of possessions against 6.0% here. Nothing downstream depends on it.
- **Clock resolution.** ESPN stamps plays to the second and scorers batch entries around stoppages. CLA-069 measured r = 0.957 between the 8-second and 10-second transition shares [V], so the label is not threshold-fragile.
- **Clustered errors use 31 dates (19 for real legs).** With so few clusters the z values are generous; I compared real-leg statistics with t on 18 degrees of freedom.
- **The Python prototype was not run.**
