# FBQ-335 — Real-Ask Spread Stress (+1c..+6c & Empirical Dec-2026 Markup) & Ticket Packaging of FBQ-316's 24 Winning Monotonic-LGBM Cells

Generated: 2026-12-23T18:41:36.078496+00:00 | Seed: 3162026 (inherited from FBQ-316 for exact reproduction) | Bootstrap B=1000 | Nov 28-29 excluded | read-only inputs, no SQLite, no bets/APIs/secrets

## Verdict
- **EDGE + DEPLOYABLE FIX**
- EDGE gate `True` — cell with post-fee ROI>0, selected_n>=50, date- and gid-clustered 95% CI lo>0 and BH q<=0.05 in BOTH F1 and F2 at the primary real-ask stress (+2c, gamma=0)
- DEPLOYABLE FIX gate `True` — packaging configuration (P2 maker / P3 cross-game combo / P4 fractional Kelly) with ROI>0, date- and gid-clustered 95% CI lo>0 and BH q<=0.05 in BOTH F1 and F2 at the primary real-ask stress
- Primary stress `s=+2c, gamma=0.0` (pre-registered real-ask additive markup; the Dec-2026 forward ask-fair quantiles are structurally 0)
- Severe stress `s=+3c, gamma=0.5`
- **Forward caveat (read before deploying):** F3 Dec-2026 zero-refit real-ask mean cell ROI@s=0 is -1.70% (NBA) / -2.00% (POOLED), while the identical base-11-only models on F1/F2 stay +3.34% / +2.67%. The feature set is not the cause (base-only ≈ 75-feature on F1/F2), so the historical-panel EDGE does **not** carry into the Dec-2026 real-ask period.

## Key findings
1. **Exact reproduction:** all 48 (cell x fold) FBQ-316 taker/band ROI rows and CIs reproduce bit-for-bit after 8dp rounding (max |n_sel diff| = 0); all reference n_test counts match (872,489 rows, 75 features).
2. **Break-even spread:** median point `s_crit` = 6.04c over 48 cell-folds (IQR 3.24-8.21c, 7 right-censored at 10c); median CI-backed `s_crit` = 3.50c; 40/48 cell-folds stay +EV at the primary +2c markup.
3. **F3 vs feature control (group-matched, ROI@s=0):** NBA -1.70% on Dec-2026 real asks vs +3.34% for the same base-11-only models on F1/F2 and +3.39% for the 75-feature models (base-only ≈ 75-feature, so feature reduction is NOT the cause); POOLED -2.00% vs +2.67% vs +2.50%. NFL has no forward rows. The ~5pp F3 drop is therefore attributable to the Dec-2026 real-ask / season-shift period, not to the reduced feature set.
4. **Packaging at +2c:** 49 (cell x package x parameter) configurations pass both folds with date- and gid-clustered CI>0 and BH q<=0.05 — P2=6, P3=3, P4=40; the packaging set is 18 cells (18 survive +2c).
5. **Multiplicity:** 4092 full-family tests, BH q<=0.05 on 2050, min BH q=0.002792; Holm cannot reject at this family size with B=1000 (see section 8).

## 1. Data audit — can a Dec-2026 ask-over-fair gap be measured at all?
| Item | Value |
|---|---|
| historical rows used (NBA/NHL/NFL, 2023-24..2025-26) | 872489 |
| full features / common features | 75 / 11 |
| Dec-2026 forward rows | 24064 |
| Dec-2026 rows with non-finite ask-fair (dropped) | 99 |
| fraction of finite forward rows with ask == fair | 100.00% |
| fraction of finite forward rows (all dates) with ask == fair | 100.00% |
| Dec-2026 ask-fair q50/q75/q90/q95 | 0.00c / 0.00c / 0.00c / 0.00c |
| Dec-2026 ask - f_p_model q50/q75/q90/q95 (supplementary) | 0.42c / 2.95c / 8.38c / 13.07c |
| Dec-2026 gap structurally zero | `True` |
| historical recorded ask-fair q50/q75/q90/q95 | 0.00c / 2.82c / 3.51c / 3.78c |

> **Audit finding.** fs_parlay_forward_legs.parquet sets fair == ask on every finite row (price_source=kalshi_ask; 99 of 24,064 Dec-2026 rows have a non-finite ask/fair and are dropped), so the Dec-2026 ask-over-fair gap is structurally 0 and cannot identify real-ask markup. The fixed {0,+1,+2,+3,+4,+6}c grid plus the historical recorded ask-fair quantiles are used as the real-ask stress instead; F3 (where ask IS the real Kalshi ask) is the genuine real-ask validation. Note ask - f_p_model is NOT zero (q90=+8.4c): that is model-vs-market disagreement, not a spread.

Empirical ask-absorption slope `cov(p_model-fair, ask-fair)/var(p_model-fair)` (diagnostic; higher = the ask absorbs more model edge):
| fold | slope |
|---|---:|
| NBA|F1 | 0.1369 |
| NBA|F2 | -0.0374 |
| NFL|F1 | -0.1333 |
| NFL|F2 | 0.0518 |
| POOLED|F1 | 0.3715 |
| POOLED|F2 | 0.1350 |

## 2. Exact F1/F2 walk-forward reproduction of FBQ-316
- Checked 48 (cell x fold) taker/band ROI rows against FBQ-316's JSON (which stores ROI rounded to 8 decimals): max |ROI diff| = 0.000000004900, max |ROI diff vs 8dp-rounded reference| = 0.000000000000, max |CI diff vs 8dp-rounded reference| = 0.000000000000, max |n_sel diff| = 0, exact = `True`.
- 75 full features (11 base + 64 `f_*`, excluding `f_p_model`/`f_p_market`), chronological 70/15/15 fit/val/cal date split with caps 40000/12000/25000, zero gid overlap and `train_max_date < test_min_date` asserted per fold.
| group | fold | n_train | n_test | train max | test min | gid overlap |
|---|---|---:|---:|---|---|---:|
| NBA | F1 | 247703 | 267498 | 2024-04-14 | 2024-10-22 | 0 |
| NBA | F2 | 515201 | 255624 | 2025-04-13 | 2025-10-21 | 0 |
| NFL | F1 | 25258 | 27136 | 2024-01-07 | 2024-09-05 | 0 |
| NFL | F2 | 52394 | 29168 | 2025-01-05 | 2025-09-04 | 0 |
| POOLED | F1 | 280923 | 300650 | 2024-04-18 | 2024-09-05 | 0 |
| POOLED | F2 | 581573 | 290916 | 2025-04-17 | 2025-09-04 | 0 |

## 3. Break-even ask-over-fair spread `s_crit` (point: ROI=0; CI: largest +c with date-clustered CI lo > 0)
| group | model | cal | band | fold | band n | s_crit (c) | s_crit CI (c) | ROI@s=0 |
|---|---|---|---|---|---:|---:|---:|---:|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 267498 | 8.20 | 4.00 | +3.75% |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 255624 | &ge;10.00 | 5.00 | +3.29% |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 114883 | 6.80 | 3.50 | +4.17% |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 114643 | 6.23 | 5.00 | +3.64% |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 267498 | 8.55 | 2.00 | +3.48% |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 255624 | &ge;10.00 | 4.00 | +2.62% |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 115432 | 6.85 | 3.50 | +4.20% |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 115396 | 6.09 | 4.00 | +3.80% |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 113288 | 7.65 | 5.00 | +3.86% |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 128485 | 5.99 | 3.00 | +1.78% |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | 267498 | 2.19 | 0.50 | +3.63% |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | 255624 | 6.40 | 5.00 | +1.12% |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 111745 | 4.59 | 2.50 | +6.31% |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 125836 | 5.39 | 4.00 | +3.10% |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 267498 | 9.50 | 6.00 | +3.49% |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 255624 | &ge;10.00 | 5.00 | +3.26% |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 115379 | 8.20 | 5.00 | +3.88% |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 114591 | 6.00 | 5.00 | +4.04% |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 267498 | 9.85 | 5.00 | +3.25% |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 255624 | &ge;10.00 | 7.00 | +3.19% |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 115838 | 8.25 | 5.00 | +3.87% |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 115307 | 6.35 | 5.00 | +4.09% |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 113829 | 8.55 | 5.00 | +4.22% |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 125988 | 5.85 | 3.50 | +1.99% |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 267498 | 3.79 | 2.50 | +3.45% |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 255624 | &ge;10.00 | 4.00 | +2.17% |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 111500 | 7.90 | 4.00 | +5.70% |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 114880 | 6.49 | 5.00 | +5.33% |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 109150 | 3.19 | 1.00 | +2.10% |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 112519 | 1.69 | 0.50 | +1.18% |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 103589 | 4.34 | 2.00 | +2.68% |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 103105 | 2.53 | 1.50 | +1.73% |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | 27136 | 2.51 | 0.50 | +9.81% |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | 29168 | 1.56 | 0.00 | +9.85% |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | 22479 | 0.75 | 0.00 | +11.45% |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | 27905 | 0.55 | 0.00 | +17.63% |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 88 | &ge;10.00 | 5.00 | +27.85% |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 233 | &ge;10.00 | 8.00 | +33.67% |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 115822 | 1.64 | 1.00 | +3.27% |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 123295 | 5.70 | 4.00 | +1.26% |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 115619 | 1.03 | 0.00 | +2.58% |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 122845 | 6.60 | 3.00 | +1.79% |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 114095 | 0.36 | 0.00 | +3.22% |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 107285 | 3.26 | 1.50 | +4.78% |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 106068 | 3.34 | 1.50 | +2.03% |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 112266 | 1.88 | 0.50 | +1.13% |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 104803 | 3.90 | 2.00 | +2.65% |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 97001 | 3.77 | 2.50 | +2.33% |

`s_crit` is found on a 10.0c grid (0.05c steps); `&ge;` marks cells whose ROI is still positive at the grid maximum (right-censored, true break-even is larger).
## 4. Post-fee taker ROI under the required additive-markup grid (date cluster)
| group | model | cal | band | fold | +0c | +1c | +2c | +3c | +4c | +6c |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +3.75% | +3.86% | +4.40% | +4.87% | +7.84% | +40.12% |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +3.29% | +3.97% | +4.14% | +3.81% | +2.51% | +3.77% |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +4.17% | +5.39% | +6.86% | +5.72% | +8.70% | +26.13% |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +3.64% | +4.18% | +3.54% | +3.13% | +2.19% | +2.51% |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +3.48% | +3.24% | +2.87% | +3.14% | +6.34% | +40.06% |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +2.62% | +3.07% | +3.83% | +3.80% | +3.40% | +3.95% |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +4.20% | +5.17% | +6.87% | +5.00% | +8.96% | +26.13% |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +3.80% | +4.37% | +3.77% | +3.06% | +2.43% | +0.71% |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3.86% | +3.94% | +4.88% | +5.48% | +7.43% | +8.56% |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +1.78% | +2.06% | +2.10% | +1.97% | +1.78% | -0.29% |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +3.63% | +2.19% | +1.19% | -1.85% | -3.26% | -6.25% |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +1.12% | +1.16% | +1.39% | +2.33% | +5.27% | +1.14% |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +6.31% | +6.19% | +7.84% | +2.57% | +15.42% | NA |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +3.10% | +3.05% | +3.04% | +3.15% | +4.39% | +0.66% |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +3.49% | +3.49% | +4.29% | +5.02% | +6.53% | +10.33% |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +3.26% | +3.86% | +4.24% | +4.04% | +3.79% | +4.11% |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +3.88% | +4.65% | +5.38% | +5.56% | +5.98% | +6.87% |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +4.04% | +4.35% | +3.61% | +3.38% | +3.08% | -0.23% |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +3.25% | +2.96% | +3.62% | +3.70% | +5.51% | +6.62% |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +3.19% | +3.05% | +3.17% | +4.15% | +4.07% | +7.33% |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +3.87% | +4.49% | +5.26% | +5.58% | +5.73% | +6.94% |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +4.09% | +4.39% | +3.81% | +3.22% | +3.43% | +2.16% |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +4.22% | +4.19% | +4.54% | +4.64% | +7.06% | +6.21% |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +1.99% | +2.46% | +3.01% | +2.72% | +1.79% | -0.99% |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +3.45% | +3.04% | +3.22% | +2.37% | +0.33% | -1.06% |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +2.17% | +1.92% | +2.07% | +4.29% | +6.97% | +5.39% |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +5.70% | +5.68% | +6.11% | +7.87% | +7.81% | +11.88% |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +5.33% | +4.73% | +3.51% | +4.50% | +5.72% | +4.87% |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2.10% | +1.24% | +0.68% | +0.10% | -0.52% | -1.67% |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +1.18% | +0.43% | -0.18% | -1.04% | -1.73% | -3.14% |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +2.68% | +1.94% | +1.34% | +0.83% | +0.18% | -0.88% |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +1.73% | +1.00% | +0.38% | -0.44% | -1.29% | -2.46% |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +9.81% | +3.60% | +1.09% | +0.16% | +0.79% | -1.60% |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +9.85% | +2.61% | -0.90% | +8.18% | +14.80% | +7.80% |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +11.45% | -3.89% | -6.86% | -0.78% | -2.59% | +15.83% |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +17.63% | +12.35% | NA | NA | NA | NA |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +27.85% | +26.13% | +24.50% | +22.88% | +21.34% | +18.14% |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +33.67% | +31.46% | +29.32% | +27.25% | +25.26% | +21.43% |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3.27% | +1.72% | -0.98% | -4.46% | +8.92% | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +1.26% | +1.90% | +2.59% | +2.96% | +4.77% | +1.88% |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +2.58% | +0.17% | +1.42% | +1.41% | NA | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +1.79% | +2.31% | +3.15% | +3.12% | +3.60% | +18.00% |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3.22% | +0.62% | -25.51% | NA | NA | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +4.78% | +6.13% | +5.98% | +9.69% | NA | NA |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2.03% | +1.26% | +0.86% | +0.20% | -0.53% | -2.32% |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +1.13% | +0.46% | -0.15% | -0.82% | -1.80% | -3.13% |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +2.65% | +2.26% | +1.40% | +0.79% | -0.11% | -1.70% |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +2.33% | +1.83% | +1.32% | +0.53% | -0.04% | -1.49% |

## 5. Empirical Dec-2026 markup + adverse-selection slope stress (date cluster)
| group | model | cal | band | fold | hist_q75 | hist_q90 | hist_q95 | fwd_q90 | g0.25_s3c | g0.50_s3c | g0.75_s3c | g0.50_s6c |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +5.50% | +6.69% | +6.78% | +3.75% | +6.50% | +13.29% | +18.59% | NA |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +3.86% | +3.15% | +2.87% | +3.29% | +3.13% | +3.47% | +4.36% | +34.10% |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +6.77% | +7.83% | +6.73% | +4.17% | +6.91% | +12.47% | +21.05% | NA |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +3.24% | +2.84% | +2.74% | +3.64% | +2.92% | +3.22% | +3.17% | NA |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +3.27% | +2.73% | +4.70% | +3.48% | +3.81% | +9.77% | +17.26% | NA |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +4.06% | +3.88% | +3.43% | +2.62% | +3.49% | +3.83% | +3.32% | +30.96% |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +6.52% | +7.08% | +6.73% | +4.20% | +7.07% | +15.22% | +21.05% | NA |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +3.21% | +3.05% | +2.77% | +3.80% | +2.73% | +3.37% | +3.41% | NA |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +5.80% | +6.31% | +8.72% | +3.86% | +8.10% | +9.87% | +10.67% | NA |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +2.09% | +1.54% | +1.67% | +1.78% | +1.45% | +1.90% | +1.70% | +4.23% |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | -1.73% | -5.93% | -6.08% | +3.63% | -5.60% | +2.91% | -0.29% | -14.96% |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +2.32% | +3.15% | +4.21% | +1.12% | +3.96% | +4.73% | +4.17% | +9.72% |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +4.25% | +6.21% | +9.87% | +6.31% | +7.71% | +3.12% | +18.50% | NA |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +2.62% | +3.51% | +3.81% | +3.10% | +4.04% | +3.85% | +2.59% | -5.80% |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +4.80% | +5.78% | +6.11% | +3.49% | +6.18% | +5.33% | +7.89% | +41.72% |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +4.01% | +3.03% | +2.75% | +3.26% | +2.64% | +4.91% | +6.26% | +34.10% |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +5.78% | +5.88% | +5.78% | +3.88% | +5.85% | +5.85% | +9.81% | NA |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +3.28% | +2.03% | +1.96% | +4.04% | +1.83% | +4.26% | +3.64% | NA |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +3.79% | +4.95% | +5.26% | +3.25% | +5.36% | +5.52% | +6.31% | +36.82% |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +4.31% | +3.47% | +3.53% | +3.19% | +3.56% | +5.29% | +5.16% | +34.10% |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +5.77% | +6.03% | +5.70% | +3.87% | +5.90% | +6.12% | +8.50% | NA |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +3.65% | +2.05% | +2.52% | +4.09% | +2.41% | +5.13% | +3.36% | NA |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +4.73% | +4.97% | +6.42% | +4.22% | +6.34% | +7.88% | +8.33% | NA |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +2.84% | +2.09% | +1.81% | +1.99% | +1.67% | +2.71% | +1.15% | +4.02% |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +2.72% | +1.98% | +0.22% | +3.45% | +0.65% | +1.48% | +0.19% | +6.70% |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +4.20% | +5.06% | +6.62% | +2.17% | +6.54% | +5.43% | +4.76% | +31.87% |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +7.66% | +8.81% | +6.97% | +5.70% | +6.94% | +13.09% | +11.06% | NA |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +4.55% | +4.93% | +5.29% | +5.33% | +5.30% | +4.04% | +7.00% | NA |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +0.17% | -0.12% | -0.39% | +2.10% | -0.29% | -0.82% | -1.31% | -3.85% |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | -0.87% | -1.38% | -1.50% | +1.18% | -1.50% | -2.03% | -2.63% | -5.07% |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +0.89% | +0.60% | +0.38% | +2.68% | +0.47% | -0.06% | -0.48% | -3.01% |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | -0.23% | -0.84% | -1.03% | +1.73% | -1.00% | -1.47% | -1.95% | -4.47% |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | -0.41% | +0.80% | +0.62% | +9.81% | -0.02% | +0.19% | -0.15% | -8.25% |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | -4.96% | +16.41% | +14.86% | +9.85% | +10.78% | +9.57% | +8.67% | +4.42% |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | -9.69% | -8.14% | -7.55% | +11.45% | -7.48% | -2.08% | +8.16% | +120.68% |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | NA | NA | NA | +17.63% | NA | NA | NA | NA |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +23.20% | +22.15% | +21.68% | +27.85% | +22.77% | +22.70% | +22.61% | +17.84% |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +27.62% | +26.21% | +25.70% | +33.67% | +27.25% | +27.25% | +27.25% | +21.40% |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | -1.83% | -0.47% | +3.31% | +3.27% | +1.57% | +21.76% | NA | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3.10% | +3.51% | +4.65% | +1.26% | +4.30% | +6.25% | +6.98% | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +5.29% | NA | NA | +2.58% | NA | NA | NA | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3.05% | +1.53% | +1.38% | +1.79% | +1.36% | +5.37% | +7.77% | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | NA | NA | NA | +3.22% | NA | NA | NA | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +5.88% | +17.20% | NA | +4.78% | NA | NA | NA | NA |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +0.30% | -0.15% | -0.36% | +2.03% | -0.32% | -0.89% | -1.33% | -4.40% |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | -0.78% | -1.34% | -1.56% | +1.13% | -1.52% | -2.12% | -2.58% | -4.86% |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +0.87% | +0.42% | +0.11% | +2.65% | +0.21% | -0.58% | -1.03% | -3.76% |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +0.69% | +0.23% | -0.04% | +2.33% | +0.11% | -0.36% | -0.78% | -3.04% |

Selected CI detail (date cluster) for the primary +2c and severe +3c|gamma=0.50 stresses:
| group | model | cal | band | fold | stress | n | ROI | date 95% CI | gid 95% CI | BH q(date) |
|---|---|---|---|---|---|---:|---:|---|---|---:|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +2c | 2988 | +4.40% | [+1.76%, +6.74%] | [+1.81%, +7.14%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +3c|g=0.50 | 112 | +13.29% | [+3.11%, +22.17%] | [+2.94%, +21.55%] | 0.0126 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +2c | 5055 | +4.14% | [+2.65%, +5.61%] | [+2.76%, +5.51%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +3c|g=0.50 | 1031 | +3.47% | [+0.54%, +6.19%] | [+0.64%, +6.59%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +2c | 1452 | +6.86% | [+4.45%, +9.05%] | [+4.61%, +9.20%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.50 | 48 | +12.47% | [+0.29%, +20.40%] | [-0.05%, +20.33%] | 0.0434 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +2c | 4230 | +3.54% | [+2.08%, +5.06%] | [+2.19%, +4.82%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.50 | 833 | +3.22% | [+0.34%, +6.01%] | [+0.58%, +6.09%] | 0.0267 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +2c | 3852 | +2.87% | [+0.24%, +5.41%] | [+0.24%, +5.39%] | 0.0335 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +3c|g=0.50 | 137 | +9.77% | [+1.01%, +18.19%] | [+0.49%, +18.33%] | 0.0335 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +2c | 5521 | +3.83% | [+2.22%, +5.37%] | [+2.34%, +5.34%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +3c|g=0.50 | 1046 | +3.83% | [+0.69%, +6.88%] | [+0.75%, +7.15%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +2c | 1397 | +6.87% | [+4.30%, +9.13%] | [+4.58%, +9.21%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +3c|g=0.50 | 48 | +15.22% | [+6.99%, +20.60%] | [+7.69%, +20.58%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +2c | 4047 | +3.77% | [+2.28%, +5.30%] | [+2.42%, +5.11%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +3c|g=0.50 | 798 | +3.37% | [+0.37%, +6.19%] | [+0.77%, +6.29%] | 0.0233 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +2c | 2069 | +4.88% | [+2.98%, +6.82%] | [+3.19%, +6.68%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 141 | +9.87% | [+3.89%, +15.06%] | [+3.80%, +15.18%] | 0.0047 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +2c | 7269 | +2.10% | [+0.99%, +3.31%] | [+1.10%, +3.15%] | 0.0047 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 1129 | +1.90% | [-0.59%, +4.22%] | [-0.60%, +4.56%] | 0.1016 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +2c | 2710 | +1.19% | [-2.14%, +4.60%] | [-2.05%, +4.41%] | 0.3728 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +3c|g=0.50 | 129 | +2.91% | [-9.45%, +12.74%] | [-8.31%, +14.65%] | 0.4514 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +2c | 6701 | +1.39% | [-0.15%, +2.87%] | [-0.12%, +2.83%] | 0.0659 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +3c|g=0.50 | 608 | +4.73% | [+0.88%, +8.73%] | [+0.07%, +9.34%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +2c | 391 | +7.84% | [+3.51%, +11.54%] | [+3.79%, +11.87%] | 0.0047 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 7 | +3.12% | [-39.96%, +21.84%] | [-39.86%, +21.93%] | 0.5258 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +2c | 3351 | +3.04% | [+1.50%, +4.65%] | [+1.42%, +4.66%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 360 | +3.85% | [-0.80%, +8.42%] | [-1.62%, +8.80%] | 0.0938 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +2c | 4515 | +4.29% | [+2.37%, +6.21%] | [+2.32%, +6.22%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +3c|g=0.50 | 543 | +5.33% | [+1.28%, +8.82%] | [+0.90%, +9.23%] | 0.0181 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +2c | 4618 | +4.24% | [+2.72%, +5.63%] | [+2.80%, +5.69%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +3c|g=0.50 | 710 | +4.91% | [+1.94%, +7.65%] | [+1.88%, +7.92%] | 0.0087 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +2c | 2777 | +5.38% | [+3.39%, +7.08%] | [+3.74%, +7.00%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.50 | 365 | +5.85% | [+1.32%, +9.76%] | [+1.20%, +10.15%] | 0.0163 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +2c | 3672 | +3.61% | [+2.09%, +5.12%] | [+2.16%, +5.00%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.50 | 577 | +4.26% | [+1.18%, +7.13%] | [+1.42%, +7.09%] | 0.0145 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +2c | 5354 | +3.62% | [+1.35%, +5.64%] | [+1.62%, +5.61%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +3c|g=0.50 | 568 | +5.52% | [+0.98%, +9.20%] | [+0.97%, +9.59%] | 0.0198 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +2c | 5377 | +3.17% | [+1.58%, +4.75%] | [+1.57%, +4.89%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +3c|g=0.50 | 729 | +5.29% | [+2.09%, +8.21%] | [+1.98%, +8.60%] | 0.0087 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +2c | 2706 | +5.26% | [+3.22%, +6.95%] | [+3.55%, +6.98%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +3c|g=0.50 | 366 | +6.12% | [+1.24%, +10.06%] | [+1.14%, +10.33%] | 0.0126 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +2c | 3513 | +3.81% | [+2.23%, +5.31%] | [+2.29%, +5.20%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +3c|g=0.50 | 551 | +5.13% | [+1.96%, +8.09%] | [+2.16%, +8.04%] | 0.0087 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +2c | 3180 | +4.54% | [+2.83%, +6.01%] | [+3.10%, +6.01%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 291 | +7.88% | [+2.93%, +11.89%] | [+2.84%, +12.29%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +2c | 5365 | +3.01% | [+1.79%, +4.28%] | [+1.73%, +4.20%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 803 | +2.71% | [+0.01%, +5.16%] | [-0.07%, +5.45%] | 0.0450 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +2c | 3939 | +3.22% | [+0.81%, +5.64%] | [+0.91%, +5.68%] | 0.0106 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +3c|g=0.50 | 343 | +1.48% | [-5.10%, +7.50%] | [-5.25%, +8.10%] | 0.4514 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +2c | 4063 | +2.07% | [+0.23%, +4.04%] | [-0.06%, +3.97%] | 0.0284 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +3c|g=0.50 | 342 | +5.43% | [-0.01%, +10.69%] | [-0.42%, +11.18%] | 0.0482 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +2c | 1162 | +6.11% | [+3.43%, +8.49%] | [+3.68%, +8.54%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 92 | +13.09% | [+5.92%, +19.10%] | [+6.03%, +19.28%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +2c | 1704 | +3.51% | [+1.20%, +5.71%] | [+1.30%, +5.47%] | 0.0047 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 149 | +4.04% | [-2.69%, +10.01%] | [-2.62%, +10.58%] | 0.1887 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2c | 16589 | +0.68% | [-0.43%, +1.66%] | [-0.28%, +1.61%] | 0.1926 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 11281 | -0.82% | [-2.17%, +0.31%] | [-1.99%, +0.34%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +2c | 21541 | -0.18% | [-0.89%, +0.68%] | [-0.91%, +0.55%] | 0.8658 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 14303 | -2.03% | [-3.00%, -0.96%] | [-3.02%, -1.06%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +2c | 12947 | +1.34% | [+0.13%, +2.40%] | [+0.25%, +2.36%] | 0.0301 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 8708 | -0.06% | [-1.61%, +1.19%] | [-1.44%, +1.24%] | 0.7449 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +2c | 16812 | +0.38% | [-0.36%, +1.28%] | [-0.41%, +1.17%] | 0.2348 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 11054 | -1.47% | [-2.51%, -0.28%] | [-2.61%, -0.42%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +2c | 937 | +1.09% | [-4.73%, +6.21%] | [-5.43%, +8.12%] | 0.4978 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +3c|g=0.50 | 320 | +0.19% | [-7.26%, +7.71%] | [-7.41%, +7.50%] | 0.6044 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +2c | 47 | -0.90% | [-13.47%, +12.28%] | [-19.10%, +16.40%] | 0.7505 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +3c|g=0.50 | 5 | +9.57% | [+5.95%, +14.57%] | [+5.95%, +14.55%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +2c | 285 | -6.86% | [-19.18%, +5.03%] | [-18.44%, +5.17%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +3c|g=0.50 | 71 | -2.08% | [-24.94%, +21.93%] | [-28.64%, +27.59%] | 0.7396 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +2c | 0 | NA | [NA, NA] | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +3c|g=0.50 | 0 | NA | [NA, NA] | [NA, NA] | NA |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2c | 87 | +24.50% | [+5.19%, +38.43%] | [+9.52%, +37.86%] | 0.0215 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 87 | +22.70% | [+4.06%, +36.07%] | [+8.04%, +35.64%] | 0.0284 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +2c | 233 | +29.32% | [+16.89%, +41.29%] | [+15.96%, +40.12%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 233 | +27.25% | [+15.10%, +38.85%] | [+14.30%, +37.78%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +2c | 758 | -0.98% | [-4.13%, +2.42%] | [-4.44%, +2.60%] | 0.9025 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 9 | +21.76% | [+21.59%, +21.97%] | [+21.59%, +21.96%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +2c | 4235 | +2.59% | [+1.28%, +3.96%] | [+1.21%, +3.83%] | 0.0047 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 222 | +6.25% | [+1.42%, +11.22%] | [+0.93%, +11.27%] | 0.0215 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +2c | 268 | +1.42% | [-4.59%, +6.96%] | [-4.08%, +6.87%] | 0.4189 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 0 | NA | [NA, NA] | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +2c | 3051 | +3.15% | [+1.80%, +4.49%] | [+1.65%, +4.68%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 99 | +5.37% | [-1.84%, +11.78%] | [-2.27%, +12.14%] | 0.1120 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +2c | 5 | -25.51% | [-100.00%, +24.26%] | [-100.00%, +24.30%] | 0.9982 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 0 | NA | [NA, NA] | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +2c | 117 | +5.98% | [-1.34%, +12.94%] | [-0.30%, +11.89%] | 0.0815 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 0 | NA | [NA, NA] | [NA, NA] | NA |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2c | 16374 | +0.86% | [-0.15%, +1.84%] | [-0.09%, +1.83%] | 0.0799 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 11280 | -0.89% | [-2.18%, +0.30%] | [-2.10%, +0.22%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +2c | 20312 | -0.15% | [-0.92%, +0.65%] | [-0.96%, +0.68%] | 0.8223 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 13470 | -2.12% | [-3.09%, -1.14%] | [-3.13%, -1.05%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +2c | 12996 | +1.40% | [+0.19%, +2.54%] | [+0.33%, +2.44%] | 0.0233 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 8979 | -0.58% | [-2.06%, +0.77%] | [-1.86%, +0.66%] | 0.9657 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +2c | 13295 | +1.32% | [+0.46%, +2.23%] | [+0.37%, +2.22%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 8820 | -0.36% | [-1.39%, +0.69%] | [-1.52%, +0.77%] | 0.9396 |

Empirical-markup / adverse-slope full detail (every cell-fold, date cluster):
| group | model | cal | band | fold | stress | n | ROI | date 95% CI | BH q |
|---|---|---|---|---|---|---:|---:|---|---:|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | Dec-26 q50=0.00c * | 15810 | +3.75% | [+2.47%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | Dec-26 q75=0.00c * | 15810 | +3.75% | [+2.47%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | Dec-26 q90=0.00c * | 15810 | +3.75% | [+2.47%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | Dec-26 q95=0.00c * | 15810 | +3.75% | [+2.47%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | hist q50=0.00c | 15810 | +3.75% | [+2.47%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | hist q75=2.82c | 1061 | +5.50% | [+1.93%, +8.74%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | hist q90=3.51c | 371 | +6.69% | [+1.75%, +11.07%] | 0.0145 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | hist q95=3.78c | 284 | +6.78% | [+1.16%, +12.18%] | 0.0181 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +3c|g=0.25 | 291 | +6.50% | [+0.96%, +11.99%] | 0.0250 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +6c|g=0.25 | 1 | +44.80% | [+44.80%, +44.80%] | 0.0041 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +3c|g=0.50 | 112 | +13.29% | [+3.11%, +22.17%] | 0.0126 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +3c|g=0.75 | 38 | +18.59% | [+1.90%, +30.42%] | 0.0352 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | Dec-26 q50=0.00c * | 21109 | +3.29% | [+2.49%, +4.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | Dec-26 q75=0.00c * | 21109 | +3.29% | [+2.49%, +4.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | Dec-26 q90=0.00c * | 21109 | +3.29% | [+2.49%, +4.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | Dec-26 q95=0.00c * | 21109 | +3.29% | [+2.49%, +4.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | hist q50=0.00c | 21109 | +3.29% | [+2.49%, +4.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | hist q75=2.82c | 3373 | +3.86% | [+2.12%, +5.55%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | hist q90=3.51c | 2225 | +3.15% | [+1.14%, +5.08%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | hist q95=3.78c | 1827 | +2.87% | [+0.67%, +4.94%] | 0.0163 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +3c|g=0.25 | 1892 | +3.13% | [+1.00%, +5.16%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +6c|g=0.25 | 42 | +9.25% | [-3.00%, +20.38%] | 0.1150 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +3c|g=0.50 | 1031 | +3.47% | [+0.54%, +6.19%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +6c|g=0.50 | 2 | +34.10% | [+29.13%, +39.47%] | 0.0031 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +3c|g=0.75 | 544 | +4.36% | [+0.79%, +7.61%] | 0.0250 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | Dec-26 q50=0.00c * | 7536 | +4.17% | [+3.17%, +5.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | Dec-26 q75=0.00c * | 7536 | +4.17% | [+3.17%, +5.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | Dec-26 q90=0.00c * | 7536 | +4.17% | [+3.17%, +5.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | Dec-26 q95=0.00c * | 7536 | +4.17% | [+3.17%, +5.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | hist q50=0.00c | 7536 | +4.17% | [+3.17%, +5.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | hist q75=2.82c | 532 | +6.77% | [+2.90%, +10.29%] | 0.0047 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | hist q90=3.51c | 178 | +7.83% | [+1.83%, +13.15%] | 0.0233 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | hist q95=3.78c | 136 | +6.73% | [-1.17%, +13.64%] | 0.0799 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.25 | 138 | +6.91% | [-0.99%, +13.72%] | 0.0723 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.50 | 48 | +12.47% | [+0.29%, +20.40%] | 0.0434 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.75 | 10 | +21.05% | [+19.30%, +22.77%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | Dec-26 q50=0.00c * | 11495 | +3.64% | [+2.91%, +4.38%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | Dec-26 q75=0.00c * | 11495 | +3.64% | [+2.91%, +4.38%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | Dec-26 q90=0.00c * | 11495 | +3.64% | [+2.91%, +4.38%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | Dec-26 q95=0.00c * | 11495 | +3.64% | [+2.91%, +4.38%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | hist q50=0.00c | 11495 | +3.64% | [+2.91%, +4.38%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | hist q75=2.82c | 2839 | +3.24% | [+1.58%, +4.93%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | hist q90=3.51c | 1835 | +2.84% | [+0.82%, +4.78%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | hist q95=3.78c | 1498 | +2.74% | [+0.71%, +4.78%] | 0.0163 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.25 | 1558 | +2.92% | [+0.97%, +4.96%] | 0.0087 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +6c|g=0.25 | 27 | -2.46% | [-18.68%, +13.20%] | 0.7945 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.50 | 833 | +3.22% | [+0.34%, +6.01%] | 0.0267 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.75 | 443 | +3.17% | [-0.80%, +6.67%] | 0.0969 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | Dec-26 q50=0.00c * | 17783 | +3.48% | [+2.27%, +4.78%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | Dec-26 q75=0.00c * | 17783 | +3.48% | [+2.27%, +4.78%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | Dec-26 q90=0.00c * | 17783 | +3.48% | [+2.27%, +4.78%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | Dec-26 q95=0.00c * | 17783 | +3.48% | [+2.27%, +4.78%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | hist q50=0.00c | 17783 | +3.48% | [+2.27%, +4.78%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | hist q75=2.82c | 1489 | +3.27% | [-0.34%, +6.56%] | 0.0799 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | hist q90=3.51c | 535 | +2.73% | [-2.89%, +7.52%] | 0.2734 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | hist q95=3.78c | 351 | +4.70% | [-1.46%, +10.17%] | 0.1089 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +3c|g=0.25 | 372 | +3.81% | [-2.44%, +9.23%] | 0.1845 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +6c|g=0.25 | 2 | +39.69% | [+39.69%, +39.69%] | 0.0041 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +3c|g=0.50 | 137 | +9.77% | [+1.01%, +18.19%] | 0.0335 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +3c|g=0.75 | 46 | +17.26% | [+3.23%, +28.71%] | 0.0267 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | Dec-26 q50=0.00c * | 29258 | +2.62% | [+1.75%, +3.51%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | Dec-26 q75=0.00c * | 29258 | +2.62% | [+1.75%, +3.51%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | Dec-26 q90=0.00c * | 29258 | +2.62% | [+1.75%, +3.51%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | Dec-26 q95=0.00c * | 29258 | +2.62% | [+1.75%, +3.51%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | hist q50=0.00c | 29258 | +2.62% | [+1.75%, +3.51%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | hist q75=2.82c | 3385 | +4.06% | [+2.27%, +5.74%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | hist q90=3.51c | 2214 | +3.88% | [+1.83%, +5.91%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | hist q95=3.78c | 1854 | +3.43% | [+1.21%, +5.50%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +3c|g=0.25 | 1900 | +3.49% | [+1.20%, +5.56%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +6c|g=0.25 | 48 | +12.37% | [+0.95%, +22.65%] | 0.0284 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +3c|g=0.50 | 1046 | +3.83% | [+0.69%, +6.88%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +6c|g=0.50 | 6 | +30.96% | [+25.89%, +36.44%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +3c|g=0.75 | 570 | +3.32% | [-0.40%, +6.80%] | 0.0707 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +6c|g=0.75 | 1 | +26.68% | [+26.68%, +26.68%] | 0.0041 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | Dec-26 q50=0.00c * | 7192 | +4.20% | [+3.18%, +5.17%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | Dec-26 q75=0.00c * | 7192 | +4.20% | [+3.18%, +5.17%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | Dec-26 q90=0.00c * | 7192 | +4.20% | [+3.18%, +5.17%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | Dec-26 q95=0.00c * | 7192 | +4.20% | [+3.18%, +5.17%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | hist q50=0.00c | 7192 | +4.20% | [+3.18%, +5.17%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | hist q75=2.82c | 529 | +6.52% | [+2.59%, +10.12%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | hist q90=3.51c | 184 | +7.08% | [+1.06%, +12.34%] | 0.0301 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | hist q95=3.78c | 135 | +6.73% | [-1.07%, +13.72%] | 0.0785 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +3c|g=0.25 | 138 | +7.07% | [-0.70%, +13.86%] | 0.0659 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +3c|g=0.50 | 48 | +15.22% | [+6.99%, +20.60%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +3c|g=0.75 | 10 | +21.05% | [+19.30%, +22.77%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | Dec-26 q50=0.00c * | 11080 | +3.80% | [+3.00%, +4.62%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | Dec-26 q75=0.00c * | 11080 | +3.80% | [+3.00%, +4.62%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | Dec-26 q90=0.00c * | 11080 | +3.80% | [+3.00%, +4.62%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | Dec-26 q95=0.00c * | 11080 | +3.80% | [+3.00%, +4.62%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | hist q50=0.00c | 11080 | +3.80% | [+3.00%, +4.62%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | hist q75=2.82c | 2718 | +3.21% | [+1.49%, +5.00%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | hist q90=3.51c | 1761 | +3.05% | [+1.01%, +4.98%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | hist q95=3.78c | 1451 | +2.77% | [+0.58%, +4.81%] | 0.0181 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +3c|g=0.25 | 1491 | +2.73% | [+0.56%, +4.79%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +6c|g=0.25 | 26 | -3.15% | [-19.52%, +13.11%] | 0.8305 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +3c|g=0.50 | 798 | +3.37% | [+0.37%, +6.19%] | 0.0233 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +3c|g=0.75 | 429 | +3.41% | [-0.58%, +6.95%] | 0.0815 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q50=0.00c * | 9067 | +3.86% | [+3.04%, +4.69%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q75=0.00c * | 9067 | +3.86% | [+3.04%, +4.69%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q90=0.00c * | 9067 | +3.86% | [+3.04%, +4.69%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q95=0.00c * | 9067 | +3.86% | [+3.04%, +4.69%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q50=0.00c | 9067 | +3.86% | [+3.04%, +4.69%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q75=2.82c | 835 | +5.80% | [+2.55%, +8.90%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q90=3.51c | 383 | +6.31% | [+1.56%, +10.37%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q95=3.78c | 299 | +8.72% | [+4.64%, +12.51%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.25 | 305 | +8.10% | [+3.97%, +11.76%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.25 | 3 | +18.39% | [+18.29%, +18.58%] | 0.0029 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 141 | +9.87% | [+3.89%, +15.06%] | 0.0047 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.75 | 56 | +10.67% | [+1.79%, +17.50%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q50=0.00c * | 20063 | +1.78% | [+1.12%, +2.45%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q75=0.00c * | 20063 | +1.78% | [+1.12%, +2.45%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q90=0.00c * | 20063 | +1.78% | [+1.12%, +2.45%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q95=0.00c * | 20063 | +1.78% | [+1.12%, +2.45%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q50=0.00c | 20063 | +1.78% | [+1.12%, +2.45%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q75=2.82c | 4062 | +2.09% | [+0.74%, +3.44%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q90=3.51c | 2381 | +1.54% | [-0.30%, +3.31%] | 0.0845 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q95=3.78c | 1916 | +1.67% | [-0.28%, +3.49%] | 0.0753 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.25 | 1996 | +1.45% | [-0.49%, +3.31%] | 0.1181 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.25 | 75 | -3.86% | [-16.41%, +7.35%] | 0.9134 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 1129 | +1.90% | [-0.59%, +4.22%] | 0.1016 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.50 | 18 | +4.23% | [-19.63%, +25.27%] | 0.4250 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.75 | 607 | +1.70% | [-1.62%, +4.90%] | 0.2202 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.75 | 4 | +24.85% | [+23.84%, +26.68%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | Dec-26 q50=0.00c * | 12904 | +3.63% | [+2.21%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | Dec-26 q75=0.00c * | 12904 | +3.63% | [+2.21%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | Dec-26 q90=0.00c * | 12904 | +3.63% | [+2.21%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | Dec-26 q95=0.00c * | 12904 | +3.63% | [+2.21%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | hist q50=0.00c | 12904 | +3.63% | [+2.21%, +5.09%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | hist q75=2.82c | 1232 | -1.73% | [-6.64%, +3.24%] | 0.9657 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | hist q90=3.51c | 533 | -5.93% | [-13.36%, +0.81%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | hist q95=3.78c | 355 | -6.08% | [-13.94%, +1.52%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +3c|g=0.25 | 376 | -5.60% | [-13.10%, +1.85%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +6c|g=0.25 | 7 | -4.25% | [-100.00%, +30.27%] | 0.7656 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +3c|g=0.50 | 129 | +2.91% | [-9.45%, +12.74%] | 0.4514 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +6c|g=0.50 | 4 | -14.96% | [-100.00%, +32.98%] | 0.9154 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +3c|g=0.75 | 46 | -0.29% | [-23.00%, +16.17%] | 0.7108 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | Dec-26 q50=0.00c * | 29123 | +1.12% | [+0.34%, +1.91%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | Dec-26 q75=0.00c * | 29123 | +1.12% | [+0.34%, +1.91%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | Dec-26 q90=0.00c * | 29123 | +1.12% | [+0.34%, +1.91%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | Dec-26 q95=0.00c * | 29123 | +1.12% | [+0.34%, +1.91%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | hist q50=0.00c | 29123 | +1.12% | [+0.34%, +1.91%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | hist q75=2.82c | 3072 | +2.32% | [+0.52%, +4.29%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | hist q90=3.51c | 1584 | +3.15% | [+0.62%, +5.82%] | 0.0163 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | hist q95=3.78c | 1198 | +4.21% | [+1.41%, +7.03%] | 0.0067 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +3c|g=0.25 | 1256 | +3.96% | [+1.24%, +6.65%] | 0.0087 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +6c|g=0.25 | 53 | +2.99% | [-14.42%, +17.93%] | 0.4878 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +3c|g=0.50 | 608 | +4.73% | [+0.88%, +8.73%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +6c|g=0.50 | 14 | +9.72% | [-20.17%, +29.99%] | 0.3083 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +3c|g=0.75 | 327 | +4.17% | [-1.63%, +9.93%] | 0.1390 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +6c|g=0.75 | 1 | +26.68% | [+26.68%, +26.68%] | 0.0041 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q50=0.00c * | 3582 | +6.31% | [+5.00%, +7.61%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q75=0.00c * | 3582 | +6.31% | [+5.00%, +7.61%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q90=0.00c * | 3582 | +6.31% | [+5.00%, +7.61%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q95=0.00c * | 3582 | +6.31% | [+5.00%, +7.61%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | hist q50=0.00c | 3582 | +6.31% | [+5.00%, +7.61%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | hist q75=2.82c | 151 | +4.25% | [-2.60%, +10.36%] | 0.1857 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | hist q90=3.51c | 51 | +6.21% | [-3.94%, +15.50%] | 0.2010 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | hist q95=3.78c | 35 | +9.87% | [-2.60%, +20.19%] | 0.0845 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.25 | 39 | +7.71% | [-4.68%, +17.31%] | 0.1390 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 7 | +3.12% | [-39.96%, +21.84%] | 0.5258 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.75 | 1 | +18.50% | [+18.50%, +18.50%] | 0.0041 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q50=0.00c * | 11817 | +3.10% | [+2.21%, +4.06%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q75=0.00c * | 11817 | +3.10% | [+2.21%, +4.06%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q90=0.00c * | 11817 | +3.10% | [+2.21%, +4.06%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q95=0.00c * | 11817 | +3.10% | [+2.21%, +4.06%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | hist q50=0.00c | 11817 | +3.10% | [+2.21%, +4.06%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | hist q75=2.82c | 1674 | +2.62% | [+0.45%, +4.74%] | 0.0106 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | hist q90=3.51c | 929 | +3.51% | [+1.01%, +6.05%] | 0.0198 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | hist q95=3.78c | 704 | +3.81% | [+0.79%, +6.66%] | 0.0163 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.25 | 747 | +4.04% | [+1.01%, +6.82%] | 0.0087 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.25 | 32 | -1.77% | [-20.39%, +14.13%] | 0.7340 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 360 | +3.85% | [-0.80%, +8.42%] | 0.0938 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.50 | 8 | -5.80% | [-46.45%, +26.36%] | 0.7589 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.75 | 190 | +2.59% | [-4.46%, +8.68%] | 0.3844 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.75 | 1 | +26.68% | [+26.68%, +26.68%] | 0.0041 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | Dec-26 q50=0.00c * | 17893 | +3.49% | [+2.31%, +4.68%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | Dec-26 q75=0.00c * | 17893 | +3.49% | [+2.31%, +4.68%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | Dec-26 q90=0.00c * | 17893 | +3.49% | [+2.31%, +4.68%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | Dec-26 q95=0.00c * | 17893 | +3.49% | [+2.31%, +4.68%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | hist q50=0.00c | 17893 | +3.49% | [+2.31%, +4.68%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | hist q75=2.82c | 2348 | +4.80% | [+2.26%, +7.00%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | hist q90=3.51c | 1336 | +5.78% | [+2.84%, +8.35%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | hist q95=3.78c | 1062 | +6.11% | [+2.72%, +9.03%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +3c|g=0.25 | 1100 | +6.18% | [+2.91%, +9.14%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +6c|g=0.25 | 18 | +15.59% | [-14.13%, +32.95%] | 0.1778 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +3c|g=0.50 | 543 | +5.33% | [+1.28%, +8.82%] | 0.0181 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +6c|g=0.50 | 1 | +41.72% | [+41.72%, +41.72%] | 0.0041 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +3c|g=0.75 | 264 | +7.89% | [+2.59%, +12.67%] | 0.0087 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | Dec-26 q50=0.00c * | 20277 | +3.26% | [+2.32%, +4.16%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | Dec-26 q75=0.00c * | 20277 | +3.26% | [+2.32%, +4.16%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | Dec-26 q90=0.00c * | 20277 | +3.26% | [+2.32%, +4.16%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | Dec-26 q95=0.00c * | 20277 | +3.26% | [+2.32%, +4.16%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | hist q50=0.00c | 20277 | +3.26% | [+2.32%, +4.16%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | hist q75=2.82c | 2764 | +4.01% | [+2.09%, +5.90%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | hist q90=3.51c | 1638 | +3.03% | [+0.45%, +5.28%] | 0.0215 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | hist q95=3.78c | 1316 | +2.75% | [+0.19%, +5.27%] | 0.0369 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +3c|g=0.25 | 1371 | +2.64% | [+0.12%, +5.10%] | 0.0402 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +6c|g=0.25 | 18 | +11.98% | [-9.05%, +28.66%] | 0.1831 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +3c|g=0.50 | 710 | +4.91% | [+1.94%, +7.65%] | 0.0087 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +6c|g=0.50 | 2 | +34.10% | [+29.13%, +39.47%] | 0.0031 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +3c|g=0.75 | 358 | +6.26% | [+2.35%, +10.11%] | 0.0047 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | Dec-26 q50=0.00c * | 9195 | +3.88% | [+2.95%, +4.76%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | Dec-26 q75=0.00c * | 9195 | +3.88% | [+2.95%, +4.76%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | Dec-26 q90=0.00c * | 9195 | +3.88% | [+2.95%, +4.76%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | Dec-26 q95=0.00c * | 9195 | +3.88% | [+2.95%, +4.76%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | hist q50=0.00c | 9195 | +3.88% | [+2.95%, +4.76%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | hist q75=2.82c | 1733 | +5.78% | [+3.38%, +7.88%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | hist q90=3.51c | 1007 | +5.88% | [+2.79%, +8.67%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | hist q95=3.78c | 785 | +5.78% | [+2.30%, +8.97%] | 0.0047 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.25 | 819 | +5.85% | [+2.40%, +9.02%] | 0.0047 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +6c|g=0.25 | 7 | +19.93% | [+18.29%, +20.99%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.50 | 365 | +5.85% | [+1.32%, +9.76%] | 0.0163 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +3c|g=0.75 | 163 | +9.81% | [+3.74%, +15.07%] | 0.0067 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | Dec-26 q50=0.00c * | 10369 | +4.04% | [+3.23%, +4.85%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | Dec-26 q75=0.00c * | 10369 | +4.04% | [+3.23%, +4.85%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | Dec-26 q90=0.00c * | 10369 | +4.04% | [+3.23%, +4.85%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | Dec-26 q95=0.00c * | 10369 | +4.04% | [+3.23%, +4.85%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | hist q50=0.00c | 10369 | +4.04% | [+3.23%, +4.85%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | hist q75=2.82c | 2259 | +3.28% | [+1.45%, +5.22%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | hist q90=3.51c | 1312 | +2.03% | [-0.38%, +4.22%] | 0.0799 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | hist q95=3.78c | 1041 | +1.96% | [-0.42%, +4.35%] | 0.0845 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.25 | 1093 | +1.83% | [-0.41%, +4.07%] | 0.1120 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +6c|g=0.25 | 9 | -6.49% | [-35.20%, +21.31%] | 0.8102 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.50 | 577 | +4.26% | [+1.18%, +7.13%] | 0.0145 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +3c|g=0.75 | 289 | +3.64% | [-0.19%, +7.50%] | 0.0628 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | platt | all | F1 | Dec-26 q50=0.00c * | 19950 | +3.25% | [+2.14%, +4.40%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | Dec-26 q75=0.00c * | 19950 | +3.25% | [+2.14%, +4.40%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | Dec-26 q90=0.00c * | 19950 | +3.25% | [+2.14%, +4.40%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | Dec-26 q95=0.00c * | 19950 | +3.25% | [+2.14%, +4.40%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | hist q50=0.00c | 19950 | +3.25% | [+2.14%, +4.40%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | hist q75=2.82c | 2738 | +3.79% | [+1.29%, +6.03%] | 0.0047 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | hist q90=3.51c | 1448 | +4.95% | [+1.89%, +7.67%] | 0.0047 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | hist q95=3.78c | 1141 | +5.26% | [+1.80%, +8.43%] | 0.0087 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +3c|g=0.25 | 1186 | +5.36% | [+1.94%, +8.46%] | 0.0047 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +6c|g=0.25 | 21 | +12.45% | [-18.75%, +31.52%] | 0.2337 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +3c|g=0.50 | 568 | +5.52% | [+0.98%, +9.20%] | 0.0198 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +6c|g=0.50 | 2 | +36.82% | [+36.82%, +36.82%] | 0.0041 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +3c|g=0.75 | 281 | +6.31% | [+0.73%, +11.10%] | 0.0284 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | platt | all | F2 | Dec-26 q50=0.00c * | 26590 | +3.19% | [+2.24%, +4.06%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | Dec-26 q75=0.00c * | 26590 | +3.19% | [+2.24%, +4.06%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | Dec-26 q90=0.00c * | 26590 | +3.19% | [+2.24%, +4.06%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | Dec-26 q95=0.00c * | 26590 | +3.19% | [+2.24%, +4.06%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | hist q50=0.00c | 26590 | +3.19% | [+2.24%, +4.06%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | hist q75=2.82c | 2885 | +4.31% | [+2.29%, +6.15%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | hist q90=3.51c | 1672 | +3.47% | [+0.85%, +5.90%] | 0.0145 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | hist q95=3.78c | 1337 | +3.53% | [+0.79%, +6.27%] | 0.0145 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +3c|g=0.25 | 1384 | +3.56% | [+0.82%, +6.17%] | 0.0126 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +6c|g=0.25 | 20 | +15.74% | [-6.14%, +31.91%] | 0.0953 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +3c|g=0.50 | 729 | +5.29% | [+2.09%, +8.21%] | 0.0087 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +6c|g=0.50 | 2 | +34.10% | [+29.13%, +39.47%] | 0.0031 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +3c|g=0.75 | 379 | +5.16% | [+1.30%, +8.70%] | 0.0126 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +6c|g=0.75 | 1 | +36.62% | [+36.62%, +36.62%] | 0.0041 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | Dec-26 q50=0.00c * | 8895 | +3.87% | [+2.91%, +4.79%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | Dec-26 q75=0.00c * | 8895 | +3.87% | [+2.91%, +4.79%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | Dec-26 q90=0.00c * | 8895 | +3.87% | [+2.91%, +4.79%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | Dec-26 q95=0.00c * | 8895 | +3.87% | [+2.91%, +4.79%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | hist q50=0.00c | 8895 | +3.87% | [+2.91%, +4.79%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | hist q75=2.82c | 1679 | +5.77% | [+3.30%, +7.99%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | hist q90=3.51c | 984 | +6.03% | [+2.82%, +8.89%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | hist q95=3.78c | 780 | +5.70% | [+2.09%, +8.95%] | 0.0047 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +3c|g=0.25 | 810 | +5.90% | [+2.29%, +9.13%] | 0.0047 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +6c|g=0.25 | 7 | +19.93% | [+18.29%, +20.99%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +3c|g=0.50 | 366 | +6.12% | [+1.24%, +10.06%] | 0.0126 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +3c|g=0.75 | 163 | +8.50% | [+2.49%, +13.92%] | 0.0181 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | Dec-26 q50=0.00c * | 10106 | +4.09% | [+3.26%, +4.95%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | Dec-26 q75=0.00c * | 10106 | +4.09% | [+3.26%, +4.95%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | Dec-26 q90=0.00c * | 10106 | +4.09% | [+3.26%, +4.95%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | Dec-26 q95=0.00c * | 10106 | +4.09% | [+3.26%, +4.95%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | hist q50=0.00c | 10106 | +4.09% | [+3.26%, +4.95%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | hist q75=2.82c | 2173 | +3.65% | [+1.79%, +5.51%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | hist q90=3.51c | 1257 | +2.05% | [-0.44%, +4.33%] | 0.0953 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | hist q95=3.78c | 995 | +2.52% | [+0.07%, +4.98%] | 0.0402 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +3c|g=0.25 | 1038 | +2.41% | [+0.07%, +4.76%] | 0.0434 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +6c|g=0.25 | 8 | -9.39% | [-40.38%, +22.23%] | 0.8785 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +3c|g=0.50 | 551 | +5.13% | [+1.96%, +8.09%] | 0.0087 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +3c|g=0.75 | 280 | +3.36% | [-0.76%, +7.33%] | 0.0875 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q50=0.00c * | 8822 | +4.22% | [+3.34%, +5.08%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q75=0.00c * | 8822 | +4.22% | [+3.34%, +5.08%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q90=0.00c * | 8822 | +4.22% | [+3.34%, +5.08%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q95=0.00c * | 8822 | +4.22% | [+3.34%, +5.08%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q50=0.00c | 8822 | +4.22% | [+3.34%, +5.08%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q75=2.82c | 1647 | +4.73% | [+2.17%, +6.89%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q90=3.51c | 838 | +4.97% | [+1.33%, +8.21%] | 0.0087 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q95=3.78c | 635 | +6.42% | [+2.80%, +9.62%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.25 | 666 | +6.34% | [+2.78%, +9.38%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.25 | 5 | +21.54% | [+20.35%, +23.58%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 291 | +7.88% | [+2.93%, +11.89%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.75 | 128 | +8.33% | [+1.60%, +13.99%] | 0.0126 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q50=0.00c * | 17468 | +1.99% | [+1.23%, +2.77%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q75=0.00c * | 17468 | +1.99% | [+1.23%, +2.77%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q90=0.00c * | 17468 | +1.99% | [+1.23%, +2.77%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q95=0.00c * | 17468 | +1.99% | [+1.23%, +2.77%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q50=0.00c | 17468 | +1.99% | [+1.23%, +2.77%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q75=2.82c | 3054 | +2.84% | [+1.43%, +4.45%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q90=3.51c | 1755 | +2.09% | [+0.14%, +3.95%] | 0.0284 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q95=3.78c | 1426 | +1.81% | [-0.11%, +3.83%] | 0.0596 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.25 | 1482 | +1.67% | [-0.32%, +3.63%] | 0.0938 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.25 | 42 | -2.18% | [-19.32%, +13.22%] | 0.7945 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 803 | +2.71% | [+0.01%, +5.16%] | 0.0450 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.50 | 12 | +4.02% | [-23.10%, +25.41%] | 0.4464 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.75 | 390 | +1.15% | [-2.85%, +4.86%] | 0.3978 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.75 | 2 | +25.24% | [+23.84%, +26.68%] | 0.0031 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | Dec-26 q50=0.00c * | 15421 | +3.45% | [+2.25%, +4.64%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | Dec-26 q75=0.00c * | 15421 | +3.45% | [+2.25%, +4.64%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | Dec-26 q90=0.00c * | 15421 | +3.45% | [+2.25%, +4.64%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | Dec-26 q95=0.00c * | 15421 | +3.45% | [+2.25%, +4.64%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | hist q50=0.00c | 15421 | +3.45% | [+2.25%, +4.64%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | hist q75=2.82c | 1872 | +2.72% | [-0.62%, +5.73%] | 0.0860 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | hist q90=3.51c | 967 | +1.98% | [-1.57%, +5.67%] | 0.2348 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | hist q95=3.78c | 728 | +0.22% | [-4.05%, +4.27%] | 0.6502 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +3c|g=0.25 | 758 | +0.65% | [-3.57%, +4.62%] | 0.5478 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +6c|g=0.25 | 18 | -2.22% | [-45.01%, +26.23%] | 0.7138 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +3c|g=0.50 | 343 | +1.48% | [-5.10%, +7.50%] | 0.4514 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +6c|g=0.50 | 5 | +6.70% | [-100.00%, +42.22%] | 0.6090 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +3c|g=0.75 | 155 | +0.19% | [-9.54%, +8.93%] | 0.6668 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | Dec-26 q50=0.00c * | 22463 | +2.17% | [+1.15%, +3.17%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | Dec-26 q75=0.00c * | 22463 | +2.17% | [+1.15%, +3.17%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | Dec-26 q90=0.00c * | 22463 | +2.17% | [+1.15%, +3.17%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | Dec-26 q95=0.00c * | 22463 | +2.17% | [+1.15%, +3.17%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | hist q50=0.00c | 22463 | +2.17% | [+1.15%, +3.17%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | hist q75=2.82c | 1768 | +4.20% | [+1.86%, +6.66%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | hist q90=3.51c | 885 | +5.06% | [+1.73%, +8.40%] | 0.0067 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | hist q95=3.78c | 703 | +6.62% | [+2.77%, +10.36%] | 0.0047 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +3c|g=0.25 | 718 | +6.54% | [+2.89%, +10.33%] | 0.0047 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +6c|g=0.25 | 18 | +13.48% | [-10.87%, +28.77%] | 0.1568 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +3c|g=0.50 | 342 | +5.43% | [-0.01%, +10.69%] | 0.0482 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +6c|g=0.50 | 3 | +31.87% | [+27.61%, +39.47%] | 0.0029 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +3c|g=0.75 | 171 | +4.76% | [-2.56%, +12.39%] | 0.1831 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +6c|g=0.75 | 1 | +26.68% | [+26.68%, +26.68%] | 0.0041 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q50=0.00c * | 4904 | +5.70% | [+4.51%, +6.84%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q75=0.00c * | 4904 | +5.70% | [+4.51%, +6.84%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q90=0.00c * | 4904 | +5.70% | [+4.51%, +6.84%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q95=0.00c * | 4904 | +5.70% | [+4.51%, +6.84%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q50=0.00c | 4904 | +5.70% | [+4.51%, +6.84%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q75=2.82c | 513 | +7.66% | [+3.73%, +11.19%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q90=3.51c | 272 | +8.81% | [+3.69%, +13.40%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q95=3.78c | 210 | +6.97% | [+0.31%, +12.66%] | 0.0417 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.25 | 218 | +6.94% | [+0.65%, +12.62%] | 0.0335 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.25 | 1 | +23.79% | [+23.79%, +23.79%] | 0.0041 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 92 | +13.09% | [+5.92%, +19.10%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.75 | 33 | +11.06% | [-4.29%, +22.03%] | 0.1045 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q50=0.00c * | 5559 | +5.33% | [+4.07%, +6.63%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q75=0.00c * | 5559 | +5.33% | [+4.07%, +6.63%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q90=0.00c * | 5559 | +5.33% | [+4.07%, +6.63%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q95=0.00c * | 5559 | +5.33% | [+4.07%, +6.63%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q50=0.00c | 5559 | +5.33% | [+4.07%, +6.63%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q75=2.82c | 878 | +4.55% | [+1.87%, +7.00%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q90=3.51c | 453 | +4.93% | [+1.13%, +8.50%] | 0.0181 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q95=3.78c | 355 | +5.29% | [+0.82%, +9.56%] | 0.0318 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.25 | 364 | +5.30% | [+0.78%, +9.49%] | 0.0267 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.25 | 5 | +24.31% | [+23.69%, +25.29%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 149 | +4.04% | [-2.69%, +10.01%] | 0.1887 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.75 | 59 | +7.00% | [-2.74%, +16.05%] | 0.1074 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q50=0.00c * | 24152 | +2.10% | [+1.13%, +2.88%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q75=0.00c * | 24152 | +2.10% | [+1.13%, +2.88%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q90=0.00c * | 24152 | +2.10% | [+1.13%, +2.88%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q95=0.00c * | 24152 | +2.10% | [+1.13%, +2.88%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q50=0.00c | 24152 | +2.10% | [+1.13%, +2.88%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q75=2.82c | 14359 | +0.17% | [-1.01%, +1.18%] | 0.5516 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q90=3.51c | 12719 | -0.12% | [-1.37%, +0.98%] | 0.7814 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q95=3.78c | 12122 | -0.39% | [-1.69%, +0.72%] | 0.9322 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.25 | 12581 | -0.29% | [-1.57%, +0.80%] | 0.8765 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.25 | 6335 | -2.22% | [-3.97%, -0.69%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 11281 | -0.82% | [-2.17%, +0.31%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.50 | 4820 | -3.85% | [-5.80%, -2.14%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.75 | 10087 | -1.31% | [-2.82%, -0.08%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.75 | 3590 | -4.44% | [-6.60%, -2.55%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q50=0.00c * | 32417 | +1.18% | [+0.57%, +1.86%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q75=0.00c * | 32417 | +1.18% | [+0.57%, +1.86%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q90=0.00c * | 32417 | +1.18% | [+0.57%, +1.86%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q95=0.00c * | 32417 | +1.18% | [+0.57%, +1.86%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q50=0.00c | 32417 | +1.18% | [+0.57%, +1.86%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q75=2.82c | 18343 | -0.87% | [-1.66%, +0.07%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q90=3.51c | 16036 | -1.38% | [-2.25%, -0.34%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q95=3.78c | 15221 | -1.50% | [-2.42%, -0.45%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.25 | 15973 | -1.50% | [-2.37%, -0.47%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.25 | 7813 | -4.26% | [-5.52%, -2.87%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 14303 | -2.03% | [-3.00%, -0.96%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.50 | 5781 | -5.07% | [-6.57%, -3.33%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.75 | 12745 | -2.63% | [-3.69%, -1.42%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.75 | 4240 | -6.16% | [-7.98%, -4.11%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q50=0.00c * | 18742 | +2.68% | [+1.66%, +3.57%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q75=0.00c * | 18742 | +2.68% | [+1.66%, +3.57%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q90=0.00c * | 18742 | +2.68% | [+1.66%, +3.57%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q95=0.00c * | 18742 | +2.68% | [+1.66%, +3.57%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q50=0.00c | 18742 | +2.68% | [+1.66%, +3.57%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q75=2.82c | 11240 | +0.89% | [-0.33%, +2.02%] | 0.1525 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q90=3.51c | 9947 | +0.60% | [-0.71%, +1.73%] | 0.2997 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q95=3.78c | 9440 | +0.38% | [-1.01%, +1.57%] | 0.4342 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.25 | 9774 | +0.47% | [-0.90%, +1.62%] | 0.3620 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +6c|g=0.25 | 4881 | -1.73% | [-3.55%, -0.04%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 8708 | -0.06% | [-1.61%, +1.19%] | 0.7449 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +6c|g=0.50 | 3670 | -3.01% | [-5.10%, -1.12%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.75 | 7761 | -0.48% | [-2.06%, +0.88%] | 0.9430 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +6c|g=0.75 | 2728 | -3.38% | [-5.58%, -1.39%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q50=0.00c * | 25421 | +1.73% | [+1.10%, +2.42%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q75=0.00c * | 25421 | +1.73% | [+1.10%, +2.42%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q90=0.00c * | 25421 | +1.73% | [+1.10%, +2.42%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q95=0.00c * | 25421 | +1.73% | [+1.10%, +2.42%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q50=0.00c | 25421 | +1.73% | [+1.10%, +2.42%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q75=2.82c | 14301 | -0.23% | [-1.08%, +0.77%] | 0.8573 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q90=3.51c | 12486 | -0.84% | [-1.75%, +0.28%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q95=3.78c | 11874 | -1.03% | [-2.02%, +0.10%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.25 | 12359 | -1.00% | [-1.92%, +0.12%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +6c|g=0.25 | 5989 | -3.25% | [-4.56%, -1.69%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 11054 | -1.47% | [-2.51%, -0.28%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +6c|g=0.50 | 4409 | -4.47% | [-6.17%, -2.63%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.75 | 9766 | -1.95% | [-3.05%, -0.69%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +6c|g=0.75 | 3186 | -4.83% | [-6.90%, -2.62%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | Dec-26 q50=0.00c * | 2007 | +9.81% | [+4.38%, +15.34%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | Dec-26 q75=0.00c * | 2007 | +9.81% | [+4.38%, +15.34%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | Dec-26 q90=0.00c * | 2007 | +9.81% | [+4.38%, +15.34%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | Dec-26 q95=0.00c * | 2007 | +9.81% | [+4.38%, +15.34%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | hist q50=0.00c | 2007 | +9.81% | [+4.38%, +15.34%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | hist q75=2.82c | 707 | -0.41% | [-6.54%, +5.59%] | 0.7372 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | hist q90=3.51c | 381 | +0.80% | [-5.82%, +7.55%] | 0.5567 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | hist q95=3.78c | 369 | +0.62% | [-6.38%, +7.62%] | 0.5764 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +3c|g=0.25 | 376 | -0.02% | [-6.89%, +6.91%] | 0.6623 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +6c|g=0.25 | 185 | -4.93% | [-14.37%, +3.88%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +3c|g=0.50 | 320 | +0.19% | [-7.26%, +7.71%] | 0.6044 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +6c|g=0.50 | 173 | -8.25% | [-16.41%, -0.62%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +3c|g=0.75 | 280 | -0.15% | [-8.33%, +7.18%] | 0.6386 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +6c|g=0.75 | 167 | -11.04% | [-19.22%, -3.18%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | Dec-26 q50=0.00c * | 485 | +9.85% | [+4.20%, +16.04%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | Dec-26 q75=0.00c * | 485 | +9.85% | [+4.20%, +16.04%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | Dec-26 q90=0.00c * | 485 | +9.85% | [+4.20%, +16.04%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | Dec-26 q95=0.00c * | 485 | +9.85% | [+4.20%, +16.04%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | hist q50=0.00c | 485 | +9.85% | [+4.20%, +16.04%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | hist q75=2.82c | 17 | -4.96% | [-29.85%, +14.76%] | 0.8444 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | hist q90=3.51c | 10 | +16.41% | [+7.18%, +27.89%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | hist q95=3.78c | 6 | +14.86% | [+6.76%, +29.93%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +3c|g=0.25 | 8 | +10.78% | [+2.91%, +20.70%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +6c|g=0.25 | 5 | +6.08% | [+2.68%, +10.76%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +3c|g=0.50 | 5 | +9.57% | [+5.95%, +14.57%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +6c|g=0.50 | 5 | +4.42% | [+1.12%, +8.95%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +3c|g=0.75 | 5 | +8.67% | [+5.11%, +13.60%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +6c|g=0.75 | 3 | +5.06% | [+1.01%, +7.20%] | 0.0030 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | Dec-26 q50=0.00c * | 986 | +11.45% | [+3.35%, +19.99%] | 0.0067 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | Dec-26 q75=0.00c * | 986 | +11.45% | [+3.35%, +19.99%] | 0.0067 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | Dec-26 q90=0.00c * | 986 | +11.45% | [+3.35%, +19.99%] | 0.0067 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | Dec-26 q95=0.00c * | 986 | +11.45% | [+3.35%, +19.99%] | 0.0067 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | hist q50=0.00c | 986 | +11.45% | [+3.35%, +19.99%] | 0.0067 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | hist q75=2.82c | 189 | -9.69% | [-26.16%, +7.88%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | hist q90=3.51c | 115 | -8.14% | [-28.48%, +12.89%] | 0.9536 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | hist q95=3.78c | 109 | -7.55% | [-28.91%, +14.46%] | 0.9454 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +3c|g=0.25 | 109 | -7.48% | [-28.85%, +14.55%] | 0.9445 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +6c|g=0.25 | 10 | +79.28% | [+12.75%, +126.80%] | 0.0163 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +3c|g=0.50 | 71 | -2.08% | [-24.94%, +21.93%] | 0.7396 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +6c|g=0.50 | 4 | +120.68% | [+118.72%, +124.78%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +3c|g=0.75 | 46 | +8.16% | [-17.40%, +33.96%] | 0.3833 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | Dec-26 q50=0.00c * | 315 | +17.63% | [+8.25%, +28.42%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | Dec-26 q75=0.00c * | 315 | +17.63% | [+8.25%, +28.42%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | Dec-26 q90=0.00c * | 315 | +17.63% | [+8.25%, +28.42%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | Dec-26 q95=0.00c * | 315 | +17.63% | [+8.25%, +28.42%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | hist q50=0.00c | 315 | +17.63% | [+8.25%, +28.42%] | 0.0028 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | hist q75=2.82c | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | hist q90=3.51c | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | hist q95=3.78c | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +3c|g=0.25 | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +3c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +3c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q50=0.00c * | 88 | +27.85% | [+8.56%, +42.37%] | 0.0163 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q75=0.00c * | 88 | +27.85% | [+8.56%, +42.37%] | 0.0163 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q90=0.00c * | 88 | +27.85% | [+8.56%, +42.37%] | 0.0163 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q95=0.00c * | 88 | +27.85% | [+8.56%, +42.37%] | 0.0163 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q50=0.00c | 88 | +27.85% | [+8.56%, +42.37%] | 0.0163 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q75=2.82c | 86 | +23.20% | [+4.05%, +37.08%] | 0.0284 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q90=3.51c | 85 | +22.15% | [+3.13%, +36.20%] | 0.0318 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q95=3.78c | 85 | +21.68% | [+2.76%, +35.66%] | 0.0335 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.25 | 86 | +22.77% | [+3.83%, +36.60%] | 0.0284 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.25 | 85 | +18.00% | [-0.08%, +31.02%] | 0.0482 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 87 | +22.70% | [+4.06%, +36.07%] | 0.0284 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.50 | 86 | +17.84% | [+0.20%, +30.50%] | 0.0434 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.75 | 87 | +22.61% | [+4.13%, +35.87%] | 0.0284 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.75 | 87 | +17.79% | [+0.60%, +30.11%] | 0.0417 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q50=0.00c * | 233 | +33.67% | [+20.80%, +46.03%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q75=0.00c * | 233 | +33.67% | [+20.80%, +46.03%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q90=0.00c * | 233 | +33.67% | [+20.80%, +46.03%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q95=0.00c * | 233 | +33.67% | [+20.80%, +46.03%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q50=0.00c | 233 | +33.67% | [+20.80%, +46.03%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q75=2.82c | 233 | +27.62% | [+15.38%, +39.46%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q90=3.51c | 233 | +26.21% | [+14.12%, +37.93%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q95=3.78c | 232 | +25.70% | [+13.54%, +37.35%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.25 | 233 | +27.25% | [+15.12%, +39.10%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.25 | 232 | +21.41% | [+9.73%, +32.42%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 233 | +27.25% | [+15.10%, +38.85%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.50 | 233 | +21.40% | [+9.78%, +32.18%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.75 | 233 | +27.25% | [+15.08%, +38.64%] | 0.0028 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.75 | 233 | +21.40% | [+9.75%, +32.17%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q50=0.00c * | 5555 | +3.27% | [+2.13%, +4.41%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q75=0.00c * | 5555 | +3.27% | [+2.13%, +4.41%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q90=0.00c * | 5555 | +3.27% | [+2.13%, +4.41%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q95=0.00c * | 5555 | +3.27% | [+2.13%, +4.41%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q50=0.00c | 5555 | +3.27% | [+2.13%, +4.41%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q75=2.82c | 263 | -1.83% | [-7.54%, +3.73%] | 0.9140 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q90=3.51c | 87 | -0.47% | [-10.28%, +8.43%] | 0.6975 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | hist q95=3.78c | 46 | +3.31% | [-10.27%, +15.42%] | 0.4200 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.25 | 48 | +1.57% | [-12.52%, +13.61%] | 0.5298 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 9 | +21.76% | [+21.59%, +21.97%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q50=0.00c * | 21887 | +1.26% | [+0.63%, +1.85%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q75=0.00c * | 21887 | +1.26% | [+0.63%, +1.85%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q90=0.00c * | 21887 | +1.26% | [+0.63%, +1.85%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q95=0.00c * | 21887 | +1.26% | [+0.63%, +1.85%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q50=0.00c | 21887 | +1.26% | [+0.63%, +1.85%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q75=2.82c | 1708 | +3.10% | [+1.36%, +4.95%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q90=3.51c | 735 | +3.51% | [+1.00%, +6.14%] | 0.0163 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | hist q95=3.78c | 527 | +4.65% | [+1.69%, +7.74%] | 0.0087 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.25 | 557 | +4.30% | [+1.30%, +7.48%] | 0.0126 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 222 | +6.25% | [+1.42%, +11.22%] | 0.0215 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.75 | 85 | +6.98% | [-1.30%, +13.83%] | 0.0830 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q50=0.00c * | 4210 | +2.58% | [+1.20%, +3.98%] | 0.0047 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q75=0.00c * | 4210 | +2.58% | [+1.20%, +3.98%] | 0.0047 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q90=0.00c * | 4210 | +2.58% | [+1.20%, +3.98%] | 0.0047 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | Dec-26 q95=0.00c * | 4210 | +2.58% | [+1.20%, +3.98%] | 0.0047 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q50=0.00c | 4210 | +2.58% | [+1.20%, +3.98%] | 0.0047 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q75=2.82c | 31 | +5.29% | [-8.31%, +16.84%] | 0.2877 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q90=3.51c | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | hist q95=3.78c | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +3c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q50=0.00c * | 19725 | +1.79% | [+1.15%, +2.42%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q75=0.00c * | 19725 | +1.79% | [+1.15%, +2.42%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q90=0.00c * | 19725 | +1.79% | [+1.15%, +2.42%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | Dec-26 q95=0.00c * | 19725 | +1.79% | [+1.15%, +2.42%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q50=0.00c | 19725 | +1.79% | [+1.15%, +2.42%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q75=2.82c | 1117 | +3.05% | [+0.78%, +5.61%] | 0.0181 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q90=3.51c | 446 | +1.53% | [-2.45%, +5.67%] | 0.3319 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | hist q95=3.78c | 309 | +1.38% | [-3.36%, +6.57%] | 0.4154 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.25 | 328 | +1.36% | [-3.46%, +6.40%] | 0.4141 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 99 | +5.37% | [-1.84%, +11.78%] | 0.1120 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +3c|g=0.75 | 22 | +7.77% | [-8.48%, +19.27%] | 0.2337 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q50=0.00c * | 1115 | +3.22% | [+1.11%, +5.47%] | 0.0067 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q75=0.00c * | 1115 | +3.22% | [+1.11%, +5.47%] | 0.0067 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q90=0.00c * | 1115 | +3.22% | [+1.11%, +5.47%] | 0.0067 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | Dec-26 q95=0.00c * | 1115 | +3.22% | [+1.11%, +5.47%] | 0.0067 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q50=0.00c | 1115 | +3.22% | [+1.11%, +5.47%] | 0.0067 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q75=2.82c | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q90=3.51c | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | hist q95=3.78c | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +3c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q50=0.00c * | 2092 | +4.78% | [+3.21%, +6.29%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q75=0.00c * | 2092 | +4.78% | [+3.21%, +6.29%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q90=0.00c * | 2092 | +4.78% | [+3.21%, +6.29%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | Dec-26 q95=0.00c * | 2092 | +4.78% | [+3.21%, +6.29%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q50=0.00c | 2092 | +4.78% | [+3.21%, +6.29%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q75=2.82c | 20 | +5.88% | [-11.80%, +17.75%] | 0.3503 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q90=3.51c | 3 | +17.20% | [+17.18%, +17.21%] | 0.0029 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | hist q95=3.78c | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.25 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.50 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +3c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +6c|g=0.75 | 0 | NA | [NA, NA] | NA |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q50=0.00c * | 23816 | +2.03% | [+1.21%, +2.84%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q75=0.00c * | 23816 | +2.03% | [+1.21%, +2.84%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q90=0.00c * | 23816 | +2.03% | [+1.21%, +2.84%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | Dec-26 q95=0.00c * | 23816 | +2.03% | [+1.21%, +2.84%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q50=0.00c | 23816 | +2.03% | [+1.21%, +2.84%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q75=2.82c | 14186 | +0.30% | [-0.79%, +1.39%] | 0.4102 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q90=3.51c | 12607 | -0.15% | [-1.32%, +0.99%] | 0.7812 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | hist q95=3.78c | 12040 | -0.36% | [-1.57%, +0.79%] | 0.8968 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.25 | 12472 | -0.32% | [-1.50%, +0.83%] | 0.8923 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.25 | 6737 | -3.35% | [-5.05%, -1.74%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.50 | 11280 | -0.89% | [-2.18%, +0.30%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.50 | 5350 | -4.40% | [-6.31%, -2.71%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +3c|g=0.75 | 10157 | -1.33% | [-2.70%, -0.08%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +6c|g=0.75 | 4126 | -5.31% | [-7.38%, -3.42%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q50=0.00c * | 30744 | +1.13% | [+0.52%, +1.75%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q75=0.00c * | 30744 | +1.13% | [+0.52%, +1.75%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q90=0.00c * | 30744 | +1.13% | [+0.52%, +1.75%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | Dec-26 q95=0.00c * | 30744 | +1.13% | [+0.52%, +1.75%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q50=0.00c | 30744 | +1.13% | [+0.52%, +1.75%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q75=2.82c | 17313 | -0.78% | [-1.62%, +0.05%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q90=3.51c | 15103 | -1.34% | [-2.22%, -0.37%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | hist q95=3.78c | 14339 | -1.56% | [-2.51%, -0.60%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.25 | 15001 | -1.52% | [-2.44%, -0.57%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.25 | 7454 | -3.92% | [-5.25%, -2.60%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.50 | 13470 | -2.12% | [-3.09%, -1.14%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.50 | 5765 | -4.86% | [-6.47%, -3.30%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +3c|g=0.75 | 11946 | -2.58% | [-3.67%, -1.50%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +6c|g=0.75 | 4338 | -5.33% | [-7.20%, -3.57%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q50=0.00c * | 18773 | +2.65% | [+1.75%, +3.57%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q75=0.00c * | 18773 | +2.65% | [+1.75%, +3.57%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q90=0.00c * | 18773 | +2.65% | [+1.75%, +3.57%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | Dec-26 q95=0.00c * | 18773 | +2.65% | [+1.75%, +3.57%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q50=0.00c | 18773 | +2.65% | [+1.75%, +3.57%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q75=2.82c | 11377 | +0.87% | [-0.39%, +2.05%] | 0.1479 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q90=3.51c | 10115 | +0.42% | [-0.96%, +1.70%] | 0.3620 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | hist q95=3.78c | 9661 | +0.11% | [-1.32%, +1.39%] | 0.5818 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.25 | 9953 | +0.21% | [-1.19%, +1.48%] | 0.5162 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +6c|g=0.25 | 5406 | -2.66% | [-4.51%, -1.02%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.50 | 8979 | -0.58% | [-2.06%, +0.77%] | 0.9657 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +6c|g=0.50 | 4221 | -3.76% | [-5.87%, -1.85%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +3c|g=0.75 | 8047 | -1.03% | [-2.58%, +0.38%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +6c|g=0.75 | 3233 | -4.84% | [-7.17%, -2.80%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q50=0.00c * | 20244 | +2.33% | [+1.65%, +2.99%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q75=0.00c * | 20244 | +2.33% | [+1.65%, +2.99%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q90=0.00c * | 20244 | +2.33% | [+1.65%, +2.99%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | Dec-26 q95=0.00c * | 20244 | +2.33% | [+1.65%, +2.99%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q50=0.00c | 20244 | +2.33% | [+1.65%, +2.99%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q75=2.82c | 11413 | +0.69% | [-0.25%, +1.67%] | 0.1287 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q90=3.51c | 10048 | +0.23% | [-0.74%, +1.23%] | 0.4514 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | hist q95=3.78c | 9562 | -0.04% | [-1.09%, +1.04%] | 0.6780 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.25 | 9904 | +0.11% | [-0.92%, +1.13%] | 0.5635 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +6c|g=0.25 | 5025 | -2.07% | [-3.51%, -0.62%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.50 | 8820 | -0.36% | [-1.39%, +0.69%] | 0.9396 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +6c|g=0.50 | 3906 | -3.04% | [-4.60%, -1.45%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +3c|g=0.75 | 7838 | -0.78% | [-1.91%, +0.38%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +6c|g=0.75 | 2932 | -3.95% | [-5.93%, -1.92%] | 1.0000 |

`*` = structurally zero in the forward file (fair == ask).

## 6. Ticket packaging (P1 taker / P2 maker / P3 cross-game / P4 Kelly)
- Packaging set: 18 cells (18 survive the primary +2c stress with both-fold CI>0 and BH q<=0.05; fallback = FBQ-316 s=0 survivors: 24).
- taker singles, fee=ceil(0.07*p*(1-p)*100)/100 (stress_results)
- maker-limit singles, fee=ceil(0.0175*p*(1-p)*100)/100, fill rate f in {50,70,90}%, adverse fill selection = filled orders are the lowest realized-payoff fraction of eligible orders (roi_random = all-eligible reference under random fills)
- cross-game K=2/K=3 combos, price=prod(leg asks)/H, joint p=prod(p_i), H in {0.85,0.90,0.966}, exact taker fee on the combo price; legs from K distinct gids on the same date
- fractional Kelly [0.25, 0.5] of k*=(p-cost)/(1-cost) vs flat 1-contract stakes, $1000 bankroll, integer $1-minimum contracts, start-of-day stakes with daily exposure capped at 100% of the start-of-day bankroll; stat = ROI_kelly - ROI_flat with date- and gid-clustered B=1000 bootstrap CIs (terminal wealth / mean daily log growth reported descriptively)

### P2 maker-limit singles (adverse fills; date cluster)
| group | model | cal | band | fold | fill | n elig | n filled | ROI adverse | ROI random-ref | date 95% CI | BH q | surv |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 50% | 23531 | 11766 | -30.95% | +4.21% | [-32.42%, -29.51%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 70% | 23531 | 16472 | -13.87% | +4.21% | [-15.03%, -12.71%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 90% | 23531 | 21178 | -1.70% | +4.21% | [-2.80%, -0.67%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 50% | 44287 | 22144 | -32.68% | +2.86% | [-33.65%, -31.66%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 70% | 44287 | 31001 | -15.05% | +2.86% | [-15.91%, -14.21%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 90% | 44287 | 39859 | -2.87% | +2.86% | [-3.63%, -2.14%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 50% | 8869 | 4435 | -11.45% | +4.55% | [-12.99%, -9.95%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 70% | 8869 | 6209 | -3.23% | +4.55% | [-4.50%, -2.06%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 90% | 8869 | 7983 | +2.26% | +4.55% | [+1.25%, +3.23%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 50% | 14993 | 7497 | -12.60% | +3.56% | [-13.78%, -11.19%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 70% | 14993 | 10496 | -4.30% | +3.56% | [-5.16%, -3.33%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 90% | 14993 | 13494 | +1.23% | +3.56% | [+0.49%, +2.02%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 50% | 27106 | 13553 | -35.09% | +3.56% | [-36.49%, -33.80%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 70% | 27106 | 18975 | -16.06% | +3.56% | [-17.21%, -14.97%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 90% | 27106 | 24396 | -2.70% | +3.56% | [-3.74%, -1.74%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 50% | 58550 | 29275 | -38.63% | +1.83% | [-39.49%, -37.77%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 70% | 58550 | 40985 | -18.25% | +1.83% | [-18.96%, -17.58%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 90% | 58550 | 52695 | -4.40% | +1.83% | [-5.08%, -3.70%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 50% | 8605 | 4303 | -11.93% | +4.55% | [-13.60%, -10.35%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 70% | 8605 | 6024 | -3.39% | +4.55% | [-4.75%, -2.16%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 90% | 8605 | 7745 | +2.23% | +4.55% | [+1.17%, +3.22%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 50% | 15143 | 7572 | -13.34% | +3.50% | [-14.58%, -11.92%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 70% | 15143 | 10601 | -4.59% | +3.50% | [-5.52%, -3.60%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 90% | 15143 | 13629 | +1.13% | +3.50% | [+0.39%, +1.92%] | 0.0047 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 50% | 10088 | 5044 | -12.20% | +3.98% | [-13.62%, -10.85%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 70% | 10088 | 7062 | -3.78% | +3.98% | [-4.85%, -2.80%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 90% | 10088 | 9080 | +1.70% | +3.98% | [+0.83%, +2.53%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 50% | 25185 | 12593 | -20.61% | +1.93% | [-21.47%, -19.69%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 70% | 25185 | 17630 | -8.41% | +1.93% | [-9.14%, -7.67%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 90% | 25185 | 22667 | -0.99% | +1.93% | [-1.60%, -0.35%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 50% | 4432 | 2216 | -9.26% | +6.21% | [-11.61%, -7.06%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 70% | 4432 | 3103 | -1.19% | +6.21% | [-2.97%, +0.48%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 90% | 4432 | 3989 | +4.03% | +6.21% | [+2.55%, +5.46%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 50% | 16124 | 8062 | -19.97% | +2.61% | [-21.19%, -18.71%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 70% | 16124 | 11287 | -7.64% | +2.61% | [-8.59%, -6.64%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 90% | 16124 | 14512 | -0.27% | +2.61% | [-1.10%, +0.55%] | 0.9212 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 50% | 25920 | 12960 | -30.11% | +3.88% | [-31.47%, -28.80%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 70% | 25920 | 18144 | -13.64% | +3.88% | [-14.73%, -12.60%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 90% | 25920 | 23328 | -1.93% | +3.88% | [-2.94%, -0.97%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 50% | 40404 | 20202 | -32.39% | +3.32% | [-33.37%, -31.27%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 70% | 40404 | 28283 | -14.73% | +3.32% | [-15.58%, -13.81%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 90% | 40404 | 36364 | -2.46% | +3.32% | [-3.33%, -1.60%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 50% | 10645 | 5323 | -12.11% | +4.19% | [-13.43%, -10.76%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 70% | 10645 | 7452 | -3.81% | +4.19% | [-4.86%, -2.79%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 90% | 10645 | 9581 | +1.80% | +4.19% | [+0.92%, +2.68%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 50% | 13484 | 6742 | -11.80% | +4.13% | [-13.17%, -10.37%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 70% | 13484 | 9439 | -3.59% | +4.13% | [-4.57%, -2.56%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 90% | 13484 | 12136 | +1.85% | +4.13% | [+1.01%, +2.66%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 50% | 29141 | 14571 | -33.53% | +3.40% | [-34.84%, -32.24%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 70% | 29141 | 20399 | -15.46% | +3.40% | [-16.58%, -14.39%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 90% | 29141 | 26227 | -2.72% | +3.40% | [-3.71%, -1.80%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 50% | 54796 | 27398 | -38.76% | +2.13% | [-39.61%, -37.89%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 70% | 54796 | 38358 | -18.16% | +2.13% | [-18.89%, -17.43%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 90% | 54796 | 49317 | -4.15% | +2.13% | [-4.85%, -3.47%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 50% | 10413 | 5207 | -12.29% | +4.30% | [-13.67%, -10.94%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 70% | 10413 | 7290 | -3.78% | +4.30% | [-4.89%, -2.76%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 90% | 10413 | 9372 | +1.90% | +4.30% | [+0.97%, +2.75%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 50% | 13691 | 6846 | -12.52% | +4.05% | [-13.80%, -11.18%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 70% | 13691 | 9584 | -3.90% | +4.05% | [-4.81%, -2.93%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 90% | 13691 | 12322 | +1.72% | +4.05% | [+0.93%, +2.52%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 50% | 10615 | 5308 | -12.45% | +4.07% | [-13.65%, -11.25%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 70% | 10615 | 7431 | -3.91% | +4.07% | [-4.88%, -2.90%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 90% | 10615 | 9554 | +1.71% | +4.07% | [+0.85%, +2.57%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 50% | 22432 | 11216 | -20.08% | +1.96% | [-21.14%, -18.88%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 70% | 22432 | 15703 | -8.13% | +1.96% | [-8.96%, -7.21%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 90% | 22432 | 20189 | -0.89% | +1.96% | [-1.61%, -0.14%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 50% | 24442 | 12221 | -37.09% | +3.83% | [-38.44%, -35.81%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 70% | 24442 | 17110 | -16.56% | +3.83% | [-17.72%, -15.50%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 90% | 24442 | 21998 | -2.50% | +3.83% | [-3.58%, -1.51%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 50% | 39813 | 19907 | -41.38% | +2.08% | [-42.31%, -40.36%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 70% | 39813 | 27870 | -19.23% | +2.08% | [-20.08%, -18.38%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 90% | 39813 | 35832 | -4.46% | +2.08% | [-5.25%, -3.66%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 50% | 6054 | 3027 | -10.76% | +5.62% | [-12.55%, -8.96%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 70% | 6054 | 4238 | -2.21% | +5.62% | [-3.60%, -0.81%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 90% | 6054 | 5449 | +3.32% | +5.62% | [+2.22%, +4.51%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 50% | 7468 | 3734 | -12.25% | +5.14% | [-13.99%, -10.38%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 70% | 7468 | 5228 | -3.04% | +5.14% | [-4.49%, -1.60%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 90% | 7468 | 6722 | +2.78% | +5.14% | [+1.63%, +3.96%] | 0.0028 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 50% | 19756 | 9878 | -17.53% | +3.21% | [-19.11%, -16.24%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 70% | 19756 | 13830 | -7.24% | +3.21% | [-8.49%, -6.20%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 90% | 19756 | 17781 | -0.23% | +3.21% | [-1.28%, +0.65%] | 0.8732 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 50% | 25802 | 12901 | -17.85% | +2.25% | [-18.83%, -16.73%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 70% | 25802 | 18062 | -7.73% | +2.25% | [-8.54%, -6.79%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 90% | 25802 | 23222 | -1.01% | +2.25% | [-1.71%, -0.23%] | 1.0000 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 50% | 88 | 44 | -4.52% | +29.62% | [-25.82%, +13.14%] | 0.8481 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 70% | 88 | 62 | +11.24% | +29.62% | [-8.96%, +26.18%] | 0.1831 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 90% | 88 | 80 | +24.23% | +29.62% | [+4.78%, +39.26%] | 0.0215 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 50% | 233 | 117 | -6.32% | +35.95% | [-21.70%, +7.80%] | 0.9620 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 70% | 233 | 164 | +16.16% | +35.95% | [+2.13%, +30.76%] | 0.0267 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 90% | 233 | 210 | +30.01% | +35.95% | [+16.31%, +43.44%] | 0.0028 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 50% | 8073 | 4037 | -15.77% | +3.18% | [-17.46%, -14.11%] | 1.0000 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 70% | 8073 | 5652 | -5.44% | +3.18% | [-6.73%, -4.09%] | 1.0000 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 90% | 8073 | 7266 | +0.74% | +3.18% | [-0.33%, +1.80%] | 0.1273 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 50% | 25857 | 12929 | -19.09% | +1.39% | [-20.07%, -18.16%] | 1.0000 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 70% | 25857 | 18100 | -8.38% | +1.39% | [-9.11%, -7.66%] | 1.0000 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 90% | 25857 | 23272 | -1.37% | +1.39% | [-1.99%, -0.76%] | 1.0000 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 50% | 5987 | 2994 | -15.74% | +3.06% | [-17.65%, -13.67%] | 1.0000 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 70% | 5987 | 4191 | -5.53% | +3.06% | [-7.09%, -3.87%] | 1.0000 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 90% | 5987 | 5389 | +0.65% | +3.06% | [-0.66%, +2.04%] | 0.2214 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 50% | 23797 | 11899 | -17.99% | +1.78% | [-18.93%, -17.01%] | 1.0000 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 70% | 23797 | 16658 | -7.69% | +1.78% | [-8.44%, -6.90%] | 1.0000 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 90% | 23797 | 21418 | -0.91% | +1.78% | [-1.55%, -0.22%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 50% | 19389 | 9695 | -18.75% | +3.11% | [-20.16%, -17.38%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 70% | 19389 | 13573 | -7.91% | +3.11% | [-9.07%, -6.87%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 90% | 19389 | 17451 | -0.58% | +3.11% | [-1.54%, +0.31%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 50% | 20892 | 10446 | -16.17% | +2.77% | [-17.28%, -15.07%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 70% | 20892 | 14625 | -6.90% | +2.77% | [-7.80%, -6.03%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 90% | 20892 | 18803 | -0.48% | +2.77% | [-1.20%, +0.25%] | 1.0000 | Y |

### P3 cross-game combos (price = prod(asks)/H, joint p = prod(p_i))
| group | model | cal | band | fold | K | H | tickets | ROI | date 95% CI | gid 95% CI | BH q(date) | surv |
|---|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 2 | 0.9 | 2 | +81.94% | [+66.31%, +100.82%] | [+66.31%, +100.82%] | 0.0031 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 2 | 0.966 | 522 | +5.00% | [-2.38%, +12.49%] | [-2.98%, +13.05%] | 0.1568 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 3 | 0.9 | 2 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 3 | 0.966 | 147 | +10.23% | [-6.39%, +28.41%] | [-8.12%, +28.14%] | 0.1845 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 2 | 0.85 | 8 | -1.52% | [-27.09%, +20.88%] | [-27.53%, +20.88%] | 0.6882 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 2 | 0.9 | 41 | +17.25% | [-1.83%, +34.36%] | [-1.74%, +34.65%] | 0.0596 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 2 | 0.966 | 1576 | +3.97% | [+0.28%, +7.69%] | [+0.55%, +7.18%] | 0.0369 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 3 | 0.85 | 1 | +118.23% | [+118.23%, +118.23%] | [+118.23%, +118.23%] | 0.0041 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 3 | 0.9 | 26 | +26.70% | [-22.33%, +74.35%] | [-14.93%, +77.06%] | 0.1901 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 3 | 0.966 | 687 | +4.87% | [-2.67%, +11.22%] | [-1.77%, +11.24%] | 0.1434 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 2 | 0.9 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 2 | 0.966 | 138 | +17.92% | [+6.53%, +28.39%] | [+6.12%, +27.83%] | 0.0067 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 3 | 0.9 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 3 | 0.966 | 49 | +21.87% | [-2.36%, +43.46%] | [-2.47%, +43.07%] | 0.0596 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 2 | 0.85 | 6 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 2 | 0.9 | 22 | +16.48% | [-3.43%, +30.63%] | [-2.24%, +31.75%] | 0.0860 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 2 | 0.966 | 1054 | +2.34% | [-1.34%, +5.85%] | [-1.04%, +5.74%] | 0.1719 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 3 | 0.9 | 13 | -3.28% | [-48.68%, +37.68%] | [-45.07%, +38.03%] | 0.7372 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 3 | 0.966 | 459 | +6.95% | [-1.18%, +14.03%] | [-0.41%, +14.56%] | 0.0815 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 2 | 0.9 | 11 | +5.92% | [-55.40%, +67.72%] | [-61.63%, +74.28%] | 0.5638 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 2 | 0.966 | 763 | +3.73% | [-3.42%, +10.59%] | [-3.55%, +10.83%] | 0.2496 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 3 | 0.9 | 6 | +18.84% | [-100.00%, +395.02%] | [-100.00%, +435.31%] | 0.5503 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 3 | 0.966 | 231 | +5.06% | [-9.67%, +19.71%] | [-10.53%, +19.64%] | 0.3400 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 2 | 0.85 | 5 | -18.66% | [-100.00%, +27.95%] | [-100.00%, +27.27%] | 0.9343 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 2 | 0.9 | 47 | +18.23% | [-0.54%, +36.00%] | [-0.45%, +36.52%] | 0.0515 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 2 | 0.966 | 2215 | +2.80% | [-0.63%, +6.18%] | [-0.40%, +5.99%] | 0.1016 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 3 | 0.85 | 3 | +45.20% | [-100.00%, +118.23%] | [-100.00%, +118.23%] | 0.2757 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 3 | 0.9 | 32 | +29.06% | [-10.17%, +72.26%] | [-9.94%, +72.34%] | 0.1390 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 3 | 0.966 | 1010 | +3.70% | [-3.43%, +10.69%] | [-2.64%, +10.43%] | 0.2523 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 2 | 0.9 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 2 | 0.966 | 137 | +16.71% | [+5.03%, +27.23%] | [+4.60%, +27.14%] | 0.0163 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 3 | 0.9 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 3 | 0.966 | 51 | +21.37% | [-4.57%, +42.63%] | [-2.15%, +43.00%] | 0.0753 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 2 | 0.85 | 2 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0031 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 2 | 0.9 | 21 | +19.69% | [-4.81%, +38.59%] | [-5.50%, +38.85%] | 0.0922 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 2 | 0.966 | 991 | +2.87% | [-1.00%, +6.67%] | [-0.75%, +6.69%] | 0.1362 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 3 | 0.85 | 1 | +91.44% | [+91.44%, +91.44%] | [+91.44%, +91.44%] | 0.0041 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 3 | 0.9 | 13 | +12.58% | [-25.91%, +52.69%] | [-26.83%, +50.69%] | 0.3634 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 3 | 0.966 | 427 | +6.00% | [-2.62%, +13.90%] | [-1.58%, +14.20%] | 0.1213 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.85 | 118 | -2.41% | [-5.90%, +0.20%] | [-6.27%, +0.21%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.9 | 119 | -3.00% | [-6.76%, +0.12%] | [-6.91%, +0.21%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.966 | 268 | +3.39% | [-0.36%, +7.22%] | [-0.82%, +7.41%] | 0.0643 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.85 | 42 | -3.80% | [-11.36%, +1.01%] | [-11.95%, +1.01%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.9 | 45 | -3.13% | [-10.87%, +3.69%] | [-10.71%, +3.39%] | 0.9584 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.966 | 104 | -1.33% | [-10.19%, +7.50%] | [-10.77%, +7.15%] | 0.7878 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.85 | 53 | +3.05% | [+1.01%, +5.73%] | [+1.01%, +5.98%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.9 | 90 | -5.28% | [-13.85%, +2.50%] | [-13.56%, +2.76%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.966 | 908 | +2.93% | [-0.12%, +5.86%] | [-0.42%, +6.31%] | 0.0532 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.85 | 15 | -0.31% | [-21.43%, +20.11%] | [-23.85%, +24.73%] | 0.7102 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.9 | 61 | +1.84% | [-19.37%, +21.13%] | [-17.12%, +22.79%] | 0.5638 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.966 | 376 | +4.10% | [-3.33%, +11.61%] | [-3.29%, +11.79%] | 0.2112 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 2 | 0.9 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 2 | 0.966 | 18 | +27.21% | [+2.45%, +43.62%] | [+2.34%, +43.56%] | 0.0352 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 3 | 0.9 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 3 | 0.966 | 6 | +2.52% | [-72.30%, +70.15%] | [-71.98%, +61.66%] | 0.6235 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 2 | 0.9 | 6 | -47.86% | [-100.00%, +28.51%] | [-100.00%, +26.22%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 2 | 0.966 | 241 | +6.38% | [-0.65%, +12.34%] | [-0.39%, +12.81%] | 0.0628 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 3 | 0.85 | 2 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 3 | 0.9 | 5 | -59.95% | [-100.00%, +34.67%] | [-100.00%, +32.59%] | 1.0000 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 3 | 0.966 | 88 | +9.37% | [-3.12%, +21.23%] | [-3.63%, +22.84%] | 0.1287 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 2 | 0.9 | 12 | +18.82% | [-24.60%, +49.79%] | [-29.76%, +50.17%] | 0.2242 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 2 | 0.966 | 802 | +5.13% | [+0.09%, +10.36%] | [-0.34%, +10.62%] | 0.0417 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 3 | 0.9 | 10 | +31.33% | [-33.78%, +91.00%] | [-39.63%, +86.89%] | 0.2376 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 3 | 0.966 | 268 | +1.15% | [-9.80%, +11.00%] | [-9.45%, +11.24%] | 0.6055 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 2 | 0.85 | 5 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 2 | 0.9 | 21 | +23.14% | [-0.91%, +47.03%] | [+0.22%, +48.90%] | 0.0548 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 2 | 0.966 | 1392 | +4.67% | [+1.07%, +8.57%] | [+0.92%, +8.66%] | 0.0163 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 3 | 0.9 | 13 | +25.97% | [-28.30%, +71.99%] | [-29.65%, +70.85%] | 0.2390 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 3 | 0.966 | 595 | +4.00% | [-2.96%, +10.54%] | [-2.62%, +10.12%] | 0.1831 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 2 | 0.9 | 6 | +50.28% | [+42.77%, +56.54%] | [+42.83%, +56.54%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 2 | 0.966 | 371 | +10.19% | [+4.09%, +16.28%] | [+4.02%, +16.55%] | 0.0067 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 3 | 0.9 | 4 | +33.68% | [-100.00%, +86.98%] | [-100.00%, +86.48%] | 0.3377 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 3 | 0.966 | 139 | +3.92% | [-8.40%, +14.51%] | [-8.39%, +16.35%] | 0.4128 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 2 | 0.85 | 5 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 2 | 0.9 | 10 | +6.35% | [-24.28%, +30.60%] | [-19.42%, +29.03%] | 0.3965 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 2 | 0.966 | 791 | +3.66% | [-0.15%, +7.46%] | [-0.14%, +7.61%] | 0.0532 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 3 | 0.9 | 8 | +6.08% | [-67.08%, +69.17%] | [-71.67%, +67.00%] | 0.5871 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 3 | 0.966 | 363 | +1.79% | [-5.08%, +8.38%] | [-5.02%, +8.58%] | 0.4393 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 2 | 0.9 | 25 | -7.27% | [-43.35%, +25.14%] | [-47.00%, +27.68%] | 0.8765 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 2 | 0.966 | 1042 | +3.99% | [-0.88%, +9.04%] | [-0.99%, +9.19%] | 0.0875 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 3 | 0.85 | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 3 | 0.9 | 18 | +21.77% | [-29.08%, +72.50%] | [-35.16%, +76.95%] | 0.3010 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 3 | 0.966 | 342 | +3.97% | [-5.85%, +14.23%] | [-6.79%, +14.69%] | 0.3454 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 2 | 0.85 | 1 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0041 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 2 | 0.9 | 24 | +36.06% | [+6.46%, +62.90%] | [+5.85%, +64.36%] | 0.0181 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 2 | 0.966 | 2066 | +3.53% | [-0.52%, +8.13%] | [-0.24%, +7.61%] | 0.0738 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 3 | 0.9 | 18 | +32.64% | [-17.89%, +80.05%] | [-15.63%, +80.18%] | 0.1967 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 3 | 0.966 | 924 | +3.56% | [-2.82%, +9.92%] | [-3.03%, +9.90%] | 0.2405 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 2 | 0.9 | 7 | +29.19% | [-23.35%, +54.19%] | [-26.03%, +54.78%] | 0.1619 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 2 | 0.966 | 371 | +8.54% | [+2.34%, +14.66%] | [+2.44%, +15.01%] | 0.0163 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 3 | 0.9 | 4 | +33.68% | [-100.00%, +86.98%] | [-100.00%, +86.48%] | 0.3377 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 3 | 0.966 | 138 | +5.22% | [-7.64%, +15.57%] | [-7.10%, +17.85%] | 0.3427 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 2 | 0.85 | 1 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0041 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 2 | 0.9 | 9 | +8.60% | [-32.35%, +48.69%] | [-27.52%, +50.42%] | 0.4440 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 2 | 0.966 | 776 | +3.67% | [-0.15%, +7.48%] | [-0.22%, +7.81%] | 0.0564 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 3 | 0.9 | 6 | -11.78% | [-100.00%, +83.52%] | [-100.00%, +81.18%] | 0.7847 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 3 | 0.966 | 356 | +4.15% | [-2.09%, +10.43%] | [-2.90%, +10.95%] | 0.1705 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.85 | 146 | -1.07% | [-3.55%, +1.01%] | [-3.83%, +1.01%] | 0.9928 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.9 | 150 | -1.46% | [-4.38%, +0.79%] | [-4.31%, +0.81%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.966 | 464 | +1.94% | [-1.96%, +5.50%] | [-2.08%, +5.75%] | 0.2444 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.85 | 53 | -2.80% | [-8.52%, +1.01%] | [-8.85%, +1.01%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.9 | 59 | -3.48% | [-11.23%, +2.80%] | [-11.42%, +3.07%] | 0.9946 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.966 | 191 | +11.78% | [+3.66%, +18.49%] | [+4.29%, +18.30%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.85 | 50 | +1.73% | [+1.01%, +3.53%] | [+1.01%, +3.50%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.9 | 62 | -8.92% | [-16.42%, -2.20%] | [-16.03%, -2.32%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.966 | 488 | +6.18% | [+1.50%, +10.43%] | [+1.72%, +10.41%] | 0.0067 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.85 | 5 | -25.03% | [-100.00%, +1.01%] | [-100.00%, +1.01%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.9 | 16 | -20.04% | [-52.49%, +11.94%] | [-54.30%, +14.15%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.966 | 212 | +2.58% | [-8.02%, +12.18%] | [-7.80%, +12.72%] | 0.4440 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 2 | 0.9 | 3 | +11.52% | [-100.00%, +76.60%] | [-100.00%, +76.60%] | 0.5543 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 2 | 0.966 | 205 | +8.20% | [-1.60%, +17.23%] | [-2.74%, +18.67%] | 0.0753 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 3 | 0.9 | 5 | -10.30% | [-100.00%, +118.80%] | [-100.00%, +115.20%] | 0.7739 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 3 | 0.966 | 67 | +17.85% | [-5.71%, +39.48%] | [-3.36%, +37.28%] | 0.1287 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 2 | 0.9 | 12 | -38.96% | [-85.51%, +12.01%] | [-85.33%, +11.84%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 2 | 0.966 | 331 | +3.11% | [-5.85%, +11.48%] | [-5.57%, +11.60%] | 0.3594 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 3 | 0.9 | 7 | -36.31% | [-100.00%, +43.16%] | [-100.00%, +48.55%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 3 | 0.966 | 143 | +10.15% | [-6.18%, +25.76%] | [-6.93%, +25.97%] | 0.1913 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 2 | 0.9 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 2 | 0.966 | 90 | +11.48% | [-1.02%, +23.51%] | [-2.20%, +23.94%] | 0.0674 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 3 | 0.9 | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 1.0000 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 3 | 0.966 | 36 | +20.41% | [-3.85%, +41.75%] | [-5.65%, +43.30%] | 0.0830 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 2 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 2 | 0.9 | 2 | -26.91% | [-100.00%, +37.65%] | [-100.00%, +37.65%] | 0.9251 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 2 | 0.966 | 99 | +7.27% | [-2.62%, +16.87%] | [-3.83%, +16.82%] | 0.1316 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 3 | 0.9 | 1 | +97.26% | [+97.26%, +97.26%] | [+97.26%, +97.26%] | 0.0041 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 3 | 0.966 | 31 | +22.15% | [-2.75%, +43.17%] | [-2.82%, +44.86%] | 0.0707 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 2 | 0.85 | 651 | -6.33% | [-10.93%, -2.23%] | [-11.26%, -1.34%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 2 | 0.9 | 1197 | -1.72% | [-4.94%, +1.42%] | [-5.25%, +1.66%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 2 | 0.966 | 2106 | +3.33% | [+0.56%, +5.75%] | [+0.81%, +5.98%] | 0.0106 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 3 | 0.85 | 461 | -4.00% | [-9.59%, +1.59%] | [-10.64%, +2.12%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 3 | 0.9 | 686 | -2.88% | [-7.91%, +1.86%] | [-8.37%, +2.63%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 3 | 0.966 | 1004 | +2.47% | [-2.43%, +7.33%] | [-2.56%, +7.30%] | 0.2272 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 2 | 0.85 | 899 | -5.31% | [-9.57%, -1.43%] | [-9.50%, -1.18%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 2 | 0.9 | 1630 | -1.13% | [-4.27%, +1.83%] | [-4.25%, +1.68%] | 0.9602 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 2 | 0.966 | 2965 | +2.52% | [+0.20%, +4.60%] | [+0.21%, +5.08%] | 0.0335 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 3 | 0.85 | 597 | -2.78% | [-8.37%, +3.26%] | [-8.70%, +2.64%] | 1.0000 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 3 | 0.9 | 904 | +1.58% | [-3.01%, +6.15%] | [-2.92%, +5.94%] | 0.3673 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 3 | 0.966 | 1347 | +3.77% | [-0.16%, +7.47%] | [-0.13%, +7.35%] | 0.0532 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 2 | 0.85 | 22 | +29.37% | [-16.43%, +76.52%] | [-9.54%, +67.16%] | 0.1568 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 2 | 0.9 | 22 | +36.70% | [-11.70%, +86.50%] | [-2.57%, +78.54%] | 0.1074 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 2 | 0.966 | 22 | +46.32% | [-5.48%, +99.61%] | [+2.21%, +90.46%] | 0.0659 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 3 | 0.85 | 10 | +52.44% | [-41.57%, +153.92%] | [-26.93%, +145.95%] | 0.2313 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 3 | 0.9 | 10 | +60.92% | [-38.33%, +167.98%] | [-27.47%, +170.83%] | 0.1857 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 3 | 0.966 | 10 | +72.05% | [-34.07%, +186.41%] | [-21.18%, +181.20%] | 0.1479 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 2 | 0.85 | 73 | +29.49% | [-1.64%, +60.08%] | [+0.97%, +59.84%] | 0.0659 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 2 | 0.9 | 73 | +36.73% | [+3.87%, +69.03%] | [+6.89%, +69.95%] | 0.0335 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 2 | 0.966 | 73 | +46.22% | [+11.09%, +80.76%] | [+14.22%, +78.55%] | 0.0181 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 3 | 0.85 | 34 | +103.26% | [+50.52%, +160.96%] | [+39.26%, +169.11%] | 0.0028 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 3 | 0.9 | 34 | +114.32% | [+58.67%, +175.12%] | [+47.84%, +180.75%] | 0.0028 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 3 | 0.966 | 34 | +129.07% | [+69.55%, +194.11%] | [+61.83%, +205.74%] | 0.0028 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.85 | 92 | -0.09% | [-2.60%, +1.01%] | [-2.88%, +1.01%] | 0.7655 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.9 | 92 | -0.09% | [-2.60%, +1.01%] | [-2.64%, +1.01%] | 0.7655 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.966 | 94 | +0.29% | [-2.24%, +1.74%] | [-2.34%, +1.86%] | 0.4790 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.85 | 23 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.9 | 23 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.966 | 25 | +0.48% | [-5.64%, +6.26%] | [-6.20%, +6.16%] | 0.4878 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.85 | 21 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.9 | 22 | -2.07% | [-9.01%, +1.01%] | [-9.40%, +1.01%] | 0.8176 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.966 | 202 | -0.58% | [-9.33%, +7.04%] | [-8.53%, +7.20%] | 0.7428 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.85 | 0 | NA | [NA, NA] | [NA, NA] | NA | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.9 | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | 1.0000 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.966 | 100 | +9.05% | [-5.65%, +22.92%] | [-4.43%, +22.58%] | 0.1872 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.85 | 83 | -0.21% | [-3.14%, +1.01%] | [-3.08%, +1.01%] | 0.8223 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.9 | 83 | -0.21% | [-3.14%, +1.01%] | [-3.16%, +1.01%] | 0.8223 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 2 | 0.966 | 83 | -0.21% | [-3.14%, +1.01%] | [-3.11%, +1.01%] | 0.8223 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.85 | 23 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.9 | 23 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 3 | 0.966 | 23 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.85 | 33 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.9 | 33 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0028 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 2 | 0.966 | 119 | +3.83% | [-4.27%, +11.48%] | [-5.09%, +12.12%] | 0.2820 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.85 | 3 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0029 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.9 | 3 | +1.01% | [+1.01%, +1.01%] | [+1.01%, +1.01%] | 0.0029 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 3 | 0.966 | 66 | +10.38% | [-7.84%, +26.15%] | [-7.41%, +26.42%] | 0.1792 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 2 | 0.85 | 912 | -5.40% | [-10.84%, +0.40%] | [-10.02%, -1.04%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 2 | 0.9 | 1406 | -0.63% | [-4.61%, +3.25%] | [-4.00%, +2.71%] | 0.7845 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 2 | 0.966 | 2278 | +2.93% | [-0.05%, +5.86%] | [-0.03%, +5.78%] | 0.0515 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 3 | 0.85 | 626 | -0.21% | [-7.88%, +6.85%] | [-7.22%, +6.19%] | 0.6780 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 3 | 0.9 | 862 | +1.08% | [-5.14%, +7.01%] | [-3.93%, +6.35%] | 0.4918 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 3 | 0.966 | 1145 | +5.58% | [-0.09%, +10.85%] | [+0.59%, +10.20%] | 0.0498 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 2 | 0.85 | 806 | -7.42% | [-11.73%, -3.33%] | [-11.40%, -2.98%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 2 | 0.9 | 1322 | -1.06% | [-3.99%, +1.98%] | [-4.16%, +2.16%] | 0.9454 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 2 | 0.966 | 2375 | +2.74% | [+0.35%, +5.15%] | [+0.34%, +5.04%] | 0.0215 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 3 | 0.85 | 508 | -4.59% | [-10.84%, +1.55%] | [-10.76%, +1.44%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 3 | 0.9 | 747 | -0.98% | [-5.35%, +3.51%] | [-5.78%, +3.78%] | 0.8680 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 3 | 0.966 | 1089 | +2.80% | [-1.28%, +6.80%] | [-1.58%, +7.10%] | 0.1420 | Y |

### P4 fractional Kelly vs flat $1 (integer contracts, $1000 bankroll)
| group | model | cal | band | fold | frac | bets | W term | W flat | ROI k | ROI flat | ΔROI | date 95% CI | BH q | surv |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 0.25x | 15684 | 1425087.1 | 0.0 | +4.47% | -3.50% | +7.98% | [+5.50%, +10.37%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | 0.50x | 15701 | 3170683.2 | 0.0 | +4.16% | -3.50% | +7.66% | [+4.77%, +10.25%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 0.25x | 19875 | 1015887.0 | 0.0 | +6.64% | -3.12% | +9.76% | [+8.02%, +11.45%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | 0.50x | 19935 | 1224830.0 | 0.0 | +6.71% | -3.12% | +9.83% | [+8.09%, +11.52%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 0.25x | 7500 | 857362.7 | 0.4 | +4.88% | -1.79% | +6.67% | [+4.47%, +8.64%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | 0.50x | 7516 | 3125475.3 | 0.4 | +4.15% | -1.79% | +5.94% | [+3.56%, +7.97%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 0.25x | 11165 | 1037228.9 | 0.0 | +6.45% | -1.74% | +8.19% | [+6.52%, +9.75%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | 0.50x | 11195 | 1242606.9 | 0.0 | +6.52% | -1.74% | +8.26% | [+6.55%, +9.84%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 0.25x | 17587 | 1099621.0 | 0.0 | +4.07% | -3.50% | +7.58% | [+4.99%, +10.09%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | 0.50x | 17627 | 2412345.3 | 0.0 | +3.87% | -3.50% | +7.38% | [+4.27%, +10.41%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 0.25x | 27464 | 791658.1 | 0.0 | +6.61% | -3.12% | +9.72% | [+8.01%, +11.41%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | 0.50x | 27568 | 950214.9 | 0.0 | +6.67% | -3.12% | +9.79% | [+8.05%, +11.47%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 0.25x | 7162 | 703791.1 | 0.0 | +4.77% | -1.78% | +6.55% | [+4.25%, +8.52%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | 0.50x | 7176 | 2741277.0 | 0.0 | +3.99% | -1.78% | +5.77% | [+3.22%, +7.91%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 0.25x | 10772 | 1236429.2 | 0.0 | +7.00% | -1.72% | +8.72% | [+6.97%, +10.35%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | 0.50x | 10790 | 1446384.1 | 0.0 | +7.07% | -1.72% | +8.80% | [+7.01%, +10.45%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 0.25x | 8998 | 772237.1 | 0.0 | +4.02% | -1.81% | +5.83% | [+3.93%, +7.54%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 0.50x | 9010 | 1459621.9 | 0.0 | +3.81% | -1.81% | +5.61% | [+3.46%, +7.49%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 0.25x | 19481 | 160730.1 | 0.0 | +4.68% | -1.69% | +6.37% | [+4.77%, +7.81%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 0.50x | 19503 | 177380.1 | 0.0 | +4.73% | -1.69% | +6.42% | [+4.83%, +7.87%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 0.25x | 3548 | 34046.0 | 0.3 | +6.11% | -1.83% | +7.94% | [+5.68%, +10.17%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | 0.50x | 3571 | 513849.1 | 0.3 | +5.45% | -1.83% | +7.28% | [+4.16%, +10.10%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 0.25x | 11623 | 432771.7 | 0.0 | +7.43% | -1.66% | +9.09% | [+7.49%, +10.50%] | 0.0028 | Y |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | 0.50x | 11621 | 383460.5 | 0.0 | +7.17% | -1.66% | +8.83% | [+6.89%, +10.48%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 0.25x | 17693 | 2008215.0 | 0.0 | +4.03% | -3.50% | +7.53% | [+4.95%, +9.86%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | 0.50x | 17718 | 3118715.0 | 0.0 | +4.00% | -3.50% | +7.50% | [+4.67%, +10.04%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 0.25x | 19348 | 1029606.9 | 0.0 | +7.00% | -3.12% | +10.12% | [+8.43%, +11.79%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | 0.50x | 19389 | 1155137.0 | 0.0 | +7.05% | -3.12% | +10.17% | [+8.47%, +11.85%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 0.25x | 9146 | 1909492.9 | 0.0 | +4.23% | -1.76% | +5.98% | [+3.80%, +7.92%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | 0.50x | 9154 | 2954175.3 | 0.0 | +3.81% | -1.76% | +5.57% | [+3.13%, +7.55%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 0.25x | 10122 | 1116849.3 | 0.0 | +6.76% | -1.74% | +8.50% | [+6.66%, +10.13%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | 0.50x | 10134 | 1186160.9 | 0.0 | +6.79% | -1.74% | +8.53% | [+6.67%, +10.17%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 0.25x | 19721 | 1779749.7 | 0.0 | +3.81% | -3.50% | +7.31% | [+4.67%, +9.74%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F1 | 0.50x | 19753 | 2928565.6 | 0.0 | +3.81% | -3.50% | +7.32% | [+4.37%, +10.14%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 0.25x | 25193 | 675302.2 | 0.0 | +6.81% | -3.12% | +9.93% | [+8.07%, +11.69%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | all | F2 | 0.50x | 25267 | 768675.5 | 0.0 | +6.86% | -3.12% | +9.98% | [+8.09%, +11.73%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 0.25x | 8855 | 2063121.0 | 0.0 | +4.31% | -1.77% | +6.08% | [+3.85%, +8.01%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | 0.50x | 8862 | 3369372.1 | 0.0 | +3.83% | -1.77% | +5.59% | [+3.08%, +7.64%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 0.25x | 9843 | 1467859.5 | 0.0 | +7.46% | -1.72% | +9.17% | [+7.27%, +10.85%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | 0.50x | 9854 | 1552201.9 | 0.0 | +7.42% | -1.72% | +9.13% | [+7.19%, +10.79%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 0.25x | 8782 | 1449102.1 | 0.0 | +3.99% | -1.77% | +5.77% | [+4.08%, +7.34%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 0.50x | 8788 | 2053082.2 | 0.0 | +3.95% | -1.77% | +5.73% | [+3.92%, +7.35%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 0.25x | 16973 | 200466.2 | 0.0 | +5.04% | -1.71% | +6.75% | [+5.00%, +8.36%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 0.50x | 17010 | 240574.3 | 0.0 | +5.14% | -1.71% | +6.85% | [+5.06%, +8.44%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 0.25x | 15277 | 1013645.5 | 0.0 | +4.29% | -3.50% | +7.79% | [+5.52%, +10.07%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | 0.50x | 15299 | 3007800.7 | 0.0 | +4.34% | -3.50% | +7.85% | [+5.08%, +10.65%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 0.25x | 21706 | 258982.1 | 0.0 | +6.86% | -3.12% | +9.98% | [+7.72%, +12.08%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | 0.50x | 21778 | 255185.2 | 0.0 | +6.36% | -3.12% | +9.48% | [+6.89%, +11.70%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 0.25x | 4884 | 694194.0 | 0.0 | +5.32% | -1.81% | +7.13% | [+4.78%, +9.24%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | 0.50x | 4896 | 5209990.1 | 0.0 | +5.00% | -1.81% | +6.81% | [+4.56%, +8.86%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 0.25x | 5511 | 524751.3 | 0.0 | +9.11% | -1.73% | +10.84% | [+8.57%, +12.78%] | 0.0028 | Y |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | 0.50x | 5523 | 1885168.8 | 0.0 | +9.14% | -1.73% | +10.87% | [+7.90%, +13.42%] | 0.0028 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 0.25x | 18613 | 1419848.6 | 0.0 | +2.86% | -1.45% | +4.31% | [+0.25%, +7.40%] | 0.0385 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 0.50x | 18614 | 1419369.0 | 0.0 | +2.86% | -1.45% | +4.31% | [+0.25%, +7.40%] | 0.0385 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 0.25x | 24678 | 205153.5 | 0.0 | +4.26% | -1.57% | +5.83% | [+3.83%, +7.64%] | 0.0028 | Y |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 0.50x | 24694 | 205290.4 | 0.0 | +4.26% | -1.57% | +5.83% | [+3.83%, +7.64%] | 0.0028 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 0.25x | 88 | 35627.9 | 1016.8 | +18.35% | +27.85% | -9.50% | [-34.65%, +11.69%] | 0.9312 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | 0.50x | 75 | 1.0 | 1016.8 | -0.33% | +27.85% | -28.19% | [-56.87%, +2.84%] | 1.0000 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 0.25x | 233 | 1.7 | 1046.6 | -0.01% | +33.67% | -33.69% | [-79.73%, +12.96%] | 0.9250 | Y |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | 0.50x | 233 | 2.1 | 1046.6 | -0.00% | +33.67% | -33.68% | [-79.96%, +12.82%] | 0.9362 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 0.25x | 5505 | 13456.1 | 0.0 | +1.85% | -1.92% | +3.77% | [+2.08%, +5.55%] | 0.0028 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | 0.50x | 5529 | 71580.3 | 0.0 | +1.59% | -1.92% | +3.51% | [+1.50%, +5.43%] | 0.0047 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 0.25x | 21315 | 57238.5 | 0.0 | +2.95% | -1.73% | +4.68% | [+3.73%, +5.76%] | 0.0028 | Y |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | 0.50x | 21347 | 65189.5 | 0.0 | +3.03% | -1.73% | +4.76% | [+3.79%, +5.81%] | 0.0028 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 0.25x | 4133 | 3272.6 | 0.0 | +1.53% | -2.05% | +3.58% | [+1.94%, +5.27%] | 0.0047 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | 0.50x | 4182 | 8824.8 | 0.0 | +1.13% | -2.05% | +3.18% | [+1.34%, +5.05%] | 0.0067 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 0.25x | 19255 | 89690.3 | 0.0 | +3.46% | -1.75% | +5.21% | [+4.17%, +6.27%] | 0.0028 | Y |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | 0.50x | 19308 | 100247.2 | 0.0 | +3.46% | -1.75% | +5.21% | [+4.17%, +6.29%] | 0.0028 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 0.25x | 15278 | 32356.6 | 0.0 | +5.26% | -1.51% | +6.77% | [+2.21%, +12.13%] | 0.0087 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | 0.50x | 102 | 11.9 | 0.0 | -31.05% | -1.51% | -29.54% | [-69.46%, +9.90%] | 1.0000 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 0.25x | 20054 | 922884.2 | 0.0 | +4.99% | -1.58% | +6.56% | [+4.88%, +8.21%] | 0.0028 | Y |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | 0.50x | 19862 | 482752.6 | 0.0 | +4.98% | -1.58% | +6.56% | [+4.88%, +8.20%] | 0.0028 | Y |

## 7. F3 Dec-2026 zero-refit real-ask validation (forward `fair == ask` = executable Kalshi ask)
- NBA|F3: train=770825 (fit/val/cal=40000/12000/25000), test=7230, train max=2026-04-12, test min=2026-12-01, gid overlap=0
- NHL|F3: train=20102 (fit/val/cal=14256/2874/2972), test=441, train max=2026-04-16, test min=2026-12-01, gid overlap=0
- POOLED|F3: train=790927 (fit/val/cal=40000/12000/25000), test=7671, train max=2026-04-16, test min=2026-12-01, gid overlap=0

| group | model | cal | band | stress | n | ROI | date 95% CI | gid 95% CI | BH q |
|---|---|---|---|---|---:|---:|---|---|---:|
| NBA | m1_unconstrained_lgbm | temperature | all | +0c | 732 | -2.58% | [-5.01%, -0.57%] | [-5.78%, +0.56%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | temperature | all | +2c | 175 | -2.13% | [-10.76%, +7.39%] | [-10.29%, +4.81%] | 0.8464 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | +0c | 517 | -1.23% | [-4.73%, +2.93%] | [-5.00%, +2.50%] | 0.9256 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | +2c | 174 | -2.29% | [-10.97%, +7.17%] | [-10.38%, +4.79%] | 0.8635 |
| NBA | m1_unconstrained_lgbm | platt | all | +0c | 747 | -2.62% | [-4.65%, -0.47%] | [-5.79%, +0.38%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | platt | all | +2c | 175 | -2.13% | [-10.76%, +7.39%] | [-10.29%, +4.81%] | 0.8464 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | +0c | 535 | -1.14% | [-4.38%, +3.03%] | [-4.87%, +2.54%] | 0.9140 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | +2c | 174 | -2.29% | [-10.97%, +7.17%] | [-10.38%, +4.79%] | 0.8635 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | +0c | 896 | -1.53% | [-3.39%, +0.90%] | [-3.70%, +0.52%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | +2c | 323 | -2.58% | [-5.88%, +1.84%] | [-7.03%, +1.55%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | +0c | 436 | -1.04% | [-4.92%, +1.78%] | [-4.86%, +3.02%] | 0.9396 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | +2c | 149 | -5.65% | [-14.44%, +2.20%] | [-13.07%, +1.34%] | 1.0000 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | +0c | 362 | -0.12% | [-4.50%, +3.57%] | [-4.33%, +3.80%] | 0.6975 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | +2c | 143 | -4.77% | [-14.26%, +3.23%] | [-12.37%, +1.67%] | 1.0000 |
| NBA | m2_monotonic_lgbm | temperature | all | +0c | 796 | -2.23% | [-4.31%, +0.00%] | [-5.00%, +0.55%] | 1.0000 |
| NBA | m2_monotonic_lgbm | temperature | all | +2c | 221 | -1.36% | [-8.91%, +5.97%] | [-7.57%, +4.04%] | 0.8158 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | +0c | 575 | -0.72% | [-3.88%, +3.40%] | [-4.07%, +2.91%] | 0.8397 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | +2c | 215 | -1.21% | [-8.04%, +6.08%] | [-7.53%, +4.37%] | 0.7955 |
| NBA | m2_monotonic_lgbm | platt | all | +0c | 800 | -2.10% | [-3.93%, +0.07%] | [-4.84%, +0.70%] | 1.0000 |
| NBA | m2_monotonic_lgbm | platt | all | +2c | 218 | -1.31% | [-8.06%, +5.77%] | [-7.54%, +4.10%] | 0.8112 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | +0c | 583 | -0.51% | [-3.65%, +3.54%] | [-3.79%, +3.06%] | 0.8061 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | +2c | 215 | -1.21% | [-8.04%, +6.08%] | [-7.53%, +4.37%] | 0.7955 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | +0c | 895 | -1.45% | [-3.47%, +1.31%] | [-3.73%, +0.79%] | 1.0000 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | +2c | 307 | -2.85% | [-6.27%, +1.54%] | [-7.58%, +1.48%] | 1.0000 |
| NBA | m2_monotonic_lgbm | venn_abers | all | +0c | 584 | -1.80% | [-4.50%, +0.99%] | [-5.01%, +1.74%] | 1.0000 |
| NBA | m2_monotonic_lgbm | venn_abers | all | +2c | 189 | -2.87% | [-8.24%, +3.48%] | [-9.23%, +2.18%] | 0.9843 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | +0c | 449 | -1.25% | [-5.39%, +3.26%] | [-5.04%, +2.47%] | 0.8978 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | +2c | 177 | -2.40% | [-7.95%, +3.93%] | [-8.74%, +2.89%] | 0.9328 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | +0c | 3787 | -3.38% | [-4.90%, -1.14%] | [-5.04%, -1.72%] | 1.0000 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | +2c | 3183 | -6.06% | [-7.50%, -3.95%] | [-7.98%, -4.22%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | +0c | 3444 | -3.56% | [-4.96%, -1.43%] | [-5.38%, -1.82%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | +2c | 2818 | -6.52% | [-7.88%, -4.55%] | [-8.52%, -4.64%] | 1.0000 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | +0c | 597 | -4.25% | [-7.92%, +1.54%] | [-7.43%, -1.25%] | 1.0000 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | +2c | 9 | -6.17% | [-39.76%, +20.97%] | [-51.81%, +20.85%] | 0.8849 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | +0c | 623 | -0.49% | [-2.93%, +3.07%] | [-3.37%, +2.05%] | 0.8051 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | +2c | 53 | +2.45% | [-3.39%, +10.32%] | [-5.69%, +9.55%] | 0.3239 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | +0c | 298 | +1.01% | [-2.26%, +6.11%] | [-2.96%, +4.80%] | 0.4464 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | +2c | 5 | +20.77% | [+20.48%, +21.21%] | [+20.48%, +21.13%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | +0c | 4109 | -3.11% | [-4.42%, -0.94%] | [-4.77%, -1.59%] | 1.0000 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | +2c | 3633 | -5.72% | [-6.94%, -3.68%] | [-7.53%, -4.09%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | +0c | 3973 | -3.18% | [-4.54%, -0.98%] | [-4.92%, -1.61%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | +2c | 3422 | -6.08% | [-7.20%, -4.32%] | [-7.94%, -4.35%] | 1.0000 |

> zero-refit Dec-2026 real Kalshi asks (fair == ask in the forward file, so ask IS the executable Kalshi price); FBQ-316's F3 indexed its historical feature matrix with forward row ids - corrected here by scoring the forward feature matrix; no forward NFL rows exist, so NFL cells are unavailable in F3

### 7b. Base-feature-only F1/F2 control (isolates the F3 feature confound)
F1/F2 refit using ONLY the 11 base features (the forward file has no f_* columns, so F3 is necessarily base-only). Same folds, seeds and calibrators as the 75-feature F1/F2 run; isolates whether F3's ROI drop comes from the reduced feature set or from Dec-2026 real asks / season shift.

| group | fold | cells | base-only ROI@s=0 | 75-feat ROI@s=0 | base-only ROI@s=+2c | 75-feat ROI@s=+2c |
|---|---|---:|---:|---:|---:|---:|
| NBA | F1 | 16 | +3.85% | +3.88% | +5.60% | +4.33% |
| NBA | F2 | 16 | +2.83% | +2.89% | +2.59% | +2.84% |
| NFL | F1 | 3 | -12.57% | +16.37% | -16.43% | +6.24% |
| NFL | F2 | 3 | -13.45% | +20.38% | -34.18% | +14.21% |
| POOLED | F1 | 5 | +3.29% | +2.75% | +3.33% | -4.56% |
| POOLED | F2 | 5 | +2.04% | +2.26% | +1.98% | +2.58% |

| group | model | cal | band | fold | stress | n | ROI | date 95% CI | gid 95% CI | BH q |
|---|---|---|---|---|---|---:|---:|---|---|---:|
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +0c | 11892 | +3.57% | [+2.82%, +4.36%] | [+2.56%, +4.63%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F1 | +2c | 1764 | +6.44% | [+4.21%, +8.46%] | [+4.29%, +8.70%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +0c | 9104 | +3.63% | [+2.95%, +4.38%] | [+2.89%, +4.37%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F1 | +2c | 1481 | +5.60% | [+3.39%, +7.67%] | [+3.43%, +7.89%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +0c | 12155 | +3.68% | [+2.87%, +4.51%] | [+2.65%, +4.75%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F1 | +2c | 1765 | +6.04% | [+3.66%, +8.34%] | [+3.65%, +8.52%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +0c | 8718 | +3.81% | [+3.06%, +4.57%] | [+3.04%, +4.58%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F1 | +2c | 1414 | +5.29% | [+3.00%, +7.50%] | [+3.09%, +7.69%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +0c | 9769 | +3.48% | [+2.82%, +4.14%] | [+2.75%, +4.21%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +2c | 2157 | +4.59% | [+3.16%, +6.04%] | [+3.16%, +6.12%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +0c | 4831 | +5.38% | [+3.85%, +6.81%] | [+3.81%, +6.98%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F1 | +2c | 526 | +11.09% | [+7.82%, +14.36%] | [+7.20%, +14.90%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +0c | 2578 | +6.13% | [+4.62%, +7.45%] | [+4.84%, +7.52%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F1 | +2c | 283 | +10.81% | [+7.38%, +14.15%] | [+6.81%, +14.41%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +0c | 12955 | +3.58% | [+2.84%, +4.30%] | [+2.71%, +4.47%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F1 | +2c | 2472 | +5.22% | [+3.39%, +6.95%] | [+3.41%, +7.09%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +0c | 10457 | +3.32% | [+2.64%, +4.01%] | [+2.59%, +4.04%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F1 | +2c | 2203 | +4.69% | [+2.94%, +6.37%] | [+2.99%, +6.56%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +0c | 12957 | +3.63% | [+2.84%, +4.45%] | [+2.70%, +4.65%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F1 | +2c | 2453 | +5.23% | [+3.43%, +7.05%] | [+3.40%, +7.16%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +0c | 10043 | +3.46% | [+2.74%, +4.18%] | [+2.70%, +4.22%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F1 | +2c | 2140 | +4.78% | [+2.93%, +6.49%] | [+3.04%, +6.70%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +0c | 10584 | +3.44% | [+2.78%, +4.08%] | [+2.69%, +4.19%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +2c | 2876 | +3.28% | [+1.83%, +4.67%] | [+1.89%, +4.77%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +0c | 5240 | +5.10% | [+3.68%, +6.47%] | [+3.57%, +6.67%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F1 | +2c | 1001 | +8.01% | [+5.23%, +10.46%] | [+5.20%, +10.70%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +0c | 3908 | +5.33% | [+3.96%, +6.56%] | [+4.06%, +6.63%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +2c | 876 | +7.10% | [+4.48%, +9.61%] | [+4.51%, +9.58%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +0c | 26392 | +1.61% | [+0.86%, +2.26%] | [+0.90%, +2.26%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2c | 18152 | +0.25% | [-0.62%, +1.06%] | [-0.58%, +1.04%] | 0.4352 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +0c | 19321 | +2.48% | [+1.67%, +3.22%] | [+1.71%, +3.20%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +2c | 13488 | +1.21% | [+0.29%, +2.03%] | [+0.35%, +2.03%] | 0.0047 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +0c | 870 | -6.90% | [-17.27%, +3.18%] | [-18.29%, +5.10%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | all | F1 | +2c | 248 | -4.33% | [-21.03%, +13.13%] | [-25.32%, +17.07%] | 0.9162 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +0c | 298 | -22.19% | [-36.74%, -5.09%] | [-34.60%, -9.14%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F1 | +2c | 56 | -33.52% | [-59.12%, -1.44%] | [-59.83%, -0.37%] | 1.0000 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +0c | 64 | -8.63% | [-30.44%, +9.88%] | [-28.97%, +13.86%] | 0.9889 |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2c | 64 | -11.43% | [-32.61%, +6.48%] | [-31.19%, +10.26%] | 1.0000 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +0c | 5423 | +4.07% | [+2.94%, +5.17%] | [+2.97%, +5.25%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F1 | +2c | 743 | +5.24% | [+2.51%, +7.75%] | [+2.19%, +8.02%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +0c | 7941 | +3.65% | [+2.76%, +4.60%] | [+2.64%, +4.62%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F1 | +2c | 1591 | +4.02% | [+2.13%, +5.83%] | [+1.84%, +6.07%] | 0.0047 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +0c | 2872 | +5.46% | [+4.07%, +6.73%] | [+3.96%, +6.82%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F1 | +2c | 341 | +6.59% | [+2.76%, +9.89%] | [+2.55%, +10.06%] | 0.0047 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +0c | 27580 | +1.20% | [+0.55%, +1.83%] | [+0.56%, +1.89%] | 0.0028 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F1 | +2c | 18355 | -0.24% | [-1.07%, +0.53%] | [-1.00%, +0.60%] | 0.9035 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +0c | 18037 | +2.07% | [+1.37%, +2.75%] | [+1.30%, +2.87%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F1 | +2c | 11751 | +1.05% | [+0.12%, +1.93%] | [+0.04%, +2.01%] | 0.0301 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +0c | 19976 | +2.88% | [+2.03%, +3.73%] | [+2.02%, +3.74%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | all | F2 | +2c | 5366 | +2.86% | [+1.71%, +4.05%] | [+1.70%, +3.91%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +0c | 13766 | +3.28% | [+2.55%, +3.99%] | [+2.63%, +3.92%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | temperature | p>=0.80 | F2 | +2c | 5071 | +2.94% | [+1.69%, +4.22%] | [+1.78%, +4.02%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +0c | 23292 | +2.60% | [+1.66%, +3.58%] | [+1.64%, +3.55%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | all | F2 | +2c | 5434 | +2.69% | [+1.50%, +3.93%] | [+1.37%, +3.91%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +0c | 13011 | +3.53% | [+2.76%, +4.31%] | [+2.82%, +4.20%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | platt | p>=0.80 | F2 | +2c | 4875 | +3.05% | [+1.79%, +4.34%] | [+1.83%, +4.13%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +0c | 16494 | +2.34% | [+1.76%, +2.95%] | [+1.72%, +2.91%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +2c | 5274 | +2.92% | [+1.67%, +4.20%] | [+1.70%, +4.05%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +0c | 11662 | +3.12% | [+1.98%, +4.38%] | [+1.76%, +4.41%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | all | F2 | +2c | 2676 | +3.65% | [+1.78%, +5.45%] | [+1.87%, +5.23%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +0c | 5207 | +4.73% | [+3.54%, +5.83%] | [+3.65%, +5.73%] | 0.0028 |
| NBA | m1_unconstrained_lgbm | venn_abers | p>=0.80 | F2 | +2c | 2075 | +3.35% | [+1.45%, +5.13%] | [+1.50%, +4.98%] | 0.0067 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +0c | 20158 | +2.87% | [+1.99%, +3.75%] | [+1.99%, +3.71%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | all | F2 | +2c | 6132 | +2.82% | [+1.64%, +4.03%] | [+1.70%, +3.88%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +0c | 13197 | +3.34% | [+2.62%, +4.07%] | [+2.67%, +3.98%] | 0.0028 |
| NBA | m2_monotonic_lgbm | temperature | p>=0.80 | F2 | +2c | 5724 | +2.89% | [+1.71%, +4.10%] | [+1.80%, +3.90%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +0c | 24117 | +2.47% | [+1.58%, +3.37%] | [+1.56%, +3.37%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | all | F2 | +2c | 6208 | +2.49% | [+1.28%, +3.72%] | [+1.25%, +3.64%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +0c | 12722 | +3.51% | [+2.76%, +4.28%] | [+2.81%, +4.18%] | 0.0028 |
| NBA | m2_monotonic_lgbm | platt | p>=0.80 | F2 | +2c | 5528 | +2.94% | [+1.74%, +4.12%] | [+1.81%, +4.00%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +0c | 16620 | +2.52% | [+1.91%, +3.21%] | [+1.89%, +3.10%] | 0.0028 |
| NBA | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +2c | 5610 | +2.83% | [+1.64%, +3.96%] | [+1.66%, +3.97%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +0c | 19984 | +2.03% | [+1.00%, +3.01%] | [+1.06%, +3.04%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | all | F2 | +2c | 4918 | +2.59% | [+1.08%, +4.15%] | [+0.99%, +4.05%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +0c | 6916 | +4.19% | [+3.25%, +5.19%] | [+3.27%, +5.00%] | 0.0028 |
| NBA | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +2c | 2886 | +3.43% | [+1.93%, +5.05%] | [+1.91%, +4.78%] | 0.0028 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +0c | 31047 | +0.60% | [+0.13%, +1.13%] | [-0.00%, +1.17%] | 0.0198 |
| NBA | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +2c | 19650 | -0.47% | [-1.13%, +0.30%] | [-1.26%, +0.30%] | 1.0000 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +0c | 23644 | +1.22% | [+0.68%, +1.82%] | [+0.54%, +1.87%] | 0.0028 |
| NBA | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +2c | 14454 | +0.47% | [-0.43%, +1.37%] | [-0.51%, +1.31%] | 0.2228 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +0c | 139 | -13.45% | [-22.64%, -5.47%] | [-25.45%, -0.98%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | all | F2 | +2c | 5 | -34.18% | [-100.00%, +5.90%] | [-100.00%, +5.19%] | 1.0000 |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +0c | 0 | NA | [NA, NA] | [NA, NA] | NA |
| NFL | m2_monotonic_lgbm | isotonic | 0.40-0.60 | F2 | +2c | 0 | NA | [NA, NA] | [NA, NA] | NA |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +0c | 0 | NA | [NA, NA] | [NA, NA] | NA |
| NFL | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +2c | 0 | NA | [NA, NA] | [NA, NA] | NA |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +0c | 11557 | +2.37% | [+1.66%, +3.08%] | [+1.60%, +3.05%] | 0.0028 |
| POOLED | m1_unconstrained_lgbm | isotonic | p>=0.80 | F2 | +2c | 1267 | +4.16% | [+2.07%, +6.27%] | [+2.11%, +6.15%] | 0.0047 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +0c | 15351 | +2.22% | [+1.59%, +2.92%] | [+1.56%, +2.85%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | isotonic | p>=0.80 | F2 | +2c | 2563 | +3.40% | [+1.85%, +4.90%] | [+1.82%, +4.88%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +0c | 5980 | +3.97% | [+2.98%, +5.06%] | [+2.93%, +4.92%] | 0.0028 |
| POOLED | m2_monotonic_lgbm | venn_abers | p>=0.80 | F2 | +2c | 980 | +3.91% | [+1.13%, +6.52%] | [+1.23%, +6.45%] | 0.0106 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +0c | 31529 | +0.38% | [-0.24%, +0.99%] | [-0.29%, +1.02%] | 0.1792 |
| POOLED | m3_quantile_gbdt | isotonic | p>=0.80 | F2 | +2c | 21029 | -1.25% | [-2.02%, -0.47%] | [-2.06%, -0.47%] | 1.0000 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +0c | 22996 | +1.25% | [+0.58%, +1.91%] | [+0.52%, +1.96%] | 0.0028 |
| POOLED | m3_quantile_gbdt | venn_abers | p>=0.80 | F2 | +2c | 15557 | -0.33% | [-1.14%, +0.50%] | [-1.23%, +0.52%] | 0.9593 |

## 8. Multiplicity
- Full family: 4092 hypotheses (stress=2592, packaging P2/P3/P4=1056, F3=252, base-only control=192); BH q<=0.05: 2050; min BH q=0.002792; min Holm p=1.000000.
- Holm note: bootstrap p-values have resolution 1/(B+1)=0.000999, so at family size 4092 the smallest possible Holm-adjusted p is 4.09 (>1 -> capped at 1.0). Holm therefore cannot reject at this family size; BH (the operative correction here) can, and both are reported as required.

## 9. Gates
- EDGE cells at primary stress (+2c, gamma=0): 14
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'all']
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'p>=0.80']
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'all']
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'p>=0.80']
  - ['NBA', 'm1_unconstrained_lgbm', 'isotonic', 'p>=0.80']
  - ['NBA', 'm1_unconstrained_lgbm', 'venn_abers', 'p>=0.80']
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'all']
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'p>=0.80']
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'all']
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'p>=0.80']
  - ['NBA', 'm2_monotonic_lgbm', 'isotonic', 'p>=0.80']
  - ['NBA', 'm2_monotonic_lgbm', 'venn_abers', 'p>=0.80']
  - ['NFL', 'm3_quantile_gbdt', 'isotonic', 'p>=0.80']
  - ['POOLED', 'm3_quantile_gbdt', 'venn_abers', 'p>=0.80']
- EDGE cells at severe stress (+3c, gamma=0.50): 7
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'all']
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'all']
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'all']
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'p>=0.80']
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'all']
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'p>=0.80']
  - ['NFL', 'm3_quantile_gbdt', 'isotonic', 'p>=0.80']
- DEPLOYABLE FIX packaging cells: 49
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'all', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'all', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'p>=0.80', 'P2_maker_singles', 0.9, None, None, None]
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm1_unconstrained_lgbm', 'temperature', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'all', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'all', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'p>=0.80', 'P2_maker_singles', 0.9, None, None, None]
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm1_unconstrained_lgbm', 'platt', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm1_unconstrained_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm1_unconstrained_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm1_unconstrained_lgbm', 'venn_abers', 'all', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm1_unconstrained_lgbm', 'venn_abers', 'all', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm1_unconstrained_lgbm', 'venn_abers', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm1_unconstrained_lgbm', 'venn_abers', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'all', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'all', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'p>=0.80', 'P2_maker_singles', 0.9, None, None, None]
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm2_monotonic_lgbm', 'temperature', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'all', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'all', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'p>=0.80', 'P2_maker_singles', 0.9, None, None, None]
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm2_monotonic_lgbm', 'platt', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm2_monotonic_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm2_monotonic_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm2_monotonic_lgbm', 'venn_abers', 'all', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm2_monotonic_lgbm', 'venn_abers', 'all', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm2_monotonic_lgbm', 'venn_abers', 'p>=0.80', 'P2_maker_singles', 0.9, None, None, None]
  - ['NBA', 'm2_monotonic_lgbm', 'venn_abers', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm2_monotonic_lgbm', 'venn_abers', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm3_quantile_gbdt', 'isotonic', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm3_quantile_gbdt', 'isotonic', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NBA', 'm3_quantile_gbdt', 'venn_abers', 'p>=0.80', 'P3_crossgame_K2', None, 0.966, 2, None]
  - ['NBA', 'm3_quantile_gbdt', 'venn_abers', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NBA', 'm3_quantile_gbdt', 'venn_abers', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NFL', 'm2_monotonic_lgbm', 'isotonic', '0.40-0.60', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['NFL', 'm2_monotonic_lgbm', 'isotonic', '0.40-0.60', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['NFL', 'm3_quantile_gbdt', 'isotonic', 'p>=0.80', 'P2_maker_singles', 0.9, None, None, None]
  - ['POOLED', 'm1_unconstrained_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['POOLED', 'm1_unconstrained_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['POOLED', 'm2_monotonic_lgbm', 'isotonic', 'p>=0.80', 'P3_crossgame_K3', None, 0.85, 3, None]
  - ['POOLED', 'm2_monotonic_lgbm', 'isotonic', 'p>=0.80', 'P3_crossgame_K3', None, 0.9, 3, None]
  - ['POOLED', 'm2_monotonic_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['POOLED', 'm2_monotonic_lgbm', 'isotonic', 'p>=0.80', 'P4_kelly_0.50x', None, None, None, 0.5]
  - ['POOLED', 'm3_quantile_gbdt', 'isotonic', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]
  - ['POOLED', 'm3_quantile_gbdt', 'venn_abers', 'p>=0.80', 'P4_kelly_0.25x', None, None, None, 0.25]

## Hygiene
- Read-only derived parquet inputs only; FBQ-316 JSON opened read-only; SQLite not opened; no bets, no trading APIs, no secrets/env vars; no raw prediction dumps created or retained; no git commit/push.
