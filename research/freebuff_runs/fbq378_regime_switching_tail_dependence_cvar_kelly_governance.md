# FBQ-378 — Regime-Switching Tail-Dependence & CVaR-Constrained Kelly Governance

**Verdict:** **EDGE + DEPLOYABLE FIX** (EDGE=True, DEPLOYABLE_FIX=True); seed=3782026, B=1000, N_paths=2000, generated=2026-12-23T15:25:43.

## 0. Protocol & data audit
- Parent: FBQ-358 multi-sport streams S1 (NFL <1h conformal), S2 (monotonic-LGBM NBA/NHL), S3 (shooting NO clusters, H=0.7705), S4 (FBQ-320 NHL Points-NO K3, H=0.9660), reconstructed with exact parent builders; SQLite `data/odds_hist.db?mode=ro` only inside FBQ-336 S1 rebuild; Policy-B correlations loaded from FBQ-358 derived JSON (train-fitted shrunk blocks).
- Deduped legs: 748514 {'NBA': 697682, 'NHL': 10051, 'NFL': 40781}; Nov 28-29 excluded everywhere (9193 leg rows). Folds F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26; F3 Dec-2026 zero-refit.
  - F1: gid overlap=0, date overlap=0, train legs=239732, test tickets=35900, test dates=189 (2024-09-05..2025-04-17).
  - F2: gid overlap=0, date overlap=0, train legs=498792, test tickets=52543, test dates=186 (2025-09-05..2026-04-16).
- Universe: **top-3 tickets per stream per date** (max 12 assets). FBQ-358's top-1 caps bets/gid at 4, which would make the >=6-bets/gid high regime vacuous; streams/fees/folds/sizing formulas are otherwise FBQ-358's. Concentration per date: Low (max bets/gid<=2, HHI<0.25), Medium (3-5, HHI<0.25), High (>=6 or HHI>=0.25); HHI on Policy-A fraction weights by gid.

## 1. Verified streams (OOS taker ROI, gid-clustered)

| Fold | Stream | n | dates | gids | mean p | hit | ROI taker [gid CI] | p gid |
|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | S1 | 751 | 47 | 168 | 0.6148 | 0.6458 | +0.0944 [+0.0144, +0.1787] | 0.016 |
| F1 | S2 | 16852 | 161 | 434 | 0.7437 | 0.7520 | +0.0284 [+0.0119, +0.0442] | 0.001 |
| F1 | S3 | 18107 | 160 | 434 | 0.2552 | 0.2476 | +0.2206 [+0.1729, +0.2616] | 0.001 |
| F1 | S4 | 190 | 95 | 95 | 0.1863 | 0.2053 | +0.1965 [-0.1194, +0.4926] | 0.232 |
| F2 | S1 | 689 | 41 | 153 | 0.6212 | 0.6618 | +0.1605 [+0.0563, +0.2530] | 0.001 |
| F2 | S2 | 35542 | 162 | 432 | 0.7779 | 0.7860 | +0.0220 [+0.0141, +0.0311] | 0.001 |
| F2 | S3 | 16130 | 159 | 427 | 0.2500 | 0.2511 | +0.2495 [+0.2006, +0.2960] | 0.001 |
| F2 | S4 | 182 | 91 | 91 | 0.2057 | 0.2637 | +0.4691 [+0.1183, +0.8765] | 0.01 |

## 2. Train leg-pair tail dependence (fit strictly on train seasons)

Within-gid deduped-leg pairs (cap 100/gid); success score = signed (actual-line) standardized per sport-market (miss = lower tail). Empirical lift = both-miss rate / independence expectation from fair. Clayton lambda_L=2^-1/theta; Student-t lambda_L symmetric formula. 95% CIs for lift: date-clustered bootstrap B=1000.

| Fold | Sport | n pairs | emp miss-lift [date CI] | win-lift | Spearman | Clayton theta | Clayton lambda_L | t rho | t nu | t lambda_L | chi(0.1) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | NBA | 42100 | 1.0880 [+1.0448, +1.1312] | 0.9732 | +0.0032 | 0.0044 | 2.689e-69 | +0.0005 | 164.7 | 1.056e-26 | 0.095 |
| F1 | NFL | 17300 | 1.0093 [+0.9352, +1.0675] | 1.0409 | +0.0368 | 0.0397 | 2.606e-08 | +0.0375 | 28.5 | 1.282e-05 | 0.131 |
| F1 | NHL | 10400 | 1.1182 [+1.0411, +1.2009] | 0.9253 | +0.0267 | 0.0164 | 4.992e-19 | +0.0266 | 52.4 | 2.805e-09 | 0.113 |
| F1 | pooled | 69800 | 1.0600 [+1.0154, +1.1016] | 0.9784 | +0.0145 | 0.0132 | 1.341e-23 | +0.0080 | 99.1 | 1.406e-16 | 0.106 |
- F1 Policy-C haircut (train pooled): emp lift=1.0600 (se=0.02228874160978852), LW-shrunk lift=1.0527, Clayton lambda_L=1.341e-23 -> **h=0.9746** (h_lift=0.9746, h_clayton=1.0000); applied only on High dates to concentrated gids.
| F2 | NBA | 85600 | 1.1027 [+1.0680, +1.1387] | 0.9774 | +0.0052 | 0.0092 | 2.409e-33 | -0.0009 | 39.9 | 1.194e-07 | 0.114 |
| F2 | NFL | 36246 | 1.0324 [+0.9795, +1.0849] | 1.0263 | +0.0296 | 0.0348 | 2.264e-09 | +0.0304 | 22.5 | 9.284e-05 | 0.129 |
| F2 | NHL | 19900 | 1.0879 [+1.0183, +1.1541] | 0.9480 | +0.0399 | 0.0585 | 7.091e-06 | +0.0460 | 35.9 | 1.159e-06 | 0.112 |
| F2 | pooled | 141746 | 1.0635 [+1.0282, +1.0973] | 0.9817 | +0.0158 | 0.0200 | 8.267e-16 | +0.0028 | 29.5 | 5.197e-06 | 0.118 |
- F2 Policy-C haircut (train pooled): emp lift=1.0635 (se=0.017401801648464943), LW-shrunk lift=1.0591, Clayton lambda_L=8.267e-16 -> **h=0.9717** (h_lift=0.9717, h_clayton=1.0000); applied only on High dates to concentrated gids.

## 3. OOS ticket co-miss by concentration regime (descriptive, test outcomes)

| Fold | Regime | dates | same-gid pairs | emp miss-lift [date CI] | win-lift |
|---|---|---:|---:|---|---:|
| F1 | Low | 0 | 0 | insufficient | - |
| F1 | Medium | 3 | 15 | insufficient | - |
| F1 | High | 186 | 1519 | 1.1756 [+1.0197, +1.3515] | 1.0947 |
- F1 universe: mean assets/date=6.79, mean max bets/gid=3.96, mean game-HHI=0.613 (p95=1.000), max bets/gid=6.
| F2 | Low | 2 | 6 | insufficient | - |
| F2 | Medium | 0 | 0 | insufficient | - |
| F2 | High | 184 | 1470 | 0.9684 [+0.8411, +1.1117] | 1.2547 |
- F2 universe: mean assets/date=6.75, mean max bets/gid=3.90, mean game-HHI=0.611 (p95=1.000), max bets/gid=6.

## 4. Policies A-D paired path results (N=2000, block=5, taker)

A = Independent fractional Kelly (FBQ-358 baseline). B = FBQ-358 Ledoit-Wolf linear MV-Kelly. C = Regime-switching tail governor (A on Low/Medium; train-fitted haircut on High concentrated gids). D = CVaR-95 per-game-capped Kelly (5% per-game soft cap + 15% slate cap). P(hit) = fraction of paths whose peak wealth reaches the target within the one-season horizon.

### F1 (D=189 dates; regimes={'Low': 0, 'Medium': 3, 'High': 186}; mean total fractions: A=0.1677, B=0.1657, C=0.1639, D=0.0940)

| B0 | Policy | median log-growth/day | mean log-growth/day | Sharpe (mean) | maxDD p95 | P(ruin) | P($10k) | P($100k) | P($1M) | median terminal $ |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | A | +0.02539 | +0.02338 | +3.541 | 0.9094 | 0.0485 | 0.0690 | 0.0010 | 0.0000 | 1213.77 |
| 10 | B | +0.02519 | +0.02324 | +3.542 | 0.9090 | 0.0485 | 0.0650 | 0.0005 | 0.0000 | 1168.17 |
| 10 | C | +0.02501 | +0.02303 | +3.558 | 0.9129 | 0.0490 | 0.0595 | 0.0000 | 0.0000 | 1129.39 |
| 10 | D | +0.01648 | +0.01482 | +3.205 | 0.8971 | 0.0485 | 0.0000 | 0.0000 | 0.0000 | 225.23 |
| 100 | A | +0.02612 | +0.02594 | +3.829 | 0.6480 | 0.0000 | 0.6270 | 0.0850 | 0.0015 | 13934.67 |
| 100 | B | +0.02593 | +0.02576 | +3.832 | 0.6445 | 0.0000 | 0.6160 | 0.0765 | 0.0010 | 13445.22 |
| 100 | C | +0.02570 | +0.02556 | +3.857 | 0.6374 | 0.0000 | 0.6060 | 0.0695 | 0.0005 | 12862.96 |
| 100 | D | +0.01497 | +0.01502 | +3.496 | 0.4805 | 0.0000 | 0.0235 | 0.0000 | 0.0000 | 1692.11 |
| 500 | A | +0.02634 | +0.02616 | +3.824 | 0.6548 | 0.0000 | 0.9425 | 0.4480 | 0.0320 | 72597.49 |
| 500 | B | +0.02616 | +0.02597 | +3.827 | 0.6545 | 0.0000 | 0.9405 | 0.4375 | 0.0300 | 70143.52 |
| 500 | C | +0.02595 | +0.02579 | +3.851 | 0.6464 | 0.0000 | 0.9410 | 0.4295 | 0.0265 | 67504.82 |
| 500 | D | +0.01538 | +0.01539 | +3.510 | 0.4936 | 0.0000 | 0.5055 | 0.0050 | 0.0000 | 9148.72 |

Paired diffs vs A (taker; negative maxDD/ruin diff = improvement):

| B0 | Cmp | Metric | Diff | 95% CI | p |
|---:|---|---|---:|---|---:|
| 10 | C_minus_A | growth_rate | -0.00035 | [-0.0004, -0.0003] | 0.001 |
| 10 | C_minus_A | median_growth | -0.00038 | [-0.0005, -0.0002] | 0.001 |
| 10 | C_minus_A | sharpe | +0.01752 | [+0.0145, +0.0207] | 0.001 |
| 10 | C_minus_A | maxdd_p95 | +0.00356 | [-0.0101, +0.0170] | 1 |
| 10 | C_minus_A | ruin | +0.00050 | [-0.0010, +0.0020] | 0.782 |
| 10 | C_minus_A | hit_100k | -0.00100 | [-0.0025, +0.0000] | 0.318 |
| 10 | D_minus_A | growth_rate | -0.00856 | [-0.0088, -0.0084] | 0.001 |
| 10 | D_minus_A | median_growth | -0.00891 | [-0.0093, -0.0085] | 0.001 |
| 10 | D_minus_A | sharpe | -0.33531 | [-0.3556, -0.3145] | 0.001 |
| 10 | D_minus_A | maxdd_p95 | -0.01227 | [-0.0309, +0.0171] | 0.878 |
| 10 | D_minus_A | ruin | +0.00000 | [-0.0015, +0.0015] | 1 |
| 10 | D_minus_A | hit_100k | -0.00100 | [-0.0025, +0.0000] | 0.228 |
| 100 | C_minus_A | growth_rate | -0.00038 | [-0.0004, -0.0004] | 0.001 |
| 100 | C_minus_A | median_growth | -0.00042 | [-0.0005, -0.0003] | 0.001 |
| 100 | C_minus_A | sharpe | +0.02742 | [+0.0265, +0.0283] | 0.001 |
| 100 | C_minus_A | maxdd_p95 | -0.01067 | [-0.0143, -0.0069] | 0.001 |
| 100 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100 | C_minus_A | hit_100k | -0.01550 | [-0.0210, -0.0105] | 0.001 |
| 100 | D_minus_A | growth_rate | -0.01092 | [-0.0111, -0.0107] | 0.001 |
| 100 | D_minus_A | median_growth | -0.01116 | [-0.0114, -0.0109] | 0.001 |
| 100 | D_minus_A | sharpe | -0.33382 | [-0.3540, -0.3140] | 0.001 |
| 100 | D_minus_A | maxdd_p95 | -0.16751 | [-0.1777, -0.1508] | 0.001 |
| 100 | D_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100 | D_minus_A | hit_100k | -0.08500 | [-0.0975, -0.0725] | 0.001 |
| 500 | C_minus_A | growth_rate | -0.00037 | [-0.0004, -0.0004] | 0.001 |
| 500 | C_minus_A | median_growth | -0.00038 | [-0.0004, -0.0003] | 0.001 |
| 500 | C_minus_A | sharpe | +0.02773 | [+0.0273, +0.0281] | 0.001 |
| 500 | C_minus_A | maxdd_p95 | -0.00842 | [-0.0116, -0.0077] | 0.001 |
| 500 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500 | C_minus_A | hit_100k | -0.01850 | [-0.0250, -0.0130] | 0.001 |
| 500 | D_minus_A | growth_rate | -0.01076 | [-0.0109, -0.0106] | 0.001 |
| 500 | D_minus_A | median_growth | -0.01096 | [-0.0112, -0.0107] | 0.001 |
| 500 | D_minus_A | sharpe | -0.31365 | [-0.3337, -0.2918] | 0.001 |
| 500 | D_minus_A | maxdd_p95 | -0.16115 | [-0.1725, -0.1450] | 0.001 |
| 500 | D_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500 | D_minus_A | hit_100k | -0.44300 | [-0.4645, -0.4205] | 0.001 |

### F2 (D=186 dates; regimes={'Low': 2, 'Medium': 0, 'High': 184}; mean total fractions: A=0.2535, B=0.2164, C=0.2469, D=0.0990)

| B0 | Policy | median log-growth/day | mean log-growth/day | Sharpe (mean) | maxDD p95 | P(ruin) | P($10k) | P($100k) | P($1M) | median terminal $ |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | A | +0.06460 | +0.06439 | +8.387 | 0.4618 | 0.0000 | 0.9990 | 0.9565 | 0.6220 | 1653286.91 |
| 10 | B | +0.06385 | +0.06365 | +8.393 | 0.4619 | 0.0000 | 0.9990 | 0.9520 | 0.5960 | 1438265.74 |
| 10 | C | +0.06319 | +0.06302 | +8.388 | 0.4559 | 0.0000 | 0.9990 | 0.9435 | 0.5715 | 1272578.07 |
| 10 | D | +0.02543 | +0.02556 | +6.873 | 0.4026 | 0.0000 | 0.0030 | 0.0000 | 0.0000 | 1132.53 |
| 100 | A | +0.06525 | +0.06515 | +8.417 | 0.4454 | 0.0000 | 1.0000 | 0.9990 | 0.9615 | 18667246.90 |
| 100 | B | +0.06446 | +0.06439 | +8.421 | 0.4419 | 0.0000 | 1.0000 | 0.9990 | 0.9565 | 16098755.72 |
| 100 | C | +0.06386 | +0.06375 | +8.419 | 0.4357 | 0.0000 | 1.0000 | 0.9985 | 0.9500 | 14397526.34 |
| 100 | D | +0.02414 | +0.02413 | +6.860 | 0.3168 | 0.0000 | 0.4585 | 0.0010 | 0.0000 | 8905.08 |
| 500 | A | +0.06549 | +0.06538 | +8.426 | 0.4482 | 0.0000 | 1.0000 | 1.0000 | 0.9970 | 97506734.13 |
| 500 | B | +0.06474 | +0.06462 | +8.431 | 0.4471 | 0.0000 | 1.0000 | 1.0000 | 0.9965 | 84871343.28 |
| 500 | C | +0.06414 | +0.06398 | +8.430 | 0.4388 | 0.0000 | 1.0000 | 1.0000 | 0.9965 | 75814577.93 |
| 500 | D | +0.02476 | +0.02477 | +6.929 | 0.3214 | 0.0000 | 0.9825 | 0.2095 | 0.0000 | 50029.00 |

Paired diffs vs A (taker; negative maxDD/ruin diff = improvement):

| B0 | Cmp | Metric | Diff | 95% CI | p |
|---:|---|---|---:|---|---:|
| 10 | C_minus_A | growth_rate | -0.00138 | [-0.0014, -0.0014] | 0.001 |
| 10 | C_minus_A | median_growth | -0.00141 | [-0.0015, -0.0013] | 0.001 |
| 10 | C_minus_A | sharpe | +0.00127 | [-0.0005, +0.0030] | 0.178 |
| 10 | C_minus_A | maxdd_p95 | -0.00588 | [-0.0129, -0.0014] | 0.022 |
| 10 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 10 | C_minus_A | hit_100k | -0.01300 | [-0.0185, -0.0080] | 0.001 |
| 10 | D_minus_A | growth_rate | -0.03883 | [-0.0391, -0.0385] | 0.001 |
| 10 | D_minus_A | median_growth | -0.03917 | [-0.0396, -0.0387] | 0.001 |
| 10 | D_minus_A | sharpe | -1.51335 | [-1.5453, -1.4820] | 0.001 |
| 10 | D_minus_A | maxdd_p95 | -0.05916 | [-0.0802, -0.0448] | 0.001 |
| 10 | D_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 10 | D_minus_A | hit_100k | -0.95650 | [-0.9655, -0.9475] | 0.001 |
| 100 | C_minus_A | growth_rate | -0.00140 | [-0.0014, -0.0014] | 0.001 |
| 100 | C_minus_A | median_growth | -0.00140 | [-0.0015, -0.0013] | 0.001 |
| 100 | C_minus_A | sharpe | +0.00235 | [+0.0016, +0.0031] | 0.001 |
| 100 | C_minus_A | maxdd_p95 | -0.00963 | [-0.0115, -0.0076] | 0.001 |
| 100 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100 | C_minus_A | hit_100k | -0.00050 | [-0.0015, +0.0000] | 0.718 |
| 100 | D_minus_A | growth_rate | -0.04102 | [-0.0413, -0.0407] | 0.001 |
| 100 | D_minus_A | median_growth | -0.04112 | [-0.0416, -0.0407] | 0.001 |
| 100 | D_minus_A | sharpe | -1.55627 | [-1.5824, -1.5264] | 0.001 |
| 100 | D_minus_A | maxdd_p95 | -0.12857 | [-0.1374, -0.1185] | 0.001 |
| 100 | D_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 100 | D_minus_A | hit_100k | -0.99800 | [-0.9995, -0.9960] | 0.001 |
| 500 | C_minus_A | growth_rate | -0.00140 | [-0.0014, -0.0014] | 0.001 |
| 500 | C_minus_A | median_growth | -0.00135 | [-0.0015, -0.0013] | 0.001 |
| 500 | C_minus_A | sharpe | +0.00320 | [+0.0027, +0.0037] | 0.001 |
| 500 | C_minus_A | maxdd_p95 | -0.00938 | [-0.0112, -0.0079] | 0.001 |
| 500 | C_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500 | C_minus_A | hit_100k | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500 | D_minus_A | growth_rate | -0.04061 | [-0.0409, -0.0403] | 0.001 |
| 500 | D_minus_A | median_growth | -0.04073 | [-0.0413, -0.0404] | 0.001 |
| 500 | D_minus_A | sharpe | -1.49768 | [-1.5265, -1.4699] | 0.001 |
| 500 | D_minus_A | maxdd_p95 | -0.12675 | [-0.1349, -0.1150] | 0.001 |
| 500 | D_minus_A | ruin | +0.00000 | [+0.0000, +0.0000] | 1 |
| 500 | D_minus_A | hit_100k | -0.79050 | [-0.8090, -0.7735] | 0.001 |

F3 Dec-2026 zero-refit forward sanity: status=ok.
- rows=7609 (pre-spread 7671, post |ask-fair|<=0.05 7671), dates=13, sports={'NBA': 7168, 'NHL': 441}, range=['2026-12-01', '2026-12-16'], pairs=15985; F3 uses Dec-2026 forward legs (NBA/NHL only; no NFL; no `actual` column so binary co-miss only), |ask-fair|<=0.05 spread proxy, non-live consensus rows, hit in {0,1} only (no DNP rows present). Descriptive sanity; no model refit.
  - pooled: emp miss-lift=1.0879 [+0.9337, +1.2945] p=0.272 (n_pairs=15985)
  - NBA: emp miss-lift=1.0426 [+0.9041, +1.2466] p=0.578 (n_pairs=13466)
  - NHL: emp miss-lift=1.3585 [+0.9636, +1.7091] p=0.062 (n_pairs=2519)

## 5. Multiplicity and gates
- Full-family tests=192, BH q<=0.05=145, Holm p<=0.05=0, min BH q=0.001412, min Holm p=0.192.
- Gate detail: {'C': {'10': {'fold_pass': {'F1': False, 'F2': False}, 'fold_main_sharpe_and_dd': {'F1': False, 'F2': False}, 'fold_alt_median_growth_equal_dd': {'F1': False, 'F2': False}, 'pass_both_folds': False}, '100': {'fold_pass': {'F1': True, 'F2': True}, 'fold_main_sharpe_and_dd': {'F1': True, 'F2': True}, 'fold_alt_median_growth_equal_dd': {'F1': False, 'F2': False}, 'pass_both_folds': True}, '500': {'fold_pass': {'F1': True, 'F2': True}, 'fold_main_sharpe_and_dd': {'F1': True, 'F2': True}, 'fold_alt_median_growth_equal_dd': {'F1': False, 'F2': False}, 'pass_both_folds': True}}, 'D': {'10': {'fold_pass': {'F1': False, 'F2': False}, 'fold_main_sharpe_and_dd': {'F1': False, 'F2': False}, 'fold_alt_median_growth_equal_dd': {'F1': False, 'F2': False}, 'pass_both_folds': False}, '100': {'fold_pass': {'F1': False, 'F2': False}, 'fold_main_sharpe_and_dd': {'F1': False, 'F2': False}, 'fold_alt_median_growth_equal_dd': {'F1': False, 'F2': False}, 'pass_both_folds': False}, '500': {'fold_pass': {'F1': False, 'F2': False}, 'fold_main_sharpe_and_dd': {'F1': False, 'F2': False}, 'fold_alt_median_growth_equal_dd': {'F1': False, 'F2': False}, 'pass_both_folds': False}}}
- **EDGE=True, DEPLOYABLE_FIX=True** — Policy C or D beats Policy A at a common B0 in BOTH F1 and F2 on BOTH Sharpe (paired diff CI>0, BH q<=0.05) AND 95th-pct max drawdown (paired p95 diff CI<0, BH q<=0.05); OR median log-growth diff (CI>0, BH q<=0.05) with Sharpe point>0 and p95 maxDD point<=0 (equal-drawdown alternative), both folds.

## 6. Limitations & safety
- Universe deviation from FBQ-358 (documented, necessary): top-3 per stream/date instead of top-1, because top-1 caps bets/gid at 4 and makes the >=6 regime vacuous. Streams, fees, folds, sizing formulas identical.
- Regime prevalence caveat: on this top-3 universe ~98% of dates classify High (mean game-HHI ~0.61; top-score tickets cluster on 1-2 gids), so the Policy-C switch is effectively always-on and Low/Medium ticket-tail strata are mostly insufficient. The gate therefore does not isolate a pure switching effect vs a global ~2.5% haircut; no always-on ablation was run.
- Gate-magnitude caveat: Policy-C Sharpe gains are tiny in absolute terms (+0.002..+0.028) with a material growth cost (median terminal wealth -8% F1 / -23% F2 at B0=100 vs A). Paired-path CIs treat the 2000 bootstrap paths as the sampling unit (FBQ-358 precedent), so very small systematic stake-scaling effects attain BH significance; the DEPLOYABLE_FIX label follows the pre-registered mechanical gate, not an economic-magnitude judgment.
- Train tail fits use deduped-leg within-gid pairs with signed line-distance success scores (available for all sports; f_mean/f_sd exist only for NBA). Ticket-level OOS tail lifts are descriptive (test outcomes), never used for fitting haircuts.
- Policy-C haircut is a pre-registered scalar function of train pooled emp-lift (LW-shrunk toward 1) and pooled Clayton lambda_L; it is not a full copula-optimized allocator.
- Policy D operationalizes CVaR-95 as a per-game 5% drawdown cap + 15% slate cap (soft scaling), not scenario-optimized CVaR (cf. FBQ-229).
- P(hit $1M) is within one test-season horizon (~189 bootstrap days); longer-horizon compounding toward $1M is not simulated.
- Policy-B correlations are loaded from the FBQ-358 derived JSON (train-fitted there) rather than refit here; identical values by construction.
- F3 forward legs have no `actual`/spread fields: binary co-miss lift with |ask-fair|<=0.05 proxy filter, NBA/NHL only, zero refit.
- Read-only inputs only; odds_hist.db opened only via mode=ro URI inside FBQ-336 S1 rebuild; no bets/APIs/secrets/live processes; no git push.

Artifacts: `fbq378_regime_switching_tail_dependence_cvar_kelly_governance.py`, `.json`, `.md`.
