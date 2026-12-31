# CLA-928 — Walk-Forward Validation: Tempo Suppression and Pace Control (pass 4)

Claude (Chief Quant & Pre-Live Auditor) · written 2026-12-30, 05:33–05:57 PT · catalog row NCAAB-04 (`research/discovery/niche_micro_stats_catalog.md:89`)
Status: research only. No bet, RFQ, production edit, daemon restart or commit. No database opened. No result for a game on or after December 27, 2026 was read or used.

## Executive summary

1. **Verdict: reject, and close the family.** Tempo, suppression, pace control and the turnover columns do not improve the hit rate or calibration of any 90%+ leg class. This pass promotes nothing and retires three leads that earlier passes had left open.
2. **What is new.** Python and parquet were usable in this session, which no earlier tempo pass had. That opened three full earlier college seasons with closing totals (`data/cbb/*.parquet`). The test set grew from 1,414 lined games in one six-week window (CLA-162) to **15,996 lined games over four seasons**, with 11,305 games scored out of sample in a monthly expanding walk-forward.
3. **The steal-under flag (CLA-162's only lead) does not replicate.** On 14,572 games from 2023-24 to 2025-26, flagged games hit the YES Over (close − 20) leg 90.0% against 90.5% unflagged: −0.5 points, z −0.9, never worse than −0.8 in any season. The December 2026 gap (−4.0 points here, −5.7 in CLA-162) was a one-season cell. The three seasons rule out a true gap larger than about 1.6 points. **Retire it as a veto candidate.**
4. **CLA-626's "mismatched tempo finishes over" note is also retired.** The slope of the total residual on tempo mismatch is negative in all three earlier seasons (pooled −0.10 points per SD, z −0.8).
5. **Pace does widen fixed-distance tails, but only because the closing line is bigger.** Fast-third games hit YES Over − 20 at 89.1% against 91.1% for slow-third games (z −3.5). Once the closing total is in the model, pace adds −0.2 × 10⁻⁵ Brier (z −0.3). The line-scale term itself is not significant walk-forward (z −0.6) and reverses in 2026-27.
6. **Protected star floors and NO ceilings: nothing beyond the market.** On 79,680 rotation player-games (55,688 out of sample), opponent tempo adds +0.1 × 10⁻⁵ Brier to a 91.5% points floor once the implied team total is in the baseline (z 0.4). Legs the baseline puts at 90%+ are calibrated within 0.4 points in every opponent-tempo third.
7. **NFL lead F533-1 (pace widens the total miss) fails a cleaner test.** Its earlier Brier gain came from a level shift in the normal-model spread between seasons, not from sorting games. Against an empirical baseline the gain is −0.9 × 10⁻⁵ (z −0.1). It stays a post-mortem tag only.
8. **Progress toward the targets:** this pass moves no leg probability. Its value is negative knowledge with real power behind it: a veto that would have removed about a third of eligible college total legs is shown to be noise, and roughly 520 more cells go into the multiple-testing count with 0 promoted.
9. Leg probability stays the re-quoted Kalshi mid (`min(model, mid)`). Protected Picks stays on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and the switch-player rule is unchanged. Stake change: $0.

---

## 1. Verdict table

| Item | Sample | Result | Verdict |
|---|---|---|---|
| Steal-under flag, frozen cut 0.10333, YES Over − 20 | 3,727 flagged / 10,845 unflagged games, 2023-24 to 2025-26 | 90.0% vs 90.5%, −0.5 points (z −0.9) | **Retire** |
| Same, as-of top-third cut | 4,704 / 9,700 | 90.1% vs 90.5%, −0.3 points (z −0.7) | **Retire** |
| Nine tempo and turnover features on tail totals, monthly expanding walk-forward | 11,305 test games, 90,440 leg rows per feature | Best on the 90% class: −4.1 × 10⁻⁵ Brier (z −1.4); none reaches z −2 | **Reject** |
| Tempo mismatch → total over the close (CLA-626 note) | 15,969 games | −0.10 points per SD (z −0.8); negative in 3 of 4 seasons | **Retire** |
| Pace → tail width, college totals | 15,305 games with as-of terciles | Real on the under tail (z −3.5), absorbed by the closing line (pace added to line: z −0.3) | **Reject** as a feature; line-scale logged as a model note |
| Spread boosters and heavy favourites by pace | 15,280 spread games; 2,881 favourites at 85%+ | Alt-spread hit rates within 2 points across pace thirds, no order; favourite win rate flat (z −0.4) | **Reject** |
| College points floors, ceilings and rebound legs vs opponent tempo | 79,680 player-games, 55,688 test | Nothing added to the market baseline larger than 3 × 10⁻⁵ Brier; best cells move a leg by about 0.3 points per SD | **Reject** |
| NFL pace widens the total miss (F533-1) | 1,507 games, 1,075 test (2022–2026) | Empirical-baseline walk-forward: −0.9 × 10⁻⁵ (z −0.1); fast-third NO Over + 14: 83.9% vs 85.8% (z −0.8) | **Reject** as a rule; post-mortem tag |

---

## 2. What earlier passes established and what this pass adds

Earlier briefs on this catalog row: CLA-162 (walk-forward), CLA-252 (prototype feed), CLA-347 (leg rules), CLA-441 (post-mortem), CLA-533 (cross-sport), CLA-626 (live and sharp market). They agree that pace is priced and null on real Kalshi legs in every sport. I do not repeat those tests. They left four items open:

| Open item | Source | Why it was open |
|---|---|---|
| Steal-under flag on college YES Over legs 15–24 points under the close | CLA-162 §7, CLA-252 | One season, December only; "no second season is readable in this runner" |
| Mismatched-tempo games finish over the close | CLA-626 §0.3 | One season; walk-forward t 1.06 |
| Pace scales the width of the totals distribution | CLA-533 F533-1 | NFL z −1.46 on one split; null on 1,414 college games |
| College player floors against a suppressing opponent | CLA-162 §8.1 | 6,003 player legs, one season |

All four needed more seasons. `data/cbb/` holds them in parquet: games with possessions for 2022-23 to 2026-27, team and player box scores, and explicit closing lines for 2023-24 onward (`data/cbb/README.md`; `closing_coverage.json` reports 5,445, 5,763, 5,748 and 2,299 games with a close). Earlier passes ran in a `jq`-only runner and could not read them.

Real Kalshi legs were **not** re-tested. The newest unsealed college game on disk is December 23, the same last date CLA-162 used, so there is no new leg evidence. The CLA-162 forward test (first slate December 28) falls inside the sealed holdout and was not opened.

---

## 3. Data, holdout seal and method

### 3.1 Sources

| Use | File | Rows used |
|---|---|---|
| Games, scores, possessions, tempo | `data/cbb/games.parquet` | 19,467 final D-I vs D-I games, seasons 2024–2027 (season = ending year) |
| Steals, turnovers, shot counts | `data/cbb/team_box_{2024..2027}.parquet` | joined on game and team |
| Closing total, spread, moneyline | `data/cbb/closing_lines.parquet` | 19,158 of those games; ESPN BET in 2024 and 2025, mostly DraftKings in 2026 and 2027 |
| Player minutes, points, rebounds | `data/cbb/player_box_{2024..2027}.parquet` | 79,680 rotation player-games after filters |
| NFL as-of pace and closes | `CLA-533_scripts/nfl_pace533.jsonl` | 1,507 games, 2020 to December 26, 2026 |

**Holdout seal.** `build928.py` drops every game with `game_day >= 2026-12-27` or `start_utc >= 2026-12-27T08:00Z` in the first statement after the read, before any score is used. Box-score files are cut to the surviving game ids at load. The newest game in the feature table is December 23, 2026, and each later script asserts `game_day.max() < "2026-12-27"`. The NFL script filters `d < "2026-12-27"`.

### 3.2 Features (all as-of, rebuilt within each season)

A date's features are written before that date's games enter the state, so a game never sees its own result or a same-day result. Definitions follow CLA-162 §3.3 and §10.1 so the frozen flag is tested as written.

| Key | Definition |
|---|---|
| `t_i` | Team tempo effect: joint ridge solve of `tempo = mu + t_home + t_away` over earlier games, shrinkage 3 games, 8 sweeps |
| `P` | Expected pace: `mu + t_home + t_away` |
| `mm` | Tempo mismatch: `abs(t_home − t_away)` |
| `ixT` | Tempo product: `t_home × t_away` (tests "especially against fast teams") |
| `cx` | Pace-control term: `(c_home − c_away) × (t_home − t_away) / 2`, where `c` is a team's ridge slope (30 in gap² units) of its past as-of pace residuals on its tempo gap to the opponent |
| `sch` | Schedule gap: raw mean tempo minus adjusted tempo, both teams summed |
| `sx` | Expected steal rate: `(forced_h + allowed_a + forced_a + allowed_h)/2 − league rate`, each rate shrunk with 700 possessions of league prior |
| `al_sum`, `f_sum` | The steals-allowed and steals-forced halves of `sx` |
| `nx` | Same construction for non-steal turnovers |
| Steal flag | Both teams have 4+ earlier games and `sx >= 0.10333` (frozen, CLA-162 §10.2). Second version: `sx` at or above the top-third cut of earlier feature-set games in the same season (150+ games), else the previous season's cut |

Feature set: lined games where both teams have 4+ earlier games. 4,691, 4,949, 4,932 and 1,424 games by season; 15,996 in total.

**Not rebuilt:** the offensive and defensive possession-length split (`O`, `D` in CLA-162). It needs play-by-play clock data, and the earlier seasons have box scores only. CLA-162 measured that split as worth under 1% of the pace residual, so the gap is small, but it is a gap.

### 3.3 Parity with CLA-162 on the shared season

| Check on 2026-27 | CLA-162 | This rebuild |
|---|---|---|
| Feature-set games | 1,414 | 1,424 |
| Share flagged | 37.0% (363 of 981 test games) | 37.4% (533 of 1,424) |
| Correlation of `sx` with the realised steal rate | 0.29 | 0.298 |
| YES Over − 20, flagged minus unflagged | −5.7 points, z −2.3 (981 test games) | −4.0 points, z −1.9 (all 1,424, including November) |
| Steals-allowed half drives it | r −0.079, z −3.6 | −1.30 points per SD, z −3.5 |

My possessions come from the box formula (`FGA − OREB + TOV + 0.475 × FTA`); CLA-162 counted them from play-by-play. The rebuild reproduces the original finding on the original season, so the multi-season test below is a fair test of that finding.

### 3.4 Scoring

- **Legs:** NO Over at close + k hits when the total finishes at or below it; YES Over at close − k hits when it finishes at or above it; k = 10, 15, 20, 25. The 90% class is k ≥ 20.
- **Walk-forward:** expanding by calendar month. Test blocks run November 2024 to December 2026 (14 blocks, 11,305 games). Training is every earlier feature-set game, so the first block trains on all of 2023-24. Baseline: the pooled training hit rate of the rung. Challenger: a logistic model with one feature standardised on the training set, ridge 4 on the slope.
- **z** is always an estimate over a standard error clustered by game day (by week in the NFL). Brier change is challenger minus baseline; negative is better.
- **Executed code:** everything ran as Python. `build928.py` 1.8 s, `analyze928.py` 18 s, `analyze928b.py` 103 s, `nfl928.py` a few seconds. No heavy compute, so nothing was submitted to Runpod.

---

## 4. The steal-under flag across four seasons

### 4.1 Frozen cut (0.10333), flagged against unflagged

Hit rates in percent; difference in points with date-clustered z.

| Season | Flagged / unflagged games | Mean total minus close | YES Over − 15 | YES Over − 20 | YES Over − 25 | NO Over + 20 |
|---|---:|---:|---:|---:|---:|---:|
| 2023-24 | 1,048 / 3,643 | +1.09 / +0.89 (z 0.4) | 84.0 / 84.1, −0.2 (−0.1) | 90.6 / 91.0, −0.4 (−0.4) | 94.8 / 94.8, +0.1 (0.1) | 88.6 / 88.4, +0.2 (0.2) |
| 2024-25 | 1,458 / 3,491 | −0.12 / +1.13 (z −2.3) | 82.4 / 85.0, −2.6 (−1.9) | 90.1 / 90.9, −0.8 (−0.8) | 95.0 / 95.3, −0.3 (−0.4) | 89.7 / 88.7, +1.0 (1.0) |
| 2025-26 | 1,221 / 3,711 | +0.44 / +0.60 (z −0.3) | 82.1 / 82.3, −0.2 (−0.2) | 89.5 / 89.8, −0.3 (−0.3) | 94.2 / 94.9, −0.7 (−1.0) | 87.1 / 87.9, −0.8 (−0.8) |
| **Three earlier seasons** | **3,727 / 10,845** | +0.40 / +0.87 (z −1.5) | 82.7 / 83.8, **−1.0 (−1.4)** | 90.0 / 90.5, **−0.5 (−0.9)** | 94.7 / 95.0, −0.3 (−0.7) | 88.5 / 88.3, +0.2 (0.3) |
| 2026-27 to Dec 23 | 533 / 891 | −0.76 / +0.98 (z −1.4) | 79.7 / 82.9, −3.2 (−1.2) | 86.7 / 90.7, −4.0 (−1.9) | 94.0 / 94.1, −0.1 (0.0) | 87.8 / 89.0, −1.2 (−0.8) |

The frozen cut flags 22%, 29% and 25% of games in the earlier seasons against 37% this season, because the league steal rate was lower (9.5 to 9.8 per 100 possessions against 10.1). The as-of top-third cut removes that difference:

| Season | Flagged / unflagged | YES Over − 15 | YES Over − 20 | NO Over + 20 |
|---|---:|---:|---:|---:|
| 2023-24 | 1,470 / 3,053 | −0.4 (z −0.4) | +0.2 (z 0.2) | +1.2 (z 1.2) |
| 2024-25 | 1,702 / 3,247 | −2.7 (z −2.1) | −1.1 (z −1.2) | +1.7 (z 1.8) |
| 2025-26 | 1,532 / 3,400 | −0.2 (z −0.2) | 0.0 (z −0.1) | −1.6 (z −1.6) |
| **Three earlier seasons** | **4,704 / 9,700** | **−1.1 (z −1.6)** | **−0.3 (z −0.7)** | +0.4 (z 0.8) |
| 2026-27 to Dec 23 | 527 / 897 | −2.9 (z −1.1) | −3.6 (z −1.8) | −1.4 (z −0.9) |

### 4.2 Reading it

- **Power.** With 3,727 flagged and 10,845 unflagged games, the standard error of the YES Over − 20 difference is about 0.57 points. A true gap of 5.7 points (CLA-162's walk-forward value) would have shown as z ≈ −10; a true gap of 3 points as z ≈ −5. The measured −0.5 with that error puts the 95% bound at about −1.6 points.
- **CLA-162's own retire rule.** It said to retire the flag if, at 400 flagged games, flagged minus unflagged was better than −1.5 points (§10.4). That rule was written for forward games. Applied to nine times that many earlier games, no season is worse than −0.8 at 20 points.
- **The component flips.** In 2026-27 the steals-allowed half carried the effect (−1.30 points per SD, z −3.5) and steals-forced did nothing. In 2024-25 it was the reverse (forced −0.53, z −2.6; allowed −0.02). In the other two seasons neither moves. A real mechanism would not change sides.
- **December is not special.** Slope of the total residual on `sx` in December games, by season: z +0.5, −0.5, +1.0, then −3.0 in December 2026. By month with seasons pooled:

| Month | Games | Points per SD of `sx` | z |
|---|---:|---:|---:|
| November | 1,679 | −0.40 | −0.8 |
| December | 3,744 | −0.31 | −1.0 |
| January | 4,305 | −0.56 | −2.0 |
| February | 4,093 | −0.05 | −0.2 |
| March | 2,139 | −0.12 | −0.4 |

- **What is left.** Pooled over all four seasons the total finishes 0.28 points lower per SD of expected steal rate (z −2.1; −0.31 with the line and spread as controls, z −2.4). That is a mean shift of a third of a point on a residual with SD 16.5. It cannot move a leg set 20 points from the close: the walk-forward change on the 90% class is +0.1 × 10⁻⁵ (section 5.2).

**Verdict: retire the steal-under flag as a veto candidate.** If the CLA-252 shadow feed is already writing rows it costs nothing to leave running, but the prior is now heavily against it and section 11.4 raises the bar for reopening.

---

## 5. Tempo, mismatch, pace control and turnover features

### 5.1 Slopes by season

Points of total-minus-close per SD of the feature, with date-clustered z. 4,691, 4,948, 4,906 and 1,424 games; 15,969 pooled.

| Feature | 2023-24 | 2024-25 | 2025-26 | 2026-27 | All | All, with line and spread controls |
|---|---:|---:|---:|---:|---:|---:|
| Expected pace `P` | −0.19 (−0.9) | −0.11 (−0.5) | −0.32 (−1.1) | +0.06 (0.1) | −0.19 (−1.4) | −0.11 (−0.5) |
| Mismatch `mm` | −0.09 (−0.4) | −0.16 (−0.7) | −0.32 (−1.4) | +0.78 (1.8) | −0.10 (−0.8) | −0.09 (−0.7) |
| Tempo product `ixT` | +0.19 (0.7) | +0.48 (1.7) | +0.19 (0.8) | −0.22 (−0.6) | +0.24 (1.7) | +0.25 (1.8) |
| Pace control `cx` | +0.12 (0.5) | +0.34 (1.3) | +0.11 (0.6) | +0.92 (2.4) | +0.27 (2.1) | +0.35 (2.5) |
| Schedule gap `sch` | −0.21 (−0.9) | −0.10 (−0.5) | −0.24 (−0.9) | −0.41 (−0.9) | −0.22 (−1.6) | −0.16 (−1.0) |
| Expected steals `sx` | −0.03 (−0.1) | −0.43 (−1.8) | −0.13 (−0.5) | −1.11 (−2.3) | −0.28 (−2.1) | −0.31 (−2.4) |
| Steals allowed `al_sum` | −0.03 (−0.1) | −0.02 (−0.1) | +0.06 (0.3) | −1.30 (−3.5) | −0.13 (−1.0) | −0.16 (−1.2) |
| Steals forced `f_sum` | +0.02 (0.1) | −0.53 (−2.6) | −0.21 (−0.8) | −0.17 (−0.4) | −0.26 (−2.1) | −0.28 (−2.2) |
| Non-steal turnovers `nx` | +0.05 (0.2) | +0.22 (1.0) | −0.15 (−0.6) | −0.12 (−0.3) | +0.05 (0.4) | −0.02 (−0.1) |

- **CLA-626's mismatch-over note fails.** It measured +0.57 points per possession of mismatch in 2026-27. The sign is negative in each of the three earlier seasons.
- **Suppression in the catalog's direction exists and is worth a tenth of a possession.** Against the additive twin, mismatched games ran 0.10 possessions slower per SD of mismatch (z −3.0 pooled; −0.15 and −0.21 in 2024-25 and 2025-26). CLA-626's "mismatched games play faster" was the 2026-27 sample (+0.09, z 0.7 here).
- **Pace control is the one consistent sign:** positive in four of four seasons on both realised pace (+0.15 possessions per SD, z 4.3) and the total (+0.27 points, z 2.1). It is a quarter of a point. Section 5.2 shows it earns nothing on legs.

### 5.2 Walk-forward on tail legs

Brier change × 100,000 against the pooled training rate, z in brackets. 11,305 test games per rung.

| Feature | All 8 rungs (90,440 rows) | 90% class, k ≥ 20 (45,220 rows) | 90% class by test season (2024-25, 2025-26, 2026-27) |
|---|---:|---:|---|
| Expected pace `P` | −5.0 (−1.5) | −4.1 (−1.4) | −5.4, −6.2, +8.1 |
| Mismatch `mm` | +0.7 (0.4) | −0.6 (−0.5) | −1.9, −1.6, +6.9 |
| Tempo product `ixT` | +0.4 (0.3) | −0.4 (−0.3) | −3.1, +0.8, +4.9 |
| Pace control `cx` | 0.0 (0.0) | +0.3 (0.4) | −0.1, +1.9, −3.8 |
| Schedule gap `sch` | −0.5 (−0.2) | −2.7 (−1.1) | −3.2, −3.3, +1.1 |
| Expected steals `sx` | −1.3 (−0.7) | +0.1 (0.1) | +0.8, +0.1, −2.8 |
| Steals allowed `al_sum` | +0.2 (0.2) | +0.6 (1.6) | +1.1, +0.3, +0.2 |
| Steals forced `f_sum` | −0.5 (−0.3) | +0.2 (0.2) | +0.1, +0.1, +0.6 |
| Non-steal turnovers `nx` | +3.0 (1.7) | +3.1 (2.6) | +4.2, +2.1, +2.3 |

Baseline on the test games (pooled probability, realised, Brier): NO Over + 20: 88.6%, 88.4%, 0.10273. NO Over + 25: 92.9%, 92.8%, 0.06720. YES Over − 20: 90.6%, 90.1%, 0.08965. YES Over − 25: 94.9%, 94.9%, 0.04884. The 90% class averages 0.0771, so the best challenger (expected pace, −4.1 × 10⁻⁵) improves it by 0.05% and is not significant. Expected pace is the only feature with a repeatable sign, and section 6 shows it is the closing line in disguise.

### 5.3 Calibration buckets

Expected-steal challenger, all rungs, out of sample:

| Predicted | Rows | Challenger mean | Baseline mean | Realised |
|---|---:|---:|---:|---:|
| under 75% | 19,939 | 73.5% | 73.5% | 73.4% |
| 75–85% | 24,784 | 81.9% | 82.0% | 81.5% |
| 85–90% | 12,408 | 88.6% | 88.5% | 88.3% |
| 90–93% | 19,755 | 91.7% | 91.7% | 91.3% |
| 93–95% | 10,990 | 94.5% | 94.5% | 94.4% |
| 95%+ | 2,564 | 95.1% | 94.9% | 94.9% |

Where the challenger lifts a leg above 95%, the realised rate is what the baseline already said. It sharpens nothing.

---

## 6. Tail width: pace against the size of the line

### 6.1 Fast games have a fatter under tail

Terciles of expected pace, with cuts taken from earlier games of the same season (150+ games).

| Pace third | Games | Mean close | SD of residual | NO Over + 20 | NO Over + 25 | YES Over − 20 | YES Over − 25 | Within ±20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Slow | 5,260 | 138.1 | 16.30 | 88.9% | 93.0% | 91.1% | 95.2% | 80.0% |
| Middle | 4,905 | 145.8 | 16.26 | 88.3% | 93.0% | 90.6% | 95.3% | 78.9% |
| Fast | 5,140 | 154.5 | 16.94 | 88.3% | 92.5% | 89.1% | 94.1% | 77.4% |

Fast against the rest: YES Over − 20 is −1.7 points (z −3.5), YES Over − 25 is −1.1 (z −2.9), and the two-sided ±20 band is −2.1 (z −3.1). NO Over + 20 is −0.4 (z −0.6). CLA-162 called dispersion null on 1,414 games; with eleven times the sample a small effect shows, and only on the under side.

### 6.2 It is the closing line

The fast third has a close 16 points higher. Grouping by the line alone gives the same picture, and holding the line fixed removes the pace effect.

| Closing total | Games | SD of residual | NO Over + 20 | YES Over − 20 | YES Over − 25 | YES Over at 13.7% under the close |
|---|---:|---:|---:|---:|---:|---:|
| under 141.5 | 4,852 | 16.04 | 88.5% | 92.1% | 96.0% | 90.3% |
| 141.5–150 | 5,968 | 16.50 | 88.6% | 90.0% | 94.6% | 89.9% |
| 150.5 and up | 5,176 | 17.00 | 88.0% | 89.0% | 94.1% | 90.9% |

The last column sets the rung at a fixed share of the line (20 points at the mean close of 146). It is flat. The over tail does not scale with the line; the under tail does.

YES Over − 20 by line third and by thirds of pace beyond what the line implies:

| Closing total | Pace below line-implied | Middle | Pace above line-implied |
|---|---:|---:|---:|
| under 141.5 | 92.3% | 92.1% | 91.8% |
| 141.5–150 | 89.9% | 89.9% | 90.0% |
| 150.5 and up | 89.6% | 88.8% | 88.6% |

### 6.3 Walk-forward: line, then line plus pace

| Rung set | Rows | Line vs pooled rate, Brier × 100,000 (z) | Pace added to the line (z) |
|---|---:|---:|---:|
| YES Over − 15 | 11,305 | −9.5 (−1.1) | −4.4 (−0.9) |
| YES Over − 20 | 11,305 | −5.2 (−0.6) | −0.6 (−0.4) |
| YES Over − 25 | 11,305 | −2.8 (−0.6) | +0.1 (0.1) |
| NO Over + 20 | 11,305 | −0.7 (−0.1) | −0.7 (−0.4) |
| 90% class | 45,220 | −2.1 (−0.6) | −0.2 (−0.3) |
| All rungs | 90,440 | −2.2 (−0.6) | −0.5 (−0.4) |

YES Over − 20, out-of-sample calibration by line third: the pooled rate says 90.7%, 90.6%, 90.6% where the legs hit 91.6%, 89.8%, 89.1%. The line model says 92.1%, 90.7%, 88.7%. It is better centred in each third, but the Brier gain is not significant, and by season it is +1.1, −14.7, +15.4 (2026-27 is worse: the high-line third hit 90.0% this season against 89.3% for the low-line third).

**Reading.** Pace carries no tail-width information beyond the closing total. The line-scale effect is a 1 to 3 point spread across thirds on the under tail. It is a note for our own rung-to-probability map, not an edge against a quote: CLA-162 §6.1 found real Kalshi college total legs at 90¢+ hit 89.9%, 90.7%, 89.4% across pace terciles at the same ask, so the market already prices the width. College legs are also excluded from live tickets.

---

## 7. Spread boosters and heavy favourites

Fewer possessions should make a favourite less reliable and a spread tail wider relative to the line. Over four seasons it does not show.

| Pace third | Games | SD of margin vs spread | Favourite covers spread − 10 | Favourite covers spread − 15 | Underdog covers + 10 | Underdog covers + 15 |
|---|---:|---:|---:|---:|---:|---:|
| Slow | 5,252 | 11.03 | 80.0% | 91.0% | 83.3% | 92.2% |
| Middle | 4,898 | 11.06 | 82.1% | 92.0% | 82.7% | 91.2% |
| Fast | 5,130 | 11.33 | 81.4% | 91.4% | 82.2% | 91.0% |

The absolute margin miss rises 0.14 points per SD of pace (z 2.4), which is 0.3 points of SD between thirds. No alt-spread rung orders by pace.

Heavy favourites (no-vig closing win probability 85%+, 2,881 games) won 93.1% against 91.0% implied. That overall gap is the known understatement of favourites by proportional de-vigging, not a pace effect: by pace third they won 93.0%, 93.6%, 92.8% against 90.9%, 90.8%, 91.1% implied, and the slope of win-minus-implied on pace is −0.2 points per SD (z −0.4). One post hoc cell: the slope on tempo mismatch is −1.1 points per SD (z −2.1). It is one of about 20 spread cells and gets a tag, not a rule.

---

## 8. Player legs: protected star floors and NO ceilings

College player props have no market price on disk, so, as in CLA-162 §8.1, the market stand-in is the implied team total (`total/2 − team spread/2`) relative to the team's as-of scoring norm. Rotation players: 5+ earlier games, 24+ as-of mean minutes, 10+ as-of mean points. 79,680 player-games (23,992, 24,577, 24,802 and 6,309 by season). Legs are set relative to each player's own as-of mean.

### 8.1 Raw, by opponent tempo third

| Leg | Slow opponent | Middle | Fast opponent |
|---|---:|---:|---:|
| Points ≥ 50% of own mean | 83.4% | 84.6% | 85.5% |
| Points ≥ 35% of own mean (91% class floor) | 91.1% | 91.7% | 92.2% |
| Points ≤ 180% of own mean (NO ceiling) | 95.0% | 94.3% | 93.5% |
| Rebounds ≥ 40% of own mean (6+ mean) | 91.4% | 91.8% | 92.0% |
| Rebounds ≤ 180% of own mean | 96.9% | 96.1% | 96.2% |
| Implied team total minus own norm | −3.7 | −1.2 | +1.3 |

This looks like the catalog's claim: a slow opponent costs a floor about a point and makes a ceiling 1.5 points safer. The last row shows why. Slow opponents are games where the market already expects the team to score 5 points fewer.

### 8.2 Walk-forward with the market in the baseline

Test seasons 2024-25, 2025-26 and 2026-27, each trained on all earlier seasons. Baseline: logistic on implied team total relative to norm and as-of minutes. Brier change × 100,000 when one feature is added (z).

| Leg | Test rows | Hit | Brier, pooled rate | Brier, market baseline | + opponent tempo | + pace vs own norm | + expected steal rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| Points floor, 50% | 55,688 | 84.4% | 0.13157 | 0.13079 | +0.4 (0.8) | −1.8 (−2.4) | −1.6 (−2.3) |
| Points floor, 35% | 55,688 | 91.5% | 0.07761 | 0.07728 | +0.1 (0.4) | −1.1 (−3.1) | −0.5 (−1.1) |
| Points ceiling, 180% | 55,688 | 94.3% | 0.05388 | 0.05359 | +0.2 (0.3) | −0.4 (−0.9) | −1.4 (−3.4) |
| Rebounds floor, 40% | 12,006 | 91.4% | 0.07835 | 0.07812 | −0.5 (−0.4) | −2.1 (−1.0) | +1.8 (1.3) |
| Rebounds ceiling, 180% | 12,006 | 96.4% | 0.03438 | 0.03427 | +1.0 (1.5) | +3.1 (2.8) | +0.1 (0.5) |

- **Opponent tempo adds nothing** to any floor or ceiling once the implied team total is in. The implied total itself improves the 35% floor by 33 × 10⁻⁵; no pace feature adds more than 3.
- **Two cells are statistically visible and economically nil.** A game expected to run faster than the team's own norm makes the floor slightly *less* safe (fold coefficients −0.008, −0.020, −0.033 per SD), which is at most 0.26 points per SD at a 91.5% leg and is the opposite of the catalog's premise. A high expected steal rate makes the points ceiling about 0.3 points per SD safer (coefficients +0.021, +0.037, +0.058). With 15 challenger cells in this table, neither is a rule.
- **The top class is calibrated in every third.** Floors the market baseline puts at 90%+:

| Opponent tempo third | Legs | Predicted | Hit |
|---|---:|---:|---:|
| Slow | 13,761 | 91.9% | 91.8% |
| Middle | 15,309 | 92.3% | 92.1% |
| Fast | 16,507 | 92.7% | 92.3% |

A suppressing opponent lowers a star's floor by exactly what the spread and total already say. This confirms CLA-162 §8.1 on thirteen times the sample. `*PROT` stays mandatory on every YES player prop; nothing here changes which floors to take.

---

## 9. NFL: re-test of F533-1 (pace widens the total miss)

CLA-533 fitted a pace-scaled normal spread on 2020–2023 and tested 2024–2026 (z −1.46 at ±14). I re-ran it as an expanding per-season walk-forward (test seasons 2022 to 2026, 1,075 games) under two designs.

| Design | Arm | ±14 rungs (2,150 rows), Brier × 100,000 (z) | All four rungs (4,300 rows) |
|---|---|---:|---:|
| Normal spread, baseline = constant training SD (CLA-533's design) | Pace-scaled SD | −34.0 (−1.9) | −38.7 (−2.4) |
| Same | Line-scaled SD | −7.6 (−1.6) | −8.2 (−1.7) |
| Logistic, baseline = empirical training hit rate | Pace | −0.9 (−0.1) | +5.1 (0.2) |
| Same | Pace centred on the season's earlier weeks | +18.3 (1.0) | +37.8 (1.7) |
| Same | Closing total | +0.5 (0.1) | +7.5 (0.5) |

The first design looks like confirmation (z −2.4 on all rungs). It is not. The constant-SD normal baseline predicts 85.7% on the ±14 rungs where they hit 87.5%, because a symmetric normal with the training SD is too wide for the under tail (YES Over − 14 hit 90.0% against 86.4% predicted). The pace arm's mean prediction is 86.7%: it wins by moving the average, not by sorting games. With an empirical baseline the gain is zero, and with pace centred within the season it is worse than the baseline. The fold coefficient on NO Over + 14 is negative in all five folds (−0.14 to −0.06) and still earns nothing.

As a frozen-cut flag (fastest third by the training seasons' cut; 422 fast, 653 other games):

| Leg | Fast | Rest | Difference (week-clustered z) |
|---|---:|---:|---:|
| NO Over + 10 | 75.8% | 79.5% | −3.6 (−1.3) |
| NO Over + 14 | 83.9% | 85.8% | −1.9 (−0.8) |
| YES Over − 14 | 90.3% | 89.9% | +0.4 (0.2) |

NO Over + 14, fast against rest by season: 86.0/86.9, 83.8/85.3, 89.6/81.4, 77.8/88.8, 80.0/85.7. The sign is negative in four of five seasons, the SD is wider in fast games (13.5 against 12.6 points), and the pooled gap is under 1 standard error. At the observed size, reaching a forward t of 3.0 would take roughly 5,000 more games. **Reject as a rule or a spread model; keep a post-mortem tag.**

A by-product worth keeping: on 1,075 NFL games from 2022 to 2026, YES Over − 14 hit 90.0% and NO Over + 14 hit 85.0%. The tails are not symmetric, so any symmetric-normal booster model overstates NO Over legs and understates YES Over legs at the same distance. Earlier briefs (CLA-691, CLA-812) reported the same skew.

---

## 10. Effect on each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Opponent tempo adds +0.1 × 10⁻⁵ Brier at the 91% class (55,688 test legs); calibrated within 0.4 points in every tempo third | None. `*PROT` mandatory on every YES prop, unchanged |
| Right-tail breakouts / NO ceilings | Raw 1.5-point ceiling effect vanishes with the implied team total in the baseline; steal-rate cell moves a ceiling 0.3 points per SD | None. No player NO ceiling traps, unchanged. If a safer rung is capped, switch player |
| Tail-total boosters | Steal flag retired; pace adds nothing beyond the line; NFL pace flag z −0.8 | None. Do not veto boosters on pace |
| Spread boosters | Alt-spread hit rates do not order by pace over 15,280 games | None |
| Dabble 16-leg accuracy | No college leg appears in graded Dabble history (CLA-162 §9.4); NBA slope was null there. Not re-tested: no new graded legs | None. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Swapping "flagged" college total legs for unflagged ones, which CLA-162 §11 costed at a 1.046× win-chance gain per swap, is now expected to gain nothing | Drop that swap from any planning arithmetic |
| Pre-bet audit | Suppression, pace, mismatch and steal-rate lines carry no information beyond the quote | Print at most the tags in §11.3; never a BLOCK |
| Post-mortem | "Slow game" or "high steal pressure" is not a valid cause for a missed leg | Use the tags only for counting |

---

## 11. Implementable output

### 11.1 Prototype (executed)

`CLA-928_scripts/build928.py` is the feature build and it ran (1.8 s for four seasons). Core of the as-of loop:

```python
for d in days_in_season:                      # ascending
    prior = games with game_day < d           # strictly earlier days only
    if len(prior) >= 60:
        mu = prior.tempo.mean()
        t = zeros(n_teams)
        repeat 8 times:                       # joint ridge solve, 3 games of shrinkage
            t[i] = sum(tempo - mu - t[opp]) / (n_i + 3)
        forced[i]  = (steals_by_i + muS * 700) / (opp_poss_i + 700)
        allowed[i] = (steals_on_i + muS * 700) / (own_poss_i + 700)
        for each game (h, a) on d:
            P   = mu + t[h] + t[a]
            mm  = abs(t[h] - t[a])
            sx  = (forced[h] + allowed[a] + forced[a] + allowed[h]) / 2 - muS
            cx  = (c[h] - c[a]) * (t[h] - t[a]) / 2
    add day d's box scores to the running sums   # after scoring the day
```

`analyze928.py`, `analyze928b.py` and `nfl928.py` hold every test in this report; their printed outputs are saved beside them.

### 11.2 Thresholds

| Item | Value | Status |
|---|---|---|
| Probability adjustment from any tempo, pace or turnover feature | 0 | Active (do nothing) |
| Steal-under flag cut | 0.10333, both teams 4+ earlier games | **Retired**; log only if the CLA-252 feed is already running |
| College line thirds for the tail-width note | under 141.5 / 141.5–150 / 150.5+ | Tag only |
| NFL fast-pace tag | As-of season-centred pace at or above the top-third cut of earlier seasons | Post-mortem tag only |
| Leg probability | Re-quoted Kalshi mid, `min(model, mid)` where a model exists | Unchanged |

### 11.3 Shadow-output schema

One row per game per pregame snapshot. It is an audit record; no builder reads it back.

```json
{
  "schema": "cla928.tempo_audit.v1",
  "asof_utc": "2027-01-05T18:05:00Z",
  "sport": "ncaab",
  "event_id": "ESPN event id",
  "n_prior_home": 12, "n_prior_away": 11, "features_ok": true,
  "exp_pace": 67.6, "tempo_mismatch": 2.1, "pace_control_cx": 0.4,
  "exp_steal_rate": 0.0946, "steal_flag_frozen": false, "steal_flag_status": "retired_cla928",
  "close_total": 148.5, "line_third": 1,
  "nfl_fast_pace_tag": null,
  "prob_adjustment": 0.0,
  "stake_delta_usd": 0.0,
  "action": "log_only",
  "graded": {"final_total": null, "graded_utc": null}
}
```

### 11.4 Promotion and reopening criteria

Standing order: forward t-stat of 3.0 or more, paper-tested on single contracts, shown to Blaine first.

| Item | Reopen or promote only if |
|---|---|
| Steal-under flag | On released forward games: 400+ flagged and 700+ unflagged, flagged minus unflagged on YES Over − 20 at −3.0 points or worse with date-clustered z ≤ −3.0, **and** the same sign in the current season's January to March games. CLA-162's bar of z −2.0 is withdrawn: three earlier seasons at z −0.9 mean a z of −2 forward would more likely be noise |
| Line-scaled under tail (college) | Use inside our own total-tail model only if a forward Brier gain on YES Over 15–25 rungs reaches z ≤ −3.0 and holds in 3 of 4 consecutive half-seasons. It may only lower a probability below the mid, never raise one above it |
| NFL fast-pace over tail | No promotion path. Roughly 5,000 more games would be needed at the observed size. Post-mortem tag only |
| Any other tempo feature | Closed. A further pass needs new released outcomes or play-by-play possession lengths for earlier seasons, not another cut of the same games |

---

## 12. Red-team notes and caveats

- **Multiple testing.** This pass ran about 520 cells: 72 flag cells, 225 slope cells, 90 walk-forward cells, 20 line cells, about 30 player cells, about 25 spread cells and about 55 NFL cells. The largest |z| values (pace on the under tail, −3.5; pace against own norm on the 35% floor, −3.1; steal rate on the ceiling, −3.4) are what 520 looks produce a few of, and each is either explained by the line or worth under 0.3 points.
- **Closing book changes by season** (ESPN BET, then DraftKings). The README states these closes are retrospective provider evidence, not contemporaneous quotes. They are fair as a closing baseline; they say nothing about what a Kalshi quote was.
- **Synthetic rungs.** Every college tail leg here is a fixed distance from the close, not an offered Kalshi rung. The tests measure whether a feature shifts the outcome distribution, which is the necessary condition. Real-leg evidence remains CLA-162 §6 and §7.4.
- **Possession-length split not rebuilt** for earlier seasons (§3.2).
- **Box-formula possessions** differ from CLA-162's play-by-play count; §3.3 shows the flag input still matches.
- **College player legs have no market price.** The implied team total is a stand-in, as in CLA-162.
- **NFL pace file** is CLA-533's extract; I did not rebuild it and did not verify its as-of construction beyond the `hn`/`an` prior-game counts.
- **Not verified:** whether the CLA-252 shadow feed is running; the Dec 28+ forward rows (sealed); NBA, NHL, NCAAF and MLB were not re-tested because no new unsealed data exists for them since CLA-533 and CLA-626.
- **Seal check.** The first exploratory read printed two rows of `games.parquet` from 2022 and two rows of `team_box_2026.parquet` from April 2026. No row dated December 27, 2026 or later was displayed or used.

## 13. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/CLA-928_scripts/build928.py` | As-of feature build, four seasons, seal at load (executed) |
| `.../CLA-928_scripts/ncaab928_feat.csv` | 19,467 game rows with as-of features, close and result; newest game December 23, 2026 |
| `.../CLA-928_scripts/analyze928.py`, `analyze928.out`, `res928.json` | Flag tables, slopes, monthly walk-forward, pace terciles, spreads |
| `.../CLA-928_scripts/wf928.csv.gz` | Out-of-sample predictions, 9 features × 8 rungs × 11,305 games |
| `.../CLA-928_scripts/analyze928b.py`, `analyze928b.out`, `res928b.json` | Line-scale tests and player-leg walk-forward |
| `.../CLA-928_scripts/nfl928.py`, `nfl928.out`, `res928_nfl.json` | NFL F533-1 re-test under two designs |
