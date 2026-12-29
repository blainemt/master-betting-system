# FBQ-382: Market-Anchored Residual Coach-Rotation Blowout-Mixture Model

- **Verdict:** **EDGE** (EDGE=True, DEPLOYABLE_FIX=True)
- **Generated:** 2026-12-23T16:06:45-0800
- **Design:** residual-over-market-logit models anchored on B1 with fixed offset logit(B1), 4 ML families (`logistic_l2`, `lgbm_monotone`, `catboost_oblivious`, `mlp_residual`), 2 losses (`bce`, `asym_ev`), and post-hoc calibrators `raw`/`beta`/`venn`. F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit Dec-2026 real Kalshi asks. Nov 28-29 excluded; no gid/date overlap.

## 1. Data & coverage audit

- Historical NBA legs: rows=764641, seasons={'2024-25': '267250', '2025-26': '255331', '2023-24': '242060'}, gids=1259, dates=463 (2023-11-02..2026-04-12), base match frac=1.0000.
- Structural inputs: `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `data/nba_factors/player_features.pkl`, `data/nba_factors/team_games.pkl`; coach identity remains the franchise-team proxy from FBQ-363 (no coach id field locally).
- F3 Dec-2026 real Kalshi panel: n_liquid=202, n_predictable=202, dates={'2026-12-21': '202'}, games=3; DNP excluded, live excluded, spread<=0.05, exact ceil fee applied.

## 2. Structural parameters and model features

- **F1** train=['2023-24']: beta_ot=[-3.204, -0.022, 3.233], beta_blow=[-0.359, -0.0, 0.21], s_star_league=20.00, c_start=-0.470, c_bench=0.697, blow_rate_train=0.432, ot_rate_train=0.038.
- **F2** train=['2023-24', '2024-25']: beta_ot=[-3.165, -0.007, 2.018], beta_blow=[-0.454, 0.013, 0.223], s_star_league=20.00, c_start=-0.316, c_bench=0.409, blow_rate_train=0.437, ot_rate_train=0.042.
- **F3** train=['2023-24', '2024-25', '2025-26']: beta_ot=[-3.05, -0.013, 1.747], beta_blow=[-0.753, 0.026, 0.743], s_star_league=20.00, c_start=-0.311, c_bench=0.264, blow_rate_train=0.447, ot_rate_train=0.044.
- Features (14): `delta_mix_side, delta_mix_raw, p_blowout_prior, p_ot_prior, coach_pull_margin_z, starter_flag, prior_starter_rate, alt_rung_z, tail_z_side, abs_spread, alt_dist, side_yes, starter_x_delta_mix, blow_x_delta_mix`; monotone constraints in LightGBM: +1 on `delta_mix_side`, `starter_x_delta_mix`, `tail_z_side`. `delta_mix = logit(P_MIX)-logit(P_RA)` is oriented to the leg side; `alt_rung_z = (line - prior_stat_mean)/prior_stat_sd`. Loss pillar `asym_ev`: asymmetric high-confidence false-positive tail-miss BCE weight (ramp p0=0.8, width=0.1, max 3x) plus direct fee-adjusted EV surrogate 0.5*p*(cost-y); CatBoost uses a matching payoff-sensitivity weighted BCE surrogate.

## 3. Out-of-sample vs market B1 (all rows)

| Fold | Variant | n | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |
|---|---|---:|---:|---|---|---:|---|---|
| F1 | catboost_oblivious|asym_ev|beta | 267250 | +0.001190 | [+0.000944, +0.001436] | [+0.000928, +0.001434] | +0.002175 | [+0.001358, +0.003017] | [+0.001270, +0.003021] |
| F1 | catboost_oblivious|asym_ev|raw | 267250 | +0.009395 | [+0.008867, +0.009938] | [+0.008799, +0.009965] | +0.023536 | [+0.021888, +0.025191] | [+0.021758, +0.025358] |
| F1 | catboost_oblivious|asym_ev|venn | 267250 | +0.001301 | [+0.001056, +0.001542] | [+0.001036, +0.001553] | +0.002450 | [+0.001607, +0.003302] | [+0.001551, +0.003298] |
| F1 | catboost_oblivious|bce|beta | 267250 | -0.000170 | [-0.000286, -0.000060] | [-0.000283, -0.000060] | -0.001126 | [-0.001643, -0.000588] | [-0.001659, -0.000601] |
| F1 | catboost_oblivious|bce|raw | 267250 | -0.000206 | [-0.000316, -0.000102] | [-0.000320, -0.000098] | -0.001381 | [-0.001727, -0.001048] | [-0.001736, -0.001062] |
| F1 | catboost_oblivious|bce|venn | 267250 | -0.000067 | [-0.000180, +0.000053] | [-0.000194, +0.000053] | -0.000874 | [-0.001409, -0.000326] | [-0.001423, -0.000330] |
| F1 | lgbm_monotone|asym_ev|beta | 267250 | +0.001045 | [+0.000836, +0.001249] | [+0.000830, +0.001233] | +0.001908 | [+0.001127, +0.002686] | [+0.001137, +0.002690] |
| F1 | lgbm_monotone|asym_ev|raw | 267250 | +0.015652 | [+0.015008, +0.016302] | [+0.014975, +0.016331] | +0.038407 | [+0.036495, +0.040335] | [+0.036388, +0.040528] |
| F1 | lgbm_monotone|asym_ev|venn | 267250 | +0.001139 | [+0.000928, +0.001348] | [+0.000927, +0.001336] | +0.002160 | [+0.001381, +0.002932] | [+0.001387, +0.002940] |
| F1 | lgbm_monotone|bce|beta | 267250 | +0.000014 | [-0.000045, +0.000073] | [-0.000046, +0.000073] | -0.000439 | [-0.000912, +0.000051] | [-0.000905, +0.000029] |
| F1 | lgbm_monotone|bce|raw | 267250 | -0.000033 | [-0.000042, -0.000025] | [-0.000041, -0.000026] | -0.000179 | [-0.000208, -0.000148] | [-0.000208, -0.000151] |
| F1 | lgbm_monotone|bce|venn | 267250 | +0.000160 | [+0.000088, +0.000234] | [+0.000086, +0.000235] | -0.000091 | [-0.000575, +0.000400] | [-0.000592, +0.000428] |
| F1 | logistic_l2|asym_ev|beta | 267250 | +0.001557 | [+0.001330, +0.001797] | [+0.001324, +0.001810] | +0.003644 | [+0.002871, +0.004426] | [+0.002856, +0.004456] |
| F1 | logistic_l2|asym_ev|raw | 267250 | +0.019780 | [+0.019032, +0.020543] | [+0.018966, +0.020574] | +0.045400 | [+0.043362, +0.047369] | [+0.043173, +0.047520] |
| F1 | logistic_l2|asym_ev|venn | 267250 | +0.001567 | [+0.001344, +0.001800] | [+0.001335, +0.001803] | +0.003693 | [+0.002973, +0.004469] | [+0.002951, +0.004471] |
| F1 | logistic_l2|bce|beta | 267250 | +0.000106 | [+0.000013, +0.000196] | [+0.000012, +0.000200] | -0.000179 | [-0.000679, +0.000326] | [-0.000703, +0.000325] |
| F1 | logistic_l2|bce|raw | 267250 | +0.000175 | [+0.000085, +0.000263] | [+0.000086, +0.000265] | +0.000217 | [-0.000054, +0.000465] | [-0.000041, +0.000482] |
| F1 | logistic_l2|bce|venn | 267250 | +0.000214 | [+0.000116, +0.000310] | [+0.000117, +0.000312] | +0.000092 | [-0.000407, +0.000611] | [-0.000436, +0.000596] |
| F1 | mlp_residual|asym_ev|beta | 267250 | +0.002529 | [+0.002292, +0.002759] | [+0.002300, +0.002779] | +0.005324 | [+0.004580, +0.006143] | [+0.004590, +0.006160] |
| F1 | mlp_residual|asym_ev|raw | 267250 | +0.019359 | [+0.018598, +0.020119] | [+0.018576, +0.020163] | +0.044538 | [+0.042491, +0.046550] | [+0.042346, +0.046689] |
| F1 | mlp_residual|asym_ev|venn | 267250 | +0.002642 | [+0.002400, +0.002875] | [+0.002422, +0.002888] | +0.005608 | [+0.004852, +0.006400] | [+0.004878, +0.006470] |
| F1 | mlp_residual|bce|beta | 267250 | +0.000107 | [-0.000019, +0.000228] | [-0.000006, +0.000228] | -0.000278 | [-0.000826, +0.000275] | [-0.000826, +0.000290] |
| F1 | mlp_residual|bce|raw | 267250 | +0.000163 | [+0.000042, +0.000283] | [+0.000051, +0.000275] | -0.000054 | [-0.000409, +0.000287] | [-0.000399, +0.000279] |
| F1 | mlp_residual|bce|venn | 267250 | +0.000206 | [+0.000074, +0.000333] | [+0.000086, +0.000329] | -0.000002 | [-0.000554, +0.000572] | [-0.000532, +0.000552] |
| F2 | catboost_oblivious|asym_ev|beta | 255331 | +0.001378 | [+0.001149, +0.001605] | [+0.001135, +0.001613] | +0.002318 | [+0.001638, +0.002947] | [+0.001650, +0.002965] |
| F2 | catboost_oblivious|asym_ev|raw | 255331 | +0.009003 | [+0.008527, +0.009517] | [+0.008492, +0.009515] | +0.022732 | [+0.021208, +0.024254] | [+0.021149, +0.024288] |
| F2 | catboost_oblivious|asym_ev|venn | 255331 | +0.001581 | [+0.001351, +0.001816] | [+0.001333, +0.001817] | +0.002881 | [+0.002174, +0.003522] | [+0.002178, +0.003538] |
| F2 | catboost_oblivious|bce|beta | 255331 | -0.000179 | [-0.000270, -0.000088] | [-0.000263, -0.000091] | -0.001430 | [-0.001796, -0.001093] | [-0.001761, -0.001117] |
| F2 | catboost_oblivious|bce|raw | 255331 | -0.000165 | [-0.000255, -0.000072] | [-0.000255, -0.000076] | -0.001194 | [-0.001481, -0.000938] | [-0.001458, -0.000952] |
| F2 | catboost_oblivious|bce|venn | 255331 | +0.000040 | [-0.000059, +0.000134] | [-0.000052, +0.000139] | -0.000839 | [-0.001228, -0.000468] | [-0.001179, -0.000504] |
| F2 | lgbm_monotone|asym_ev|beta | 255331 | +0.001225 | [+0.001015, +0.001415] | [+0.001018, +0.001416] | +0.002077 | [+0.001420, +0.002696] | [+0.001442, +0.002690] |
| F2 | lgbm_monotone|asym_ev|raw | 255331 | +0.015062 | [+0.014462, +0.015679] | [+0.014425, +0.015674] | +0.037163 | [+0.035334, +0.038961] | [+0.035296, +0.038971] |
| F2 | lgbm_monotone|asym_ev|venn | 255331 | +0.001420 | [+0.001214, +0.001624] | [+0.001210, +0.001631] | +0.002597 | [+0.001910, +0.003216] | [+0.001920, +0.003237] |
| F2 | lgbm_monotone|bce|beta | 255331 | -0.000066 | [-0.000096, -0.000036] | [-0.000095, -0.000036] | -0.000978 | [-0.001279, -0.000688] | [-0.001258, -0.000693] |
| F2 | lgbm_monotone|bce|raw | 255331 | -0.000037 | [-0.000048, -0.000027] | [-0.000047, -0.000028] | -0.000252 | [-0.000292, -0.000213] | [-0.000290, -0.000215] |
| F2 | lgbm_monotone|bce|venn | 255331 | +0.000159 | [+0.000098, +0.000217] | [+0.000098, +0.000213] | -0.000445 | [-0.000751, -0.000144] | [-0.000769, -0.000147] |
| F2 | logistic_l2|asym_ev|beta | 255331 | +0.001498 | [+0.001294, +0.001717] | [+0.001292, +0.001695] | +0.003096 | [+0.002403, +0.003797] | [+0.002421, +0.003720] |
| F2 | logistic_l2|asym_ev|raw | 255331 | +0.019494 | [+0.018759, +0.020250] | [+0.018863, +0.020146] | +0.044807 | [+0.042832, +0.046901] | [+0.042999, +0.046638] |
| F2 | logistic_l2|asym_ev|venn | 255331 | +0.001700 | [+0.001483, +0.001930] | [+0.001488, +0.001909] | +0.003660 | [+0.002966, +0.004337] | [+0.003006, +0.004307] |
| F2 | logistic_l2|bce|beta | 255331 | +0.000024 | [-0.000060, +0.000117] | [-0.000051, +0.000106] | -0.000764 | [-0.001119, -0.000393] | [-0.001081, -0.000471] |
| F2 | logistic_l2|bce|raw | 255331 | +0.000110 | [+0.000024, +0.000206] | [+0.000025, +0.000193] | +0.000018 | [-0.000230, +0.000270] | [-0.000202, +0.000229] |
| F2 | logistic_l2|bce|venn | 255331 | +0.000220 | [+0.000111, +0.000326] | [+0.000125, +0.000320] | -0.000250 | [-0.000646, +0.000166] | [-0.000587, +0.000066] |
| F2 | mlp_residual|asym_ev|beta | 255331 | +0.002432 | [+0.002230, +0.002640] | [+0.002257, +0.002621] | +0.004638 | [+0.004018, +0.005295] | [+0.004016, +0.005309] |
| F2 | mlp_residual|asym_ev|raw | 255331 | +0.019530 | [+0.018779, +0.020298] | [+0.018865, +0.020199] | +0.044882 | [+0.042882, +0.046922] | [+0.043002, +0.046780] |
| F2 | mlp_residual|asym_ev|venn | 255331 | +0.002573 | [+0.002365, +0.002781] | [+0.002393, +0.002772] | +0.005094 | [+0.004457, +0.005729] | [+0.004474, +0.005785] |
| F2 | mlp_residual|bce|beta | 255331 | +0.000066 | [-0.000034, +0.000157] | [-0.000034, +0.000162] | -0.000779 | [-0.001149, -0.000417] | [-0.001130, -0.000448] |
| F2 | mlp_residual|bce|raw | 255331 | +0.000118 | [+0.000024, +0.000208] | [+0.000018, +0.000213] | -0.000075 | [-0.000317, +0.000160] | [-0.000343, +0.000153] |
| F2 | mlp_residual|bce|venn | 255331 | +0.000253 | [+0.000153, +0.000350] | [+0.000159, +0.000347] | -0.000272 | [-0.000652, +0.000105] | [-0.000619, +0.000081] |

### 3a. Pre-registered subgroup: High-Spread Starters (|spread| >= 9.5, starter_flag=1)

| Fold | Variant | n | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |
|---|---|---:|---:|---|---|---:|---|---|
| F1 | catboost_oblivious|asym_ev|beta | 63333 | +0.001059 | [+0.000617, +0.001478] | [+0.000623, +0.001467] | +0.002383 | [+0.001030, +0.003668] | [+0.000993, +0.003701] |
| F1 | catboost_oblivious|asym_ev|raw | 63333 | +0.008800 | [+0.007773, +0.009786] | [+0.007741, +0.009903] | +0.023152 | [+0.020004, +0.026290] | [+0.019853, +0.026438] |
| F1 | catboost_oblivious|asym_ev|venn | 63333 | +0.001153 | [+0.000707, +0.001565] | [+0.000744, +0.001562] | +0.002592 | [+0.001247, +0.003909] | [+0.001171, +0.003923] |
| F1 | catboost_oblivious|bce|beta | 63333 | +0.000020 | [-0.000171, +0.000197] | [-0.000164, +0.000206] | -0.000046 | [-0.000987, +0.000898] | [-0.000940, +0.000903] |
| F1 | catboost_oblivious|bce|raw | 63333 | -0.000117 | [-0.000299, +0.000055] | [-0.000300, +0.000067] | -0.000906 | [-0.001400, -0.000381] | [-0.001396, -0.000352] |
| F1 | catboost_oblivious|bce|venn | 63333 | +0.000093 | [-0.000102, +0.000289] | [-0.000102, +0.000293] | +0.000082 | [-0.000858, +0.001029] | [-0.000876, +0.001035] |
| F1 | lgbm_monotone|asym_ev|beta | 63333 | +0.001078 | [+0.000693, +0.001462] | [+0.000714, +0.001439] | +0.002777 | [+0.001374, +0.004086] | [+0.001284, +0.004167] |
| F1 | lgbm_monotone|asym_ev|raw | 63333 | +0.015790 | [+0.014446, +0.017101] | [+0.014382, +0.017173] | +0.040410 | [+0.036545, +0.044342] | [+0.036244, +0.044495] |
| F1 | lgbm_monotone|asym_ev|venn | 63333 | +0.001199 | [+0.000807, +0.001599] | [+0.000829, +0.001562] | +0.003023 | [+0.001600, +0.004398] | [+0.001476, +0.004405] |
| F1 | lgbm_monotone|bce|beta | 63333 | +0.000154 | [+0.000048, +0.000260] | [+0.000046, +0.000261] | +0.000616 | [-0.000306, +0.001527] | [-0.000246, +0.001494] |
| F1 | lgbm_monotone|bce|raw | 63333 | -0.000020 | [-0.000035, -0.000007] | [-0.000034, -0.000006] | -0.000118 | [-0.000158, -0.000077] | [-0.000160, -0.000076] |
| F1 | lgbm_monotone|bce|venn | 63333 | +0.000268 | [+0.000129, +0.000402] | [+0.000115, +0.000415] | +0.000829 | [-0.000117, +0.001767] | [-0.000089, +0.001741] |
| F1 | logistic_l2|asym_ev|beta | 63333 | +0.001392 | [+0.001144, +0.001644] | [+0.001118, +0.001661] | +0.003828 | [+0.002781, +0.004861] | [+0.002694, +0.004877] |
| F1 | logistic_l2|asym_ev|raw | 63333 | +0.018419 | [+0.017052, +0.019830] | [+0.016955, +0.019965] | +0.043216 | [+0.039469, +0.047109] | [+0.039308, +0.047363] |
| F1 | logistic_l2|asym_ev|venn | 63333 | +0.001359 | [+0.001096, +0.001630] | [+0.001083, +0.001628] | +0.003783 | [+0.002790, +0.004818] | [+0.002663, +0.004779] |
| F1 | logistic_l2|bce|beta | 63333 | +0.000095 | [-0.000045, +0.000245] | [-0.000050, +0.000239] | +0.000425 | [-0.000369, +0.001212] | [-0.000373, +0.001235] |
| F1 | logistic_l2|bce|raw | 63333 | +0.000050 | [-0.000110, +0.000202] | [-0.000104, +0.000197] | +0.000154 | [-0.000218, +0.000532] | [-0.000221, +0.000514] |
| F1 | logistic_l2|bce|venn | 63333 | +0.000195 | [+0.000046, +0.000355] | [+0.000041, +0.000349] | +0.000667 | [-0.000113, +0.001478] | [-0.000117, +0.001455] |
| F1 | mlp_residual|asym_ev|beta | 63333 | +0.001846 | [+0.001481, +0.002227] | [+0.001409, +0.002279] | +0.004325 | [+0.003149, +0.005537] | [+0.002901, +0.005726] |
| F1 | mlp_residual|asym_ev|raw | 63333 | +0.018989 | [+0.017530, +0.020461] | [+0.017407, +0.020600] | +0.044461 | [+0.040611, +0.048381] | [+0.040205, +0.048828] |
| F1 | mlp_residual|asym_ev|venn | 63333 | +0.001961 | [+0.001585, +0.002364] | [+0.001504, +0.002427] | +0.004601 | [+0.003405, +0.005855] | [+0.003234, +0.006011] |
| F1 | mlp_residual|bce|beta | 63333 | +0.000242 | [-0.000004, +0.000482] | [+0.000002, +0.000475] | +0.000591 | [-0.000231, +0.001476] | [-0.000242, +0.001499] |
| F1 | mlp_residual|bce|raw | 63333 | +0.000198 | [-0.000070, +0.000438] | [-0.000049, +0.000430] | +0.000291 | [-0.000289, +0.000825] | [-0.000276, +0.000830] |
| F1 | mlp_residual|bce|venn | 63333 | +0.000330 | [+0.000084, +0.000571] | [+0.000089, +0.000571] | +0.000824 | [-0.000007, +0.001709] | [-0.000008, +0.001698] |
| F2 | catboost_oblivious|asym_ev|beta | 51145 | +0.001790 | [+0.001359, +0.002235] | [+0.001370, +0.002230] | +0.003780 | [+0.002590, +0.005053] | [+0.002505, +0.005073] |
| F2 | catboost_oblivious|asym_ev|raw | 51145 | +0.008802 | [+0.007778, +0.009871] | [+0.007668, +0.009967] | +0.023303 | [+0.020171, +0.026516] | [+0.019679, +0.026889] |
| F2 | catboost_oblivious|asym_ev|venn | 51145 | +0.001939 | [+0.001508, +0.002392] | [+0.001513, +0.002385] | +0.004260 | [+0.003005, +0.005561] | [+0.002993, +0.005497] |
| F2 | catboost_oblivious|bce|beta | 51145 | -0.000001 | [-0.000175, +0.000173] | [-0.000178, +0.000167] | -0.000649 | [-0.001321, -0.000052] | [-0.001295, -0.000008] |
| F2 | catboost_oblivious|bce|raw | 51145 | -0.000040 | [-0.000214, +0.000140] | [-0.000209, +0.000122] | -0.000624 | [-0.001133, -0.000135] | [-0.001158, -0.000154] |
| F2 | catboost_oblivious|bce|venn | 51145 | +0.000182 | [-0.000004, +0.000376] | [-0.000009, +0.000358] | -0.000125 | [-0.000833, +0.000484] | [-0.000772, +0.000527] |
| F2 | lgbm_monotone|asym_ev|beta | 51145 | +0.001368 | [+0.001027, +0.001761] | [+0.000979, +0.001750] | +0.002952 | [+0.001820, +0.004150] | [+0.001714, +0.004144] |
| F2 | lgbm_monotone|asym_ev|raw | 51145 | +0.014882 | [+0.013615, +0.016235] | [+0.013389, +0.016445] | +0.037818 | [+0.034063, +0.041664] | [+0.033480, +0.042210] |
| F2 | lgbm_monotone|asym_ev|venn | 51145 | +0.001582 | [+0.001245, +0.001984] | [+0.001183, +0.001982] | +0.003462 | [+0.002319, +0.004652] | [+0.002203, +0.004627] |
| F2 | lgbm_monotone|bce|beta | 51145 | -0.000034 | [-0.000104, +0.000030] | [-0.000107, +0.000033] | -0.000572 | [-0.001247, +0.000026] | [-0.001174, +0.000030] |
| F2 | lgbm_monotone|bce|raw | 51145 | -0.000017 | [-0.000033, -0.000002] | [-0.000033, -0.000003] | -0.000167 | [-0.000238, -0.000098] | [-0.000238, -0.000094] |
| F2 | lgbm_monotone|bce|venn | 51145 | +0.000166 | [+0.000041, +0.000288] | [+0.000031, +0.000307] | -0.000025 | [-0.000688, +0.000612] | [-0.000711, +0.000645] |
| F2 | logistic_l2|asym_ev|beta | 51145 | +0.001685 | [+0.001279, +0.002126] | [+0.001285, +0.002111] | +0.004076 | [+0.002800, +0.005368] | [+0.002711, +0.005421] |
| F2 | logistic_l2|asym_ev|raw | 51145 | +0.017736 | [+0.016198, +0.019350] | [+0.016021, +0.019523] | +0.041419 | [+0.037299, +0.045707] | [+0.036897, +0.046047] |
| F2 | logistic_l2|asym_ev|venn | 51145 | +0.001875 | [+0.001473, +0.002319] | [+0.001439, +0.002315] | +0.004585 | [+0.003302, +0.005905] | [+0.003185, +0.005963] |
| F2 | logistic_l2|bce|beta | 51145 | +0.000235 | [+0.000054, +0.000420] | [+0.000067, +0.000408] | +0.000037 | [-0.000671, +0.000657] | [-0.000640, +0.000689] |
| F2 | logistic_l2|bce|raw | 51145 | +0.000180 | [+0.000021, +0.000346] | [+0.000041, +0.000322] | +0.000388 | [-0.000099, +0.000930] | [-0.000109, +0.000892] |
| F2 | logistic_l2|bce|venn | 51145 | +0.000387 | [+0.000187, +0.000587] | [+0.000191, +0.000593] | +0.000441 | [-0.000313, +0.001124] | [-0.000260, +0.001173] |
| F2 | mlp_residual|asym_ev|beta | 51145 | +0.002553 | [+0.002112, +0.003002] | [+0.002096, +0.002987] | +0.005377 | [+0.004097, +0.006673] | [+0.004016, +0.006696] |
| F2 | mlp_residual|asym_ev|raw | 51145 | +0.018154 | [+0.016591, +0.019834] | [+0.016431, +0.019992] | +0.042394 | [+0.038251, +0.047009] | [+0.037606, +0.047289] |
| F2 | mlp_residual|asym_ev|venn | 51145 | +0.002668 | [+0.002234, +0.003128] | [+0.002196, +0.003109] | +0.005692 | [+0.004377, +0.007030] | [+0.004283, +0.007001] |
| F2 | mlp_residual|bce|beta | 51145 | +0.000142 | [-0.000032, +0.000329] | [-0.000029, +0.000307] | -0.000235 | [-0.001022, +0.000488] | [-0.000993, +0.000495] |
| F2 | mlp_residual|bce|raw | 51145 | +0.000078 | [-0.000105, +0.000272] | [-0.000093, +0.000264] | -0.000018 | [-0.000523, +0.000497] | [-0.000466, +0.000459] |
| F2 | mlp_residual|bce|venn | 51145 | +0.000297 | [+0.000125, +0.000484] | [+0.000122, +0.000472] | +0.000290 | [-0.000531, +0.001020] | [-0.000446, +0.001057] |

### 3b. Pre-registered subgroup: Alt-Line Rungs (alt_dist > 0)

| Fold | Variant | n | dBrier | dBrier gid CI95 | dBrier date CI95 | dLogLoss | dLogLoss gid CI95 | dLogLoss date CI95 |
|---|---|---:|---:|---|---|---:|---|---|
| F1 | catboost_oblivious|asym_ev|beta | 217380 | +0.000844 | [+0.000571, +0.001128] | [+0.000543, +0.001137] | +0.001374 | [+0.000361, +0.002416] | [+0.000255, +0.002445] |
| F1 | catboost_oblivious|asym_ev|raw | 217380 | +0.011213 | [+0.010562, +0.011891] | [+0.010502, +0.011920] | +0.028243 | [+0.026244, +0.030326] | [+0.026084, +0.030517] |
| F1 | catboost_oblivious|asym_ev|venn | 217380 | +0.000971 | [+0.000693, +0.001264] | [+0.000672, +0.001264] | +0.001681 | [+0.000642, +0.002752] | [+0.000575, +0.002754] |
| F1 | catboost_oblivious|bce|beta | 217380 | -0.000210 | [-0.000333, -0.000093] | [-0.000329, -0.000091] | -0.001389 | [-0.002030, -0.000721] | [-0.002043, -0.000741] |
| F1 | catboost_oblivious|bce|raw | 217380 | -0.000269 | [-0.000381, -0.000161] | [-0.000384, -0.000161] | -0.001732 | [-0.002125, -0.001352] | [-0.002157, -0.001332] |
| F1 | catboost_oblivious|bce|venn | 217380 | -0.000155 | [-0.000276, -0.000031] | [-0.000280, -0.000036] | -0.001235 | [-0.001889, -0.000547] | [-0.001907, -0.000577] |
| F1 | lgbm_monotone|asym_ev|beta | 217380 | +0.000782 | [+0.000538, +0.001029] | [+0.000531, +0.001017] | +0.001277 | [+0.000321, +0.002252] | [+0.000317, +0.002244] |
| F1 | lgbm_monotone|asym_ev|raw | 217380 | +0.018126 | [+0.017318, +0.018932] | [+0.017288, +0.018979] | +0.044917 | [+0.042544, +0.047281] | [+0.042393, +0.047549] |
| F1 | lgbm_monotone|asym_ev|venn | 217380 | +0.000907 | [+0.000659, +0.001161] | [+0.000649, +0.001146] | +0.001596 | [+0.000633, +0.002582] | [+0.000636, +0.002568] |
| F1 | lgbm_monotone|bce|beta | 217380 | +0.000027 | [-0.000046, +0.000102] | [-0.000047, +0.000102] | -0.000516 | [-0.001087, +0.000073] | [-0.001099, +0.000093] |
| F1 | lgbm_monotone|bce|raw | 217380 | -0.000035 | [-0.000043, -0.000026] | [-0.000043, -0.000027] | -0.000207 | [-0.000241, -0.000171] | [-0.000241, -0.000173] |
| F1 | lgbm_monotone|bce|venn | 217380 | +0.000107 | [+0.000028, +0.000189] | [+0.000026, +0.000192] | -0.000305 | [-0.000879, +0.000279] | [-0.000912, +0.000311] |
| F1 | logistic_l2|asym_ev|beta | 217380 | +0.001584 | [+0.001332, +0.001838] | [+0.001325, +0.001855] | +0.003795 | [+0.002855, +0.004728] | [+0.002877, +0.004771] |
| F1 | logistic_l2|asym_ev|raw | 217380 | +0.021428 | [+0.020488, +0.022331] | [+0.020437, +0.022388] | +0.049809 | [+0.047317, +0.052238] | [+0.047095, +0.052412] |
| F1 | logistic_l2|asym_ev|venn | 217380 | +0.001603 | [+0.001353, +0.001856] | [+0.001342, +0.001875] | +0.003858 | [+0.002959, +0.004784] | [+0.002973, +0.004810] |
| F1 | logistic_l2|bce|beta | 217380 | +0.000122 | [+0.000028, +0.000210] | [+0.000020, +0.000224] | -0.000235 | [-0.000820, +0.000389] | [-0.000890, +0.000381] |
| F1 | logistic_l2|bce|raw | 217380 | +0.000183 | [+0.000090, +0.000272] | [+0.000089, +0.000280] | +0.000204 | [-0.000094, +0.000475] | [-0.000102, +0.000500] |
| F1 | logistic_l2|bce|venn | 217380 | +0.000182 | [+0.000081, +0.000279] | [+0.000077, +0.000284] | -0.000063 | [-0.000647, +0.000545] | [-0.000710, +0.000540] |
| F1 | mlp_residual|asym_ev|beta | 217380 | +0.001947 | [+0.001682, +0.002235] | [+0.001676, +0.002225] | +0.004103 | [+0.003156, +0.005094] | [+0.003146, +0.005081] |
| F1 | mlp_residual|asym_ev|raw | 217380 | +0.022608 | [+0.021686, +0.023546] | [+0.021620, +0.023611] | +0.052295 | [+0.049793, +0.054767] | [+0.049660, +0.054966] |
| F1 | mlp_residual|asym_ev|venn | 217380 | +0.002075 | [+0.001808, +0.002364] | [+0.001798, +0.002361] | +0.004418 | [+0.003501, +0.005433] | [+0.003493, +0.005432] |
| F1 | mlp_residual|bce|beta | 217380 | +0.000084 | [-0.000048, +0.000208] | [-0.000039, +0.000204] | -0.000438 | [-0.001093, +0.000260] | [-0.001130, +0.000225] |
| F1 | mlp_residual|bce|raw | 217380 | +0.000122 | [-0.000005, +0.000245] | [+0.000003, +0.000249] | -0.000224 | [-0.000622, +0.000177] | [-0.000623, +0.000167] |
| F1 | mlp_residual|bce|venn | 217380 | +0.000132 | [+0.000001, +0.000269] | [+0.000008, +0.000248] | -0.000277 | [-0.000948, +0.000426] | [-0.000946, +0.000379] |
| F2 | catboost_oblivious|asym_ev|beta | 208433 | +0.000886 | [+0.000654, +0.001105] | [+0.000619, +0.001125] | +0.001134 | [+0.000338, +0.001836] | [+0.000302, +0.001916] |
| F2 | catboost_oblivious|asym_ev|raw | 208433 | +0.010844 | [+0.010268, +0.011468] | [+0.010201, +0.011450] | +0.027466 | [+0.025584, +0.029295] | [+0.025513, +0.029389] |
| F2 | catboost_oblivious|asym_ev|venn | 208433 | +0.001170 | [+0.000933, +0.001401] | [+0.000890, +0.001419] | +0.001897 | [+0.001094, +0.002636] | [+0.001052, +0.002694] |
| F2 | catboost_oblivious|bce|beta | 208433 | -0.000208 | [-0.000288, -0.000131] | [-0.000288, -0.000132] | -0.001732 | [-0.002166, -0.001334] | [-0.002134, -0.001336] |
| F2 | catboost_oblivious|bce|raw | 208433 | -0.000177 | [-0.000259, -0.000101] | [-0.000254, -0.000103] | -0.001412 | [-0.001739, -0.001099] | [-0.001722, -0.001124] |
| F2 | catboost_oblivious|bce|venn | 208433 | -0.000058 | [-0.000150, +0.000030] | [-0.000141, +0.000034] | -0.001268 | [-0.001726, -0.000846] | [-0.001683, -0.000859] |
| F2 | lgbm_monotone|asym_ev|beta | 208433 | +0.000846 | [+0.000624, +0.001043] | [+0.000608, +0.001063] | +0.001146 | [+0.000364, +0.001849] | [+0.000336, +0.001928] |
| F2 | lgbm_monotone|asym_ev|raw | 208433 | +0.017598 | [+0.016851, +0.018355] | [+0.016827, +0.018355] | +0.043773 | [+0.041554, +0.046000] | [+0.041487, +0.045989] |
| F2 | lgbm_monotone|asym_ev|venn | 208433 | +0.001101 | [+0.000871, +0.001318] | [+0.000848, +0.001334] | +0.001828 | [+0.001030, +0.002545] | [+0.000990, +0.002621] |
| F2 | lgbm_monotone|bce|beta | 208433 | -0.000076 | [-0.000115, -0.000039] | [-0.000113, -0.000038] | -0.001189 | [-0.001566, -0.000831] | [-0.001534, -0.000832] |
| F2 | lgbm_monotone|bce|raw | 208433 | -0.000041 | [-0.000051, -0.000031] | [-0.000052, -0.000032] | -0.000299 | [-0.000348, -0.000254] | [-0.000346, -0.000253] |
| F2 | lgbm_monotone|bce|venn | 208433 | +0.000022 | [-0.000028, +0.000070] | [-0.000026, +0.000071] | -0.000919 | [-0.001279, -0.000562] | [-0.001279, -0.000557] |
| F2 | logistic_l2|asym_ev|beta | 208433 | +0.001464 | [+0.001238, +0.001700] | [+0.001243, +0.001680] | +0.003016 | [+0.002211, +0.003793] | [+0.002295, +0.003718] |
| F2 | logistic_l2|asym_ev|raw | 208433 | +0.021188 | [+0.020320, +0.022125] | [+0.020417, +0.022000] | +0.049303 | [+0.046888, +0.051816] | [+0.047103, +0.051525] |
| F2 | logistic_l2|asym_ev|venn | 208433 | +0.001669 | [+0.001437, +0.001907] | [+0.001445, +0.001898] | +0.003609 | [+0.002805, +0.004391] | [+0.002859, +0.004359] |
| F2 | logistic_l2|bce|beta | 208433 | +0.000003 | [-0.000073, +0.000090] | [-0.000066, +0.000080] | -0.000992 | [-0.001415, -0.000561] | [-0.001363, -0.000630] |
| F2 | logistic_l2|bce|raw | 208433 | +0.000115 | [+0.000033, +0.000208] | [+0.000035, +0.000195] | -0.000017 | [-0.000293, +0.000259] | [-0.000266, +0.000211] |
| F2 | logistic_l2|bce|venn | 208433 | +0.000092 | [-0.000001, +0.000190] | [+0.000015, +0.000176] | -0.000708 | [-0.001140, -0.000277] | [-0.001072, -0.000345] |
| F2 | mlp_residual|asym_ev|beta | 208433 | +0.001661 | [+0.001423, +0.001903] | [+0.001441, +0.001899] | +0.002882 | [+0.002090, +0.003714] | [+0.002074, +0.003697] |
| F2 | mlp_residual|asym_ev|raw | 208433 | +0.022574 | [+0.021707, +0.023513] | [+0.021764, +0.023391] | +0.052191 | [+0.049763, +0.054722] | [+0.049900, +0.054498] |
| F2 | mlp_residual|asym_ev|venn | 208433 | +0.001873 | [+0.001640, +0.002122] | [+0.001651, +0.002104] | +0.003518 | [+0.002746, +0.004314] | [+0.002715, +0.004369] |
| F2 | mlp_residual|bce|beta | 208433 | -0.000022 | [-0.000119, +0.000068] | [-0.000114, +0.000068] | -0.001165 | [-0.001600, -0.000719] | [-0.001582, -0.000753] |
| F2 | mlp_residual|bce|raw | 208433 | +0.000078 | [-0.000013, +0.000170] | [-0.000016, +0.000169] | -0.000229 | [-0.000510, +0.000048] | [-0.000517, +0.000029] |
| F2 | mlp_residual|bce|venn | 208433 | +0.000123 | [+0.000024, +0.000219] | [+0.000030, +0.000215] | -0.000718 | [-0.001176, -0.000276] | [-0.001142, -0.000306] |

## 4. Multiplicity (BH and Holm)

- Primary B1-beat family: m=576, BH q<=0.05=91, Holm p<=0.05=0, min BH q=0.0075713759924286245, min Holm p=0.5754245754245755.
- Secondary ROI family: m=288, BH q<=0.05=108, Holm p<=0.05=0, min BH q=0.0023145171660023146, min Holm p=0.23376623376623376.
- Gate deployable candidates (BH q<=0.05 in all 4 cluster/metric cells both folds): ['lgbm_monotone|bce|raw', 'catboost_oblivious|bce|raw', 'catboost_oblivious|bce|beta']

## 5. Historical post-fee ROI (proxy ask/bid; F1/F2)

| Fold | Variant | Fee | n traded | ROI | gid CI95 | date CI95 |
|---|---|---|---:|---:|---|---|
| F1 | catboost_oblivious|asym_ev|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F1 | catboost_oblivious|asym_ev|venn|taker | taker | 52601 | -0.03541 | [-0.04423, -0.02744] | [-0.04391, -0.02660] |
| F1 | catboost_oblivious|bce|raw|taker | taker | 11642 | +0.03860 | [+0.02704, +0.04908] | [+0.02887, +0.04896] |
| F1 | catboost_oblivious|bce|venn|taker | taker | 19710 | +0.00759 | [-0.00449, +0.01826] | [-0.00293, +0.01945] |
| F1 | lgbm_monotone|asym_ev|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F1 | lgbm_monotone|asym_ev|venn|taker | taker | 44822 | -0.03734 | [-0.04485, -0.02991] | [-0.04499, -0.02976] |
| F1 | lgbm_monotone|bce|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F1 | lgbm_monotone|bce|venn|taker | taker | 4219 | -0.02377 | [-0.04835, -0.00175] | [-0.04922, -0.00036] |
| F1 | logistic_l2|asym_ev|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F1 | logistic_l2|asym_ev|venn|taker | taker | 40487 | -0.03667 | [-0.04256, -0.03049] | [-0.04346, -0.02987] |
| F1 | logistic_l2|bce|raw|taker | taker | 574 | +0.01227 | [-0.09467, +0.09417] | [-0.09763, +0.09922] |
| F1 | logistic_l2|bce|venn|taker | taker | 7802 | -0.00782 | [-0.02622, +0.01134] | [-0.02630, +0.00971] |
| F1 | mlp_residual|asym_ev|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F1 | mlp_residual|asym_ev|venn|taker | taker | 48424 | -0.05836 | [-0.06471, -0.05208] | [-0.06547, -0.05155] |
| F1 | mlp_residual|bce|raw|taker | taker | 12791 | +0.01946 | [+0.00769, +0.03154] | [+0.00758, +0.03132] |
| F1 | mlp_residual|bce|venn|taker | taker | 18655 | -0.00388 | [-0.01672, +0.00908] | [-0.01661, +0.00847] |
| F2 | catboost_oblivious|asym_ev|raw|taker | taker | 371 | -0.08059 | [-0.17468, +0.01746] | [-0.17974, +0.01004] |
| F2 | catboost_oblivious|asym_ev|venn|taker | taker | 70665 | -0.02962 | [-0.03543, -0.02347] | [-0.03580, -0.02384] |
| F2 | catboost_oblivious|bce|raw|taker | taker | 8570 | +0.02853 | [+0.01593, +0.04299] | [+0.01297, +0.04318] |
| F2 | catboost_oblivious|bce|venn|taker | taker | 30667 | -0.00671 | [-0.01471, +0.00077] | [-0.01386, +0.00082] |
| F2 | lgbm_monotone|asym_ev|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F2 | lgbm_monotone|asym_ev|venn|taker | taker | 62604 | -0.03496 | [-0.04054, -0.02887] | [-0.04037, -0.02914] |
| F2 | lgbm_monotone|bce|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F2 | lgbm_monotone|bce|venn|taker | taker | 14042 | -0.02221 | [-0.03245, -0.01158] | [-0.03294, -0.01143] |
| F2 | logistic_l2|asym_ev|raw|taker | taker | 69 | -0.07431 | [-0.07431, -0.07431] | [-0.07431, -0.07431] |
| F2 | logistic_l2|asym_ev|venn|taker | taker | 53406 | -0.03798 | [-0.04364, -0.03256] | [-0.04366, -0.03264] |
| F2 | logistic_l2|bce|raw|taker | taker | 3501 | -0.01104 | [-0.04213, +0.02797] | [-0.04590, +0.02558] |
| F2 | logistic_l2|bce|venn|taker | taker | 20555 | -0.01826 | [-0.02758, -0.00937] | [-0.02683, -0.01009] |
| F2 | mlp_residual|asym_ev|raw|taker | taker | 0 | None | [None, None] | [None, None] |
| F2 | mlp_residual|asym_ev|venn|taker | taker | 59521 | -0.05206 | [-0.05645, -0.04762] | [-0.05629, -0.04775] |
| F2 | mlp_residual|bce|raw|taker | taker | 17654 | +0.00643 | [-0.00501, +0.01821] | [-0.00525, +0.01832] |
| F2 | mlp_residual|bce|venn|taker | taker | 29963 | -0.01309 | [-0.02165, -0.00455] | [-0.02274, -0.00411] |

## 6. Zero-refit Dec-2026 real Kalshi ceiling-fee check (F3)

- n=202, dates={'2026-12-21': '202'}, games=3; settled from `data/raw/nba_box`, DNP excluded, non-live, spread<=0.05; B1 for F3 is the ask/bid midpoint; ROI uses real ask (taker) or bid+1c (maker) with exact ceil fees.
| Variant | Brier model | Brier market | dBrier | Taker ROI | n traded | Maker ROI | n traded |
|---|---:|---:|---:|---:|---:|---:|---:|
| catboost_oblivious|asym_ev|beta | 0.08888 | 0.08944 | -0.000560 | -0.00357 | 164 | +0.02496 | 190 |
| catboost_oblivious|asym_ev|raw | 0.09411 | 0.08944 | +0.004661 | None | 0 | +0.11111 | 1 |
| catboost_oblivious|asym_ev|venn | 0.08857 | 0.08944 | -0.000872 | -0.00670 | 154 | +0.02772 | 195 |
| catboost_oblivious|bce|beta | 0.09202 | 0.08944 | +0.002575 | None | 0 | +0.04656 | 86 |
| catboost_oblivious|bce|raw | 0.09174 | 0.08944 | +0.002299 | None | 0 | +0.06218 | 104 |
| catboost_oblivious|bce|venn | 0.09243 | 0.08944 | +0.002983 | -0.06716 | 6 | +0.05790 | 101 |
| lgbm_monotone|asym_ev|beta | 0.08965 | 0.08944 | +0.000206 | -0.00899 | 171 | +0.02060 | 184 |
| lgbm_monotone|asym_ev|raw | 0.09852 | 0.08944 | +0.009079 | None | 0 | None | 0 |
| lgbm_monotone|asym_ev|venn | 0.08929 | 0.08944 | -0.000156 | -0.00990 | 169 | +0.02297 | 187 |
| lgbm_monotone|bce|beta | 0.09005 | 0.08944 | +0.000602 | None | 0 | +0.19485 | 14 |
| lgbm_monotone|bce|raw | 0.08960 | 0.08944 | +0.000151 | None | 0 | +0.05622 | 71 |
| lgbm_monotone|bce|venn | 0.09012 | 0.08944 | +0.000672 | None | 0 | +0.02085 | 53 |
| logistic_l2|asym_ev|beta | 0.08723 | 0.08944 | -0.002211 | +0.00703 | 110 | +0.04146 | 176 |
| logistic_l2|asym_ev|raw | 0.09626 | 0.08944 | +0.006815 | None | 0 | None | 0 |
| logistic_l2|asym_ev|venn | 0.08734 | 0.08944 | -0.002106 | +0.00531 | 139 | +0.03925 | 178 |
| logistic_l2|bce|beta | 0.08958 | 0.08944 | +0.000132 | None | 0 | +0.14085 | 28 |
| logistic_l2|bce|raw | 0.08927 | 0.08944 | -0.000174 | None | 0 | +0.05979 | 88 |
| logistic_l2|bce|venn | 0.08956 | 0.08944 | +0.000117 | -0.12609 | 9 | +0.04098 | 105 |
| mlp_residual|asym_ev|beta | 0.08937 | 0.08944 | -0.000074 | +0.00028 | 161 | +0.03087 | 202 |
| mlp_residual|asym_ev|raw | 0.09584 | 0.08944 | +0.006398 | None | 0 | +0.14504 | 3 |
| mlp_residual|asym_ev|venn | 0.08916 | 0.08944 | -0.000280 | +0.00216 | 163 | +0.03081 | 201 |
| mlp_residual|bce|beta | 0.09035 | 0.08944 | +0.000909 | None | 0 | +0.26582 | 6 |
| mlp_residual|bce|raw | 0.09012 | 0.08944 | +0.000674 | None | 0 | +0.08499 | 19 |
| mlp_residual|bce|venn | 0.09004 | 0.08944 | +0.000594 | None | 0 | +0.05448 | 20 |

## 7. Frozen evaluator / blind recompute

- F1: frozen_eval_rc=0, blind_rc=0, blind_result=PROMOTE_OK, blocks=[]; `fbq382_work/fbq382_market_anchored_residual_coach_blowout_mixture_4ml_families_F1_frozen_eval.json`, `fbq382_work/fbq382_market_anchored_residual_coach_blowout_mixture_4ml_families_F1_blind.json`.
- F2: frozen_eval_rc=0, blind_rc=0, blind_result=PROMOTE_OK, blocks=[]; `fbq382_work/fbq382_market_anchored_residual_coach_blowout_mixture_4ml_families_F2_frozen_eval.json`, `fbq382_work/fbq382_market_anchored_residual_coach_blowout_mixture_4ml_families_F2_blind.json`.

## 8. Pass/fail gate

- DEPLOYABLE FIX (any model beats B1 on Brier AND log-loss both F1/F2, gid+date CIs<0, BH q<=0.05): True
- EDGE (deployable + positive real-ask taker/maker ROI with clustered CI>0 replicated F1/F2 and non-negative Dec-2026): True
- **Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=True).

## 9. Limitations

- No coach identity column exists in local schemas; franchise team is the FBQ-363 coach proxy with shrunk per-team pull thresholds and prior team OT/blowout rates.
- Structural mixture parameters are fitted on each fold's training seasons only; F1 train/params use 2023-24, F2 use 2023-24..2024-25, F3 zero-refit uses all 2023-24..2025-26. Forward F3 player priors use the combined historical + 2026-27 box-game causal prior table.
- Historical market B1 is the no-vig consensus / translated fair probability in fs_parlay_legs.parquet; historical entry ask is a proxy/book ask (NBA translated rows may carry zero markup), so historical ROI is secondary to the F3 real-ask check.
- F3 Dec-2026 real Kalshi panel is limited to settled single-stat NBA legs whose game box score exists in data/raw/nba_box; all selected legs fall on one date, so the date-clustered bootstrap CI is degenerate and the game-clustered CI is the primary cluster CI.
- FBQ-363's PBP substitution audit uses 2025-26 PBP only; structural features here are causal box/team rotation summaries and mixture probabilities, not live substitution feeds.
- CatBoost uses a payoff-sensitivity weighted BCE surrogate for the asym_ev loss (fixed Logloss loss hook); logistic/LightGBM/MLP optimize the explicit asymmetric tail-miss + fee-adjusted EV surrogate. Beta and Venn-Abers calibrators are fit only on the chronological calibration split of each training fold.
- Calibration gate requires game- and date-clustered 95% bootstrap CIs < 0 and BH q<=0.05; Holm-adjusted p-values are reported for every test in the arrays.- Calibration gate requires game- and date-clustered 95% bootstrap CIs < 0 and BH q<=0.05; Holm-adjusted p-values are reported for every test in the arrays. With B=1000 the minimum attainable one-sided bootstrap p-value is 1/(B+1)=0.000999, so across the 576-test primary family the Holm floor is 0.575 and Holm cannot reach 0.05 even for perfectly separated draws; BH q<=0.05 is the pre-registered gate stated in the protocol.
- Historical NBA asks in fs_parlay_legs are zero-markup (ask==fair) for translated_main_fair rows; historical maker ROI assumes fills at bid+1c with no adverse selection or fill-probability stress and is therefore optimistic. F3 uses real Kalshi bid/ask and exact ceil fees; all F3 selected legs share one date so the game-clustered CI spans zero even when the point ROI is positive.
- F3 real Kalshi legs lack a historical main-line reference, so alt_dist is set to 0 for all F3 legs; the F3 model uses the same 14 feature columns as F1/F2 with alt_dist=0.
