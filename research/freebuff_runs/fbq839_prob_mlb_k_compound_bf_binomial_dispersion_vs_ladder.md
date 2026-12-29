# FBQ-839: MLB pitcher strikeout compound BF x beta-binomial dispersion vs Kalshi ladder tail shape

Research only. Read-only derived parquets; no bets/orders/API calls; no secrets; no live wiring; no git push. All new files are in `research/freebuff_runs/`. Intermediate dumps deleted after evaluation.
Generated: 2026-12-27T13:50:28.451344+00:00

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 0. Strongest counterargument first

- **The market may already encode the K-count shape**, and parametric families can fit the tail worse than the empirical survival curve. Early hooks from injury or a blowout are hard to predict pregame. The parent FBQ-833 found Kalshi-mid Brier (0.1059) beat both NB2 model variants on the 2026 high-alt panel, so any compound-model tail gain must beat the real mid out of sample after the exact taker fee, not just beat another parametric model.
- Only one Kalshi MLB season (2026, 184 ET dates) exists locally. There is no local real-vig MLB book baseline (`B1_market_close` is INCONCLUSIVE; 0 MLB rows in `fs_parlay_legs.parquet`, `data/odds_hist.db`, `odds_api_historical`, Dec-2026 `quote_time_log`, `results.jsonl`). This caps any verdict at DEPLOYABLE FIX / 2027 forward shadow; EDGE is never claimed.
- High-alt K rungs have thin liquidity, wide relative spread and the exact ceil taker fee `ceil(7 * p * (1 - p)) / 100`. Non-maker-ROI claim: no maker claim is made.

## 1. Data & fixed split audit

- Outcome panel: starter-games 2023-2026; rows 19,171 (from FBQ-529 derived `box_starters_*`, `games_*`, `sc_agg/*`). ET `slate_date` converted from UTC `game_utc` to America/New_York.
- 2026 Kalshi K ladder (`kalshi_k_quotes.parquet`): raw=31,676, unmatched=366, result-vs-box inconsistent=0, valid before spread filter=31,310, after spread<=0.05 & BF>=1=28,604, games=2379, ET dates=184 (2026-03-25..2026-09-27).
- Scored 2026 month blocks (Apr-May burn-in): rows={"2026-06": 5010, "2026-07": 4753, "2026-08": 5472, "2026-09": 4180}, ET dates={"2026-06": 30, "2026-07": 28, "2026-08": 31, "2026-09": 27}; monthly fits={"2026-06": 0, "2026-07": 0, "2026-08": 0, "2026-09": 0} game_pk overlap (must be 0).
- Rung families (spread<=0.05, scored months): {"high_alt": 6939, "alt_below": 6918, "normal_line": 2797, "alt_plus1": 2761}.
- CoS-064 Guardrail 1: `translated_main_fair` rows used=0; all ROI uses real Kalshi asks (`yes_ask_pre`; NO ask = `1 - yes_bid_pre`), spread<=0.05, exact ceil fee, DNP excluded.
- CoS-064 Guardrail 2: ET `slate_date` from UTC conversion; Dec-2026 `quote_time_log` + `results.jsonl` MLB legs=0 (offseason), so the Dec-2026 MLB forward check is INCONCLUSIVE by construction; the 2026 KXMLBKS panel (184 ET dates) is the real local panel.
- CoS-064 Guardrail 3: no maker-ROI claim (no MLB shadow quotes; maker simulation not applicable).

## 2. Distribution fits on F1/F2/F3 outcomes (RPS, log-score, high rungs, PIT)

| Fold | Model | RPS | LogScore | Brier r>=7 pooled | Brier r7 | Brier r8 | Brier r9 | Brier r10 | PIT hist |
|---|---|---|---|---|---|---|---|---|---|
| F1 (test 2024) | EmpiricalPrior | 1.3919 | 2.3102 | 0.1045 | 0.1841 | 0.1247 | 0.0723 | 0.0369 | [460, 475, 463, 515, 481, 454, 505, 505, 517, 414] |
| F1 | Poisson | 1.2713 | 2.2225 | 0.0965 | 0.1663 | 0.1146 | 0.0687 | 0.0364 | [554, 452, 438, 482, 434, 440, 484, 480, 513, 512] |
| F1 | NB2 | 1.2719 | 2.2223 | 0.0966 | 0.1660 | 0.1145 | 0.0689 | 0.0368 | [505, 449, 460, 464, 452, 466, 526, 476, 519, 472] |
| F1 | CMP | 1.2699 | 2.2193 | 0.0965 | 0.1658 | 0.1145 | 0.0689 | 0.0368 | [467, 467, 442, 485, 494, 466, 513, 496, 521, 438] |
| F1 | Compound | 1.3177 | 2.2537 | 0.1002 | 0.1743 | 0.1193 | 0.0705 | 0.0367 | [525, 543, 502, 470, 496, 455, 464, 471, 460, 403] |
| F2 (test 2025) | EmpiricalPrior | 1.3841 | 2.3004 | 0.1025 | 0.1779 | 0.1224 | 0.0712 | 0.0384 | [460, 512, 470, 514, 499, 518, 462, 462, 458, 444] |
| F2 | Poisson | 1.2572 | 2.2113 | 0.0928 | 0.1582 | 0.1107 | 0.0661 | 0.0361 | [526, 457, 414, 436, 435, 499, 491, 489, 511, 541] |
| F2 | NB2 | 1.2574 | 2.2105 | 0.0927 | 0.1581 | 0.1106 | 0.0660 | 0.0361 | [485, 441, 435, 418, 480, 509, 498, 506, 528, 499] |
| F2 | CMP | 1.2568 | 2.2091 | 0.0926 | 0.1580 | 0.1105 | 0.0659 | 0.0361 | [459, 472, 411, 434, 481, 531, 515, 503, 506, 487] |
| F2 | Compound | 1.3059 | 2.2449 | 0.0974 | 0.1674 | 0.1156 | 0.0690 | 0.0376 | [513, 573, 509, 500, 502, 512, 453, 423, 402, 412] |
| F3 (test 2026) | EmpiricalPrior | 1.3959 | 2.3049 | 0.1000 | 0.1758 | 0.1147 | 0.0729 | 0.0367 | [542, 478, 516, 497, 503, 447, 450, 481, 440, 447] |
| F3 | Poisson | 1.2349 | 2.1896 | 0.0894 | 0.1540 | 0.1025 | 0.0667 | 0.0344 | [582, 458, 516, 440, 477, 430, 489, 450, 493, 466] |
| F3 | NB2 | 1.2347 | 2.1892 | 0.0894 | 0.1541 | 0.1026 | 0.0667 | 0.0344 | [542, 473, 491, 452, 484, 475, 490, 478, 465, 451] |
| F3 | CMP | 1.2335 | 2.1873 | 0.0895 | 0.1540 | 0.1026 | 0.0667 | 0.0345 | [495, 475, 502, 493, 485, 477, 508, 476, 471, 419] |
| F3 | Compound | 1.2978 | 2.2351 | 0.0947 | 0.1635 | 0.1090 | 0.0702 | 0.0362 | [556, 557, 531, 505, 513, 440, 434, 447, 423, 395] |

- Fit details (F3 models): {"Poisson": {"nll": -41377.62056693123}, "NB2": {"alpha": 0.014628696399884743, "nll": 31865.635492694288}, "CMP": {"nu": 0.8860982617096538, "nll": 31838.457905300347}, "Compound": {"alpha0": 22.927121276414542, "beta0": 81.40949609256226, "rho": 0.009223533048306524, "mu_k": 0.21974184954966383, "nll": 30532.649556716133}}
- F3 fitted params for the 2026 monthly walk-forward are reported per month in section 3.
- RPS is the ranked probability score over the full K count support 0..40; log-score is `-log pmf(y_k)`; high-rung Brier is the survival `P(K >= r)` vs `I(y_k >= r)`; PIT is randomized (10 bins, fixed seed).

## 3. 2026 ladder: monthly walk-forward vs Kalshi mid

### all_ladder (n=19,415)

| Family | Brier | LogLoss | mean_pred | realized | mean_mid | ladder event Brier |
|---|---|---|---|---|---|---|
| Poisson | 0.1663 | 0.5070 | 0.4378 | 0.4433 | 0.4412 | 0.1678 |
| NB2 | 0.1663 | 0.5064 | 0.4368 | 0.4433 | 0.4412 | 0.1677 |
| CMP | 0.1662 | 0.5059 | 0.4372 | 0.4433 | 0.4412 | 0.1676 |
| Compound | 0.1713 | 0.5196 | 0.4625 | 0.4433 | 0.4412 | 0.1730 |

### high_alt (n=6,939)

| Family | Brier | LogLoss | mean_pred | realized | mean_mid | ladder event Brier |
|---|---|---|---|---|---|---|
| Poisson | 0.1101 | 0.3761 | 0.1291 | 0.1257 | 0.1203 | 0.1082 |
| NB2 | 0.1101 | 0.3754 | 0.1346 | 0.1257 | 0.1203 | 0.1082 |
| CMP | 0.1101 | 0.3752 | 0.1384 | 0.1257 | 0.1203 | 0.1083 |
| Compound | 0.1155 | 0.3921 | 0.1661 | 0.1257 | 0.1203 | 0.1143 |

- Full-count RPS / log-score on scored 2026 months (Compound): {"n_starters": 3046, "rps": 1.2837807252424553, "logscore": 2.222757731257616, "months": {"2026-06": 786, "2026-07": 722, "2026-08": 824, "2026-09": 714}}
- Monthly walk-forward fits: {"2026-06": {"n_train": 16125, "n_test": 786, "gid_overlap": 0, "models": {"Poisson": {"nll": -46234.181347975995}, "NB2": {"alpha": 0.013598746650547668, "nll": 35702.18738693811}, "CMP": {"nu": 0.8904623607190446, "nll": 35673.24826778856}, "Compound": {"alpha0": 23.71148776251263, "beta0": 84.23521378284643, "rho": 0.009261129264608682, "nll": 34242.360895766265}}}, "2026-07": {"n_train": 16911, "n_test": 722, "gid_overlap": 0, "models": {"Poisson": {"nll": -48448.02408419371}, "NB2": {"alpha": 0.013215257640653014, "nll": 37419.59782436397}, "CMP": {"nu": 0.8915322367542616, "nll": 37389.30571012629}, "Compound": {"alpha0": 23.968202563446084, "beta0": 85.13765739531785, "rho": 0.009285144165319639, "nll": 35904.86289939913}}}, "2026-08": {"n_train": 17633, "n_test": 824, "gid_overlap": 0, "models": {"Poisson": {"nll": -50469.730005580335}, "NB2": {"alpha": 0.013221772413115776, "nll": 39009.51032175881}, "CMP": {"nu": 0.8911622895196272, "nll": 38977.664725564784}, "Compound": {"alpha0": 23.991348592437063, "beta0": 85.15801153818751, "rho": 0.009353366921425207, "nll": 37438.5858184157}}}, "2026-09": {"n_train": 18457, "n_test": 714, "gid_overlap": 0, "models": {"Poisson": {"nll": -52605.008293774095}, "NB2": {"alpha": 0.012765684017008117, "nll": 40790.73120395947}, "CMP": {"nu": 0.8938616122509551, "nll": 40758.772107176424}, "Compound": {"alpha0": 24.137501392001656, "beta0": 85.833972825945, "rho": 0.009302509975403772, "nll": 39161.47710495616}}}}

## 4. Shape-divergence cells, fee-adjusted ROI, and placebos

Shape divergence (per pitcher-game) = mean over high-alt rungs of `(p_model - mid)` minus the normal-line `(p_model - mid)`: a positive value means the model's tail is heavier than the market relative to the body (dispersion/shape disagreement, not mean).

| Cell | Side | n | games | ET dates | hit | mean price | ROI post fee | stake $ | P&L $ | placebo ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| all_ladder | yes | 19415 | 1507 | 116 | 0.4433 | 0.4491 | -4.63% | 9023.46 | -417.46 | n/a |
| all_ladder | no | 19415 | 1507 | 116 | 0.5567 | 0.5668 | -4.41% | 11307.82 | -498.82 | n/a |
| high_alt | yes | 6939 | 1505 | 116 | 0.1257 | 0.1283 | -10.71% | 976.56 | -104.56 | -2.97% |
| high_alt | no | 6939 | 1505 | 116 | 0.8743 | 0.8877 | -2.81% | 6242.21 | -175.21 | -6.11% |
| normal_line | yes | 2797 | 1507 | 116 | 0.4934 | 0.5031 | -5.68% | 1463.07 | -83.07 | -4.06% |
| normal_line | no | 2797 | 1507 | 116 | 0.5066 | 0.5094 | -4.31% | 1480.77 | -63.77 | -6.17% |
| shape_heavy_tail | yes | 3496 | 1049 | 116 | 0.1410 | 0.1363 | -5.50% | 521.70 | -28.70 | -9.20% |
| shape_heavy_tail | no | 3496 | 1049 | 116 | 0.8590 | 0.8794 | -3.67% | 3117.47 | -114.47 | -3.01% |
| shape_light_tail | yes | 1073 | 417 | 114 | 0.1025 | 0.1077 | -13.66% | 127.40 | -17.40 | -15.57% |
| shape_light_tail | no | 1073 | 417 | 114 | 0.8975 | 0.9088 | -2.37% | 986.41 | -23.41 | -2.12% |
| shape_sign_pos | yes | 4733 | 1273 | 116 | 0.1344 | 0.1347 | -8.91% | 698.22 | -62.22 | -8.48% |
| shape_sign_pos | no | 4733 | 1273 | 116 | 0.8656 | 0.8811 | -3.11% | 4228.50 | -131.50 | -3.20% |
| shape_sign_neg | yes | 2206 | 757 | 116 | 0.1070 | 0.1146 | -15.21% | 278.34 | -42.34 | -13.83% |
| shape_sign_neg | no | 2206 | 757 | 116 | 0.8930 | 0.9018 | -2.17% | 2013.71 | -43.71 | -2.32% |
| model_edge_hi_yes | yes | 4062 | 1243 | 116 | 0.1201 | 0.1260 | -13.10% | 561.57 | -73.57 | -5.90% |
| model_edge_hi_no | no | 1148 | 553 | 114 | 0.8267 | 0.8575 | -5.07% | 999.66 | -50.66 | -4.09% |

- ROI cells passing (roi>0, date & game clustered CI low>0, BH q<=0.05, Holm<=0.05, n>=50): NONE.

## 5. Feature discovery sweep (strict walk-forward, own BH/Holm)

New strictly-prior candidate variables built from local box/Statcast/games tables: `extra_early_hook_rate` (prior share of starts with BF<=15, shrunk), `extra_k_overdisp` (prior within-pitcher K dispersion beyond binomial), `extra_bf_cv` (prior coefficient of variation of batters faced), `extra_early_hook_l10` (last-10-start early-hook rate). Each added to NB2 base feature set; gains vs base NB2 tested per fold.

| Candidate | Fold | RPS gain | p | LogScore gain | p | pass@0.05 |
|---|---|---|---|---|---|---|
| extra_early_hook_rate | F1 | -0.0137 | 0.9860 | -0.0094 | 0.9810 | no |
| extra_early_hook_rate | F2 | 0.0010 | 0.3758 | 0.0002 | 0.4538 | no |
| extra_early_hook_rate | F3 | -0.0003 | 0.5452 | 0.0002 | 0.4428 | no |
| extra_k_overdisp | F1 | 0.0020 | 0.0005 | 0.0017 | 0.0005 | yes |
| extra_k_overdisp | F2 | 0.0009 | 0.0670 | 0.0005 | 0.1384 | no |
| extra_k_overdisp | F3 | 0.0012 | 0.0105 | 0.0008 | 0.0140 | yes |
| extra_bf_cv | F1 | 0.0086 | 0.0140 | 0.0063 | 0.0145 | yes |
| extra_bf_cv | F2 | 0.0003 | 0.4413 | 0.0004 | 0.4098 | no |
| extra_bf_cv | F3 | 0.0002 | 0.4568 | 0.0003 | 0.4128 | no |
| extra_early_hook_l10 | F1 | 0.0171 | 0.0005 | 0.0132 | 0.0005 | yes |
| extra_early_hook_l10 | F2 | -0.0016 | 0.7476 | -0.0011 | 0.7221 | no |
| extra_early_hook_l10 | F3 | 0.0038 | 0.0240 | 0.0040 | 0.0050 | yes |

- Sweep family multiplicity: {"n_tests": 24, "n_bh_0_05": 9, "n_holm_0_05": 4, "n_sig_gain": 10}.

## 6. Multiplicity & formal tests

- Formal test battery: {"n_tests": 154, "n_bh_0_05": 0, "n_holm_0_05": 0, "n_sig_gain": 2}.
- Compound vs Kalshi mid gain gates by subset/metric: {"high_alt_brier": false, "high_alt_logloss": false, "all_ladder_brier": false, "all_ladder_logloss": false}.

## 7. Gates & verdict

- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); B1_market_close=INCONCLUSIVE (no local real-vig MLB book prices).
- 2026 Kalshi only; best possible label DEPLOYABLE FIX pending 2027 forward shadow.
- Monthly per-block gate (>=50 bets and >=15 ET dates per scored month block): True.

## 8. 2027 forward-shadow plan

- Capture KXMLBKS pre-tip 24h/6h/1h quotes per rung on every 2027 MLB slate with ET slate_date and settled box-score K, plus a real-vig consensus book ladder (to satisfy B1_market_close).
- Freeze the compound model fitted on 2023-2026 (BF mixture + EB pitcher k_rate + rho) and run the same monthly walk-forward and shape-divergence cells forward with the same fee, spread, placebo, and cluster-bootstrap gates. Promote only if both dual baselines and ROI cells pass BH/Holm with >=50 bets and >=15 ET dates in each month block.

## 9. Artifacts & hygiene

- `fbq839_prob_mlb_k_compound_bf_binomial_dispersion_vs_ladder.py`, `fbq839_prob_mlb_k_compound_bf_binomial_dispersion_vs_ladder.json`, `fbq839_prob_mlb_k_compound_bf_binomial_dispersion_vs_ladder.md`; MASTER_FINDINGS.md 5-line summary appended.
- OOS prediction dump kept only if EDGE/DEPLOYABLE FIX; verdict=NO EDGE -> summary dump deleted / temp work dir deleted.
- Frozen evaluator: {"variants": {"Compound": {"metrics": {"harness_version": "frozen_evaluator/1.0.1", "n": 6939, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "fee_type": "fee_type", "fee_series": "fee_series", "split": "split", "group": "gid"}, "hit_rate": 0.12566652255368208, "hit_rate_wilson95": [0.11807388488779261, 0.1336733959895646], "prob_source": "p_model", "n_prob": 6939, "brier": 0.11554615752074694, "log_loss": 0.3921072239735922, "ece_10bin": 0.05348067932158567, "calibration_bins": [{"bin": "[0.0,0.1)", "n": 2053, "mean_pred": 0.06522, "hit_rate": 0.087189}, {"bin": "[0.1,0.2)", "n": 2703, "mean_pred": 0.147373, "hit_rate": 0.122087}, {"bin": "[0.2,0.3)", "n": 1480, "mean_pred": 0.244819, "hit_rate": 0.168919}, {"bin": "[0.3,0.4)", "n": 53
- Blind recompute: {"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/fbq839_work/tmp_preds_fbq839.csv", "label_sanity": "OK", "label_sanity_code": null, "label_check": {"label_sanity": "OK", "label_sanity_code": null, "promotion": null, "n": 6939, "checked": true, "corr": 0.17842680172605704, "brier": 0.10640902867848395, "brier_inverse": 0.6894094610174377, "std_p_mkt": 0.061041171729613104, "diagnostic": "label sanity OK: n=6939, corr(p_mkt, y)=0.178427, brier(p_mkt, y)=0.106409, brier(1 - p_mkt, y)=0.689409", "groups": []}, "reproduction_ok": true, "promotion_edge": "FA
- No existing git-tracked report overwritten; no bets/APIs/secrets/live wiring/SQLite writes/recorder changes; no git commit or push.
