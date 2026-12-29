# CLA-135: Walk-Forward Validation of the 8+ Defender Box Rate (catalog item NFL-09)

**Author:** Claude Architect, Worker 8 | **Date:** 2026-12-26 (PT) | **Status:** research only, zero live wiring

**Scope:** NFL only. The stat does not exist for the other five core sports, and no college box-count source is on disk.

---

## 0. Verdict

**REJECT for promotion. Keep as a shadow-only column until the real box-count files can be read and the test in §8.5 passes.**

1. **The stat itself could not be read in this runner.** The three box-count sources named in the catalog sit in `/workspace/nfl_cos050_051/raw`, outside the directory this worker may read. The two in-repo copies are parquet, and Python and DuckDB were both refused. No box count was read in this session.
2. **Every earlier test of the real box fields on disk is null.** Four studies used the charted box counts or the Next Gen Stats stacked-box share against the book closing line, and none improved Brier with an interval clear of zero (§3). None of them covered 90%+ legs: the one study with an 85–95c band had zero NFL rows in it.
3. **A readable stand-in adds nothing out of sample.** I built as-of team run-rate, pass-efficiency and opponent run-defence features from the weekly files and ran a season-by-season walk-forward on 31,486 rushing leg rows (2022–2026) and 20,505 game tail legs. Across 179 feature-by-class cells, none improved Brier at z ≤ −1.96 and 16 worsened it at z ≥ +1.96 (§5, §6).
4. **The stand-in is not a twin of the stat.** Across 32 teams in 2026, under-centre rush share correlates only 0.29 with the run-rate component and +0.36 with pass efficiency, the opposite sign to the "weak passing invites stacked boxes" assumption (§4.3). So point 3 says nothing directly about box counts. It says the surrounding run-game environment does not rescue the idea.
5. **One pattern is worth carrying into the real test.** RB rushing floors hit less often when the combined stand-in is high: the top third hit 89.8% against 92.5% for the bottom third on 90%+ floors. On all floors of 75% or better the in-sample slope is −0.101 logit per unit (z = −3.0) after a spread control. Out of sample the gain is not significant there (z = −1.27), and in the 90%+ band the fitted slope makes Brier worse (§5.3).
6. **Side finding, unrelated to box counts:** the CLA-081 rushing baseline under-uses the point spread at floor rungs. A spread term improves out-of-sample Brier on 75%+ floors by 0.00106 (z = −3.1, four of four seasons) (§5.3). This belongs to the owner of that model.

| Use | Result | Action |
|---|---|---|
| Protected star floors (YES, 90%+) | No out-of-sample gain; real stat untested | No gate change. Shadow column only |
| NO ceilings (90%+) | Null; star-back ceilings got worse with the stand-in | None |
| Right-tail breakouts / Blow-Up Veto (100+ yards) | Null | None |
| Tail-total and alt-spread boosters | Null on 20 cells | None |
| Dabble 16-leg slips | Two rushing-yard legs on record; near-even stand-in class null | None |
| Combo multiplier efficiency | No leg-probability change, so no multiplier effect | None |
| Pre-bet and post-mortem audit | Add the shadow column once the files are readable | §8 |

Evidence labels used below: **[M]** measured in this session with `jq` on repo files; **[P]** read from an earlier results file on disk and not recomputed; **[U]** unverified assumption.

---

## 1. Question

Catalog item NFL-09 (`research/discovery/niche_micro_stats_catalog.md:47`) defines the stat as the share of carries against eight or more defenders in the box, excluding uncharted zero counts, and says to compare player exposure with the opponent's defensive tendency. It names three pipelines: 90%+ Protected YES floor, Blow-Up Veto, and Dabble 16-leg prop edge.

The brief asks whether the stat improves realised hit rate and calibration of 90%+ legs, protected floors, NO ceilings and tail-total boosters under a chronological walk-forward.

The mechanisms to test:

| ID | Claim | Leg type affected |
|---|---|---|
| H1 | A back who faces loaded boxes often has a less reliable yardage floor | RB rushing YES floors |
| H2 | A defence that loads the box suppresses rushing, so high rushing rungs are safer to fade | RB rushing NO ceilings |
| H3 | A light-box matchup produces explosive runs that bust NO ceilings | 100+ yard breakouts |
| H4 | Loaded-box matchups shift scoring enough to move extreme totals and spreads | Tail totals, alt spreads |

---

## 2. Data access

| Source | Location | Readable here | Note |
|---|---|---|---|
| Next Gen Stats `percent_attempts_gte_eight_defenders` | `/workspace/nfl_cos050_051/raw/ngs_rushing.csv.gz` | No | Outside the readable directory; listing was blocked. 2016–2026 per `cos061_nfl_track_a_b_specs_2026-12-23.md:16` [P] |
| FTN `n_defense_box` | `/workspace/nfl_cos050_051/raw/ftn_charting_{2023..2026}.csv` | No | Same folder. 2026 through week 15; joins to 97.1% of plays [P] |
| Participation `defenders_in_box` | `/workspace/nfl_cos050_051/raw/pbp_participation_2025.csv` | No | 2025 only; the 2026 file returns 404 [P] |
| Derived stacked-box features | `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet` | No | 8,134 player-games, 51 columns including `tb_nfl_opp_stacked_box_rate`, `tb_nfl_opp_avg_box`, `tb_nfl_p_ngs_8box_prior` [P] |
| Derived light-box feature | `research/matchup_features/physicality/nfl_physicality.parquet` | No | 23,588 rows; `nfl_opp_light_box_rate_prior` [P] |
| Earlier evaluations of those features | `cos061_tactical/results.json`, `physicality/results.json`, `fbq519_*.md`, `fbq825_*.md` | Yes | §3 |
| Weekly player files 2020–2026 | `CLA-066_scripts/pg.jsonl` (37,281 player-games) | Yes | Basis of the stand-in |
| Rushing rung baseline | `CLA-081_scripts/preds.jsonl` | Yes | Walk-forward rung probabilities, test seasons 2022–2026 |
| Game tail legs | `CLA-105_scripts/nfl_legs105.jsonl` (68,865 legs) | Yes | Walk-forward expected rates |
| ESPN play text, 2026 | `data/raw/grading/espn_nfl_*.json` (80 games, weeks 7–16) | Yes | Tags `(Shotgun)`; no box count |
| PFF snapshot | `data/_guardian_paid_feeds/pff/2026-12-26/` (5 files) | Yes | No box-alignment or rushing file |

Python (`python3 -c`) and `duckdb` were refused, so all numbers in §4–§6 come from single-line `jq` programs. The programs and extracts are in `research/claude_architect/reports/CLA-135_scripts/`. No database was opened.

---

## 3. What earlier work on the real box fields found [P]

All four studies had Python access and used the actual charted counts. All compared against a book closing line.

| Study | Box field used | Sample | Result against closing line (Brier difference, negative is better) |
|---|---|---|---|
| CoS-061 Track B (`cos061_tactical/results.json`) | FTN share of rushes with 8+ in the box and average box by defence; NGS stacked share by player; a `rush × stacked box` product | 28,409 legs, 388 games, test 2024 and 2025 | Linear main effects +0.000821 [+0.000064, +0.001566]; with products +0.001255 [+0.000441, +0.002044]; boosted trees +0.000227 [−0.000208, +0.000669]. Rush-yards market alone (7,104 legs): linear +0.000316 [−0.001662, +0.002348]; best model −0.000442 [−0.001324, +0.000493], p = 0.17 |
| CoS-061 products versus main effects | `rush × stacked box` and six passing products | same | +0.000433 [+0.000141, +0.000726]: the products made it worse |
| Physicality (`physicality/results.json`) | FTN light-box rate (≤ 6) as `rb_power × light_box` | 28,371 legs, 388 games | +0.000003 [−0.000095, +0.000091]; 2024 +0.000015, 2025 −0.000008 |
| FBQ-519 | Participation `defenders_in_box` ≤ 6 rate by defence, 2023–2025 | Test 2024: 2,945 legs; test 2025: 3,770 | +0.0001 [−0.0017, +0.0020] and −0.0002 [−0.0013, +0.0009]. `stuff × light box`: −0.0002 and −0.0000, both intervals cross zero |
| FBQ-825 (RB right tail) | NGS stacked share, FTN stacked rate, average box, inside a feature bundle | 6,588 legs, 1,957 player-games, 2023–2025 | Verdict NO EDGE; no per-feature row for the box fields |

Three limits on what this evidence covers:

- **Band.** The CoS-061 85–95c band has zero NFL rows, and FBQ-519 reports zero rows in its 75–89c alt-floor band after its spread filter. Nobody has tested a real box field on a 90%+ leg.
- **Bundling.** Only the FBQ-519 and physicality rows isolate a box feature. The CoS-061 result is for 25 features together.
- **Benchmark.** These are tests against the closing line near even money. They show the book already prices whatever box counts carry at the main line. They do not show what happens at a 25+ yard floor.

One definition issue in the existing parquet: `build_nfl_tactical.py:43` sets `is_8box = (n_defense_box.fillna(0) >= 8)` and divides by all rushes (`:93–94`). Uncharted plays therefore count as "not stacked", which biases the rate down by roughly the uncharted share. The catalog definition excludes uncharted plays; the prototype in §8 follows the catalog.

---

## 4. Walk-forward design for the readable stand-in

### 4.1 Baseline and leg classes [M]

Baseline probability: the CLA-081 full model (M2) for rushing yards, fitted on earlier seasons only, test seasons 2022–2026. That gives 5,182 running-back games across 1,367 games and 104 season-weeks, each with seven fixed rungs (25, 40, 50, 60, 75, 100, 125 yards).

| Class | Definition | Legs | Hit rate | Baseline expected | Brier |
|---|---|---:|---:|---:|---:|
| F87 | YES floor, baseline ≥ 0.87 | 1,411 | 90.9% | 91.3% | 0.0824 |
| F75 | YES floor, 0.75 ≤ baseline < 0.87 | 1,857 | 82.0% | 81.1% | 0.1465 |
| C90 | NO ceiling, P(under) ≥ 0.90 | 12,189 | 96.1% | 96.0% | 0.0371 |
| C97 | NO ceiling, P(under) ≥ 0.97 | 5,665 | 98.3% | 98.6% | 0.0166 |
| B100 | YES 100+ yards, every back | 5,182 | 9.26% | 9.24% | 0.0756 |
| M50 | YES 50+ yards, every back (near-even stand-in) | 5,182 | 37.2% | 37.3% | 0.1765 |

F87 is the protected-floor class: 1,321 of its legs are 25+ yards, 89 are 40+, one is 50+. 1,150 belong to backs averaging 14 or more carries over their last four games ("star" subset, suffix S below).

Baseline calibration by season, F87: 2022 89.3% vs 91.5% (319 legs); 2023 90.5% vs 90.7% (231); 2024 90.4% vs 91.5% (313); 2025 90.4% vs 91.4% (292); 2026 94.1% vs 91.2% (256). The baseline is a fair yardstick over the five seasons together (0.4 points high), with 2022 running 2.2 points below it and 2026 running 2.9 above.

No market price is in this panel. Rushing alternates exist on disk for about 20 games and only in parquet. So "improves calibration" here means improves on a walk-forward box-score model, which is a weaker bar than improving on an ask.

### 4.2 Stand-in features [M]

Built from `CLA-066_scripts/pg.jsonl` into `CLA-135_scripts/tgw.jsonl` (3,714 offence windows, 3,714 defence windows). Each uses the team's previous eight games (minimum four), strictly before the game, crossing season boundaries.

| Feature | Definition | Intended link to box counts |
|---|---|---|
| `rr8` | Non-QB carries ÷ (non-QB carries + pass attempts + sacks), offence | Run-heavy offences see more loaded boxes |
| `pe8` | Pass yards ÷ (attempts + sacks), offence | A weak passing game invites loaded boxes |
| `oypc8` | Non-QB rush yards per carry, offence | Context |
| `d_rr8`, `d_pe8`, `d_ypc8` | The same three, allowed by the opponent defence | A defence that sells out against the run allows few yards per carry and more per dropback |
| `oi` | z(`rr8`) − z(`pe8`) | Offence invites loaded boxes |
| `di` | z(`d_pe8`) − z(`d_ypc8`) | Defence plays the run first |
| `bi` | `oi` + `di` | Combined "box pressure" stand-in |

The z-scores use constants from the 980 windows of 2020–2021, before any test season: `rr8` 0.3774 ± 0.0550, `pe8` 6.810 ± 0.779, `d_pe8` 6.785 ± 0.738, `d_ypc8` 4.347 ± 0.513. On floor legs `bi` has standard deviation 1.75 and third cuts at −0.38 and +1.13.

### 4.3 Is the stand-in a twin of the stat? No. [M]

I could not correlate the stand-in with real box counts. The closest readable driver of loaded boxes is formation, since defences load the box mostly against under-centre looks [U]. ESPN play text tags `(Shotgun)`, so I counted designed rushes without that tag for the 80 covered games of 2026 (weeks 7–16; 3,962 rushes; kneels, scrambles and aborted snaps removed).

| Check across 32 teams | Value |
|---|---|
| League share of rushes without the shotgun tag | 63.3% |
| Team range | 30% (PHI) to 88% (DET) |
| Correlation with `rr8` | +0.29 |
| Correlation with `pe8` | +0.36 |

The most under-centre teams (DET, LA, ATL, BUF, SEA) pass efficiently. `oi` subtracts pass efficiency, so its offence half points the wrong way relative to formation. Read §5–§6 as a test of the run-game environment around the stat, not of the stat.

### 4.4 Tests [M]

- **Folds.** Test seasons 2023–2026 for rushing legs, each using only earlier test-era seasons (2022 onward) for cut points and fits. Tail legs: test seasons 2022–2026, training from 2021.
- **Third test.** Cut points at the training thirds. Control model: baseline logit plus one fitted offset. Feature model: baseline logit plus one offset per third, shrunk toward the control offset with penalty 10. Metric: Brier(feature) − Brier(control) on the test season.
- **Slope test.** Baseline logit + offset + slope × feature, ridge penalty 1 on the slope, against the offset-only control. Run again with the spread (points favoured ÷ 6) in both control and feature models.
- **Errors.** Season-week clusters throughout (82 for rushing folds, 104 for tail legs). Slope standard errors are cluster sandwich estimates on the all-season fit.
- **Count.** 179 stand-in cells in total: 54 rushing third tests, 49 slopes, 56 spread-controlled slopes, 20 tail-leg third tests.

---

## 5. Results: rushing legs [M]

### 5.1 90%+ YES floors (F87), third test

1,092 test legs over 82 weeks; hit 91.3%, baseline expected 91.2%; control Brier 0.07892.

| Feature | Low third: n, hit / expected | Middle | High third | High − low residual by season (2023–2026), points | Brier change | z |
|---|---|---|---|---|---:|---:|
| `rr8` | 277, 91.3 / 90.6 | 415, 90.6 / 91.1 | 400, 92.0 / 91.8 | −3.6, +1.6, +1.6, −3.6 | +0.000053 | +0.51 |
| `pe8` | 344, 88.4 / 90.8 | 321, 90.0 / 91.4 | 427, 94.6 / 91.4 | +3.8, +6.4, +8.8, +6.1 | −0.000479 | −1.94 |
| `oypc8` | 407, 90.4 / 90.6 | 307, 92.2 / 91.4 | 378, 91.5 / 91.8 | −3.8, +2.1, +6.9, −4.3 | +0.000259 | +1.78 |
| `d_rr8` | 362, 90.1 / 91.2 | 323, 92.3 / 91.2 | 407, 91.6 / 91.3 | +3.7, +2.3, −2.4, +1.0 | +0.000117 | +0.43 |
| `d_pe8` | 373, 91.7 / 91.2 | 327, 91.7 / 91.3 | 392, 90.6 / 91.2 | −2.9, −1.5, +2.2, −3.1 | +0.000037 | +0.35 |
| `d_ypc8` | 450, 90.7 / 91.1 | 354, 91.2 / 91.3 | 288, 92.4 / 91.4 | −2.7, +4.3, +4.2, +1.3 | +0.000545 | +1.54 |
| `oi` | 347, 93.1 / 91.1 | 357, 89.9 / 91.1 | 388, 91.0 / 91.5 | 0.0, −1.8, −2.7, −6.4 | −0.000071 | −0.30 |
| `di` | 298, 91.9 / 91.3 | 358, 91.9 / 91.4 | 436, 90.4 / 91.1 | +0.6, −6.0, −2.8, −1.3 | +0.000500 | +1.22 |
| `bi` | 321, 92.5 / 91.3 | 360, 91.9 / 91.1 | 411, 89.8 / 91.3 | −0.2, −4.4, −4.4, −5.4 | +0.000075 | +0.25 |

Two rows show a consistent direction. Floors on efficient passing teams hit more often (`pe8`, four of four seasons), and floors with a high combined stand-in hit less often (`bi`, four of four). Neither produces a significant Brier gain, and §5.3 shows the `pe8` row is the spread.

### 5.2 75–87% YES floors (F75), third test

1,478 test legs; hit 83.6%, expected 81.3%; control Brier 0.13834.

| Feature | Low third | Middle | High third | High − low residual by season, points | Brier change | z |
|---|---|---|---|---|---:|---:|
| `pe8` | 474, 78.9 / 81.2 | 447, 82.3 / 81.4 | 557, 88.5 / 81.4 | +8.2, +17.4, +6.0, +8.0 | +0.000614 | +1.29 |
| `oi` | 507, 87.0 / 81.3 | 468, 83.1 / 81.3 | 503, 80.5 / 81.3 | −7.9, −5.5, −8.3, −4.4 | −0.000470 | −1.36 |
| `di` | 422, 85.1 / 81.3 | 494, 84.4 / 81.2 | 562, 81.7 / 81.5 | −6.1, −1.5, −3.0, −3.8 | −0.000052 | −0.18 |
| `bi` | 433, 86.6 / 81.4 | 509, 85.7 / 81.2 | 536, 79.1 / 81.4 | −9.7, −8.1, −10.0, −3.5 | −0.000803 | −1.62 |

The `pe8` contrast is large in every test season yet the fitted adjustment made Brier worse. The reason is that 2022, the only training season for the first fold, ran the other way. This is the walk-forward doing its job.

### 5.3 Slope tests, with and without a spread control

All floors ≥ 75% (F87 ∪ F75): 3,268 legs, 2,570 in test folds.

| Feature | Slope, no control (z) | Brier change (z) | Slope after spread control (z) | Brier change after control (z) | Fold changes after control, 2023–2026 |
|---|---:|---:|---:|---:|---|
| Spread ÷ 6 (control itself) | +0.242 (+4.29) | −0.001060 (−3.10) | — | — | −0.000852, −0.001608, −0.000334, −0.001451 |
| `pe8` z | +0.172 (+3.13) | +0.000034 (+0.10) | +0.096 (+1.52) | +0.000548 (+1.72) | +0.002040, +0.000646, −0.000335, −0.000044 |
| `rr8` z | +0.016 (+0.27) | +0.000271 (+1.88) | −0.021 (−0.34) | +0.000192 (+1.33) | |
| `oi` | −0.132 (−2.87) | −0.000304 (−1.46) | −0.085 (−1.81) | −0.000011 (−0.08) | |
| `di` | −0.110 (−2.59) | +0.000381 (+0.91) | −0.122 (−2.83) | +0.000270 (+0.64) | +0.001478, +0.000231, −0.000215, −0.000335 |
| `bi` | −0.118 (−3.58) | −0.000629 (−1.59) | −0.101 (−3.02) | −0.000427 (−1.27) | −0.000525, −0.000210, −0.000825, −0.000126 |
| `d_ypc8` z | +0.107 (+2.13) | +0.000150 (+0.56) | +0.075 (+1.46) | +0.000255 (+1.22) | |

The 90%+ band after spread control (control Brier 0.07805 for F87, 0.07506 for the star subset):

| Feature | F87 slope (z) | F87 Brier change (z) | F87 stars slope (z) | F87 stars Brier change (z) |
|---|---:|---:|---:|---:|
| `pe8` z | +0.081 (+0.88) | −0.000018 (−0.19) | +0.049 (+0.47) | +0.000155 (+0.91) |
| `oi` | −0.078 (−0.95) | −0.000005 (−0.04) | −0.083 (−0.87) | +0.000081 (+0.54) |
| `di` | −0.183 (−2.71) | +0.000477 (+0.53) | −0.235 (−3.26) | +0.000611 (+0.68) |
| `bi` | −0.129 (−2.22) | +0.000322 (+0.37) | −0.165 (−2.55) | +0.000767 (+0.84) |
| `d_ypc8` z | +0.141 (+1.63) | +0.001036 (+1.43) | +0.223 (+2.51) | +0.001143 (+1.64) |

Reading:

- **Pass efficiency was the spread.** Its correlation with the spread on floor legs is +0.42. Its slope falls from +0.172 to +0.096 once the spread is in, and its out-of-sample change turns positive.
- **The combined stand-in keeps a stable negative slope.** −0.09 to −0.11 in every fold; all four folds improve on 75%+ floors. Pooled it is z = −1.27, and in the 90%+ band it makes Brier worse. With 56 cells in this family a single z of −3.0 in sample is not enough (the Bonferroni bar is about 3.3).
- **Effect size if it were real.** The third means of `bi` on floor legs are −1.52, +0.34 and +2.28. A slope of −0.101 over those 3.8 units is about 4.6 points of hit rate at an 86% baseline. The third tables show 7.5 points on F75 (86.6% vs 79.1%) and 2.7 on F87 (92.5% vs 89.8%).
- **What drives it.** The defence half (`di`, and `d_ypc8` with the opposite sign): floors hit less against defences that allow few yards per carry. That is opponent run-defence strength, which CLA-108 already lists as a stable signal. The baseline's stored inputs include opponent rush yards per game (`dopp`) but not the per-carry rate.
- **The spread row is the solid result in this table.** It is a defect in the baseline, not a box-count effect.

### 5.4 NO ceilings [M]

C90, 9,790 test legs (hit 96.0%, expected 96.0%, control Brier 0.03760): every stand-in changes Brier by less than 0.0001. The nearest to a gain is the run share faced by the defence (`d_rr8`): −0.000039, z = −1.95, thirds 96.5 / 96.7 / 95.1 against 96.1 / 96.0 / 95.9 expected, high-minus-low residual negative in four of four seasons (−0.6 to −1.5 points). After spread control, no slope exceeds |z| = 1 on the all-season fit.

C97, 4,529 test legs (hit 98.3%, expected 98.6%): no cell beyond |z| = 1.8, most slightly worse.

Star-back NO ceilings (C90 with 14+ carries, 1,009 test legs): the stand-ins hurt. `oi` +0.001391 (z = +2.78) and `rr8` +0.000283 (z = +2.59) after spread control.

H2 gets no support.

### 5.5 Breakouts and near-even legs [M]

B100, 4,090 test legs (hit 9.1%, expected 9.3%): the offence run rate worsens Brier (+0.000368, z = +3.0 in the third test). After spread control no slope clears |z| = 2.05 in sample and no cell improves out of sample. H3 gets no support; nothing here can act as a Blow-Up Veto input.

M50, 4,090 test legs (hit 37.2%, expected 37.2%): `bi` slope −0.040 (z = −2.28), Brier change −0.000136 (z = −0.84). `rr8` worsens it (+0.000152, z = +2.12).

---

## 6. Results: tail totals, alt spreads, formation, real legs [M]

### 6.1 Tail totals and alternate spreads

Game-level stand-ins (mean of the two teams' values) on the CLA-105 tail legs, baseline `p1`, test seasons 2022–2026, 104 weeks.

| Family | Test legs | Hit | Expected | Best cell (Brier change, z) | Worst cell |
|---|---:|---:|---:|---|---|
| Total ceilings (NO over close + 17 to 28) | 5,468 | 93.3% | 93.6% | `goi` −0.000018 (−0.15) | `gdi` +0.000199 (+2.75) |
| Total floors (over close − 14 to 21) | 4,101 | 92.8% | 91.1% | `gdy` −0.000114 (−0.74) | `gbi` +0.000543 (+1.70) |
| Favourite ceilings | 5,468 | 95.3% | 94.5% | `grr` −0.000003 (−0.04) | `goi` +0.000121 (+1.92) |
| Underdog floors | 5,468 | 96.5% | 95.9% | none negative | `grr` +0.000199 (+2.07) |

Twenty cells, none better, two significantly worse. H4 gets no support. This agrees with CLA-086 and CLA-105: NFL tail legs take nothing beyond the closing line.

### 6.2 Formation on 2026 legs

As-of under-centre rush share (at least two earlier covered games; weeks 9–16), thirds cut at 54.9% and 68.6%.

| Class | Legs | Low third: n, hit / expected | Middle | High third |
|---|---:|---|---|---|
| F87 | 101 | 28, 89.3 / 91.3 | 28, 100.0 / 90.7 | 45, 95.6 / 91.5 |
| F75 | 123 | 34, 85.3 / 80.2 | 40, 75.0 / 80.9 | 49, 81.6 / 80.8 |
| C90 | 654 | 271, 97.0 / 96.1 | 184, 96.7 / 96.0 | 199, 98.0 / 95.9 |
| M50 | 293 | 110, 36.4 / 35.5 | 87, 33.3 / 41.5 | 96, 47.9 / 43.1 |

The teams most likely to face loaded boxes did not show weaker floors: 43 of 45 in the high third hit. The samples are far too small to conclude anything, and half the 2026 games are not covered. It is the only readable look at the formation driver, and it does not point toward H1.

### 6.3 Real placed Kalshi rushing legs

`research/loss_autopsy/legs_all.jsonl` holds 25 unique NFL rushing-yard legs from three games (NE–KC Dec 21; BUF–DEN and LAR–SEA Dec 25).

| Side | Legs | Hits | Misses |
|---|---:|---:|---|
| YES, Protected | 6 | 5 | Cook 60+ (56 yards) |
| YES, standard | 3 | 2 | Allen 30+ (25) |
| NO | 16 | 12 | Mahomes 15+ (21), Stevenson 70+ (81), E. Wilson 90+ and 100+ (113) |

Three games cannot test anything. One point for the audit trail: the E. Wilson game had the highest stand-in value of the three (`bi` about +3.1; SEA run rate 0.518, LA allowing 3.48 yards per carry), which under H2 would have marked those NO ceilings as safer. Both missed.

### 6.4 Dabble

The CLA-088 unique-leg table has 109 NFL legs. The hedge CSV holds two rushing-yard legs (both unders near the main line, one win, one loss) and six rushing-touchdown unders. There is no Dabble sample for this stat. The near-even class M50 is the closest stand-in and it is null (§5.5).

---

## 7. Multiplicity and power

**Multiplicity.** 179 stand-in cells. Improvements at z ≤ −1.96: 0. Worsenings at z ≥ +1.96: 16 (4 rushing third tests, 4 slopes, 6 spread-controlled slopes, 2 tail cells). About 4.5 of each would be expected by chance if the cells were independent; they are not, but the asymmetry says fitted adjustments from these features cost more than they return. The most negative proxy z is −1.95.

**Power of the real test.** The 90%+ floor class yields about 280 legs a season.

| Design | Legs | Per third | Detectable high-minus-low gap (80% power, 5% two-sided, before clustering) |
|---|---:|---:|---:|
| F87, five test seasons (NGS history, this baseline) | 1,411 | 470 | 5.2 points |
| F87, test 2024–2026 (FTN history from 2023) | about 860 | 287 | 6.7 points |
| Floors ≥ 75%, test 2024–2026 | about 1,960 | 653 | 5.5 points |

The stand-in gaps were 2.7 points on F87 and 7.5 on F75. A real effect of the size seen on F87 would not be detectable in the 90%+ band alone with the history that exists. The promotion test in §8.5 therefore uses the continuous slope on all floors ≥ 75% as the primary endpoint and the 90%+ band as a no-harm check.

**Dollar scale.** If the 2.7-point gap on 90%+ floors were real, replacing one top-third floor with a bottom-third one would multiply a ticket's win probability by 0.925 ÷ 0.898 = 1.030. On a $10 Protected ticket with a 1.0% win chance and a $2,500 payout (expected payout $25.00), that is worth about $0.75. The walk-forward cannot yet tell that $0.75 from $0.

---

## 8. Implementable spec

Nothing below changes production. It defines the feature, the shadow log and the test that would justify more.

### 8.1 Feature definitions

All features use games that kicked off strictly before the leg's game.

| Field | Definition | Shrinkage |
|---|---|---|
| Charted designed run | Play-by-play `rush_attempt = 1`, `qb_kneel = 0`, `qb_scramble = 0`, `two_point_attempt = 0`, joined to FTN on (`nflverse_game_id`, `nflverse_play_id`), with `n_defense_box` from 4 to 11. A null or out-of-range count is uncharted and leaves both numerator and denominator | — |
| `mu` | League share of charted runs with 8+ in the box, from earlier dates only | 0.20 until data exists [U] |
| `p_box8_rate_asof` | Player's charted carries with 8+ ÷ charted carries, previous 8 games | toward `mu`, 40 carries |
| `p_box8_carries_asof` | The denominator above | — |
| `p_ngs8_rate_asof` | Carry-weighted mean of NGS `percent_attempts_gte_eight_defenders` ÷ 100 over the previous 8 listed weeks. Drop `week = 0` rows: they are season totals and leak | none |
| `p_ypc_box8_delta_asof` | Player yards per carry against 8+ minus against 7 or fewer, previous 8 games; null unless 10+ and 20+ carries | none |
| `d_box8_rate_asof` | Defence's share of charted runs faced with 8+, previous 6 games | toward `mu`, 30 carries |
| `d_box8_neutral_asof` | Same on first and second down with 5+ to go, outside the 10, score within 8 | toward `mu`, 30 carries |
| `box8_exp` | `expit(logit(p_box8_rate_asof) + logit(d_box8_rate_asof) − logit(mu))` | — |

The neutral-situation version matters. Raw stacked share mixes scheme with goal-line snaps, short yardage and clock-killing, which are game state and already in the spread.

### 8.2 Thresholds

| Flag | Rule | Status |
|---|---|---|
| `BOX8_HIGH` | `box8_exp ≥ 0.30` | Provisional [U]; replace with the training-season upper third after the first run |
| `BOX8_LOW` | `box8_exp ≤ 0.12` | Provisional [U]; replace with the lower third |
| `NO_DATA` | Either rate missing | — |

I did not measure the league rate or its spread, so these cuts carry no evidence. They exist only so the shadow column has a value on day one. No flag vetoes, tilts or re-ranks a leg.

### 8.3 Pseudocode

```
runs      = pbp designed runs LEFT JOIN ftn ON (game_id, play_id)
runs.charted = 4 <= n_defense_box <= 11
runs.box8    = charted AND n_defense_box >= 8
mu[date]  = cumulative box8 / cumulative charted over dates < date     (0.20 if none)

for each (player, game), ordered by date:
    prior = that player's previous 8 games
    p_rate = (sum(prior.box8) + 40*mu) / (sum(prior.charted) + 40)

for each (defence, game), ordered by date:
    prior = that defence's previous 6 games
    d_rate = (sum(prior.box8) + 30*mu) / (sum(prior.charted) + 30)

for each candidate NFL rushing leg:
    box8_exp  = expit(logit(p_rate) + logit(d_rate) - logit(mu))
    box8_flag = HIGH / MID / LOW / NO_DATA
    write shadow row                      # never alters the leg
```

### 8.4 Prototype and shadow schema

Prototype: `research/claude_architect/reports/CLA-135_scripts/cla135_box8_shadow_prototype.py`. **It has not been run.** Python was refused here and the inputs were unreadable. It needs a first execution, a check that every charted-run count matches the FTN row count, and placeholder rows for games not yet in play-by-play (noted in the file) before any use.

Shadow row, one JSON object per candidate leg, proposed location `research/nfl_specialist/shadow_logs/box8_shadow_<slate>.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `leg_id`, `game_id`, `season`, `week`, `kickoff_utc` | string / int | Keys; `game_id` in nflverse form |
| `player_gsis_id`, `team`, `opp` | string | |
| `market`, `side`, `rung` | string / number | For example `KXNFLRSHYDSPROT`, `yes`, 25 |
| `ask`, `p_base` | number | Executable ask at snapshot; production probability before this feature |
| `p_box8_rate_asof`, `p_box8_carries_asof`, `p_ngs8_rate_asof`, `p_ypc_box8_delta_asof` | number or null | §8.1 |
| `d_box8_rate_asof`, `d_box8_neutral_asof`, `mu` | number or null | §8.1 |
| `box8_exp`, `box8_flag` | number, string | §8.1, §8.2 |
| `feature_asof_utc` | string | Latest kickoff included in any window; must precede `kickoff_utc` |
| `shadow_only`, `feature_version` | bool, string | Always `true`; `cla135-v0` |
| `y`, `actual`, `settled_at` | int, number, string | Added by the post-mortem pass after settlement |

### 8.5 Promotion criteria

All must hold. The endpoints are fixed now so the test cannot be tuned afterwards.

1. **Data check.** FTN-derived weekly player stacked share correlates ≥ 0.85 with the NGS weekly value on player-weeks with 10+ carries, and uncharted runs are under 5% per season.
2. **Primary endpoint.** On RB rushing floors with baseline ≥ 0.75, expanding by season with test seasons 2024–2026: logit slope on `box8_exp`, added to a control of baseline + offset + spread. Out-of-sample Brier change negative with season-week-clustered z ≤ −2.33, and negative in at least two of three test seasons.
3. **No harm at 90%+.** On F87 legs the same model's Brier change is ≤ 0, and the high-minus-low third gap in hit rate has the sign of the slope.
4. **Beyond run defence.** The result in (2) survives adding opponent yards per carry allowed (`d_ypc8`) to the control. This is the test the stand-in suggests it may fail.
5. **Real legs.** At least 150 settled real Kalshi NFL rushing legs across 10 or more game days carry the shadow column, and flagged legs hit at least 3 points below their ask with a date-clustered 90% interval excluding zero.
6. **Multiplicity.** Holm correction over the four pre-registered cells (two features, `box8_exp` and `d_box8_neutral_asof`; two classes, floors ≥ 75% and C90).

If (2) fails, close the item. If (2) and (3) pass but (5) lacks sample, keep shadowing through the 2027 season.

### 8.6 Standing rules this spec leaves untouched

- Every Kalshi parlay keeps Protected Picks enabled, and every YES player prop stays on its Protected ticker. Nothing here proposes a standard-ticker YES leg.
- A flag never moves a leg to a tighter rung. If a later version does veto a floor and the safer rung is at its exposure cap, the replacement is a different player.
- Dabble slips stay at exactly 16 legs; this stat changes no Dabble selection.
- Ranking stays on hit probability and calibration. No quote-EV argument is made anywhere in this report.

---

## 9. Limits

- **The stat was not tested.** §5–§6 test a stand-in that §4.3 shows is weakly related to formation. A real box-count effect could exist and be invisible here.
- **No prices.** The rushing baseline is a box-score model. Earlier work (§3) suggests books already price box information at the main line, so a gain over this baseline need not survive an ask.
- **Baseline defect.** The spread residual in §5.3 means every uncontrolled result in §5.1–§5.2 is partly spread. The controlled table is the one to rely on.
- **Stand-in windows cross seasons.** Early-season windows mix two rosters.
- **Pooled thirds.** Third tables pool test legs across folds with fold-specific cut points.
- **ESPN formation tags.** Pistol and other looks are not tagged; "under centre" here means "no shotgun tag". Only 80 of the 2026 games are covered.
- **Earlier studies not recomputed.** §3 quotes their result files.

**What would change the verdict:** the §8.5 primary endpoint passing on the real FTN and NGS fields. The inputs exist on the machine; they need a worker that can read `/workspace/nfl_cos050_051/raw`, or a copy of the three files under `data/` in CSV form.

---

## 10. Files

All under `research/claude_architect/reports/CLA-135_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `tgw.jsonl` | 7,428 | As-of offence and defence windows per team-game |
| `legs135.jsonl` | 31,486 + 1 | Rushing legs by class with stand-in features; first row holds the z-score constants |
| `wf_rb.jsonl` | 54 | Third tests, rushing legs |
| `wf_tt.jsonl` | 20 | Third tests, tail totals and alt spreads |
| `wf_slope.jsonl` | 56 | Slope tests, no control (includes the spread row) |
| `wf_slope_favctl.jsonl` | 56 | Slope tests beyond a spread control |
| `espn_form.jsonl` | 80 | Shotgun-tagged and total designed rushes per team per game, 2026 |
| `cla135_box8_shadow_prototype.py` | — | Unrun prototype for the real feature and shadow rows |
| `README.md` | — | Programs and field guide |
