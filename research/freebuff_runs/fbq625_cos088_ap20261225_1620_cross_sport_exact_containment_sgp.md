# FBQ-625: Cross-Sport Exact Deterministic-Containment & Composite-Component SGP Mispricing

**Verdict: EDGE** (EDGE=True, DEPLOYABLE_FIX=False; generated 2026-12-26T03:59:15.656910+00:00)

## Executive summary
- F3 coverage gate=True (Dec settled ET dates=20, valid settled ticker-sides=58148, matched F3 legs=26824, dates=17, games=105).
- Formal tests=372 (BH<=0.05=234, Holm<=0.05=0); B=2000 gid/ET-date clustered bootstrap.
- Edge cells=2; deployable cells=2; hist B1 prob pass=219; F3 Kalshi-mid prob pass=4; F3 ROI pass=3.
- RFQ audit: 183 pregame priced combos; contained pair subsets n=56; empirical pair cut OO=+1.029, UU=+1.039, const=1.0854.

## Data and fixed split
- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA / `book_contract` NFL & NHL; translated_main_fair rows used=0), `research/freebuff_runs/fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet`, `fs_nfl_contracts_features.parquet`, `fs_nhl_contracts_features.parquet`, `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet`, `nfl_play_by_play_2026.parquet`, `fbq404_work/shadow_sim.parquet`.
- Expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 = Dec-2026 real Kalshi asks (15+ ET slate_date). Nov 28-29 excluded; zero gid overlap; ET slate_date = UTC -> America/New_York.
- NFL multi-season 2020-2025 expanding WF calibration audit is reported separately (non-market, 2020-2022 have no prop odds).

## RFQ multiplier audit
| subset | n | median n_legs | raw cut median | per-leg cut median | pair2 cut estimate | pair2 CI95 |
|---|---|---|---|---|---|---|
| containment_all | 56 | 43.5 | +2.087 | +1.0170 | +1.0343 | [+1.0274, +1.0455] |
| containment_YES_YES | 21 | 45.0 | +1.991 | +1.0142 | +1.0285 | [+1.0185, +1.0357] |
| containment_NO_NO | 20 | 38.0 | +1.854 | +1.0192 | +1.0387 | [+1.0235, +1.0623] |
| containment_MIXED | 15 | 49.0 | +3.223 | +1.0230 | +1.0465 | [+1.0298, +1.0713] |
| noncontainment_all | 127 | 27.0 | +1.490 | +1.0158 | +1.0318 | [+1.0235, +1.0418] |
| noncontainment_YES_YES | 11 | 15.0 | +1.214 | +1.0117 | +1.0235 | [+1.0040, +1.0806] |
| noncontainment_NO_NO | 7 | 17.0 | +1.374 | +1.0168 | +1.0339 | [+1.0032, +1.0544] |
| noncontainment_MIXED | 103 | 30.0 | +1.565 | +1.0174 | +1.0351 | [+1.0238, +1.0435] |
| all_pregame | 183 | 34.0 | +1.630 | +1.0168 | +1.0338 | [+1.0274, +1.0405] |

## NBA PRA/PR/PA/RA + component (exact discrete FFT convolution + Student-t/vine residual copula)
### F1/F2 walk-forward vs B1_market_close (real-vig consensus_main product, independent-product baseline)
| fold | cell | n | hit | mean B1 | mean T4 | dBrier T4 | CI_gid dBrier | dLL T4 | dBrier Gauss | dBrier T8 |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 | same_pr_oo | 6377 | +0.271 | +0.248 | +0.272 | -0.00055 | [-0.0010, -0.0001] | -0.00141 | -0.00055 | -0.00055 |
| F1 | same_pr_uu | 6377 | +0.302 | +0.252 | +0.324 | -0.00199 | [-0.0033, -0.0006] | -0.00523 | -0.00199 | -0.00199 |
| F1 | same_pa_oo | 6227 | +0.249 | +0.248 | +0.256 | +0.00004 | [-0.0001, +0.0002] | +0.00009 | +0.00005 | +0.00004 |
| F1 | same_pa_uu | 6227 | +0.283 | +0.252 | +0.284 | -0.00093 | [-0.0016, -0.0003] | -0.00240 | -0.00093 | -0.00093 |
| F1 | same_ra_oo | 6194 | +0.259 | +0.245 | +0.253 | -0.00015 | [-0.0003, +0.0000] | -0.00044 | -0.00015 | -0.00015 |
| F1 | same_ra_uu | 6194 | +0.292 | +0.255 | +0.302 | -0.00127 | [-0.0022, -0.0003] | -0.00325 | -0.00126 | -0.00126 |
| F1 | same_pts_tpm_oo | 5842 | +0.344 | +0.240 | +0.341 | -0.01102 | [-0.0132, -0.0088] | -0.02765 | -0.01100 | -0.01101 |
| F1 | same_pts_tpm_uu | 5842 | +0.404 | +0.260 | +0.399 | -0.02074 | [-0.0238, -0.0175] | -0.04982 | -0.02075 | -0.02075 |
| F1 | same_pra_oo | 6191 | +0.146 | +0.123 | +0.143 | -0.00052 | [-0.0009, -0.0002] | -0.00246 | n/a | n/a |
| F1 | same_pra_uu | 6191 | +0.181 | +0.127 | +0.204 | -0.00237 | [-0.0038, -0.0010] | -0.01052 | n/a | n/a |
| F2 | same_pr_oo | 6117 | +0.271 | +0.247 | +0.271 | -0.00060 | [-0.0011, -0.0001] | -0.00160 | -0.00061 | -0.00061 |
| F2 | same_pr_uu | 6117 | +0.305 | +0.253 | +0.310 | -0.00263 | [-0.0038, -0.0015] | -0.00660 | -0.00263 | -0.00263 |
| F2 | same_pa_oo | 5634 | +0.255 | +0.248 | +0.256 | -0.00005 | [-0.0002, +0.0001] | -0.00013 | -0.00005 | -0.00005 |
| F2 | same_pa_uu | 5634 | +0.288 | +0.252 | +0.284 | -0.00125 | [-0.0020, -0.0005] | -0.00317 | -0.00125 | -0.00125 |
| F2 | same_ra_oo | 5598 | +0.258 | +0.245 | +0.261 | -0.00017 | [-0.0005, +0.0002] | -0.00045 | -0.00016 | -0.00016 |
| F2 | same_ra_uu | 5598 | +0.298 | +0.255 | +0.295 | -0.00177 | [-0.0026, -0.0009] | -0.00454 | -0.00177 | -0.00177 |
| F2 | same_pts_tpm_oo | 5476 | +0.352 | +0.242 | +0.344 | -0.01222 | [-0.0144, -0.0101] | -0.03097 | -0.01221 | -0.01222 |
| F2 | same_pts_tpm_uu | 5476 | +0.407 | +0.258 | +0.398 | -0.02229 | [-0.0257, -0.0188] | -0.05336 | -0.02230 | -0.02229 |
| F2 | same_pra_oo | 5597 | +0.149 | +0.122 | +0.146 | -0.00071 | [-0.0012, -0.0003] | -0.00317 | n/a | n/a |
| F2 | same_pra_uu | 5597 | +0.186 | +0.128 | +0.192 | -0.00346 | [-0.0047, -0.0022] | -0.01332 | n/a | n/a |

### F3 Dec-2026 real Kalshi asks (main lines; 1.0854 RFQ cut; exact ceil taker fees)
| cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dLL vs mid | dBrier vs devig | ROI const | CI_gid ROI | ROI emp |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| same_pr_oo | COP_T4 | 1333 | 16 | +0.218 | +0.199 | +0.214 | -0.00031 | [-0.0010, +0.0003] | -0.00149 | -0.00031 | -8.638% | [-16.929%, +0.271%] | -3.823% |
| same_pr_uu | COP_T4 | 1332 | 16 | +0.340 | +0.306 | +0.341 | -0.00122 | [-0.0029, +0.0004] | -0.00327 | -0.00122 | -5.051% | [-11.012%, +0.484%] | -0.927% |
| same_pa_oo | COP_T4 | 1185 | 16 | +0.169 | +0.160 | +0.165 | -0.00013 | [-0.0004, +0.0002] | +0.00007 | -0.00013 | -12.954% | [-22.030%, -3.660%] | -8.329% |
| same_pa_uu | COP_T4 | 1158 | 16 | +0.352 | +0.351 | +0.369 | +0.00011 | [-0.0010, +0.0011] | +0.00022 | +0.00011 | -13.691% | [-19.190%, -7.481%] | -9.981% |
| same_ra_oo | COP_T4 | 1179 | 16 | +0.167 | +0.163 | +0.172 | +0.00008 | [-0.0003, +0.0005] | +0.00023 | +0.00008 | -15.367% | [-25.030%, -5.825%] | -10.934% |
| same_ra_uu | COP_T4 | 1152 | 16 | +0.370 | +0.350 | +0.373 | -0.00059 | [-0.0019, +0.0007] | -0.00142 | -0.00059 | -9.293% | [-15.601%, -2.325%] | -5.401% |
| same_pts_tpm_oo | COP_T4 | 1172 | 16 | +0.264 | +0.188 | +0.252 | -0.00661 | [-0.0098, -0.0033] | -0.02406 | -0.00661 | +16.575% | [+6.684%, +26.646%] | +22.747% |
| same_pts_tpm_uu | COP_T4 | 1171 | 16 | +0.392 | +0.320 | +0.408 | -0.00574 | [-0.0096, -0.0016] | -0.01765 | -0.00574 | +4.635% | [-1.112%, +10.280%] | +9.151% |
| same_pra_oo | VINE_GAUSS | 1179 | 16 | +0.080 | +0.073 | +0.085 | -0.00003 | [-0.0005, +0.0005] | -0.00041 | -0.00003 | -16.044% | [-30.226%, -0.720%] | -11.851% |
| same_pra_uu | VINE_GAUSS | 1152 | 16 | +0.230 | +0.193 | +0.239 | -0.00148 | [-0.0039, +0.0007] | -0.00655 | -0.00148 | -1.172% | [-10.934%, +8.554%] | +3.133% |

### Containment / exact FFT convolution audit (NBA)
{
 "same_pr_oo": {
  "n": 1500,
  "mean_line_sum": 18.946666666666665,
  "mean_emp_joint_hit": 0.2633333333333333,
  "mean_indep_product": 0.2480656891155612,
  "mean_fft_composite_tail_ge_sumline": 0.4805628795056019,
  "mean_exact_copula_joint": 0.3094924388552161,
  "containment_ratio_joint_over_composite": 0.6440206933453094,
  "deterministic_containment_holds_frac": 1.0,
  "note": "Composite line = sum of component lines; exact discrete FFT convolution of NB2/ZINB marginals calibrated to real-vig fair tails; joint <= composite always holds because component YES implies composite YES at summed line."
 },
 "same_pa_oo": {
  "n": 1500,
  "mean_line_sum": 17.300666666666668,
  "mean_emp_joint_hit": 0.24933333333333332,
  "mean_indep_product": 0.24747937007651097,
  "mean_fft_composite_tail_ge_sumline": 0.4788155000110181,
  "mean_exact_copula_joint": 0.3073019423105057,
  "containment_ratio_joint_over_composite": 0.6417961454953617,
  "deterministic_containment_holds_frac": 1.0,
  "note": "Composite line = sum of component lines; exact discrete FFT convolution of NB2/ZINB marginals calibrated to real-vig fair tails; joint <= composite always holds because component YES implies composite YES at summed line."
 },
 "same_ra_oo": {
  "n": 1500,
  "mean_line_sum": 8.791333333333334,
  "mean_emp_joint_hit": 0.25066666666666665,
  "mean_indep_product": 0.2475193673844976,
  "mean_fft_composite_tail_ge_sumline": 0.4600883787017256,
  "mean_exact_copula_joint": 0.283951238671992,
  "containment_ratio_joint_over_composite": 0.6171667266911713,
  "deterministic_containment_holds_frac": 1.0,
  "note": "Composite line = sum of component lines; exact discrete FFT convolution of NB2/ZINB marginals calibrated to real-vig fair tails; joint <= composite always holds because component YES implies composite YES at summed line."
 },
 "same_pra_oo": {
  "n": 1500,
  "mean_line_sum": 22.582666666666668,
  "mean_emp_joint_hit": 0.16066666666666668,
  "mean_indep_product": 0.12204975264109381,
  "mean_fft_composite_tail_ge_sumline": 0.46212814602158386,
  "mean_exact_copula_joint": 0.3877744074884825,
  "containment_ratio_joint_over_composite": 0.839105799607305,
  "deterministic_containment_holds_frac": 1.0,
  "note": "Composite line = sum of component lines; exact discrete FFT convolution of NB2/ZINB marginals calibrated to real-vig fair tails; joint <= composite always holds because component YES implies composite YES at summed line."
 },
 "same_pr_uu": {
  "n": 1500,
  "mean_line_sum": 18.958,
  "mean_emp_joint_hit": 0.298,
  "mean_indep_product": 0.25095852094527904,
  "mean_fft_composite_tail_ge_sumline": 0.48463265178622167,
  "mean_exact_copula_joint": 0.31224671137698595,
  "containment_ratio_joint_over_composite": 0.6442956540920862,
  "deterministic_containment_holds_frac": 1.0,
  "note": "Composite line = sum of component lines; exact discrete FFT convolution of NB2/ZINB marginals calibrated to real-vig fair tails; joint <= composite always holds because component YES implies composite YES at summed line."
 },
 "same_pra_uu": {
  "n": 1500,
  "mean_line_sum": 22.549333333333333,
  "mean_emp_joint_hit": 0.20133333333333334,
  "mean_indep_product": 0.12758644850738537,
  "mean_fft_composite_tail_ge_sumline": 0.472757969931746,
  "mean_exact_copula_joint": 0.39606979841951595,
  "containment_ratio_joint_over_composite": 0.83778555542215,
  "deterministic_containment_holds_frac": 1.0,
  "note": "Composite line = sum of component lines; exact discrete FFT convolution of NB2/ZINB marginals calibrated to real-vig fair tails; joint <= composite always holds because component YES implies composite YES at summed line."
 }
}

## NHL G/ATGS <= SOG & PTS = G+A (ZINB/hurdle-Poisson exact decomposition + copula)
| fold | cell | n | hit | mean B1 | dBrier T4 | CI_gid | dLL T4 | dBrier ZINB_HURDLE_DECOMP | dLL ZINB_HURDLE_DECOMP |
|---|---|---|---|---|---|---|---|---|---|
| F1 | same_sog_pts_oo | 1147 | +0.265 | +0.247 | -0.00023 | [-0.0006, +0.0002] | -0.00070 | +0.00018 | +0.00011 |
| F1 | same_sog_pts_uu | 1147 | +0.292 | +0.252 | -0.00015 | [-0.0048, +0.0043] | -0.00129 | -0.00087 | -0.00239 |
| F2 | same_sog_pts_oo | 1151 | +0.250 | +0.244 | +0.00009 | [-0.0008, +0.0009] | +0.00024 | +0.00105 | +0.00265 |
| F2 | same_sog_pts_uu | 1151 | +0.327 | +0.255 | -0.00467 | [-0.0078, -0.0017] | -0.01322 | -0.00178 | -0.00491 |

- NHL F3 real-ask cells: unavailable. Dec-2026 quote_time_log series by sport = {"NBA": ["KXNBA3PT", "KXNBAAST", "KXNBAGAME", "KXNBAPTS", "KXNBAREB", "KXNBASPREAD", "KXNBATOTAL"], "NCAAB": ["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"], "NFL": ["KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"], "NHL": ["KXNHLGAME", "KXNHLPTS", "KXNHLSPREAD", "KXNHLTOTAL"]} (no KXNHLSOG / KXNHLGOAL series settled in F3; no synthetic-ask ROI claim made).

## NFL Rec + RecYds compound-sum FFT & TD + Yards exact mixture
| fold | cell | n | hit | mean B1 | dBrier COMPOUND_FFT | CI_gid | dLL COMPOUND_FFT | dBrier T4 |
|---|---|---|---|---|---|---|---|---|
| F1 | same_rec_yds_oo | 2116 | +0.385 | +0.248 | -0.00185 | [-0.0092, +0.0058] | +0.00964 | -0.01850 |
| F1 | same_rec_yds_uu | 2116 | +0.405 | +0.252 | -0.01686 | [-0.0231, -0.0105] | -0.04077 | -0.02282 |
| F2 | same_rec_yds_oo | 2355 | +0.380 | +0.246 | -0.00537 | [-0.0112, +0.0009] | +0.00250 | -0.01771 |
| F2 | same_rec_yds_uu | 2355 | +0.431 | +0.255 | -0.02080 | [-0.0272, -0.0143] | -0.04897 | -0.03024 |

### NFL multi-season 2020-2025 expanding WF calibration audit (non-market train-tail proxy)
- test season 2021: n=4409 hit=+0.322 base_prod=+0.172 model=+0.343 dBrier=-0.02225 dLL=-0.06874
- test season 2022: n=4350 hit=+0.309 base_prod=+0.166 model=+0.337 dBrier=-0.01989 dLL=-0.06140
- test season 2023: n=4382 hit=+0.308 base_prod=+0.167 model=+0.338 dBrier=-0.01942 dLL=-0.05988
- test season 2024: n=4255 hit=+0.317 base_prod=+0.166 model=+0.336 dBrier=-0.02359 dLL=-0.07148
- test season 2025: n=4316 hit=+0.300 base_prod=+0.165 model=+0.335 dBrier=-0.01822 dLL=-0.05630

- NFL TD + Yards exact-mixture PBP audit: {"available": true, "n_player_games": 7384, "note": "Descriptive PBP TD+Yards exact-mixture audit (no historical odds rows for NFL player TD in derived market scans).", "rec_td_yds": [{"threshold_a": 1, "threshold_b": 40, "p_a": 0.16630552546045504, "p_b": 0.26435536294691225, "p_joint": 0.09886240520043336, "indep_product": 0.04396375754317555, "lift_joint_over_product": 2.2487251027927586}, {"threshold_a": 1, "threshold_b": 50, "p_a": 0.16630552546045504, "p_b": 0.19312026002166846, "p_joint": 0.07841278439869989, "indep_product": 0.03211696631996328, "lift_joint_over_product": 2.4414754375465417}, {"threshold_a": 1, "threshold_b": 60, "p_a": 0.16630552546045504, "p_b": 0.1416576381365114, "p_joint": 0.06365113759479957, "indep_product": 0.023558447945779524, "lift_joint_over_product": 2.70183917638779}, {"threshold_a": 1, "threshold_b": 80, "p_a": 0.16630552546045504, "p_b": 0.07407908992416035, "p_joint": 0.040492957746478875, "indep_product": 0.012319761975469787, "lift_joint_over_product": 3.2868295529658367}], "rec_yds": [{"threshold_a": 4, "threshold_b": 40, "p_a": 0.2673347778981582, "p_b": 0.26435536294691225, "p_joint": 0.1965059588299025, "indep_product": 0.07067138223959979, "lift_joint_over_product": 2.7805591542511663}, {"threshold_a": 5, "threshold_b": 50, "p_a": 0.17172264355362946, "p_b": 0.19312026002166846, "p_joint": 0.12459371614301191, "indep_product": 0.03316312157468521, "lift_joint_over_product": 3.7569960313422204}, {"threshold_a": 3, "threshold_b": 30, "p_a": 0.41075297941495126, "p_b": 0.36213434452871074, "p_joint": 0.30484832069339113, "indep_product": 0.1487477609636484, "lift_joint_over_product": 2.0494313239974837}, {"threshold_a": 6, "threshold_b": 60, "p_a": 0.1049566630552546, "p_b": 0.1416576381365114, "p_joint": 0.07746478873239436, "indep_product": 0.014867912995097009, "lift_joint_over_product": 5.210199222845864}], "q_td_per_catch": 0.0721665623043206, "mixture_p_td_ge1": 0.16631994701384556, "empirical_p_td_ge1": 0.16630552546045504}
- NFL F3 real-ask cells: unavailable (no NFL player-prop series in Dec-2026 quote_time_log / results.jsonl; no synthetic-ask ROI claim made).

## Creative causal variables (t2735u) univariate WF residual logit vs B1
| sport | cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | weight(F2) |
|---|---|---|---|---|---|---|---|---|
| NBA | same_pr_oo | prior_min_cv | 6377 | -0.00058 | 6117 | -0.00060 | [-0.0011, -0.0001] | +0.019 |
| NBA | same_pr_oo | prior_usg_share | 6377 | -0.00049 | 6117 | -0.00062 | [-0.0011, -0.0001] | -0.024 |
| NBA | same_pr_oo | prior_ast_share | 6377 | -0.00048 | 6117 | -0.00059 | [-0.0011, -0.0001] | -0.025 |
| NBA | same_pr_oo | rest_days | 6377 | -0.00055 | 6117 | -0.00061 | [-0.0011, -0.0001] | +0.001 |
| NBA | same_pr_oo | contain_sum_ratio | 6377 | -0.00038 | 6117 | -0.00062 | [-0.0011, -0.0001] | -0.022 |
| NBA | same_pr_oo | lineA_rel | 6377 | -0.00035 | 6117 | -0.00061 | [-0.0011, -0.0001] | -0.018 |
| NBA | same_pr_uu | prior_min_cv | 6377 | -0.00212 | 6117 | -0.00279 | [-0.0041, -0.0015] | +0.032 |
| NBA | same_pr_uu | prior_usg_share | 6377 | -0.00205 | 6117 | -0.00274 | [-0.0039, -0.0014] | -0.021 |
| NBA | same_pr_uu | prior_ast_share | 6377 | -0.00209 | 6117 | -0.00280 | [-0.0041, -0.0015] | -0.039 |
| NBA | same_pr_uu | rest_days | 6377 | -0.00203 | 6117 | -0.00260 | [-0.0039, -0.0013] | -0.008 |
| NBA | same_pr_uu | contain_sum_ratio | 6377 | -0.00203 | 6117 | -0.00260 | [-0.0039, -0.0013] | -0.002 |
| NBA | same_pr_uu | lineA_rel | 6377 | -0.00203 | 6117 | -0.00259 | [-0.0039, -0.0013] | -0.003 |
| NHL | same_sog_pts_oo | pts_minus_sog | 1147 | +0.00015 | 1151 | +0.00006 | [-0.0012, +0.0011] | +0.050 |
| NHL | same_sog_pts_oo | sog_per_pt | 1147 | +0.00012 | 1151 | +0.00009 | [-0.0008, +0.0010] | -0.022 |
| NHL | same_sog_pts_oo | toi_prior | 1147 | -0.00031 | 1151 | +0.00068 | [-0.0006, +0.0019] | -0.104 |
| NHL | same_sog_pts_oo | goal_rate60_prior | 1147 | -0.00030 | 1151 | +0.00028 | [-0.0007, +0.0012] | +0.039 |
| NHL | same_sog_pts_oo | pp_unit_share_prior | 1147 | -0.00017 | 1151 | -0.00001 | [-0.0009, +0.0008] | -0.006 |
| NHL | same_sog_pts_oo | rest | 1147 | +0.00260 | 1151 | +0.00007 | [-0.0008, +0.0009] | +0.003 |
| NHL | same_sog_pts_uu | pts_minus_sog | 1147 | +0.00032 | 1151 | -0.00446 | [-0.0076, -0.0014] | -0.046 |
| NHL | same_sog_pts_uu | sog_per_pt | 1147 | +0.00029 | 1151 | -0.00439 | [-0.0078, -0.0012] | +0.003 |
| NHL | same_sog_pts_uu | toi_prior | 1147 | +0.00006 | 1151 | -0.00417 | [-0.0075, -0.0009] | -0.040 |
| NHL | same_sog_pts_uu | goal_rate60_prior | 1147 | -0.00001 | 1151 | -0.00445 | [-0.0078, -0.0011] | +0.051 |
| NHL | same_sog_pts_uu | pp_unit_share_prior | 1147 | +0.00026 | 1151 | -0.00427 | [-0.0075, -0.0011] | -0.008 |
| NHL | same_sog_pts_uu | rest | 1147 | +0.00354 | 1151 | -0.00437 | [-0.0076, -0.0012] | +0.019 |
| NFL | same_rec_yds_oo | yards_per_rec_line | 2116 | -0.01748 | 2355 | -0.01778 | [-0.0243, -0.0117] | +0.000 |
| NFL | same_rec_yds_oo | target_share_ewm5 | 2116 | -0.01738 | 2355 | -0.01811 | [-0.0246, -0.0122] | -0.044 |
| NFL | same_rec_yds_oo | air_yards_share_ewm5 | 2116 | -0.01744 | 2355 | -0.01787 | [-0.0242, -0.0115] | -0.016 |
| NFL | same_rec_yds_oo | wopr_ewm5 | 2116 | -0.01739 | 2355 | -0.01801 | [-0.0244, -0.0115] | -0.033 |
| NFL | same_rec_yds_oo | team_implied_total | 2116 | -0.01792 | 2355 | -0.01779 | [-0.0242, -0.0119] | -0.067 |
| NFL | same_rec_yds_oo | player_rest_days | 2116 | -0.01742 | 2355 | -0.01768 | [-0.0243, -0.0116] | -0.062 |
| NFL | same_rec_yds_uu | yards_per_rec_line | 2116 | -0.02296 | 2355 | -0.03034 | [-0.0362, -0.0240] | -0.014 |
| NFL | same_rec_yds_uu | target_share_ewm5 | 2116 | -0.02288 | 2355 | -0.03044 | [-0.0366, -0.0239] | +0.010 |
| NFL | same_rec_yds_uu | air_yards_share_ewm5 | 2116 | -0.02296 | 2355 | -0.03045 | [-0.0365, -0.0243] | +0.012 |
| NFL | same_rec_yds_uu | wopr_ewm5 | 2116 | -0.02294 | 2355 | -0.03045 | [-0.0365, -0.0245] | +0.011 |
| NFL | same_rec_yds_uu | team_implied_total | 2116 | -0.02308 | 2355 | -0.03033 | [-0.0364, -0.0241] | +0.052 |
| NFL | same_rec_yds_uu | player_rest_days | 2116 | -0.02292 | 2355 | -0.03037 | [-0.0361, -0.0244] | +0.017 |

## Gate checks (NBA cells with F3 real-ask coverage)
| cell | F1 B1 | F2 B1 | F3 Kalshi mid | F3 devig | F3 emp ROI | F3 const ROI | deployable | EDGE |
|---|---|---|---|---|---|---|---|---|
| same_pr_oo | True | True | False | False | False | False | False | False |
| same_pr_uu | True | True | False | False | False | False | False | False |
| same_pa_oo | False | False | False | False | False | False | False | False |
| same_pa_uu | True | True | False | False | False | False | False | False |
| same_ra_oo | False | False | False | False | False | False | False | False |
| same_ra_uu | True | True | False | False | False | False | False | False |
| same_pts_tpm_oo | True | True | True | True | True | True | True | True |
| same_pts_tpm_uu | True | True | True | True | True | False | True | True |
| same_pra_oo | True | True | False | False | False | False | False | False |
| same_pra_uu | True | True | False | False | False | False | False | False |

## Frozen evaluator / blind recompute / maker diagnostic
{
 "frozen_evaluator": {
  "preds_rows": 1172,
  "variant": "FBQ625_PRIMARY_F3_OOS",
  "panel": "same_pts_tpm_oo",
  "metrics": {
   "n": 1172,
   "hit_rate": 0.2636518771331058,
   "brier": 0.15917382430222707,
   "log_loss": 0.49285111301938583,
   "brier_model": 0.15917382430222707,
   "brier_market": 0.16365662818669358,
   "brier_skill_vs_market": 0.027391520491016674,
   "roi_post_fee": 0.2274650376049457,
   "p_value_roi_post_fee_le0": 0.0004997501249375312
  }
 },
 "blind_recompute": {
  "result": "PROMOTE_OK",
  "tol": 0.01,
  "n_recomputed": 1172,
  "split": {
   "status": "CLEAN",
   "checks": [
    "dates parseable (2026-12-03 .. 2026-12-23)"
   ]
  },
  "comparisons": [
   {
    "claim_path": "n",
    "metric": "n",
    "claimed_raw": 1172,
    "claimed": 1172.0,
    "units": "count",
    "recomputed": 1172,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "hit_rate",
    "metric": "hit_rate",
    "claimed_raw": 0.2636518771331058,
    "claimed": 0.2636518771331058,
    "units": "fraction",
    "recomputed": 0.2636518771331058,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "brier_model",
    "metric": "brier_model",
    "claimed_raw": 0.15917382430222707,
    "claimed": 0.15917382430222707,
    "units": "fraction",
    "recomputed": 0.15917382430222707,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "roi_post_fee",
    "metric": "roi_post_fee",
    "claimed_raw": 0.2274650376049457,
    "claimed": 0.2274650376049457,
    "units": "fraction",
    "recomputed": 0.2274650376049457,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "log_loss",
    "metric": "log_loss",
    "claimed_raw": 0.49285111301938583,
    "claimed": 0.49285111301938583,
    "units": "fraction",
    "recomputed": 0.49285111301938583,
    "diff": 0.0,
    "status": "MATCH"
   }
  ],
  "blocks": [],
  "notes": [
   "split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"
  ]
 }
}
Shadow maker diagnostic (diagnostic only, no maker ROI claim): {"available": true, "shadow_cache_rows": 9989, "shadow_dates": ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"], "shadow_n_dates": 10, "diagnostic_only_lt15_dates": true, "schema_columns": ["ticker", "tid", "gid", "slate_date", "series", "sport", "side", "entry_ts", "tip_ts", "minutes_to_tip", "L", "ask", "bid", "spread", "hit", "model_p", "min_side_ask_pretip", "fill_at_L", "fill_at_L_plus_1c"], "rows_where_ask_le_bid_pretip": 0, "fill_conditional_hit_rate": null, "note": "No maker ROI/EDGE claim; shadow cache has fewer than 15 ET dates and no SGP pair fill labels. Maker ROI gate not claimed.", "fill_conditional_at_L": {"n": 9989, "n_fill": 1260, "E_y_fill": 0.526984126984127, "E_y_nofill": 0.5025776148470615, "adverse_selection_delta": 0.02440651213706546}, "fill_conditional_at_L_plus_1c": {"n_fill": 6686, "E_y_fill": 0.5023930601256357, "E_y_nofill": 0.5122615803814714, "adverse_selection_delta": -0.009868520255835733}, "maker_fill_simulator_loaded": true, "maker_fee_ceil_fn": true, "maker_roi_claim": false}

## Guardrails
- Research only; no SQLite opened/written; no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`.
- CoS-064: translated_main_fair (fair==ask) rows strictly banned and used=0; real-vig consensus_main / book_contract / real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate reported.
- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (dates<15). Temp prediction dumps deleted after frozen evaluator/blind recompute; no raw prediction dumps retained.

## Artifacts
- Script: `fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py`
- Metrics JSON: `fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.json`
- Report MD: `fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.md`
