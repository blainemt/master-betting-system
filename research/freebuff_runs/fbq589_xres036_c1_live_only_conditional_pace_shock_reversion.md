# FBQ-589: XRES-036 Child #1 - Ex-Ante Live-Only Conditional Reversion Entry on Extreme 1H/Q3 Pace & 3PT Shocks

**Verdict: NO EDGE**

## 0. Bottom line

- **The Under-reversion hypothesis is not supported.** At the correctly specified live efficient-market line `L_pre + a + b*h1_shock` (including the halftime intercept), OOS NCAAB extreme positive shocks are largely priced: Under win rates are ~0.50-0.54 and their 95% CIs mostly include 0.50, with mean(y-live) near zero. There is no robust Under-reversion edge.
- The score model beats `B1_market_close` strongly (4/4 tests at thr12 in each fold), but it does **not** beat `B1_live_market` (primary cell thr12: F1 4/8, F2 4/8 of 8; the live-baseline tests are 0/4 each fold). Full-universe F1 BASIC passes 8/8, F2 passes 7/8; net primary historical gate=False.
- On the F3 NBA live real-ask panel (15 ET dates, main-line earliest Q3 snapshot), every fitted model is **worse than Kalshi mid** (F3 score pass=False), and every conditional Under taker arm has negative net-of-fee ROI (thr12 Under ROI -0.0385).
- Maker simulation ran via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`, but that cache has only 10 ET dates (<15) and no KXNBATOTAL rows, so it is diagnostic only and cannot certify a maker arm.

## 1. Data, split, and guardrails

- F3 quote_time_log coverage: 2,985,974 rows, 65,572 unique legs, 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl=30,802 rows/23 dates; full gate=True.
- ET `slate_date` joins everywhere; Nov 28-29 excluded; **translated_main_fair rows used = 0** (banned zero-vig rows available in fs_parlay_legs = 631421).
- Read-only local derived parquet/JSON only; SQLite not opened; zero live wiring/API/secrets/bets; all new files inside research/freebuff_runs/.
- NCAAB panel: 19,032 games with 1H scores, seasons {"2024-25": 5761, "2025-26": 5703, "2023-24": 5443, "2026-27": 2125}; F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), zero gid overlap.
- NBA: training 2025-26 n=1225; F1/F2 2023-25 1H data missing locally, so N1/N2 within-2025-26 is supplementary only (not the gate).
- NFL: available full PBP 2023-2025, n=816; 2020-2022 1H data missing locally; expanding supplemental folds only. Live NFL ladder coverage: 12 events on ['2026-12-13'] (<15 dates).
- F3 NBA live panel: 89 events, 15 ET dates, 2031 lines, 4062 legs; rule=earliest period==3 timestamp per event (start of 2H, 1H box complete).
- F3 NCAAB mapping (pregame quotes only, not used in live gate): legs=6522, games=624, dates=17. No local live in-game NCAAB totals exist.

## 2. Mechanism: extreme 1H shocks are largely priced at the live line

| fold | thr | n | mean_shock | live_delta | Over_rate | Under_rate | Under_CI_gid | mean(y-live) | B1_close_pOver | model_pOver |
|---|---|---|---|---|---|---|---|---|---|---|
| F2 | 8 | 635 | 13.297 | 20.357 | 0.4898 | 0.5102 | [0.4709, 0.5496] | 0.311 | 0.1079 | 0.4701 |
| F2 | 12 | 321 | 16.699 | 24.173 | 0.4953 | 0.5047 | [0.4486, 0.5607] | 0.9 | 0.0728 | 0.4673 |
| F2 | 15 | 172 | 19.541 | 27.361 | 0.4767 | 0.5233 | [0.4477, 0.5988] | 0.621 | 0.0522 | 0.4646 |
| F2 | 18 | 94 | 22.144 | 30.281 | 0.4574 | 0.5426 | [0.4468, 0.6383] | -0.153 | 0.0383 | 0.4623 |

OOS test fold F2 shown; F1 is in the JSON (Under ~0.52-0.56, CIs mostly include 0.50). At the live efficient-market line `L_pre + a + b*h1_shock`, extreme positive shocks have Under win rate ~0.50-0.54 and mean(y-live) near zero: the live line absorbs the shock and there is no economically large Under-reversion edge. Model pOver ~0.46 implies only a modest Under lean that is not significantly better than the 0.50 live baseline.

## 3. NCAAB F1/F2 OOS score vs BOTH baselines

| fold | n_train | n_test | live_beta | live_sigma | close_sigma |
|---|---|---|---|---|---|
| F1 | 5443 | 5761 | 1.1402 | 10.4703 | 14.4577 |
| F2 | 11204 | 5703 | 1.1218 | 10.3644 | 14.3171 |

Primary model `NC589_BASIC` on conditional live-line cells (delta<0 = better; CI clustered; BH q across all formal cells):

| fold | cell | baseline | n | base_brier | model_brier | delta | CI_gid | q_BH |
|---|---|---|---|---|---|---|---|---|
| F1 | thr12 | B1_MARKET_CLOSE | 303 | 0.394438 | 0.248177 | -0.146261 | [-0.190819, -0.105085] | 0.004075 |
| F1 | thr12 | B1_LIVE_MARKET | 303 | 0.25 | 0.248177 | -0.001823 | [-0.006108, 0.002525] | 0.598392 |
| F1 | thr15 | B1_MARKET_CLOSE | 146 | 0.427248 | 0.249893 | -0.177355 | [-0.243983, -0.110985] | 0.004075 |
| F1 | thr15 | B1_LIVE_MARKET | 146 | 0.25 | 0.249893 | -0.000107 | [-0.007024, 0.006487] | 0.985042 |
| F1 | thr18 | B1_MARKET_CLOSE | 59 | 0.407729 | 0.246441 | -0.161288 | [-0.26199, -0.060079] | 0.004075 |
| F1 | thr18 | B1_LIVE_MARKET | 59 | 0.25 | 0.246441 | -0.003559 | [-0.015704, 0.008136] | 0.664734 |
| F2 | thr12 | B1_MARKET_CLOSE | 321 | 0.428146 | 0.250784 | -0.177362 | [-0.219303, -0.136091] | 0.004075 |
| F2 | thr12 | B1_LIVE_MARKET | 321 | 0.25 | 0.250784 | 0.000784 | [-0.0027, 0.004536] | 0.778258 |
| F2 | thr15 | B1_MARKET_CLOSE | 172 | 0.43037 | 0.249911 | -0.180459 | [-0.241119, -0.118045] | 0.004075 |
| F2 | thr15 | B1_LIVE_MARKET | 172 | 0.25 | 0.249911 | -8.9e-05 | [-0.005502, 0.005148] | 0.95347 |
| F2 | thr18 | B1_MARKET_CLOSE | 94 | 0.425426 | 0.24866 | -0.176766 | [-0.268085, -0.08662] | 0.004075 |
| F2 | thr18 | B1_LIVE_MARKET | 94 | 0.25 | 0.24866 | -0.00134 | [-0.008618, 0.005711] | 0.821912 |

Full-universe and creative-model results are in the JSON (`hist_full_universe`). The large gains versus `B1_market_close` come from using halftime information that the closing baseline ignores. Against `B1_live_market` the model has no significant edge (0/4 at thr12 each fold), so the historical pass against BOTH baselines is False.

## 4. F3 NBA live panel: score vs Kalshi mid and B1_LIVE_MARKET

| cell | spec | n | dates | actual_Over | Kalshi_mid_Over | model_Over | Brier_mid | Brier_model | LL_mid | LL_model |
|---|---|---|---|---|---|---|---|---|---|---|
| ALL | NBA589_BASIC | 89 | 15 | 0.4831 | 0.4993 | 0.4772 | 0.245204 | 0.279041 | 0.681795 | 0.756339 |
| ALL | NBA589_COND | 89 | 15 | 0.4831 | 0.4993 | 0.4942 | 0.245204 | 0.267575 | 0.681795 | 0.729013 |
| thr12 | NBA589_BASIC | 12 | 6 | 0.5 | 0.5088 | 0.3269 | 0.24184 | 0.311483 | 0.6769 | 0.834134 |
| thr12 | NBA589_COND | 12 | 6 | 0.5 | 0.5088 | 0.4561 | 0.24184 | 0.290286 | 0.6769 | 0.775847 |
| thr15 | NBA589_BASIC | 6 | 4 | 0.5 | 0.5158 | 0.3021 | 0.239554 | 0.323956 | 0.672414 | 0.872256 |
| thr15 | NBA589_COND | 6 | 4 | 0.5 | 0.5158 | 0.4243 | 0.239554 | 0.312508 | 0.672414 | 0.823554 |

All models are worse than Kalshi mid on the live panel; `f3_score_pass=False` and `f3_kalshi_mid_any_pass=False`.

## 5. F3 live real-ask taker ROI (main line, exact ceil fee, spread<=0.05)

| side | model | thr | n | dates | avg_ask | hit | ROI | CI_gid | CI_date |
|---|---|---|---|---|---|---|---|---|---|
| NO | none | 8 | 24 | 9 | 0.5025 | 0.4167 | -0.20255 | [-0.59808, 0.18956] | [-0.70505, 0.0811] |
| NO | none | 10 | 16 | 7 | 0.505 | 0.4375 | -0.16667 | [-0.64158, 0.31109] | [-0.70282, 0.17565] |
| NO | none | 12 | 12 | 6 | 0.5 | 0.5 | -0.03846 | [-0.53809, 0.4658] | [-0.61832, 0.36799] |
| NO | none | 15 | 6 | 4 | 0.495 | 0.5 | -0.02913 | [-0.67949, 0.66667] | [-1.0, 0.42857] |
| YES | none | 8 | 24 | 9 | 0.5154 | 0.5833 | 0.08949 | [-0.29413, 0.42413] | [-0.19004, 0.54127] |
| YES | none | 10 | 16 | 7 | 0.5125 | 0.5625 | 0.05634 | [-0.41793, 0.51167] | [-0.28418, 0.56695] |
| YES | none | 12 | 12 | 6 | 0.5175 | 0.5 | -0.06977 | [-0.54477, 0.41071] | [-0.45799, 0.47878] |
| YES | none | 15 | 6 | 4 | 0.5267 | 0.5 | -0.08537 | [-0.71753, 0.53846] | [-0.53052, 0.73913] |
| NO | NBA589_COND|tau0.03 | 0 | 27 | 11 | 0.5011 | 0.4074 | -0.21819 | [-0.56897, 0.13881] | [-0.56385, 0.08305] |
| NO | NBA589_COND|tau0.03 | 8 | 11 | 4 | 0.5082 | 0.2727 | -0.48365 | [-1.0, 0.03806] | [-1.0, -0.00662] |
| NO | NBA589_COND|tau0.03 | 12 | 6 | 4 | 0.505 | 0.3333 | -0.36508 | [-1.0, 0.26183] | [-1.0, 0.1257] |
| YES | NBA589_COND|tau0.03 | 0 | 28 | 12 | 0.5125 | 0.4643 | -0.1281 | [-0.46739, 0.20724] | [-0.46239, 0.22646] |

Under arms are negative at every threshold; Over thr8 is +8.9% but its CI includes 0 and BH q>0.05. No ROI arm passes both clusters with BH q<=0.05 (`f3_taker_roi_pass=False`).

## 6. Maker fill-conditional simulation (diagnostic only)

| cell|policy | n | n_fill | dates | fill_rate | y_all | y_fill | adverse_vs_all |
|---|---|---|---|---|---|---|---|
| ALL|bid | 9989 | 1260 | 10 | 0.12614 | 0.50566 | 0.52698 | 0.02133 |
| ALL|bid1c | 9989 | 2508 | 10 | 0.25108 | 0.50566 | 0.51037 | 0.00471 |
| NCAAB_TOTAL|bid | 1758 | 206 | 10 | 0.11718 | 0.51024 | 0.47573 | -0.03451 |
| NCAAB_TOTAL|bid1c | 1758 | 380 | 10 | 0.21615 | 0.51024 | 0.46053 | -0.04971 |
| NBA_ALL|bid | 5536 | 677 | 9 | 0.12229 | 0.50036 | 0.53619 | 0.03583 |
| NBA_ALL|bid1c | 5536 | 1476 | 9 | 0.26662 | 0.50036 | 0.51558 | 0.01522 |
| NBA_TOTAL | 0 | - | - | - | - | - | - |
| NCAAB_TOTAL_35_65|bid | 611 | 134 | 10 | 0.21931 | 0.48773 | 0.46269 | -0.02504 |
| NCAAB_TOTAL_35_65|bid1c | 611 | 182 | 10 | 0.29787 | 0.48773 | 0.44505 | -0.04267 |

Shadow cache: 9989 rows, 10 ET dates, KXNBATOTAL present=False; gate-eligible 15+ dates=False. No maker ROI/EDGE claim is made.

## 7. Gates and verdict

- F1 pass=False (4/8); F2 pass=False (4/8).
- F3 score pass=False; F3 taker ROI pass=False; maker pass=False; AS reduction pass=False.
- **EDGE=False; DEPLOYABLE_FIX=False; VERDICT=NO EDGE.**
- Reason: the reversion hypothesis is not supported; the historical model fails the `B1_live_market` baseline; F3 fails vs Kalshi mid and F3 real-ask Under ROI is negative; maker cache lacks 15 dates and KXNBATOTAL.

## 8. Verification and artifacts

- Formal cells: 652; BH q<=0.05: 233; Holm q<=0.05: 0.
- frozen_evaluator: status=ok, variant=F3_LIVE_THR12_MAIN_UNDER_NBA589_COND, preds_rows=12, metrics={"n": 12, "hit_rate": 0.5, "brier": 0.29028553453276734, "log_loss": 0.7758465001318585, "brier_model": 0.29028553453276734, "brier_market": 0.24275, "brier_skill_vs_market": -0.19582094555207963, "ece_10bin": 0.2664931364783804, "roi_pre_fee": 0.0, "roi_post_fee": -0.0384615384615385, "roi_one_contract_post_fee": -0.0384615384615385, "p_value_roi_post_fee_le0": 0.6081959020489756}.
- blind_recompute: result=PROMOTE_OK, exit=0.
- Temp prediction dumps deleted after eval; no raw prediction CSV/parquet remains.
- Artifacts: `fbq589_xres036_c1_live_only_conditional_pace_shock_reversion.py`, `fbq589_xres036_c1_live_only_conditional_pace_shock_reversion.json`, `fbq589_xres036_c1_live_only_conditional_pace_shock_reversion.md`; shared inputs untouched.
