# FBQ-002: Monotonic tail-risk classifiers for 80%–98% high-probability alt legs (NBA, NHL, NCAAB)

Date: 2026-12-16  
Scope: Research only. No SQLite database was opened. No recorder, live daemon, port 8787, production model, or trading endpoint was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Only existing derived parquet files were read.

## 1. Counterarguments first (read this before the numbers)

1. **The raw kept-vs-dropped hit lifts are mostly market-level selection, not hidden tail risk.** The base margin is `logit(1 - p_market)`, so the risk score is monotone in `p_market` by construction. The kept/dropped hit differences (4–16 pp) mainly compare higher-`p_market` kept legs with lower-`p_market` dropped legs. The meaningful tests are (a) **excess gap** `hit - p_market` for kept legs, (b) **gap difference** `(hit - p_market)_kept - (hit - p_market)_dropped`, and (c) fee-adjusted ROI at the available price. On those tests the story is much weaker and side-dependent.
2. **NBA prices are translated closing fair probabilities, not alt asks.** `fs_nba_base.parquet` alt `p_implied` and `threep_hist_alt.parquet` `mkt_alt_pois` are Poisson-translated main-line fair probabilities. They do not include Kalshi alt ask spreads, stale quotes, or queue effects. Any positive fee-adjusted ROI here is against a fair-price proxy, not an executable price.
3. **NHL has no historical alt ask in the supplied dataset.** `fs_nhl_dataset.parquet` has outcomes and pregame features but no alt market prices. I used a train-season-fitted NB2 tail probability as `p_market` (a prior-model proxy), and `p_raw` as a rolling prior normal approximation. The large NHL YES signal is therefore a model-vs-proxy result. It probably captures misspecification of the NB2 proxy across stat/threshold/player types, not a tradeable market edge. NHL is heavily NO-skewed (34,893 OOS NO vs 9,979 OOS YES; OOS YES is mostly shots on goal).
4. **NCAAB has only one short out-of-sample window.** The only available data is Nov 1–Dec 16, 2026. Train is Nov 1–27 and test is Dec 1–16 (forward). There are no earlier seasons, the OOS sample is 2,451 YES and 4,522 NO legs, and the 2026 NCAAB model AUC is *below* the offset-only baseline in both sides (0.608 vs 0.668 YES; 0.654 vs 0.667 NO). No NCAAB result is reliable.
5. **Monotone constraints did not consistently beat unconstrained or logistic models.** NBA YES: mono LGB AUC 0.6619 vs unconstrained LGB 0.6630 and logistic 0.6637. NBA NO: 0.6335 vs 0.6364. NHL NO: 0.6960 vs unconstrained 0.7090 and logistic 0.7102. NBA_3PT and NCAAB models were below (or barely near) the offset-only AUC. The monotone constraint adds a domain prior but does not improve discrimination here.
6. **The NBA results split by side.** NBA YES kept legs beat their market proxy by +1.26 pp at the 10% cutoff and the kept-minus-dropped excess gap is +1.57 pp (Holm q = 0.036). NBA NO is the opposite: kept legs *underperform* their market proxy by −1.86 pp, and the excess gap difference is −1.25 pp (Holm q = 0.036). Dropping NO legs makes the market-relative miss worse. This is not a symmetric cross-sport filter.
7. **Multiple testing and resolution.** The primary family is 18 tests (3 sports × 2 sides × 3 cutoffs), each with game- and date-clustered paired bootstrap (B = 1000; minimum two-sided bootstrap p = 0.001998). BH and Holm are applied per metric (raw hit difference, excess-gap difference, ROI difference) across those 18 tests. Hit differences all survive Holm (q = 0.036) because they are near-mechanical. Excess-gap and ROI differences survive Holm only in a subset. A nominal p-value in the date-cluster table is not a multiplicity-adjusted result.
8. **Synthetic stacks assume independence.** The 20-leg and 40-leg survival calculations sample legs independently and say nothing about same-game correlation, same-player ladders, or RFQ fill ratios. They show the effect of dropping higher-miss legs on a product of hit rates, not portfolio EV.
9. **Feature availability differs by sport.** NBA has prior alt miss, minutes mean/SD/floor, cushion in SDs, blowout proxies, rest/B2B, and market-vs-model gap. NBA 3PT adds foul rate. NHL has rolling 30-game prior miss/mean/SD, TOI mean/trend/floor, PP share, rest/B2B/travel, and game mismatch/total. NCAAB legs have no player-level prior miss or minutes features; I could only add price/model gap, game-level causal rest/mismatch/tempo, early-season and continuity features from `fs_ncaab_features.parquet`. This puts NCAAB at a structural disadvantage.
10. **Tractable sampling.** NHL candidate legs were capped deterministically at 4,000 per season × side × stat (seed 20261216) after prefiltering to the high-probability region. Results could shift with the full threshold ladder. NBA/NHL/NBA_3PT prices and outcomes are from derived historical files; NCAAB outcomes are Dec 1–16 2026 forward.
11. **Nov 28–29, 2026 exclusion.** NCAAB `ncaab_legs.parquet` contains no rows on 2026-11-28 or 2026-11-29 (verified; dates present end 2026-11-27 then start 2026-12-01). NHL `fs_nhl_dataset.parquet` had 540 player-game rows on those dates; they were excluded from all builds/fitting/scoring. NBA data end in 2025-26 and have no Nov 28–29, 2026 rows.

**Confidence:** Low-to-moderate that the NBA YES excess-over-market filter is a real risk screen; low/none for an executable edge after real alt asks and fees; low/none for NBA NO, NCAAB, and tradeable claims from the NHL proxy signal.

## 2. Bottom line

- **Verdict: NO EDGE for deployment.** No sport × side shows a verified, executable, fee-adjusted edge after real alt prices. The study finds one candidate risk screen (NBA YES) that survives Holm correction on excess-over-market hit gap and ROI difference against the translated fair proxy, but it is unverified at real Kalshi alt asks. NBA NO goes in the opposite direction; NCAAB does not show a reliable signal and the model ranks worse than the market offset alone.
- **Key OOS metric (NBA YES, drop top 10% predicted tail risk):** kept legs hit **91.81%** vs `p_market` **90.55%** = **+1.26 pp** (game-clustered 95% CI **[+0.93, +1.59]**; date-clustered **[+0.94, +1.57]**); n = 46,990 kept of 65,818 OOS legs. Kept-minus-dropped excess-over-market gap = **+1.57 pp** (game CI **[+0.98, +2.15]**; date CI **[+0.94, +2.17]**; Holm q = 0.036). Fee-adjusted ROI at the translated fair price = **+0.75%** (95% CI **[+0.38, +1.10]**), vs **−1.57%** for dropped legs; ROI difference **+2.32 pp** (CI **[+1.62, +3.05]**, Holm q = 0.036). This is a small edge against a fair-price proxy and is not a claim of tradeable edge at an ask.
- **NBA NO (drop top 10%):** kept gap **−1.86 pp** (CI **[−2.15, −1.58]**), gap difference **−1.25 pp** (CI **[−1.62, −0.87]**, Holm q = 0.036), kept ROI **−2.49%** (CI **[−2.79, −2.18]**). The filter hurts relative-to-market performance for NO legs.
- **NHL YES (drop top 10%):** kept gap **−0.31 pp** (CI **[−1.05, +0.43]**), but dropped legs hit 74.74% vs proxy 82.82%, giving gap difference **+7.77 pp** (CI **[+5.86, +9.59]**, Holm q = 0.036). Kept ROI is still negative (**−1.18%**). Given the NB2 proxy price, this is a model-proxy correction, not evidence of market edge.
- **NHL NO (drop top 30%):** kept gap **+0.21 pp** (CI **[−0.09, +0.51]**), gap difference **+3.48 pp** (CI **[+2.04, +4.89]**, Holm q = 0.036), kept ROI **−0.27%** (CI **[−0.60, +0.06]**). Near-zero kept edge; still not positive after fee vs proxy.
- **NCAAB:** kept excess gap is negative at every cutoff and side; at drop 10% YES kept gap **−2.34 pp** (CI **[−4.63, −0.03]**), NO kept gap **−0.49 pp** (CI **[−1.80, +0.78]**); no ROI or gap-difference test survives multiplicity. Model AUC is below offset-only in both sides.
- **Parlay effect:** survival of synthetic 20-leg and 40-leg stacks rises after pruning in every group, driven by the same market-level hit-rate separation. Example NBA YES 20-leg: 10.05% → 18.10% (+8.05 pp, CI [+7.34, +8.81]); 40-leg: 1.01% → 3.28% (+2.27 pp, CI [+1.95, +2.63]). This does not establish positive EV; it is an independence-based hit-rate product.

## 3. Data and walk-forward design

All inputs are read-only parquet files in `research/freebuff_runs/`.

| Sport / sample | Source | Band rows retained (0.80 ≤ p_market ≤ 0.98) | Walk-forward folds (train → test) | OOS legs |
|---|---|---:|---|---:|
| NBA (all 4 stats) | `fs_nba_base.parquet` alt columns YES c=1..6, NO c=1..8 | 286,112 (YES 97,016; NO 189,096) | 2023-24 → 2024-25; 2023-24+2024-25 → 2025-26 | YES 65,818; NO 129,546 |
| NBA 3PT (rich features) | `threep_hist_alt.parquet` + rest/B2B join from `fs_nba_base.parquet` | 39,985 (YES 8,504; NO 31,481) | 2023-24 → 2024-25; 2023-24+2024-25 → 2025-26 | YES 5,830; NO 21,570 |
| NHL (goals, assists, points, SOG) | `fs_nhl_dataset.parquet`; alt thresholds constructed from prior rates | 80,023 candidates after cap (YES 16,023; NO 64,000) | 2023-24 → 2024-25; +2024-25 → 2025-26; +2025-26 → 2026-27 | YES 9,979; NO 34,893 |
| NCAAB | `ncaab_legs.parquet` + causal game features from `fs_ncaab_features.parquet` | 22,916 (YES 8,146; NO 14,770) | NOV (Nov 1–27) → FWD (Dec 1–16) | YES 2,451; NO 4,522 |

Definitions:
- **High-probability band:** `0.80 <= p_market <= 0.98` for the leg's side. `p_raw` was defined as a fallback only if `p_market` is missing (no rows in these files needed the fallback). YES and NO are always kept separate.
- **NBA `p_market`:** alt `p_implied` / `mkt_alt_pois` (Poisson translation of closing main-line no-vig probability; not an alt ask).
- **NHL `p_market`:** per-fold NB2 tail probability from training-season alpha and prior rate60 × `toi_prior` / 60; **not** a real market price. `p_raw` is a rolling-prior normal tail used for the market-vs-model gap.
- **NCAAB `p_market`:** the Kalshi ask `a` in `ncaab_legs.parquet`; `p_raw` is the raw model probability `p`.
- **Clusters:** game id (`gid`/`game_id`) for game-clustered CIs; date string for date-clustered CIs.
- **Exclusions:** Nov 28–29, 2026 outcomes removed from all fitting. NCAAB file had no rows on those dates. NHL 540 rows on those dates were dropped before building. FWD split is strictly after Nov 27.
- **Fee-adjusted profit:** `y - a - 0.07*a*(1-a)` where `a = p_market` (price proxy for NBA/NHL/NBA_3PT; actual ask for NCAAB). ROI is `100 * sum(profit)/sum(a)`; cents/contract columns are in the CSV/JSON.

## 4. Method

### 4.1 Features and monotone signs

Domain-monotone features followed the requested directions. Signs are for `P(miss) = P(1 - hit)`; +1 means larger feature value raises miss risk.

- **NBA:** prior alt miss rate (+), minute SD (+), minute CV (+), minute floor/pct>=24 (−), minute pct>=20 (−), p(LT24) (+), p(LT20) (+), cushion in SDs (−), blowout proxy/rate and garbage-game proxy (+ YES, − NO), B2B/3-in-4/4-in-6/5-in-8/games-last-7/travel/|tz| (+), rest days and rest advantage (−), market-vs-model gap (`p_raw - p_market`, +), prior games (−), stat code (0).
- **NBA_3PT:** same core plus fouls per 36 prior (+ YES, − NO), with blowout rate/proxy sign reversed for NO.
- **NHL:** prior 30-game miss rate (+), prior count SD (+), |TOI trend| and |PP-share trend| (+), TOI prior/prior3/PP-TOI/PP-share/shifts floor (−), cushion in prior SDs (−), game mismatch/blowout charge (+ YES, − NO), B2B/3-in-4/travel/|tz| (+), player rest and team rest (−), market-vs-model gap (+), prior games (−), stat code (0).
- **NCAAB:** market-vs-model gap (+), early season (+), prior games min (−), continuity min (−), min rest (−), rest mismatch (+), B2B any (+), game mismatch/blowout (+ YES, − NO), total tempo (high tempo raises over miss risk / lowers under miss risk: − YES, + NO), and unconstrained categorical/context flags (`neutral`, `is_conf`, family, main-line flag, pace proxies, |strike|; sign 0).

### 4.2 Models

All models predict `miss = 1 - hit` using `logit(1 - p_market)` as the fixed base margin/offset:
- `mono_lgb`: LightGBM binary classifier with `monotone_constraints` (basic), 15 leaves, lr 0.05, min_child_samples 50, feature/bagging 0.8, L2 2.0, 80 rounds, `init_score` offset.
- `mono_xgb`: XGBoost binary:logistic with `monotone_constraints`, depth 4, eta 0.05, subsample/colsample 0.8, min_child_weight 20, L2 2.0, 80 rounds, `base_margin` offset.
- `unconstrained_lgb`: same LightGBM without monotone constraints.
- `logistic`: offset logistic ablation with L2 (0.02) on median-imputed, standardized features (fitted only on the training fold; scored full train for cutoff freezing).
- Training subsample caps per fold: NBA 60k, NBA_3PT 40k, NHL 50k, NCAAB 30k (all training rows used for cutoff distribution). All split/threshold/model choices use prior seasons only.

### 4.3 Frozen cutoffs and OOS scoring

For each fold and model, `q70`, `q80`, `q90` of the model's risk score on the training seasons were frozen. On the held-out season, legs above the cutoff were marked dropped (nominal top 10%, 20%, 30% risk). Actual OOS kept fractions differ slightly from nominal and are reported. Predictions from all folds were pooled per sport × side; bootstrap CIs resample the same game (or date) clusters for kept and dropped groups (paired), B = 1000. BH and Holm were applied across the 18 primary `mono_lgb` tests (NBA/NHL/NCAAB × YES/NO × cutoffs) for hit difference, gap difference, and ROI difference; NBA_3PT is a separate 6-test secondary family.

## 5. Results

### 5.1 Model discrimination OOS (AUC; higher is better)

| Sport | Side | n | offset-only | mono LGB | mono XGB | unconstrained LGB | logistic |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | YES | 65,818 | 0.6494 | 0.6619 | 0.6617 | 0.6630 | 0.6637 |
| NBA | NO | 129,546 | 0.6354 | 0.6335 | 0.6335 | 0.6364 | 0.6364 |
| NBA_3PT | YES | 5,830 | 0.6071 | 0.5973 | 0.5983 | 0.5764 | 0.6088 |
| NBA_3PT | NO | 21,570 | 0.6597 | 0.6553 | 0.6575 | 0.6485 | 0.6576 |
| NHL | YES | 9,979 | 0.6281 | 0.6537 | 0.6553 | 0.6498 | 0.6621 |
| NHL | NO | 34,893 | 0.6772 | 0.6960 | 0.6971 | 0.7090 | 0.7102 |
| NCAAB | YES | 2,451 | 0.6684 | 0.6079 | 0.6270 | 0.6105 | 0.6463 |
| NCAAB | NO | 4,522 | 0.6672 | 0.6541 | 0.6470 | 0.6330 | 0.6492 |

Brier and log-loss for every model are in `fbq002_model_metrics.csv` and the JSON. Mono LGB improves Brier vs offset-only in NBA YES (0.0941 vs 0.0943), NHL YES (0.1282 vs 0.1304), and NHL NO (0.0728 vs 0.0733). It is slightly worse in NBA NO (0.0982 vs 0.0980), NBA_3PT YES (0.1282 vs 0.1269), NBA_3PT NO (0.0840 vs 0.0835), NCAAB YES (0.1052 vs 0.1010), and NCAAB NO (0.0910 vs 0.0903).

### 5.2 Primary cutoff results (monotonic LightGBM, game-clustered 95% CIs)

Gap = kept/leg realized hit rate minus `p_market` (pp). Gap kept−dropped = excess-over-market gap of kept minus that of dropped. Positive is good for a drop filter. ROI uses the available price proxy as described above.

| Sport | Side | Drop | Kept % | Kept hit | Kept p_mkt | Kept gap pp [95% CI] | Dropped hit | Dropped p_mkt | Gap kept−dropped pp [95% CI] | Holm q (gap) |
|---|---|---:|---:|---:|---:|---|---:|---:|---|---:|
| NBA | YES | 10% | 71.4% | 91.81% | 90.55% | +1.26 [+0.93, +1.59] | 82.50% | 82.81% | +1.57 [+0.98, +2.15] | 0.036 |
| NBA | YES | 20% | 81.8% | 90.87% | 89.66% | +1.21 [+0.88, +1.55] | 81.41% | 82.37% | +2.17 [+1.44, +2.91] | 0.036 |
| NBA | YES | 30% | 91.7% | 89.93% | 88.90% | +1.03 [+0.71, +1.37] | 80.55% | 82.06% | +2.54 [+1.42, +3.61] | 0.036 |
| NBA | NO | 10% | 70.8% | 91.05% | 92.91% | -1.86 [-2.15, -1.58] | 83.12% | 83.73% | -1.25 [-1.62, -0.87] | 0.036 |
| NBA | NO | 20% | 81.0% | 90.26% | 91.97% | -1.71 [-2.01, -1.43] | 82.22% | 82.79% | -1.14 [-1.55, -0.70] | 0.036 |
| NBA | NO | 30% | 91.2% | 89.48% | 91.02% | -1.54 [-1.84, -1.27] | 81.02% | 82.01% | -0.55 [-1.23, +0.20] | 0.851 |
| NHL | YES | 10% | 73.0% | 87.70% | 88.00% | -0.31 [-1.05, +0.43] | 74.74% | 82.82% | +7.77 [+5.86, +9.59] | 0.036 |
| NHL | YES | 20% | 82.7% | 86.73% | 87.46% | -0.74 [-1.47, -0.02] | 72.07% | 82.48% | +9.68 [+7.60, +12.05] | 0.036 |
| NHL | YES | 30% | 91.6% | 85.56% | 87.02% | -1.46 [-2.19, -0.78] | 69.37% | 82.11% | +11.28 [+8.07, +14.38] | 0.036 |
| NHL | NO | 10% | 71.2% | 94.65% | 94.51% | +0.14 [-0.15, +0.41] | 84.63% | 85.35% | +0.86 [+0.15, +1.66] | 0.192 |
| NHL | NO | 20% | 81.0% | 93.91% | 93.68% | +0.24 [-0.05, +0.51] | 82.57% | 84.14% | +1.82 [+0.89, +2.70] | 0.036 |
| NHL | NO | 30% | 90.9% | 92.96% | 92.75% | +0.21 [-0.09, +0.51] | 79.68% | 82.95% | +3.48 [+2.04, +4.89] | 0.036 |
| NCAAB | YES | 10% | 78.3% | 89.06% | 91.40% | -2.34 [-4.63, -0.03] | 84.96% | 84.66% | -2.64 [-6.39, +1.08] | 0.851 |
| NCAAB | YES | 20% | 88.7% | 88.87% | 90.65% | -1.78 [-4.08, +0.26] | 82.61% | 84.29% | -0.10 [-5.57, +5.53] | 1.000 |
| NCAAB | YES | 30% | 95.0% | 88.49% | 90.25% | -1.75 [-4.03, +0.32] | 81.97% | 83.98% | +0.26 [-7.61, +9.17] | 1.000 |
| NCAAB | NO | 10% | 72.1% | 92.33% | 92.83% | -0.49 [-1.80, +0.78] | 82.55% | 84.83% | +1.78 [-0.36, +4.07] | 0.629 |
| NCAAB | NO | 20% | 83.1% | 91.17% | 91.91% | -0.74 [-2.14, +0.66] | 81.89% | 84.12% | +1.49 [-1.82, +4.68] | 1.000 |
| NCAAB | NO | 30% | 92.5% | 90.44% | 91.18% | -0.75 [-2.11, +0.52] | 79.29% | 83.30% | +3.27 [-1.26, +8.19] | 0.851 |

### 5.3 Raw hit difference, fee-adjusted ROI, and miss capture (game-clustered 95% CIs)

ROI is `100 * sum(y - a - 0.07*a*(1-a)) / sum(a)`.

| Sport | Side | Drop | Hit diff pp [95% CI] | ROI kept % [95% CI] | ROI dropped % | ROI diff pp [95% CI] | BH q ROI | Holm q ROI | Miss lift | Miss recall |
|---|---|---:|---|---:|---:|---|---:|---:|---:|---:|
| NBA | YES | 10% | +9.30 [+8.72, +9.90] | +0.75 [+0.38, +1.10] | -1.57 | +2.32 [+1.62, +3.05] | 0.004 | 0.036 | 2.14x | 46.1% |
| NBA | YES | 20% | +9.46 [+8.74, +10.19] | +0.64 [+0.27, +1.00] | -2.39 | +3.03 [+2.14, +3.93] | 0.004 | 0.036 | 2.04x | 31.2% |
| NBA | YES | 30% | +9.38 [+8.26, +10.52] | +0.40 [+0.02, +0.77] | -3.10 | +3.50 [+2.15, +4.84] | 0.004 | 0.036 | 1.93x | 14.9% |
| NBA | NO | 10% | +7.93 [+7.53, +8.29] | -2.49 [-2.79, -2.18] | -1.86 | -0.63 [-1.09, -0.20] | 0.025 | 0.126 | 1.89x | 43.8% |
| NBA | NO | 20% | +8.05 [+7.62, +8.49] | -2.41 [-2.71, -2.12] | -1.89 | -0.51 [-1.03, +0.03] | 0.096 | 0.448 | 1.83x | 30.0% |
| NBA | NO | 30% | +8.46 [+7.74, +9.19] | -2.30 [-2.63, -1.97] | -2.47 | +0.16 [-0.70, +1.04] | 0.787 | 1.000 | 1.80x | 14.9% |
| NHL | YES | 10% | +12.96 [+11.08, +14.72] | -1.18 [-1.95, -0.35] | -10.96 | +9.78 [+7.55, +11.87] | 0.004 | 0.036 | 2.05x | 43.2% |
| NHL | YES | 20% | +14.66 [+12.44, +16.80] | -1.71 [-2.51, -0.86] | -13.85 | +12.14 [+9.50, +14.76] | 0.004 | 0.036 | 2.10x | 30.5% |
| NHL | YES | 30% | +16.19 [+13.09, +19.46] | -2.57 [-3.37, -1.83] | -16.77 | +14.19 [+10.35, +18.19] | 0.004 | 0.036 | 2.12x | 16.3% |
| NHL | NO | 10% | +10.02 [+9.24, +10.79] | -0.23 [-0.56, +0.06] | -1.86 | +1.63 [+0.74, +2.54] | 0.008 | 0.040 | 2.87x | 53.8% |
| NHL | NO | 20% | +11.35 [+10.39, +12.30] | -0.18 [-0.48, +0.14] | -2.98 | +2.80 [+1.68, +3.91] | 0.004 | 0.036 | 2.86x | 40.1% |
| NHL | NO | 30% | +13.28 [+12.03, +14.86] | -0.27 [-0.60, +0.06] | -5.13 | +4.86 [+3.35, +6.73] | 0.004 | 0.036 | 2.89x | 22.3% |
| NCAAB | YES | 10% | +4.09 [+0.28, +7.70] | -3.15 [-5.05, -0.80] | -0.70 | -2.44 [-6.79, +1.82] | 0.293 | 0.975 | 1.37x | 27.6% |
| NCAAB | YES | 20% | +6.26 [+1.00, +11.37] | -2.60 [-4.34, -0.62] | -3.08 | +0.48 [-5.63, +6.56] | 0.891 | 1.000 | 1.56x | 16.6% |
| NCAAB | YES | 30% | +6.53 [-1.98, +15.03] | -2.60 [-4.23, -0.50] | -3.51 | +0.91 [-9.04, +10.94] | 0.891 | 1.000 | 1.57x | 7.6% |
| NCAAB | NO | 10% | +9.78 [+7.47, +11.93] | -1.02 [-2.26, +0.05] | -3.73 | +2.71 [+0.05, +5.24] | 0.078 | 0.384 | 2.28x | 46.8% |
| NCAAB | NO | 20% | +9.28 [+6.20, +12.45] | -1.35 [-2.68, -0.12] | -3.75 | +2.40 [-1.24, +6.20] | 0.236 | 0.919 | 2.05x | 29.4% |
| NCAAB | NO | 30% | +11.15 [+6.59, +16.27] | -1.42 [-2.91, +0.08] | -5.98 | +4.56 [-0.87, +10.54] | 0.147 | 0.635 | 2.17x | 14.9% |

All 18 pure hit-difference tests have game-bootstrap p = 0.0020 (the B=1000 floor), BH q = 0.0024, Holm q = 0.0360. This reflects that the drop rule selects lower-`p_market` legs; it should not be read as proof that hidden tail risk beyond market probability is filtered.

### 5.4 Date-clustered robustness (primary mono LGB)

| Sport | Side | Drop | Gap kept date CI (pp) | Gap diff date CI (pp) | ROI diff date CI (pp) |
|---|---|---:|---|---|---|
| NBA | YES | 10% | +1.26 [+0.94, +1.57] | +1.57 [+0.94, +2.17] | +2.32 [+1.61, +3.09] |
| NBA | YES | 20% | +1.21 [+0.88, +1.54] | +2.17 [+1.47, +2.91] | +3.03 [+2.19, +3.91] |
| NBA | YES | 30% | +1.03 [+0.70, +1.34] | +2.54 [+1.40, +3.66] | +3.50 [+2.18, +4.87] |
| NBA | NO | 10% | -1.86 [-2.14, -1.59] | -1.25 [-1.63, -0.85] | -0.63 [-1.10, -0.21] |
| NBA | NO | 20% | -1.71 [-1.99, -1.42] | -1.14 [-1.57, -0.67] | -0.51 [-1.05, -0.02] |
| NBA | NO | 30% | -1.54 [-1.84, -1.24] | -0.55 [-1.26, +0.19] | +0.16 [-0.74, +1.04] |
| NHL | YES | 10% | -0.31 [-1.07, +0.36] | +7.77 [+5.87, +9.65] | +9.78 [+7.59, +11.76] |
| NHL | YES | 20% | -0.74 [-1.46, -0.05] | +9.68 [+7.54, +11.88] | +12.14 [+9.68, +14.74] |
| NHL | YES | 30% | -1.46 [-2.12, -0.81] | +11.28 [+8.41, +14.33] | +14.19 [+10.56, +17.64] |
| NHL | NO | 10% | +0.14 [-0.16, +0.42] | +0.86 [+0.14, +1.58] | +1.63 [+0.77, +2.55] |
| NHL | NO | 20% | +0.24 [-0.05, +0.52] | +1.82 [+0.91, +2.78] | +2.80 [+1.66, +3.83] |
| NHL | NO | 30% | +0.21 [-0.06, +0.49] | +3.48 [+2.10, +4.87] | +4.86 [+3.21, +6.57] |
| NCAAB | YES | 10% | -2.34 [-4.01, -0.28] | -2.64 [-5.68, +0.77] | -2.44 [-5.86, +1.63] |
| NCAAB | YES | 20% | -1.78 [-3.33, -0.01] | -0.10 [-3.20, +3.96] | +0.48 [-3.68, +4.85] |
| NCAAB | YES | 30% | -1.75 [-3.31, +0.11] | +0.26 [-7.89, +9.15] | +0.91 [-8.33, +12.18] |
| NCAAB | NO | 10% | -0.49 [-1.54, +0.62] | +1.78 [+0.31, +3.12] | +2.71 [+1.00, +4.20] |
| NCAAB | NO | 20% | -0.74 [-1.98, +0.40] | +1.49 [-0.64, +3.00] | +2.40 [-0.12, +4.38] |
| NCAAB | NO | 30% | -0.75 [-2.06, +0.56] | +3.27 [-0.26, +6.73] | +4.56 [+0.33, +9.03] |

Date-clustered intervals are similar to game-clustered ones except NCAAB, where the few test dates make date CIs wide or borderline.

### 5.5 Model ablation at the 20% cutoff (kept-minus-dropped excess gap and ROI; game-clustered)

| Sport | Side | mono LGB gapdiff pp (p) | mono XGB gapdiff pp (p) | unconstrained LGB gapdiff pp (p) | logistic gapdiff pp (p) | mono LGB ROI diff pp (p) |
|---|---|---:|---:|---:|---:|---:|
| NBA | YES | +2.17 (0.002) | +2.16 (0.002) | +3.06 (0.002) | +2.84 (0.002) | +3.03 (0.002) |
| NBA | NO | -1.14 (0.002) | -1.42 (0.002) | -0.89 (0.002) | -1.11 (0.002) | -0.51 (0.064) |
| NBA_3PT | YES | +1.13 (0.454) | +0.78 (0.587) | +0.70 (0.561) | +2.59 (0.070) | +1.99 (0.182) |
| NBA_3PT | NO | -0.07 (0.959) | -0.10 (0.905) | -0.72 (0.198) | -0.55 (0.320) | +0.67 (0.292) |
| NHL | YES | +9.68 (0.002) | +9.38 (0.002) | +8.56 (0.002) | +10.18 (0.002) | +12.14 (0.002) |
| NHL | NO | +1.82 (0.002) | +1.80 (0.004) | +3.78 (0.002) | +3.02 (0.002) | +2.80 (0.002) |
| NCAAB | YES | -0.10 (0.945) | +0.13 (0.973) | +0.18 (0.989) | +1.87 (0.498) | +0.48 (0.875) |
| NCAAB | NO | +1.49 (0.360) | +1.75 (0.268) | +0.65 (0.653) | +0.20 (0.843) | +2.40 (0.184) |

The directional signal in NBA YES, NHL YES and NHL NO is present in all four model families, not just monotone GBDTs; monotone constraints do not create it. NBA NO is negative in every model family. NCAAB signals are not significant.

### 5.6 Synthetic 20-leg and 40-leg stack survival (independent random stacks; before → after pruning)

This table reports the independent-stack identity `mean(hit)^L` for before vs after pruning, with date/game-cluster bootstrap CIs on the difference. The MC stack-survival values in the CSV/JSON are similar. Same-game correlation is not modeled.

| Sport | Side | Drop | 20-leg all | 20-leg kept | diff [95% CI] | 40-leg all | 40-leg kept | diff [95% CI] |
|---|---|---:|---:|---:|---|---:|---:|---|
| NBA | YES | 10% | 10.05% | 18.10% | +8.05pp [7.34, 8.81] | 1.01% | 3.28% | +2.27pp [1.95, 2.63] |
| NBA | YES | 20% | 10.05% | 14.74% | +4.69pp [4.27, 5.14] | 1.01% | 2.17% | +1.16pp [0.99, 1.36] |
| NBA | YES | 30% | 10.05% | 11.96% | +1.91pp [1.64, 2.21] | 1.01% | 1.43% | +0.42pp [0.34, 0.52] |
| NBA | NO | 10% | 9.16% | 15.33% | +6.17pp [5.74, 6.63] | 0.84% | 2.35% | +1.51pp [1.34, 1.73] |
| NBA | NO | 20% | 9.16% | 12.89% | +3.73pp [3.44, 4.05] | 0.84% | 1.66% | +0.82pp [0.72, 0.93] |
| NBA | NO | 30% | 9.16% | 10.83% | +1.67pp [1.50, 1.86] | 0.84% | 1.17% | +0.33pp [0.29, 0.39] |
| NHL | YES | 10% | 3.21% | 7.24% | +4.03pp [3.22, 4.98] | 0.10% | 0.52% | +0.42pp [0.29, 0.59] |
| NHL | YES | 20% | 3.21% | 5.79% | +2.59pp [2.02, 3.17] | 0.10% | 0.34% | +0.23pp [0.16, 0.34] |
| NHL | YES | 30% | 3.21% | 4.42% | +1.21pp [0.92, 1.52] | 0.10% | 0.20% | +0.09pp [0.06, 0.13] |
| NHL | NO | 10% | 17.91% | 33.29% | +15.37pp [13.99, 16.73] | 3.21% | 11.08% | +7.87pp [6.81, 8.98] |
| NHL | NO | 20% | 17.91% | 28.48% | +10.57pp [9.54, 11.64] | 3.21% | 8.11% | +4.90pp [4.25, 5.61] |
| NHL | NO | 30% | 17.91% | 23.24% | +5.33pp [4.67, 5.99] | 3.21% | 5.40% | +2.19pp [1.85, 2.56] |
| NCAAB | YES | 10% | 8.06% | 9.85% | +1.79pp [0.51, 4.65] | 0.65% | 0.97% | +0.32pp [0.05, 1.05] |
| NCAAB | YES | 20% | 8.06% | 9.45% | +1.39pp [0.49, 2.95] | 0.65% | 0.89% | +0.24pp [0.07, 0.71] |
| NCAAB | YES | 30% | 8.06% | 8.67% | +0.61pp [-0.08, 1.99] | 0.65% | 0.75% | +0.10pp [-0.01, 0.53] |
| NCAAB | NO | 10% | 11.14% | 20.29% | +9.15pp [7.58, 10.93] | 1.24% | 4.12% | +2.87pp [1.85, 4.04] |
| NCAAB | NO | 20% | 11.14% | 15.74% | +4.60pp [3.63, 5.41] | 1.24% | 2.48% | +1.24pp [0.78, 1.80] |
| NCAAB | NO | 30% | 11.14% | 13.40% | +2.27pp [1.44, 3.19] | 1.24% | 1.80% | +0.56pp [0.29, 0.98] |

### 5.7 NBA 3PT rich-feature secondary sample (blowout/foul/minutes)

| Side | Drop | Kept % | Kept hit | Kept p_mkt | Kept gap pp [95% CI] | Gap kept−dropped pp [95% CI] | Holm q gap | ROI kept % | ROI diff pp [95% CI] |
|---|---:|---:|---:|---:|---|---|---:|---:|---|
| YES | 10% | 68.6% | 87.00% | 89.35% | -2.36 [-3.33, -1.43] | +0.43 [-1.60, +2.52] | 1.000 | -3.37 | +1.17 [-1.15, +3.56] |
| YES | 20% | 80.4% | 86.27% | 88.53% | -2.27 [-3.18, -1.34] | +1.13 [-1.50, +3.59] | 1.000 | -3.35 | +1.99 [-0.91, +5.01] |
| YES | 30% | 90.2% | 85.43% | 87.94% | -2.51 [-3.43, -1.60] | -0.23 [-3.76, +3.33] | 1.000 | -3.69 | +0.37 [-3.93, +4.59] |
| NO | 10% | 70.1% | 93.14% | 93.94% | -0.80 [-1.23, -0.38] | -0.26 [-1.17, +0.65] | 1.000 | -1.27 | +0.42 [-0.67, +1.39] |
| NO | 20% | 80.5% | 92.33% | 93.07% | -0.74 [-1.17, -0.30] | -0.07 [-1.18, +1.08] | 1.000 | -1.27 | +0.67 [-0.57, +2.08] |
| NO | 30% | 90.3% | 91.38% | 92.16% | -0.79 [-1.24, -0.34] | -0.65 [-2.32, +1.03] | 1.000 | -1.39 | -0.02 [-1.84, +2.05] |

The rich threes features (foul36, blowout, minutes) do not produce a monotone model that beats the offset-only baseline (AUC 0.597 vs 0.607 YES; 0.655 vs 0.660 NO), and no gap/ROI test survives BH/Holm in its 6-test secondary family (Holm q = 1.000 for gap).

## 6. Multiplicity summary

- **Primary family (NBA/NHL/NCAAB × YES/NO × 10/20/30% = 18 tests, mono LGB):**
  - Raw hit difference (kept−dropped): all p = 0.0020 (B=1000 floor), BH q = 0.0024, Holm q = 0.0360. This metric is largely mechanical via `p_market`.
  - Excess-gap difference: survives Holm (q = 0.036) for NBA YES (all 3 cutoffs), NBA NO (10% and 20%; negative), NHL YES (all 3), NHL NO (20% and 30%); NHL NO 10% has Holm q = 0.192. NCAAB does not survive (min Holm q = 0.629 at NO 10%).
  - Fee-adjusted ROI difference: survives Holm (q = 0.036–0.040) for NBA YES, NBA NO 10% is negative (Holm q = 0.126; BH 0.025), NHL YES, NHL NO; NCAAB ROI difference does not survive (min Holm q = 0.384).
- **Secondary NBA_3PT family (2 sides × 3 cutoffs = 6 tests):** no gap or ROI test survives Holm (all q = 1.000 for gap; min BH q ROI = 0.310). Raw hit differences have BH q = 0.0033 but this is again market selection.
- **Interpretation:** After multiplicity, the only positive relative-to-market results are NBA YES (small, +1–2.5 pp, fair-price proxy), NHL YES (large but against a prior-model proxy and still negative absolute ROI), and NHL NO (near-zero kept gap, ROI still ~−0.2%). NBA NO is significantly *worse* than the dropped legs after filtering. No result is a confirmed deployable edge.

## 7. What worked, what failed, and next step

**Worked (as risk-ranking diagnostics):**
- NBA YES: monotone and ablation models rank miss risk beyond the market offset (AUC +0.0125 over offset-only); dropping top 10–30% lifts kept-leg realized hit above `p_market` by +1.0 to +1.3 pp and lifts fee-adjusted ROI vs the translated fair proxy to +0.4% to +0.8%.
- NHL proxy: prior-30 miss rate, TOI floor/trend, cushion, rest/B2B, and mismatch features separate a clear trap tail in NHL YES (dropped 74.7% hit vs 82.8% proxy) and smaller trap tail in NHL NO; the monotone model AUC is +0.019–0.026 over the offset-only proxy baseline.
- Synthetic 20/40-leg survival rises materially after pruning in every sport × side (independence-based).

**Failed / cautioned:**
- NBA NO: dropping highest predicted risk worsens excess-over-market performance (gap diff −1.25 pp at 10%, Holm q = 0.036) and ROI difference is negative; the model AUC is slightly below the offset-only baseline.
- NCAAB: model AUC falls below the offset-only baseline, kept excess gaps are negative, and no test survives multiplicity. With one Nov→Dec window and limited features, NCAAB is not validated.
- NBA 3PT rich-feature sample: blowout/foul/minutes features add no robust OOS gain over the offset-only baseline; kept legs underperform their translated price.
- Monotone constraints are not the source of any positive result; unconstrained and logistic ablations perform equally or better in most groups.
- No real-ask/tradeable claim can be made for NBA or NHL because the price columns are translated fair/prior-model proxies; NCAAB uses real ask and shows kept ROI negative (−1.0% to −3.2%).

**Next extrapolation hook:** evaluate the NBA YES (and NHL NO) frozen risk-score cutoffs on real Kalshi alt ask quotes in forward Dec 2026+ data, using actual bid/ask plus `0.07*a*(1-a)` and same-game/date clustered parlay stacks. Check whether the NBA YES +1.0–1.3 pp excess over translated fair survives an ask spread; also test whether NCAAB features improve once player-level prior miss/minutes features are available across multiple seasons.

## Files

- `fbq002_tail_risk.py` — experiment script (read-only derived parquet inputs; no DB access).
- `fbq002_monotonic_tail_risk.md` — this report.
- `fbq002_monotonic_tail_risk.json` — full summary JSON (data summary, folds, model metrics, all 96 model × sport × side × cutoff results, methodology, verdict).
- `fbq002_cutoff_results.csv` — all cutoff results including game/date CIs, BH/Holm q, ROI, parlay survival.
- `fbq002_model_metrics.csv` — OOS AUC/Brier/log-loss per model including offset-only baseline.
- `fbq002_folds.csv`, `fbq002_fold_cutoffs.csv` — walk-forward fold counts and frozen train risk quantiles.
- `fbq002_oos_*.parquet` — pooled OOS predictions and kept flags for reproducibility.
- `fbq002_run.log` — runtime log.
