# CLA-904 — Walk-Forward Validation: Rebound-Chance Conversion % (pass 4)

**Author:** Claude Architect (Worker 5) · **Date:** 2026-12-30 (PT) · **Status:** research / shadow specification only
**Catalog item:** NBA-01 in `research/discovery/niche_micro_stats_catalog.md`
**Helper files:** `research/claude_architect/reports/CLA-904_scripts/` (`README.md` holds the programs; `wf904.jsonl`, `fwd26_904.json`, `prot904.json`, `multiple_testing_ledger.jsonl`)
**Earlier passes on this topic (read, not repeated):** CLA-138 (walk-forward vs box ladder and vs ask), CLA-228 (prototype and Dec 26 forward day), CLA-323 (leg rules), CLA-417 (post-mortem), CLA-509 (cross-sport), CLA-602 (live / sharp market).

Evidence tags: **[M]** measured in this session from files on disk; **[R]** read from an earlier report or its scripts README; **[U]** not verified here.

---

## 0. Verdict

**Reject, and close the walk-forward family for the on-floor twin.** This pass ran the one test the earlier passes had not: a strictly chronological, expanding-window model that starts from the pre-tip Kalshi **mid** (the anchor later briefs settled on as the leg probability) and asks whether as-of conversion % moves realized hit rate, calibration or Brier score out of sample. It does not, in any target class. Six test families, 92 cells, nothing promoted.

| Target use | New test in this pass | Sample | Result | Verdict |
|---|---|---|---|---|
| 90%+ YES floors (standard series) | Expanding walk-forward, mid as offset, 12 test dates | 257 legs, 87 games | Brier: mid 0.0589, recalibrated mid 0.0590, + conversion 0.0590. Conversion gain −0.20e-4 (date t −0.46). Slope −0.65 points per SD (z −0.58) | **Reject** |
| Protected star floors (placed `*PROT` YES) | Walk-forward coefficient applied to placed protected legs, Dec 21–26 | 220 legs, 36 games | Brier 0.0905 → 0.0904 (+0.48e-4, game t 0.55). Slope −1.36 points per SD (z −0.51). 96c+ went 42 of 42 in every conversion tercile | **Reject** (the 96c+ band does the work, not conversion) |
| NO ceilings at 90%+ (research only; no player NO ceilings on live tickets) | Same walk-forward | 467 legs, 91 games | Gain +0.27e-4 (t 0.21). Slope +0.24 (z 0.27) | **Reject** |
| Right-tail breakouts | All NO-side legs as the breakout event | 1,681 legs | In-sample coefficient positive in all 12 folds (0.22 to 0.63), out-of-fold gain −2.18e-4 (t −0.64) | **Reject** (in-sample pattern does not travel) |
| Conversion-implied cushion (rung vs projected minutes × conversion) | Fourth arm | 257 YES 90%+ legs | Makes Brier worse: −1.74e-4 (t −2.46, better on only 1 of 12 dates) | **Reject** |
| Dabble 16-leg accuracy | Slate selection: 16 distinct players ranked by mid vs by model | 12 slates, 157 legs | 148 of 157 either way (94.3%); perfect slates 5 vs 5 | **No change** |
| Combo multiplier efficiency | Same selection, posted multiple | 12 slates | Same legs picked; log multiple 0.77 vs 0.77 | **No change** |
| Tail-total / spread boosters | Data check | — | No NBA total or spread legs in the tracker universe on disk; player conversion nets to about zero across the two teams, so it has no game-total aggregate. CLA-138's team-level null stands (z 0.19, 0.62) [R] | **Reject stands; not re-testable** |
| Out-of-time block | Weights frozen through Dec 25, scored on Dec 26 | 74 tight legs, 7 games | vs recalibrated mid +3.46e-4 (game t 0.79); vs raw mid −4.55e-4 (t −0.79) | **Null** |
| Pre-bet / post-mortem audit | — | — | Nothing to add pre-bet. CLA-138's three-way miss label (minutes / chances / conversion) stays as a reporting label | **No change** |

**What the numbers say about our target.** Tight-quote rebounds floors at mid 90%+ hit 93.8% out of sample (241 of 257), and placed protected floors at ask 96c+ hit 42 of 42 here (48 of 48 and 53 of 53 in earlier counts [R]). The route to near-perfect rebounds legs is the 96c+ protected band and the existing rules, not this stat. Protected asks of 90–96c hit 88 of 101 (−5.3 ± 3.0 points vs ask), and conversion does not sort that band (z −0.25).

**Why another pass will not change this.** The out-of-fold slope at 90%+ is −0.65 ± 1.12 points per SD (YES) and +0.24 ± 0.89 (NO). Even at the top of the 95% interval (+1.5 points per SD), reaching the forward t ≥ 3.0 promotion bar needs about 60 slate dates in total, five times the current test set; at +1.0 it needs about 136 (section 9). The twin is rebounds per minute under another name (log-log r 0.995 [R]), and the mid already prices rebounds per minute.

**The only open route** is the true tracking stat (`reboundChancesTotal`), which is still not on disk [M]. Section 11 gives the reopen conditions. Until then, do not queue a pass 5.

No production file, gate, daemon, database or order was touched. Protected Picks stay on for every Kalshi parlay, `*PROT` stays mandatory on YES player props, Dabble slips stay at 16 legs, and a capped safer rung still means switching players, never a tighter rung.

---

## 1. What this pass adds

| Earlier pass | What it tested | Anchor | What was left open |
|---|---|---|---|
| CLA-138 | 8-feature ladder, five date blocks, box panel; real legs | box-score ladder; Kalshi **ask** | never anchored on the mid; real-leg test was a single in-sample slope |
| CLA-228 | Prototype; THIN and HOT flags; Dec 26 forward day | ask | flags only, no fitted model against the mid |
| CLA-323 | Cushion gate for anchors | ask / mid | class gate, not conversion |
| CLA-417 | Miss decomposition, ticket flips | ask | conversion vetoes flip 0 tickets |
| CLA-509 | NCAAB / NHL / NFL analogues | box ladders | conversion does not carry anywhere |
| CLA-602 | Steam, news, halftime | last mid | conversion as a feature was not fitted |

New in this pass [M]:

1. **Mid-offset walk-forward** with one fold per slate date (12 test dates, expanding window), fitted separately for floors and ceilings, with a recalibration arm so the conversion feature is credited only for what it adds beyond recalibrating the mid.
2. **A conversion-implied cushion arm** that uses the tracker's pre-tip projected minutes instead of average box minutes.
3. **Frozen-cut tercile tables** (cuts set on Dec 3–7, applied to Dec 8–25).
4. **Slate-level selection test** (16 and 8 distinct players per slate), which is the Dabble and combo question asked directly.
5. **Placed protected floors against a mid estimate** on 220 legs across five dates including Dec 22 and Dec 23, which earlier panel joins mostly dropped.
6. **Dec 26 scored with a fitted model** frozen through Dec 25.
7. **Power and futility arithmetic** and a reopen rule.

---

## 2. Data, sample and leak control

**Sport scope.** NBA only. No soccer, tennis, UFC or other sport appears.

| Source [M] | Rows | Used for |
|---|---:|---|
| `CLA-602_scripts/j1.jsonl` | 3,632 graded standard-series Kalshi rebounds legs, Dec 3–25, 17 slate dates, 109 games, 233 players (1,488 YES, 2,144 NO) | main walk-forward. Carries last pre-tip mid `ml`, ask `al`, width `wl`, projected minutes `pmn`, result `hit`, and the CLA-138 as-of fields `c20s` (shrunk 20-game conversion) and `pc` (as-of position mean conversion) |
| `CLA-228_scripts/fwd_dec26.jsonl` | 118 unique Dec 26 legs with as-of features (`cvp` = ln(c20s / position mean), checked on two rows) | Dec 26 features |
| `CLA-794_scripts/d26_classified.jsonl` | 103 Dec 26 rebounds legs with mid and width (59 `*PROT` YES, 11 standard YES, 33 NO) | Dec 26 mids and outcomes |
| `CLA-794_scripts/u794.jsonl` | 247 placed `*PROT` rebounds YES legs, Dec 21–26 (85, 8, 72, 23, 59 by date), with ask `a`, mid estimate `est`, outcome | protected floors |

**Filters.** Width under 5c (CLA-125 rule) leaves 3,404 legs. Dec 3–7 (5 dates, 564 legs) are train-only. Test set: Dec 8–25, 12 dates, 2,840 legs (1,159 YES, 1,681 NO), 91 games.

**Leak control.** `c20s` and `pc` use only games dated before the leg's slate [R: CLA-138 README P4]. The mid is the last tracker quote before tip. Each test date is scored with weights fitted on earlier dates only. Tercile cuts come from Dec 3–7 only. No outcome from Dec 27 onward was opened.

**Two data-state findings other workers need** [M]:

1. **Earlier extracts are gone.** `CLA-138_scripts/` now holds only its README and the unexecuted prototype (`onfloor.jsonl`, `feat138.jsonl`, `oof138.jsonl`, `legs138*.jsonl` are absent). Also absent: `CLA-228_scripts/hist228.jsonl` and `wf228.jsonl`, `CLA-067_scripts/pg.jsonl`, `CLA-082_scripts/pg82.jsonl`, everything in `CLA-053_scripts/`, `CLA-102_scripts/prot_yes_joined.jsonl`, the `CLA-417` and `CLA-229` JSONL extracts. I found no archive note in the reports or architect folders and no git history for the two files I checked; the cause is unknown. Consequence here: the last-five "hot" conversion field could not be rebuilt, so the HOT flag was not re-scored (CLA-228 already failed it on Dec 26 [R]).
2. **Sealed games sit in the raw folder.** `data/raw/nba_v2/summary/` now has 346 files; two (`401910205`, `401910206`) are games of the Dec 27 slate (header date `2026-12-28T02:00Z`). I read only their header id and date. Any rebuild that runs `cat summary/*.json` will pull sealed box scores into features and outcomes unless it filters on the header date first.

**Limits of the sample.** One partial season, 17 slate dates, legs within a game are correlated (errors are clustered by date or game throughout). I could not re-derive `c20s` and `pc` because their source extracts are gone; their construction rests on the CLA-138 README.

**Tools.** Python needs approval in this runner, so every number is from inline single-line `jq`. The Python in section 10 is unexecuted.

---

## 3. Feature definitions

All in event space: the event is "rebounds ≥ rung k".

| Symbol | Definition | Source |
|---|---|---|
| `e` | mid-implied event probability: `mid` for a YES leg, `1 − mid` for a NO leg, clipped to [0.005, 0.995] | last pre-tip quote |
| `y` | 1 if rebounds ≥ k (`hit` for YES, `1 − hit` for NO) | grading |
| `c20s` | (rebounds over last 20 earlier games + 60 × position conversion) / (on-floor chances over those games + 60) | CLA-138 twin |
| `pc` | as-of mean conversion of the player's position | CLA-138 |
| **`x1`** | `ln(c20s / pc)`, clipped to ±1.5. Conversion relative to position. SD on 90%+ floors 0.24 (one SD ≈ 24% above or below position norm) | this pass |
| **`x2`** | conversion-implied cushion: `λ = pmn × 65.3 / 36 × c20s`; `x2 = (λ − (k − 0.5)) / sqrt(λ + 1)`, clipped to ±4. `pmn` is the tracker's projected minutes at the last pre-tip quote; 65.3 is the league on-floor chance rate per 36 minutes [R: CLA-138] | this pass |

Note on `x2`: 65.3 is a full-sample league constant from CLA-138 (5% spread across players), so it carries a mild look-ahead. The arm is rejected anyway.

On-floor chances are a **twin** of the catalog stat: every player-credited rebound while the player is on the floor is a chance. The NBA tracking definition (within 3.5 feet of the ball) is not on disk [U for the definition; M for the absence: `data/raw/nba_tracking/` holds only `ARCHIVED_TO_DRIVE.md`].

---

## 4. Walk-forward design

Fixed before any scoring pass was read:

- **Arms.** M0 `p = e` (the mid). M1 `logit p = a + b·logit(e)` (recalibrated mid). M2 `M1 + c·x1`. M3 `M2 + d·x2`.
- **Fits.** Separate for YES legs (floors) and NO legs (ceilings). Newton, 8 steps, start at `b = 1`, ridge 1.0 on `c` and `d` only.
- **Folds.** For each test date D (6th to 17th slate date), train on all tight legs dated before D, score D. Training size grows from 564 to 3,222 legs.
- **Primary statistic.** Brier(M1) − Brier(M2): what conversion adds beyond recalibration. t over per-date sums of squared-error differences (12 clusters); game-clustered t as a cross-check.
- **Classes.** YES mid 90%+, NO mid 90%+, 80–90% bands, all YES, all NO, all.
- **Bar.** Forward t ≥ 3.0 on an untouched block, per the standing promotion rule. Nothing below that is a lead.

---

## 5. Results on standard-series legs [M]

### 5.1 Arms by class (test dates Dec 8–25)

Brier to four decimals; gains in units of 1e-4 Brier per leg, computed from unrounded values; positive = the later arm is better. t is date-clustered (12 dates).

| Class | Legs | Hit % | Mid % | Brier mid | Recal. mid | + conversion | + cushion | Conversion vs recal. (t) | Conversion vs mid (t) | Cushion vs conversion (t) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| YES 90%+ | 257 | 93.77 | 92.52 | 0.0589 | 0.0590 | 0.0590 | 0.0592 | −0.20 (−0.46) | −1.32 (−0.55) | −1.74 (−2.46) |
| YES 90–96% | 247 | 93.52 | 92.36 | 0.0612 | 0.0614 | 0.0614 | 0.0616 | −0.21 (−0.48) | −1.44 (−0.58) | −1.71 (−2.37) |
| YES 96%+ | 10 | 100.00 | 96.40 | 0.0013 | 0.0012 | 0.0012 | 0.0014 | +0.20 (10 legs) | +1.51 (10 legs) | −2.64 (10 legs) |
| YES 80–90% | 495 | 83.64 | 85.31 | 0.1347 | 0.1354 | 0.1356 | 0.1352 | −2.51 (−1.77) | −8.96 (−2.05) | +4.63 (1.03) |
| YES all | 1,159 | 81.71 | 82.58 | 0.1410 | 0.1413 | 0.1413 | 0.1412 | −0.14 (−0.08) | −3.24 (−1.00) | +1.08 (0.25) |
| NO 90%+ | 467 | 94.22 | 93.64 | 0.0547 | 0.0549 | 0.0549 | 0.0549 | +0.27 (0.21) | −1.46 (−0.50) | −0.54 (−1.14) |
| NO 80–90% | 604 | 85.60 | 85.10 | 0.1218 | 0.1222 | 0.1224 | 0.1225 | −2.54 (−0.52) | −6.53 (−0.96) | −0.53 (−0.37) |
| NO all | 1,681 | 84.59 | 82.75 | 0.1246 | 0.1245 | 0.1247 | 0.1248 | −2.18 (−0.64) | −1.62 (−0.27) | −0.79 (−0.74) |
| All | 2,840 | 83.42 | 82.68 | 0.1313 | 0.1314 | 0.1315 | 0.1315 | −1.35 (−0.66) | −2.28 (−0.73) | −0.03 (−0.02) |

Game-clustered t for conversion vs recalibrated mid: YES 90%+ −0.32, YES 80–90% −1.80, NO 90%+ 0.20, all −0.69.

Reading:

- **No arm beats the raw mid in any class.** Recalibrating the mid alone loses a little (all legs −0.93e-4, t −0.32), which repeats the "book the mid" result from the gate briefs.
- **Conversion adds nothing beyond recalibration.** At 90%+ the change is −0.20e-4 for floors and +0.27e-4 for ceilings, both inside ±0.5 t.
- **The cushion arm is harmful at 90%+ floors**: better on only 1 of 12 dates. Its in-sample coefficient is large and positive in every fold (0.26 to 0.79) while the mid's own weight drops to 0.62–1.01, the signature of a regressor that is collinear with the price and fits noise.

### 5.2 Calibration buckets (leg space, test dates)

| Side | Mid band | Legs | Games | Hit % | Mid % | Ask % | Recal. % | + conv. % | Hit − mid (± game SE) | Brier mid | Brier + conv. |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| YES | under 0.80 | 407 | 91 | 71.74 | 72.97 | 73.83 | 73.52 | 73.50 | −1.22 ± 2.21 | 0.2004 | 0.2002 |
| YES | 0.80–0.90 | 495 | 91 | 83.64 | 85.31 | 86.19 | 85.99 | 86.00 | −1.68 ± 1.46 | 0.1347 | 0.1356 |
| YES | 0.90–0.93 | 163 | 74 | 93.87 | 91.40 | 92.28 | 91.85 | 91.85 | +2.47 ± 1.77 | 0.0582 | 0.0584 |
| YES | 0.93–0.96 | 84 | 57 | 92.86 | 94.23 | 95.07 | 94.69 | 94.70 | −1.37 ± 2.80 | 0.0672 | 0.0673 |
| YES | 0.96+ | 10 | 9 | 100.00 | 96.40 | 97.40 | 96.59 | 96.62 | +3.60 (10 legs) | 0.0013 | 0.0012 |
| NO | under 0.80 | 610 | 91 | 76.23 | 72.07 | 72.85 | 74.00 | 74.14 | +4.16 ± 1.95 | 0.1808 | 0.1804 |
| NO | 0.80–0.90 | 604 | 91 | 85.60 | 85.10 | 85.92 | 84.97 | 84.83 | +0.49 ± 1.32 | 0.1218 | 0.1224 |
| NO | 0.90–0.93 | 216 | 88 | 92.59 | 91.59 | 92.47 | 90.80 | 90.62 | +1.01 ± 1.95 | 0.0694 | 0.0697 |
| NO | 0.93–0.96 | 145 | 74 | 95.86 | 94.53 | 95.49 | 93.49 | 93.62 | +1.33 ± 1.58 | 0.0399 | 0.0400 |
| NO | 0.96+ | 106 | 63 | 95.28 | 96.63 | 97.65 | 95.76 | 95.89 | −1.35 ± 2.01 | 0.0450 | 0.0450 |

The tight mid is calibrated within two game-clustered standard errors in eight of ten bands. The exceptions are NO under 0.80 (+4.2 ± 2.0), which is outside every target class and is a NO-ceiling cell that live tickets do not use, and the 10-leg YES 0.96+ cell, where all ten hit. The bucket means of the conversion column never differ from the recalibrated column by more than 0.2 points: the model barely moves prices, and where it does, Brier does not improve.

### 5.3 Out-of-fold residual slope

Points of event rate per one SD of `x1`, after removing the mid; date-clustered z. For a NO leg a positive number means high conversion made the ceiling bust more often.

| Class | Legs | vs mid | vs recalibrated mid | Dec 8–16 | Dec 17–25 |
|---|---:|---:|---:|---:|---:|
| YES 90%+ | 257 | −0.65 (z −0.58) | −0.66 (−0.59) | −2.58 (−1.59) | +0.96 (0.63) |
| NO 90%+ | 467 | +0.24 (0.27) | +0.27 (0.29) | −0.74 (−0.56) | +1.04 (0.82) |
| YES 80–90% | 495 | +2.31 (1.42) | +2.36 (1.44) | +2.96 (1.63) | +1.63 (0.60) |
| NO 80–90% | 604 | +0.88 (0.62) | +0.92 (0.66) | −0.55 (−0.30) | +2.28 (1.08) |
| YES all | 1,159 | −0.50 (−0.55) | −0.49 (−0.55) | −1.56 (−1.60) | +0.59 (0.39) |
| NO all | 1,681 | −0.07 (−0.11) | +0.23 (0.33) | +0.17 (0.31) | −0.31 (−0.25) |

No cell reaches |z| 2, and the two 90%+ classes change sign between date halves.

### 5.4 Frozen-cut terciles at 90%+

Cuts from Dec 3–7 only: YES −0.0819 and 0.1008; NO −0.1222 and 0.0709.

| Class | Conversion tercile | Legs | Games | Hit % | Mid % | Hit − mid (± game SE) |
|---|---|---:|---:|---:|---:|---:|
| YES 90%+ | low | 77 | 54 | 94.81 | 92.78 | +2.03 ± 2.49 |
| YES 90%+ | middle | 75 | 46 | 94.67 | 92.14 | +2.53 ± 2.55 |
| YES 90%+ | high | 105 | 63 | 92.38 | 92.60 | −0.21 ± 2.44 |
| NO 90%+ | low | 216 | 84 | 94.91 | 94.32 | +0.59 ± 1.38 |
| NO 90%+ | middle | 159 | 80 | 94.97 | 93.59 | +1.38 ± 1.86 |
| NO 90%+ | high | 92 | 59 | 91.30 | 92.16 | −0.85 ± 2.84 |

High-conversion floors are not safer than low-conversion floors (92.4% vs 94.8%), which is the opposite of the catalog hypothesis, and neither gap is distinguishable from zero.

### 5.5 Fold weights: why the in-sample picture misleads

Conversion coefficient `c` by test date (12 folds), then the final fit through Dec 25:

- **Floors (YES):** −0.019, −0.010, −0.181, −0.158, −0.204, −0.205, −0.263, −0.217, −0.024, −0.006, −0.042, −0.071; final −0.127 (1,389 legs).
- **Ceilings (NO):** 0.626, 0.467, 0.369, 0.359, 0.289, 0.268, 0.343, 0.333, 0.445, 0.407, 0.374, 0.215; final 0.199 (2,015 legs).

The ceiling coefficient is positive in every fold, which in a single in-sample regression would read as "high-conversion players bust ceilings more than the mid says". Scored forward it earns −2.18e-4 on all NO legs (t −0.64) and its out-of-fold slope is +0.23 points per SD (z 0.33). The coefficient is being carried by the earliest dates and decays as data arrives. This is the sample-size illusion the walk-forward exists to catch.

### 5.6 Per-date gains at 90%+ (conversion vs recalibrated mid)

Sum of squared-error differences × 1e4, with leg counts.

| Date | YES legs | YES gain | NO legs | NO gain |
|---|---:|---:|---:|---:|
| Dec 8 | 4 | +2 | 13 | +44 |
| Dec 10 | 26 | +2 | 67 | −283 |
| Dec 11 | 4 | +1 | 3 | −15 |
| Dec 12 | 25 | +59 | 41 | +205 |
| Dec 13 | 15 | −24 | 27 | −87 |
| Dec 16 | 29 | +19 | 68 | −217 |
| Dec 17 | 11 | −43 | 18 | +87 |
| Dec 18 | 41 | −69 | 60 | +74 |
| Dec 21 | 31 | −13 | 47 | +258 |
| Dec 22 | 11 | +1 | 13 | +32 |
| Dec 23 | 44 | +8 | 79 | +210 |
| Dec 25 | 16 | +6 | 31 | −181 |
| **Mean ± SD** | | −4.25 ± 31.75 (t −0.46) | | +10.58 ± 174.53 (t 0.21) |

---

## 6. Protected floors: placed `*PROT` rebounds YES legs [M]

247 placed protected rebounds floors, Dec 21–26; 220 matched to an as-of conversion value (71, 7, 63, 21, 58 by date; 36 games). Dec 21–25 features come from the same player-date in `j1.jsonl` (ticker player segment ends with first initial + surname); Dec 26 from `fwd_dec26.jsonl`. The 27 unmatched legs are players with no joined standard leg that day (for example Jokić and Dončić tickers).

Anchor: CLA-794's mid estimate `est`. Adjustment: `logit(p) = logit(est) + c_D · x1`, with `c_D` the YES walk-forward coefficient for that date (fitted on earlier dates only; −0.127 for Dec 26).

| Measure | Value |
|---|---:|
| Hit rate | 198 of 220 (90.0%) |
| Mean ask / mean mid estimate | 90.68 / 89.68 |
| Brier, mid estimate | 0.0905 |
| Brier, conversion-adjusted | 0.0904 |
| Gain | +0.48e-4 (game-clustered t 0.55) |
| Residual slope | −1.36 points per SD (z −0.51) |
| Ask 0.90–0.96 only: slope / gain | −1.08 (z −0.25) / +0.91e-4 (t 0.61) |

| Protected ask band | Conversion tercile | Legs | Games | Hits | Hit % | Ask % | Hit − ask (± game SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| under 0.90 | low | 30 | 15 | 26 | 86.67 | 83.83 | +2.83 ± 9.45 |
| under 0.90 | middle | 19 | 14 | 17 | 89.47 | 85.32 | +4.16 ± 6.53 |
| under 0.90 | high | 28 | 20 | 25 | 89.29 | 85.11 | +4.18 ± 5.99 |
| 0.90–0.96 | low | 19 | 15 | 16 | 84.21 | 92.95 | −8.74 ± 8.33 |
| 0.90–0.96 | middle | 38 | 23 | 33 | 86.84 | 92.18 | −5.34 ± 5.36 |
| 0.90–0.96 | high | 44 | 27 | 39 | 88.64 | 92.48 | −3.84 ± 4.28 |
| 0.96+ | low | 16 | 11 | 16 | 100.00 | 97.44 | +2.56 |
| 0.96+ | middle | 10 | 9 | 10 | 100.00 | 97.30 | +2.70 |
| 0.96+ | high | 16 | 15 | 16 | 100.00 | 97.50 | +2.50 |
| **under 0.90** | all | 77 | | 68 | 88.31 | 84.66 | +3.65 ± 4.67 |
| **0.90–0.96** | all | 101 | | 88 | 87.13 | 92.46 | −5.33 ± 2.97 |
| **0.96+** | all | 42 | | 42 | 100.00 | 97.43 | +2.57 |

Reading:

- The band structure earlier passes found is intact on this matched subset: 96c+ perfect, 90–96c short of its ask by about five points.
- Inside the weak 90–96c band the hit rate rises 84 → 87 → 89% from low to high conversion, but the step is 4.4 points against standard errors of 4 to 8 (low vs high differ by about 0.5 standard errors), and the continuous slope is z −0.25. Not a lead. It would take roughly 18 times this sample to put a gap that size two standard errors from zero, and the existing rule (prefer 96c+ protected floors) already removes the whole band.
- Conversion is irrelevant at 96c+: all three terciles are perfect.

---

## 7. Dec 26 out-of-time block [M]

Weights fitted on all 17 dates through Dec 25 (YES `[−0.2165, 1.1323, −0.1269]`, NO `[−0.2915, 0.8758, 0.1988]`), applied to Dec 26 legs with quote width under 5c. Dec 26 was already examined by CLA-228, CLA-324 and CLA-417 with other flags, so it is out-of-time for this model but not untouched.

| Class | Legs | Games | Hit % | Mid % | Brier mid | Recal. | + conv. | Conv. vs recal. (game t) | Conv. vs mid (game t) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All tight legs | 74 | 7 | 86.49 | 88.09 | 0.1189 | 0.1197 | 0.1194 | +3.46 (0.79) | −4.55 (−0.79) |
| NO ceilings | 33 | 7 | 81.82 | 86.08 | 0.1497 | 0.1505 | 0.1501 | +3.70 (0.32) | −3.74 (−0.34) |
| Standard YES | 11 | 7 | 90.91 | 86.14 | 0.0984 | 0.0995 | 0.0983 | +12.21 (1.11) | +0.43 (0.13) |
| `*PROT` YES | 30 | 6 | 90.00 | 91.02 | 0.0925 | 0.0933 | 0.0933 | −0.02 (0.00) | −7.26 (−0.62) |

All 102 Dec 26 legs with a feature, split at the top-tercile cut (no width filter):

| Class | High conversion | Legs | Hits | Hit % | Mid % |
|---|---|---:|---:|---:|---:|
| NO ceilings | no | 15 | 12 | 80.00 | 85.03 |
| NO ceilings | yes | 18 | 15 | 83.33 | 86.94 |
| Standard YES | no | 7 | 7 | 100.00 | 85.00 |
| Standard YES | yes | 4 | 3 | 75.00 | 88.13 |
| `*PROT` YES | no | 31 | 27 | 87.10 | 90.24 |
| `*PROT` YES | yes | 27 | 25 | 92.59 | 89.91 |

Seven games cannot carry a verdict either way. The block is consistent with the main result: the model does not beat the mid.

---

## 8. Dabble 16-leg accuracy, combo multiplier and boosters [M]

### 8.1 Slate selection

For each of the 12 test slates, pick up to N legs with distinct players from the 90%+ pool, ranked four ways. A Dabble slip is always exactly 16 legs; slates with fewer than 16 eligible players are shown only to compare rankings, not as slips.

| Pool | Rank by | N | Slates with full N | Legs | Hits | Hit % | Perfect slates | Mean log posted multiple |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES 90%+ | mid | 16 | 7 | 157 | 148 | 94.27 | 5 | 0.77 |
| YES 90%+ | model (M2) | 16 | 7 | 157 | 148 | 94.27 | 5 | 0.77 |
| YES 90%+ | highest conversion | 16 | 7 | 157 | 146 | 92.99 | 5 | 0.89 |
| YES 90%+ | lowest conversion | 16 | 7 | 157 | 148 | 94.27 | 5 | 0.89 |
| YES or NO 90%+ | mid | 16 | 11 | 182 | 173 | 95.05 | 6 | 0.53 |
| YES or NO 90%+ | model (M2) | 16 | 11 | 182 | 172 | 94.51 | 5 | 0.56 |
| YES 90%+ | mid | 8 | — | 88 | 81 | 92.05 | 6 | 0.37 |
| YES 90%+ | model (M2) | 8 | — | 88 | 82 | 93.18 | 7 | 0.37 |

- Ranking by the model picks nearly the same legs as ranking by the mid in the 16-leg YES pool (mean mid 93.49 vs 93.48, identical miss counts on every slate). In the other pools the difference is one leg in either direction.
- Ranking by raw conversion is no better than ranking by its inverse.
- **Dabble:** no change to how 16-leg slips are built. Graded Dabble rebounds legs on disk are still too few to test directly (59 [R]).
- **Combo multiplier efficiency:** the picked legs carry the same asks (mean 94.33 vs 94.32), so the posted multiple is the same. A stat that moves no leg probability moves no multiplier.

### 8.2 Tail-total and spread boosters

Not re-testable in this pass, for two reasons [M]:

1. The tracker universe on disk (`CLA-781_scripts/g781.jsonl`) holds four NBA markets, all player props (points, rebounds, assists, threes). No NBA total or spread leg with a mid is available, and CLA-138's tail-leg extract is gone.
2. Player conversion relative to position has no game-total aggregate: every rebound taken by one player is a chance not converted by the other nine, so the sum across both teams is about zero by construction. Only a team-level offensive-rebound version has a mechanism (second chances), and CLA-138 tested that: z 0.19 and 0.62 on totals, one spread family at z 2.17 of eight with no mechanism [R].

Verdict unchanged: reject for boosters. Independent extreme tail-total boosters stay with the goalie / xG / referee filters and the tail-total briefs; nothing from this stat feeds them.

---

## 9. Power and futility [M]

| Quantity | YES 90%+ | NO 90%+ |
|---|---:|---:|
| Out-of-fold slope, points per SD | −0.65 | +0.24 |
| Standard error (slope / z) | 1.12 | 0.89 |
| 95% interval | −2.8 to +1.5 | −1.5 to +2.0 |
| Total slate dates needed for t ≥ 3.0 if the true slope were +1.0 | about 136 | about 86 |
| Total slate dates needed if the true slope sat at the top of the YES interval (+1.5) | about 60 | — |
| Per-date gain needed for t ≥ 3.0 at 12 dates (1e-4 units) | 27.5 (observed −4.25) | 151 (observed +10.6) |

The arithmetic: the standard error shrinks with the square root of the number of slate dates, so dates needed = 12 × (SE / (true slope / 3))². A true effect of one point per SD would be worth about 1e-4 of Brier per leg. That is too small to change which legs make a ticket (section 8.1) even if it were real.

Across the family, the on-floor twin has now been scored against a box ladder, the ask, the mid, placed protected legs, a forward day, three other sports and live states. Every 90%+ result sits inside ±1 standard error of zero. More dates will tighten the interval around zero; they will not produce a leg rule.

---

## 10. Implementable output

### 10.1 Shadow row (log-only)

One row per candidate rebounds leg per slate, schema `cla904.nba01.wf_shadow.v1`. Purpose: keep the as-of value on file so a future tracking-data test has a matched baseline. It never changes a price, a gate or a pick.

```json
{
  "schema": "cla904.nba01.wf_shadow.v1",
  "asof_utc": "2026-12-30T12:00:00Z",
  "slate_date": "2026-12-30",
  "ticker": "KXNBAREBPROT-26DEC30AAABBB-AAAJDOE12-6",
  "side": "yes",
  "protected": true,
  "rung": 6,
  "player_id": "0000000",
  "player_name": "J. Doe",
  "pos": "F",
  "mid": 0.965,
  "ask": 0.97,
  "width": 0.01,
  "proj_min": 31.5,
  "c20s": 0.118,
  "pos_conv": 0.112,
  "x1_conv_vs_pos": 0.052,
  "x1_tercile": "2mid",
  "coef_frozen": {"yes": [-0.2165, 1.1323, -0.1269], "no": [-0.2915, 0.8758, 0.1988], "fit_through": "2026-12-25"},
  "p_mid": 0.965,
  "p_shadow": 0.9661,
  "delta_pp": 0.11,
  "action": "none",
  "status": "LOG_ONLY_REJECTED_TWIN",
  "outcome": null
}
```

Field rules: `x1_tercile` uses the frozen cuts in section 5.4. `p_shadow` is in leg space. `action` is always `"none"`. `outcome` is filled by grading only for slates Blaine has opened; Dec 27 onward stays sealed until then.

### 10.2 Prototype (Python, unexecuted)

```python
import math

YES_W = (-0.2165, 1.1323, -0.1269)   # a, b, c  fitted through 2026-12-25
NO_W  = (-0.2915, 0.8758,  0.1988)
CUTS  = {"yes": (-0.0819, 0.1008), "no": (-0.1222, 0.0709)}

def _clip(v, lo, hi):
    return max(lo, min(hi, v))

def _logit(p):
    return math.log(p / (1.0 - p))

def _sig(z):
    return 1.0 / (1.0 + math.exp(-z))

def conv_vs_pos(c20s, pos_conv):
    """x1: as-of shrunk conversion relative to position mean (log ratio)."""
    return _clip(math.log(c20s / pos_conv), -1.5, 1.5)

def shadow_leg_prob(side, mid, c20s, pos_conv):
    """Leg-space probability from the rejected model. Logging only."""
    e = _clip(mid if side == "yes" else 1.0 - mid, 0.005, 0.995)   # event space
    a, b, c = YES_W if side == "yes" else NO_W
    x1 = conv_vs_pos(c20s, pos_conv)
    p_event = _sig(a + b * _logit(e) + c * x1)
    return p_event if side == "yes" else 1.0 - p_event

def tercile(side, x1):
    lo, hi = CUTS[side]
    return "1lo" if x1 < lo else ("2mid" if x1 < hi else "3hi")

def shadow_row(leg, feats):
    """leg: ticker, side, rung, mid, ask, width, protected. feats: c20s, pos_conv (as-of)."""
    x1 = conv_vs_pos(feats["c20s"], feats["pos_conv"])
    p = shadow_leg_prob(leg["side"], leg["mid"], feats["c20s"], feats["pos_conv"])
    return {
        "schema": "cla904.nba01.wf_shadow.v1",
        "ticker": leg["ticker"], "side": leg["side"], "rung": leg["rung"],
        "mid": leg["mid"], "ask": leg["ask"], "width": leg["width"],
        "x1_conv_vs_pos": round(x1, 4), "x1_tercile": tercile(leg["side"], x1),
        "p_mid": leg["mid"], "p_shadow": round(p, 4),
        "delta_pp": round(100.0 * (p - leg["mid"]), 2),
        "action": "none", "status": "LOG_ONLY_REJECTED_TWIN", "outcome": None,
    }
```

Walk-forward pseudocode (what `wf904.jsonl` was built with):

```
rows = tight legs (width < 0.05), each with date, side, e, y, x1, x2
dates = sorted unique slate dates
for i in 5 .. len(dates) - 1:
    D = dates[i]
    for side in (yes, no):
        train = rows with side and date < D
        w1 = newton_logit(train, [1, logit(e)],          ridge on none)
        w2 = newton_logit(train, [1, logit(e), x1],      ridge 1.0 on x1)
        w3 = newton_logit(train, [1, logit(e), x1, x2],  ridge 1.0 on x1, x2)
        score rows with side and date == D  ->  p1, p2, p3
gain(class) = mean((p1 - y)^2 - (p2 - y)^2); t over per-date sums
```

### 10.3 What stays in force (unchanged by this pass)

- Leg probability for rebounds legs = tight pre-tip mid. Do not shift it for conversion.
- Protected rebounds floors: prefer ask 96c+ (42 of 42 here). Treat 90–96c as short of its ask by about five points [M, R].
- No player NO ceilings on live tickets. If a safer rung is at its exposure cap, switch players.
- Post-mortem: keep CLA-138's minutes / chances / conversion split as a label on every rebounds miss [R].

---

## 11. Promotion criteria, stop rule and reopen conditions

**Promotion criteria (not met).** A conversion feature would need all of:

1. Forward date-clustered t ≥ 3.0 for Brier(mid) − Brier(model) on an untouched block of at least 30 slate dates and 400 legs at mid 90%+.
2. Gain of at least 2e-4 Brier per leg in the class it is promoted for, with the same sign in both halves of the block.
3. A slate-selection lift: at least two fewer misses per 100 legs than mid ranking on 16-leg picks.
4. Maya's six gates passed (real fees, no leakage, sample size, no proxy price, multiple-testing count, holdout), the look count entered in the ledger, paper test on single contracts first, and Blaine's sign-off.

**Stop rule (triggered).** Stop a feature family when its out-of-fold |t| is under 1.0 after 12 or more test dates in every target class and the top of its 95% interval needs more than 40 further dates to reach t 3.0. Both hold here.

**Reopen conditions.** Queue a new pass only if true tracking data lands on disk:

- daily as-of snapshots of `boxscoreplayertrackv3` (`reboundChancesOffensive`, `reboundChancesDefensive`, `reboundChancesTotal`) or `leaguedashptstats` with `DateTo` before the slate, for at least 40 slate dates [U: endpoint names from the catalog, never pulled successfully];
- then run exactly the M2 specification in section 4 with tracking conversion in place of `c20s`, on dates after the snapshot start, with this report's coefficients as the baseline arm.

The tracking stat differs from the twin precisely where the twin is blind (a player who is rarely near the ball), so it is the only version that could carry information the rebound rate does not.

---

## 12. Multiple-testing ledger

Entry file: `CLA-904_scripts/multiple_testing_ledger.jsonl`.

| Family | Cells | Best cell | Promoted |
|---|---:|---|---|
| F1 walk-forward arms × classes | 27 | none above t 0.5 for conversion at 90%+ | no |
| F2 out-of-fold slopes | 24 | YES 80–90% +2.31 (z 1.42) | no |
| F3 frozen-cut terciles | 6 | none at |z| 1 | no |
| F4 slate selection | 8 | one-leg differences | no |
| F5 Dec 26 block | 13 | game t 0.79 | no |
| F6 placed protected floors | 14 | game t 0.55 | no |
| **Total** | **92** | | **0** |

With 92 cells, about five would cross |t| 2 by chance. Five did: the cushion arm losing on YES 90%+ (t −2.46) and on its 90–96% subset (t −2.37), two cells inside the 10-leg YES 96%+ group, and the conversion model losing to the raw mid on YES 80–90% (t −2.05). None of them favours promoting anything.

---

## 13. Limits

- One partial season; 12 test dates. Date clustering is the honest unit and gives 11 degrees of freedom.
- Features come from the CLA-138 extract carried inside `j1.jsonl`; the source files are gone, so I could not re-derive them.
- The last-five "hot" field and the tail-leg extract could not be rebuilt, so those two earlier checks were not repeated.
- Placed protected legs: 27 of 247 unmatched; the `est` anchor is CLA-794's mid estimate, not a logged two-sided quote.
- Dec 26 is seven games and has been looked at before.
- The Python in section 10.2 was not executed.

---

## 14. Reproduction

All programs are inline single-line `jq`, listed in `CLA-904_scripts/README.md`.

| Output | Built from |
|---|---|
| `wf904.jsonl` | `CLA-602_scripts/j1.jsonl` — 24 weight rows (`wrow`) and 2,840 out-of-fold rows with `e, y, x1, x2, p1, p2, p3` |
| `fwd26_904.json` | `j1.jsonl` + `CLA-228_scripts/fwd_dec26.jsonl` + `CLA-794_scripts/d26_classified.jsonl` |
| `prot904.json` | `j1.jsonl` + `fwd_dec26.jsonl` + `wf904.jsonl` weight rows + `CLA-794_scripts/u794.jsonl` (`KXNBAREBPROT` rows) |
| `multiple_testing_ledger.jsonl` | this report |

No SQLite database, `-wal` / `-shm` file, parquet file or network source was opened. No production code was edited, no daemon touched, no bet or RFQ created, no git command that writes was run.
