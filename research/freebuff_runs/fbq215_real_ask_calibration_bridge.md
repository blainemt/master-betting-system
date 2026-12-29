# FBQ-215 — Real-Ask Calibration Bridge: exact Kalshi ask-gap distribution & executable conformal gate re-optimization

**Verdict: NO EDGE**  
Generated 2026-12-22T20:28:26. Research only; read-only derived inputs; no SQLite opened; no live bets/APIs/processes touched.

## 1. Data audit and join keys

- `fs_parlay_forward_legs.parquet`: raw n = 59,814; excluded Nov 28-29 rows = 184; clean real-ask legs = 57,926; dates 2026-11-01..2026-12-16; price_source = ['kalshi_ask'].
- Forward gap definition: `ask(real kalshi) - f_p_model(proxy)`; overall mean gap = +0.0035, p25/p50/p75/p90 = -0.0400 / +0.0064 / +0.0597 / +0.1277.
- `fbq024_dec_legs.parquet`: clean n = 7,146, unique keys = 7,146; join key `date|game/gid|player_key|canonical_market|side|line`; common keys with forward = 6,437 (90.1% of fbq024, 11.1% of forward); matched pair gap |diff| mean = 2.0131255810108775e-08; ask |diff| mean = 1.540701821826754e-08.
- `fbq030_rows_dec2026.parquet`: n = 7,146; dates 2026-12-01..2026-12-16; exact taker-fee formula match = 100.0%.
- `threep_real_dec.parquet`: clean n = 317; dates 2026-12-01..2026-12-16; join-key overlap with forward = 317 (KXNBA3PT ticker contracts have separate player keys); gap vs p mean 0.017711747014117023, p50 0.0055840243297281544.
- `data/real_kalshi_combos.jsonl`: read-only inventory lines = 1,543; not single-leg ask panel.

### Empirical ask-gap percentiles by sport, stat, side, and price decile

| Group | Value | n | mean | p25 | p50 | p75 | p90 |
|---|---|---:|---:|---:|---:|---:|---:|
| Sport | NBA | 7,146 | +0.0045 | -0.0010 | +0.0035 | +0.0081 | +0.0148 |
| Sport | NCAAB | 50,112 | +0.0033 | -0.0532 | +0.0116 | +0.0699 | +0.1380 |
| Sport | NHL | 668 | +0.0034 | -0.0181 | +0.0050 | +0.0150 | +0.0229 |
| Stat | ast | 1,407 | +0.0051 | +0.0001 | +0.0043 | +0.0087 | +0.0149 |
| Stat | goals | 53 | +0.0000 | +0.0000 | +0.0000 | +0.0000 | +0.0000 |
| Stat | moneyline | 2,975 | +0.0011 | -0.0873 | +0.0042 | +0.0892 | +0.1733 |
| Stat | pts | 2,361 | +0.0040 | -0.0024 | +0.0043 | +0.0130 | +0.0165 |
| Stat | reb | 2,032 | +0.0042 | -0.0013 | +0.0034 | +0.0079 | +0.0142 |
| Stat | spread | 19,638 | -0.0050 | -0.0767 | +0.0062 | +0.0788 | +0.1610 |
| Stat | total | 27,561 | +0.0096 | -0.0399 | +0.0153 | +0.0642 | +0.1177 |
| Stat | tpm | 1,899 | +0.0048 | -0.0014 | +0.0028 | +0.0067 | +0.0132 |
| Side | NO | 35,400 | +0.0031 | -0.0349 | +0.0067 | +0.0591 | +0.1255 |
| Side | YES | 22,526 | +0.0041 | -0.0480 | +0.0059 | +0.0603 | +0.1317 |
| Price decile 0 (0.43-0.56) | proxy | 5,793 | +0.0038 | -0.0865 | +0.0017 | +0.0882 | +0.1831 |
| Price decile 1 (0.56-0.62) | proxy | 5,793 | -0.0011 | -0.0897 | -0.0021 | +0.0873 | +0.1732 |
| Price decile 2 (0.62-0.68) | proxy | 5,792 | +0.0003 | -0.0841 | -0.0040 | +0.0898 | +0.1778 |
| Price decile 3 (0.68-0.73) | proxy | 5,793 | +0.0023 | -0.0575 | +0.0067 | +0.0745 | +0.1597 |
| Price decile 4 (0.73-0.78) | proxy | 5,792 | +0.0079 | -0.0417 | +0.0088 | +0.0841 | +0.1556 |
| Price decile 5 (0.78-0.83) | proxy | 5,793 | +0.0111 | -0.0274 | +0.0127 | +0.0798 | +0.1400 |
| Price decile 6 (0.83-0.87) | proxy | 5,792 | +0.0117 | -0.0115 | +0.0150 | +0.0718 | +0.1125 |
| Price decile 7 (0.87-0.90) | proxy | 5,793 | +0.0093 | -0.0072 | +0.0129 | +0.0537 | +0.0862 |
| Price decile 8 (0.90-0.94) | proxy | 5,792 | +0.0011 | -0.0107 | +0.0070 | +0.0377 | +0.0576 |
| Price decile 9 (0.94-1.00) | proxy | 5,793 | -0.0115 | -0.0219 | +0.0007 | +0.0126 | +0.0276 |

## 2. Walk-forward ask-gap quantile model (Nov 1-27 train -> Dec 2026 test)

- Split: train n = 35,048 (2026-11-01..2026-11-27); test n = 22,878 (2026-12-01..2026-12-16); gid overlap = 0.
- Model features: sport, stat_type, side, proxy price, price bucket, dispersion proxy (joined prior CV), liquidity proxy (alt_dist). Two model families: LightGBM quantile/mean regression and hierarchical empirical cell quantiles.

| Gap predictor | n | MAE | Bias (pred-actual) | Mean pred | Mean actual | Q75 coverage |
|---|---:|---:|---:|---:|---:|---:|
| naive_zero | 22,878 | 0.0552 | +0.0028 | +0.0000 | -0.0028 | 0.420 |
| mean | 22,878 | 0.0635 | -0.0063 | -0.0091 | -0.0028 | 0.441 |
| q50 | 22,878 | 0.0619 | +0.0018 | -0.0010 | -0.0028 | 0.478 |
| q75 | 22,878 | 0.0740 | +0.0508 | +0.0480 | -0.0028 | 0.677 |
| cell_mean | 22,878 | 0.0578 | +0.0107 | +0.0079 | -0.0028 | 0.573 |
| cell_q50 | 22,878 | 0.0608 | +0.0204 | +0.0176 | -0.0028 | 0.675 |
| cell_q75 | 22,878 | 0.0963 | +0.0838 | +0.0810 | -0.0028 | 0.863 |
| cell_q90 | 22,878 | 0.1423 | +0.1382 | +0.1354 | -0.0028 | 0.944 |

## 3. Historical fixed folds (F1/F2) and forward real-ask (F3)

- Historical proxy panel: usable n = 881,685 (rows missing p_prior dropped = 0); by sport {'NBA': 779307, 'NFL': 82076, 'NHL': 20302}; by season {'2024-25': 303764, '2025-26': 295576, '2023-24': 282345}; p_prior sources {'scored_n': 351419, 'nba_rebuilt_n': 530266}.
- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; zero gid overlap (composite sport::gid), Nov 28-29 excluded.
- Variants: V0 all candidate legs; V1 GH-008 conformal gate + prior-fit calibration at proxy ask; V2 gate under ask_proxy + E[gap]; V3 gate under ask_proxy + Q75[gap]; F3 executes on actual Kalshi asks.

| Fold | Variant | n | hit | ROI post-fee % | Date CI | Gid CI | Brier | p(ROI<=0) | BH q | Holm p |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| F1 | F1_V0_all_proxy_ask | 250,169 | 0.768 | -3.04% | [-3.40%, -2.69%] | [-3.37%, -2.71%] | 0.1537 | 1.0000 | 1.0000 | 0.1868 |
| F1 | F1_V1_gate_proxy_ask | 460 | 0.885 | +6.47% | [+2.31%, +10.59%] | [+2.33%, +10.24%] | 0.0936 | 0.0030 | 0.0578 | 0.1868 |
| F1 | F1_V2_gate_Egap_effective_ask | 323 | 0.876 | +5.20% | [+0.52%, +9.35%] | [+0.09%, +9.73%] | 0.0987 | 0.0150 | 0.2225 | 0.1868 |
| F1 | F1_V3_gate_Q75gap_effective_ask | 3 | 1.000 | +30.06% | [+12.06%, +75.32%] | [+12.06%, +75.32%] | 0.0682 | 0.0010 | 0.0275 | 0.1928 |
| F1 | F1_V3b_gate_Q75gap_proxy_cost | 3 | 1.000 | +44.13% | [+21.36%, +103.25%] | [+21.36%, +103.25%] | 0.0682 | 0.0010 | 0.0275 | 0.1918 |
| F2 | F2_V0_all_proxy_ask | 243,261 | 0.766 | -2.92% | [-3.30%, -2.55%] | [-3.23%, -2.61%] | 0.1547 | 1.0000 | 1.0000 | 0.1868 |
| F2 | F2_V1_gate_proxy_ask | 682 | 0.896 | +7.45% | [+4.14%, +10.65%] | [+4.08%, +10.65%] | 0.0874 | 0.0020 | 0.0482 | 0.1868 |
| F2 | F2_V2_gate_Egap_effective_ask | 502 | 0.900 | +7.91% | [+4.25%, +11.11%] | [+4.11%, +11.15%] | 0.0830 | 0.0010 | 0.0275 | 0.1908 |
| F2 | F2_V3_gate_Q75gap_effective_ask | 3 | 0.667 | -12.29% | [-100.00%, +25.11%] | [-100.00%, +25.11%] | 0.1279 | 0.7073 | 1.0000 | 0.1868 |
| F2 | F2_V3b_gate_Q75gap_proxy_cost | 3 | 0.667 | -2.69% | [-100.00%, +38.71%] | [-100.00%, +38.71%] | 0.1279 | 0.6014 | 1.0000 | 0.1868 |
| F3 | F3_V0_all_real_ask | 7,513 | 0.820 | -3.19% | [-4.37%, -1.58%] | [-4.31%, -2.22%] | 0.1413 | 1.0000 | 1.0000 | 0.1868 |
| F3 | F3_V1_FBQ185_gate_proxy_real_ask | 7 | 0.571 | -40.65% | [-85.38%, +11.11%] | [-79.42%, -12.75%] | 0.4005 | 0.9391 | 1.0000 | 0.1868 |
| F3 | F3_V2_gate_Egap_real_ask | 1 | 1.000 | +11.11% | [+11.11%, +11.11%] | [+11.11%, +11.11%] | 0.0019 | 0.0010 | 0.0275 | 0.1878 |
| F3 | F3_V4_oracle_realask_gate | 6 | 1.000 | +11.11% | [+11.11%, +11.11%] | [+11.11%, +11.11%] | 0.0022 | 0.0010 | 0.0275 | 0.1868 |

### Cell-level results (sport, stat, side, price_bucket) — gap-Q75 gated executable slice

Cells with n >= 50; taker and maker fee sensitivities at the executable ask; date- and game-clustered 95% CIs.

| Fold | Cell | n | hit | ROI taker % | Taker date CI | Taker gid CI | ROI maker % | Maker date CI | Brier | BH q |
|---|---|---:|---:|---:|---|---|---:|---|---:|---:|
No gap-Q75 gated cell reached n >= 50 in F1, F2, or F3 (all gated slices were empty or thin).


Cell scan: 179 (fold, mode, cell) rows had n >= 50; 0 cell(s) passed the cross-fold EDGE requirement; 0 forward real-ask cell(s) had positive date-CI ROI after BH.

### Top all-legs cells by executable post-fee ROI (n >= 50; scanner only)

| Fold | Cell | n | hit | ROI taker % | Taker date CI | Taker gid CI | ROI maker % | Maker date CI | Brier | BH q |
|---|---|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | NHL|shots|NO|b00_50 | 182 | 0.500 | +5.34% | [-8.71%, +19.48%] | [-8.71%, +19.48%] | +7.61% | [-6.76%, +22.07%] | 0.2558 | 1.0000 |
| F1 | NBA|ast|NO|b00_50 | 357 | 0.501 | +2.50% | [-6.80%, +12.09%] | [-7.41%, +13.11%] | +4.64% | [-4.86%, +14.42%] | 0.2495 | 1.0000 |
| F1 | NBA|reb|YES|b80_90 | 6,646 | 0.879 | +1.46% | [+0.47%, +2.50%] | [+0.39%, +2.42%] | +1.74% | [+0.74%, +2.77%] | 0.1048 | 0.0578 |
| F1 | NBA|reb|YES|b90_95 | 4,367 | 0.943 | +0.75% | [-0.02%, +1.56%] | [-0.05%, +1.50%] | +0.75% | [-0.02%, +1.56%] | 0.0533 | 0.3994 |
| F1 | NBA|ast|YES|b70_80 | 3,543 | 0.774 | +0.39% | [-1.01%, +1.72%] | [-1.14%, +1.88%] | +1.71% | [+0.29%, +3.06%] | 0.1739 | 1.0000 |
| F1 | NBA|ast|YES|b90_95 | 2,177 | 0.935 | -0.02% | [-1.01%, +0.92%] | [-1.04%, +1.06%] | -0.02% | [-1.01%, +0.92%] | 0.0594 | 1.0000 |
| F1 | NBA|reb|YES|b70_80 | 4,755 | 0.771 | -0.09% | [-1.77%, +1.66%] | [-1.80%, +1.42%] | +1.22% | [-0.48%, +3.00%] | 0.1745 | 1.0000 |
| F1 | NBA|ast|YES|b95_100 | 1,983 | 0.978 | -0.30% | [-1.06%, +0.37%] | [-1.10%, +0.39%] | -0.30% | [-1.06%, +0.37%] | 0.0209 | 1.0000 |
| F1 | NBA|ast|YES|b80_90 | 3,831 | 0.860 | -0.39% | [-1.52%, +0.73%] | [-1.69%, +0.83%] | -0.08% | [-1.22%, +1.03%] | 0.1180 | 1.0000 |
| F1 | NBA|reb|YES|b95_100 | 3,365 | 0.974 | -0.63% | [-1.33%, -0.02%] | [-1.24%, -0.07%] | -0.63% | [-1.33%, -0.02%] | 0.0255 | 1.0000 |
| F2 | NHL|points|YES|b00_50 | 97 | 0.526 | +12.07% | [-11.04%, +34.67%] | [-11.04%, +34.67%] | +14.51% | [-9.07%, +37.60%] | 0.2572 | 1.0000 |
| F2 | NBA|ast|YES|b80_90 | 3,817 | 0.882 | +2.10% | [+0.82%, +3.20%] | [+0.79%, +3.37%] | +2.40% | [+1.11%, +3.52%] | 0.1024 | 0.0275 |
| F2 | NBA|reb|YES|b90_95 | 4,278 | 0.947 | +1.23% | [+0.59%, +1.92%] | [+0.49%, +1.90%] | +1.23% | [+0.59%, +1.92%] | 0.0492 | 0.0275 |
| F2 | NBA|reb|YES|b80_90 | 6,426 | 0.875 | +1.12% | [+0.12%, +2.02%] | [+0.18%, +2.21%] | +1.40% | [+0.41%, +2.31%] | 0.1073 | 0.2089 |
| F2 | NBA|ast|YES|b90_95 | 2,231 | 0.932 | -0.34% | [-1.51%, +0.87%] | [-1.45%, +0.73%] | -0.34% | [-1.51%, +0.87%] | 0.0625 | 1.0000 |
| F2 | NBA|pts|YES|b00_50 | 132 | 0.508 | -0.56% | [-17.39%, +17.12%] | [-19.03%, +17.86%] | +1.43% | [-15.74%, +19.46%] | 0.2568 | 1.0000 |
| F2 | NHL|points|NO|b50_70 | 750 | 0.632 | -0.66% | [-6.78%, +5.16%] | [-6.78%, +5.16%] | +0.93% | [-5.30%, +6.83%] | 0.2321 | 1.0000 |
| F2 | NBA|reb|YES|b95_100 | 3,221 | 0.973 | -0.67% | [-1.34%, -0.08%] | [-1.35%, -0.06%] | -0.67% | [-1.34%, -0.08%] | 0.0260 | 1.0000 |
| F2 | NBA|ast|YES|b70_80 | 3,322 | 0.765 | -0.77% | [-2.71%, +1.20%] | [-2.77%, +1.02%] | +0.53% | [-1.43%, +2.53%] | 0.1772 | 1.0000 |
| F2 | NBA|ast|YES|b95_100 | 2,068 | 0.974 | -0.78% | [-1.72%, +0.02%] | [-1.66%, +0.01%] | -0.78% | [-1.72%, +0.02%] | 0.0252 | 1.0000 |
| F3 | NBA|ast|YES|b50_70 | 60 | 0.717 | +12.54% | [+4.53%, +23.68%] | [-3.68%, +29.13%] | +14.33% | [+6.24%, +25.58%] | 0.2013 | 0.1578 |
| F3 | NHL|pts|NO|b80_90 | 166 | 0.880 | +0.86% | [-4.45%, +2.65%] | [-5.24%, +6.45%] | +0.98% | [-4.35%, +2.79%] | 0.1085 | 1.0000 |
| F3 | NBA|pts|YES|b80_90 | 238 | 0.874 | +0.84% | [-4.77%, +5.79%] | [-4.01%, +5.12%] | +1.05% | [-4.65%, +6.00%] | 0.1105 | 1.0000 |
| F3 | NBA|pts|NO|b90_95 | 242 | 0.930 | -0.45% | [-4.94%, +2.87%] | [-4.28%, +3.01%] | -0.44% | [-4.93%, +2.89%] | 0.0765 | 1.0000 |
| F3 | NBA|tpm|YES|b80_90 | 241 | 0.859 | -0.91% | [-4.20%, +3.46%] | [-6.52%, +4.08%] | -0.69% | [-4.01%, +3.67%] | 0.1186 | 1.0000 |
| F3 | NBA|ast|NO|b90_95 | 181 | 0.928 | -1.19% | [-4.44%, +3.25%] | [-4.66%, +2.15%] | -1.19% | [-4.44%, +3.25%] | 0.0689 | 1.0000 |
| F3 | NBA|tpm|NO|b95_100 | 109 | 0.963 | -1.62% | [-3.92%, +1.05%] | [-5.44%, +1.28%] | -1.62% | [-3.92%, +1.05%] | 0.0353 | 1.0000 |
| F3 | NBA|reb|YES|b70_80 | 259 | 0.757 | -1.70% | [-9.03%, +3.41%] | [-7.61%, +4.36%] | -0.42% | [-7.83%, +4.75%] | 0.1848 | 1.0000 |
| F3 | NBA|ast|NO|b95_100 | 106 | 0.962 | -2.09% | [-4.29%, +1.88%] | [-5.98%, +0.87%] | -2.09% | [-4.29%, +1.88%] | 0.0372 | 1.0000 |
| F3 | NBA|tpm|NO|b80_90 | 525 | 0.853 | -2.43% | [-6.67%, +2.28%] | [-6.23%, +1.00%] | -2.25% | [-6.48%, +2.45%] | 0.1223 | 1.0000 |

## 4. Pass / fail gate and multiplicity

- Multiplicity: 193 variant + cell tests; BH q<=0.05 = 8; Holm p<=0.05 = 0; min BH q = 0.0275; min Holm p = 0.1868.
- EDGE condition (positive post-fee ROI, date-clustered 95% CI > 0 across F1, F2 ask-gap-adjusted and F3 forward real asks, BH q<=0.05): passing cells = 0.
- DEPLOYABLE FIX condition (gap gating strictly improves forward real-ask ROI and Brier vs ungated FBQ-185 gate): candidates = [].

## 5. Harness verification

- frozen_evaluator eval `F2`: gate = E, cost = ask_E, n = 502; returncode = 0; out = `fbq215_work/eval/FBQ215_F2_headline_frozen.json`.
- frozen_evaluator eval `F3`: gate = V0, cost = execute_ask, n = 7513; returncode = 0; out = `fbq215_work/eval/FBQ215_F3_headline_frozen.json`.
- frozen_evaluator check-split `F2`: returncode = 0.
- frozen_evaluator check-split `F3`: returncode = 0.
- blind_recompute F3 headline: returncode = 0, result = PROMOTE_OK; output saved to `fbq215_work/fbq215_blind_recompute_f3.json`.
- Disk hygiene: 4 temporary raw prediction and split files deleted after evaluation; compact eval JSONs retained.

## 6. Mechanism, why it missed, next hypothesis

Real Kalshi asks are higher than book/model proxy asks on most high-probability prop cells, and the extra gap plus exact fees removes the residual edge; no (sport, stat, side, price_bucket) cell survives the strict positive date-CI requirement in F1, F2 ask-gap-adjusted, and F3 forward real asks.

Test maker-only resting execution at gap-adjusted ask limits with fill-probability and adverse-selection markout on forward real-ask tape, or restrict to a cell with positive real-ask gap model residual after fees.

## 7. Caveats

- Forward real-ask panels have no multi-book quote column; cross-book dispersion is proxied by joined fbq024 prior coefficient of variation (prior_sd/|prior_mean|), liquidity proxy by alt_dist.
- Historical fs_parlay_legs asks are book/consensus proxies, not executable Kalshi asks; ask-gap stress injection uses the forward Nov 1-27 empirical gap table by (sport, market, side, price_bucket) with hierarchical fallback.
- F1/F2 conformal gate margins are fit on training seasons only; F3 forward uses zero-refit prior-fit calibrator and historical margins.
- Maker sensitivity is fee-only at the ask; no fill model or queue position is claimed.

## Artifacts

- `fbq215_real_ask_calibration_bridge.py`
- `fbq215_real_ask_calibration_bridge.json`
- `fbq215_real_ask_calibration_bridge.md`
- `fbq215_work/eval/FBQ215_F2_headline_frozen.json`
- `fbq215_work/eval/FBQ215_F3_headline_frozen.json`
- `fbq215_work/fbq215_blind_recompute_f3.json`
- `fbq215_work/fbq215_headline_claims.json`
