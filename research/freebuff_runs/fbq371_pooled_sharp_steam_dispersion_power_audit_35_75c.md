# FBQ-371 — Pooled Sharp-Steam Magnitude & Cross-Book Dispersion Regime Audit (35–75c)

**Verdict: NO EDGE**  
Generated: 2026-12-23T12:29:24  
Band: ask in [0.35, 0.75], spread<=0.05, one row per parlay leg side. Read-only inputs only. Bootstrap B=1000, date- and gid-clustered.  
EDGE=False, DEPLOYABLE_FIX=False

## 1. What was tested

- **Hypothesis:** sharp-book steam (|delta|>=4/6/8pp) that the soft-book composite has not absorbed (<50% repriced) predicts positive post-fee value in the 35–75c ask band, and a 3-term logistic response model `logit(win)=logit(ask)+b1*delta_sharp_stale+b2*book_dispersion+b3*log1p(lead_min)` captures it with enough power to decide.
- **Isotonic alternative:** nonparametric monotone recalibration of the logistic response score fit on all train band rows, evaluated OOS on Brier and log-loss vs the ask.
- **Steam source:** read-only `file:data/odds_hist.db?mode=ro`; sharp books ['betonlineag', 'fanduel']. Cross-book dispersion = IQR/std of vig-free over probability across all quoting books at the steam snapshot.
- **Panel:** `fs_parlay_legs.parquet` NBA/NHL/NFL legs; event_id→gid mapping from `fs_nba_base.parquet` (NBA) and the verified `fs_nhl_contracts_features.parquet` / `fs_nfl_contracts_features.parquet` (the only read-only parquet files carrying the NHL/NFL event_id↔gid keys).
- **Folds:** strict chronological walk-forward; F1 train 2023-24 → test 2024-25; F2 train 2023-24+2024-25 → test 2025-26. Nov 28–29 excluded everywhere. Zero gid/date overlap asserted.
- **Fees:** exact Kalshi taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.

## 2. Steam inventory (odds_hist → leg events)

| Threshold | dedup events | stale_soft | by sport | median |Δ| | median lead min | median books | median disp IQR (bp) |
|---|---:|---:|---|---:|---:|---:|---:|
| th4pp | 1360 | 733 | {'basketball_nba': 754, 'icehockey_nhl': 307, 'americanfootball_nfl': 299} | 5.9pp | 9 | 7.0 | 212 |
| th6pp | 669 | 352 | {'basketball_nba': 310, 'icehockey_nhl': 200, 'americanfootball_nfl': 159} | 12.3pp | 9 | 7.0 | 220 |
| th8pp | 428 | 233 | {'basketball_nba': 155, 'icehockey_nhl': 154, 'americanfootball_nfl': 119} | 18.7pp | 9 | 7.0 | 229 |

## 3. Panel and folds

| Sport | Band rows | With steam | Stale | Seasons | Date range |
|---|---:|---:|---:|---|---|
| NBA | 357058 | 2165 | 1386 | {'2024-25': 123666, '2025-26': 118674, '2023-24': 114718} | 2023-10-24 → 2026-04-12 |
| NHL | 18669 | 208 | 141 | {'2023-24': 6700, '2025-26': 6034, '2024-25': 5935} | 2023-10-10 → 2026-04-16 |
| NFL | 74494 | 441 | 306 | {'2025-26': 28941, '2024-25': 23964, '2023-24': 21589} | 2023-09-07 → 2026-01-04 |

| Fold | Train rows | Train steam | Train stale | Test rows | Test steam | Test stale | gid ovl | date ovl |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 143007 | 13 | 11 | 153565 | 802 | 497 | 0 | 0 |
| F2 | 296572 | 815 | 508 | 153649 | 1999 | 1325 | 0 | 0 |

## 4. Primary pre-registered tests (12)

| ID | Test | n | events | ask | hit | effect | date 95% CI | gid 95% CI | p(date) | BH q | Holm | pass BH |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| T01 | ROI_taker_F1 | 150 | 59 | 0.590 | 0.660 | +8.132% | [-12.02%, +23.92%] | [-10.55%, +23.05%] | 0.2058 | 0.3372 | 1.0000 | False |
| T02 | ROI_maker_F1 | 150 | 59 | 0.590 | 0.660 | +9.933% | [-10.56%, +25.96%] | [-9.03%, +25.11%] | 0.1698 | 0.3372 | 1.0000 | False |
| T03 | ROI_taker_F2 | 565 | 221 | 0.577 | 0.515 | -13.660% | [-22.94%, -4.48%] | [-22.93%, -4.35%] | 0.9980 | 0.9980 | 1.0000 | False |
| T04 | ROI_maker_F2 | 565 | 221 | 0.577 | 0.515 | -12.188% | [-21.63%, -2.84%] | [-21.62%, -2.73%] | 0.9930 | 0.9980 | 1.0000 | False |
| T05 | logistic_brier_F1 | 802 | 265 | 0.608 | 0.595 | -0.00019 | [-0.00177, +0.00146] | [-0.00178, +0.00142] | 0.4206 | 0.5251 | 1.0000 | False |
| T06 | logistic_logloss_F1 | 802 | 265 | 0.608 | 0.595 | -0.00031 | [-0.00365, +0.00327] | [-0.00373, +0.00316] | 0.4376 | 0.5251 | 1.0000 | False |
| T07 | logistic_brier_F2 | 1999 | 733 | 0.596 | 0.566 | -0.00074 | [-0.00167, +0.00026] | [-0.00168, +0.00015] | 0.0589 | 0.2008 | 0.5894 | False |
| T08 | logistic_logloss_F2 | 1999 | 733 | 0.596 | 0.566 | -0.00151 | [-0.00349, +0.00063] | [-0.00349, +0.00037] | 0.0669 | 0.2008 | 0.6024 | False |
| T09 | isotonic_brier_F1 | 802 | 265 | 0.608 | 0.595 | -0.00061 | [-0.00202, +0.00083] | [-0.00212, +0.00100] | 0.2228 | 0.3372 | 1.0000 | False |
| T10 | isotonic_logloss_F1 | 802 | 265 | 0.608 | 0.595 | -0.00122 | [-0.00412, +0.00171] | [-0.00434, +0.00212] | 0.2248 | 0.3372 | 1.0000 | False |
| T11 | isotonic_brier_F2 | 1999 | 733 | 0.596 | 0.566 | -0.00088 | [-0.00188, +0.00015] | [-0.00188, +0.00012] | 0.0450 | 0.2008 | 0.4945 | False |
| T12 | isotonic_logloss_F2 | 1999 | 733 | 0.596 | 0.566 | -0.00183 | [-0.00387, +0.00027] | [-0.00387, +0.00017] | 0.0410 | 0.2008 | 0.4915 | False |

Family of 12; BH q<=0.05: **0**; Holm<=0.05: **0**; min BH q=0.20079920079920077; min Holm p=0.4915084915084915. For Brier/log-loss the effect is model−ask (negative = better); for ROI it is the post-fee return.

## 5. Gate verdict

- **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Replicated taker ROI: False; response model replicated: False (logistic=False, isotonic=False); hit>ask both folds: False; maker CI lower > -5% both folds: False.
- Rule: EDGE = taker stale-steam ROI BH q<=0.05 with date+gid CI>0 and hit>ask in BOTH F1 and F2 AND a response model (logistic or isotonic) improving Brier or log-loss with BH q<=0.05 in both folds. DEPLOYABLE_FIX = model improvement in both folds AND hit>ask in both folds AND maker ROI date-CI lower bound > -5% in both folds.

## 6. Response-model coefficients (train only)

| Fold | intercept | b1 Δsharp_stale | b2 dispersion IQR | b3 log1p(lead) | isotonic informative | n train | n train steam |
|---|---:|---:|---:|---:|---|---:|---:|
| F1 | -0.0774 | +0.0000 | +0.0000 | +0.0000 | True | 143007 | 13 |
| F2 | -0.0714 | +0.0000 | +0.0000 | -0.0001 | True | 296572 | 815 |

_b1 is constrained non-negative (monotone sharp-steam effect); ridge L2=1.0._

## 7. Decomposition: pregame window × book liquidity (stale steam, th6, exploratory)

| Cell | n | events | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI | BH q (exploratory) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| F1_stale_th6_early_>12h_thin_<=3books | 0 | 0 | — | — | —pp | —% | —% | — | — |
| F1_stale_th6_early_>12h_liquid_>=4books | 0 | 0 | — | — | —pp | —% | —% | — | — |
| F1_stale_th6_mid_2-12h_thin_<=3books | 0 | 0 | — | — | —pp | —% | —% | — | — |
| F1_stale_th6_mid_2-12h_liquid_>=4books | 41 | 20 | 0.575 | 0.707 | +13.3pp | +19.0% | +21.0% | [-14.12%, +46.31%] | 0.9750 |
| F1_stale_th6_late_<2h_thin_<=3books | 6 | 2 | 0.582 | 0.833 | +25.1pp | +38.3% | +40.7% | [-9.71%, +59.59%] | 0.9750 |
| F1_stale_th6_late_<2h_liquid_>=4books | 103 | 41 | 0.597 | 0.631 | +3.4pp | +2.3% | +3.9% | [-24.87%, +23.71%] | 0.9750 |
| F2_stale_th6_early_>12h_thin_<=3books | 0 | 0 | — | — | —pp | —% | —% | — | — |
| F2_stale_th6_early_>12h_liquid_>=4books | 0 | 0 | — | — | —pp | —% | —% | — | — |
| F2_stale_th6_mid_2-12h_thin_<=3books | 1 | 1 | 0.368 | 1.000 | +63.2pp | +158.0% | +164.8% | — | — |
| F2_stale_th6_mid_2-12h_liquid_>=4books | 166 | 74 | 0.564 | 0.494 | -7.0pp | -15.4% | -14.0% | [-33.00%, +3.35%] | 0.9750 |
| F2_stale_th6_late_<2h_thin_<=3books | 2 | 2 | 0.637 | 0.000 | -63.7pp | -100.0% | -100.0% | — | — |
| F2_stale_th6_late_<2h_liquid_>=4books | 396 | 161 | 0.582 | 0.525 | -5.7pp | -12.7% | -11.3% | [-25.04%, -0.06%] | 0.9750 |
| F1F2_stale_th6_early_>12h_thin_<=3books | 0 | 0 | — | — | —pp | —% | —% | — | — |
| F1F2_stale_th6_early_>12h_liquid_>=4books | 0 | 0 | — | — | —pp | —% | —% | — | — |
| F1F2_stale_th6_mid_2-12h_thin_<=3books | 1 | 1 | 0.368 | 1.000 | +63.2pp | +158.0% | +164.8% | — | — |
| F1F2_stale_th6_mid_2-12h_liquid_>=4books | 207 | 94 | 0.566 | 0.536 | -3.0pp | -8.5% | -6.9% | [-26.28%, +7.74%] | 0.9750 |
| F1F2_stale_th6_late_<2h_thin_<=3books | 8 | 4 | 0.596 | 0.625 | +2.9pp | +1.5% | +3.1% | [-100.00%, +50.69%] | 0.9750 |
| F1F2_stale_th6_late_<2h_liquid_>=4books | 499 | 202 | 0.585 | 0.547 | -3.8pp | -9.6% | -8.1% | [-20.01%, +1.90%] | 0.9750 |

Exploratory family of 18 cells; BH q<=0.05: 0; min q=0.975024975024975.

## 8. Threshold sensitivity (exploratory)

| Cell | n | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| F1_stale_th4 | 497 | 0.607 | 0.602 | -0.5pp | -4.0% | -2.4% | [-16.32%, +6.95%] | 1.0000 |
| F1_allsteam_th4 | 802 | 0.608 | 0.595 | -1.3pp | -5.3% | -3.7% | [-12.16%, +2.14%] | 1.0000 |
| F1_stale_th6 | 150 | 0.590 | 0.660 | +7.0pp | +8.1% | +9.9% | [-12.02%, +23.92%] | 1.0000 |
| F1_allsteam_th6 | 264 | 0.593 | 0.621 | +2.9pp | +1.4% | +3.1% | [-11.14%, +13.19%] | 1.0000 |
| F1_stale_th8 | 64 | 0.563 | 0.578 | +1.5pp | -0.8% | +0.9% | [-30.27%, +25.49%] | 1.0000 |
| F1_allsteam_th8 | 119 | 0.577 | 0.538 | -3.9pp | -9.9% | -8.4% | [-24.72%, +5.47%] | 1.0000 |
| F2_stale_th4 | 1325 | 0.592 | 0.567 | -2.5pp | -7.4% | -5.8% | [-13.44%, -1.80%] | 1.0000 |
| F2_allsteam_th4 | 1999 | 0.596 | 0.566 | -2.9pp | -8.0% | -6.5% | [-12.57%, -3.19%] | 1.0000 |
| F2_stale_th6 | 565 | 0.577 | 0.515 | -6.1pp | -13.7% | -12.2% | [-22.94%, -4.48%] | 1.0000 |
| F2_allsteam_th6 | 810 | 0.581 | 0.531 | -5.0pp | -11.6% | -10.1% | [-18.74%, -4.60%] | 1.0000 |
| F2_stale_th8 | 288 | 0.547 | 0.479 | -6.8pp | -15.5% | -13.9% | [-26.91%, -5.21%] | 1.0000 |
| F2_allsteam_th8 | 410 | 0.557 | 0.505 | -5.2pp | -12.5% | -11.0% | [-21.44%, -3.38%] | 1.0000 |
| F1F2_stale_th4 | 1822 | 0.596 | 0.576 | -2.0pp | -6.4% | -4.9% | [-11.64%, -1.40%] | 1.0000 |
| F1F2_allsteam_th4 | 2801 | 0.599 | 0.574 | -2.5pp | -7.2% | -5.7% | [-11.05%, -3.53%] | 1.0000 |
| F1F2_stale_th6 | 715 | 0.579 | 0.545 | -3.4pp | -9.0% | -7.5% | [-17.61%, -0.84%] | 1.0000 |
| F1F2_allsteam_th6 | 1074 | 0.584 | 0.553 | -3.1pp | -8.4% | -6.8% | [-14.37%, -2.01%] | 1.0000 |
| F1F2_stale_th8 | 352 | 0.550 | 0.497 | -5.3pp | -12.7% | -11.2% | [-23.63%, -2.24%] | 1.0000 |
| F1F2_allsteam_th8 | 529 | 0.562 | 0.512 | -4.9pp | -11.9% | -10.4% | [-20.18%, -4.36%] | 1.0000 |

Exploratory family of 18 cells; BH q<=0.05: 0; min q=1.0.

## 9. Sport sensitivity (stale steam, th6)

| Cell | n | events | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI | BH q |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| F1_stale_th6_NBA | 104 | 33 | 0.609 | 0.731 | +12.2pp | +16.2% | +18.1% | [-6.56%, +31.19%] | 0.4635 |
| F1_stale_th6_NHL | 41 | 23 | 0.551 | 0.537 | -1.5pp | -6.1% | -4.4% | [-37.44%, +32.77%] | 0.9940 |
| F1_stale_th6_NFL | 5 | 3 | 0.525 | 0.200 | -32.5pp | -63.3% | -62.6% | — | — |
| F2_stale_th6_NBA | 313 | 103 | 0.614 | 0.537 | -7.7pp | -15.3% | -13.9% | [-29.16%, -3.04%] | 0.9940 |
| F2_stale_th6_NHL | 81 | 42 | 0.534 | 0.531 | -0.3pp | -4.2% | -2.4% | [-24.57%, +17.69%] | 0.9940 |
| F2_stale_th6_NFL | 171 | 76 | 0.529 | 0.468 | -6.1pp | -14.8% | -13.2% | [-30.41%, -1.54%] | 0.9940 |
| F1F2_stale_th6_NBA | 417 | 136 | 0.612 | 0.585 | -2.7pp | -7.5% | -6.0% | [-19.16%, +3.84%] | 0.9940 |
| F1F2_stale_th6_NHL | 122 | 65 | 0.540 | 0.533 | -0.7pp | -4.8% | -3.1% | [-21.30%, +13.66%] | 0.9940 |
| F1F2_stale_th6_NFL | 176 | 79 | 0.529 | 0.460 | -6.9pp | -16.1% | -14.6% | [-31.01%, -2.55%] | 0.9940 |

Exploratory family of 9 cells; BH q<=0.05: 0; min q=0.46353646353646355.

## 10. Minimum detectable effect and live sample size

| Fold | stale th6 n | ROI taker | bootstrap SD | MDE80 ROI taker | MDE80 ΔBrier | MDE80 Δlog-loss | model steam rows |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 150 | +8.1% | 9.48% | 26.57% | 0.00238 | 0.00512 | 802 |
| F2 | 565 | -13.7% | 4.80% | 13.45% | 0.00136 | 0.00288 | 1999 |
| F1F2 | 715 | -9.0% | 4.34% | 12.17% | 0.00116 | 0.00247 | 2801 |

Live capture (pooled F1F2 stale th6): 715 rows from 280 events (2.55 rows/event); per-bet ROI variance=0.7208.

| Target | Bets needed | Events needed |
|---|---:|---:|
| roi_2pct | 14143 | 5538 |
| roi_5pct | 2263 | 886 |
| roi_10pct | 566 | 222 |
| roi_15pct | 251 | 98 |
| hit_edge_5pp | 778 | 305 |
| hit_edge_10pp | 195 | 76 |

MDE80 = 2.8016 * clustered bootstrap SD. Live capture needs paired real Kalshi ask + sharp snapshot; no forward sharp data exists.

## 11. F3 Dec-2026 zero-refit forward sanity (real Kalshi asks)

Band rows: **1732**; steam available: **False**. odds_hist sharp snapshots end 2026-10-21 and the forward parlay file has no sharp snapshot keys, so the steam trigger cannot be scored on Dec-2026 real asks; baseline calibration only.

| Cell | n | dates | ask | hit | hit−ask | ROI taker | ROI maker | taker date CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| FWD_Dec2026_NBA_35_75c | 1659 | 12 | 0.703 | 0.696 | -0.8pp | -3.8% | -2.5% | [-6.15%, -2.25%] |
| FWD_Dec2026_NHL_35_75c | 73 | 5 | 0.662 | 0.589 | -7.3pp | -13.6% | -12.4% | [-29.64%, +0.20%] |
| FWD_Dec2026_POOLED_35_75c | 1732 | 12 | 0.701 | 0.691 | -1.0pp | -4.2% | -2.8% | [-6.95%, -2.46%] |

## 12. Data limits and artifacts

- Sharp snapshots are sparse in 2023-24, so F1's response model is nearly unidentifiable on steam features; F1 ROI tests do not depend on the model and remain valid.
- historical parlay asks are sportsbook-implied proxies, not real Kalshi asks.
- Side check: YES/NO are exactly complementary at the same line: 73943 NBA pairs, hit_YES+hit_NO=1 in all, ask_YES+ask_NO mean 1.0685 (overround).
- Steam reproduction: th8 dedup sharp-steam inventory reproduces FBQ-344 exactly: 428 events, 233 stale_soft.
- Steam mapping: 1293 of 1360 th4 dedup events mapped to a parlay gid.
- Lead timing: odds_hist snapshots cluster near tip (median lead ~9 min), so the >12h early window is unpopulated in the parlay-matched panel.
- NBA rows with minutes<=0 are not in fs_parlay_legs; NHL/NFL have no DNP flag.
- `fbq371_pooled_sharp_steam_dispersion_power_audit_35_75c.py/.json/.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Read-only `data/odds_hist.db` URI, read-only parquet inputs; no raw prediction dumps retained; no bets/APIs/secrets/live processes; no git push.
