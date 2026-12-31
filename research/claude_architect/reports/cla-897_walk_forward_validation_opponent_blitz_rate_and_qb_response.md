# CLA-897: Walk-forward validation, pass 4: opponent blitz rate and QB response (catalog item NFL-05)

Claude Architect, worker 8. Written December 30, 2026, 3:25 to about 4:10 AM PT.

Research, spec and prototype only. I placed no bet, sent no RFQ, edited no production code, restarted no daemon, opened no SQLite database and made no commit. No result for a game on or after December 27, 2026 was opened. Stake change recommended by this report: **$0**.

Evidence labels: **[M]** measured in this session with the programs saved in `CLA-897_scripts/README.md`. **[C]** cited from an earlier brief (ID given). **[A]** my arithmetic or an assumption, not tested. **[P]** proposal.

---

## 0. Verdict

**Reject for promotion. This is the seventh null on the blitz family, and I recommend marking the NFL-05 pricing family dead.** Opponent blitz rate and quarterback response do not improve realized hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total boosters.

This pass tested the one corner the six earlier briefs had not: the markets that measure quarterback response most directly. Kalshi lists completions, attempts and interceptions for quarterbacks, and none of them had been in a blitz panel.

- **Blitz on the new 90%+ legs: nothing.** Across 6,588 quarterback floors rated 90%+ (completions, attempts, yards), legs hit 93.5% against low-blitz defences, 93.9% against the middle third and 93.6% against high-blitz defences. The gap is +0.1 ± 1.0 points [M].
- **Blitz on the new NO ceilings: nothing.** Across 10,980 NO ceilings rated 90%+ (completions, attempts, yards, 3+ interceptions): 95.8%, 95.1%, 95.2%. The gap is −0.5 ± 0.7 points [M].
- **Walk-forward recalibration never helps.** 176 walk-forward Brier tests (88 bucket shifts, 88 linear offsets): **0 better at 2 standard errors**, 28 worse [M].
- **Tail totals: nothing.** 899 games, four tail classes, two game-level indexes: every slope is under 0.9 standard errors [M].
- **369 tests logged in this pass; none clears the family-wise bar** of about 3.8 standard errors [M].

Three things came out of the panel that are useful and are **not** blitz effects (§5.5, §5.7, §7):

1. A quarterback's yards floor, completions floor and attempts floor are one bet. They fail together about 11 times as often as independent legs would (103 double misses against 9.4 expected).
2. The NO 3+ interceptions ceiling hits 96.4%, is stable by season, and is independent of the same quarterback's volume legs. It is a paper-test candidate only, because it is a player NO ceiling and I have no price history for it.
3. The new classes add **no protected YES inventory**. Kalshi has no `*PROT` series for completions or attempts, so their YES floors cannot go on a ticket under the standing rule.

**Caveat that governs the whole report.** The blitz measure here is a box-score stand-in, not real charting. CLA-316 measured its correlation with the real blitz rate at 0.29 [C]. Real charting has not been run on the new leg classes, and the charting files CLA-316 used are no longer on disk (§2). So the precise statement is: the stand-in is null on the new classes, real charting was null on volume floors in CLA-316, and the per-play arithmetic in §6 says a real effect on these legs would be under half a point.

---

## 1. What earlier passes settled, and what this pass adds

| Brief | What it did | Result |
|---|---|---|
| CLA-131 | Walk-forward with the box-score stand-in on floors, ceilings, breakouts, tails | Null. 414 tests, 1 better, 50 worse |
| CLA-221 | Shadow prototype, 2,944 floors rated 90%+ | Null. 0 of 16 tests better |
| CLA-316 | Leg rules on real 2023–2025 charting (63,558 dropbacks) | Null. Floors 92.6% / 92.5% / 92.8% by blitz third. One lead: RB rushing floors against top-tenth blitz defences, t −2.7 |
| CLA-410 | Post-mortem on 202 settled tickets | No blitz rule rescues a ticket |
| CLA-502 | Cross-sport analogues | Null |
| CLA-595 | Blitz with sharp steam and halftime state | Null |

**New in this pass [M]:**

1. **New leg classes.** Quarterback completions, attempts and interceptions, plus sacks taken as a control. 22 classes on 2,196 expected-starter games, 2022–2026, 48,312 legs.
2. **Expected-starter design.** Each leg is written on the quarterback who was his team's main passer in the previous game. If he leaves early, the leg counts as a miss. This matches how a pre-game leg actually behaves.
3. **Two control measures.** Defence sack rate and defence interception rate, ranked the same way, so that the blitz stand-in can be compared with measures that should move these legs.
4. **A higher-power test.** A continuous slope on the rank, with a one-parameter walk-forward offset, alongside the usual tercile cells.
5. **A fresh tail-total run** on 2022–2026.
6. **A data-state audit** (§2). Several things the earlier briefs relied on are gone.

I did not repeat the floor, ceiling and breakout panels for receivers and running backs. Their source extracts are no longer on disk, and CLA-131 and CLA-316 already cover them.

---

## 2. Data state on December 30

Scope is NFL only. Blitz charting does not exist for NBA, NHL, NCAAB, NCAAF or MLB, and CLA-502 already tested the nearest analogues. No soccer, tennis or UFC data was used.

| Source | State today | Use |
|---|---|---|
| nflverse weekly player files 2020–2025 (`data/raw/nfl_week_20xx.csv`) and 2026 (`data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv`) | Readable. 2026 file stamped Dec 26, 10:28 AM PT; last games Dec 25 | Everything in this report |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | Readable | Closing totals and scores for §5.6, filtered to game days before Dec 27 |
| Real charting: `research/nfl_specialist/ns9_cos028/raw/` and `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet` | **Gone.** The directory and the NFL parquet no longer exist | Not read. CLA-316's saved outputs are cited |
| FTN charting | Outside the allowed directory [C CLA-131] | Not read |
| PFF feed, `data/_guardian_paid_feeds/pff/2026-12-26/` | Readable. Five CSV files; **none has a blitz column** | Not usable for this topic |
| PFF folders dated Dec 27, 28, 29 | Present. **Not opened**: season-to-date figures would embed sealed results | None |
| Kalshi NFL quote history | **None.** The tracker universe (`CLA-781_scripts/g781.jsonl`) has zero NFL legs. Pool snapshots start Dec 26, 7:19 PM PT, so their NFL legs are on sealed games | Cannot test against the mid |
| Earlier extracts (`bzf`, `dtg`, `pg`, `fl105`, `preds`, `tf`) | **Gone** from the sibling script folders | Rebuilt from the weekly files |
| `data/real_kalshi_combos.jsonl` | Readable | Five placed legs in the new classes (§5.8) |

Tools: Python was refused in this runner. Every [M] number comes from inline `jq`. The Python file in the scripts folder is an unexecuted port.

There is no 2026 charting anywhere on disk, so every NFL leg today would still carry `NO_CHARTING`, as CLA-316 said.

---

## 3. Feature definitions

All features use only games strictly before the game being predicted. `dropbacks = pass attempts + sacks`.

### 3.1 Defence measures [M]

| Field | Definition |
|---|---|
| `bz16` (blitz stand-in) | (QB hits by the defence's defensive backs over its last 16 games + 150·λ_DB) / (dropbacks faced + 150). Same formula as CLA-131 |
| `pr` (pressure) | Same with all QB hits over the last 8 games |
| `ds` (sack rate) | Same with sacks over the last 8 games |
| `di` (interception rate) | (interceptions over the last 16 games + 300·λ_INT) / (attempts faced + 300) |
| `bz16r`, `prr`, `dsr`, `dir` | Rank among all defences playing that week, 0 to 1. Buckets: low < 1/3, middle, high ≥ 2/3 |

Windows reach back into the previous season only. A defence needs at least 4 prior games. League rates λ come from 2020–2021 and are never refitted. No threshold was fitted to outcomes.

The blitz stand-in and the pressure rank correlate 0.22. Pressure and sack-rate ranks correlate 0.63 [M].

### 3.2 Quarterback fields [M]

- **Expected starter:** the team's main passer (most attempts) in its previous game. He must appear in this game's file. If he did not play, there is no leg.
- **History:** his last 8 games as main passer with at least 15 attempts, current and previous season, minimum 4.
- `cmp8`, `att8`, `py8`: his mean completions, attempts and passing yards over those games.
- `qir`, `qsr`: his interception and sack rates over the last 16 such games, shrunk with 300 attempts and 150 dropbacks at the league rate.

### 3.3 Leg classes [M]

Rungs are set relative to the quarterback's own last-8 mean. They are not Kalshi's strike grid.

| Class | Leg | Kalshi series |
|---|---|---|
| `cmp_f60`, `cmp_f70`, `cmp_f80` | YES completions ≥ 60%, 70%, 80% of his mean | `KXNFLPASSCOMP` (no `*PROT` series) |
| `cmp_c130`, `cmp_c145` | NO on completions ≥ 130%, 145% of his mean | `KXNFLPASSCOMP` |
| `att_f60`, `att_f70`, `att_f80` | YES attempts ≥ 60%, 70%, 80% | `KXNFLPASSATT` (no `*PROT` series) |
| `att_c130`, `att_c145` | NO on attempts ≥ 130%, 145% | `KXNFLPASSATT` |
| `py_f50`, `py_f60`, `py_f70` | YES passing yards ≥ 50%, 60%, 70% | `KXNFLPASSYDSPROT` |
| `py_c150`, `py_c170` | NO on passing yards ≥ 150%, 170% | `KXNFLPASSYDS` |
| `int_no2`, `int_no3` | NO on 2+, 3+ interceptions | `KXNFLPASSINT` |
| `int_yes1` | YES 1+ interception (mechanism check only) | `KXNFLPASSINT`, `KXNFLPASSINTPROT` |
| `sk_no4`, `sk_no5`, `sk_no6`, `sk_yes1` | Sacks taken under 4, 5, 6; at least 1 | None on Kalshi. Control class |

---

## 4. Panel and walk-forward design

- **Panel [M]:** 3,842 defence team-games, 2020 to the first four games of 2026 week 16. Interceptions agree exactly between the offence and defence sides of the file; sacks agree to 99.2–99.7%. 2,971 expected-starter games have full features. The test set is 2022–2026: **2,196 quarterback games, 1,297 games, 96 weeks**. 2,143 of the 2,196 expected starters were the main passer; 28 threw fewer than 10 passes and stay in as early exits.
- **Baseline `p0`:** for each leg, the hit rate of the same class over every earlier week (at least 150 earlier legs). Interception classes are split by the quarterback's prior interception-rate third, sack classes by his prior sack-rate third. Cut points come from 2020–2021 only.
- **Bucket shift `p1`:** `p0` plus the mean residual of earlier legs in the same defence bucket, shrunk with 100 pseudo-legs.
- **Linear offset `pl`:** `p0` plus a slope on the centred rank, fitted on earlier weeks with a ridge of 10.
- **Tests:** (a) high-minus-low bucket residual; (b) slope of residual on rank; (c) and (d) change in Brier score from `p1` and from `pl`. All standard errors are clustered by week.
- **Units:** "points" are percentage points of hit rate. ΔBrier is in units of 10⁻⁴; negative is better.

This baseline is a band rate, not the production model and not a price. With no Kalshi NFL quote history, nothing here is measured against the mid.

---

## 5. Results

### 5.1 The new classes: hit rate, calibration, Brier [M]

Test seasons 2022–2026, 2,196 legs per class.

| Class | Hit | Baseline | Brier | Hit by season 2022 / 23 / 24 / 25 / 26 |
|---|---:|---:|---:|---|
| `cmp_f60` | 92.9% | 92.1% | 0.0661 | 92.5 / 93.1 / 93.3 / 92.6 / 93.0 |
| `cmp_f70` | 86.2% | 86.4% | 0.1187 | 87.4 / 86.2 / 86.9 / 84.7 / 86.0 |
| `cmp_f80` | 76.8% | 76.8% | 0.1782 | 78.4 / 77.9 / 75.9 / 74.7 / 77.4 |
| `cmp_c130` | 85.0% | 85.2% | 0.1278 | 86.5 / 85.0 / 84.1 / 85.6 / 83.3 |
| `cmp_c145` | 93.7% | 93.5% | 0.0593 | 94.7 / 94.0 / 93.8 / 93.7 / 91.9 |
| `att_f60` | 94.0% | 94.2% | 0.0561 | 94.5 / 95.1 / 92.3 / 93.0 / 95.7 |
| `att_f70` | 88.1% | 88.1% | 0.1052 | 89.4 / 88.2 / 87.1 / 86.9 / 88.9 |
| `att_f80` | 78.4% | 78.4% | 0.1694 | 80.1 / 79.5 / 77.4 / 78.4 / 76.3 |
| `att_c130` | 87.8% | 88.1% | 0.1076 | 89.4 / 88.6 / 87.5 / 87.8 / 84.9 |
| `att_c145` | 95.0% | 95.0% | 0.0476 | 95.8 / 96.2 / 94.8 / 93.9 / 94.1 |
| `py_f50` | 93.9% | 93.6% | 0.0570 | 94.5 / 92.4 / 94.8 / 93.5 / 94.6 |
| `py_f60` | 88.9% | 89.1% | 0.0985 | 91.6 / 87.7 / 88.4 / 87.8 / 89.2 |
| `py_f70` | 81.2% | 81.4% | 0.1526 | 82.1 / 81.7 / 81.5 / 79.1 / 81.9 |
| `py_c150` | 93.7% | 93.9% | 0.0589 | 93.6 / 94.0 / 93.8 / 94.3 / 92.7 |
| `py_c170` | 98.0% | 98.0% | 0.0192 | 97.8 / 98.4 / 98.1 / 97.6 / 98.4 |
| `int_no2` | 84.5% | 83.9% | 0.1314 | 83.4 / 83.9 / 84.5 / 85.8 / 84.6 |
| `int_no3` | 96.4% | 96.4% | 0.0348 | 96.0 / 95.5 / 96.3 / 96.7 / 97.6 |
| `int_yes1` | 49.0% | 49.4% | 0.2506 | 47.0 / 51.6 / 46.5 / 49.0 / 51.2 |
| `sk_no4` | 78.9% | 80.1% | 0.1632 | 78.6 / 77.0 / 78.7 / 80.4 / 80.1 |
| `sk_no5` | 89.3% | 90.0% | 0.0940 | 89.0 / 89.3 / 90.3 / 88.0 / 90.3 |
| `sk_no6` | 95.4% | 95.9% | 0.0439 | 95.1 / 95.1 / 95.3 / 95.2 / 96.2 |
| `sk_yes1` | 85.7% | 86.6% | 0.1211 | 86.3 / 87.3 / 84.5 / 83.9 / 87.1 |

Two things to note:

- The band baseline is well calibrated in every class (largest gap 1.2 points), so it is a fair yardstick for an add-on test.
- **A quarterback's own interception history does not predict his interception legs.** NO 2+ interceptions hits 84.3%, 84.8% and 84.4% for the low, middle and high prior-rate thirds. NO 3+ hits 96.5%, 96.0%, 96.6%. Sack history is the opposite: NO 5+ sacks hits 95.5%, 91.4% and 85.6% for low, middle and high sack-rate quarterbacks [M].

### 5.2 Blitz stand-in on each 90%+ class [M]

Residual = hit rate minus baseline, in points. The slope is the change in hit rate from the least to the most blitz-heavy rank.

| Class | Low | Middle | High | High − low (z) | Slope (z) | ΔBrier bucket (t) | ΔBrier linear (t) |
|---|---:|---:|---:|---|---|---|---|
| `cmp_f60` | +0.7 | +1.1 | +0.7 | 0.0 ± 1.2 (0.0) | +0.8 ± 1.7 (0.5) | +1.4 ± 0.9 (1.6) | +0.6 ± 0.2 (2.5) |
| `att_f60` | −0.2 | −0.6 | +0.3 | +0.6 ± 1.1 (0.5) | +1.2 ± 1.5 (0.8) | +1.3 ± 0.7 (1.8) | +0.6 ± 0.3 (1.7) |
| `py_f50` | 0.0 | +1.1 | −0.2 | −0.3 ± 1.2 (−0.2) | +0.4 ± 1.7 (0.2) | +1.0 ± 0.4 (2.4) | +0.4 ± 0.2 (2.0) |
| `cmp_c145` | +1.5 | −1.0 | −0.1 | −1.6 ± 1.2 (−1.3) | −1.9 ± 1.6 (−1.2) | +0.2 ± 0.8 (0.2) | +0.3 ± 0.2 (1.3) |
| `att_c145` | +0.3 | +0.2 | −0.5 | −0.8 ± 1.0 (−0.7) | −1.3 ± 1.4 (−0.9) | +1.0 ± 0.6 (1.7) | +0.5 ± 0.4 (1.1) |
| `py_c150` | −0.4 | −0.2 | +0.2 | +0.7 ± 1.2 (0.6) | +0.5 ± 1.5 (0.3) | +1.1 ± 0.9 (1.3) | +0.3 ± 0.3 (1.0) |
| `py_c170` | +0.2 | +0.3 | −0.2 | −0.4 ± 0.7 (−0.6) | −0.8 ± 1.0 (−0.8) | +0.3 ± 0.1 (2.2) | +0.1 ± 0.1 (1.6) |
| `int_no3` | +0.6 | −0.6 | 0.0 | −0.6 ± 0.9 (−0.7) | −1.3 ± 1.3 (−1.0) | +1.1 ± 0.9 (1.2) | +0.6 ± 0.3 (1.8) |
| `sk_no6` | −0.4 | −0.4 | −0.7 | −0.2 ± 1.1 (−0.2) | −1.4 ± 1.4 (−1.0) | +1.0 ± 1.2 (0.8) | +0.5 ± 0.4 (1.3) |

No 90%+ class shows a blitz gap above 1.3 standard errors. Every ΔBrier is positive, meaning the correction made the forecast worse.

A note on those positive ΔBrier values: a shift that learns nothing still adds the variance of its own estimate to the Brier score, with a small standard error. "Worse at 2 standard errors" is that cost, not a reversed effect.

### 5.3 Pooled 90%+ legs by bucket and by season [M]

| Group | Legs | Baseline | Low blitz | Middle | High blitz | High − low |
|---|---:|---:|---|---|---|---|
| YES floors (`cmp_f60`, `att_f60`, `py_f50`) | 6,588 | 93.3% | 93.5% (2,280) | 93.9% (2,070) | 93.6% (2,238) | +0.1 ± 1.0 |
| NO ceilings (`cmp_c145`, `att_c145`, `py_c150`, `py_c170`, `int_no3`) | 10,980 | 95.3% | 95.8% (3,800) | 95.1% (3,450) | 95.2% (3,730) | −0.5 ± 0.7 |
| Sack rungs (`sk_no6`, `sk_no5` where rated 90%+) | 3,350 | 94.9% | 95.2% (1,163) | 94.3% (1,055) | 93.8% (1,132) | −1.5 ± 1.1 |

The same groups by pressure rank: floors 93.7% / 94.3% / 92.8% (−0.9 ± 1.0); ceilings 95.1% / 95.4% / 95.7% (+0.6 ± 0.7); sack rungs 96.1% / 93.5% / 93.6% (−2.4 ± 1.0, z −2.4).

The "double-high" cell (high blitz and high pressure) does not mark weak legs: floors 93.0% (972 legs) against 93.7% for the rest; ceilings 95.4% (1,620) against 95.4%.

High-minus-low blitz gap by season, in points:

| Group | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| YES floors | +1.7 ± 1.7 | −1.4 ± 2.4 | +1.8 ± 2.1 | −0.1 ± 2.4 | −1.8 ± 2.4 |
| NO ceilings | +0.8 ± 1.5 | +0.3 ± 1.3 | −0.8 ± 1.4 | −2.9 ± 1.6 | +0.1 ± 1.3 |

The sign flips from season to season. The 2026 column is the season CLA-316's real-charting work could not see; it shows nothing either.

The 95% interval on the pooled floor gap is about −1.9 to +2.1 points. So this panel rules out a blitz effect on quarterback floors larger than about 2 points on the stand-in.

### 5.4 Full tally and multiple testing [M]

| Block | Tests | Result |
|---|---:|---|
| Bucket contrasts (22 classes × 4 measures) | 88 | 11 at 2+ standard errors: blitz 2, pressure 3, sack rate 3, interception rate 3 |
| Bucket-shift Brier | 88 | **0 better** at 2 standard errors, 20 worse. Mean ΔBrier +1.5 |
| Rank slopes | 88 | 15 at 2+ standard errors (blitz 3, pressure 5, sack rate 4, interception rate 3); 3 at 3+ |
| Linear-offset Brier | 88 | **0 better** at 2 standard errors, 8 worse |
| Pooled 90%+ cells | 9 | 1 at 2+ (pressure on sack rungs) |
| Tail-total slopes | 8 | 0 at 2+ |
| **Total** | **369** | Family-wise bar ≈ 3.8 standard errors. **No survivor** |

The 22 classes share the same 2,196 quarterback games, so these tests are strongly correlated and the counts overstate the number of independent looks.

The blitz stand-in's own hits, all on mid-band legs:

- `att_f80` (78% leg): +4.6 ± 1.8 by bucket, slope +6.7 ± 2.5 (z 2.7). Walk-forward ΔBrier −0.4 ± 1.7. No gain.
- `cmp_c130` (85% leg): slope −4.9 ± 2.5 (z −2.0). ΔBrier −1.1 ± 1.7. No gain.
- `sk_no4` (80% leg): −5.5 ± 2.0, slope −8.0 ± 2.7 (z −3.0). This is the stand-in acting as a pressure measure, which is what it is built from.

Across the whole family (CLA-131, 221, 316, 595 and this pass) more than 900 tests are now logged with no promoted result.

### 5.5 Positive control and non-blitz leads [M]

The harness does detect real effects. They belong to the control measures, not to blitz, and none clears the bar.

| Lead | Evidence | Walk-forward ΔBrier | Status |
|---|---|---|---|
| **Control: pressure rank → sacks taken.** | `sk_no4` slope −9.9 ± 3.0 (z −3.4); `sk_no5` −5.3 ± 2.3; `sk_no6` −2.8 ± 1.4 | −5.2 ± 5.0, −0.9 ± 2.9, −0.1 ± 0.9 | Real mechanism, no Kalshi market. Matches CLA-130's finding from the other side |
| **L1: defence interception rate → interception legs.** | `int_no2`: +2.3 / +2.8 / −3.3 by bucket, gap −5.6 ± 2.0 (z −2.8); `int_yes1` slope +7.0 ± 2.8 (z 2.5) | −2.7 ± 4.1 | Log only. Does not reach the 90% leg: `int_no3` gap −1.2 ± 1.0 |
| **L2: sack-heavy defence → completions NO ceiling.** | `cmp_c130` gap +5.2 ± 1.8 (z 2.9), slope +6.8 ± 2.2 (z 3.1) | −2.2 ± 1.3 (t −1.7) | Log only. At the 90% rung `cmp_c145` the gap is +1.8 ± 1.2 |
| **L4: pressure rank → passing-yards floors.** | Gap −1.4, −2.3, −4.1 ± 2.0 at the 50%, 60%, 70% rungs | +0.9, +0.5, 0.0 (none better) | Log only. Same direction as CLA-131's pressure lead |

The control also shows the test's weak point. A slope of 3.4 standard errors produced a walk-forward Brier gain of only 1 standard error. So the Brier test here can miss a moderate real effect; the slope and bucket tests carry the power.

None of these leads should get a forward test now. To confirm a 5-point gap on an 85% leg at t = 3 needs roughly 900 legs per bucket, which is about six seasons of quarterback games [A].

### 5.6 Tail-total boosters [M]

899 games in 2022–2026 where both expected starters qualified. The index is the mean of the two defences' ranks. Legs are set against the closing total.

| Leg | Hit | Baseline | Low / middle / high blitz index | Blitz slope (z) | Pressure slope (z) |
|---|---:|---:|---|---|---|
| NO Over (close + 10.5) | 76.3% | 76.8% | 76.9 / 76.3 / 75.8 | +2.0 ± 7.6 (0.3) | +1.4 ± 6.6 (0.2) |
| NO Over (close + 14.5) | 83.8% | 85.1% | 84.2 / 81.6 / 85.4 | +5.1 ± 6.2 (0.8) | −3.6 ± 5.5 (−0.6) |
| YES Over (close − 10.5) | 80.8% | 80.1% | 78.8 / 83.2 / 80.1 | +0.6 ± 6.2 (0.1) | −0.9 ± 6.5 (−0.2) |
| YES Over (close − 14.5) | 89.2% | 88.2% | 86.8 / 91.4 / 89.1 | +1.5 ± 5.4 (0.3) | +4.7 ± 5.2 (0.9) |

Blitz and pressure are not tail-total filters. This agrees with CLA-131 and CLA-595.

### 5.7 Same-quarterback dependence [M]

This is the most practical result in the pass. 2,196 quarterback games.

| Pair (same quarterback, same game) | Correlation | Both miss: observed vs independent |
|---|---:|---|
| Completions floor × yards floor | 0.70 | 103 vs 9.4 |
| Attempts floor × yards floor | 0.62 | 85 vs 7.9 |
| Completions floor × attempts floor | 0.71 | 104 vs 9.3 |
| Completions NO ceiling × yards NO ceiling | 0.42 | 63 vs 8.7 |
| Attempts NO ceiling × completions NO ceiling | 0.58 | 74 vs 7.0 |
| NO 3+ interceptions × yards floor | −0.02 | 3 vs 4.8 |
| NO 3+ interceptions × completions floor | −0.02 | 4 vs 5.6 |
| NO 6+ sacks × yards floor | 0.00 | 6 vs 6.2 |
| NO 3+ interceptions × NO 6+ sacks | 0.00 | 4 vs 3.7 |

A quarterback's volume floors are one bet. When one misses, the others almost always miss with it, usually because he left the game or the offence collapsed. That is the same-quarterback cluster failure CLA-410 found on real tickets.

The interception ceiling is independent of all of it.

### 5.8 Placed legs in the new classes [M]

Five unique legs were placed before the holdout. All five hit. This is an audit note, not a test.

| Leg | Side | Ask | Result |
|---|---|---|---|
| T. Lawrence completions 15+ (Dec 14) | YES | not recorded | hit |
| T. Lawrence 3+ interceptions (Dec 14) | NO | not recorded | hit |
| M. Rudolph 3+ interceptions (Dec 14) | NO | not recorded | hit |
| M. Stafford completions 25+ (Dec 25) | NO | 0.85 | hit |
| S. Darnold completions 14+ (Dec 25, two tickets) | YES | 0.89 | hit |

The two YES completions legs are not `*PROT` legs, because no protected completions series exists. They were placed before the December 27 runbook. Under today's rule the pre-bet audit should block them.

---

## 6. Why the result is null: mechanism and power

**Mechanism [C CLA-316, real charting; A for the arithmetic].** Per dropback, a blitz lowers completion rate from 66.2% to 61.2%, raises sack rate from 6.1% to 7.9%, and leaves interception rate flat (2.16% against 2.27%) and yards per dropback nearly flat (6.40 against 6.19).

A defence that blitzes 10 points more than average adds about 3.8 blitzed dropbacks in a 38-dropback game. That is:

- about −0.17 completions,
- about +0.07 sacks,
- about −0.004 interceptions.

A completions floor at 60% of the mean sits about 9 completions below it. Assuming a game-to-game spread of about 6 completions, a 0.17 shift moves a 93% floor by roughly 0.4 points. The interception shift is zero for practical purposes.

So even with perfect charting, the largest effect this mechanism can have on a 90%+ quarterback leg is under half a point. No sample on disk can see that, and it would not change a leg decision if it could.

**Power [M, A].** Slope standard errors on 90%+ classes are 1.0 to 1.7 points. A slope of about 4.5 points across the rank range would be found 80% of the time. The stand-in's 0.29 correlation with the real rate shrinks any real effect further, so on its own this panel could miss a real slope of 10 points or more on the true blitz rate. The verdict rests on three things together: this null, CLA-316's null on real charting, and the mechanism arithmetic.

---

## 7. What this means for each leg type

| Leg type | Finding | Action [P] |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | Blitz gap on quarterback floors +0.1 ± 1.0. Only passing yards (and TDs, interceptions) have a protected series | No change. Keep the 96c+ rule for `*PROT` YES [C CLA-276/296]. Blitz fields stay log-only |
| **Completions and attempts YES floors** | 92.9% and 94.0% at the 60% rung, well calibrated. **No `*PROT` series exists** | Not eligible for live tickets. Add a pre-bet audit check that blocks non-PROT YES on `KXNFLPASSCOMP` and `KXNFLPASSATT` |
| **NO ceilings** | Completions 145%: 93.7%. Attempts 145%: 95.0%. Yards 170%: 98.0%. NO 3+ interceptions: 96.4%. Blitz gap −0.5 ± 0.7 | No blitz filter. NO 3+ interceptions is a paper-test candidate (below). The others add nothing the yards ceiling does not already give, and they correlate 0.42–0.58 with it |
| **Right-tail breakouts** | Not re-run. CLA-131 found 300+ yards flat across blitz buckets. Here the yards NO ceilings at 150% and 170% are flat too | No change |
| **Tail-total and spread boosters** | All eight slopes under 0.9 standard errors | Do not use blitz or pressure as a booster filter |
| **Dabble 16-leg slips** | The Dabble builder takes no NFL legs today [C CLA-221]. Sacks-taken rungs respond to the quarterback's own sack rate (95.5% / 91.4% / 85.6% on under 5) far more than to any defence measure | No change. Slips stay at exactly 16 legs. If NFL enters Dabble later, rank sack legs by the quarterback's sack rate first |
| **Combo multiplier efficiency** | A quarterback's yards, completions and attempts floors are one bet (correlation 0.62–0.71) | Count them as one leg for exposure. One volume leg per quarterback per ticket. I cannot say how RFQ makers price the stack; research workers may not send RFQs [C GB-145] |
| **Pre-bet and post-mortem audit** | Blitz explains no miss. The cluster does | Log `qb_volume_cluster`; flag any ticket holding two volume legs behind one quarterback. In post-mortems, attribute those double misses to the cluster, not to the matchup |

**Paper-test candidate: NO 3+ interceptions [P].** It hit 96.4% over 2,196 quarterback games, between 95.5% and 97.6% in every season, did not depend on the quarterback's own history, did not respond to any of the four defence measures (largest gap −1.2 ± 1.0), and is independent of his volume legs. It is a player NO ceiling, so the standing caution on those applies in full: paper-test on single contracts first, and only at an ask that leaves room under 96%. I have no price history for it, so I cannot say whether it is ever offered below that. If a safer rung is at its exposure cap, switch to a different quarterback; never move to NO 2+ (84.5%).

---

## 8. Specification

### 8.1 Thresholds (none fitted to outcomes)

| Item | Value | Source |
|---|---|---|
| Defence window | 16 games (blitz stand-in, interception rate), 8 games (pressure, sacks); current and previous season; minimum 4 | Fixed, as in CLA-131 |
| Shrinkage | 150 pseudo-dropbacks; 300 pseudo-attempts | Fixed |
| League rates | 2020–2021, never refitted | Fixed |
| Buckets | Weekly rank < 1/3, 1/3–2/3, ≥ 2/3 | Fixed |
| Quarterback window | Last 8 games as main passer with 15+ attempts; minimum 4 | Fixed |
| Volume cluster | Game + offence | CLA-316 rule |
| Probability shift | **0.0 for every blitz and pressure field** | This report |

### 8.2 Pseudocode [P]

```
for each NFL game G before kickoff:
    for each offence T in G:
        D   = opposing defence
        QB  = main passer of T's previous game        # expected starter
        H_D = D's earlier games, this season and last
        if |last 8 of H_D| < 4: tier = NO_HISTORY; continue
        bz16 = (DB QB hits in last 16 + 150*lam_db)  / (dropbacks faced + 150)
        pr   = (QB hits in last 8     + 150*lam_hit) / (dropbacks faced + 150)
        ds   = (sacks in last 8       + 150*lam_sk)  / (dropbacks faced + 150)
        di   = (INTs in last 16       + 300*lam_int) / (attempts faced + 300)
    rank bz16, pr, ds, di across the week's defences -> 0..1; bucket lo / mid / hi

    for each leg L behind T:
        L.p_used  = L.p_leg                 # never changed by this feature
        L.context = {blitz_bucket, pressure_bucket, def_sack_rank, def_int_rank}
        if L is a QB yards, completions or attempts leg:
            L.cluster = (G, T)              # one volume leg per cluster per ticket
        if L.side == YES and L is a player prop and series is not *PROT:
            audit.BLOCK("YES player prop without Protected Picks")
```

### 8.3 Shadow-output schema `cla897.nfl05.qbresp.v1` [P]

One row per expected starter per game. Suggested path if Blaine approves a logger: `research/shadow/nfl05_qbresp/<slate_date>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `built_at` | string | Version and build time (PT) |
| `game_id`, `gameday`, `offence`, `defence` | string | Join keys |
| `qb_id`, `qb_name` | string | Expected starter |
| `blitz_twin_rank`, `blitz_bucket` | float, string | Stand-in rank and bucket |
| `pressure_rank`, `pressure_bucket` | float, string | Pressure rank and bucket |
| `def_sack_rank`, `def_int_rank` | float | Control ranks |
| `qb_cmp8`, `qb_att8`, `qb_py8` | float | Last-8 means |
| `qb_int_rate`, `qb_sack_rate` | float | Shrunk prior rates |
| `qb_volume_cluster` | string | Game + offence; one volume leg per ticket |
| `lead_tags` | list | `L1_DEF_INT_HI`, `L2_DEF_SACK_HI`, `L4_PRESSURE_HI`. Labels only |
| `source_tier`, `charting` | string | `BOX_TWIN`, `NO_CHARTING` |
| `outcome_sealed`, `outcome` | bool, object | Outcome is null for game days from Dec 27, 2026 |
| `p_shift`, `action`, `promoted`, `stake_change_usd` | 0.0, `NONE`, false, 0.0 | Fixed. The row is inert |

The prototype `cla897_qb_response_shadow.py` builds these rows from the weekly files. **It has never been executed.** Its first job is to reproduce the 2,971 rows of `s3_feat.jsonl`.

---

## 9. Promotion criteria

**For the blitz family: none. It is closed.** I would reopen it only if both of these become true:

1. Real 2026 charting is on disk inside the repository, with an as-of build.
2. Kalshi NFL prop mids have been logged before kickoff for at least six slates.

Then run one pre-registered test and nothing else: pooled 90%+ quarterback floors, high against low blitz third, hit rate minus mid, clustered by game. It promotes only with a forward t-statistic of 3.0 or more, at least 400 legs per bucket, the same sign in three of four months, a single-contract paper test, an entry in the multiple-testing ledger, and Blaine's sign-off. The December 27+ holdout stays sealed for the final check. Given §6, I do not expect this to be worth running.

**For leads L1, L2, L4: log only.** No forward test is scheduled, because the required sample is about six seasons (§5.5).

**For the NO 3+ interceptions candidate:** single-contract paper test first. It graduates only on the standing bar: hit rate above mean ask with a forward t of 3.0 or more, and Blaine's approval. At a 96% hit rate, a 2-point edge needs about 860 paper legs to reach t = 3 [A], which is roughly a season and a half of starts. A wider edge needs fewer; a 1-point edge is not provable in any useful time.

**For the two audit checks** (non-PROT YES block on completions and attempts; one volume leg per quarterback): these are compliance and exposure checks, not model changes. They still need Blaine's yes before anything is wired in.

---

## 10. Five-axis check

1. **Horizontal.** Other sports: no blitz charting exists and CLA-502 tested the analogues. Other periods: the weekly file has no half splits; CLA-595 covered halftime. Formats: Kalshi `*PROT`, NO ceilings and tail totals tested here; Dabble takes no NFL legs.
2. **Vertical.** Data: stand-in only, real charting gone. Calibration: 176 walk-forward tests, none better. RFQ pricing: untestable without quotes. Audit: two checks proposed.
3. **Mirror.** Low-blitz defences are not safer (floors 93.5% against 93.6%). NO ceilings were tested as the inverse of floors: flat.
4. **Second-order.** Books build prop lines from volume projections that already include opponent pass-rush strength. With no quote history I cannot measure how Kalshi makers treat it.
5. **Automation.** The shadow row costs nothing to produce from the weekly file. Nothing in it should feed a decision.

---

## 11. Limits

1. The blitz measure is a box-score stand-in with a 0.29 correlation to the real rate [C]. Real charting was not run on the new classes and is no longer on disk.
2. The baseline is a band rate, not the production model and not a market price.
3. Rungs are multiples of each quarterback's own mean, not Kalshi strikes.
4. The 22 classes share the same games, so the tests are correlated.
5. The walk-forward Brier test has low power for moderate effects (§5.5).
6. The panel covers quarterbacks with at least four recent starts who started the previous game. Week-one debuts and returning starters are outside it.
7. The two December 26 games are in no weekly file on disk. The newest backfill is the December 26, 10:28 AM PT one, whose last game day is December 25 [M].
8. Python did not run. All numbers are from `jq`; the Python port is untested.

---

## 12. Files

All in `research/claude_architect/reports/CLA-897_scripts/`:

- `README.md`: every program as run, file layouts and traps.
- `s1_rows.jsonl`, `s2_tg.jsonl`, `s3_feat.jsonl`, `s4_legs.jsonl`, `s4b_legs.jsonl`: the rebuilt panel.
- `r0_classes.jsonl` to `r5_tails.jsonl`: result tables.
- `multiple_testing_ledger.jsonl`: 369 tests, 0 survivors.
- `cla897_qb_response_shadow.py`: unexecuted Python port of the feature build and shadow row.
