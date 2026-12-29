# FBQ-056 — Covariate-shift correction: classifier density-ratio importance weighting

Study `FBQ-056` · generated 2026-12-17 04:48:23 PST · seed 20261217 · bootstrap B=1000 · runtime 88 s

## 1. Hypothesis

FBQ-031 showed proxy edges do not transfer to executable asks (real-ask hit − ask −1.43 pp vs proxy −0.47 pp; distribution-matched real-ask cell ROI −0.19%) and FBQ-033's calibrator helped proxies but hurt December real asks. This study tests whether part of that failure is **covariate shift** — a different player/price/rung mix across seasons and venues. Unlabeled target features are known before tip, so transductive reweighting is legal: weights w(x) = p(target)/p(source) from a domain classifier on PREGAME features only. If importance-weighted training reduces test-season calibration error and the proxy-to-real gap versus unweighted training, covariate shift is a real part of the failure; if it does not, the gap is label shift / price bias instead — itself diagnostic.

## 2. Data

- Primary panel: `fs_parlay_legs.parquet` — 949,971 rows used (raw 949,971; dropped invalid prices 0, non-binary hit 0).
- Forward panel: `fs_parlay_forward_legs.parquet` — 58,179 rows used (raw 59,814; dropped 184 rows dated 2026-11-28/29 (never fitted), 1451 invalid prices, 0 non-binary hit). Dates 2026-10-28..2026-12-16, price_source `kalshi_ask` (executable).
- Leakage: `actual`, `f_p_model`, `f_p_market` excluded as targets / possibly-later-fit; all model features are pregame (rolling prior-game stats, schedule/rest, pregame context, line/alt_dist/side/market/sport, month, ask/fair and logit(ask)). Forward folds add `player_skill` = panel median of `f_mean` per player_key (panel ends 2026-04-16, strictly before every forward date).
- Prices: historical `ask`/`fair` are proxies (consensus/translated/book), never executable; only the forward panel carries executable Kalshi asks. Proxy ROI can never earn EDGE.
- gid overlap across seasons: {"2023-24_vs_2024-25": 0, "2023-24_vs_2025-26": 0, "2024-25_vs_2025-26": 0, "panel_vs_forward": 0}; panel vs forward: 0.
- Forward player_key match to panel: 11.6% of rows (player_skill coverage for the 2026-27 folds).

## 3. Folds (strict walk-forward, zero gid overlap, no test-season tuning)

| fold | train seasons | test window | n train | n test | train max date | test min date | domain AUC | ESS/n |
|---|---|---|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 282,345 | 338,106 | 2024-04-18 | 2024-09-05 | 0.9687 | 0.535 |
| F2 | 2023-24, 2024-25 | 2025-26 | 620,451 | 329,520 | 2025-04-17 | 2025-09-04 | 0.9384 | 0.559 |
| F3a | 2023-24, 2024-25, 2025-26 | 2026-27 YTD | 949,971 | 58,179 | 2026-04-16 | 2026-10-28 | 0.9999 | 0.349 |
| F3b | 2023-24, 2024-25, 2025-26 | Dec 1-16 2026 | 949,971 | 23,049 | 2026-04-16 | 2026-12-01 | 0.9999 | 0.200 |

Domain classifier: LightGBM, 3-fold cross-fitted OOF P(target|x) on pregame features, weights w = e/(1−e)·n_src/n_tgt clipped at the raw 99.5th percentile and renormalised to mean 1 (per-fold cap 150000 rows per fit). Outcome model: LightGBM `init_score=logit(ask)` market offset (120 rounds) + Platt calibrator, fit twice on identical source rows (unweighted vs weighted). AUC ≈ 0.5 means no detectable shift.

### Covariate balance (source vs target, per fold)

| fold | feature | source mean (unw) | source mean (weighted) | target mean |
|---|---|---|---|---|
| F1 | ask | 0.7316 | 0.7143 | 0.7122 |
| F1 | line | 9.9731 | 11.1105 | 14.0406 |
| F1 | alt_dist | 2.6007 | 2.5925 | 2.3314 |
| F2 | ask | 0.7211 | 0.6926 | 0.7098 |
| F2 | line | 12.1896 | 16.2969 | 14.5038 |
| F2 | alt_dist | 2.4539 | 2.0873 | 2.2485 |
| F3a | ask | 0.7172 | 0.7388 | 0.7691 |
| F3a | line | 12.9923 | 13.4921 | — |
| F3a | alt_dist | 2.3827 | 2.6620 | — |
| F3b | ask | 0.7172 | 0.7465 | 0.7843 |
| F3b | line | 12.9923 | 14.5740 | — |
| F3b | alt_dist | 2.3827 | 2.8411 | — |

## 4. Results — per season and pooled (full-season primary window)

`w` = importance-weighted, `uw` = unweighted, `cal` = Platt-calibrated, `raw` = offset model without calibrator, `ask` = market baseline (p_model = ask).

| slice | variant | n | Brier | log loss | ECE(10) | Brier − ask |
|---|---|---|---|---|---|---|
| s2024_25 | ask | 338,106 | 0.17534 | 0.52064 | 0.01437 | 0.00000 |
| s2024_25 | uw_cal | 338,106 | 0.17451 | 0.51726 | 0.01169 | -0.00084 |
| s2024_25 | w_cal | 338,106 | 0.17503 | 0.51917 | 0.01781 | -0.00032 |
| s2025_26 | ask | 329,520 | 0.17649 | 0.52322 | 0.01348 | 0.00000 |
| s2025_26 | uw_cal | 329,520 | 0.17512 | 0.51869 | 0.00575 | -0.00137 |
| s2025_26 | w_cal | 329,520 | 0.17550 | 0.51974 | 0.00833 | -0.00099 |
| s2026_27_ytd | ask | 58,179 | 0.15538 | 0.47808 | 0.01474 | 0.00000 |
| s2026_27_ytd | uw_cal | 58,179 | 0.15587 | 0.47805 | 0.01617 | 0.00048 |
| s2026_27_ytd | w_cal | 58,179 | 0.15611 | 0.47905 | 0.01254 | 0.00073 |
| pooled | ask | 725,805 | 0.17426 | 0.51840 | 0.01351 | 0.00000 |
| pooled | uw_cal | 725,805 | 0.17329 | 0.51477 | 0.00765 | -0.00097 |
| pooled | w_cal | 725,805 | 0.17372 | 0.51621 | 0.01142 | -0.00054 |

### Paired weighted − unweighted differences (headline tests)

| slice | metric | Δ (w − uw) | game-clustered 95% CI | date-clustered 95% CI | p (cons.) |
|---|---|---|---|---|---|
| pooled | brier | 0.00043 | [0.0003, 0.0005] | [0.0003, 0.0005] | 1 |
| pooled | log_loss | 0.00144 | [0.0012, 0.0017] | [0.0012, 0.0017] | 1 |
| pooled | ece_10bin | 0.00378 | [0.0034, 0.0042] | [0.0033, 0.0043] | 1 |
| s2024_25 | brier | 0.00052 | [0.0004, 0.0007] | [0.0004, 0.0007] | 1 |
| s2024_25 | log_loss | 0.00191 | [0.0015, 0.0023] | [0.0015, 0.0024] | 1 |
| s2025_26 | brier | 0.00038 | [0.0003, 0.0005] | [0.0002, 0.0005] | 1 |
| s2025_26 | log_loss | 0.00105 | [0.0007, 0.0013] | [0.0007, 0.0014] | 1 |
| s2026_27_ytd | brier | 0.00024 | [0.0001, 0.0004] | [0.0000, 0.0004] | 1 |
| s2026_27_ytd | log_loss | 0.00100 | [0.0005, 0.0015] | [0.0003, 0.0016] | 1 |
| dec_2026 | brier | 0.00068 | [0.0003, 0.0010] | [0.0002, 0.0011] | 1 |
| dec_2026 | log_loss | 0.00295 | [0.0014, 0.0043] | [0.0011, 0.0046] | 1 |
| dec_2026 | ece_10bin | -0.00097 | [-0.0053, 0.0029] | [-0.0055, 0.0029] | 0.2667 |

## 5. Dec 2026 real-ask forward sanity check (zero refit on Dec labels)

Target domain = Dec 1-16 2026 Kalshi-ask feature rows (fold F3b); the outcome model and calibrator are fit on 2023-24..2025-26 labels only. Executable prices.

| variant | n | Brier | log loss | ECE(10) | Brier − ask | mean(p − ask) | mean(hit − ask) | ROI@2pp (post-fee) | n@2pp |
|---|---|---|---|---|---|---|---|---|---|
| ask | 23,049 | 0.14987 | 0.46536 | 0.01194 | 0.00000 | 0.00000 | -0.00843 | — | 0 |
| uw_cal | 23,049 | 0.15053 | 0.46671 | 0.01786 | 0.00066 | -0.02618 | -0.00843 | -0.00307 | 1,498 |
| w_cal | 23,049 | 0.15121 | 0.46966 | 0.01690 | 0.00134 | -0.02117 | -0.00843 | -0.02586 | 2,834 |
| uw_raw | 23,049 | 0.15056 | 0.46685 | 0.01859 | 0.00068 | -0.02687 | -0.00843 | -0.00527 | 1,450 |
| w_raw | 23,049 | 0.15118 | 0.46961 | 0.01715 | 0.00130 | -0.02258 | -0.00843 | -0.02573 | 2,228 |

Dec paired differences (weighted − unweighted):

| metric | contrast | Δ | game 95% CI | date 95% CI | p (cons.) |
|---|---|---|---|---|---|
| brier | w_cal vs uw_cal | 0.00068 | [0.0003, 0.0010] | [0.0002, 0.0011] | 1 |
| log_loss | w_cal vs uw_cal | 0.00295 | [0.0014, 0.0043] | [0.0011, 0.0046] | 1 |
| ece_10bin | w_cal vs uw_cal | -0.00097 | [-0.0053, 0.0029] | [-0.0055, 0.0029] | 0.2667 |
| brier | w_raw vs uw_raw | 0.00062 | [0.0003, 0.0009] | [0.0002, 0.0010] | 1 |
| brier | w_cal vs ask | 0.00134 | [0.0008, 0.0019] | [0.0009, 0.0018] | 1 |
| brier | uw_cal vs ask | 0.00066 | [0.0001, 0.0012] | [0.0002, 0.0011] | 1 |

## 6. ROI at executable prices (pre-registered selection: p_model ≥ ask + 2 pp, taker fees)

Fee = `ceil(7·a·(1−a))/100` dollars per $1-face contract; ROI = Σ(y − a − fee)/Σ(a + fee). Historical slices are **proxy** prices (labelled) and cannot earn EDGE.

| slice | variant | price type | n@2pp | ROI@2pp | game 95% CI | date 95% CI | p (ROI≤0, cons.) | full-slice ROI (buy all) |
|---|---|---|---|---|---|---|---|---|
| pooled | uw_cal | proxy (mixed historical) | 93,736 | 0.02559 | [0.0193, 0.0309] | [0.0200, 0.0314] | 0.000999 | -0.04033 |
| pooled | w_cal | proxy (mixed historical) | 119,881 | 0.01346 | [0.0088, 0.0179] | [0.0087, 0.0184] | 0.000999 | -0.04033 |
| dec_2026 | uw_cal | executable kalshi_ask | 1,498 | -0.00307 | [-0.0394, 0.0281] | [-0.0305, 0.0226] | 0.5894 | -0.02936 |
| dec_2026 | w_cal | executable kalshi_ask | 2,834 | -0.02586 | [-0.0457, -0.0059] | [-0.0459, -0.0054] | 0.996 | -0.02936 |
| s2026_27_ytd | uw_cal | executable kalshi_ask | 2,685 | -0.03292 | [-0.0649, -0.0040] | [-0.0635, -0.0053] | 0.99 | -0.03692 |
| s2026_27_ytd | w_cal | executable kalshi_ask | 3,091 | -0.02991 | [-0.0569, -0.0043] | [-0.0546, -0.0067] | 0.991 | -0.03692 |

## 7. Multiplicity

Every registered test below is counted (m = 25), including discarded/decomposition variants. Directions: improvement tests are one-sided H1 Δ < 0; ROI tests are one-sided H1 ROI > 0; conservative p = max(game-clustered, date-clustered). BH and Holm both reported.

| id | slice | test | p | q (BH) | p (Holm) | sig (q≤0.05) |
|---|---|---|---|---|---|---|
| T01 | pooled | pooled brier: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T02 | pooled | pooled log_loss: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T03 | pooled | pooled ece_10bin: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T04 | s2024_25 | s2024_25 brier: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T05 | s2024_25 | s2024_25 log_loss: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T06 | s2025_26 | s2025_26 brier: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T07 | s2025_26 | s2025_26 log_loss: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T08 | s2026_27_ytd | s2026_27_ytd brier: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T09 | s2026_27_ytd | s2026_27_ytd log_loss: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T10 | dec_2026 | dec_2026 brier: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T11 | dec_2026 | dec_2026 log_loss: w_cal vs uw_cal | 1.0000 | 1.0000 | 1.0000 | no |
| T12 | dec_2026 | dec_2026 ece_10bin: w_cal vs uw_cal | 0.2667 | 1.0000 | 1.0000 | no |
| T13 | pooled | pooled brier: w_raw vs uw_raw | 1.0000 | 1.0000 | 1.0000 | no |
| T14 | pooled | pooled log_loss: w_raw vs uw_raw | 1.0000 | 1.0000 | 1.0000 | no |
| T15 | dec_2026 | dec_2026 brier: w_raw vs uw_raw | 1.0000 | 1.0000 | 1.0000 | no |
| T16 | pooled | pooled Brier: w_cal vs ask | 0.0010 | 0.0062 | 0.0250 | yes |
| T17 | pooled | pooled Brier: uw_cal vs ask | 0.0010 | 0.0062 | 0.0250 | yes |
| T18 | dec_2026 | dec Brier: w_cal vs ask | 1.0000 | 1.0000 | 1.0000 | no |
| T19 | dec_2026 | dec Brier: uw_cal vs ask | 1.0000 | 1.0000 | 1.0000 | no |
| T20 | pooled | pooled ROI@2pp uw_cal (proxy (mixed historical)) | 0.0010 | 0.0062 | 0.0250 | yes |
| T21 | pooled | pooled ROI@2pp w_cal (proxy (mixed historical)) | 0.0010 | 0.0062 | 0.0250 | yes |
| T22 | dec_2026 | dec_2026 ROI@2pp uw_cal (executable kalshi_ask) | 0.5894 | 1.0000 | 1.0000 | no |
| T23 | dec_2026 | dec_2026 ROI@2pp w_cal (executable kalshi_ask) | 0.9960 | 1.0000 | 1.0000 | no |
| T24 | s2026_27_ytd | s2026_27_ytd ROI@2pp uw_cal (executable kalshi_ask) | 0.9900 | 1.0000 | 1.0000 | no |
| T25 | s2026_27_ytd | s2026_27_ytd ROI@2pp w_cal (executable kalshi_ask) | 0.9910 | 1.0000 | 1.0000 | no |

Frozen-evaluator ledger (`frozen_evaluator.py multiplicity --study-id FBQ-056 --scope study`): 19 variants tried (status counts {"keep": 15, "discard": 4, "crash": 0}); BH q and Bonferroni over the ledger p-values are in `fbq056_covariate_shift_importance_weighting.json` under `multiplicity.evaluator_ledger`.

## 8. Verdict

**NO EDGE** — no weighted-vs-unweighted calibration improvement survives BH q <= 0.05 with both clustered CIs strictly improving; the Dec 2026 real-ask Brier moves the wrong way under weighting (Δ = 0.00068); no executable-price ROI@2pp slice clears ROI > 0 with both clustered CI lower bounds > 0, n >= 50 and BH q <= 0.05.

Gate rules (pre-declared): EDGE needs post-fee ROI > 0 with **both** game- and date-clustered 95% CI lower bounds > 0 on executable prices, n ≥ 50, BH q ≤ 0.05 and blind-recompute PROMOTE_OK; historical ask/fair are proxies so no proxy slice can earn EDGE. DEPLOYABLE FIX needs a BH-significant weighted-vs-unweighted calibration improvement with both clustered CIs strictly improving *and* no reversal on the Dec real-ask panel; otherwise NO EDGE.

Blind recompute (headline pooled slice): `PROMOTE_OK` (n=725805, exit code 0).

## 9. Limitations

- Historical `ask`/`fair` prices are consensus/translated/book proxies; only the 2026-27 forward panel carries executable Kalshi asks, so pooled ROI mixes proxy and executable prices and only the Dec/YTD slices can speak to executability.
- Fold F1 trains on 2023-24 which has no NCAAB rows, so NCAAB in the 2024-25 test season is a cold-start sport for both the outcome model and the domain classifier (the sport-mix component of the domain AUC is structural, not a pricing shift).
- Forward folds use a restricted feature set (price/rung/sport/market + player_skill) because `fs_parlay_forward_legs.parquet` carries no f_* pregame columns; player-identity-level shift is only partially captured (panel median f_mean, 11.6% of forward rows match a panel player_key). player_skill is NaN for 88.4% of forward rows vs 18.0% of panel rows, so part of the F3 domain AUC is structural feature missingness (NCAAB/NHL key namespaces differ) rather than a pricing shift; the weights respond to it as an observed covariate difference, which is legal but inflates the apparent separability.
- Weights are clipped at the raw 99.5th percentile; ESS/n is reported per fold — residual extreme weights can still inflate variance, and density-ratio weighting addresses covariate shift only, not label shift or systematic price bias (if that is the true mechanism, weighting cannot help).
- Platt calibration is fit on in-sample offset-model predictions for both arms (identical procedure, so the paired comparison is fair) but absolute calibration levels inherit any in-sample optimism.
- Nov 28-29 2026 rows (184 forward rows dropped before any fitting) are excluded entirely and never used for fitting or evaluation.
- The ROI selection rule (p_model >= ask + 2 pp) is pre-registered single-rule; no alternative selection thresholds were searched, so ROI tests do not benefit from — or suffer from — threshold multiplicity.

## 10. Five-line summary

1. **OOS metric:** strict multi-season walk-forward (train 2023-24 → 2024-25, +2024-25 → 2025-26, full seasons → 2026-27 YTD; zero gid overlap), pooled n=725,805: importance-weighted vs unweighted market-offset+Platt Brier Δ 0.00043 (log-loss Δ 0.00144, ECE Δ 0.00378); Dec 1-16 2026 real-ask zero-refit n=23,049 Brier Δ 0.00068 vs unweighted and 0.00134 vs ask.
2. **95% CI:** pooled Brier Δ game [0.0003, 0.0005] date [0.0003, 0.0005]; Dec Brier Δ game [0.0003, 0.0010] date [0.0002, 0.0011]; BH q over m=25 registered tests: pooled Brier q=1.000, Dec Brier q=1.000; domain AUC per fold F1 0.969, F2 0.938, F3a 1.000, F3b 1.000.
3. **Mechanism:** domain classifiers separate train- from test-season pregame features (AUC above), weights move source covariate means toward the target (ESS/n per fold in `folds.*.domain`) — if the paired calibration deltas are ~0 or wrong-signed, the proxy→real gap is label shift / price bias rather than covariate shift, which weighting cannot fix.
4. **Verdict:** **NO EDGE** — no weighted-vs-unweighted calibration improvement survives BH q <= 0.05 with both clustered CIs strictly improving; the Dec 2026 real-ask Brier moves the wrong way under weighting (Δ = 0.00068); no executable-price ROI@2pp slice clears ROI > 0 with both clustered CI lower bounds > 0, n >= 50 and BH q <= 0.05.
5. **Artifacts:** `fbq056_covariate_shift_importance_weighting.md`, `.json`, `.py`, `fbq056_covariate_shift_importance_weighting_preds.csv` (headline pooled OOS), `fbq056_headline_claims.json`, `fbq056_work/` (per-slice predictions, evaluator outputs, blind recompute); blind recompute `PROMOTE_OK`.

## 11. Artifacts

- `fbq056_covariate_shift_importance_weighting.md`
- `fbq056_covariate_shift_importance_weighting.json`
- `fbq056_covariate_shift_importance_weighting.py`
- `fbq056_covariate_shift_importance_weighting_preds.csv`
- `fbq056_headline_claims.json`
- `fbq056_run.log`
- `fbq056_work/preds_s2024_25.parquet`
- `fbq056_work/preds_s2025_26.parquet`
- `fbq056_work/preds_s2026_27_ytd.parquet`
- `fbq056_work/preds_dec_2026.parquet`
- `fbq056_work/blind_recompute.json`
