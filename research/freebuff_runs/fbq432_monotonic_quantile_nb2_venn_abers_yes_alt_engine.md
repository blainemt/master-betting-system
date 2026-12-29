# FBQ-432 — Monotonic-Constrained Quantile GBDT + NB2/ZINB + Venn-Abers Calibrated YES_ALT_BOTH Probability Engine (NBA)

**Date:** 2026-12-24 · **Verdict:** **NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`) · **Primary engine:** `LGBM_MONO__VennAbers` · **F3:** 16 ET dates (2026-12-03..2026-12-23), 26,842 NBA legs

**Confidence:** **High** for NO EDGE on OOS Brier / bust rate (all 15 engines are worse than the FBQ-409 rule arm on both historical folds and pooled F1+F2, with CIs excluding 0; 0/732 cells pass BH q≤0.05). **Moderate** for F3 real-ask ROI (rule n=245, ML arms n=406–566 across 16 dates; all ROI CIs are wide). All intervals are 95% game- and date-clustered bootstrap CIs (B=2000, seed 4322026); p-values are one-sided cluster-bootstrap p-values in the test direction, with Benjamini-Hochberg (BH) q and Holm p across the 732-cell formal family.

## 1. Verdict and strongest counterargument

**Strongest counterargument (confirmed by the data):** the hypothesis assumed the hard `F_no_bust20` + `R4_OVERDISP_CUSHION` thresholds were leaving value on the table. They were not. The FBQ-409 rule arm (`YES_ALT_BOTH`) is already very well calibrated on the 80–96c lowered YES rungs (Brier 0.04799 / ECE 0.0148 in F1; Brier 0.05023 / ECE 0.0125 in F2) because its prior-fold logistic `p_cal` already uses the same causal features (`logit_b1`, `z_signed`, `prior_sd`, `prior_min`, `prior_n`, `fnb20`, `cushion`, stat dummies). Adding monotone LightGBM / CatBoost / quantile GBDT / NB2-ZINB distributional models and Venn-Abers calibration on the small ~5% bust tail adds complexity and variance, not signal. Every one of the 15 calibrated ML engines is **worse** than the rule on the rule-arm rows in F1, F2 and F3 (dBrier vs rule negative in every cell); the model probability is also miscalibrated in the later folds (F2 rule-arm ECE 0.0593 for the primary engine vs 0.0125 for the rule; F3 0.0571 vs 0.0416). On real F3 asks, the ML EV-gate (`p_engine >= ask + ceil fee`) selects a much broader lower-price set (mean ask ≈ 0.83) whose bust rate is +7.15 to +11.16 pp **higher** than the rule, and every engine's fee-adjusted F3 ROI is ≤ −0.34% ceil (primary −1.60% ceil [−5.08, +1.97]%, exact −1.03%; pair vs rule −4.26 pp [−9.03, +0.63]%). The rule arm itself is only +2.65% ceil [−0.81, +5.92]% (p_le0=0.062; BH q=1.0), not certified positive. The defensible conclusion is that the FBQ-409 hard-rule probability remains the baseline to beat, and model complexity on this tail does not beat it.

**Gate results (primary engine; all 15 engines also fail):**

| Gate criterion | Result | Evidence |
|---|---|---|
| OOS Brier gain vs FBQ-409 rule ≥ 0.002 | ❌ FAIL | All 15 engines negative in F1/F2/F3/pooled; primary pooled F1+F2 dBrier = **−0.00278** [−0.00342, −0.00213], q=1.0; best pooled engine `NB2_ZINB__Isotonic` = −0.00056 |
| Bust-rate drop vs rule ≥ 1.5 pp (BH q≤0.05) | ❌ FAIL | Primary bust diff = **+7.15 pp** F1, **+10.94 pp** F2, **+11.16 pp** F3, **+9.40 pp** pooled (all p=1.0, q=1.0); ML selects lower-price rungs |
| F3 fee-adjusted ROI positive and beats rule (BH & Holm q≤0.05) | ❌ FAIL | Primary ceil ROI −1.60% [−5.08, +1.97]%, exact −1.03%, pair vs rule −4.26 pp; best engine ceil −0.34%; no cell BH- or Holm-significant |
| Formal multiplicity | 0/732 BH q≤0.05; 0/732 Holm≤0.05 | Min q_BH = 0.0915 (rule baseline dBrier vs market in F1/F2); p floor = 1/2001 = 0.0005 |

## 2. Data, splits, and coverage

- **Historical NBA (F1/F2):** `fs_parlay_legs.parquet` joined to `fs_nba_base.parquet` via the FBQ-409 causal history (`nba_box` ET dates + `data/nba_factors/player_features.pkl`). 770,828 legs, 1,284 games, 472 dates; seasons `{2023-24: 247,704; 2024-25: 267,500; 2025-26: 255,624}`; active prior_min≥24: 509,515; pid match 100.0%. Nov 28–29 excluded.
- **F3 Dec-2026 real Kalshi:** 465 `quote_time_log` snapshot files, 31,086 primary settled valid leg-sides across sports; NBA 26,842 legs / **16 ET dates** (2026-12-03..2026-12-23) / 104 games / active 20,422 / box-covered 26,842; scalar/void_scalar dropped 365; DNP dropped 0; spread ≤ 0.05 and real Kalshi asks; results joined from `results.jsonl`; ET `slate_date` computed from `game_start_utc` via America/New_York (no raw UTC `[:10]` slicing).
- **Candidate universe:** `YES_ALT_BASE` = lowered YES threshold (thr < NO_ORIG thr) in 80–96c, one per player-game-stat, selected by band/threshold rule independent of the FBQ-409 gates (highest lowered thr, then price closest to 90c). F1 test (2024-25): **12,252** candidates (rule arm **3,106**, exact FBQ-409 reproduction); F2 test (2025-26): **11,682** (rule **3,253**, exact reproduction); F3: **2,104** (rule **245**; parent snapshot had 216 on 15 dates / 23,150 legs — snapshot coverage has grown).
- **FBQ-409 rule baseline (`YES_ALT_BOTH`):** the exact parent arm built by FBQ-409's `yes_both_` per-filter selection (not a flag subset of the base rung). F1/F2 n matches FBQ-409 exactly; F3 n updated with refreshed quote data.
- **CoS-064 Guardrail 1:** F1/F2 candidate YES rungs are all `translated_main_fair` (`fair == ask`, zero-vig); **0 real-vig YES alt candidate rows** in F1/F2, so F1/F2 are probability/bust/Brier-only and **no historical ROI claim is made**. All fee-adjusted ROI claims use F3 real Kalshi asks with exact/ceil fees (`ceil(0.07*p*(1-p)*100)/100`).
- **CoS-064 Guardrail 3:** no maker-ROI claim; taker-only real-ask evaluation; FBQ-400 fill-conditional maker simulator not invoked.
- **Fixed WF splits:** F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26; F3 train 2023-24..2025-26 → test Dec-2026 (Nov 28–29 excluded in every fold).

## 3. Method

**Features (all causal, pre-game):** `logit_b1` (market logit; fair for historical, mid for F3), `z_signed=(prior_mean-line)/max(prior_sd,0.5)`, `prior_mean`, `prior_sd`, `prior_min_mean`, `prior_min_sd`, `prior_n`, `line`, `fnb20`, `cushion_yes`, and stat dummies (`is_pts/reb/ast/tpm`).

**Monotone directions:** `logit_b1 +`, `z_signed +`, `prior_mean +`, `prior_sd −`, `prior_min_mean +`, `prior_min_sd −`, `prior_n +`, `line −`, `fnb20 +`, `cushion_yes +`, dummies `0`. Quantile GBDT player-game features: `prior_mean +`, `prior_min_mean +`, `prior_sd −`, `prior_min_sd −`, `prior_n +`, stat dummies `0`.

**Asymmetric tail-miss loss:** 3× sample weight on `y=0` rows priced ≥ 0.85 (false positives at 85c+), applied to base model fitting only (LGBM, CatBoost, residual logit). Calibrators are fit unweighted so they estimate true `P(y=1|score)` (weighting calibrators shifts levels downward and was fixed during development).

**Base models (5):**

| Model | Definition |
|---|---|
| `QGBDT` | Monotone quantile GBDT (CatBoost `Quantile:alpha` for 20 alphas 0.02..0.98, 140 iters, depth 4) on inner-fit player-game counts; tail probability by interpolating the predicted quantile curve at the candidate threshold. LightGBM rejects monotone constraints with the quantile objective, so CatBoost is used. |
| `NB2_ZINB` | Causal NB2/ZINB survival: mean = per-stat scaled last-30 prior mean; dispersion α by moments (`E[(Y-μ)²]=μ+αμ²`), zero-inflation π0 from zero-rate vs NB2 P(0), all estimated on inner-fit player-games only. F1/F2/F3 α_pts≈0.153–0.163, α_reb≈0.070–0.084, α_ast≈0.122–0.143, α_tpm≈0.052–0.153; π0≤1.5%. |
| `QZ_RESID_LOGIT` | Residual-over-market-logit stacking `logit(p_q)`, `logit(p_zinb)`, `logit_b1`, `z_signed`, `prior_n`, `fnb20`, `cushion_yes`, `prior_min_mean`, stat dummies; fit on inner residual window with 3× tail-miss weights. |
| `LGBM_MONO` | Monotone LightGBM binary classifier (300 trees, lr 0.03, 15 leaves, min_child 60, advanced monotone constraints) with 3× tail-miss weights. |
| `CATBOOST_MONO` | Monotone CatBoost binary classifier (300 iters, lr 0.04, depth 4, monotone constraints) with 3× tail-miss weights. |

**Calibrators (3, fit on inner time-ordered calibration window only):** Venn-Abers (exact binary PAVA blocks, midpoint of `[p0,p1]`; verified against brute-force sklearn isotonic), Beta (logistic on `[log s, −log(1−s)]`), and Isotonic. 5×3 = 15 engines.

**Inner temporal split (strictly inside outer training seasons):**

| Fold | Train seasons | split1 (fit end) | split2 (resid end) | cand fit/resid/cal | pg fit |
|---|---|---|---:|---:|
| F1 | 2023-24 | 2024-02-13 | 2024-03-17 | 6,413 / 2,101 / 1,979 | 8,443 |
| F2 | 2023-24..2024-25 | 2024-12-07 | 2025-02-08 | 13,958 / 4,537 / 4,250 | 18,587 |
| F3 | 2023-24..2025-26 | 2025-03-21 | 2026-01-05 | 21,290 / 6,452 / 6,685 | 28,278 |

QGBDT and NB2/ZINB parameters use player-games dated ≤ split1; direct GBDTs fit on candidates ≤ split2; residual logit fits on (split1, split2]; calibrators fit on > split2. Test seasons/dates are never used in any fit.

**Arm selection:** ML arm = candidates with calibrated `p_engine >= ask + fee_taker_ceil(ask)` (net-positive EV gate; historical selection uses zero-vig fair ask, no ROI claim). Rule arm = FBQ-409 `YES_ALT_BOTH`. Score comparisons are paired on the rule-arm rows (`p_engine` vs `p_cal_rule` on the same rows) and also reported on the full candidate universe; bust and ROI compare ML-selected rows against all rule-arm rows with cluster bootstrap.

## 4. OOS results — primary engine vs FBQ-409 rule

### 4.1 Probability quality on the FBQ-409 rule-arm rows

| Fold (rule n) | Rule Brier / ECE | Primary Brier / ECE | dBrier (rule − engine; + = ML better) [gid CI]; q | dLogLoss (+ = ML better) [gid CI]; q | dBrier vs market [gid CI] |
|---|---:|---:|---|---|---|
| F1 (3,106) | 0.04799 / 0.0148 | 0.04886 / 0.0176 | **−0.00087** [−0.00152, −0.00022]; q=1.0 | −0.00393 [−0.00905, +0.00093]; q=1.0 | +0.00063 [−0.00031, +0.00153] |
| F2 (3,253) | 0.05023 / 0.0125 | 0.05484 / 0.0593 | **−0.00461** [−0.00569, −0.00361]; q=1.0 | −0.02649 [−0.03276, −0.01912]; q=1.0 | −0.00308 [−0.00384, −0.00230] |
| F3 (245) | 0.05455 / 0.0416 | 0.05676 / 0.0571 | **−0.00220** [−0.00591, +0.00185]; q=1.0 | −0.01095 [−0.03234, +0.01517]; q=1.0 | +0.00051 [−0.00195, +0.00308] |
| Pooled F1+F2 (6,359) | — | 0.05192 / 0.0384 | **−0.00278** [−0.00342, −0.00213]; q=1.0 | −0.01547 [−0.01985, −0.01108]; q=1.0 | — |

Full candidate universe (primary): F1 dBrier vs rule −0.00107 [−0.00162, −0.00054]; F2 −0.00179 [−0.00226, −0.00131]; F3 −0.00204 [−0.00327, −0.00073]; pooled −0.00142 [−0.00178, −0.00106]. F1/F2/F3 full-candidate ECE for the primary engine is 0.0182 / 0.0088 / 0.0291, but it is still worse than `p_cal_rule` on the rule rows. **No engine is positive on dBrier vs rule in any fold.**

### 4.2 All 15 engines (dBrier vs rule on rule-arm rows; positive = ML better)

| Engine | F1 | F2 | F3 | Pooled F1+F2 |
|---|---:|---:|---:|---:|
| NB2_ZINB__Isotonic | −0.00077 | −0.00035 | −0.00243 | −0.00056 |
| NB2_ZINB__Beta | −0.00108 | −0.00017 | −0.00230 | −0.00062 |
| NB2_ZINB__VennAbers | −0.00095 | −0.00036 | −0.00248 | −0.00065 |
| QGBDT__Isotonic | −0.00391 | −0.00110 | −0.00911 | −0.00247 |
| QGBDT__VennAbers | −0.00416 | −0.00113 | −0.00923 | −0.00261 |
| CATBOOST_MONO__VennAbers | −0.00229 | −0.00322 | −0.00067 | −0.00277 |
| LGBM_MONO__VennAbers (primary) | −0.00087 | −0.00461 | −0.00220 | −0.00278 |
| LGBM_MONO__Isotonic | −0.00110 | −0.00461 | −0.00198 | −0.00289 |
| CATBOOST_MONO__Isotonic | −0.00230 | −0.00346 | −0.00057 | −0.00290 |
| QGBDT__Beta | −0.00413 | −0.00214 | −0.00889 | −0.00311 |
| LGBM_MONO__Beta | −0.00102 | −0.00762 | −0.00236 | −0.00440 |
| CATBOOST_MONO__Beta | −0.00359 | −0.00584 | −0.00170 | −0.00474 |
| QZ_RESID_LOGIT__Isotonic | −0.01048 | −0.00663 | −0.00765 | −0.00851 |
| QZ_RESID_LOGIT__Beta | −0.01029 | −0.00736 | −0.00669 | −0.00879 |
| QZ_RESID_LOGIT__VennAbers | −0.01139 | −0.00682 | −0.00822 | −0.00905 |

Venn-Abers recovers usable probability levels where Beta/Isotonic overfit the inner window early (e.g., F2 raw calibration), but no calibrator closes the gap to `p_cal_rule`. Full per-cell CIs, q_BH and p_Holm are in the metrics JSON.

### 4.3 Selected ML arm vs rule arm — bust rate (negative = ML better)

| Fold | Rule n / bust | ML selected n / bust (primary) | Bust diff ML−rule [gid CI] | Date CI | q_BH |
|---|---:|---:|---|---|---:|
| F1 | 3,106 / 5.12% | 4,466 / 12.27% | **+7.15 pp** [+6.21, +8.11] | [+6.26, +8.10] | 1.0 |
| F2 | 3,253 / 5.38% | 6,398 / 16.32% | **+10.94 pp** [+9.91, +12.00] | [+9.93, +11.99] | 1.0 |
| F3 | 245 / 5.71% | 563 / 16.87% | **+11.16 pp** [+6.96, +15.56] | [+7.59, +14.21] | 1.0 |
| Pooled F1+F2 | 6,359 / 5.25% | 10,864 / 14.65% | **+9.40 pp** [+8.62, +10.13] | [+8.66, +10.16] | 1.0 |

All 15 engines show the same direction (F1 +6.96 to +11.09 pp; F2 +6.93 to +11.52 pp): the EV gate admits lower-price (80–86c) rungs with higher bust, while the rule arm is concentrated near 91c.

### 4.4 F3 Dec-2026 real Kalshi asks — fee-adjusted ROI (taker)

| Arm | n | Hit | Bust | Mean ask | ROI ceil% [gid CI]; date CI; q | ROI exact% [gid CI]; q |
|---|---:|---:|---:|---:|---|---|
| FBQ-409 `YES_ALT_BOTH` (rule) | 245 | 94.29% | 5.71% | 0.9082 | **+2.65%** [−0.81, +5.92]; [−1.98, +6.75]; q=1.0 | +3.16% [−0.52, +6.41]; q=1.0 |
| Primary `LGBM_MONO__VennAbers` | 563 | 83.13% | 16.87% | 0.8301 | **−1.60%** [−5.08, +1.97]; [−5.34, +1.91]; q=1.0 | −1.03% [−4.84, +2.50]; q=1.0 |
| Best engine `CATBOOST_MONO__Isotonic` | 555 | 84.68% | 15.32% | — | −0.34% [−3.95, +3.04]; q=1.0 | +0.23% [−3.35, +3.65]; q=1.0 |
| `NB2_ZINB__VennAbers` | 478 | 84.73% | 15.27% | — | −1.31% [−5.24, +2.34]; q=1.0 | −0.88% |
| `QGBDT__VennAbers` | 494 | 84.21% | 15.79% | — | −1.33% [−4.96, +2.26]; q=1.0 | −0.82% |
| NO_ORIG derived on matched candidate keys | 2,104 | — | — | — | −2.41% [−4.12, −0.76]; [−3.84, −1.08]; q=1.0 | — |

Primary pair ROI vs rule: **−4.26 pp** [−9.03, +0.63] (gid, q=1.0), [−7.54, −0.45] (date, q=1.0). Pair vs matched NO_ORIG: +0.81 pp [−3.56, +5.09] (q=1.0, null). **No engine has positive, significant fee-adjusted F3 ROI; no engine beats the rule arm on ROI.**

### 4.5 Frozen evaluator (F3 real-ask canonical check)

`frozen_evaluator.py eval` on the primary engine's F3 candidate-universe predictions (n=2,104, 16 dates, real Kalshi asks as `p_market`): Brier **0.11410**, log-loss **0.38814**, ECE 10-bin **0.01151**, ROI pre-fee −0.54%, **ROI post-fee −1.88%**, cluster 95% CI [−3.63%, −0.19%], one-sided p=0.9870. Full output is in `fbq432_f3_frozen_eval.json`. (Candidate-universe Brier is higher than rule-arm Brier because the universe includes lower-priced 80–86c rungs; the rule-arm comparison in §4.1 is the hypotheses' score test.)

## 5. Multiplicity

Formal family: **732 cells**, all finite; **0 with BH q≤0.05**; **0 with Holm≤0.05**. Families: `RULE_BASE` 6, `CAL_SCORE` 360, `CAL_SCORE_FULL` 120, `ARM_BUST` 120, `F3_TAKER_ROI` 66, `F3_TAKER_PAIR_ROI` 60. Minimum BH q = **0.0915** (rule baseline dBrier vs market in F1/F2; p=0.0005, p_Holm=0.3658). The bootstrap p floor is 1/(2000+1)=0.0005; with 732 cells the minimum achievable Holm p is 732×0.0005 = 0.366, so the EDGE Holm gate is structurally infeasible at B=2000 regardless of effect size; BH q≤0.05 is the operative multiplicity gate (same convention as FBQ-409). No engine cell approaches BH significance.

## 6. Limitations and guardrails

- **No historical ROI:** F1/F2 have zero real-vig YES alt rows (all `translated_main_fair`, fair==ask); F1/F2 are scored only on Brier/log-loss/ECE/bust. ROI claims are F3 real-ask only.
- **F3 precision:** Rule n=245, ML arms 490–566, 16 dates / 104 games; ROI CIs are wide and no arm certifies positive ROI. F3 snapshot coverage refreshed during the study (parent FBQ-409 had 15 dates / 23,150 NBA legs; this run has 16 dates / 26,842 legs), so rule F3 n=245 vs parent 216; F1/F2 rule n reproduce exactly (3,106 / 3,253).
- **Sample size for tail learning:** Rule arm has only ~165/175 bust rows in F1/F2 (~5%); 3× tail weights and flexible GBDTs overfit this tail, and inner calibration windows are one season's tail.
- **Model scope:** NBA only (FBQ-432 inputs are NBA base + NBA ZINB panel); QGBDT uses CatBoost Quantile because LightGBM forbids monotone constraints with quantile objective; monotone constraints can restrict fit; calibrators are unweighted (probability level) while base models carry asymmetric tail-miss weights.
- **No maker claim:** taker-only real-ask evaluation; no maker-ROI claim, so FBQ-400 fill-conditional simulator is not invoked.
- **Why it missed:** (1) the FBQ-409 rule's `p_cal` is already near-optimal on the 80–96c rule rows and uses the same causal features; the ML models add no signal beyond it; (2) the EV selection gate (`p >= ask + fee`) selects many 80–86c rungs with higher bust, so the arm cannot match rule bust; (3) the 85c+ tail-bust sample (~165 rows/season) is too small for unconstrained GBDT residual learning; (4) 3× tail weights shift base-model probability levels and add calibration drift across seasons; (5) F3 rule-arm ROI is itself uncertain (CI crosses 0; q=1.0).
- **Next hypothesis:** do not replace the FBQ-409 gates; instead use the calibrated NB2/ZINB/monotone GBDT only as an **additive abstainer/overlay** on top of `YES_ALT_BOTH` (e.g., veto rule rows where `p_engine` is far below `p_cal_rule`, or shrink `p_cal_rule` toward a monotone NB2 survival on the ~5% bust tail), with a high-probability cutoff (e.g., ≥0.93) rather than an EV gate, validated on real-vig/F3 rows with ≥2 forward seasons and 20+ dates before any ROI claim.

## 7. Artifacts and hygiene

- Script: `fbq432_monotonic_quantile_nb2_venn_abers_yes_alt_engine.py`
- Metrics JSON (includes full formal cells, CIs, q_BH/p_Holm, train/test seasons per fold): `fbq432_monotonic_quantile_nb2_venn_abers_yes_alt_engine.json`
- Report: `fbq432_monotonic_quantile_nb2_venn_abers_yes_alt_engine.md`
- Frozen evaluator compact JSON (F3 real asks): `fbq432_f3_frozen_eval.json`
- Parent study: `fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.py` / `.json` / `.md`
- Read-only derived parquet/JSON inputs only; no SQLite database opened or written; no live recorders/processes/APIs/ports touched; no bets; no git commit/push. All new files are inside `research/freebuff_runs/`. Temporary compact OOS prediction parquet and work cache were deleted after the frozen evaluator run per disk hygiene (verdict is NO EDGE, so no raw prediction dump is kept). No maker-ROI claim was made.

---
*Generated from `fbq432_monotonic_quantile_nb2_venn_abers_yes_alt_engine.json` (B=2000 cluster bootstrap, seed=4322026) on 2026-12-24.*
