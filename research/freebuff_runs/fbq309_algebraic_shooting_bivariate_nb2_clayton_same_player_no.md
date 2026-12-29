# FBQ-309 — Algebraic Shooting Bivariate-NB2 & Clayton Copula (Same-Player NO)

Generated: 2026-12-23T07:07:22-0800

## Verdict

**DEPLOYABLE FIX** (edge=False, deployable_fix=True)

## Interpretation Note

- DEPLOYABLE FIX cells below are M1/M2 joint-probability improvements over M0 (logloss/brier, both folds, BH+Holm q<=0.05) but effect sizes are tiny (dLL ~ -0.0001 to -0.0019) and there is **no positive-ROI edge** (no selection under M0/M1/M2 at H=0.7705 with market-pu ask proxy; M3 selects many tickets but has worse logloss/brier and negative/unstable ROI). Overall: **NO EDGE** for pricing/ROI; limited copula calibration fix only.

## Design

- Universe: same-player K=2 (pts+tpm, pts+reb, pts+ast) and K=3 (pts+reb+tpm, pts+ast+tpm) NO bundles.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. Zero gid overlap asserted. Nov 28-29 excluded.
- Models: M0 independent product of market NO marginals (pu), M1 Gaussian copula, M2 Clayton lower-tail copula, M3 Algebraic Shooting-Factor Latent-Gamma NB2 (PTS=3*TPM+Non3PTS with shared latent minutes/efficiency Gamma factor).
- M3 fit per fold on train only (method-of-moments + latent variance from co-dispersion). Copulas fit on train marginals (Kendall tau).
- Metrics: joint log-loss, Brier, ECE, calibration slope, mean p. Paired date/gid-clustered bootstrap CIs (B=1000). BH+Holm across full family (all folds x bundles x models x {logloss,brier}).
- ROI: exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, H=0.7705 haircut; selection when model_p > ask/h + fee, ask proxy=market marginal product (pu).
- No DB opened. No secrets. No live APIs/bets.

## Results (vs M0 baseline)

| fold | bundle | K | model | n_test | hit | M0 LL | M LL | dLL [date CI] [gid CI] | M0 Brier | M Brier | dBrier [dCI] [gCI] | LL BH q | Br BH q | ROI M0 | ROI M | dROI |
|---|---|---:|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|---:|
| F1 | pts+tpm | 2 | M1_gaussian | 5842 | 0.404 | 0.6958 | 0.6969 | +0.0011 [+0.0009,+0.0012] [+0.0009,+0.0012] | 0.2497 | 0.2501 | +0.0004 [+0.0004,+0.0005] [+0.0004,+0.0005] | +1.0000 | +1.0000 | NA | NA | NA |
| F1 | pts+tpm | 2 | M2_clayton | 5842 | 0.404 | 0.6958 | 0.6957 | -0.0001 [-0.0001,-0.0001] [-0.0001,-0.0001] | 0.2497 | 0.2497 | -0.0000 [-0.0001,-0.0000] [-0.0001,-0.0000] | +0.0027 | +0.0027 | NA | NA | NA |
| F1 | pts+tpm | 2 | M3_shooting_nb2 | 5842 | 0.404 | 0.6958 | 0.7947 | +0.0989 [+0.0857,+0.1129] [+0.0851,+0.1118] | 0.2497 | 0.2846 | +0.0349 [+0.0296,+0.0406] [+0.0293,+0.0402] | +1.0000 | +1.0000 | NA | +0.92% | NA |
| F1 | pts+reb | 2 | M1_gaussian | 6377 | 0.302 | 0.6113 | 0.6112 | -0.0002 [-0.0003,-0.0000] [-0.0002,-0.0000] | 0.2103 | 0.2102 | -0.0001 [-0.0001,-0.0000] [-0.0001,-0.0000] | +0.0103 | +0.0103 | NA | NA | NA |
| F1 | pts+reb | 2 | M2_clayton | 6377 | 0.302 | 0.6113 | 0.6112 | -0.0001 [-0.0002,-0.0000] [-0.0002,-0.0001] | 0.2103 | 0.2102 | -0.0001 [-0.0001,-0.0000] [-0.0001,-0.0000] | +0.0103 | +0.0103 | NA | NA | NA |
| F1 | pts+reb | 2 | M3_shooting_nb2 | 6377 | 0.302 | 0.6113 | 0.7399 | +0.1286 [+0.1151,+0.1436] [+0.1122,+0.1430] | 0.2103 | 0.2510 | +0.0408 [+0.0359,+0.0459] [+0.0353,+0.0457] | +1.0000 | +1.0000 | NA | -24.28% | NA |
| F1 | pts+ast | 2 | M1_gaussian | 6227 | 0.283 | 0.5920 | 0.5920 | +0.0000 [-0.0000,+0.0001] [-0.0000,+0.0001] | 0.2014 | 0.2014 | +0.0000 [-0.0000,+0.0000] [-0.0000,+0.0000] | +1.0000 | +1.0000 | NA | NA | NA |
| F1 | pts+ast | 2 | M2_clayton | 6227 | 0.283 | 0.5920 | 0.5920 | +0.0000 [-0.0000,+0.0001] [-0.0000,+0.0001] | 0.2014 | 0.2014 | +0.0000 [-0.0000,+0.0000] [-0.0000,+0.0000] | +1.0000 | +1.0000 | NA | NA | NA |
| F1 | pts+ast | 2 | M3_shooting_nb2 | 6227 | 0.283 | 0.5920 | 0.7603 | +0.1684 [+0.1517,+0.1852] [+0.1514,+0.1853] | 0.2014 | 0.2576 | +0.0562 [+0.0504,+0.0621] [+0.0505,+0.0621] | +1.0000 | +1.0000 | NA | -31.03% | NA |
| F1 | pts+reb+tpm | 3 | M1_gaussian | 5777 | 0.235 | 0.5616 | 0.5614 | -0.0002 [-0.0002,-0.0002] [-0.0002,-0.0002] | 0.1843 | 0.1843 | -0.0000 [-0.0001,-0.0000] [-0.0001,-0.0000] | +0.0027 | +0.0027 | NA | NA | NA |
| F1 | pts+reb+tpm | 3 | M2_clayton | 5777 | 0.235 | 0.5616 | 0.5606 | -0.0009 [-0.0011,-0.0008] [-0.0011,-0.0008] | 0.1843 | 0.1841 | -0.0002 [-0.0003,-0.0002] [-0.0003,-0.0002] | +0.0027 | +0.0027 | NA | NA | NA |
| F1 | pts+reb+tpm | 3 | M3_shooting_nb2 | 5777 | 0.235 | 0.5616 | 0.6335 | +0.0719 [+0.0602,+0.0841] [+0.0599,+0.0836] | 0.1843 | 0.2043 | +0.0200 [+0.0162,+0.0238] [+0.0160,+0.0238] | +1.0000 | +1.0000 | NA | +2.07% | NA |
| F1 | pts+ast+tpm | 3 | M1_gaussian | 5682 | 0.225 | 0.5423 | 0.5409 | -0.0013 [-0.0015,-0.0011] [-0.0016,-0.0011] | 0.1767 | 0.1763 | -0.0004 [-0.0004,-0.0003] [-0.0004,-0.0003] | +0.0027 | +0.0027 | NA | NA | NA |
| F1 | pts+ast+tpm | 3 | M2_clayton | 5682 | 0.225 | 0.5423 | 0.5409 | -0.0013 [-0.0016,-0.0011] [-0.0016,-0.0011] | 0.1767 | 0.1763 | -0.0004 [-0.0004,-0.0003] [-0.0004,-0.0003] | +0.0027 | +0.0027 | NA | NA | NA |
| F1 | pts+ast+tpm | 3 | M3_shooting_nb2 | 5682 | 0.225 | 0.5423 | 0.6596 | +0.1174 [+0.1024,+0.1313] [+0.1029,+0.1317] | 0.1767 | 0.2126 | +0.0359 [+0.0312,+0.0406] [+0.0311,+0.0404] | +1.0000 | +1.0000 | NA | -4.65% | NA |
| F2 | pts+tpm | 2 | M1_gaussian | 5476 | 0.407 | 0.6995 | 0.6985 | -0.0010 [-0.0011,-0.0009] [-0.0011,-0.0009] | 0.2514 | 0.2510 | -0.0004 [-0.0005,-0.0004] [-0.0005,-0.0004] | +0.0027 | +0.0027 | NA | NA | NA |
| F2 | pts+tpm | 2 | M2_clayton | 5476 | 0.407 | 0.6995 | 0.6986 | -0.0009 [-0.0010,-0.0008] [-0.0010,-0.0008] | 0.2514 | 0.2510 | -0.0004 [-0.0004,-0.0003] [-0.0004,-0.0003] | +0.0027 | +0.0027 | NA | NA | NA |
| F2 | pts+tpm | 2 | M3_shooting_nb2 | 5476 | 0.407 | 0.6995 | 0.7863 | +0.0868 [+0.0721,+0.1011] [+0.0715,+0.1000] | 0.2514 | 0.2826 | +0.0312 [+0.0255,+0.0370] [+0.0249,+0.0367] | +1.0000 | +1.0000 | NA | -2.04% | NA |
| F2 | pts+reb | 2 | M1_gaussian | 6117 | 0.305 | 0.6127 | 0.6123 | -0.0003 [-0.0006,-0.0001] [-0.0006,-0.0001] | 0.2110 | 0.2108 | -0.0001 [-0.0002,-0.0000] [-0.0003,-0.0000] | +0.0103 | +0.0103 | NA | NA | NA |
| F2 | pts+reb | 2 | M2_clayton | 6117 | 0.305 | 0.6127 | 0.6124 | -0.0003 [-0.0005,-0.0001] [-0.0006,-0.0001] | 0.2110 | 0.2108 | -0.0001 [-0.0002,-0.0000] [-0.0002,-0.0000] | +0.0140 | +0.0103 | NA | NA | NA |
| F2 | pts+reb | 2 | M3_shooting_nb2 | 6117 | 0.305 | 0.6127 | 0.7409 | +0.1282 [+0.1142,+0.1428] [+0.1143,+0.1431] | 0.2110 | 0.2542 | +0.0432 [+0.0385,+0.0486] [+0.0383,+0.0482] | +1.0000 | +1.0000 | NA | -26.96% | NA |
| F2 | pts+ast | 2 | M1_gaussian | 5634 | 0.288 | 0.5958 | 0.5958 | +0.0000 [-0.0000,+0.0000] [-0.0000,+0.0000] | 0.2032 | 0.2032 | +0.0000 [-0.0000,+0.0000] [-0.0000,+0.0000] | +1.0000 | +1.0000 | NA | NA | NA |
| F2 | pts+ast | 2 | M2_clayton | 5634 | 0.288 | 0.5958 | 0.5958 | +0.0000 [-0.0000,+0.0000] [-0.0000,+0.0000] | 0.2032 | 0.2032 | +0.0000 [-0.0000,+0.0000] [-0.0000,+0.0000] | +1.0000 | +1.0000 | NA | NA | NA |
| F2 | pts+ast | 2 | M3_shooting_nb2 | 5634 | 0.288 | 0.5958 | 0.7520 | +0.1563 [+0.1412,+0.1701] [+0.1419,+0.1710] | 0.2032 | 0.2601 | +0.0569 [+0.0514,+0.0623] [+0.0512,+0.0626] | +1.0000 | +1.0000 | NA | -32.03% | NA |
| F2 | pts+reb+tpm | 3 | M1_gaussian | 5400 | 0.243 | 0.5737 | 0.5718 | -0.0019 [-0.0021,-0.0016] [-0.0021,-0.0016] | 0.1894 | 0.1889 | -0.0005 [-0.0005,-0.0004] [-0.0006,-0.0004] | +0.0027 | +0.0027 | NA | NA | NA |
| F2 | pts+reb+tpm | 3 | M2_clayton | 5400 | 0.243 | 0.5737 | 0.5720 | -0.0017 [-0.0019,-0.0015] [-0.0019,-0.0015] | 0.1894 | 0.1889 | -0.0004 [-0.0005,-0.0004] [-0.0005,-0.0004] | +0.0027 | +0.0027 | NA | NA | NA |
| F2 | pts+reb+tpm | 3 | M3_shooting_nb2 | 5400 | 0.243 | 0.5737 | 0.6393 | +0.0656 [+0.0524,+0.0788] [+0.0533,+0.0780] | 0.1894 | 0.2078 | +0.0184 [+0.0145,+0.0223] [+0.0144,+0.0224] | +1.0000 | +1.0000 | NA | +1.80% | NA |
| F2 | pts+ast+tpm | 3 | M1_gaussian | 5112 | 0.232 | 0.5559 | 0.5553 | -0.0005 [-0.0006,-0.0005] [-0.0006,-0.0005] | 0.1820 | 0.1819 | -0.0001 [-0.0002,-0.0001] [-0.0002,-0.0001] | +0.0027 | +0.0027 | NA | NA | NA |
| F2 | pts+ast+tpm | 3 | M2_clayton | 5112 | 0.232 | 0.5559 | 0.5552 | -0.0007 [-0.0008,-0.0006] [-0.0008,-0.0006] | 0.1820 | 0.1819 | -0.0002 [-0.0002,-0.0002] [-0.0002,-0.0002] | +0.0027 | +0.0027 | NA | NA | NA |
| F2 | pts+ast+tpm | 3 | M3_shooting_nb2 | 5112 | 0.232 | 0.5559 | 0.6504 | +0.0946 [+0.0795,+0.1092] [+0.0797,+0.1094] | 0.1820 | 0.2126 | +0.0305 [+0.0255,+0.0353] [+0.0259,+0.0355] | +1.0000 | +1.0000 | NA | -2.46% | NA |

## Gates

- pts+tpm|M1_gaussian: EDGE=False DEPLOYABLE=False F1_dLL=0.0010526712587618503 F2_dLL=-0.0010117894256143067 F1_roi=None F2_roi=None F1_LL_q=1.0 F2_LL_q=0.0027245481790936334
- pts+tpm|M2_clayton: EDGE=False DEPLOYABLE=True F1_dLL=-0.00011433573084329574 F2_dLL=-0.0009143688320666365 F1_roi=None F2_roi=None F1_LL_q=0.0027245481790936334 F2_LL_q=0.0027245481790936334
- pts+tpm|M3_shooting_nb2: EDGE=False DEPLOYABLE=False F1_dLL=0.09889383436536969 F2_dLL=0.08680517061192783 F1_roi=0.0091732925352445 F2_roi=-0.020417953659811208 F1_LL_q=1.0 F2_LL_q=1.0
- pts+reb|M1_gaussian: EDGE=False DEPLOYABLE=True F1_dLL=-0.00015011052907309974 F2_dLL=-0.00033811394582106136 F1_roi=None F2_roi=None F1_LL_q=0.010334493093113782 F2_LL_q=0.010334493093113782
- pts+reb|M2_clayton: EDGE=False DEPLOYABLE=True F1_dLL=-0.00013822294126109025 F2_dLL=-0.00030731917277926346 F1_roi=None F2_roi=None F1_LL_q=0.010334493093113782 F2_LL_q=0.013986013986013986
- pts+reb|M3_shooting_nb2: EDGE=False DEPLOYABLE=False F1_dLL=0.12855950242084502 F2_dLL=0.12819056482690905 F1_roi=-0.24282864855120348 F2_roi=-0.26960530327529936 F1_LL_q=1.0 F2_LL_q=1.0
- pts+ast|M1_gaussian: EDGE=False DEPLOYABLE=False F1_dLL=3.70587649954901e-05 F2_dLL=6.153966225497243e-13 F1_roi=None F2_roi=None F1_LL_q=1.0 F2_LL_q=1.0
- pts+ast|M2_clayton: EDGE=False DEPLOYABLE=False F1_dLL=3.238091530377574e-05 F2_dLL=4.54767186464089e-07 F1_roi=None F2_roi=None F1_LL_q=1.0 F2_LL_q=1.0
- pts+ast|M3_shooting_nb2: EDGE=False DEPLOYABLE=False F1_dLL=0.16837048683890699 F2_dLL=0.15625461545628083 F1_roi=-0.31030652446440127 F2_roi=-0.32025868593127854 F1_LL_q=1.0 F2_LL_q=1.0
- pts+reb+tpm|M1_gaussian: EDGE=False DEPLOYABLE=True F1_dLL=-0.00019334361848799553 F2_dLL=-0.0018575638290222463 F1_roi=None F2_roi=None F1_LL_q=0.0027245481790936334 F2_LL_q=0.0027245481790936334
- pts+reb+tpm|M2_clayton: EDGE=False DEPLOYABLE=True F1_dLL=-0.0009476948013741326 F2_dLL=-0.0016830644404558504 F1_roi=None F2_roi=None F1_LL_q=0.0027245481790936334 F2_LL_q=0.0027245481790936334
- pts+reb+tpm|M3_shooting_nb2: EDGE=False DEPLOYABLE=False F1_dLL=0.07190378255846808 F2_dLL=0.06560261596056571 F1_roi=0.020713735571190283 F2_roi=0.018034648979855024 F1_LL_q=1.0 F2_LL_q=1.0
- pts+ast+tpm|M1_gaussian: EDGE=False DEPLOYABLE=True F1_dLL=-0.0013342413740170533 F2_dLL=-0.0005452023057069821 F1_roi=None F2_roi=None F1_LL_q=0.0027245481790936334 F2_LL_q=0.0027245481790936334
- pts+ast+tpm|M2_clayton: EDGE=False DEPLOYABLE=True F1_dLL=-0.0013398515202643901 F2_dLL=-0.0007102947728790943 F1_roi=None F2_roi=None F1_LL_q=0.0027245481790936334 F2_LL_q=0.0027245481790936334
- pts+ast+tpm|M3_shooting_nb2: EDGE=False DEPLOYABLE=False F1_dLL=0.1173537770416192 F2_dLL=0.09455205063351546 F1_roi=-0.04647036873430445 F2_roi=-0.02462485462324413 F1_LL_q=1.0 F2_LL_q=1.0

## F3 Zero-Refit Sanity (Dec 2026 forward legs)

- player-games: 860
- pts+tpm: n=610 hit=0.833 M0_LL=0.4455 M1_dLL=+0.0002 M2_dLL=-0.0000 M3_dLL=+0.0576 M0_ROI=None M3_ROI=-0.2717501782192739
- pts+reb: n=663 hit=0.754 M0_LL=0.5371 M1_dLL=-0.0000 M2_dLL=+0.0000 M3_dLL=+0.0895 M0_ROI=None M3_ROI=-0.26389979440333533
- pts+ast: n=570 hit=0.768 M0_LL=0.5341 M1_dLL=-0.0000 M2_dLL=-0.0000 M3_dLL=+0.0944 M0_ROI=None M3_ROI=-0.06282722983138198
- pts+reb+tpm: n=563 hit=0.726 M0_LL=0.5736 M1_dLL=-0.0000 M2_dLL=-0.0000 M3_dLL=+0.0679 M0_ROI=None M3_ROI=-0.27542569061885697
- pts+ast+tpm: n=516 hit=0.731 M0_LL=0.5855 M1_dLL=+0.0001 M2_dLL=-0.0001 M3_dLL=+0.0725 M0_ROI=None M3_ROI=-0.12885664609436345

## Limitations

- M3 uses method-of-moments + latent variance proxy (co-dispersion), not full MLE; Gamma factor is a coarse shared-minutes/efficiency proxy.
- Copula families (Gaussian/Clayton) fit by Kendall-tau inversion on market-marginal uniforms, not full joint MLE.
- ROI uses market marginal product (pu) as ask/cost proxy with H=0.7705 haircut; no empirical same-player combo fill data. Forward F3 has no realized-minutes/algebraic actuals join (uses fair/ask/hit only) so M3 there is fit on historical actuals but scored on forward leg outcomes — zero-refit sanity only.
- Small/medium bundle counts for some K=3 cells; CIs may be wide.
- No live trading, no secrets, no DB writes.
