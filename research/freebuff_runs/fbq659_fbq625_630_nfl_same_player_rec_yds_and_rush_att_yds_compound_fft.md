# FBQ-659: NFL Same-Player Compound-Sum Rec + Rec_Yds & Rush_Att + Rush_Yds Exact Discrete FFT + Role/aDOT/Weather Conditioning

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; generated 2026-12-26T07:04:32.279381+00:00)

## Executive summary
- **Exact decomposition:** discrete Gamma-Poisson (NB2) per-event PMF + ZINB/NB2 count PMF; discrete FFT convolution certificate n=4 max PMF diff=1.18e-16, max tail diff=2.60e-13.
- **Historical real-vig panel:** legs rows=32598 (book_contract only; translated_main_fair rows banned=0, used=0); rec+rec_yds pairs=6354 oo / 6354 uu; rush_att+rush_yds uses causal carries ZINB proxy count marginal + real-vig rush_yds leg (flagged B1_PROXY_COMPOSITE).
- **Formal tests=416:** BH<=0.05=210, Holm<=0.05=0; F1/F2 clustered-CI+BH prob passes=106, 2020-2025 multiseason audit prob passes=104; B=2000 gid/date clustered bootstrap.
- **F3 coverage:** quote_time_log global rows=3,012,304, tickers=66,491, ET dates=24 (global 15+ gate=True); NFL player-prop quote rows=0; results.jsonl NFL rows=0; derived kalshi_2026 props rows=3725, ET dates=5, settled non-null=0; **F3 NFL-prop 15+ ET-date gate=False**.
- **Mandatory baseline gap:** Kalshi mid for NFL player props is absent historically and in F3; F3 NFL prop real-ask gate fails; shadow_sim NFL rows=0; therefore no EDGE or DEPLOYABLE FIX claim is certifiable (no synthetic-ask ROI claims).

## Data & fixed split
- Read-only inputs: `research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet`, `data/raw/nfl_week_2020.csv`..`data/raw/nfl_week_2025.csv`, `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet`, `research/ideas/data_dig/clean/nfl_play_by_play_2026.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`.
- Real-vig: `book_contract` only (`price_source` counts {'book_contract': 82076}); translated_main_fair used=0, banned rows=0; Nov 28-29 excluded; no raw UTC [:10] slicing (F3 ET slate_date = UTC -> America/New_York).
- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted. Full multi-season chronological expanding WF audit 2020-2025 (train 2020..t-1 -> test t, t=2021..2025) reported separately as non-market train-tail proxy calibration audit.
- Causal features: shifted-before-EWM prior aDOT, YAC/rec, YPC, explosive catch/carry rate, RZ TD rates, slot proxy from prior aDOT+position, opponent defense allowed EWM5, team pass rate, weather (dome, wind, cold), rest; PBP alignment (pass_location middle vs outside) structural validation: middle share by position={'OTHER': 0.3090909090909091, 'QB': 0.6153846153846154, 'RB': 0.1769403543798353, 'TE': 0.24704663212435232, 'WR': 0.21531566640685892}.

## Model & FFT certificate
- Count marginal: ZINB/NB2; for Rec+Rec_Yds count mean solved from real-vig receptions fair at line; for Rush_Att+Rush_Yds count mean = alpha_fold * max(prior carries EWM5, 0.1), ZINB dispersion fitted on train.
- Per-event yards: shifted empirical PBP catch/carry distribution (rec shift=15, rush shift=40; scaled event clipped to [-shift,100]) convolved by exact discrete FFT; per-row scale calibrated so model marginal yds tail equals real-vig yds fair (rec & rush yds legs).
- Exact Gamma-Poisson alternative: per-event shifted NB2 fitted on PBP events, conditional sum S_n ~ NB2(n*alpha, p), analytic tail with per-row scale calibrated to yds fair.
- Conditioning: Rec uses (weather, middle/outside alignment proxy, prior aDOT short/mid/deep); Rush uses (weather, QB/RB/OTHER role); composite buckets with hierarchical fallback (<250 PBP events -> marginal -> overall).
- Benchmarks: B1_MARKET_CLOSE (independent product of real-vig fair marginals) for Rec+Rec_Yds; B1_PROXY_COMPOSITE (causal carries ZINB proxy * real-vig rush yds fair) for Rush_Att+Rush_Yds; Student-t (df=4/8) & Gaussian copula fitted on train folds; BH/Holm multiplicity across all formal tests.

## F1/F2 real-vig walk-forward: Rec + Rec_Yds
| fold | cell | model | n | hit | mean B1 | mean model | dBrier | CI_gid dBrier | dLL | CI_gid dLL | q_bh(Brier) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | same_rec_yds_oo | COMPOUND_FFT | 2116 | +0.385 | +0.248 | +0.402 | -0.01856 | [-0.02512, -0.01199] | -0.04565 | [-0.06099, -0.03016] | +0.0013 |
| F1 | same_rec_yds_oo | COMPOUND_FFT_COND | 2116 | +0.385 | +0.248 | +0.425 | -0.01739 | [-0.02449, -0.00989] | -0.04321 | [-0.05942, -0.02580] | +0.0013 |
| F1 | same_rec_yds_oo | COMPOUND_NB2 | 2116 | +0.385 | +0.248 | +0.391 | -0.01882 | [-0.02481, -0.01286] | -0.04624 | [-0.06034, -0.03230] | +0.0013 |
| F1 | same_rec_yds_oo | COP_GAUSS | 2116 | +0.385 | +0.248 | +0.406 | -0.01847 | [-0.02506, -0.01170] | -0.04546 | [-0.06086, -0.03012] | +0.0013 |
| F1 | same_rec_yds_oo | COP_T4 | 2116 | +0.385 | +0.248 | +0.405 | -0.01850 | [-0.02509, -0.01223] | -0.04553 | [-0.06105, -0.03085] | +0.0013 |
| F1 | same_rec_yds_oo | COP_T8 | 2116 | +0.385 | +0.248 | +0.405 | -0.01848 | [-0.02475, -0.01207] | -0.04549 | [-0.06017, -0.03059] | +0.0013 |
| F1 | same_rec_yds_uu | COMPOUND_FFT | 2116 | +0.405 | +0.252 | +0.407 | -0.02323 | [-0.02932, -0.01716] | -0.05601 | [-0.06989, -0.04200] | +0.0013 |
| F1 | same_rec_yds_uu | COMPOUND_FFT_COND | 2116 | +0.405 | +0.252 | +0.430 | -0.02240 | [-0.02913, -0.01541] | -0.05427 | [-0.06985, -0.03828] | +0.0013 |
| F1 | same_rec_yds_uu | COMPOUND_NB2 | 2116 | +0.405 | +0.252 | +0.396 | -0.02301 | [-0.02854, -0.01784] | -0.05553 | [-0.06865, -0.04360] | +0.0013 |
| F1 | same_rec_yds_uu | COP_GAUSS | 2116 | +0.405 | +0.252 | +0.388 | -0.02285 | [-0.02814, -0.01782] | -0.05519 | [-0.06749, -0.04324] | +0.0013 |
| F1 | same_rec_yds_uu | COP_T4 | 2116 | +0.405 | +0.252 | +0.387 | -0.02282 | [-0.02821, -0.01746] | -0.05512 | [-0.06775, -0.04254] | +0.0013 |
| F1 | same_rec_yds_uu | COP_T8 | 2116 | +0.405 | +0.252 | +0.388 | -0.02284 | [-0.02835, -0.01772] | -0.05516 | [-0.06793, -0.04330] | +0.0013 |
| F2 | same_rec_yds_oo | COMPOUND_FFT | 2355 | +0.380 | +0.246 | +0.403 | -0.01843 | [-0.02481, -0.01199] | -0.04524 | [-0.06012, -0.03033] | +0.0013 |
| F2 | same_rec_yds_oo | COMPOUND_FFT_COND | 2355 | +0.380 | +0.246 | +0.425 | -0.01682 | [-0.02437, -0.00936] | -0.04190 | [-0.05903, -0.02514] | +0.0013 |
| F2 | same_rec_yds_oo | COMPOUND_NB2 | 2355 | +0.380 | +0.246 | +0.391 | -0.01853 | [-0.02460, -0.01268] | -0.04548 | [-0.05910, -0.03178] | +0.0013 |
| F2 | same_rec_yds_oo | COP_GAUSS | 2355 | +0.380 | +0.246 | +0.396 | -0.01771 | [-0.02390, -0.01136] | -0.04376 | [-0.05824, -0.02906] | +0.0013 |
| F2 | same_rec_yds_oo | COP_T4 | 2355 | +0.380 | +0.246 | +0.396 | -0.01771 | [-0.02393, -0.01139] | -0.04376 | [-0.05840, -0.02897] | +0.0013 |
| F2 | same_rec_yds_oo | COP_T8 | 2355 | +0.380 | +0.246 | +0.396 | -0.01771 | [-0.02394, -0.01181] | -0.04376 | [-0.05857, -0.02985] | +0.0013 |
| F2 | same_rec_yds_uu | COMPOUND_FFT | 2355 | +0.431 | +0.255 | +0.412 | -0.03038 | [-0.03709, -0.02378] | -0.07198 | [-0.08751, -0.05659] | +0.0013 |
| F2 | same_rec_yds_uu | COMPOUND_FFT_COND | 2355 | +0.431 | +0.255 | +0.434 | -0.03067 | [-0.03797, -0.02310] | -0.07252 | [-0.08907, -0.05554] | +0.0013 |
| F2 | same_rec_yds_uu | COMPOUND_NB2 | 2355 | +0.431 | +0.255 | +0.400 | -0.02982 | [-0.03630, -0.02352] | -0.07085 | [-0.08589, -0.05635] | +0.0013 |
| F2 | same_rec_yds_uu | COP_GAUSS | 2355 | +0.431 | +0.255 | +0.398 | -0.03026 | [-0.03614, -0.02390] | -0.07172 | [-0.08534, -0.05718] | +0.0013 |
| F2 | same_rec_yds_uu | COP_T4 | 2355 | +0.431 | +0.255 | +0.397 | -0.03024 | [-0.03641, -0.02404] | -0.07167 | [-0.08591, -0.05760] | +0.0013 |
| F2 | same_rec_yds_uu | COP_T8 | 2355 | +0.431 | +0.255 | +0.397 | -0.03025 | [-0.03630, -0.02399] | -0.07170 | [-0.08585, -0.05720] | +0.0013 |


## F1/F2 real-vig walk-forward: Rush_Att + Rush_Yds (causal carries proxy count marginal)
| fold | cell | model | n | hit | mean B1 | mean model | dBrier | CI_gid dBrier | dLL | CI_gid dLL | q_bh(Brier) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | same_rush_att_yds_oo | COMPOUND_FFT | 1097 | +0.325 | +0.219 | +0.349 | -0.01008 | [-0.01735, -0.00343] | -0.02666 | [-0.04468, -0.01005] | +0.0059 |
| F1 | same_rush_att_yds_oo | COMPOUND_FFT_COND | 1097 | +0.325 | +0.219 | +0.346 | -0.01002 | [-0.01646, -0.00311] | -0.02644 | [-0.04273, -0.00935] | +0.0059 |
| F1 | same_rush_att_yds_oo | COMPOUND_NB2 | 1097 | +0.325 | +0.219 | +0.315 | -0.01402 | [-0.01921, -0.00862] | -0.03625 | [-0.04982, -0.02172] | +0.0013 |
| F1 | same_rush_att_yds_oo | COP_GAUSS | 1097 | +0.325 | +0.219 | +0.321 | -0.01137 | [-0.01689, -0.00593] | -0.03045 | [-0.04462, -0.01650] | +0.0013 |
| F1 | same_rush_att_yds_oo | COP_T4 | 1097 | +0.325 | +0.219 | +0.321 | -0.01135 | [-0.01685, -0.00633] | -0.03039 | [-0.04493, -0.01726] | +0.0013 |
| F1 | same_rush_att_yds_oo | COP_T8 | 1097 | +0.325 | +0.219 | +0.321 | -0.01136 | [-0.01656, -0.00598] | -0.03042 | [-0.04379, -0.01660] | +0.0013 |
| F1 | same_rush_att_yds_uu | COMPOUND_FFT | 1097 | +0.412 | +0.287 | +0.424 | -0.01092 | [-0.01978, -0.00259] | -0.02466 | [-0.04511, -0.00533] | +0.0170 |
| F1 | same_rush_att_yds_uu | COMPOUND_FFT_COND | 1097 | +0.412 | +0.287 | +0.423 | -0.01107 | [-0.01922, -0.00279] | -0.02507 | [-0.04349, -0.00514] | +0.0100 |
| F1 | same_rush_att_yds_uu | COMPOUND_NB2 | 1097 | +0.412 | +0.287 | +0.390 | -0.00708 | [-0.01391, +0.00017] | -0.01650 | [-0.03297, +0.00080] | +0.0648 |
| F1 | same_rush_att_yds_uu | COP_GAUSS | 1097 | +0.412 | +0.287 | +0.397 | -0.01569 | [-0.02174, -0.00919] | -0.03741 | [-0.05111, -0.02267] | +0.0013 |
| F1 | same_rush_att_yds_uu | COP_T4 | 1097 | +0.412 | +0.287 | +0.397 | -0.01573 | [-0.02187, -0.00943] | -0.03751 | [-0.05144, -0.02318] | +0.0013 |
| F1 | same_rush_att_yds_uu | COP_T8 | 1097 | +0.412 | +0.287 | +0.397 | -0.01571 | [-0.02209, -0.00917] | -0.03746 | [-0.05197, -0.02269] | +0.0013 |
| F2 | same_rush_att_yds_oo | COMPOUND_FFT | 1177 | +0.331 | +0.224 | +0.353 | -0.00865 | [-0.01561, -0.00172] | -0.02151 | [-0.03954, -0.00284] | +0.0190 |
| F2 | same_rush_att_yds_oo | COMPOUND_FFT_COND | 1177 | +0.331 | +0.224 | +0.351 | -0.00888 | [-0.01561, -0.00202] | -0.02179 | [-0.03960, -0.00358] | +0.0198 |
| F2 | same_rush_att_yds_oo | COMPOUND_NB2 | 1177 | +0.331 | +0.224 | +0.320 | -0.01301 | [-0.01894, -0.00724] | -0.03769 | [-0.05331, -0.02238] | +0.0013 |
| F2 | same_rush_att_yds_oo | COP_GAUSS | 1177 | +0.331 | +0.224 | +0.334 | -0.01076 | [-0.01681, -0.00480] | -0.03167 | [-0.04742, -0.01647] | +0.0013 |
| F2 | same_rush_att_yds_oo | COP_T4 | 1177 | +0.331 | +0.224 | +0.334 | -0.01073 | [-0.01635, -0.00490] | -0.03160 | [-0.04665, -0.01664] | +0.0025 |
| F2 | same_rush_att_yds_oo | COP_T8 | 1177 | +0.331 | +0.224 | +0.334 | -0.01074 | [-0.01668, -0.00477] | -0.03164 | [-0.04744, -0.01634] | +0.0013 |
| F2 | same_rush_att_yds_uu | COMPOUND_FFT | 1177 | +0.400 | +0.277 | +0.416 | -0.00929 | [-0.01739, -0.00171] | -0.01836 | [-0.03758, +0.00005] | +0.0641 |
| F2 | same_rush_att_yds_uu | COMPOUND_FFT_COND | 1177 | +0.400 | +0.277 | +0.415 | -0.00971 | [-0.01702, -0.00208] | -0.01935 | [-0.03714, -0.00033] | +0.0654 |
| F2 | same_rush_att_yds_uu | COMPOUND_NB2 | 1177 | +0.400 | +0.277 | +0.383 | -0.00651 | [-0.01299, -0.00018] | -0.01260 | [-0.02831, +0.00361] | +0.1480 |
| F2 | same_rush_att_yds_uu | COP_GAUSS | 1177 | +0.400 | +0.277 | +0.396 | -0.01598 | [-0.02152, -0.01015] | -0.03776 | [-0.05058, -0.02447] | +0.0013 |
| F2 | same_rush_att_yds_uu | COP_T4 | 1177 | +0.400 | +0.277 | +0.395 | -0.01601 | [-0.02189, -0.01032] | -0.03781 | [-0.05115, -0.02475] | +0.0013 |
| F2 | same_rush_att_yds_uu | COP_T8 | 1177 | +0.400 | +0.277 | +0.395 | -0.01600 | [-0.02194, -0.01042] | -0.03778 | [-0.05123, -0.02499] | +0.0013 |


## 2020-2025 multi-season expanding WF non-market calibration audit
Non-market train-tail proxy baseline product; lines = train position median+0.5; expanding train 2020..t-1 -> test t (positive-line rows, capped 6500/season).
### Rec + Rec_Yds
| test season | n | hit | mean base | mean COMPOUND_FFT | dBrier FFT | dLL FFT | dBrier COND |
|---|---|---|---|---|---|---|---|
| 2021 | 4409 | +0.319 | +0.167 | +0.316 | -0.02308 | -0.07081 | -0.02273 |
| 2022 | 4350 | +0.308 | +0.164 | +0.311 | -0.02066 | -0.06408 | -0.02027 |
| 2023 | 4382 | +0.305 | +0.163 | +0.309 | -0.02030 | -0.06220 | -0.01939 |
| 2024 | 4255 | +0.315 | +0.161 | +0.306 | -0.02384 | -0.07234 | -0.02452 |
| 2025 | 4316 | +0.301 | +0.162 | +0.307 | -0.01901 | -0.06103 | -0.01909 |

### Rush_Att + Rush_Yds
| test season | n | hit | mean base | mean COMPOUND_FFT | dBrier FFT | dLL FFT | dBrier COND |
|---|---|---|---|---|---|---|---|
| 2021 | 2273 | +0.361 | +0.214 | +0.339 | -0.02200 | -0.05552 | -0.02245 |
| 2022 | 2286 | +0.385 | +0.209 | +0.331 | -0.02878 | -0.07569 | -0.02849 |
| 2023 | 2276 | +0.370 | +0.198 | +0.323 | -0.02814 | -0.07422 | -0.02843 |
| 2024 | 2254 | +0.371 | +0.203 | +0.328 | -0.02723 | -0.07069 | -0.02696 |
| 2025 | 2253 | +0.372 | +0.206 | +0.331 | -0.02674 | -0.06798 | -0.02693 |


## Creative causal variables (t2735u) univariate WF residual logit
| cell | feature | F1 dBrier | F2 dBrier | F2 CI_gid | F2 weight | nonnull |
|---|---|---|---|---|---|---|
| same_rec_yds_oo | adot_ewm5 | -0.00000 | +0.00001 | [-0.00001, +0.00003] | +0.003 | +1.00 |
| same_rec_yds_oo | clean_tb_nfl_p_contested_rate | -0.00048 | +0.00007 | [-0.00001, +0.00014] | +0.010 | +1.00 |
| same_rec_yds_oo | clean_tb_nfl_p_deep_tgt_share | +0.00001 | +0.00002 | [-0.00002, +0.00007] | +0.006 | +1.00 |
| same_rec_yds_oo | explosive_catch_rate_ewm5 | +0.00007 | -0.00038 | [-0.00108, +0.00029] | -0.098 | +1.00 |
| same_rec_yds_oo | opp_rec_yds_allowed_ewm5 | +0.00003 | +0.00007 | [-0.00005, +0.00019] | +0.015 | +1.00 |
| same_rec_yds_oo | rz_td_rec_rate_ewm5 | -0.00038 | -0.00004 | [-0.00027, +0.00018] | +0.026 | +1.00 |
| same_rec_yds_oo | slot_proxy_prior | +0.00004 | -0.00000 | [-0.00001, +0.00000] | +0.001 | +1.00 |
| same_rec_yds_oo | slot_x_wind | +0.00030 | +0.00002 | [-0.00008, +0.00012] | -0.010 | +1.00 |
| same_rec_yds_oo | wind_x_adot | +0.00117 | -0.00024 | [-0.00096, +0.00052] | -0.080 | +1.00 |
| same_rec_yds_oo | yac_per_rec_ewm5 | +0.00019 | -0.00003 | [-0.00007, +0.00002] | -0.006 | +1.00 |
| same_rec_yds_uu | adot_ewm5 | +0.00007 | -0.00001 | [-0.00005, +0.00004] | +0.005 | +1.00 |
| same_rec_yds_uu | clean_tb_nfl_p_contested_rate | -0.00011 | +0.00012 | [+0.00006, +0.00017] | +0.007 | +1.00 |
| same_rec_yds_uu | clean_tb_nfl_p_deep_tgt_share | +0.00014 | +0.00002 | [-0.00007, +0.00010] | -0.010 | +1.00 |
| same_rec_yds_uu | explosive_catch_rate_ewm5 | -0.00046 | -0.00020 | [-0.00094, +0.00047] | +0.075 | +1.00 |
| same_rec_yds_uu | opp_rec_yds_allowed_ewm5 | -0.00002 | -0.00051 | [-0.00085, -0.00017] | -0.040 | +1.00 |
| same_rec_yds_uu | rz_td_rec_rate_ewm5 | +0.00009 | -0.00020 | [-0.00041, +0.00001] | +0.022 | +1.00 |
| same_rec_yds_uu | slot_proxy_prior | -0.00000 | +0.00000 | [-0.00002, +0.00003] | +0.003 | +1.00 |
| same_rec_yds_uu | slot_x_wind | -0.00047 | -0.00020 | [-0.00059, +0.00015] | +0.034 | +1.00 |
| same_rec_yds_uu | wind_x_adot | -0.00104 | -0.00043 | [-0.00128, +0.00034] | +0.068 | +1.00 |
| same_rec_yds_uu | yac_per_rec_ewm5 | +0.00002 | -0.00002 | [-0.00013, +0.00009] | -0.013 | +1.00 |
| same_rush_att_yds_oo | carries_ewm5 | -0.00000 | -0.00134 | [-0.00220, -0.00053] | -0.102 | +1.00 |
| same_rush_att_yds_oo | carry_share_ewm5 | -0.00011 | -0.00065 | [-0.00119, -0.00008] | -0.061 | +1.00 |
| same_rush_att_yds_oo | clean_rz_carry_share_ewm5 | -0.00022 | -0.00024 | [-0.00097, +0.00047] | -0.093 | +1.00 |
| same_rush_att_yds_oo | cold_x_ypc | -0.00065 | -0.00033 | [-0.00097, +0.00017] | +0.039 | +1.00 |
| same_rush_att_yds_oo | dome | -0.00022 | +0.00066 | [-0.00025, +0.00148] | +0.085 | +1.00 |
| same_rush_att_yds_oo | explosive_carry_rate_ewm5 | +0.00017 | +0.00011 | [-0.00024, +0.00045] | +0.040 | +1.00 |
| same_rush_att_yds_oo | opp_rush_yds_allowed_ewm5 | -0.00210 | -0.00021 | [-0.00164, +0.00128] | +0.154 | +1.00 |
| same_rush_att_yds_oo | rz_td_rush_rate_ewm5 | -0.00000 | -0.00003 | [-0.00017, +0.00013] | -0.016 | +1.00 |
| same_rush_att_yds_oo | wind_x_carries | +0.00012 | +0.00053 | [-0.00029, +0.00132] | -0.090 | +1.00 |
| same_rush_att_yds_oo | ypc_ewm5 | -0.00015 | +0.00004 | [-0.00051, +0.00061] | +0.054 | +1.00 |
| same_rush_att_yds_uu | carries_ewm5 | +0.00093 | -0.00088 | [-0.00299, +0.00120] | +0.180 | +1.00 |
| same_rush_att_yds_uu | carry_share_ewm5 | +0.00027 | +0.00001 | [-0.00154, +0.00154] | +0.127 | +1.00 |
| same_rush_att_yds_uu | clean_rz_carry_share_ewm5 | -0.00062 | +0.00054 | [-0.00045, +0.00152] | +0.101 | +1.00 |
| same_rush_att_yds_uu | cold_x_ypc | +0.00284 | -0.00013 | [-0.00034, +0.00008] | -0.024 | +1.00 |
| same_rush_att_yds_uu | dome | -0.00075 | +0.00108 | [-0.00036, +0.00264] | -0.118 | +1.00 |
| same_rush_att_yds_uu | explosive_carry_rate_ewm5 | -0.00069 | +0.00048 | [-0.00019, +0.00112] | +0.059 | +1.00 |
| same_rush_att_yds_uu | opp_rush_yds_allowed_ewm5 | +0.00094 | +0.00087 | [-0.00098, +0.00279] | -0.153 | +1.00 |
| same_rush_att_yds_uu | rz_td_rush_rate_ewm5 | -0.00010 | +0.00027 | [-0.00044, +0.00095] | +0.056 | +1.00 |
| same_rush_att_yds_uu | wind_x_carries | -0.00136 | -0.00020 | [-0.00125, +0.00085] | +0.098 | +1.00 |
| same_rush_att_yds_uu | ypc_ewm5 | -0.00011 | -0.00005 | [-0.00011, +0.00000] | +0.005 | +1.00 |

- Creative features non-null rates and weights in JSON `creative_tests`; all F1/F2 creative tests are in formal multiplicity (n_tests included in BH/Holm).

## F3 Dec-2026 real-ask audit & derived pricing diagnostic
- Global quote_time_log: `{"rows": 3012304, "tickers": 66491, "et_dates": 24, "nov2829_rows": 0}`; NFL series: `[{"series": "KXNFLSPREAD", "rows": 68842, "tickers": 1002, "et_dates": 12}, {"series": "KXNFLTOTAL", "rows": 50844, "tickers": 741, "et_dates": 12}, {"series": "KXNFLGAME", "rows": 5352, "tickers": 78, "et_dates": 12}]`; NFL player-prop quote rows=0; results.jsonl: `{"rows": 30802, "nfl_rows": 0}`.
- Derived kalshi_2026 props audit: `{"rows": 3725, "markets": {"player_reception_yds": 1723, "player_receptions": 989, "player_rush_yds": 726, "player_pass_yds": 287}, "et_dates": 5, "date_min": "2026-12-24", "date_max": "2026-12-28", "games": 16, "valid_spread_rows": 2425, "settled_actual_nonnull": 0, "settled_y_nonnull": 0}`; F3 NFL-prop 15+ ET-date gate=False.
- Derived Rec+RecYds same-player modal pair pricing diagnostic (unsettled, no ROI claim): `{"available": true, "n": 145, "et_dates": 4, "games": 14, "mean_p_model_compound": 0.414977189190802, "mean_p_model_copula_t4": 0.3773916577240928, "mean_kalshi_mid_pair": 0.2413453448275862, "mean_prod_ask": 0.2536324137931034, "mean_combo_ask_const": 0.2752926219310345, "mean_combo_allin_cost": 0.2946029667586207, "n_model_gt_combo_allin_diagnostic": 144, "n_copula_gt_combo_allin_diagnostic": 144, "settled_rows": 0, "note": "Derived kalshi_2026 props are unsettled (0 settled outcomes); all derived props span 5 ET dates and this modal Rec+RecYds pair subset spans 4 ET dates (<15); pricing diagnostic only, NOT a settled ROI/EDGE claim; H29 1.0854 RFQ cut + exact ceil taker fee used for comparison only."}`.
- No F3 Rush_Att quotes exist in derived kalshi_2026 props; no synthetic-ask ROI/EDGE claim is made.

## RFQ haircut audit & maker fill simulation diagnostic
- RFQ audit: `{"source": "data/real_kalshi_combos.jsonl (read-only)", "total_rows": 1869, "parsed_rows": 276, "skipped": {"no_cut": 1592, "dup": 1}, "pregame_rows": 185, "pregame_ingame_excluded": 91, "direct_2leg_pregame_rows": 1, "direct_2leg_detail": [{"cut": 0.9989, "n_legs": 2, "has_containment": false, "overall_mix": "MIXED", "date": "2026-12-03", "method": "price/prod_asks"}], "method_counts_pregame": {"price/prod_asks": 176, "posted/quoted": 9}, "by_subset": {"containment_all": {"n": 56, "n_legs_median": 43.5, "raw_cut_median": 2.087334593386923, "raw_cut_q25_q75": [1.538024609353109, 3.9653086495006864], "per_leg_cut_median": 1.0169991096829372, "pair2_cut_median": 1.034287189095887, "pair2_cut_ci95": [1.0274338739149464, 1.0454578573845048]}, "containment_YES_YES": {"n": 21, "n_legs_median": 45.0, "raw_cut_median": 1.9905786474286342, "raw_cut_q25_q75": [1.29347521447545, 3.702711048073002], "per_leg_cut_median": 1.0141506194141494, "pair2_cut_median": 1.0285014788581028, "pair2_cut_ci95": [1.0185275541490941, 1.035702160358295]}, "containment_NO_NO": {"n": 20, "n_legs_median": 38.0, "raw_cut_median": 1.8539922470412833, "raw_cut_q25_q75": [1.5572733302671788, 2.7977078871742647], "per_leg_cut_median": 1.0191896127034914, "pair2_cut_median": 1.0387474666426928, "pair2_cut_ci95": [1.0235190063793183, 1.0622679794119756]}, "containment_MIXED": {"n": 15, "n_legs_median": 49.0, "raw_cut_median": 3.2229891237745796, "raw_cut_q25_q75": [1.9982572666883915, 9.664468226415897], "per_leg_cut_median": 1.0229877156347886, "pair2_cut_median": 1.046503866339683, "pair2_cut_ci95": [1.0298153661379892, 1.0712666349058761]}, "noncontainment_all": {"n": 129, "n_legs_median": 26.0, "raw_cut_median": 1.48991748991749, "raw_cut_q25_q75": [1.1427530710307947, 2.1409879843899526], "per_leg_cut_median": 1.0157940274463566, "pair2_cut_median": 1.0318375061956895, "pair2_cut_ci95": [1.0235322836152643, 1.0418464426533807]}, "noncontainment_YES_YES": {"n": 12, "n_legs_median": 15.5, "raw_cut_median": 1.2971358880489894, "raw_cut_q25_q75": [1.062831197176839, 1.4979891614917773], "per_leg_cut_median": 1.0199933836693187, "pair2_cut_median": 1.0403865027291859, "pair2_cut_ci95": [1.0047588318367187, 1.0822710667905897]}, "noncontainment_NO_NO": {"n": 7, "n_legs_median": 17.0, "raw_cut_median": 1.3744347128464331, "raw_cut_q25_q75": [1.172406100472433, 1.4335159115049265], "per_leg_cut_median": 1.0168041906827947, "pair2_cut_median": 1.0338907621900932, "pair2_cut_ci95": [1.0032135063593557, 1.0544371190585446]}, "noncontainment_MIXED": {"n": 104, "n_legs_median": 30.0, "raw_cut_median": 1.5592101990486946, "raw_cut_q25_q75": [1.1539334235370262, 2.23078726041048], "per_leg_cut_median": 1.0165841218423628, "pair2_cut_median": 1.0334432767820079, "pair2_cut_ci95": [1.023607857816818, 1.0432207459936416]}, "all_pregame": {"n": 185, "n_legs_median": 34.0, "raw_cut_median": 1.6297930243308927, "raw_cut_q25_q75": [1.2261924945194715, 2.5052553816572636], "per_leg_cut_median": 1.016760527901178, "pair2_cut_median": 1.033801971097882, "pair2_cut_ci95": [1.0273938190858036, 1.0405205949791987]}}, "containment_type_counts_pregame": {"KXNBAPTS+KXNBA3PT|NO_NO": 13, "KXNBA3PT+KXNBAPTS|YES_YES": 11, "KXNBA3PT+KXNBAPTS|NO_NO": 10, "KXNBA3PT+KXNBAPTS|MIXED": 9, "KXNBAPTS+KXNBA3PT|MIXED": 9, "KXNBAPTS+KXNBA3PT|YES_YES": 8, "KXNBAPRA+KXNBAREB|YES_YES": 5, "KXNFLRECYDS+KXNFLREC|MIXED": 5, "KXNFLRECYDS+KXNFLREC|NO_NO": 4, "KXNFLREC+KXNFLRECYDS|NO_NO": 4, "KXNFLREC+KXNFLRECYDS|MIXED": 3, "KXNFLREC+KXNFLRECYDS|YES_YES": 3, "KXNFLREC+KXNFLTD|NO_NO": 3, "KXNBAPRA+KXNBA3PT|MIXED": 3, "KXNBAPRA+KXNBAREB|NO_NO": 2, "KXNFLRECYDS+KXNFLREC|YES_YES": 2, "KXNFLRECYDS+KXNFLTD|MIXED": 2, "KXNFLRSHYDS+KXNFLTD|NO_NO": 2, "KXNBAREB+KXNBAPRA|MIXED": 2, "KXNBAPTS+KXNBAPRA|MIXED": 2, "KXNBA3PT+KXNBAPRA|YES_YES": 1, "KXNHLGOAL+KXNHLPTS|YES_YES": 1, "KXNBAREB+KXNBAPRA|YES_YES": 1, "KXNFLREC+KXNFLTD|MIXED": 1, "KXNFLRSHYDS+KXNFLTD|MIXED": 1, "KXNFLTD+KXNFLREC|MIXED": 1, "KXNFLTD+KXNFLRECYDS|MIXED": 1, "KXNFLTD+KXNFLRSHYDS|MIXED": 1, "KXNFLREC+KXNFLTD|YES_YES": 1, "KXNBAREB+KXNBAPRA|NO_NO": 1}, "ols_log_cut": {"linear_n": {"beta": [-0.21895559462558345, 0.02704485476820674, 0.0023859783196088654, 0.37674879262253613, -0.018069015290982753], "n": 185, "pred_n2_noncont_MIXED": 0.848007426902225, "pred_n2_noncont_NO_NO": 1.2360031499473776, "pred_n2_noncont_YES_YES": 0.8328223703921079, "pred_n2_cont_MIXED": 0.8500331699661688, "pred_n2_cont_NO_NO": 1.2389557476824766, "pred_n2_cont_YES_YES": 0.8348118389825918}, "log_n": {"beta": [-1.7881315043181298, 0.737381297155141, 0.06725974736163971, 0.35151650987094957, 0.032156093086091145], "n": 185, "pred_n2_noncont_MIXED": 0.2788677183988731, "pred_n2_noncont_NO_NO": 0.39633271649369467, "pred_n2_noncont_YES_YES": 0.2879807492070629, "pred_n2_cont_MIXED": 0.29826945493570617, "pred_n2_cont_NO_NO": 0.4239068759930004, "pred_n2_cont_YES_YES": 0.308016509014168}}, "empirical_pair_cut_containment_oo": 1.0285014788581028, "empirical_pair_cut_containment_uu": 1.0387474666426928, "empirical_pair_cut_noncontainment": 1.0318375061956895, "empirical_pair_cut_all_containment": 1.034287189095887, "constant_canonical_cut": 1.0854, "audit_note": "Multi-leg combo_price/prod(ask) geometric per-leg cut squared estimates the 2-leg pair cut; direct 2-leg priced containment rows are nearly absent. Empirical pair cuts are below 1.0854, so 1.0854 is the conservative tax and empirical tax is reported separately.", "custom_rows": 1869, "custom_rows_with_legs": 811, "same_player_rec_recyds_pair_occurrences": 46, "same_player_rec_recyds_pairs_with_quoted_joint_ask": 0, "same_player_rush_att_rush_yds_pair_occurrences": 0, "priced_multi_leg_cuts_n": 96, "empirical_priced_cut_median": 1.0, "per_leg_cut_median": 1.0, "direct_2leg_same_player_rec_recyds_priced_quotes": 0, "h29_constant_cut": 1.0854, "note": "No direct 2-leg same-player NFL Rec+RecYds or RushAtt+RushYds RFQ quote exists; H29 constant 1.0854 is used for F3 derived combo-ask diagnostic only (no synthetic-ask ROI claim)."}`.
- Maker fill simulation (CoS-064 Guardrail 3): `{"maker_roi_claim": false, "function_used": "maker_fill_simulator.standardize_shadow_cache", "shadow_sim_path": "fbq404_work/shadow_sim.parquet", "shadow_rows": 9989, "shadow_dates": 10, "shadow_sports": ["NBA", "NCAAB", "NHL"], "shadow_nfl_rows": 0, "standardized_rows": 9989, "maker_fill_simulator_loaded": true, "maker_fee_ceil_fn": true, "fill_conditional_at_L": {"n_fill": 1260, "E_y_fill": 0.526984126984127, "E_y_nofill": 0.5025776148470615, "adverse_selection_delta": 0.02440651213706546}, "note": "shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated for NFL same-player props. Diagnostic only; no maker ROI/EDGE claim.", "ok": true}`.
- shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated for NFL same-player props; diagnostic only, no maker ROI/EDGE claim.

## Gate checks & verdict
- `{"coverage_gate": false, "f3_global_15plus_coverage": true, "f3_nfl_prop_15date_gate": false, "kalshi_mid_available_nfl_props_hist": false, "kalshi_mid_available_nfl_props_f3_settled": false, "B1_market_close_available_rec_and_recyds_legs": true, "B1_market_close_available_rush_yds_leg": true, "B1_market_close_available_rush_att_leg": false, "EDGE": false, "DEPLOYABLE_FIX": false, "gate_note": "EDGE requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered CI, BH q<=0.05) AND positive F3 real-ask taker/fill-conditional maker ROI on 15+ ET dates. NFL player-prop Kalshi mid is absent historically/F3; quote_time_log has 0 NFL player-prop rows; results.jsonl has 0 NFL rows; derived kalshi_2026 props cover only 5 ET dates with zero settled outcomes; shadow_sim.parquet has zero NFL rows; Rush_Att has no real-vig market leg locally (causal proxy count marginal used, flagged B1_PROXY_COMPOSITE). Therefore no EDGE or DEPLOYABLE FIX claim is certifiable."}`
- Cell gates: `{"same_rec_yds_oo": {"baseline": "B1_MARKET_CLOSE", "F1_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8", "CREATIVE_clean_tb_nfl_p_contested_rate"], "F2_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8"], "matched_F1_F2_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8"], "F3_kalshi_mid_prob_pass": false, "F3_real_ask_roi_pass": false, "deployable_pass": false, "edge_pass": false}, "same_rec_yds_uu": {"baseline": "B1_MARKET_CLOSE", "F1_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8", "CREATIVE_clean_tb_nfl_p_contested_rate", "CREATIVE_explosive_catch_rate_ewm5", "CREATIVE_slot_x_wind", "CREATIVE_wind_x_adot"], "F2_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8", "CREATIVE_opp_rec_yds_allowed_ewm5"], "matched_F1_F2_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8"], "F3_kalshi_mid_prob_pass": false, "F3_real_ask_roi_pass": false, "deployable_pass": false, "edge_pass": false}, "same_rush_att_yds_oo": {"baseline": "B1_PROXY_COMPOSITE", "F1_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8", "CREATIVE_opp_rush_yds_allowed_ewm5"], "F2_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8", "CREATIVE_carries_ewm5", "CREATIVE_carry_share_ewm5"], "matched_F1_F2_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COMPOUND_NB2", "COP_GAUSS", "COP_T4", "COP_T8"], "F3_kalshi_mid_prob_pass": false, "F3_real_ask_roi_pass": false, "deployable_pass": false, "edge_pass": false}, "same_rush_att_yds_uu": {"baseline": "B1_PROXY_COMPOSITE", "F1_prob_pass_models": ["COMPOUND_FFT", "COMPOUND_FFT_COND", "COP_GAUSS", "COP_T4", "COP_T8"], "F2_prob_pass_models": ["COP_GAUSS", "COP_T4", "COP_T8"], "matched_F1_F2_prob_pass_models": ["COP_GAUSS", "COP_T4", "COP_T8"], "F3_kalshi_mid_prob_pass": false, "F3_real_ask_roi_pass": false, "deployable_pass": false, "edge_pass": false}}`
- **Verdict: NO EDGE**

## Frozen evaluator / blind recompute
- Primary F2 OOS panel: `F2|same_rec_yds_uu|COMPOUND_FFT_COND|vs_B1_MARKET_CLOSE`; frozen metrics: `{"n": 2355, "hit_rate": 0.43142250530785564, "brier": 0.24398656113079473, "brier_model": 0.24398656113079473, "brier_market": 0.27465627770745776, "brier_skill_vs_market": 0.1116658131125261, "log_loss": 0.6810340557292811, "log_loss_market": 0.7535556214804487, "roi_pre_fee": 0.6951447937271229, "roi_post_fee": 0.571809339946007, "p_value_roi_post_fee_le0": 0.0004997501249375312}`; blind_recompute: `{"result": "PROMOTE_OK", "n_recomputed": 2355}`.
- Frozen-evaluator ROI compares p_model with the B1 product of marginal fairs as a reproduction diagnostic; that product is NOT a real combo ask, so it is not a synthetic-ask ROI claim and is not used for EDGE.

## Guardrails
- Research only; read-only inputs (parquet/csv/jsonl; no SQLite opened/written, no live wiring, no bets/APIs/secrets, no git commit/push).
- CoS-064 Guardrail 1: real-vig book_contract / real Kalshi derived asks only; translated_main_fair rows used=0 (banned rows reported); no synthetic-ask ROI/EDGE claims.
- CoS-064 Guardrail 2: F3 ET slate_date = UTC -> America/New_York; Nov 28-29 excluded; global multi-date coverage audited; NFL-prop F3 15+ ET-date gate explicitly False.
- CoS-064 Guardrail 3: maker_fill_simulator.py run on fbq404_work/shadow_sim.parquet (zero NFL rows); no maker ROI claim.
- Disk hygiene: temp prediction dumps deleted immediately after frozen evaluator/blind recompute; no raw prediction dumps retained.

## Why this misses & next hypothesis
- **Why:** No certifiable EDGE/DEPLOYABLE FIX: mandatory gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 plus positive F3 real-ask taker/fill-conditional maker ROI on 15+ ET dates. NFL player-prop Kalshi mid is absent historically and in F3; the quote_time_log log parquets and research/forward_tracker/results.jsonl have zero NFL player rows; derived kalshi_2026 props cover 5 ET dates with zero settled outcomes; shadow_sim has zero NFL rows; Rush_Att has no real-vig leg locally (causal proxy count marginal used).
- **Next:** Obtain historical real-vig/real-mid NFL player-prop closes (Rec, Rec_Yds, Rush_Att, Rush_Yds) and 15+ ET-date settled real Kalshi NFL prop asks, plus shadow maker quotes with NFL rows, then re-run the frozen exact compound FFT vs BOTH B1_market_close and Kalshi mid with pre-registered primary cell.

## Artifacts
- Script: `research/freebuff_runs/fbq659_fbq625_630_nfl_same_player_rec_yds_and_rush_att_yds_compound_fft.py`
- Metrics JSON: `research/freebuff_runs/fbq659_fbq625_630_nfl_same_player_rec_yds_and_rush_att_yds_compound_fft.json`
- Report MD: `research/freebuff_runs/fbq659_fbq625_630_nfl_same_player_rec_yds_and_rush_att_yds_compound_fft.md`
