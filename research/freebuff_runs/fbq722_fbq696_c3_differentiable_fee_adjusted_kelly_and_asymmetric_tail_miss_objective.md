# FBQ-722: FBQ-696 Child #3 -- Differentiable Fee-Adjusted Kelly Log-Wealth and Asymmetric Tail-Miss Custom Objectives for GBDTs

**Date:** 2026-12-26  |  **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective
Test whether training a monotone-residual LightGBM GBDT with (M1) a smooth differentiable fee-adjusted Kelly log-wealth objective (exact Kalshi ceil fee in the effective cost) or (M2) an asymmetric tail-miss focal loss weighting false positives by ask/(1-ask) beats standard log-loss GBDT (L0), B1_market_close (F1/F2) and Kalshi mid/ask (F3) on F3 post-fee E[log W] and real-ask taker ROI.

## 2. Data & Guardrails
- Historical real-vig rows=112,089; seasons={'2023-24': 26810, '2024-25': 43463, '2025-26': 41816}; sports={'NBA': 73146, 'NCAAB': 33666, 'NHL': 5277}; date range=['2023-10-10', '2026-04-16']. Sources: NBA `fs_nba_base.parquet` real-vig `nv_over`; NHL/NCAAB `fs_parlay_legs.parquet` real-vig `book_contract`/`book_game_contract`. `translated_main_fair` used=0; Nov 28-29 excluded; F1/F2 gid overlap={'F1': 0, 'F2': 0}.
- F3 rows=28,514, tickers=28,514, games=853, ET dates=18 (2026-12-03..2026-12-25), paired YES/NO real Kalshi quotes, spread<=0.05, exact ceil taker fees, finalized binary results only (DNP/scalar/void excluded). Global coverage: quote files=524, quote rows=3,038,340, settled tickers=30,952, settled ET dates=20, coverage gate=True.
- Guardrails: ET `slate_date` computed from `game_start_utc` via `America/New_York`; `odds_hist.db` opened only with read-only URI (`{'opened_read_only': True, 'prop_lines_rows': 689912, 'snapshot_min': '2023-09-08T00:10:41Z', 'snapshot_max': '2026-10-21T01:00:36Z', 'overlap_with_dec2026_f3': False}`); no `translated_main_fair`; no maker-ROI claim; no live/model/API/secrets/bets.

## 3. Method
- **Learner:** LightGBM 4.7.0, 90 rounds, num_leaves=15, lr=0.04, min_data_in_leaf=250, lambda_l2=12, max_bin=63, monotone constraint logit_p=+1, all arms boosted as residual over `init_score=logit(p_market)` with identical features.
- **M1 (Kelly log-wealth):** smooth per-side Kelly fraction `f = fmax*tanh(softplus(beta*(kelly_fraction - margin))/(beta*fmax))`, fmax_train=0.90, beta=10, margin=0.02, effective cost c = ask + ceil(7*ask*(1-ask))/100 for YES and NO; loss is realized log-wealth on both sides: `-0.5*[y*log(1+f(1-c))+(1-y)*log(1-f*c)]` summed over sides. Analytic gradients verified against finite differences (see JSON gradient_check).
- **M2 (asymmetric tail-miss focal):** `-y*(1-p)^2*log(p) - (1-y)*w*p^2*log(1-p)` with `w=clip(p_market/(1-p_market),0.05,12)` weighting false positives by ask/(1-ask).
- **Post-hoc probability check:** chronological Platt scaling. F1 reported raw; F2 Platt fit only on F1 OOS predictions; F3 Platt fit only on F1+F2 OOS predictions. Both raw and calibrated Brier/LogLoss/ECE are reported; calibrated probabilities are used for all trading/E[log W] comparisons so every arm receives identical post-hoc treatment.
- **E[log W] and ROI:** fee-adjusted fractional-Kelly log-wealth (threshold edge>=0.01, fmax=0.25) and flat-stake real-ask taker ROI on F3; F1/F2 log-wealth uses the real-vig fair as ask proxy and is labeled a score diagnostic (no F1/F2 ROI claim).

## 4. Core OOS Results (calibrated probabilities)
Clustered B=2000 bootstrap by `gid` and ET `date`; negative delta = model beats benchmark.

| Fold | Model | Brier | LogLoss | ECE | E[log W] (post-fee) | Bets |
|---|---|---|---|---|---|---|
| F1 | M1 | 0.237535 | 0.665172 | 0.013799 | -0.000336 | 10212 |
| F1 | M2 | 0.239080 | 0.669107 | 0.016195 | -0.001936 | 11335 |
| F1 | L0 | 0.237620 | 0.665344 | 0.015240 | -0.000413 | 10453 |
| F1 | market | 0.237243 | 0.664594 | 0.009772 | 0.000000 | 0 |
| F2 | M1 | 0.237777 | 0.665743 | 0.014590 | 0.000095 | 2074 |
| F2 | M2 | 0.244178 | 0.680649 | 0.026321 | -0.001903 | 9567 |
| F2 | L0 | 0.237763 | 0.665701 | 0.012864 | 0.000017 | 4147 |
| F2 | market | 0.237747 | 0.665762 | 0.014207 | 0.000000 | 0 |
| F3 | M1 | 0.128136 | 0.412173 | 0.011532 | -0.000463 | 2064 |
| F3 | M2 | 0.152215 | 0.485146 | 0.112795 | -0.008054 | 21194 |
| F3 | L0 | 0.128223 | 0.412739 | 0.010827 | -0.000831 | 5359 |
| F3 | market | 0.127763 | 0.411017 | 0.004832 | 0.000000 | 0 |

Raw (pre-calibration) Brier/LogLoss/ECE:

| Fold | Model | Brier | LogLoss | ECE |
|---|---|---|---|---|
| F1 | M1 | 0.237535 | 0.665172 | 0.013799 |
| F1 | M2 | 0.239080 | 0.669107 | 0.016195 |
| F1 | L0 | 0.237620 | 0.665344 | 0.015240 |
| F1 | market | 0.237243 | 0.664594 | 0.009772 |
| F2 | M1 | 0.237593 | 0.665375 | 0.006747 |
| F2 | M2 | 0.243761 | 0.679801 | 0.016003 |
| F2 | L0 | 0.237619 | 0.665403 | 0.007938 |
| F2 | market | 0.237747 | 0.665762 | 0.014207 |
| F3 | M1 | 0.128114 | 0.412077 | 0.010706 |
| F3 | M2 | 0.152406 | 0.478315 | 0.114693 |
| F3 | L0 | 0.128281 | 0.413031 | 0.013309 |
| F3 | market | 0.127763 | 0.411017 | 0.004832 |

### Formal comparisons (calibrated)
| Fold | Comparison | Metric | Delta | CI_gid | CI_date | p_raw | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|
| F1 | M1_vs_L0 | brier | -0.000085 | [-0.000194, 0.000025] | [-0.000187, 0.000017] | 0.1219 | 0.1723 | 1.0000 |
| F1 | M1_vs_L0 | logloss | -0.000172 | [-0.000391, 0.000056] | [-0.000381, 0.000033] | 0.1379 | 0.1908 | 0.2699 |
| F1 | M1_vs_market | brier | 0.000292 | [0.000071, 0.000514] | [0.000064, 0.000510] | 0.0130 | 0.0222 | 0.0650 |
| F1 | M1_vs_market | logloss | 0.000578 | [0.000135, 0.001047] | [0.000147, 0.001030] | 0.0160 | 0.0254 | 0.1399 |
| F1 | M1_vs_zero | logw | -0.000336 | [-0.000538, -0.000131] | [-0.000533, -0.000130] | 0.0020 | 0.0045 | 1.0000 |
| F1 | M1_vs_L0 | logw | 0.000078 | [-0.000100, 0.000249] | [-0.000084, 0.000248] | 0.3568 | 0.4639 | 1.0000 |
| F1 | M2_vs_L0 | brier | 0.001460 | [0.001001, 0.001924] | [0.000938, 0.001974] | 0.0010 | 0.0025 | 1.0000 |
| F1 | M2_vs_L0 | logloss | 0.003763 | [0.002708, 0.004776] | [0.002584, 0.004954] | 0.0010 | 0.0025 | 1.0000 |
| F1 | M2_vs_market | brier | 0.001838 | [0.001456, 0.002249] | [0.001391, 0.002280] | 0.0010 | 0.0025 | 0.3998 |
| F1 | M2_vs_market | logloss | 0.004513 | [0.003593, 0.005512] | [0.003510, 0.005546] | 0.0010 | 0.0025 | 0.3768 |
| F1 | M2_vs_zero | logw | -0.001936 | [-0.002363, -0.001512] | [-0.002389, -0.001500] | 0.0010 | 0.0025 | 1.0000 |
| F1 | M2_vs_L0 | logw | -0.001523 | [-0.002001, -0.000996] | [-0.002028, -0.000957] | 0.0010 | 0.0025 | 0.0780 |
| F1 | L0_vs_market | brier | 0.000377 | [0.000111, 0.000640] | [0.000111, 0.000639] | 0.0060 | 0.0118 | 0.0650 |
| F1 | L0_vs_market | logloss | 0.000750 | [0.000164, 0.001300] | [0.000232, 0.001286] | 0.0080 | 0.0148 | 0.3778 |
| F2 | M1_vs_L0 | brier | 0.000014 | [-0.000051, 0.000077] | [-0.000052, 0.000075] | 0.6457 | 0.7631 | 1.0000 |
| F2 | M1_vs_L0 | logloss | 0.000042 | [-0.000102, 0.000184] | [-0.000108, 0.000196] | 0.5927 | 0.7269 | 0.8506 |
| F2 | M1_vs_market | brier | 0.000030 | [-0.000103, 0.000170] | [-0.000102, 0.000168] | 0.6977 | 0.8092 | 1.0000 |
| F2 | M1_vs_market | logloss | -0.000019 | [-0.000337, 0.000289] | [-0.000317, 0.000272] | 0.9405 | 0.9405 | 0.0650 |
| F2 | M1_vs_zero | logw | 0.000095 | [0.000012, 0.000176] | [0.000006, 0.000181] | 0.0340 | 0.0526 | 0.0780 |
| F2 | M1_vs_L0 | logw | 0.000077 | [-0.000020, 0.000181] | [-0.000027, 0.000175] | 0.1559 | 0.2111 | 0.3768 |
| F2 | M2_vs_L0 | brier | 0.006415 | [0.005665, 0.007167] | [0.005663, 0.007171] | 0.0010 | 0.0025 | 0.0650 |
| F2 | M2_vs_L0 | logloss | 0.014948 | [0.013155, 0.016911] | [0.013130, 0.016697] | 0.0010 | 0.0025 | 0.0650 |
| F2 | M2_vs_market | brier | 0.006431 | [0.005742, 0.007167] | [0.005682, 0.007142] | 0.0010 | 0.0025 | 0.0650 |
| F2 | M2_vs_market | logloss | 0.014887 | [0.013290, 0.016531] | [0.013231, 0.016693] | 0.0010 | 0.0025 | 0.0650 |
| F2 | M2_vs_zero | logw | -0.001903 | [-0.002329, -0.001494] | [-0.002264, -0.001542] | 0.0010 | 0.0025 | 0.0650 |
| F2 | M2_vs_L0 | logw | -0.001920 | [-0.002401, -0.001450] | [-0.002340, -0.001510] | 0.0010 | 0.0025 | 0.0650 |
| F2 | L0_vs_market | brier | 0.000016 | [-0.000143, 0.000164] | [-0.000138, 0.000172] | 0.8266 | 0.8466 | 0.0650 |
| F2 | L0_vs_market | logloss | -0.000061 | [-0.000418, 0.000309] | [-0.000407, 0.000289] | 0.7376 | 0.8218 | 1.0000 |
| F3 | M1_vs_L0 | brier | -0.000087 | [-0.000270, 0.000088] | [-0.000233, 0.000073] | 0.3668 | 0.4675 | 1.0000 |
| F3 | M1_vs_L0 | logloss | -0.000566 | [-0.001209, 0.000023] | [-0.001105, -0.000013] | 0.0620 | 0.0895 | 0.0780 |
| F3 | M1_vs_market | brier | 0.000373 | [0.000131, 0.000645] | [0.000147, 0.000607] | 0.0030 | 0.0065 | 1.0000 |
| F3 | M1_vs_market | logloss | 0.001156 | [0.000330, 0.002033] | [0.000367, 0.001938] | 0.0080 | 0.0148 | 0.0650 |
| F3 | M1_vs_zero | logw | -0.000463 | [-0.000658, -0.000260] | [-0.000635, -0.000301] | 0.0010 | 0.0025 | 1.0000 |
| F3 | M1_vs_L0 | logw | 0.000368 | [0.000061, 0.000692] | [0.000105, 0.000589] | 0.0140 | 0.0233 | 0.0650 |
| F3 | M2_vs_L0 | brier | 0.023992 | [0.021815, 0.026065] | [0.022129, 0.025835] | 0.0010 | 0.0025 | 1.0000 |
| F3 | M2_vs_L0 | logloss | 0.072407 | [0.065973, 0.078479] | [0.067247, 0.077851] | 0.0010 | 0.0025 | 0.2559 |
| F3 | M2_vs_market | brier | 0.024452 | [0.022331, 0.026520] | [0.022734, 0.026297] | 0.0010 | 0.0025 | 0.1979 |
| F3 | M2_vs_market | logloss | 0.074129 | [0.067329, 0.080721] | [0.068622, 0.079589] | 0.0010 | 0.0025 | 0.8156 |
| F3 | M2_vs_zero | logw | -0.008054 | [-0.009406, -0.006662] | [-0.009035, -0.006979] | 0.0010 | 0.0025 | 0.0650 |
| F3 | M2_vs_L0 | logw | -0.007223 | [-0.008516, -0.005950] | [-0.008122, -0.006289] | 0.0010 | 0.0025 | 1.0000 |
| F3 | L0_vs_market | brier | 0.000460 | [0.000176, 0.000754] | [0.000190, 0.000733] | 0.0040 | 0.0081 | 0.1079 |
| F3 | L0_vs_market | logloss | 0.001722 | [0.000651, 0.002864] | [0.000689, 0.002797] | 0.0020 | 0.0045 | 1.0000 |
| F3 | M1_vs_L0_ROI | roi_post_fee | -0.014555 | [-0.043849, 0.014287] | [-0.039730, 0.006912] | 0.3158 | 0.4190 | 0.3898 |
| F3 | M2_vs_L0_ROI | roi_post_fee | -0.023293 | [-0.039678, -0.007030] | [-0.034401, -0.010160] | 0.0090 | 0.0162 | 0.0650 |

## 5. F3 Real-Ask Taker ROI (fee-adjusted, calibrated probabilities)
- M1: trades=2064, dates=18, games=706, ROI=-0.045341, CI_gid=[-0.076600, -0.016651], CI_date=[-0.072387, -0.020586], p_gid=0.0040, p_date=0.0010.
- M2: trades=21194, dates=18, games=848, ROI=-0.054079, CI_gid=[-0.069826, -0.037705], CI_date=[-0.065656, -0.042413], p_gid=0.0010, p_date=0.0010.
- L0: trades=5359, dates=18, games=788, ROI=-0.030787, CI_gid=[-0.048290, -0.012343], CI_date=[-0.047618, -0.015198], p_gid=0.0020, p_date=0.0010.
- Market/Kalshi mid benchmark: 0 trades by construction (mid vs ask edge < 0 after fee), E[log W]=0, ROI=0 baseline.
- Maker diagnostic: {'maker_claim_made': False, 'shadow_sim_path': '/workspace/master-betting/research/freebuff_runs/fbq404_work/shadow_sim.parquet', 'shadow_sim_rows': 9989, 'shadow_sim_et_dates': 10, 'maker_claim_allowed_15_dates': False, 'note': 'diagnostic only; no maker-priced ROI/EDGE claim made; shadow_sim <15 ET dates'}. No maker-priced ROI or EDGE claim is made.

## 6. Creative Candidate Variables (PBP/box-derived, NBA chronological OOS)
Candidates: prior P(minutes<24), prior stat CV, prior team blowout rate (strictly prior games; historical from fs_nba_base prior columns, F3 from causal rolling nba_box_2026 by ET slate_date).

| Fold | Candidate | Coef | CoverTrain | CoverTest | dBrier | CI_gid_Brier | p_Brier | dLogLoss | p_LL |
|---|---|---|---|---|---|---|---|---|---|
| F1 | c_prior_min_lt24 | -0.0096 | 0.925 | 0.997 | -0.000039 | [-0.000069, -0.000010] | 0.0130 | -0.000081 | 0.0150 |
| F1 | c_prior_stat_cv | -0.0329 | 0.924 | 0.997 | -0.000012 | [-0.000084, 0.000060] | 0.7586 | -0.000017 | 0.8336 |
| F1 | c_team_blowout_prior | 0.0001 | 1.000 | 1.000 | -0.000000 | [-0.000001, -0.000000] | 0.0520 | -0.000001 | 0.0370 |
| F2 | c_prior_min_lt24 | -0.0289 | 0.961 | 0.996 | 0.000012 | [-0.000077, 0.000101] | 0.8246 | 0.000027 | 0.7996 |
| F2 | c_prior_stat_cv | -0.0284 | 0.961 | 0.996 | -0.000021 | [-0.000078, 0.000039] | 0.4918 | -0.000037 | 0.6167 |
| F2 | c_team_blowout_prior | 0.0106 | 1.000 | 1.000 | -0.000007 | [-0.000043, 0.000030] | 0.7096 | -0.000014 | 0.7466 |
| F3 | c_prior_min_lt24 | -0.0228 | 0.972 | 0.995 | 0.000490 | [0.000416, 0.000565] | 0.0010 | 0.001517 | 0.0010 |
| F3 | c_prior_stat_cv | -0.0279 | 0.972 | 0.989 | -0.001329 | [-0.001495, -0.001180] | 0.0010 | -0.004769 | 0.0010 |
| F3 | c_team_blowout_prior | 0.0104 | 1.000 | 1.000 | -0.000871 | [-0.000976, -0.000766] | 0.0010 | -0.002769 | 0.0010 |
- Global multiplicity across 65 formal tests: BH<=0.05=41, Holm<=0.05=0.

## 7. Promotion Gate, Counterargument & Verdict
- **Promotion bar:** EDGE requires M1 or M2 to clear all four F3 checks with 95% gid+date clustered CIs > 0 and global BH q<=0.05: (1) post-fee E[log W] > 0 vs Kalshi no-bet baseline; (2) post-fee E[log W] > L0 log-loss GBDT; (3) real-ask taker ROI > 0; (4) real-ask taker ROI > L0, plus the >=15 ET-date F3 coverage gate.
- **Strongest counterargument tested head-on:** the market already prices fee-cliff tail risk; a Kelly/focal objective can only distort calibration and increase turnover into negative-edge trades. The gate therefore requires post-hoc calibration, beats both log-loss GBDT AND the Kalshi market on realized E[log W] and real-ask ROI, not just in-sample training loss.
- M1 promotion checks: {'f3_logw_vs_zero': False, 'f3_logw_vs_L0': True, 'f3_roi_positive': False, 'f3_roi_vs_L0': False} -> pass=False.
- M2 promotion checks: {'f3_logw_vs_zero': False, 'f3_logw_vs_L0': False, 'f3_roi_positive': False, 'f3_roi_vs_L0': False} -> pass=False.
- M1 deployable-fix checks: {'brier_vs_L0': False, 'logloss_vs_L0': False, 'brier_vs_market': False, 'logloss_vs_market': False} -> pass=False.
- M2 deployable-fix checks: {'brier_vs_L0': False, 'logloss_vs_L0': False, 'brier_vs_market': False, 'logloss_vs_market': False} -> pass=False.
- **Gate result:** verdict=NO EDGE, coverage_gate=True, edge_arms=[], BH<=0.05=41, Holm<=0.05=0.

## 8. Verification, Disk Hygiene & Artifacts
- `frozen_evaluator.py`: ran=True, rc=0 (verification-only discard proxy).
- `blind_recompute.py`: ran=True, rc=0, parsed={"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/_fbq722_tmp_preds.csv", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.0029165036744271955, "preds_sha256": "f8f7dc3b91b43d4512541cf7b55a98fb05e68a96af2687c5009f2c0d5ffa5434", "claimed": "/workspace/master-betting/research/freebuff_runs/_fbq722_tmp_claim.json", "tol": 0.01, "n_recomputed": 28514, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-.
- Disk hygiene: {'action': 'deleted_non_winners_per_disk_hygiene', 'verdict': 'NO EDGE', 'plain_csv_exists': False}.
- Artifacts: `research/freebuff_runs/fbq722_fbq696_c3_differentiable_fee_adjusted_kelly_and_asymmetric_tail_miss_objective.py`, `.json`, `.md`; MASTER_FINDINGS.md 5-line append.
- Read-only inputs only; no SQLite writes, no live wiring, no bets/API/secrets, no git commit/push.
