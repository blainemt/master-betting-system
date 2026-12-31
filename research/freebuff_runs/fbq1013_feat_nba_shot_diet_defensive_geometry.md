# FBQ-1013: NBA shot-diet geometry against opponent defensive concessions

**Verdict: NO EDGE** | Confidence: moderate that no executable OOS edge exists in NBA points/threes props from prior-season shot-diet geometry after fees, real-vig prices and multiplicity; F3 execution and historical walk-forward are both evaluated.

## Strongest counterargument first
- The shot-location tables are season-level aggregates with no game timestamps, so current-season totals would leak future games. We lag both the player diet and opponent concessions by one completed season, which discards roster/coach turnover and in-season scheme changes. Team concession rates are compressed near league average (mean league SD across teams: {"opp_3p_share": 0.0232, "opp_3p_fg": 0.0117, "opp_ra_share": 0.0245, "opp_ra_fg": 0.0235, "opp_mid_share": 0.0147}), and prior-season own team concessions only weakly persist (mean season-to-season r: {"opp_3p_share": 0.508, "opp_3p_fg": 0.223, "opp_ra_share": 0.59, "opp_ra_fg": 0.584, "opp_mid_share": 0.572}). Closing NBA prop markets already price player role, opponent defense and recent shot profile, so any residual matchup edge must survive fees, spread<=0.05, clustered bootstrap CIs and BH/Holm across all tested cells.

## What was tested
- **Hypothesis:** A lagged matchup between a player's prior-season shot-zone distribution and the opponent's prior-season zone concessions improves scoring (points) and three-point (threes) predictions versus the market close / Kalshi mid.
- **Prior-work extension (FBQ-596):** replaces the box-score rim proxy and in-season opponent paint FG% with prior-season player shot-zone shares and prior-season opponent zone concessions only.
- **Primary (preregistered):** `geom_opp_eff` = sum over zones of player prior-season smoothed zone share x opponent prior-season allowed zone FG% deviation from league x zone points value (2PT/3PT). L2 logistic offset model on real-vig `nv_over` (historical F1/F2) and Kalshi `yes_mid` (F3); Brier and log-loss with game- and ET-date-clustered bootstrap CIs.
- **Secondary branches:** H1 volume overlap (`geom_opp_vol`), H2 corner-3 vs above-the-break dependence and opponent pace/corner-3 concession interactions, H3 rim pressure x opponent prior foul rate / FTA allowed rate; plus three pregame table candidates from `player_features.pkl` and two PBP candidates (Dec-2026 window only).
- **Historical pricing:** `fs_nba_base.parquet` real-vig consensus main (`nbooks_all>=2`, vig=po+pu-1>0, DNP excluded min>=1), stats pts and tpm, 2023-24..2025-26; no synthetic translated_main_fair rows used.
- **F3 Dec-2026 execution check:** full `quote_time_log` scan (5-240 min to tip, closest to 30, both sides, `ask_valid`, spread<=0.05, settled tickers via `results.jsonl`, NBA `prop_points` and `prop_threes`); ET slate dates from `game_start_utc` converted to America/New_York; DNP excluded; canonical FBQ-911 Design B rolling-origin folds fit only on earlier dates; real Kalshi asks with exact taker fee; price-matched placebo.

## Data census and temporal-granularity check
- Shot-location tables verified as season-level regular-season aggregates only (no game timestamp): prior-season lag used for all features (target 2023-24 -> season 2022-23; 2024-25 -> 2023-24; 2025-26 -> 2024-25; 2026-27 -> 2025-26).
- NBA historical pts/tpm frame: 34626 rows, 23081 OOS test rows, 1293 games, 476 ET dates; by season: {"2023-24": 11545, "2024-25": 11855, "2025-26": 11226}; primary feature coverage 0.857 (OOS 0.861)
- F3 quote coverage audit (all sports, full quote_time_log + results): 22 settled ET dates (2026-12-03..2026-12-29), 36044 settled tickers / 72088 ticker-side legs; 15+ dates & 23k+ legs gate = True (files=656, rows_scanned=3846254)
- F3 NBA pts/tpm rows: 7523 (OOS model rows 5988, 18 ET dates; OOS dates 14); primary coverage 0.915
- PBP coverage: NBA PBP window ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'] (6 ET dates); PBP candidates have no historical WF sample (n=0, p=1) and are tested only in strict prior-PBP-date F3 folds: {"C17_pbp_stint_share": {"n": 1917, "n_dates": 4}, "C18_pbp_transition_rate": {"n": 1940, "n_dates": 4}}.
- ET conversion: all UTC timestamps converted to America/New_York before joins; no UTC[:10] slicing on box/quote timestamps.

## Historical walk-forward calibration (model vs real-vig market close, negative delta = model better)
| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| Hist WF NBA geom_opp_eff primary vs nv_over (F1+F2 pooled) [brier] | 19882 | 323 | 0.24497 | 0.24474 | -0.00023 | [-0.00051, +0.00005] | [-0.00051, +0.00006] | 0.1100 | 0.2539 | 1.0000 |
| Hist WF NBA geom_opp_eff primary vs nv_over (F1+F2 pooled) [logloss] | 19882 | 323 | 0.68290 | 0.68240 | -0.00049 | [-0.00108, +0.00007] | [-0.00107, +0.00010] | 0.0910 | 0.2496 | 1.0000 |
| Hist WF NBA geom_opp_eff primary pts vs nv_over (F1+F2 pooled) [brier] | 10663 | 323 | 0.24943 | 0.24933 | -0.00010 | [-0.00034, +0.00015] | [-0.00036, +0.00017] | 0.4560 | 0.5685 | 1.0000 |
| Hist WF NBA geom_opp_eff primary pts vs nv_over (F1+F2 pooled) [logloss] | 10663 | 323 | 0.69200 | 0.69180 | -0.00020 | [-0.00072, +0.00032] | [-0.00071, +0.00033] | 0.4640 | 0.5711 | 1.0000 |
| Hist WF NBA geom_opp_eff primary tpm vs nv_over (F1+F2 pooled) [brier] | 9219 | 322 | 0.23982 | 0.23943 | -0.00039 | [-0.00083, +0.00004] | [-0.00082, +0.00004] | 0.0850 | 0.2473 | 1.0000 |
| Hist WF NBA geom_opp_eff primary tpm vs nv_over (F1+F2 pooled) [logloss] | 9219 | 322 | 0.67237 | 0.67154 | -0.00084 | [-0.00174, +0.00010] | [-0.00182, +0.00005] | 0.0730 | 0.2368 | 1.0000 |
| Hist WF NBA geom_opp_eff primary vs nv_over (F1) [brier] | 10094 | 162 | 0.24444 | 0.24424 | -0.00020 | [-0.00060, +0.00022] | [-0.00059, +0.00020] | 0.3620 | 0.4634 | 1.0000 |
| Hist WF NBA geom_opp_eff primary vs nv_over (F1) [logloss] | 10094 | 162 | 0.68180 | 0.68137 | -0.00043 | [-0.00131, +0.00040] | [-0.00128, +0.00041] | 0.3160 | 0.4248 | 1.0000 |
| Hist WF NBA geom_opp_eff primary vs nv_over (F2) [brier] | 9788 | 161 | 0.24552 | 0.24525 | -0.00027 | [-0.00066, +0.00014] | [-0.00067, +0.00014] | 0.2050 | 0.3258 | 1.0000 |
| Hist WF NBA geom_opp_eff primary vs nv_over (F2) [logloss] | 9788 | 161 | 0.68403 | 0.68347 | -0.00056 | [-0.00135, +0.00020] | [-0.00136, +0.00029] | 0.1710 | 0.2880 | 1.0000 |
| Hist WF NBA H1 combined (eff+vol) vs nv_over (F1+F2 pooled) [brier] | 19882 | 323 | 0.24497 | 0.24474 | -0.00024 | [-0.00053, +0.00005] | [-0.00053, +0.00006] | 0.1350 | 0.2548 | 1.0000 |
| Hist WF NBA H1 combined (eff+vol) vs nv_over (F1+F2 pooled) [logloss] | 19882 | 323 | 0.68290 | 0.68240 | -0.00050 | [-0.00110, +0.00009] | [-0.00109, +0.00010] | 0.0940 | 0.2507 | 1.0000 |

## Mandatory autonomous feature discovery (all included in BH/Holm)
| Candidate | Test cell | n | Delta loss (model - market) | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---|---:|---:|---|---|---:|---:|---:|
| cand_C1_geom_opp_eff | Cand NBA C1_geom_opp_eff vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00023 | [-0.00051, +0.00004] | [-0.00050, +0.00005] | 0.1090 | 0.2539 | 1.0000 |
| cand_C1_geom_opp_eff | Cand NBA C1_geom_opp_eff vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00049 | [-0.00110, +0.00009] | [-0.00108, +0.00010] | 0.1010 | 0.2539 | 1.0000 |
| cand_C2_geom_opp_vol | Cand NBA C2_geom_opp_vol vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00025 | [-0.00055, +0.00004] | [-0.00056, +0.00003] | 0.0850 | 0.2473 | 1.0000 |
| cand_C2_geom_opp_vol | Cand NBA C2_geom_opp_vol vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00054 | [-0.00112, +0.00005] | [-0.00113, +0.00000] | 0.0740 | 0.2368 | 1.0000 |
| cand_C3_geom_3p_eff | Cand NBA C3_geom_3p_eff vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00016 | [-0.00046, +0.00013] | [-0.00044, +0.00013] | 0.2620 | 0.3870 | 1.0000 |
| cand_C3_geom_3p_eff | Cand NBA C3_geom_3p_eff vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00035 | [-0.00097, +0.00024] | [-0.00094, +0.00021] | 0.2440 | 0.3660 | 1.0000 |
| cand_C4_geom_3p_exposure | Cand NBA C4_geom_3p_exposure vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00023 | [-0.00051, +0.00006] | [-0.00051, +0.00006] | 0.1190 | 0.2539 | 1.0000 |
| cand_C4_geom_3p_exposure | Cand NBA C4_geom_3p_exposure vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00049 | [-0.00105, +0.00011] | [-0.00111, +0.00008] | 0.1250 | 0.2548 | 1.0000 |
| cand_C5_c3_dep | Cand NBA C5_c3_dep vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00002 | [-0.00032, +0.00031] | [-0.00033, +0.00030] | 0.9620 | 1.0000 | 1.0000 |
| cand_C5_c3_dep | Cand NBA C5_c3_dep vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00007 | [-0.00070, +0.00054] | [-0.00071, +0.00055] | 0.8570 | 0.9912 | 1.0000 |
| cand_C6_geom_c3_x_opp_c3 | Cand NBA C6_geom_c3_x_opp_c3 vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00014 | [-0.00044, +0.00017] | [-0.00044, +0.00017] | 0.4200 | 0.5305 | 1.0000 |
| cand_C6_geom_c3_x_opp_c3 | Cand NBA C6_geom_c3_x_opp_c3 vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00031 | [-0.00092, +0.00032] | [-0.00092, +0.00030] | 0.3540 | 0.4592 | 1.0000 |
| cand_C7_geom_c3_minus_atb_x_opp_pace | Cand NBA C7_geom_c3_minus_atb_x_opp_pace vs nv_over (F1+F2 pooled) [brier] | 19882 | +0.00071 | [+0.00030, +0.00115] | [+0.00029, +0.00112] | 0.0020 | 0.0274 | 0.1820 |
| cand_C7_geom_c3_minus_atb_x_opp_pace | Cand NBA C7_geom_c3_minus_atb_x_opp_pace vs nv_over (F1+F2 pooled) [logloss] | 19882 | +0.00142 | [+0.00054, +0.00227] | [+0.00056, +0.00231] | 0.0010 | 0.0192 | 0.0940 |
| cand_C8_rim_share | Cand NBA C8_rim_share vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00028 | [-0.00057, +0.00001] | [-0.00056, -0.00001] | 0.0540 | 0.2160 | 1.0000 |
| cand_C8_rim_share | Cand NBA C8_rim_share vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00061 | [-0.00119, -0.00002] | [-0.00120, +0.00000] | 0.0510 | 0.2129 | 1.0000 |
| cand_C9_geom_rim_x_opp_foul | Cand NBA C9_geom_rim_x_opp_foul vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00027 | [-0.00062, +0.00007] | [-0.00062, +0.00006] | 0.1260 | 0.2548 | 1.0000 |
| cand_C9_geom_rim_x_opp_foul | Cand NBA C9_geom_rim_x_opp_foul vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00058 | [-0.00127, +0.00015] | [-0.00128, +0.00013] | 0.1190 | 0.2539 | 1.0000 |
| cand_C10_geom_rim_x_opp_fta_allowed | Cand NBA C10_geom_rim_x_opp_fta_allowed vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00026 | [-0.00058, +0.00007] | [-0.00060, +0.00008] | 0.1360 | 0.2548 | 1.0000 |
| cand_C10_geom_rim_x_opp_fta_allowed | Cand NBA C10_geom_rim_x_opp_fta_allowed vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00056 | [-0.00124, +0.00014] | [-0.00122, +0.00013] | 0.1110 | 0.2539 | 1.0000 |
| cand_C11_opp_pace_dev | Cand NBA C11_opp_pace_dev vs nv_over (F1+F2 pooled) [brier] | 19882 | +0.00009 | [-0.00017, +0.00035] | [-0.00016, +0.00036] | 0.4870 | 0.5918 | 1.0000 |
| cand_C11_opp_pace_dev | Cand NBA C11_opp_pace_dev vs nv_over (F1+F2 pooled) [logloss] | 19882 | +0.00016 | [-0.00036, +0.00070] | [-0.00038, +0.00068] | 0.5910 | 0.7092 | 1.0000 |
| cand_C12_opp_foul_dev | Cand NBA C12_opp_foul_dev vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00024 | [-0.00054, +0.00010] | [-0.00055, +0.00007] | 0.1560 | 0.2723 | 1.0000 |
| cand_C12_opp_foul_dev | Cand NBA C12_opp_foul_dev vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00051 | [-0.00118, +0.00011] | [-0.00119, +0.00011] | 0.1140 | 0.2539 | 1.0000 |
| cand_C13_opp_3p_share_dev | Cand NBA C13_opp_3p_share_dev vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00022 | [-0.00051, +0.00007] | [-0.00052, +0.00007] | 0.1380 | 0.2548 | 1.0000 |
| cand_C13_opp_3p_share_dev | Cand NBA C13_opp_3p_share_dev vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00048 | [-0.00107, +0.00011] | [-0.00104, +0.00012] | 0.1170 | 0.2539 | 1.0000 |
| cand_C14_pf_c3_x_opp_pace | Cand NBA C14_pf_c3_x_opp_pace vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00003 | [-0.00035, +0.00028] | [-0.00033, +0.00028] | 0.8160 | 0.9553 | 1.0000 |
| cand_C14_pf_c3_x_opp_pace | Cand NBA C14_pf_c3_x_opp_pace vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00009 | [-0.00078, +0.00052] | [-0.00069, +0.00051] | 0.7670 | 0.9090 | 1.0000 |
| cand_C15_pf_rim_x_opp_fta | Cand NBA C15_pf_rim_x_opp_fta vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00031 | [-0.00061, -0.00001] | [-0.00060, -0.00002] | 0.0440 | 0.1920 | 1.0000 |
| cand_C15_pf_rim_x_opp_fta | Cand NBA C15_pf_rim_x_opp_fta vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00067 | [-0.00128, -0.00005] | [-0.00129, -0.00007] | 0.0340 | 0.1813 | 1.0000 |
| cand_C16_pf_p3_x_opp3pa | Cand NBA C16_pf_p3_x_opp3pa vs nv_over (F1+F2 pooled) [brier] | 19882 | -0.00029 | [-0.00056, -0.00002] | [-0.00056, -0.00003] | 0.0320 | 0.1807 | 1.0000 |
| cand_C16_pf_p3_x_opp3pa | Cand NBA C16_pf_p3_x_opp3pa vs nv_over (F1+F2 pooled) [logloss] | 19882 | -0.00062 | [-0.00121, -0.00007] | [-0.00120, -0.00009] | 0.0240 | 0.1646 | 1.0000 |
| f3_cand_C1_geom_opp_eff | F3 Cand NBA C1_geom_opp_eff vs Kalshi mid [brier] | 5988 | +0.00104 | [+0.00043, +0.00174] | [+0.00021, +0.00200] | 0.0020 | 0.0274 | 0.1820 |
| f3_cand_C1_geom_opp_eff | F3 Cand NBA C1_geom_opp_eff vs Kalshi mid [logloss] | 5988 | +0.00261 | [+0.00078, +0.00453] | [+0.00049, +0.00504] | 0.0050 | 0.0480 | 0.4400 |
| f3_cand_C2_geom_opp_vol | F3 Cand NBA C2_geom_opp_vol vs Kalshi mid [brier] | 5988 | +0.00030 | [-0.00004, +0.00063] | [+0.00008, +0.00056] | 0.0790 | 0.2446 | 1.0000 |
| f3_cand_C2_geom_opp_vol | F3 Cand NBA C2_geom_opp_vol vs Kalshi mid [logloss] | 5988 | +0.00076 | [-0.00016, +0.00168] | [+0.00022, +0.00144] | 0.1080 | 0.2539 | 1.0000 |
| f3_cand_C3_geom_3p_eff | F3 Cand NBA C3_geom_3p_eff vs Kalshi mid [brier] | 5988 | +0.00054 | [+0.00008, +0.00102] | [+0.00012, +0.00100] | 0.0180 | 0.1329 | 1.0000 |
| f3_cand_C3_geom_3p_eff | F3 Cand NBA C3_geom_3p_eff vs Kalshi mid [logloss] | 5988 | +0.00139 | [+0.00004, +0.00275] | [+0.00027, +0.00279] | 0.0440 | 0.1920 | 1.0000 |
| f3_cand_C4_geom_3p_exposure | F3 Cand NBA C4_geom_3p_exposure vs Kalshi mid [brier] | 5988 | +0.00021 | [-0.00008, +0.00050] | [-0.00004, +0.00050] | 0.1560 | 0.2723 | 1.0000 |
| f3_cand_C4_geom_3p_exposure | F3 Cand NBA C4_geom_3p_exposure vs Kalshi mid [logloss] | 5988 | +0.00066 | [-0.00015, +0.00157] | [-0.00023, +0.00164] | 0.1630 | 0.2794 | 1.0000 |
| f3_cand_C5_c3_dep | F3 Cand NBA C5_c3_dep vs Kalshi mid [brier] | 5988 | +0.00027 | [-0.00019, +0.00074] | [-0.00004, +0.00058] | 0.2880 | 0.4066 | 1.0000 |
| f3_cand_C5_c3_dep | F3 Cand NBA C5_c3_dep vs Kalshi mid [logloss] | 5988 | +0.00108 | [-0.00029, +0.00258] | [+0.00013, +0.00217] | 0.1340 | 0.2548 | 1.0000 |
| f3_cand_C6_geom_c3_x_opp_c3 | F3 Cand NBA C6_geom_c3_x_opp_c3 vs Kalshi mid [brier] | 5988 | +0.00023 | [-0.00019, +0.00063] | [-0.00011, +0.00055] | 0.2750 | 0.3969 | 1.0000 |
| f3_cand_C6_geom_c3_x_opp_c3 | F3 Cand NBA C6_geom_c3_x_opp_c3 vs Kalshi mid [logloss] | 5988 | +0.00085 | [-0.00038, +0.00218] | [-0.00006, +0.00184] | 0.2070 | 0.3258 | 1.0000 |
| f3_cand_C7_geom_c3_minus_atb_x_opp_pace | F3 Cand NBA C7_geom_c3_minus_atb_x_opp_pace vs Kalshi mid [brier] | 5988 | +0.00075 | [+0.00019, +0.00135] | [-0.00005, +0.00156] | 0.0640 | 0.2368 | 1.0000 |
| f3_cand_C7_geom_c3_minus_atb_x_opp_pace | F3 Cand NBA C7_geom_c3_minus_atb_x_opp_pace vs Kalshi mid [logloss] | 5988 | +0.00258 | [+0.00086, +0.00435] | [+0.00024, +0.00520] | 0.0310 | 0.1807 | 1.0000 |
| f3_cand_C8_rim_share | F3 Cand NBA C8_rim_share vs Kalshi mid [brier] | 5988 | +0.00026 | [-0.00011, +0.00063] | [-0.00018, +0.00062] | 0.2240 | 0.3413 | 1.0000 |
| f3_cand_C8_rim_share | F3 Cand NBA C8_rim_share vs Kalshi mid [logloss] | 5988 | +0.00073 | [-0.00042, +0.00185] | [-0.00068, +0.00202] | 0.3000 | 0.4114 | 1.0000 |
| f3_cand_C9_geom_rim_x_opp_foul | F3 Cand NBA C9_geom_rim_x_opp_foul vs Kalshi mid [brier] | 5988 | +0.00016 | [-0.00012, +0.00045] | [-0.00007, +0.00043] | 0.2960 | 0.4114 | 1.0000 |
| f3_cand_C9_geom_rim_x_opp_foul | F3 Cand NBA C9_geom_rim_x_opp_foul vs Kalshi mid [logloss] | 5988 | +0.00045 | [-0.00046, +0.00143] | [-0.00027, +0.00152] | 0.3230 | 0.4248 | 1.0000 |
| f3_cand_C10_geom_rim_x_opp_fta_allowed | F3 Cand NBA C10_geom_rim_x_opp_fta_allowed vs Kalshi mid [brier] | 5988 | +0.00027 | [-0.00015, +0.00069] | [-0.00000, +0.00060] | 0.2220 | 0.3413 | 1.0000 |
| f3_cand_C10_geom_rim_x_opp_fta_allowed | F3 Cand NBA C10_geom_rim_x_opp_fta_allowed vs Kalshi mid [logloss] | 5988 | +0.00071 | [-0.00059, +0.00203] | [-0.00010, +0.00170] | 0.2770 | 0.3969 | 1.0000 |
| f3_cand_C11_opp_pace_dev | F3 Cand NBA C11_opp_pace_dev vs Kalshi mid [brier] | 5988 | +0.00035 | [-0.00003, +0.00075] | [-0.00006, +0.00069] | 0.0900 | 0.2496 | 1.0000 |
| f3_cand_C11_opp_pace_dev | F3 Cand NBA C11_opp_pace_dev vs Kalshi mid [logloss] | 5988 | +0.00116 | [+0.00000, +0.00241] | [-0.00013, +0.00221] | 0.0700 | 0.2368 | 1.0000 |
| f3_cand_C12_opp_foul_dev | F3 Cand NBA C12_opp_foul_dev vs Kalshi mid [brier] | 5988 | +0.00045 | [-0.00004, +0.00096] | [+0.00010, +0.00089] | 0.0710 | 0.2368 | 1.0000 |
| f3_cand_C12_opp_foul_dev | F3 Cand NBA C12_opp_foul_dev vs Kalshi mid [logloss] | 5988 | +0.00121 | [-0.00041, +0.00260] | [-0.00007, +0.00264] | 0.1380 | 0.2548 | 1.0000 |
| f3_cand_C13_opp_3p_share_dev | F3 Cand NBA C13_opp_3p_share_dev vs Kalshi mid [brier] | 5988 | +0.00038 | [+0.00007, +0.00070] | [+0.00004, +0.00079] | 0.0290 | 0.1807 | 1.0000 |
| f3_cand_C13_opp_3p_share_dev | F3 Cand NBA C13_opp_3p_share_dev vs Kalshi mid [logloss] | 5988 | +0.00116 | [+0.00024, +0.00210] | [+0.00017, +0.00224] | 0.0180 | 0.1329 | 1.0000 |
| f3_cand_C17_pbp_stint_share | F3 Cand NBA C17_pbp_stint_share vs Kalshi mid (prior-PBP-date WF) [brier] | 1917 | +0.00048 | [-0.00049, +0.00139] | n/a | 0.3230 | 0.4248 | 1.0000 |
| f3_cand_C17_pbp_stint_share | F3 Cand NBA C17_pbp_stint_share vs Kalshi mid (prior-PBP-date WF) [logloss] | 1917 | +0.00186 | [-0.00089, +0.00470] | n/a | 0.1970 | 0.3205 | 1.0000 |
| f3_cand_C18_pbp_transition_rate | F3 Cand NBA C18_pbp_transition_rate vs Kalshi mid (prior-PBP-date WF) [brier] | 1940 | +0.00281 | [+0.00090, +0.00531] | n/a | 0.0000 | 0.0000 | 0.0000 |
| f3_cand_C18_pbp_transition_rate | F3 Cand NBA C18_pbp_transition_rate vs Kalshi mid (prior-PBP-date WF) [logloss] | 1940 | +0.00889 | [+0.00336, +0.01681] | n/a | 0.0000 | 0.0000 | 0.0000 |
| pbp_unavailable | Cand NBA C17_pbp_stint_share vs nv_over (F1+F2 pooled) | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 |
| pbp_unavailable | Cand NBA C18_pbp_transition_rate vs nv_over (F1+F2 pooled) | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 |
| f3_cand_C14_pf_c3_x_opp_pace | F3 Cand NBA C14_pf_c3_x_opp_pace vs Kalshi mid | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 |
| f3_cand_C15_pf_rim_x_opp_fta | F3 Cand NBA C15_pf_rim_x_opp_fta vs Kalshi mid | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 |
| f3_cand_C16_pf_p3_x_opp3pa | F3 Cand NBA C16_pf_p3_x_opp3pa vs Kalshi mid | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 |

## Historical descriptive cells (price-matched)
| Cell | n | n1 | n0 | Diff | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| Hist NBA high geom_opp_eff vs price+stat-matched controls (over minus nv_over) | 23081 | 9941 | 13140 | +0.01021 | [-0.00434, +0.02397] | [-0.00354, +0.02393] | 0.1470 | 0.2663 | 1.0000 |
| Hist NBA high geom_opp_eff minus low (over minus nv_over) | 23081 | 9941 | 13140 | +0.01011 | [-0.00440, +0.02424] | [-0.00367, +0.02360] | 0.1800 | 0.2979 | 1.0000 |

## F3 Dec-2026 calibration vs Kalshi mid
| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F3 Dec-2026 NBA geom_opp_eff primary vs Kalshi mid (pooled) [brier] | 5988 | 14 | 0.13788 | 0.13892 | +0.00104 | [+0.00044, +0.00172] | [+0.00020, +0.00200] | 0.0040 | 0.0480 | 0.3560 |
| F3 Dec-2026 NBA geom_opp_eff primary vs Kalshi mid (pooled) [logloss] | 5988 | 14 | 0.43925 | 0.44186 | +0.00261 | [+0.00086, +0.00453] | [+0.00052, +0.00508] | 0.0010 | 0.0192 | 0.0940 |
| F3 Dec-2026 NBA geom_opp_eff primary pts vs Kalshi mid [brier] | 3027 | 14 | 0.14359 | 0.14528 | +0.00169 | [+0.00063, +0.00297] | [+0.00020, +0.00352] | 0.0110 | 0.0960 | 0.9460 |
| F3 Dec-2026 NBA geom_opp_eff primary pts vs Kalshi mid [logloss] | 3027 | 14 | 0.45417 | 0.45804 | +0.00387 | [+0.00087, +0.00754] | [+0.00013, +0.00851] | 0.0390 | 0.1872 | 1.0000 |
| F3 Dec-2026 NBA geom_opp_eff primary tpm vs Kalshi mid [brier] | 2961 | 14 | 0.13205 | 0.13242 | +0.00036 | [-0.00002, +0.00081] | [+0.00007, +0.00074] | 0.0700 | 0.2368 | 1.0000 |
| F3 Dec-2026 NBA geom_opp_eff primary tpm vs Kalshi mid [logloss] | 2961 | 14 | 0.42400 | 0.42532 | +0.00132 | [+0.00005, +0.00270] | [+0.00043, +0.00246] | 0.0380 | 0.1872 | 1.0000 |
| F3 Dec-2026 NBA H1 combined (eff+vol) vs Kalshi mid [brier] | 5988 | 14 | 0.13788 | 0.13934 | +0.00146 | [+0.00070, +0.00228] | [+0.00029, +0.00282] | 0.0010 | 0.0192 | 0.0940 |
| F3 Dec-2026 NBA H1 combined (eff+vol) vs Kalshi mid [logloss] | 5988 | 14 | 0.43925 | 0.44282 | +0.00357 | [+0.00142, +0.00577] | [+0.00060, +0.00695] | 0.0050 | 0.0480 | 0.4400 |

## ROI cells (fee-adjusted dollars, real-vig historical po/pu and real Kalshi asks only)
| Cell | Domain | n bets | Dates | ROI | Hit | Avg ask | CI game | CI date | Placebo ROI | Δ vs placebo | p_used | q_BH | Holm | Folds |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|
| Hist WF NBA high geom_opp_eff YES (median split) | historical_walk_forward | 9940 | 319 | -0.1230 | 0.480 | 0.526 | [-0.1418, -0.1033] | [-0.1426, -0.1039] | -0.1289 | +0.0059 | 1.0000 | 1.0000 | 1.0000 | {"F1": -0.12136936538777528, "F2": -0.12489170807026082} |
| Hist WF NBA low geom_opp_eff NO (median split) | historical_walk_forward | 9903 | 313 | -0.0660 | 0.525 | 0.541 | [-0.0863, -0.0459] | [-0.0863, -0.0471] | -0.0710 | +0.0050 | 1.0000 | 1.0000 | 1.0000 | {"F1": -0.060053879640292164, "F2": -0.0714463519270494} |
| F3 NBA geom_opp_eff model-rule (p-ask>=0.02) band 0.20-0.80 | f3_dec2026 | 418 | 10 | -0.1718 | 0.440 | 0.489 | [-0.2937, -0.0519] | [-0.2793, -0.0662] | -0.0718 | -0.1000 | 0.9970 | 1.0000 | 1.0000 | {"1.0": -0.14794759951223493, "2.0": -0.6331679447168045, "3.0": -1.0} |
| F3 NBA geom_opp_eff model-rule (p-ask>=0.02) band 0.35-0.65 | f3_dec2026 | 63 | 7 | -0.4387 | 0.270 | 0.457 | [-0.6671, -0.2301] | [-0.5549, -0.1908] | -0.0507 | -0.3880 | 1.0000 | 1.0000 | 1.0000 | {"1.0": -0.39493267021484185, "2.0": -0.7395833333333334} |
| F3 NBA high geom_opp_eff YES (median split) | f3_dec2026 | 1232 | 13 | -0.0409 | 0.450 | 0.449 | [-0.1240, +0.0428] | [-0.1155, +0.0264] | -0.0742 | +0.0333 | 0.8881 | 1.0000 | 1.0000 | {"1.0": -0.04037743063237344, "2.0": 0.05018909371070611, "3.0": -0.09709116653947523} |
| F3 NBA low geom_opp_eff NO (median split) | f3_dec2026 | 1189 | 14 | -0.0456 | 0.524 | 0.523 | [-0.1238, +0.0366] | [-0.1280, +0.0343] | -0.0812 | +0.0357 | 0.8866 | 1.0000 | 1.0000 | {"1.0": -0.12283896976007314, "2.0": 0.09120821862462831, "3.0": -0.05375274116646561} |
| F3 NBA H1 combined (eff+vol) model-rule band 0.20-0.80 | f3_dec2026 | 449 | 12 | -0.1395 | 0.454 | 0.487 | [-0.2469, -0.0289] | [-0.2117, +0.0448] | -0.0745 | -0.0650 | 0.9935 | 1.0000 | 1.0000 | {"1.0": -0.14669694698668517, "2.0": -0.08145012321259325, "3.0": 0.21527777777777762} |

- Skipped ROI cells (<10 bets): Hist WF NBA geom_opp_eff model-rule (p-ask>=0.02) band 0.20-0.80 n=0 (n_bets<10); Hist WF NBA geom_opp_eff model-rule (p-ask>=0.02) band 0.35-0.65 n=0 (n_bets<10)

## Verdict and gate
- Verdict: **NO EDGE** | confidence: moderate for NO EDGE on NBA points/threes props; prior-season shot-diet geometry does not beat real-vig closes or Kalshi mid after fees and multiplicity.
- Model beats both B1_market_close and Kalshi mid on Brier and log-loss (primary pooled): False
- Multiplicity: 96 cells tested; BH q<=0.05: 10; Holm<=0.05: 2.
- EDGE cells: none | DEPLOYABLE FIX/process cells: none.
- Min 50 bets by any ROI cell: True | Min 15 ET dates by any ROI cell: True.
- Gate requires real-price fee-adjusted ROI>0, both game- and ET-date-clustered 95% CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, fold-consistent positive direction, and model beats B1_market_close and Kalshi mid on Brier/log-loss.
- No maker-ROI claim was made; maker fill simulation not applicable (no maker claim). No SQLite opened; no holdout touched; no fitting on Nov 28-29, 2026.

## Next branches (2)
1. Add within-season player tracking / shot-chart game logs (time-stamped, pregame-safe) or player-level opponent zone-defense matchup data to replace the stale prior-season concession snapshot; test a single pre-declared cell over >=15 ET dates with real asks.
2. Test whether lagged shot-diet geometry improves only the residuals of market-calibrated player role changes (e.g., new team / changed role) using multi-season lineup/PBP data, or move to cross-market total/threes-league effects where pricing inefficiency is more plausible.

## Artifacts
- Report: `research/freebuff_runs/fbq1013_feat_nba_shot_diet_defensive_geometry.md`
- Metrics: `research/freebuff_runs/fbq1013_feat_nba_shot_diet_defensive_geometry.json`
- Script: `research/freebuff_runs/fbq1013_feat_nba_shot_diet_defensive_geometry.py`
- Preregistration: `research/freebuff_runs/fbq1013_preregistration.json`
- OOS predictions CSV: not written because verdict is not EDGE/DEPLOYABLE FIX (disk hygiene)

## 5-line verified summary (for the findings owner; not appended to MASTER_FINDINGS.md)
1. OOS metric: historical primary Brier delta -0.00023 (log-loss delta -0.00049); F3 Kalshi-mid Brier delta +0.00104 (log-loss delta +0.00261).
2. 95% CI: hist Brier game [-0.00051, +0.00005] date [-0.00051, +0.00006]; F3 Brier game [+0.00044, +0.00172] date [+0.00020, +0.00200].
3. n: historical OOS rows 23081 (1293 games, 476 ET dates); F3 OOS rows 5988 (14 OOS ET dates; 18 dates in F3 frame); F3 coverage gate True.
4. Verdict: NO EDGE (BH q<=0.05 10, Holm<=0.05 2 across 96 cells).
5. Artifacts: research/freebuff_runs/fbq1013_feat_nba_shot_diet_defensive_geometry.md, fbq1013_feat_nba_shot_diet_defensive_geometry.json, fbq1013_feat_nba_shot_diet_defensive_geometry.py, fbq1013_preregistration.json (OOS preds CSV not kept for non-EDGE verdict).
