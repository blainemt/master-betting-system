# FBQ-480 — XRES-033 C1 Soft-Threshold vs Hard-Cascade `ask > 0.90` Ultra-Lock Fee-Compression & Tail-Bust Audit

Generated (UTC): `2026-12-25T00:50:35.315139+00:00`  
Study: FBQ-480 | Seed: 20261224 | Bootstrap B: 2000  
Verdict: **DEPLOYABLE FIX** | EDGE: **false** | DEPLOYABLE_FIX: **true**

## Executive summary

- **EDGE = false.** The gate requires a soft-threshold model to beat B1 on F1 and F2 OOS Brier/log-loss and then produce strictly positive net-of-fee real-ask F3 ROI with both clustered CIs above zero, BH q<=0.05, and the XRES-033 start-date noise floor cleared.
- **Soft vs B1 fair:** F1 ultra pass=True, F2 ultra pass=True, matched=True; high-universe F1=True, F2=False.
- **F3 soft top-2/day:** n=38, ROI=+5.32%, gid CI=[-0.0062, +0.0860], date CI=[-0.0071, +0.0863], both clusters >0=False, BH q<=0.05=False, noise floor cleared=False.
- **Regime result:** in every F3 ask>0.90 band the empirical bust rate exceeds 1-(ask+fee), so the ultra-lock price is overpriced after the exact taker fee; all F3 ultra-lock bands have negative net ROI in the tables below.
- **Creative vetoes:** matched veto rules passing both F1 and F2 with BH q<=0.05 = none. DEPLOYABLE_FIX=true is driven only by the pre-registered ask>0.90 ultra-lock soft-vs-B1 Brier/log-loss improvement on F1 & F2; the broader high-universe F2 sensitivity is null and F3 net-of-fee ROI fails, so no EDGE is claimed.

## Data coverage and guardrails

- Historical real-vig rows (consensus_main + book_game_contract only): **213,624** rows, 493 dates, seasons ['2023-24', '2024-25', '2025-26'], sports {'NBA': 146292, 'NCAAB': 67332}.
- `translated_main_fair` rows in source: **631,421**; used: **0**. `book_contract` rows excluded by the strict source rule: **20,302**.
- F3: **55,351** settled binary legs over **19** ET slate dates (2026-12-03..2026-12-23); 482 quote_time_log files; Nov 28-29 rows excluded=0; coverage gate=True.
- ET slate date formula: `America/New_York(game_start_utc) -> YYYY-MM-DD`; no UTC `[:10]` slicing. DNP excluded. Exact taker fee `ceil(0.07*P*(1-P)*100)/100`; maker diagnostic uses exact `ceil(0.0175*P*(1-P)*100)/100`.
- No SQLite database was opened; no live/API/order activity; no secrets printed; no git commit or push.

## 1. Regime mispricing audit

`excess_bust = bust - (1-(ask+fee))`. Positive means the realized bust rate is higher than the fee-adjusted break-even bust rate (the bought side is overpriced). CIs are 95% game- and ET-date-clustered percentile bootstraps.

| dataset | scope | sport/market/side | band | n | dates | mean ask | hit | bust | implied bust | excess bust | excess CI (gid) | excess CI (date) | ROI post-fee | ROI CI (gid) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F3_dec2026_real_kalshi | pooled_band | pooled | (0.90,0.93] | 3455 | 18 | 0.920 | 0.9071 | 0.0929 | 0.0698 | +0.0231 | [+0.0125, +0.0339] | [+0.0147, +0.0307] | -2.49% | [-0.0366, -0.0139] |
| F3_dec2026_real_kalshi | pooled_band | pooled | (0.93,0.96] | 2978 | 19 | 0.949 | 0.9305 | 0.0695 | 0.0409 | +0.0287 | [+0.0193, +0.0390] | [+0.0221, +0.0363] | -2.99% | [-0.0406, -0.0197] |
| F3_dec2026_real_kalshi | pooled_band | pooled | (0.96,0.98] | 1920 | 19 | 0.975 | 0.9708 | 0.0292 | 0.0148 | +0.0144 | [+0.0071, +0.0221] | [+0.0070, +0.0225] | -1.46% | [-0.0229, -0.0074] |
| F3_dec2026_real_kalshi | pooled_band | pooled | (0.98,1.00] | 966 | 19 | 0.990 | 0.9814 | 0.0186 | 0.0000 | +0.0186 | [+0.0086, +0.0312] | [+0.0076, +0.0357] | -1.86% | [-0.0319, -0.0084] |
| F3_dec2026_real_kalshi | sport_market_side | NBA|prop|NO | NBA|prop|NO | 2544 | 16 | 0.945 | 0.9300 | 0.0700 | 0.0452 | +0.0247 | [+0.0148, +0.0352] | [+0.0145, +0.0349] | -2.59% | [-0.0375, -0.0154] |
| F3_dec2026_real_kalshi | sport_market_side | NBA|prop|YES | NBA|prop|YES | 788 | 16 | 0.933 | 0.9175 | 0.0825 | 0.0574 | +0.0251 | [+0.0047, +0.0463] | [+0.0116, +0.0383] | -2.67% | [-0.0497, -0.0044] |
| F3_dec2026_real_kalshi | sport_market_side | NCAAB|game|NO | NCAAB|game|NO | 3735 | 19 | 0.957 | 0.9448 | 0.0552 | 0.0331 | +0.0221 | [+0.0121, +0.0326] | [+0.0128, +0.0349] | -2.28% | [-0.0336, -0.0131] |
| F3_dec2026_real_kalshi | sport_market_side | NCAAB|game|YES | NCAAB|game|YES | 1725 | 19 | 0.946 | 0.9362 | 0.0638 | 0.0442 | +0.0195 | [+0.0036, +0.0368] | [+0.0027, +0.0337] | -2.04% | [-0.0386, -0.0038] |
| F3_dec2026_real_kalshi | sport_market_side | NHL|prop|NO | NHL|prop|NO | 527 | 14 | 0.931 | 0.9184 | 0.0816 | 0.0587 | +0.0228 | [-0.0024, +0.0491] | [-0.0009, +0.0470] | -2.43% | [-0.0538, +0.0040] |
| F3_dec2026_real_kalshi | sport_market | NBA|prop | NBA|prop | 3332 | 16 | 0.942 | 0.9271 | 0.0729 | 0.0481 | +0.0248 | [+0.0159, +0.0344] | [+0.0169, +0.0331] | -2.61% | [-0.0355, -0.0166] |
| F3_dec2026_real_kalshi | sport_market | NCAAB|game | NCAAB|game | 5460 | 19 | 0.953 | 0.9421 | 0.0579 | 0.0366 | +0.0213 | [+0.0133, +0.0300] | [+0.0134, +0.0307] | -2.21% | [-0.0307, -0.0138] |
| F3_dec2026_real_kalshi | sport_market | NHL|prop | NHL|prop | 527 | 14 | 0.931 | 0.9184 | 0.0816 | 0.0587 | +0.0228 | [-0.0024, +0.0491] | [-0.0009, +0.0470] | -2.43% | [-0.0538, +0.0040] |
| F1F2_realvig_2024-25 | sport_market_side | NCAAB|game|YES | 2024-25|NCAAB|game|YES | 1092 | 125 | 0.957 | 0.9478 | 0.0522 | 0.0335 | +0.0187 | [+0.0058, +0.0317] | [+0.0051, +0.0345] | -1.94% | [-0.0338, -0.0060] |
| F1F2_realvig_2025-26 | sport_market_side | NCAAB|game|YES | 2025-26|NCAAB|game|YES | 1064 | 125 | 0.955 | 0.9483 | 0.0517 | 0.0349 | +0.0168 | [+0.0036, +0.0302] | [+0.0036, +0.0304] | -1.74% | [-0.0312, -0.0035] |
| F1F2_realvig_2024-25 | pooled_band | pooled | (0.90,0.93] | 191 | 85 | 0.916 | 0.9005 | 0.0995 | 0.0744 | +0.0251 | [-0.0170, +0.0718] | [-0.0176, +0.0706] | -2.71% | [-0.0729, +0.0135] |
| F1F2_realvig_2024-25 | pooled_band | pooled | (0.93,0.96] | 359 | 112 | 0.943 | 0.9248 | 0.0752 | 0.0469 | +0.0283 | [+0.0030, +0.0560] | [-0.0017, +0.0607] | -2.97% | [-0.0598, -0.0034] |
| F1F2_realvig_2024-25 | pooled_band | pooled | (0.96,0.98] | 227 | 90 | 0.968 | 0.9604 | 0.0396 | 0.0217 | +0.0179 | [-0.0081, +0.0445] | [-0.0029, +0.0408] | -1.83% | [-0.0453, +0.0049] |
| F1F2_realvig_2024-25 | pooled_band | pooled | (0.98,1.00] | 329 | 82 | 0.987 | 0.9939 | 0.0061 | 0.0027 | +0.0034 | [-0.0029, +0.0126] | [-0.0028, +0.0134] | -0.34% | [-0.0127, +0.0028] |
| F1F2_realvig_2025-26 | pooled_band | pooled | (0.90,0.93] | 205 | 83 | 0.913 | 0.9171 | 0.0829 | 0.0769 | +0.0060 | [-0.0291, +0.0454] | [-0.0285, +0.0437] | -0.65% | [-0.0491, +0.0314] |
| F1F2_realvig_2025-26 | pooled_band | pooled | (0.93,0.96] | 366 | 112 | 0.944 | 0.9372 | 0.0628 | 0.0461 | +0.0167 | [-0.0075, +0.0415] | [-0.0075, +0.0420] | -1.75% | [-0.0441, +0.0078] |
| F1F2_realvig_2025-26 | pooled_band | pooled | (0.96,0.98] | 175 | 74 | 0.970 | 0.9543 | 0.0457 | 0.0198 | +0.0260 | [-0.0026, +0.0550] | [-0.0013, +0.0539] | -2.65% | [-0.0614, +0.0026] |
| F1F2_realvig_2025-26 | pooled_band | pooled | (0.98,1.00] | 318 | 74 | 0.987 | 0.9780 | 0.0220 | 0.0032 | +0.0188 | [+0.0033, +0.0349] | [+0.0034, +0.0355] | -1.89% | [-0.0349, -0.0059] |

### F3 band summary (pooled)

| band | n | dates | mean ask | bust | implied bust | excess bust | excess CI (gid) | excess CI (date) | ROI post-fee | ROI CI (gid) | ROI CI (date) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| (0.90,0.93] | 3455 | 18 | 0.920 | 0.0929 | 0.0698 | +0.0231 | [+0.0125, +0.0339] | [+0.0147, +0.0307] | -2.49% | [-0.0366, -0.0139] | [-0.0333, -0.0162] |
| (0.93,0.96] | 2978 | 19 | 0.949 | 0.0695 | 0.0409 | +0.0287 | [+0.0193, +0.0390] | [+0.0221, +0.0363] | -2.99% | [-0.0406, -0.0197] | [-0.0385, -0.0231] |
| (0.96,0.98] | 1920 | 19 | 0.975 | 0.0292 | 0.0148 | +0.0144 | [+0.0071, +0.0221] | [+0.0070, +0.0225] | -1.46% | [-0.0229, -0.0074] | [-0.0235, -0.0077] |
| (0.98,1.00] | 966 | 19 | 0.990 | 0.0186 | 0.0000 | +0.0186 | [+0.0086, +0.0312] | [+0.0076, +0.0357] | -1.86% | [-0.0319, -0.0084] | [-0.0363, -0.0071] |

## 2. Soft-threshold vs hard B1 cascade (F1/F2)

B1 = hard cascade `p_model>=0.89 & 0<ask<=0.90 & p_model-ask<=0.15`; its Brier/log-loss probability baseline is closing-market real-vig `fair` (B1 fair). The soft score is `p_soft - ask - fee`, with `p_soft` from a walk-forward logistic calibration plus a training-fold tail-bust penalty in ask>0.90 bands. Paired differences are positive when soft is better.

| fold | test season | scope | n | hit | bust | Brier soft | Brier B1 fair | Brier B1 raw | LL soft | LL B1 fair | LL B1 raw | ROI post-fee |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 2024-25 | high_universe | 1869 | 0.8973 | 0.1027 | 0.085533 | 0.086164 | 0.096018 | 0.298942 | 0.302805 | 0.338083 | -2.61% |
| F1 | 2024-25 | ultra_gt90 | 1106 | 0.9485 | 0.0515 | 0.048032 | 0.048662 | 0.057382 | 0.193604 | 0.198848 | 0.232333 | -1.88% |
| F2 | 2025-26 | high_universe | 1993 | 0.8700 | 0.1300 | 0.103039 | 0.102518 | 0.116756 | 0.344257 | 0.343496 | 0.397383 | -3.90% |
| F2 | 2025-26 | ultra_gt90 | 1064 | 0.9483 | 0.0517 | 0.048886 | 0.049192 | 0.056156 | 0.199142 | 0.201744 | 0.229820 | -1.74% |

### Registered paired tests vs B1 fair

| test | fold | scope | metric | n | estimate (soft-B1) | CI gid | CI date | p (gid) | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|---|---|
| B|F1|high_universe|brier | F1 | high_universe | brier | 1869 | +0.000630 | [+0.0002, +0.0010] | [+0.0001, +0.0011] | 0.003998 | 0.009329 | 1.0 |
| B|F1|high_universe|logloss | F1 | high_universe | logloss | 1869 | +0.003862 | [+0.0019, +0.0056] | [+0.0014, +0.0061] | 0.001 | 0.0028 | 1.0 |
| B|F1|ultra_gt90|brier | F1 | ultra_gt90 | brier | 1106 | +0.000630 | [+0.0002, +0.0010] | [+0.0002, +0.0011] | 0.003998 | 0.009329 | 1.0 |
| B|F1|ultra_gt90|logloss | F1 | ultra_gt90 | logloss | 1106 | +0.005244 | [+0.0027, +0.0075] | [+0.0025, +0.0078] | 0.001 | 0.0028 | 0.071964 |
| B|F2|high_universe|brier | F2 | high_universe | brier | 1993 | -0.000522 | [-0.0013, +0.0002] | [-0.0013, +0.0003] | 0.173913 | 0.231884 | 1.0 |
| B|F2|high_universe|logloss | F2 | high_universe | logloss | 1993 | -0.000762 | [-0.0034, +0.0019] | [-0.0036, +0.0020] | 0.56072 | 0.654173 | 1.0 |
| B|F2|ultra_gt90|brier | F2 | ultra_gt90 | brier | 1064 | +0.000306 | [+0.0001, +0.0005] | [+0.0001, +0.0005] | 0.014993 | 0.032293 | 0.239888 |
| B|F2|ultra_gt90|logloss | F2 | ultra_gt90 | logloss | 1064 | +0.002602 | [+0.0005, +0.0044] | [+0.0005, +0.0044] | 0.01999 | 0.03998 | 0.29985 |

### B1 cascade selection on F1/F2 and F3

| dataset | season | n | hit | bust | mean ask | ROI post-fee |
|---|---|---|---|---|---|---|
| F1 | 2024-25 | 250 | +85.20% | +14.80% | +86.27% | -2.58% |
| F2 | 2025-26 | 359 | +81.62% | +18.38% | +85.16% | -5.58% |
| F3 | 2026-12 | 1904 | +86.55% | +13.45% | +86.78% | -1.53% |

## 3. Creative t2735u vetoes

Pre-registered rules are fixed, not fitted on the test fold. `bust_reduction = bust(all ultra) - bust(kept)`. Positive is good. F3 rows are descriptive only and are not gate-eligible.

| fold | rule | n keep | n drop | bust kept | bust dropped | reduction | CI gid | p (gid) | status |
|---|---|---|---|---|---|---|---|---|---|
| F1 | blowout_spread_ge12 | 37 | 732 | 0.0811 | 0.0710 | -0.0096 | [-0.1030, +0.0663] | 0.901549 | ok |
| F1 | model_gap_le_minus04 | 474 | 295 | 0.0717 | 0.0712 | -0.0002 | [-0.0150, +0.0144] | 0.958521 | ok |
| F1 | roster_volatility | 224 | 545 | 0.0670 | 0.0734 | +0.0046 | [-0.0238, +0.0335] | 0.710645 | ok |
| F1 | pace_ge72 | 661 | 108 | 0.0756 | 0.0463 | -0.0041 | [-0.0100, +0.0031] | 0.1999 | ok |
| F2 | blowout_spread_ge12 | 22 | 724 | 0.0000 | 0.0663 | +0.0643 | [+0.0469, +0.0818] | 0.001 | ok |
| F2 | model_gap_le_minus04 | 522 | 224 | 0.0536 | 0.0893 | +0.0107 | [-0.0012, +0.0239] | 0.081959 | ok |
| F2 | roster_volatility | 81 | 665 | 0.0741 | 0.0632 | -0.0097 | [-0.0658, +0.0403] | 0.770615 | ok |
| F2 | pace_ge72 | 599 | 147 | 0.0601 | 0.0816 | +0.0042 | [-0.0049, +0.0138] | 0.415792 | ok |

F3 descriptive veto cells: [{"rule": "blowout_spread_ge12", "description": "exclude |spread| >= 12.0 (high blowout/garbage-time risk)", "n_keep": 6680, "n_drop": 2639, "bust_kept": 0.07005988023952096, "bust_dropped": 0.050776809397499054, "bust_reduction": -0.005460674316138628, "status": "diagnostic_only_no_gate"}, {"rule": "model_gap_le_minus04", "description": "exclude p_model - ask <= -0.04 (model does not confirm price)", "n_keep": 6437, "n_drop": 2882, "bust_kept": 0.06400497125990368, "bust_dropped": 0.0659264399722415, "bust_reduction": 0.0005942346634786599, "status": "diagnostic_only_no_gate"}, {"rule": "roster_volatility", "description": "exclude early season or either continuity < 0.30", "n_keep": 5998, "n_drop": 3321, "bust_kept": 0.06835611870623541, "bust_dropped": 0.057813911472448055, "bust_reduction": -0.003756912782853075, "status": "diagnostic_only_no_gate"}, {"rule": "pace_ge72", "description": "exclude predicted tempo >= 72.0 (fast-pace / garbage-time proxy)", "n_keep": 8686, "n_drop": 633, "bust_kept": 0.06550771356205388, "bust_dropped": 0.052132701421800945, "bust_reduction": -0.000908507638671549, "status": "diagnostic_only_no_gate"}]

## 4. F3 real-ask ROI, start-date stability and gate

F3 prices are real Kalshi asks; exact taker fee; spread<=0.05; latest pregame snapshot per ticker-side; ET slate dates.

| policy | n | dates | hit | bust | ROI post-fee | ROI CI gid / date |
|---|---|---|---|---|---|---|
| ultra_gt90 | 9319 | 19 | +93.54% | +6.46% | -2.36% | [-0.0302, -0.0173] / [-0.0283, -0.0192] |
| soft_top1_per_date | 19 | 19 | +94.74% | +5.26% | +2.51% | [-0.0914, +0.0863] / [-0.0920, +0.0863] |
| soft_top2_per_date | 38 | 19 | +97.37% | +2.63% | +5.32% | [-0.0062, +0.0860] / [-0.0071, +0.0863] |
| soft_top3_per_date | 57 | 19 | +94.74% | +5.26% | +2.43% | [-0.0476, +0.0804] / [-0.0365, +0.0771] |
| soft_top5_per_date | 95 | 19 | +93.68% | +6.32% | +1.32% | [-0.0471, +0.0603] / [-0.0473, +0.0625] |
| soft_positive_net_ev | 227 | 17 | +93.39% | +6.61% | +1.44% | [-0.0225, +0.0481] / [-0.0172, +0.0462] |
| b1_hard_cascade | 1904 | 19 | +86.55% | +13.45% | -1.53% | [-0.0368, +0.0060] / [-0.0342, +0.0046] |

### XRES-033 start-date noise floor

- Soft top-2/day ROI: **+5.32%**; XRES-033 2x 30-day leg ROI thresholds: {'NBA': 0.0638, 'NCAAB': 0.2145, 'NFL': 0.1154, 'NHL': 0.1918}; max represented-sport threshold=+21.45%; clears represented=False; clears all-sport max=False.

## 5. Maker fill-conditional diagnostic (not a maker ROI claim)

`shadow_sim.parquet`: 9,989 rows, 10 ET dates, 1,173 ask>0.90 rows. The cache has <15 dates, so these cells are diagnostic only.

| policy | n | n fill | fill rate | y all | y fill | adverse vs all | ROI fill (ceil maker) | ROI CI gid |
|---|---|---|---|---|---|---|---|---|
| bid | 1173 | 64 | +5.46% | +93.27% | +93.75% | +0.48% | +1.01% | [-0.0579, +0.0641] |
| bid1c | 1173 | 204 | +17.39% | +93.27% | +90.69% | -2.58% | -2.64% | [-0.0792, +0.0171] |
| mid | 1173 | 216 | +18.41% | +93.27% | +91.20% | -2.06% | -2.13% | [-0.0697, +0.0196] |

## 6. Multiplicity and pass/fail

- Pre-registered tests: **28** (cap 30); BH q<=0.05: **14**; Holm p<=0.05: **10**.
- Gate detail: {"EDGE": false, "DEPLOYABLE_FIX": true, "hist_pass_F1_ultra": true, "hist_pass_F2_ultra": true, "hist_pass_matched_ultra": true, "hist_pass_F1_high": true, "hist_pass_F2_high": false, "f3_soft_top2_roi_both_ci_positive": false, "f3_soft_top2_roi_both_clusters_positive": false, "f3_soft_top2_bh_q_le_0.05": false, "f3_soft_top2_clears_xres033_noise_floor": false, "f3_roi_gate_pass": false, "veto_pass_both_folds": false, "matched_veto_rules": [], "b1_definition": "hard cascade p_model>=0.89 & 0<ask<=0.90 & p_model-ask<=0.15; Brier/logloss baseline = closing-market real-vig fair (B1 fair); raw-model sensitivity reported", "soft_definition": "walk-forward logistic p_hat on logit(fair), ask, fair-ask, high-ask, side, model-fair gap; training-fold tail-bust penalty in ask>0.90 bands; continuous net-EV rank"}

## 7. Limitations

- DEPLOYABLE_FIX is met on the pre-registered ask>0.90 ultra-lock scope (soft vs B1 fair Brier/logloss passes F1 and F2 with BH q<=0.05); on the broader high-universe sensitivity F2 is null/slightly negative, so the fix is confined to ultra-lock calibration and is not an EDGE.
- Historical real-vig ultra-lock (ask>0.90) is almost entirely NCAAB moneyline YES: NBA consensus_main has zero >0.90 rows in 2025-26 and NHL is excluded by the strict consensus_main/book_game_contract source rule. F1/F2 therefore do not provide a multi-sport ultra-lock OOS test.
- F1 training has no NCAAB rows (2023-24 NCAAB is absent), so F1 is a cross-sport market-calibration transfer; F2 adds NCAAB 2024-25.
- The soft model is a calibration/ranking model, not a new information source: its gains, where present, come largely from re-anchoring the raw model to real-vig consensus fair/ask.
- F3 uses the latest pregame snapshot per ticker-side (XRES-033 convention), not an intraday execution path.
- Shadow maker cache covers 10 ET dates (<15 gate), so maker results are diagnostic only; no maker ROI or EDGE claim is made.
- Player-profile joins for F3 props use prior-season NBA profiles and 2026-27 NHL rows through Dec-15; unmatched players are left NaN and treated as no-veto, not imputed.

## 8. Frozen evaluator / blind recompute

- Frozen evaluator: {"status": "ran", "rows": 9319, "stderr_tail": "", "metrics": {"n": 9319, "brier": 0.05974190672143261, "brier_model": 0.05974190672143261, "brier_market": 0.059789000965768856, "brier_skill_vs_market": 0.0007876740466562504, "log_loss": 0.2330152323663917, "ece_10bin": 0.003828059197466615, "roi_pre_fee": -0.013397634881500675, "roi_post_fee": -0.023165975130198687, "hit_rate": 0.9354007940766177, "p_value_roi_post_fee_le0": 1.0}}
- Blind recompute: {"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 9319, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 9319, "claimed": 9319.0, "units": "count", "recomputed": 9319, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.05974190672143261, "claimed": 0.05974190672143261, "units": "fraction", "recomputed": 0.05974190672143261, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.2330152323663917, "claimed": 0.2330152323663917, "units": "fraction", "recomputed": 0.2330152323663917, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.023165975130198687, "claimed": -0.023165975130198687, "units": "fraction", "recomputed": -0.023165975130198687, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 9319, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.9354007940766177, "hit_rate_wilson95": [0.9302283263996116, 0.9402144496407439], "prob_source": "p_model", "n_prob": 9319, "brier": 0.05974190672143261, "log_loss": 0.2330152323663917, "ece_10bin": 0.003828059197466615, "brier_model": 0.05974190672143261, "brier_market": 0.059789000965768856, "brier_skill_vs_market": 0.0007876740466562504, "log_loss_market": 0.2338739020041226, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 9319, "fees_total_usd": 93.19, "capital_pre_fee_usd": 9319.0, "pnl_pre_fee_usd": -124.8525594607048, "pnl_post_fee_usd": -218.04255946070475, "roi_pre_fee": -0.013397634881500675, "roi_post_fee": -0.023165975130198687, "roi_one_contract_pre_fee": -0.013319116616693091, "roi_one_contract_post_fee": -0.023618201898327255, "roi_post_fee_boot95_row": [-0.028148678795882457, -0.017798976345722486], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.029358205825009805, -0.016486305666361403], "cluster_col": "gid", "n_clusters": 893, "n_effective_cluster": 529.6481627176531, "p_value_roi_post_fee_le0": 1.0, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## 9. Artifacts

- Script: `research/freebuff_runs/fbq480_xres033_c1_soft_threshold_ultra_lock_gt90c_fee_compression_audit.py`
- Metrics: `research/freebuff_runs/fbq480_xres033_c1_soft_threshold_ultra_lock_gt90c_fee_compression_audit.json`
- Report: `research/freebuff_runs/fbq480_xres033_c1_soft_threshold_ultra_lock_gt90c_fee_compression_audit.md`
- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
