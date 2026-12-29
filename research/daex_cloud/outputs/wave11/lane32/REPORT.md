# Lane 32 — Cross-Sport Transfer Rules & Calibration Harness (CLA-520..534)

## 1. Scope, rules and guardrails

- Core six sports only: **NBA, NFL, NHL, NCAAB, NCAAF, MLB**. Soccer, tennis, UFC and every other sport are rejected with `NonCoreSportError`.
- Synthetic data **only**: no database, no secrets, no network calls, no git push, no PR.
- Pre-holdout cutoff: all rows are dated **2025-11-01 through 2026-12-26**, strictly before **2026-12-28**. Any date at/after `2026-12-28` (including the `2026-12-28..2027-02-25` holdout window) raises `HoldoutLeakageError`.
- Local lane branch: `daex/lane32-cross-sport-transfer-cla520-534`; all deliverables are under `outputs/lane32/` only.
- Runs on 4 CPU / 32 GB Linux using Python 3 stdlib only; deterministic seeds `320032` (data) and `320534` (bootstrap).

## 2. Deliverables

| File | Purpose |
|---|---|
| `outputs/lane32/transfer_features.py` | Pure-stdlib CLA-520..534 feature/transfer/conservation/anti-leakage library plus Kalshi/Dabble guards |
| `outputs/lane32/walkforward_harness.py` | Deterministic synthetic data generator, expanding-window chronological walk-forward, paired bootstrap CIs, BH FDR, JSON/CSV writer |
| `outputs/lane32/test_lane32.py` | 29 deterministic unit tests covering conservation laws, shrinkage, holdout/sport/leakage rejection, combo guards and BH math |
| `outputs/lane32/results_summary.json` | Compact metrics, full variant table, BH survivors, combo-guard smoke checks |
| `outputs/lane32/results_variants.csv` | Flat variant table (34 columns) for inspection |
| `outputs/lane32/REPORT.md` | This report: methods, verified vs hypothesized, transfer matrix, results, kills/candidates, preregistered OOS plan |

Reproduce:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane32 -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 outputs/lane32/walkforward_harness.py --bootstrap 200 --output-dir outputs/lane32
```

## 3. Methods

### 3.1 Synthetic dataset (verified generation)

- `walkforward_harness.generate_synthetic_dataset(seed=320032, n_per_sport=3600)` produces **7,200 rows**: 3,600 NHL player-prop rows and 3,600 NCAAB player-prop rows, chronologically interleaved over **2025-11-01..2026-12-26** (421 distinct dates).
- Holdout rows in dataset: **0**; sports present: `NHL`, `NCAAB`; positive outcome rate 0.511111 (baseline synthetic outcome, not real data).
- Injected structure:
  - NHL arena scorer bias: 20 arenas with sinusoidal true bias in `[-0.85, +0.85]` SOG paired residual; each row carries a home/away residual pair with noise (`home_residual - away_residual`).
  - NHL PP1 changes: random projected unit changes with only ~45% confirmed; the generator injects signal only on the confirmed-gated value.
  - NHL referee whistle variation: 25 crews with game penalty counts 3..8, shrunk toward prior 5.0.
  - NCAAB regimes: blowout margins/bench-minute variance, team-specific tempo, pregame shot-clock bucket distributions, rotation continuity, foul/FT bonus inputs.
  - Synthetic shot attempts satisfy `attempts = SOG + blocked + missed` for every NHL row; NCAAB pregame shot-clock counts sum to 100 for every row.
- Injected standardized log-odds effects (`TRUE_BETA`): CLA-520 0.22; CLA-522 0.28; CLA-524 0.16; CLA-526 0.16; CLA-527 0.12; CLA-528 0.11; CLA-529 0.12; CLA-530 0.20; CLA-531 0.16; CLA-533 0.10; CLA-534 0.12. Kill pads set to 0: CLA-521, CLA-523, CLA-525, CLA-532. (Feature scaling uses fixed predeclared centers/scales in `FEATURE_SPECS`, not fitted to outcomes.)
- Outcome: `y ~ Bernoulli(sigmoid(baseline_logit + sum_j TRUE_BETA_j * z_j + N(0, 0.30)))`, where `z_j` uses the fixed feature spec and every feature is computed strictly from rows dated before the target date.

### 3.2 Feature library coverage (CLA-520..534)

- **CLA-520** `shot_attempt_conservation`, `shot_conversion_feature`: enforces `attempts = SOG + blocked + missed` (or derives attempts from the three components), returns conversion rate and empirical-Bayes rolling conversion.
- **CLA-521** `opponent_block_rate_shrunk`, `opponent_block_rate_rolling`: `(blocks + k*prior)/(attempts + k)` over strictly prior games; rejects `blocks > attempts`.
- **CLA-522** `paired_arena_residual`, `arena_scorer_bias`, `apply_scorer_bias_adjustment`: home-minus-away paired residual per arena, shrunk by `sum(residuals)/(n + prior_strength)`, strictly prior dates.
- **CLA-523** `pp1_toi_share`, `pp1_toi_share_rolling`: bounded share `pp1_toi / total_pp_toi <= 1`; injury-shock guard resets the rolling segment on `injured` flag, zero TOI, or TOI drop > `shock_drop` of segment mean; shock rows excluded.
- **CLA-524** `pp1_change_delta`: confirmed-only gate returns 0 for unconfirmed projected changes; explicit `projected` gate available for ablation.
- **CLA-525** `penalty_drawing_rate`, `penalty_draw_rate_rolling`: empirical-Bayes per-60 (configurable exposure divisor) penalty-drawing rate.
- **CLA-526** `pp_value_adjustment`: zero uplift at/below reference PP1 share and penalty rate; monotone in excess PP1 share and penalty rate; capped multipliers; returns goal/SOG rate uplift.
- **CLA-527** `referee_whistle_rate`: crew-level shrinkage `(penalties + k*prior)/(games + k)`; raises `RefereeAssignmentError` unless `assignment_time < game_time`; uses strictly prior games.
- **CLA-528** `zone_start_shares`, `zone_start_shares_from_counts`: enforces `oz + nz + dz = 1.0` (share tolerance 1e-9) and positive count totals.
- **CLA-529** `empty_net_features`: enforces `0 <= late_en <= en <= total` and `late_en <= late_total`, `late_total <= total`; returns `en_share`, `late_en_share`, pull-timing tail ratio.
- **CLA-530** `poisson_cdf`, `probability_reach_bonus`, `foul_bonus_ft_uplift`: Poisson bonus probability from effective foul rate and half fraction; expected FT-attempt uplift.
- **CLA-531** `rotation_continuity`, `bench_depth_index`, `bench_depth_continuity_index`: cosine/overlap continuity plus effective depth `exp(entropy)` and composite index in `[0,1]`.
- **CLA-532** `bench_minutes_stability_rolling`: rolling variance/CV, stability `exp(-cv)`, blowout rate and blowout-risk penalty, prior games only.
- **CLA-533** `tempo_suppression_interaction`: symmetric geometric pace mean with below-average suppression term bounded by `max_suppression`.
- **CLA-534** `possession_length_features`: validates non-negative shot-clock bucket counts, shares conserve to 1.0, mean possession length, transition frequency (0-6s bucket share), entropy, total-variation and KL shift vs baseline distribution.
- **Anti-leakage helpers**: `strict_prior_rows` filters rows dated `< as_of_date` and raises `FutureLeakageError` on any row dated after target; same-day rows are excluded; `validate_row_date` rejects holdout dates.
- **Kalshi guards**: `validate_kalshi_combo` requires Protected Picks enabled, `*PROT` marker (in ticker or `prot=True`) on every **YES player prop**, and calls `validate_kalshi_stake` which accepts only positive dollar/USD stakes and rejects contracts/shares/units/percent fields or labels.
- **Dabble guard**: `validate_dabble_16` rejects >16 legs; at 16 legs requires explicit true independence flags on every leg and distinct `event_id`s; reports `correlated_with` flags on smaller slips.

### 3.3 Walk-forward protocol (verified no future leakage)

- Sorted rows are grouped into **8 contiguous calendar-date blocks**; a calendar date is never split across blocks.
- **6 expanding-window folds**: for test block `t = 2..7`, validation block is `t-1` and training is all blocks `0..t-2`. Each fold asserts `max(train_date) < min(val_date)` and `max(val_date) < min(test_date)`; all 6 pass, pooled OOS test rows = **5,400**, holdout rows used = **0**.
- Baseline prediction: `sigmoid(alpha_val * baseline_logit)`, where `alpha_val` is selected on the validation fold only from the predeclared grid `(0.5, 0.65, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.6)` minimizing validation log-loss.
- Transfer variants: L2-penalized logistic regression fit by Newton/IRLS on the training fold only, with `baseline_logit` as an unpenalized offset and per-feature standardization computed from training rows of that feature's sport only (missing-sport feature = 0). Validation fold selects temperature scaling only; test fold is scored once with frozen coefficients and temperature.
- Lambdas: full = `0.0005`, shrunk = `0.20`, single-feature = `0.02`.
- **30 predeclared variants** (1 baseline + 29 non-baseline candidates): 7 feature groups x 2 lambdas (`all15`, `nhl10`, `ncaab5`, `shots_520_522`, `pp_523_524`, `discipline_525_527`, `zone_en_528_529`) + 15 single-feature variants.
- Metrics on pooled OOF test rows:
  - **Brier** = mean `(p - y)^2`; **log-loss** with probabilities clipped to `[1e-7, 1-1e-7]`.
  - **ECE** = equal-mass 10-bin expected calibration error `(1/N) sum_b |sum_{i in b}(y_i - p_i)|`.
  - **Right-tail calibration** at 90th and 95th percentiles: top 10% / top 5% rows by predicted probability; reports observed hit rate, mean predicted probability, and absolute calibration error `|hit_rate - mean_pred|`.
- **Paired bootstrap**: 200 resamples (`seed=320534`) of pooled OOF rows shared across all variants; delta arrays use baseline-minus-variant for Brier/log-loss improvements and variant-minus-baseline for ECE/tail error changes; percentile 95% CIs; one-sided bootstrap p-value for improvement `(1 + #{delta <= 0})/(B + 1)`.
- **Benjamini-Hochberg FDR**: step-up adjusted q-values across all **29** non-baseline variants at `q = 0.10`; primary endpoint = Brier improvement p-value, secondary = log-loss improvement p-value.

### 3.4 Combo guard smoke checks (verified)

`results_summary.json.combo_guards` records passing synthetic smoke checks: Kalshi Protected Picks required, YES player prop `*PROT` required, dollar-only stake normalized to `{"amount": 25.0, "currency": "USD"}`, Dabble 16-leg example all independent. Unit tests additionally verify rejection of disabled Protected Picks, missing `*PROT`, contracts/shares/percent stakes, >16 legs, missing independence flags and duplicate events.

## 4. Verified vs. hypothesized

| Claim | Status | Evidence |
|---|---|---|
| Core-six allowlist; soccer/tennis/UFC rejected | **Verified (synthetic/unit)** | `test_core_six_accept_and_non_core_reject`: 6 accepted, 6 rejected |
| Holdout dates `>= 2026-12-28` rejected; pre-holdout accepted | **Verified (unit)** | `test_holdout_rejection_and_pre_holdout_accept`; dataset `holdout_rows=0` |
| `attempts = SOG + blocked + missed` conservation | **Verified (unit + generator)** | Mismatch raises `ConservationError`; every synthetic NHL row reconciled |
| Zone starts conserve to 1.0; shot-clock shares conserve to 1.0 | **Verified (unit)** | `test_zone_start_conservation_law`, `test_possession_length_conservation_and_shift` |
| PP1/total PP and empty-net bounds | **Verified (unit)** | Bounds and `ConservationError` tests |
| Empirical-Bayes shrinkage formulas (block, penalty, arena, referee, conversion) | **Verified (unit)** | Exact formula assertions |
| PP1 injury-shock guard resets stale segment | **Verified (unit)** | Shock row excluded, fallback to prior share, post-shock recovery segment used |
| Confirmed-only PP1 gate ignores unconfirmed projections | **Verified (unit)** | `test_pp1_change_confirmed_gate` |
| Referee assignment must be strictly pre-game | **Verified (unit)** | Equal-time/after-time assignment raises `RefereeAssignmentError` |
| Future rows rejected; same-day rows excluded | **Verified (unit)** | `FutureLeakageError` tests + not used in rolling features |
| Kalshi `*PROT`/Protected Picks/dollar-only and Dabble 16-leg flags | **Verified (unit + smoke)** | 3 combo-guard tests pass |
| BH step-up adjusted p-values and rejections | **Verified (unit)** | Known example `[0.01,0.04,0.03,0.005] -> [0.02,0.04,0.04,0.02]` |
| Synthetic dataset determinism, size >=6,000, date span, no holdout | **Verified (unit)** | Same seed reproduces identical rows; 7,200 rows, 2025-11-01..2026-12-26 |
| Transfer features are predictive in **real** NHL/NCAAB data | **Hypothesized** | Only synthetic DGP tested; no real data accessed |
| Transfer hooks to NBA, NFL, NCAAF, MLB are useful | **Hypothesized** | Mathematical analogies only; not implemented on data or validated |
| Injected arena bias/PP1/referee/blowout/tempo regimes mirror real magnitudes | **Hypothesized** | Synthetic parameters are illustrative, not estimated from real games |
| Raw transferred-model probabilities are better calibrated (lower ECE) | **Not supported in synthetic run** | Most variants improve Brier/log-loss but slightly worsen raw ECE vs baseline; recalibration needed |
| Right-tail hit calibration improves reliably | **Mixed / hypothesized** | Some point estimates improve, bootstrap CIs mostly include 0; some single variants worsen tail95 error significantly |
| Kalshi/Dabble rule interpretation matches current venue terms | **Hypothesized operational assumption** | Guards implement the directive text; venue rule changes must be rechecked before live use |

## 5. Transfer matrix across core six sports

Codes: **V** = implemented in `transfer_features.py` and exercised by deterministic synthetic tests; **H** = hypothesized mathematically isomorphic hook, not implemented/tested on real data; **N/A** = no clean analogue.

| Topic | NHL | NCAAB | NBA | NFL | NCAAF | MLB |
|---|---|---|---|---|---|---|
| CLA-520 shot/attempt conversion conservation | **V** | H (FGA = made + missed; blocks separate) | H (FGA decomposition) | H (pass attempts = completions + incompletions + sacks) | H | H (plate-appearance/contact outcome conservation) |
| CLA-521 opponent block rate EB | **V** | H (blocks allowed) | H (blocks) | H (pass breakups/sacks proxy) | H | H (weak; batted/ground-ball proxy) |
| CLA-522 arena official-scorer bias paired residual | **V** | H (home scorer table bias) | H (home scorer bias) | H (official stat crew bias) | H | H (official scorer hit/error bias) |
| CLA-523 PP1/starter share rolling + injury shock | **V** | H (starter minutes share) | H (closing/starter minutes) | H (snap share) | H | H (lineup/innings share) |
| CLA-524 projected unit change confirmed gate | **V** | H (confirmed starting lineup) | H (confirmed lineup) | H (confirmed QB/active status) | H | H (confirmed lineup) |
| CLA-525 penalty/foul drawing rate | **V** | H (fouls drawn rate) | H (fouls drawn / FT rate) | H (defensive penalties drawn) | H | H (HBP/walk drawing proxy) |
| CLA-526 penalty/PP goal-SOG value uplift | **V** | H (bonus/FT uplift) | H (bonus/FT uplift) | H (penalty-yardage drive value) | H | H (weak baserunner/platoon value) |
| CLA-527 referee/crew whistle rate pregame | **V** | H (officials crew foul rate) | H (crew foul rate) | H (crew flag rate) | H | H (umpire/crew zone & calls) |
| CLA-528 zone-start share conservation | **V** | H (court-zone start balance) | H (weak) | H (field-position start balance) | H | H (weak) |
| CLA-529 empty-net/pull timing late share | **V** | H (garbage-time bench share) | H (garbage-time/clutch minutes) | H (4th-quarter snap share) | H | H (late bullpen leverage) |
| CLA-530 foul draw vs opponent foul bonus FT | **H** (PP drawn) | **V** | H (bonus FT uplift) | H (penalty drive) | H | H (weak) |
| CLA-531 bench depth & rotation continuity | **H** (line rotation) | **V** | H (bench/rotation) | H (snap rotation) | H | H (platoon lineup) |
| CLA-532 bench minutes stability / blowout risk | **H** (4th-line variance) | **V** | H (bench variance) | H (backup snap variance) | H | H (weak; bullpen variance) |
| CLA-533 tempo suppression & pace control | **H** (shots/60 pace) | **V** | H (possessions/pace) | H (play-clock pace) | H | H (pace of play) |
| CLA-534 possession length & transition frequency | **H** (shift/possession length) | **V** | H (shot-clock distribution) | H (drive length/play clock) | H | H (plate-appearance length) |

Only NHL and NCAAB are implemented and tested in this lane; all other columns are explicit transfer hooks to be preregistered and validated before use.

## 6. Walk-forward results (synthetic, pre-holdout only)

- Folds: 6; pooled OOS test rows: 5,400; strict-order checks: all True; holdout rows used: 0.
- Fold date ranges (train_end < val_start; val_end < test_start):
  - Fold 1: train 2025-11-01..2025-12-22 (892), val 2025-12-23..2026-02-13 (908), test 2026-02-14..2026-04-06 (892)
  - Fold 2: train ..2026-02-13 (1,800), val 2026-02-14..2026-04-06 (892), test 2026-04-07..2026-05-29 (908)
  - Fold 3: train ..2026-04-06 (2,692), val 2026-04-07..2026-05-29 (908), test 2026-05-30..2026-07-21 (908)
  - Fold 4: train ..2026-05-29 (3,600), val 2026-05-30..2026-07-21 (908), test 2026-07-22..2026-09-11 (892)
  - Fold 5: train ..2026-07-21 (4,508), val 2026-07-22..2026-09-11 (892), test 2026-09-12..2026-11-03 (908)
  - Fold 6: train ..2026-09-11 (5,400), val 2026-09-12..2026-11-03 (908), test 2026-11-04..2026-12-26 (892)

### 6.1 Baseline (no transfer features, validation-temperature calibrated)

| Brier | Log-loss | ECE | Tail90 hit | Tail90 mean pred | Tail90 error | Tail95 hit | Tail95 mean pred | Tail95 error |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.236064 | 0.664567 | 0.019362 | 0.746296 | 0.705018 | 0.041278 | 0.777778 | 0.736948 | 0.040830 |

### 6.2 Predeclared group variants (30 total incl. baseline; 29 BH tests)

| Variant | Brier | Log-loss | ECE | Tail90 err | Tail95 err | Brier improvement (95% CI) | BH q | BH survivor |
|---|---:|---:|---:|---:|---:|---|---:|:---:|
| all15_full | 0.227822 | 0.646825 | 0.022505 | 0.022144 | 0.023318 | +0.008242 [+0.005614, +0.010762] | 0.0131 | YES |
| all15_shrunk | 0.230142 | 0.651967 | 0.024007 | 0.035679 | 0.059350 | +0.005921 [+0.004574, +0.007124] | 0.0131 | YES |
| nhl10_full | 0.229801 | 0.650985 | 0.021440 | 0.021499 | 0.020612 | +0.006263 [+0.003979, +0.008160] | 0.0131 | YES |
| nhl10_shrunk | 0.231571 | 0.655000 | 0.026256 | 0.042924 | 0.059530 | +0.004493 [+0.003142, +0.005561] | 0.0131 | YES |
| ncaab5_full | 0.234473 | 0.661242 | 0.030632 | 0.049506 | 0.031007 | +0.001591 [+0.000267, +0.002797] | 0.0180 | YES |
| ncaab5_shrunk | 0.235186 | 0.662761 | 0.030792 | 0.047566 | 0.038482 | +0.000878 [+0.000289, +0.001399] | 0.0131 | YES |
| shots_520_522_full | 0.231621 | 0.655206 | 0.031183 | 0.045855 | 0.054932 | +0.004443 [+0.002621, +0.006213] | 0.0131 | YES |
| shots_520_522_shrunk | 0.233319 | 0.658823 | 0.029847 | 0.050291 | 0.071222 | +0.002745 [+0.001815, +0.003556] | 0.0131 | YES |
| pp_523_524_full | 0.234336 | 0.660936 | 0.027304 | 0.042630 | 0.069303 | +0.001727 [+0.000687, +0.002756] | 0.0180 | YES |
| pp_523_524_shrunk | 0.235337 | 0.663062 | 0.026878 | 0.055046 | 0.060233 | +0.000726 [+0.000154, +0.001237] | 0.0180 | YES |
| discipline_525_527_full | 0.234697 | 0.661643 | 0.018722 | 0.023253 | 0.008344 | +0.001367 [+0.000392, +0.002393] | 0.0180 | YES |
| discipline_525_527_shrunk | 0.235222 | 0.662786 | 0.022920 | 0.045009 | 0.046600 | +0.000842 [+0.000318, +0.001418] | 0.0131 | YES |
| zone_en_528_529_full | 0.235493 | 0.663345 | 0.027073 | 0.041966 | 0.055734 | +0.000571 [-0.000159, +0.001374] | 0.1215 | no |
| zone_en_528_529_shrunk | 0.235875 | 0.664168 | 0.027271 | 0.051571 | 0.057367 | +0.000189 [-0.000230, +0.000602] | 0.2958 | no |

All 29 variants' full metric/CI rows are in `results_summary.json` and `results_variants.csv`.

### 6.3 Single-feature variants and BH outcome

| Single feature | Brier improvement | 95% CI | BH q | BH survivor | Tail95 error change (95% CI) |
|---|---:|---|---:|:---:|---|
| CLA-520 shot conversion | +0.002185 | [+0.000963, +0.003588] | 0.0131 | YES | +0.026602 [-0.013234, +0.064781] |
| CLA-521 opp block rate | -0.000473 | [-0.000918, -0.000052] | 0.9851 | no | +0.014195 [-0.013084, +0.038948] |
| CLA-522 arena scorer bias | +0.001987 | [+0.000874, +0.003007] | 0.0131 | YES | +0.009795 [-0.028254, +0.044595] |
| CLA-523 PP1 TOI share | +0.001075 | [+0.000435, +0.001674] | 0.0180 | YES (indirect) | +0.018279 [-0.016712, +0.051214] |
| CLA-524 confirmed PP1 delta | +0.000191 | [-0.000573, +0.000937] | 0.4000 | no | +0.030593 [-0.004622, +0.061102] |
| CLA-525 penalty draw rate | -0.000487 | [-0.001087, +0.000268] | 0.9851 | no | +0.004655 [-0.024578, +0.031774] |
| CLA-526 PP value SOG uplift | +0.001299 | [+0.000595, +0.001984] | 0.0131 | YES | +0.006591 [-0.025799, +0.040988] |
| CLA-527 referee whistle rate | +0.000493 | [+0.000077, +0.000930] | 0.0255 | YES | +0.022042 [-0.004726, +0.047814] |
| CLA-528 OZ start share | +0.000083 | [-0.000537, +0.000647] | 0.5531 | no | +0.026143 [-0.009906, +0.053145] |
| CLA-529 empty-net late share | +0.000166 | [-0.000255, +0.000645] | 0.4000 | no | +0.033892 [+0.004482, +0.057454] (worse) |
| CLA-530 foul bonus FT uplift | +0.001126 | [+0.000233, +0.001916] | 0.0321 | YES | -0.007034 [-0.038149, +0.024195] |
| CLA-531 bench rotation index | -0.000139 | [-0.000474, +0.000284] | 0.9176 | no | +0.028362 [+0.002997, +0.050115] (worse) |
| CLA-532 bench stability | -0.000353 | [-0.000629, -0.000013] | 0.9851 | no | +0.032212 [+0.001103, +0.060522] (worse) |
| CLA-533 tempo suppression pace | +0.000005 | [-0.000633, +0.000642] | 0.5520 | no | +0.000152 [-0.032908, +0.028347] |
| CLA-534 transition frequency | -0.000403 | [-0.000786, +0.000032] | 0.9851 | no | +0.025462 [-0.005921, +0.055543] |

BH FDR primary (Brier) survivors = **18 of 29**; log-loss BH survivors = the same **18 of 29**. No non-baseline variant produced a statistically reliable ECE improvement: all ECE-change 95% CIs include 0, and point-estimate ECE rose for every transfer variant vs baseline ECE 0.019362 (e.g. all15_full 0.022505, change +0.003142 CI [-0.007884, +0.011853]). The full model's tail errors were lower than baseline at both 90th (0.022144 vs 0.041278) and 95th (0.023318 vs 0.040830) percentiles, but their change CIs include 0. Conversely, single CLA-529, CLA-531 and CLA-532 significantly worsened tail95 calibration error even where Brier was neutral/negative.

## 7. Kills vs. candidates (synthetic evidence only)

### Candidates (BH FDR survivors; not a live-betting endorsement)

- **Joint models**: `all15_full` and `all15_shrunk`; `nhl10_full`/`shrunk`; `ncaab5_full`/`shrunk`.
- **Feature-group candidates**: `shots_520_522` (full/shrunk), `pp_523_524` (full/shrunk), `discipline_525_527` (full/shrunk).
- **Single-feature candidates**: CLA-520 shot conversion, CLA-522 arena scorer bias, CLA-526 PP value SOG uplift, CLA-527 referee whistle rate, CLA-530 foul bonus FT uplift.
- **Indirect candidate flagged for caution**: CLA-523 PP1 TOI share survives (q=0.0180) despite zero direct injected effect because its feature is an input to the CLA-526 PP-value calculation; treat it as a shared-input proxy, not independent causal evidence.
- **Full model preferred on Brier/log-loss point estimates** in synthetic run (`all15_full` Brier improvement +0.008242, log-loss improvement +0.017742 CI [+0.012199, +0.022723]); shrunk model preserves most improvement (+0.005921) with less coefficient variance, useful as a regularized fallback.

### Kills (BH non-survivors in this benchmark)

- CLA-521 opponent block rate (Brier negative; kill pad=0 matches).
- CLA-524 confirmed PP1 delta (weak positive, CI spans 0; kill in this sample despite injected signal — underpowered/attenuated).
- CLA-525 penalty draw rate direct (negative; kill pad=0).
- CLA-528 offensive-zone start share (neutral; kill candidate).
- CLA-529 empty-net late share (point improvement CI spans 0; tail95 error significantly worse).
- CLA-531 bench rotation index (negative point; tail95 error significantly worse).
- CLA-532 bench stability (negative and tail95 error worse; kill pad=0).
- CLA-533 tempo suppression pace (neutral; kill candidate).
- CLA-534 transition frequency (negative point; kill candidate despite injected signal).
- Group `zone_en_528_529` full/shrunk fails BH (q=0.1215 / 0.2958), consistent with its singles.

Caution: synthetic kills only mean "not supported under this synthetic DGP and sample size"; they do not prove real-world uselessness. Likewise, injected true effects that did not survive (CLA-524, CLA-528, CLA-529, CLA-531, CLA-533, CLA-534 singles) show limited power for weak single-feature edges over 5,400 OOF rows and should be retested in the preregistered real-data lane rather than declared dead on principle.

## 8. Preregistered real-data out-of-sample scoring plan (future authorized lane)

1. **Freeze this artifact**: commit hash of this lane, seeds, feature formulas, 30-variant grid, lambdas, calibration grid, 200-rep bootstrap seed (increase to >=1,000 reps for final scoring), and BH `q=0.10` are locked before any real data access. No post-hoc variant additions or hyperparameter tuning on holdout.
2. **Data boundary**: this lane accessed zero real rows; real training/dev ingestion uses only rows strictly dated before `2026-12-28`. The window `2026-12-28..2027-02-25` is reserved as an untouched holdout for a separate locked scorer lane; any prospective season scoring begins only after the holdout window closes and must be frozen before first game. No row in the holdout window may be used for feature lookback in training either.
3. **Leakage audit**: every feature call must pass `as_of_date` equal to the target game date and every history source must satisfy `date < as_of_date`; assert `holdout_rows == 0` in any pre-holdout dataset and reject non-core-six sports. Pregame timestamps for referees/lineups must be `assignment_time < game_time`. All rolling/team/arena/referee histories are chronological; no same-day games used.
4. **Real-data baseline**: pregame baseline probability from the existing production model (or an explicit baseline logit frozen before scoring), calibrated on the validation block only with the same temperature grid. Transfer models fit only on expanding training blocks and calibrate only on the immediately following validation block.
5. **Primary endpoint**: pooled out-of-sample **Brier improvement vs baseline** over the designated real evaluation window, testing 29 predeclared non-baseline variants with paired row bootstrap (`B >= 1,000`, one-sided improvement p) and Benjamini-Hochberg FDR at `q = 0.10`. A variant is a **candidate** only if BH-adjusted q <= 0.10, bootstrap 95% CI lower bound for Brier improvement > 0, and it does not significantly worsen ECE/tail calibration at the predeclared alpha.
6. **Secondary endpoints**: pooled log-loss improvement, ECE equal-mass deciles, 90th/95th-percentile right-tail calibration error (hit rate vs mean predicted), stratified by sport and by predeclared month/regime blocks (e.g., blowout vs non-blowout, PP1 change confirmed vs not). All 29 variants + baseline reported even when killed.
7. **Decision rule**: promote to shadow/production candidate only with BH survival on real data, positive lower CI on Brier, no significant ECE/tail degradation, and stable direction across >=2 independent time folds and both target sports where applicable. Any violation reverts to baseline.
8. **Combo guard gate**: any real deployment touching Kalshi slips must enforce Protected Picks enabled, `*PROT` on every YES player prop, dollar-only stakes normalized to USD amounts; any Dabble slip must enforce <=16 legs and explicit independence flags with distinct events. These are hard guards; a rule failure blocks slip construction, never warns-and-proceeds.
9. **Reporting**: publish `results_summary.json`, `results_variants.csv`, fold-level counts, BH adjusted p-values/CIs, ECE/tail metrics, killed variants, and any deviations from this plan; retain no secrets or credentials in outputs.
