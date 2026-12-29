# FBQ-071 — Hierarchical EB player-level NB2 dispersion prior (player within position within stat) with market-implied mean

**Study:** FBQ-071 | **Pillar:** ml_methods_equations | **Parent studies:** FBQ-054, FBQ-039, FBQ-037 | **Date:** 2026-12-17 | **Verdict:** NO EDGE

## 1. Hypothesis

FBQ-054 learned no dispersion from game features; dispersion may instead be a stable player trait (volatile scorers vs steady role players). Hypothesis: an EB-shrunk player alpha (normal-normal prior on log alpha by stat x position, estimated on train seasons) combined with a market-implied mean improves far-rung (80-98%) Brier and calibration of NBA alt-rung legs vs global alpha, and alpha persists season to season.

**Result in one sentence:** player dispersion is moderately persistent (player-clustered log-alpha Pearson r = 0.24-0.27) and EB player alpha beats global-alpha NB2 on far-rung Brier by -0.0055 (pooled 80-98, game/date CIs exclude 0), but it still loses to translated market fair (+0.0017 Brier) and to the feature-based ZINB GLM baseline (+0.0024 Brier), and on the Dec 2026 real-ask panel model-selected post-fee ROI is negative; verdict is **NO EDGE**.

## 2. Data

- `research/freebuff_runs/fs_nba_base.parquet`: 73,943 NBA main-line props (2023-24: 24,712; 2024-25: 25,256; 2025-26: 23,975), columns used for fitting/features/outcome: player, pid, gid, date_et, season, stat, line, nv_over, actual, plus pregame features (mean_stat, sd_stat, min_mean, min_sd, cv, n_prior, rest_days, b2b, pace_game, t_pace, dvp_stat, p_pf36, spread_proxy_home, blowout_proxy, starter_pf, posg_pf). Same-game actuals other than `actual` (outcome for alpha estimation) were never used as features.
- `research/freebuff_runs/fs_parlay_legs.parquet`: 631,421 NBA alt rungs (`alt_dist > 0`, `price_source = translated_main_fair`, ask == fair vig-free proxy; 2023-24: 199,617; 2024-25: 219,532; 2025-26: 212,272). Every alt rung matched a base main-line prop 1:1 on (gid, player_key, stat) with 0 date/season mismatches. `f_p_model`/`f_p_market` were never used as features; `actual`/`hit` were targets only.
- `research/freebuff_runs/fs_parlay_forward_legs.parquet`: 7,280 NBA Kalshi-ask legs (2026-12-01..2026-12-16, price_source `kalshi_ask`), 7,210 in the four stat markets (points/rebounds/assists/threes). Used only as a zero-refit secondary forward check; no NFL rows; 5,373 alt rungs, 2,305 with an `alt_dist==0` main-line anchor quote (1,896 in the 80-98% slice; 49 games, 11 dates).
- Excluded dates 2026-11-28 and 2026-11-29: 0 rows in both base and alt-rung panels (rule applied anyway).
- Market-implied mean: invert NB2 survival at the main line (`k = ceil(line)`, `P(Y >= k) = nv_over`) by bisection given each model's alpha; for ZINB baselines the target is adjusted by `1/(1-pi)`.
- Position = `posg_pf` (G/F/C, one value per player in this dataset); hierarchy = stat -> stat x position prior (mean/tau^2 on log alpha) -> player EB posterior. `tau^2` is a DerSimonian-Laird-style method-of-moments/maximum-likelihood prior variance with a 0.01 log-scale floor (ast and reb hit the floor; pts F/G showed larger tau^2 0.69/0.31).

## 3. Folds (fixed chronological walk-forward)

| Fold | Test season | Train seasons | Train base rows | Test rungs | Train max date | Test min date | Test max date | gid overlap |
|---|---:|---|---:|---:|---|---|---|---:|
| F1 | 2024-25 | 2023-24 | 24,712 | 219,532 | 2024-04-14 | 2024-10-22 | 2025-04-13 | 0 |
| F2 | 2025-26 | 2023-24, 2024-25 | 49,968 | 212,272 | 2025-04-13 | 2025-10-21 | 2026-04-12 | 0 |
| Pooled OOS | 2024-25 + 2025-26 | fold-specific | 49,968 (F2) | 431,804 | - | 2024-10-22 | 2026-04-12 | 0 |

`2026-27 YTD` has no NBA full-season main-line/alt-rung data in these panels; the Dec 1-16 2026 real-ask panel is the only 2026-27 check and is secondary/zero-refit only. No test-season rows were used in fitting, alpha estimation, feature scaling or tuning.

Global stat alpha (train-fold MLE): F1 ast 0.476, pts 0.409, reb 0.285, tpm 0.337; F2 ast 0.459, pts 0.415, reb 0.288, tpm 0.344. Zero-inflation pi: F1 pts 0.0237, tpm 0.0049, ast/reb 0.0.

### Alpha persistence (season to season)

Per-(player, stat) alpha was estimated independently within each season (min n >= 20) from main-line actuals; Pearson correlation of log alpha with player-cluster bootstrap (1,000 draws):

| Pair | Method | n pairs | n players | Pearson | 95% CI (player) | p | Spearman |
|---|---|---:|---:|---:|---|---:|---:|
| 2023-24 vs 2024-25 | MLE | 256 | 69 | 0.2431 | [0.1350, 0.3598] | 0.0010 | 0.2753 |
| 2023-24 vs 2024-25 | MoM | 256 | 69 | 0.2575 | [0.1465, 0.3766] | 0.0010 | 0.2931 |
| 2024-25 vs 2025-26 | MLE | 248 | 65 | 0.2742 | [0.1508, 0.3968] | 0.0010 | 0.3091 |
| 2024-25 vs 2025-26 | MoM | 248 | 65 | 0.2572 | [0.1303, 0.3855] | 0.0010 | 0.2953 |

Player dispersion is a real but modest trait (R^2 about 6-8%), with ast/reb prior variance at the 0.01 floor.

## 4. Results: rung Brier / ECE / RPS (walk-forward OOS)

All 631,421 historical alt rungs are priced with proxy asks (`translated_main_fair`, ask == fair, vig-free). Brier and ECE are computed on side outcome `hit` vs model side probability; 80-98% slice = rungs with consensus fair probability in [0.80, 0.98]. All delta tables use game- and date-clustered bootstrap (1,000 draws); CIs below are the game-clustered ones and date-clustered CIs are in the JSON and are nearly identical.

### 4.1 All alt rungs

| Fold | Model | n | Brier | LogLoss | ECE |
|---|---|---:|---:|---:|---:|
| F1 (2024-25) | EB player MLE | 219,532 | 0.141593 | 0.442674 | 0.027342 |
| F1 | EB player MoM | 219,532 | 0.141511 | 0.442553 | 0.025294 |
| F1 | Global alpha MLE | 219,532 | 0.145841 | 0.455966 | 0.066107 |
| F1 | Position-prior MLE | 219,532 | 0.141699 | 0.443001 | 0.027739 |
| F1 | ZINB-stat baseline | 219,532 | 0.146071 | 0.456489 | 0.068370 |
| F1 | ZINB GLM (features) | 219,532 | 0.140526 | 0.436530 | 0.007595 |
| F1 | Translated fair (market) | 219,532 | 0.140701 | 0.440009 | 0.007248 |
| F2 (2025-26) | EB player MLE | 212,272 | 0.142109 | 0.444387 | 0.029728 |
| F2 | EB player MoM | 212,272 | 0.141928 | 0.443923 | 0.026769 |
| F2 | Global alpha MLE | 212,272 | 0.146253 | 0.457068 | 0.066752 |
| F2 | Position-prior MLE | 212,272 | 0.142413 | 0.445175 | 0.031517 |
| F2 | ZINB-stat baseline | 212,272 | 0.146504 | 0.457623 | 0.069109 |
| F2 | ZINB GLM (features) | 212,272 | 0.140604 | 0.437438 | 0.007468 |
| F2 | Translated fair (market) | 212,272 | 0.140693 | 0.440056 | 0.006788 |
| Pooled | EB player MLE | 431,804 | 0.141846 | 0.443516 | 0.028515 |
| Pooled | EB player MoM | 431,804 | 0.141716 | 0.443226 | 0.026019 |
| Pooled | Global alpha MLE | 431,804 | 0.146044 | 0.456508 | 0.066421 |
| Pooled | Position-prior MLE | 431,804 | 0.142050 | 0.444070 | 0.029596 |
| Pooled | ZINB-stat baseline | 431,804 | 0.146284 | 0.457047 | 0.068732 |
| Pooled | ZINB GLM (features) | 431,804 | 0.140564 | 0.436976 | 0.007533 |
| Pooled | Translated fair (market) | 431,804 | 0.140697 | 0.440032 | 0.006628 |

Pooled OOS games = 874, dates = 323; 24,944 (F1) / 23,774 (F2) prop-level RPS rows.

### 4.2 Focus slice: 80-98% legs

| Fold | Model | n | Brier | LogLoss | ECE |
|---|---|---:|---:|---:|---:|
| F1 (2024-25) | EB player MLE | 99,892 | 0.098891 | 0.344592 | 0.034569 |
| F1 | EB player MoM | 99,892 | 0.098788 | 0.344457 | 0.032645 |
| F1 | Global alpha MLE | 99,892 | 0.104523 | 0.362746 | 0.078050 |
| F1 | Position-prior MLE | 99,892 | 0.098993 | 0.344968 | 0.034472 |
| F1 | ZINB-stat baseline | 99,892 | 0.104794 | 0.363377 | 0.080499 |
| F1 | ZINB GLM (features) | 99,892 | 0.096680 | 0.334232 | 0.005677 |
| F1 | Translated fair (market) | 99,892 | 0.097506 | 0.340160 | 0.008453 |
| F2 (2025-26) | EB player MLE | 95,556 | 0.098051 | 0.343163 | 0.038974 |
| F2 | EB player MoM | 95,556 | 0.097761 | 0.342400 | 0.035787 |
| F2 | Global alpha MLE | 95,556 | 0.103432 | 0.360277 | 0.080041 |
| F2 | Position-prior MLE | 95,556 | 0.098200 | 0.343597 | 0.039586 |
| F2 | ZINB-stat baseline | 95,556 | 0.103741 | 0.360990 | 0.082594 |
| F2 | ZINB GLM (features) | 95,556 | 0.095411 | 0.332132 | 0.007502 |
| F2 | Translated fair (market) | 95,556 | 0.096022 | 0.336902 | 0.007540 |
| Pooled | EB player MLE | 195,448 | 0.098481 | 0.343893 | 0.036710 |
| Pooled | EB player MoM | 195,448 | 0.098286 | 0.343451 | 0.034172 |
| Pooled | Global alpha MLE | 195,448 | 0.103989 | 0.361539 | 0.079023 |
| Pooled | Position-prior MLE | 195,448 | 0.098605 | 0.344298 | 0.036960 |
| Pooled | ZINB-stat baseline | 195,448 | 0.104279 | 0.362210 | 0.081523 |
| Pooled | ZINB GLM (features) | 195,448 | 0.096060 | 0.333205 | 0.006191 |
| Pooled | Translated fair (market) | 195,448 | 0.096781 | 0.338567 | 0.007155 |

### 4.3 Paired Brier / RPS / ECE deltas for the headline EB player-MLE prior

Negative ΔBrier/ΔRPS/ΔECE means the EB prior is better than the reference. CIs are game-clustered; date-clustered CIs are nearly identical (in JSON).

| Fold / slice | Reference | ΔBrier | 95% CI (game) | p (game) |
|---|---|---:|---|---:|
| F1 all | global alpha | -0.004249 | [-0.004541, -0.003943] | 0.0010 |
| F1 all | translated fair | +0.000892 | [+0.000591, +0.001210] | 0.0010 |
| F1 all | ZINB-stat | -0.004478 | [-0.004780, -0.004158] | 0.0010 |
| F1 all | ZINB GLM | +0.001067 | [+0.000659, +0.001484] | 0.0010 |
| F2 all | global alpha | -0.004144 | [-0.004432, -0.003858] | 0.0010 |
| F2 all | translated fair | +0.001416 | [+0.001101, +0.001742] | 0.0010 |
| F2 all | ZINB-stat | -0.004395 | [-0.004692, -0.004092] | 0.0010 |
| F2 all | ZINB GLM | +0.001505 | [+0.001119, +0.001896] | 0.0010 |
| Pooled all | global alpha | -0.004197 | [-0.004404, -0.003991] | 0.0010 |
| Pooled all | translated fair | +0.001150 | [+0.000935, +0.001393] | 0.0010 |
| Pooled all | ZINB-stat | -0.004437 | [-0.004655, -0.004224] | 0.0010 |
| Pooled all | ZINB GLM | +0.001282 | [+0.001010, +0.001570] | 0.0010 |
| F1 80-98 | global alpha | -0.005631 | [-0.005989, -0.005255] | 0.0010 |
| F1 80-98 | translated fair | +0.001385 | [+0.000948, +0.001837] | 0.0010 |
| F2 80-98 | global alpha | -0.005380 | [-0.005752, -0.005032] | 0.0010 |
| F2 80-98 | translated fair | +0.002029 | [+0.001592, +0.002495] | 0.0010 |
| Pooled 80-98 | global alpha | -0.005509 | [-0.005768, -0.005237] | 0.0010 |
| Pooled 80-98 | translated fair | +0.001700 | [+0.001369, +0.002033] | 0.0010 |
| Pooled 80-98 | ZINB-stat | -0.005799 | [-0.006069, -0.005513] | 0.0010 |
| Pooled 80-98 | ZINB GLM | +0.002421 | [+0.002165, +0.002676] | 0.0010 |

- Pooled ΔRPS (all rungs, prop-level): EB vs global -0.003328 [-0.003473, -0.003179] game / [-0.003484, -0.003178] date; EB vs market +0.000965 [+0.000746, +0.001169] game; EB vs ZINB-stat -0.003497; EB vs ZINB GLM +0.001414.
- Pooled 80-98 ΔECE: EB vs global -0.042314 [-0.042714, -0.041905] game / [-0.042798, -0.041826] date; EB vs market +0.029555 [+0.025196, +0.032509] game / [+0.024978, +0.032540] date. EB closes most of global alpha's tail miscalibration but not the gap to market.
- EB MLE vs position-prior (same stat x position prior, no player deviation) pooled Brier difference is only -0.000204 (all) and -0.000124 (80-98), i.e. player-level deviations add a small increment over the position prior.
- Forward/backward consistency: EB MoM is slightly better than EB MLE (pooled 80-98 Brier 0.098286 vs 0.098481) and still loses to market (+0.001506) and ZINB GLM (+0.0023); both fail the market bar.

## 5. Proxy ROI and Dec 2026 forward real-ask check

Historical prices are proxy translated-fair quotes (`ask == fair`, no vig/fee spread); ROI uses the exact Kalshi taker fee `fee = ceil(7*a*(1-a)*100)/100` per $1-face contract and `ROI = sum(y - a - fee)/sum(a + fee)` with one selected leg per prop (max edge). Proxy ROI cannot earn EDGE.

### 5.1 Historical proxy ROI (selected rows, one leg per prop)

| Fold / slice | Model / threshold | n | Hit rate | Mean ask | Post-fee ROI | 95% CI game | 95% CI date |
|---|---|---:|---:|---:|---:|---|---|
| F1 all | EB MLE thr 0.00 | 12,532 | 0.8997 | 0.8604 | +2.98% | [+2.35%, +3.58%] | [+2.31%, +3.62%] |
| F1 all | EB MLE thr 0.02 | 8,878 | 0.8911 | 0.8420 | +4.13% | [+3.34%, +4.86%] | [+3.33%, +4.87%] |
| F2 all | EB MLE thr 0.00 | 11,715 | 0.9068 | 0.8640 | +3.37% | [+2.76%, +3.96%] | [+2.75%, +4.04%] |
| F2 all | EB MLE thr 0.02 | 8,310 | 0.8954 | 0.8464 | +4.11% | [+3.26%, +4.90%] | [+3.26%, +4.93%] |
| Pooled all | EB MLE thr 0.00 | 20,456 | 0.9235 | 0.8860 | +2.88% | [+2.49%, +3.30%] | [+2.42%, +3.33%] |
| Pooled all | EB MLE thr 0.02 | 14,253 | 0.9169 | 0.8724 | +3.68% | [+3.14%, +4.21%] | [+3.16%, +4.20%] |
| Pooled all | ZINB GLM thr 0.02 | 19,640 | 0.9088 | 0.8671 | +3.35% | [+2.86%, +3.84%] | [+2.83%, +3.83%] |

These proxy ROIs are positive and BH-significant (q = 0.0011), but Holm-adjusted p = 0.725 (none survives Holm across 726 tests), and more importantly the historical `ask` equals vig-free translated fair — it is not executable. The canonical frozen-evaluator check on the headline pooled 80-98 slice buying every row at proxy ask (no selection) gives post-fee ROI -2.0435% because of the fee drag.

### 5.2 Dec 1-16 2026 forward real-ask sanity check (zero refit, Kalshi `kalshi_ask`)

Frozen alpha from 2023-24..2025-26 only; forward props restricted to those with an `alt_dist==0` main-line quote so the anchor rung is not one of the evaluated alt rungs (2,305 alt rows, 49 games, 11 dates; 1,896 in the 80-98% slice).

| Slice | Model | n | Brier | LogLoss | ECE |
|---|---|---:|---:|---:|---:|
| all | EB player MLE | 2,305 | 0.122348 | 0.404804 | 0.048654 |
| all | Global alpha MLE | 2,305 | 0.131866 | 0.428282 | 0.084547 |
| all | ZINB-stat | 2,305 | 0.132413 | 0.429454 | 0.086431 |
| all | Translated fair / ask | 2,305 | 0.120894 | 0.406790 | 0.016130 |
| 80-98 | EB player MLE | 1,896 | 0.106238 | 0.367175 | 0.045470 |
| 80-98 | EB player MoM | 1,896 | 0.106054 | 0.366721 | 0.047451 |
| 80-98 | Global alpha MLE | 1,896 | 0.114993 | 0.389580 | 0.077403 |
| 80-98 | ZINB-stat | 1,896 | 0.115460 | 0.390582 | 0.078972 |
| 80-98 | Translated fair / ask | 1,896 | 0.105457 | 0.369364 | 0.016535 |

Forward paired ΔBrier for EB player MLE: all vs market +0.001453 (game CI [-0.003512, +0.005292], date [-0.004036, +0.004671]); all vs global -0.009519 [-0.011293, -0.007708] game; 80-98 vs market +0.000780 (game CI [-0.004061, +0.004543], date [-0.003446, +0.003770]); 80-98 vs global -0.008755 [-0.010700, -0.006670] game; 80-98 vs ZINB-stat -0.009222 [-0.011232, -0.007095] game. EB closes global's calibration error but does not beat the executable ask.

Forward real-ask post-fee ROI (exact taker fee per $1-face, one leg per prop, `price_proxy = false`):

| Slice | Model / threshold | n | Hit rate | Mean ask | Post-fee ROI | 95% CI game | 95% CI date |
|---|---|---:|---:|---:|---:|---|---|
| all | EB MLE thr 0.00 | 182 | 0.8132 | 0.8455 | -5.29% | [-10.90%, +0.55%] | [-11.87%, +0.39%] |
| all | EB MLE thr 0.02 | 97 | 0.7526 | 0.8209 | -9.87% | [-20.04%, +0.11%] | [-16.33%, -2.47%] |
| 80-98 | EB MLE thr 0.00 | 158 | 0.8671 | 0.8801 | -2.70% | [-7.86%, +2.30%] | [-6.08%, +3.00%] |
| 80-98 | EB MLE thr 0.02 | 71 | 0.8169 | 0.8604 | -6.32% | [-15.11%, +3.48%] | [-12.24%, +2.96%] |

No forward cell has ROI > 0, and no cell has both clustered CI lower bounds > 0.

## 6. Headline evaluator, blind recompute, and multiplicity

- **Headline slice:** pooled OOS 2024-25 + 2025-26 NBA alt rungs, 80-98% fair slice, EB player-MLE model, n = 195,448 (874 games, 323 dates). Canonical predictions: `research/freebuff_runs/fbq071_eb_player_dispersion_prior_preds.csv` (`outcome,date,gid,p_market,p_model`, p_market = proxy ask).
- **Frozen evaluator** (`eval --stake contract`, exact per-$1-face taker fee) on the headline: n = 195,448, hit rate 0.888738, Brier 0.098481, LogLoss 0.343893, ECE(10) 0.036710, all-row post-fee ROI -0.020435 (proxy ask). 10 variants evaluated (1 keep, 9 discard; all rc=0, including 7 pooled 80-98 model variants and 3 forward Dec 2026 80-98 variants). Experiment ledger multiplicity: 10 variants, Bonferroni threshold 0.005, ledger p-values 1.0 for the all-row negative-ROI variants.
- **Blind recompute** (`blind_recompute.py --preds fbq071_eb_player_dispersion_prior_preds.csv --claimed fbq071_headline_claims.json --stake contract`): **PROMOTE_OK**, split CLEAN (dates 2024-10-22..2026-04-12), all claims (n, hit_rate, brier, log_loss, ece_10bin, roi_post_fee) reproduced exactly (diff +0.000000).
- **Test ledger:** 726 tests across every cell/subset/metric/model-ref/cluster comparison (Brier, RPS, ECE, proxy ROI, forward, persistence), including discarded variants. Minimum BH q = 0.00112; 674 tests have q <= 0.05 (most are model-worse-than-market or negative/low-edge results); minimum Holm adjusted p = 0.7253 and **0 tests survive Holm**. Among 144 positive-ROI test rows (all historical proxy-ask selections), all have q = 0.0011 but Holm >= 0.725, and none is on executable prices.

## 7. Verdict

**NO EDGE.**

- The mechanism half works: player dispersion persists season to season (player-clustered log-alpha r = 0.24-0.27, both pairs p = 0.001) and EB-shrunk player alpha beats global-alpha NB2 on far-rung Brier by -0.0055 (pooled 80-98, both game/date CIs exclude 0) and cuts ECE from 0.079 to 0.037. However it is still worse than translated market fair (+0.0017 Brier) and feature-based ZINB GLM (+0.0024 Brier), and the incremental gain over the stat x position prior alone is tiny (~0.0001-0.0002 Brier).
- Historical proxy asks are vig-free translated fair, so the positive proxy ROI (+2.9% to +4.1%) cannot earn EDGE even before Holm correction (min Holm p = 0.725).
- On the only executable panel (Dec 1-16 2026 Kalshi real asks), every EB selection is negative post-fee (-2.70% to -9.87%) and no cell clears both clustered CI lower bounds > 0; forward ΔBrier vs market is +0.00078 (80-98, CI includes 0).
- EDGE gate is not met: no executable positive ROI with both cluster CI lower bounds > 0, n >= 50, BH q <= 0.05, PROMOTE_OK (blind recompute is PROMOTE_OK for the calibration table, not an edge claim).

## 8. Limitations

- Historical alt-rung prices are proxies (`translated_main_fair`, ask == fair; vig-free), so historical ROI is optimistic and can never establish EDGE.
- Forward Dec 2026 evaluation covers only NBA props with an `alt_dist==0` main-line quote (2,305 alt rows / 1,896 in 80-98 across 49 games, 11 dates); the Kalshi panel is sparse and has no 2026-27 full-season data. Forward alpha is frozen from 2023-24..2025-26 and player matching uses the historical player-position map.
- Alpha is estimated from main-line actuals only (player-stat sample mean/variance and NB2 profile likelihood), not from alt-rung hits, and minute volatility is not explicitly controlled (min_sd enters only the feature ZINB GLM, not the player-alpha prior). The task risk "minutes uncertainty inflates alpha" was not separately gated.
- The ZINB GLM comparator uses the same market anchor with feature-based mean, stat-level dispersion and zero-inflation; it is a stronger mean model and beats market fair on historical 80-98 Brier (0.09606 vs 0.09678), but it was not evaluated on the forward real-ask panel because forward lacks the historical feature columns.
- EB log-alpha prior variance hits the 0.01 floor for ast and reb (no detectable player dispersion beyond noise) while pts F/G show larger between-player variance; the persistence r ~0.25 is modest and based on ~250 player-stat pairs with n >= 20 in both seasons.
- Bootstrap CIs use 1,000 cluster draws; cluster counts in forward are small (49 games / 11 dates), so forward CIs are wide.

**Why it missed:** dispersion is a modest stable player trait, but the market-implied mean anchor and feature-driven mean calibration dominate rung Brier; EB player alpha only adjusts the tail shape and still trails translated market fair and the feature ZINB GLM, while the positive proxy ROI is an artifact of vig-free translated prices and disappears on real Kalshi asks after fees.

**Next hypothesis:** combine the feature-driven ZINB GLM mean (which beat market fair historically) with the EB player dispersion prior and interact dispersion with minutes uncertainty (`min_sd`); test on a larger real-ask / maker-executable panel with pre-registered fee-adjusted ROI and Holm-corrected selection, and only promote if real-ask post-fee ROI clears both cluster CIs and blind recompute.

## 9. Five-line summary

1. **OOS metric:** walk-forward NBA alt rungs 2024-25 (219,532) + 2025-26 (212,272), pooled 80-98% n=195,448: EB player-MLE Brier 0.098481 vs global alpha 0.103989 (Δ -0.005509), vs translated market fair 0.096781 (Δ +0.001700), vs ZINB GLM 0.096060 (Δ +0.002421); ECE 0.036710 vs global 0.079023 vs market 0.007155.
2. **95% CI / multiplicity:** pooled 80-98 ΔBrier vs global -0.005509 [game -0.005768, -0.005237; date -0.005763, -0.005240]; vs market +0.001700 [game +0.001369, +0.002033; date +0.001360, +0.002034]; player log-alpha persistence r=0.243 [0.135, 0.360] and 0.274 [0.151, 0.397]; 726 tests, min BH q 0.00112, min Holm p 0.725 (0 Holm survivors).
3. **Mechanism:** player dispersion is moderately stable (MoM r 0.257/0.257), so EB shrinkage fixes global-alpha tail miscalibration (ECE -0.0423) but the market-implied mean and feature-based ZINB mean dominate calibration; forward Dec 2026 real-ask EB post-fee ROI is negative (-2.70% 80-98 thr0, CI [-7.86%, +2.30%]; -5.29% all thr0) and ΔBrier vs ask +0.00145 all / +0.00078 80-98 (CIs include 0).
4. **Verdict:** NO EDGE — no executable positive ROI with both cluster CI lower bounds > 0, n>=50, BH q<=0.05; historical positive ROI is vig-free proxy only and fails Holm; headline frozen evaluator n=195,448, Brier 0.098481, all-row proxy post-fee ROI -2.04%, blind recompute PROMOTE_OK.
5. **Artifacts:** `research/freebuff_runs/fbq071_eb_player_dispersion_prior.md`, `.json`, `.py`, `fbq071_eb_player_dispersion_prior_preds.csv` (headline, kept), `fbq071_headline_claims.json`, `fbq071_work/eval/` (10 frozen evaluator variant JSONs + multiplicity), `fbq071_work/blind_recompute.log`; variant prediction CSVs removed by disk hygiene.
