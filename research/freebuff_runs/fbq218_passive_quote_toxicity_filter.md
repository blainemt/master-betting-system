# FBQ-218 — Adverse-selection toxicity predictor for passive limit quotes

**Verdict:** **NO EDGE**  
**Generated:** 2026-12-23T04:54:46+00:00  
**Seeds:** 20261222; bootstrap B=1000; date- and gid-clustered 95% percentile CIs.

## Hypothesis

Walk-forward toxicity classifiers predict `close_prob - open_prob < -0.02` from strictly pre-quote features (cross-book dispersion, sharp-vs-soft divergence, tip-time proximity, line level, market type, game pace/spread context). Cancelling the top 10/20/30/50% highest predicted-toxicity passive quotes should reduce adverse markout and improve post-fee maker ROI OOS in F1 and F2.

## Data & fixed split

- Primary panel: **366,714** book-quote rows, **73,146** legs, **1,284** NBA events (2023-24..2025-26); exact closing consensus no-vig prob and outcomes from `sharp_legs.parquet`; book open quotes from `odds_hist.db` (URI `mode=ro`).
- Primary toxic label rate: 0.0538 (19,717 rows); mean close-open = +0.001c, sd 1.25c.
- Temporal opening->closing secondary panel: **8,824** book-quote rows, **104** events with >=3 books at both snapshots; 2023-24 toxic positives = 0 (F1 temporal split not estimable).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Zero gid overlap and strict date ordering asserted; Nov 28-29 excluded.
- F3 forward Dec 2026 real-ask NBA inventory: 7,280 rows (2026-12-01..2026-12-16); not scored (no pre-quote cross-book odds or closing no-vig target).

## Model quality (OOS)

| Panel | Fold | Model | n train | n test | Toxic rate | AUC | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| primary | F1 | LR | 144,427 | 110,159 | 0.0686 | 0.8501 | 0.20116 |
| primary | F1 | LGB | 144,427 | 110,159 | 0.0686 | 0.9098 | 0.17356 |
| primary | F1 | CAT | 144,427 | 110,159 | 0.0686 | 0.9172 | 0.17447 |
| primary | F2 | LR | 254,586 | 112,128 | 0.0543 | 0.8764 | 0.17106 |
| primary | F2 | LGB | 254,586 | 112,128 | 0.0543 | 0.9276 | 0.15522 |
| primary | F2 | CAT | 254,586 | 112,128 | 0.0543 | 0.9265 | 0.16022 |
| temporal_secondary | T2_2025-26 | LR | 2,721 | 4,364 | 0.2615 | 0.4871 | 0.22702 |
| temporal_secondary | T2_2025-26 | LGB | 2,721 | 4,364 | 0.2615 | 0.5232 | 0.25188 |
| temporal_secondary | T2_2025-26 | CAT | 2,721 | 4,364 | 0.2615 | 0.5258 | 0.25039 |

## Headline filter cells (LGB, offset 0c, cancel top 30%)

| Panel | Fold | Model | Off | Cancel | n filled kept | Base mk (c) | Filt mk (c) | Base ROI | Filt ROI | ΔROI | Adverse mk change CI (date / gid) | BH q adv | BH q ΔROI | BH q filt ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| primary | F1 | LGB | 0c | 30% | 77,111 | +0.000 | +0.112 | -4.48% | -4.37% | +0.12% | [-0.1145, -0.1088] / [-0.1144, -0.1089] | 0.00415 | 0.6474 | 1 |
| primary | F2 | LGB | 0c | 30% | 78,490 | +0.002 | +0.076 | -4.99% | -4.86% | +0.13% | [-0.0771, -0.0717] / [-0.0771, -0.0716] | 0.00415 | 0.6726 | 1 |

## Aggregate filter results across all primary cells

| Fold | Model | Off | Cancel | n kept filled | Base mk (c) | Filt mk (c) | Base ROI | Filt ROI | ΔROI | ΔROI CI date | ΔROI CI gid | q BH adv | q BH ΔROI | q BH filt ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F1 | CAT | 0c | 10% | 99,143 | +0.000 | +0.089 | -4.48% | -4.43% | +0.05% | [-0.0010, +0.0019] | [-0.0010, +0.0020] | 0.00415 | 0.6379 | 1 |
| F1 | CAT | 0c | 20% | 88,127 | +0.000 | +0.151 | -4.48% | -4.40% | +0.08% | [-0.0020, +0.0034] | [-0.0017, +0.0036] | 0.00415 | 0.6474 | 1 |
| F1 | CAT | 0c | 30% | 77,111 | +0.000 | +0.157 | -4.48% | -4.39% | +0.10% | [-0.0033, +0.0052] | [-0.0028, +0.0050] | 0.00415 | 0.7141 | 1 |
| F1 | CAT | 0c | 50% | 55,079 | +0.000 | +0.096 | -4.48% | -4.78% | -0.30% | [-0.0106, +0.0042] | [-0.0097, +0.0046] | 0.00415 | 1 | 1 |
| F1 | CAT | 1c | 10% | 16,506 | -0.877 | -0.631 | -5.74% | -5.79% | -0.05% | [-0.0052, +0.0044] | [-0.0050, +0.0044] | 0.00415 | 1 | 1 |
| F1 | CAT | 1c | 20% | 12,035 | -0.877 | -0.484 | -5.74% | -4.96% | +0.78% | [-0.0001, +0.0155] | [+0.0002, +0.0158] | 0.00415 | 0.09103 | 1 |
| F1 | CAT | 1c | 30% | 8,947 | -0.877 | -0.396 | -5.74% | -5.14% | +0.59% | [-0.0041, +0.0159] | [-0.0039, +0.0162] | 0.00415 | 0.3314 | 1 |
| F1 | CAT | 1c | 50% | 4,559 | -0.877 | -0.274 | -5.74% | -3.66% | +2.08% | [+0.0042, +0.0378] | [+0.0050, +0.0370] | 0.00415 | 0.03292 | 1 |
| F1 | LGB | 0c | 10% | 99,143 | +0.000 | +0.078 | -4.48% | -4.39% | +0.10% | [-0.0006, +0.0025] | [-0.0005, +0.0025] | 0.00415 | 0.2912 | 1 |
| F1 | LGB | 0c | 20% | 88,127 | +0.000 | +0.117 | -4.48% | -4.37% | +0.11% | [-0.0018, +0.0039] | [-0.0014, +0.0040] | 0.00415 | 0.5035 | 1 |
| F1 | LGB | 0c | 30% | 77,111 | +0.000 | +0.112 | -4.48% | -4.37% | +0.12% | [-0.0029, +0.0051] | [-0.0027, +0.0053] | 0.00415 | 0.6474 | 1 |
| F1 | LGB | 0c | 50% | 55,079 | +0.000 | +0.061 | -4.48% | -4.78% | -0.29% | [-0.0105, +0.0046] | [-0.0098, +0.0045] | 0.00415 | 1 | 1 |
| F1 | LGB | 1c | 10% | 16,659 | -0.877 | -0.650 | -5.74% | -5.63% | +0.11% | [-0.0035, +0.0062] | [-0.0034, +0.0064] | 0.00415 | 0.7244 | 1 |
| F1 | LGB | 1c | 20% | 12,341 | -0.877 | -0.500 | -5.74% | -5.11% | +0.63% | [-0.0005, +0.0134] | [-0.0009, +0.0139] | 0.00415 | 0.1141 | 1 |
| F1 | LGB | 1c | 30% | 9,295 | -0.877 | -0.405 | -5.74% | -4.79% | +0.95% | [+0.0003, +0.0185] | [-0.0000, +0.0195] | 0.00415 | 0.09103 | 1 |
| F1 | LGB | 1c | 50% | 4,835 | -0.877 | -0.279 | -5.74% | -4.05% | +1.69% | [+0.0005, +0.0338] | [+0.0016, +0.0334] | 0.00415 | 0.07782 | 1 |
| F1 | LR | 0c | 10% | 99,143 | +0.000 | +0.006 | -4.48% | -4.52% | -0.03% | [-0.0026, +0.0023] | [-0.0026, +0.0021] | 0.00415 | 1 | 1 |
| F1 | LR | 0c | 20% | 88,127 | +0.000 | +0.010 | -4.48% | -4.77% | -0.29% | [-0.0064, +0.0006] | [-0.0062, +0.0006] | 0.00415 | 1 | 1 |
| F1 | LR | 0c | 30% | 77,111 | +0.000 | +0.013 | -4.48% | -4.94% | -0.46% | [-0.0092, +0.0001] | [-0.0087, -0.0001] | 0.00415 | 1 | 1 |
| F1 | LR | 0c | 50% | 55,079 | +0.000 | +0.015 | -4.48% | -5.01% | -0.52% | [-0.0125, +0.0022] | [-0.0115, +0.0021] | 0.00415 | 1 | 1 |
| F1 | LR | 1c | 10% | 18,445 | -0.877 | -0.690 | -5.74% | -5.43% | +0.31% | [-0.0010, +0.0072] | [-0.0009, +0.0074] | 0.00415 | 0.2047 | 1 |
| F1 | LR | 1c | 20% | 14,886 | -0.877 | -0.583 | -5.74% | -5.34% | +0.40% | [-0.0026, +0.0100] | [-0.0017, +0.0101] | 0.00415 | 0.2684 | 1 |
| F1 | LR | 1c | 30% | 11,533 | -0.877 | -0.493 | -5.74% | -5.07% | +0.67% | [-0.0016, +0.0146] | [-0.0010, +0.0151] | 0.00415 | 0.1533 | 1 |
| F1 | LR | 1c | 50% | 5,669 | -0.877 | -0.342 | -5.74% | -4.75% | +0.99% | [-0.0049, +0.0245] | [-0.0034, +0.0237] | 0.00415 | 0.2428 | 1 |
| F2 | CAT | 0c | 10% | 100,915 | +0.002 | +0.086 | -4.99% | -4.72% | +0.27% | [+0.0010, +0.0045] | [+0.0008, +0.0046] | 0.00415 | 0.01541 | 1 |
| F2 | CAT | 0c | 20% | 89,702 | +0.002 | +0.111 | -4.99% | -4.72% | +0.26% | [-0.0004, +0.0056] | [-0.0002, +0.0056] | 0.00415 | 0.1246 | 1 |
| F2 | CAT | 0c | 30% | 78,490 | +0.002 | +0.113 | -4.99% | -4.88% | +0.10% | [-0.0034, +0.0055] | [-0.0031, +0.0051] | 0.00415 | 0.7125 | 1 |
| F2 | CAT | 0c | 50% | 56,064 | +0.002 | +0.052 | -4.99% | -5.19% | -0.21% | [-0.0095, +0.0055] | [-0.0093, +0.0047] | 0.00415 | 1 | 1 |
| F2 | CAT | 1c | 10% | 14,373 | -0.838 | -0.570 | -6.83% | -6.27% | +0.56% | [+0.0004, +0.0109] | [+0.0000, +0.0114] | 0.00415 | 0.09049 | 1 |
| F2 | CAT | 1c | 20% | 10,892 | -0.838 | -0.456 | -6.83% | -6.05% | +0.78% | [+0.0001, +0.0153] | [-0.0001, +0.0153] | 0.00415 | 0.09662 | 1 |
| F2 | CAT | 1c | 30% | 8,099 | -0.838 | -0.372 | -6.83% | -5.86% | +0.97% | [-0.0008, +0.0203] | [-0.0008, +0.0199] | 0.00415 | 0.1259 | 1 |
| F2 | CAT | 1c | 50% | 4,136 | -0.838 | -0.263 | -6.83% | -6.25% | +0.57% | [-0.0120, +0.0231] | [-0.0110, +0.0222] | 0.00415 | 0.6377 | 1 |
| F2 | LGB | 0c | 10% | 100,915 | +0.002 | +0.076 | -4.99% | -4.63% | +0.35% | [+0.0019, +0.0053] | [+0.0017, +0.0054] | 0.00415 | 0.00415 | 1 |
| F2 | LGB | 0c | 20% | 89,702 | +0.002 | +0.089 | -4.99% | -4.78% | +0.21% | [-0.0007, +0.0048] | [-0.0008, +0.0050] | 0.00415 | 0.2076 | 1 |
| F2 | LGB | 0c | 30% | 78,490 | +0.002 | +0.076 | -4.99% | -4.86% | +0.13% | [-0.0032, +0.0059] | [-0.0028, +0.0054] | 0.00415 | 0.6726 | 1 |
| F2 | LGB | 0c | 50% | 56,064 | +0.002 | +0.033 | -4.99% | -5.01% | -0.03% | [-0.0078, +0.0073] | [-0.0077, +0.0068] | 0.00415 | 1 | 1 |
| F2 | LGB | 1c | 10% | 14,649 | -0.838 | -0.573 | -6.83% | -6.01% | +0.82% | [+0.0032, +0.0137] | [+0.0024, +0.0138] | 0.00415 | 0.01221 | 1 |
| F2 | LGB | 1c | 20% | 11,071 | -0.838 | -0.446 | -6.83% | -6.28% | +0.54% | [-0.0018, +0.0127] | [-0.0023, +0.0137] | 0.00415 | 0.2531 | 1 |
| F2 | LGB | 1c | 30% | 8,310 | -0.838 | -0.371 | -6.83% | -5.89% | +0.94% | [-0.0008, +0.0191] | [-0.0011, +0.0192] | 0.00415 | 0.1301 | 1 |
| F2 | LGB | 1c | 50% | 4,480 | -0.838 | -0.273 | -6.83% | -5.48% | +1.35% | [-0.0035, +0.0300] | [-0.0029, +0.0293] | 0.00415 | 0.1794 | 1 |
| F2 | LR | 0c | 10% | 100,915 | +0.002 | +0.012 | -4.99% | -4.93% | +0.06% | [-0.0016, +0.0027] | [-0.0015, +0.0030] | 0.00415 | 0.6928 | 1 |
| F2 | LR | 0c | 20% | 89,702 | +0.002 | +0.019 | -4.99% | -4.82% | +0.17% | [-0.0015, +0.0050] | [-0.0017, +0.0054] | 0.00415 | 0.419 | 1 |
| F2 | LR | 0c | 30% | 78,490 | +0.002 | +0.022 | -4.99% | -4.99% | -0.01% | [-0.0046, +0.0043] | [-0.0047, +0.0045] | 0.00415 | 1 | 1 |
| F2 | LR | 0c | 50% | 56,064 | +0.002 | +0.030 | -4.99% | -5.29% | -0.31% | [-0.0102, +0.0041] | [-0.0093, +0.0036] | 0.00415 | 1 | 1 |
| F2 | LR | 1c | 10% | 16,151 | -0.838 | -0.625 | -6.83% | -6.32% | +0.50% | [+0.0004, +0.0093] | [+0.0005, +0.0097] | 0.00415 | 0.06474 | 1 |
| F2 | LR | 1c | 20% | 12,785 | -0.838 | -0.513 | -6.83% | -5.81% | +1.02% | [+0.0039, +0.0170] | [+0.0035, +0.0173] | 0.00415 | 0.01541 | 1 |
| F2 | LR | 1c | 30% | 9,732 | -0.838 | -0.428 | -6.83% | -5.90% | +0.92% | [+0.0011, +0.0174] | [-0.0001, +0.0181] | 0.00415 | 0.09154 | 1 |
| F2 | LR | 1c | 50% | 4,479 | -0.838 | -0.293 | -6.83% | -5.25% | +1.58% | [+0.0023, +0.0308] | [-0.0004, +0.0316] | 0.00415 | 0.09154 | 1 |

## Multiplicity

- Tests: **216** across **72** cells (3 hypotheses/cell: adverse markout reduction, ROI improvement, filtered ROI > 0), BH and Holm applied together.
- min p=0.000999; min BH q=0.00415; BH q<=0.05: 59; Holm<=0.05: 0.
- DEPLOYABLE FIX candidates: none.
- EDGE candidates: none.
- Positive filtered ROI in both folds by point estimate: none.

## Mechanism

- The classifier learns which book quotes sit above the closing consensus and which dispersion/sharp-soft states precede toxic fills. Filtering removes the highest-toxicity quotes, so retained fills show a less negative (or positive) close-minus-limit markout and higher maker ROI. However, the primary panel is cross-sectional at the closing snapshot, not a long-horizon open-to-close move; the temporal secondary panel is small and has no 2023-24 positive labels.
- Fees are the exact Kalshi maker schedule `ceil(0.0175*p*(1-p)*100)/100`; passive quotes at offset 0 fill every quote and at offset 1c fill only when the closing prob is at/below the limit.

## Harness checks

- frozen_evaluator `F1_base`: variant `FBQ218_F1_LGB_OFF0_BASE`, returncode=0, out `fbq218_work/eval/FBQ218_F1_base_frozen.json`.
- frozen_evaluator `F1_filt`: variant `FBQ218_F1_LGB_OFF0_Q30`, returncode=0, out `fbq218_work/eval/FBQ218_F1_filt_frozen.json`.
- frozen_evaluator `F2_base`: variant `FBQ218_F2_LGB_OFF0_BASE`, returncode=0, out `fbq218_work/eval/FBQ218_F2_base_frozen.json`.
- frozen_evaluator `F2_filt`: variant `FBQ218_F2_LGB_OFF0_Q30`, returncode=0, out `fbq218_work/eval/FBQ218_F2_filt_frozen.json`.
- frozen_evaluator check-split `F1`: returncode=0.
- frozen_evaluator check-split `F2`: returncode=0.
- blind_recompute F2 filtered headline: returncode=0, result=PROMOTE_OK, out `fbq218_work/fbq218_blind_recompute_f2.json`.

## Limitations

- odds_hist.db has a single pre-tip snapshot (~9.4 min) for most NBA events; primary panel therefore measures book-quote toxicity relative to the closing consensus, not a long-horizon open->close line move.
- Only 104 events have >=3 books at an earlier and a closing snapshot; the temporal secondary panel has zero positive toxic labels in 2023-24, so its fixed F1 split (train 2023-24) is not estimable; T2 2024-25->2025-26 is the temporal secondary.
- Passive fill at offset 1c is an upper-bound adverse-selection approximation (fill if closing prob <= limit); offset 0 fills every quote.
- Forward Dec 2026 real-ask legs (fs_parlay_forward_legs.parquet) have no pre-quote cross-book odds and no closing no-vig target, so F3 is inventory-only.
- Maker fee uses the exact Kalshi maker schedule ceil(0.0175*p*(1-p)*100)/100; taker fee is not applied to passive quotes.

## Artifacts

- `fbq218_passive_quote_toxicity_filter.py`
- `fbq218_passive_quote_toxicity_filter.json`
- `fbq218_passive_quote_toxicity_filter.md`
- `fbq218_work/eval/` compact frozen-evaluator JSONs
- `fbq218_work/fbq218_blind_recompute_f2.json`
- Raw prediction CSVs deleted after evaluation.

## Next hypothesis

If NO EDGE: build a true multi-snapshot odds panel (or use a recorder that captures morning + close quotes for every event) and test toxicity on genuine open->close line movement; the current odds_hist only has closing snapshots for ~91% of NBA events.
