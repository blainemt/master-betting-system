# FBQ-449 — Heteroscedastic CQR vs Venn-Abers vs Beta/Temperature Calibration Across 4 Sports

**Verdict: NO EDGE** | `EDGE=False`, `DEPLOYABLE_FIX=False` | **Confidence: HIGH** | B=60 game/date-clustered bootstrap, BH q + Holm p over 162 tests (BH<=0.05: 0, Holm<=0.05: 0)

## 0. Strongest counterargument, tested head-on

**Claim:** Added variance-model parameters widen intervals too much and starve trade volume.

- Heteroscedastic CQR interval width vs homoscedastic split-conformal (V1): mean ratio **1.003x** (min 0.875x, max 1.111x) across 7 sport×fold cells; 80% coverage V1=0.796 vs CQR-het=0.809.

- Trade-volume starvation under the LCB gates: mean selected fraction **4.36%** (max 44.09%); 27/72 gated ROI cells selected **zero** legs.

Both halves of the counterargument are therefore quantified below; the verdict is decided by whether any CQR/Venn-Abers sleeve clears the multiplicity-corrected ROI gate in F1 **and** F2 **and** F3 while still improving ECE/Brier.

## 1. Data, splits, guardrail compliance

| Item | Value |
|---|---|
| `train_seasons` | 2023-24, 2024-25 |
| `test_seasons` | 2024-25, 2025-26, 2026-12 (F3) |
| F1 | train 2023-24 -> test 2024-25 (NCAAB skipped: no 2023-24 season) |
| F2 | train 2023-24+2024-25 -> test 2025-26 (NCAAB train 2024-25) |
| F3 train | pre-Dec-2026 production-scored rows (Nov 28-29 excluded) (n_excl Nov 28-29 = 184) |
| F3 test | Dec-2026 real Kalshi asks |
| Synthetic-ask ban | translated_main_fair (fair == ask) excluded from every ROI/EDGE number; historical asks are real-vig consensus_main / book_contract / book_game_contract (ask > fair, fair_yes + fair_no == 1) |
| F3 price source | real Kalshi asks (quote_time_log bid/ask + fs_parlay_forward_legs kalshi_ask) |
| ET slate dates | every UTC timestamp converted with tz_convert('America/New_York') before date use; no [:10] slicing of raw UTC |
| Fees | ceil(0.07*p*(1-p)*100)/100 exact cent-rounded per contract |
| Liquidity | F3 primary panel: real Kalshi bid/ask spread <= 0.05 at the T-60m pre-tip entry |
| Bootstrap | date and date|gid clustered 95% CIs, B=60 |
| Multiplicity | Benjamini-Hochberg q and Holm adjusted p across all tests |
| SQLite | NONE (no *.db opened) |
| Maker | no maker ROI/EDGE claim; FBQ-400 maker_fill_simulator.py audit on fbq404_work/shadow_sim.parquet reported as auxiliary fill-conditional adverse-selection reference |

### F3 coverage (CoS-064 guardrail 2)

| Source | ET dates | legs/tickers | range |
|---|---:|---:|---|
| quote_time_log (spread<=0.05, T-60m entry) | 17 | 50988 | 2026-12-03..2026-12-23 |
| results.jsonl settled (UTC->ET) | 22 | 30434 | 2026-12-02..2026-12-24 |
| fs_parlay_forward_legs Dec | 16 | 23965 | 2026-12-01..2026-12-16 |
| **Gate (15+ dates AND 23k+ legs)** | dates=True legs=True | **True** | |

## 2. Probability calibration (OOS, 10 equal-mass ECE bins)

Every cell is evaluated strictly out-of-sample; CIs are date-clustered 95% bootstrap (game/date-clustered companion reported in the JSON).

| Cell | n | ECE raw | ECE Platt | ECE Beta | ECE Temp | ECE Isotonic | ECE Venn-Abers | Brier Platt | Brier Venn-Abers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA|F1 | 50512 | 0.0332 | 0.0036 | 0.0036 | 0.0037 | 0.0083 | 0.0079 | 0.2466 | 0.2467 |
| NHL|F1 | 6070 | 0.1096 | 0.0370 | 0.0370 | 0.0370 | 0.0206 | 0.0262 | 0.2492 | 0.2491 |
| NFL|F1 | 27650 | 0.0456 | 0.0194 | 0.0195 | 0.0194 | 0.0164 | 0.0114 | 0.2410 | 0.2409 |
| NBA|F2 | 47950 | 0.0162 | 0.0061 | 0.0060 | 0.0062 | 0.0055 | 0.0064 | 0.2458 | 0.2459 |
| NHL|F2 | 6186 | 0.0612 | 0.0182 | 0.0182 | 0.0180 | 0.0112 | 0.0142 | 0.2452 | 0.2454 |
| NFL|F2 | 29168 | 0.0205 | 0.0183 | 0.0183 | 0.0183 | 0.0172 | 0.0177 | 0.2419 | 0.2423 |
| NCAAB|F2 | 33944 | 0.0285 | 0.0143 | 0.0143 | 0.0140 | 0.0104 | 0.0115 | 0.2279 | 0.2281 |
| F3|qtl | 50988 | 0.0129 | 0.0606 | 0.0702 | 0.0557 | 0.0561 | 0.0588 | 0.1373 | 0.1392 |
| F3|forward_legs | 23807 | 0.0106 | 0.0313 | 0.0262 | 0.0351 | 0.0240 | 0.0248 | 0.1537 | 0.1536 |

Selected date- and game-clustered 95% CIs (Platt vs Venn-Abers):

| Cell | ECE Platt CI | ECE VA CI (date) | ECE VA CI (gid) | Brier Platt CI | Brier VA CI (date) |
|---|---|---|---|---|---|
| NBA|F1 | [0.0041, 0.0108] | [0.0055, 0.0123] | [0.0058, 0.0131] | [0.2459, 0.2473] | [0.2460, 0.2473] |
| NHL|F1 | [0.0211, 0.0574] | [0.0192, 0.0389] | [0.0193, 0.0383] | [0.2455, 0.2512] | [0.2462, 0.2514] |
| NFL|F1 | [0.0157, 0.0285] | [0.0078, 0.0193] | [0.0089, 0.0220] | [0.2389, 0.2430] | [0.2384, 0.2434] |
| NBA|F2 | [0.0042, 0.0123] | [0.0052, 0.0107] | [0.0051, 0.0130] | [0.2452, 0.2465] | [0.2452, 0.2467] |
| NHL|F2 | [0.0143, 0.0375] | [0.0121, 0.0280] | [0.0112, 0.0247] | [0.2430, 0.2474] | [0.2428, 0.2479] |
| NFL|F2 | [0.0137, 0.0245] | [0.0115, 0.0262] | [0.0121, 0.0247] | [0.2398, 0.2440] | [0.2402, 0.2440] |

## 3. Interval quality: quantile LightGBM + CQR (rcWIS vs V1 split-conformal)

| Fold | Method | rcWIS | PFVA | Strata | by sport (WIS ratio) |
|---|---|---:|---:|---:|---|
| F1 | raw_q | 0.9175 | +0.0825 | 3 | NBA=0.884, NHL=0.960, NFL=0.910 |
| F1 | cqr_hom | 0.9081 | +0.0919 | 3 | NBA=0.882, NHL=0.951, NFL=0.893 |
| F1 | cqr_het | 0.9116 | +0.0884 | 3 | NBA=0.881, NHL=0.957, NFL=0.899 |
| F2 | raw_q | 0.9326 | +0.0674 | 4 | NBA=0.887, NHL=0.938, NFL=0.900, NCAAB=1.010 |
| F2 | cqr_hom | 0.9268 | +0.0732 | 4 | NBA=0.887, NHL=0.937, NFL=0.893, NCAAB=0.994 |
| F2 | cqr_het | 0.9276 | +0.0724 | 4 | NBA=0.887, NHL=0.937, NFL=0.892, NCAAB=0.998 |

| Cell | width V1 | width CQR-hom | width CQR-het | cov80 V1 | cov80 CQR-het |
|---|---:|---:|---:|---:|---:|
| NBA|F1 | 7.248 | 7.346 | 7.655 | 0.802 | 0.810 |
| NHL|F1 | 3.296 | 2.920 | 3.047 | 0.820 | 0.817 |
| NFL|F1 | 50.961 | 41.854 | 53.743 | 0.774 | 0.805 |
| NBA|F2 | 7.055 | 7.388 | 7.388 | 0.793 | 0.797 |
| NHL|F2 | 3.062 | 2.633 | 2.678 | 0.815 | 0.825 |
| NFL|F2 | 54.881 | 45.882 | 52.188 | 0.796 | 0.810 |
| NCAAB|F2 | 28.163 | 29.912 | 31.284 | 0.770 | 0.797 |

## 4. Edge-gated taker ROI (LCB - ask >= +2c / +4c, exact cent Kalshi taker fee)

| Cell | LCB method | gate | n sel | sel rate | ROI post-fee | date 95% CI | gid 95% CI | p(ROI<=0) |
|---|---|---:|---:|---:|---:|---|---|---:|
| NBA|F1 | conf_hom | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NBA|F1 | conf_het | 2c | 1 | +0.00% | +49.59% | n/a | n/a |  |
| NBA|F1 | va_lower | 2c | 5501 | +10.89% | -9.32% | [-11.87%, -6.21%] | n/a | 1.0000 |
| NBA|F1 | va_lower | 4c | 2741 | +5.43% | -9.92% | [-13.22%, -5.39%] | n/a | 1.0000 |
| NBA|F1 | cal_conf_het | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NHL|F1 | conf_hom | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NHL|F1 | conf_het | 2c | 4 | +0.07% | +28.48% | [-32.84%, +115.80%] | n/a | 0.1148 |
| NHL|F1 | conf_het | 4c | 4 | +0.07% | +28.48% | [-36.27%, +115.99%] | n/a | 0.2623 |
| NHL|F1 | va_lower | 2c | 1489 | +24.53% | -8.40% | [-14.77%, -3.62%] | n/a | 1.0000 |
| NHL|F1 | va_lower | 4c | 1104 | +18.19% | -11.41% | [-16.32%, -6.02%] | n/a | 1.0000 |
| NHL|F1 | cal_conf_het | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NFL|F1 | conf_hom | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NFL|F1 | conf_het | 2c | 84 | +0.30% | +64.12% | [+24.22%, +84.14%] | n/a | 0.0164 |
| NFL|F1 | conf_het | 4c | 64 | +0.23% | +65.26% | [+35.42%, +89.00%] | n/a | 0.0164 |
| NFL|F1 | va_lower | 2c | 5038 | +18.22% | +0.81% | [-2.33%, +3.67%] | n/a | 0.3607 |
| NFL|F1 | va_lower | 4c | 3997 | +14.46% | +2.82% | [-1.57%, +7.74%] | n/a | 0.0984 |
| NFL|F1 | cal_conf_het | 2c | 26 | +0.09% | +76.10% | [+38.40%, +100.36%] | n/a | 0.0164 |
| NFL|F1 | cal_conf_het | 4c | 17 | +0.06% | +81.08% | [+15.82%, +124.61%] | n/a | 0.0328 |
| NBA|F2 | conf_hom | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NBA|F2 | conf_het | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NBA|F2 | va_lower | 2c | 3117 | +6.50% | -5.82% | [-9.26%, -1.73%] | n/a | 1.0000 |
| NBA|F2 | va_lower | 4c | 1147 | +2.39% | -7.78% | [-14.07%, -2.63%] | n/a | 1.0000 |
| NBA|F2 | cal_conf_het | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NHL|F2 | conf_hom | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NHL|F2 | conf_het | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NHL|F2 | va_lower | 2c | 1481 | +23.94% | -7.97% | [-12.31%, -2.08%] | n/a | 1.0000 |
| NHL|F2 | va_lower | 4c | 1065 | +17.22% | -9.51% | [-15.15%, -4.65%] | n/a | 1.0000 |
| NHL|F2 | cal_conf_het | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NFL|F2 | conf_hom | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NFL|F2 | conf_het | 2c | 85 | +0.29% | +61.33% | [+36.56%, +75.66%] | n/a | 0.0164 |
| NFL|F2 | conf_het | 4c | 67 | +0.23% | +76.17% | [+67.32%, +80.33%] | n/a | 0.0164 |
| NFL|F2 | va_lower | 2c | 6144 | +21.06% | +6.00% | [+2.57%, +9.41%] | n/a | 0.0328 |
| NFL|F2 | va_lower | 4c | 4154 | +14.24% | +10.89% | [+7.09%, +14.38%] | n/a | 0.0164 |
| NFL|F2 | cal_conf_het | 2c | 50 | +0.17% | +79.81% | [+76.12%, +83.94%] | n/a | 0.0164 |
| NFL|F2 | cal_conf_het | 4c | 37 | +0.13% | +78.48% | [+72.97%, +82.19%] | n/a | 0.0164 |
| NCAAB|F2 | conf_hom | 2c | 0 | +0.00% | n/a | n/a | n/a |  |
| NCAAB|F2 | conf_het | 2c | 45 | +0.13% | -5.33% | [-18.74%, +5.28%] | n/a | 0.8197 |
| NCAAB|F2 | conf_het | 4c | 12 | +0.04% | -3.80% | [-37.32%, +15.15%] | n/a | 0.5902 |
| NCAAB|F2 | va_lower | 2c | 4672 | +13.76% | -3.48% | [-5.99%, -0.75%] | n/a | 1.0000 |
| NCAAB|F2 | va_lower | 4c | 3340 | +9.84% | -4.02% | [-7.59%, -0.91%] | n/a | 1.0000 |
| NCAAB|F2 | cal_conf_het | 2c | 19 | +0.06% | +34.59% | [-29.29%, +115.65%] | n/a | 0.3279 |
| NCAAB|F2 | cal_conf_het | 4c | 3 | +0.01% | +12.43% | [+9.17%, +15.68%] | n/a | 0.0164 |
| F3|qtl | conf_hom | 2c | 1 | +0.00% | -100.00% | n/a | n/a |  |
| F3|qtl | conf_hom | 4c | 1 | +0.00% | -100.00% | n/a | n/a |  |
| F3|qtl | conf_het | 2c | 17 | +0.03% | -45.21% | [-86.96%, +16.35%] | n/a | 0.9180 |
| F3|qtl | conf_het | 4c | 13 | +0.03% | -38.94% | [-84.59%, +20.24%] | n/a | 0.8852 |
| F3|qtl | va_lower | 2c | 22481 | +44.09% | -14.22% | [-16.56%, -11.76%] | n/a | 1.0000 |
| F3|qtl | va_lower | 4c | 19072 | +37.40% | -14.59% | [-17.20%, -12.05%] | n/a | 1.0000 |
| F3|qtl | cal_conf_het | 2c | 9 | +0.02% | -86.15% | [-100.00%, -72.26%] | n/a | 1.0000 |
| F3|qtl | cal_conf_het | 4c | 5 | +0.01% | -100.00% | [-100.00%, -100.00%] | n/a | 1.0000 |
| F3|forward_legs | conf_hom | 2c | 4 | +0.02% | -100.00% | [-100.00%, -100.00%] | n/a | 1.0000 |
| F3|forward_legs | conf_hom | 4c | 4 | +0.02% | -100.00% | [-100.00%, -100.00%] | n/a | 1.0000 |
| F3|forward_legs | conf_het | 2c | 31 | +0.13% | -24.41% | [-73.70%, +18.57%] | n/a | 0.8689 |
| F3|forward_legs | conf_het | 4c | 22 | +0.09% | -31.57% | [-84.14%, +29.14%] | n/a | 0.8852 |
| F3|forward_legs | va_lower | 2c | 3899 | +16.38% | -5.15% | [-11.07%, +0.17%] | n/a | 0.9672 |
| F3|forward_legs | va_lower | 4c | 3086 | +12.96% | -4.92% | [-12.82%, -1.19%] | n/a | 0.9836 |
| F3|forward_legs | cal_conf_het | 2c | 17 | +0.07% | -59.76% | [-79.38%, -6.66%] | n/a | 0.9836 |
| F3|forward_legs | cal_conf_het | 4c | 13 | +0.05% | -70.06% | [-89.93%, -15.90%] | n/a | 1.0000 |

## 5. Multiplicity (BH q and Holm p)

- Tests: **162** (calibration 90, ROI 72); BH q<=0.05: **0**; Holm p<=0.05: **0**.
- Survivors of strict Holm p<=0.05: **0**.

## 6. Gates

### DEPLOYABLE FIX gate
- Requirement: OOS ECE drop >=25% AND Brier improvement >=0.0015 vs Platt in >=2 sports with BH q<=0.05
- Sports passing: **0** / 4 -> **FAIL**
  - NBA: ece=None brier=None passes=False
  - NHL: ece=None brier=None passes=False
  - NFL: ece=None brier=None passes=False
  - NCAAB: ece=None brier=None passes=False

### EDGE gate
- Requirement: positive post-fee taker ROI with BH q<=0.05 AND Holm p<=0.05 AND positive lower date-clustered 95% CI in F1, F2 and F3 (F3 primary = quote_time_log panel)
- Passing sleeves: **[]** -> **FAIL**
  - conf_hom|g2: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': -9, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': -9, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -1.0, 'cells_pass': []}
  - conf_hom|g4: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': -9, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': -9, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -1.0, 'cells_pass': []}
  - conf_het|g2: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': 0.6412393176073024, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': 0.6133167574112582, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -0.4520737061713239, 'cells_pass': []}
  - conf_het|g4: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': 0.6525999092986021, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': 0.7617016615745261, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -0.38937802946263367, 'cells_pass': []}
  - va_lower|g2: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': 0.00811518827956094, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': 0.05995119773406933, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -0.14224826476031585, 'cells_pass': []}
  - va_lower|g4: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': 0.02815390673421855, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': 0.10889629592760874, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -0.14591384369942342, 'cells_pass': []}
  - cal_conf_het|g2: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': 0.7610404490151603, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': 0.7981236565481161, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -0.86154488347651, 'cells_pass': []}
  - cal_conf_het|g4: F1={'n_cells': 3, 'n_pass': 0, 'best_roi': 0.8108128544252091, 'cells_pass': []} F2={'n_cells': 4, 'n_pass': 0, 'best_roi': 0.7847824237837109, 'cells_pass': []} F3={'n_cells': 1, 'n_pass': 0, 'best_roi': -1.0, 'cells_pass': []}

## 7. Auxiliary: sanctioned fill-conditional maker adverse-selection audit

| Band | limit | n | fill rate | AS vs unfilled (pp) | date 95% CI (pp) |
|---|---|---:|---:|---:|---|
| 40_65 | bid | 1436 | 20.61% | +0.01 | [-7.9330, 8.9857] |
| 40_65 | bid1c | 1436 | 29.25% | -1.17 | [-7.0469, 5.2425] |
| 65_90 | bid | 3119 | 14.78% | -2.15 | [-5.1489, 0.3318] |
| 65_90 | bid1c | 3119 | 27.61% | -0.04 | [-1.8910, 1.9889] |

FBQ-400 sanctioned fill-conditional adverse-selection audit; auxiliary reference only, NO maker ROI/EDGE claim is made.
No maker ROI or EDGE claim is derived from this audit.

## 8. Verdict

**NO EDGE**

### Why it worked/failed

No CQR/Venn-Abers gated taker sleeve produced a positive, multiplicity-corrected (BH q<=0.05 and Holm p<=0.05) post-fee ROI with a positive lower date-clustered 95% CI simultaneously in F1, F2 and F3, and the deployable-fix bar (>=25% ECE reduction **and** >=0.0015 Brier improvement vs Platt in >=2 sports at BH q<=0.05) was not met on both criteria everywhere.

### Limitations

- Historical prices are real-vig book consensus/contract prices, not executable Kalshi asks; only F3 rows carry real Kalshi asks.
- The F3 calibrator is transferred from all pre-Dec-2026 production-scored rows (NCAAB seasons 2024-25/2025-26 + Nov-2026 forward legs excl. Nov 28-29); NBA/NFL have no pre-Dec production-score rows, so those sports use a cross-sport pooled calibrator (raw production score is also reported).
- Venn-Abers is implemented over100 equal-count score bins (binned isotonic), not per-point isotonic.
- The quote_time_log F3 panel covers Dec 3-24 2026 ET; the forward-legs panel covers Dec 1-16 2026; NFL appears only in the quote_time_log panel.
- Conformal exchangeability across seasons is assumed; within-season drift is not modelled.

## 9. Artifacts

- `fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.py`, `fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.json`, `fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.md`
- `fbq449_oos_predictions.parquet` with `train_seasons` (2023-24, 2024-25, pre-Dec-2026 production-scored rows) and `test_seasons` (2024-25, 2025-26, 2026-12) logged per row.
- 5-line summary appended to `MASTER_FINDINGS.md`.

## 10. 5-line summary

1. Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); F3 coverage gate dates=True legs=True (quote_time_log 17 ET dates / 50988 ticker-sides; forward legs 16 dates / 23965 legs).
2. Calibration: 162 tests, BH q<=0.05=0, Holm p<=0.05=0; deployable-fix gate passes in 0/4 sports; strongest ECE cell NHL|F1 Platt 0.0370 -> Venn-Abers 0.0262.
3. Intervals: rcWIS vs V1 split-conformal = F1|raw_q=0.9175, F1|cqr_hom=0.9081, F1|cqr_het=0.9116, F2|raw_q=0.9326; mean CQR-het/V1 interval width ratio 1.003x with 80% coverage 0.809 vs V1 0.796.
4. Edge gate: passing gated taker sleeves = [] (need positive post-fee ROI with BH q<=0.05 AND Holm p<=0.05 AND positive lower date-clustered CI in F1, F2 and F3); zero-selection gated cells = 27/72 (volume-starvation counterargument quantified).
5. Artifacts: `fbq449_heteroscedastic_cqr_venn_abers_beta_calibration_shootout.py`, `.json`, `.md`, `fbq449_oos_predictions.parquet`; translated_main_fair excluded, no maker ROI/EDGE claim, no SQLite writes, no bets/APIs/secrets/git push.
