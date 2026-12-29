# FBQ-053: Line-placement regime: count-pmf discreteness and prop mispricing

## Hypothesis
Books that use continuous/normal approximations misprice half-point lines adjacent to a high-mass integer of a low-count pmf. Calibration error and main-line under-bias should concentrate in a predictable discreteness regime (high pmf mass at the integers bracketing the line), while high-count points (NBA PTS) are a placebo. Coherent ZINB/Hurdle pmfs (FBQ-023/035) quantify the mass; FBQ-011/021 found persistent main-line under-bias.

## Data and fixed split
- NBA main-line props: `fs_nba_base.parquet`, stats AST/REB/3PT/PTS, 2023-24..2025-26; fair = `nv_over` (vig-free consensus over prob), over/under best-book implied prices = `best_po`/`best_pu` (book proxy).
- NFL receptions and NHL SOG/points main-line (`alt_dist==0`) props: `fs_parlay_legs.parquet` (`book_contract`; vig-inclusive `ask` price proxy, vig-free `fair`).
- NHL 2026-27 YTD fold: `fs_nhl_contracts_features.parquet` (2026-10-07..2026-10-20, deduplicated to main line by most books then closest to 50/50; `market_p` fair, `over_decimal`/`under_decimal` book implied prices).
- Secondary forward check: `fs_parlay_forward_legs.parquet` (`price_source=kalshi_ask`), Dec 1-16 2026 only, zero refit.
- Excluded from all fitting: 2026-11-28 and 2026-11-29. Strict season walk-forward; zero `gid` overlap between train and test in every fold.
- Pregame features only. Same-game leakage columns (`actual`, `over`, `hit`, `t_blowout_game`, `t_garbage_game`, etc.) are never features; `f_p_model`/`f_p_market` were not used.

## Folds and sample sizes
| stat | test season | train seasons | n_train | n_test |
|---|---|---|---:|---:|
| NBA_ast | 2024-25 | 2023-24 | 5656 | 6222 |
| NBA_ast | 2025-26 | 2023-24, 2024-25 | 11878 | 5613 |
| NBA_reb | 2024-25 | 2023-24 | 5911 | 6386 |
| NBA_reb | 2025-26 | 2023-24, 2024-25 | 12297 | 6115 |
| NBA_tpm | 2024-25 | 2023-24 | 5271 | 5843 |
| NBA_tpm | 2025-26 | 2023-24, 2024-25 | 11114 | 5458 |
| NBA_pts | 2024-25 | 2023-24 | 5888 | 6479 |
| NBA_pts | 2025-26 | 2023-24, 2024-25 | 12367 | 6261 |
| NFL_receptions | 2024-25 | 2023-24 | 1870 | 2105 |
| NFL_receptions | 2025-26 | 2023-24, 2024-25 | 3975 | 2347 |
| NHL_sog | 2024-25 | 2023-24 | 1317 | 1249 |
| NHL_sog | 2025-26 | 2023-24, 2024-25 | 2566 | 1236 |
| NHL_sog | 2026-27 | 2023-24, 2024-25, 2025-26 | 3802 | 1668 |
| NHL_points | 2024-25 | 2023-24 | 1054 | 1473 |
| NHL_points | 2025-26 | 2023-24, 2024-25 | 2527 | 1494 |
| NHL_points | 2026-27 | 2023-24, 2024-25, 2025-26 | 4021 | 2178 |

## Method
- Per fold and stat, fit NB2 mean/dispersion regressions with ZINB and Hurdle zero parts (copied FBQ-023/035 code; pregame features; anchor = rolling mean count). Primary model per FBQ-023 mapping: Hurdle for NBA PTS, ZINB for other props. Both pmfs are stored.
- Per test row compute pmf mass at the two integers bracketing the count threshold (`m_floor` + `m_ceil`; for half-point lines floor/ceil, for integer Kalshi strike lines floor and floor+1), pmf over probability `P(Y > line)`, and a normal-approximation over probability from the same pmf mean/sd.
- Regime buckets: tertiles (low/mid/high) of adjacency mass, cutpoints estimated on each train fold only. High-minus-low contrasts use cluster bootstrap.
- PMF-minus-market correction: 2-feature logistic blend of logit(market fair) and logit(pmf over prob), fitted on train fold rows only, applied OOS. `p_gap = market + (pmf - normal)` is also stored.
- Statistics: 1,000-draw game-clustered (`gid`) and date-clustered bootstrap 95% CIs and p-values; ROI uses exact Kalshi taker fee `ceil(7*a*(1-a))/100` per $1-face contract and `ROI=sum(y-a-fee)/sum(a+fee)`. Historical prices are book/proxy implied probabilities, labelled proxies.
- Multiplicity: Benjamini-Hochberg and Holm over every bootstrap test run (primary + per-stat + pooled + contrasts + forward), counting both game- and date-cluster p-values.
- Headline canonical slices were logged through `frozen_evaluator.py eval` (23 variants) and checked with `blind_recompute.py`.

## Results: pooled low-count OOS by adjacency-mass bucket
Sign of `hit - fair`: negative means the vig-free market over probability exceeds the realized over rate (equivalently the under side is under-bias/underpriced by +abs(pp), consistent with parent FBQ-011/021).

| bucket | n | hit | mean fair over | hit-fair pp | CI game (pp) | CI date (pp) | Brier mkt | Brier pmf | Brier corr | dBrier corr | CI game | CI date | BH q | ROI all post-fee | ROI CI game | ROI edge>=2pp (n) |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---|
| all | 49387 | 0.4699 | 0.4873 | -1.74 | [-2.18, -1.30] | [-2.18, -1.31] | 0.24294 | 0.24422 | 0.24277 | -0.01712 | [-0.00058, +0.00022] | [-0.00060, +0.00022] | 0.5686 | -5.9308 | [-6.66, -5.26] | -0.3285 (10304) |
| low | 16198 | 0.4746 | 0.4921 | -1.75 | [-2.54, -1.01] | [-2.52, -1.03] | 0.24452 | 0.24644 | 0.24459 | 0.00645 | [-0.00066, +0.00081] | [-0.00071, +0.00083] | 1.0000 | -4.8349 | [-6.07, -3.65] | -1.1654 (5128) |
| mid | 16254 | 0.4659 | 0.4862 | -2.04 | [-2.79, -1.30] | [-2.82, -1.22] | 0.24454 | 0.24454 | 0.24360 | -0.09387 | [-0.00147, -0.00041] | [-0.00155, -0.00036] | 0.0055 | -5.0985 | [-6.29, -3.74] | 1.7737 (3139) |
| high | 16935 | 0.4693 | 0.4837 | -1.45 | [-2.22, -0.66] | [-2.19, -0.72] | 0.23990 | 0.24178 | 0.24024 | 0.03400 | [-0.00027, +0.00092] | [-0.00030, +0.00095] | 0.4643 | -7.6765 | [-8.86, -6.42] | -1.4774 (2037) |

High-minus-low pooled contrast: hit-fair difference +0.31 pp (game CI [-0.77, +1.35], p=0.586); dBrier corr difference 0.02755 (CI [-0.00073, +0.00117], p=0.584).

### Per-season low-count pooled tables

**2024-25**
| bucket | n | hit | mean fair | hit-fair pp | CI game | CI date | Brier mkt | Brier corr | dBrier corr | CI game | BH q | ROI all | ROI edge>=2pp (n) |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---|
| all | 23278 | 0.4763 | 0.4903 | -1.40 | [-2.00, -0.76] | [-2.12, -0.73] | 0.24370 | 0.24436 | 0.06606 | [+0.00004, +0.00129] | 0.0737 | -6.4568 | -2.3653 (6307) |
| low | 7918 | 0.4811 | 0.4933 | -1.22 | [-2.30, -0.15] | [-2.41, -0.26] | 0.24507 | 0.24636 | 0.12835 | [+0.00024, +0.00240] | 0.0437 | -5.6042 | -3.7122 (3139) |
| mid | 7681 | 0.4671 | 0.4860 | -1.89 | [-2.94, -0.74] | [-3.07, -0.71] | 0.24447 | 0.24379 | -0.06888 | [-0.00154, +0.00021] | 0.2470 | -4.9340 | 1.8440 (2009) |
| high | 7679 | 0.4805 | 0.4916 | -1.11 | [-2.14, -0.02] | [-2.21, +0.03] | 0.24152 | 0.24289 | 0.13680 | [+0.00034, +0.00252] | 0.0303 | -8.7415 | -6.0765 (1159) |

**2025-26**
| bucket | n | hit | mean fair | hit-fair pp | CI game | CI date | Brier mkt | Brier corr | dBrier corr | CI game | BH q | ROI all | ROI edge>=2pp (n) |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---|
| all | 22263 | 0.4695 | 0.4905 | -2.10 | [-2.80, -1.53] | [-2.76, -1.39] | 0.24376 | 0.24260 | -0.11613 | [-0.00169, -0.00067] | 0.0029 | -5.2988 | 3.0164 (3698) |
| low | 7316 | 0.4612 | 0.4882 | -2.71 | [-3.97, -1.48] | [-3.87, -1.57] | 0.24416 | 0.24254 | -0.16166 | [-0.00269, -0.00059] | 0.0055 | -3.5184 | 3.4572 (1874) |
| mid | 7647 | 0.4633 | 0.4872 | -2.39 | [-3.37, -1.36] | [-3.45, -1.16] | 0.24432 | 0.24325 | -0.10672 | [-0.00175, -0.00038] | 0.0207 | -5.1212 | 0.4674 (1082) |
| high | 7300 | 0.4842 | 0.4963 | -1.21 | [-2.45, -0.02] | [-2.29, +0.05] | 0.24277 | 0.24197 | -0.08036 | [-0.00164, +0.00002] | 0.1354 | -7.1722 | 5.6240 (742) |

**2026-27**
| bucket | n | hit | mean fair | hit-fair pp | CI game | CI date | Brier mkt | Brier corr | dBrier corr | CI game | BH q | ROI all | ROI edge>=2pp (n) |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---|
| all | 3846 | 0.4337 | 0.4506 | -1.69 | [-3.33, +0.00] | [-2.78, -0.56] | 0.23360 | 0.23413 | 0.05259 | [-0.00058, +0.00169] | 0.6085 | -6.3914 | 1.1955 (299) |
| low | 964 | 0.5239 | 0.5125 | +1.13 | [-2.80, +4.65] | [-2.25, +4.96] | 0.24277 | 0.24558 | 0.28108 | [-0.00073, +0.00637] | 0.2446 | -8.3550 | -7.2569 (115) |
| mid | 926 | 0.4762 | 0.4806 | -0.44 | [-3.75, +2.93] | [-2.48, +1.70] | 0.24688 | 0.24493 | -0.19503 | [-0.00404, -0.00006] | 0.0897 | -6.2421 | 30.3702 (48) |
| high | 1956 | 0.3691 | 0.4059 | -3.68 | [-5.81, -1.61] | [-5.51, -1.99] | 0.22280 | 0.22337 | 0.05721 | [-0.00074, +0.00195] | 0.5991 | -5.5555 | -0.6803 (136) |

### Per-stat pooled OOS (all / high / low)
| stat | bucket | n | hit | mean fair | hit-fair pp | CI game | CI date | Brier mkt | Brier pmf | Brier corr | dBrier corr | CI game | CI date | BH q | ROI all post-fee | ROI CI game | ROI edge>=2pp (n) |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---|
| NBA_ast | all | 11835 | 0.4814 | 0.4950 | -1.37 | [-2.20, -0.58] | [-2.18, -0.56] | 0.24467 | 0.24645 | 0.24427 | -0.03983 | [-0.00086, +0.00005] | [-0.00082, +0.00004] | 0.1608 | -6.3811 | [-7.84, -4.86] | 1.1473 (1375) |
| NBA_ast | low | 4015 | 0.4725 | 0.4898 | -1.74 | [-3.16, -0.27] | [-3.12, -0.33] | 0.24494 | 0.24763 | 0.24457 | -0.03704 | [-0.00139, +0.00058] | [-0.00128, +0.00065] | 0.6459 | -2.5669 | [-5.22, +0.13] | 1.1832 (895) |
| NBA_ast | high | 3509 | 0.5001 | 0.4984 | +0.17 | [-1.41, +1.83] | [-1.42, +1.77] | 0.24427 | 0.24559 | 0.24390 | -0.03672 | [-0.00117, +0.00046] | [-0.00117, +0.00050] | 0.6020 | -11.3686 | [-14.18, -8.87] | 6.8643 (91) |
| NBA_reb | all | 12501 | 0.4817 | 0.4943 | -1.25 | [-2.04, -0.54] | [-2.08, -0.41] | 0.24642 | 0.24790 | 0.24640 | -0.00219 | [-0.00059, +0.00053] | [-0.00060, +0.00059] | 1.0000 | -4.6101 | [-5.97, -3.17] | -2.5329 (3322) |
| NBA_reb | low | 4282 | 0.4818 | 0.4904 | -0.86 | [-2.28, +0.53] | [-2.23, +0.54] | 0.24815 | 0.25077 | 0.24880 | 0.06478 | [-0.00048, +0.00188] | [-0.00060, +0.00191] | 0.4567 | -5.6243 | [-8.20, -3.07] | -3.9676 (1847) |
| NBA_reb | high | 4175 | 0.4838 | 0.4979 | -1.41 | [-2.93, +0.17] | [-2.90, +0.08] | 0.24525 | 0.24624 | 0.24480 | -0.04538 | [-0.00134, +0.00037] | [-0.00127, +0.00031] | 0.4492 | -5.4287 | [-7.85, -3.19] | 0.2648 (476) |
| NBA_tpm | all | 11301 | 0.4581 | 0.4819 | -2.38 | [-3.19, -1.54] | [-3.30, -1.53] | 0.23952 | 0.24145 | 0.24039 | 0.08734 | [+0.00014, +0.00168] | [+0.00003, +0.00175] | 0.0482 | -6.4646 | [-7.87, -5.24] | -1.3251 (2813) |
| NBA_tpm | low | 3854 | 0.4665 | 0.4784 | -1.18 | [-2.66, +0.30] | [-2.55, +0.19] | 0.24205 | 0.24579 | 0.24438 | 0.23269 | [+0.00072, +0.00391] | [+0.00059, +0.00401] | 0.0158 | -5.9526 | [-8.44, -3.46] | -4.0726 (1376) |
| NBA_tpm | high | 3426 | 0.4775 | 0.5032 | -2.57 | [-4.10, -0.82] | [-4.23, -0.97] | 0.23532 | 0.23758 | 0.23645 | 0.11288 | [-0.00030, +0.00262] | [-0.00033, +0.00275] | 0.2296 | -8.0347 | [-10.52, -5.43] | -2.2159 (409) |
| NBA_pts | all | 12740 | 0.4862 | 0.4999 | -1.37 | [-2.10, -0.64] | [-2.12, -0.61] | 0.24929 | 0.25181 | 0.24922 | -0.00688 | [-0.00049, +0.00038] | [-0.00050, +0.00038] | 0.9942 | -5.6980 | [-7.34, -4.15] | 0.5304 (1636) |
| NBA_pts | low | 4118 | 0.4815 | 0.4971 | -1.56 | [-3.15, -0.05] | [-3.11, -0.00] | 0.24910 | 0.25332 | 0.24905 | -0.00572 | [-0.00106, +0.00095] | [-0.00110, +0.00099] | 1.0000 | -3.5153 | [-6.12, -0.65] | -0.4074 (1023) |
| NBA_pts | high | 4379 | 0.4905 | 0.5023 | -1.18 | [-2.75, +0.45] | [-2.57, +0.15] | 0.24925 | 0.25100 | 0.24920 | -0.00498 | [-0.00057, +0.00048] | [-0.00058, +0.00048] | 1.0000 | -6.5868 | [-9.28, -3.97] | 9.0692 (167) |
| NFL_receptions | all | 4452 | 0.4742 | 0.4921 | -1.80 | [-3.22, -0.35] | [-3.31, -0.27] | 0.24379 | 0.23895 | 0.23806 | -0.57277 | [-0.00796, -0.00358] | [-0.00808, -0.00325] | 0.0029 | -1.0876 | [-3.57, +1.38] | 8.5200 (1592) |
| NFL_receptions | low | 1425 | 0.4611 | 0.4917 | -3.07 | [-5.63, -0.48] | [-5.58, -0.41] | 0.23989 | 0.23272 | 0.23128 | -0.86136 | [-0.01277, -0.00452] | [-0.01238, -0.00475] | 0.0029 | 4.5890 | [+0.10, +9.06] | 10.5700 (617) |
| NFL_receptions | high | 1641 | 0.4918 | 0.4973 | -0.55 | [-2.97, +1.94] | [-2.66, +1.72] | 0.24623 | 0.24323 | 0.24236 | -0.38764 | [-0.00694, -0.00097] | [-0.00746, -0.00026] | 0.0526 | -4.6294 | [-8.53, -0.91] | 8.2598 (476) |
| NHL_sog | all | 4153 | 0.4787 | 0.4988 | -2.01 | [-3.62, -0.66] | [-3.40, -0.69] | 0.24746 | 0.24884 | 0.24900 | 0.15385 | [-0.00001, +0.00322] | [+0.00011, +0.00336] | 0.1126 | -8.4571 | [-11.03, -5.79] | -4.6725 (716) |
| NHL_sog | low | 1167 | 0.4396 | 0.4757 | -3.61 | [-6.73, -0.78] | [-7.02, -0.29] | 0.24820 | 0.24988 | 0.25018 | 0.19726 | [-0.00234, +0.00566] | [-0.00212, +0.00645] | 0.5283 | -7.9272 | [-12.50, -3.19] | 1.3638 (278) |
| NHL_sog | high | 1950 | 0.4954 | 0.5175 | -2.21 | [-4.33, +0.05] | [-4.13, -0.28] | 0.24784 | 0.25020 | 0.25024 | 0.24014 | [+0.00024, +0.00453] | [+0.00033, +0.00473] | 0.0696 | -10.2552 | [-13.68, -6.48] | -14.7931 (263) |
| NHL_points | all | 5145 | 0.4299 | 0.4511 | -2.11 | [-3.83, -0.31] | [-3.92, -0.52] | 0.23368 | 0.23701 | 0.23480 | 0.11219 | [-0.00006, +0.00246] | [-0.00019, +0.00235] | 0.1354 | -8.6598 | [-10.88, -6.72] | -5.9283 (486) |
| NHL_points | low | 1455 | 0.5223 | 0.5539 | -3.15 | [-6.24, -0.21] | [-6.58, -0.05] | 0.24086 | 0.24279 | 0.24138 | 0.05237 | [-0.00199, +0.00289] | [-0.00197, +0.00289] | 0.9489 | -11.7397 | [-15.97, -7.45] | -7.4504 (115) |
| NHL_points | high | 2234 | 0.3415 | 0.3648 | -2.33 | [-4.55, -0.06] | [-4.51, -0.07] | 0.21848 | 0.22550 | 0.22150 | 0.30223 | [+0.00111, +0.00512] | [+0.00093, +0.00537] | 0.0107 | -5.5452 | [-8.87, -2.34] | -8.1916 (322) |

PTS placebo pooled high bucket: n=4379, hit-fair -1.18 pp CI [-2.75, +0.45], dBrier corr -0.00498 CI [-0.00057, +0.00048] (q=1.0000), ROI all -6.5868.

### Per-stat per-season high-adjacency bucket
| stat | season | n | hit-fair pp | CI game | Brier mkt | Brier corr | dBrier corr | CI game | BH q | ROI all post-fee |
|---|---|---:|---:|---|---:|---:|---:|---|---:|---:|
| NBA_ast | 2024-25 | 1938 | -0.02 | [-2.12, +2.05] | 0.24280 | 0.24264 | -0.01570 | [-0.00130, +0.00099] | 1.0000 | -10.2743 |
| NBA_ast | 2025-26 | 1571 | +0.42 | [-1.95, +2.80] | 0.24608 | 0.24545 | -0.06266 | [-0.00188, +0.00052] | 0.4518 | -12.7253 |
| NBA_reb | 2024-25 | 2273 | -0.87 | [-2.94, +1.16] | 0.24472 | 0.24406 | -0.06631 | [-0.00185, +0.00059] | 0.4746 | -5.0267 |
| NBA_reb | 2025-26 | 1902 | -2.06 | [-4.33, -0.01] | 0.24588 | 0.24568 | -0.02037 | [-0.00124, +0.00104] | 0.9261 | -5.9063 |
| NBA_tpm | 2024-25 | 1703 | -2.65 | [-5.16, -0.47] | 0.23238 | 0.23536 | 0.29773 | [+0.00031, +0.00569] | 0.0816 | -9.6358 |
| NBA_tpm | 2025-26 | 1723 | -2.49 | [-4.66, -0.23] | 0.23821 | 0.23752 | -0.06981 | [-0.00173, +0.00030] | 0.3696 | -6.4330 |
| NBA_pts | 2024-25 | 2170 | -1.10 | [-3.19, +0.94] | 0.24927 | 0.24941 | 0.01316 | [-0.00070, +0.00093] | 0.9695 | -7.1124 |
| NBA_pts | 2025-26 | 2209 | -1.26 | [-3.45, +1.00] | 0.24922 | 0.24900 | -0.02280 | [-0.00087, +0.00046] | 0.7177 | -6.0709 |
| NFL_receptions | 2024-25 | 718 | -3.32 | [-7.13, +0.49] | 0.24494 | 0.24421 | -0.07290 | [-0.00479, +0.00354] | 0.9038 | -6.2298 |
| NFL_receptions | 2025-26 | 923 | +1.61 | [-1.42, +4.65] | 0.24724 | 0.24092 | -0.63248 | [-0.01045, -0.00186] | 0.0029 | -3.3950 |
| NHL_sog | 2024-25 | 512 | -2.69 | [-6.91, +1.40] | 0.24788 | 0.25320 | 0.53170 | [-0.00029, +0.01122] | 0.1427 | -12.7765 |
| NHL_sog | 2025-26 | 612 | -1.30 | [-5.53, +2.86] | 0.24708 | 0.24987 | 0.27912 | [-0.00045, +0.00669] | 0.2139 | -7.7579 |
| NHL_sog | 2026-27 | 826 | -2.60 | [-5.79, +0.37] | 0.24837 | 0.24868 | 0.03053 | [-0.00194, +0.00245] | 0.9961 | -10.5329 |
| NHL_points | 2024-25 | 535 | +3.37 | [-0.93, +7.78] | 0.24170 | 0.25114 | 0.94336 | [+0.00383, +0.01550] | 0.0055 | -14.2877 |
| NHL_points | 2025-26 | 569 | -3.44 | [-7.70, +0.72] | 0.22519 | 0.22667 | 0.14728 | [-0.00157, +0.00514] | 0.5635 | -3.8047 |
| NHL_points | 2026-27 | 1130 | -4.47 | [-7.42, -1.33] | 0.20411 | 0.20487 | 0.07671 | [-0.00129, +0.00272] | 0.6097 | -2.5238 |

## Dec 2026 forward sanity check (zero refit, Kalshi asks)
Zero-refit market-anchored NB2 shape model: train-only dispersion alpha, logistic blend and bucket cutpoints from 2023-24..2025-26; Dec 1-16 2026 rows only. Kalshi integer strike lines bracket floor(line) and floor(line)+1. NHL SOG and NFL receptions have no Dec 2026 forward rows in the panel. Positive `hit-fair` below means over-equivalent realized rate exceeds fair over prob (over underpriced).

| stat/group | bucket | n | hit | mean fair | hit-fair pp | CI game | Brier mkt | Brier corr | dBrier corr | CI game | ROI selected post-fee | n_sel | ROI CI game |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---|
| NBA_ast | all | 1391 | 0.8239 | 0.8380 | +1.41 | [-1.11, +3.70] | 0.13928 | 0.14180 | 0.25191 | [+0.00042, +0.00440] | -2.8508 | 351 | [-6.84, +1.51] |
| NBA_ast | low | 1282 | 0.8323 | 0.8516 | +1.32 | [-1.20, +3.85] | 0.13461 | 0.13722 | 0.26072 | [+0.00060, +0.00450] | -3.7177 | 285 | [-7.81, +0.42] |
| NBA_ast | mid | 109 | 0.7248 | 0.6774 | +2.51 | [-6.17, +10.48] | 0.19421 | 0.19569 | 0.14831 | [-0.00603, +0.00919] | 2.1566 | 66 | [-14.75, +19.12] |
| NBA_reb | all | 2036 | 0.8207 | 0.8363 | +0.61 | [-1.30, +2.71] | 0.14122 | 0.14268 | 0.14660 | [+0.00052, +0.00236] | -3.7344 | 1301 | [-6.27, -1.31] |
| NBA_reb | low | 1844 | 0.8362 | 0.8458 | +1.22 | [-0.82, +3.27] | 0.13263 | 0.13385 | 0.12237 | [+0.00026, +0.00214] | -2.8852 | 1136 | [-5.49, -0.24] |
| NBA_reb | mid | 127 | 0.6693 | 0.7583 | -5.77 | [-13.72, +1.74] | 0.22563 | 0.22948 | 0.38523 | [+0.00082, +0.00715] | -11.2013 | 100 | [-23.12, -0.22] |
| NBA_reb | high | 65 | 0.6769 | 0.7191 | -4.22 | [-15.97, +7.84] | 0.21994 | 0.22362 | 0.36769 | [-0.00387, +0.01099] | -8.4097 | 65 | [-24.88, +6.32] |
| NBA_tpm | all | 1906 | 0.8221 | 0.8337 | +1.19 | [-0.74, +3.14] | 0.13932 | 0.14075 | 0.14308 | [+0.00041, +0.00241] | -4.0961 | 1026 | [-6.97, -1.09] |
| NBA_tpm | low | 1884 | 0.8248 | 0.8359 | +1.28 | [-0.62, +3.26] | 0.13814 | 0.13963 | 0.14869 | [+0.00041, +0.00252] | -4.0961 | 1026 | [-6.90, -0.95] |
| NBA_tpm | mid | 19 | 0.6316 | 0.6574 | -2.58 | [-23.37, +17.45] | 0.23043 | 0.22931 | -0.11171 | [-0.01179, +0.00967] | NA | 0 | NA |
| NBA_pts | all | 1827 | 0.8134 | 0.8247 | +0.99 | [-0.82, +2.96] | 0.14291 | 0.14665 | 0.37435 | [+0.00217, +0.00531] | -2.6133 | 1740 | [-4.38, -0.90] |
| NBA_pts | low | 1509 | 0.8323 | 0.8399 | +1.56 | [-0.46, +3.56] | 0.13155 | 0.13486 | 0.33070 | [+0.00153, +0.00496] | -2.1773 | 1431 | [-3.87, -0.30] |
| NBA_pts | mid | 188 | 0.7234 | 0.7540 | -3.40 | [-9.30, +1.91] | 0.19991 | 0.20757 | 0.76554 | [+0.00056, +0.01573] | -5.9149 | 187 | [-14.10, +1.28] |
| NBA_pts | high | 130 | 0.7231 | 0.7495 | +0.72 | [-7.60, +8.73] | 0.19236 | 0.19551 | 0.31528 | [-0.00434, +0.01069] | -3.1579 | 122 | [-13.26, +7.68] |
| NHL_points | all | 292 | 0.8014 | 0.8021 | +0.83 | [-5.12, +7.54] | 0.14889 | 0.15200 | 0.31051 | [-0.00924, +0.01436] | 4.3115 | 24 | [-14.29, +22.58] |
| NHL_points | low | 292 | 0.8014 | 0.8021 | +0.83 | [-4.73, +6.87] | 0.14889 | 0.15200 | 0.31051 | [-0.00749, +0.01416] | 4.3115 | 24 | [-14.16, +22.42] |
| LOWCOUNT_FWD | all | 5625 | 0.8210 | 0.8341 | +1.02 | [-0.19, +2.22] | 0.14049 | 0.14229 | 0.17996 | [+0.00104, +0.00263] | -3.7031 | 2702 | [-5.39, -1.94] |
| LOWCOUNT_FWD | high | 68 | 0.6618 | 0.7144 | -5.26 | [-16.99, +5.48] | 0.22360 | 0.22633 | 0.27365 | [-0.00356, +0.00969] | -8.4097 | 65 | [-22.41, +8.24] |
| LOWCOUNT_FWD | low | 5302 | 0.8293 | 0.8413 | +1.24 | [-0.05, +2.52] | 0.13596 | 0.13772 | 0.17553 | [+0.00090, +0.00269] | -3.4344 | 2471 | [-5.21, -1.63] |

## Multiplicity, frozen evaluation and blind recompute
- Own all-tests BH/Holm table: 2920 bootstrap tests recorded (every metric x cluster type x cell, including forward and contrasts). BH q<=0.05: 1212 tests; Holm q<=0.05: 0 tests (Holm minimum achievable p is about 0.001 with 1,000 bootstrap draws, below 0.05/2920).
- 23 variants logged via `frozen_evaluator.py eval` (status discard). Headline `headline_lowcount_high_over`: n=16935, Brier skill vs best-book ask 0.00575, post-fee ROI -11.7704 (p=1.000). Forward `fwd_dec_lowcount_high`: n=68, post-fee ROI -9.7431.
- Blind recompute on headline slice `fbq053_eval/headline_lowcount_high_over.csv` with claims path `blind_headline_claim`: result `PROMOTE_OK`, split status `CLEAN`. Claims: n=16935, brier_model=0.240239, brier_market=0.241627, roi_post_fee=-0.11770.

## Verdict
**NO EDGE**.
- Main-line calibration gap (`hit - fair_over`) is real and negative overall: pooled low-count all buckets -1.74 pp (game CI [-2.18, -1.30], date CI [-2.18, -1.31], BH q=0.0029), i.e. under-side under-bias of about +1.74 pp, consistent with FBQ-011/021. But it does not concentrate in the high-adjacency discreteness regime: high bucket -1.45 pp vs low -1.75 pp; high-minus-low contrast +0.31 pp (CI [-0.77, +1.35], p=0.586).
- Normal approximation is sharply worse than the discrete pmf: pooled low-count Brier normal 0.24744 vs pmf 0.24422 and market 0.24294; the discreteness gap is large but does not translate into market mispricing by bucket.
- PMF-minus-market correction does not improve Brier robustly: pooled low-count high bucket dBrier corr 0.03400 (CI [-0.00027, +0.00092], q=0.4643); 2024-25 high 0.13680; 2025-26 high -0.08036; on Dec 2026 real Kalshi asks, pooled low-count correction is significantly worse (0.17996, CI [+0.00104, +0.00263]). The mid-adjacency pooled historical improvement (-0.09387, CI [-0.00147, -0.00041]) is small and not the hypothesized high-mass regime.
- No fee-adjusted positive ROI survives: pooled low-count all-rows model-favored ROI -5.9308 (CI [-6.66, -5.26]); high bucket -7.6765 (CI [-8.86, -6.42]); edge>=2pp selected ROI -0.3285 (n=10304). Forward Kalshi selected ROI -3.7031 (n=2702, CI [-5.39, -1.94]). No variant meets EDGE; calibration fix is not robust enough for DEPLOYABLE FIX.

## Limitations
- Historical prices are consensus/best-book implied probabilities (proxies), not live executable Kalshi asks; the Kalshi taker fee is applied to them for comparability as required. Proxy ROI alone cannot establish EDGE.
- Forward Dec 2026 panel has no actual count, so its pmf uses a train-fit market-anchored NB2 shape rather than row-level features; it has no NFL receptions and no NHL SOG rows, and Kalshi integer strike lines differ from historical half-point book lines (handled with adjacent-integer bracketing).
- NBA 2026-27 YTD and NFL 2026-27 are not present in the primary datasets; NHL 2026-27 YTD is only Oct 7-20, 2026.
- PMF fit error can vary by regime; train-only fits and zero test-season tuning were enforced. Bucket cutpoints are train-fold tertiles.
- Multiplicity is severe (2,920 tests); BH finds many small-p clusters including calibration improvement in the mid bucket for some seasons, but Holm is empty and forward real-ask evidence is negative.

## Five-line summary
1. OOS metric: pooled low-count main-line `hit - fair_over` = -1.74 pp (game CI [-2.18, -1.30], date CI [-2.18, -1.31], n=49387, BH q=0.0029); high-adjacency bucket -1.45 pp vs low -1.75 pp, high-minus-low +0.31 pp (CI [-0.77, +1.35], p=0.586).
2. 95% CI: pooled low-count `hit - fair_over` game CI [-2.18, -1.30], date CI [-2.18, -1.31]; Brier correction high-bucket dBrier 0.03400 CI [-0.00027, +0.00092]; forward Dec low-count dBrier 0.17996 CI [+0.00104, +0.00263].
3. Mechanism: coherent ZINB/Hurdle pmfs differ sharply from normal approximations near integer counts (Brier normal 0.24744 vs pmf 0.24422), but main-line under-bias is broad and not concentrated in high-adjacency buckets; pmf-minus-market correction fails on forward real asks.
4. Verdict: NO EDGE. No fee-adjusted positive ROI survives; calibration fix not robust (Holm significant tests 0; forward Brier worsens; blind recompute PROMOTE_OK on headline slice).
5. Artifacts: `fbq053_line_placement_count_discreteness.py`, `fbq053_line_placement_count_discreteness.md`, `fbq053_line_placement_count_discreteness.json`, `fbq053_line_placement_count_discreteness_preds.csv`, `fbq053_forward_dec2026_preds.csv`, `fbq053_eval/headline_lowcount_high_over.csv`, `logs_fbq053_run.txt`.
