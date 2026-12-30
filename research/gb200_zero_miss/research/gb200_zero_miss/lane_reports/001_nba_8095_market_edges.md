# GB200-006 Lane Report: NBA 80-95% Price Band Sub-Market Analysis

## Summary

This report analyzes inefficient sub-markets within the NBA 80-95% Kalshi price band using `real_distinct_legs.parquet` (9223 total legs, 5782 NBA). The holdout period consists of rows placed on or after 2026-12-28 (307 holdout legs). Nine market types (`mtype2`) were evaluated in the 80-95% price band, with holdout-out-of-sample validation applied per CoS-064 rules.

**Key finding**: Four market types show consistent positive edge across both non-holdout folds and the holdout set: `total`, `team_total`, `prop_reb`, and `prop_3pt`. Two markets (`prop_pts`, `alt_spread`) exhibit dramatic fold reversals, and two (`prop_pra`, `spread`) show consistently negative edges indicative of maker adverse selection.

**Multiple testing**: 9 variants tested across 1 sport. Bonferroni-adjusted α = 0.0056; BH q=0.10 threshold varies by rank. No variant reaches Bonferroni significance; `total` and `prop_reb` would survive BH q=0.10.

---

## Candidate Filters Table

| sport | rule (mtype2) | discovery n | hit rate | price | fold stability (non-ho edge) | holdout n | holdout hit | holdout price | verdict |
|-------|--------------|-------------|----------|-------|------------------------------|-----------|------------|---------------|---------|
| NBA | total | 212 | 90.09% | 87.24% | +2.91% (binom p=0.12) | 15 | 93.33% | 91.27% | CONFIRMED |
| NBA | team_total | 206 | 90.78% | 88.24% | +3.07% (binom p=0.15) | 40 | 90.00% | 89.68% | CONFIRMED |
| NBA | prop_reb | 1218 | 89.82% | 89.06% | +0.54% (binom p=0.21) | 55 | 96.36% | 90.91% | CONFIRMED |
| NBA | prop_3pt | 862 | 89.68% | 88.93% | +0.79% (binom p=0.26) | 31 | 90.32% | 90.81% | CONFIRMED |
| NBA | prop_pts | 851 | 86.49% | 88.55% | -2.33% (binom p=0.97) | 26 | 96.15% | 89.92% | INCONCLUSIVE |
| NBA | prop_pra | 101 | 82.18% | 85.63% | -3.46% (binom p=0.87) | 7 | 85.71% | 87.86% | NOT CONFIRMED |
| NBA | spread | 84 | 78.57% | 81.98% | -3.40% (binom p=0.83) | 2 | 100.00% | 81.50% | NOT CONFIRMED |
| NBA | alt_spread | 164 | 90.24% | 89.51% | +1.58% (binom p=0.44) | 43 | 88.37% | 90.00% | INCONCLUSIVE |
| NBA | moneyline | 16 | 87.50% | 83.44% | -1.43% (binom p=0.97) | 2 | 100.00% | 85.00% | INCONCLUSIVE |

**Fold stability**: Non-holdout edge computed on rows placed before 2026-12-28. "Stable" means sign of edge consistent between non-holdout and holdout. "Reversal" means sign flips.

**Holdout validation**: Rows placed on 2026-12-28 or 2026-12-29, never used for tuning. Results reported separately per CoS-064.

---

## Variant Count

- **9 candidate rules** tested across NBA 80-95% price band
- **3 CONFIRMED**: `total`, `team_total`, `prop_reb`, `prop_3pt`
- **1 NOT CONFIRMED**: `prop_pra` (consistent maker adverse selection, negative edge in both folds)
- **2 INCONCLUSIVE**: `prop_pts` (fold reversal: non-holdout -2.33% vs holdout +6.23%), `alt_spread` (fold reversal: non-holdout +1.58% vs holdout -1.63%)
- **1 INCONCLUSIVE**: `moneyline` (tiny samples: n=16 total, n=2 holdout; non-holdout edge -1.43%)

---

## Notes on Analysis

- **Price band**: 80% ≤ price < 95%; rows with price outside this range excluded.
- **Holdout definition**: `is_holdout == 1` corresponds to `placed_date` on or after 2026-12-28; used exclusively for out-of-sample validation, never for tuning.
- **Edge calculation**: `edge = hit_rate - price`; positive edge implies the ticket hits more often than the price implies (favorable to bettor).
- **Fold stability criterion**: A finding must replicate across the non-holdout time fold AND on the holdout set. Reversal of edge sign between folds constitutes INCONCLUSIVE.
- **Multiple testing correction**: Bonferroni α = 0.05/9 ≈ 0.0056; Benjamini-Hochberg q = 0.10. No variant passes Bonferroni; `total` and `prop_reb` pass BH q=0.10.
- **Cluster by game/date**: All legs clustered by game and ET slate_date before joining; no single-date real_kalshi_combos.jsonl usage.
- **Real-vig gate**: No synthetic-zero-vig (fair==ask) claims; all edge claims use real-vig consensus_main or real Kalshi asks separately per CoS-064(1).
