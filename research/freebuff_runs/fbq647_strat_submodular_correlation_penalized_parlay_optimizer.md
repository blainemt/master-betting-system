# FBQ-647: Correlation-Penalized Submodular Parlay Optimizer

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; EDGE_ACHIEVABLE=False, DEPLOYABLE_ACHIEVABLE=False; generated 2026-12-26T06:23:36.696171+00:00)

## 1. Coverage & guardrails
- F3 coverage gate=True (Dec settled ET dates=20, valid settled ticker-sides=58148, matched F3 legs=26,824 (main-line analyzed=10,131), dates=17, games=105, DNP excluded=161).
- Historical legs: NBA=146,287, NCAAB=67,005, NFL=26,196, NHL=15,641; translated_main_fair banned rows=631,421, used=0.
- ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded; exact ceil taker fees; H29 RFQ cut=1.0854; zero SQLite writes; read-only inputs only.
- Baselines: F1/F2 real-vig B1_HIST product (consensus_main / book_contract); F3 Kalshi mid product, two-sided devig B1 proxy, and CONST_CORR_MID. Historical Kalshi mid is unavailable locally (quote_time_log covers 2026-12 only), so strict dual-baseline EDGE/DEPLOYABLE claims are withheld.

## 2. Method
- Ticket assembly per (ET date, sport) slate: submodular-style greedy forward selection maximizing expected log-wealth at a fixed 2% bankroll stake, using calibrated marginals, exact/trivariate Gaussian copula joint probabilities, exact arithmetic containment (NBA same-player PTS+3PM with L_pts <= 3*L_tpm), minus lambda * shared-game co-bust excess.
- Naive independent control uses the same candidate pool with independent product probabilities and no shared-game penalty. Lambda sensitivity grid={0,2} (primary 1.0).
- Clusters: bootstrap B=2000 by member-game cluster and by ET slate date; BH/Holm across all formal tests.

## 3. F1/F2 OOS probability results (vs B1_HIST)
| cell | fold | n | dates | hit | mean p_model | mean p_B1 | d_brier | d_ll | ci_gid_brier | ci_date_brier |
|---|---|---|---|---|---|---|---|---|---|---|
| OPT_K2_YES | F1 | 1220 | 190 | 0.2344 | 0.2548 | 0.2621 | -0.00030 | -0.00081 | [-0.00079, 0.00015] | [-0.00076, 0.00017] |
| OPT_K2_YES | F2 | 1754 | 196 | 0.2400 | 0.2478 | 0.2520 | 0.00009 | 0.00027 | [-0.00052, 0.00067] | [-0.00049, 0.00066] |
| OPT_K2_NO | F1 | 1220 | 190 | 0.2770 | 0.2523 | 0.2596 | 0.00045 | 0.00122 | [-0.00008, 0.00098] | [-0.00013, 0.00102] |
| OPT_K2_NO | F2 | 1754 | 196 | 0.2759 | 0.2448 | 0.2494 | 0.00041 | 0.00111 | [-0.00020, 0.00101] | [-0.00022, 0.00103] |
| OPT_K3_YES | F1 | 1220 | 190 | 0.1107 | 0.1207 | 0.1304 | 0.00006 | 0.00035 | [-0.00050, 0.00065] | [-0.00046, 0.00064] |
| OPT_K3_YES | F2 | 1754 | 196 | 0.1209 | 0.1215 | 0.1268 | 0.00035 | 0.00155 | [-0.00023, 0.00096] | [-0.00022, 0.00094] |
| OPT_K3_NO | F1 | 1220 | 190 | 0.1525 | 0.1185 | 0.1282 | 0.00085 | 0.00422 | [0.00020, 0.00152] | [0.00019, 0.00155] |
| OPT_K3_NO | F2 | 1754 | 196 | 0.1363 | 0.1186 | 0.1244 | 0.00086 | 0.00442 | [0.00021, 0.00157] | [0.00023, 0.00152] |
| OPT_K3_MIX | F1 | 1220 | 190 | 0.1295 | 0.1178 | 0.1266 | 0.00032 | 0.00151 | [-0.00016, 0.00082] | [-0.00013, 0.00076] |
| OPT_K3_MIX | F2 | 1768 | 196 | 0.1290 | 0.1207 | 0.1250 | 0.00006 | 0.00032 | [-0.00024, 0.00038] | [-0.00025, 0.00038] |
| NAIVE_K2_YES | F1 | 1220 | 190 | 0.2410 | 0.2628 | 0.2623 | 0.00001 | 0.00003 | [-0.00004, 0.00006] | [-0.00004, 0.00007] |
| NAIVE_K2_YES | F2 | 1754 | 196 | 0.2355 | 0.2527 | 0.2519 | -0.00004 | -0.00007 | [-0.00020, 0.00012] | [-0.00020, 0.00014] |
| NAIVE_K2_NO | F1 | 1220 | 190 | 0.2779 | 0.2597 | 0.2593 | -0.00001 | -0.00002 | [-0.00006, 0.00004] | [-0.00006, 0.00005] |
| NAIVE_K2_NO | F2 | 1754 | 196 | 0.2816 | 0.2491 | 0.2489 | 0.00003 | 0.00007 | [-0.00003, 0.00008] | [-0.00003, 0.00008] |
| NAIVE_K3_YES | F1 | 1220 | 190 | 0.1246 | 0.1307 | 0.1305 | 0.00000 | 0.00001 | [-0.00002, 0.00002] | [-0.00002, 0.00002] |
| NAIVE_K3_YES | F2 | 1754 | 196 | 0.1123 | 0.1273 | 0.1269 | 0.00004 | 0.00008 | [-0.00009, 0.00016] | [-0.00009, 0.00016] |
| NAIVE_K3_NO | F1 | 1220 | 190 | 0.1451 | 0.1287 | 0.1285 | 0.00001 | 0.00005 | [-0.00001, 0.00003] | [-0.00001, 0.00004] |
| NAIVE_K3_NO | F2 | 1754 | 196 | 0.1391 | 0.1249 | 0.1249 | 0.00001 | 0.00001 | [-0.00001, 0.00003] | [-0.00001, 0.00003] |
| CONTAIN_K2_YES | F1 | 23 | 21 | 0.1739 | 0.3420 | 0.1859 | - | - | - | - |
| CONTAIN_K2_YES | F2 | 25 | 25 | 0.2800 | 0.3513 | 0.1917 | - | - | - | - |
| CONTAIN_K2_NO | F1 | 23 | 21 | 0.5652 | 0.4847 | 0.3111 | - | - | - | - |
| CONTAIN_K2_NO | F2 | 25 | 25 | 0.5600 | 0.4776 | 0.3030 | - | - | - | - |
| OPT_K2_YES_L00 | F1 | 1220 | 190 | 0.2721 | 0.2811 | 0.2597 | 0.00018 | 0.00048 | [-0.00188, 0.00221] | [-0.00170, 0.00197] |
| OPT_K2_YES_L00 | F2 | 1754 | 196 | 0.2377 | 0.2674 | 0.2513 | -0.00042 | -0.00085 | [-0.00189, 0.00092] | [-0.00192, 0.00097] |
| OPT_K2_YES_L20 | F1 | 1220 | 190 | 0.2352 | 0.2548 | 0.2621 | -0.00034 | -0.00090 | [-0.00083, 0.00016] | [-0.00079, 0.00015] |
| OPT_K2_YES_L20 | F2 | 1754 | 196 | 0.2417 | 0.2478 | 0.2520 | 0.00003 | 0.00010 | [-0.00057, 0.00060] | [-0.00054, 0.00062] |
| OPT_K2_NO_L00 | F1 | 1220 | 190 | 0.3000 | 0.2790 | 0.2576 | -0.00243 | -0.00597 | [-0.00450, -0.00046] | [-0.00448, -0.00046] |
| OPT_K2_NO_L00 | F2 | 1754 | 196 | 0.2879 | 0.2632 | 0.2484 | -0.00165 | -0.00412 | [-0.00289, -0.00047] | [-0.00286, -0.00054] |
| OPT_K2_NO_L20 | F1 | 1220 | 190 | 0.2803 | 0.2523 | 0.2596 | 0.00040 | 0.00109 | [-0.00012, 0.00095] | [-0.00017, 0.00099] |
| OPT_K2_NO_L20 | F2 | 1754 | 196 | 0.2742 | 0.2435 | 0.2482 | 0.00038 | 0.00099 | [-0.00021, 0.00100] | [-0.00023, 0.00099] |
| OPT_K3_YES_L00 | F1 | 1220 | 190 | 0.1385 | 0.1476 | 0.1291 | 0.00089 | 0.00362 | [-0.00033, 0.00207] | [-0.00021, 0.00194] |
| OPT_K3_YES_L00 | F2 | 1754 | 196 | 0.1237 | 0.1426 | 0.1266 | 0.00019 | 0.00086 | [-0.00073, 0.00102] | [-0.00063, 0.00095] |
| OPT_K3_YES_L20 | F1 | 1220 | 190 | 0.1082 | 0.1206 | 0.1304 | 0.00016 | 0.00077 | [-0.00040, 0.00075] | [-0.00034, 0.00068] |
| OPT_K3_YES_L20 | F2 | 1754 | 196 | 0.1203 | 0.1215 | 0.1268 | 0.00033 | 0.00144 | [-0.00023, 0.00092] | [-0.00022, 0.00092] |
| OPT_K3_NO_L00 | F1 | 1220 | 190 | 0.1648 | 0.1464 | 0.1271 | -0.00079 | -0.00312 | [-0.00212, 0.00049] | [-0.00230, 0.00053] |
| OPT_K3_NO_L00 | F2 | 1754 | 196 | 0.1437 | 0.1396 | 0.1244 | 0.00010 | 0.00050 | [-0.00059, 0.00075] | [-0.00071, 0.00080] |
| OPT_K3_NO_L20 | F1 | 1220 | 190 | 0.1533 | 0.1185 | 0.1281 | 0.00081 | 0.00407 | [0.00013, 0.00151] | [0.00014, 0.00148] |
| OPT_K3_NO_L20 | F2 | 1754 | 196 | 0.1363 | 0.1187 | 0.1246 | 0.00086 | 0.00439 | [0.00021, 0.00156] | [0.00021, 0.00149] |

## 4. F3 Dec-2026 real Kalshi asks: probability & ROI
| cell | n | dates | mid_dB | mid_dLL | devig_dB | corr_dB | ROI const | ROI noRFQ | ROI faircorr |
|---|---|---|---|---|---|---|---|---|---|
| OPT_K2_YES | 65 | 17 | -0.00060 | -0.00200 | -0.00060 | -0.00168 | -0.3610 | -0.3091 | -0.3120 |
| OPT_K2_NO | 65 | 17 | -0.00097 | -0.00277 | -0.00097 | -0.00082 | -0.1146 | -0.0430 | -0.0447 |
| OPT_K3_YES | 64 | 16 | -0.00057 | -0.00612 | -0.00057 | -0.00148 | -0.4767 | -0.4359 | -0.4609 |
| OPT_K3_NO | 64 | 16 | 0.00021 | 0.00080 | 0.00021 | 0.00304 | 0.3256 | 0.4322 | 0.3887 |
| OPT_K3_MIX | 64 | 16 | 0.00042 | 0.00330 | 0.00042 | 0.00118 | 0.0270 | 0.1089 | 0.0663 |
| NAIVE_K2_YES | 65 | 17 | -0.00095 | -0.00258 | -0.00095 | -0.00155 | -0.2499 | -0.1898 | -0.1938 |
| NAIVE_K2_NO | 65 | 17 | 0.00021 | 0.00003 | 0.00021 | 0.00012 | -0.1516 | -0.0830 | -0.0844 |
| NAIVE_K3_YES | 64 | 16 | 0.00056 | 0.00039 | 0.00056 | -0.00063 | -0.4929 | -0.4533 | -0.4766 |
| NAIVE_K3_NO | 64 | 16 | -0.00176 | -0.00465 | -0.00176 | -0.00055 | 0.0497 | 0.1327 | 0.0989 |
| CONTAIN_K2_YES | 58 | 16 | -0.01029 | -0.02209 | -0.01029 | -0.00946 | 0.0992 | 0.1892 | 0.2062 |
| CONTAIN_K2_NO | 58 | 16 | -0.00339 | -0.00995 | -0.00339 | -0.00252 | 0.2108 | 0.3129 | 0.3294 |
| OPT_K2_YES_L00 | 65 | 17 | -0.00238 | -0.00630 | -0.00238 | -0.00254 | -0.1668 | -0.0988 | -0.1026 |
| OPT_K2_YES_L20 | 65 | 17 | -0.00060 | -0.00200 | -0.00060 | -0.00168 | -0.3610 | -0.3091 | -0.3120 |
| OPT_K2_NO_L00 | 65 | 17 | 0.00028 | 0.00168 | 0.00028 | 0.00130 | 0.0388 | 0.1228 | 0.1206 |
| OPT_K2_NO_L20 | 65 | 17 | -0.00097 | -0.00277 | -0.00097 | -0.00082 | -0.1146 | -0.0430 | -0.0447 |
| OPT_K3_YES_L00 | 64 | 16 | -0.00049 | -0.00242 | -0.00049 | -0.00016 | -0.0650 | 0.0079 | -0.0362 |
| OPT_K3_YES_L20 | 64 | 16 | -0.00057 | -0.00612 | -0.00057 | -0.00148 | -0.4767 | -0.4359 | -0.4609 |
| OPT_K3_NO_L00 | 64 | 16 | -0.00010 | 0.00490 | -0.00010 | 0.00262 | 0.3347 | 0.4430 | 0.3976 |
| OPT_K3_NO_L20 | 64 | 16 | 0.00021 | 0.00080 | 0.00021 | 0.00304 | 0.3256 | 0.4322 | 0.3887 |

## 5. OOS log-wealth & wipeout vs naive independent selection
| fold | cell | opt logW/ticket | naive logW/ticket | delta | opt all-bust | naive all-bust | opt maxDD | naive maxDD |
|---|---|---|---|---|---|---|---|---|
| F1 | OPT_K2_YES | -0.00672 | -0.00628 | -0.00044 | 0.2158 | 0.2842 | 0.9998 | 0.9996 |
| F1 | OPT_K2_NO | -0.00402 | -0.00398 | -0.00005 | 0.2316 | 0.1526 | 0.9935 | 0.9926 |
| F1 | OPT_K3_YES | -0.00854 | -0.00697 | -0.00157 | 0.5000 | 0.4579 | 1.0000 | 0.9998 |
| F1 | OPT_K3_NO | -0.00357 | -0.00447 | 0.00091 | 0.4316 | 0.3684 | 0.9896 | 0.9961 |
| F2 | OPT_K2_YES | -0.00572 | -0.00600 | 0.00028 | 0.1276 | 0.1224 | 1.0000 | 1.0000 |
| F2 | OPT_K2_NO | -0.00338 | -0.00300 | -0.00038 | 0.1173 | 0.1173 | 0.9984 | 0.9974 |
| F2 | OPT_K3_YES | -0.00684 | -0.00777 | 0.00093 | 0.3061 | 0.3622 | 1.0000 | 1.0000 |
| F2 | OPT_K3_NO | -0.00497 | -0.00473 | -0.00024 | 0.3418 | 0.3112 | 0.9999 | 0.9999 |
| F3 | OPT_K2_YES | -0.00884 | -0.00660 | -0.00224 | 0.2941 | 0.4706 | 0.4193 | 0.3995 |
| F3 | OPT_K2_NO | -0.00303 | -0.00398 | 0.00095 | 0.2941 | 0.1765 | 0.2732 | 0.2801 |
| F3 | OPT_K3_YES | -0.01403 | -0.01150 | -0.00253 | 0.6875 | 0.6875 | 0.5856 | 0.5129 |
| F3 | OPT_K3_NO | 0.00655 | -0.00086 | 0.00740 | 0.2500 | 0.3750 | 0.1513 | 0.2896 |

## 6. Gate checks
| cell | F1 B1 | F2 B1 | F3 mid | F3 devig | F3 const-corr | 15+ dates | F3 const ROI | F3 faircorr ROI | deployable | prompt edge | strict EDGE |
|---|---|---|---|---|---|---|---|---|---|---|---|
| OPT_K2_YES | False | False | False | False | False | True | False | False | False | False | False |
| OPT_K2_NO | False | False | False | False | False | True | False | False | False | False | False |
| OPT_K3_YES | False | False | False | False | False | True | False | False | False | False | False |
| OPT_K3_NO | False | False | False | False | False | True | False | False | False | False | False |
| OPT_K3_MIX | False | False | False | False | False | True | False | False | False | False | False |
| NAIVE_K2_YES | False | False | False | False | False | True | False | False | False | False | False |
| NAIVE_K2_NO | False | False | False | False | False | True | False | False | False | False | False |
| NAIVE_K3_YES | False | False | False | False | False | True | False | False | False | False | False |
| NAIVE_K3_NO | False | False | False | False | False | True | False | False | False | False | False |
| CONTAIN_K2_YES | False | False | False | False | False | True | False | False | False | False | False |
| CONTAIN_K2_NO | False | False | False | False | False | True | False | False | False | False | False |

- Formal tests=167; BH<=0.05=19; Holm<=0.05=0.
- Achievable gate cells: prompt-edge=[]; strict CoS-088 edge=[]; deployable=[]. Strict verdict remains NO EDGE because historical Kalshi mid is unavailable for the mandatory F1&F2 dual-baseline check.

## 7. Learned pair correlations (OOS fold models)
- F1 const_rho=NBA:-0.000, NFL:-0.050, NHL:+0.050
- F2 const_rho=NBA:-0.050, NCAAB:-0.350, NFL:+0.100, NHL:-0.100
- F3 NBA const_rho=+0.050; same-player same-side rho=+0.300, same-team rho=-0.000, same-game-opp rho=-0.000.

## 8. Creative walk-forward pair variables (t2735u)
| variable | F1 d_brier | F1 d_ll | F2 d_brier | F2 d_ll | description |
|---|---|---|---|---|---|
| contain_exact | 0.00002 | 0.00005 | -0.00027 | -0.00081 | exact arithmetic pts+tpm containment (Lpts <= 3*Ltpm) |
| gap_cover | -0.00050 | -0.00126 | -0.00058 | -0.00164 | line gap Lpts - 3*Ltpm (NBA pts+tpm pairs) |
| same_game_any | -0.00000 | -0.00001 | -0.00027 | -0.00082 | same-game pair indicator (shared-game co-bust exposure) |
| same_team | 0.00000 | 0.00001 | -0.00027 | -0.00083 | same-team different-player pair indicator |
| min_leg_prob | 0.00002 | 0.00006 | -0.00029 | -0.00097 | weakest-leg probability (weakest-link) |
| prob_gap | -0.00000 | 0.00000 | -0.00021 | -0.00078 | absolute logit probability gap between legs |
| price_overround | -0.00000 | -0.00000 | -0.00029 | -0.00082 | pair ask product overround vs devig fair product |
| slate_legs | 0.00000 | 0.00000 | -0.00028 | -0.00085 | candidate legs on the same sport/date slate (DuckDB count) |

## 9. Shadow maker fill-conditional diagnostic & RFQ audit
Maker diagnostic (diagnostic only, no maker ROI claim): {"available": true, "maker_roi_claim": false, "diagnostic_only": true, "shadow_cache_rows": 9989, "shadow_n_dates": 10, "lt15_dates_diagnostic_only": true, "maker_fill_simulator_loaded": true, "maker_fee_ceil_fn": true, "fill_at_L_bid": {"n": 9989, "n_fill": 1260, "n_ask_crosses_bid_pretip": 1260, "fill_rule_equals_min_ask_le_L": true, "E_y_fill": 0.526984126984127, "E_y_nofill": 0.5025776148470615, "E_y_all": 0.5056562218440285, "adverse_selection_delta_fill_minus_all": 0.021327905140098524, "adverse_selection_delta_fill_minus_nofill": 0.02440651213706546}, "fill_at_L_plus_1c": {"n": 9989, "n_fill": 2508, "n_ask_crosses_bid_pretip": 2508, "fill_rule_equals_min_ask_le_L": true, "E_y_fill": 0.5103668261562998, "E_y_nofill": 0.5040769950541372, "E_y_all": 0.5056562218440285, "adverse_selection_delta_fill_minus_all": 0.004710604312271327, "adverse_selection_delta_fill_minus_nofill": 0.006289831102162635}, "note": "Fill-conditional diagnostic only (<15 ET dates in shadow cache; no maker ROI/EDGE claim); strict min-side pre-tip ask <= limit at bid and bid+1c."}
RFQ audit: {"pregame_rows": 183, "direct_2leg_pregame_rows": 1, "containment_all_n": 50, "containment_all_n_legs_median": 43.5, "containment_oo_n": 18, "containment_oo_pair2_cut_median": 1.0273183953324405, "containment_uu_n": 18, "containment_uu_pair2_cut_median": 1.0335497002525682, "h29_constant_cut": 1.0854, "cos088_caveat": "0 genuine 2-leg SGP quotes on disk; pair2 cuts are nth-root smear diagnostic only; EDGE requires conservative constant 1.0854 ROI and beating OOS constant-correlation baseline."}

## 10. Frozen evaluator / blind recompute
{
 "primary_cell": "OPT_K2_YES",
 "frozen_evaluator": {
  "preds_rows": 65,
  "variant": "FBQ647_PRIMARY_F3_OOS",
  "panel": "OPT_K2_YES",
  "metrics": {
   "n": 65,
   "hit_rate": 0.2,
   "brier": 0.1451958854306485,
   "log_loss": 0.461541826599231,
   "brier_model": 0.1451958854306485,
   "brier_market": 0.15015401645256632,
   "brier_skill_vs_market": 0.03302030234725073,
   "roi_post_fee": -0.36095559137946737,
   "p_value_roi_post_fee_le0": 0.9905047476261869
  }
 },
 "blind_recompute": {
  "result": "PROMOTE_OK",
  "tol": 0.01,
  "n_recomputed": 65,
  "split": {
   "status": "CLEAN",
   "checks": [
    "dates parseable (2026-12-03 .. 2026-12-25)"
   ]
  },
  "comparisons": [
   {
    "claim_path": "n",
    "metric": "n",
    "claimed_raw": 65,
    "claimed": 65.0,
    "units": "count",
    "recomputed": 65,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "hit_rate",
    "metric": "hit_rate",
    "claimed_raw": 0.2,
    "claimed": 0.2,
    "units": "fraction",
    "recomputed": 0.2,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "brier_model",
    "metric": "brier_model",
    "claimed_raw": 0.1451958854306485,
    "claimed": 0.1451958854306485,
    "units": "fraction",
    "recomputed": 0.1451958854306485,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "roi_post_fee",
    "metric": "roi_post_fee",
    "claimed_raw": -0.36095559137946737,
    "claimed": -0.36095559137946737,
    "units": "fraction",
    "recomputed": -0.36095559137946737,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "log_loss",
    "metric": "log_loss",
    "claimed_raw": 0.461541826599231,
    "claimed": 0.461541826599231,
    "units": "fraction",
    "recomputed": 0.461541826599231,
    "diff": 0.0,
    "status": "MATCH"
   }
  ],
  "blocks": [],
  "notes": [
   "split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"
  ],
  "promotion_edge": "PASS"
 }
}

## 11. Artifacts & guardrails
- Script: `research/freebuff_runs/fbq647_strat_submodular_correlation_penalized_parlay_optimizer.py`; metrics: `research/freebuff_runs/fbq647_strat_submodular_correlation_penalized_parlay_optimizer.json`; report: `research/freebuff_runs/fbq647_strat_submodular_correlation_penalized_parlay_optimizer.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- CoS-064: translated_main_fair rows banned and used=0; real-vig consensus/book fair and real Kalshi asks only; ET slate_date from UTC->America/New_York; Nov 28-29/DNP excluded; full 15+ date F3 gate; maker diagnostic only; temp prediction dumps deleted; zero live wiring/API/secrets/git commit/push.
