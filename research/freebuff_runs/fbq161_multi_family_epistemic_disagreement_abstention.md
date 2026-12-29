# FBQ-161: Cross-family epistemic disagreement as an abstention filter

**Study:** FBQ-161 | **Pillar:** models_features | **Parent studies:** FBQ-123, FBQ-141, FBQ-040 | **Date:** 2026-12-21 | **Verdict:** DEPLOYABLE FIX

## 1. Hypothesis

Cross-family epistemic disagreement `sigma_ens = std(LGB, XGB, CatBoost, residual-MLP)` can act as a better abstention filter than FBQ-123's narrow single-model Venn-Abers intervals. We test whether the ensemble mean `p_ens` beats the best single family on OOS Brier/log-loss and whether abstaining when `p_ens - k*sigma_ens <= ask + fee` (k in {0, 0.5, 1.0, 2.0}) or when `sigma_ens` exceeds the train median improves post-fee ROI.

## 2. Data

- **NBA:** 73943 rows, 1297 games, 476 dates (2023-10-24 to 2026-04-12); seasons {'2023-24': 24712, '2024-25': 25256, '2025-26': 23975}; hit rate 0.4769; mean market p 0.4940; 53 leak-free features. Historical asks are sportsbook/consensus implied-probability PROXIES.
- **NFL:** 41038 rows, 561 games, 145 dates (2023-09-07 to 2026-01-04); seasons {'2023': 12629, '2024': 13825, '2025': 14584}; hit rate 0.4796; mean market p 0.4872; 87 leak-free features. Historical asks are sportsbook/consensus implied-probability PROXIES.
- Excluded dates 2026-11-28 and 2026-11-29 from all fitting and evaluation.
- NBA leakage exclusion: no `starter_pf`, no same-game actuals (`actual`, `pts`, `reb`, `ast`, `tpm`, `over`, `pf_actual`, `min_actual`, `margin_actual`, `t_blowout_game`, `t_garbage_game`, `hit_yes_k`, `hit_no_k`). NFL leakage exclusion: only strictly lagged (`*_last`, `*_ewm5`, `*_ewm10`, `*_ma3`, `*_prior`) and pregame context columns; no same-game snap/target/route/air-yard columns or actuals.

## 3. Folds

Strict season-by-season walk-forward, zero gid overlap, earliest 70% of train dates for fitting and latest 30% for the single intercept-only calibrator. Hyperparameters and thresholds are fixed before test-season scoring.

- **NBA F1:** train ['2023-24'] -> test 2024-25; n_train=24712, n_fit=16933, n_cal=7779, n_test=25256; cut=2024-02-27; best cal family=mlp; train median sigma=0.0399; test mean sigma=0.0471; shared gids=0.
- **NBA F2:** train ['2023-24', '2024-25'] -> test 2025-26; n_train=49968, n_fit=34699, n_cal=15269, n_test=23975; cut=2025-01-03; best cal family=cat; train median sigma=0.0309; test mean sigma=0.0363; shared gids=0.
- **NFL F1:** train ['2023'] -> test 2024; n_train=12629, n_fit=10174, n_cal=2455, n_test=13825; cut=2023-12-07; best cal family=cat; train median sigma=0.1189; test mean sigma=0.1245; shared gids=0.
- **NFL F2:** train ['2023', '2024'] -> test 2025; n_train=26454, n_fit=18971, n_cal=7483, n_test=14584; cut=2024-10-28; best cal family=cat; train median sigma=0.1266; test mean sigma=0.1276; shared gids=0.

## 4. Results

### NBA

**Probability metrics on the over event (Brier / log-loss; ensemble delta positive = ensemble better):**

| Slice | n | Market Brier | Ensemble Brier | Ensemble log-loss | vs best single dBrier (gid CI, date CI) | vs best single dLogLoss (gid CI, date CI) |
|---|---|---|---|---|---|---|
| F1 | 25256 | 0.2448 | 0.2473 | 0.6878 | 0.00686 [0.00441, 0.00912], [0.00480, 0.00905] | 0.05706 [0.03690, 0.07705], [0.03941, 0.07666] |
| F2 | 23975 | 0.2454 | 0.2466 | 0.6864 | -0.00044 [-0.00084, -0.00005], [-0.00086, -0.00004] | -0.00095 [-0.00177, -0.00016], [-0.00182, -0.00012] |
| pooled | 49231 | 0.2451 | 0.2470 | 0.6871 | 0.00330 [0.00212, 0.00455], [0.00217, 0.00452] | 0.02881 [0.01927, 0.04014], [0.01954, 0.04017] |

**ROI rules (post-fee, proxy asks; pooled and per season):**

| Slice | Rule | n | Hit | Mean ask | ROI | gid 95% CI | date 95% CI | delta vs k0 gid CI | delta vs k0 date CI |
|---|---|---|---|---|---|---|---|---|---|
| F1 | R_ens_k00 | 13270 | 0.5142 | 0.5182 | -0.0447 | [-0.0613, -0.0277] | [-0.0614, -0.0272] | [NA, NA] | [NA, NA] |
| F1 | R_ens_k05 | 8008 | 0.5196 | 0.5186 | -0.0354 | [-0.0564, -0.0131] | [-0.0566, -0.0117] | [-0.0038, 0.0214] | [-0.0036, 0.0217] |
| F1 | R_ens_k10 | 4170 | 0.5218 | 0.5184 | -0.0309 | [-0.0575, -0.0020] | [-0.0623, 0.0005] | [-0.0097, 0.0355] | [-0.0114, 0.0391] |
| F1 | R_ens_k20 | 1188 | 0.5286 | 0.5192 | -0.0196 | [-0.0694, 0.0338] | [-0.0799, 0.0375] | [-0.0240, 0.0716] | [-0.0312, 0.0760] |
| F1 | R_lowdis | 5484 | 0.5243 | 0.5233 | -0.0350 | [-0.0564, -0.0125] | [-0.0578, -0.0099] | [-0.0081, 0.0281] | [-0.0094, 0.0301] |
| F2 | R_ens_k00 | 9687 | 0.5209 | 0.5223 | -0.0394 | [-0.0590, -0.0210] | [-0.0584, -0.0201] | [NA, NA] | [NA, NA] |
| F2 | R_ens_k05 | 5564 | 0.5313 | 0.5231 | -0.0218 | [-0.0464, 0.0043] | [-0.0476, 0.0064] | [0.0016, 0.0331] | [0.0031, 0.0344] |
| F2 | R_ens_k10 | 2951 | 0.5432 | 0.5241 | -0.0016 | [-0.0347, 0.0330] | [-0.0365, 0.0337] | [0.0119, 0.0640] | [0.0145, 0.0636] |
| F2 | R_ens_k20 | 878 | 0.5364 | 0.5242 | -0.0143 | [-0.0724, 0.0492] | [-0.0733, 0.0506] | [-0.0326, 0.0815] | [-0.0290, 0.0840] |
| F2 | R_lowdis | 3794 | 0.5213 | 0.5255 | -0.0443 | [-0.0733, -0.0145] | [-0.0716, -0.0174] | [-0.0274, 0.0192] | [-0.0272, 0.0173] |
| pooled | R_ens_k00 | 22957 | 0.5170 | 0.5199 | -0.0425 | [-0.0545, -0.0292] | [-0.0550, -0.0291] | [NA, NA] | [NA, NA] |
| pooled | R_ens_k05 | 13572 | 0.5244 | 0.5205 | -0.0298 | [-0.0464, -0.0125] | [-0.0457, -0.0134] | [0.0028, 0.0223] | [0.0025, 0.0228] |
| pooled | R_ens_k10 | 7121 | 0.5307 | 0.5208 | -0.0187 | [-0.0425, 0.0038] | [-0.0413, 0.0039] | [0.0061, 0.0410] | [0.0066, 0.0405] |
| pooled | R_ens_k20 | 2066 | 0.5319 | 0.5213 | -0.0174 | [-0.0574, 0.0232] | [-0.0620, 0.0255] | [-0.0115, 0.0637] | [-0.0169, 0.0626] |
| pooled | R_lowdis | 9278 | 0.5231 | 0.5242 | -0.0388 | [-0.0577, -0.0199] | [-0.0578, -0.0201] | [-0.0111, 0.0170] | [-0.0105, 0.0172] |

**Single-family comparator rules (pooled):**

| Rule | n | Hit | ROI | gid 95% CI | date 95% CI |
|---|---|---|---|---|---|
| S_lgb | 32357 | 0.5147 | -0.0484 | [-0.0585, -0.0385] | [-0.0597, -0.0383] |
| S_xgb | 27711 | 0.5126 | -0.0511 | [-0.0613, -0.0388] | [-0.0629, -0.0400] |
| S_cat | 19086 | 0.5200 | -0.0329 | [-0.0463, -0.0186] | [-0.0463, -0.0187] |
| S_mlp | 25521 | 0.5140 | -0.0479 | [-0.0592, -0.0361] | [-0.0594, -0.0374] |
| S_best | 22699 | 0.5202 | -0.0370 | [-0.0494, -0.0243] | [-0.0494, -0.0255] |

### NFL

**Probability metrics on the over event (Brier / log-loss; ensemble delta positive = ensemble better):**

| Slice | n | Market Brier | Ensemble Brier | Ensemble log-loss | vs best single dBrier (gid CI, date CI) | vs best single dLogLoss (gid CI, date CI) |
|---|---|---|---|---|---|---|
| F1 | 13825 | 0.2413 | 0.2518 | 0.7004 | -0.00476 [-0.00797, -0.00150], [-0.00775, -0.00159] | -0.01186 [-0.01914, -0.00463], [-0.01885, -0.00465] |
| F2 | 14584 | 0.2477 | 0.2476 | 0.6892 | -0.00447 [-0.00740, -0.00141], [-0.00690, -0.00208] | -0.01051 [-0.01697, -0.00372], [-0.01605, -0.00509] |
| pooled | 28409 | 0.2446 | 0.2496 | 0.6946 | -0.00461 [-0.00674, -0.00250], [-0.00668, -0.00278] | -0.01116 [-0.01594, -0.00632], [-0.01576, -0.00682] |

**ROI rules (post-fee, proxy asks; pooled and per season):**

| Slice | Rule | n | Hit | Mean ask | ROI | gid 95% CI | date 95% CI | delta vs k0 gid CI | delta vs k0 date CI |
|---|---|---|---|---|---|---|---|---|---|
| F1 | R_ens_k00 | 10385 | 0.5380 | 0.5335 | -0.0279 | [-0.0621, 0.0025] | [-0.0641, 0.0069] | [NA, NA] | [NA, NA] |
| F1 | R_ens_k05 | 6763 | 0.5532 | 0.5351 | -0.0034 | [-0.0439, 0.0349] | [-0.0434, 0.0406] | [0.0047, 0.0455] | [0.0050, 0.0434] |
| F1 | R_ens_k10 | 4348 | 0.5757 | 0.5374 | 0.0329 | [-0.0159, 0.0839] | [-0.0135, 0.0843] | [0.0268, 0.0984] | [0.0250, 0.0962] |
| F1 | R_ens_k20 | 1814 | 0.6213 | 0.5427 | 0.1043 | [0.0247, 0.1825] | [0.0299, 0.1856] | [0.0619, 0.2060] | [0.0636, 0.2043] |
| F1 | R_lowdis | 5395 | 0.5648 | 0.5528 | -0.0138 | [-0.0550, 0.0252] | [-0.0501, 0.0240] | [-0.0087, 0.0381] | [-0.0069, 0.0352] |
| F2 | R_ens_k00 | 10818 | 0.5764 | 0.5328 | 0.0425 | [0.0088, 0.0779] | [0.0129, 0.0718] | [NA, NA] | [NA, NA] |
| F2 | R_ens_k05 | 6832 | 0.5940 | 0.5330 | 0.0741 | [0.0338, 0.1125] | [0.0341, 0.1122] | [0.0088, 0.0552] | [0.0086, 0.0531] |
| F2 | R_ens_k10 | 4108 | 0.6156 | 0.5331 | 0.1131 | [0.0567, 0.1656] | [0.0595, 0.1627] | [0.0298, 0.1077] | [0.0351, 0.1027] |
| F2 | R_ens_k20 | 1588 | 0.6637 | 0.5341 | 0.1979 | [0.1175, 0.2761] | [0.1103, 0.2700] | [0.0805, 0.2168] | [0.0836, 0.2145] |
| F2 | R_lowdis | 5615 | 0.5986 | 0.5372 | 0.0742 | [0.0311, 0.1147] | [0.0268, 0.1203] | [0.0024, 0.0571] | [-0.0014, 0.0632] |
| pooled | R_ens_k00 | 21203 | 0.5576 | 0.5332 | 0.0080 | [-0.0166, 0.0326] | [-0.0148, 0.0331] | [NA, NA] | [NA, NA] |
| pooled | R_ens_k05 | 13595 | 0.5737 | 0.5340 | 0.0355 | [0.0070, 0.0655] | [0.0059, 0.0666] | [0.0120, 0.0423] | [0.0130, 0.0413] |
| pooled | R_ens_k10 | 8456 | 0.5951 | 0.5353 | 0.0717 | [0.0360, 0.1089] | [0.0312, 0.1103] | [0.0387, 0.0895] | [0.0371, 0.0873] |
| pooled | R_ens_k20 | 3402 | 0.6411 | 0.5387 | 0.1476 | [0.0934, 0.2028] | [0.0871, 0.2109] | [0.0923, 0.1909] | [0.0892, 0.1912] |
| pooled | R_lowdis | 11010 | 0.5820 | 0.5449 | 0.0305 | [0.0005, 0.0602] | [-0.0027, 0.0654] | [0.0050, 0.0416] | [0.0033, 0.0452] |

**Single-family comparator rules (pooled):**

| Rule | n | Hit | ROI | gid 95% CI | date 95% CI |
|---|---|---|---|---|---|
| S_lgb | 22642 | 0.5508 | -0.0140 | [-0.0358, 0.0057] | [-0.0350, 0.0074] |
| S_xgb | 19943 | 0.5591 | 0.0191 | [-0.0070, 0.0431] | [-0.0050, 0.0451] |
| S_cat | 18395 | 0.5543 | 0.0127 | [-0.0113, 0.0376] | [-0.0152, 0.0382] |
| S_mlp | 26093 | 0.5378 | -0.0386 | [-0.0594, -0.0204] | [-0.0569, -0.0190] |
| S_best | 18395 | 0.5543 | 0.0127 | [-0.0113, 0.0376] | [-0.0152, 0.0382] |

## 5. Dec 2026 forward sanity check

Panel: Dec 1-16 2026 NBA Kalshi-ask (fs_parlay_forward_legs.parquet). Rows total=7280, scored=7146, games=78, dates=13 (2026-12-01 to 2026-12-16).

Stored `f_p_model` point rule (`f_p_model > ask + fee`, zero refit): n=200, hit rate=0.7700, mean ask=0.7380, post-fee ROI=0.0217, gid CI [-0.0562, 0.0970], date CI [-0.0293, 0.0785]. Unconditional all-row post-fee ROI=-0.0324. NFL has no rows in this forward panel.

Limitation: the forward panel has no lag-feature schema, so the four-family ensemble and `sigma_ens` cannot be recomputed there. This section is an execution sanity check only, not a test of the disagreement filter.

## 6. Multiplicity

BH and Holm correction over 314 tests (all probability deltas, all ROI rules, all paired ROI deltas, per slice and per game/date cluster, plus forward sanity): minimum p=0.0010, minimum BH q=0.0046, minimum Holm adjusted p=0.3137, BH-significant tests=182, Holm-significant tests=0.

Headline NBA pooled `R_ens_k10`: n=7121, hit rate=0.5307, post-fee proxy ROI=-0.0187, gid CI [-0.0425, 0.0038], date CI [-0.0413, 0.0039], BH q (gid)=1.0000. Blind recompute result: NBA PROMOTE_OK; NFL pooled `R_ens_k10` (driver of any deployable-fix claim) blind recompute: PROMOTE_OK.

## 7. Verdict

**DEPLOYABLE FIX.** Historical asks are proxies, so proxy ROI alone cannot earn EDGE. Deployable-fix gate (paired ROI delta vs k=0 CI lower > 0 pooled and in both folds, or ensemble Brier improvement over best single with both clustered p <= 0.05) passed: yes. Forward sanity was a stored-model point rule only.

## 8. Why it worked or failed

- Ensemble vs best single pooled Brier deltas: NBA 0.003303, NFL -0.004610; pooled log-loss deltas: NBA 0.028808, NFL -0.011164.
- Pooled NBA ROI by rule: R_ens_k00=-0.0425, R_ens_k05=-0.0298, R_ens_k10=-0.0187, R_ens_k20=-0.0174, R_lowdis=-0.0388.
- Pooled NFL ROI by rule: R_ens_k00=0.0080, R_ens_k05=0.0355, R_ens_k10=0.0717, R_ens_k20=0.1476, R_lowdis=0.0305.
- Deployable-fix gate passing variants: NFL|R_ens_k05, NFL|R_ens_k10, NFL|R_ens_k20. Disagreement shrinkage improved NFL post-fee proxy ROI monotonically in k and in both folds; NBA proxy ROI improved with k but stayed negative. The ensemble beat the best single family on NBA over-event Brier/log-loss but lost to best single on NFL; both are separated from the abstention ROI result.
- Multiplicity: 182 BH-significant tests but 0 Holm-significant tests; all Holm-adjusted p >= 0.31. Treat the NFL proxy-price result as a deployable risk/abstention filter candidate, not an executable edge.

## 9. Limitations

- Historical NBA `best_po`/`best_pu` and NFL `1/over_decimal`/`1/under_decimal` are sportsbook/consensus implied-probability proxies, not executable Kalshi asks; vig and book availability differ from real execution.
- The residual-over-market-logit MLP family uses sklearn `MLPClassifier` (which has no native offset), with standardized lag features and market logit as an input feature; it is a residual-style approximation rather than an exact offset model.
- The Dec 1-16 2026 forward panel cannot be scored by the ensemble because it lacks lag-feature columns; only the stored `f_p_model` point rule is reported.
- No 2026-27 historical NBA/NFL panel is available in the supplied feature parquets, so primary walk-forward covers the three historical seasons per sport.

## 10. Five-line summary

1. OOS metric: headline NBA pooled `R_ens_k10` post-fee proxy ROI -0.0187 (n=7121), hit rate 0.5307; ensemble pooled Brier delta vs best single NBA 0.003303, NFL -0.004610.
2. 95% CI: headline gid [-0.0425, 0.0038], date [-0.0413, 0.0039]; BH q (gid)=1.0000 over 314 tests.
3. Mechanism: four leak-free calibrated model families produce `sigma_ens`; disagreement is used to shrink or filter ensemble confidence before comparing with ask+fee.
4. Verdict: DEPLOYABLE FIX; historical asks are proxies and blind recompute was NBA PROMOTE_OK / NFL PROMOTE_OK.
5. Artifacts: `fbq161_multi_family_epistemic_disagreement_abstention.py`, `fbq161_multi_family_epistemic_disagreement_abstention.json`, `fbq161_multi_family_epistemic_disagreement_abstention.md`, `fbq161_multi_family_epistemic_disagreement_abstention_preds.csv`; compact eval JSONs in `fbq161_work/eval/`.
