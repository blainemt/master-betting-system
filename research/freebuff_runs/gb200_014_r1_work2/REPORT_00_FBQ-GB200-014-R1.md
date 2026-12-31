# 00_FBQ-GB200-014-R1 — NHL sub-markets (F_submarkets) refill pass 1

**Lane:** 00_FBQ-GB200-014-R1 (GB200-014 refill 1) · **Sport:** NHL only (never pooled) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no live changes, no DB writes.**

This is a new report in `research/freebuff_runs/` (does not overwrite any existing git-tracked lane report). Prior reports read for red-team: `GB200-014.md`, `GB200-014-R1.md`, `GB200-011.md`, `GB200-003.md`, `leg_filter_scan_nhl.csv`.

## Summary

- **Universe (real distinct Kalshi ticket legs, 80–95¢):** NHL only. Discovery (`is_holdout==0`, 2026-10-29..2026-12-27): **1,049 legs / 168 games / 23 dates / 28 slates**, hit 89.13% vs mean price 87.94% (edge +1.19pp, cluster-robust p=0.291). Holdout (`is_holdout==1`, 2026-12-28..2026-12-29, untouched for selection): **44 legs / 17 games / 2 dates**, hit 90.91% vs price 90.52% (+0.39pp).
- **Structural holdout limit (critical):** the 2-date holdout contains **0 player-prop legs** (0 prop_pts/prop_goal/prop_ast) and only spread=16, team_total=19, total=9. Therefore **no prop sub-market rule can be confirmed or falsified on this holdout**; prop verdicts are INCONCLUSIVE by construction.
- **Variants tested:** **81** new/refill variants logged (62 in `variant_results.csv` + 19 targeted red-team/extra combos in script output), covering mtype2 splits, price bands, side, rest/b2b/opp_b2b, home/away, lead time, live/pregame, model/cal_p availability, and 2-way combos (prop_pts×price/side/rest/HA/opp_b2b; totals×side; spread/alt_spread split; cal_p gap). All discovery p-values are cluster-robust by `game_key` (two-sided test of mean(hit-price)=0). BH q=0.10 / Bonferroni 0.05 applied across the 81-variant family.
- **Multiple-testing result:** **2/81 pass BH q=0.10** (both trivial/unactionable): `cal_p gap >=0.05 pregame` (n=2, INCONCLUSIVE small-n) and `prop_pts pregame price 90-92` (n=106, holdout n=0 props → INCONCLUSIVE). **1/81 passes Bonferroni** (the n=2 cell only). **0 actionable variants pass BH+holdout confirmation.**
- **No CONFIRMED 80–95% NHL sub-market filter.** Verdicts: 0 CONFIRMED, 0 NOT CONFIRMED-with-actionable-holdout, rest INCONCLUSIVE / NOT CONFIRMED (fails BH/folds or holdout sign flip / holdout too small).
- **Red-team of prior GB200-014 / 014-R1:** reproduced directionally. Prop_pts remains the largest positive pool (+2.31pp disc, n=648) but fails BH and has no prop holdout. Prop_ast negative (-5.32pp, n=65) but small/unstable. Prop_goal positive (+2.41pp, n=172) but fails BH. Spread-like negative on discovery (-6.30pp, n=50) but holdout sign-flips on n=16 (+? actually -2.13pp holdout) — still NOT CONFIRMED. Alt_spread/spread split matters (mtype2 spread n=19 disc hit 68.4% vs 81.8%, alt_spread n=31 hit 87.1% vs 89.1%); holdout alt_spread 9/9 but n=9. High-price 92-95 remains negative on discovery (-1.40pp, n=207) and negative on holdout (-1.23pp, n=13) but not significant. These match GB200-014's "no confirmed edge" conclusion.

## Data / method / guardrails

- **Data (read-only):** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` (real Kalshi ticket legs). No DB opened. No `fs_parlay_legs` synthetic-ask ROI claims used; no maker-fill simulation (no maker-priced ROI claim). No live-state JSONL needed.
- **Holdout discipline:** `is_holdout==1` equals placed_date >= 2026-12-28 (verified). Holdout was not used for variant selection/tuning; it was scored once after freezing the variant list. Discovery folds: date tertiles over 23 discovery dates (F1/F2/F3) for fold-stability.
- **Stats:** cluster-robust p by `game_key` for mean(hit-price)=0. Fold stability = sign agreement across valid folds (n>=8 and >=2 games). BH q=0.10 and Bonferroni 0.05 across 81 variants. No claim of ROI/edge; prices are real Kalshi asks from tickets.
- **Caveat:** small holdout (44 legs, 2 dates, 0 props) makes confirmation impossible for most NHL sub-markets. Negative/positive edges are descriptive only.

## Candidate filters (NHL only)

| Sport | Rule | Disc n / hit / price | Disc edge (pp) | Disc p (cluster) | Fold stability | Holdout n / hit / price | Holdout edge (pp) | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---|
| NHL | prop_pts pregame, price 90-92 (NO-side only in data) | 106 / 96.23% / 90.43% | +5.79 | 0.00098 | 3/3 | 0 / n/a / n/a | n/a | INCONCLUSIVE (BH pass but holdout has 0 prop legs) |
| NHL | prop_pts pregame, price 90-95 | 200 / 95.50% / 91.70% | +3.81 | 0.00996 | 3/3 | 0 / n/a / n/a | n/a | NOT CONFIRMED (fails BH q=0.106; holdout 0 props) |
| NHL | prop_pts pregame, away | 314 / 92.04% / 87.59% | +4.45 | 0.01355 | 3/3 | 0 / n/a / n/a | n/a | NOT CONFIRMED (fails BH; holdout 0 props) |
| NHL | prop_pts pregame, opp_b2b | 156 / 93.59% / 87.90% | +5.69 | 0.01057 | 1/2 | 0 / n/a / n/a | n/a | NOT CONFIRMED (fails BH/folds; holdout 0 props) |
| NHL | prop_pts pregame, b2b | 163 / 92.64% / 87.83% | +4.80 | 0.03298 | 2/2 | 0 / n/a / n/a | n/a | NOT CONFIRMED (fails BH; holdout 0 props) |
| NHL | pregame opp_b2b (all NHL 80-95) | 201 / 93.53% / 88.28% | +5.25 | 0.01020 | 1/2 | 4 / 100% / 90.00% | +10.00 | NOT CONFIRMED (fails BH/folds; holdout n=4) |
| NHL | pregame b2b (all NHL 80-95) | 198 / 92.42% / 87.94% | +4.48 | 0.03453 | 1/2 | 6 / 100% / 90.33% | +9.67 | NOT CONFIRMED (fails BH/folds; holdout n=6) |
| NHL | pregame price 90-92 | 150 / 94.67% / 90.46% | +4.21 | 0.04872 | 3/3 | 14 / 92.86% / 90.43% | +2.43 | NOT CONFIRMED (fails BH; holdout n=14 same-sign but underpowered) |
| NHL | pregame price 92-95 | 207 / 91.79% / 93.19% | -1.40 | 0.44695 | 1/3 | 13 / 92.31% / 93.54% | -1.23 | NOT CONFIRMED (negative sign replicates but not significant; fails BH/folds) |
| NHL | prop_goal pregame | 142 / 91.55% / 90.05% | +1.50 | 0.512? (see csv 0.236) | 1/2 | 0 / n/a / n/a | n/a | NOT CONFIRMED (fails BH/folds; holdout 0 props) |
| NHL | prop_ast pregame | 61 / 88.52% / 91.74% | -3.21 | 0.48160 | 1/2 | 0 / n/a / n/a | n/a | INCONCLUSIVE (negative caution; small n, holdout 0 props) |
| NHL | spread-like pregame (spread+alt_spread) | 39 / 74.36% / 85.59% | -11.23 | 0.12456 | 2/2 | 10 / 90.00% / 89.70% | +0.30 | NOT CONFIRMED (holdout sign flip; small n) |
| NHL | alt_spread pregame (mtype2) | 22 / 81.82% / 88.50% | -6.68 | 0.50886 | 1/1 | 9 / 100% / 90.33% | +9.67 | NOT CONFIRMED (holdout sign flip; tiny n) |
| NHL | spread pregame (mtype2) | 17 / 64.71% / 81.82% | -17.12 | 0.14789 | 1/1 | 1 / 0% / 84.00% | -84.00 | INCONCLUSIVE (tiny n) |
| NHL | total pregame | 74 / 89.19% / 85.74% | +3.45 | 0.33729 | 2/2 | 6 / 83.33% / 92.67% | -9.33 | NOT CONFIRMED (holdout sign flip; small n) |
| NHL | team_total pregame | 2 / 50.00% / 90.50% | -40.50 | 0.41325 | 0/0 | 19 / 94.74% / 90.68% | +4.05 | INCONCLUSIVE (disc n=2; holdout not used for selection) |
| NHL | live only (80-95) | 80 / 87.50% / 88.74% | -1.24 | 0.67452 | 1/3 | 9 / 88.89% / 89.67% | -0.78 | NOT CONFIRMED (negative, unstable; small holdout) |
| NHL | pregame away | 439 / 90.89% / 88.13% | +2.76 | 0.10634 | 2/3 | 16 / 87.50% / 90.62% | -3.13 | NOT CONFIRMED (holdout sign flip) |
| NHL | has model_p pregame | 609 / 89.49% / 86.98% | +2.51 | 0.06762 | 2/3 | 4 / 100% / 88.50% | +11.50 | NOT CONFIRMED (fails BH; holdout n=4) |
| NHL | cal_p < price pregame (model disagrees) | 153 / 88.89% / 86.88% | +2.01 | 0.46176 | 2/2 | 4 / 100% / 88.50% | +11.50 | NOT CONFIRMED (not significant; holdout n=4) |

*Notes:* "Holdout 0 props" means the 2-date holdout slate contains no NHL player-prop legs in 80-95¢; this is a data-coverage limit, not evidence for/against. p-values are cluster-robust by game (two-sided). Edges are descriptive (hit-rate minus mean price), not tradable ROI.

## Red-team / interpretation

1. **No edge survives multiplicity + holdout.** The only BH pass with meaningful n (prop_pts 90-92) cannot be evaluated on holdout because holdout has no props. Treat as hypothesis only.
2. **High-price (92-95) caution persists.** Discovery -1.40pp (n=207) and holdout -1.23pp (n=13) — same negative sign, but underpowered; consistent with GB200-014/011 caution. Not confirmed.
3. **Spread/alt_spread are noisy and split-sensitive.** mtype2=spread is very negative on discovery (n=17) but alt_spread less so; combined spread-like negative. Holdout is tiny and mixed. Do not treat as confirmed avoid/keep.
4. **Prop_ast (assists) negative but small n (61 disc, 0 holdout).** Keep as monitoring caution only.
5. **Opponent/player b2b signals look positive in discovery but fail BH and have weak fold stability (1/2).** Could be slate-composition noise; not actionable.
6. **Model/cal_p coverage is partial (549-613 of 1093) and no cal_p-gap rule is testable at size.** The n=2 "gap>=0.05" BH pass is a statistical artifact.
7. **No synthetic-ask ROI claims, no maker-fill claims.** All prices are real Kalshi ticket asks.

## Files produced (all under research/freebuff_runs/)

- `research/freebuff_runs/gb200_014_r1_nhl_submarkets.py` — analysis script (81 variants, cluster-robust p, BH/Bonferroni, folds, holdout scoring).
- `research/freebuff_runs/gb200_014_r1_work2/variant_results.csv` — full variant ledger (62-row main grid; 19 extra combos printed in run log).
- `research/freebuff_runs/gb200_014_r1_work2/variant_results.json` — same ledger JSON.
- `research/freebuff_runs/gb200_014_r1_work2/summary.json` — counts.
- `research/freebuff_runs/gb200_014_r1_work2/REPORT_00_FBQ-GB200-014-R1.md` — this report.

## Bottom line

**0 CONFIRMED NHL 80–95% sub-market filters.** The only near-signal is `prop_pts pregame price 90-92` (disc +5.79pp, BH-pass, 3/3 folds) but it is untestable on the current 2-date holdout (no prop legs) and must remain **INCONCLUSIVE / hypothesis-only**. For the 4:30 AM ladder, do not promote any NHL sub-market filter as proven; use only as soft caution flags (92-95c, spread-like, prop_ast) pending a holdout that actually contains prop legs.
