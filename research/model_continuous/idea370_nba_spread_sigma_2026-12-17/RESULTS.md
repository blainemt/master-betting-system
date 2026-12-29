# RESULTS — IDEA-370 (NBA Spread-Dependent Sigma) & V-370b (NBA Total Sigma)

- **Date**: 2026-12-17 (PT)
- **Preregistration commit**: `e28303b5c` (`PREREG.md` committed prior to fitting)
- **Primary Verdict (IDEA-370)**: **KILL** (Confidence: **High** for no actionable alt-spread Brier edge; **Moderate** on whether a tiny negative `b1` exists in 2025-26/2026-27)
- **Secondary Verdict (V-370b, NBA Total Sigma)**: **KILL / NO EDGE** (tiny positive `c2*total` LL gain across all folds, but Brier CI crosses 0 in every fold)
- **V-370a (NCAAB)**: **Skipped** — multi-season historical NCAAB closing lines are not trivially available locally (`data/game_lines.db` has CBB 2026-27 only, starting `2026-11-29`).

---

## 1. Gate Summary (IDEA-370)

| Gate Criterion | Result | Pass? |
|---|---|---|
| H1 `b1 < 0` with `|t| > 2` (train 2023-24, n=1,231) | `b1 = -0.00236` (`se = 0.00467`, `t = -0.51`, robust `t = -0.43`) | **FAIL** |
| H2 `b1 < 0` with `|t| > 2` (train 2023-25, n=2,461) | `b1 = -0.00328` (`se = 0.00335`, `t = -0.98`, robust `t = -0.85`) | **FAIL** |
| H1 pooled `p >= 0.80` Brier CI excludes 0 (test 2024-25, n=1,230) | `delta = +0.000034`, 95% CI `[-0.000188, +0.000249]` | **FAIL** |
| H2 pooled `p >= 0.80` Brier CI excludes 0 (test 2025-26, n=1,231) | `delta = -0.000007`, 95% CI `[-0.000188, +0.000168]` | **FAIL** |

All four preregistered gate checks failed. Zero `event_id` overlap between train and test was asserted on every fold.

---

## 2. Season Descriptives: Spread Residual SD by `|spread|`

| Season | N | Overall SD | `|spread| <= 4.5` | `5 <= |spread| <= 8.5` | `|spread| >= 9` |
|---|---:|---:|---:|---:|---:|
| 2023-24 | 1,231 | 13.58 | 14.00 (n=511) | 12.94 (n=380) | 13.63 (n=340) |
| 2024-25 | 1,230 | 13.57 | 13.81 (n=471) | 13.38 (n=401) | 13.41 (n=358) |
| 2025-26 | 1,231 | 13.92 | 14.71 (n=488) | 13.55 (n=359) | 13.22 (n=384) |
| 2026-27 YTD* | 384 | 13.90 | 14.52 (n=179) | 14.20 (n=114) | 12.31 (n=91) |

*Previously inspected by Scout #394 on 290 games (`15.22 / 14.13 / 13.04`, F-test `p ~= 0.16`). Notice that 2023-24 is non-monotonic (`>=9` > `5-8.5`) and 2024-25 is nearly flat; the monotonic decline appears only in 2025-26 and 2026-27 YTD.

---

## 3. IDEA-370 Walk-Forward Results (`mu = 0` in Both Models)

### Fold-Level Summary (`p >= 0.80` Pooled Alt-Spread Rungs & Gaussian LL)

| Fold | Train N / Test N | `sigma_0` | `b1` (Fisher SE, `t`) | `b2` (`t`) | `p >= 0.80` Rungs | `Brier_const` | `Brier_hetero` | `delta_Brier` [95% CI] | LL Gain (total / per game [95% CI]) |
|---|---|---|---|---|---|---:|---:|---|---|
| **H1** (23-24 -> 24-25) | 1,231 / 1,230 | 13.579 | `-0.00236` (`0.00467`, `-0.51`) | `+0.00400` (`+2.10`) | 11.5–14.5 | 0.142127 | 0.142161 | `+0.000034` `[-0.000188, +0.000249]` | `-0.13` / `-0.00010` `[-0.00336, +0.00330]` |
| **H2** (23-25 -> 25-26) | 2,461 / 1,231 | 13.573 | `-0.00328` (`0.00335`, `-0.98`) | `+0.00299` (`+2.03`) | 11.5–14.5 | 0.144445 | 0.144438 | `-0.000007` `[-0.000188, +0.000168]` | `-0.10` / `-0.00008` `[-0.00302, +0.00323]` |
| **Secondary** (23-26 -> 26-27*) | 3,692 / 384 | 13.690 | `-0.00685` (`0.00265`, `-2.58`) | `+0.00140` (`+1.12`) | 12.5–14.5 | 0.137052 | 0.136836 | `-0.000216` `[-0.000538, +0.000084]` | `+1.79` / `+0.00465` `[+0.00037, +0.00964]` |

### Side Breakdown (`p >= 0.80` Pooled)
- **H1**: Favorite-side `delta = -0.000060` `[-0.000406, +0.000305]`; Dog-side `delta = +0.000128` `[-0.000223, +0.000477]`.
- **H2**: Favorite-side `delta = -0.000153` `[-0.000452, +0.000115]`; Dog-side `delta = +0.000139` `[-0.000151, +0.000423]`.
- **Secondary 2026-27**: Favorite-side `delta = -0.000347` `[-0.000855, +0.000146]`; Dog-side `delta = -0.000085` `[-0.000569, +0.000391]`.

### Rung-by-Rung Detail (`k = 8.5` to `14.5`, Pooled Fav + Dog)

| Rung `k` | H1 `p0` | H1 `delta_Brier` [95% CI] | H2 `p0` | H2 `delta_Brier` [95% CI] | 26-27 `p0` | 26-27 `delta_Brier` [95% CI] |
|---:|---:|---|---:|---|---:|---|
| 8.5 | 0.7343 | `+0.000006` `[-0.000206, +0.000225]` | 0.7344 | `+0.000046` `[-0.000117, +0.000208]` | 0.7327 | `-0.000325` `[-0.000627, -0.000031]` |
| 9.5 | 0.7579 | `+0.000011` `[-0.000221, +0.000240]` | 0.7580 | `+0.000097` `[-0.000080, +0.000273]` | 0.7561 | `-0.000240` `[-0.000569, +0.000068]` |
| 10.5 | 0.7803 | `-0.000087` `[-0.000316, +0.000145]` | 0.7804 | `+0.000058` `[-0.000125, +0.000239]` | 0.7785 | `-0.000266` `[-0.000606, +0.000047]` |
| **11.5** | 0.8015 | `+0.000013` `[-0.000224, +0.000243]` | 0.8016 | `-0.000004` `[-0.000191, +0.000190]` | 0.7996 | `-0.000272` `[-0.000613, +0.000038]` |
| **12.5** | 0.8214 | `+0.000046` `[-0.000193, +0.000274]` | 0.8215 | `-0.000014` `[-0.000199, +0.000176]` | 0.8194 | `-0.000195` `[-0.000530, +0.000125]` |
| **13.5** | 0.8399 | `+0.000026` `[-0.000199, +0.000258]` | 0.8400 | `-0.000007` `[-0.000200, +0.000181]` | 0.8380 | `-0.000203` `[-0.000543, +0.000105]` |
| **14.5** | 0.8572 | `+0.000052` `[-0.000170, +0.000274]` | 0.8573 | `-0.000004` `[-0.000192, +0.000180]` | 0.8552 | `-0.000250` `[-0.000560, +0.000053]` |

### Calibration by Predicted Probability Band (H1 & H2)
- **H1 (`const` vs `hetero`)**:
  - `[0.80, 0.85)`: const mean `p = 0.8209`, hit `0.8188` (`-0.21pp`); hetero mean `p = 0.8258`, hit `0.8219` (`-0.39pp`).
  - `[0.85, 0.90)`: const mean `p = 0.8572`, hit `0.8549` (`-0.23pp`); hetero mean `p = 0.8603`, hit `0.8560` (`-0.44pp`).
- **H2 (`const` vs `hetero`)**:
  - `[0.80, 0.85)`: const mean `p = 0.8210`, hit `0.8153` (`-0.57pp`); hetero mean `p = 0.8257`, hit `0.8214` (`-0.42pp`).
  - `[0.85, 0.90)`: const mean `p = 0.8573`, hit `0.8513` (`-0.60pp`); hetero mean `p = 0.8576`, hit `0.8500` (`-0.76pp`).

### Fitted-Mean Sensitivity Check
Replacing fixed `mu = 0` with a shared fitted mean `mu_hat` in both models (`-0.037` in H1, `-0.095` in H2, `-0.133` in Secondary) leaves every conclusion unchanged: H1 `delta_Brier = +0.000034` `[-0.000188, +0.000249]`, H2 `delta_Brier = -0.000005` `[-0.000185, +0.000169]`.

---

## 4. Secondary Experiment: V-370b (NBA Total Residual SD)

| Fold | `sigma_t0` | `c1` (`|spread|`, `t`) | `c2` (`total`, `t`) | `p >= 0.80` Rungs | `Brier_const` | `Brier_hetero` | `delta_Brier` [95% CI] | LL Gain (total / per game [95% CI]) |
|---|---:|---|---|---|---:|---:|---|---|
| **H1** (23-24 -> 24-25) | 17.722 | `-0.00133` (`-0.26`) | `+0.00331` (`+1.66`) | 16.5–24.5 | 0.113942 | 0.113979 | `+0.000037` `[-0.000109, +0.000190]` | `+0.71` / `+0.00058` `[-0.00177, +0.00295]` |
| **H2** (23-25 -> 25-26) | 17.669 | `-0.00061` (`-0.18`) | `+0.00312` (`+2.09`) | 16.5–24.5 | 0.118047 | 0.117926 | `-0.000121` `[-0.000260, +0.000028]` | `+1.93` / `+0.00157` `[-0.00085, +0.00380]` |
| **Secondary** (23-26 -> 26-27) | 17.889 | `-0.00093` (`-0.35`) | `+0.00353` (`+2.78`) | 16.5–24.5 | 0.111253 | 0.111227 | `-0.000026` `[-0.000276, +0.000234]` | `+0.94` / `+0.00244` `[-0.00161, +0.00660]` |

Total residual SD does not depend on `|spread|` (`|t| <= 0.35` everywhere). It shows a small, consistent positive slope on `total` (`c2 ~= +0.0033`, `t = +2.78` on 3 seasons) and positive OOS LL gains (`+0.71`, `+1.93`, `+0.94`) in all three folds, but the Brier impact on `p >= 0.80` total cushions is negligible (`<= 0.00012`) with 95% CIs straddling zero in every fold.

---

## 5. Counterarguments & Diagnostics

1. **Possible small true `b1 < 0` or recent regime shift**: Once 2025-26 is added to training (`n = 3,692`), `b1` reaches `-0.00685` (`t_Fisher = -2.58`, `t_robust = -2.28`), and 2026-27 OOS LL improves by `+1.79` (`+0.00465/game`, 95% CI `[+0.00037, +0.00964]`). If NBA blowout variance genuinely compressed starting in 2025-26 (e.g., earlier bench emptying), H1/H2 would miss it. Even so, the Brier gain on `p >= 0.80` rungs in 2026-27 is only `-0.000216` (still crossing zero), which is too small to move Kalshi alt-spread pricing.
2. **Noise from `b2 * total` in spread model**: `b2` was marginally significant in H1 (`t = +2.10`) and H2 (`t = +2.03`) but faded to `+1.12` on 3 seasons and hurt OOS LL in both H1 and H2. A 1-parameter `|spread|`-only model would reduce estimation noise slightly, but would still fail H1/H2 because `b1` itself had `|t| < 1` in both H1 and H2.
3. **Mild excess kurtosis & favorite/dog asymmetry**: Spread residuals have kurtosis `3.37–3.39` (slightly heavier tails than Gaussian 3.0; robust SEs are ~15% wider than Fisher SEs), and dogs cover `+k` slightly more often than favorites cover `-k` across every rung and season (consistent with a slight negative mean/skew). That asymmetry is larger than any heteroskedastic sigma effect.
4. **Provider transition**: ESPN's odds feed shifted from DraftKings (2023-24) to ESPN BET (2024-25 / early 2025-26) back to DraftKings (late 2025-26 / 2026-27). Cross-book closing spread differences (~0.5 pt) are tiny relative to `sigma ~= 13.7` pts and cannot explain a null result.
