# FBQ-550: NBA Corner-3PT vs Above-the-Break Geometry: Opponent Corner-3 Allowed x Star Drive-and-Kick Gravity -> Role-Player 3PM YES (35-70c)
Generated: 2026-12-25T14:31:16.955464+00:00 | Seed: 5502026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Role-player 3PM ceilings depend on whether the opponent packs the paint (conceding weakside corner 3s) vs switching perimeter screens; engineer causal pre-tip opponent corner-3 allowed and star drive-and-kick gravity proxies from prior box/PBP games and test role-player 3PM YES 35-70c strictly over logit(B1_market_close) / real Kalshi ask.
- Counter-hypothesis: corner-3 conceding and star gravity are already priced in the real-vig close/Kalshi ask and do not survive clustered uncertainty, exact ceil fees, and multiplicity control; NO EDGE.

## Data & Fixed Split
- Historical F1/F2 real-vig `consensus_main` ONLY: total legs=949,971; banned translated_main_fair rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; featured legs=33,544; by_season={'2023-24': 10872, '2024-25': 11728, '2025-26': 10944}; YES 35-70 rows=16,050; role YES 35-70 rows=9,496; base join match=1.0000, line match=1.0000.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBA3PT only): quote files=492, quote rows=2,951,200; Dec ET settled dates=19, valid settled ticker-sides=57,444; NBA 3PT tickers=3,539 across 16 ET dates; entry sides=7,021; main-line YES 35-70 sides=172; all-line YES 35-70 sides=182; matched box=7,021; DNP excluded=0; unmatched=0; featured OOS rows=7,021 over 16 ET dates and 104 games.
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; multi-date gate (15+ dates, 23k+ valid sides)=True.
- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 (16 ET dates) zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).
- Pre-registered F1-train thresholds (q=0.6, n=3,057): opp_pack_paint_index>=-0.1999; star_drive_kick_gravity>=2.3299; weakside_gravity>=0.9071; corner_gravity_index>=5.3419.

## Feature Engineering (Strictly Prior-Causal)
- Player role 3PM profile (prior 10 games): tpm/tpa/min/usg share/ast share/3P% shrunk/3PA & 3PM per 36; role-player = prior min>=12, prior usg share<0.13, prior 3PA>=1.5/g.
- Opponent corner-3 / paint-pack proxy: opponent prior-10 3PA allowed share/rate, 2PA allowed share, 3PM allowed rate, 3P% allowed, FTA allowed, AST/FGM, block rate, TOV forced; opp_pack_paint_index = 3PA_share_allowed - 2PA_share_allowed.
- Own star drive-and-kick gravity: prior-10 rotation top-usage star's AST/36, usage, AST share, FTA/36 x team prior 3PA share and team prior 3PM rate; weakside_gravity = opp concede-3 share x star drive-kick gravity; corner_gravity_index = weakside_gravity x player 3PA rate.
- Creative t2735u candidates (14) tested univariate walk-forward vs B1 on ROLE_YES_35_70: corner_gravity_index, role_corner_exposure, paint_pack_x_player3pa, star_grav_x_player3pa, star_assist3_x_player3pa, corner3_ceiling_index, weakside_lowusg, corner_x_cushion, paint_pack_x_star, opp_switch_x_star, opp_rim_x_star, grav_x_min30, c3_pt_diet, star_usg_x_concede.
- PBP-derived exact corner-3 (distance <=23 ft) allowed & star-assisted 3PM (2025-26 summary_slim + 2026-27 raw summaries): team-games parsed=3,154, 3PA=107,225, corner-3 PA=22,528; box opp_def_3pa_share10 vs PBP opp corner-3 share allowed corr=0.037; box star_drive_kick_gravity vs PBP star-assisted 3PM rate corr=0.551.
- 2025-26 ROLE YES 35-70 hit rate by median true PBP opponent corner-3 allowed share: high=0.457 (n=1456) vs low=0.482 (n=1454); delta=-0.0247 CI_gid=[-0.0598, 0.0103] CI_date=[-0.0609, 0.0118].

## F1/F2 OOS Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary GRAVITY_LOGIT)
| Fold | Cell | n | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | YES_35_70 | 5565 | 0.2421 | 0.2469 | 0.0048 | [0.0022, 0.0076] | [0.0017, 0.0092] | 0.0333 | [0.0109, 0.0606] | 1.0000 | 1.0000 |
| F1 | HL_35_65 | 5143 | 0.2424 | 0.2472 | 0.0048 | [0.0023, 0.0076] | [0.0020, 0.0088] | 0.0323 | [0.0116, 0.0587] | 1.0000 | 1.0000 |
| F1 | ROLE_YES_35_70 | 3411 | 0.2415 | 0.2465 | 0.0050 | [0.0021, 0.0085] | [0.0016, 0.0097] | 0.0332 | [0.0096, 0.0651] | 1.0000 | 1.0000 |
| F1 | ROLE_WING_YES_35_70 | 3167 | 0.2410 | 0.2459 | 0.0049 | [0.0020, 0.0082] | [0.0018, 0.0093] | 0.0304 | [0.0086, 0.0583] | 1.0000 | 1.0000 |
| F1 | ROLE_PACK_PAINT | 2552 | 0.2423 | 0.2477 | 0.0054 | [0.0021, 0.0098] | [0.0020, 0.0098] | 0.0316 | [0.0062, 0.0692] | 1.0000 | 1.0000 |
| F1 | ROLE_STAR_GRAVITY | 1706 | 0.2425 | 0.2475 | 0.0049 | [0.0021, 0.0083] | [0.0016, 0.0096] | 0.0309 | [0.0103, 0.0584] | 1.0000 | 1.0000 |
| F1 | ROLE_CORNER_GRAVITY | 2011 | 0.2424 | 0.2481 | 0.0057 | [0.0019, 0.0109] | [0.0015, 0.0112] | 0.0402 | [0.0101, 0.0828] | 1.0000 | 1.0000 |
| F1 | ROLE_CORNER_GRAVITY_TOP | 1815 | 0.2426 | 0.2487 | 0.0061 | [0.0022, 0.0114] | [0.0015, 0.0120] | 0.0394 | [0.0104, 0.0823] | 1.0000 | 1.0000 |
| F2 | YES_35_70 | 5289 | 0.2416 | 0.2416 | -0.0000 | [-0.0008, 0.0008] | [-0.0008, 0.0007] | -0.0001 | [-0.0017, 0.0016] | 1.0000 | 1.0000 |
| F2 | HL_35_65 | 4840 | 0.2421 | 0.2422 | 0.0001 | [-0.0007, 0.0010] | [-0.0007, 0.0010] | 0.0003 | [-0.0015, 0.0020] | 1.0000 | 1.0000 |
| F2 | ROLE_YES_35_70 | 3028 | 0.2404 | 0.2399 | -0.0005 | [-0.0015, 0.0005] | [-0.0014, 0.0004] | -0.0011 | [-0.0032, 0.0010] | 1.0000 | 1.0000 |
| F2 | ROLE_WING_YES_35_70 | 2762 | 0.2412 | 0.2408 | -0.0004 | [-0.0014, 0.0007] | [-0.0013, 0.0005] | -0.0008 | [-0.0030, 0.0014] | 1.0000 | 1.0000 |
| F2 | ROLE_PACK_PAINT | 2057 | 0.2398 | 0.2399 | 0.0001 | [-0.0012, 0.0014] | [-0.0010, 0.0012] | 0.0001 | [-0.0024, 0.0028] | 1.0000 | 1.0000 |
| F2 | ROLE_STAR_GRAVITY | 1406 | 0.2423 | 0.2424 | 0.0001 | [-0.0016, 0.0018] | [-0.0014, 0.0016] | 0.0002 | [-0.0033, 0.0037] | 1.0000 | 1.0000 |
| F2 | ROLE_CORNER_GRAVITY | 1520 | 0.2418 | 0.2422 | 0.0004 | [-0.0012, 0.0019] | [-0.0009, 0.0018] | 0.0008 | [-0.0025, 0.0041] | 1.0000 | 1.0000 |
| F2 | ROLE_CORNER_GRAVITY_TOP | 1511 | 0.2433 | 0.2436 | 0.0003 | [-0.0011, 0.0019] | [-0.0011, 0.0018] | 0.0007 | [-0.0024, 0.0040] | 1.0000 | 1.0000 |

## t2735u Creative Candidate Walk-Forward Tests (univariate offset logit on ROLE_YES_35_70; ranked by mean dBrier)
- role_corner_exposure: mean_dBrier=-0.00002, pass_both_folds_all_metrics=False
- opp_rim_x_star: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- grav_x_min30: mean_dBrier=0.00000, pass_both_folds_all_metrics=False
- opp_switch_x_star: mean_dBrier=0.00001, pass_both_folds_all_metrics=False
- c3_pt_diet: mean_dBrier=0.00001, pass_both_folds_all_metrics=False
- corner3_ceiling_index: mean_dBrier=0.00003, pass_both_folds_all_metrics=False
- star_assist3_x_player3pa: mean_dBrier=0.00004, pass_both_folds_all_metrics=False
- star_grav_x_player3pa: mean_dBrier=0.00004, pass_both_folds_all_metrics=False

## Supplementary PBP Arm (within-2025-26 chronological split; cut=2026-02-03, train n=3023, test n=1895)
- YES_35_70: n=1857, dBrier=0.0043, CI_gid=[0.0015, 0.0069], CI_date=[0.0017, 0.0069], dLL=0.0089, CI_gid=[0.0032, 0.0144]
- ROLE_YES_35_70: n=1081, dBrier=0.0050, CI_gid=[0.0015, 0.0083], CI_date=[0.0021, 0.0077], dLL=0.0105, CI_gid=[0.0033, 0.0176]

## F3 Dec-2026 Real Kalshi Results (real asks, exact ceil taker fees, DNP excluded, B=2000 gid/ET-date clustered)
| Cell | n | dates | hit | mean ask | Brier mid | Brier Model | dBrier | ROI all | CI_gid | CI_date | q_BH | Edge n | Edge ROI | Edge CI_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| YES_35_70 | 172 | 16 | 0.541 | 0.525 | 0.2223 | 0.2205 | -0.0018 | -0.79% | [-12.73%, 11.05%] | [-19.68%, 13.66%] | 1.0000 | 50 | 12.63% | [-8.80%, 31.94%] |
| HL_35_65 | 111 | 15 | 0.432 | 0.437 | 0.2357 | 0.2337 | -0.0020 | -5.36% | [-23.35%, 11.49%] | [-28.79%, 15.99%] | 1.0000 | 25 | 19.86% | [-21.54%, 59.44%] |
| ROLE_YES_35_70 | 105 | 15 | 0.543 | 0.530 | 0.2286 | 0.2259 | -0.0027 | -1.30% | [-17.83%, 15.63%] | [-19.18%, 13.17%] | 1.0000 | 28 | 18.09% | [-10.43%, 46.97%] |
| ROLE_WING_YES_35_70 | 98 | 15 | 0.571 | 0.538 | 0.2291 | 0.2281 | -0.0010 | 2.40% | [-14.75%, 18.59%] | [-14.84%, 18.01%] | 1.0000 | 27 | 14.50% | [-16.84%, 41.43%] |
| ROLE_PACK_PAINT | 75 | 15 | 0.533 | 0.526 | 0.2246 | 0.2198 | -0.0048 | -2.34% | [-23.98%, 18.01%] | [-22.34%, 15.99%] | 1.0000 | 27 | 16.73% | [-14.58%, 46.77%] |
| ROLE_STAR_GRAVITY | 59 | 13 | 0.576 | 0.546 | 0.2073 | 0.2021 | -0.0052 | 1.89% | [-17.25%, 20.45%] | [-20.28%, 22.04%] | 1.0000 | 14 | 19.90% | [-21.06%, 57.07%] |
| ROLE_CORNER_GRAVITY | 68 | 14 | 0.544 | 0.542 | 0.2116 | 0.2076 | -0.0040 | -3.17% | [-23.01%, 14.21%] | [-25.31%, 14.94%] | 1.0000 | 19 | 6.29% | [-31.80%, 42.86%] |
| ROLE_CORNER_GRAVITY_TOP | 61 | 14 | 0.607 | 0.534 | 0.2070 | 0.2027 | -0.0043 | 9.50% | [-12.01%, 30.34%] | [-13.44%, 31.52%] | 1.0000 | 18 | 26.09% | [-8.35%, 56.09%] |
| ALL_LINES_YES_35_70 | 182 | 16 | 0.544 | 0.526 | 0.2195 | 0.2178 | -0.0016 | -0.46% | [-11.86%, 11.22%] | [-17.60%, 14.20%] | 1.0000 | 52 | 10.79% | [-12.50%, 33.08%] |
| ALT_YES_35_70 | 10 | 5 | 0.600 | 0.552 | 0.1711 | 0.1713 | 0.0002 | 4.90% | [-34.15%, 63.17%] | [-29.78%, 62.04%] | 1.0000 | 2 | -28.06% | [-100.00%, 38.89%] |

## Supplementary PBP Arm F3 (train 2025-26 n=4918, F3 PBP rows=5883)
- YES_35_70: n=145, dates=14, hit=0.510, mean ask=0.521, ROI_all=-5.59% CI_gid=[-18.74%, 7.27%] CI_date=[-24.69%, 11.29%], ROI_edge n=60 roi=4.02%
- ROLE_YES_35_70: n=89, dates=13, hit=0.517, mean ask=0.526, ROI_all=-5.37% CI_gid=[-24.11%, 12.84%] CI_date=[-24.90%, 11.98%], ROI_edge n=46 roi=3.93%
- ROLE_CORNER_GRAVITY: n=58, dates=12, hit=0.500, mean ask=0.528, ROI_all=-8.69% CI_gid=[-29.20%, 11.69%] CI_date=[-32.09%, 12.03%], ROI_edge n=31 roi=7.16%

## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3: shadow_sim.parquet; strict min ask <= L at bid and bid+1c)
- shadow cache rows=1,383; NBA KXNBA3PT matched rows=1,383; dates=9 (diagnostic <15 dates; not gate-qualifying).
- SH_YES_35_70 | bid: n=56, fills=15, fill_rate=0.268, y_fill=0.333, y_all=0.518, AS=-0.1845 CI_gid=[-0.3959, 0.0317], ROI_fill=-31.88% CI_gid=[-76.29%, 13.48%]
- SH_YES_35_70 | bid1c: n=56, fills=19, fill_rate=0.339, y_fill=0.368, y_all=0.518, AS=-0.1494 CI_gid=[-0.3341, 0.0515], ROI_fill=-20.81% CI_gid=[-64.97%, 27.55%]
- SH_HL_35_65 | bid: n=35, fills=11, fill_rate=0.314, y_fill=0.273, y_all=0.400, AS=-0.1273 CI_gid=[-0.3824, 0.1000], ROI_fill=-34.78% CI_gid=[-100.00%, 29.54%]
- SH_HL_35_65 | bid1c: n=35, fills=15, fill_rate=0.429, y_fill=0.333, y_all=0.400, AS=-0.0667 CI_gid=[-0.2800, 0.1250], ROI_fill=-17.90% CI_gid=[-74.20%, 40.85%]
- SH_ROLE_YES_35_70 | bid: n=34, fills=10, fill_rate=0.294, y_fill=0.400, y_all=0.588, AS=-0.1882 CI_gid=[-0.4610, 0.1000], ROI_fill=-19.52% CI_gid=[-79.80%, 46.52%]
- SH_ROLE_YES_35_70 | bid1c: n=34, fills=13, fill_rate=0.382, y_fill=0.462, y_all=0.588, AS=-0.1267 CI_gid=[-0.3753, 0.1294], ROI_fill=-1.15% CI_gid=[-59.60%, 60.78%]
- SH_ROLE_WING_YES_35_70 | bid: n=33, fills=9, fill_rate=0.273, y_fill=0.333, y_all=0.576, AS=-0.2424 CI_gid=[-0.5312, 0.0452], ROI_fill=-34.64% CI_gid=[-100.00%, 24.33%]
- SH_ROLE_WING_YES_35_70 | bid1c: n=33, fills=12, fill_rate=0.364, y_fill=0.417, y_all=0.576, AS=-0.1591 CI_gid=[-0.4167, 0.0941], ROI_fill=-12.13% CI_gid=[-71.67%, 49.63%]
- SH_ROLE_PACK_PAINT | bid: n=24, fills=10, fill_rate=0.417, y_fill=0.400, y_all=0.500, AS=-0.1000 CI_gid=[-0.3485, 0.1468], ROI_fill=-19.52% CI_gid=[-78.45%, 39.67%]
- SH_ROLE_PACK_PAINT | bid1c: n=24, fills=11, fill_rate=0.458, y_fill=0.364, y_all=0.500, AS=-0.1364 CI_gid=[-0.3714, 0.0933], ROI_fill=-25.09% CI_gid=[-80.12%, 34.42%]
- SH_ROLE_STAR_GRAVITY | bid: n=13, fills=2, fill_rate=0.154, y_fill=0.000, y_all=0.538, AS=-0.5385 CI_gid=[-0.7895, -0.1818], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%]
- SH_ROLE_STAR_GRAVITY | bid1c: n=13, fills=3, fill_rate=0.231, y_fill=0.000, y_all=0.538, AS=-0.5385 CI_gid=[-0.8000, -0.1818], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%]
- SH_ROLE_CORNER_GRAVITY | bid: n=19, fills=4, fill_rate=0.211, y_fill=0.000, y_all=0.474, AS=-0.4737 CI_gid=[-0.6667, -0.2381], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%]
- SH_ROLE_CORNER_GRAVITY | bid1c: n=19, fills=5, fill_rate=0.263, y_fill=0.000, y_all=0.474, AS=-0.4737 CI_gid=[-0.6667, -0.2353], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%]
- SH_ROLE_CORNER_GRAVITY_TOP | bid: n=16, fills=3, fill_rate=0.188, y_fill=0.000, y_all=0.500, AS=-0.5000 CI_gid=[-0.7500, -0.2143], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%]
- SH_ROLE_CORNER_GRAVITY_TOP | bid1c: n=16, fills=4, fill_rate=0.250, y_fill=0.000, y_all=0.500, AS=-0.5000 CI_gid=[-0.7368, -0.2143], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%]
- SH_SH_HL_35_65 | bid: n=35, fills=11, fill_rate=0.314, y_fill=0.273, y_all=0.400, AS=-0.1273 CI_gid=[-0.3714, 0.0909], ROI_fill=-34.78% CI_gid=[-100.00%, 27.55%]
- SH_SH_HL_35_65 | bid1c: n=35, fills=15, fill_rate=0.429, y_fill=0.333, y_all=0.400, AS=-0.0667 CI_gid=[-0.2699, 0.1322], ROI_fill=-17.90% CI_gid=[-72.90%, 42.52%]
- SH_SH_ALL_LINES_YES_35_70 | bid: n=60, fills=15, fill_rate=0.250, y_fill=0.333, y_all=0.517, AS=-0.1833 CI_gid=[-0.4000, 0.0297], ROI_fill=-31.88% CI_gid=[-80.82%, 14.45%]
- SH_SH_ALL_LINES_YES_35_70 | bid1c: n=60, fills=21, fill_rate=0.350, y_fill=0.429, y_all=0.517, AS=-0.0881 CI_gid=[-0.2490, 0.0897], ROI_fill=-11.85% CI_gid=[-50.86%, 29.41%]

## Gates & Ruling
- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ featured dates)=True; formal tests=152; BH<=0.05=0; Holm<=0.05=0; EDGE=False; DEPLOYABLE_FIX=False; deck cells=[]; edge cells=[].
- Verdict: **NO EDGE**.

## Frozen Evaluator & Blind Recompute
- Frozen evaluator preds rows=172, variant=FBQ550_TPM_YES_35_70_PRIMARY_F3_OOS, metrics={"n": 172, "hit_rate": 0.5406976744186046, "brier": 0.22052388700300465, "log_loss": 0.632391526096072, "brier_model": 0.22052388700300465, "brier_market": 0.22227616279069765, "brier_skill_vs_market": 0.00788332750436671}; blind recompute result=PROMOTE_OK, n_recomputed=172.

## Limitations
- PBP corner-3 geometry (distance <=23 ft) exists only for 2025-26 and 2026-27; F1/F2 primary folds rely on box-score proxies validated against PBP in 2025-26.
- F3 KXNBA3PT main-line YES 35-70c sample is thin (~172 sides over 16 ET dates), so clustered CIs are wide and small cells are descriptive only.
- Shadow maker cache covers 9 ET dates (<15), so maker results are diagnostic and cannot qualify the EDGE gate.

## Artifacts
- Script `fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py`; metrics `fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.json`; report `fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
