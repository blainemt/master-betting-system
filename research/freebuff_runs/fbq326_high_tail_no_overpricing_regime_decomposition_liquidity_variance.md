# FBQ-326 — Decomposing high-tail-NO overpricing across liquidity, stat variance, home/away and calendar/playoff regimes

**Verdict: DEPLOYABLE FIX** (generated 2026-12-23T16:31:06+00:00).

Research only. No SQLite/database was opened. Inputs were derived parquet files. No bets, no trading APIs, no live records modified, no secrets read, no git push. No raw row-level prediction dumps were written or retained.

## Bottom line

- **High-tail-NO slice (side NO, fair >= 0.80):** n = 244119 historical legs, mean fair 0.9220 vs hit 0.9053 (calibration error -1.67 pp). NBA is 243286 of 244119 rows.
- **FBQ-286 reconciliation:** with its fair<0.98 valid mask and fair >= 0.85, n = 147954, mean fair 0.9237 vs hit 0.9040 (error -1.97 pp), matching the reported ~0.923 / ~0.902 scale.
- **EDGE gate:** FAIL. **DEPLOYABLE FIX gate (F1+F2):** PASS. **Verdict:** DEPLOYABLE FIX.
- **Qualifying veto variant(s) on F1+F2:** VETO_MARKET. These cut full-universe Brier and log-loss and raise taker ROI on the retained book in both primary folds, with both cluster CIs and BH q <= 0.05.
- **F3 real-ask sanity for VETO_MARKET:** FAIL (Brier delta -0.00004, 95% CI [-0.00008, 0.00001], qBH 0.0869; log-loss delta -0.00029, qBH 0.0535; taker ROI delta 0.00037, 95% CI [-0.00051, 0.00122], qBH 0.4882). F3 does not confirm the F1+F2 improvement.
- **Where the overpricing is concentrated:** `tpm` is the least overpriced family (about -0.6 to -0.7 pp); `pts` and `ast` are the worst (about -1.6 to -2.1 pp). Low-CV props are worse than mid/high CV. Thin-book legs show the largest error in F2 (-2.11 pp) while liquid books are least overpriced in F2 (-1.19 pp); F1 liquidity gaps are smaller. Home legs are slightly worse than away legs; early/mid/late phase gaps are small. `playoff` is not estimable because the panel ends at the regular-season cutoff.
- **Why it missed / next hypothesis:** the winning veto still leaves retained taker ROI negative (about -2.4% vs -2.7% to -2.9% baseline), and the F3 real-ask sanity check does not confirm the gain. Next step is a direct price-level recalibration on the `tpm`/`reb` low-variance subset plus a maker/RFQ execution test; no regime cell qualifies for EDGE.

## Data and fixed walk-forward splits

- Panel: `fs_parlay_legs.parquet` (949,971 rows) filtered to high-tail-NO; `fs_nba_base.parquet` joined at player-market level for `nbooks_all` and `home`; `fs_parlay_forward_legs.parquet` for F3 real-ask legs.
- Slice: side NO, fair >= 0.80, finite fair/hit/ask, ask in (0,1), dates 11-28 and 11-29 excluded. Fair buckets: 0.80-0.85, 0.85-0.90, 0.90-0.95, 0.95-1.0.
- Exact Kalshi fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`, applied to ask. Date- and gid-clustered percentile bootstrap CIs, B = 1000.

| fold | train seasons | test season | train n | test n | train max date | test min date | gid overlap | chronological |
|---|---|---|---:|---:|---|---|---:|---|
| F1 | 2023-24 | 2024-25 | 78736 | 84854 | 2024-04-14 | 2024-09-29 | 0 | True |
| F2 | 2023-24, 2024-25 | 2025-26 | 163590 | 80529 | 2025-04-13 | 2025-09-07 | 0 | True |
| F3 | 2023-24, 2024-25, 2025-26 | 2026-27 forward | 244119 | 20040 | 2026-04-12 | 2026-10-29 | 0 | True |

CV tertile cutoffs (NBA, computed from training-season rows only):

| fold | q33 | q67 | train NBA rows |
|---|---:|---:|---:|
| F1 | 0.5030 | 0.7058 | 76675 |
| F2 | 0.5122 | 0.7114 | 161449 |
| F3 | 0.5104 | 0.7068 | 241902 |

Historical high-tail-NO counts by sport and season:

| sport | season | n |
|---|---|---:|
| NBA | 2023-24 | 77945 |
| NBA | 2024-25 | 84820 |
| NBA | 2025-26 | 80521 |
| NCAAB | 2024-25 | 4 |
| NCAAB | 2025-26 | 2 |
| NFL | 2023-24 | 414 |
| NFL | 2024-25 | 24 |
| NFL | 2025-26 | 6 |
| NHL | 2023-24 | 377 |
| NHL | 2024-25 | 6 |

## Decomposition: calibration error and post-fee ROI

Calibration error = mean(hit - fair) in percentage points. Taker/maker ROI are one-contract post-fee returns. Classification: `calibrated_or_underpriced` if mean(hit) >= mean(fair) + mean(fee at fair); `severely_overpriced` if mean(hit) < mean(fair) - 0.02; otherwise `between`. `qBH` is from the full-family BH correction.

### F1 test season (2024-25)

#### Fair buckets

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| 0.80-0.85 | 14134 | 0.825 | 0.818 | -0.76 | [-1.12, -0.35] | [-1.15, -0.38] | -0.0274 | [-0.0317, -0.0225] | [-0.0320, -0.0229] | -0.0211 | 0.0057 | 1.0000 | between |
| 0.85-0.90 | 15795 | 0.875 | 0.861 | -1.38 | [-1.78, -1.01] | [-1.75, -1.03] | -0.0270 | [-0.0315, -0.0227] | [-0.0312, -0.0230] | -0.0270 | 0.0030 | 1.0000 | between |
| 0.90-0.95 | 18830 | 0.926 | 0.906 | -2.05 | [-2.35, -1.76] | [-2.36, -1.75] | -0.0326 | [-0.0359, -0.0295] | [-0.0359, -0.0294] | -0.0326 | 0.0030 | 1.0000 | severely_overpriced |
| 0.95-1.0 | 36095 | 0.978 | 0.961 | -1.74 | [-1.89, -1.59] | [-1.89, -1.58] | -0.0277 | [-0.0292, -0.0262] | [-0.0292, -0.0261] | -0.0277 | 0.0030 | 1.0000 | between |

#### Dimension: liquidity_tier

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| liquid | 32540 | 0.914 | 0.897 | -1.75 | [-2.10, -1.39] | [-2.12, -1.38] | -0.0309 | [-0.0347, -0.0270] | [-0.0350, -0.0269] | -0.0298 | 0.0030 | 1.0000 | between |
| mid | 32427 | 0.925 | 0.912 | -1.25 | [-1.54, -0.96] | [-1.56, -0.97] | -0.0249 | [-0.0280, -0.0217] | [-0.0282, -0.0219] | -0.0241 | 0.0030 | 1.0000 | between |
| thin | 19853 | 0.930 | 0.911 | -1.84 | [-2.26, -1.44] | [-2.25, -1.45] | -0.0310 | [-0.0355, -0.0267] | [-0.0354, -0.0269] | -0.0303 | 0.0030 | 1.0000 | between |

#### Dimension: market

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| ast | 19429 | 0.936 | 0.917 | -1.82 | [-2.14, -1.52] | [-2.13, -1.51] | -0.0305 | [-0.0338, -0.0273] | [-0.0337, -0.0272] | -0.0298 | 0.0030 | 1.0000 | between |
| pts | 21872 | 0.881 | 0.861 | -2.05 | [-2.46, -1.60] | [-2.50, -1.57] | -0.0361 | [-0.0407, -0.0311] | [-0.0412, -0.0308] | -0.0342 | 0.0030 | 1.0000 | severely_overpriced |
| reb | 25974 | 0.934 | 0.918 | -1.61 | [-1.89, -1.33] | [-1.87, -1.32] | -0.0283 | [-0.0313, -0.0253] | [-0.0310, -0.0252] | -0.0276 | 0.0030 | 1.0000 | between |
| tpm | 17545 | 0.940 | 0.933 | -0.69 | [-0.99, -0.39] | [-0.97, -0.43] | -0.0184 | [-0.0215, -0.0152] | [-0.0214, -0.0156] | -0.0178 | 0.0030 | 1.0000 | between |

#### Dimension: cv_bin

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| high | 29524 | 0.930 | 0.919 | -1.15 | [-1.51, -0.78] | [-1.46, -0.87] | -0.0236 | [-0.0274, -0.0196] | [-0.0270, -0.0206] | -0.0229 | 0.0030 | 1.0000 | between |
| low | 25325 | 0.912 | 0.891 | -2.10 | [-2.50, -1.69] | [-2.48, -1.71] | -0.0348 | [-0.0392, -0.0303] | [-0.0389, -0.0307] | -0.0336 | 0.0030 | 1.0000 | severely_overpriced |
| mid | 29925 | 0.922 | 0.906 | -1.57 | [-1.91, -1.25] | [-1.90, -1.22] | -0.0285 | [-0.0321, -0.0251] | [-0.0320, -0.0247] | -0.0276 | 0.0030 | 1.0000 | between |

#### Dimension: phase

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| early | 18625 | 0.922 | 0.905 | -1.71 | [-2.16, -1.23] | [-2.17, -1.25] | -0.0301 | [-0.0349, -0.0250] | [-0.0351, -0.0251] | -0.0292 | 0.0030 | 1.0000 | between |
| late | 24046 | 0.922 | 0.903 | -1.90 | [-2.36, -1.44] | [-2.32, -1.49] | -0.0321 | [-0.0370, -0.0271] | [-0.0365, -0.0276] | -0.0311 | 0.0030 | 1.0000 | between |
| mid | 42183 | 0.922 | 0.909 | -1.33 | [-1.59, -1.08] | [-1.59, -1.07] | -0.0260 | [-0.0287, -0.0233] | [-0.0287, -0.0232] | -0.0250 | 0.0030 | 1.0000 | between |

#### Dimension: home_away

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| away | 43010 | 0.922 | 0.907 | -1.53 | [-1.80, -1.25] | [-1.83, -1.25] | -0.0281 | [-0.0310, -0.0250] | [-0.0313, -0.0250] | -0.0272 | 0.0030 | 1.0000 | between |
| home | 41810 | 0.922 | 0.906 | -1.63 | [-1.92, -1.34] | [-1.92, -1.36] | -0.0292 | [-0.0323, -0.0260] | [-0.0323, -0.0263] | -0.0282 | 0.0030 | 1.0000 | between |

### F2 test season (2025-26)

#### Fair buckets

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| 0.80-0.85 | 13570 | 0.825 | 0.825 | 0.01 | [-0.42, 0.43] | [-0.39, 0.44] | -0.0182 | [-0.0233, -0.0132] | [-0.0230, -0.0131] | -0.0119 | 1.0000 | 1.0000 | between |
| 0.85-0.90 | 15170 | 0.875 | 0.864 | -1.09 | [-1.48, -0.73] | [-1.45, -0.76] | -0.0237 | [-0.0280, -0.0195] | [-0.0276, -0.0199] | -0.0237 | 0.0030 | 1.0000 | between |
| 0.90-0.95 | 17595 | 0.926 | 0.904 | -2.22 | [-2.50, -1.93] | [-2.47, -1.92] | -0.0343 | [-0.0374, -0.0313] | [-0.0371, -0.0312] | -0.0343 | 0.0030 | 1.0000 | severely_overpriced |
| 0.95-1.0 | 34194 | 0.978 | 0.961 | -1.75 | [-1.90, -1.58] | [-1.90, -1.60] | -0.0278 | [-0.0294, -0.0262] | [-0.0294, -0.0263] | -0.0278 | 0.0030 | 1.0000 | between |

#### Dimension: liquidity_tier

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| liquid | 45607 | 0.917 | 0.905 | -1.19 | [-1.48, -0.91] | [-1.48, -0.90] | -0.0247 | [-0.0278, -0.0216] | [-0.0279, -0.0216] | -0.0236 | 0.0030 | 1.0000 | between |
| mid | 22276 | 0.925 | 0.910 | -1.54 | [-1.94, -1.14] | [-1.92, -1.14] | -0.0279 | [-0.0322, -0.0237] | [-0.0320, -0.0237] | -0.0271 | 0.0030 | 1.0000 | between |
| thin | 12638 | 0.931 | 0.910 | -2.11 | [-2.60, -1.58] | [-2.64, -1.59] | -0.0338 | [-0.0390, -0.0282] | [-0.0394, -0.0283] | -0.0330 | 0.0030 | 1.0000 | severely_overpriced |

#### Dimension: market

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| ast | 17933 | 0.936 | 0.915 | -2.14 | [-2.47, -1.76] | [-2.46, -1.82] | -0.0338 | [-0.0373, -0.0298] | [-0.0372, -0.0305] | -0.0331 | 0.0030 | 1.0000 | severely_overpriced |
| pts | 20903 | 0.879 | 0.864 | -1.57 | [-1.96, -1.12] | [-1.99, -1.13] | -0.0308 | [-0.0353, -0.0258] | [-0.0355, -0.0259] | -0.0289 | 0.0030 | 1.0000 | between |
| reb | 25254 | 0.934 | 0.921 | -1.33 | [-1.65, -1.01] | [-1.65, -1.02] | -0.0253 | [-0.0287, -0.0220] | [-0.0287, -0.0220] | -0.0247 | 0.0030 | 1.0000 | between |
| tpm | 16431 | 0.940 | 0.934 | -0.64 | [-0.94, -0.34] | [-0.91, -0.36] | -0.0178 | [-0.0210, -0.0146] | [-0.0207, -0.0149] | -0.0173 | 0.0030 | 1.0000 | between |

#### Dimension: cv_bin

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| high | 25386 | 0.930 | 0.917 | -1.32 | [-1.69, -0.95] | [-1.68, -0.97] | -0.0255 | [-0.0293, -0.0215] | [-0.0292, -0.0217] | -0.0247 | 0.0030 | 1.0000 | between |
| low | 27665 | 0.912 | 0.895 | -1.67 | [-2.03, -1.32] | [-2.03, -1.31] | -0.0301 | [-0.0340, -0.0264] | [-0.0341, -0.0263] | -0.0289 | 0.0030 | 1.0000 | between |
| mid | 27402 | 0.924 | 0.911 | -1.28 | [-1.64, -0.94] | [-1.58, -0.97] | -0.0253 | [-0.0291, -0.0217] | [-0.0285, -0.0219] | -0.0244 | 0.0030 | 1.0000 | between |

#### Dimension: phase

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| early | 19671 | 0.922 | 0.906 | -1.59 | [-1.99, -1.21] | [-1.99, -1.18] | -0.0288 | [-0.0330, -0.0247] | [-0.0331, -0.0244] | -0.0278 | 0.0030 | 1.0000 | between |
| late | 19883 | 0.921 | 0.907 | -1.39 | [-1.88, -0.92] | [-1.79, -0.97] | -0.0267 | [-0.0320, -0.0216] | [-0.0309, -0.0221] | -0.0257 | 0.0030 | 1.0000 | between |
| mid | 40975 | 0.922 | 0.908 | -1.37 | [-1.64, -1.09] | [-1.64, -1.09] | -0.0264 | [-0.0293, -0.0234] | [-0.0293, -0.0234] | -0.0254 | 0.0030 | 1.0000 | between |

#### Dimension: home_away

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| away | 40616 | 0.922 | 0.910 | -1.15 | [-1.43, -0.86] | [-1.39, -0.87] | -0.0240 | [-0.0270, -0.0209] | [-0.0266, -0.0210] | -0.0230 | 0.0030 | 1.0000 | between |
| home | 39905 | 0.922 | 0.904 | -1.72 | [-2.02, -1.39] | [-2.01, -1.41] | -0.0302 | [-0.0334, -0.0266] | [-0.0333, -0.0268] | -0.0292 | 0.0030 | 1.0000 | between |

### F3 forward real-ask sanity (2026-27 Dec-2026, zero refit)

#### Dimension: fair_bucket

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| 0.80-0.85 | 3138 | 0.821 | 0.801 | -1.96 | [-2.94, -0.91] | [-2.80, -1.06] | -0.0421 | [-0.0537, -0.0296] | [-0.0522, -0.0314] | -0.0356 | 0.0030 | 1.0000 | between |
| 0.85-0.90 | 5388 | 0.876 | 0.863 | -1.27 | [-1.85, -0.64] | [-1.84, -0.66] | -0.0257 | [-0.0321, -0.0185] | [-0.0321, -0.0187] | -0.0257 | 0.0030 | 1.0000 | between |
| 0.90-0.95 | 5354 | 0.931 | 0.916 | -1.46 | [-2.03, -0.93] | [-1.92, -0.96] | -0.0261 | [-0.0322, -0.0205] | [-0.0311, -0.0208] | -0.0261 | 0.0030 | 1.0000 | between |
| 0.95-1.0 | 6160 | 0.977 | 0.950 | -2.71 | [-3.27, -2.07] | [-3.22, -2.20] | -0.0376 | [-0.0433, -0.0311] | [-0.0428, -0.0324] | -0.0376 | 0.0030 | 1.0000 | severely_overpriced |

#### Dimension: market

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| ast | 647 | 0.896 | 0.858 | -3.84 | [-4.91, -2.46] | [-5.34, -2.34] | -0.0548 | [-0.0665, -0.0395] | [-0.0712, -0.0383] | -0.0534 | 0.0057 | 1.0000 | severely_overpriced |
| moneyline | 625 | 0.922 | 0.907 | -1.44 | [-2.68, -0.20] | [-2.77, -0.21] | -0.0271 | [-0.0406, -0.0139] | [-0.0415, -0.0139] | -0.0262 | 0.0324 | 1.0000 | between |
| pts | 829 | 0.889 | 0.879 | -0.94 | [-2.53, 0.94] | [-2.16, 0.38] | -0.0228 | [-0.0405, -0.0020] | [-0.0364, -0.0082] | -0.0216 | 0.3243 | 1.0000 | between |
| reb | 788 | 0.892 | 0.864 | -2.81 | [-4.83, -0.97] | [-4.28, -1.21] | -0.0437 | [-0.0661, -0.0232] | [-0.0600, -0.0259] | -0.0423 | 0.0057 | 1.0000 | severely_overpriced |
| spread | 8937 | 0.930 | 0.910 | -2.04 | [-2.53, -1.54] | [-2.52, -1.53] | -0.0331 | [-0.0381, -0.0277] | [-0.0380, -0.0277] | -0.0324 | 0.0030 | 1.0000 | severely_overpriced |
| total | 6669 | 0.901 | 0.883 | -1.78 | [-2.55, -0.94] | [-2.54, -0.92] | -0.0315 | [-0.0401, -0.0224] | [-0.0399, -0.0222] | -0.0305 | 0.0030 | 1.0000 | between |
| tpm | 934 | 0.894 | 0.878 | -1.62 | [-3.37, 0.53] | [-3.03, -0.34] | -0.0302 | [-0.0497, -0.0062] | [-0.0456, -0.0161] | -0.0290 | 0.1613 | 1.0000 | between |

#### Dimension: phase

| cell | n | fair | hit | err pp | err CI date | err CI gid | taker ROI | taker CI date | taker CI gid | maker ROI | qBH calib | qBH ROI | class |
|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|
| early | 16772 | 0.917 | 0.898 | -1.83 | [-2.32, -1.35] | [-2.24, -1.39] | -0.0315 | [-0.0367, -0.0262] | [-0.0358, -0.0266] | -0.0306 | 0.0030 | 1.0000 | between |
| mid | 3268 | 0.893 | 0.872 | -2.07 | [-3.24, -0.62] | [-2.90, -1.23] | -0.0352 | [-0.0485, -0.0190] | [-0.0444, -0.0259] | -0.0339 | 0.0140 | 1.0000 | severely_overpriced |


## Surgical regime-veto table (train-derived flags)

A cell is flagged on training rows only if train n >= 100 and train mean(hit - fair) < -0.02. Test columns show the same cell on the immediately following OOS test season.

| fold | dimension | cell | train n | train fair | train hit | train err pp | test n | test fair | test hit | test err pp |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | fair_bucket | 0.90-0.95 | 17359 | 0.926 | 0.898 | -2.85 | 18830 | 0.926 | 0.906 | -2.05 |
| F1 | fair_bucket | 0.95-1.0 | 33842 | 0.978 | 0.956 | -2.22 | 36095 | 0.978 | 0.961 | -1.74 |
| F1 | liquidity_tier | mid | 15763 | 0.928 | 0.904 | -2.37 | 32427 | 0.925 | 0.912 | -1.25 |
| F1 | liquidity_tier | thin | 12339 | 0.926 | 0.897 | -2.92 | 19853 | 0.930 | 0.911 | -1.84 |
| F1 | market | ast | 17363 | 0.936 | 0.906 | -2.96 | 19429 | 0.936 | 0.917 | -1.82 |
| F1 | market | player_reception_yds | 179 | 0.821 | 0.749 | -7.24 | 0 | NA | NA | NA |
| F1 | market | player_receptions | 167 | 0.819 | 0.784 | -3.50 | 0 | NA | NA | NA |
| F1 | market | pts | 20335 | 0.885 | 0.853 | -3.18 | 21872 | 0.881 | 0.861 | -2.05 |
| F1 | cv_bin | low | 25559 | 0.913 | 0.885 | -2.86 | 25325 | 0.912 | 0.891 | -2.10 |
| F1 | phase | early | 11285 | 0.924 | 0.893 | -3.16 | 18625 | 0.922 | 0.905 | -1.71 |
| F1 | phase | late | 24416 | 0.922 | 0.899 | -2.29 | 24046 | 0.922 | 0.903 | -1.90 |
| F1 | home_away | home | 38845 | 0.923 | 0.900 | -2.29 | 41810 | 0.922 | 0.906 | -1.63 |
| F2 | fair_bucket | 0.90-0.95 | 36189 | 0.926 | 0.902 | -2.43 | 17595 | 0.926 | 0.904 | -2.22 |
| F2 | liquidity_tier | thin | 32192 | 0.928 | 0.906 | -2.25 | 12638 | 0.931 | 0.910 | -2.11 |
| F2 | market | ast | 36792 | 0.936 | 0.912 | -2.36 | 17933 | 0.936 | 0.915 | -2.14 |
| F2 | market | player_reception_yds | 179 | 0.821 | 0.749 | -7.24 | 2 | 0.820 | 1.000 | 17.97 |
| F2 | market | player_receptions | 167 | 0.819 | 0.784 | -3.50 | 0 | NA | NA | NA |
| F2 | market | pts | 42207 | 0.883 | 0.857 | -2.59 | 20903 | 0.879 | 0.864 | -1.57 |
| F2 | cv_bin | low | 53820 | 0.913 | 0.889 | -2.41 | 27665 | 0.912 | 0.895 | -1.67 |
| F2 | phase | early | 29910 | 0.923 | 0.900 | -2.26 | 19671 | 0.922 | 0.906 | -1.59 |
| F2 | phase | late | 48462 | 0.922 | 0.901 | -2.10 | 19883 | 0.921 | 0.907 | -1.39 |
| F3 | fair_bucket | 0.90-0.95 | 53784 | 0.926 | 0.902 | -2.36 | 5354 | 0.931 | 0.916 | -1.46 |
| F3 | market | ast | 54725 | 0.936 | 0.913 | -2.29 | 647 | 0.896 | 0.858 | -3.84 |
| F3 | market | player_reception_yds | 181 | 0.821 | 0.751 | -6.97 | 0 | NA | NA | NA |
| F3 | market | player_receptions | 167 | 0.819 | 0.784 | -3.50 | 0 | NA | NA | NA |
| F3 | market | pts | 63110 | 0.882 | 0.859 | -2.25 | 829 | 0.889 | 0.879 | -0.94 |

## OOS regime-veto policy tests

Baseline = bet/evaluate all high-tail-NO test legs at fair (probability) and ask (execution). Veto policy = abstain (zero stake) on flagged legs and shift their full-universe probability by the train-derived cell calibration error. Delta metrics are policy minus baseline: negative Brier/log-loss delta is improvement, positive taker ROI delta is improvement.

### F1

| variant | n | vetoed | retained | base Brier | policy Brier | dBrier CI date | dBrier CI gid | base LL | policy LL | dLL CI date | dLL CI gid | base ROI | policy ROI | dROI CI date | dROI CI gid | qBH min |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|---:|---:|---|---|---:|
| VETO_FAIR_BUCKET | 84854 | 54925 | 29929 | 0.08213 | 0.08193 | [-0.00025, -0.00014] | [-0.00025, -0.00014] | 0.29554 | 0.29243 | [-0.00374, -0.00240] | [-0.00382, -0.00241] | -0.0286 | -0.0272 | [-0.0007, 0.0035] | [-0.0007, 0.0036] | 0.0030 |
| VETO_LIQUIDITY | 84854 | 52280 | 32574 | 0.08213 | 0.08207 | [-0.00015, 0.00002] | [-0.00014, 0.00001] | 0.29554 | 0.29352 | [-0.00266, -0.00135] | [-0.00267, -0.00134] | -0.0286 | -0.0309 | [-0.0050, 0.0006] | [-0.0053, 0.0005] | 0.0030 |
| VETO_MARKET | 84854 | 41301 | 43553 | 0.08213 | 0.08201 | [-0.00022, -0.00003] | [-0.00021, -0.00003] | 0.29554 | 0.29303 | [-0.00321, -0.00186] | [-0.00315, -0.00186] | -0.0286 | -0.0243 | [0.0028, 0.0061] | [0.0026, 0.0061] | 0.0030 |
| VETO_CV | 84854 | 25325 | 59529 | 0.08213 | 0.08201 | [-0.00018, -0.00006] | [-0.00018, -0.00005] | 0.29554 | 0.29376 | [-0.00230, -0.00130] | [-0.00231, -0.00124] | -0.0286 | -0.0260 | [0.0012, 0.0041] | [0.0013, 0.0040] | 0.0030 |
| VETO_PHASE | 84854 | 42671 | 42183 | 0.08213 | 0.08201 | [-0.00020, -0.00003] | [-0.00020, -0.00003] | 0.29554 | 0.29352 | [-0.00267, -0.00130] | [-0.00266, -0.00133] | -0.0286 | -0.0260 | [0.0004, 0.0048] | [0.0005, 0.0048] | 0.0030 |
| VETO_HOME_AWAY | 84854 | 41810 | 43044 | 0.08213 | 0.08202 | [-0.00017, -0.00005] | [-0.00018, -0.00005] | 0.29554 | 0.29382 | [-0.00222, -0.00120] | [-0.00228, -0.00116] | -0.0286 | -0.0281 | [-0.0015, 0.0026] | [-0.0015, 0.0027] | 0.0030 |
| VETO_COMBINED | 84854 | 84285 | 569 | 0.08213 | 0.08198 | [-0.00026, -0.00004] | [-0.00025, -0.00004] | 0.29554 | 0.29261 | [-0.00378, -0.00204] | [-0.00373, -0.00207] | -0.0286 | -0.0161 | [-0.0066, 0.0328] | [-0.0050, 0.0309] | 0.0030 |

### F2

| variant | n | vetoed | retained | base Brier | policy Brier | dBrier CI date | dBrier CI gid | base LL | policy LL | dLL CI date | dLL CI gid | base ROI | policy ROI | dROI CI date | dROI CI gid | qBH min |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|---:|---:|---|---|---:|
| VETO_FAIR_BUCKET | 80529 | 17595 | 62934 | 0.08149 | 0.08138 | [-0.00014, -0.00008] | [-0.00014, -0.00008] | 0.29436 | 0.29322 | [-0.00136, -0.00091] | [-0.00137, -0.00093] | -0.0270 | -0.0250 | [0.0016, 0.0025] | [0.0016, 0.0026] | 0.0030 |
| VETO_LIQUIDITY | 80529 | 12638 | 67891 | 0.08149 | 0.08142 | [-0.00011, -0.00004] | [-0.00011, -0.00004] | 0.29436 | 0.29307 | [-0.00161, -0.00095] | [-0.00161, -0.00096] | -0.0270 | -0.0258 | [0.0002, 0.0024] | [0.0003, 0.0022] | 0.0030 |
| VETO_MARKET | 80529 | 38838 | 41691 | 0.08149 | 0.08135 | [-0.00022, -0.00006] | [-0.00022, -0.00007] | 0.29436 | 0.29181 | [-0.00308, -0.00199] | [-0.00308, -0.00200] | -0.0270 | -0.0224 | [0.0028, 0.0066] | [0.0029, 0.0064] | 0.0030 |
| VETO_CV | 80529 | 27665 | 52864 | 0.08149 | 0.08141 | [-0.00014, -0.00002] | [-0.00014, -0.00002] | 0.29436 | 0.29274 | [-0.00211, -0.00113] | [-0.00211, -0.00114] | -0.0270 | -0.0254 | [-0.0001, 0.0033] | [0.0000, 0.0033] | 0.0030 |
| VETO_PHASE | 80529 | 39554 | 40975 | 0.08149 | 0.08140 | [-0.00015, -0.00002] | [-0.00016, -0.00002] | 0.29436 | 0.29259 | [-0.00231, -0.00120] | [-0.00240, -0.00122] | -0.0270 | -0.0264 | [-0.0016, 0.0028] | [-0.0015, 0.0028] | 0.0030 |
| VETO_HOME_AWAY | 80529 | 0 | 80529 | 0.08149 | 0.08148 | [-0.00001, -0.00000] | [-0.00001, -0.00000] | 0.29436 | 0.29399 | [-0.00043, -0.00029] | [-0.00043, -0.00029] | -0.0270 | -0.0270 | [0.0000, 0.0000] | [0.0000, 0.0000] | 0.0030 |
| VETO_COMBINED | 80529 | 70811 | 9718 | 0.08149 | 0.08136 | [-0.00021, -0.00004] | [-0.00021, -0.00003] | 0.29436 | 0.29146 | [-0.00359, -0.00221] | [-0.00359, -0.00210] | -0.0270 | -0.0227 | [0.0006, 0.0084] | [0.0002, 0.0082] | 0.0030 |

### F3

| variant | n | vetoed | retained | base Brier | policy Brier | dBrier CI date | dBrier CI gid | base LL | policy LL | dLL CI date | dLL CI gid | base ROI | policy ROI | dROI CI date | dROI CI gid | qBH min |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|---:|---:|---|---|---:|
| VETO_FAIR_BUCKET | 20040 | 5354 | 14686 | 0.09213 | 0.09209 | [-0.00010, 0.00004] | [-0.00010, 0.00002] | 0.32797 | 0.32769 | [-0.00071, 0.00023] | [-0.00068, 0.00011] | -0.0321 | -0.0343 | [-0.0035, -0.0010] | [-0.0035, -0.0009] | 0.2860 |
| VETO_MARKET | 20040 | 1476 | 18564 | 0.09213 | 0.09209 | [-0.00008, 0.00001] | [-0.00007, 0.00000] | 0.32797 | 0.32768 | [-0.00057, -0.00001] | [-0.00056, -0.00003] | -0.0321 | -0.0317 | [-0.0005, 0.0012] | [-0.0006, 0.0013] | 0.0535 |
| VETO_PHASE | 20040 | 0 | 20040 | 0.09213 | 0.09213 | [-0.00000, -0.00000] | [-0.00000, -0.00000] | 0.32797 | 0.32797 | [-0.00000, -0.00000] | [-0.00000, -0.00000] | -0.0321 | -0.0321 | [0.0000, 0.0000] | [0.0000, 0.0000] | 0.0030 |
| VETO_COMBINED | 20040 | 6408 | 13632 | 0.09213 | 0.09205 | [-0.00017, 0.00002] | [-0.00016, -0.00001] | 0.32797 | 0.32733 | [-0.00123, -0.00001] | [-0.00114, -0.00012] | -0.0321 | -0.0333 | [-0.0031, 0.0005] | [-0.0031, 0.0004] | 0.0577 |


## Multiplicity and gates

- Full inference family size: 207 tests (all decomposition cells in F1/F2/F3 x 3 metrics + all veto variants x folds x 3 metrics). BH q <= 0.05 count: 84. Holm q <= 0.05 count: 0.
- EDGE gate: FAIL (qualifying cells: 0).
- DEPLOYABLE FIX gate: PASS (qualifying variants: 1).
- Verdict: **DEPLOYABLE FIX**.

## Limitations

- High-tail-NO (fair >= 0.80) is almost entirely NBA (243286 of 244119 rows); NFL/NHL/NCAAB cells are not estimable with n>=50 after splitting by fold/dimension.
- nbooks_all, home and f_mean/f_sd exist only for NBA; liquidity, CV and home/away decomposition is NBA-only.
- Historical ask is a translated consensus proxy, not a real Kalshi ask; F3 Dec-2026 real-ask rows have no nbooks/CV/home fields.
- Panel ends at regular-season dates for NBA/NHL/NFL; the playoff calendar phase is populated only for NCAAB (and has negligible high-tail-NO n), so playoff regime inference is not possible.
- Calendar phase windows are fixed ex-ante calendar definitions, not estimated quantities.
- F3 Dec-2026 real-ask legs lack nbooks/CV/home fields and are dominated by NCAAB spread/total markets absent from the historical high-tail-NO train cells; its failure to confirm the F1+F2 market veto improvement is an important caveat for deployment.
- FBQ-286's 0.923 fair / 0.902 hit used a fair<0.98 valid mask; this study follows the prompt's [0.95,1.0) upper bucket, so raw overall means differ slightly (see data.fbq286_reconciliation).

## Artifacts

- `fbq326_high_tail_no_overpricing_regime_decomposition_liquidity_variance.py` — self-contained study script.
- `fbq326_high_tail_no_overpricing_regime_decomposition_liquidity_variance.json` — full JSON summary (decomposition, veto, CIs, multiplicity).
- `fbq326_high_tail_no_overpricing_regime_decomposition_liquidity_variance.md` — this report.
- Inputs (read-only): `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `fs_parlay_forward_legs.parquet`.

