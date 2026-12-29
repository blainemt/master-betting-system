# FBQ-220 — Proper-Scoring-Rule Multi-Family Prior-Fit Ensemble & Epistemic Disagreement Gate

Generated: 2026-12-22T20:51:25. Study: FBQ-220. Verdict: **DEPLOYABLE FIX**.

## 1. Hypothesis and scope

A simplex-constrained proper-scoring-rule ensemble across tree + neural prior-fit families (XGB, LGBM, CatBoost, residual-MLP) beats every single family on OOS Brier/log-loss, and gating on cross-family epistemic disagreement (`sigma_ens = std(p_xgb,p_lgbm,p_cat,p_mlp)`) combined with Venn-Abers width dominates single-model abstention across F1 and F2.

## 2. Data and fixed walk-forward split

- Unified 80%-99% multi-sport leg panel from read-only `fs_parlay_legs.parquet` (NBA/NHL/NFL), scored `p_prior` from `fs_parlay_scored_{nfl,nhl}.parquet` and `fs_parlay_part_nba_2023-24_scored.parquet`; NBA 2024-25/2025-26 `p_prior` rebuilt with the exact FBQ-174 `prior_over` formula (NBA 2023-24 rebuild vs scored: mean abs diff +0.005461, max +0.272010).
- `fs_nba_base`, `fs_nhl_dataset`, `fs_nfl_dataset` parquets were inventoried; their pregame features are already carried in the `fs_parlay_legs` `f_*` columns built by FBQ-188. `ncaab_legs.parquet` covers 2026-11-01..2026-12-16 only (NOV/FWD, no 2023-24..2025-26 seasons), so it cannot enter F1/F2. Forward F3 sanity uses `fs_parlay_forward_legs.parquet` (real Kalshi asks, NBA/NHL). `odds_hist.db` was not opened.
- High-probability slice `0.80 <= p_prior <= 0.99`, finite `hit`, Nov 28-29 excluded in every year. Historical asks are sportsbook/consensus proxies.

| Fold | Train rows | Test rows | Test 90%+ | Test by sport | Train window | Test window |
|---|---|---|---|---|---|---|
| F1 | 99641 | 112327 | 62320 | NBA=110641, NFL=1610, NHL=76 | 2023-09-07 to 2024-04-16 | 2024-09-05 to 2025-04-13 |
| F2 | 211968 | 107661 | 59556 | NBA=105992, NFL=1598, NHL=71 | 2023-09-07 to 2025-04-13 | 2025-09-04 to 2026-04-12 |

Zero `gid` overlap and strict chronology checked by assertions.

## 3. Convex stacking weights (nested date-blocked K=3 OOF inside train fold)

| Fold | Criterion | xgb | lgbm | cat | mlp |
|---|---|---|---|---|---|
| F1 | Log-loss | 0.410 | 0.055 | 0.339 | 0.196 |
| F1 | Brier | 0.387 | 0.029 | 0.399 | 0.184 |
| F1 | Tail-miss | 0.629 | 0.000 | 0.160 | 0.211 |
| F1 | OOF Brier per family | 0.1067 | 0.1075 | 0.1067 | 0.1088 |
| F1 | OOF log-loss per family | 0.3572 | 0.3600 | 0.3574 | 0.3710 |
| F2 | Log-loss | 0.439 | 0.035 | 0.264 | 0.263 |
| F2 | Brier | 0.420 | 0.013 | 0.300 | 0.266 |
| F2 | Tail-miss | 0.602 | 0.000 | 0.120 | 0.278 |
| F2 | OOF Brier per family | 0.1045 | 0.1049 | 0.1045 | 0.1053 |
| F2 | OOF log-loss per family | 0.3497 | 0.3510 | 0.3499 | 0.3538 |

Equal-weight ensemble = 0.25 per family. Stacking weights are learned strictly on train-fold date-blocked out-of-fold predictions and then applied to full-train refit test predictions (zero-refit on test).

## 4. Walk-forward OOS proper scores and paired deltas vs best single family (CatBoost)

| Variant | Fold | n | Brier | Log-loss | ECE | dBrier vs CAT | dBrier gid CI | dBrier date CI | dLL vs CAT | dLL date CI |
|---|---|---|---|---|---|---|---|---|---|---|
| V_XGB | F1 | 112327 | 0.1028 | 0.3448 | 0.0039 | +0.000018 | [-0.000097, +0.000119] | [-0.000073, +0.000111] | -0.000248 | [-0.000544, +0.000037] |
| V_XGB | F2 | 107661 | 0.1008 | 0.3396 | 0.0008 | +0.000196 | [+0.000120, +0.000274] | [+0.000107, +0.000289] | +0.000309 | [+0.000056, +0.000559] |
| V_LGBM | F1 | 112327 | 0.1034 | 0.3466 | 0.0052 | +0.000593 | [+0.000450, +0.000733] | [+0.000452, +0.000729] | +0.001566 | [+0.001120, +0.002005] |
| V_LGBM | F2 | 107661 | 0.1011 | 0.3407 | 0.0027 | +0.000579 | [+0.000465, +0.000686] | [+0.000459, +0.000695] | +0.001453 | [+0.001095, +0.001776] |
| V_CAT | F1 | 112327 | 0.1028 | 0.3450 | 0.0063 | NA | NA | NA | NA | NA |
| V_CAT | F2 | 107661 | 0.1006 | 0.3393 | 0.0020 | NA | NA | NA | NA | NA |
| V_MLP | F1 | 112327 | 0.1035 | 0.3475 | 0.0085 | +0.000658 | [+0.000442, +0.000864] | [+0.000421, +0.000879] | +0.002434 | [+0.001730, +0.003160] |
| V_MLP | F2 | 107661 | 0.1011 | 0.3408 | 0.0042 | +0.000566 | [+0.000403, +0.000729] | [+0.000367, +0.000759] | +0.001564 | [+0.000951, +0.002137] |
| V_ENS_EQ | F1 | 112327 | 0.1026 | 0.3442 | 0.0056 | -0.000143 | [-0.000226, -0.000065] | [-0.000223, -0.000063] | -0.000860 | [-0.001094, -0.000641] |
| V_ENS_EQ | F2 | 107661 | 0.1006 | 0.3390 | 0.0012 | +0.000012 | [-0.000052, +0.000074] | [-0.000065, +0.000082] | -0.000293 | [-0.000499, -0.000095] |
| V_ENS_STACK_LL | F1 | 112327 | 0.1026 | 0.3441 | 0.0056 | -0.000192 | [-0.000265, -0.000125] | [-0.000260, -0.000130] | -0.000947 | [-0.001144, -0.000758] |
| V_ENS_STACK_LL | F2 | 107661 | 0.1005 | 0.3389 | 0.0013 | -0.000031 | [-0.000092, +0.000028] | [-0.000104, +0.000037] | -0.000411 | [-0.000614, -0.000220] |
| V_ENS_STACK_BRIER | F1 | 112327 | 0.1026 | 0.3441 | 0.0054 | -0.000194 | [-0.000261, -0.000132] | [-0.000257, -0.000137] | -0.000928 | [-0.001113, -0.000757] |
| V_ENS_STACK_BRIER | F2 | 107661 | 0.1005 | 0.3389 | 0.0013 | -0.000042 | [-0.000101, +0.000015] | [-0.000113, +0.000025] | -0.000433 | [-0.000630, -0.000248] |
| V_ENS_STACK_TAIL | F1 | 112327 | 0.1026 | 0.3441 | 0.0052 | -0.000179 | [-0.000269, -0.000095] | [-0.000264, -0.000103] | -0.000938 | [-0.001183, -0.000711] |
| V_ENS_STACK_TAIL | F2 | 107661 | 0.1006 | 0.3390 | 0.0012 | +0.000007 | [-0.000063, +0.000078] | [-0.000077, +0.000086] | -0.000333 | [-0.000572, -0.000112] |

Paired deltas are challenger minus CatBoost (negative = better). B=1000 game(gid)- and date-clustered percentile bootstraps.

## 5. Epistemic disagreement x Venn-Abers abstention gates

Primary ensemble `V_ENS_STACK_BRIER` for gate testing. `sigma_ens = std(p_xgb,p_lgbm,p_cat,p_mlp)` (ddof=0). Venn-Abers width = IVAP isotonic interval width fit on train-fold OOF ensemble predictions. Thresholds = train-OOF quantiles. Selected = kept and `p_ens > ask + exact taker fee`; exact fee `ceil(0.07*p*(1-p)*100)/100`. Maker sensitivity uses `ceil(0.0175*p*(1-p)*100)/100`.

| Fold | Gate | Kept n | Kept frac | Kept Brier | Kept ECE | Selected n | ROI taker | ROI date CI | ROI gid CI | ROI maker | dROI vs ungated |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | G_NONE (ungated) | 112327 | 1.000 | 0.1026 | 0.0056 | 29416 | 0.0230 | NA | NA | NA | 0 |
| F1 | G_SIG_Q50 | 68510 | 0.610 | 0.0750 | 0.0047 | 15940 | 0.0252 | [+0.021466, +0.028752] | [+0.021595, +0.028743] | 0.0281 | +0.002141 |
| F1 | G_SIG_Q60 | 80061 | 0.713 | 0.0807 | 0.0051 | 19244 | 0.0252 | [+0.021727, +0.028527] | [+0.021752, +0.028601] | 0.0286 | +0.002118 |
| F1 | G_SIG_Q70 | 90611 | 0.807 | 0.0864 | 0.0049 | 22535 | 0.0253 | [+0.021996, +0.028557] | [+0.021938, +0.028646] | 0.0293 | +0.002295 |
| F1 | G_SIG_Q80 | 99290 | 0.884 | 0.0921 | 0.0057 | 25181 | 0.0239 | [+0.020544, +0.027142] | [+0.020173, +0.027217] | 0.0284 | +0.000834 |
| F1 | G_VA_Q80 | 90858 | 0.809 | 0.0913 | 0.0052 | 23314 | 0.0251 | [+0.021820, +0.028940] | [+0.021112, +0.028417] | 0.0299 | +0.002078 |
| F1 | G_BOTH_Q60 | 52259 | 0.465 | 0.0739 | 0.0044 | 11868 | 0.0267 | [+0.022966, +0.030276] | [+0.023065, +0.030435] | 0.0297 | +0.003669 |
| F1 | G_BOTH_Q70 | 70428 | 0.627 | 0.0817 | 0.0040 | 17236 | 0.0262 | [+0.022944, +0.029436] | [+0.022610, +0.029667] | 0.0298 | +0.003130 |
| F1 | G_BOTH_Q80 | 83653 | 0.745 | 0.0851 | 0.0049 | 20916 | 0.0259 | [+0.022838, +0.029363] | [+0.022354, +0.029205] | 0.0299 | +0.002848 |
| F2 | G_NONE (ungated) | 107661 | 1.000 | 0.1005 | 0.0013 | 27011 | 0.0260 | NA | NA | NA | 0 |
| F2 | G_SIG_Q50 | 65992 | 0.613 | 0.0720 | 0.0019 | 14865 | 0.0294 | [+0.025904, +0.032731] | [+0.025709, +0.033006] | 0.0322 | +0.003377 |
| F2 | G_SIG_Q60 | 76679 | 0.712 | 0.0782 | 0.0012 | 18041 | 0.0307 | [+0.027345, +0.034256] | [+0.026987, +0.034379] | 0.0340 | +0.004688 |
| F2 | G_SIG_Q70 | 86271 | 0.801 | 0.0838 | 0.0012 | 20876 | 0.0304 | [+0.026858, +0.033858] | [+0.026435, +0.034071] | 0.0342 | +0.004367 |
| F2 | G_SIG_Q80 | 94829 | 0.881 | 0.0894 | 0.0008 | 23355 | 0.0301 | [+0.026371, +0.033615] | [+0.026034, +0.033914] | 0.0344 | +0.004105 |
| F2 | G_VA_Q80 | 88300 | 0.820 | 0.0913 | 0.0006 | 22110 | 0.0297 | [+0.025985, +0.033356] | [+0.025615, +0.033726] | 0.0344 | +0.003679 |
| F2 | G_BOTH_Q60 | 54101 | 0.503 | 0.0649 | 0.0017 | 12355 | 0.0343 | [+0.030822, +0.038179] | [+0.030584, +0.038051] | 0.0364 | +0.008330 |
| F2 | G_BOTH_Q70 | 67292 | 0.625 | 0.0750 | 0.0011 | 16265 | 0.0330 | [+0.029418, +0.036554] | [+0.029306, +0.036686] | 0.0360 | +0.006985 |
| F2 | G_BOTH_Q80 | 80741 | 0.750 | 0.0844 | 0.0008 | 19892 | 0.0317 | [+0.028131, +0.035147] | [+0.027874, +0.035506] | 0.0357 | +0.005689 |

### Epistemic gate dominance over Venn-Abers alone

| Gate | Fold | Kept Brier (gate) | Kept Brier (VA80) | dROI vs VA80 | n_sel | VA n_sel | Pass |
|---|---|---|---|---|---|---|---|
| G_SIG_Q50 | F1 | 0.0750 | 0.0913 | +0.000063 | 15940 | 23314 | True |
| G_SIG_Q50 | F2 | 0.0720 | 0.0913 | -0.000303 | 14865 | 22110 | True |
| G_SIG_Q60 | F1 | 0.0807 | 0.0913 | +0.000040 | 19244 | 23314 | True |
| G_SIG_Q60 | F2 | 0.0782 | 0.0913 | +0.001009 | 18041 | 22110 | True |
| G_SIG_Q70 | F1 | 0.0864 | 0.0913 | +0.000218 | 22535 | 23314 | True |
| G_SIG_Q70 | F2 | 0.0838 | 0.0913 | +0.000688 | 20876 | 22110 | True |
| G_SIG_Q80 | F1 | 0.0921 | 0.0913 | -0.001243 | 25181 | 23314 | False |
| G_SIG_Q80 | F2 | 0.0894 | 0.0913 | +0.000426 | 23355 | 22110 | True |
| G_BOTH_Q60 | F1 | 0.0739 | 0.0913 | +0.001591 | 11868 | 23314 | True |
| G_BOTH_Q60 | F2 | 0.0649 | 0.0913 | +0.004651 | 12355 | 22110 | True |
| G_BOTH_Q70 | F1 | 0.0817 | 0.0913 | +0.001052 | 17236 | 23314 | True |
| G_BOTH_Q70 | F2 | 0.0750 | 0.0913 | +0.003305 | 16265 | 22110 | True |
| G_BOTH_Q80 | F1 | 0.0851 | 0.0913 | +0.000770 | 20916 | 23314 | True |
| G_BOTH_Q80 | F2 | 0.0844 | 0.0913 | +0.002009 | 19892 | 22110 | True |

## 6. Pass/Fail gate and multiplicity

- Tests logged: 92; min p=0.000999; min BH q=0.002419; min Holm=0.09191; BH q<=0.05: 53; Holm<=0.05: 0. BH+Holm over ALL logged tests.
- DEPLOYABLE FIX (proper-score gate): stacked ensemble beats best single family (CatBoost) on BOTH Brier and log-loss in F1 AND F2 with gid+date 95% CI upper bound < 0 and BH q<=0.05 across those tests.
  - `V_ENS_STACK_LL`: deployable_fix=False (F1: dBr=-0.000192 dLL=-0.000947 maxq=0.002419 pass=True; F2: dBr=-0.000031 dLL=-0.000411 maxq=0.2883 pass=False)
  - `V_ENS_STACK_BRIER`: deployable_fix=False (F1: dBr=-0.000194 dLL=-0.000928 maxq=0.002419 pass=True; F2: dBr=-0.000042 dLL=-0.000433 maxq=0.1927 pass=False)
  - `V_ENS_STACK_TAIL`: deployable_fix=False (F1: dBr=-0.000179 dLL=-0.000938 maxq=0.002419 pass=True; F2: dBr=+0.000007 dLL=-0.000333 maxq=0.7555 pass=False)
- DEPLOYABLE FIX (epistemic gate branch): a sigma_ens + Venn-Abers gate strictly improves kept Brier or selected post-fee ROI over Venn-Abers alone in both F1 and F2.
  - `G_BOTH_Q60`: dominates_va=True
  - `G_BOTH_Q70`: dominates_va=True
  - `G_BOTH_Q80`: dominates_va=True
  - `G_SIG_Q50`: dominates_va=True
  - `G_SIG_Q60`: dominates_va=True
  - `G_SIG_Q70`: dominates_va=True
  - `G_SIG_Q80`: dominates_va=False
- EDGE gate (headline stacked selected taker ROI > 0, date CI > 0, BH q<=0.05 in both folds): True.
- **Verdict: DEPLOYABLE FIX** (headline `V_ENS_STACK_BRIER`; blind recompute: PROMOTE_OK; frozen evaluator rc=0 all runs: True).

## 7. Caveats

- F1/F2 asks are sportsbook/consensus proxy prices; ROI is proxy-executable only. F3 2026-27 real-ask panel is inventoried but not scored here because the family ensemble features and OOF stacking are built on historical panel features (median-filled in forward).
- NCAAB cannot enter the fixed F1/F2 folds (ncaab_legs covers Nov-Dec 2026 only).
- Inner OOF stacking uses date-blocked K=3 folds inside the train season window; test seasons remain strictly future.
- `fs_parlay_legs` carries the pregame `f_*` features built by FBQ-188 from the per-sport datasets; `fs_nba_base`/`fs_nhl_dataset`/`fs_nfl_dataset` were not re-read row-by-row beyond inventory to avoid recreating the parent panel.

## 8. Artifacts

- `fbq220_multifamily_priorfit_stack_gate.py`, `.json`, `.md`
- `fbq220_work/eval/*.json` compact frozen-evaluator outputs; `fbq220_work/fbq220_headline_claims.json`; `fbq220_work/fbq220_blind_recompute.json`
- Raw prediction CSVs deleted after evaluation.
