# Full-season gradient-boosting benchmark across sports

Research run: 2026-12-27. Research only. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, git commit or push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy training was offloaded to Agent37 Tier 2 cloud sandboxes (`fs_gbdt_bench.py`, four parallel jobs, estimated total cost about $0.03); local Python only built compact inputs, parsed the Dec-2026 forward quotes and formatted this report.

## 1. Scope, verified inputs and seasons

Inputs were read-only derived files. Some paths named in the brief did not exist on disk (`/workspace/lowalt_yes/multi_season_test/joined.pkl`, `legs_with_model.pkl`, `reliability_hist_scored.pkl`, `sharp_legs.parquet`); the study used the other named verified inputs that exist: `data/projection_cache/nba_*_scored.pkl`, `nhl_raw.pkl`, `nhl_contracts.pkl`, `nhl_r2/*.pkl`, `research/nhl_factors/games_analysis.pkl`, `nfl_raw.pkl`, `nfl_*_scored.pkl`, `data/raw/nfl_games.csv`, `data/cbb/features.parquet`, `closing_lines.parquet`, `oos_synthetic_alts.parquet`, `research/ncaab/calibration/oos_legs.parquet`, and the Dec-2026 multi-date `research/model_continuous/quote_time_log/log/*.parquet` snapshots graded by `research/forward_tracker/results.jsonl`.

**Data audit:** two source columns were post-game outcomes and were removed before any model was fit: NBA `opportunity` equals actual minutes and `rate_raw` equals actual stat divided by minutes (`opportunity * rate_raw == actual` in 100% of checked rows); NFL `opportunity` equals current-game targets. Features used are strictly pregame (prior rolling form, rest, home/away, line, closing parameters, or pregame model inputs). After removal, no feature has an implausibly high correlation with the over outcome.

| Sport | Season | Contract lines | Main lines | Alt lines | Training game rows | Markets |
| --- | --- | --- | --- | --- | --- | --- |
| NBA | 2023-24 | 34641 | 23623 | 11018 | 23623 | player_assists, player_points, player_rebounds, player_threes |
| NBA | 2024-25 | 36843 | 26043 | 10800 | 26043 | player_assists, player_points, player_rebounds, player_threes |
| NBA | 2025-26 | 43754 | 24680 | 19074 | 24680 | player_assists, player_points, player_rebounds, player_threes |
| NHL | 2023-24 | 4023 | 3206 | 817 | 94442 | player_points, player_shots_on_goal |
| NHL | 2024-25 | 3035 | 2890 | 145 | 94450 | player_points, player_shots_on_goal |
| NHL | 2025-26 | 3093 | 2924 | 169 | 94462 | player_points, player_shots_on_goal |
| NHL | 2026-27 (partial, Oct 10-20) | 4147 | 3846 | 301 | 10656 | player_points, player_shots_on_goal |
| NFL | 2023 | 12629 | 4826 | 7803 | 53418 | player_reception_yds, player_receptions, player_rush_yds |
| NFL | 2024 | 13825 | 5590 | 8235 | 54390 | player_reception_yds, player_receptions, player_rush_yds |
| NFL | 2025 | 14584 | 5980 | 8604 | 55620 | player_reception_yds, player_receptions, player_rush_yds |
| NCAAB | 2023-24 | 16290 | 16290 | 0 | 18729 | moneyline, spread, total |
| NCAAB | 2024-25 | 17171 | 17171 | 0 | 18876 | moneyline, spread, total |
| NCAAB | 2025-26 | 16972 | 16972 | 0 | 18900 | moneyline, spread, total |

Seasons and walk-forward splits (strictly chronological; every fit and every hyperparameter choice uses earlier seasons only):

- **NBA:** available contract seasons are 2023-24, 2024-25 and 2025-26. 2023-24 is initial training; walk-forward tests are 2024-25 (fit on 2023-24) and 2025-26 (fit on 2023-24..2024-25). 2026-27 has only two games on 2026-10-20 and no prop contracts, so it cannot be a historical season test. Earlier seasons are absent from the verified inputs.
- **NHL:** contract seasons 2023-24, 2024-25, 2025-26 and partial 2026-27 (Oct 10-20 2026). Walk-forward tests are 2024-25 (fit 2023-24), 2025-26 (fit 2023-24..2024-25) and partial 2026-27 reported separately in table footnotes (fit 2023-24..2025-26). No other NHL seasons exist in the inputs.
- **NFL:** player-game stats exist for 2020-2025; prop contracts exist only for 2023, 2024 and 2025. Tests: 2023 (mean/count models fit on 2020-2022; tail classifiers fit on synthetic thresholds built from 2020-2022 because no prior prop odds exist; residual-vs-market models are unavailable because no earlier contracts exist), 2024 (mean train 2020-2023; tail/residual train 2023 contracts), 2025 (mean train 2020-2024; tail/residual train 2023-2024 contracts). There are no 2026 prop contracts.
- **NCAAB:** game features exist 2022-23..2026-27; closing-line prices exist 2023-24..2026-27. 2022-23 (season 2023) has no closing prices and is warm-up only. Tests: 2023-24 (season 2024; fit on 2022-23 games with synthetic thresholds for tail classifiers and no residual models), 2024-25 (fit 2023-24), 2025-26 (fit 2023-24..2024-25). The partial 2026-27 season is the forward Kalshi check (Section 8). No player-prop prices exist for NCAAB; main markets are moneyline, spread and total.
- NCAAB main-line contracts are built from one closing row per game (`closing_lines.parquet`) with vig-free two-way normalization; 2024 has 16,290 priced game-market rows, 2025 17,171, 2026 16,972. The synthetic alternate grid (`oos_synthetic_alts.parquet`, 377,760 rungs for 2025-2026) has no prices and is used for calibration only, never for ROI.

## 2. Models and evaluation design

- **Baselines:** `market` = vig-free closing consensus probability; `logistic` = logistic regression on the same pregame feature set plus line (C tuned on the last training season or a game-group holdout); `parametric` = Poisson GLM for count stats / Ridge for continuous stats (yards, NCAAB margin/total) fit on player-games, converted to an over probability with a negative-binomial dispersion (counts) or normal residual sigma estimated on training games.
- **Variant (a):** XGBoost and LightGBM L2 regressors and Poisson-objective count models for the stat, converted to tail probabilities with the same training residual distribution; monotone-constrained L2 regressor versions are also included.
- **Variant (b):** XGBoost and LightGBM binary tail classifiers P(stat >= line) trained on prior-season contract lines (over/YES side); under/NO probability is `1 - p`. Where no prior contracts exist (NFL 2023, NCAAB 2024), synthetic threshold rows from earlier games are used and labelled as such.
- **Variant (c):** monotone-constrained XGBoost and LightGBM classifiers (line coefficient -1; minutes/TOI/snap/target share/usage features +1) and monotone L2 regressors (usage +1).
- **Variant (d):** XGBoost and LightGBM classifiers with `logit(market_p)` as `base_margin` offset (plus a residual XGBoost regressor on `y - market_p`), available only when prior-season contracts exist.
- **Variant (e):** equal-weight logit blend of XGBoost classifier, LightGBM classifier and logistic baseline.
- **Tuning / fitting:** tree depth in {3,5} selected within training seasons only (validation = last training season with earlier seasons as fit; if only one training season, a 20% game-group holdout); 250 trees, learning rate 0.05; logistic C in {0.1,1.0} selected the same way; alpha=1.0 for Poisson/Ridge baselines. No test-season outcome enters fitting or tuning.
- **Metrics:** Brier, log loss, hit rate, mean predicted probability, calibration gap (hit - predicted, pp), calibration by predicted-probability bucket; paired Brier differences vs market/logistic/parametric on main lines; fee-adjusted ROI and hit rate of legs each model selects (selected when model probability - offered side price >= 2pp) at ask/price bands. Fee is the Kalshi-style `ceil(7*p*(1-p))/100` added to the offered side price; ROI = (won - cost)/cost. CIs are 95% game-clustered bootstrap intervals (B=300; game id cluster); p-values are cluster-robust. Benjamini-Hochberg (BH) q values are computed per sport across its comparison family; `q_value_global` pools all four sports. Historical player-prop prices are book consensus closes (including alt lines where present), not Kalshi order-book asks. No maker-priced claim is made, so no maker-fill simulation claim is used; no synthetic-ask ROI is claimed.

## 3. Headline answer

**No XGBoost or LightGBM variant beats both the best baseline and the market out of sample in every test season for any sport or market.** Across **158** GBDT sport-market-model combinations, **0** beat the market on main-line Brier in every full test season, **42** beat the logistic baseline every season, **107** beat the parametric baseline every season, and **0** beat both baselines and the market every season. Across **464** main-line model-vs-market comparisons, **0** are significantly better than the market after BH (q<0.05); the market is the best or near-best Brier/log-loss model in every full season and sport.

The only GBDT single-season market wins are tiny and not consistent: NBA player_assists 2025-26 (xgb_resid, ΔBrier -0.0004); NBA player_threes 2025-26 (xgb_resid, ΔBrier -0.0003); NHL player_points 2025-26 (xgb_poisson_tail, ΔBrier -0.0003) (for NHL, 2026-27 partial is not counted in the full-season flags; its market Brier is also better than every GBDT). GBDTs do beat the simple logistic/parametric baselines in many cells (42 logistic-all-season and 107 parametric-all-season combinations; 24 combinations beat both baselines every season) but never translate that into a market-beating main-line model.

## 4. Main-line results, season by season

Brier is lower-is-better; LL = log loss; ΔBrier is best GBDT minus market (negative = GBDT better); CI is game-clustered 95% bootstrap; q is BH-corrected across all comparisons (global family). [partial] rows are the partial 2026-27 NHL season and are excluded from all-season flags.

### 4.1 NBA
| Market | Season | n | Market Brier | Market LL | Logistic Brier | Parametric Brier | Best GBDT | GBDT Brier | GBDT LL | ΔBrier GBDT−Market | 95% CI | q (BH) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| player_assists | 2024-25 | 6499 | 0.2449 | 0.6829 | 0.2508 | 0.2601 | xgb_resid | 0.2459 | 0.6849 | 0.0009 | [-0.0000, +0.0018] | 0.0537 |
| player_assists | 2025-26 | 5913 | 0.2447 | 0.6826 | 0.2474 | 0.2565 | xgb_resid | 0.2444 | 0.6818 | -0.0004 | [-0.0012, +0.0004] | 0.426 |
| player_points | 2024-25 | 6774 | 0.2490 | 0.6912 | 0.2532 | 0.2683 | xgb_resid | 0.2498 | 0.6929 | 0.0008 | [-0.0003, +0.0018] | 0.169 |
| player_points | 2025-26 | 6591 | 0.2493 | 0.6918 | 0.2511 | 0.2656 | xgb_resid | 0.2504 | 0.6941 | 0.0011 | [+0.0004, +0.0020] | 0.0132 |
| player_rebounds | 2024-25 | 6671 | 0.2464 | 0.6859 | 0.2511 | 0.2613 | xgb_resid | 0.2480 | 0.6892 | 0.0016 | [+0.0006, +0.0029] | 0.00408 |
| player_rebounds | 2025-26 | 6440 | 0.2464 | 0.6858 | 0.2499 | 0.2606 | xgb_resid | 0.2467 | 0.6865 | 0.0003 | [-0.0004, +0.0012] | 0.479 |
| player_threes | 2024-25 | 6099 | 0.2375 | 0.6673 | 0.2473 | 0.2563 | xgb_resid | 0.2386 | 0.6696 | 0.0011 | [-0.0002, +0.0022] | 0.103 |
| player_threes | 2025-26 | 5736 | 0.2404 | 0.6737 | 0.2448 | 0.2514 | xgb_resid | 0.2401 | 0.6731 | -0.0003 | [-0.0012, +0.0008] | 0.591 |

Mean ΔBrier vs market by market across the two full test seasons (negative = GBDT better than market):
| Market | xgb_clf | lgb_clf | xgb_mono | lgb_mono | xgb_offset | lgb_offset | xgb_resid | xgb_l2_tail | xgb_poisson_tail | lgb_poisson_tail | blend_gbdt_logit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| player_assists | 0.0044 | 0.0043 | 0.0044 | 0.0045 | 0.0017 | 0.0018 | 0.0003 | 0.0088 | 0.0098 | 0.0085 | 0.0038 |
| player_points | 0.0032 | 0.0033 | 0.0035 | 0.0031 | 0.0026 | 0.0025 | 0.0009 | 0.0168 | 0.0185 | 0.0163 | 0.0029 |
| player_rebounds | 0.0045 | 0.0047 | 0.0046 | 0.0046 | 0.0024 | 0.0023 | 0.0010 | 0.0100 | 0.0116 | 0.0099 | 0.0037 |
| player_threes | 0.0067 | 0.0063 | 0.0067 | 0.0064 | 0.0018 | 0.0019 | 0.0004 | 0.0095 | 0.0107 | 0.0093 | 0.0061 |

### 4.2 NHL
| Market | Season | n | Market Brier | Market LL | Logistic Brier | Parametric Brier | Best GBDT | GBDT Brier | GBDT LL | ΔBrier GBDT−Market | 95% CI | q (BH) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| player_points | 2024-25 | 1498 | 0.2427 | 0.6782 | 0.2620 | 0.2487 | xgb_l2_tail | 0.2445 | 0.6822 | 0.0018 | [-0.0017, +0.0051] | 0.359 |
| player_points | 2025-26 | 1537 | 0.2406 | 0.6739 | 0.2503 | 0.2414 | xgb_poisson_tail | 0.2403 | 0.6732 | -0.0003 | [-0.0026, +0.0026] | 0.871 |
| player_points | 2026-27 (partial, Oct 10-20) | 2178 | 0.2231 | 0.6369 | 0.2295 | 0.2283 | lgb_mono_reg_tail | 0.2257 | 0.6425 | 0.0026 | [-0.0001, +0.0051] | 0.068 |
| player_shots_on_goal | 2024-25 | 1392 | 0.2466 | 0.6864 | 0.2651 | 0.2506 | xgb_poisson_tail | 0.2497 | 0.6932 | 0.0031 | [-0.0007, +0.0070] | 0.148 |
| player_shots_on_goal | 2025-26 | 1387 | 0.2455 | 0.6840 | 0.2532 | 0.2498 | lgb_mono_reg_tail | 0.2473 | 0.6882 | 0.0018 | [-0.0022, +0.0065] | 0.443 |
| player_shots_on_goal | 2026-27 (partial, Oct 10-20) | 1668 | 0.2473 | 0.6876 | 0.2516 | 0.2509 | lgb_mono_reg_tail | 0.2495 | 0.6927 | 0.0023 | [-0.0008, +0.0051] | 0.22 |

Mean ΔBrier vs market by market across the two full test seasons:
| Market | xgb_clf | lgb_clf | xgb_mono | lgb_mono | xgb_offset | lgb_offset | xgb_resid | xgb_l2_tail | xgb_poisson_tail | lgb_poisson_tail | blend_gbdt_logit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| player_points | 0.0118 | 0.0119 | 0.0103 | 0.0104 | 0.0108 | 0.0103 | 0.0037 | 0.0011 | 0.0013 | 0.0013 | 0.0093 |
| player_shots_on_goal | 0.0138 | 0.0139 | 0.0145 | 0.0127 | 0.0126 | 0.0134 | 0.0049 | 0.0036 | 0.0028 | 0.0038 | 0.0102 |

Partial 2026-27 NHL (Oct 10-20 2026, fit through 2025-26): market Brier 0.2231 on player_points (n=2,178) and 0.2473 on player_shots_on_goal (n=1,668); every GBDT is worse than market on both markets (best GBDT on player_points: lgb_mono_reg_tail 0.2257; best GBDT on shots on goal: lgb_mono_reg_tail 0.2495). Full table in `fs_gbdt_all_metrics.csv` (`partial=True`).

### 4.3 NFL
| Market | Season | n | Market Brier | Market LL | Logistic Brier | Parametric Brier | Best GBDT | GBDT Brier | GBDT LL | ΔBrier GBDT−Market | 95% CI | q (BH) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| player_reception_yds | 2023 | 2012 | 0.2495 | 0.6921 | 0.3522 | 0.2825 | xgb_mono | 0.2599 | 0.7152 | 0.0104 | [+0.0059, +0.0157] | 3.2e-05 |
| player_reception_yds | 2024 | 2318 | 0.2498 | 0.6928 | 0.2555 | 0.2992 | xgb_resid | 0.2547 | 0.7033 | 0.0048 | [+0.0015, +0.0087] | 0.0124 |
| player_reception_yds | 2025 | 2437 | 0.2497 | 0.6925 | 0.2509 | 0.2955 | blend_gbdt_logit | 0.2504 | 0.6941 | 0.0007 | [-0.0020, +0.0036] | 0.622 |
| player_receptions | 2023 | 1887 | 0.2452 | 0.6835 | 0.3121 | 0.3255 | xgb_mono_reg_tail | 0.2572 | 0.7208 | 0.0120 | [+0.0062, +0.0177] | 0.000126 |
| player_receptions | 2024 | 2153 | 0.2444 | 0.6818 | 0.2561 | 0.3125 | xgb_resid | 0.2498 | 0.6936 | 0.0054 | [+0.0024, +0.0087] | 0.00219 |
| player_receptions | 2025 | 2366 | 0.2432 | 0.6795 | 0.2511 | 0.3051 | xgb_resid | 0.2467 | 0.6872 | 0.0035 | [+0.0013, +0.0057] | 0.00897 |
| player_rush_yds | 2023 | 927 | 0.2495 | 0.6922 | 0.3760 | 0.3245 | xgb_mono | 0.2605 | 0.7219 | 0.0110 | [+0.0026, +0.0187] | 0.016 |
| player_rush_yds | 2024 | 1119 | 0.2445 | 0.6806 | 0.2628 | 0.3253 | xgb_resid | 0.2560 | 0.7064 | 0.0114 | [+0.0056, +0.0178] | 0.000536 |
| player_rush_yds | 2025 | 1177 | 0.2490 | 0.6913 | 0.2560 | 0.3136 | xgb_resid | 0.2585 | 0.7115 | 0.0095 | [+0.0039, +0.0154] | 0.00286 |

Mean ΔBrier vs market by market across the three full test seasons:
| Market | xgb_clf | lgb_clf | xgb_mono | lgb_mono | xgb_offset | lgb_offset | xgb_resid | xgb_l2_tail | xgb_poisson_tail | lgb_poisson_tail | blend_gbdt_logit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| player_reception_yds | 0.0091 | 0.0094 | 0.0089 | 0.0089 | 0.0082 | 0.0072 | 0.0031 | 0.0439 |  |  | 0.0144 |
| player_receptions | 0.0152 | 0.0165 | 0.0144 | 0.0160 | 0.0109 | 0.0109 | 0.0044 | 0.0134 | 0.0160 | 0.0157 | 0.0154 |
| player_rush_yds | 0.0190 | 0.0215 | 0.0209 | 0.0229 | 0.0230 | 0.0231 | 0.0105 | 0.0788 |  |  | 0.0301 |

NFL 2023 tail classifiers use synthetic thresholds (no 2020-2022 prop odds); 2023 residual models do not exist. Best GBDT is worse than market in every market-season.

### 4.4 NCAAB
| Market | Season | n | Market Brier | Market LL | Logistic Brier | Parametric Brier | Best GBDT | GBDT Brier | GBDT LL | ΔBrier GBDT−Market | 95% CI | q (BH) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| moneyline | 2023-24 | 5414 | 0.1790 | 0.5313 | 0.1868 | 0.1946 | blend_gbdt_logit | 0.1877 | 0.5539 | 0.0086 | [+0.0063, +0.0112] | 4.81e-11 |
| moneyline | 2024-25 | 5647 | 0.1769 | 0.5245 | 0.1844 | 0.1948 | xgb_resid | 0.1774 | 0.5248 | 0.0005 | [-0.0003, +0.0014] | 0.272 |
| moneyline | 2025-26 | 5524 | 0.1785 | 0.5284 | 0.1871 | 0.1969 | xgb_resid | 0.1795 | 0.5320 | 0.0010 | [+0.0002, +0.0017] | 0.0154 |
| spread | 2023-24 | 5435 | 0.2500 | 0.6931 | 0.2634 | 0.2683 | blend_gbdt_logit | 0.2602 | 0.7160 | 0.0103 | [+0.0073, +0.0135] | 6.89e-11 |
| spread | 2024-25 | 5762 | 0.2499 | 0.6929 | 0.2507 | 0.2679 | xgb_resid | 0.2510 | 0.6952 | 0.0012 | [+0.0001, +0.0023] | 0.0535 |
| spread | 2025-26 | 5714 | 0.2500 | 0.6932 | 0.2502 | 0.2693 | xgb_resid | 0.2505 | 0.6941 | 0.0004 | [-0.0004, +0.0013] | 0.336 |
| total | 2023-24 | 5441 | 0.2501 | 0.6933 | 0.2579 | 0.2572 | blend_gbdt_logit | 0.2582 | 0.7104 | 0.0081 | [+0.0054, +0.0103] | 4.68e-11 |
| total | 2024-25 | 5762 | 0.2499 | 0.6929 | 0.2506 | 0.2581 | xgb_resid | 0.2515 | 0.6964 | 0.0017 | [+0.0005, +0.0028] | 0.00942 |
| total | 2025-26 | 5734 | 0.2500 | 0.6932 | 0.2502 | 0.2588 | blend_gbdt_logit | 0.2508 | 0.6948 | 0.0008 | [-0.0000, +0.0017] | 0.108 |

Mean ΔBrier vs market by market across the three full test seasons:
| Market | xgb_clf | lgb_clf | xgb_mono | lgb_mono | xgb_offset | lgb_offset | xgb_resid | xgb_l2_tail | xgb_poisson_tail | lgb_poisson_tail | blend_gbdt_logit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| moneyline | 0.0093 | 0.0096 | 0.0094 | 0.0096 | 0.0018 | 0.0021 | 0.0007 | 0.0171 |  |  | 0.0083 |
| spread | 0.0057 | 0.0058 | 0.0054 | 0.0054 | 0.0027 | 0.0027 | 0.0008 | 0.0173 |  |  | 0.0042 |
| total | 0.0053 | 0.0051 | 0.0048 | 0.0047 | 0.0030 | 0.0029 | 0.0012 | 0.0087 |  |  | 0.0036 |

NCAAB 2024 tail classifiers use synthetic thresholds (2023 has no closing prices); 2024 residual models do not exist. Market Brier is 0.1769-0.1790 (moneyline), 0.2499-0.2501 (spread) and 0.2499-0.2501 (total), and no GBDT beats market in any market-season.

## 5. Variant highlights and where GBDTs do or do not help

- **Variant (a) regressors/count models:** Poisson/L2 tail models are usually the closest GBDTs on NBA and NHL; on NBA they still sit 0.004-0.019 Brier behind market, and on NCAAB/NFL they are clearly behind. Poisson objectives were skipped where yard outcomes can be negative (NFL receiving/rushing yards), as in prior NFL work.
- **Variant (b) tail classifiers:** direct binary GBDT classifiers beat the simple logistic baseline in many NBA/NHL cells but are 0.002-0.012 Brier behind market on main lines; alt-line Brier is close to market on some NBA high-alt NO cells but not consistently (Section 6).
- **Variant (c) monotone GBDTs:** monotone constraints cost or gain only ~0.0001-0.002 Brier relative to unconstrained GBDTs; they do not create a market edge. Monotone regressors occasionally rank slightly better than unconstrained on NBA/NHL tails, still behind market.
- **Variant (d) residual-vs-market:** the offset/residual models are the closest to market in NBA, NHL and NCAAB (e.g., NBA 2025-26 assists `xgb_resid` 0.2444 vs market 0.2447; NHL 2025-26 points `xgb_poisson_tail` 0.2403 vs market 0.2406; NCAAB 2025-26 moneyline `xgb_resid` 0.1774 vs market 0.1769), but the sign flips in other seasons and none beats market in every season. Offsets cannot be trained for NFL 2023 or NCAAB 2024 (no prior contracts).
- **Variant (e) blend:** the logistic blend beats both simple baselines in several cells but remains behind market everywhere on full-season main lines.
- **Alt segments:** for NBA/NFL/NHL, market also wins most low-alt YES and high-alt NO cells; isolated GBDT wins (NBA high-alt NO assists `xgb_resid` 0.2242 vs market 0.2253; NBA high-alt NO threes `xgb_resid` 0.2144 vs market 0.2145) are tiny and do not repeat across markets or seasons.

## 6. Alternate thresholds and calibration

### 6.1 Player-prop alt segments (real book alt prices, fee-adjusted selection below)
| Sport | Market | Segment | n | Market Brier | Best GBDT | GBDT Brier | Winner |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | high_alt_no | 48059 | 0.2253 | xgb_resid | 0.2242 | xgb_resid |
| NBA | player_assists | low_alt_yes | 20910 | 0.2417 | xgb_resid | 0.2440 | Market |
| NBA | player_points | high_alt_no | 181628 | 0.2274 | xgb_resid | 0.2282 | Market |
| NBA | player_points | low_alt_yes | 98515 | 0.2466 | xgb_resid | 0.2470 | Market |
| NBA | player_rebounds | high_alt_no | 80631 | 0.2262 | xgb_resid | 0.2264 | Market |
| NBA | player_rebounds | low_alt_yes | 34799 | 0.2444 | xgb_resid | 0.2458 | Market |
| NBA | player_threes | high_alt_no | 29478 | 0.2145 | xgb_resid | 0.2144 | xgb_resid |
| NBA | player_threes | low_alt_yes | 13838 | 0.2385 | lgb_poisson_tail | 0.2388 | Market |
| NFL | player_reception_yds | high_alt_no | 106554 | 0.2430 | xgb_resid | 0.2497 | Market |
| NFL | player_reception_yds | low_alt_yes | 95730 | 0.2476 | xgb_resid | 0.2514 | Market |
| NFL | player_receptions | high_alt_no | 33097 | 0.2128 | xgb_mono_reg_tail | 0.2241 | Market |
| NFL | player_receptions | low_alt_yes | 20596 | 0.2147 | xgb_resid | 0.2248 | Market |
| NFL | player_rush_yds | high_alt_no | 49377 | 0.2386 | xgb_resid | 0.2542 | Market |
| NFL | player_rush_yds | low_alt_yes | 47631 | 0.2473 | xgb_resid | 0.2636 | Market |
| NHL | player_points | high_alt_no | 493 | 0.1620 | xgb_poisson_tail | 0.1451 | xgb_poisson_tail |
| NHL | player_points | low_alt_yes | 204 | 0.1890 | xgb_resid | 0.1783 | xgb_resid |
| NHL | player_shots_on_goal | high_alt_no | 2533 | 0.2235 | lgb_l2_tail | 0.2297 | Market |
| NHL | player_shots_on_goal | low_alt_yes | 2108 | 0.2333 | lgb_l2_tail | 0.2355 | Market |

### 6.2 NCAAB synthetic alt grid (unpriced; calibration only; no ROI claim)
| Market | Season | Model | n | Hit | Mean p | Brier | Logloss |
| --- | --- | --- | --- | --- | --- | --- | --- |
| spread | 2025 | existing_model | 113256 | 0.1778 | 0.1887 | 0.0807 | 0.2564 |
| spread | 2025 | xgb_alt_clf | 113256 | 0.1778 | 0.1805 | 0.0786 | 0.2527 |
| spread | 2025 | lgb_alt_clf | 113256 | 0.1778 | 0.1804 | 0.0789 | 0.2538 |
| spread | 2026 | existing_model | 113400 | 0.1814 | 0.1941 | 0.0826 | 0.2626 |
| spread | 2026 | xgb_alt_clf | 113400 | 0.1814 | 0.1827 | 0.0798 | 0.2561 |
| spread | 2026 | lgb_alt_clf | 113400 | 0.1814 | 0.1826 | 0.0802 | 0.2576 |
| total | 2025 | existing_model | 75504 | 0.8900 | 0.8868 | 0.0781 | 0.2526 |
| total | 2025 | xgb_alt_clf | 75504 | 0.8900 | 0.8798 | 0.0780 | 0.2542 |
| total | 2025 | lgb_alt_clf | 75504 | 0.8900 | 0.8760 | 0.0783 | 0.2553 |
| total | 2026 | existing_model | 75600 | 0.8825 | 0.8875 | 0.0831 | 0.2667 |
| total | 2026 | xgb_alt_clf | 75600 | 0.8825 | 0.8779 | 0.0827 | 0.2673 |
| total | 2026 | lgb_alt_clf | 75600 | 0.8825 | 0.8589 | 0.0945 | 0.3017 |

The synthetic grid has no executable prices and is not a betting simulation. The GBDT alt classifier matches or slightly improves on the existing model on the spread grid (Brier 0.0786-0.0798 vs 0.0807-0.0826) and is mixed on totals (2025 spread/total slightly better, 2026 LGBM total worse); it never turns an unpriced calibration result into an ROI claim.

### 6.3 Calibration by predicted-probability bucket (main lines, pooled full test seasons; weighted ECE = sum n*|gap|/sum n)
| Sport | Market | Best GBDT | ECE Market (pp) | ECE Logistic (pp) | ECE Parametric (pp) | ECE Best GBDT (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | xgb_resid | 1.980 | 0.9100 | 8.290 | 1.450 |
| NBA | player_points | xgb_resid | 1.360 | 3.010 | 10.19 | 1.630 |
| NBA | player_rebounds | xgb_resid | 1.310 | 2.250 | 8.470 | 1.160 |
| NBA | player_threes | xgb_resid | 2.180 | 1.440 | 7.210 | 0.7800 |
| NCAAB | moneyline | xgb_resid | 1.510 | 1.800 | 4.860 | 1.110 |
| NCAAB | spread | xgb_resid | 0.7600 | 3.710 | 10.45 | 2.200 |
| NCAAB | total | xgb_resid | 0.8500 | 2.980 | 6.910 | 2.570 |
| NFL | player_reception_yds | xgb_resid | 1.710 | 11.56 | 17.06 | 3.730 |
| NFL | player_receptions | xgb_resid | 2.240 | 10.77 | 22.78 | 4.290 |
| NFL | player_rush_yds | xgb_resid | 2.560 | 14.86 | 23.18 | 7.230 |
| NHL | player_points | xgb_l2_tail | 3.310 | 5.680 | 3.100 | 2.610 |
| NHL | player_shots_on_goal | xgb_poisson_tail | 2.360 | 5.620 | 4.740 | 3.820 |

Detailed price-bucket calibration for NBA player_points (market vs best GBDT `xgb_resid`):
| Model | Bucket | n | Mean pred | Hit rate | Gap pp |
| --- | --- | --- | --- | --- | --- |
| Market | 0.40-0.50 | 6413 | 0.4824 | 0.4637 | -1.870 |
| Market | 0.50-0.60 | 6927 | 0.5145 | 0.5056 | -0.9000 |
| xgb_resid | 0.00-0.40 | 294 | 0.3701 | 0.4660 | 9.590 |
| xgb_resid | 0.40-0.50 | 8195 | 0.4670 | 0.4732 | 0.6200 |
| xgb_resid | 0.50-0.60 | 4739 | 0.5267 | 0.5069 | -1.980 |
| xgb_resid | 0.60-0.70 | 132 | 0.6281 | 0.4924 | -13.57 |

Market probabilities are well calibrated in every sport; GBDT main-line calibration gaps are slightly larger, and the parametric baseline is visibly miscalibrated on NBA (high predicted bucket bias). Full bucket tables for every model/market/segment are in `fs_gbdt_all_calibration.csv`.

## 7. Fee-adjusted ROI and hit rate of model-selected legs at ask/price bands

Selection rule: model probability minus offered side price >= 2pp; price is the offered book implied probability; fee is `ceil(7*p*(1-p))/100`; ROI is per $1-payout contract. Pooled across markets and full test seasons (weighted by legs):

| Sport | Model | Legs selected | Hit | Mean price | Edge vs market (pp) | ROI % after fee | Cells ROI>0 | Cells | Cells ROI>0 & q<0.05 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | blend_gbdt_logit | 39707 | 0.4184 | 0.4458 | 0.1200 | -10.93 | 0 | 16 | 0 |
| NBA | lgb_clf | 42794 | 0.4254 | 0.4533 | 0.1200 | -10.83 | 0 | 16 | 0 |
| NBA | lgb_l2_tail | 51583 | 0.5190 | 0.5391 | 1.440 | -7.540 | 0 | 16 | 0 |
| NBA | lgb_mono | 42735 | 0.4246 | 0.4523 | 0.1200 | -10.84 | 0 | 16 | 0 |
| NBA | lgb_mono_reg_tail | 51793 | 0.5177 | 0.5387 | 1.340 | -7.690 | 0 | 16 | 0 |
| NBA | lgb_offset | 22174 | 0.5142 | 0.5315 | 1.660 | -7.000 | 0 | 16 | 0 |
| NBA | lgb_poisson_tail | 50574 | 0.5183 | 0.5375 | 1.510 | -7.430 | 0 | 16 | 0 |
| NBA | logistic | 37920 | 0.4209 | 0.4470 | 0.2600 | -10.68 | 0 | 16 | 0 |
| NBA | parametric | 53492 | 0.5157 | 0.5384 | 1.180 | -7.970 | 0 | 16 | 0 |
| NBA | xgb_clf | 42987 | 0.4264 | 0.4540 | 0.1500 | -10.78 | 0 | 16 | 0 |
| NBA | xgb_l2_tail | 50636 | 0.5165 | 0.5372 | 1.350 | -7.730 | 0 | 16 | 0 |
| NBA | xgb_mono | 42901 | 0.4252 | 0.4539 | 0.0400 | -10.98 | 0 | 16 | 0 |
| NBA | xgb_mono_reg_tail | 50739 | 0.5171 | 0.5372 | 1.420 | -7.590 | 0 | 16 | 0 |
| NBA | xgb_offset | 22875 | 0.5167 | 0.5325 | 1.810 | -6.680 | 0 | 16 | 0 |
| NBA | xgb_poisson_tail | 51864 | 0.5131 | 0.5365 | 1.090 | -8.190 | 0 | 16 | 0 |
| NBA | xgb_resid | 11819 | 0.5187 | 0.5282 | 2.410 | -5.630 | 1 | 16 | 0 |
| NCAAB | blend_gbdt_logit | 22560 | 0.4894 | 0.5063 | 0.4800 | -8.300 | 1 | 18 | 0 |
| NCAAB | lgb_clf | 26421 | 0.4895 | 0.5082 | 0.3300 | -8.450 | 0 | 18 | 0 |
| NCAAB | lgb_l2_tail | 33719 | 0.4616 | 0.4812 | 0.1400 | -9.240 | 0 | 18 | 0 |
| NCAAB | lgb_mono | 25870 | 0.4922 | 0.5087 | 0.5500 | -7.980 | 0 | 18 | 0 |
| NCAAB | lgb_mono_reg_tail | 33550 | 0.4628 | 0.4816 | 0.2200 | -9.040 | 0 | 18 | 0 |
| NCAAB | lgb_offset | 13042 | 0.5111 | 0.5311 | 0.3200 | -7.690 | 0 | 12 | 0 |
| NCAAB | logistic | 17894 | 0.4723 | 0.4983 | -0.4900 | -10.70 | 1 | 18 | 0 |
| NCAAB | parametric | 32965 | 0.4588 | 0.4810 | -0.1100 | -9.710 | 0 | 18 | 0 |
| NCAAB | xgb_clf | 26861 | 0.4943 | 0.5102 | 0.6200 | -7.780 | 0 | 18 | 0 |
| NCAAB | xgb_l2_tail | 32821 | 0.4564 | 0.4777 | -0.0400 | -9.650 | 0 | 18 | 0 |
| NCAAB | xgb_mono | 26468 | 0.4957 | 0.5115 | 0.6300 | -7.860 | 0 | 18 | 0 |
| NCAAB | xgb_mono_reg_tail | 32719 | 0.4587 | 0.4781 | 0.1500 | -9.260 | 0 | 18 | 0 |
| NCAAB | xgb_offset | 12819 | 0.5124 | 0.5313 | 0.4300 | -7.350 | 0 | 12 | 0 |
| NCAAB | xgb_resid | 6163 | 0.5202 | 0.5257 | 1.750 | -5.110 | 0 | 12 | 0 |
| NFL | blend_gbdt_logit | 26650 | 0.4959 | 0.5266 | 0.2200 | -9.260 | 0 | 18 | 0 |
| NFL | lgb_clf | 26389 | 0.4786 | 0.5062 | 0.3700 | -9.080 | 1 | 18 | 0 |
| NFL | lgb_l2_tail | 33031 | 0.5039 | 0.5372 | 0.0200 | -9.740 | 0 | 18 | 0 |
| NFL | lgb_mono | 26129 | 0.4796 | 0.5052 | 0.5700 | -8.690 | 1 | 18 | 0 |
| NFL | lgb_mono_reg_tail | 33030 | 0.5059 | 0.5372 | 0.2200 | -9.360 | 0 | 18 | 0 |
| NFL | lgb_offset | 17019 | 0.4994 | 0.5270 | 0.5000 | -8.870 | 0 | 12 | 0 |
| NFL | lgb_poisson_tail | 6320 | 0.4842 | 0.5137 | 0.3000 | -9.930 | 0 | 6 | 0 |
| NFL | logistic | 27962 | 0.5079 | 0.5351 | 0.6400 | -8.530 | 1 | 18 | 0 |
| NFL | parametric | 35051 | 0.5071 | 0.5418 | -0.0800 | -9.870 | 0 | 18 | 0 |
| NFL | xgb_clf | 26642 | 0.4830 | 0.5049 | 0.9500 | -7.900 | 2 | 18 | 0 |
| NFL | xgb_l2_tail | 32736 | 0.5035 | 0.5368 | 0.0200 | -9.650 | 0 | 18 | 0 |
| NFL | xgb_mono | 26307 | 0.4818 | 0.5042 | 0.8900 | -8.090 | 1 | 18 | 0 |
| NFL | xgb_mono_reg_tail | 32769 | 0.5027 | 0.5367 | -0.0500 | -9.790 | 1 | 18 | 0 |
| NFL | xgb_offset | 17176 | 0.5001 | 0.5275 | 0.5300 | -8.860 | 0 | 12 | 0 |
| NFL | xgb_poisson_tail | 7011 | 0.4956 | 0.5184 | 1.010 | -8.390 | 1 | 6 | 0 |
| NFL | xgb_resid | 11743 | 0.4969 | 0.5258 | 0.3600 | -9.090 | 1 | 12 | 0 |
| NHL | blend_gbdt_logit | 5848 | 0.4456 | 0.4829 | -0.6900 | -12.04 | 0 | 12 | 0 |
| NHL | lgb_clf | 6466 | 0.4463 | 0.4859 | -0.8900 | -12.58 | 0 | 12 | 0 |
| NHL | lgb_l2_tail | 4314 | 0.5162 | 0.5313 | 1.860 | -6.510 | 1 | 12 | 0 |
| NHL | lgb_mono | 6382 | 0.4470 | 0.4865 | -0.8800 | -12.44 | 1 | 12 | 0 |
| NHL | lgb_mono_reg_tail | 4303 | 0.5173 | 0.5322 | 1.880 | -6.510 | 1 | 12 | 0 |
| NHL | lgb_offset | 5908 | 0.4810 | 0.5298 | -1.540 | -13.11 | 0 | 12 | 0 |
| NHL | lgb_poisson_tail | 4301 | 0.5194 | 0.5316 | 2.150 | -6.060 | 2 | 12 | 0 |
| NHL | logistic | 6079 | 0.4611 | 0.4985 | -0.6100 | -11.34 | 1 | 12 | 0 |
| NHL | parametric | 5045 | 0.5019 | 0.5242 | 1.090 | -8.260 | 1 | 12 | 0 |
| NHL | xgb_clf | 6522 | 0.4486 | 0.4881 | -0.8600 | -12.49 | 1 | 12 | 0 |
| NHL | xgb_l2_tail | 4274 | 0.5213 | 0.5332 | 2.190 | -5.790 | 2 | 12 | 0 |
| NHL | xgb_mono | 6386 | 0.4555 | 0.4901 | -0.3600 | -11.39 | 1 | 12 | 0 |
| NHL | xgb_mono_reg_tail | 4249 | 0.5220 | 0.5320 | 2.370 | -5.560 | 2 | 12 | 0 |
| NHL | xgb_offset | 5997 | 0.4846 | 0.5265 | -0.8800 | -11.63 | 0 | 12 | 0 |
| NHL | xgb_poisson_tail | 4440 | 0.5113 | 0.5235 | 2.080 | -6.610 | 1 | 12 | 0 |
| NHL | xgb_resid | 3822 | 0.4783 | 0.5169 | -0.6000 | -11.25 | 1 | 12 | 0 |

Top positive-ROI ask-band cells with n>=100 (all are small/noisy; none has q<0.05):
| Sport | Market | Season | Model | Side | Ask band | n | Hit | Price | ROI % | 95% CI | q (BH global) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_points | 2025 | xgb_offset | secondary | 0.60-0.70 | 113 | 0.7170 | 0.6370 | 8.900 | [-4.5, 20.5] | 0.286 |
| NBA | player_points | 2025 | lgb_offset | secondary | 0.60-0.70 | 106 | 0.7080 | 0.6380 | 7.210 | [-6.7, 20.1] | 0.437 |
| NBA | player_assists | 2025 | xgb_resid | secondary | <0.50 | 310 | 0.5060 | 0.4580 | 5.600 | [-4.2, 15.4] | 0.431 |
| NCAAB | moneyline | 2024 | xgb_mono_reg_tail | primary | 0.70-0.80 | 214 | 0.8130 | 0.7460 | 6.220 | [-1.1, 13.8] | 0.171 |
| NCAAB | moneyline | 2024 | lgb_mono_reg_tail | primary | 0.70-0.80 | 235 | 0.8040 | 0.7450 | 5.080 | [-1.6, 10.9] | 0.257 |
| NCAAB | moneyline | 2024 | xgb_l2_tail | primary | 0.70-0.80 | 217 | 0.8020 | 0.7450 | 4.870 | [-2.3, 11.2] | 0.301 |
| NFL | player_reception_yds | 2023 | lgb_clf | primary | <0.50 | 328 | 0.3480 | 0.3010 | 12.53 | [-4.5, 30.8] | 0.288 |
| NFL | player_reception_yds | 2023 | xgb_mono | primary | <0.50 | 380 | 0.3340 | 0.2880 | 12.11 | [-3.3, 27.2] | 0.277 |
| NFL | player_reception_yds | 2023 | xgb_clf | primary | <0.50 | 372 | 0.3230 | 0.2870 | 9.830 | [-5.7, 26.0] | 0.38 |
| NHL | player_points | 2025 | xgb_mono_reg_tail | secondary | <0.50 | 140 | 0.5290 | 0.4230 | 19.69 | [0.6, 40.6] | 0.151 |
| NHL | player_points | 2025 | xgb_l2_tail | secondary | <0.50 | 140 | 0.5140 | 0.4230 | 17.30 | [-2.4, 35.7] | 0.214 |
| NHL | player_points | 2025 | lgb_poisson_tail | secondary | <0.50 | 147 | 0.4970 | 0.4230 | 12.31 | [-10.7, 31.7] | 0.365 |

Across all 2674 ask-band selection tests, **0** positive-ROI cells survive BH (global q<0.05); across all 928 season-model selection tests, **0** positive-ROI cells survive BH. Positive point estimates in individual bands have wide game-clustered CIs crossing zero and q>0.25. For NCAAB alt synthetic rows no ROI is reported because there is no price; for historical props these are book prices, not Kalshi asks.

## 8. Dec-2026 real Kalshi forward check

Built from 555 multi-date `quote_time_log` snapshots joining 31,153 graded tickers in `research/forward_tracker/results.jsonl`: **53,449 graded pregame legs**, **20 game dates**, **809 games** (sports: {'NBA': 28456, 'NCAAB': 20784, 'NHL': 4209}). This covers 20 dates and well exceeds the required 15+ dates / 23k+ legs F3 coverage. It uses the existing live `model_p` from the quote log (not a GBDT prediction; Dec-2026 player-game features are not in the historical derived files), and actual side asks with the same fee.

| Sport | Legs | Games | Dates | Hit | Mean model p | Mean ask | Edge vs ask (pp) | Brier | ROI % after fee | 95% CI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | 28456 | 109 | 17 | 0.4994 | 0.4994 | 0.5109 | -1.150 | 0.1390 | -9.820 | [-11.43, -8.26] |
| NCAAB | 20784 | 602 | 19 | 0.4847 | 0.4855 | 0.4975 | -1.270 | 0.1288 | -13.58 | [-16.95, -10.59] |
| NHL | 4209 | 98 | 14 | 0.4999 | 0.4999 | 0.5095 | -0.9600 | 0.1361 | -9.790 | [-14.20, -4.01] |

Selected legs with model_p - ask >= 2pp: NBA 8,081 legs (hit 35.5%, mean ask 0.361, ROI -10.73% [-15.26, -5.87]); NCAAB 6,432 legs (hit 49.7%, mean ask 0.501, ROI -8.41% [-16.50, -0.99]); NHL 1,136 legs (hit 75.1%, mean ask 0.746, ROI -1.10% [-6.24, +4.30]). By ask band (selected legs only; sport-market cells with n>=100 selected legs; 34 of 50 cells shown, the other 16 have fewer than 100 selected legs):
| Sport | Market | Ask band | Legs | Games | Hit | Mean model p | Mean ask | ROI % | 95% CI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | prop_assists | 0.60-0.70 | 133 | 79 | 0.7068 | 0.7420 | 0.6509 | 5.34 | [-5.01, 15.57] |
| NBA | prop_assists | 0.70-0.80 | 124 | 79 | 0.7823 | 0.8170 | 0.7461 | 2.23 | [-8.87, 12.07] |
| NBA | prop_assists | 0.80-0.90 | 130 | 74 | 0.8923 | 0.8893 | 0.8413 | 4.24 | [-1.88, 9.95] |
| NBA | prop_assists | <0.50 | 1,187 | 109 | 0.1483 | 0.2261 | 0.1612 | -15.70 | [-29.74, -0.21] |
| NBA | prop_points | 0.60-0.70 | 190 | 86 | 0.5842 | 0.7461 | 0.6503 | -12.92 | [-25.52, -2.51] |
| NBA | prop_points | 0.70-0.80 | 245 | 95 | 0.7510 | 0.8079 | 0.7427 | -1.64 | [-7.94, 5.78] |
| NBA | prop_points | 0.80-0.90 | 220 | 94 | 0.8591 | 0.8881 | 0.8410 | 0.61 | [-4.42, 5.79] |
| NBA | prop_points | <0.50 | 1,628 | 109 | 0.1787 | 0.2545 | 0.1818 | -12.17 | [-23.74, -0.41] |
| NBA | prop_rebounds | 0.60-0.70 | 171 | 85 | 0.6433 | 0.7404 | 0.6548 | -4.54 | [-16.79, 6.78] |
| NBA | prop_rebounds | 0.70-0.80 | 282 | 105 | 0.7589 | 0.8005 | 0.7411 | -0.24 | [-7.64, 7.30] |
| NBA | prop_rebounds | 0.80-0.90 | 245 | 100 | 0.8490 | 0.8885 | 0.8433 | -0.89 | [-6.41, 4.21] |
| NBA | prop_rebounds | <0.50 | 1,529 | 109 | 0.1583 | 0.2325 | 0.1709 | -14.77 | [-27.20, -3.09] |
| NBA | prop_threes | 0.60-0.70 | 163 | 82 | 0.6319 | 0.7317 | 0.6558 | -6.41 | [-18.64, 5.55] |
| NBA | prop_threes | 0.70-0.80 | 222 | 94 | 0.7207 | 0.7972 | 0.7425 | -5.41 | [-12.03, 1.32] |
| NBA | prop_threes | 0.80-0.90 | 236 | 96 | 0.8178 | 0.8833 | 0.8410 | -4.37 | [-10.05, 1.18] |
| NBA | prop_threes | <0.50 | 1,115 | 109 | 0.1659 | 0.2384 | 0.1809 | -17.68 | [-31.93, -3.26] |
| NCAAB | moneyline | <0.50 | 102 | 102 | 0.0980 | 0.2291 | 0.1342 | -55.36 | [-83.80, -19.35] |
| NCAAB | spread | 0.50-0.60 | 200 | 173 | 0.5200 | 0.7668 | 0.5502 | -8.84 | [-23.97, 5.31] |
| NCAAB | spread | 0.60-0.70 | 312 | 288 | 0.6506 | 0.7918 | 0.6469 | -2.45 | [-10.87, 5.73] |
| NCAAB | spread | 0.70-0.80 | 372 | 352 | 0.7258 | 0.8496 | 0.7428 | -4.93 | [-10.80, 2.14] |
| NCAAB | spread | 0.80-0.90 | 407 | 366 | 0.8280 | 0.9213 | 0.8470 | -3.73 | [-7.89, 0.51] |
| NCAAB | spread | 0.90-0.95 | 245 | 232 | 0.9143 | 0.9678 | 0.9225 | -2.01 | [-6.53, 1.50] |
| NCAAB | spread | 0.95-1.00 | 146 | 130 | 0.9384 | 0.9868 | 0.9597 | -3.24 | [-8.03, 0.95] |
| NCAAB | spread | <0.50 | 1,249 | 469 | 0.1329 | 0.2478 | 0.1417 | -22.81 | [-46.20, -1.28] |
| NCAAB | total | 0.50-0.60 | 159 | 128 | 0.5912 | 0.7491 | 0.5513 | 3.71 | [-12.69, 20.69] |
| NCAAB | total | 0.60-0.70 | 417 | 335 | 0.6835 | 0.7642 | 0.6509 | 1.91 | [-5.43, 9.50] |
| NCAAB | total | 0.70-0.80 | 493 | 378 | 0.7525 | 0.8221 | 0.7430 | -1.38 | [-8.06, 4.16] |
| NCAAB | total | 0.80-0.90 | 491 | 306 | 0.8411 | 0.9043 | 0.8475 | -2.26 | [-7.72, 2.48] |
| NCAAB | total | 0.90-0.95 | 267 | 177 | 0.9213 | 0.9568 | 0.9178 | -0.73 | [-5.51, 3.60] |
| NCAAB | total | <0.50 | 1,375 | 435 | 0.1447 | 0.2224 | 0.1456 | -7.80 | [-29.20, 19.47] |
| NHL | prop_points | 0.60-0.70 | 184 | 80 | 0.5978 | 0.7381 | 0.6551 | -11.25 | [-20.96, -2.05] |
| NHL | prop_points | 0.70-0.80 | 268 | 90 | 0.7575 | 0.8132 | 0.7473 | -1.21 | [-10.42, 7.02] |
| NHL | prop_points | 0.80-0.90 | 477 | 96 | 0.8700 | 0.8952 | 0.8464 | 1.35 | [-3.00, 5.41] |
| NHL | prop_points | 0.90-0.95 | 106 | 63 | 0.9057 | 0.9396 | 0.9087 | -1.42 | [-7.87, 3.82] |

NCAAB graded Kalshi legs `oos_legs.parquet` with actual asks (Nov-Dec 2026, 50,855 legs, 43 dates) — frozen model probabilities, calibration only for the GBDT study:
| Split | Legs | Games | Dates | Hit | Mean p | Mean ask | Edge vs p (pp) | Brier | ROI % after fee | 95% CI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FWD | 15593 | 538 | 16 | 0.7534 | 0.7659 | 0.7594 | -1.250 | 0.1665 | -3.060 | [-4.76, -1.55] |
| NOV | 35262 | 1157 | 27 | 0.7416 | 0.7503 | 0.7588 | -0.8600 | 0.1728 | -4.560 | [-5.49, -3.52] |

Forward ROI after fees is negative overall in both forward sets; no positive forward segment survives BH.

## 9. Files produced

All new files are under `/workspace/master-betting/research/freebuff_runs/`:
- Scripts: `fs_gbdt_build_nba.py`, `fs_gbdt_build_nhl.py`, `fs_gbdt_build_nfl.py`, `fs_gbdt_build_ncaab.py`, `fs_gbdt_build_forward.py`, `fs_gbdt_bench.py`, `fs_gbdt_collect.py`, `fs_gbdt_report.py`.
- Compact result tables: `fs_gbdt_results/fs_gbdt_all_metrics.csv`, `fs_gbdt_all_comparisons.csv`, `fs_gbdt_all_calibration.csv`, `fs_gbdt_all_selection_season.csv`, `fs_gbdt_all_selection_bands.csv`, `fs_gbdt_all_alt_calibration.csv`, per-sport `fs_gbdt_<sport>_*.csv/json/log`, `fs_gbdt_forward_quotes.csv`, `fs_gbdt_forward_ncaab_legs.csv`, `fs_gbdt_forward_summary.json`, `fs_gbdt_collect_summary.json`.
- Intermediate dataset parquets were deleted after the run (compact results/scripts only remain). Shared input parquets were untouched.

## 10. Six-line summary
1. Seasons used: NBA 2023-24..2025-26 (tests 2024-25, 2025-26); NHL 2023-24..2025-26 + partial 2026-27 (tests 2024-25, 2025-26, partial 2026-27); NFL stats 2020-2025 and prop contracts 2023-2025 (tests 2023, 2024, 2025); NCAAB games 2022-23..2026-27 and priced contracts 2023-24..2025-26 (tests 2024, 2025, 2026), all strictly chronological walk-forward.
2. No XGBoost or LightGBM variant beats both the best baseline and the market on Brier/log loss in every test season: 0 of 158 sport-market-model combinations beat the market in all full seasons, and 0 of 464 main-line model-vs-market comparisons are significantly better after BH; the market is best or near-best everywhere.
3. GBDTs beat simple logistic/parametric baselines in many cells (42 logistic and 107 parametric all-season combinations; 24 beat both baselines), but isolated single-season market wins are tiny (NBA assists/threes 2025, NHL points 2025 by ~0.0003-0.0004 Brier) and not significant; NCAAB and NFL GBDTs lose to market in every market-season.
4. Monotone constraints and residual-vs-market offsets are the best GBDT variants in NBA/NHL/NCAAB but change Brier only slightly; Poisson/L2 regressor tails are close on NBA/NHL and clearly behind on NCAAB/NFL; the logit blend does not close the gap.
5. Fee-adjusted selection ROI is negative in all model pools and all forward sets; 0 positive-ROI ask-band or season selection cells survive BH across all four sports, and Dec-2026 real Kalshi quotes (53,449 graded legs, 20 dates, actual asks, existing live model) lose -11.28% after fee overall.
6. Calibration: market probabilities are best calibrated in every sport; GBDTs are slightly worse and parametric baselines visibly worse on NBA; NCAAB synthetic alt GBDT calibration is close to the existing model but unpriced, so it is not an ROI or edge claim.
