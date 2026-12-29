# FBQ-409 — CoS-065 Addendum (t2702u): Active-Scorer NO-to-YES Alt-Rung Flip (YES F_no_bust20 + R4) vs Higher NO Tail (N+1/N+2)

**Date:** 2026-12-23 · **Verdict:** **DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True) · **F3 dates:** 16 (NBA 15, NHL 14)

**Scope of verdict:** NBA (primary gate); NHL historical F1/F2 is not estimable (no active 80–94c NO rungs) and F3 NHL has zero `YES_ALT_BOTH` candidates. See limitations.

## 1. Verdict and gate results

Hypothesis: replacing active rotation scorers'/shooters' 80–94c NO rungs with lowered YES alt rungs in 80–96c gated by `YES F_no_bust20` + `YES R4_OVERDISP_CUSHION` (`YES_ALT_BOTH`) beats both the original NO rung (`NO_ORIG`) and pushed-up NO rungs (`NO_N1`, `NO_N2`) on bust rate, OOS Brier/log-loss vs B1, and F3 real-ask taker / shadow maker ROI.

| Gate criterion | NBA | NHL |
|---|---|---|
| YES_ALT_BOTH cuts bust vs NO_ORIG in F1&F2 (both clusters, q≤0.05) | ✅ | ❌ |
| YES_ALT_BOTH cuts bust vs NO_N1 in F1&F2 (both clusters) | ✅ | ❌ |
| YES_ALT_BOTH cuts bust vs NO_N2 in F1&F2 (both clusters) | ❌ | ❌ |
| YES_ALT_BOTH cuts >=90c bust vs NO_ORIG in F1&F2 | ✅ | ❌ |
| Paired Brier: YES_ALT_BOTH better than NO_ORIG F1&F2 | ✅ | ❌ |
| Paired log-loss: YES_ALT_BOTH better than NO_ORIG F1&F2 | ✅ | ❌ |
| Paired Brier: YES_ALT_BOTH better than NO_N1 F1&F2 | ✅ | ❌ |
| Paired log-loss: YES_ALT_BOTH better than NO_N1 F1&F2 | ✅ | ❌ |
| Paired Brier: YES_ALT_BOTH better than NO_N2 F1&F2 | ❌ | ❌ |
| Paired log-loss: YES_ALT_BOTH better than NO_N2 F1&F2 | ❌ | ❌ |
| YES_ALT_BOTH beats B1 Brier F1&F2 | ✅ | ❌ |
| YES_ALT_BOTH beats B1 log-loss F1&F2 | ✅ | ❌ |
| F3 real-ask taker net ROI positive (q≤0.05) | ❌ | ❌ |
| F3 fill-conditional shadow maker ROI positive (n_fill≥20, q≤0.05) | ❌ | ❌ |

**Why not EDGE:**
- `YES_ALT_BOTH` does **not** beat `NO_N2` on bust rate: F1 paired dBust -0.38pp [-1.62, +0.77]pp (null); F2 **+1.72pp** [+0.63, +2.78]pp (worse). It fails paired Brier/log-loss vs `NO_N2` in F2 (+0.01512 Brier; +0.04756 log-loss; alt worse), and F1 CIs include 0.
- F3 real-ask taker ROI for `YES_ALT_BOTH`: ceil ROI **3.50%** [-0.41, +6.66]pp (q=0.0800), date cluster [-1.97, +7.40]pp (q=0.1688); exact-fee ROI 4.00%. It does not clear a positive-significant real-ask bar.
- Shadow maker `YES_ALT_BOTH` is too thin to gate: T-60m posted 16 shadows / 2–4 fills; T-30m posted 20 / 3–5 fills; no cell reaches n_fill≥20, so it is not in the formal family and the gate is false. Shadow has only **10 nights** (flag `too_short=True`).

**Why DEPLOYABLE FIX (NBA):**
- Cuts >=80c bust vs `NO_ORIG`: F1 -9.88pp [-11.43, -8.39]pp (q=0.0027), F2 -7.72pp [-9.29, -6.29]pp (q=0.0027).
- Cuts >=90c bust vs `NO_ORIG`: F1 -11.05pp [-15.20, -6.99]pp (q=0.0027), F2 -5.32pp [-8.79, -1.96]pp (q=0.0065).
- Beats B1 tail Brier/log-loss in F1&F2: F1 dBrier vs B1 +0.00150 [+0.00093, +0.00205] (q=0.0027), dLL +0.00938 [+0.00641, +0.01233] (q=0.0027); F2 dBrier +0.00153 [+0.00088, +0.00221] (q=0.0027), dLL +0.00953 [+0.00559, +0.01342] (q=0.0027). Positive dBrier/dLL = B1 loss minus p_cal loss; positive = p_cal better than B1.
- Also beats `NO_N1` on bust and paired Brier/log-loss in both folds (F1 dBust -3.54pp; F2 -1.70pp).
- F3 confirmed: `YES_ALT_BOTH` bust 5.09% vs NO_ORIG 13.51%; paired bust diff -9.26pp [-15.14, -3.62]pp; paired ROI diff vs NO_ORIG +7.09pp [+0.37, +13.45]pp (q=0.0387) (paired comparison only; absolute arm ROI CI crosses 0).

## 2. Data, splits, and coverage

- **Historical (F1/F2):** `fs_parlay_legs.parquet` joined to `fs_nba_base.parquet` / `fs_nhl_dataset.parquet` with causal prior stats (last-30 played games, ddof=1) and exact `7cba1bb9f` `F_no_bust20` (`prior_n>=10 & ever_busted_20==0`, last up-to-20 paid games) and `R4_OVERDISP_CUSHION` (`(prior_mean−line)/max(prior_sd,0.5) >= 1.2` & `prior_min_mean >= 24` NBA / `>= 15` NHL). Alt-rung rows in `translated_main_fair` are zero-vig (`fair==ask`) and are used for **band selection and B1 proxy score comparisons only — no ROI claim**. F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26; `gid` overlap F1/F2 = 0; Nov 28-29 excluded.
- **Historical coverage:** NBA 770,828 legs / 1,284 games / 472 dates (seasons {'2023-24': 247704, '2024-25': 267500, '2025-26': 255624}), active prior_min≥24: 509,515; pid match 100.0%. NHL 20,102 legs / 290 games / 288 dates, active TOI≥15m: 16,566; pid match 93.0%. NHL matched 80–94c NO legs: F1 n=1, F2 n=0 — not estimable.
- **F3 Dec-2026 real Kalshi (F3):** 460 quote_time_log snapshots; settled binary results.jsonl joined by ET `slate_date` (America/New_York), scalar/void_scalar dropped 316, DNP dropped 0; 27,394 primary settled valid leg-sides, 188 games, **16 dates** (2026-12-03..2026-12-22). NBA 23,150 legs/15 dates/89 games/active 17,620, box-covered 23,150; NHL 4,244 legs/14 dates/99 games/active 3,576, box-covered 3,264 (pid matched 4,154).
- **Arm definitions:** `NO_ORIG` = active player-game-stat NO leg in 80–94c closest to 87c (historical uses fair; F3 uses real ask), one per player-game-stat. `YES_ALT_*` = lowered YES threshold (`thr_yes < thr_no`) in 80–96c, closest lowered threshold then price to 0.90; `BASE`=ungated, `F`=`F_no_bust20`, `R4`=`R4_OVERDISP_CUSHION`, `BOTH`=both gates. `NO_N1`/`NO_N2` = exact higher NO thresholds N+1/N+2 for the same player-game-stat; `NEXT_NO` = sensitivity next posted higher NO threshold (equals N+1 in historical).
- **Probability calibration:** prior-fold logistic regression per sport/side on active legs, features `[logit(b1), z_signed, prior_sd_c, prior_min_c, prior_n_s, line, fnb20_f, cushion_f, stat dummies]`; F1 fit 2023-24, F2 fit 2023-24..2024-25, F3 fit 2023-24..2025-26. 12/12 models fit. No raw uncalibrated model_p is used in any score or gate.

## 3. Historical OOS F1/F2 — NBA

### F1 test = 2024-25 NBA

| Arm | n | games/days | hit | bust | >=90c bust (n) | mean fair/ask | mean p_cal | realized−fair* | dBrier vs B1 (B1−p_cal; + = better) | dLogLoss vs B1 (+ = better) | ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NO_ORIG | 15,881 | 435/161 | 85.76% | 14.24% | 10.87% (3,099) | 87.25% | 85.28% | -1.50% | +0.00042 [+0.00013, +0.00075] | +0.00206 [+0.00066, +0.00348] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_BASE | 12,252 | 435/161 | 85.72% | 14.28% | 8.77% (1,300) | 85.01% | 86.21% | 0.72% | +0.00068 [+0.00041, +0.00091] | +0.00276 [+0.00166, +0.00387] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_F | 3,234 | 434/160 | 94.28% | 5.72% | 3.43% (2,067) | 90.75% | 93.31% | 3.53% | +0.00135 [+0.00073, +0.00195] | +0.00840 [+0.00545, +0.01160] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_R4 | 7,551 | 434/161 | 91.37% | 8.63% | 5.52% (3,406) | 88.99% | 90.90% | 2.38% | +0.00088 [+0.00056, +0.00124] | +0.00440 [+0.00272, +0.00598] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_BOTH | 3,106 | 432/160 | 94.88% | 5.12% | 3.26% (2,086) | 91.05% | 93.59% | 3.83% | +0.00150 [+0.00093, +0.00205] | +0.00938 [+0.00641, +0.01233] | n/a (synthetic fair; no ROI claim) |
| NO_N1 | 14,150 | 435/161 | 92.16% | 7.84% | 7.43% (13,208) | 94.27% | 92.29% | -2.12% | +0.00052 [+0.00028, +0.00075] | +0.00573 [+0.00382, +0.00753] | n/a (synthetic fair; no ROI claim) |
| NO_N2 | 11,596 | 435/161 | 95.85% | 4.15% | 4.15% (11,596) | 97.40% | 95.95% | -1.54% | +0.00034 [+0.00017, +0.00051] | +0.00571 [+0.00359, +0.00780] | n/a (synthetic fair; no ROI claim) |
| NEXT_NO | 14,150 | 435/161 | 92.16% | 7.84% | 7.43% (13,208) | 94.27% | 92.29% | -2.12% | +0.00052 [+0.00027, +0.00076] | +0.00573 [+0.00390, +0.00759] | n/a (synthetic fair; no ROI claim) |

*Historical `mean fair/ask` and `realized−fair` are on zero-vig translated/consensus main rows, shown for descriptive calibration only; no ROI claim is made from synthetic rows.

**Paired F1 comparisons (NBA)**

| Comparison | n | dBust (alt−base) pp [gid CI]; q_gid/date | d>=90c bust pp [gid CI] | dBrier (alt−base; − = alt better) [gid CI]; q | dLogLoss (− = alt better) [gid CI]; q | ROI diff pp [gid CI]; q |
|---|---:|---|---|---|---|---|
| YES_BOTH_vs_NO_ORIG | 3,106 | -9.88pp [-11.43, -8.39]pp; q=0.0027/0.0027 | -11.05pp [-15.20, -6.99]pp | -0.07902 [-0.09110, -0.06782]; q=0.0027 | -0.22418 [-0.25500, -0.19165]; q=0.0027 | — |
| YES_BOTH_vs_NO_N1 | 3,081 | -3.54pp [-4.89, -2.15]pp; q=0.0027/0.0027 | -5.56pp [-7.13, -4.17]pp | -0.03102 [-0.04260, -0.01907]; q=0.0027 | -0.09843 [-0.13115, -0.06495]; q=0.0027 | — |
| YES_BOTH_vs_NO_N2 | 2,925 | -0.38pp [-1.62, +0.77]pp; q=0.4574/0.3905 | -2.08pp [-3.30, -0.85]pp | -0.00371 [-0.01385, +0.00658]; q=0.3975 | -0.01646 [-0.05211, +0.01586]; q=0.2819 | — |
| NO_N1_vs_NO_ORIG | 14,150 | -6.57pp [-6.98, -6.15]pp; q=0.0027/0.0027 | -5.82pp [-6.64, -4.98]pp | -0.05087 [-0.05358, -0.04812]; q=n/a | -0.13785 [-0.14586, -0.13001]; q=n/a | — |
| NO_N2_vs_NO_ORIG | 11,596 | -10.34pp [-10.87, -9.81]pp; q=0.0027/0.0027 | -8.22pp [-9.52, -6.96]pp | -0.08413 [-0.08815, -0.08014]; q=n/a | -0.24463 [-0.25546, -0.23421]; q=n/a | — |

### F2 test = 2025-26 NBA

| Arm | n | games/days | hit | bust | >=90c bust (n) | mean fair/ask | mean p_cal | realized−fair* | dBrier vs B1 (B1−p_cal; + = better) | dLogLoss vs B1 (+ = better) | ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NO_ORIG | 14,921 | 428/159 | 86.53% | 13.47% | 9.98% (2,917) | 87.33% | 85.01% | -0.80% | +0.00012 [-0.00025, +0.00045] | +0.00066 [-0.00075, +0.00212] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_BASE | 11,682 | 428/159 | 85.85% | 14.15% | 9.75% (1,343) | 85.06% | 86.56% | 0.79% | +0.00091 [+0.00062, +0.00121] | +0.00383 [+0.00267, +0.00496] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_F | 3,386 | 427/158 | 94.45% | 5.55% | 4.23% (2,198) | 90.89% | 94.06% | 3.56% | +0.00167 [+0.00105, +0.00230] | +0.00976 [+0.00612, +0.01371] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_R4 | 7,614 | 428/159 | 91.40% | 8.60% | 6.73% (3,565) | 89.05% | 91.60% | 2.34% | +0.00108 [+0.00068, +0.00146] | +0.00514 [+0.00318, +0.00689] | n/a (synthetic fair; no ROI claim) |
| YES_ALT_BOTH | 3,253 | 427/158 | 94.62% | 5.38% | 4.15% (2,217) | 91.21% | 94.37% | 3.41% | +0.00153 [+0.00088, +0.00221] | +0.00953 [+0.00559, +0.01342] | n/a (synthetic fair; no ROI claim) |
| NO_N1 | 13,104 | 428/159 | 92.63% | 7.37% | 7.10% (12,291) | 94.31% | 92.19% | -1.68% | +0.00038 [+0.00013, +0.00062] | +0.00417 [+0.00229, +0.00607] | n/a (synthetic fair; no ROI claim) |
| NO_N2 | 10,880 | 428/159 | 96.07% | 3.93% | 3.93% (10,880) | 97.48% | 96.05% | -1.42% | +0.00032 [+0.00015, +0.00049] | +0.00462 [+0.00258, +0.00685] | n/a (synthetic fair; no ROI claim) |
| NEXT_NO | 13,104 | 428/159 | 92.63% | 7.37% | 7.10% (12,291) | 94.31% | 92.19% | -1.68% | +0.00038 [+0.00011, +0.00063] | +0.00417 [+0.00208, +0.00610] | n/a (synthetic fair; no ROI claim) |

**Paired F2 comparisons (NBA)**

| Comparison | n | dBust (alt−base) pp [gid CI]; q_gid/date | d>=90c bust pp [gid CI] | dBrier (alt−base; − = alt better) [gid CI]; q | dLogLoss (− = alt better) [gid CI]; q | ROI diff pp [gid CI]; q |
|---|---:|---|---|---|---|---|
| YES_BOTH_vs_NO_ORIG | 3,253 | -7.72pp [-9.29, -6.29]pp; q=0.0027/0.0027 | -5.32pp [-8.79, -1.96]pp | -0.06359 [-0.07403, -0.05212]; q=0.0027 | -0.18502 [-0.21625, -0.15241]; q=0.0027 | — |
| YES_BOTH_vs_NO_N1 | 3,234 | -1.70pp [-2.95, -0.44]pp; q=0.0122/0.0161 | -3.13pp [-4.49, -1.74]pp | -0.01551 [-0.02680, -0.00488]; q=0.0065 | -0.05225 [-0.08264, -0.01983]; q=0.0050 | — |
| YES_BOTH_vs_NO_N2 | 3,073 | +1.72pp [+0.63, +2.78]pp; q=1.0000/1.0000 | +0.61pp [-0.55, +1.82]pp | +0.01512 [+0.00531, +0.02484]; q=1.0000 | +0.04756 [+0.01533, +0.08114]; q=1.0000 | — |
| NO_N1_vs_NO_ORIG | 13,104 | -6.07pp [-6.49, -5.68]pp; q=0.0027/0.0027 | -5.17pp [-5.96, -4.43]pp | -0.04797 [-0.05096, -0.04488]; q=n/a | -0.13240 [-0.14101, -0.12389]; q=n/a | — |
| NO_N2_vs_NO_ORIG | 10,880 | -9.70pp [-10.24, -9.11]pp; q=0.0027/0.0027 | -7.55pp [-8.74, -6.35]pp | -0.07993 [-0.08440, -0.07575]; q=n/a | -0.23642 [-0.24854, -0.22355]; q=n/a | — |

### Historical NHL (F1/F2)

NHL F1 matched `NO_ORIG` n=1 (0 hit), F2 n=0; all `YES_ALT_*` arms n=0. Historical NHL 80–94c NO rungs do not exist in `fs_parlay_legs.parquet` (NHL high-price rungs nearly absent), so historical NHL gate cells are not estimable. F3 NHL is reported below.

## 4. F3 Dec-2026 real Kalshi results

### F3 NBA (15 dates, 89 games)

| Arm | n | games/days | hit | bust | >=90c bust (n) | mean ask | mean p_cal | realized−ask | dBrier vs B1 (B1−p_cal; + = better) | dLogLoss vs B1 (+ = better) | Taker ceil ROI% [gid CI]; date CI; exact |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NO_ORIG | 2,864 | 89/15 | 86.49% | 13.51% | 8.80% (977) | 87.38% | 84.85% | -0.89% | -0.00073 [-0.00125, -0.00020] | -0.00312 [-0.00516, -0.00095] | -2.30% [-3.68, -0.75]pp (q=1.0000); date [-3.77, -1.20]pp (q=1.0000); exact -1.88% |
| YES_ALT_BASE | 1,801 | 89/15 | 87.28% | 12.72% | 9.16% (633) | 87.30% | 87.14% | -0.01% | +0.00037 [-0.00014, +0.00087] | +0.00174 [-0.00106, +0.00422] | -1.33% [-3.09, +0.45]pp (q=n/a); date [-3.19, +0.46]pp (q=n/a); exact -0.88% |
| YES_ALT_F | 234 | 80/15 | 94.44% | 5.56% | 5.92% (152) | 90.50% | 92.91% | 3.94% | +0.00293 [+0.00052, +0.00498] | +0.01497 [+0.00192, +0.02821] | 3.19% [-0.33, +6.47]pp (q=n/a); date [-2.07, +7.37]pp (q=n/a); exact 3.68% |
| YES_ALT_R4 | 741 | 89/15 | 90.42% | 9.58% | 8.60% (430) | 89.78% | 90.99% | 0.64% | +0.00103 [-0.00006, +0.00195] | +0.00453 [-0.00101, +0.01008] | -0.45% [-2.65, +1.56]pp (q=n/a); date [-2.04, +1.16]pp (q=n/a); exact 0.01% |
| YES_ALT_BOTH | 216 | 78/15 | 94.91% | 5.09% | 5.59% (143) | 90.67% | 93.13% | 4.24% | +0.00304 [+0.00050, +0.00527] | +0.01592 [-0.00013, +0.02959] | 3.50% [-0.41, +6.66]pp (q=0.0800); date [-1.97, +7.40]pp (q=0.1688); exact 4.00% |
| NO_N1 | 319 | 87/15 | 93.73% | 6.27% | 6.27% (319) | 95.26% | 92.75% | -1.53% | -0.00023 [-0.00092, +0.00051] | -0.00170 [-0.00775, +0.00463] | -2.63% [-5.40, -0.14]pp (q=1.0000); date [-4.55, -0.74]pp (q=1.0000); exact -1.93% |
| NO_N2 | 293 | 85/15 | 95.22% | 4.78% | 4.78% (293) | 97.00% | 93.83% | -1.77% | -0.00072 [-0.00148, +0.00012] | -0.00471 [-0.01263, +0.00515] | -2.83% [-5.31, -0.59]pp (q=1.0000); date [-5.23, -0.81]pp (q=1.0000); exact -2.03% |
| NEXT_NO | 724 | 89/15 | 94.34% | 5.66% | 5.66% (724) | 96.06% | 93.22% | -1.73% | -0.00051 [-0.00105, +0.00010] | -0.00359 [-0.00874, +0.00209] | -2.81% [-4.74, -1.01]pp (q=n/a); date [-4.97, -1.25]pp (q=n/a); exact -2.07% |

**Paired F3 comparisons (NBA)**

| Comparison | n | dBust (alt−base) pp [gid CI]; q_gid/date | d>=90c bust pp [gid CI] | dBrier (alt−base; − = alt better) [gid CI]; q | dLogLoss (− = alt better) [gid CI]; q | ROI diff pp [gid CI]; q |
|---|---:|---|---|---|---|---|
| YES_BOTH_vs_NO_ORIG | 216 | -9.26pp [-15.14, -3.62]pp; q=0.0065/0.0065 | -2.13pp [-14.29, +8.33]pp | -0.07160 [-0.11051, -0.03055]; q=0.0065 | -0.19815 [-0.30552, -0.07843]; q=0.0065 | +7.09pp [+0.37, +13.45]pp; q=0.0387/0.0313 |
| YES_BOTH_vs_NO_N1 | 13 | +0.00pp [-30.77, +30.77]pp; q=0.8167/0.8106 | n/a | -0.00364 [-0.25728, +0.24449]; q=0.6489 | -0.02325 [-0.70837, +0.63791]; q=0.6552 | +9.54pp [-25.12, +43.10]pp; q=n/a/n/a |
| YES_BOTH_vs_NO_N2 | 12 | +0.00pp [-25.00, +25.00]pp; q=0.8536/0.8280 | n/a | -0.00849 [-0.22241, +0.19394]; q=0.6552 | -0.06454 [-0.72820, +0.52620]; q=0.6552 | +9.63pp [-17.66, +37.61]pp; q=n/a/n/a |
| NO_N1_vs_NO_ORIG | 319 | -9.72pp [-12.90, -6.87]pp; q=0.0027/0.0027 | -5.26pp [-12.50, +0.00]pp | -0.07277 [-0.09426, -0.05292]; q=n/a | -0.19465 [-0.25081, -0.14265]; q=n/a | +1.07pp [-2.40, +4.86]pp; q=n/a/n/a |
| NO_N2_vs_NO_ORIG | 293 | -13.65pp [-16.80, -10.56]pp; q=0.0027/0.0027 | -14.29pp [-35.78, +0.00]pp | -0.10492 [-0.12502, -0.08505]; q=n/a | -0.28092 [-0.33667, -0.22836]; q=n/a | +1.80pp [-2.19, +5.58]pp; q=n/a/n/a |

### F3 NHL (14 dates, 99 games)

| Arm | n | games/days | hit | bust | >=90c bust (n) | mean ask | mean p_cal | realized−ask | dBrier vs B1 (B1−p_cal; + = better) | dLogLoss vs B1 (+ = better) | Taker ceil ROI% [gid CI]; date CI; exact |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NO_ORIG | 1,128 | 99/14 | 87.68% | 12.32% | 9.90% (404) | 87.34% | 88.43% | 0.33% | -0.00004 [-0.00127, +0.00117] | -0.00319 [-0.00992, +0.00308] | -0.93% [-3.63, +1.83]pp (q=0.9371); date [-3.47, +1.25]pp (q=0.9837); exact -0.49% |
| YES_ALT_BASE | 1 | 1/1 | 100.00% | 0.00% | n/a (0) | 80.00% | 75.08% | 20.00% | -0.01798 n/a | -0.05085 n/a | 21.95% n/a (q=n/a); date n/a (q=n/a); exact 23.27% |
| YES_ALT_F | 0 | — | — | — | — | — | — | — | — | — |
| YES_ALT_R4 | 0 | — | — | — | — | — | — | — | — | — |
| YES_ALT_BOTH | 0 | — | — | — | — | — | — | — | — | — |
| NO_N1 | 24 | 19/12 | 91.67% | 8.33% | 8.33% (24) | 95.96% | 95.86% | -4.29% | -0.00224 [-0.00789, +0.00087] | -0.03146 [-0.11232, +0.00969] | -5.46% [-19.03, +3.31]pp (q=1.0000); date [-22.44, +3.35]pp (q=1.0000); exact -4.74% |
| NO_N2 | 0 | — | — | — | — | — | — | — | — | — |
| NEXT_NO | 24 | 19/12 | 91.67% | 8.33% | 8.33% (24) | 95.96% | 95.86% | -4.29% | -0.00224 [-0.00744, +0.00088] | -0.03146 [-0.10976, +0.01009] | -5.46% [-19.17, +3.34]pp (q=n/a); date [-19.82, +3.24]pp (q=n/a); exact -4.74% |

**Paired F3 comparisons (NHL)**

| Comparison | n | dBust (alt−base) pp [gid CI]; q_gid/date | d>=90c bust pp [gid CI] | dBrier (alt−base; − = alt better) [gid CI]; q | dLogLoss (− = alt better) [gid CI]; q | ROI diff pp [gid CI]; q |
|---|---:|---|---|---|---|---|
| NO_N1_vs_NO_ORIG | 24 | -8.33pp [-19.23, +0.00]pp; q=0.2134/0.5263 | n/a | -0.05927 [-0.13680, +0.01287]; q=n/a | -0.12749 [-0.37954, +0.16942]; q=n/a | -5.66pp [-16.29, +7.78]pp; q=n/a/n/a |

**F3 NBA coverage note:** among `NO_ORIG` player-game-stats, only **13** matched `NO_N1` and **12** matched `NO_N2` in the paired `YES_BOTH_vs_NO_N1/N2` comparisons (216 `YES_ALT_BOTH`; 2,864 `NO_ORIG`). F3 real-ask lines have coarse steps (NBA 3PT/NHL points step 1; AST/REB step 2; PTS step 5), so N+1/N+2 exact thresholds are often not posted. Arm-level `NO_N1` n=319 and `NO_N2` n=293 are also much smaller than `NO_ORIG`; F3 matched-triple comparisons are underpowered and are not a substitute for F1/F2.

## 5. Shadow maker adverse-selection simulation (`shadow_quotes.db`, read-only)

Shadow-meta match (from run log): 3,167 tickers, 10 nights, pid_matched=99.7%, active=79.9%; nights=10; **TOO SHORT flag = True** (<14 nights). Passive bid = post at bid; penny+1c = post at min(ask−1c, bid+1c) per study convention; fill iff pre-tip future min ask crosses posted bid (`min_ask <= p_post + 1e-9`). Maker fee exact/ceil modeled. `E[y|fill]` is the fill-conditional adverse-selection term; naive ceil ROI assumes 100% fills (shown for comparison only; not a claim).

| Horizon | Sport | Arm | Style | Posted | Fills | Fill rate | E[y] all | E[y | fill] | Adverse gap (fill−all) | Naive ceil ROI | Fill-cond ceil ROI [gid CI]; date CI | Fill-cond exact ROI | P(fill) model |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| T-60m | NBA | NO_ORIG | passive_bid | 367 | 50 | 13.6% | 0.888 | 0.740 | -14.83pp | 1.02% | -15.37% [-29.77, -2.50]pp; date [-34.23, +12.72]pp | -14.59% | fit (n=367); coef bid/spread/ttt=-0.15,-0.16,+0.06; mean pred=0.136 |
| T-60m | NBA | NO_ORIG | penny+1c | 367 | 104 | 28.3% | 0.888 | 0.808 | -8.06pp | 0.63% | -8.55% [-17.16, -0.22]pp; date [-21.60, +7.08]pp | -7.70% | fit (n=367); coef bid/spread/ttt=-0.05,+0.57,+0.05; mean pred=0.283 |
| T-60m | NBA | YES_ALT_BOTH | passive_bid | 16 | 2 | 12.5% | 0.875 | 1.000 | +12.50pp | -3.18% | 17.65% [+12.36, +23.46]pp; date [+12.36, +23.46]pp | 18.72% | not fit (n_post=16<30) |
| T-60m | NBA | YES_ALT_BOTH | penny+1c | 16 | 4 | 25.0% | 0.875 | 1.000 | +12.50pp | -3.65% | 14.29% [+11.11, +20.12]pp; date [+11.11, +20.48]pp | 15.34% | not fit (n_post=16<30) |
| T-60m | NBA | NO_N1 | passive_bid | 11 | 0 | 0.0% | 1.000 | no fills | n/a | 5.67% | n/a (no fills) | n/a | not fit (n_post=11<30) |
| T-60m | NBA | NO_N1 | penny+1c | 11 | 4 | 36.4% | 1.000 | 1.000 | +0.00pp | 4.86% | 3.09% [+2.04, +5.26]pp; date [+2.04, +6.38]pp | 4.09% | not fit (n_post=11<30) |
| T-60m | NBA | NO_N2 | passive_bid | 2 | 0 | 0.0% | 1.000 | no fills | n/a | 5.82% | n/a (no fills) | n/a | not fit (n_post=2<30) |
| T-60m | NBA | NO_N2 | penny+1c | 2 | 0 | 0.0% | 1.000 | no fills | n/a | 5.82% | n/a (no fills) | n/a | not fit (n_post=2<30) |
| T-60m | NHL | NO_ORIG | passive_bid | 96 | 9 | 9.4% | 0.885 | 0.889 | +0.35pp | 1.53% | 4.58% [-4.18, +21.36]pp; date [-2.53, +19.05]pp | 5.53% | fit (n=96); coef bid/spread/ttt=-0.53,-0.14,+0.35; mean pred=0.094 |
| T-60m | NHL | NO_ORIG | penny+1c | 96 | 20 | 20.8% | 0.885 | 0.900 | +1.46pp | 1.05% | 3.75% [-7.10, +15.13]pp; date [+0.44, +11.00]pp | 4.70% | fit (n=96); coef bid/spread/ttt=-0.43,+0.48,-0.04; mean pred=0.208 |
| T-60m | NHL | YES_ALT_BOTH | — | 0 | 0 | — | — | — | — | — | — | — | — |
| T-60m | NHL | NO_N1 | — | 0 | 0 | — | — | — | — | — | — | — | — |
| T-60m | NHL | NO_N2 | — | 0 | 0 | — | — | — | — | — | — | — | — |
| T-30m | NBA | NO_ORIG | passive_bid | 423 | 29 | 6.9% | 0.894 | 0.931 | +3.74pp | 1.52% | 5.14% [-5.93, +13.42]pp; date [+0.86, +11.78]pp | 6.11% | fit (n=423); coef bid/spread/ttt=+0.15,-1.16,+0.21; mean pred=0.069 |
| T-30m | NBA | NO_ORIG | penny+1c | 423 | 84 | 19.9% | 0.894 | 0.905 | +1.11pp | 1.10% | 1.75% [-5.59, +7.74]pp; date [-4.47, +9.08]pp | 2.70% | fit (n=423); coef bid/spread/ttt=+0.18,+0.59,+0.27; mean pred=0.199 |
| T-30m | NBA | YES_ALT_BOTH | passive_bid | 20 | 3 | 15.0% | 0.900 | 1.000 | +10.00pp | 0.00% | 15.83% [+12.36, +23.46]pp; date [+12.36, +17.65]pp | 16.89% | not fit (n_post=20<30) |
| T-30m | NBA | YES_ALT_BOTH | penny+1c | 20 | 5 | 25.0% | 0.900 | 1.000 | +10.00pp | -0.61% | 12.11% [+8.46, +19.05]pp; date [+7.53, +16.96]pp | 13.15% | not fit (n_post=20<30) |
| T-30m | NBA | NO_N1 | passive_bid | 11 | 0 | 0.0% | 1.000 | no fills | n/a | 5.47% | n/a (no fills) | n/a | not fit (n_post=11<30) |
| T-30m | NBA | NO_N1 | penny+1c | 11 | 2 | 18.2% | 1.000 | 1.000 | +0.00pp | 4.96% | 4.17% [+2.04, +6.38]pp; date [+2.04, +6.38]pp | 5.17% | not fit (n_post=11<30) |
| T-30m | NBA | NO_N2 | passive_bid | 2 | 0 | 0.0% | 1.000 | no fills | n/a | 4.71% | n/a (no fills) | n/a | not fit (n_post=2<30) |
| T-30m | NBA | NO_N2 | penny+1c | 2 | 0 | 0.0% | 1.000 | no fills | n/a | 4.71% | n/a (no fills) | n/a | not fit (n_post=2<30) |
| T-30m | NHL | NO_ORIG | passive_bid | 105 | 6 | 5.7% | 0.886 | 1.000 | +11.43pp | 1.94% | 16.28% [+11.94, +20.97]pp; date [+8.70, +19.05]pp | 17.34% | fit (n=105); coef bid/spread/ttt=-0.20,-0.50,-0.01; mean pred=0.057 |
| T-30m | NHL | NO_ORIG | penny+1c | 105 | 19 | 18.1% | 0.886 | 1.000 | +11.43pp | 1.52% | 15.15% [+12.36, +18.58]pp; date [+9.53, +18.62]pp | 16.21% | fit (n=105); coef bid/spread/ttt=-0.27,+0.42,+0.21; mean pred=0.181 |
| T-30m | NHL | YES_ALT_BOTH | — | 0 | 0 | — | — | — | — | — | — | — | — |
| T-30m | NHL | NO_N1 | — | 0 | 0 | — | — | — | — | — | — | — | — |
| T-30m | NHL | NO_N2 | — | 0 | 0 | — | — | — | — | — | — | — | — |

**Shadow read:** `NO_ORIG` shows severe negative adverse selection where fills occur (NBA T-60 passive `E[y|all]=0.888` vs `E[y|fill]=0.740`, adverse gap −14.83pp; penny+1c −8.06pp; NBA T-60 penny+1c fill-conditional ceil ROI −8.55% CI [−17.16,−0.22]%). `YES_ALT_BOTH` has only 16–20 posted shadows and 2–5 fills with 100% hit (selection on tiny sample; fill models not fit), so **no maker-ROI claim is certified**. The 10-night shadow window is too short for a deployment claim.

## 6. Multiplicity and formal test family

Formal cells: **149** total, **149** finite; **77** with BH q≤0.05; **0** with Holm≤0.05. Minimum BH q = 0.0027 (p floor = 1/1001).

Family counts: F3_SHADOW_MAKER=5, F3_TAKER_PAIR_ROI=2, F3_TAKER_ROI=12, PAIR_BUST=32, PAIR_BUST_GE90=6, PAIR_SCORE=36, SCORE_VS_B1=56

Key q-values for the verdict gate (found in text above):
- `F1|NBA|PAIR|YES_BOTH_vs_NO_ORIG|bust|gid`: n=3106, metric=-9.88410, p_raw=0.00100, q_BH=0.0027, p_Holm=0.1489, CI=[-0.1143102390868769, -0.08394665105146107]
- `F2|NBA|PAIR|YES_BOTH_vs_NO_ORIG|bust|gid`: n=3253, metric=-7.71595, p_raw=0.00100, q_BH=0.0027, p_Holm=0.1489, CI=[-0.09287561644789434, -0.06285944731885698]
- `F1|NBA|PAIR|YES_BOTH_vs_NO_ORIG|bust_ge90|gid`: n=362, metric=-11.04972, p_raw=0.00100, q_BH=0.0027, p_Holm=0.1489, CI=[-0.15204996186117467, -0.06994679369324196]
- `F2|NBA|PAIR|YES_BOTH_vs_NO_ORIG|bust_ge90|gid`: n=432, metric=-5.32407, p_raw=0.00300, q_BH=0.0065, p_Holm=0.2667, CI=[-0.0878930124386198, -0.019633322295577325]
- `F1|NBA|ARM|YES_ALT_BOTH|score|brier|gid`: n=3106, metric=0.00150, p_raw=0.00100, q_BH=0.0027, p_Holm=0.1489, CI=[0.0009264316012985843, 0.0020536657248951414]
- `F1|NBA|ARM|YES_ALT_BOTH|score|log_loss|gid`: n=3106, metric=0.00938, p_raw=0.00100, q_BH=0.0027, p_Holm=0.1489, CI=[0.006407096762118505, 0.012326339543805123]
- `F2|NBA|ARM|YES_ALT_BOTH|score|brier|gid`: n=3253, metric=0.00153, p_raw=0.00100, q_BH=0.0027, p_Holm=0.1489, CI=[0.0008848894836461193, 0.002214944469804961]
- `F2|NBA|ARM|YES_ALT_BOTH|score|log_loss|gid`: n=3253, metric=0.00953, p_raw=0.00100, q_BH=0.0027, p_Holm=0.1489, CI=[0.0055929822622788235, 0.013418931087424483]
- `F1|NBA|PAIR|YES_BOTH_vs_NO_N2|bust|gid`: n=2925, metric=-0.37607, p_raw=0.29471, q_BH=0.4574, p_Holm=1.0000, CI=[-0.016180482343492775, 0.007718657252801898]
- `F2|NBA|PAIR|YES_BOTH_vs_NO_N2|bust|gid`: n=3073, metric=1.72470, p_raw=0.99800, q_BH=1.0000, p_Holm=1.0000, CI=[0.006307631110777017, 0.027846402141574786]
- `F1|NBA|PAIR|YES_BOTH_vs_NO_N2|brier|gid`: n=2925, metric=-0.00371, p_raw=0.25075, q_BH=0.3975, p_Holm=1.0000, CI=[-0.013852042861135993, 0.006578105292917001]
- `F2|NBA|PAIR|YES_BOTH_vs_NO_N2|brier|gid`: n=3073, metric=0.01512, p_raw=1.00000, q_BH=1.0000, p_Holm=1.0000, CI=[0.005306958104298, 0.02484068949078119]
- `F1|NBA|PAIR|YES_BOTH_vs_NO_N2|log_loss|gid`: n=2925, metric=-0.01646, p_raw=0.16084, q_BH=0.2819, p_Holm=1.0000, CI=[-0.0521065033535974, 0.01585827798857058]
- `F2|NBA|PAIR|YES_BOTH_vs_NO_N2|log_loss|gid`: n=3073, metric=0.04756, p_raw=0.99600, q_BH=1.0000, p_Holm=1.0000, CI=[0.015325065688016046, 0.08114299840306818]
- `F3|NBA|TAKER|YES_ALT_BOTH|roi_ceil|gid`: n=216, metric=0.03504, p_raw=0.04296, q_BH=0.0800, p_Holm=1.0000, CI=[-0.004055234620520407, 0.06664506895534714]
- `F3|NBA|TAKER|YES_ALT_BOTH|roi_ceil|date`: n=216, metric=0.03504, p_raw=0.09291, q_BH=0.1688, p_Holm=1.0000, CI=[-0.019687180399502607, 0.07400334275586665]
- `F3|NBA|TAKERPAIR|YES_BOTH_vs_NO_ORIG|roi_ceil|gid`: n=216, metric=7.08672, p_raw=0.01998, q_BH=0.0387, p_Holm=1.0000, CI=[0.0037398461603903284, 0.1345205166109103]
- `F3|NBA|TAKERPAIR|YES_BOTH_vs_NO_ORIG|roi_ceil|date`: n=216, metric=7.08672, p_raw=0.01598, q_BH=0.0313, p_Holm=1.0000, CI=[0.009153130016392586, 0.14702978848029583]

All core arm scores (Brier/log-loss vs B1), paired bust (>=80c and >=90c), paired Brier/log-loss, F3 taker arm/pair ROI, and shadow maker cells with n_fill≥20 are included in the BH/Holm family. Cluster bootstrap uses B=1000 with game (`gid`) and date clusters; p-values are bounded by 1/1001. **No cell passes Holm at 0.05**; all conclusions rely on BH q≤0.05 plus direction/CI consistency across F1 and F2, as prespecified in the gate.

## 7. Limitations, guardrails, and strongest counterargument

- **Strongest counterargument (why not EDGE):** a simple higher-NO tail (`NO_N2`) mechanically cuts bust more than the YES flip (F2 +1.72pp lower bust than `YES_ALT_BOTH`, CI [0.63,2.78]pp of YES_ALT_BOTH worse) and beats it on paired Brier/log-loss in F2, while `YES_ALT_BOTH` costs ~91–96c. On F3, `NO_N2` ROI is negative (−2.83% ceil) so the higher-NO tail is not deployable at ask either; the YES flip is the only arm with a positive point estimate (+3.50% ceil; +7.09pp paired ROI vs NO_ORIG, q=0.038), but its absolute ROI CI crosses zero (q=0.080) and its shadow maker sample is too thin (2–5 fills, 10 nights). Thus the defensible claim is **risk-tail reduction vs original NO rung (DEPLOYABLE FIX)**, not certified profitability (EDGE).
- **CoS-064 Guardrail 1:** All historical ROI/EDGE claims are banned from zero-vig `translated_main_fair` rows; historical columns show only descriptive `realized−fair` and Brier/log-loss vs B1. F3 ROI uses real Kalshi asks with exact/ceil fees (`ceil(0.07*p*(1-p)*100)/100` with 7c Kalshi fee convention; exact fee separately), DNP exclusion, and real-vig consensus_main subsets reported separately (realvig n = 0–6, no ROI claim).
- **CoS-064 Guardrail 2:** F3 joins use ET `slate_date` from `America/New_York` conversion of UTC timestamps, require 15+ dates, include quote_time_log + results.jsonl, drop scalar/void_scalar (316) and exclude Nov 28-29. Coverage is 16 dates overall (NBA 15, NHL 14); NBA meets the 15+ date bar.
- **CoS-064 Guardrail 3:** Maker simulation uses read-only `shadow_quotes.db` with fill-conditional `P(fill|bid,spread,time_to_tip)` and `E[y|ask_crosses_bid_pretip]`; naive 100%-fill ROI is never used as a claim. Shadow depth is 10 nights (TOO SHORT) and `YES_ALT_BOTH` fills are ≤5; results are directional only.
- **Calibration and multiple testing:** `p_cal` is fit strictly on prior seasons with sport/side separate models, never on the test fold. BH q≤0.05 is the gate; Holm is reported and no cell passes Holm. F3 taker ROI `q_bh=0.080` (game) / `0.169` (date) is not significant after family correction.
- **NHL:** not estimable in historical F1/F2 (no active 80–94c NO rungs; F1 n=1), and F3 NHL `YES_ALT_BOTH` n=0 (F3 `NO_ORIG` n=1,128, ROI −0.93% ceil CI [−3.63%,+1.83%]; `NO_N1` n=24, ROI −5.46%). No NHL yes-alt conclusion is possible.
- **DNP and box coverage:** F3 NBA box coverage 23,150/23,150 legs; NBA DNP dropped 0 (no DNP binary legs found). NHL `fs_nhl_dataset` box coverage 3,264/4,244 (partial; max date 2026-12-15); no NHL DNP drop applied beyond available box data; results binary-settlement filter handles void/scalar.
- **Line step / N+1/N+2 matching:** exact threshold matches are unavailable for coarse line steps; F3 paired N+1/N+2 n=13/12. No imputation of missing thresholds.

## 8. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.py`
- Metrics JSON: `research/freebuff_runs/fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.json`
- Report: `research/freebuff_runs/fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.md`
- Read-only inputs only; no writes to any database; no live processes/APIs/recorders touched; all new files inside `research/freebuff_runs/`; no git commit/push. No prediction-dump files were written (aggregate JSON only).

---
*Generated from `fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.json` (JSON metrics) on 2026-12-23; B=1000 cluster bootstrap, seed=4092026.*
