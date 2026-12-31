# CLA-932 — Walk-forward validation, pass 4: pitch-type chase vs opponent O-swing % (MLB-02)

**Worker:** Claude Architect, worker 7 · **Date:** 2026-12-30, 05:39–06:00 PT · **Catalog row:** MLB-02 (`research/discovery/niche_micro_stats_catalog.md:98`)
**Status:** research / spec / shadow prototype only. No bets, no RFQs, no production edits, no SQLite opened, no daemons touched, no commits, no paid compute (every pass is a single inline `jq` call that finishes in seconds to minutes).
**Roles:** Devon built the passes, Maya's red-team is section 10, Sora's follow-ups are section 12.3.

Labels: **[V]** computed in this session, **[D]** arithmetic on [V] numbers, **[C]** cited from an earlier report, **[H]** proposal or reading, **[U]** not testable on disk.

---

## 1. Verdict

**REJECT for promotion, and retire the family.** This is the seventh brief on MLB-02 and the seventh null (after CLA-166, 256, 351, 445, 537, 630). Chase match does not improve realized hit rate or calibration of 90%+ legs, Protected floors, NO ceilings or right-tail legs in a chronological walk-forward. This pass adds a higher-power test and turns "no effect found" into "effect bounded below anything worth trading".

| Question | Result [V] | Status |
|---|---|---|
| Does chase move strikeouts beyond the Kalshi ladder? (ladder-sum residual, 4,423 starts) | −0.030 rungs per 1 SD of chase match (SE 0.029, t −1.02). 95% interval −0.086 to +0.027 | Null, and bounded |
| Same test, walk-forward (3,556 test starts, May–Sep) | Squared error **worse** with the chase tilt for all four features | Reject |
| YES floors at 90c+ ask, monthly expanding walk-forward (1,874 test legs) | Brier 0.07393 for the mid, 0.07417 with the chase tilt (+2.4e-4, SE 2.1e-4, worse) | Reject |
| Protected-eligible floors at 96c+ ask (166 test legs) | Brier 0.05109 for the mid, 0.05165 with the tilt (+5.6e-4, SE 9.1e-4) | Reject, low power |
| NO ceilings at 90c+ (4,620 test legs) | Tilt vs recalibrated mid +0.04e-4 (SE 0.19e-4) | Reject |
| Right-tail YES rungs at mid ≤ 25c (8,941 test legs) | Tilt vs mid +0.5e-4 (SE 1.0e-4), worse | Reject |
| The catalog's "match" cell (high pitcher chase × high opponent chase), as-of cuts | Floors 92.0% vs 91.6c mid (349 legs, +0.3 ± 1.5). Ceilings 91.7% vs 93.0c (881 legs, −1.3 ± 1.1) | No selector |
| Slate replay, 2 floors per slate (144 slates) | Mid/ask ranking 129 all-hit slates; chase-tilted ranking 126 | Tilt costs 3 |
| Slate replay, 16 legs per slate, Dabble style (131 slates) | 31 all-hit without the tilt, 28 with it | Tilt costs 3 |
| Leg-level slope, floors 90c+ | −0.80 pp per SD (SE 0.57). A benefit of +1 pp per SD is excluded at t −3.2 | Equivalence: no useful benefit |
| Leg-level slope, NO ceilings 90c+ | +0.08 pp per SD (SE 0.44). Both ±1 pp per SD excluded | Equivalent to zero |
| Tail-total boosters | No new game-level chase data on disk beyond CLA-166's null. Strikeout channel bounds the effect at about 0.1–0.2 pp [H] | No change |

Best walk-forward t-statistic in favour of any chase arm: 0.49 (opponent term on floors, against the recalibrated mid). The promotion bar is forward t ≥ 3.0.

About 274 cells were examined in this pass (ledger in section 11). A Bonferroni bar for that many looks is about z 3.7. One 12-leg cell exceeds it on a normal approximation and fails on the exact test (section 8.1).

**What to do now:** keep using the pre-game mid as the leg probability for MLB strikeout legs. Add no chase offset, veto, boost or tie-break to Kalshi tickets, Dabble slips or boosters. Mark MLB-02 as a dead family in `research/dreamer/hypothesis_families.jsonl` (recommendation only; this worker did not edit it). Stop spending brief slots on it until multi-season pitch-level Statcast is on disk (section 12.3).

**Dollar impact:** none. A $5 or $10 ticket is built the same way with or without this feature. Applying the tilt would have lowered two-floor all-hit slates from 129 to 126 of 144.

---

## 2. What this pass adds

Earlier briefs [C]: CLA-166 (season-fold walk-forward on outcome ladders, tercile table on Kalshi legs), CLA-256 (monthly tilt on `ch_sum`, prototype), CLA-351 (leg rules, static thirds), CLA-445 (post-mortem, BB cell), CLA-537 (cross-sport), CLA-630 (steam). This pass does not repeat them. New here:

1. **Ladder-sum residual test.** Every earlier Kalshi test scored one rung per start. Here each start contributes the sum of `(result − mid)` over its whole ladder (6.3 rungs on average). That is the realized strikeout count minus the market-implied count, truncated to the listed rungs. It uses all 28,034 quotes. Its bound on a 90c floor is two to four times tighter than the single-rung test (section 5.3 against section 9).
2. **Component and interaction terms tested separately on real legs.** CLA-256 and CLA-630 tested the sum `ch`. The catalog hypothesis is the *product* (a chase pitcher against a chasing lineup). Pitcher term `fp`, opponent term `fo`, sum `ch` and product `fx = fp × fo` each get their own walk-forward.
3. **Mid-offset walk-forward by leg class.** Monthly expanding logistic fit with the mid as offset, run separately for floors 90c+, floors 96c+ (Protected-eligible), NO ceilings 90c+, right-tail YES rungs and all rungs.
4. **As-of bucket tables.** Tercile cuts come only from earlier months, so the tables are what a live tag would have produced (CLA-351 used fixed cuts).
5. **Walk-forward selection replay.** Per slate, pick 2, 4, 8 or 16 legs by price, then by the walk-forward tilted probability, and count all-hit slates.
6. **Equivalence bounds and a futility estimate.** How large an effect the data still allow, and how many seasons a forward test would need.
7. **Two post-hoc cells followed across price bands and months** (section 8).

---

## 3. Data, scope and rules

### 3.1 Rules applied

- Core 6 sports only; this brief is MLB. No soccer, tennis or UFC.
- Kalshi parlays keep Protected Picks. Every YES player prop must be `*PROT`; a YES strikeout floor qualifies only at a 96c+ ask (CLA-276/296 [C]). No player NO ceilings on live Kalshi tickets. Every NO-ceiling number here is for research, Dabble and audit only.
- Dabble slips are exactly 16 legs. If a safer rung is at its exposure cap, switch players; never tighten the rung.
- Objective: true hit probability and calibration, not quote EV.
- Holdout: nothing from games on or after 2026-12-27 is used. Every row is from 2026-03-25 to 2026-09-27. MLB 2027 is the untouched forward holdout.
- Predictors are pre-game only. Folds are chronological by month.

### 3.2 Files (all jq-readable; no SQLite, no parquet read in this session)

| File | Rows | Content |
|---|---|---|
| `CLA-630_scripts/kp2.jsonl` [C, re-audited V] | 28,034 rung quotes, 4,423 starter-starts, 184 slates | 2026 Kalshi strikeout ladders: final pre-game bid `b`, ask `a`, mid `m`, result `y`, rung `r`, as-of chase twin `ch`, `fp`, `fo` |
| `CLA-932_scripts/s932.jsonl` [V] | 4,423 | One row per start: ladder-sum residual `R`, tail sums `Rhi`/`Rlo`/`Rmid`, implied and realized rung counts, chase terms |
| `CLA-932_scripts/res_p*.json` [V] | 8 files | Outputs of passes P1–P7 |

Panel audit [V]: no null chase values. Largest bid-ask spread 5c; 90th percentile 3c. Every quote is a tight quote, so the mid is a fair probability anchor.

| Month | Rungs | Starts | Slates | Floors ask ≥ 90c | Floors ask ≥ 96c | NO ceilings ≥ 90c | Mean `fp` | Mean `fo` |
|---|---|---|---|---|---|---|---|---|
| Mar | 427 | 144 | 7 | 11 | 0 | 76 | 0.006 | 0.004 |
| Apr | 3,709 | 723 | 30 | 187 | 18 | 856 | 0.016 | 0.013 |
| May | 4,678 | 762 | 31 | 311 | 32 | 1,033 | 0.033 | 0.033 |
| Jun | 4,921 | 712 | 30 | 437 | 64 | 997 | 0.045 | 0.038 |
| Jul | 4,654 | 665 | 28 | 407 | 46 | 927 | 0.045 | 0.046 |
| Aug | 5,471 | 771 | 31 | 431 | 14 | 986 | 0.047 | 0.049 |
| Sep | 4,174 | 646 | 27 | 288 | 10 | 677 | 0.053 | 0.050 |
| Total | 28,034 | 4,423 | 184 | 2,072 | 184 | 5,552 | | |

The feature means drift upward through the season even after CLA-166's as-of centring (the 2026 level shift, CLA-166 §2.4 [C]). Section 9 repeats the main slopes with month-centred features; nothing changes.

### 3.3 Tooling

`python3 script.py`, DuckDB and `jq -f` are refused in this runner. Every number is from inline `jq` (programs in `CLA-932_scripts/README.md`). The Python file `cla932_mlb02_wf.py` is a reference implementation and was **not executed**. The chase features themselves were built by CLA-166 in Python from the Statcast aggregates and are reused unchanged; they could not be rebuilt here.

---

## 4. Feature definitions (exact)

From CLA-166 §2–3 [C], all sums over games on earlier dates only:

```
osw_hat  = swing − (iz_pitch − iz_called / 0.8670)        # out-of-zone swings, identity twin
shr(x, n; q, m) = (x + m·q) / (n + m)
fp = logit(shr(osw_hat_p, oz_pitch_p; q, 400))  − logit(q)   # chase the starter induces
fo = logit(shr(osw_hat_o, oz_pitch_o; q, 1500)) − logit(q)   # chase the opposing team gives
fp, fo −= as-of season mean over earlier starts              # centring for the 2026 level shift
ch = fp + fo          # "chase match" sum
fx = fp × fo          # interaction, the catalog hypothesis
```

`q` is the previous season's league chase rate. Prior seasons carry weights 0.5 and 0.25 for pitchers and 0.35 for teams.

Standardising constants used in every pass (start-level SDs over the 2026 panel [V]): `fp` 0.090, `fo` 0.069, `ch` 0.115, `fx` 0.0075. They only set the unit; slopes are reported per 1 SD. Correlation of `fp` with `fo` is 0.03, so the pitcher and lineup terms are close to independent.

Leg classes on the Kalshi panel:

| Class | Definition | Our-side probability `p` | Hit `h` |
|---|---|---|---|
| F90 | YES rung, ask ≥ 0.90 | mid | `y` |
| F96 | YES rung, ask ≥ 0.96 (Protected-eligible) | mid | `y` |
| F9096 | YES rung, 0.90 ≤ ask < 0.96 | mid | `y` |
| N90 / N95 | NO on a rung with `1 − bid` ≥ 0.90 / 0.95 | `1 − mid` | `1 − y` |
| RT | YES rung with mid ≤ 0.25 (right-tail breakout) | mid | `y` |
| ALL | every rung, YES side | mid | `y` |

Standard errors are clustered by slate date throughout. Rungs of one start move together, so date clustering is required; "nz" is the null-variance z, `sum(h − p) / sqrt(sum(p(1 − p)))`.

---

## 5. Ladder-sum residual test [V]

For each start, `R = Σ_rungs (y − mid)`. Mean ladder length 6.34 rungs. The market implies 2.688 rungs hit per start; 2.704 were hit. Mean `R` is +0.017 (SE 0.027), so the ladder as a whole is calibrated. SD of `R` is 1.86 rungs.

### 5.1 Slopes, full season (rungs per 1 SD of the feature)

| Outcome | `ch` (sum) | `fp` (pitcher) | `fo` (opponent) | `fx` (product) |
|---|---|---|---|---|
| Whole ladder `R` | −0.030 (0.029), t −1.02 | −0.015 (0.030), t −0.50 | −0.029 (0.028), t −1.05 | +0.011 (0.035), t 0.32 |
| Floor side, rungs with mid ≥ 0.75 | −0.006 (0.008), t −0.81 | +0.002 (0.007) | −0.012 (0.007), t −1.85 | +0.001 (0.009) |
| Middle, 0.25 < mid < 0.75 | −0.021 (0.017) | −0.015 (0.018) | −0.015 (0.018) | +0.007 (0.020) |
| Right tail, mid ≤ 0.25 | −0.003 (0.011) | −0.002 (0.012) | −0.002 (0.010) | +0.004 (0.013) |
| Whole ladder, Mar–Jun (2,341 starts) | −0.011 (0.036) | +0.005 (0.037) | −0.023 (0.035) | **+0.106 (0.045), t 2.34** |
| Whole ladder, Jul–Sep (2,082 starts) | −0.043 (0.045) | −0.029 (0.046) | −0.031 (0.044) | **−0.053 (0.049), t −1.08** |

Readings:

- Every sum and component slope is negative or zero. The hypothesis needs them positive.
- The product term, which is the catalog's actual claim, is +0.106 in the first half and −0.053 in the second. A sign flip between halves is noise.
- The opponent term on the floor side (t −1.85) points the wrong way: floors did slightly *worse* against lineups that chase. This matches CLA-166's finding that team chase tracks swing rate and low walks, not strikeouts [C].

### 5.2 Walk-forward version

Test months May to September, 3,556 starts. For each month the slope is fitted on all earlier months.

| Prediction of `R` | Test mean squared error | Difference vs zero prediction (SE) |
|---|---|---|
| Zero (trust the ladder) | 3.7428 | n/a |
| Intercept only | 3.7438 | +0.0010 |
| Intercept + `ch` | 3.7446 | +0.0018 (0.0023) |
| Intercept + `fp` | 3.7463 | +0.0035 (0.0024) |
| Intercept + `fo` | 3.7434 | +0.0006 (0.0022) |
| Intercept + `fx` | 3.7525 | +0.0097 (0.0064) |

Nothing beats "trust the ladder". Fold slopes for `ch`: −0.056, −0.022, −0.011, −0.005, −0.019 (all negative, shrinking toward zero as data accumulate).

### 5.3 What the bound means for a leg [D]

The 95% interval for the `ch` slope is −0.086 to +0.027 rungs per SD. A shift in strikeout count moves a rung's hit probability by at most the probability mass just below the rung.

| Leg | Mass just below the rung | Largest plausible gain per 1 SD of chase match | Top-third vs bottom-third (about 2.2 SD) |
|---|---|---|---|
| Floor at 90–96c (mid about 91c) | 0.051 measured on 35 ladders; cannot exceed 0.088 | +0.14 to +0.24 pp | at most +0.5 pp |
| Floor at 96c+ ask (mid about 94.5c) | cannot exceed 0.055 | +0.15 pp | at most +0.3 pp |
| NO ceiling at 90c+ | 0.045 measured on 1,608 ladders | +0.39 pp (from the wrong-sign end of the interval) | at most +0.9 pp |

A direct version that needs no shape assumption: summed over all floor-side rungs of a start, the hit-probability shift per SD is −0.6 pp with a 95% upper bound of +0.9 pp, spread over those rungs.

---

## 6. Mid-offset walk-forward by leg class [V]

Model per class and feature: `logit P(hit) = logit(p) + a + b·z`, fitted by Newton steps on all earlier months (ridge penalty 1 on `a` and `b`, which matters only for the 18-leg first fold of F96). "Recal" is the same model with `b = 0`. Test months May–Sep. Brier differences are in units of 1e-4; positive means **worse** than the comparator.

### 6.1 Floors at 90c+ ask (F90): 1,874 test legs, hit 91.94%, mean mid 91.47c

| Arm | Brier | vs mid (SE) | vs recal (SE) | Fold slopes `b` (May → Sep) |
|---|---|---|---|---|
| Mid | 0.07393 | n/a | n/a | n/a |
| Recal | 0.07415 | +2.11 (2.30) | n/a | n/a |
| + `ch` | 0.07417 | +2.37 (2.07) | +0.25 (0.83) | −0.17, −0.10, +0.04, −0.04, −0.07 |
| + `fp` | 0.07425 | +3.12 (2.23) | +1.01 (0.76) | −0.13, −0.10, +0.09, +0.02, −0.04 |
| + `fo` | 0.07411 | +1.80 (2.17) | −0.31 (0.63) | −0.13, −0.06, −0.04, −0.08, −0.07 |
| + `fx` | 0.07435 | +4.16 (2.64) | +2.05 (1.34) | −0.12, +0.11, +0.27, +0.12, +0.07 |

### 6.2 Protected-eligible floors at 96c+ ask (F96): 166 test legs, hit 94.58%, mean mid 94.51c

| Arm | Brier | vs mid (SE) | vs recal (SE) | Fold slopes `b` |
|---|---|---|---|---|
| Mid | 0.05109 | n/a | n/a | n/a |
| Recal | 0.05152 | +4.40 (7.43) | n/a | n/a |
| + `ch` | 0.05165 | +5.62 (9.08) | +1.23 (5.06) | +0.17, +0.45, +0.80, +0.36, +0.25 |
| + `fp` | 0.05116 | +0.71 (9.52) | −3.68 (8.00) | +0.20, +0.85, +1.29, +0.55, +0.64 |
| + `fo` | 0.05152 | +4.36 (7.51) | −0.03 (0.78) | +0.03, −0.12, −0.03, −0.02, −0.29 |
| + `fx` | 0.05155 | +4.68 (7.96) | +0.28 (3.39) | +0.03, +0.63, +0.48, +0.32, +0.45 |

The pitcher-term slope is positive in all five folds, yet the tilt does not beat the mid out of sample (+0.71, SE 9.52). The folds share training data, so five same-sign slopes are one observation, not five. Section 8.1 follows this cell.

Full-season fact worth keeping [V]: the 184 floors at 96c+ ask (one per start, 113 pitchers, 94 slates) went **175 of 184 = 95.1%**, against a mean ask of 96.3c and a mean mid of 94.5c. The mid is the right probability; the ask overstates it by about 1.2 points. By rung: 2+ strikeouts 104 of 109, 3+ 53 of 56, 4+ 16 of 17.

### 6.3 NO ceilings at 90c+ (N90): 4,620 test legs, hit 92.10%, mean mid 93.08c

| Arm | Brier | vs mid (SE) | vs recal (SE) |
|---|---|---|---|
| Mid | 0.07232 | n/a | n/a |
| Recal | 0.07228 | −0.43 (1.23) | n/a |
| + `ch` | 0.07228 | −0.40 (1.23) | +0.04 (0.19) |
| + `fp` | 0.07230 | −0.17 (1.19) | +0.27 (0.38) |
| + `fo` | 0.07232 | +0.03 (1.49) | +0.46 (0.65) |
| + `fx` | 0.07241 | +0.93 (1.47) | +1.36 (0.71) |

The class as a whole under-hit the mid by 1.0 point (date-clustered SE 0.5). That is a class-level calibration fact, not a chase effect: the chase arms add nothing to the recalibrated mid. It agrees with CLA-630's NO-ceiling numbers [C] and with the standing order that keeps player NO ceilings off Kalshi tickets.

### 6.4 Right-tail YES rungs and all rungs

| Class | Test legs | Hit / mid | Mid Brier | + `ch` vs mid | + `fp` vs mid | + `fo` vs mid | + `fx` vs mid |
|---|---|---|---|---|---|---|---|
| RT (mid ≤ 25c) | 8,941 | 12.63% / 12.03c | 0.10713 | +0.51 (1.01) | +0.90 (1.23) | +1.00 (1.06) | +2.52 (1.34) |
| ALL rungs | 23,898 | 43.42% / 43.06c | 0.16048 | +0.91 (0.75) | +1.55 (0.76) | +0.45 (0.67) | +2.80 (1.68) |

Every chase arm is worse than the mid in both classes. Right-tail breakouts hit 0.6 points more often than the mid says (the mirror of the NO-ceiling deficit), and chase does not identify which ones.

---

## 7. Bucket tables with as-of cut points [V]

Tercile cuts for each test month come from all earlier months. Because the features drift up, the top bucket is the largest. Cells show hit rate vs mean mid, residual in points, date-clustered SE.

### 7.1 Floors at 90c+ ask (1,874 test legs)

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `ch` | 456: 92.8% vs 91.3c, +1.4 (1.2) | 591: 90.9% vs 91.4c, −0.5 (1.2) | 827: 92.3% vs 91.6c, +0.7 (1.0) |
| `fp` | 515: 91.7% vs 91.2c, +0.4 (1.1) | 576: 92.0% vs 91.5c, +0.5 (1.2) | 783: 92.1% vs 91.6c, +0.5 (1.0) |
| `fo` | 487: 92.8% vs 91.5c, +1.3 (1.2) | 561: 91.6% vs 91.5c, +0.1 (1.2) | 826: 91.6% vs 91.4c, +0.2 (1.0) |

3 × 3 cells (rows pitcher term, columns opponent term), residual vs mid in points (SE), legs:

| | Opp low | Opp mid | Opp high |
|---|---|---|---|
| Pitcher low | +1.9 (2.1), 133 | −0.4 (2.3), 163 | +0.2 (1.8), 219 |
| Pitcher mid | +2.6 (1.9), 154 | −0.7 (2.3), 164 | +0.1 (1.8), 258 |
| Pitcher high | −0.1 (1.8), 200 | +1.1 (1.7), 234 | **+0.3 (1.5), 349** |

The match cell (bottom right) is 92.0% against 91.6c. The opposite corner is 93.2% against 91.4c. There is no gradient.

### 7.2 Protected-eligible floors at 96c+ ask (166 test legs)

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `ch` | 51: 94.1% vs 94.5c, −0.3 (3.0) | 53: 90.6% vs 94.5c, −4.0 (4.0) | 62: 98.4% vs 94.5c, +3.9 (1.4) |
| `fp` | 46: 87.0% vs 94.5c, −7.5 (4.9) | 73: 97.3% vs 94.5c, +2.8 (2.0) | 47: 97.9% vs 94.6c, +3.3 (2.0) |
| `fo` | 39: 94.9% vs 94.5c, +0.4 (3.5) | 67: 95.5% vs 94.5c, +1.1 (2.5) | 60: 93.3% vs 94.6c, −1.2 (3.2) |

The match cell is 20 of 20. The low-pitcher × high-opponent cell is 8 of 12. Both are small; see section 8.1.

### 7.3 NO ceilings at 90c+ (4,620 test legs; class residual −1.0)

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `ch` | 1,147: 92.0% vs 93.1c, −1.1 (0.9) | 1,365: 91.1% vs 93.1c, −2.0 (0.9) | 2,108: 92.8% vs 93.1c, −0.3 (0.7) |
| `fp` | 1,358: 91.8% vs 93.0c, −1.2 (0.8) | 1,373: 92.4% vs 93.2c, −0.7 (0.8) | 1,889: 92.1% vs 93.1c, −1.0 (0.8) |
| `fo` | 1,132: 90.8% vs 93.1c, −2.2 (1.0) | 1,308: 92.6% vs 93.1c, −0.5 (0.9) | 2,180: 92.5% vs 93.1c, −0.6 (0.6) |

Match cell (high × high): 881 legs, 91.7% vs 93.0c, −1.3 (1.1). At 95c+ (2,092 test legs, 94.0% vs 95.1c) the thirds by `ch` are −1.1, −1.6, −1.0. No bucket separates from the class deficit.

---

## 8. Two post-hoc cells, followed up [V]

### 8.1 "Low pitcher chase hurts 96c+ floors"

Six of the nine misses among 96c+ floors came from starters in the low pitcher-chase group.

| Check | Result |
|---|---|
| Full season, `fp` < 0.022 (the full-sample lower-third cut) | 54 of 60 (90.0% vs 94.4c) against 121 of 124 (97.6% vs 94.5c) for the rest |
| Exact hypergeometric p for 6+ of 9 misses in that group | 0.034 full season; 0.014 with the walk-forward cut (46 of 166 legs) |
| The 12-leg sub-cell (low pitcher × high opponent), 4 misses | exact p 0.0017; times 274 looks = 0.46 |
| Same flag at 94–96c ask | low 93.9% vs 92.9c (+1.0) against 92.1% vs 93.1c (−0.9) for the rest: **opposite sign** |
| Same flag at 92–94c ask | low +0.7, rest +1.7 |
| Same flag at 90–92c ask | low 92.5% vs 89.5c (+3.0, SE 1.5), rest −0.8: **opposite sign** |
| By half, 96c+ low group | Mar–Jun 36 of 39; Jul–Sep 18 of 21 |
| Walk-forward Brier, `fp` tilt on F96 | +0.71e-4 vs the mid (SE 9.5e-4) |

A real pitcher effect would not reverse one price band lower. It reverses in all three adjacent bands. Verdict: noise. It is logged as tag `F932-1` for the 2027 forward file and gets no rule. The 96c+ Protected floor rule stays as it is.

### 8.2 "NO ceilings under-hit against low-chase lineups" (the mirror test)

The mirror of the catalog hypothesis is that patient lineups see more pitches and so strike out more in the tail. In the as-of table the low-`fo` third is −2.2 (nz −2.97).

| Test month | Low `fo` third: legs, hit vs mid, residual | Rest: legs, residual |
|---|---|---|
| May | 238, 90.8% vs 93.4c, −2.7 | 795, −1.6 |
| Jun | 236, 91.5% vs 92.9c, −1.4 | 761, +0.6 |
| Jul | 213, 91.1% vs 92.8c, −1.7 | 714, −0.9 |
| Aug | 275, 90.5% vs 93.1c, −2.6 | 711, +0.1 |
| Sep | 170, 90.0% vs 92.9c, −2.9 | 507, −1.1 |
| Pooled | 1,132: 1,028 hits, 90.8% | 3,488: 3,227 hits, 92.5% |

The low third is below the rest in all five months, but most of its deficit is the class deficit. The contrast is about −1.7 points with an SE near 1.1 (z about −1.5) [D]. The linear slope of `fo` on NO ceilings is +0.14 pp per SD (SE 0.43), and the walk-forward tilt is no better than the mid (+0.03e-4). At 95c+ the same contrast is −1.8 against −0.6 and −1.2. Verdict: not a rule. Logged as tag `F932-2`.

---

## 9. Equivalence, centring check and futility [V, D]

Leg-level linear slopes of `(h − p)` on each feature, in points per 1 SD, date-clustered, full season:

| Class | Legs | `ch` | `fp` | `fo` | `fx` | `ch` by half (Mar–Jun / Jul–Sep) |
|---|---|---|---|---|---|---|
| F90 | 2,072 | −0.80 (0.57) | −0.63 (0.58) | −0.50 (0.53) | −0.21 (0.61) | +0.28 / −1.55 |
| F9096 | 1,888 | −0.98 (0.60) | −0.91 (0.60) | −0.40 (0.58) | −0.40 (0.65) | −0.08 / −1.60 |
| F96 | 184 | +1.07 (1.37) | +2.69 (1.84) | −1.60 (1.76) | +1.72 (1.05) | +2.52 / −0.76 |
| N90 | 5,552 | +0.08 (0.44) | −0.02 (0.45) | +0.14 (0.43) | −0.14 (0.46) | +0.23 / −0.08 |
| N95 | 2,636 | −0.08 (0.48) | −0.01 (0.49) | −0.13 (0.45) | −0.47 (0.47) | +0.11 / −0.28 |
| RT, mid ≤ 15c | 7,164 | −0.24 (0.45) | −0.11 (0.46) | −0.25 (0.42) | +0.03 (0.48) | −0.74 / +0.32 |
| Middle, 35–65c | 7,025 | −0.72 (0.73) | −0.51 (0.73) | −0.54 (0.78) | +0.36 (0.80) | −0.07 / −1.20 |

Month-centred features (removes the seasonal drift in section 3.2): F90 `ch` −0.69 (0.58), `fp` −0.56 (0.58), `fo` −0.38 (0.53); N90 `ch` +0.02 (0.45), `fp` −0.06 (0.45), `fo` +0.10 (0.45). Same answer.

Equivalence against a smallest effect worth acting on of **1 point per SD** (a top-versus-bottom-third swap would then be worth about 2 points on a leg):

| Class | Test of "benefit ≥ +1 pp per SD" | Test of "harm ≤ −1 pp per SD" | Conclusion |
|---|---|---|---|
| F90 | t = (−0.80 − 1.0) / 0.57 = −3.2, excluded | t = +0.35, not excluded | No useful benefit; a wrong-sign effect is still possible |
| N90 | t = −2.1, excluded | t = +2.5, excluded | Equivalent to zero |
| F96 | interval −1.6 to +3.8 | | Inconclusive at the leg level (184 legs); bounded at +0.15 pp per SD by the ladder test (section 5.3) |

Futility [D]. Suppose the truth sits at the top of the F90 interval, +0.32 pp per SD. A forward test reaching t = 3.0 needs a slope SE of 0.107 pp. The SE was 0.57 on 2,072 legs, so it needs about 2,072 × (0.57 / 0.107)² ≈ 59,000 legs, or about 28 seasons. For 96c+ floors at the ladder bound of +0.15 pp per SD, the same arithmetic (SE 1.37 on 184 legs, target SE 0.05) gives about 138,000 legs against a supply of 184 per season. No forward test of this aggregate feature can finish.

---

## 10. Selection replay and Maya's red-team

### 10.1 Walk-forward slate replay [V]

One leg per start per side: the highest floor rung with ask ≥ 90c and the lowest NO-ceiling rung with `1 − bid` ≥ 90c (2,037 floors and 3,944 ceilings over the season; 1,839 and 3,296 in test months). The tilt for each test month is fitted on earlier months only. Ties break on rung, then pitcher id.

| Replay | Slates | Baseline ranking | Baseline hits, all-hit slates | Chase-tilted hits, all-hit slates | Legs swapped (slates changed) |
|---|---|---|---|---|---|
| 2 floors per slate | 144 | by ask | 272 of 288, **129** | 269 of 288, **126** | 81 (73) |
| 4 floors per slate | 140 | by ask | 521 of 560, **105** | 516 of 560, **101** | 121 (97) |
| 2 floors, ranked by mid instead of ask | 144 | by ask | 272, 129 | 270, 127 | 42 (41) |
| 8 legs, floors and ceilings mixed | 144 | by mid | 1,078 of 1,152, **81** | 1,064 of 1,152, **75** | 219 (121) |
| 16 legs, Dabble style | 131 | by mid | 1,943 of 2,096, **31** | 1,944 of 2,096, **28** | 159 (97) |
| 16 legs, recalibrated ranking vs recalibrated + chase | 131 | by recal | 1,943, **34** | 1,940, **30** | 100 (78) |

The tilt changes many picks and never adds an all-hit slate. It costs 3 to 6 in every replay. For combo multiplier efficiency this is a pure loss: the swapped legs sit at the same prices, so the posted multiple is unchanged while the hit rate falls.

Side note for Dabble [D]: the 16-leg baseline averaged a 93.4c mid, which implies about 44 all-hit slates if legs were independent; 31 occurred. The lower realized hit rate (92.7%, which implies about 39) explains part of the gap; the rest is within sampling noise (SD about 5 slates). The replay uses Kalshi rungs as a stand-in; Dabble's own MLB lines are not on disk [U].

### 10.2 Red-team notes (Maya)

- **M1, not a model test of pitch type.** The twin has no pitch type, count or lineup weighting. Those exist for one day only (2025-07-04). This brief rejects the aggregate version. The pitch-type version is untested [U], but CLA-256's one-day cell table gave z −1.6 on 461 pitches [C], and any pitch-type effect must pass through strikeouts, which section 5 bounds.
- **M2, twin noise attenuates slopes.** The twin correlates 0.90 with true pitcher-game chase on one day [C]. If that one-day reliability (r² about 0.8) carries over to the as-of features, attenuation shrinks a true slope by roughly a fifth; it does not flip a sign [H]. The bounds in section 5.3 would loosen by the same factor and stay far below 1 point.
- **M3, one season.** All Kalshi evidence is 2026. CLA-166's outcome ladders covered 2024–2026 with the same null [C].
- **M4, in-sample bound.** The section 5.1 interval uses the full season. That is acceptable for an upper bound on a null; the walk-forward version (5.2) agrees.
- **M5, comonotone rungs.** Rungs of one start are not independent. All SEs cluster by date; "nz" values are optimistic for multi-rung classes and are shown only for comparison.
- **M6, the ridge.** Penalty 1 pulls small-sample fits toward the mid. It affects only F96's early folds and biases toward the null by a small amount; the unpenalised linear slopes in section 9 show the same picture.
- **M7, ask vs mid selection.** Classes are selected on the ask and scored against the mid. With spreads capped at 5c this is harmless, and it matches how the placer filters.
- **M8, looks.** About 274 cells here. Only exact tests are quoted for the small cells.

---

## 11. Multiple-testing ledger

| Pass | Looks |
|---|---|
| P1 ladder-sum slopes (4 features × 6 outcome sets) | 24 |
| P7 walk-forward ladder-sum | 4 |
| P2 mid-offset walk-forward (5 classes × 4 features × 2 comparators) | 40 |
| P3 as-of buckets and cells (5 classes × 18) | 90 |
| P4 selection replays | 6 |
| P5 leg-level slopes, halves and centred | 90 |
| P6 post-hoc follow-ups | 20 |
| **Total this pass** | **274** |

Zero cells pass a Bonferroni bar (z about 3.7) on a forward-valid test. Add these 274 to the MLB-02 family count in the multiple-testing ledger (CLA-630 logged 44).

---

## 12. Implementation: shadow only

### 12.1 Shadow-output schema (one row per starter per slate, written pre-game)

| Field | Type | Meaning |
|---|---|---|
| `slate_date` | string | PT date |
| `game_pk`, `pitcher_id` | int | keys |
| `asof_ts` | int | epoch seconds of the feature snapshot; must precede first pitch |
| `fp`, `fo`, `ch`, `fx` | float | section 4 definitions |
| `z_ch`, `z_fp`, `z_fo` | float | divided by 0.115, 0.090, 0.069 |
| `terc_ch`, `terc_fp`, `terc_fo` | 0/1/2 | as-of thirds, cuts from earlier slates this season |
| `tag_F932_1` | bool | `fp` in the low third and the leg is a 96c+ ask floor |
| `tag_F932_2` | bool | `fo` in the low third and the leg is a NO ceiling |
| `ladder_implied`, `ladder_n` | float, int | Σ mid over listed rungs; rung count |
| `leg_p_used` | float | the pre-game mid. **Chase never changes it.** |
| `status` | string | always `SHADOW_TAG_ONLY` |
| `ladder_resid` | float | filled after settlement: Σ (y − mid) |

Lint for the pre-bet audit: fail any ticket or slip builder whose selection, ranking or probability reads a field named `fp`, `fo`, `ch`, `fx`, `z_*`, `terc_*` or `tag_F932_*`. These fields may appear only in the post-mortem join.

### 12.2 Prototype

`CLA-932_scripts/cla932_mlb02_wf.py` (reference, not executed): ladder-sum builder, monthly expanding mid-offset fit, as-of thirds, shadow-row writer and the lint. The jq programs that produced every number are in `CLA-932_scripts/README.md`.

```
for start in slate:                       # pre-game
    row = features_asof(start)            # CLA-166 twin, earlier dates only
    row.terc_* = thirds(row, cuts_from_earlier_slates)
    for leg in start.legs:
        leg.p = leg.mid                   # unchanged
        leg.tags = {F932_1: row.terc_fp == 0 and leg.side == YES and leg.ask >= 0.96,
                    F932_2: row.terc_fo == 0 and leg.side == NO}
    write_shadow(row)
after settlement:
    row.ladder_resid = sum(y - mid over rungs)
monthly:
    refit ladder_resid ~ z_ch (date-clustered); alert only if |t| >= 3.0
```

### 12.3 Promotion criteria, and what would reopen the family (Sora)

Nothing here is a promotion candidate. For the record, a chase feature would need all of:

1. Forward t ≥ 3.0 on the ladder-sum residual slope over MLB 2027 starts, date-clustered, with the sign fixed in advance (positive for `fx`).
2. Walk-forward Brier better than the pre-game mid on floors at 96c+ ask, t ≥ 3.0, and no all-hit-slate loss in the two-floor replay.
3. Same sign in both half-seasons and in the adjacent price band.
4. Every tested version counted in the multiple-testing ledger; one untouched holdout; paper test on single contracts; Blaine's sign-off.

Section 9 shows criterion 1 cannot be met by the aggregate twin in any realistic time. What could reopen the question [H]:

- **True pitch-level Statcast for 2023–2026** (pitch type, zone, count, batter). It is a free public source but is not on disk, and web access is withheld from this runner. With it, the real MLB-02 (pitch-mix-weighted chase against the projected lineup, by count) could be built once and run through the same ladder-sum test in a few minutes on Runpod.
- **A different target.** CLA-166 found the twin helps pitcher *walks* ladders (Brier −3.4e-4, z −4.0) [C]. No Kalshi walks market is on disk. If one lists in 2027, that is the one place this feature has shown signal.
- **Cross-sport reuse of the ladder-sum method** [H]. The method (sum of rung residuals per player-game, regressed on a feature) is the most powerful price-relative test available from ladder data. It applies directly to NHL shots-on-goal and NBA threes, rebounds and assists ladders, where earlier passes scored one rung at a time.

---

## 13. Impact on the brief's priorities

| Priority | Finding |
|---|---|
| 90%+ legs | No hit-rate or calibration gain; benefit above 1 pp per SD excluded |
| Protected star floors (96c+ `*PROT` YES) | 175 of 184 in 2026 (95.1%; mid 94.5c, ask 96.3c). Chase adds nothing; the one outlier cell reverses in adjacent bands |
| Right-tail breakouts | Hit 12.6% against a 12.0c mid; chase does not pick them (all arms worse than the mid) |
| NO ceilings | Class deficit of 1.0 point at 90c+, unrelated to chase. Still excluded from Kalshi tickets |
| Independent tail-total and spread boosters | No new test possible on disk. Through the strikeout channel the bound is about 0.09 strikeouts per starter per SD; at a textbook run value near 0.27 runs per strikeout swap and a tail density near 3% per run, that is about 0.1–0.2 pp on a tail total [H]. CLA-166's direct test was null [C] |
| Dabble 16-leg accuracy | Tilt: 28 all-hit slates against 31 without it, of 131 |
| Combo multiplier efficiency | Negative: same prices, fewer hits |
| Pre-bet and post-mortem auditing | Shadow tags plus a lint that keeps chase fields out of selection |

EE² check: horizontal transfer was CLA-537's null [C]; the vertical stack stops at calibration because nothing survives it; the mirror side is section 8.2; the book reaction is that the Kalshi ladder already absorbs whatever chase carries (ladder-sum slope zero); the automation is the shadow row and monthly refit in section 12.

---

## 14. Limits

- One season of Kalshi prices (2026). No 2027 data exists yet.
- The chase features were reused from CLA-166's build and not recomputed; the as-of property rests on that report's code [C].
- No pitch type, count or lineup weighting. The brief's "pitch-type" wording is tested only through the aggregate twin.
- Tail totals, Dabble's own lines, F5 and inning markets, and live in-game chase were not testable [U].
- Python and DuckDB did not run; the prototype file is unexecuted.
- No line numbers of production code are cited, and no production file was read or changed.
