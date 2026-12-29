# FBQ-011 — Book calibration, leave-one-book-out consensus, and 2025-26 NBA under-bias decomposition

**Verdict: NO CERTIFIED AFTER-FEE EDGE.** Under-bias is real in exact-key common panels—most clearly NBA 2023-24 (+1.94 pp) and NHL 2025-26 (+3.77 pp)—and many book-level price deviations persist versus leave-one-out peers, but no book, consensus-weighting rule, ranking rule, or tree-threshold strategy produced robust positive fee-adjusted OOS ROI after BH/Holm. **Confidence:** HIGH that no robust after-fee rule exists in this dataset/strategy class; MODERATE on the existence and size of regime under-bias; LOW on live-betting generalization because closing quotes, fixed 7% fee, and no limits/line shopping/promos are modeled.

## Counterarguments and limits (read first)
- **Fee + vig is the binding constraint.** Even where the common panel shows a positive under edge, always-under fee ROI is negative in every sport-season (NBA -5.82% to -9.07%; NHL -2.34% to -9.52%). A positive fair-value edge of 1–4 pp is smaller than vig plus the 7% fee on many props.
- **The result is regime-dependent.** NBA 2023-24 is clearly under-biased in the common panel; NBA 2024-25 is essentially zero (+0.035 pp). NHL 2024-25/2025-26 are positive but noisy with only 690/776 keys and wide date CIs; 2026-27 is partial (14 dates) and near zero.
- **No live economics.** These are last pre-tip snapshots, not necessarily executable best prices; no line shopping, limits, account restrictions, promos, rebates, or bet-void/push handling beyond excluding pushes. A 7% fee is a fixed assumption; actual fees vary by market/book.
- **Book deviations can be real but not tradable.** Relative price skews persist statistically (39/55 book-season rows have BH-significant book deviations; 19/33 held-out rows show significant directional persistence), yet the resulting prior-sign side strategy loses money in all 33 OOS book-season rows. Persistence of a relative quote skew is not the same as beating the no-vig consensus after fees, especially when a common under-drift dominates.
- **Weights are intentionally unregularized and unstable.** Prior-season simplex log-loss weights collapse toward a single book (e.g., NBA 2024-25: wynnbet 98.7% in training, absent next season; NHL 2024-25: williamhill 99.7%; NHL 2025-26: betrivers ~100%). This makes weighted consensus a weak, unstable benchmark; even so, it does not beat equal weights OOS. Some optimizer fits flagged boundary line-search non-success; conclusions do not depend on those fits.
- **Small panels and multiplicity.** Exact-key common panels contain 551–7,930 keys per sport-season; NHL date clusters are few; pooling across seasons adds correlated observations. BH/Holm are applied within each metric family, not across the whole study; exploratory tables remain subject to selection.
- **Measurement issues.** Outcome matching is 97.3% NBA and 99.2% NHL; unmatched props are dropped. NBA fuzzy name matching could introduce small errors; closing snapshots are per-book and may not reflect a synchronized market close; book rosters/market mix differ by season; betrivers/unibet_us quote identically in the 2023-24 NHL panel.

## Data coverage and matching
Read-only SQLite source: `file:/workspace/master-betting/data/odds_hist.db?mode=ro` (table `prop_lines` only). Outcomes: `sharp_legs.parquet` for NBA; `fs_nhl_contracts_features.parquet` + `fs_nhl_dataset.parquet` for NHL. Closing quote = last pre-tip snapshot per `(event_id, book, market, player)`. Excluded dates: 2026-11-28 and 2026-11-29. Pushes dropped.

| Sport | Raw rows | Pre-tip rows | Closing quotes before price filter | Price-filter dropped | Match rate | Matched after drop | Pushes dropped |
|---|---:|---:|---:|---:|---:|---:|---:|
| basketball_nba | 480,392 | 475,249 | 453,694 | 6 | 97.28% (441,359/453,688) | 441,345 | 14 |
| icehockey_nhl | 64,828 | 64,828 | 55,190 | 13 | 99.16% (54,711/55,177) | 54,710 | 1 |

Common exact-key panels use the top six eligible books per sport-season (eligible >=500 own quotes) and keep keys quoted by all core books.

| Sport | Season | Core books | n keys |
|---|---|---|---:|---|
| basketball_nba | 2023-24 | 6 (draftkings, williamhill_us, betonlineag, bovada, betmgm, pointsbetus) | 7,930 |
| basketball_nba | 2024-25 | 6 (betmgm, williamhill_us, betonlineag, draftkings, fanduel, bovada) | 6,355 |
| basketball_nba | 2025-26 | 6 (betmgm, betonlineag, draftkings, williamhill_us, fanduel, bovada) | 2,535 |
| icehockey_nhl | 2023-24 | 6 (draftkings, betonlineag, betmgm, betrivers, unibet_us, bovada) | 551 |
| icehockey_nhl | 2024-25 | 6 (betonlineag, betmgm, draftkings, fanduel, bovada, betrivers) | 690 |
| icehockey_nhl | 2025-26 | 6 (betmgm, betonlineag, draftkings, williamhill_us, fanduel, bovada) | 776 |
| icehockey_nhl | 2026-27 | 5 (draftkings, betonlineag, betmgm, bovada, fanduel) | 576 |

## Method summary
- **Step 1:** Per-book-season Brier, log-loss, over/under bias, vig width and fee-adjusted under ROI on own, balanced (>=2 books) and exact-key common panels. Cluster bootstrap by game (`event_id`) and date (`date_et`), B=500, seed=20261216.
- **Step 2:** Book deviation vs leave-one-out equal consensus (`p_book - p_cons` on over probability); season-by-season persistence; prior-season sign strategy OOS; constrained prior-only log-loss consensus weights vs equal, globally and leave-one-book-out; prior-season book ranking top-2/top-3 vs all.
- **Step 3:** Target `r_under = y_under - p_nv_under_cons`; 37 features (vig asymmetry, hold, line dispersion, sharp-vs-soft splits, market/board context); chronological walk-forward from prior seasons only; LightGBM depth-1 additive, LightGBM depth-4 interactions, CatBoost depth-4 interactions; fixed threshold quantiles 0.05/0.10/0.20 from prior in-sample scores; fee ROI at best under price. BH/Holm within each metric family.
- **ROI convention:** `fee=0.07*a*(1-a)`, `net=y-a-fee`, `cost=a+fee`, `ROI=sum(net)/sum(cost)*100`, where `a` is the decimal price for the selected side.

## Step 1 — Book-season calibration and under-bias
### Exact-key common-panel aggregate
| Sport | Season | n keys | Under edge pp [date 95% CI] | Date p | Brier | LogLoss | Vig width pp | Fee ROI under % [date 95% CI] | Date p |
|---|---|---:|---|---:|---:|---:|---:|---|---:|
| basketball_nba | 2023-24 | 7,930 | 1.94 [0.57, 3.11] | 0.003928 | 0.24503 | 0.68310 | 6.87 | -5.82 [-8.16, -3.34] | 3.61e-06 |
| basketball_nba | 2024-25 | 6,355 | 0.04 [-1.30, 1.57] | 0.9628 | 0.24732 | 0.68775 | 6.69 | -9.07 [-11.45, -6.51] | 1.346e-13 |
| basketball_nba | 2025-26 | 2,535 | 0.55 [-1.36, 2.41] | 0.5719 | 0.24302 | 0.67903 | 6.69 | -7.96 [-11.00, -4.99] | 2.472e-07 |
| icehockey_nhl | 2023-24 | 551 | 1.30 [-3.00, 4.85] | 0.53 | 0.24705 | 0.68721 | 6.67 | -6.81 [-14.44, 1.15] | 0.08524 |
| icehockey_nhl | 2024-25 | 690 | 2.75 [-0.90, 7.01] | 0.1679 | 0.24969 | 0.69260 | 6.68 | -4.18 [-11.29, 3.15] | 0.2644 |
| icehockey_nhl | 2025-26 | 776 | 3.77 [0.31, 7.20] | 0.03025 | 0.24674 | 0.68662 | 6.79 | -2.34 [-8.87, 4.15] | 0.4708 |
| icehockey_nhl | 2026-27 | 576 | 0.06 [-3.42, 2.70] | 0.9706 | 0.24858 | 0.69032 | 7.25 | -9.52 [-15.97, -4.80] | 0.000619 |

### Per book and season on the exact-key common panel
| Sport | Season | Book | n | Under edge pp | Brier | LogLoss | Vig width pp | Fee ROI under % |
|---|---|---|---:|---:|---:|---:|---:|---:|
| basketball_nba | 2023-24 | draftkings | 7,930 | 1.96 | 0.24492 | 0.68288 | 6.39 | -5.37 |
| basketball_nba | 2023-24 | williamhill_us | 7,930 | 2.03 | 0.24504 | 0.68311 | 7.81 | -6.46 |
| basketball_nba | 2023-24 | betonlineag | 7,930 | 1.81 | 0.24475 | 0.68255 | 6.41 | -5.67 |
| basketball_nba | 2023-24 | bovada | 7,930 | 1.90 | 0.24489 | 0.68283 | 6.71 | -5.75 |
| basketball_nba | 2023-24 | betmgm | 7,930 | 1.96 | 0.24546 | 0.68396 | 7.13 | -6.00 |
| basketball_nba | 2023-24 | pointsbetus | 7,930 | 1.99 | 0.24511 | 0.68328 | 6.80 | -5.67 |
| basketball_nba | 2024-25 | betmgm | 6,355 | 0.16 | 0.24718 | 0.68748 | 7.12 | -9.23 |
| basketball_nba | 2024-25 | williamhill_us | 6,355 | 0.34 | 0.24741 | 0.68792 | 7.80 | -9.46 |
| basketball_nba | 2024-25 | betonlineag | 6,355 | 0.03 | 0.24719 | 0.68749 | 6.41 | -8.85 |
| basketball_nba | 2024-25 | draftkings | 6,355 | 0.09 | 0.24734 | 0.68779 | 6.52 | -8.84 |
| basketball_nba | 2024-25 | fanduel | 6,355 | -0.36 | 0.24742 | 0.68793 | 5.57 | -8.83 |
| basketball_nba | 2024-25 | bovada | 6,355 | -0.05 | 0.24739 | 0.68789 | 6.70 | -9.23 |
| basketball_nba | 2025-26 | betmgm | 2,535 | 0.73 | 0.24353 | 0.68009 | 7.10 | -8.00 |
| basketball_nba | 2025-26 | betonlineag | 2,535 | 0.50 | 0.24255 | 0.67806 | 6.40 | -7.80 |
| basketball_nba | 2025-26 | draftkings | 2,535 | 0.75 | 0.24305 | 0.67910 | 6.71 | -7.64 |
| basketball_nba | 2025-26 | williamhill_us | 2,535 | 0.63 | 0.24293 | 0.67885 | 7.25 | -8.29 |
| basketball_nba | 2025-26 | fanduel | 2,535 | 0.43 | 0.24296 | 0.67891 | 6.01 | -7.59 |
| basketball_nba | 2025-26 | bovada | 2,535 | 0.23 | 0.24310 | 0.67916 | 6.66 | -8.44 |
| icehockey_nhl | 2023-24 | draftkings | 551 | 1.37 | 0.24708 | 0.68729 | 6.27 | -6.35 |
| icehockey_nhl | 2023-24 | betonlineag | 551 | 1.26 | 0.24711 | 0.68733 | 6.41 | -6.65 |
| icehockey_nhl | 2023-24 | betmgm | 551 | 1.34 | 0.24699 | 0.68710 | 7.60 | -7.51 |
| icehockey_nhl | 2023-24 | betrivers | 551 | 1.16 | 0.24682 | 0.68673 | 6.57 | -6.98 |
| icehockey_nhl | 2023-24 | unibet_us | 551 | 1.16 | 0.24682 | 0.68673 | 6.57 | -6.98 |
| icehockey_nhl | 2023-24 | bovada | 551 | 1.51 | 0.24748 | 0.68809 | 6.59 | -6.36 |
| icehockey_nhl | 2024-25 | betonlineag | 690 | 2.87 | 0.25030 | 0.69384 | 6.41 | -3.72 |
| icehockey_nhl | 2024-25 | betmgm | 690 | 3.00 | 0.24976 | 0.69273 | 7.61 | -4.51 |
| icehockey_nhl | 2024-25 | draftkings | 690 | 2.87 | 0.24993 | 0.69307 | 6.36 | -3.67 |
| icehockey_nhl | 2024-25 | fanduel | 690 | 2.48 | 0.24914 | 0.69147 | 6.51 | -4.52 |
| icehockey_nhl | 2024-25 | bovada | 690 | 2.89 | 0.25022 | 0.69366 | 6.56 | -3.82 |
| icehockey_nhl | 2024-25 | betrivers | 690 | 2.37 | 0.24880 | 0.69082 | 6.62 | -4.82 |
| icehockey_nhl | 2025-26 | betmgm | 776 | 3.72 | 0.24636 | 0.68585 | 7.59 | -3.13 |
| icehockey_nhl | 2025-26 | betonlineag | 776 | 3.84 | 0.24660 | 0.68630 | 6.41 | -1.85 |
| icehockey_nhl | 2025-26 | draftkings | 776 | 3.81 | 0.24671 | 0.68655 | 6.35 | -1.87 |
| icehockey_nhl | 2025-26 | williamhill_us | 776 | 3.81 | 0.24733 | 0.68781 | 7.34 | -2.73 |
| icehockey_nhl | 2025-26 | fanduel | 776 | 3.73 | 0.24652 | 0.68617 | 6.50 | -2.16 |
| icehockey_nhl | 2025-26 | bovada | 776 | 3.70 | 0.24695 | 0.68704 | 6.56 | -2.26 |
| icehockey_nhl | 2026-27 | draftkings | 576 | 0.04 | 0.24919 | 0.69155 | 7.44 | -9.70 |
| icehockey_nhl | 2026-27 | betonlineag | 576 | -0.44 | 0.24832 | 0.68980 | 6.40 | -9.69 |
| icehockey_nhl | 2026-27 | betmgm | 576 | 0.68 | 0.24871 | 0.69057 | 9.30 | -10.08 |
| icehockey_nhl | 2026-27 | bovada | 576 | 0.27 | 0.24840 | 0.68992 | 6.58 | -8.61 |
| icehockey_nhl | 2026-27 | fanduel | 576 | -0.27 | 0.24830 | 0.68978 | 6.52 | -9.49 |

Full own/balanced/common per-book rows (156 rows) are in `fbq011_book_season_metrics.csv`; aggregate common panels are in `fbq011_book_common_panel_metrics.csv`.

## Step 2 — Consensus, book deviations, persistence and ranking
### Book deviation persistence and calibration vs leave-one-out consensus
- Across all 55 book-season tests, **39/55** relative price deviations (`book_dev` vs ex-book consensus) are BH-significant at date level (22 positive, 17 negative). Relative price skews are common and often persistent.
- However, **0/55** book-season rows show a BH-significant Brier or log-loss improvement versus ex-book consensus. The best-Brier book-season differences are tiny: |ΔBrier| is on the order of 1e-4 to 5e-4, far below vig + fee. No individual book is reliably better calibrated than its peers after BH/Holm.
- **OOS prior-sign strategy:** In 33 book-season rows, 19/33 show BH-significant same-direction persistence of the signed book deviation (no significant reversals), yet **all 33 selected-side fee ROIs are negative**. Max selected ROI is -2.37%; mean selected ROI is -8.80% NBA vs -6.87% always-under, and -8.34% NHL vs -5.49% always-under. When prior sign chooses under, the strategy equals always-under at that book; when it chooses over, it fights the common under-drift and loses more. Persistence of relative price skew is therefore real but not monetizable after vig + fee in this sample.

| OOS persistence strategy | Rows | Mean selected ROI % | Mean always-under ROI % | Max selected ROI % | Positive directional persistence q<0.05 |
|---|---:|---:|---:|---:|---:|
| basketball_nba | 15 | -8.80 | -6.87 | -5.92 | 11 |
| icehockey_nhl | 18 | -8.34 | -5.49 | -2.37 | 8 |

### Global and leave-one-book-out weighted consensus vs equal weights
Weights are fitted on all prior seasons with nonnegative simplex log-loss optimization; evaluation is walk-forward on exact keys with >=2 available prior books. The unregularized optimum concentrates heavily on a few books and changes season-to-season; weighted results below should be read as an unstable benchmark rather than an optimized production rule.

| Family | Sport | n keys | ΔLogLoss (weighted - equal) [date 95% CI] | Date p | BH q | Holm | ΔBrier | Date p (BH q) | ΔUnder-edge pp [date p] |
|---|---|---:|---|---:|---:|---:|---:|---|---|
| global_weighted_vs_equal | basketball_nba | 52,107 | -0.000069 [-0.000265, 0.000104] | 0.4354 | 0.4354 | 0.9579 | -0.000034 | 0.4421 (0.4421) | -0.081 (2.17e-25) |
| loob_weighted_vs_equal | basketball_nba | 218,104 | 0.000413 [0.000118, 0.000693] | 0.008544 | 0.03418 | 0.03418 | 0.000039 | 0.402 (0.4421) | -0.092 (1.272e-36) |
| global_weighted_vs_equal | icehockey_nhl | 9,214 | 0.000581 [-0.000682, 0.001548] | 0.3193 | 0.4354 | 0.9579 | 0.000269 | 0.3052 (0.4421) | -0.326 (0.001631) |
| loob_weighted_vs_equal | icehockey_nhl | 33,882 | 0.000204 [-0.000282, 0.000672] | 0.4078 | 0.4354 | 0.9579 | 0.000101 | 0.3991 (0.4421) | 0.066 (0.001604) |

- No weighted consensus beat equal weights significantly on log-loss/Brier in the pooled tests. The one BH-surviving log-loss difference is **negative for weighting**: LOOB pooled NBA weighted-minus-equal ΔLogLoss = +0.000413 [0.000118, 0.000693], date p=0.0085, BH q=0.034, Holm=0.034 (weighted is worse). NHL pooled global/LOOB deltas are positive (worse) but not significant (p=0.319/0.408).
- Selected per-season global rows: NBA 2024-25 ΔLogLoss -0.000068 (p=0.568), NBA 2025-26 -0.000070 (p=0.628), NHL 2024-25 +0.000207 (p=0.526), NHL 2025-26 +0.000084 (p=0.826), NHL 2026-27 +0.001282 (p=0.382).
- The apparent statistical significance of weighted-vs-equal “delta edge” (e.g., NBA pooled -0.081 pp p<1e-24) is a tiny pricing-level shift from concentrated weights, not an economically meaningful edge; log-loss improvements are negligible and often worse.

### Prior-season book ranking (top-2 / top-3 equal consensus vs all-books equal)
| Sport | Season | k top | Top books | n keys | ΔLogLoss (top - all) | Date p | BH q | ΔBrier | Date p (BH q) |
|---|---|---:|---|---:|---:|---:|---:|---:|---|
| basketball_nba | 2024-25 | 3 | betonlineag, barstool, fanduel | 12,595 | 0.000043 | 0.7641 | 0.9738 | 0.000021 | 0.7834 (0.958) |
| basketball_nba | 2025-26 | 3 | barstool, betonlineag, fanatics | 6,293 | -0.000006 | 0.9738 | 0.9738 | -0.000004 | 0.958 (0.958) |
| icehockey_nhl | 2024-25 | 2 | williamhill_us, betmgm | 102 | -0.000187 | 0.8973 | 0.9738 | -0.000093 | 0.9022 (0.958) |
| icehockey_nhl | 2024-25 | 3 | williamhill_us, betmgm, betonlineag | 2,590 | 0.000144 | 0.3952 | 0.9738 | 0.000070 | 0.3879 (0.958) |
| icehockey_nhl | 2025-26 | 3 | betrivers, pointsbetus, betmgm | 736 | -0.000407 | 0.5208 | 0.9738 | -0.000198 | 0.4963 (0.958) |

Top-book ranking shows no OOS gain: all date p >= 0.395, BH q >= 0.958. Prior-season calibration differences are too small/noisy to rank books usefully.

## Step 3 — Tree residual decomposition and threshold tests
Residual models fit `r_under = y_under - p_nv_under_cons` on prior seasons only and select top residual-score quantiles; models are evaluated on held-out seasons and pooled held-out rows. Positive `edge_lift` means selected subset under edge exceeds all-row baseline; fee ROI uses the best under price on selected rows.

### Pooled OOS tree results
| Sport | Model | q | n sel | Selected edge pp [date 95% CI] | Date p (BH q) | Edge lift pp [date 95% CI] | Date p (BH q) | Fee ROI best % [date 95% CI] | Date p (BH q) |
|---|---|---:|---:|---|---:|---|---:|---|---:|
| basketball_nba | lgb_depth1_additive | 0.05 | 3,879 | 3.42 [1.66, 4.93] | 1.645e-05 (0.000259) | 1.85 [0.16, 3.29] | 0.01457 (0.2968) | -0.97 [-3.76, 1.51] | 0.4631 (0.7678) |
| basketball_nba | lgb_depth1_additive | 0.10 | 6,412 | 3.06 [1.89, 4.24] | 4.695e-07 (1.479e-05) | 1.48 [0.39, 2.58] | 0.01026 (0.2968) | -1.42 [-3.44, 0.61] | 0.1634 (0.5148) |
| basketball_nba | lgb_depth1_additive | 0.20 | 10,098 | 2.57 [1.56, 3.40] | 1.899e-07 (1.196e-05) | 0.99 [0.04, 1.74] | 0.02362 (0.2968) | -2.13 [-3.77, -0.56] | 0.01125 (0.262) |
| basketball_nba | lgb_depth4_interactions | 0.05 | 1,758 | 3.68 [1.48, 6.02] | 0.002185 (0.007646) | 2.11 [-0.10, 4.47] | 0.07643 (0.4151) | -0.09 [-3.93, 3.89] | 0.9654 (0.9944) |
| basketball_nba | lgb_depth4_interactions | 0.10 | 3,651 | 2.93 [1.14, 4.55] | 0.001214 (0.005232) | 1.36 [-0.37, 3.00] | 0.1211 (0.4152) | -1.28 [-3.91, 1.56] | 0.3778 (0.7448) |
| basketball_nba | lgb_depth4_interactions | 0.20 | 7,600 | 2.47 [1.20, 3.61] | 8.226e-05 (0.0008638) | 0.89 [-0.27, 2.03] | 0.1323 (0.4152) | -2.09 [-4.27, -0.11] | 0.04239 (0.445) |
| basketball_nba | cat_depth4_interactions | 0.05 | 2,785 | 3.01 [0.98, 4.97] | 0.003299 (0.01094) | 1.44 [-0.47, 3.28] | 0.1394 (0.4152) | -1.71 [-5.47, 1.51] | 0.3308 (0.736) |
| basketball_nba | cat_depth4_interactions | 0.10 | 5,404 | 2.95 [1.53, 4.26] | 2.217e-05 (0.0002793) | 1.37 [0.12, 2.65] | 0.02827 (0.2968) | -1.73 [-4.32, 0.55] | 0.1549 (0.5148) |
| basketball_nba | cat_depth4_interactions | 0.20 | 10,158 | 2.48 [1.58, 3.46] | 1.153e-06 (2.421e-05) | 0.90 [0.09, 1.74] | 0.04187 (0.3297) | -2.37 [-4.02, -0.73] | 0.00742 (0.262) |
| icehockey_nhl | lgb_depth1_additive | 0.05 | 268 | 4.72 [0.32, 10.60] | 0.08336 (0.1545) | 2.79 [-2.10, 8.49] | 0.2995 (0.6087) | 1.95 [-6.88, 13.59] | 0.7081 (0.9047) |
| icehockey_nhl | lgb_depth1_additive | 0.10 | 636 | 1.66 [-2.32, 6.61] | 0.4717 (0.581) | -0.28 [-3.99, 4.28] | 0.8956 (0.9563) | -3.85 [-10.61, 5.89] | 0.3505 (0.736) |
| icehockey_nhl | lgb_depth1_additive | 0.20 | 1,646 | 3.46 [1.28, 6.21] | 0.005902 (0.01617) | 1.53 [-0.35, 3.97] | 0.1582 (0.4152) | -0.86 [-5.15, 4.35] | 0.7207 (0.9047) |
| icehockey_nhl | lgb_depth4_interactions | 0.05 | 274 | -0.69 [-6.70, 5.47] | 0.817 (0.8437) | -2.62 [-8.31, 3.35] | 0.3509 (0.6698) | -8.29 [-19.38, 3.31] | 0.1435 (0.5148) |
| icehockey_nhl | lgb_depth4_interactions | 0.10 | 694 | 2.23 [-1.64, 6.45] | 0.2794 (0.4191) | 0.30 [-3.06, 4.15] | 0.8736 (0.956) | -2.99 [-10.49, 4.45] | 0.4319 (0.7678) |
| icehockey_nhl | lgb_depth4_interactions | 0.20 | 1,610 | 1.60 [-0.84, 4.09] | 0.1985 (0.3207) | -0.33 [-2.27, 1.75] | 0.7405 (0.9559) | -4.36 [-9.11, 0.74] | 0.08015 (0.5148) |
| icehockey_nhl | cat_depth4_interactions | 0.05 | 299 | 2.93 [-2.82, 8.91] | 0.3202 (0.4666) | 1.00 [-4.69, 6.57] | 0.7291 (0.9559) | -1.81 [-11.49, 8.50] | 0.7324 (0.9047) |
| icehockey_nhl | cat_depth4_interactions | 0.10 | 667 | 1.95 [-1.97, 6.53] | 0.3784 (0.5298) | 0.01 [-3.74, 4.17] | 0.9955 (0.9975) | -3.61 [-10.98, 4.01] | 0.3342 (0.736) |
| icehockey_nhl | cat_depth4_interactions | 0.20 | 1,678 | 2.67 [0.26, 5.53] | 0.05517 (0.1128) | 0.74 [-1.34, 2.99] | 0.5203 (0.7996) | -2.42 [-7.30, 2.11] | 0.3319 (0.736) |

### Calibration changes vs baseline (pooled OOS)
| Sport | Model | q | ΔBrier (model - base) | Date p (BH q) | ΔLogLoss (model - base) | Date p (BH q) |
|---|---|---:|---:|---|---:|---|
| basketball_nba | lgb_depth1_additive | 0.05 | -0.000197 | 0.06954 (0.184) | -0.000411 | 0.07477 (0.1819) |
| basketball_nba | lgb_depth1_additive | 0.10 | -0.000197 | 0.08122 (0.1954) | -0.000411 | 0.083 (0.1937) |
| basketball_nba | lgb_depth1_additive | 0.20 | -0.000197 | 0.08375 (0.1954) | -0.000411 | 0.07139 (0.1819) |
| basketball_nba | lgb_depth4_interactions | 0.05 | 0.000498 | 0.001399 (0.009795) | 0.001043 | 0.000935 (0.006545) |
| basketball_nba | lgb_depth4_interactions | 0.10 | 0.000498 | 0.0009903 (0.007799) | 0.001043 | 0.0006621 (0.005214) |
| basketball_nba | lgb_depth4_interactions | 0.20 | 0.000498 | 0.0006479 (0.00662) | 0.001043 | 0.0006039 (0.005214) |
| basketball_nba | cat_depth4_interactions | 0.05 | -0.000119 | 0.3543 (0.4977) | -0.000242 | 0.3663 (0.5222) |
| basketball_nba | cat_depth4_interactions | 0.10 | -0.000119 | 0.3486 (0.4977) | -0.000242 | 0.373 (0.5222) |
| basketball_nba | cat_depth4_interactions | 0.20 | -0.000119 | 0.3311 (0.4977) | -0.000242 | 0.3458 (0.5222) |
| icehockey_nhl | lgb_depth1_additive | 0.05 | -0.000148 | 0.7325 (0.8097) | -0.000278 | 0.7498 (0.8297) |
| icehockey_nhl | lgb_depth1_additive | 0.10 | -0.000148 | 0.7053 (0.8013) | -0.000278 | 0.7463 (0.8297) |
| icehockey_nhl | lgb_depth1_additive | 0.20 | -0.000148 | 0.7123 (0.8013) | -0.000278 | 0.7507 (0.8297) |
| icehockey_nhl | lgb_depth4_interactions | 0.05 | 0.003077 | 6.414e-05 (0.001347) | 0.006579 | 1.138e-05 (0.0003586) |
| icehockey_nhl | lgb_depth4_interactions | 0.10 | 0.003077 | 2.082e-05 (0.0006559) | 0.006579 | 9.21e-06 (0.0003586) |
| icehockey_nhl | lgb_depth4_interactions | 0.20 | 0.003077 | 1.645e-05 (0.0006559) | 0.006579 | 3.136e-05 (0.0006586) |
| icehockey_nhl | cat_depth4_interactions | 0.05 | 0.000415 | 0.4049 (0.5347) | 0.000897 | 0.4202 (0.5515) |
| icehockey_nhl | cat_depth4_interactions | 0.10 | 0.000415 | 0.4074 (0.5347) | 0.000897 | 0.3851 (0.5275) |
| icehockey_nhl | cat_depth4_interactions | 0.20 | 0.000415 | 0.3792 (0.5194) | 0.000897 | 0.406 (0.5442) |

- **Absolute under edge on selected rows can be statistically significant.** NBA pooled depth-1 q=0.10: selected edge +3.06 pp [1.89,4.24] (p=4.7e-7, BH q=1.5e-5); but incremental edge lift +1.48 pp [0.39,2.58] (p=0.0103, BH q=0.297) does not survive BH across the tree family, and fee ROI is -1.42% [-3.44,0.61] (p=0.163, BH q=0.515).
- **Interaction depth-4 models overfit calibration.** Pooled NBA depth-4 LightGBM ΔBrier +0.000498 (p=0.0014, BH q=0.0098); pooled NHL +0.003077 (p=6.4e-5, BH q=0.00066). CatBoost depth-4 is less harmful but also not fee-positive. Additive depth-1 is roughly calibration-neutral OOS (NBA ΔBrier -0.000197, p=0.070; NHL -0.000148, p=0.733).
- **No tree-selected fee ROI survives an edge test.** 11 tree rows have positive selected fee ROI (mostly tiny-sample NHL 2025-26); none has date BH q < 0.26. The minimum fee-ROI BH q across all 63 rows is 0.262 (NBA pooled CatBoost depth-4 q=0.20); the minimum edge-lift BH q is 0.297. Best-looking positive ROI cells are small-sample: NHL 2025-26 depth-1 q=0.05 n=35 fee ROI +28.2% [-1.68,63.67] p=0.112, q=0.515; q=0.20 n=381 +7.89% [-0.36,17.23] p=0.078, q=0.515.
- **Feature importance:** top drivers are vig asymmetry and hold/line-steering features: for NBA LightGBM depth-1, `sharp_soft_line_prop`, `vig_asym_prop_std`, `vig_asym_prop_mean`, `vig_sharp_key`, `sharp_nv_key`; for NBA CatBoost, `vig_asym_prop_mean`, `sharp_soft_line_prop`, `vig_asym_prop_std`; NHL LightGBM depth-1 emphasizes `vig_asym_prop_mean`, `hold_prop_mean`, `sharp_soft_nv_prop_day_c`, `vig_asym_prop_std`. These are descriptive importances only; depth-4 interaction model worsens calibration OOS.

| Sport | Model | Top features (sum importance across target seasons) |
|---|---|---|
| basketball_nba | lgb_depth1_additive | sharp_soft_line_prop (46.0), vig_asym_prop_std (30.0), vig_asym_prop_mean (29.0), vig_sharp_key (25.0), sharp_nv_key (20.0), vig_asym_sharp_minus_soft (18.0) |
| basketball_nba | cat_depth4_interactions | vig_asym_prop_mean (16.8), sharp_soft_line_prop (16.1), vig_asym_prop_std (13.8), sharp_soft_nv_prop_day_c (11.2), line_std_prop (9.3), sharp_soft_nv_prop (9.2) |
| icehockey_nhl | lgb_depth1_additive | vig_asym_prop_mean (67.0), hold_prop_mean (63.0), sharp_soft_nv_prop_day_c (60.0), vig_asym_prop_std (42.0), hold_std (35.0), key_line_minus_soft (31.0) |
| icehockey_nhl | cat_depth4_interactions | sharp_soft_nv_prop_day_c (21.9), hold_prop_mean (16.9), vig_asym_prop_mean (16.2), sharp_soft_nv_key_day_c (14.2), hold_std (14.0), hold_max (13.7) |

## What worked, what failed, and next extrapolation hook
**Worked:** high-coverage outcome matching; exact-key common panels; game- and date-clustered bootstrap CIs; fee-adjusted ROI; chronological prior-only validation; BH/Holm; persistent book-level relative price deviations; stored reproducible CSVs for every component.

**Failed to produce an edge:** always-under and book prior-sign strategies after fees; global and leave-one-book-out weighted consensus; prior-season top-book ranking; depth-4 LightGBM/CatBoost interactions; tree threshold rules on fee-adjusted ROI after multiplicity; individual book calibration superiority after BH.

**Next extrapolation hook:** pre-register a live paper-trade of a simple under-bias rule at the best available price with realistic line shopping, limits, promos/rebates and fee assumptions; in parallel, test shrink-to-equal regularized consensus weights and prospectively monitor the NBA/NHL under-bias regime (especially date-cluster uncertainty) before any sizing.

## Reproducibility
- Script: `fbq011_book_calibration_under_bias.py` (final run exit 0; deterministic bootstrap seeds via CRC32; current outputs reflect final script).
- Data: `fbq011_data_coverage.csv`, `fbq011_book_season_metrics.csv`, `fbq011_book_common_panel_metrics.csv`.
- Step 2: `fbq011_step2_weights.csv`, `fbq011_step2_loob.csv`, `fbq011_step2_global.csv`, `fbq011_step2_persistence.csv`, `fbq011_step2_persistence_oos.csv`, `fbq011_step2_ranking.csv`, `fbq011_step2_pooled.csv`.
- Step 3: `fbq011_tree_results.csv`, `fbq011_tree_feature_importance.csv`.
- Logs: `fbq011_run.log`, `fbq011_stdout.log`. Summary JSON: `fbq011_book_calibration_under_bias.json`.
