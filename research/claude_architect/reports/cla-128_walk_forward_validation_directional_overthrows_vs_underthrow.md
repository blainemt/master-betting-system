# CLA-128 — Walk-Forward Validation: Directional Overthrows vs Underthrows (catalog item NFL-02)

Claude Architect, Worker 8. Written December 26, 2026 (PT). Research only: no production code, database, order or RFQ was touched.

Reference input: `research/discovery/niche_micro_stats_catalog.md` (row NFL-02). Sport in scope: NFL only (the feature does not exist for the other five core sports). Data state: nflverse weekly player files 2020 through week 16 of 2026.

---

## 1. Verdict

**REJECT for promotion. Nothing in this brief should change a leg probability, a gate, a veto, a Dabble slip or a stake ($0 stake impact).**

1. **The feature itself cannot be validated.** No file on disk records whether an inaccurate pass missed long/high or short/low. I checked the PFF passing export, the nflverse weekly files, the ESPN play text and every file in `research/` and `data/` that contains the words. The only occurrences are recap prose and player-news notes (§2.1). A walk-forward test of the charted split is therefore impossible today, and by the catalog's own rule 4 an untested feature cannot be promoted.
2. **The closest on-disk stand-ins were tested and do not help 90%+ legs.** I built six depth-of-miss and interception proxies from data available before each game (§2.2) and ran a season-by-season walk-forward on 65,467 test legs in 22 leg classes, 2022–2026 (§4).
   - Pooled Brier score: baseline 0.07950; with the proxies 0.07951 to 0.07958. Every proxy is slightly worse.
   - Legs predicted at 90%+: baseline 48,507 legs, predicted 94.92%, hit 94.93%. With the pre-registered direction index: 49,164 legs, predicted 94.92%, hit 94.84%.
   - YES floors (18,345 legs): legs the proxy models marked up hit no more often than legs they marked down. Differences run from −0.48 to +0.28 points, all intervals span zero (about ±1.3 points).
   - NO ceilings (38,852 legs): same result, −0.77 to +0.10 points, intervals about ±1.0 point.
   - Tail-total and alt-spread boosters (15,405 legs in 1,027 games): 15 of 16 proxy tests raised Brier, three of them significantly; the sixteenth was flat (−0.00001).
   - The pooled and family passes cover five proxies (`gap`, `dir`, `lost`, `skew`, `intr`). The sixth, `mdep`, was scored per class only; it had the worst average there.
3. **Multiplicity ledger.** Of 132 proxy-by-class tests, Brier improved in 15, improved significantly in 1, and worsened significantly in 11. Beyond the non-directional inaccuracy control (the CLA-127 feature), none of the 132 improved significantly and 40 worsened significantly.
4. **One small, real-looking effect, on a leg that is not a 90% leg.** Receivers whose expected quarterback has a large gap between the depth of his misses and the depth of his completions catch a 20+ yard pass less often: 50.6% in the lowest third against 43.4% in the highest third, same sign in all five test seasons. After controlling for the receiver's own 20+ history and the quarterback's own 20+ completion rate, a three-parameter adjustment still lowers Brier by 0.00032 (interval 0.00007 to 0.00057 lower, five of five seasons). That is 0.13% of the baseline Brier on a 47% event. It is worth logging in shadow for right-tail receiving work; it is not a floor, ceiling or booster signal.
5. **Do not build the directional scraper this season.** The quarterback in the catalog example has 88 attempts in 2026; a direction split of his roughly 27 inaccurate passes has a sampling error near ±10 points. Section 5 gives the conditions under which the scraper becomes worth its cost before the 2027 season.

What I did not verify: the charted directional split itself (absent), PFF's per-player web pages (no web access in this runner), and anything in the play-by-play archive (`play_by_play_2026.csv.gz` cannot be opened here; the catalog already records that it carries no direction field).

---

## 2. What could and could not be tested

### 2.1 Inventory of direction information on disk

| Source | Checked | Direction of miss? |
|---|---|---|
| `data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv` | All 44 columns | No. `accuracy_percent`, `aimed_passes`, `thrown_aways`, `bats`, `hit_as_threw`, `avg_depth_of_target`, `turnover_worthy_plays` only. Single snapshot dated December 26, so unusable for earlier games in any case. |
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | 150 columns | No. Air yards on all attempts, yards after catch, CPOE, interceptions, counts of 10+/16+/20+/40+ yard passes. |
| ESPN summaries with play text (`data/raw/grading/espn_nfl_*.json`, 80 games, weeks 7–16 of 2026) | Play text parsed | Target depth (`short`/`deep`) and side (`left`/`middle`/`right`) on every pass, including incompletions and interceptions. Not the direction of the miss. |
| Recap prose and player-news notes | `grep` for overthr/underthr across `research/`, `data/`, `models/`, `scripts/` | 29 files, all free text: seven ESPN game recaps (three NFL, four college), six NFL injury-feed snapshots, eleven Dabble builder copies of those injury notes, one game-lines capture, three research documents and the queue file. A handful of anecdotes, not a dataset. |
| `play_by_play_2026.csv.gz`, FTN charting, PFR advanced, NGS | Not readable here / not on disk | The catalog audit found no directional field in any of them. |

Conclusion: the catalog label **NEEDS SCRAPER** is correct. Nothing below should be read as a test of charted direction.

### 2.2 Proxies built from data on disk

The reason direction could matter for props is that misses differ by where they happen: a long miss on a deep ball costs an explosive completion; a short miss is more often intercepted. Both mechanisms leave traces in the weekly file, so I tested those traces. For each team-game, the expected starter is the primary passer of the team's previous game. Features use that quarterback's last 10 games with 10+ attempts, strictly before the game, same or previous season, minimum 150 attempts.

Let `A` attempts, `C` completions, `P` intended air yards on all attempts, `CA` completed air yards (`passing_yards − passing_yards_after_catch`), `I` interceptions, summed over the window.

| Name | Definition | Reads as |
|---|---|---|
| `adot` (control) | `P / A` | Average target depth |
| `cdep` | `CA / C` | Average depth of completions |
| `mdep` | `(P − CA + 30·11.374) / (A − C + 30)` | Average depth of non-completions, shrunk toward the 2020 league mean of 11.37 yards |
| `gap` | `mdep − cdep` | How much deeper the misses are than the completions |
| `skew` | `mdep / adot` | Miss depth relative to the quarterback's own target depth |
| `lost` | `(P − CA) / A` | Air yards thrown but not completed, per attempt |
| `intr` | `(I + 3.6) / (A + 150)` | Interception rate, shrunk to 2.4% |
| `dir` (pre-registered index) | `z(skew) − z(intr)`, with means and SDs fixed from 2020–2021 (skew 1.4616 / 0.1165; intr 0.02234 / 0.005624) | Positive: misses long, rarely intercepted. Negative: misses short, often intercepted. |
| `inacc` (control) | `−Σ(CPOE·att) / (A + 150)` | Non-directional inaccuracy, the CLA-127 topic |

These are proxies for *where* the misses are, not for *which way* they miss. I did not infer direction from CPOE; CPOE appears only as a control.

Coverage: 3,182 team-games 2020–2026 have the features. The expected starter was the actual primary passer in 88.9% of them.

| Feature | P10 | P50 | P90 |
|---|---:|---:|---:|
| `adot` | 6.63 | 7.78 | 9.11 |
| `cdep` | 4.72 | 5.86 | 7.15 |
| `mdep` | 9.94 | 11.37 | 13.05 |
| `gap` | 3.75 | 5.56 | 7.32 |
| `skew` | 1.31 | 1.46 | 1.64 |
| `lost` | 3.10 | 3.95 | 4.99 |
| `intr` | 0.015 | 0.022 | 0.030 |
| `dir` | −1.86 | 0.10 | 1.99 |
| Incompletions in window | 81 | 111 | 134 |

### 2.3 Are the proxies measuring anything?

**Against play text.** In the 80 ESPN games, 157 quarterback-games joined to the weekly file. The weekly-derived miss depth correlates 0.73 with the share of that game's incompletions that the play text labels `deep` (149 quarterback-games with 5+ incompletions). `adot` against deep-target share: 0.81. `gap` against (deep share of incompletions − deep share of completions): 0.61. The proxies do track depth of miss.

**League context from the same play text** (5,130 attempts):

| Target depth | Attempts | Incomplete | Intercepted |
|---|---:|---:|---:|
| Short | 4,101 | 1,262 (30.8%) | 76 (1.9%) |
| Deep | 1,023 | 545 (53.3%) | 65 (6.4%) |

Deep throws are 20% of attempts, 30% of incompletions and 46% of interceptions.

**Stability.** Correlation between a quarterback's consecutive, non-overlapping 10-game blocks (258 block pairs, 59 quarterbacks):

| Trait | r | Trait | r |
|---|---:|---|---:|
| Yards per attempt | 0.42 | Incompletion rate | 0.34 |
| `mdep` | 0.39 | `skew` | 0.36 |
| `lost` | 0.38 | 20+ completions per attempt | 0.28 |
| `adot` | 0.38 | Interception rate | 0.07 |
| CPOE | 0.38 | | |
| `gap` | 0.37 | | |

Depth-of-miss is about as persistent as CPOE. Interception rate is close to noise over 10 games, so any "underthrows get picked" signal has to survive a channel with almost no memory.

**Overlap with existing features.** `mdep` and `lost` are mostly target depth (r = +0.75 and +0.77 with `adot`). `gap` is the cleanest: r = +0.13 with `adot`, +0.01 with `inacc`. `dir` is −0.44 with `adot` and −0.26 with `inacc`.

---

## 3. Walk-forward design

**Legs.** No priced history of NFL player props is on disk (the Kalshi panel has 164 unique passing-game legs, §4.8), so legs are rungs built from each player's own prior window, as in CLA-066:

- Quarterbacks (expected starter who did start, 10 prior starts of 15+ attempts): passing yards and completions at `floor` (window minimum), `floor2` (60% of the minimum), `ceil` (NO over the window maximum), `ceil2` (NO over 125% of the maximum); NO 2+ interceptions; NO 3+ interceptions; NO 2+ completions of 40+ yards; YES 1+ and YES 2+ completions of 20+ yards.
- Wide receivers and tight ends (10 prior games, 40+ targets): receptions and receiving yards at the same four rungs; YES 1+ reception of 20+ yards (a right-tail marker, about 47%).

**Folds.** Test seasons 2022, 2023, 2024, 2025, 2026. Everything used for a test season is fit on earlier seasons only: the class base rate, tercile cut points and tercile hit rates.

**Baseline.** The class's hit rate in earlier seasons, `(hits + 1) / (n + 2)`.

**Feature model.** Hit rate of the feature's tercile in earlier seasons, shrunk toward the baseline with weight 50. A second model tests value beyond non-directional inaccuracy: nine cells (inaccuracy tercile × feature tercile) against three (inaccuracy tercile).

**Metrics.** Hit rate by tercile, Brier difference, log-loss difference, top-minus-bottom tercile hit difference, each with an interval clustered on season-week (104 clusters). Tail-total legs are clustered on game.

**Leak guards.** History lookups require `t < game t` where `t = season·100 + week`; windows end at the previous game; the expected starter comes from the previous team game; the shrinkage mean uses 2020 only and the `dir` constants use 2020–2021 only, neither of which is a test season. The PFF snapshot was not used as a feature.

**Known conditioning.** Quarterback legs require the expected starter to have thrown a pass. Receiver legs keep games where the expected starter did not play.

Tooling: Python and DuckDB are refused in this runner, so all computation is single-line `jq` (programs in `CLA-128_scripts/README.md`). Parquet and gzip sources were not read.

---

## 4. Results

### 4.1 Calibration of 90%+ legs, pooled (65,467 test legs, 22 classes)

| Model | Brier | Log loss | Legs at 90%+ | Predicted | Hit | Legs at 95%+ | Predicted | Hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 0.07950 | 0.27591 | 48,507 | 94.92% | 94.93% | 22,145 | 97.88% | 97.86% |
| `gap` | 0.07951 | 0.27639 | 48,822 | 94.94% | 94.85% | 22,430 | 97.88% | 97.81% |
| `dir` | 0.07957 | 0.27651 | 49,164 | 94.92% | 94.84% | 23,264 | 97.79% | 97.66% |
| `lost` | 0.07955 | 0.27629 | 48,508 | 94.98% | 94.89% | 22,411 | 97.88% | 97.80% |
| `skew` | 0.07955 | 0.27636 | 48,999 | 94.93% | 94.86% | 22,145 | 97.92% | 97.86% |
| `intr` | 0.07958 | 0.27650 | 48,575 | 94.98% | 94.89% | 22,458 | 97.89% | 97.78% |
| `inacc` (control) | 0.07949 | 0.27619 | 48,259 | 95.01% | 94.96% | 22,389 | 97.89% | 97.83% |

Reliability by predicted-probability bucket:

| Bucket | Baseline n | pred | hit | `gap` n | pred | hit | `dir` n | pred | hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| under 85% | 12,441 | 64.8% | 64.5% | 11,570 | 63.2% | 63.0% | 11,345 | 62.8% | 62.8% |
| 85–90% | 4,519 | 88.5% | 88.3% | 5,075 | 87.9% | 88.1% | 4,958 | 87.6% | 86.9% |
| 90–93% | 18,092 | 91.8% | 91.7% | 18,208 | 91.7% | 91.8% | 16,929 | 91.6% | 91.7% |
| 93–96% | 8,270 | 93.9% | 94.1% | 8,522 | 94.1% | 93.6% | 10,261 | 94.0% | 93.5% |
| 96–98% | 10,954 | 97.0% | 97.0% | 10,417 | 97.0% | 97.0% | 10,724 | 97.1% | 97.1% |
| 98%+ | 11,191 | 98.7% | 98.7% | 11,675 | 98.8% | 98.6% | 11,250 | 98.8% | 98.6% |

The baseline is already calibrated to within 0.2 points in every bucket. The proxy models move legs between buckets and the moved legs do not hit at the new bucket's rate (93–96% bucket: predicted 94.0–94.1%, hit 93.5–93.6%).

### 4.2 Does the proxy pick better floors or ceilings?

"Marked up" means the feature model put the leg at least 0.5 points above the baseline; "marked down" at least 0.5 points below. The last column is the difference in realized-minus-baseline hit rate between the two groups.

**YES floors** (passing yards, completions, receptions, receiving yards at `floor` and `floor2`, plus YES 1+ completion of 20+; 18,345 legs; base hit 91.27%; baseline Brier 0.07791)

| Feature | Brier | Marked up: n, hit (model said) | Marked down: n, hit (model said) | Up minus down, points |
|---|---:|---|---|---|
| `gap` | 0.07798 | 5,304, 91.04% (92.46%) | 5,204, 91.24% (90.83%) | +0.08 [−1.23, +1.40] |
| `dir` | 0.07800 | 6,478, 90.74% (92.10%) | 5,280, 90.28% (89.65%) | +0.28 [−0.99, +1.56] |
| `lost` | 0.07797 | 3,898, 90.79% (92.32%) | 3,626, 90.46% (90.18%) | +0.04 [−1.42, +1.50] |
| `skew` | 0.07801 | 6,331, 90.36% (91.79%) | 3,814, 90.46% (89.50%) | −0.48 [−1.84, +0.87] |
| `intr` | 0.07803 | 4,354, 89.78% (91.76%) | 5,044, 90.31% (89.95%) | −0.22 [−1.42, +0.97] |
| `inacc` (control) | 0.07798 | 6,095, 90.84% (92.18%) | 5,308, 89.68% (89.45%) | +0.60 [−0.57, +1.76] |

**NO ceilings** (`ceil`, `ceil2`, NO 2+/3+ interceptions, NO 2+ completions of 40+; 38,852 legs; base hit 94.76%; baseline Brier 0.04835)

| Feature | Brier | Marked up: n, hit (model said) | Marked down: n, hit (model said) | Up minus down, points |
|---|---:|---|---|---|
| `gap` | 0.04842 | 8,161, 93.51% (94.38%) | 4,826, 92.75% (90.93%) | −0.63 [−1.64, +0.37] |
| `dir` | 0.04840 | 7,034, 93.02% (93.72%) | 5,309, 91.81% (90.61%) | +0.04 [−0.84, +0.92] |
| `lost` | 0.04838 | 8,127, 92.25% (92.72%) | 6,263, 92.40% (91.13%) | +0.10 [−0.81, +1.01] |
| `skew` | 0.04840 | 7,987, 94.04% (94.59%) | 6,319, 92.96% (91.73%) | +0.06 [−0.84, +0.96] |
| `intr` | 0.04841 | 6,420, 92.52% (93.54%) | 5,010, 92.30% (90.70%) | −0.77 [−1.66, +0.11] |
| `inacc` (control) | 0.04836 | 4,390, 91.96% (92.81%) | 5,693, 92.08% (91.22%) | +0.33 [−0.87, +1.52] |

A floor the `gap` model marked up to 92.5% hit 91.0%; a floor it marked down to 90.8% hit 91.2%. The adjustments are noise. These pooled tests would have detected a 1.3-point effect on floors or a 1.0-point effect on ceilings.

### 4.3 Per-class results for the two headline proxies

T1/T2/T3 are test-season hit rates in the lowest, middle and highest third of the feature (cut points from earlier seasons). Differences are in points; Brier differences are feature minus baseline (negative is better), ×10⁻⁵.

**`gap` (depth of misses minus depth of completions)**

| Class | n | Hit | T1 | T2 | T3 | T3 − T1 | ΔBrier ×10⁻⁵ |
|---|---:|---:|---:|---:|---:|---|---|
| Pass yards floor | 1,644 | 87.4% | 87.6% | 87.9% | 86.5% | −1.1 [−4.6, +2.5] | +12 [−2, +26] |
| Pass yards floor2 | 464 | 96.6% | 96.9% | 94.7% | 97.8% | +0.9 [−2.7, +4.5] | +16 [−17, +49] |
| Pass yards NO ceil | 1,924 | 91.4% | 91.1% | 91.6% | 91.5% | +0.4 [−2.6, +3.5] | +13 [−1, +28] |
| Pass yards NO ceil2 | 1,924 | 98.8% | 99.4% | 97.5% | 99.2% | −0.2 [−1.0, +0.7] | +1 [−3, +6] |
| Completions floor | 1,874 | 89.8% | 90.2% | 89.7% | 89.4% | −0.9 [−3.8, +2.1] | +14 [−15, +42] |
| Completions floor2 | 997 | 98.5% | 98.3% | 99.0% | 98.3% | −0.0 [−2.0, +2.0] | +7 [0, +14] |
| Completions NO ceil | 1,924 | 92.0% | 91.8% | 91.2% | 92.9% | +1.0 [−2.1, +4.1] | +13 [−23, +49] |
| Completions NO ceil2 | 1,924 | 99.4% | 99.1% | 99.3% | 99.9% | +0.8 [−0.0, +1.5] | 0 [−1, +2] |
| NO 2+ interceptions | 1,924 | 84.8% | 84.6% | 85.3% | 84.5% | −0.1 [−4.1, +4.0] | +27 [−9, +63] |
| NO 3+ interceptions | 1,924 | 96.8% | 96.7% | 96.4% | 97.3% | +0.6 [−1.2, +2.4] | +1 [−4, +6] |
| NO 2+ passes of 40+ | 1,924 | 91.0% | 89.1% | 92.7% | 91.2% | +2.1 [−1.2, +5.4] | +14 [−19, +47] |
| YES 1+ pass of 20+ | 1,924 | 93.7% | 94.9% | 93.1% | 93.2% | −1.7 [−4.2, +0.8] | +17 [0, +33] |
| Receptions floor | 4,829 | 91.9% | 91.9% | 91.9% | 92.0% | +0.1 [−1.7, +1.8] | +9 [−3, +22] |
| Receptions floor2 | 2,220 | 97.2% | 97.6% | 97.3% | 96.5% | −1.1 [−2.6, +0.4] | +1 [−9, +10] |
| Receptions NO ceil | 6,346 | 94.3% | 94.5% | 94.2% | 94.1% | −0.3 [−1.6, +0.9] | +8 [+1, +15] |
| Receptions NO ceil2 | 6,346 | 98.5% | 98.5% | 98.6% | 98.6% | +0.1 [−0.6, +0.7] | +2 [0, +4] |
| Rec yards floor | 2,835 | 84.1% | 84.2% | 85.0% | 83.1% | −1.0 [−4.7, +2.7] | −1 [−23, +22] |
| Rec yards floor2 | 1,558 | 90.6% | 90.0% | 92.6% | 89.3% | −0.7 [−4.9, +3.5] | −8 [−33, +18] |
| Rec yards NO ceil | 6,346 | 92.0% | 92.9% | 91.4% | 91.7% | −1.2 [−2.7, +0.3] | +10 [+1, +18] |
| Rec yards NO ceil2 | 6,346 | 97.0% | 97.7% | 96.8% | 96.5% | −1.3 [−2.2, −0.3] | +1 [−3, +4] |
| YES 1+ reception of 20+ | 6,346 | 46.9% | 50.6% | 46.3% | 43.4% | −7.2 [−9.9, −4.6] | −68 [−106, −31] |

**`dir` (pre-registered direction index; high = misses long, rarely intercepted)**

| Class | n | T1 | T2 | T3 | T3 − T1 | ΔBrier ×10⁻⁵ |
|---|---:|---:|---:|---:|---|---|
| Pass yards floor | 1,644 | 87.5% | 84.5% | 89.7% | +2.2 [−1.2, +5.7] | −22 [−51, +8] |
| Pass yards floor2 | 464 | 95.3% | 97.7% | 97.1% | +1.8 [−2.4, +6.0] | +11 [−18, +40] |
| Pass yards NO ceil | 1,924 | 91.3% | 92.8% | 90.1% | −1.2 [−4.5, +2.1] | −5 [−36, +26] |
| Pass yards NO ceil2 | 1,924 | 98.9% | 98.7% | 98.7% | −0.2 [−1.5, +1.0] | +6 [+2, +11] |
| Completions floor | 1,874 | 90.1% | 87.6% | 91.3% | +1.2 [−2.3, +4.8] | +5 [−34, +45] |
| Completions floor2 | 997 | 98.3% | 98.1% | 99.3% | +1.0 [−0.6, +2.7] | +1 [−8, +10] |
| Completions NO ceil | 1,924 | 90.7% | 93.3% | 92.1% | +1.4 [−1.5, +4.2] | +4 [−34, +41] |
| NO 2+ interceptions | 1,924 | 85.3% | 84.5% | 84.5% | −0.7 [−4.6, +3.2] | +22 [−14, +57] |
| NO 3+ interceptions | 1,924 | 96.6% | 96.7% | 97.1% | +0.5 [−1.5, +2.5] | +4 [−4, +12] |
| NO 2+ passes of 40+ | 1,924 | 89.2% | 92.5% | 91.3% | +2.2 [−0.9, +5.3] | +34 [+7, +61] |
| Receptions floor | 4,829 | 92.1% | 92.1% | 91.6% | −0.5 [−2.4, +1.3] | +8 [−3, +18] |
| Receptions floor2 | 2,220 | 97.6% | 96.7% | 97.0% | −0.6 [−2.1, +0.9] | +8 [+2, +14] |
| Rec yards floor | 2,835 | 83.7% | 84.2% | 84.4% | +0.8 [−3.0, +4.5] | +27 [−1, +56] |
| Rec yards floor2 | 1,558 | 88.8% | 91.4% | 91.9% | +3.1 [−1.0, +7.2] | +22 [−27, +70] |
| Rec yards NO ceil | 6,346 | 92.7% | 92.4% | 91.0% | −1.6 [−3.1, −0.2] | +1 [−6, +7] |
| Rec yards NO ceil2 | 6,346 | 97.3% | 97.2% | 96.5% | −0.8 [−1.8, +0.2] | +1 [−1, +4] |
| YES 1+ reception of 20+ | 6,346 | 46.7% | 47.7% | 46.4% | −0.3 [−3.0, +2.4] | +10 [+1, +18] |

The best 90%-class result for `dir` is the passing-yards floor: Brier lower in five of five seasons, tercile gap +2.2 points. Both intervals include zero and the middle tercile is the worst of the three, which is not what a real monotone effect looks like. I would not act on it.

The interception proxy does not predict interception legs: NO 2+ interceptions hit 83.8% / 85.9% / 84.7% across `intr` terciles (difference +0.9 points, interval −3.0 to +4.8), consistent with its 0.07 block-to-block stability.

### 4.4 Multiplicity ledger

| Count | Proxies (6 × 22 = 132 tests) | Controls `adot`, `inacc` (44 tests) |
|---|---:|---:|
| Brier lower than baseline | 15 | 9 |
| Significantly lower | 1 (`gap` on 20+ receptions) | 0 |
| Significantly higher | 11 | 2 |
| Tercile hit difference excludes zero | 10 (5 of them on 20+ receptions) | 7 |
| Brier lower than the inaccuracy-tercile model | 10 | — |
| Significantly lower than it | 0 | — |
| Significantly higher than it | 40 | — |

About 6.6 of 132 intervals would exclude zero by chance. Outside the 20+ reception class, five tercile contrasts do, and two of those five (`lost` on receiving-yards `floor2`, −4.3 points; `lost` on receptions `floor2`, −1.9 points) are matched to the decimal by the `adot` control (−4.3 and −1.9), so they are target-depth effects.

Mean Brier change by proxy, all 22 classes: `mdep` +10.2, `intr` +9.6, `dir` +8.5, `skew` +7.4, `lost` +7.4, `gap` +6.4 (×10⁻⁵, all worse).

### 4.5 Extreme-tenth flags (veto-style)

Flag = feature in the top (or bottom) tenth of earlier seasons. 176 contrasts; 20 intervals exclude zero against about 9 expected by chance, and 6 of the 20 are 100% cells whose interval is not meaningful. The rest include opposite signs for the same quarterback profile (quarterback floors up, receiver floors down):

| Class | Flag | Flagged n, hit | Rest hit | Difference |
|---|---|---|---:|---|
| Pass yards floor | `lost` top tenth | 199, 91.0% | 86.9% | +4.1 [+0.0, +8.2] |
| Pass yards floor | `dir` top tenth | 192, 91.1% | 86.9% | +4.3 [−0.0, +8.6] |
| Completions floor | `dir` top tenth | 216, 93.5% | 89.3% | +4.3 [+0.6, +7.9] |
| Rec yards floor | `intr` top tenth | 343, 79.3% | 84.8% | −5.5 [−9.6, −1.3] |
| Rec yards floor2 | `mdep` top tenth | 127, 85.0% | 91.1% | −6.1 [−12.0, −0.2] |
| Receptions floor2 | `mdep` top tenth | 175, 93.7% | 97.5% | −3.7 [−7.2, −0.3] |
| NO 2+ passes of 40+ | `mdep` top tenth | 177, 85.9% | 91.5% | −5.6 [−10.6, −0.6] |

My reading: the top of the `dir` index is a list of low-interception quarterbacks (in December 2026, Kansas City, Denver and the Rams sit at or near the top tenth), so those rows are quarterback quality, which the market prices. The `mdep` rows are deep-throwing offences, whose receivers have more volatile yardage. Neither is direction of miss, and none was confirmed on a holdout. No veto is proposed.

### 4.6 Deep-threat receivers

If long misses matter, they should matter most for receivers targeted deep. Receiver target-depth tercile × quarterback `gap` tercile, test seasons:

| Class | Deep-receiver legs | `gap` T1 hit | `gap` T3 hit | T3 − T1 |
|---|---:|---:|---:|---|
| YES 1+ reception of 20+ | 2,187 | 58.4% | 50.0% | −8.4 [−12.4, −4.4] |
| Rec yards floor | 979 | 83.0% | 81.9% | −1.1 [−6.7, +4.4] |
| Rec yards floor2 | 574 | 88.8% | 86.6% | −2.2 [−8.1, +3.7] |
| Receptions floor | 1,707 | 90.5% | 92.2% | +1.7 [−1.3, +4.8] |
| Rec yards NO ceil | 2,187 | 93.1% | 91.6% | −1.5 [−3.9, +0.9] |

The 20+ reception effect is present for deep receivers and also for short-area receivers (42.4% to 35.5%), so it is not specific to deep threats. Floors do not move.

### 4.7 The one signal: 20+ yard receptions

Because the baseline in §4.3 is a constant, I re-tested this class against a stronger baseline: the receiver's own count of 20+ games in his window (four buckets) × the quarterback's own 20+ completion rate (terciles). Baseline Brier 0.24133 on 6,346 legs.

| Feature added | Residual T3 − T1, points | Additive 3-parameter model, ΔBrier ×10⁻⁵ | Seasons better |
|---|---|---|---:|
| `gap` | −4.6 [−7.2, −2.0]; by season −4.2, −5.4, −3.3, −3.7, −10.7 | −32 [−57, −7] | 5 of 5 |
| `mdep` | −4.8 [−7.7, −1.8] | −7 [−31, +17] | 2 of 5 |
| `lost` | −4.7 [−7.6, −1.9] | +4 [−28, +35] | 3 of 5 |
| `cdep` | +1.1 [−1.4, +3.5] | not run | — |
| `dir` | +1.5 [−1.1, +4.2] | +8 [−1, +18] | 1 of 5 |

Notes:

- The effect comes from the depth of the misses, not the depth of the completions (`cdep` is null).
- A 36-cell version of the same model made Brier worse (+71, interval +14 to +128), so the gain depends on keeping the adjustment to three numbers. In the last fold those were +1.9, −0.6 and −1.3 points.
- A 0.13% Brier gain on a 47% event is small. Kalshi lists receiving-yards rungs, not "a 20+ yard catch", so this is evidence about the right tail of receiving yards, not a tradable leg. It does not carry over to the receiving-yards NO ceilings in a usable way: those ceilings hit 1.2–1.3 points *less* often behind high-`gap` quarterbacks (§4.3), the opposite of what fewer long catches would suggest.

### 4.8 Tail-total and alt-spread boosters

Joined to `CLA-086_scripts/nfl_wf_legs.jsonl` (out-of-sample pooled as-of probabilities). 1,027 games in 2022–2026 have features for both expected starters. Game-level features: sum of `lost`, mean `gap`, mean `dir`, sum of `intr`, and the sum of `inacc` as control. Model: baseline probability plus the feature tercile's earlier-season residual, shrunk with weight 200. Intervals clustered on game.

| Family | Legs | Hit | Feature | ΔBrier ×10⁻⁵ | Residual T3 − T1, points |
|---|---:|---:|---|---|---|
| NO Over close +17/21/24/28 | 4,108 | 93.3% | sum `lost` | +23 [−9, +55] | +0.4 [−2.9, +3.6] |
| | | | mean `gap` | +6 [−30, +41] | +1.4 [−1.5, +4.3] |
| | | | mean `dir` | +22 [−12, +56] | −0.8 [−4.0, +2.5] |
| | | | sum `intr` | −1 [−37, +35] | +3.3 [+0.3, +6.3] |
| | | | sum `inacc` (control) | +3 [−30, +36] | +4.9 [+1.6, +8.2] |
| YES Over close −14/17/21 | 3,081 | 91.8% | sum `lost` | +15 [−10, +41] | +1.5 [−2.3, +5.2] |
| | | | mean `gap` | +9 [−23, +41] | +1.4 [−2.2, +5.0] |
| | | | mean `dir` | +29 [−16, +74] | +1.4 [−2.3, +5.0] |
| | | | sum `intr` | +41 [0, +81] | +0.6 [−3.0, +4.1] |
| | | | sum `inacc` (control) | −11 [−43, +22] | −1.2 [−5.1, +2.7] |
| NO favourite by spread +17/21/24/28 | 4,108 | 95.1% | sum `lost` | +28 [+2, +55] | +2.2 [−0.4, +4.8] |
| | | | mean `gap` | +25 [0, +49] | +1.4 [−1.2, +3.9] |
| | | | mean `dir` | +9 [−14, +32] | −0.3 [−2.6, +2.1] |
| | | | sum `intr` | +14 [−6, +34] | +0.9 [−1.6, +3.4] |
| | | | sum `inacc` (control) | −3 [−25, +20] | +3.8 [+1.1, +6.4] |
| NO underdog by 14/17/21/24 | 4,108 | 97.1% | sum `lost` | +19 [+4, +34] | −0.7 [−2.7, +1.2] |
| | | | mean `gap` | +16 [−6, +38] | +0.6 [−1.3, +2.5] |
| | | | mean `dir` | +9 [−4, +23] | +1.3 [−0.6, +3.3] |
| | | | sum `intr` | +19 [+11, +27] | −0.3 [−2.3, +1.8] |
| | | | sum `inacc` (control) | +32 [+12, +53] | −2.0 [−4.1, +0.1] |

No proxy improves a booster family: 15 of the 16 proxy rows raise Brier (three with the interval above zero) and the sixteenth is flat. One residual contrast excludes zero (NO Over against the two quarterbacks' combined interception rate), without a Brier gain, and the non-directional control shows a larger contrast on the same legs. Whatever is there belongs to plain inaccuracy (CLA-127), and CLA-086 already found such cells flip between periods.

### 4.9 Real Kalshi legs

`research/loss_autopsy/legs_all.jsonl` holds 164 unique placed NFL passing-game legs (pass yards, completions, interceptions, pass touchdowns, receptions, receiving yards), from five games on December 14–25: 142 hit, 22 missed, 140 priced. Eight of the ten team-games have the features (Pittsburgh's and New England's expected starters had under 150 attempts).

| `gap` tercile (teams) | NO legs: hit / n (mean ask) | YES legs: hit / n (mean ask, priced n) |
|---|---|---|
| Low (JAX, SF, LAC, SEA) | 21 / 22 (0.867) | 19 / 22 (0.783, 11) |
| Middle (DEN) | — | 7 / 7 (0.905, 4) |
| High (KC, BUF, LA) | 47 / 48 (0.888) | 24 / 36 (0.829, 29) |
| No feature (PIT, NE) | 24 / 29 both sides (0.863) | |

The 12 YES misses in the high group are almost all one game: Kansas City legs went 25 of 36 on December 21, while the Rams went 41 of 43 and Buffalo 5 of 5. Eight team-games cannot test anything. The table is here so a later reader knows the real-leg sample exists and how small it is.

### 4.10 The catalog example

Anthony Richardson, from the weekly file (games with 10+ attempts):

| Season | Games | Attempts | `adot` | Completion depth | Miss depth | INT rate | CPOE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 4 | 84 | 8.05 | 5.60 | 11.65 | 1.2% | −7.6 |
| 2024 | 10 | 260 | 12.18 | 8.05 | 15.90 | 4.6% | −11.2 |
| 2026 | 3 | 88 | 8.55 | 6.08 | 11.95 | 1.1% | −5.7 |

His 2024 miss depth of 15.9 yards is far above the league 90th percentile (13.05), consistent with the "misses deep" reputation. In 2026 he has 88 attempts in this file (PFF: 92 attempts, 86 aimed), below the 150-attempt minimum, so the feature is missing for him now. That is the practical problem with direction charting: the quarterbacks it is meant to flag are often the ones with the least data.

---

## 5. Would the charted split do better? (reasoning, not measurement)

- **Sample size.** A 10-game window holds a median of 111 incompletions, of which perhaps 50–65 are off-target throws (PFF puts Richardson at 31.4% inaccurate on aimed passes, the upper end). A long-versus-short share on 55 throws has a binomial standard error of about 6.7 points. If true quarterback-to-quarterback spread in that share is 5 points, the window's reliability is about 0.36; at 8 points, 0.59; at 3 points, 0.17. The spread is unknown, so these are scenarios, not estimates.
- **The depth proxies already have reliability near 0.37** and use every incompletion, not just off-target ones. They moved no 90% leg.
- **The interception channel has reliability 0.07.** A split that works through "short misses get intercepted" inherits that.
- **Non-directional inaccuracy, which uses all attempts, was null on 1,135 completion-ceiling legs in CLA-066** (+0.0003 Brier) and is null as the control here.

I therefore expect the charted split to be null for floors, ceilings and boosters, with a possible small effect on receiving-yards right tails. That expectation is the reason not to spend scraper effort now; it is not a finding.

Revisit before the 2027 season if at least one of these becomes true: a source provides play-level miss direction with timestamps for two or more past seasons (so a walk-forward is possible on day one); or the shadow field in §6 passes its promotion test on real receiving-yards legs.

---

## 6. Implementable output

### 6.1 Shadow feature definitions

Compute per team-game at the pre-bet snapshot, for the expected starting quarterback (previous game's primary passer unless the injury feed names another starter):

- Window: last 10 games with 10+ attempts, strictly before kickoff, same or previous season. Require 150+ attempts; otherwise every field is null. Never fill with zero.
- Fields: `adot`, `cmp_depth`, `miss_depth` (shrunk, constant 11.374, weight 30), `miss_depth_gap`, `miss_skew`, `air_lost_per_att`, `int_rate_shrunk`, `dir_index`.
- Tercile cut points for 2026, fit on 2020–2025: `miss_depth_gap` 5.09 and 6.12; `dir_index` −0.51 and +0.81; `air_lost_per_att` 3.65 and 4.25; `int_rate_shrunk` 0.0194 and 0.0244. Refit each season on all earlier seasons.
- No threshold triggers any action. `action` is always `"none"`.

### 6.2 Prototype (Python; not executed, the runner refuses Python)

```python
# cla128_qb_miss_depth_shadow.py  -- prototype only, shadow output only
MU_MISS_DEPTH = 11.374                      # 2020 league mean air yards on non-completions
Z_SKEW = (1.4616, 0.1165)                   # 2020-2021 team-game mean, sd
Z_INTR = (0.02234, 0.005624)
WINDOW, MIN_GAME_ATT, MIN_ATT = 10, 10, 150
CUTS_2026 = {"miss_depth_gap": (5.09, 6.12), "dir_index": (-0.51, 0.81)}

def qb_miss_depth_features(prior_games):
    """prior_games: one quarterback's nflverse weekly rows, strictly before the
    prediction timestamp, oldest first, same or previous season only."""
    h = [g for g in prior_games if g["attempts"] >= MIN_GAME_ATT][-WINDOW:]
    A = sum(g["attempts"] for g in h)
    C = sum(g["completions"] for g in h)
    P = sum(g["passing_air_yards"] for g in h)
    CA = sum(g["passing_yards"] - g["passing_yards_after_catch"] for g in h)
    I = sum(g["passing_interceptions"] for g in h)
    if A < MIN_ATT or C <= 0 or P <= 0 or A <= C:
        return None                          # stay missing
    adot = P / A
    cmp_depth = CA / C
    miss_depth = (P - CA + 30 * MU_MISS_DEPTH) / (A - C + 30)
    skew = miss_depth / adot
    intr = (I + 3.6) / (A + 150)
    return {
        "n_games": len(h), "n_att": A, "n_inc": A - C,
        "adot": adot, "cmp_depth": cmp_depth, "miss_depth": miss_depth,
        "miss_depth_gap": miss_depth - cmp_depth, "miss_skew": skew,
        "air_lost_per_att": (P - CA) / A, "int_rate_shrunk": intr,
        "dir_index": (skew - Z_SKEW[0]) / Z_SKEW[1] - (intr - Z_INTR[0]) / Z_INTR[1],
    }

def tercile(value, cuts):
    return None if value is None else (0 if value < cuts[0] else 1 if value < cuts[1] else 2)
```

The `jq` build that produced every number in this report is program P2 in `CLA-128_scripts/README.md`; treat it as the specification if the two ever disagree.

### 6.3 Shadow-output schema

One JSON line per team-game per snapshot, appended to a research file (suggested: `research/shadow/nfl_qb_miss_depth.jsonl`), never read by the gate or the builder:

```json
{
  "feature_version": "cla128-v0",
  "as_of_ts": "2026-12-27T17:30:00Z",
  "season": 2026, "week": 16, "game_id": "2026_16_LA_SEA", "team": "LA",
  "expected_qb_id": "00-0026498", "expected_qb_source": "prev_game_primary_passer",
  "n_games": 10, "n_att": 317, "n_inc": 94,
  "adot": 6.098, "cmp_depth": 4.323, "miss_depth": 10.566,
  "miss_depth_gap": 6.244, "gap_tercile": 2, "cuts_fit_through_season": 2025,
  "miss_skew": 1.733, "air_lost_per_att": 3.057, "int_rate_shrunk": 0.0227,
  "dir_index": 2.265, "dir_tercile": 2,
  "charted_over_n": null, "charted_under_n": null,
  "charted_source": null, "charted_capture_ts": null,
  "action": "none"
}
```

The feature values are the real row for the Rams' week 16 game from `tg.jsonl`; `as_of_ts` and `n_games` are illustrative because the research extract did not store them. The four `charted_*` fields stay null until a charting source exists; they are in the schema so a later collector needs no migration. A charting row, if ever collected, should follow the CLA-066 §6.2 layout (`game_id, play_id, passer_id, target_id, air_yards, miss_dir, was_pressure, charter_id, charted_ts`).

### 6.4 Promotion criteria

**A. `miss_depth_gap` on receiving-yards right tails (the only candidate).** Stays shadow until all hold:

1. At least 150 graded real Kalshi receiving-yards legs at rungs of 1.5× the player's median or higher, on 6 or more NFL slates, each with a pre-game quote under 5 cents wide.
2. The three-parameter additive adjustment lowers Brier against the Kalshi mid, slate-clustered 95% interval entirely below zero.
3. Same sign in both chronological halves.
4. It never raises the probability of a YES floor and never touches a *PROT leg's eligibility.

**B. Charted direction (if a source appears).**

1. Play-level or weekly-snapshot data captured before kickoff for two or more seasons.
2. 40 or more charted off-target throws in the quarterback's window; otherwise null.
3. Split-half reliability of the long share of 0.40 or better.
4. Walk-forward Brier gain on at least one 90%+ family with the clustered interval below zero, in four of five folds, against a baseline that already includes `adot`, non-directional inaccuracy and, where prices exist, the mid.
5. Kept 90%+ legs hit at least 1.0 point more often than vetoed ones, lower bound above zero.
6. Across all tests run, control false discoveries at 10% (Benjamini–Hochberg) and report the full ledger.

**Kill rule.** If A.1 is reached and A.2 fails, delete the shadow field.

---

## 7. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES props) | No proxy separates better floors from worse (+0.08 points for `gap`, interval −1.2 to +1.4, 18,345 legs). | None. *PROT stays mandatory on every YES player prop. |
| NO ceilings | No effect (−0.6 to +0.1 points, 38,852 legs). | None. If a safer ceiling rung is at its exposure cap, the rule is still to switch players, and this feature gives no reason to prefer one quarterback's receivers. |
| Right-tail breakouts | Receivers behind high-`gap` quarterbacks catch fewer 20+ yard passes (−4.6 points after controls, five of five seasons). Small. | Log in shadow (§6). No selection rule. |
| Tail-total and alt-spread boosters | 15 of 16 tests worse; none better. | None. |
| Dabble 16-leg accuracy | Dabble NFL passing and receiving legs are the same leg types tested here; nothing to add. | None. Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | No leg-probability change, so no multiplier change. | None. |
| Pre-bet audit and post-mortem | A new shadow column is cheap and lets a later post-mortem check §6.4 A without a rebuild. | Add the shadow row only. Do not add an audit warning. |

Every Kalshi parlay keeps Protected Picks enabled. No stake changes: $0.

---

## 8. Limitations

- **The headline limitation is §2.1: this is a test of proxies.** A null on proxies lowers my expectation for the charted feature; it does not measure it.
- Legs are synthetic rungs from each player's own window, scored against a class base rate, not against production probabilities or prices. A feature that cannot beat a constant is unlikely to beat a price, but the reverse check (real priced legs) has only eight team-games.
- Air yards are missing for some throwaways and spikes in the source and count as zero here, which pulls miss depth down for quarterbacks who throw the ball away often.
- Quarterback legs condition on the expected starter playing. Mid-game injuries are in the sample; pre-game scratches are not.
- 132 + 44 + 176 + 20 contrasts were examined. The one reported signal survived a stricter baseline and all five seasons, but it was found, not pre-registered. `dir` was the pre-registered index and it is null.
- ESPN play text covers 80 games of one season; it validates the proxies' meaning, not their predictive value.
- All arithmetic is `jq`. No independent re-implementation was possible in this runner.

---

## 9. Files

All under `research/claude_architect/reports/CLA-128_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `pg.jsonl` | 27,120 | QB/WR/TE weekly rows, 2020–2026, with air yards, yards after catch, interceptions, 20+/40+ counts |
| `legs_all.jsonl` | 87,413 | Walk-forward legs with as-of features, plus `_meta` constants and `_tg` team-game feature rows |
| `tg.jsonl` | 3,182 | Team-game features only (includes expected-starter id) |
| `legs_slim.jsonl` | 84,230 | Legs with the eight evaluated features |
| `eval_qb.jsonl`, `eval_rc.jsonl` | 104, 72 | Tercile walk-forward results per class and feature |
| `eval_decile.jsonl` | 176 | Extreme-tenth contrasts |
| `wf_rows.jsonl` | 65,467 | Per-leg out-of-sample predictions for the baseline and six feature models |
| `espn_depth.jsonl` | 80 | Per-quarterback short/deep attempt, incompletion and interception counts from play text |
| `README.md` | | Programs and field notes |
