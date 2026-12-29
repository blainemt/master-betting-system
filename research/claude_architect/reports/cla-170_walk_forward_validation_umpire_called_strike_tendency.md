# CLA-170 — Walk-Forward Validation: Umpire called-strike tendency

**Catalog item:** MLB-06 (`research/discovery/niche_micro_stats_catalog.md:102`), "prior umpire called-strike rate on borderline pitches; apply only after the assignment is public".
**Author:** Claude Architect, Worker 8 (parallel runner). **Written:** 2026-12-27, 01:10 PST.
**Scope:** MLB only. The feature does not exist in NBA, NFL, NHL, NCAAB or NCAAF, and no other sport is touched.
**Status:** research only. Nothing here places a bet, edits production code or opens a database.

---

## 1. Verdict and summary

**Verdict: REJECT for promotion.** Umpire called-strike tendency should not gate, veto, select or re-price any leg in 2027 builds. It stays where CLA-095 put it: a logged shadow number with zero weight.

The evidence, in order of weight:

1. **The tendency is real but small.** Across 6,878 games in 2024–2026, a plate umpire's earlier record predicts walks (z = 4.1, the only favourable result that survives a multiple-testing correction over 52 tests) and, weakly, strikeouts (z = 1.7). The strikeout slope was +0.18 in 2024, +0.24 in 2025 and 0.00 in 2026, the first season under the ball-strike challenge system.
2. **It does not move 90%+ legs by an amount three seasons can see.** Between the top and bottom thirds of umpires, YES 2+ strikeout floors differed by +0.90 points (SE 0.59), NO 8+ ceilings by +0.33 (SE 0.88), NO 9+ by +0.26 (SE 0.65) and NO 10+ by −0.47 (SE 0.48), on 12,240 starts. None reaches z = 2. Two of the three NO-ceiling differences have the wrong sign for the mechanism.
3. **Real prices show nothing to take.** On 3,120 real 2026 Kalshi YES floors quoted at 85c or more, hit rate minus mid was −0.02, −0.38 and +0.30 points by umpire third. On 6,658 NO ceilings it was +0.27, −0.86 and −0.85. Dropping the low third of umpires would have raised the realized floor hit rate by 0.02 points.
4. **Used at face value the index does harm.** Adding it at full weight to a strikeout model made Brier worse at the 6+, 8+ and 9+ rungs (z = −3.2, −3.1, −2.3). At the best weight tried, the 2+ floor gained 0.000018 of Brier on a base of 0.0600, three parts in ten thousand.
5. **The size is bounded from two directions.** The public pitch-level spread and the outcome variance split both put a one-SD umpire at 0.04 to 0.08 strikeouts per starter. That is 0.15 to 0.5 points on a 2+ floor if his tendency were known exactly. Detecting the measured effect at z = 2.5 needs about 35 seasons; the best case for a perfect pitch-level index needs 6.
6. **Tail totals have the best-looking number and it is still short.** Total minus close fell 0.39 runs per index unit (z = −2.5, same sign in 2024 and 2025). It fails the multiple-testing correction, exceeds what the variance split allows, and has no 2026 test. NO Over close+6.5 hit 88.9%, 89.7% and 90.6% by third (difference +1.8, SE 1.3).

What this session did and did not do:

- **No new model fit was run.** The runner refused Python and DuckDB, and the multi-season plate-umpire tables are zstd parquet. The walk-forward numbers are from an executed run that already existed on disk (CLA-096's `bt_mlb_ump.py`, 2026-12-26 22:44 PST). I read that script line by line (§4.2) and recomputed every derived figure from its output with jq.
- **The exact catalog feature has not been tested by anyone.** The executed run used an outcome-level index (strikeout residuals). The pitch-level index that MLB-06 describes has one executed cell (FBQ-833, §5.6) and a one-day sample. A single-feature pitch-level run is written and unexecuted (`CLA-170_scripts/cla170_ump_cs_walkforward_proto.py`).
- **That owed run cannot change the verdict for gates and vetoes.** Its best case is an effect under one point per leg (§6). It can only decide whether a capped mean shift inside the strikeout and walk models is worth carrying.

Evidence labels used below:

| Label | Meaning |
|---|---|
| [W96] | Read from `CLA-096_scripts/out_mlb_ump.json`, the executed walk-forward. Not re-executed here |
| [F833], [F529] | Read from the FBQ-833 and FBQ-529 result JSON files |
| [C] | Computed in this session with jq from the files above; programs in `CLA-170_scripts/README.md` |
| [R95] | Taken from the CLA-095 report without recomputation, unless marked verified |
| [A] | Assumption |

---

## 2. Scope and standing rules

- Six core sports only. This brief concerns MLB; nothing here extends to another sport.
- Every Kalshi parlay keeps Protected Picks on, and every YES player prop carries *PROT. A strikeout floor under any umpire is still a YES player prop with *PROT.
- Dabble slips are exactly 16 legs.
- When a safer ceiling rung is at its exposure cap, the builder switches to a different pitcher. An umpire flag never justifies a tighter rung on the same pitcher: the term moves a rung by under one point and a one-rung step moves it by 4 to 14 points (§5.2, §5.3).
- Leg ranking is by true hit probability and calibration. Quote value is reported only as hit rate against mid and ask.
- Stakes are in dollars (§7.2).
- MLB is out of season. There are no placed MLB strikeout legs in any ledger [R95, CLA-165 note], so "real legs" below means real 2026 Kalshi quotes with known results, not our tickets.

---

## 3. Feature definitions

Three different things have been called "umpire tendency" in this repo. They are not interchangeable.

| | Feature | Definition | Multi-season data | Tested on legs |
|---|---|---|---|---|
| A | **Catalog MLB-06** | Called strikes over takes inside a band around the zone edge, as of the day before, shrunk | None. No multi-season table holds pitch locations | One day only (§5.10) |
| B | Pitch-level proxy | `oz_called / oz_pitch` for the plate umpire, shrunk at 300 pitches, minus the league rate (FBQ-833 `ump_zone_expansion_index`) | `fbq529_work/sc_agg/ug_2023..2026.parquet` | One cell, 2026 Kalshi high rungs (§5.6) |
| C | Outcome-level index | Sum of earlier game residuals over (games + 9), for starter strikeouts, starter walks and runs (CLA-096) | `fbq529_work/games_*.parquet`, `box_starters_*.parquet` | Full walk-forward (§5.1–5.8) |

Two defects in B matter for anyone reusing it:

- `oz_pitch` and `iz_pitch` count every pitch in or out of the zone, swings included (`fetch_statcast_agg.py:37-40`). The rate falls when batters chase more, with no umpire involved.
- The index is not centred. Its 2023–2025 mean is −0.0156 and its 40th and 60th percentiles are −0.0162 and −0.0111 [F833]. In 2026 the "wide" cell held 7,753 legs and the price-matched "narrow" cell 671.

Definition C as executed [W96, from the script]:

```
per game g on date d, season S (regular season, final, plate umpire known, two starters):
  pK_i    = (K_i,prior + 0.225·150) / (BF_i,prior + 150)        starter i, starts in S and S−1 before d
  kres_g  = Σ_i (K_i − BF_i·pK_i) − league mean of that sum, season to date before d
  bbres_g, rres_g likewise for walks (league prior 0.082) and total runs
per umpire u before date d:   n_u = prior plate games since 2023-03,  idxK_u = Σ kres / (n_u + 9)
evaluated: seasons 2024–2026, n_u ≥ 20, starters with ≥ 5 prior starts for rung tests
thirds:   cut points from index values of earlier seasons only
```

Definition for the owed pitch-level run (prototype, unexecuted):

```
takes_g     = pitches_g − swings_g          swings = whiffs, fouls, balls in play (pg_*.parquet, summed by game)
r_take(d,S) = league called strikes / league takes, season to date before d,
              blended with last season's final rate over the first 150 games
cs_take_g   = called_g − takes_g · r_take                                   primary proxy
cs_zone_g   = (oz_called_g − oz_pitch_g·r_oz) + (iz_called_g − iz_pitch_g·r_iz)   secondary proxy
idx_u(d)    = Σ_{games of u before d} cs / (n_u + K),   K ∈ {9, 30, 100, 300};  primary: cs_take, K = 30
```

Both proxies ignore where the pitch crossed. On the one day with locations, the raw called-strike-per-take rate showed no spread between games at all (§5.10), so the primary proxy may fail its own persistence test. If it does, that is a statement about the proxy. Feature A then waits for the Statcast re-pull (CLA-095 ticket U2).

---

## 4. Walk-forward design

### 4.1 Design as executed [W96]

| Item | Setting |
|---|---|
| Games | 9,568 regular-season games 2023–2026 with a plate umpire and two starter lines; 2023 is burn-in |
| Evaluation | 6,878 games in 2024–2026 whose umpire had 20 or more earlier plate games |
| Splits | Expanding. Every baseline, league mean and index uses strictly earlier dates. Third cut points come from earlier seasons |
| Starter rows | 12,240 (five or more earlier starts) |
| Real legs | 2026 Kalshi strikeout quotes, pre-game, width under 5c: 3,120 YES legs with ask ≥ 0.85; 6,658 NO legs with NO ask ≥ 0.85 |
| Totals | 3,778 games with a clean close, 2024 to August 2025 |
| Errors | Clustered by date; leg slopes also by game |
| Placebo | Plate umpires shuffled among games within a season, 300 times |
| Index check | Mean 0.012, SD 0.41 strikeouts per game: centred |

### 4.2 Audit of the script (read in full in this session)

| # | Check | Finding |
|---|---|---|
| 1 | Look-ahead | None found. Pitcher history, league means and umpire sums are updated after each date's rows are scored; both games of a doubleheader see the prior day's state |
| 2 | Centring | Passed (above). An earlier uncentred version produced a false Brier gain at z = 3.3, per the CLA-096 notes |
| 3 | Shrink constant | 9 games, a pitch-level value. The outcome data imply 230 to 390 (§5.1). Thirds are therefore ranked partly on noise. This costs power; it does not bias a contrast. Not re-run |
| 4 | History depth | Starts in 2023, so no umpire has more than about 120 prior games. Index reliability tops out near 120/(120 + 394) = 0.23 [C] |
| 5 | Poisson base in the Brier test | Under-dispersed: predicts 94.41% on 2+ against 93.30% realized, and 13.57% on 8+ against 15.03%. Gains are relative to that base |
| 6 | Price floor | Real-leg cells are 85c and up, not 90c and up |
| 7 | Total rungs | `total − close < 6.5` is a different rung for whole-number and half-run closes (the CLA-121 parity trap). Levels are a blend; the contrast between thirds is unaffected |
| 8 | Residual | Conditional on realized batters faced, so it measures strikeouts per batter, not length of outing |
| 9 | Placebo resolution | 300 shuffles: the smallest attainable one-sided p is 0.0033 |
| 10 | Not output | Rung and leg cells by season. The 2026-only leg result for all starts is unknown |

---

## 5. Results

### 5.1 Does the tendency persist and reach outcomes?

Slopes of the game outcome residual on the as-of index, 6,878 games, 552 date clusters [W96]:

| Outcome (both starters, per game) | Index | Slope | SE | z | r |
|---|---|---:|---:|---:|---:|
| Strikeout residual | strikeouts | +0.155 | 0.091 | 1.71 | 0.021 |
| Walk residual | walks | +0.381 | 0.092 | 4.14 | 0.049 |
| Runs residual | runs | +0.141 | 0.097 | 1.45 | 0.017 |
| Runs residual | strikeouts | −0.363 | 0.130 | −2.78 | −0.033 |
| Runs residual | walks | +0.424 | 0.216 | 1.97 | 0.022 |

By season [W96]:

| Season | Games | Strikeout slope (SE) | Walk slope (SE) |
|---|---:|---:|---:|
| 2024 | 2,251 | +0.176 (0.146) | +0.439 (0.140) |
| 2025 | 2,329 | +0.238 (0.145) | +0.212 (0.163) |
| 2026 | 2,298 | +0.001 (0.189) | +0.487 (0.179) |

The 2026 strikeout slope is 0.21 below the pooled 2024–2025 value of 0.207 (SE of the difference 0.215, z = −0.96) [C]. That is not a significant break. It is the direction the challenge system predicts (`research/quirky_edges/REGIME_CHANGES.csv` row RC24: "fewer missed strikes, umpire-zone angles shrink"), and the walk slope did not fall.

Stability across seasons, 232 umpire-season pairs with 15 or more games in each [W96; z values C]:

| Outcome | Year-to-year r | z of r | True SD between umpires (per game) | One-season reliability | Implied shrink (games) |
|---|---:|---:|---:|---:|---:|
| Strikeouts | 0.090 | 1.36 | 0.156 | 0.067 | 394 |
| Walks | 0.177 | 2.68 | 0.121 | 0.111 | 229 |
| Runs | 0.107 | 1.62 | 0.237 | 0.072 | 365 |

Only walks show a between-umpire spread that is itself significant. The strikeout spread of 0.156 per game has a lower bound of zero.

**Consistency check [C].** If the true spread is τ and game noise is σ, the regression slope on an index `Σ / (n + 9)` should be `((n + 9)/n) · τ² / (τ² + σ²/n)`:

| Prior plate games n | 20 | 40 | 60 | 100 | 150 | 250 |
|---|---:|---:|---:|---:|---:|---:|
| Expected strikeout slope | 0.07 | 0.12 | 0.16 | 0.22 | 0.30 | 0.41 |
| Expected walk slope | 0.12 | 0.18 | 0.24 | 0.33 | 0.42 | 0.54 |
| Expected runs slope | 0.08 | 0.12 | 0.16 | 0.23 | 0.31 | 0.42 |

With 20 to about 120 prior games available, the observed slopes (0.155, 0.381, 0.141) sit inside or just above the expected ranges. The slope test and the variance split are two readings of the same small signal, and they agree. The implied correlation between the index and an umpire's true strikeout effect is 0.155 × 0.41 / 0.156 = **0.41**, and one SD of the index is worth **0.032 strikeouts per starter**.

### 5.2 Protected YES floors, all starts

12,240 starter rows, 2024–2026, by third of the umpire strikeout index [W96]. Hit rate in percent, date-clustered SE in brackets. The last two columns are what the mechanism predicts for the same contrast [C]: `2.18 SD × strikeouts per SD × P(K = k − 1)`, with P(K = k − 1) from all-starts rung tables for 2025–2026 [F529] (6.2%, 10.8%, 13.9%).

| Rung | Low third (n 3,359) | Middle (n 5,188) | High third (n 3,693) | All | High − low | SE | z | Predicted, measured index | Predicted, perfect index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| YES 2+ | 92.47 (0.44) | 93.79 (0.34) | 93.37 (0.40) | 93.30 | +0.90 | 0.59 | 1.51 | +0.43 | +1.02 |
| YES 3+ | 82.49 (0.63) | 83.85 (0.51) | 83.70 (0.62) | 83.43 | +1.21 | 0.88 | 1.37 | +0.75 | +1.76 |
| YES 4+ | 69.07 (0.79) | 70.18 (0.61) | 69.75 (0.72) | 69.75 | +0.68 | 1.07 | 0.64 | +0.96 | +2.27 |

- All three differences have the mechanism's sign. None is distinguishable from zero or from the prediction.
- The pattern is not monotone: the middle third hit best at every rung.
- **A veto of the low third** would have lifted the 2+ floor from 93.30% to 93.62% (+0.32 points) while discarding 27% of legs [C]. Low against the rest is 1.15 points (SE 0.51, z = 2.2), a contrast chosen after seeing the table. On real 2026 legs the same veto was worth +0.02 points (§5.5).
- A one-rung step from 2+ to 3+ costs 9.9 points; from 3+ to 4+, 13.7. The umpire contrast is a tenth of a rung.

### 5.3 NO ceilings, all starts

Same rows [W96]. A high-strikeout umpire should make a NO ceiling *less* safe, so the predicted difference is negative. P(K = k − 1) is 9.2%, 5.9% and 3.9% [F529].

| Rung | Low third | Middle | High third | All | High − low | SE | z | Predicted, measured index | Predicted, perfect index |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO 8+ | 84.70 (0.65) | 85.10 (0.50) | 85.03 (0.60) | 84.97 | +0.33 | 0.88 | 0.37 | −0.64 | −1.50 |
| NO 9+ | 91.37 (0.48) | 91.50 (0.40) | 91.63 (0.44) | 91.50 | +0.26 | 0.65 | 0.40 | −0.41 | −0.96 |
| NO 10+ | 95.95 (0.34) | 95.89 (0.29) | 95.48 (0.34) | 95.78 | −0.47 | 0.48 | −0.98 | −0.27 | −0.64 |

Two of three have the wrong sign. All are within about one SE of both zero and the prediction. There is no NO-ceiling veto here. One rung down the ladder is worth 6.5 points (8+ to 9+) and 4.3 points (9+ to 10+), many times any umpire difference.

### 5.4 Brier by rung

Poisson rung probabilities with the starter mean shifted by `w × index / 2`, 12,240 rows. Gain is base Brier minus adjusted Brier, so positive helps [W96]:

| Rung | Hit % | Base predicted % | Base Brier | Gain at w = 1.0 (z) | Gain at w = 0.5 (z) | Gain at w = 0.15 (z) |
|---|---:|---:|---:|---:|---:|---:|
| K ≥ 2 | 93.30 | 94.41 | 0.06000 | +0.000034 (0.5) | +0.000042 (1.2) | +0.000018 (1.8) |
| K ≥ 3 | 83.43 | 84.58 | 0.12992 | −0.000049 (−0.3) | +0.000092 (1.2) | +0.000052 (2.2) |
| K ≥ 4 | 69.75 | 69.84 | 0.19570 | −0.000442 (−1.7) | +0.000021 (0.2) | +0.000057 (1.5) |
| K ≥ 6 | 38.27 | 36.46 | 0.21473 | −0.000950 (−3.2) | −0.000199 (−1.4) | −0.000001 (0.0) |
| K ≥ 8 | 15.03 | 13.57 | 0.11915 | −0.000449 (−3.1) | −0.000121 (−1.7) | −0.000015 (−0.7) |
| K ≥ 9 | 8.50 | 7.40 | 0.07396 | −0.000192 (−2.3) | −0.000048 (−1.1) | −0.000005 (−0.4) |
| K ≥ 10 | 4.22 | 3.77 | 0.03909 | −0.000019 (−0.4) | +0.000010 (0.5) | +0.000007 (1.1) |

- The weight 0.15 equals the measured regression slope (0.155), so that column is the properly shrunk term. Its best result is 0.000018 (SE 0.000010) on the 2+ floor, 0.03% of the base Brier. The mechanism predicts about 0.000004 for this index and 0.000024 for a perfect one [C]; the observed value is 1.4 SE above the first and inside that range. Whichever is right, the gain is negligible.
- Taken at face value (w = 1.0) the term **hurts** every ceiling rung from 6+ to 9+. Two of those harms survive the multiple-testing correction (§5.9). An unshrunk umpire number must never enter a ceiling probability.
- The base model's own calibration error on the 2+ floor is 1.1 points. That is larger than any umpire effect in this report.

### 5.5 Real 2026 Kalshi legs at 85c and above

Pre-game quotes, width under 5c, joined to an eligible start (31,676 quotes with a game; 3,434 did not join). Third cut points −0.201 and +0.195 from 2023–2025 index values [W96; pooled rows C].

**YES floors** (YES ask ≥ 0.85): 3,120 legs, 1,776 games, 181 dates.

| Umpire third | Legs | Hit % | Mid % | Hit − mid | SE | Hit − ask |
|---|---:|---:|---:|---:|---:|---:|
| Low | 841 | 89.06 | 89.08 | −0.02 | 1.10 | −1.03 |
| Middle | 1,402 | 88.80 | 89.18 | −0.38 | 0.91 | −1.40 |
| High | 877 | 89.62 | 89.32 | +0.30 | 1.12 | −0.74 |
| All | 3,120 | 89.10 | 89.19 | −0.09 | | −1.11 |

High minus low: +0.32 points (SE 1.57, z = 0.21). Slope of (hit − mid) on the index: +0.031 per unit, SE 0.016 by date (z = 1.97), SE 0.017 by game (z = 1.77).

**NO ceilings** (NO ask ≥ 0.85): 6,658 legs, 2,158 games, 184 dates.

| Umpire third | Legs | Hit % | Mid % | Hit − mid | SE | Hit − ask |
|---|---:|---:|---:|---:|---:|---:|
| Low | 1,798 | 91.43 | 91.16 | +0.27 | 0.88 | −0.60 |
| Middle | 3,034 | 90.31 | 91.17 | −0.86 | 0.71 | −1.74 |
| High | 1,826 | 90.25 | 91.10 | −0.85 | 0.84 | −1.74 |
| All | 6,658 | 90.60 | 91.15 | −0.55 | | −1.43 |

High minus low: −1.12 points (SE 1.22, z = −0.92). Slope −0.007 per unit (SE 0.013, z = −0.53).

Reading [C]:

- **The mid is calibrated in every floor cell to within 0.4 points.** The price is the better forecast; the umpire third adds nothing visible to it.
- The floor slope's point estimate is too large to be the umpire. The strikeout slope implies at most `0.155 / 2 × 0.10 = 0.008` of probability per index unit (0.10 is the high-side sensitivity of an 89% leg to one strikeout of mean; a Poisson leg gives 0.087). The 2026 strikeout slope alone allows at most 0.019 at its upper 95% bound. The observed 0.031 is four times the first and 1.7 times the second, and 1.3 SE above the first. It is one of 52 tests.
- **A veto of the low third** leaves the kept legs at 89.12% against 89.10% for all legs: +0.02 points of realized hit rate for giving up 27% of floors. Against the mid, the vetoed third was the better group (−0.02 against −0.12 for the rest).
- NO ceilings under low-strikeout umpires hit 1.1 points better than the rest (91.43% against 90.29%, SE about 1.0). The sign matches the mechanism and the size is noise. Keeping only that third would discard 73% of NO-ceiling legs.
- The largest Brier gain that per-third offsets could give, fitted in sample, is 0.000008 on floors and 0.000025 on ceilings, against Brier levels near 0.097 and 0.085. That is under 0.03% even with hindsight.
- Every cell hit below its ask (−0.6 to −1.7 points). That is the usual ask premium on 90% legs (CLA-103, CLA-125) and has nothing to do with the umpire.

### 5.6 The pitch-level proxy on real Kalshi high rungs

FBQ-833's cell uses definition B on YES legs two or more rungs above the pitcher's main line, 2026 [F833]:

| Set | Legs | Pitcher-games | Games | YES hit % | Mid % | Ask % | Hit − mid | Brier (mid) | NO-side hit % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Wide umpire (index ≥ prior 60th percentile) | 7,753 | 3,158 | 1,745 | 12.28 | 11.81 | 12.73 | +0.47 | 0.1043 | 87.72 |
| Narrow umpire, price-matched (≤ prior 40th) | 671 | 276 | 148 | 13.86 | 11.71 | 12.69 | +2.15 | 0.1144 | 86.14 |

- Wide minus narrow: −1.58 points in hit rate, SE 2.16 counting each pitcher-game once (z = −0.7) [C]. A wide zone should raise high-rung YES hits; the sign is the opposite and the test cannot tell.
- **Right-tail YES legs:** under a wide umpire they hit 12.28% against a 12.73% ask. No umpire cell is a reason to buy a strikeout ceiling YES.
- **NO ceilings:** the NO side hit 87.72% under wide umpires and 86.14% under narrow ones, again the wrong way round for a veto.
- The cell is unbalanced (7,753 against 671) because the index is uncentred (§3). It should not be reused as built.

Models that carry the umpire terms inside a larger bundle do worse than the price. Over all 28,604 real 2026 strikeout legs, n-weighted Brier is 0.16119 for the Kalshi mid, 0.16652 for FBQ-833's base model and 0.16770 for the model that adds 43 features including eight umpire terms [C from F833]. At the 2+ floor: 0.0931, 0.0965, 0.0970. The bundle result does not isolate the umpire; it shows that nothing in the bundle rescued it.

### 5.7 Tail-total boosters

3,778 games with a clean closing total, 2024 to August 2025, 322 date clusters [W96]. Residual = final total minus close.

| Regressor | Slope (runs per index unit) | SE | z |
|---|---:|---:|---:|
| Strikeout index, pooled | −0.390 | 0.157 | −2.48 |
| Strikeout index, 2024 (n 2,188) | −0.342 | 0.195 | −1.75 |
| Strikeout index, 2025 (n 1,590) | −0.464 | 0.268 | −1.73 |
| Walk index | +0.591 | 0.275 | 2.15 |
| Runs index | +0.119 | 0.117 | 1.02 |

Tail legs by third of the strikeout index (cut points from 2023):

| Leg | Low third (n 998) | Middle (n 1,626) | High third (n 1,154) | All | High − low | SE | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO Over close + 4.5 | 80.96 (1.21) | 80.57 (0.96) | 83.80 (1.06) | 81.66 | +2.84 | 1.61 | 1.77 |
| NO Over close + 6.5 | 88.88 (0.97) | 89.67 (0.74) | 90.64 (0.85) | 89.76 | +1.76 | 1.29 | 1.36 |
| NO Under close − 4.5 | 87.27 (1.02) | 86.78 (0.87) | 86.48 (0.98) | 86.82 | −0.79 | 1.41 | −0.56 |

Reading:

- This is the most suggestive block. Signs match the mechanism everywhere (high-strikeout umpire, fewer runs, safer NO Over, less safe NO Under), both seasons agree, and the shuffled-umpire placebo gives p = 0.007 for the slope.
- It still fails. The analytic p of 0.013 ranks seventh of 52 tests against a threshold of 0.0067 (§5.9). The slope is larger than the variance split allows: with a true runs spread of 0.237 and an index-to-truth correlation of 0.41, the most the slope can be is 0.24 runs per unit, which is 0.10 runs per index SD against 0.16 observed [C]. CLA-096 called the number "probably overstated"; this is the arithmetic behind that.
- At the bound, the difference between extreme thirds on NO Over close+6.5 is at most 0.57 points, and on close+4.5 at most 1.0 (run densities 0.027 and 0.048 per run [R95]) [C]. The observed 1.76 and 2.84 are about one SE above.
- **There is no 2026 test.** The closes end in August 2025, before the challenge system. The strikeout slope's fall to zero in 2026 (§5.1) is a direct warning against carrying a 2024–2025 totals result into 2027.
- The closes are a six-book retail consensus, not a sharp close.
- No cell is a 90%+ booster on its own evidence: the only cell at 90% is the high third at close+6.5, 90.64% on 1,154 games.

`research/live_snipe/tail_total_boosters.py` (BP-88; 1,281 lines when read at 01:05 PST on 2026-12-27) has no MLB branch and no umpire check. None should be added on this evidence. If an MLB branch is built, an unknown plate umpire must not fail closed the way the NHL referee check does.

### 5.8 Placebo

Plate umpires shuffled within season, 300 times [W96]:

| Statistic | Observed | Placebo mean | Placebo SD | z | One-sided p |
|---|---:|---:|---:|---:|---:|
| Walk slope | +0.381 | −0.007 | 0.111 | 3.49 | 0.003 |
| Total-minus-close slope on strikeout index | −0.390 | +0.002 | 0.176 | −2.22 | 0.007 |
| Strikeout slope | +0.155 | −0.014 | 0.101 | 1.68 | 0.060 |
| NO Over close + 6.5, high − low (points) | +1.76 | −0.06 | 1.32 | 1.39 | 0.083 |
| YES 3+, high − low (points) | +1.20 | −0.02 | 0.88 | 1.39 | 0.103 |

The placebo SDs are slightly larger than the analytic SEs (0.176 against 0.157 for the totals slope), so the clustered z values above are, if anything, generous.

### 5.9 Multiple testing [C]

`out_mlb_ump.json` holds 52 slope, contrast and Brier-gain tests (11 mechanism slopes, 27 rung tests, 6 real-leg tests, 8 totals tests). Bonferroni threshold 0.00096; Benjamini-Hochberg thresholds 0.0010, 0.0019, 0.0029, 0.0038, 0.0048, 0.0058, 0.0067 for ranks one to seven.

| Rank | Test | z | Two-sided p | Passes at 5% false discovery |
|---:|---|---:|---:|---|
| 1 | Walk slope, pooled | 4.14 | 0.00003 | Yes (also Bonferroni) |
| 2 | Brier harm, K ≥ 6, full weight | −3.22 | 0.0013 | Yes |
| 3 | Walk slope, 2024 | 3.14 | 0.0017 | Yes |
| 4 | Brier harm, K ≥ 8, full weight | −3.09 | 0.0020 | Yes |
| 5 | Runs residual on strikeout index | −2.78 | 0.0054 | No |
| 6 | Walk slope, 2026 | 2.72 | 0.0065 | No |
| 7 | Total minus close on strikeout index | −2.48 | 0.013 | No |
| 19 | Strikeout slope, pooled | 1.71 | 0.087 | No |

After correction two facts stand: an umpire's walk history predicts walks, and an unshrunk strikeout index damages ceiling-rung probabilities. No leg-level benefit survives.

### 5.10 One day with pitch locations

2025-07-04, 15 games, 2,267 takes (`CLA-070_scripts/r_umpire.json`) [C]:

| Measure | Takes | Called-strike rate | Chi-square across 15 umpires (14 df) | SD of game rates | Binomial SD |
|---|---:|---:|---:|---:|---:|
| Borderline takes | 769 | 40.83% | 17.51 (p about 0.23) | 7.76 points | 6.94 points |
| All takes | 2,267 | 31.89% | 5.06 | - | - |

- One game holds about 51 borderline takes. Its rate has a sampling SD of 7 points, so 80% of the game-to-game variance is binomial noise. Fifteen umpire-games cannot separate umpires.
- The all-takes rate shows less spread than chance. A raw called-strikes-per-take number carries almost no umpire information without location. This is the caution on the prototype's primary proxy (§3).
- Among the 72 umpires with 100 or more plate games in the public career table, CALL per game has SD 0.90 and SELL per game SD 0.69 [C, verifying R95]. That public spread is the basis of the pitch-level size estimate in §6.

---

## 6. How large can the effect be, and what would it take to see it?

Two independent routes to the size of a one-SD umpire, per starter:

| Route | Chain | Strikeouts per starter | Share of a 4.69 mean |
|---|---|---:|---:|
| Pitch level [R95; spread verified C] | 0.69 extra called strikes per game × 0.20 strikeouts per call × 30% starter share | 0.041 (0.034 after Opening Day shrinkage) | 0.9% (0.7%) |
| Outcome level [W96, C] | True SD 0.156 per game across two starters | 0.078 | 1.7% |

They agree to within a factor of two, and the second has a lower bound of zero. A one-SD umpire, known exactly, is therefore worth [C]:

| Leg | Sensitivity (points per strikeout or per run) | One-SD umpire, pitch route | One-SD umpire, outcome route |
|---|---:|---:|---:|
| YES 2+ floor | 6.2 | 0.15 to 0.26 | 0.49 |
| YES 3+ floor | 10.8 | 0.31 to 0.44 | 0.84 |
| NO 8+ ceiling | 9.2 | 0.30 to 0.38 | 0.72 |
| NO 9+ ceiling | 5.9 | 0.24 to 0.27 | 0.46 |
| NO 10+ ceiling | 3.9 | 0.16 | 0.30 |
| NO Over close + 6.5 | 2.7 per run | 0.20 [R95] | 0.64 |

Every entry is under one point. The index actually available recovers 41% of that (§5.1).

Seasons of data needed for the top-against-bottom-third contrast to reach z = 2.5 [C]:

| Leg | With the measured outcome index | With a perfect pitch-level index |
|---|---:|---:|
| YES 2+ | 35 | 6 |
| YES 3+ | 26 | 5 |
| YES 4+ | 23 | 4 |
| NO 8+ | 35 | 6 |
| NO 9+ | 47 | 9 |
| NO 10+ | 59 | 11 |

Probability that the YES 2+ contrast passes z ≥ 2.5 [C]:

| Seasons evaluated | SE (points) | If the effect is the measured size (0.43) | If it is the best case (0.98) | If there is no effect |
|---:|---:|---:|---:|---:|
| 3 (what exists) | 0.59 | 4% | 20% | 0.6% |
| 6 | 0.42 | 7% | 44% | 0.6% |
| 10 | 0.32 | 12% | 70% | 0.6% |

A leg-level gate on this feature would fail four times in five even if the best case were true, and the regime changed in 2026. **Leg-level proof is not reachable before the feature's value has decayed.** Any future promotion must rest on the mechanism chain (pitch-level persistence, then a strikeout and walk response in the current regime), with leg results as a no-harm check only. CLA-095 §9 reached the same position from the pitch side; the executed outcome-side run now confirms it with data.

---

## 7. Verdict by leg role

### 7.1 Role table

| Role | Evidence | Size seen | Verdict |
|---|---|---|---|
| 90%+ legs, any class | §5.2–5.5 | Under 1 point, no z above 2 after correction | Reject as gate or selector |
| Protected YES floors (strikeouts 2+, 3+, *PROT) | 12,240 starts; 3,120 real legs | +0.90 (SE 0.59) all starts; +0.32 (SE 1.57) against mid on real legs | Reject. No veto, no rung change. *PROT unchanged |
| Right-tail breakouts (YES on high rungs) | 7,753 real legs under wide umpires | Hit 12.28% against ask 12.73%; wide − narrow −1.6 (SE 2.2) | Reject. Not a reason to buy a ceiling YES |
| NO ceilings (8+ to 10+) | 12,240 starts; 6,658 real legs | +0.33, +0.26, −0.47 all starts; −1.12 (SE 1.22) real legs | Reject. Unshrunk index harms Brier at 6+ to 9+ |
| Tail-total boosters | 3,778 games, pre-2026 only | +1.76 (SE 1.29) on NO Over close+6.5; slope z −2.5, fails correction | Reject. Shadow-log; re-test on 2026 closes |
| Dabble 16-leg accuracy | No MLB Dabble legs on disk | Same strikeout and walk marginals | Reject as a leg chooser |
| Combo multiplier efficiency | - | The term changes no quote and no multiplier | Not applicable |
| Pre-bet audit | §9.3 | - | Print-only line; never blocks |
| Post-mortem audit | §9.4 | - | Informational tag with a cap on attribution |
| Starter walk legs | Walk slope z 4.1; no walk-leg data | 0.06 walks per starter per SD | Not promoted; first candidate if walk legs are ever traded (§10, W5) |

### 7.2 What a correct umpire term would be worth, in dollars [C]

- **Kalshi combo, six legs at 93%, $25 stake.** Win probability 64.70%, fair payout $38.64. One leg improved by 0.4 points adds $0.11 of expected value; by 0.2 points, $0.05.
- **Dabble slip, 16 legs at 95%, $10 stake.** Sweep probability 44.01%. Two strikeout legs each better by 0.3 points make it 44.29%. At a fair payout of $22.72 that is $0.06.

These are the gains from being *right* about a one-to-two-SD umpire on the affected legs. Being wrong by the same amount costs the same. The level errors already documented are several times larger: the 2+ floor fell 1.5 points from 2025 to 2026 [R95], walk-forward models over-predicted it by 1.6 to 2.1 points [R95], and asks run 1.1 to 1.4 points above realized hit rates on these legs (§5.5).

---

## 8. Promotion criteria and status

Fixed before any further run. A term that passes C0 to C4 becomes a capped mean shift inside the strikeout and walk marginals (|Δ| ≤ 0.15 strikeouts per starter [R95]). C5 and C6 are the bars for any selector or booster use.

| # | Criterion | Pass rule | Status today |
|---|---|---|---|
| C0 | Availability | A timestamped officials snapshot before the decision time for ≥ 98% of games; first-seen lead time measured | **Not measurable.** No pre-game MLB officials snapshot exists on disk; posting time is unverified |
| C1 | Persistence of the called-strike index | Slope of game called-strike residual on the as-of index with t ≥ 4, positive in each season including the latest | **Not run** (parquet unreadable here). Public year-to-year r of 0.57 to 0.67 suggests a location-based index would pass [R95]; the raw take-rate proxy may not (§5.10) |
| C2 | Response | Strikeout residual slope: pooled z ≥ 2.5 by date, placebo p ≤ 0.01, positive in each of the last three seasons | **Fail** on the outcome index: z 1.71, placebo p 0.060, 2026 slope 0.00. Walks pass (z 4.14, p 0.003, positive in all three) |
| C3 | Leg calibration | On 90%+ floors and ceilings separately: Brier gain ≥ 0.0002 with z ≥ 2, no rung with a harm at z ≤ −2, calibration gap within ±1.0 point in each umpire third | **Fail.** Best gain 0.000018 (z 1.8); harms at 6+, 8+, 9+ when unshrunk |
| C4 | Against real prices | Slope of (hit − mid) on the index, z ≥ 2.5 by game, mechanism sign on floors and ceilings both, quote width under 5c | **Fail.** Floors z 1.77; ceilings z −0.53 |
| C5 | Selector or veto | A third-based veto lifts realized hit rate by ≥ 1.0 point with z ≥ 2.5 in two separate seasons and on real legs | **Fail.** +0.32 all starts (post hoc), +0.02 on real legs |
| C6 | Tail totals | Total-minus-close slope z ≥ 2.5 after correction, in pre-2026 and 2026+ data separately; NO Over contrast ≥ 1.0 point with z ≥ 2.5 | **Fail.** z −2.48 before correction, pre-2026 only; contrast +1.76 (SE 1.29) |
| C7 | Multiplicity | The deciding test passes Benjamini-Hochberg at 5% across every test in the run | Only walks and two Brier harms pass |

Under the null, one leg test passes z ≥ 2.5 by chance 0.6% of the time and at least one of six rung tests 3.7% of the time [C]. That is why C3 to C5 each require two conditions.

**What would change the verdict:** C1 passing on a location-based index, plus C2 passing for strikeouts in 2026 and 2027 separately. That would move the term to a capped mean shift. Nothing on the horizon reaches C5.

---

## 9. Implementable output

### 9.1 Owed run (prototype Python, unexecuted)

`CLA-170_scripts/cla170_ump_cs_walkforward_proto.py`. It reuses `CLA-096_scripts/bt_mlb_ump.py` for baselines and statistics, builds both proxies of §3 at four shrink constants, and reports C1, C2, rung cells **by season**, real legs at 85c+ and 90c+ with Brier per third, totals including close+8.5, a walk-forward response coefficient (fitted on earlier seasons only), and the placebo. Core logic:

```
rows  = bt.precompute()  joined to  ug_*.parquet  and game sums of pg_*.parquet.swing
for each date d (ascending):
    league rates r_take, r_oz, r_iz from season-to-date sums before d (blend with last season < 150 games)
    cs_take_g = called − takes·r_take ;  cs_zone_g = (ozc − ozp·r_oz) + (izc − izp·r_iz)
    idx_u     = Σ prior cs / (n_u + K)           read BEFORE adding today's games
    then add today's games to league sums and umpire sums
evaluate (2024–2026, n_u ≥ 20):
    C1: slope(cs_g on idx)      C2: slope(kres, bbres, rres on idx), by season
    thirds from earlier seasons' idx;  theta_S = slope(kres on idx) over seasons < S
    rung cells by third and season; Brier of Poisson(λ) against Poisson(λ + theta_S·idx/2)
    real legs: hit, mid, ask, Brier(mid) by third at ask ≥ 0.85 and ≥ 0.90; slope of (hit − mid), game clusters
    placebo: shuffle umpires within season, 300 times
first check on output: idx mean within 0.05 SD of zero
```

### 9.2 Shadow-output schema (`ump_cs_wf_v1`)

One JSON line per candidate leg, used for both the backfill and the 2027 live shadow. It is the leg-level companion to CLA-095's game-level `ump_shadow_v1` and shares its keys. Values below are placeholders showing types, not estimates.

```json
{
  "schema": "ump_cs_wf_v1",
  "mode": "shadow",
  "sport": "MLB",
  "game_pk": 0,
  "official_date": "2027-04-02",
  "season": 2027,
  "regime": "abs_2026",
  "decision_ts": "2027-04-02T20:10:00Z",
  "first_pitch_ts": "2027-04-02T23:05:00Z",
  "ump": {"hp_id": 0, "src": "posted", "first_seen_ts": "2027-04-02T19:45:12Z", "games_prior": 0},
  "idx": {
    "as_of_date": "2027-04-01",
    "cs_take": {"K": 30, "value": 0.0, "rank_pct_365d": 0.5},
    "cs_zone": {"K": 30, "value": 0.0, "rank_pct_365d": 0.5},
    "k_outcome": {"K": 300, "value": 0.0},
    "bb_outcome": {"K": 230, "value": 0.0},
    "league_cs_take_rate_asof": 0.0,
    "third": "mid",
    "third_cut_src": "trailing_365d"
  },
  "leg": {
    "leg_key": "KXMLBKS-...",
    "market": "pitcher_k",
    "side": "YES",
    "rung": 2,
    "prot": true,
    "role": "yes_floor",
    "p_base": 0.0,
    "theta": 0.0,
    "p_shadow": 0.0,
    "d_pp": 0.0,
    "bid": 0.0, "ask": 0.0, "mid": 0.0, "width": 0.0,
    "quote_ts": "2027-04-02T20:09:40Z"
  },
  "flags": [],
  "graded": {"hit": null, "actual": null, "hp_actual_id": null, "cs_take_resid_game": null, "takes": null, "called": null}
}
```

Rules:

- `src` ∈ `posted`, `rotation`, `final_backfill`, `unknown`. Backfill rows are marked `final_backfill` and are never counted toward C0.
- `role` ∈ `yes_floor`, `no_ceiling`, `right_tail_yes`, `tail_total_no_over`, `tail_total_yes_over`, `dabble_more`, `dabble_less`. `market` ∈ `pitcher_k`, `pitcher_bb`, `game_total`.
- `prot` is true on every YES player prop.
- `theta` is 0 and `p_shadow` equals `p_base` until C0–C4 pass. The row is logged either way so the thirds can be graded.
- `third` uses rank among umpires active in the trailing 365 days, never a cut-off carried over from another season.
- Weekly roll-up by `role` × `third`: legs, games, hit rate, mean `p_base`, mean `p_shadow`, mean mid, mean ask, Brier for base, shadow and mid, game-clustered SE.

### 9.3 Pre-bet audit line (print only)

```
MLB <away>@<home>  HP: <name> (src=<posted|rotation|unknown>, prior games <n>)  cs idx pct <0–100>  third <low|mid|high>
```

- Shown for information. No status, no block, no size change.
- `unknown` is the default and passes silently. An MLB leg must never fail closed on a missing umpire.
- `UMP_EXTREME` (information only): index in the top or bottom tenth of the trailing-365-day distribution with 20 or more prior games. Expected on about 20% of games; if it fires on fewer than 10% or more than 30% over 30 days, the centring is wrong.

### 9.4 Post-mortem rule

- Next morning, compute the game's `cs_take_resid_game` from final Statcast.
- Tag `UMP_TIGHT_GAME` when it is at or below −5.4 called strikes and `UMP_WIDE_GAME` at or above +5.4. That is two SDs of single-game noise for a location-adjusted count (noise variance 7.20 [R95]); re-estimate the SD for the raw proxy when the owed run lands [A].
- A tight game costs a starter at most 5.4 × 0.21 × 0.30 = **0.34 strikeouts** [C]. So the tag may be recorded as a contributing factor only on a floor that missed by exactly one strikeout, and never as the primary cause.
- By chance each tag fires on about 2.3% of games. A post-mortem that blames the umpire more often than that is rationalizing.

---

## 10. Tickets

| ID | Priority | Owner | Task | Done when |
|---|---|---|---|---|
| W1 | P1 | Freebuff or serial runner (Python) | Run the prototype of §9.1 | `out_ump_cs_wf.json` exists; index centred; C1 and C2 tables reported for both proxies |
| W2 | P1 | Same | Re-run `bt_mlb_ump.py` with the shrink constant at 300 games and with rung and leg cells split by season | Tables for 2024, 2025, 2026 separately; note whether the low-third floor gap (§5.2) appears in each |
| W3 | P1 | Same | Export `games_2023..2026.parquet` (`game_pk`, `official_date`, `hp_ump_id`) to JSONL (CLA-095 ticket U1, still open) | A jq-readable umpire key for every game; removes the Python dependency for totals work |
| W4 | P1 | Ops | From the first spring game, snapshot Stats API officials every 15 minutes from four hours before first pitch with a receive time (CLA-095 U4) | C0 measurable after seven game days |
| W5 | P2 | Strategy Lab | If starter walk legs are offered on Kalshi or Dabble in 2027, log `bb_outcome` and the leg in `ump_cs_wf_v1` from day one | 500 graded walk legs with the index attached |
| W6 | P2 | Strategy Lab | Before the queued FBQ-822 (umpire skill, status `queued`) runs: add this report's C0–C7 as its verdict rule, require a centred index and a 2026-only table | Brief amended |
| W7 | P2 | Whoever lands 2026 closes | Re-run the §5.7 totals block on 2026 games | Slope and third table for 2026; C6 decided |

No ticket touches production code.

---

## 11. Limitations

- **Not re-executed.** The central numbers were read from a saved output. I checked the script's logic and the internal consistency of its results (§5.1), not its arithmetic on the raw tables.
- **Outcome index, not the catalog feature.** §5.1–5.8 test an umpire's strikeout, walk and run history. The pitch-level feature has one unbalanced cell and one day.
- **Short history.** The index starts in 2023. Longer history would raise reliability but comes from the pre-challenge regime.
- **One season of real prices.** All real-leg results are 2026 Kalshi quotes at 85c and above; a 90c-and-above cut is in the prototype, not in the executed run.
- **Sensitivities are approximate.** Points per strikeout use all-starts rung tables and a Poisson identity; over-dispersion changes them by perhaps a quarter. The conclusions do not depend on that margin.
- **Totals.** Retail closes, mixed line parity, no 2026.
- **Post-hoc contrasts** (low third against the rest) are labelled as such and should not be cited as findings.
- **No Dabble or placed MLB legs exist**, so the Dabble and ticket-level rows of §7 are inferences from the marginals.

---

## Appendix A. Files

| Path | Role |
|---|---|
| `research/claude_architect/reports/CLA-096_scripts/out_mlb_ump.json`, `bt_mlb_ump.py` | Executed walk-forward and its script |
| `research/freebuff_runs/fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate.json` | Wide-umpire cell, rung calibration |
| `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.json` | All-starts rung hit rates by season |
| `research/freebuff_runs/fbq529_work/sc_agg/ug_*.parquet`, `pg_*.parquet`, `games_*.parquet`, `box_starters_*.parquet`, `kalshi_k_quotes.parquet` | Inputs for the owed run (zstd; unread here) |
| `research/claude_architect/reports/CLA-070_scripts/r_umpire.json` | One-day takes by game |
| `research/claude_architect/reports/CLA-095_scripts/um_leaderboard.jsonl` | Public career CALL and SELL |
| `research/claude_architect/reports/cla-095_mlb_umpire_skill_bum_and_called_strike_tendency_integration.md` | Design, shrinkage, availability tiers, `ump_shadow_v1` |
| `research/claude_architect/reports/CLA-170_scripts/` | Prototype and the jq programs used here |
