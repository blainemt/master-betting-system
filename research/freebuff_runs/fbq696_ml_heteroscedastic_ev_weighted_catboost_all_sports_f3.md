# FBQ-696: Multi-Sport Heteroscedastic Residual-Over-Mid CatBoost + Isotonic/Venn-Abers Calibrator With Exact Ceil-Fee Weighting

**Date:** 2026-12-26  |  **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective
Train a leak-free residual-over-logit(p_market) CatBoost model on pooled NBA/NHL/NFL/NCAAB F1/F2 panels, weighted by inverse exact ceil-fee drag, with a heteroscedastic variance model and isotonic / Venn-Abers calibration. Evaluate zero-refit on full Dec-2026 F3 real Kalshi asks (taker exact ceil fees + fill-conditional maker simulation) strictly against both Kalshi mid and the real-vig market baseline.

## 2. Data & Guardrails
- Historical panel rows=157,644 (YES-side contracts, real-vig sources only: consensus_main/book_contract/book_game_contract); `translated_main_fair` used=0 (available=631,421, never loaded). Seasons={'2023-24': 41192, '2024-25': 58542, '2025-26': 57910}. Nov 28-29 excluded.
- Historical B1_market_close baseline = side-specific real-vig `fair` from `fs_parlay_legs.parquet`. **Limitation:** no historical Kalshi mid exists locally (`quote_time_log` starts 2026-12-03), so the mandatory dual-baseline comparison on F1/F2 cannot be certified; F1/F2 cells are vs B1_market_close only.
- F3 panel rows=28,196 tickers=28,196 events=2,175 games=1,136 ET dates=18 (2026-12-03..2026-12-25); paired YES/NO real Kalshi asks spread<=0.05, ET slate_date from game_start_utc, results.jsonl finalized binary only, exact ceil taker fee. DNP excluded (NBA 0, NHL 0); box outcome validation matched NBA 13,685, NHL 2,095.
- F3 series rows/dates: {'KXNCAAMBTOTAL': 6473, 'KXNCAAMBSPREAD': 5571, 'KXNBAREB': 3871, 'KXNBAPTS': 3599, 'KXNBA3PT': 3577, 'KXNBAAST': 2638, 'KXNHLPTS': 2095, 'KXNCAAMBGAME': 372} / {'KXNBA3PT': 17, 'KXNBAAST': 17, 'KXNBAPTS': 17, 'KXNBAREB': 17, 'KXNCAAMBGAME': 17, 'KXNCAAMBSPREAD': 17, 'KXNCAAMBTOTAL': 17, 'KXNHLPTS': 14}. NFL has no finalized binary outcomes in results.jsonl across Dec-2026, so NFL is absent from F3 formal cells (historical F1/F2 still include NFL).
- Global coverage audit: quote_time_log files=520, rows=3,012,304, legs=66,491, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=31,540, finalized binary=31,141, dates=22. Coverage gate (>=15 ET dates, >=23k legs) = True.
- Historical F1/F2 split audits: {'F1': {'train_seasons': ['2023-24'], 'test_season': '2024-25', 'n_train': 41192, 'n_test': 58542, 'gid_overlap': 0, 'train_sports': {'NBA': 24582, 'NFL': 12629, 'NHL': 3981}, 'test_sports': {'NBA': 25016, 'NCAAB': 16950, 'NFL': 13568, 'NHL': 3008}}, 'F2': {'train_seasons': ['2023-24', '2024-25'], 'test_season': '2025-26', 'n_train': 99734, 'n_test': 57910, 'gid_overlap': 0, 'train_sports': {'NBA': 49598, 'NFL': 26197, 'NCAAB': 16950, 'NHL': 6989}, 'test_sports': {'NBA': 23548, 'NCAAB': 16716, 'NFL': 14584, 'NHL': 3062}}}

## 3. Model Specification
- **Residual CatBoost:** `CatBoostClassifier(loss_function=Logloss)` with `Pool(baseline=logit(p_market))`, iterations=140, depth=4, lr=0.06, l2=6.0, seed=6962026. Portable causal features: ['p_market', 'logit_p', 'p_var', 'abs_logit', 'mkt_half_spread', 'rel_spread', 'fee_ceil', 'fee_drag_yes', 'fee_drag_no', 'log_fee_drag', 'line_z', 'line_abs_z', 'alt_gap_z', 'is_main'] + categorical ['sport', 'market']; full-feature ablation adds causal sport-specific `f_*` fields.
- **Exact ceil-fee weighting:** `w = clip(p_market / ceil(0.07*p*(1-p)*100)/100, 1, 150)`, normalized to mean 1 on each training fold (inverse effective Kalshi fee drag per unit stake).
- **Heteroscedastic stage:** CatBoostRegressor (RMSE) predicts logit-scale squared OOF residual variance; residual shift shrinks by `alpha_i = 1/sqrt(1 + (pi/8)*sigma_i^2)`, so high-uncertainty legs stay closer to the market offset.
- **Calibrators on OOF scores:** isotonic regression and Venn-Abers (binned weighted logistic IVAP; reported point = midpoint of lower/upper bounds) fitted on 2-fold gid-grouped OOF predictions within each training fold, then applied zero-refit to test/F3.
- **Zero-refit F3:** model, variance model and calibrators fitted on all 3 historical seasons pooled; applied unchanged to Dec-2026 Kalshi mid offsets. Fold diagnostics: {"label": "F2", "n_train": 99734, "n_test": 57910, "w_mean": 1.0, "w_max": 3.789617, "w_min": 0.196942, "fee_weight_formula": "clip(p/ceil_fee(p),1,150) normalized to mean 1", "sigma2_mean_test": 3.903393, "alpha_mean_test": 0.629814, "oof_brier_point": 0.239402, "oof_brier_het": 0.239391, "oof_iso_brier": 0.239185, "oof_va_brier": 0.241793, "va_interval_width_test_mean": 1.7e-05, "catboost_params": {"point_iterations": 140, "var_iterations": 90, "depth": 4, "lr": 0.06, "l2": 6.0, "baseline": "logit(p_market)", "thread_count": 1}}

## 4. Historical OOS Results (F1/F2) vs B1_market_close
Clustered B=2000 gid/ET-date bootstrap; dBrier and dLL < 0 means model beats B1_market_close.

| Fold | Model | Brier model | Brier B1 | dBrier | CI_gid dBrier | dLL | q_BH(global) | Pass vs B1 |
|---|---|---|---|---|---|---|---|---|
| F1 | CB_HET_FEE | 0.23842 | 0.23841 | +0.00001 | [-0.00012039398407784636, 0.0001464145622922124] | +0.00001 | 1.0000 | False |
| F1 | CB_HET_FEE_VA | 0.23846 | 0.23841 | +0.00006 | [-0.00010660585268911407, 0.00021048210768337354] | +0.00015 | 0.7842 | False |
| F1 | CB_RESID_FEE | 0.23861 | 0.23841 | +0.00020 | [-1.2937323979964123e-05, 0.00042177647829436083] | +0.00041 | 0.2710 | False |
| F1 | CB_HET_FEE_ISO | 0.23874 | 0.23841 | +0.00033 | [0.00014038293639522786, 0.0005408932414986717] | +0.00428 | 0.0280 | False |
| F1 | CB_FULL_FEAT_FEE | 0.23902 | 0.23841 | +0.00061 | [-4.546276415616951e-05, 0.0012709693313618174] | +0.00125 | 0.3701 | False |
| F1 | CB_RESID_UNWEIGHTED | 0.24053 | 0.23841 | +0.00212 | [0.001698611835379908, 0.002556083828710846] | +0.00444 | 0.0111 | False |
| F2 | CB_FULL_FEAT_FEE | 0.23815 | 0.24038 | -0.00223 | [-0.0028131121186500386, -0.001634583978831332] | -0.00473 | 0.0111 | True |
| F2 | CB_HET_FEE_VA | 0.24016 | 0.24038 | -0.00022 | [-0.0003269393641566982, -0.00012070609476587754] | -0.00052 | 0.0111 | True |
| F2 | CB_RESID_UNWEIGHTED | 0.24021 | 0.24038 | -0.00017 | [-0.0003083541475649866, -4.270148141972392e-05] | -0.00042 | 0.0626 | False |
| F2 | CB_RESID_FEE | 0.24021 | 0.24038 | -0.00017 | [-0.0002975257999347864, -4.42729190079476e-05] | -0.00041 | 0.0692 | False |
| F2 | CB_HET_FEE_ISO | 0.24022 | 0.24038 | -0.00016 | [-0.00029876623327887566, -3.9817690790720885e-05] | -0.00028 | 0.4213 | False |
| F2 | CB_HET_FEE | 0.24022 | 0.24038 | -0.00016 | [-0.0002417454188023948, -7.249806797653706e-05] | -0.00039 | 0.0111 | True |

- Models passing vs B1_market_close on ALL subset: F1=[], F2=['CB_FULL_FEAT_FEE', 'CB_HET_FEE', 'CB_HET_FEE_VA'], matched=[].
- Per-sport historical cells are stored in JSON (`hist_cells`). Historical Kalshi mid is absent, so no historical dual-baseline pass exists.

## 5. F3 Zero-Refit Real-Ask Results
- F3 baseline Brier: Kalshi mid=0.12782, B1 proxy (Kalshi de-vig mid)=0.12782.

| Model | Subset | Baseline | n | dates | Brier model | Brier base | dBrier | CI_gid dBrier | dLL | q_BH | Pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CB_FULL_FEAT_FEE | ALL | B1_proxy_Kalshi_devig_mid | 28196 | 18 | 0.12783 | 0.12782 | +0.00001 | [-8.161182123084806e-05, 0.00011428078522533545] | +0.00004 | 0.9825 | False |
| CB_HET_FEE_VA | ALL | B1_proxy_Kalshi_devig_mid | 28196 | 18 | 0.12792 | 0.12782 | +0.00011 | [-5.255846169074521e-05, 0.0002745322531405594] | +0.00052 | 0.4556 | False |
| CB_HET_FEE | ALL | B1_proxy_Kalshi_devig_mid | 28196 | 18 | 0.12792 | 0.12782 | +0.00011 | [-5.308038647260079e-05, 0.00027911186265844757] | +0.00052 | 0.4716 | False |
| CB_RESID_UNWEIGHTED | ALL | B1_proxy_Kalshi_devig_mid | 28196 | 18 | 0.12799 | 0.12782 | +0.00017 | [-3.6188632779467415e-05, 0.00037536474666118144] | +0.00076 | 0.3131 | False |
| CB_RESID_FEE | ALL | B1_proxy_Kalshi_devig_mid | 28196 | 18 | 0.12801 | 0.12782 | +0.00020 | [-1.30629831532307e-05, 0.0004235946716965406] | +0.00086 | 0.2379 | False |
| CB_HET_FEE_ISO | ALL | B1_proxy_Kalshi_devig_mid | 28196 | 18 | 0.12870 | 0.12782 | +0.00088 | [0.0005793164815075169, 0.0011717546523041184] | +0.03025 | 0.0111 | False |
| CB_FULL_FEAT_FEE | ALL | Kalshi_mid | 28196 | 18 | 0.12783 | 0.12782 | +0.00001 | [-8.597897197242022e-05, 0.00011526367551285485] | +0.00004 | 0.9825 | False |
| CB_HET_FEE_VA | ALL | Kalshi_mid | 28196 | 18 | 0.12792 | 0.12782 | +0.00011 | [-4.7252145374444485e-05, 0.00026279952289003425] | +0.00052 | 0.4556 | False |
| CB_HET_FEE | ALL | Kalshi_mid | 28196 | 18 | 0.12792 | 0.12782 | +0.00011 | [-5.5459730319746924e-05, 0.0002796509156459218] | +0.00052 | 0.4556 | False |
| CB_RESID_UNWEIGHTED | ALL | Kalshi_mid | 28196 | 18 | 0.12799 | 0.12782 | +0.00017 | [-2.6953668528015337e-05, 0.00036905704047957136] | +0.00075 | 0.3131 | False |
| CB_RESID_FEE | ALL | Kalshi_mid | 28196 | 18 | 0.12801 | 0.12782 | +0.00020 | [-1.4423548342617137e-05, 0.00041268749789065054] | +0.00086 | 0.2359 | False |
| CB_HET_FEE_ISO | ALL | Kalshi_mid | 28196 | 18 | 0.12870 | 0.12782 | +0.00089 | [0.0005692369031314115, 0.0011904253518065957] | +0.03025 | 0.0111 | False |

- F3 real-ask taker ROI (spread<=0.05, exact ceil taker fee, threshold 1c/2c, clustered B=2000):

| Model | Subset | edge_min | trades | dates | ROI | CI_gid ROI | CI_date ROI | q_BH | Pass |
|---|---|---|---|---|---|---|---|---|---|
| CB_HET_FEE_VA | ALL | 0.02 | 5 | 5 | +0.1521 | [0.1362992166563595, 0.1682242990654206] | [0.13378684807256236, 0.16822429906542058] | 0.0111 | False |
| CB_HET_FEE_VA | team | 0.02 | 5 | 5 | +0.1521 | [0.13378684807256236, 0.16822429906542058] | [0.13378684807256236, 0.16822429906542058] | 0.0111 | False |
| CB_HET_FEE_VA | NCAAB | 0.02 | 5 | 5 | +0.1521 | [0.13378684807256236, 0.1682242990654206] | [0.13378684807256236, 0.16822429906542058] | 0.0111 | False |
| CB_HET_FEE | props | 0.01 | 124 | 17 | +0.0098 | [-0.06150461145164059, 0.06976366598419302] | [-0.045751404927644505, 0.0680316941630859] | 0.9696 | False |
| CB_HET_FEE | NBA | 0.01 | 124 | 17 | +0.0098 | [-0.056606115448242, 0.0711922242769467] | [-0.04432915285466477, 0.07073596276193704] | 0.9696 | False |
| CB_HET_FEE_VA | NBA | 0.01 | 102 | 17 | +0.0039 | [-0.0702719079809622, 0.07189759856279815] | [-0.07994336146679856, 0.0710192893125797] | 0.9849 | False |
| CB_HET_FEE | ALL | 0.01 | 346 | 18 | -0.0012 | [-0.042706416444066225, 0.039768472282644574] | [-0.04570730018871105, 0.03607580911642327] | 1.0000 | False |
| CB_HET_FEE | team | 0.01 | 222 | 17 | -0.0073 | [-0.06823882891236924, 0.04615067658688681] | [-0.07425454303274044, 0.053636525771357205] | 0.9849 | False |
| CB_HET_FEE | NCAAB | 0.01 | 222 | 17 | -0.0073 | [-0.062717680927989, 0.042916097701190176] | [-0.07393461708801839, 0.05340670137928221] | 0.9849 | False |
| CB_HET_FEE_ISO | NBA | 0.02 | 2191 | 17 | -0.0110 | [-0.025643753238457672, 0.003530651541168251] | [-0.024070644538984127, 0.000819170049549189] | 0.3956 | False |
| CB_RESID_UNWEIGHTED | NBA | 0.01 | 7 | 6 | -0.0148 | [-0.3431855500821019, 0.14942528735632185] | [-0.4252873563218391, 0.14942528735632185] | 0.9849 | False |
| CB_HET_FEE_ISO | props | 0.02 | 2960 | 18 | -0.0153 | [-0.0292797621015821, -0.0013426902394249925] | [-0.028810776877152004, -0.002281924941235677] | 0.1184 | False |
| CB_HET_FEE_ISO | ALL | 0.02 | 4396 | 18 | -0.0163 | [-0.02701321595554645, -0.0056615632462789665] | [-0.027028564038931183, -0.0077626134049373074] | 0.0237 | False |
| CB_RESID_FEE | team | 0.01 | 536 | 17 | -0.0171 | [-0.06687802994188244, 0.031026243099902442] | [-0.05992710683022346, 0.02680075363019099] | 0.7652 | False |
| CB_RESID_FEE | NCAAB | 0.01 | 536 | 17 | -0.0171 | [-0.06623681513270067, 0.028938173556741068] | [-0.06124153660500469, 0.0251425248605968] | 0.7624 | False |
| CB_HET_FEE_ISO | NBA | 0.01 | 4623 | 17 | -0.0177 | [-0.02986533235854859, -0.006017528348719052] | [-0.02721316225631481, -0.0087338078291547] | 0.0237 | False |

- F3 ROI pass cells (n_dates>=15, CI>0 both clusters, q<=0.05): 0; cells with n_dates>=15 passing: 0.
- F3 dual-baseline score pass models (mid AND devig): []; mid-only pass=[], devig-only pass=[].

## 6. Maker Fill-Conditional Simulation
- shadow_sim covers 10 ET dates (<15 required); maker gate cannot qualify (diagnostic only); rows=9989, games=435, dates=10 (['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']).

| Cell | n | fill_rate | y_all | y_fill | AS vs all | ROI fill ceil | n_dates |
|---|---|---|---|---|---|---|---|
| KXNBA3PT|no|bid | 692 | 0.052 | 0.455 | 0.417 | -0.039 | -0.092 | 9 |
| KXNBA3PT|no|bid1c | 692 | 0.217 | 0.455 | 0.427 | -0.029 | -0.056 | 9 |
| KXNBA3PT|yes|bid | 691 | 0.116 | 0.546 | 0.537 | -0.008 | -0.063 | 9 |
| KXNBA3PT|yes|bid1c | 691 | 0.260 | 0.546 | 0.528 | -0.018 | -0.041 | 9 |
| KXNBAAST|no|bid | 490 | 0.086 | 0.408 | 0.357 | -0.051 | -0.130 | 9 |
| KXNBAAST|no|bid1c | 490 | 0.259 | 0.408 | 0.362 | -0.046 | -0.093 | 9 |
| KXNBAAST|yes|bid | 490 | 0.157 | 0.594 | 0.623 | +0.029 | +0.073 | 9 |
| KXNBAAST|yes|bid1c | 490 | 0.290 | 0.594 | 0.592 | -0.002 | +0.035 | 9 |
| KXNBAPTS|no|bid | 740 | 0.082 | 0.474 | 0.492 | +0.017 | -0.026 | 9 |
| KXNBAPTS|no|bid1c | 740 | 0.219 | 0.474 | 0.512 | +0.038 | -0.009 | 9 |
| KXNBAPTS|yes|bid | 740 | 0.242 | 0.526 | 0.564 | +0.039 | -0.063 | 9 |
| KXNBAPTS|yes|bid1c | 740 | 0.380 | 0.526 | 0.562 | +0.037 | -0.041 | 9 |
| KXNBAREB|no|bid | 847 | 0.073 | 0.416 | 0.355 | -0.061 | -0.145 | 9 |
| KXNBAREB|no|bid1c | 847 | 0.207 | 0.416 | 0.417 | +0.002 | -0.045 | 9 |
| KXNBAREB|yes|bid | 846 | 0.165 | 0.585 | 0.636 | +0.051 | +0.013 | 9 |
| KXNBAREB|yes|bid1c | 846 | 0.306 | 0.585 | 0.610 | +0.025 | -0.014 | 9 |
- Maker gate: AS cut=False; cells with >=15 dates=0.

## 7. Creative t2735u DuckDB/PBP Scan, FFT Parity, E-values
- Candidate variables tested univariate with fee-weighted offset logistic on F1/F2: ['c_legs_game', 'c_rungs_entity', 'c_line_pct', 'c_vig_over_price', 'c_abs_logit', 'c_logit_sq', 'c_fee_weight', 'c_line_z_x_vig', 'c_nba_pace_game', 'c_nba_garbage_game', 'c_nba_spread_proxy_home', 'c_cbb_pred_tempo', 'c_cbb_cont_diff', 'c_cbb_neutral', 'c_nfl_total_line', 'c_nfl_wind_mph', 'c_nfl_team_spread', 'c_nhl_toi_prior', 'c_nhl_pp_share_prior', 'c_nhl_pt_rate_prior']
  - c_logit_sq (F2): dBrier=-0.00011 dLL=-0.00028 p=0.0066
  - c_nfl_wind_mph (F2): dBrier=-0.00008 dLL=-0.00015 p=0.8837
  - c_abs_logit (F2): dBrier=-0.00006 dLL=-0.00018 p=0.0797
  - c_fee_weight (F2): dBrier=-0.00006 dLL=-0.00019 p=0.0266
  - c_logit_sq (F1): dBrier=-0.00005 dLL=-0.00021 p=0.0066
  - c_vig_over_price (F2): dBrier=-0.00004 dLL=-0.00016 p=0.1130
  - c_nba_garbage_game (F1): dBrier=-0.00003 dLL=-0.00006 p=0.0664
  - c_cbb_cont_diff (F2): dBrier=-0.00003 dLL=-0.00006 p=0.1794
- Exact discrete FFT PMF convolution parity: max_abs_diff=None, parity_ok=False (None)
- Diagnostic e-values (log10): {"CB_RESID_FEE": {"evalue_brier_log10": -1.4872, "evalue_hit_ask_log10": -7.3408, "n_bet_eval": 1074, "mean_brier_gain": -0.000199}, "CB_HET_FEE": {"evalue_brier_log10": -0.8031, "evalue_hit_ask_log10": -0.8692, "n_bet_eval": 346, "mean_brier_gain": -0.000108}, "CB_HET_FEE_ISO": {"evalue_brier_log10": -6.0427, "evalue_hit_ask_log10": -65.428, "n_bet_eval": 8999, "mean_brier_gain": -0.000885}, "CB_HET_FEE_VA": {"evalue_brier_log10": -0.8067, "evalue_hit_ask_log10": -2.6965, "n_bet_eval": 375, "mean_brier_gain": -0.000106}}

## 8. Gate Verdict & Limitations
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- F1/F2 have no local Kalshi mid series (quote_time_log starts 2026-12-03); historical head-to-head is strictly vs real-vig B1_market_close only, so the mandatory dual-baseline (B1_market_close AND Kalshi mid) on F1/F2 cannot be certified.
- The strict dual-baseline rule (beat BOTH B1_market_close AND Kalshi mid OOS on F1/F2) therefore cannot be satisfied by any local model, so EDGE and DEPLOYABLE FIX are conservatively False regardless of any single-baseline gain.
- F3 uses 18 ET dates of settled real Kalshi asks (NBA 17, NCAAB 17, NHL 14); NFL has no finalized binary results in results.jsonl for Dec-2026. Prompt's '22+ ET dates' is not available in the settled local data; coverage gate uses the actual 18 ET dates (>=15) and 28.5k paired legs (>=23k).
- No same-player SGP/combo ROI claims are made (zero nth-root smearing; single-leg/multi-leg combos audited in JSON). All ROI uses real Kalshi asks, spread<=0.05, exact ceil taker fee; maker results are diagnostic only because shadow_sim has 10 dates (<15).

## 9. Verification & Artifacts
- `frozen_evaluator.py`: ran=True rc=0; variant status=discard (verification-only proxy at mid prices, not an EDGE claim).
- `blind_recompute.py`: ran=True rc=0; parsed={"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/_fbq696_tmp_preds.csv", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.0008298404139455151, "preds_sha256": "8e62c3717e0e0681443cbe3e72848d4a889cffff25382cf77893a4cd79192dd4", "claimed": "/workspace/master-betting/research/freebuff_runs/_fbq696_tmp_claim.json", "tol": 0.01, "n_recomputed": 28196, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-.
- Temp prediction dumps deleted=True; no raw prediction CSV/parquet dumps kept.
- Artifacts: `research/freebuff_runs/fbq696_ml_heteroscedastic_ev_weighted_catboost_all_sports_f3.py`, `research/freebuff_runs/fbq696_ml_heteroscedastic_ev_weighted_catboost_all_sports_f3.json`, `research/freebuff_runs/fbq696_ml_heteroscedastic_ev_weighted_catboost_all_sports_f3.md`, MASTER_FINDINGS.md 5-line append.
- Read-only inputs only; zero SQLite writes, zero live wiring, no bets/API/secrets, no git commit/push.