# CLA-901: Walk-Forward Validation of the 8+ Defender Box Rate, Pass 4 (catalog item NFL-09)

**Author:** Claude Architect, Worker 6 | **Date:** 2026-12-30 (PT) | **Status:** research only, zero live wiring, no stake change ($0)

**Scope:** NFL only. No box count exists for the other five core sports (CLA-506 covered the cross-sport analogs). Seventh brief on this catalog row, after CLA-135, CLA-225, CLA-320, CLA-414, CLA-506 and CLA-599.

Evidence labels: **[M]** measured in this session with `jq` on repo files; **[P]** taken from an earlier report on disk and not recomputed.

---

## 0. Verdict

**REJECT for promotion on every 90%+ use. The one open test the earlier briefs left (the "variance lever") is now run and is null. Keep the existing shadow column; add nothing to any gate.**

1. **Variance lever: rejected.** CLA-506 left one follow-up open: a stacked-box defence might not move the average but might widen or narrow the spread of a back's yardage, which would move floors and ceilings together. On 1,261 regular-back games (2023–2025) the dispersion slope is −0.008 ± 0.010 per SD of box rate (z −0.77) and changes sign by season (+0.015, −0.035, −0.003). Yards-per-carry dispersion: z −0.25. In walk-forward the variance model makes Brier worse on all rungs (+1.1 ×10⁻⁴, t +1.97), and its fitted coefficient flips sign between folds (+0.032, then −0.020) (§3, §5.2).
2. **A mean shift exists, and it is new as a measurement.** Against a back's own trailing average, one SD more opponent box rate costs 4.7% of expected yards (z −2.9; negative in 3 of 3 seasons; z −3.2 on the two test seasons) and 0.15 yards per carry (z −3.4). It is independent of plain run-defence quality: the box rate correlates 0.014 with yards per carry allowed, and both terms hold in a joint fit (§4).
3. **The shift lands in the middle and the upper tail, not at the floor.** 100+ yard games fall 1.85 points per SD (z −2.4). The deep floor does not move: reaching 40% of expectation, z −0.6; lead backs reaching 25+ yards hit 86.8% against low-box defences and 88.8% against high-box ones, the opposite of the "loaded boxes threaten the floor" claim (§4.3).
4. **Walk-forward on legs: no 90%+ class improves.** With the box term added to a run-defence baseline (fit on earlier seasons, scored on the next): 90%+ YES floors get worse (+7.5 ×10⁻⁴, t +1.66; the model marks high-box floors down to 89.1% and they hit 25 of 26); NO ceilings at 90–97% −1.7 (t −1.10); NO ceilings at 97%+ −0.1 (t −0.58). The only gains are at near-even rungs (−15.3, t −2.43) and on all rungs together (−8.6, t −2.37). Nothing reaches the forward t ≥ 3.0 bar, before any multiple-testing correction (§5).
5. **The near-even gain is not a Dabble edge.** Side accuracy on near-even rushing rungs rises from 56.8% to 57.8% against this report's simple baseline. Four earlier studies against the book closing line at the main line were all null [P], so the book's line already holds it.

| Use | Result this pass | Action |
|---|---|---|
| Protected star floors (*PROT YES, 90%+) | Worse with the box term (t +1.66); model-free floor rates flat to slightly higher against high-box defences | No gate change |
| NO ceilings (90%+) | Null (t −1.10 and −0.58) | None. Standing rule against player NO ceiling traps is unaffected |
| Right-tail breakouts (100+ yards) | Direction holds in both folds (high-box 11.1% vs low-box 16.2%), Brier t −1.72 | Audit note only |
| Tail-total and spread boosters | Not retested; CLA-506 null on 20 cells [P]; the mean shift here is player-level and about 3 yards | None |
| Dabble 16-leg slips | +1.0 point side accuracy on near-even rungs vs own baseline; priced by the book at the main line [P] | None |
| Combo multiplier efficiency | No leg probability changes, so no multiplier effect | None |
| Pre-bet and post-mortem audit | One descriptive tag is supportable: `box_hi` on 100+ yard legs | §7 |

---

## 1. What this pass adds

| Earlier brief | What it settled |
|---|---|
| CLA-135 | Real stat unreadable; stand-in null on 179 cells; rushing baseline under-uses the spread |
| CLA-225 | Decoded the real stat from parquet; week-centred box rate null on floors against the CLA-081 rung model |
| CLA-320 | Leg rules: box null on floors; rushing dependence map |
| CLA-414 | Real rushing misses are rung selection; box-cell recalibration worsens Brier walk-forward |
| CLA-506 | Null on totals, team totals and margins; named the variance lever as the open test |
| CLA-599 | Box rate uncorrelated with open-to-close moves; in-game yards per carry do not persist |

New here:

- **The variance-lever test**, descriptive and walk-forward (§3, §5.2).
- **A model-free outcome panel.** Earlier passes scored the box rate against the CLA-081 rung model, which already contains opponent terms. This pass measures the raw effect against a back's own trailing average, then adds a plain run-defence control to see what is incremental (§4).
- **A second walk-forward with a one-parameter location model**, not cell recalibration, so the box term gets its best chance (§5.3).
- **Fixed-rung, model-free floor and ceiling counts for lead backs** by box tercile (§4.3).

The CLA-081 rung files (`preds.jsonl`, `feat.jsonl`) and the CLA-225 decoded table (`tactical_box.jsonl`) are no longer on disk. The box rate survives in `CLA-506_scripts/def_raw.jsonl`, which was built from that table; a copy is now in `CLA-901_scripts/in_def_raw506.jsonl`.

---

## 2. Data and as-of rules [M]

| Item | Source | Note |
|---|---|---|
| Box rate | `CLA-506_scripts/def_raw.jsonl`, 1,118 defence-game rows, 2023–2025 | `d8` = the defence's as-of share of rushes faced with 8+ in the box (COS-061 field `tb_nfl_opp_stacked_box_rate`, prior games only); `dbox` = as-of mean box count |
| Player games | `CLA-900_scripts/pgt.jsonl`, 37,778 rows, 2020–2026 week 16 | nflverse weekly rows; only 2020–2025 used |
| Panel | `CLA-901_scripts/p901b.jsonl`, 3,542 running-back games | 2023–2025, regular season, week > 1, at least 4 earlier games |

Feature definitions, all known before kickoff:

- `ey`, `ec`: the back's mean rushing yards and carries over his previous 8 games (minimum 4), crossing seasons.
- `r` = rushing yards ÷ `ey` (the outcome, as a ratio to expectation).
- `d8z`: `d8` centred and scaled across the defences playing that week (week 1 dropped: every defence carries the same prior of 0.20).
- `dy8`: yards per carry allowed by the opponent to non-quarterbacks over its previous 8 games (minimum 4); the run-defence control.

Sample: 2,391 of the 3,542 games join to a box-rate row (the COS-061 table covers 557 of about 815 games). Requiring `ec` ≥ 8 and `ey` ≥ 20 leaves **1,261 regular-back games, 87 backs, 51 weeks** (416 / 407 / 438 by season). "Lead" backs are `ec` ≥ 14 (553 games).

All standard errors are clustered by season-week. Python and DuckDB needed approval in this runner, so every number comes from single-line `jq` programs saved in `CLA-901_scripts/README.md`. No database was opened. Nothing from the 2026 season was used, so the December 27+ holdout is untouched.

**No market price is in this panel.** "Improves calibration" means against a box-score baseline, which is a weaker bar than an ask or a mid.

---

## 3. Test A: does the box rate move dispersion? No. [M]

Dispersion is the absolute deviation of `r` from the sample median (0.895).

| Outcome regressed on `d8z` | Slope per SD | SE | z | Outcome mean |
|---|---:|---:|---:|---:|
| Absolute deviation of `r` | −0.008 | 0.010 | −0.77 | 0.481 |
| … 2023 / 2024 / 2025 | +0.015 / −0.035 / −0.003 | | +0.95 / −2.87 / −0.14 | |
| … lead backs (553) | −0.017 | 0.012 | −1.38 | 0.401 |
| Absolute deviation of yards per carry (5+ carries, 1,152) | −0.008 | 0.033 | −0.25 | 1.382 |
| Absolute deviation of `r`, on mean box count z | −0.023 | 0.010 | −2.24 | 0.481 |

The one cell near significance (mean box count) is what a pure mean shift produces: yardage dispersion scales with its level, and a 4% lower level predicts about −0.02 of absolute deviation. Tercile SDs of `r` are 0.623, 0.627 and 0.607; of yards per carry 1.86, 1.87 and 1.85. There is no variance lever.

---

## 4. Test B: the mean shift [M]

### 4.1 Tercile table (all three seasons, 1,261 games)

Terciles of `d8z` cut at ±0.43.

| Box tercile | Games | Box rate | Mean box | Mean `r` | SD `r` | Carries ÷ expected | Yards per carry | `r` ≥ 0.4 | `r` ≥ 0.5 | `r` ≥ 1.75 | 100+ yards | Under 25 yards |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 515 | 0.085 | 6.26 | 1.017 | 0.623 | 0.992 | 4.40 | 83.7% | 78.3% | 12.4% | 13.6% | 19.0% |
| Mid | 392 | 0.134 | 6.42 | 0.957 | 0.627 | 0.963 | 4.22 | 79.1% | 72.7% | 10.5% | 13.0% | 23.7% |
| High | 354 | 0.200 | 6.57 | 0.905 | 0.607 | 0.946 | 4.10 | 81.9% | 73.7% | 8.2% | 9.0% | 21.5% |

The mean and the upper tail fall steadily. The floor columns do not: the middle tercile is the worst on every floor measure.

### 4.2 Slopes, alone and with the run-defence control

`d8z` and the `dy8` z-score correlate 0.014, so the control barely changes the box slope.

| Outcome | Box slope alone | Box slope with control | z | Run-defence slope | z |
|---|---:|---:|---:|---:|---:|
| `r` | −0.046 | −0.047 | −2.92 | +0.070 | 4.13 |
| … 2023 / 2024 / 2025 | | −0.027 / −0.075 / −0.037 | −0.87 / −2.90 / −1.56 | +0.045 / +0.122 / +0.057 | |
| … test seasons 2024–25 (845), no control | −0.057 | | −3.18 | | |
| Yards per carry | −0.146 | −0.149 | −3.39 | +0.189 | 3.62 |
| Carries ÷ expected | −0.015 | | −1.25 | | |
| 100+ yards (base 12.1%) | −0.018 | −0.019 | −2.40 | +0.035 | 4.20 |
| `r` ≥ 1.75 (base 10.6%) | −0.017 | −0.017 | −2.18 | +0.029 | 3.50 |
| `r` ≥ 0.5 (base 75.3%) | −0.022 | −0.023 | −1.74 | +0.032 | 2.94 |
| `r` ≥ 0.4 (base 81.8%) | −0.006 | −0.006 | −0.59 | +0.023 | 2.60 |

Reading: the effect runs through yards per carry, not volume. It is about two-thirds the size of the ordinary run-defence effect and separate from it. It fades as the rung moves down the distribution: clear at the mean, borderline at half of expectation, absent at 40% of expectation. The run-defence control, by contrast, stays significant at every rung.

### 4.3 Lead backs at fixed yard rungs (model-free, 553 games)

| Box tercile | Games | 25+ yards | 40+ yards | 100+ yards | 125+ yards |
|---|---:|---:|---:|---:|---:|
| Low | 227 | 197 (86.8%) | 173 (76.2%) | 37 (16.3%) | 15 (6.6%) |
| Mid | 166 | 147 (88.6%) | 127 (76.5%) | 39 (23.5%) | 14 (8.4%) |
| High | 160 | 142 (88.8%) | 117 (73.1%) | 19 (11.9%) | 9 (5.6%) |

Slope of "25+ yards" on `d8z`: +0.017 per SD (z +1.62) on all seasons and +0.026 (z +2.40) on the test seasons. The protected-floor rung is, if anything, safer against high-box defences. A plausible reason is that defences load the box against backs who are certain to get the ball, so volume holds while efficiency drops; the carries column in §4.1 does not contradict that (−1.5% per SD, z −1.25), but this panel cannot test it directly.

---

## 5. Test C: chronological walk-forward on legs [M]

### 5.1 Design

- **Folds:** train 2023 → test 2024; train 2023–24 → test 2025. Test set: 845 back-games, 74 backs, 34 weeks, 5,915 legs.
- **Legs:** seven fixed rungs per back-game (25, 40, 50, 60, 75, 100, 125 yards), YES hit when yards ≥ rung.
- **Baseline rung probability:** the share of training-season ratios at or above (rung − 0.5) ÷ `ey` (empirical ratio distribution with the half-yard continuity correction from CLA-081).
- **Arms**, every coefficient fit on the training seasons only:
  - *Variance:* stretch the ratio distribution about its median by 1 + c·`d8z`, with c = slope of absolute deviation on `d8z` ÷ mean absolute deviation.
  - *Mean:* shift the distribution by b·`d8z`.
  - *Run defence (the fair baseline):* shift by the `dy8` slope; residual distribution from the training fit.
  - *Box added:* shift by the joint two-term fit.
- **Classes:** F90 = YES rated ≥ 90%; F80 = YES 80–90%; C90 = NO rated 90–97%; C97 = NO rated ≥ 97%; B100 = YES 100+ for every back; MID = rated 35–65%; ALL.
- **Score:** Brier difference against the baseline, ×10⁻⁴, negative is better; t from week clusters.

Fitted coefficients: variance c = +0.032 (fold 1), −0.020 (fold 2). Box mean slope −0.024, −0.051. Joint fit box −0.027, −0.052; run defence +0.045, +0.074.

### 5.2 Variance and mean arms against the no-opponent baseline (pooled folds)

| Class | Legs | Variance arm | t | Mean arm | t | Both | t |
|---|---:|---:|---:|---:|---:|---:|---:|
| F90 | 42 | +3.9 | +0.98 | +1.3 | +0.05 | +6.7 | +0.33 |
| F80 | 492 | +2.3 | +0.96 | +6.5 | +0.83 | +8.4 | +1.25 |
| C90 | 583 | +1.6 | +1.17 | −2.9 | −1.70 | −1.8 | −0.85 |
| C97 | 591 | +0.1 | +0.17 | −0.2 | −0.55 | −0.2 | −0.32 |
| B100 | 845 | +2.5 | +1.91 | −5.7 | −1.33 | −4.5 | −0.96 |
| ALL | 5,915 | +1.1 | +1.97 | −8.1 | −2.55 | −7.0 | −2.11 |

The variance arm is worse in every class. Adding it to the mean arm costs about 1 ×10⁻⁴.

### 5.3 Box term added to the run-defence baseline

"Hit" and "rated" are on the leg's own side (NO for C90 and C97).

| Class | Legs | Weeks | Hit | Rated | Brier | Box added | t | Fold 1 (t) | Fold 2 (t) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F90 (YES) | 101 | 31 | 97.0% (98) | 92.5% | 0.0313 | **+7.5** | +1.66 | −1.3 (−0.19) | +12.3 (+2.34) |
| F80 (YES) | 563 | 34 | 85.1% | 84.2% | 0.1255 | −4.1 | −0.44 | +8.2 (+1.50) | −16.9 (−0.96) |
| C90 (NO) | 613 | 34 | 91.4% (560) | 94.4% | 0.0800 | −1.7 | −1.10 | −3.4 (−1.47) | −0.3 (−0.15) |
| C97 (NO) | 576 | 34 | 97.2% (560) | 99.0% | 0.0272 | −0.1 | −0.58 | +0.2 (+3.03) | −0.3 (−0.91) |
| B100 (YES) | 845 | 34 | 14.4% | 15.0% | 0.1169 | −7.9 | −1.72 | −7.3 (−2.72) | −8.5 (−0.99) |
| MID | 1,727 | 34 | n/a | n/a | n/a | −15.3 | −2.43 | −10.5 (−1.09) | −19.7 (−2.44) |
| ALL | 5,915 | 34 | 41.2% | 40.5% | 0.1644 | −8.6 | −2.37 | −7.4 (−1.64) | −9.8 (−1.73) |

Lead backs only: F90 (95 legs) +8.6 (t +1.85); F80 (433) +0.4 (t +0.03); C90 (173) +1.8 (t +0.93); B100 (407) −11.6 (t −1.30); ALL (2,849) −6.1 (t −0.92).

The run-defence control on its own is worth about 11.9 ×10⁻⁴ on all rungs (t 1.75), so the box term adds a gain of similar size on top of it, at t −2.37.

### 5.4 Bucket tables by box tercile (pooled test seasons)

| Class | Tercile | Legs | Hit | Baseline rated | Box-added rated |
|---|---|---:|---:|---:|---:|
| F90 (YES) | Low | 44 | 97.7% | 92.1% | 93.5% |
| | Mid | 31 | 96.8% | 93.0% | 93.1% |
| | High | 26 | 96.2% (25) | 92.5% | 89.1% |
| F80 (YES) | Low | 227 | 85.9% | 84.0% | 85.9% |
| | Mid | 170 | 84.7% | 84.4% | 84.4% |
| | High | 166 | 84.3% | 84.4% | 81.4% |
| C90 (NO) | Low | 267 | 89.1% | 94.4% | 93.7% |
| | Mid | 189 | 94.2% | 94.6% | 94.5% |
| | High | 157 | 91.7% | 94.5% | 95.1% |
| C97 (NO) | Low | 269 | 97.0% | 99.1% | 99.0% |
| | Mid | 165 | 97.6% | 99.0% | 99.0% |
| | High | 142 | 97.2% | 99.0% | 99.1% |
| B100 (YES) | Low | 357 | 16.2% (58) | 14.6% | 15.6% |
| | Mid | 254 | 15.0% (38) | 14.6% | 14.6% |
| | High | 234 | 11.1% (26) | 16.1% | 14.6% |

- **Floors.** The box term moves the high-box rating down 3 to 3.4 points. Realised floors move 1.6 points at most (F90 97.7% → 96.2% on 44 and 26 legs; F80 85.9% → 84.3%). Ninety-two of the 101 F90 legs are 25+ yards.
- **NO ceilings.** Non-monotone: the middle tercile is best in both classes. The baseline is over-confident on C90 by 3.0 points overall (0.4 to 5.3 by tercile) and on C97 by 1.8 (1.4 to 2.1). I read that as a baseline fault rather than a box effect: a pooled ratio distribution is likely too thin in the right tail for low-volume backs, which this pass did not test separately.
- **100+ yards.** The one orderly table: 19.9% / 17.9% / 12.5% in fold 1 and 13.3% / 11.7% / 9.8% in fold 2. Lead backs, NO 125+: 91.6% / 89.8% / 94.3% (166 / 118 / 123 legs), a 2.7-point high-minus-low gap with a naive z of 0.9.

### 5.5 Near-even rungs (Dabble proxy)

| Scope | Legs | Side accuracy, baseline | Side accuracy, box added | Legs where the pick flips | Box side wins on flips |
|---|---:|---:|---:|---:|---:|
| Pooled | 1,727 | 56.8% | 57.8% | 118 | 57.6% (68) |
| Fold 1 | 832 | 55.5% | 56.4% | 35 | 60.0% |
| Fold 2 | 895 | 58.0% | 59.2% | 83 | 56.6% |

This repeats the family pattern CLA-506 described: defensive-commitment features show at median rungs against our own models and never at 85%+. Against the book's closing main line the real box fields were null in four studies (CoS-061, physicality, FBQ-519, FBQ-825) [P]. Dabble lines track book main lines, so a one-point gain over a trailing-average baseline is not evidence of a pick edge.

---

## 6. Answers by use

**Protected star floors.** No. The box rate does not lower floor hit rates; a model that applies the measured mean shift to floors rates them too low and scores worse (t +1.66 pooled, +2.34 in the larger fold). Selection of `*PROT` YES rushing floors should ignore it. The binding rules stay the ones from CLA-414 and the leg-rules index: safest rung, 96c+ protected quotes, switch player when the safer rung is capped.

**NO ceilings.** No promotable effect at 90%+ (t −1.10, −0.58). The direction on 100+ and 125+ yards is consistent with the mean shift, and the standing rule against player NO ceiling traps stands regardless.

**Right-tail breakouts.** The box rate is a mild breakout suppressor: 100+ yards at 11.1% against high-box defences and 16.2% against low-box ones on the test seasons (58 of 357 vs 26 of 234), same order in both folds. Brier gain t −1.72. Useful as an audit tag, not as a leg source: we do not buy YES breakouts, and the NO side of 100+ is an 85–89% leg.

**Tail-total and spread boosters.** Not retested. CLA-506 found zero of 20 tail cells improved and one harmed [P]. This pass explains why: the effect is about 4.7% of one back's yardage (about 2.8 yards at the panel's average expectation of 59 yards) with no change in dispersion, which is far too small to move a game total's tail.

**Dabble 16-leg accuracy.** No change. See §5.5.

**Combo multiplier efficiency.** None. No leg probability is changed, so no posted multiple or fill efficiency changes.

**Pre-bet and post-mortem audit.** One descriptive tag (§7). It must not block, re-rate or rank a leg.

---

## 7. Implementable output

### 7.1 Feature definitions

```
d8(def, game)   = stacked rushes faced / charted rushes faced, the defence's earlier games only
                  (catalog rule: exclude uncharted plays; COS-061 divides by all rushes, see CLA-135 §3)
d8z(def, week)  = (d8 − mean over defences playing that week) / SD over the same set; 0 in week 1
box_tier        = "hi" if d8z > 0.43, "lo" if d8z < −0.43, else "mid"
ey, ec          = back's mean rushing yards and carries, previous 8 games, minimum 4
dy8(def, game)  = non-QB rushing yards / non-QB carries allowed, previous 8 games, minimum 4
```

### 7.2 Prototype logic (shadow only)

```python
def box_shadow_row(leg, d8z, dy8z, ey, coef):
    # coef fit on completed seasons only: {"b_box": -0.052, "b_def": 0.074, "m_box": ..., "m_def": ...}
    if leg.stat != "rushing_yards" or d8z is None or ey is None or ey < 20:
        return None
    tier = "hi" if d8z > 0.43 else "lo" if d8z < -0.43 else "mid"
    shift = coef["b_box"] * (d8z - coef["m_box"])          # in units of ey; about -5% per SD
    return {
        "box_tier": tier,
        "shadow_yards_shift": round(shift * ey, 1),         # report only
        "audit_tag": "box_hi_breakout_suppress" if (tier == "hi" and leg.rung >= 100) else None,
        "action": "none",                                   # never blocks, re-rates or ranks
    }
```

The walk-forward programs that produced §5 are the reference implementation (`CLA-901_scripts/README.md`, programs 2 and 7). The CLA-225 module `box8_rate.py` already builds the box rate from charted runs and adds a week z-score (`add_week_z`); this pass asks for no change to it.

### 7.3 Shadow-output schema

One JSON line per rushing leg per pool build, appended to the existing CLA-225 shadow feed.

| Field | Type | Meaning |
|---|---|---|
| `ts_utc` | string | Build time |
| `ticker`, `side` | string | Leg identity |
| `player_id`, `game_id`, `rung` | string, string, int | nflverse ids and yard rung |
| `mid`, `ask` | float | Quote at build time (the leg probability of record is the mid) |
| `d8`, `d8z`, `box_tier` | float, float, string | §7.1 |
| `dy8z` | float | Run-defence control |
| `ey`, `ec` | float | Back's as-of expectation |
| `shadow_yards_shift` | float | Report only |
| `audit_tag` | string or null | `box_hi_breakout_suppress` on 100+ rungs in the high tier |
| `action` | string | Always `none` |
| `result` | int or null | Filled at settlement |

### 7.4 Promotion criteria

The box rate stays at "shadow, no action" unless all of the following hold on legs priced after today:

1. Against the **Kalshi mid** (not a box-score model), on `*PROT` YES rushing floors or 90%+ rushing legs: forward Brier t ≤ −3.0 with week clusters, on at least 300 unique legs and 12 slate weeks.
2. Same sign in at least 3 of 4 calendar months, and in both the 2026 and 2027 seasons once 2027 has 6 weeks.
3. It survives a run-defence control (`dy8z`) and a spread control in the same fit.
4. Counted against the ledger in §8, with the December 27+ holdout opened once, last.
5. Blaine has seen it and said yes.

On the evidence here, condition 1 is unlikely to be met: the effect is absent at exactly the rungs we bet.

---

## 8. Multiple-testing ledger and limits

**Tested this pass: 72 primary cells** (15 dispersion and mean slopes, 18 + 18 walk-forward class cells across the two baselines, 14 control fits, 1 near-even cell, 6 fixed-rung slopes). The Bonferroni bar for 72 two-sided tests at 5% is |z| ≈ 3.4. Only the yards-per-carry slope (z −3.39) sits at that bar; no walk-forward cell exceeds |t| 2.55. With the 179 cells of CLA-135 and the 20 tail cells of CLA-506 that makes at least 271 counted cells on this catalog row, plus the uncounted cells of the other four briefs, with no promotable result.

Limits:

- **Weak baseline.** The rung baseline is a pooled ratio distribution on a trailing average. It under-rates floors (97.0% hit vs 92.5% rated) and over-rates NO ceilings by 2 to 3 points. The CLA-081 model, which CLA-225 and CLA-414 used, is stronger, and against it the box rate was null or harmful [P]. The all-rung gain here (t −2.37) is therefore an upper bound.
- **No prices.** No rushing ask or mid history covers 2023–2025.
- **Coverage.** The box table covers 557 of about 815 games and three seasons, which gives two folds and 34 test weeks. The 2026 charting files sit outside the readable directory, so there is no 2026 forward test of the real stat.
- **Small 90%+ floor class.** 101 legs, 3 misses. The floor conclusion rests more on the model-free counts in §4.3 (553 lead-back games) than on that Brier cell.
- **Not executed in Python.** The prototype in §7.2 is a specification; the `jq` programs are what ran.

---

## 9. Files

`research/claude_architect/reports/CLA-901_scripts/`

| File | Content |
|---|---|
| `README.md` | The programs, field notes and golden values |
| `in_def_raw506.jsonl` | Copy of the box-rate input (1,118 rows) |
| `p901.jsonl`, `p901b.jsonl` | Running-back panel, without and with the run-defence control (3,542 rows) |
| `legs901.jsonl` | Walk-forward legs: baseline, variance, mean, both (5,915) |
| `legs901b.jsonl` | Walk-forward legs: run-defence baseline, box added, no-opponent, box only (5,915) |
| `v1_dispersion.json` | §3, §4.1 |
| `v2_walkforward.json` | §5.2 |
| `v3_control.json` | §4.2 |
| `v4_walkforward_control.json` | §5.3, §5.4 |
| `v5_mid_and_counts.json` | §5.5 and exact counts |
| `v6_lead_floors.json` | §4.3 |
