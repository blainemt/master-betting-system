# FBQ-957: NHL scoring zeros after a change in primary linemates: market-anchored ZIP/ZINB vs hurdle

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE FIX=False)

**Confidence:** high against EDGE on the fixed multi-season real-vig sample; medium overall because Dec-2026 KXNHLPTS linemate features are unavailable and Kalshi test coverage is below the 15-date EDGE gate

## Strongest counterargument first

NHL player prop lines are set by sportsbooks that already price line combinations, ice time and role changes; any zero-vs-nonzero tilt after a linemate change is likely small, and the real-vig consensus main price plus exact taker fees and spread consume small calibration gaps. The data confirm this counterargument: the pre-registered linemate-change primary rule does not clear the fee-adjusted OOS ROI gate, and none of the market-anchored count families beats both the real-vig market close and the Kalshi mid on Brier and log-loss with clustered confidence bounds below zero.

## Data, fixed split, and guardrails
- Historical real-vig panel (`fs_nhl_contracts_features.parquet`, `player_points`): raw=7572, strict rows (join_ok & outcome_match & modal & books>=2 & real vig & no Nov 28-29)=6398, games=385, ET dates=301, seasons={'2026-27': 1887, '2023-24': 1626, '2025-26': 1469, '2024-25': 1416}.
- Lines: {0.5: 6011, 1.5: 387}. `fair == ask` / `translated_main_fair` used=0; market_p is real-vig consensus_main with books>=2.
- Linemate features from local PBP shift-partner cache (`data/projection_cache/nhl_r2`, FBQ-752 verified): games=4084, rows=147005, range=2023-10-10..2026-10-20; PBP match rate to prop legs=1.0000; linemate_change non-null=0.9125; eligible (>=4 prior games) rate by season={'2023-24': 0.939, '2024-25': 0.946, '2025-26': 0.966, '2026-27': 0.822}.
- `research/feature_mart/pbp/nhl_shifts.parquet` covers only 2 ET dates (15639 rows, 2026-03-28..29), so it cannot supply multi-season linemate changes; this limitation is reported instead of substituting synthetic prices.
- Fixed chronological walk-forward folds (zero game overlap): F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 (Oct 2026 real-vig, 14 ET dates). Dec-2026 Kalshi is the secondary execution check with canonical FBQ-911 Design B rolling-origin folds (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27). No fitting on Nov 28-29, 2026.
- EB dispersion pooling: NB2/ZINB/hurdle use player-level box-history dispersion shrunk toward position-season pooled dispersion (prior box rows={'2023-24': 0, '2024-25': 47221, '2025-26': 94446, '2026-27': 141965}).
- Input row counts verified read-only: fs_nhl_contracts_features=14298, nhl_box_history=161297, nhl_box_player_games_dec=17712, pbp_manifest_nhl_shifts_rows=15639, pbp_manifest_nhl_shifts_dates=2.
- F3 full Dec-2026 coverage audit: quote_time_log files=611, quoted tickers=80522, settled ET dates=22, settled tickers=33724, settled sides=1440048, gate(15+ dates, 23k+ legs)=False.
- KXNHLPTS Dec panel audit: quoted tickers=6267, settled=2579, box matched=2375, DNP excluded=0, box-vs-results agreement=0.99958, spread<=0.05 rows=2356, final rows=2356, dates=15, B1 matched rows=133 over 5 dates.
- Read-only guardrails: no SQLite database opened or modified; no recorders/live processes/ports touched; no bets or trading APIs; no secrets printed; all new files inside research/freebuff_runs/; no git commit/push.

## Preregistered primary test
- **Definition:** top1 partner by shared shift seconds in the most recent completed game differs from the modal top1 partner in the 5 completed games before it (requires >=4 prior games).
- **Primary model/signal:** zinb market-anchored zero probability q_model vs market-implied zero q_mkt = 1 - p_market on line=0.5 legs with linemate_change=1; trade at real ask if |q_model - q_mkt| >= 0.03; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Two directions:** zero residual `P(Y=0) - q_mkt` and nonzero residual `P(Y>0) - p_market` are compared across linemate_change groups with game- and ET-date-clustered bootstrap CIs.

## Linemate-change primary results (historical OOS)

| Group | n | Games | Dates | Obs zero | Mkt zero | Residual zero | Obs over | Mkt over | Residual over |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| linemate_change=0 | 1970 | 264 | 194 | 0.5477 | 0.5216 | +0.0261 | 0.4523 | 0.4784 | -0.0261 |
| linemate_change=1 | 2143 | 264 | 193 | 0.5478 | 0.5369 | +0.0109 | 0.4522 | 0.4631 | -0.0109 |

- Zero residual difference (lm1 - lm0): -0.0068, game CI [-0.0232, +0.0095], p=0.390; ET-date CI [-0.0224, +0.0069], p=0.336.
- Nonzero residual difference (lm1 - lm0): +0.0068, game CI [-0.0090, +0.0224], p=0.426.

| Fold | n lm1 | n lm0 | Obs zero lm1 | Mkt zero lm1 | Resid zero lm1 | Resid zero lm0 | Resid nonzero lm1 | Resid nonzero lm0 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 619 | 658 | 0.4798061389337641 | 0.521038629403429 | -0.041232490469664915 | 0.014135859868487102 | 0.041232490469664915 | -0.014135859868487104 |
| F2 | 661 | 696 | 0.5521936459909228 | 0.5192304544498427 | 0.03296319154108009 | 0.05483387273155689 | -0.03296319154108009 | -0.05483387273155689 |
| F3 | 863 | 616 | 0.593279258400927 | 0.5618322768995744 | 0.031446981501352625 | 0.0064955349070294766 | -0.03144698150135261 | -0.006495534907029478 |

## Model comparison (market-anchored NB2 / ZIP / ZINB / hurdle)

| Fold | Family | n | Brier | LogLoss | dBrier vs market | dLL vs market | RPS | dRPS vs NB2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| pooled_hist | nb2 | 4772 | 0.23934 | 0.67145 | +0.00113 | +0.00244 | 0.03336 | +0.00000 |
| pooled_hist | zip | 4772 | 0.24137 | 0.70454 | +0.00316 | +0.03553 | 0.03351 | +0.00016 |
| pooled_hist | zinb | 4772 | 0.23934 | 0.67145 | +0.00113 | +0.00244 | 0.03336 | +0.00000 |
| pooled_hist | hurdle | 4772 | 0.24731 | 0.68817 | +0.00910 | +0.01916 | 0.03417 | +0.00081 |
| F1 | nb2 | 1416 | 0.24771 | 0.68885 | +0.00392 | +0.00836 | 0.03608 | +0.00000 |
| F1 | zip | 1416 | 0.24847 | 0.73345 | +0.00468 | +0.05296 | 0.03616 | +0.00008 |
| F1 | zinb | 1416 | 0.24771 | 0.68885 | +0.00392 | +0.00836 | 0.03608 | -0.00000 |
| F1 | hurdle | 1416 | 0.25220 | 0.69832 | +0.00841 | +0.01782 | 0.03667 | +0.00060 |
| F2 | nb2 | 1469 | 0.24087 | 0.67457 | -0.00117 | -0.00243 | 0.03363 | +0.00000 |
| F2 | zip | 1469 | 0.24574 | 0.73650 | +0.00371 | +0.05949 | 0.03404 | +0.00041 |
| F2 | zinb | 1469 | 0.24087 | 0.67457 | -0.00116 | -0.00243 | 0.03363 | +0.00000 |
| F2 | hurdle | 1469 | 0.24538 | 0.68348 | +0.00335 | +0.00647 | 0.03391 | +0.00029 |
| F3 | nb2 | 1887 | 0.23188 | 0.65596 | +0.00083 | +0.00179 | 0.03110 | +0.00000 |
| F3 | zip | 1887 | 0.23263 | 0.65797 | +0.00158 | +0.00379 | 0.03112 | +0.00002 |
| F3 | zinb | 1887 | 0.23188 | 0.65597 | +0.00083 | +0.00179 | 0.03110 | +0.00000 |
| F3 | hurdle | 1887 | 0.24513 | 0.68421 | +0.01409 | +0.03003 | 0.03249 | +0.00139 |

- Pooled market baseline Brier=0.23821, LogLoss=0.66901.
- nb2: dBrier vs market +0.00113 (game CI [-0.00057, +0.00285], p=0.220; ET CI [-0.00048, +0.00273], p=0.182); dLL vs market +0.00244 (game CI [-0.00118, +0.00604]; ET CI [-0.00112, +0.00571]).
- zip: dBrier vs market +0.00316 (game CI [+0.00117, +0.00516], p=0.006; ET CI [+0.00120, +0.00537], p=0.000); dLL vs market +0.03553 (game CI [+0.02012, +0.05498]; ET CI [+0.01886, +0.05831]).
- zinb: dBrier vs market +0.00113 (game CI [-0.00057, +0.00285], p=0.220; ET CI [-0.00048, +0.00273], p=0.182); dLL vs market +0.00244 (game CI [-0.00118, +0.00604]; ET CI [-0.00112, +0.00571]).
- hurdle: dBrier vs market +0.00910 (game CI [+0.00601, +0.01200], p=0.000; ET CI [+0.00601, +0.01182], p=0.000); dLL vs market +0.01916 (game CI [+0.01235, +0.02583]; ET CI [+0.01300, +0.02481]).
- Model gate (beats market on Brier AND log-loss with both clustered CI upper bounds < 0): {'nb2': False, 'zip': False, 'zinb': False, 'hurdle': False}.

## Zero-vs-nonzero calibration by season (line=0.5 legs)

| Season | Fold | n | Obs zero | Mkt zero | NB2 zero | ZIP zero | ZINB zero | Hurdle zero | Zero Brier mkt | Zero Brier ZINB |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024-25 | F1 | 1350 | 0.5074 | 0.5149 | 0.5631 | 0.5410 | 0.5631 | 0.5106 | 0.24536 | 0.25020 |
| 2025-26 | F2 | 1404 | 0.5598 | 0.5187 | 0.5446 | 0.5311 | 0.5446 | 0.5056 | 0.24421 | 0.24394 |
| 2026-27 | F3 | 1798 | 0.5740 | 0.5537 | 0.5848 | 0.5808 | 0.5848 | 0.5452 | 0.23025 | 0.23042 |

## Candidate-variable walk-forward tests (BH/Holm across all cells)

| Feature | Metric | n | dLoss vs market | Game CI | Date CI | dLoss vs intercept | p_feat | BH q | Holm q |
|---|---|---:|---:|---|---|---:|---:|---:|---:|
| cand_linemate_change | brier | 4772 | +0.00007 | [-0.00076, +0.00090] | [-0.00085, +0.00087] | +0.00020 | 0.4120 | 0.6000 | 1.0000 |
| cand_linemate_change | logloss | 4772 | +0.00013 | [-0.00160, +0.00195] | [-0.00177, +0.00182] | +0.00045 | 0.3680 | 0.6000 | 1.0000 |
| cand_linemate_continuity | brier | 4772 | +0.00000 | [-0.00082, +0.00081] | [-0.00074, +0.00071] | +0.00014 | 0.1440 | 0.3440 | 1.0000 |
| cand_linemate_continuity | logloss | 4772 | -0.00003 | [-0.00170, +0.00164] | [-0.00158, +0.00146] | +0.00029 | 0.1360 | 0.3440 | 1.0000 |
| cand_top_partner_share | brier | 4772 | +0.00027 | [-0.00065, +0.00127] | [-0.00066, +0.00118] | +0.00041 | 0.1720 | 0.3440 | 1.0000 |
| cand_top_partner_share | logloss | 4772 | +0.00057 | [-0.00139, +0.00271] | [-0.00139, +0.00249] | +0.00089 | 0.1680 | 0.3440 | 1.0000 |
| cand_pbp_zero_streak | brier | 4772 | +0.00006 | [-0.00073, +0.00087] | [-0.00067, +0.00082] | +0.00020 | 0.0640 | 0.2560 | 0.8320 |
| cand_pbp_zero_streak | logloss | 4772 | +0.00012 | [-0.00158, +0.00182] | [-0.00141, +0.00172] | +0.00044 | 0.0560 | 0.2560 | 0.7840 |
| cand_pbp_pts_rate5 | brier | 4772 | -0.00012 | [-0.00094, +0.00074] | [-0.00096, +0.00069] | +0.00001 | 0.9580 | 0.9580 | 1.0000 |
| cand_pbp_pts_rate5 | logloss | 4772 | -0.00026 | [-0.00203, +0.00151] | [-0.00200, +0.00140] | +0.00006 | 0.9120 | 0.9580 | 1.0000 |
| cand_pbp_iff_rate5 | brier | 4772 | +0.00019 | [-0.00063, +0.00100] | [-0.00061, +0.00091] | +0.00032 | 0.0420 | 0.2560 | 0.6300 |
| cand_pbp_iff_rate5 | logloss | 4772 | +0.00038 | [-0.00130, +0.00207] | [-0.00128, +0.00185] | +0.00070 | 0.0360 | 0.2560 | 0.5760 |
| cand_pbp_pp_share_chg | brier | 4772 | +0.00016 | [-0.00110, +0.00144] | [-0.00097, +0.00125] | +0.00030 | 0.4500 | 0.6000 | 1.0000 |
| cand_pbp_pp_share_chg | logloss | 4772 | +0.00033 | [-0.00232, +0.00295] | [-0.00201, +0.00260] | +0.00065 | 0.4200 | 0.6000 | 1.0000 |
| cand_new_partner_sec | brier | 4772 | -0.00005 | [-0.00094, +0.00082] | [-0.00096, +0.00076] | +0.00008 | 0.7640 | 0.8731 | 1.0000 |
| cand_new_partner_sec | logloss | 4772 | -0.00012 | [-0.00194, +0.00171] | [-0.00205, +0.00158] | +0.00020 | 0.7220 | 0.8731 | 1.0000 |

## Fee-adjusted ROIs (real asks, exact ceil fee, price-matched placebo, BH/Holm across all cells)

| Cell | n | Dates | Games | Mean ask | Hit | ROI | Game CI | Date CI | Placebo ROI | Placebo p | BH q | Holm q |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| hist_nb2_lm1 | 745 | 169 | 232 | 0.566 | 0.509 | -0.1360 | [-0.2033, -0.0697] | [-0.2038, -0.0685] | -0.1272 | 0.6148 | 0.7231 | 1.0000 |
| hist_nb2_elig | 2074 | 193 | 264 | 0.561 | 0.536 | -0.0797 | [-0.1217, -0.0327] | [-0.1235, -0.0313] | -0.0829 | 0.4631 | 0.7231 | 1.0000 |
| hist_zip_lm1 | 487 | 169 | 193 | 0.590 | 0.497 | -0.1913 | [-0.2637, -0.1231] | [-0.2660, -0.1262] | -0.1465 | 0.8782 | 0.8782 | 1.0000 |
| hist_zip_elig | 1308 | 190 | 258 | 0.582 | 0.537 | -0.1114 | [-0.1565, -0.0679] | [-0.1574, -0.0695] | -0.1050 | 0.5988 | 0.7231 | 1.0000 |
| hist_zinb_lm1 | 745 | 169 | 232 | 0.566 | 0.509 | -0.1360 | [-0.2052, -0.0685] | [-0.2053, -0.0680] | -0.1281 | 0.6008 | 0.7231 | 1.0000 |
| hist_zinb_elig | 2075 | 193 | 264 | 0.561 | 0.536 | -0.0794 | [-0.1278, -0.0346] | [-0.1341, -0.0323] | -0.0838 | 0.4132 | 0.7231 | 1.0000 |
| hist_hurdle_lm1 | 1624 | 192 | 263 | 0.450 | 0.408 | -0.1378 | [-0.1907, -0.0850] | [-0.1840, -0.0884] | -0.1292 | 0.6327 | 0.7231 | 1.0000 |
| hist_hurdle_elig | 3065 | 194 | 265 | 0.452 | 0.427 | -0.0984 | [-0.1407, -0.0572] | [-0.1360, -0.0584] | -0.0959 | 0.5609 | 0.7231 | 1.0000 |

- Primary ROI cell `hist_zinb_lm1`: n=745, dates=169, ROI=-0.13600980546098007, game CI [-0.205232040291636, -0.06848819692071978], date CI [-0.20529433319678916, -0.06799763893812678], BH q=0.7231251782149986, Holm q=1.0, fold ROIs={'F1': {'n': 416, 'roi': -0.1818308398697142}, 'F2': {'n': 148, 'roi': -0.12811002946760225}, 'F3': {'n': 181, 'roi': -0.034747224431304395}}.

## Dec-2026 Kalshi KXNHLPTS secondary execution check (Design B)

- Panel: rows=1651, test ET dates=11 (<15 EDGE gate), test games=75. Linemate-change features unavailable (r2 PBP cache ends 2026-10-20), so this is a distribution-shape/calibration check only.

| Family | n | Brier | LogLoss | dBrier vs Kalshi mid | dLL vs Kalshi mid | RPS | dRPS vs NB2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| nb2 | 1651 | 0.12895 | 0.41578 | -0.00002 | -0.00058 | 0.03270 | +0.00000 |
| zip | 1651 | 0.12899 | 0.41626 | +0.00001 | -0.00010 | 0.03252 | -0.00018 |
| zinb | 1651 | 0.12895 | 0.41578 | -0.00002 | -0.00058 | 0.03270 | +0.00000 |
| hurdle | 1651 | 0.13701 | 0.43680 | +0.00804 | +0.02044 | 0.03458 | +0.00188 |
- Kalshi mid baseline Brier=0.12898, LogLoss=0.41636.
- B1 close subset n=133 over 5 dates: B1 Brier=0.21754, LogLoss=0.62706; Kalshi mid Brier=0.21763, LogLoss=0.62682.
  - nb2: dBrier vs B1 +0.00051, dLL vs B1 +0.00125.
  - zip: dBrier vs B1 +0.00052, dLL vs B1 +0.00104.
  - zinb: dBrier vs B1 +0.00051, dLL vs B1 +0.00126.
  - hurdle: dBrier vs B1 +0.01760, dLL vs B1 +0.03699.

| Dec ROI cell (secondary) | n | Dates | ROI | Game CI | Date CI | Note |
|---|---:|---:|---:|---|---|---|
| dec_nb2_all | 29 | 9 | +0.0973 | [-0.1527, +0.3091] | [-0.2090, +0.2472] | secondary; linemate features unavailable Dec-2026; <15 test dates |
| dec_zinb_all | 29 | 9 | +0.0973 | [-0.1527, +0.3091] | [-0.2090, +0.2472] | secondary; linemate features unavailable Dec-2026; <15 test dates |
| dec_hurdle_all | 269 | 11 | -0.1319 | [-0.2966, +0.0395] | [-0.2603, -0.0190] | secondary; linemate features unavailable Dec-2026; <15 test dates |

## Gate, verdict, and next branches

- Gate check: primary fee-adjusted ROI gate=False; model beats market on Brier+logloss={'nb2': False, 'zip': False, 'zinb': False, 'hurdle': False}; EDGE=False; DEPLOYABLE FIX=False.
- **Verdict: NO EDGE.**
- Why it missed: the linemate-change residual does not clear exact taker fees plus spread at real prices, and the market-anchored count families do not beat the real-vig close / Kalshi mid on Brier and log-loss with clustered CIs below zero. Full-distribution RPS differences between families are small, and zero-vs-nonzero calibration is close to the market-implied zero rate.
- Next branches:
  - Re-run the linemate-change test on the Dec-2026 Kalshi panel once shift charts for Oct-2026-27 onward are refreshed into research/feature_mart/pbp, with >=15 OOS ET dates.
  - Test a hierarchical zero-inflation model with player-level EB zero prior and linemate-change persistence (multiple-game windows) on an expanded multi-book prop panel.

## Artifacts
- Script: `research/freebuff_runs/fbq957_stat_joint_zero_inflation_teammate_absence.py`
- Metrics: `research/freebuff_runs/fbq957_stat_joint_zero_inflation_teammate_absence.json`
- Report: `research/freebuff_runs/fbq957_stat_joint_zero_inflation_teammate_absence.md`
- OOS predictions CSV is not kept (verdict is not EDGE or DEPLOYABLE FIX).
- No git commit/push was made (hard rule: no git commit or push).
