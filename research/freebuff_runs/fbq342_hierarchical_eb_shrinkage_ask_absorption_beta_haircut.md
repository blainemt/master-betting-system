# FBQ-342 — Hierarchical Empirical-Bayes Shrinkage of Ask-Absorption Slope beta as a Continuous Adverse-Selection Haircut

Generated: 2026-12-23T18:26:16.298668 | Seed: 3162026 | Bootstrap B=1000

## Verdict
- **DEPLOYABLE FIX**
- EDGE gate: `False` (cells: 0) | DEPLOYABLE FIX gate: `True` (cells: 2)
- Raw-only (inherited FBQ-316 M2) edge cells: 4

## Method
- Reproduced FBQ-316 M2 monotonic-constrained LightGBM residual over logit market fair (SEED+23), wrapped in Temperature and Beta calibrators (fit on last 15% of train dates).
- Train-fold cell ask-absorption slope: beta(c) = Cov(p_prior - fair, ask - fair) / Var(p_prior - fair), cells = sport|stat|side|line_band, n>=100, same definition as FBQ-315.
- Hierarchical Empirical-Bayes Normal-Normal partial pooling: grand mean -> sport -> stat -> line_band for beta_EB(c) and residual bias_EB(c); method-of-moments between-level variance.
- Continuous haircut: p_adj = p_model - lambda * beta_EB(c) * max(0, p_model - p_fair). Lambda tuned strictly on chronological validation split (last 15% of train dates) over {0, 0.25, 0.50, 0.75, 1.0}.
- Comparisons: raw p_model, FBQ-315 hard mask beta(c) <= 0.15, continuous haircut p_adj, on OOS Brier/log-loss and post-fee taker/maker ROI with historical asks and stress asks (fair + +2c + beta_true * edge).
- F1/F2 walk-forward with zero gid/date overlap; Nov 28-29 excluded; F3 Dec-2026 zero-refit sanity (NBA/NHL/POOLED, common features).
- Paired date- and gid-clustered 95% bootstrap CIs (B=1000) and full-family BH + Holm over all score and ROI tests.

## Data & beta map verification
- Historical rows: 872489; F3 forward rows: 7671 (['NBA', 'NHL']).
- F1_train_vs_FBQ315: n_cells=46, spearman=1.0000, max_abs_diff=0.000025
- F2_train_vs_FBQ315: n_cells=48, spearman=1.0000, max_abs_diff=0.000047

## Multiplicity
- Tests: 1056 (ROI abs=528, ROI diff=352, score delta=176); BH q<=0.05: 195; Holm<=0.05: 0; min BH q=0.0074; min Holm p=0.8751.

## OOS ROI comparison (taker primary; historical + stress asks)
| group | fold | cal | ask_mode | lambda | raw ROI (n) | mask ROI (n) | haircut ROI (n) | haircut-raw diff [95%CI] | haircut BH q |
|---|---|---|---|---:|---:|---:|---:|---|---:|
| NBA | F1 | temperature | historical | 0.50 | +3.49% (17893) | +3.49% (17887) | +3.55% (17562) | +0.05% [-0.06%, +0.19%] | 0.6311 |
| NBA | F1 | temperature | stress | 0.50 | +3.97% (4660) | +3.92% (4650) | +4.30% (4391) | +0.32% [-0.06%, +0.69%] | 0.1892 |
| NBA | F1 | beta | historical | 1.00 | -1.11% (88250) | -1.11% (88237) | -1.03% (85870) | +0.07% [+0.01%, +0.13%] | 0.0726 |
| NBA | F1 | beta | stress | 1.00 | -2.54% (44860) | -2.55% (44846) | -2.34% (39377) | +0.20% [-0.02%, +0.43%] | 0.1861 |
| NBA | F2 | temperature | historical | 1.00 | +3.26% (20277) | +3.26% (20277) | +3.40% (19051) | +0.14% [-0.03%, +0.32%] | 0.2411 |
| NBA | F2 | temperature | stress | 1.00 | +4.03% (4442) | +4.03% (4442) | +4.39% (4193) | +0.35% [+0.01%, +0.71%] | 0.0972 |
| NBA | F2 | beta | historical | 0.00 | -1.50% (112476) | -1.49% (112472) | -1.50% (112476) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NBA | F2 | beta | stress | 0.00 | -3.83% (73355) | -3.83% (73345) | -3.83% (73355) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NFL | F1 | temperature | historical | 0.75 | +15.02% (1902) | +15.02% (1902) | +14.09% (1993) | -0.94% [-1.90%, -0.03%] | 1.0000 |
| NFL | F1 | temperature | stress | 0.75 | +17.72% (2465) | +17.72% (2465) | +17.17% (2580) | -0.55% [-1.47%, +0.43%] | 1.0000 |
| NFL | F1 | beta | historical | 0.75 | +21.74% (1491) | +21.74% (1491) | +21.57% (1616) | -0.16% [-1.50%, +1.09%] | 1.0000 |
| NFL | F1 | beta | stress | 0.75 | +20.52% (2055) | +20.52% (2055) | +19.52% (2156) | -1.00% [-1.91%, -0.00%] | 1.0000 |
| NFL | F2 | temperature | historical | 0.50 | +15.86% (42) | +15.86% (42) | +20.89% (46) | +5.03% [+1.20%, +9.72%] | 0.0726 |
| NFL | F2 | temperature | stress | 0.50 | +13.44% (546) | +13.44% (546) | +14.25% (593) | +0.80% [-1.03%, +2.45%] | 0.6546 |
| NFL | F2 | beta | historical | 0.00 | +18.03% (31) | +18.03% (31) | +18.03% (31) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NFL | F2 | beta | stress | 0.00 | +13.18% (647) | +13.18% (647) | +13.18% (647) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NHL | F1 | temperature | historical | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F1 | temperature | stress | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F1 | beta | historical | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F1 | beta | stress | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F2 | temperature | historical | 0.00 | -100.00% (1) | -100.00% (1) | -100.00% (1) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NHL | F2 | temperature | stress | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F2 | beta | historical | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F2 | beta | stress | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| POOLED | F1 | temperature | historical | 0.25 | +1.12% (10676) | +1.12% (10672) | +1.08% (10516) | -0.05% [-0.18%, +0.12%] | 1.0000 |
| POOLED | F1 | temperature | stress | 0.25 | +2.54% (1258) | +2.58% (1254) | +2.61% (1119) | +0.07% [-1.49%, +1.47%] | 1.0000 |
| POOLED | F1 | beta | historical | 1.00 | -1.70% (91528) | -1.70% (91497) | -1.69% (89489) | +0.01% [-0.08%, +0.10%] | 1.0000 |
| POOLED | F1 | beta | stress | 1.00 | -3.58% (51894) | -3.58% (51851) | -3.49% (44607) | +0.10% [-0.15%, +0.36%] | 0.7825 |
| POOLED | F2 | temperature | historical | 0.50 | +1.90% (26642) | +1.91% (26640) | +2.13% (25734) | +0.22% [+0.09%, +0.35%] | 0.0074 |
| POOLED | F2 | temperature | stress | 0.50 | +0.06% (4161) | +0.06% (4161) | -0.47% (4189) | -0.53% [-1.12%, +0.13%] | 1.0000 |
| POOLED | F2 | beta | historical | 0.00 | -1.81% (112138) | -1.81% (112131) | -1.81% (112138) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| POOLED | F2 | beta | stress | 0.00 | -4.21% (77429) | -4.22% (77413) | -4.21% (77429) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NBA | F3 | temperature | historical | 0.00 | -2.23% (796) | -2.23% (796) | -2.23% (796) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NBA | F3 | temperature | stress | 0.00 | -1.55% (208) | -1.55% (208) | -1.55% (208) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| NBA | F3 | beta | historical | 1.00 | -3.39% (3036) | -3.39% (3036) | -3.26% (2980) | +0.14% [-0.24%, +0.38%] | 0.7331 |
| NBA | F3 | beta | stress | 1.00 | -5.44% (1164) | -5.44% (1164) | -5.58% (783) | -0.14% [-1.46%, +1.96%] | 1.0000 |
| NHL | F3 | temperature | historical | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F3 | temperature | stress | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F3 | beta | historical | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| NHL | F3 | beta | stress | 0.00 | NA (0) | NA (0) | NA (0) | NA [NA, NA] | NA |
| POOLED | F3 | temperature | historical | 0.00 | -0.84% (547) | -0.84% (547) | -0.84% (547) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| POOLED | F3 | temperature | stress | 0.00 | -9.26% (35) | -9.26% (35) | -9.26% (35) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| POOLED | F3 | beta | historical | 0.00 | -3.77% (3376) | -3.77% (3376) | -3.77% (3376) | +0.00% [+0.00%, +0.00%] | 1.0000 |
| POOLED | F3 | beta | stress | 0.00 | -5.90% (1759) | -5.90% (1759) | -5.90% (1759) | +0.00% [+0.00%, +0.00%] | 1.0000 |

## OOS log-loss / Brier (all rows for raw and haircut; hard mask subset)
| group | fold | cal | ask_mode | raw Brier | haircut Brier | raw LL | haircut LL | haircut-raw LL [95% CI] | BH q |
|---|---|---|---|---:|---:|---:|---:|---|---:|
| NBA | F1 | temperature | historical | 0.159922 | 0.159922 | 0.483394 | 0.483395 | 0.000001 [-0.000002, 0.000004] | 1.0000 |
| NBA | F1 | temperature | stress | 0.159922 | 0.159922 | 0.483394 | 0.483395 | 0.000001 [-0.000002, 0.000004] | 1.0000 |
| NBA | F1 | beta | historical | 0.161591 | 0.161532 | 0.491485 | 0.491332 | -0.000153 [-0.000172, -0.000134] | 0.0114 |
| NBA | F1 | beta | stress | 0.161591 | 0.161532 | 0.491485 | 0.491332 | -0.000153 [-0.000172, -0.000134] | 0.0114 |
| NBA | F2 | temperature | historical | 0.159700 | 0.159701 | 0.482876 | 0.482883 | 0.000007 [0.000001, 0.000013] | 0.1309 |
| NBA | F2 | temperature | stress | 0.159700 | 0.159701 | 0.482876 | 0.482883 | 0.000007 [0.000001, 0.000013] | 0.1309 |
| NBA | F2 | beta | historical | 0.161629 | 0.161629 | 0.490887 | 0.490887 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NBA | F2 | beta | stress | 0.161629 | 0.161629 | 0.490887 | 0.490887 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NFL | F1 | temperature | historical | 0.239089 | 0.239069 | 0.670705 | 0.670666 | -0.000038 [-0.000061, -0.000014] | 0.0282 |
| NFL | F1 | temperature | stress | 0.239089 | 0.239069 | 0.670705 | 0.670666 | -0.000038 [-0.000061, -0.000014] | 0.0282 |
| NFL | F1 | beta | historical | 0.239481 | 0.239460 | 0.671545 | 0.671502 | -0.000043 [-0.000066, -0.000019] | 0.0114 |
| NFL | F1 | beta | stress | 0.239481 | 0.239460 | 0.671545 | 0.671502 | -0.000043 [-0.000066, -0.000019] | 0.0114 |
| NFL | F2 | temperature | historical | 0.246632 | 0.246624 | 0.686330 | 0.686314 | -0.000017 [-0.000025, -0.000008] | 0.0200 |
| NFL | F2 | temperature | stress | 0.246632 | 0.246624 | 0.686330 | 0.686314 | -0.000017 [-0.000025, -0.000008] | 0.0200 |
| NFL | F2 | beta | historical | 0.246724 | 0.246724 | 0.686530 | 0.686530 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NFL | F2 | beta | stress | 0.246724 | 0.246724 | 0.686530 | 0.686530 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F1 | temperature | historical | 0.244009 | 0.244009 | 0.680963 | 0.680963 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F1 | temperature | stress | 0.244009 | 0.244009 | 0.680963 | 0.680963 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F1 | beta | historical | 0.244045 | 0.244045 | 0.681058 | 0.681058 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F1 | beta | stress | 0.244045 | 0.244045 | 0.681058 | 0.681058 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F2 | temperature | historical | 0.240858 | 0.240858 | 0.674567 | 0.674567 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F2 | temperature | stress | 0.240858 | 0.240858 | 0.674567 | 0.674567 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F2 | beta | historical | 0.241010 | 0.241010 | 0.674888 | 0.674888 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F2 | beta | stress | 0.241010 | 0.241010 | 0.674888 | 0.674888 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| POOLED | F1 | temperature | historical | 0.169027 | 0.169027 | 0.504996 | 0.504995 | -0.000000 [-0.000002, 0.000001] | 1.0000 |
| POOLED | F1 | temperature | stress | 0.169027 | 0.169027 | 0.504996 | 0.504995 | -0.000000 [-0.000002, 0.000001] | 1.0000 |
| POOLED | F1 | beta | historical | 0.171097 | 0.171040 | 0.514106 | 0.513966 | -0.000140 [-0.000162, -0.000118] | 0.0114 |
| POOLED | F1 | beta | stress | 0.171097 | 0.171040 | 0.514106 | 0.513966 | -0.000140 [-0.000162, -0.000118] | 0.0114 |
| POOLED | F2 | temperature | historical | 0.170287 | 0.170287 | 0.507692 | 0.507692 | 0.000000 [-0.000002, 0.000003] | 1.0000 |
| POOLED | F2 | temperature | stress | 0.170287 | 0.170287 | 0.507692 | 0.507692 | 0.000000 [-0.000002, 0.000003] | 1.0000 |
| POOLED | F2 | beta | historical | 0.172239 | 0.172239 | 0.515693 | 0.515693 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| POOLED | F2 | beta | stress | 0.172239 | 0.172239 | 0.515693 | 0.515693 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NBA | F3 | temperature | historical | 0.139920 | 0.139920 | 0.447799 | 0.447799 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NBA | F3 | temperature | stress | 0.139920 | 0.139920 | 0.447799 | 0.447799 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NBA | F3 | beta | historical | 0.141004 | 0.140913 | 0.449744 | 0.449471 | -0.000273 [-0.000338, -0.000198] | 0.0114 |
| NBA | F3 | beta | stress | 0.141004 | 0.140913 | 0.449744 | 0.449471 | -0.000273 [-0.000338, -0.000198] | 0.0114 |
| NHL | F3 | temperature | historical | 0.131352 | 0.131352 | 0.426259 | 0.426259 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F3 | temperature | stress | 0.131352 | 0.131352 | 0.426259 | 0.426259 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F3 | beta | historical | 0.144668 | 0.144668 | 0.467389 | 0.467389 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| NHL | F3 | beta | stress | 0.144668 | 0.144668 | 0.467389 | 0.467389 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| POOLED | F3 | temperature | historical | 0.139319 | 0.139319 | 0.445747 | 0.445747 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| POOLED | F3 | temperature | stress | 0.139319 | 0.139319 | 0.445747 | 0.445747 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| POOLED | F3 | beta | historical | 0.140718 | 0.140718 | 0.448896 | 0.448896 | 0.000000 [0.000000, 0.000000] | 1.0000 |
| POOLED | F3 | beta | stress | 0.140718 | 0.140718 | 0.448896 | 0.448896 | 0.000000 [0.000000, 0.000000] | 1.0000 |

## Gates detail
- No EDGE cell: continuous haircut did not achieve significant positive post-fee taker ROI and significant improvement over raw in both F1 and F2 for any group x calibrator x ask_mode.
- DEPLOYABLE FIX cell: NFL/temperature/historical
- DEPLOYABLE FIX cell: NFL/temperature/stress

## Limitations
- Historical asks are consensus/book proxies, not executable Kalshi quotes.
- Dec-2026 forward asks equal fair for ~99% of rows, so F3 stress uses simulated gap and beta_true from train-fold cells; F3 is a sanity check only, not an edge certification.
- beta_EB and bias_EB are estimated from prior-based cell edge (FBQ-315 definition), not from re-fit in-sample M2 predictions on train dates.

## Artifacts
- `fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut.py`, `fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut.json`, `fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut.md`; no raw prediction dumps written; read-only derived parquet inputs only; no SQLite opened; no bets/APIs/secrets; no git push.
