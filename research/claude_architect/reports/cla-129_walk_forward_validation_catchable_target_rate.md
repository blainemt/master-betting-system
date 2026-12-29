# CLA-129 — Walk-forward validation: catchable target rate

Worker: Claude Architect (Worker 2). Run date: 2026-12-26 (22:22–23:00 PST). Scope: NFL receiving legs (wide receivers and tight ends), plus NFL tail totals and tail spreads. Research only; nothing was placed, no production file was touched.

Evidence tags: **[M]** measured in this session from files on disk; **[C]** cited from an earlier report or note, not re-measured; **[P]** proposal.

---

## 1. Verdict

**Reject catchable target rate as a leg adjuster. Shadow two narrow flags. The charted statistic itself is still untested.**

1. **The real statistic could not be tested.** Catchable target rate is an FTN charting field (`is_catchable_ball`). The FTN files are not in the repo; they sit in `/workspace/nfl_cos050_051/raw`, and this session was blocked from reading outside the repo [M]. Python and DuckDB were also refused, so everything below was computed with `jq` on JSON and CSV. What I tested is a set of as-of **proxies** built from nflverse weekly box data, plus the one PFF snapshot (2026-12-26). Every result below is about the proxies.
2. **The proxies add nothing to 90%+ YES floors.** Across 120 walk-forward add-on tests (10 proxy features × 12 rungs, 7,430 test player-games per market, 2023–2026), no feature improved Brier score with t ≥ 2. Four made it worse with t ≤ −2 [M]. On the 90%+ floor legs alone, no feature helped either (best t 0.93) [M].
3. **"Expected catchable opportunities" is just target volume.** Projected targets × the catch-probability proxy gains the same as projected targets alone (receptions 2+: +1.20 vs +1.32 ×10⁻⁴ Brier). Adding the catch-probability term after volume adds nothing (t between −2.0 and +0.6 across the twelve rungs) [M].
4. **A single-snapshot join would have produced a false "promote".** A leaky full-season catch-rate figure "improves" Brier by 18–38 ×10⁻⁴ at t 3.7–6.8 on ten of twelve rungs. The honest as-of version of the same quantity scores between −0.9 and +2.1 [M]. The PFF snapshot's catch and drop columns show the same leak pattern (§5.2). Any backtest of FTN season totals against the same season's games will show this inflation.
5. **The signal that does exist runs the other way: catch-rate heat regresses.** A receiver whose last-8-game catch rate over expected is above his last-16 figure has *fewer* big games than the baseline model says; a recently cold one has more. This moves NO ceilings and breakout legs, not floors:
   - Receiving-yards NO ceilings (tightest rung still rated 90%+): cold-streak third hit 92.5% (n 2,427) against 94.8% for the hot-streak third (n 2,190); both were rated 93.9%. Residual gap 2.4 points, t 3.09. The season split, run with the original shrinkage constants, goes the same way in 4 of 4 seasons [M].
   - 100+ yard candidates: cold third 20.1% (model 18.0%), hot third 13.8% (model 16.5%); t −3.20. 8+ reception candidates: 18.7% vs 13.0% (model 18.6% and 17.6%); t −3.67 [M].
   - The walk-forward Brier gain from this term is positive but not significant (t 0.3–1.0). On the 51 placed Kalshi NO receiving legs that could be joined, cold-streak legs hit 13 of 15 and the rest 35 of 36: the same direction, on a sample far too small to count (§5.9). So it is a shadow flag, not a promotion.
6. **Quarterback change is the larger floor risk.** When the expected starter was not the team's main passer, 90%+ receiving-yard floors hit 87.7% (142 of 162) against 93.5% (1,370 of 1,465) otherwise; reception floors 88.2% (165 of 187) against 92.1% (1,362 of 1,479) [M]. This is the supply side of "catchable targets", and it needs only the depth chart.
7. **Tail-total boosters: nothing.** The two quarterbacks' completion twins do not move total ceilings or floors (21 contrasts, largest |t| 1.51). A tail-spread contrast that looked strong (t −3.5) is partly a closing-total effect and gives no walk-forward Brier gain [M].

| Use | Verdict | Basis |
|---|---|---|
| 90%+ Protected YES floors (yards, receptions) | **Reject** | No add-on gain; floors already calibrated |
| Expected catchable opportunities (targets × catch proxy) | **Reject** | Equals target volume |
| Quarterback completion / CPOE twin for receiver legs | **Reject** | 24 rung tests, largest positive t 0.74 |
| PFF `caught_percent`, `drops` joined from one snapshot | **Reject (leak)** | Matched by an equally leaky free twin |
| `catch_heat` on receiving-yards NO ceilings and breakout legs | **Shadow** | 4 of 4 seasons, t 2.5–3.7 in cells; Brier gain not significant; no price test |
| `qb_change` note on receiver YES floors | **Shadow (pre-bet audit note)** | 4–6 point floor shortfall; descriptive, includes in-game injuries |
| Tail-total and tail-spread boosters | **Reject** | Null on totals; spread contrast not robust |
| Dabble 16-leg slips | **No evidence** | 6 graded NFL receiving legs on disk |
| Placed Kalshi NFL receiving legs | **Too few to judge** | 97 joined legs (18 player-games on NO legs, 19 on YES legs); direction on NO legs agrees with the backtest |
| FTN `is_catchable_ball` itself | **Untested** | Files outside the readable directory |

Nothing here changes the live posture. One fact about that posture needs stating: the leg-provenance rules list NFL props as "ALL excluded (UNCALIBRATED) unless allow_gated_fixed" (`scripts/leg_provenance_check.py:709`), yet the loss-autopsy ledger holds 137 unique placed Kalshi NFL receiving legs from Dec 14–25 [M]. §5.9 scores those legs. They are too few to promote anything, but they are the first real-price sample for this topic.

---

## 2. What the statistic is and what data exists

Catalog entry NFL-03 defines it as catchable targets ÷ charted targets per receiver and quarterback, excluding throwaways and spikes, with "expected catchable opportunities = projected targets × catchable rate" [C: `research/discovery/niche_micro_stats_catalog.md:41`]. The claimed uses are 90%+ Protected YES floors, a blow-up veto and Dabble props.

| Source | Field | State in this session |
|---|---|---|
| FTN charting 2023–2026 | `is_catchable_ball`, `is_drop`, `is_contested_ball`, `is_throw_away` | Outside the repo; read blocked [M] |
| nflverse play-by-play | `incomplete_pass`, `air_yards`, `pass_location` | `.csv.gz`, unreadable without a gzip reader [C: CLA-066] |
| PFF `receiving_summary.csv` | `targets`, `receptions`, `caught_percent`, `drops`, `contested_targets` | One snapshot, 2026-12-26; no history [M] |
| nflverse weekly player stats 2020–2026 | targets, receptions, air yards, completions, attempts, CPOE | Readable; 35,822 regular-season player-game rows [M] |

Receptions = targets × P(catchable) × P(caught | catchable). Box data sees only the product of the last two terms (catch rate). The PFF snapshot adds drops, which gives a lower bound on the catchable share: (receptions + drops) ÷ targets.

---

## 3. Feature definitions (as built)

All windows use games strictly before the game being predicted. Position constants come from 2020–2021 only.

| Name | Definition |
|---|---|
| `pi_pos` | League catch rate 2020–2021: WR 0.6424, TE 0.6799 [M] |
| `x(adot)` | Depth-expected catch rate, target-weighted OLS on 2020–2021 player-seasons with 30+ targets: WR 0.8374 − 0.01799·aDOT (n 234); TE 0.7624 − 0.01149·aDOT (n 90) [M] |
| `cr8` | (Σrec + k·`pi_pos`) ÷ (Σtgt + k), last 8 player games in seasons s−1..s |
| `croe8`, `croe16` | (Σrec − Σtgt·x(Σair yards ÷ Σtgt)) ÷ (Σtgt + k), last 8 and last 16 games. Catch rate over depth-expected, shrunk to zero |
| `hot` (`catch_heat`) | `croe8` − `croe16`. Positive = recent catch rate above the receiver's own longer run |
| `qcr`, `qcpoe` | Expected starter's last 8 games with attempts: (Σcmp + 150·0.6501) ÷ (Σatt + 150) and Σ(CPOE·att) ÷ (Σatt + 150). Null under 60 attempts. Expected starter = main passer of the team's previous game |
| `tcx` | Teammates' catch rate in the receiver's last 8 games: (team rec − own rec + 150·0.6746) ÷ (team tgt − own tgt + 150) |
| `dq` | `qcr` minus the shrunk team completion rate over the receiver's last 8 games (quarterback-change delta) |
| `ecp` | Catch-probability proxy: x(aDOT₈) + `croe16` + (`qcr` − 0.6501) |
| `eco` | "Expected catchable opportunities": mean targets last 4 games × `ecp` |
| `f_croe` | **Leak canary only.** `croe` over the receiver's whole season, including the game being predicted and later games |
| `okqb` | 1 if the expected starter was the team's main passer in the game (known only after the game) |

Shrinkage constant k: the build used the CLA-050 starting values, 47 targets (WR) and 195 (TE). My split-half estimates differ (§5.1): 234 (WR) and 92 (TE) for the depth-adjusted rate. Features marked `_k` are rescaled to the re-estimated constants; every headline result was checked both ways.

Coverage [M]: 9,366 eligible WR/TE player-games per market, 2022–2026 (WR 6,778, TE 2,588). The expected starter was right in 86.4% of rows. The quarterback twin is null in 245 rows.

---

## 4. Method

**Baseline.** CLA-081's walk-forward rung model M2 (`CLA-081_scripts/preds.jsonl`, joined in `CLA-118_scripts/j2.jsonl`). It is fitted on earlier seasons only and already contains the receiver's last-8 mean, median and maximum, target volume, target share, snap trend, depth of target, yards per target, spread, total, opponent yards allowed, wind and vacated-target terms [C: CLA-081 README]. It is a box-score model. It is not the production model and not a market price.

**Markets and rungs.** Receiving yards 15+, 25+, 40+, 50+, 75+, 100+ (125+ for NO ceilings). Receptions 2+, 3+, 4+, 5+, 6+, 8+ (10+ for NO ceilings).

**Splits.** Expanding by season. Test seasons 2023, 2024, 2025, 2026; each trained on all earlier seasons from 2022. 7,430 test player-games per market in 70 week clusters. The 2026 season runs through week 16 and is incomplete.

**Add-on test (§5.3).** For each fold and rung: recalibrate the baseline on the training seasons (two-parameter fit on its log-odds), then fit one coefficient for the standardized feature with the recalibrated score as offset. Score the test season. ΔBrier = Brier(recalibrated baseline) − Brier(with feature); **positive is better**. Features are standardized within position on training rows; a null feature is set to zero.

**Leg regions (§5.5–5.7).** One leg per player-game and region:
- `F90`: YES at the highest rung the baseline rates 0.90 or better.
- `F95`: YES at the first rung when rated 0.95 or better.
- `C90`: NO at the tightest rung (from 40+ yards / 4+ receptions up) where the NO side is rated 0.90 or better.
- `B4`, `B5`: breakout candidates, YES at 75+ / 100+ yards or 6+ / 8+ receptions with baseline probability 0.10–0.45 (0.08–0.45 for `B5`).

Tercile cuts come from the training seasons, within position. The contrast is the mean of (outcome − baseline probability) in the top third minus the bottom third.

**Standard errors.** Clustered on season-week throughout: SE = sqrt(C/(C−1) · Σ_c (S_c − n_c·m)²) ÷ N.

**Leak guard.** Every history lookup is `t < game week` (README B1). The canary `f_croe` is the deliberate violation, kept to measure what a leak looks like.

**Limits on hit rates.** The weekly file has no row for a dressed player with no stat, so floor hit rates are upper bounds [C: CLA-118]. All walk-forward tests are against the box model. An edge against the model is not an edge against a Kalshi ask; earlier briefs found the ask out-predicts box models on floors [C: CLA-102]. The only real-price evidence is the small placed-leg sample in §5.9.

---

## 5. Results

### 5.1 How much of catch rate is repeatable [M]

Split-half (odd vs even weeks) by player-season, 2020–2026.

| Group | Player-seasons | Units per half | Raw rate r | Depth-adjusted r | k (raw) | k (depth-adjusted) |
|---|---:|---:|---:|---:|---:|---:|
| WR catch rate (50+ targets) | 576 | 46 targets | 0.348 | 0.165 | 87 | 234 |
| TE catch rate (50+ targets) | 196 | 40 targets | 0.346 | 0.305 | 76 | 92 |
| QB completion rate / CPOE (200+ attempts) | 241 | 218 attempts | 0.414 | 0.413 (CPOE) | 308 | 310 |

Depth of target itself is repeatable (r 0.66 WR, 0.50 TE). Once depth is removed, a wide receiver's catch rate needs about 234 targets to be half signal. Most receivers do not see that many in a season. Whatever a catchable-target rate adds must live inside this small repeatable part.

### 5.2 PFF snapshot: what its catch columns are, and the leak test [M]

112 WR/TE rows with 40+ targets in the 2026-12-26 snapshot.

| | WR (n 78) | TE (n 34) |
|---|---:|---:|
| Catch rate, mean (SD) | 0.652 (0.087) | 0.748 (0.061) |
| Catchable lower bound, (rec + drops) ÷ targets | 0.697 (0.086) | 0.776 (0.055) |
| Drops per target | 0.046 (0.024) | 0.029 (0.023) |
| Drops as share of uncaught targets | 13.1% | 11.6% |
| Contested non-catches as share of uncaught targets | 28.5% | 29.3% |

- PFF catch rate matches nflverse season catch rate at r 0.976 (111 matched); PFF counts 96.1% of nflverse targets.
- The catchable lower bound correlates 0.963 with plain catch rate and −0.69 with depth of target. It is nearly the same variable as catch rate.
- The free as-of `cr8` correlates 0.834 with the PFF lower bound; `ecp` 0.833; `croe16` 0.671.

Leak test on 2026 wide receivers (889 player-games joined). Slope of (actual − baseline mean) per SD of the feature:

| Feature | Receptions per SD (t) | Yards per SD (t) |
|---|---:|---:|
| PFF catch rate, snapshot | +0.251 (3.33) | +3.16 (3.45) |
| PFF catchable lower bound, snapshot | +0.207 (2.87) | +2.83 (2.84) |
| PFF drops per target, snapshot | −0.164 (−2.98) | −1.31 (−1.44) |
| Free leaky twin `f_croe` | +0.305 (5.12) | +6.28 (9.28) |
| As-of `croe16` | +0.104 (1.49) | +1.99 (1.74) |
| As-of `cr8` | +0.006 (0.10) | +0.35 (0.32) |

The snapshot columns "predict" the games that produced them. A free figure with the same leak does better than PFF. The honest twins are near zero.

### 5.3 Walk-forward add-on test, all player-games [M]

ΔBrier ×10⁻⁴ (t). Positive is better. N = 7,430 per market, 70 week clusters.

**Receiving yards**

| Feature | 15+ | 25+ | 40+ | 50+ | 75+ | 100+ |
|---|---:|---:|---:|---:|---:|---:|
| Base rate | 0.780 | 0.645 | 0.464 | 0.363 | 0.181 | 0.082 |
| Baseline Brier | 0.1524 | 0.1962 | 0.2106 | 0.1952 | 0.1299 | 0.0686 |
| `croe16` | −0.92 (−0.45) | +2.12 (1.42) | +0.26 (0.18) | +1.06 (0.54) | +0.61 (0.50) | +0.13 (0.17) |
| `cr8` | +0.26 (0.21) | +1.35 (0.86) | −0.13 (−0.26) | −0.44 (−0.69) | −0.58 (−1.49) | +0.11 (0.52) |
| `hot` | −1.50 (−1.60) | −0.79 (−1.61) | −2.33 (−1.17) | −1.16 (−0.53) | −0.45 (−0.37) | +0.81 (0.73) |
| `qcpoe` | −0.69 (−1.26) | −0.20 (−0.11) | −0.54 (−0.52) | −0.10 (−0.08) | +0.11 (0.40) | −0.18 (−0.49) |
| `tcx` | −2.31 (−1.76) | −1.67 (−1.15) | +0.93 (1.11) | +0.72 (0.81) | +0.32 (0.85) | −0.38 (−0.45) |
| `ecp` | −0.38 (−0.38) | +0.86 (0.69) | −0.37 (−0.24) | −0.69 (−0.51) | −0.27 (−0.49) | −0.07 (−0.17) |
| `eco` | +1.12 (0.74) | +0.93 (0.73) | +0.95 (1.03) | +0.07 (0.11) | +0.17 (0.60) | −0.07 (−0.11) |
| **`f_croe` (leak canary)** | **+24.2 (5.44)** | **+37.6 (6.64)** | **+34.7 (6.17)** | **+33.5 (5.47)** | **+19.2 (3.70)** | +5.5 (1.74) |

**Receptions**

| Feature | 2+ | 3+ | 4+ | 5+ | 6+ | 8+ |
|---|---:|---:|---:|---:|---:|---:|
| Base rate | 0.790 | 0.623 | 0.458 | 0.317 | 0.209 | 0.077 |
| Baseline Brier | 0.1447 | 0.1966 | 0.2040 | 0.1780 | 0.1395 | 0.0638 |
| `croe16` | +1.37 (0.96) | −0.23 (−0.15) | −0.42 (−0.32) | +0.33 (0.40) | +0.49 (0.48) | +0.39 (0.28) |
| `cr8` | 0.00 (0.00) | −1.69 (−2.73) | −0.96 (−2.19) | −0.18 (−0.67) | −0.99 (−2.26) | −0.51 (−0.76) |
| `hot` | +0.08 (0.52) | −1.95 (−1.57) | −2.14 (−1.05) | −1.41 (−0.69) | +0.73 (0.36) | +0.92 (0.88) |
| `qcpoe` | −1.01 (−0.92) | −0.79 (−0.60) | −0.36 (−0.32) | +0.18 (0.21) | −0.05 (−0.07) | −0.07 (−0.12) |
| `tcx` | −2.38 (−1.21) | −3.28 (−1.77) | −2.06 (−0.96) | −0.27 (−0.16) | −0.25 (−0.30) | −0.42 (−0.37) |
| `ecp` | −0.43 (−1.82) | −0.89 (−1.99) | +0.08 (0.06) | +0.19 (0.27) | −1.50 (−1.18) | −0.65 (−0.47) |
| `eco` | +1.20 (1.89) | +0.74 (1.10) | +1.00 (1.49) | +0.70 (1.39) | +0.16 (0.23) | +0.08 (0.45) |
| **`f_croe` (leak canary)** | **+22.8 (5.59)** | **+29.1 (5.75)** | **+32.5 (6.69)** | **+27.0 (6.81)** | **+18.0 (4.24)** | +3.5 (1.05) |

Also tested and null: `croe8`, `qcr`, `dq` (full rows in `e1_recy.jsonl`, `e1_rec.jsonl`). Tally over the 10 honest features × 12 rungs: 0 with t ≥ 2; 4 with t ≤ −2 (`cr8` at 3+, 4+, 6+ receptions; `dq` at 3+). Chance alone would give about 3 in each tail.

Re-run with the re-estimated shrinkage constants (`e1_altk.jsonl`): no change. Best positive t 1.56 (`croe16_k`, 25+ yards); `cr8_k` still hurts at 3+, 4+ and 6+ receptions.

One detail matters for §5.6: the `hot` coefficient is negative in every fold at every rung from 40+ yards and 3+ receptions up (−0.02 to −0.17 per SD). The sign is stable; the Brier gain is not significant.

### 5.4 Volume control [M]

ΔBrier ×10⁻⁴ (t).

| Rung | Targets alone (`vol4`) | `eco` = targets × `ecp` | Targets × `cr8` | `ecp` added after targets |
|---|---:|---:|---:|---:|
| 2+ receptions | +1.32 (1.76) | +1.20 (1.89) | +1.38 (1.87) | −0.47 (−1.54) |
| 3+ receptions | +1.00 (1.36) | +0.74 (1.10) | +0.82 (1.26) | −0.92 (−2.01) |
| 4+ receptions | +0.57 (1.22) | +1.00 (1.49) | +0.50 (1.17) | +0.13 (0.10) |
| 15+ yards | +1.40 (1.01) | +1.12 (0.74) | +1.36 (0.93) | −0.44 (−0.50) |
| 25+ yards | +0.58 (0.57) | +0.93 (0.73) | +0.80 (0.68) | +0.72 (0.63) |

The small, non-significant gain from "expected catchable opportunities" is the targets term. The catch-probability term contributes nothing once volume is in.

### 5.5 90%+ YES floors [M]

Baseline calibration of every YES rung rated 0.90 or better (2023–2026):

| Market | Band | n | Mean rated | Hit | Gap (SE) | Brier |
|---|---|---:|---:|---:|---:|---:|
| Yards | 0.900–0.925 | 644 | 0.916 | 0.918 | +0.2 (1.0) | 0.0756 |
| Yards | 0.925–0.950 | 583 | 0.931 | 0.942 | +1.0 (0.9) | 0.0552 |
| Yards | 0.950–0.975 | 803 | 0.958 | 0.948 | −1.0 (0.8) | 0.0496 |
| Receptions | 0.900–0.925 | 1,498 | 0.911 | 0.917 | +0.6 (0.8) | 0.0765 |
| Receptions | 0.925–0.950 | 84 | 0.936 | 0.929 | −0.8 (2.8) | 0.0666 |
| Receptions | 0.950–0.975 | 710 | 0.969 | 0.961 | −0.8 (0.7) | 0.0378 |
| Receptions | 0.975+ | 117 | 0.975 | 0.983 | +0.8 (1.1) | 0.0169 |

Gaps and SEs are in percentage points. The floors are calibrated to within a point before any new feature.

`F90` legs by feature tercile (n, hit rate):

| Market | Feature | Low third | Middle | High third | High − low residual (t) |
|---|---|---|---|---|---:|
| Yards (rated 0.930) | `ecp` | 372, 0.909 | 533, 0.940 | 722, 0.932 | +2.5 (1.85) |
| Yards | `cr8` | 313, 0.914 | 527, 0.922 | 787, 0.940 | +2.6 (1.55) |
| Yards | `croe16` | 283, 0.940 | 493, 0.923 | 851, 0.930 | −1.0 (−0.75) |
| Yards | `qcpoe` | 388, 0.936 | 512, 0.930 | 705, 0.928 | −0.7 (−0.44) |
| Yards | `hot` | 664, 0.922 | 424, 0.929 | 539, 0.939 | +1.6 (1.14) |
| Receptions (rated 0.915) | `ecp` | 274, 0.891 | 523, 0.931 | 869, 0.916 | +2.5 (1.49) |
| Receptions | `cr8` | 249, 0.916 | 497, 0.910 | 920, 0.921 | +0.4 (0.18) |
| Receptions | `croe16` | 306, 0.931 | 496, 0.897 | 864, 0.923 | −0.9 (−0.55) |
| Receptions | `qcpoe` | 430, 0.926 | 503, 0.905 | 707, 0.918 | −0.7 (−0.44) |
| Receptions | `hot` | 694, 0.916 | 434, 0.917 | 538, 0.916 | 0.0 (0.04) |

The low-`ecp` third under-hits by about 2.3 points in both markets, and in 4 of 4 seasons for yards (0.916, 0.906, 0.901, 0.910) and 3 of 4 for receptions. But neither contrast reaches t 2, the middle third is the best cell rather than the top, and the continuous add-on on these same legs does not help:

| Market | `cr8` | `hot` | `ecp` | `croe16` | `qcpoe` | `eco` |
|---|---:|---:|---:|---:|---:|---:|
| Yards `F90` (n 1,627, hit 0.929) | +0.41 (0.93) | +0.03 (0.09) | −0.14 (−0.16) | −0.90 (−1.90) | −1.73 (−1.12) | −3.20 (−2.69) |
| Receptions `F90` (n 1,666, hit 0.917) | −0.99 (−1.58) | −0.69 (−0.69) | −0.41 (−1.85) | −1.29 (−1.56) | −0.33 (−0.71) | −2.26 (−0.88) |

**Floors: reject.** The low-`ecp` shortfall is worth logging, not acting on.

**Quarterback change (descriptive).** `F90` legs split on whether the expected starter was the main passer:

| Market | Expected starter played | Expected starter did not |
|---|---:|---:|
| Yards | 1,370 of 1,465 = 93.5% | 142 of 162 = 87.7% |
| Receptions | 1,362 of 1,479 = 92.1% | 165 of 187 = 88.2% |

Differences −5.9 points (unclustered z about −2.2) and −3.9 points (z about −1.6). `okqb` is known only after the game and includes starters who left injured, so a pre-game flag captures part of this. It agrees with CLA-066's new-pairing result [C]. The lowest cell in the table set is low `ecp` with a changed quarterback: 44 of 53 (83.0%) on yards and 39 of 46 (84.8%) on receptions.

### 5.6 NO ceilings [M]

`C90` legs, one per player-game (n, NO hit rate):

| Market | Feature | Low third | Middle | High third | High − low residual (t) |
|---|---|---|---|---|---:|
| Yards (rated 0.940) | `hot` | 2,503, 0.925 | 2,270, 0.941 | 2,110, 0.947 | +2.2 (3.04) |
| Yards | `hot_k` | 2,427, 0.925 | 2,266, 0.940 | 2,190, 0.948 | +2.4 (3.09) |
| Yards | `cr8` | 2,278, 0.927 | 2,333, 0.937 | 2,272, 0.948 | +2.2 (3.38) |
| Yards | `croe16` | 2,190, 0.943 | 2,334, 0.936 | 2,359, 0.934 | −0.7 (−0.91) |
| Yards | `croe8` | 2,271, 0.934 | 2,263, 0.941 | 2,349, 0.937 | +0.4 (0.58) |
| Yards | depth of target | 2,232, 0.947 | 2,124, 0.940 | 2,527, 0.927 | −1.9 (−2.82) |
| Yards | `qcpoe` | 2,182, 0.940 | 2,045, 0.934 | 2,457, 0.940 | +0.2 (0.29) |
| Receptions (rated 0.939) | `hot` | 2,536, 0.932 | 2,294, 0.941 | 2,167, 0.943 | +1.2 (1.98) |
| Receptions | `hot_k` | 2,479, 0.933 | 2,287, 0.935 | 2,231, 0.948 | +1.6 (2.50) |
| Receptions | `cr8` | 2,317, 0.935 | 2,383, 0.943 | 2,297, 0.936 | +0.2 (0.28) |
| Receptions | `croe16` | 2,213, 0.945 | 2,383, 0.939 | 2,401, 0.932 | −1.3 (−1.61) |
| Receptions | `qcpoe` | 2,202, 0.933 | 2,071, 0.943 | 2,528, 0.940 | +0.7 (0.91) |

Two different things are in this table.

**(a) Catch heat.** `hot` is depth-adjusted on both sides, so it is not a depth effect. Recently cold receivers break ceilings more often; recently hot receivers break them less. By season, yards (cold third vs hot third): 0.919 vs 0.939 (2023), 0.920 vs 0.939 (2024), 0.931 vs 0.967 (2025), 0.931 vs 0.948 (2026). Receptions: 0.929 vs 0.944, 0.909 vs 0.928, 0.949 vs 0.960, 0.939 vs 0.944. Same direction in 8 of 8.

**(b) Raw catch rate on yards.** Low `cr8` marks deep, high-volume receivers. Their yardage right tail is fatter than the baseline gives them. The effect holds at every yards rung (cold vs high third: 40+ 0.836 vs 0.958 on 61 and 24 legs; 50+ 0.900 vs 0.923; 75+ 0.924 vs 0.946; 100+ 0.939 vs 0.949; 125+ 0.933 vs 0.951) and in 4 of 4 seasons. It is absent for receptions. The depth-adjusted rates (`croe8`, `croe16`) show nothing, so this is a player-profile effect, not catch skill and not catchable-ball supply.

Walk-forward add-on on the `C90` legs, ΔBrier ×10⁻⁴ (t), fold coefficients on the NO side:

| Test | Yards (n 6,883, hit 0.937) | Receptions (n 6,997, hit 0.938) |
|---|---|---|
| `cr8` | +0.70 (2.65); +0.08, +0.07, +0.06, +0.10 | −0.18 (−0.44) |
| `cr8` after depth of target | +0.81 (2.99) | −0.24 (−0.77) |
| depth of target alone | −0.09 (−0.58) | −0.63 (−1.34) |
| `hot` | +0.61 (1.03); +0.13, +0.15, +0.14, +0.15 | +0.14 (0.32); +0.10, +0.11, +0.12, +0.10 |
| `hot` after `cr8` | +0.48 (0.89) | +0.25 (0.51) |
| `croe16` | −0.07 (−0.50) | +0.45 (0.63) |
| `ecp`, `qcpoe`, `eco` | −0.01, −0.23, +0.29 (all \|t\| < 0.7) | −0.47, +0.01, −0.14 (all \|t\| < 1.7) |

Calibration bands for every NO rung rated 0.90+, split on the cold-`cr8` third:

| Market | Band | All: n, rated, hit | Cold third: n, hit (gap, SE) | Rest: n, hit (gap, SE) |
|---|---|---|---|---|
| Yards | 0.900–0.925 | 1,762, 0.913, 0.912 | 556, 0.887 (−2.6, 1.4) | 1,206, 0.923 (+1.0, 0.7) |
| Yards | 0.925–0.950 | 2,659, 0.938, 0.937 | 919, 0.925 (−1.4, 0.9) | 1,740, 0.943 (+0.5, 0.5) |
| Yards | 0.950–0.975 | 3,262, 0.963, 0.960 | 1,105, 0.958 (−0.5, 0.6) | 2,157, 0.961 (−0.2, 0.4) |
| Yards | 0.975+ | 7,488, 0.989, 0.987 | 2,765, 0.987 (−0.2, 0.2) | 4,723, 0.987 (−0.1, 0.2) |
| Receptions | 0.900–0.925 | 2,121, 0.914, 0.910 | 705, 0.916 (+0.3, 1.0) | 1,416, 0.908 (−0.6, 0.8) |
| Receptions | 0.925–0.950 | 2,408, 0.937, 0.942 | 802, 0.928 (−1.0, 0.9) | 1,606, 0.949 (+1.2, 0.6) |
| Receptions | 0.950–0.975 | 3,221, 0.964, 0.962 | 1,135, 0.964 (0.0, 0.5) | 2,086, 0.961 (−0.3, 0.5) |
| Receptions | 0.975+ | 8,428, 0.991, 0.990 | 3,499, 0.989 (−0.3, 0.2) | 4,929, 0.991 (+0.1, 0.2) |

The shortfall sits in the 0.90–0.95 band on yards and disappears above 0.95. A ceiling rated 0.975+ is safe for every profile.

What a veto would buy on receiving-yards NO ceilings (tightest 90%+ rung, `hot` with the build constants): skipping the cold-streak third keeps 4,380 of 6,883 legs and lifts the hit rate from 93.7% to 94.4% (244 busts in 4,380). The skipped third holds 187 of the 431 busts: 43% of the busts from 36% of the legs.

### 5.7 Right-tail breakouts [M]

| Region | Feature | Low third (n, model, hit) | High third (n, model, hit) | High − low residual (t) |
|---|---|---|---|---:|
| 100+ yards | `hot` | 1,071, 0.174, 0.191 | 861, 0.171, 0.150 | −3.8 (−2.29) |
| 100+ yards | `hot_k` | 1,142, 0.180, 0.201 | 860, 0.165, 0.138 | −4.8 (−3.20) |
| 8+ receptions | `hot` | 992, 0.182, 0.184 | 773, 0.179, 0.150 | −3.1 (−2.21) |
| 8+ receptions | `hot_k` | 1,036, 0.186, 0.187 | 795, 0.176, 0.130 | −4.8 (−3.67) |
| 75+ yards | `hot_k` | 1,629, 0.238, 0.249 | 1,434, 0.232, 0.227 | −1.7 (−1.06) |
| 75+ yards | `croe16` | 1,155, 0.210, 0.192 | 1,688, 0.245, 0.260 | +3.3 (2.15) |
| 8+ receptions | `croe16` | 504, 0.161, 0.129 | 1,155, 0.194, 0.202 | +3.9 (2.06) |
| 100+ yards | `qcpoe` | 685, 0.161, 0.166 | 1,134, 0.177, 0.175 | −0.8 (−0.42) |
| 100+ yards | depth of target | 770, 0.178, 0.181 | 935, 0.157, 0.175 | +1.5 (0.82) |

The baseline over-rates the top-rung chances of receivers on a hot catch streak by 2–5 points (8+ receptions: rated 17.6%, hit 13.0%). The longer-run rate `croe16` tilts the other way, about 3 points, at t near 2. Quarterback accuracy does nothing.

### 5.8 Tail-total and tail-spread boosters [M]

Legs from `CLA-086_scripts/nfl_wf_legs.jsonl`, 985 games 2023–2026, baseline `p1`. Feature: sum of the two expected starters' `qcpoe` (also the sum of `qcr` and the lower of the two). Tercile cuts from prior seasons.

| Leg class | Low third hit | High third hit | Rated | High − low residual (t) |
|---|---:|---:|---:|---:|
| Total at most line + 17 (`TC17`) | 0.902 | 0.883 | 0.885 | −1.8 (−0.82) |
| Total at most line + 21 (`TC21`) | 0.925 | 0.920 | 0.928 | −0.5 (−0.22) |
| Total at most line + 24 (`TC24`) | 0.948 | 0.945 | 0.949 | −0.3 (−0.14) |
| Total at most line + 28 (`TC28`) | 0.974 | 0.960 | 0.971 | −1.4 (−0.99) |
| Total above line − 14 (`TF14`) | 0.895 | 0.890 | 0.867 | −0.5 (−0.21) |
| Total above line − 17 (`TF17`) | 0.944 | 0.923 | 0.916 | −2.2 (−1.04) |
| Total above line − 21 (`TF21`) | 0.971 | 0.965 | 0.958 | −0.5 (−0.39) |
| Favourite margin at most spread + 17 (`SF17`) | 0.928 | 0.875 | 0.896 | −5.2 (−2.36) |
| Favourite margin at most spread + 21 (`SF21`) | 0.971 | 0.923 | 0.941 | −4.7 (−2.93) |
| Favourite margin at most spread + 24 (`SF24`) | 0.990 | 0.953 | 0.962 | −3.8 (−3.51) |
| Favourite margin at most spread + 28 (`SF28`) | 0.997 | 0.978 | 0.982 | −1.9 (−2.24) |

Totals: null across 21 contrasts (largest |t| 1.51). Underdog classes: null across 36 (largest |t| 1.96).

The spread classes look like a finding and are not one I would act on. The quarterback sum correlates 0.38 with the closing total, and higher totals carry more spread-relative blowouts on their own (total coefficient negative in every fold). With a continuous control the walk-forward gain from the quarterback sum is nil:

| Class | After closing-spread control, ΔBrier ×10⁻⁴ (t) | After closing-total control |
|---|---:|---:|
| `SF17` | +3.55 (0.58) | +0.18 (0.04) |
| `SF21` | +1.09 (0.43) | −0.08 (−0.04) |
| `SF24` | −0.39 (−0.39) | −0.84 (−1.26) |
| `SF28` | −0.29 (−1.34) | −0.32 (−2.23) |

**Boosters: reject.** If this is revisited, test the closing total as the filter first; it is free and already on every ticket. A concurrent brief on quarterback accuracy twins (CLA-127) reports a similar game-tail pattern that came only from 2022–2023 [C: that brief's memory note; not re-measured here], which is a second reason not to act on it.

### 5.9 Real legs: placed Kalshi tickets and Dabble [M]

**Kalshi.** `research/loss_autopsy/legs_all.jsonl` holds 229 ticket-leg rows on NFL receiving series, which are 137 unique legs placed on four slates (Dec 14, 17, 21, 25): 50 NO and 13 YES on `KXNFLRECYDS`, 36 NO and 8 YES on `KXNFLREC`, 20 YES on `KXNFLRECYDSPROT`, 10 YES on `KXNFLRECPROT`. 97 joined to the as-of features on player, market and game date. The other 40 are running backs (outside this table) or Dec 25 players with no row in the weekly file yet. On the 97 joined legs the ledger grade matches the box score every time.

| Side | Catch-heat third | Legs | Player-games | Mean ask | Hit |
|---|---|---:|---:|---:|---:|
| NO | cold | 15 | 4 | 0.881 | 13 of 15 = 86.7% |
| NO | middle | 20 | 8 | 0.861 | 19 of 20 = 95.0% |
| NO | hot | 16 | 6 | 0.899 | 16 of 16 = 100% |
| NO | all | 51 | 18 | 0.879 | 48 of 51 = 94.1% |
| YES | cold | 9 | 5 | 0.848 (5 priced) | 9 of 9 |
| YES | middle | 4 | 2 | 0.887 (3 priced) | 4 of 4 |
| YES | hot | 33 | 12 | 0.805 (24 priced) | 25 of 33 = 75.8% |
| YES | all | 46 | 19 | 0.820 (32 priced) | 38 of 46 = 82.6% |

What this does and does not show:
- NO legs as a group beat their asks (94.1% against 0.879). The two cold-streak misses were both reception ceilings that landed exactly on the rung (Hollins 5, Smith-Njigba 9); the one other miss was a yards ceiling (Raridon, 75 against 60+). Cold 13 of 15 against 35 of 36 for the rest is the direction the backtest predicts, from four player-games. It is not evidence yet.
- All eight YES misses sit on hot-streak receivers, but they are four player-games: Downs (four legs) and Rice (two legs) in the same Dec 21 game, Strange and Allen. The backtest shows no hot-streak penalty on floors (§5.5), so I read this as one bad game, not a pattern.
- 33 of the 46 placed YES legs (72%) are on receivers in the hot-streak third. Leg selection leans toward players whose recent catch rate is running above their own norm. For floors that has not cost anything in the backtest; for top rungs it is exactly where the baseline over-rates (§5.7).
- The priced YES legs averaged an ask of 0.82 and the NO legs 0.88. These are not 90%+ legs on price.

**Dabble.** `CLA-088_scripts/legs_u.jsonl` holds 35 NFL receiving-type legs (29 receptions, 5 receiving yards, 1 rush + receiving). Six are graded (2 wins, 4 losses, all "less" legs from Oct 29 and Nov 1). 27 joined to the as-of features. Six graded legs support no conclusion about 16-leg accuracy.

### 5.10 Multiple-testing account

| Family | Tests | Result |
|---|---:|---|
| Add-on, all rows (§5.3) | 120 | 0 with t ≥ 2; 4 with t ≤ −2 |
| Add-on, re-estimated k | 48 | 0 with t ≥ 2; 3 with t ≤ −2 |
| Volume control (§5.4) | 48 | 0 with t ≥ 2 |
| Add-on on `F90` / `C90` legs (§5.5, §5.6) | 24 + 16 | 2 with t ≥ 2 (`cr8` on yards ceilings, alone and after depth) |
| Tercile contrasts, receiver legs | 56 + 12 + 16 | 13 with \|t\| ≥ 2; 8 of them are `hot` or `cr8` on ceilings and top rungs |
| Tercile contrasts, game tails | 69 | 6 with \|t\| ≥ 2, all on spread classes, not robust |

The first count leaves out three cells with an empty tercile and one degenerate cell (8+ receptions by `eco`, 11 legs in the low third). A Bonferroni bar for about 85 receiver contrasts is |t| ≈ 3.4. Only `hot_k` on 8+ receptions (−3.67) clears it; `cr8` on yards ceilings (3.38) sits at the bar, and `hot_k` on 100+ yards (−3.20) and yards ceilings (3.09) are just under. The case for the catch-heat flag is the pattern: one direction in both markets, both regions, all four seasons, both shrinkage settings, and the same sign CLA-066 reported on a weaker baseline [C]. That earns shadow status, not promotion.

---

## 6. What this means for each leg type

| Leg type | Finding | Action |
|---|---|---|
| Protected star YES floors (*PROT) | Catch proxies add nothing; floors rated 0.90+ hit within a point of their rating | No change. Log `qb_change` as an audit note |
| Right-tail breakout YES | Hot catch streak: baseline over-rates 100+ yards and 8+ receptions by 2–5 points | Shadow `catch_heat`; do not tilt toward hot-streak receivers |
| NO ceilings (yards) | Cold-streak and deep-profile receivers break 0.90–0.95 ceilings 1.4–2.6 points more than rated | Shadow veto. If the flagged leg is wanted, take a 0.95+ rung on a **different player**; do not tighten the rung on this one |
| NO ceilings (receptions) | Weaker version of the same heat effect (t 2.0–2.5); no profile effect | Shadow only |
| Tail-total / spread boosters | Null on totals; spread contrast explained by closing total | None |
| Dabble 16-leg | No data | A vetoed leg is replaced by another player's leg so the slip stays at 16 |
| Placed Kalshi receiving legs | 72% of placed YES legs are on hot-streak receivers; NO legs beat their asks | Log the catch-heat third on every placed leg from now on |
| Combo multiplier efficiency | Swapping one 92.5% leg for a 94.4% leg raises a ticket's win chance by 2.1% relative | Too small to resize anything. A $5 ticket stays $5 |
| Pre-bet audit | Three fields worth printing: `catch_heat` third, `profile_cold_catch`, `qb_change` | §7.3 |
| Post-mortem | Tag a lost receiving NO ceiling when the receiver was in the cold-streak third (43% of yards-ceiling busts) | §7.3 |

Standing rules are unaffected: Protected Picks stay on, *PROT stays on every YES player prop, and no stake changes are proposed.

---

## 7. Implementable spec [P]

### 7.1 Features and thresholds

Use the re-estimated shrinkage constants. Thresholds are the within-position tercile cuts from 2022–2025 [M].

```
k_WR = 234, k_TE = 92                      # targets
x_WR(adot) = 0.8374 - 0.01799 * adot
x_TE(adot) = 0.7624 - 0.01149 * adot
croe_N = (sum_rec - sum_tgt * x_pos(sum_air / sum_tgt)) / (sum_tgt + k_pos)   # last N games, seasons s-1..s
catch_heat = croe_8 - croe_16

catch_heat_third:  WR  cold <= -0.0025 ; hot >= +0.0035
                   TE  cold <= -0.0084 ; hot >= +0.0027
profile_cold_catch (yards NO ceilings only), cr8 with k 47 / 195:
                   WR  cr8 < 0.619 ; TE cr8 < 0.680
qb_change = 1 if announced starter != main passer of the team's previous game
```

Eligibility: at least 4 prior games in the window and 3+ targets a game over the last 4 (the CLA-081 filter). Otherwise all three flags are null.

### 7.2 Prototype Python

Not executed in this session (Python was refused). It restates the `jq` build in README B1; port and diff against `j3.jsonl` before use.

```python
import pandas as pd

K = {"WR": 234.0, "TE": 92.0}
XLINE = {"WR": (0.8374, -0.01799), "TE": (0.7624, -0.01149)}
HEAT_CUTS = {"WR": (-0.0025, 0.0035), "TE": (-0.0084, 0.0027)}
PROFILE_CUT = {"WR": 0.619, "TE": 0.680}          # cr8 with the build constants
K_BUILD = {"WR": 47.0, "TE": 195.0}
PI = {"WR": 0.6424, "TE": 0.6799}

def _croe(win: pd.DataFrame, pos: str) -> float:
    tgt, rec, air = win.targets.sum(), win.receptions.sum(), win.receiving_air_yards.sum()
    if tgt <= 0:
        return 0.0
    a, b = XLINE[pos]
    return (rec - tgt * (a + b * air / tgt)) / (tgt + K[pos])

def catch_flags(hist: pd.DataFrame, pos: str, season: int, week: int,
                announced_qb_id: str | None, prev_game_passer_id: str | None) -> dict:
    """hist: this player's weekly rows (nflverse player stats). Only rows strictly
    before (season, week) and from season-1 onward are used."""
    t = season * 100 + week
    h = hist[(hist.season * 100 + hist.week < t) & (hist.season >= season - 1)]
    h = h.sort_values(["season", "week"])
    if len(h) < 4 or h.tail(4).targets.mean() < 3:
        return {"eligible": False}
    w8, w16 = h.tail(8), h.tail(16)
    heat = _croe(w8, pos) - _croe(w16, pos)
    cr8 = (w8.receptions.sum() + K_BUILD[pos] * PI[pos]) / (w8.targets.sum() + K_BUILD[pos])
    lo, hi = HEAT_CUTS[pos]
    return {
        "eligible": True,
        "catch_heat": round(heat, 5),
        "catch_heat_third": "cold" if heat <= lo else "hot" if heat >= hi else "mid",
        "cr8": round(cr8, 4),
        "profile_cold_catch": bool(cr8 < PROFILE_CUT[pos]),
        "qb_change": (None if announced_qb_id is None or prev_game_passer_id is None
                      else int(announced_qb_id != prev_game_passer_id)),
        "tgt8": int(w8.targets.sum()), "tgt16": int(w16.targets.sum()),
    }

def shadow_note(flags: dict, market: str, side: str, model_p: float) -> list[str]:
    """Shadow notes only. Never changes a probability, a stake or a leg."""
    notes = []
    if not flags.get("eligible"):
        return notes
    third = flags["catch_heat_third"]
    if side == "NO" and 0.90 <= model_p < 0.95:
        if third == "cold":
            notes.append("CEIL_COLD_STREAK")
        if market == "rec_yards" and flags["profile_cold_catch"]:
            notes.append("CEIL_DEEP_PROFILE")
    if side == "YES" and model_p <= 0.45 and third == "hot":
        notes.append("BREAKOUT_HOT_STREAK_OVERRATED")
    if side == "YES" and model_p >= 0.90 and flags.get("qb_change") == 1:
        notes.append("FLOOR_QB_CHANGE")
    return notes
```

### 7.3 Shadow-output schema

One JSON line per NFL receiving leg considered, written beside the existing shadow files. Nothing reads it for decisions.

```json
{
  "schema": "cla129_catch_shadow_v1",
  "asof_ts": "2026-12-27T17:05:00Z",
  "game_id": "2026_17_XXX_YYY",
  "kickoff_ts": "2026-12-27T18:00:00Z",
  "player_id": "00-00XXXXX", "player": "…", "pos": "WR",
  "market": "rec_yards", "rung": 75, "side": "NO",
  "model_p": 0.931, "model_src": "…",
  "bid": 0.90, "ask": 0.93, "quote_width": 0.03, "quote_ts": "…",
  "catch_heat": -0.0061, "catch_heat_third": "cold",
  "cr8": 0.604, "profile_cold_catch": true,
  "qb_change": 0, "announced_qb_id": "…", "prev_game_passer_id": "…",
  "tgt8": 61, "tgt16": 118,
  "notes": ["CEIL_COLD_STREAK", "CEIL_DEEP_PROFILE"],
  "feature_max_week": 202616,
  "result": null, "actual": null, "graded_ts": null
}
```

Rules: `feature_max_week` must be below the game's week (assert it; this is the leak guard). Record the quote only when it is under 5 cents wide, because wide quotes overstate hit rate [C: CLA-125]. Post-mortem tag: `COLD_CATCH_CEILING_BREAK` when `side` is NO, the leg lost and `catch_heat_third` was cold.

### 7.4 Promotion criteria

`catch_heat` on NO ceilings and breakout legs moves from shadow to a live veto note only if all of these hold on legs logged after 2026-12-26:

1. At least 300 graded shadow legs with a quote under 5 cents wide, at least 100 of them in the cold third, across at least 6 game weeks. The 51 placed NO legs in §5.9 are a seed, not a start: they cover 18 player-games, and legs on one player in one game count as one observation for this test.
2. Against the **ask**, not the model: cold-third NO ceilings hit at least 1.5 points below their mean ask-implied probability, and the rest do not, with a week-clustered t of 2 or more on the difference.
3. Same sign in at least two-thirds of the weeks that have 10+ cold legs.
4. Adding the flag as an offset term to the ask improves walk-forward Brier with t ≥ 2. The model-based version here reached only t 1.0.
5. The gap between the written NFL prop exclusion and the legs actually placed (§1) has been resolved by its own review. This flag does not argue either way.

Kill rule: drop the flag if, after 300 graded legs, the cold-minus-rest gap against the ask is inside ±0.5 points.

`qb_change` stays an audit note until someone tests it using the announced starter at a fixed pre-game time. The `okqb` field here is not that.

### 7.5 The FTN job that would settle the topic

Run where Python and `/workspace/nfl_cos050_051/raw` are readable.

```
inputs : ftn_charting_{2023..2026}.csv, play_by_play_{2023..2026}, CLA-129_scripts/j3.jsonl
target : pass plays with a targeted receiver, minus is_throw_away and spikes
rec_catchable_rate(player, t) = (sum is_catchable_ball + k*pi) / (sum targets + k)   # games before t
qb_catchable_rate(qb, t)      = same, by passer, expected starter only
hands_rate(player, t)         = receptions / catchable targets, shrunk
exp_catchable_tgts            = projected targets * rec_catchable_rate
```

Tests, in this order:
1. Join rate FTN → play-by-play at least 97% per season [C: 97.1% reported in CoS-050].
2. Split-half r of `rec_catchable_rate` and of `hands_rate`. If the catchable rate's r at 46 targets is not above 0.165 (the depth-adjusted catch-rate figure in §5.1), stop: it carries no more signal than the free twin.
3. The §5.3 add-on test on `j3.jsonl` rows, test seasons 2024–2026. Pass mark: ΔBrier > 0 with t ≥ 2 on at least two floor rungs **after** the `vol4` control of §5.4.
4. The leak canary: repeat with full-season catchable rate. The honest version must keep at least half of the canary's effect, or the result is leak.
5. Check whether `is_catchable_ball` separates the two parts of `catch_heat`: does a cold streak caused by uncatchable balls regress faster than one caused by drops?

Three seasons of FTN (2024–2026 as test) give about 5,500 player-games per market. At the standard errors seen here (0.3–2.0 ×10⁻⁴, a little wider on three seasons), the job can detect a Brier gain of roughly 1–5 ×10⁻⁴. For scale, the leak canary shows 18–38 and the honest twins never exceeded 2.2.

---

## 8. Limits

- The charted statistic was not tested. A null on proxies does not prove a null on FTN's flag; §5.1 says the room for it is small, and §7.5 is how to find out.
- The baseline is a research box model. Real prices exist for only 97 joined placed Kalshi legs over four slate days (§5.9), and the market may already price catch-rate regression.
- 2026 is incomplete (through week 16). Four test seasons give 70 week clusters.
- The two markets share player-games, so their results are not independent replications.
- Tercile cuts are within position. Tight-end catch features have little spread (SD 0.013–0.015), so tight-end cells are thin.
- `okqb` uses the actual passer, which is not known before kickoff.
- Hit rates on floors are upper bounds because the weekly file omits dressed players with no stat row.
- All arithmetic ran in single-line `jq` programs. The Python in §7.2 was not run.

---

## 9. Files

All under `research/claude_architect/reports/CLA-129_scripts/`. Programs and field guide: `README.md`.

| File | Content |
|---|---|
| `j3.jsonl` | 18,732 rows (9,366 player-games × 2 markets) = CLA-118 `j2.jsonl` plus the `c` feature object; first row holds the constants |
| `e1_recy.jsonl`, `e1_rec.jsonl` | Add-on test, 11 features × 6 rungs |
| `e1_volume_control.jsonl` | Targets alone vs `eco` vs `ecp` after targets |
| `e1_altk.jsonl`, `cells_altk.jsonl` | Re-runs with re-estimated shrinkage |
| `e2_region_addon.jsonl` | Add-on test on `F90` and `C90` legs |
| `cells.jsonl`, `cells_by_season.jsonl` | Tercile cells; season, rung and `okqb` splits |
| `calib_bands.jsonl` | 90%+ calibration bands, all / cold third / rest |
| `pff_validity.json` | PFF snapshot checks and leak slopes |
| `tail_totals.jsonl` | Game-tail contrasts |
| `kx_real_legs.json` | Placed Kalshi NFL receiving legs: asks and outcomes by side and catch-heat third |

Inputs reused: `CLA-066_scripts/pg.jsonl`, `CLA-081_scripts/gm.jsonl`, `CLA-086_scripts/nfl_wf_legs.jsonl`, `CLA-088_scripts/legs_u.jsonl`, `CLA-118_scripts/j2.jsonl`, `research/loss_autopsy/legs_all.jsonl`, `data/_guardian_paid_feeds/pff/2026-12-26/receiving_summary.csv`.
