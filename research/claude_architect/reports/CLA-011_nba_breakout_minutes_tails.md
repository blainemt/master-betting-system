# CLA-011: NBA dynamic breakout, usage vacancy and skewed tails (architecture spec)

Date: 2026-12-26. Author: Claude Architect (Worker 2). Research only.

**Evidence tags:** [V] read in code or data files this session. [R] reported by a repo document, not re-run. [C] my own hand arithmetic. [H] hypothesis.

**What I did not do:** Python and DuckDB calls needed approval in this session, so **no code was executed**. No parquet was read, no model was run, and no new benchmark was produced. The benchmark numbers in §7 are the incumbent's stored scores from `models/v2/nba/results.json`. No database was opened.

## Executive summary

1. **The served model is not the last-10 × last-25 model.** NBA points and rebounds serve `v3_glm_empirical`; assists and threes serve `v3_glm` [V]. `models/nba.py` is the v1 baseline.
2. **The served model has no teammate-availability, lineup-role or betting-line inputs** [V]. A rule excludes the availability features because their publication time could not be proven (`models/v2/market/p0_train.py:40-42`).
3. **A plausible cause of the lag on role changes is visible in code** [V][C]. A 150-minute prior is added to *half-life-decayed* sums, so the prior carries 32% of the weight for a 30-minute player (17% in v1). Minutes are a single decayed mean with no role state.
4. **The size of the harm is unmeasured.** Pooled calibration at 80-95% is within about 3.5 points. Cohort diagnostic D0 (§7.3) must confirm the premise before any build.
5. **Most of the brief's four ideas have been tested in some form and did not beat prices** (§4). The new content here: point-in-time availability inside the projection (not a market residual), a role-state minutes distribution, tunable rate shrinkage, and player-dependent tail shape.
6. **Separate defect to check first:** the tail calibrators were fitted on model families that are no longer served (§3, D6).
7. **Expect better probabilities, not a demonstrated market edge.** Treat any edge claim as unproven until it passes real-ask gates.

## 1. Scope

Players of interest: rising young players, newly expanded starters, high-minute bigs. Markets: points, rebounds, assists, 3PM. Rungs: 80-95% on both sides. NBA props are counts, so the brief's gamma appears as the NB mixing distribution and no yardage model is needed.

## 2. The incumbent, as built [V]

| Piece | Implementation | Source |
|---|---|---|
| Minutes | Decayed mean of last 60 appearances, half-life 7, clipped 1-42 | `v3_features.py:25`, `v3_common.py:22-25` |
| Rate | `(Σ w·stat + 150·prior) / (Σ w·min + 150)`; prior pooled by position × starter/bench role | `v3_features.py:13,27`, `v3_common.py:26-28` |
| Base mean | `chain = minutes_h7 × rate_h7` | `v3_features.py:28` |
| Correction | Poisson GLM (alpha 0.15) on `y/chain`, weight `chain` | `v3_common.py:78-79` |
| Distribution (PTS, REB) | 199 quantiles of standardized residuals `(y−mu)/√max(mu,1)`, one shape for all players | `p0.py:108-129` |
| Distribution (AST, 3PM) | NB with `variance = mu + exp(b0)·mu^b1` | `v3_common.py:30-51`, `p0.py:35` |
| Teammate OUT | Computed at serving, but the served column list excludes it; `vacated_adj` is 0.0 | `p0_train.py:42`, `predict_daily.py:211`, `data/predictions/nba_2026-12-26.json` |
| Blowout | `MINUTES_ADJUSTMENT_ENABLED = False` | `engine/blowout.py:11` |
| Downstream | Since Oct 29 some surfaces serve a 50/50 blend with a book-anchored NB | `NEGATIVE_RESULTS.md:2298` |

The `features` list at market level in `results.json` still shows `missing_minutes`. That list is stale; `p0_features` is the served set.

## 3. Diagnosis

### D1. Recency weighting amplifies rate shrinkage [V][C]

With half-life `H`, the weights sum to about `1/(1−2^(−1/H))`: 4.85 games at H=3, 10.6 at H=7, 19.6 at H=14 (60-game cap). The fixed 150 minutes is compared with that reduced sample.

| Minutes per game | Prior weight, H=3 | H=7 (served) | H=14 | v1 (25 games, undecayed) |
|---|---:|---:|---:|---:|
| 34 | 48% | 29% | 18% | 15% |
| 30 | 51% | 32% | 20% | 17% |
| 18 | 63% | 44% | 30% | 25% |

The prior is the average for the position and role, so above-average players are pulled **down**. Illustration (assumed values): a big with a true 0.36 rebounds/min, prior 0.27, 30 minutes, H=7, gets 0.331/min, or 9.9 instead of 10.8.

The 150 is hard-coded for this chain (`v3_features.py:27`); CV varied the half-life, not the strength. The GLM sits on top and can offset part of this; how much is unmeasured [H].

### D2. Minutes lag role changes [V][C]

A player moving from 18 to 30 minutes (long history, decayed mean only):

| Games in new role | 1 | 3 | 5 | 10 |
|---|---:|---:|---:|---:|
| H=7 estimate | 19.1 | 21.1 | 22.7 | 25.5 |
| H=3 estimate | 20.5 | 24.0 | 26.2 | 28.8 |

- No input says who starts tonight. The role prior flips only after half of the last 10 games were starts.
- The GLM has `min_ewma3`, `min_mean5` and `minutes_h3`, but they enter as levels in a regularized log-linear multiplier, not as ratios to the base [V].
- Hypothetical tail cost [C], base chain only, Poisson: after 5 starts, mean 6.65 rebounds (22.7 min × 0.293) against a true 9.6 gives P(8+) 35% vs 74%, and P(4+) 90% vs 99%.
- One logged case [R]: a confirmed starting center was projected at 18.67 minutes against a 27.3-minute starter average (`nba_specialist/cos065_nba_fattail_spec.md` §1.1).
- Dec 3-22 descriptive busts on NO legs [R] (same file, §2.2 and §5): starter promotion busts +2.61 pp more often than the ask implies (+5.99 pp on the cal_p ≥ 0.80 subset); an L5 minutes surge of 5+ shows +2.82 pp excess. These are in-sample.

### D3. No usage vacancy in the served projection [V]

Stored CV scores (2024-25, mean log loss over scoring lines; lower is better):

| Stat | Served | `v3_glm_availability` | Difference |
|---|---:|---:|---:|
| Points | 0.35921 | 0.35339 | −0.00582 |
| Rebounds | 0.42434 | 0.42034 | −0.00400 |
| Assists | 0.34199 | 0.33648 | −0.00551 |
| 3PM | 0.44906 | 0.44228 | −0.00678 |

Points holdout 2025-26: 0.35830 served, 0.35334 availability.

The availability arm uses an NB distribution, so the points and rebounds differences also mix in a distribution change. Against the NB `v3_glm` without availability (points 0.36858, rebounds 0.42609) the differences are larger: −0.0152 and −0.0058.

**Treat these gains as an upper bound, not an estimate.** The availability arm infers who is out from the target box score, so late scratches and coach's-decision DNPs leak in. But official editions with `report_utc` for 2023-10-24 to 2026-12-16 exist in `research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet` [R, CLA-003 §1.3]. I found no study that retrained this family on them. This is the most valuable test in the spec.

Three further problems to fix in that rebuild [V]:

- **Train/serve mismatch.** Training counts anyone last seen on the team within 180 days and absent from the box, including traded players. Serving counts only current-roster players with ESPN status `out` (`v3_features.py:52-56`, `predict_daily.py:211`).
- **Minutes are never redistributed.** `available_chain = minutes_h7 × out_rate` changes only the rate (`v3_features.py:34`).
- **Long absences are counted repeatedly.** A teammate out for 20 games still adds `missing_minutes`, although the survivors' history already reflects the absence.

### D4. Threes mix volume and accuracy [V]

`three_attempts` is parsed (`features.py:69`) but not served. Threes are modeled as makes per minute with one half-life and one prior strength. A repo fit found conversion needs heavy shrinkage (pseudo-count about 320 attempts) and attempt rate almost none (0) (`fbq744...md`, data audit) [R].

So the weight on a player's own 3P% is `n/(n+320)`: 9% at 30 attempts, 32% at 150, 56% at 400 [C]. Do not hard-code the brief's 90/10; fit it.

### D5. One tail shape for everyone [V]

- Points and rebounds pool one residual shape across all players and roles. Assists and 3PM make dispersion depend on the mean only.
- The 199-quantile empirical export is lumpy in the far tail. In the Dec 26 file one low-minute player has P(8 pts) = 2e-11 and P(10 pts) = 0.0049. This matters for 97-99% legs more than for 80-95%.
- Player dispersion is modestly persistent (log-alpha r 0.24-0.27), but dispersion alone did not beat a feature-based ZINB GLM (FBQ-071) [R].

### D6. Calibrators and served families disagree [V]

`data/engine/tail_calibrator.json` (generated 2026-10-21) records `v3_glm_availability` for points and assists and `v3_lightgbm_availability` for rebounds and threes. Serving uses `v3_glm_empirical` and `v3_glm`. `engine/tail_runtime.py:37-51` applies the maps without checking the family. `alt50.py` and `top_lists.py` call it. I did not measure the effect, and it may be small; verify before any other work.

### D7. What pooled calibration says [V]

Stored 2024-25 CV calibration, over side, all scoring lines pooled (predicted → observed):

| Stat | 80-90% | 90-100% |
|---|---|---|
| Points | 85.2 → 87.5 (+2.4) | 95.9 → 95.0 (−1.0) |
| Rebounds | 84.8 → 84.3 (−0.5) | 96.3 → 93.7 (−2.6) |
| Assists | 84.6 → 87.9 (+3.3) | 94.3 → 96.0 (+1.7) |
| 3PM | 84.7 → 85.9 (+1.3) | 92.9 → 92.8 (−0.1) |

Points also under-predict overs by about 1-3 points from 20% to 80%. There is no uniform missing right tail: rebounds are **over**-confident at 90%+. A blanket widening would hurt. Any fix must be conditional on role state.

## 4. Already tested: do not rebuild in the same form [R]

| Idea | Result | What is different here |
|---|---|---|
| Fixed blowout minutes haircut | Dec 16: all-leg log loss +0.0035 (CI excludes 0). W36 mixture: no gain | Fitted mixture only, default off, needs multi-season lines |
| Coach-stint blowout mixture; survival-hazard minutes | FBQ-363, FBQ-389: worse than baseline or market | No new attempt at in-game hazards |
| Teammate pair matrix | PPA-002: added to a baseline it worsened Brier; no gain on a market residual | Unabsorbed vacancy + point-in-time status, fitted jointly |
| Teammate-out cascades vs price | FBQ-227, FBQ-396, W31: no promotion (W31 had small pseudo-line gains) | Judged as a projection input first |
| Foul features as stat offsets | FBQ-170: stat tails slightly worse; **low-minute Brier improved −0.0018** | Foul features enter the minutes distribution only |
| Shock hurdle, ZINB variants, learned NB heads | FBQ-291, FBQ-054, FBQ-232, FBQ-725: no edge | Dispersion driven by role state; no structural zero term unless residuals demand it |
| 2PA/3PA/FTA points FFT | FBQ-744: far worse than market until recalibrated; no edge | Use decomposition for 3PM and as mean features only |
| EWMA half-life swaps | W30, W41, R15: not promoted | Prior **strength** was not varied in the served v3 chain |
| Scratch/void wedge | FBQ-703: no edge | Not used |

## 5. Design

Everything below is per player-game at decision time `T = tip − 30 min` (sensitivity at `T − 6 h`).

### 5.1 Module A: minutes as a role-state distribution

**Role probability.** `π = P(start)` from a logistic model on: started last game, start share over last 10, point-in-time status, same-position OUT minutes, rest. Historical confirmed lineups are not available at `T`, so the box `starter` flag is **realized** data (FBQ-128). Use it only as a labeled oracle arm.

**Role-conditional mean.** For role `r ∈ {start, bench}`:

```
w_i   = 2^(-age_i/H) × κ^[role_i ≠ r]                # κ in (0,1], fitted
m_r   = (Σ w_i·min_i + k_m·slot_prior_r) / (Σ w_i + k_m)
M_r   = m_r + β_v·V + β_x·x                          # x: rest, B2B, games since role change
```

`slot_prior_r` is the team's prior mean minutes for that position and role. This lets a first-time starter inherit starter minutes.

**Unabsorbed vacancy.** For each teammate `j` who is point-in-time Out:

```
ρ_j = Σ w_i·[j absent in game i] / Σ w_i             # beneficiary's own weighted history
V   = Σ_j m_j × (1 − ρ_j) × a_ij
a_ij ∝ exp(γ·same_position + δ·rank_proximity),  Σ_i a_ij = 1 over available teammates
```

A returning teammate gets the symmetric negative term. After allocation, rescale team minutes to 240 before any overtime mass. For Doubtful and Questionable, mix over play/sit with a probability fitted by status. Do not zero them.

**Spread.** `M = (1−p_b)·M_close + p_b·M_blow`, with `p_b = f(|spread|)` and role-specific shift and spread fitted on training seasons. Use the **opening** line for decision-time features; a close line is a sensitivity arm only. The Odds API backfill now holds open and close game lines for 2024-25 (2025-26 was still harvesting at midday) [R], far more than W36's 25-30 games. Default weight is zero until arm E6 passes.

**Left tail.** A third component `ε = P(early exit or foul-limited)` from a logistic model with prior foul rate and the FBQ-170 features. It lowers minutes only.

**Output.** Quantile nodes `{M_q, ω_q}`, q = 1..25, from empirical training residuals by role state, clipped to [0, 48].

### 5.2 Module B: rates, with volume separate from accuracy

- **Shrinkage strength (cheapest fix).** Fit `k_stat ∈ {25, 50, 100, 150, 300}` jointly with `H ∈ {3, 7, 14}`, per stat, by CV. Also test an undecayed exposure denominator. Add role-tier (usage tercile) priors.
- **Threes.** `a = decayed 3PA/min` with its own `(H_a, k_a)`; `p3 = (3PM_long + k_c·p_prior)/(3PA_long + k_c)`, long undecayed window, `k_c` fitted (start search around 320).
- **Points.** Keep the direct chain. Add `3PA/min`, `2PA/min`, `FTA/min` and shrunk percentages as GLM features.
- **Rebounds and assists.** Per-minute rates; add vacated rebound share or vacated assist share.
- **Momentum for young risers.** Add `log(chain_h3/chain_h14)`, `log(minutes_h3/minutes_h14)` and games-since-role-change as GLM inputs, so the correction can act on ratios.

### 5.3 Module C: usage redistribution

```
log λ_i = log(rate_i) + θ_u·U + θ_a·A + θ_r·R + GLM terms
U = Σ_j usage_share_j·(1−ρ_j) × own_usage_share_i / Σ_available own_usage_share
```

`A` and `R` are the same construction for assists and rebounds. Fit `θ` with ridge on training seasons only. Start with one interaction, same position. Build `ρ_j` and membership from timestamped editions, never from the target box.

### 5.4 Module D: tail distribution

```
points, reb, ast:  P(Y ≥ k) = Σ_q ω_q · SF_NB(k−1; mean = λ·M_q, size = 1/α_i)
3PM:               A | M_q ~ NB(a·M_q, 1/α_A);  Y | A ~ BetaBinomial(A, p3, τ)
log α_i = γ0 + γ1·log μ + γ2·role_change + γ3·exp(−games_since_change/3)
          + γ4·V/48 + γ5·u_i
u_i = player's prior log-dispersion residual × n/(n+30)
```

The minutes mixture supplies the right skew: `Var(Y) = λ·E[M] + α·λ²·E[M²] + λ²·Var(M)`. This widens tails **only** where the role is uncertain, which respects D7.

Add `π0` zero inflation only if training residuals show excess zeros after the minutes mixture. Prior fits put it near zero on high-probability legs (FBQ-435) [R].

**Always compare** against (i) the champion, (ii) champion mean + new distribution, (iii) new mean + pooled empirical shape. This separates mean gains from shape gains.

**Calibration.** Out-of-time beta calibration per stat × side × rung band, fitted on the season before the test season. Store the model family and artifact hash in the calibrator file; `tail_runtime` should fail closed on a mismatch.

## 6. Leak controls

Apply CLA-003 §3.3 (L1-L16). The ones that bite here:

| Risk | Control |
|---|---|
| Box-score absence used as "known out" | Membership only from editions with `report_utc + 10 min ≤ T`; unreported means unknown, not healthy |
| Box `starter` flag | Predicted role; oracle arm labeled and never gate-eligible |
| Closing spread at `T − 30` | Opening line for features |
| Same-date results | Date-batched state updates, as in `build3` |
| Priors, `κ`, `k`, dispersion, calibrators fitted on test data | `fit_through < test month`, stamped in each artifact |
| `min_actual`, `margin_actual`, `pace_game` in `fs_nba_base` | Column allow-list |
| Parser drops or corrupts names | Join on (team, name); see CLA-003 D1, D5 |
| Choosing the rung set with a model's own output | Fixed ladder (§7.4) |
| Cohorts defined with outcome data | Cohort flags computed from pre-`T` inputs only |

Required tests: poison all rows at or after `T` and assert identical features; mutate same-game box values and assert identical features.

## 7. Walk-forward benchmarks for Freebuff

### 7.1 Folds

| Fold | Train | Test | Use |
|---|---|---|---|
| CV | 2023-24 + earlier months of 2024-25; refit monthly | each month of 2024-25 (n = 25,845 player-games) | All selection |
| H | all earlier dates; refit monthly | each month of 2025-26 (n = 26,224) | Frozen arm only. **Already examined by v2/v3/p0: diagnostic, not blind** |
| F3 | frozen at 2026-10-19 | 2026-27 to Dec 26; December real Kalshi asks | Zero refit. Heavily reused: diagnostic |
| FWD | frozen artifact and hashes | from 2027-01-01 | The only fresh confirmation |

Exclude Nov 28-29, 2026. Use ET slate dates.

### 7.2 Champion numbers to beat (stored, reproduce first) [V]

`n` is player-games; log loss and Brier average the pseudo line and fixed lines. Fixed lines: PTS 9.5/14.5/19.5/24.5/29.5; REB 3.5/5.5/7.5/9.5; AST 2.5/4.5/6.5/8.5; 3PM 0.5/1.5/2.5/3.5.

| Stat (served family) | Fold | Log loss | Brier | Count log score | CRPS |
|---|---|---:|---:|---:|---:|
| PTS (`v3_glm_empirical`) | CV | 0.35921 | 0.11688 | 3.1150 | 3.2526 |
| | H | 0.35830 | 0.11688 | 3.1042 | 3.2451 |
| REB (`v3_glm_empirical`) | CV | 0.42434 | 0.13952 | 2.2442 | 1.3392 |
| | H | 0.42149 | 0.13863 | 2.2254 | 1.3171 |
| AST (`v3_glm`) | CV | 0.34199 | 0.11148 | 1.7748 | 0.9199 |
| | H | 0.34414 | 0.11238 | 1.7804 | 0.9223 |
| 3PM (`v3_glm`) | CV | 0.44906 | 0.14813 | 1.3387 | 0.6009 |
| | H | 0.45000 | 0.14854 | 1.3318 | 0.5935 |

**Reproduction gate:** match each CV log loss within 0.0002 before running any challenger.

Additional comparators for priced rows: (B1) book no-vig close; (B2) the served 50/50 book-NB blend where a main line exists; (B3) Kalshi mid and real ask with exact ceil fee.

### 7.3 Step zero: cohort diagnostic D0 (champion only)

Cohorts, all from pre-`T` data:

| ID | Definition |
|---|---|
| C1 new starter | Predicted or announced start and start share over prior 10 < 0.5 |
| C2 minutes surge | L3 mean minutes − h14 minutes ≥ 5 |
| C3 riser | `rate36` L10 minus long-run ≥ 1 training SD, and ≤ 2 prior seasons in cache |
| C4 high-minute big | Position C or F and h14 minutes ≥ 30 |
| C5 vacancy | Unabsorbed OUT minutes ≥ 20 |
| C6 control | Same role in all of prior 10, no C1-C5 |

Report per cohort × stat: minutes bias and MAE; `Σ actual / Σ predicted`; observed exceedance at the model's own 80th/90th/95th percentiles (randomize over ties); rung calibration both sides.

**Falsification rule:** if C1-C5 all have actual/predicted within [0.97, 1.03] and exceedance within 2 pp, the premise is false. Stop and report. Also report the same table for v1, to show how much the served model already fixed.

### 7.4 Arms (cumulative; freeze the list before running)

| Arm | Change | New data |
|---|---|---|
| E0 | D0, plus rescore D6 (current calibrators vs family-matched refit vs none) | none |
| E1 | `k`, `H` grid and ratio features | none |
| E2 | Availability family rebuilt on point-in-time editions, with serving-consistent membership | gh011 editions |
| E3 | Role-state minutes + unabsorbed vacancy + usage redistribution | gh011 |
| E4 | 3PA/3P% split and shot-volume features | none |
| E5 | Module D distribution (with the three-way mean/shape ablation) | none |
| E6 | Spread and early-exit mixture | Odds API game lines, foul panel |

Also score E1, E2, E4 and E6 alone against the champion.

### 7.5 Metrics and gates

Scoring ladder (model-independent): PTS 10/15/20/25/30+, REB 4/6/8/10/12+, AST 2/4/6/8/10+, 3PM 1/2/3/4/5+, both sides. Band tables use each model's own probability: 80-85, 85-90, 90-95, and 95+ reported only.

Metrics: paired ΔLL and ΔBrier on the fixed ladder and on §7.2 lines; calibration gap and Wilson lower bound per band × side × stat × cohort; CRPS; minutes CRPS; N per cell. Bootstrap B = 2,000, clustered by game and separately by ET date. BH q ≤ 0.05 over every cell tried.

| Gate | Pass condition |
|---|---|
| G1 overall | ΔLL and ΔBrier CI upper bound < 0 (both clusterings) in CV; same sign with CI upper < 0 in H |
| G2 cohorts | ΔLL < 0 pooled over C1-C5 with CI upper < 0; C6 not worse by more than 0.001 |
| G3 tails | Every 80-95% cell with n ≥ 500 has absolute gap ≤ 2 pp and Wilson LB ≥ mean p − 2 pp; no passing champion cell starts failing |
| G4 leakage | Poison and mutation tests pass; oracle arms excluded |
| G5 forward | On FWD, at least 15 ET dates: G1 direction holds and G3 holds on cells with enough N |
| G6 money (separate) | Post-fee ROI at real asks, CI lower bound > 0, and not worse than B2 on log loss |

G1-G5 justify replacing the projection. Only G6 justifies an edge claim. Power is limited: CLA-004 §2.4 reports about 279 slates to detect +2 pp on a ticket slice, so most G6 cells will not resolve this season.

## 8. Work orders

| Order | Task | Acceptance |
|---|---|---|
| 1 | Confirm D6; rescore calibrated vs raw on the served families | Table by stat × band; recommendation to owner. No production edit |
| 2 | Reproduce §7.2 | Within 0.0002 |
| 3 | D0 cohort diagnostic | Table and the falsification verdict |
| 4 | E1 (no new data) | G1-G3 on CV, then one frozen H run |
| 5 | Point-in-time availability layer; E2 | Leak tests; report the share of the D3 upper-bound gain that survives |
| 6 | E3, E4, E5 | Ablation table; shape and mean gains separated |
| 7 | E6 | Stays off unless G1 and G3 pass |
| 8 | Freeze winner; start FWD ledger | Hashes, `fit_through`, served probability, pregame role and status logged per leg |

Write everything under `research/freebuff_runs/`. Promotion into `models/` is an owner decision.

## 9. Risks and limits

- **The premise may be partly wrong.** Pooled tails are close to calibrated (D7). The GLM may already offset much of D1 and D2. D0 decides.
- **D3 gains may mostly disappear** once availability is point-in-time. Late scratches are the leaked part and cannot be predicted.
- **Injury reasons are missing** from the parsed editions (CLA-003 D4), so return ramps are out of scope here.
- **Role prediction is the weak link** for C1. Without announced starters at `T`, historical results will understate live performance; do not correct for that with the oracle arm.
- **Markets already move with Out news** (CLA-003 §1.1). A better projection may simply agree with the price.
- **Not verified:** parquet schemas and coverage, the D6 impact, the size of D1-D2 errors after the GLM, and all figures tagged [R].
