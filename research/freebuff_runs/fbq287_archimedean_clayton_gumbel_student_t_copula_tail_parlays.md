# FBQ-287 - Asymmetric tail-dependence copulas (Clayton, Gumbel, Student-t vs Gaussian) for K=2..5 NBA & NHL extreme-tail parlay joint hit probability

**Worker:** OpenCode research worker, FBQ-287
**Date:** 2026-12-23
**Verdict:** **NO EDGE** (EDGE = False, DEPLOYABLE FIX = False)
**Artifacts:** `fbq287_archimedean_clayton_gumbel_student_t_copula_tail_parlays.py`, `.json`, `.md`; bundle cache `fbq287_bundles.parquet`.

---

## 1. Objective / hypothesis

FBQ-256 and FBQ-269 showed linear correlation / Gaussian-like static lifts capture average co-movement, but a Gaussian copula has zero asymptotic tail dependence. In real NBA/NHL games extreme events cluster: a blowout or injury makes several same-game NO props hit together (lower-tail dependence -> Clayton), an OT shootout makes several YES props spike together (upper-tail dependence -> Gumbel), and symmetric heavy shocks follow a Student-t copula (nu in {3, 5, 10}).

Hypothesis: replacing independent products and Gaussian copulas with Clayton (NO bundles), Gumbel (YES bundles) and Student-t copulas fitted on train-fold probability integral transforms significantly improves OOS joint log-loss/Brier on K=2..5 same-game bundles, and identifies where Kalshi RFQ pricing underprices true tail-dependent joint hit probability.

## 2. Data and fixed split

| Input | Role |
|---|---|
| `fs_parlay_legs.parquet` | Multi-season derived leg panel (2023-24..2025-26), `fair` = market-consensus marginal, `ask`, `hit`, `gid`, `player_key`, `market`, `side`. |
| `fs_nba_base.parquet`, `fs_nhl_dataset.parquet` | Read-only player->team maps for bundle stratification. |
| `fs_parlay_forward_legs.parquet`, `corr_legs.parquet` | Dec-2026 forward legs (not used for the seasonal gate). |
| `real_kalshi_combos.jsonl` | Read-only RFQ haircut benchmark (via the existing derived XRES-021 markup table). |

- NBA/NHL legs after excluding date month-day **11-28 and 11-29**: 790,930 (NBA 770,828; NHL 20,102).
- 97,297 same-game bundles: NBA NO 47,835, NBA YES 43,577, NHL NO 775, NHL YES 5,110. Bundle types: same_player (cross-stat, one player), teammate (>=2 players, one team), opponent (>=2 players, both teams).
- **Fixed walk-forward folds:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Season counts 32,477 / 32,775 / 32,045. **Zero `gid` overlap asserted** in both folds; Nov 28-29 excluded everywhere.

## 3. Method

**Leg pools.** NO bundles use NO legs with `p_leg = fair >= 0.80`; YES bundles use YES legs with `p_leg <= 0.45`. Within (gid, player, market, side) one alt line is retained - the one whose fair is closest to the pool boundary - so bundles contain distinct player-market legs rather than redundant alt lines.

**Bundles.** K in {2,3,4,5}, same `gid`, up to CAP=4 sampled bundles per (sport, season, gid, pool, K, bundle_type), deterministic seed 28720261223.

**Copulas (exchangeable, fitted on train only).** Independent product; Gaussian equicorrelation `rho`; Student-t (`rho`, `nu` in {3,5,10}); Clayton lower-tail `theta` on hit indicators; Gumbel upper-tail `theta` on hit indicators (upper tail = joint misses); **Gumbel-survival** = Gumbel fitted on miss indicators and applied to the all-hit event by inclusion-exclusion (the YES "spike-together" orientation). Parameters are fitted by **pairwise composite likelihood** over all within-bundle leg pairs, stratified by sport x pool x bundle_type, then the K-dimensional all-hit probability is evaluated exactly from the fitted copula. Copula formulas were validated against Monte-Carlo simulation (Gaussian/t/Clayton/Gumbel/Gumbel-survival all within MC error).

**Metrics.** All-hit binary joint log-loss and Brier (the parlay outcome), calibration slope, mean predicted vs realised all-hit rate. Deltas are vs independent product.

**EV / ROI.** Combo cost `c = prod(ask)/(1-H_K)`; exact taker fee `ceil(0.07*c*(1-c)*100)/100` (maker stress `ceil(0.0175*...)`). Primary RFQ haircut `H=0.0306` = the K<=5 band median fill/fair 0.9694 from the XRES-021 markup table derived from `real_kalshi_combos.jsonl` (n=4, 2 settled - thin). Sensitivity bands `H in {0.1727, 0.4146}` (6-15 and 16-30 legs). A bundle is bet only when the train-fitted model says `p_allhit > c + fee`; ROI is scored on that OOS-selected subset (>=10 selected required).

**Inference.** Game-clustered and date-clustered 95% bootstrap CIs (B=1000), one-sided p-values, then Benjamini-Hochberg and Holm across **all 1,428 registered tests**.

## 4. Results

### 4.1 Fitted tail dependence (train-fold)

| Fold | Sport | Pool | Bundle type | Gaussian rho | Clayton theta (lambda_L) | Gumbel theta (lambda_U) | Student-t (rho, nu; lambda) |
|---|---|---|---|---|---:|---:|---|
| F1 | NBA | NO | same_player | 0.242 | 0.95 (0.48) | 1.10 (0.12) | (0.18, 10; 0.02) |
| F1 | NBA | NO | teammate | 0.041 | 0.13 (0.00) | 1.01 (0.02) | (0.00, 10; 0.01) |
| F1 | NBA | NO | opponent | 0.000 | 0.02 (0.00) | 1.00 (0.00) | (0.00, 10; 0.01) |
| F1 | NBA | YES | same_player | 0.093 | 0.11 (0.00) | 1.07 (0.09) | (0.09, 3; 0.14) |
| F1 | NBA | YES | teammate | 0.032 | 0.04 (0.00) | 1.02 (0.03) | (0.02, 5; 0.05) |
| F1 | NBA | YES | opponent | 0.008 | 0.02 (0.00) | 1.01 (0.01) | (0.00, 10; 0.01) |
| F1 | NHL | YES | same_player | 0.005 | 0.02 (0.00) | 1.00 (0.00) | (0.00, 10; 0.01) |
| F1 | NHL | YES | teammate | 0.024 | 0.02 (0.00) | 1.02 (0.03) | (0.02, 10; 0.01) |
| F2 | NBA | NO | same_player | 0.227 | 0.86 (0.45) | 1.09 (0.11) | (0.17, 10; 0.02) |
| F2 | NBA | NO | teammate | 0.029 | 0.09 (0.00) | 1.01 (0.01) | (0.00, 10; 0.01) |
| F2 | NBA | NO | opponent | 0.000 | 0.02 (0.00) | 1.00 (0.00) | (0.00, 10; 0.01) |
| F2 | NBA | YES | same_player | 0.125 | 0.15 (0.01) | 1.10 (0.12) | (0.12, 3; 0.15) |
| F2 | NBA | YES | teammate | 0.017 | 0.02 (0.00) | 1.01 (0.02) | (0.01, 10; 0.01) |
| F2 | NBA | YES | opponent | 0.007 | 0.02 (0.00) | 1.01 (0.01) | (0.00, 10; 0.01) |
| F2 | NHL | YES | same_player | 0.046 | 0.05 (0.00) | 1.04 (0.05) | (0.04, 10; 0.01) |
| F2 | NHL | YES | teammate | 0.036 | 0.04 (0.00) | 1.03 (0.04) | (0.03, 10; 0.01) |

Dependence is concentrated in **same-player cross-stat** bundles: NO same-player has Clayton `lambda_L ~ 0.45-0.48`, YES same-player has Student-t `nu=3` with `lambda ~ 0.14-0.15`. Teammate and opponent bundles are essentially independent. NHL NO could not be fitted (only 775 teammate bundles total; <50 train bundles per cell) and NHL YES opponent had too few legs to form opponent bundles.

### 4.2 OOS proper scores (n-weighted over scored cells)

| Fold | Family | Cells | n | Log-loss | Brier | Cal. slope | Mean p | Hit rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | indep | 25 | 32,762 | **0.4384** | **0.1463** | 1.05 | 0.338 | 0.319 |
| F1 | gaussian | 25 | 32,762 | 0.4392 | 0.1466 | 1.06 | 0.343 | 0.319 |
| F1 | student_t | 25 | 32,762 | 0.4397 | 0.1468 | 1.08 | 0.345 | 0.319 |
| F1 | clayton | 25 | 32,762 | 0.4393 | 0.1466 | 1.09 | 0.344 | 0.319 |
| F1 | gumbel | 25 | 32,762 | 0.4390 | 0.1465 | 1.05 | 0.342 | 0.319 |
| F1 | gumbel_surv | 25 | 32,762 | 0.4396 | 0.1466 | 1.10 | 0.344 | 0.319 |
| F2 | indep | 26 | 32,043 | **0.4366** | **0.1449** | 0.70 | 0.339 | 0.326 |
| F2 | gaussian | 26 | 32,043 | 0.4369 | 0.1449 | 0.72 | 0.343 | 0.326 |
| F2 | student_t | 26 | 32,043 | 0.4373 | 0.1451 | 0.72 | 0.346 | 0.326 |
| F2 | clayton | 26 | 32,043 | 0.4370 | 0.1450 | 0.73 | 0.344 | 0.326 |
| F2 | gumbel | 26 | 32,043 | 0.4369 | 0.1449 | 0.71 | 0.342 | 0.326 |
| F2 | gumbel_surv | 26 | 32,043 | 0.4371 | 0.1449 | 0.75 | 0.344 | 0.326 |

The independent product has the **best** OOS log-loss and Brier in both folds. Every copula is slightly worse. Out of 204 tail-copula cells, only 17 (F1) and 10 (F2) improved log-loss at all; the largest improvements were -0.0011 (NHL YES teammate K=4, gumbel_surv, n=373) and -0.039 (NBA NO same_player K=4, gumbel_surv, n=14) - none significant (all BH q = 1.0).

### 4.3 Calibration

Marginal legs are already miscalibrated in a way that copulas amplify. For NO bundles (indep, weighted): F1 mean p 0.604 vs hit 0.572, slope 0.61; F2 mean p 0.602 vs hit 0.586, slope 0.56 - NO legs are overconfident. For YES bundles: F1 mean p 0.076 vs hit 0.069, slope 1.49; F2 0.077 vs 0.068, slope 0.85. Because positive dependence raises the joint all-hit probability while realised joint hit rates are already below the independent prediction, Gaussian/Clayton/Gumbel/Student-t all move predictions further from outcomes (mean p 0.342-0.346 vs hit 0.319/0.326).

### 4.4 ROI and RFQ haircut

- Selected-subset ROI (`p_allhit > cost+fee`, >=10 selected, H=0.0306): 4 cells in F1 and 9 in F2. Best F1: NBA NO same_player K=3 Clayton ROI **+5.3%**, gid CI [-4.8%, +15.6%], BH q=1.0. Best F2: NBA NO same_player K=4 Gumbel ROI **+31.2%**, gid CI [-37.1%, +72.6%], BH q=1.0 (only 10 bundles). No selected-subset ROI has a lower CI bound above 0.
- Haircut sensitivity: at H=0.1727 and H=0.4146 no cell has >=10 selected bundles at all (cost exceeds every model probability), so no positive ROI can exist at the higher RFQ markup bands.
- Maker-fee stress does not change the sign of any ROI conclusion (fees are small relative to the ask-fair gap).

### 4.5 Multiplicity

1,428 registered tests (204 each of log-loss/Brier x game/date clusters for tail families, plus 612 ROI tests). **BH q<=0.05: 0. Holm p<=0.05: 0. Minimum raw p: 0.0929** (F2 log-loss). Every q is 1.0.

## 5. Gates

| Gate | Result |
|---|---|
| **EDGE** - tail copula positive post-fee/post-haircut ROI, 95% game+date CI>0, BH q<=0.05, in BOTH F1 and F2 | **FAIL** - 0 cells |
| **DEPLOYABLE FIX** - tail copula beats both independent and Gaussian on OOS log-loss AND Brier, BH q<=0.05, in BOTH F1 and F2 | **FAIL** - 0 cells |
| **NO EDGE** - Gaussian/independent match Archimedean/Student-t | **CONFIRMED** |

## 6. Why it failed / mechanism

1. Real tail dependence exists but is **narrow**: it is concentrated in same-player cross-stat bundles (Clayton lambda_L ~ 0.46 for NO, t nu=3 for YES) and is near zero across teammates/opponents.
2. Even where dependence is real, K=2..5 all-hit probabilities for high-p NO legs are already dominated by the marginals, and the marginals are **overconfident** (slope 0.56-0.61 for NO). Dependence makes the overprediction worse, so it cannot improve proper scores.
3. At the empirical K<=5 RFQ markup (~3%), ask-based costs leave no statistically positive ROI; at realistic higher-K markups (17-41%) nothing is even selectable.

## 7. Limitations

- The K<=5 empirical RFQ haircut sample is 4 tickets (2 settled); the primary H=0.0306 is therefore uncertain, and the higher-band sensitivity is a stress, not a matched K=2..5 estimate.
- NHL NO coverage is too thin (775 bundles) to fit; NHL YES has no opponent bundles.
- Same-player bundles are capped at 4 markets (K=5 impossible) because alt lines are deduplicated.
- Fitting uses pairwise composite likelihood (parameters shared across K); the K-dimensional all-hit probability is evaluated exactly from the fitted copula, but the fit itself is not a full K-dimensional MLE.
- Joint log-loss/Brier are for the all-hit parlay outcome, not the full 2^K pattern distribution.
- 2026-27 forward legs are a zero-refit sanity panel only; no forward gate is claimed.

## 8. Five-line summary

1. Built 97,297 same-game NBA/NHL K=2..5 extreme-tail bundles (NO p>=0.80, YES p<=0.45) from 790,930 multi-season legs (Nov 28-29 excluded), with F1 2023-24->2024-25 and F2 2023-24..2024-25->2025-26 zero-gid-overlap folds.
2. Fitted independent, Gaussian, Student-t (nu 3/5/10), Clayton, Gumbel and Gumbel-survival copulas on train pairs; real tail dependence is confined to same-player bundles (NO Clayton lambda_L~0.45-0.48; YES t nu=3 lambda~0.14-0.15), while teammate/opponent dependence is ~0.
3. OOS independent product is best in both folds (F1 log-loss/Brier 0.4384/0.1463; F2 0.4366/0.1449); all copulas are slightly worse (best tail deltas -0.0011 and -0.039, BH q=1.0), because marginals are overconfident (NO slope 0.56-0.61) and dependence amplifies overprediction.
4. Across 1,428 game- and date-clustered bootstrap tests (B=1000) with BH+Holm, survivors are 0 (min p=0.0929); selected-subset ROI at the ~3% K<=5 RFQ haircut is at best +5.3% (CI [-4.8%,+15.6%]) in F1 and +31.2% (10 bundles, CI [-37.1%,+72.6%]) in F2, and nothing is selectable at 17-41% markups.
5. Verdict **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False): Archimedean/Student-t copulas do not beat independent product or Gaussian, and no tail-dependence cell clears the RFQ-haircut ROI gate in both folds; artifacts `fbq287_archimedean_clayton_gumbel_student_t_copula_tail_parlays.py/.json/.md`.
