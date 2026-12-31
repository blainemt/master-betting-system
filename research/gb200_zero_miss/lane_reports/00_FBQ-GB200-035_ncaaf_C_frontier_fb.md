# GB200-035 — NCAAF C_frontier: legs-vs-payout zero-miss frontier

**Lane:** C_frontier (NCAAF only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no git push.**

## Summary

- **Universe:** NCAAF Kalshi 85–95c pregame extract — **10,816 legs, 58 slates, 1,306 games, 2026-08-27..2026-11-28** (real asks 0.85–0.95; min 85c, max 95c). Holdout rows on/after 2026-12-28: **0** in the main Kalshi extract and **0** in `real_distinct_legs.parquet` (cfb n=68, max placed_date 2026-12-26). Supplemental `real_ticket_legs_export.csv` (ET slate dates): 24 NCAAF rows on/after 2026-12-28 ET, **13 settled on 2026-12-29 (one game, HOU-ORE), 13/13 hit, mean fill 0.882**; one game cannot form a k≥2 distinct-game ticket → holdout ticket n=0. **No NCAAF finding can be CONFIRMED.**
- **Per-leg baseline (85–95 band):** hit **87.41%** vs ask **90.06%** (**-2.65pp** vs ask), vs mid **87.44%** (**-0.03pp** vs mid). The hit−ask gap is almost entirely the bid-ask spread (taker cost), not market miscalibration.
- **Unfiltered legs-vs-payout frontier (one highest-ask eligible leg per game, max one leg/game, same slate):** **negative EV vs ask at every floor×leg-count cell**. P(zero misses) falls faster than the payout grows. Best empirical P(zero misses) at a ≥2.0x median payout is `floor=0.92, k=12`: P0 **44.4%** vs implied **48.3%** (edge −3.9pp; ROI −7.3%; median payout **2.01x**; n=1,213, 13 slates) → NOT CONFIRMED. The independent per-leg model (highest-ask leg per game) gives best at ≥2x payout `floor=0.95, k=14`: P0 **44.4%** at **2.05x** payout, EV **−9.0%** before fees.
- **Highest P(zero misses) at a meaningful payout (≥2.0x) — filtered pool:** `Spread + 60m + width≤1c, floor=0.85, k=10` (highest-ask leg per game on the 10 big slates with ≥10 qualifying games): P0 **68.6%** vs implied **45.9%** (+22.8pp), median payout **2.14x**, gross ROI **+52.4%**, n=966 simulated tickets across 10 slates (345 selected game-legs: hit 94.78% vs ask 92.48%, +2.30pp per leg). Cluster p=0.014, 3/3 folds, LODO min edge +18.2pp, but only 6/10 slates positive and **it fails BH q=0.10 / Bonferroni within its family and globally** → **NOT CONFIRMED** (discovery hypothesis only).
- **Other payout points (best filtered shapes):** at ≥1.5x payout `side=no+60m+width≤1c, floor=0.93, k=8`: P0 **77.0%** at **1.62x** (implied 61.9%, edge +15.2pp, ROI +24.7%, p=0.091) → NOT CONFIRMED. At ≥3.0x payout `non-Total+side=no+60m+width≤1c, floor=0.85, k=14`: P0 **47.1%** at **3.21x** (implied 30.9%, edge +16.2pp, ROI +58.7%, p=0.091, 4/10 slates positive) → NOT CONFIRMED.
- **Priority — per-leg accuracy 80–95 band / right side:** at the same mean ask (90.06c), `side=no` hits **88.02%** vs `side=yes` **85.61%**; `Spread` **88.14%** vs `ML` **88.91%** vs `Total` **86.24%**; `60m` quote **87.72%** vs `30m` **86.63%**; narrow `width≤1c` **88.98%** vs `width>5c` **83.76%** (wide is mostly spread cost: +1.43pp vs mid). The only slices with positive edge over ask are `non-Total+60m+width≤1c` (n=2,002, hit **92.06%** vs ask **89.66%**, +2.40pp, 3/3 folds, p=0.00175) and `Spread+60m+width≤1c` (n=1,702, hit **92.01%** vs ask **89.59%**, +2.42pp, 3/3 folds, p=0.00648). Both match prior GB200-033 discoveries; both fail global BH across all 632 evaluable variants; no holdout rows.
- **Verdict:** No NCAAF ticket shape or filter is **CONFIRMED**. The unfiltered frontier is priced fairly at mid and loses the spread at ask. The best discovery shapes (narrow 60m non-Total/Spread legs, compounded to 2–3x) are **INCONCLUSIVE / NOT CONFIRMED** and need 2026-27 holdout rows before use.

## Frontier method

- **Sport filter:** NCAAF only (`kalshi_legs_85_95.csv.gz`, `sport == "NCAAF"`); no pooling. `fs_parlay_legs.parquet` has no NCAAF rows (0), `live_states_preholdout.jsonl` has no NCAAF rows; not used.
- **Per-leg floor:** minimum eligible real ask per leg (0.85, 0.86, …, 0.95). Ask is the real observed Kalshi ask; no synthetic/fair-price row is used (guardrail CoS-064).
- **Ticket shape:** leg count k ∈ {1,2,3,4,5,6,7,8,10,12,14,16,20} (primary) / {1,2,3,5,8,10,12,14} (filtered). Within each slate date, eligible legs with ask ≥ floor are deduplicated to **one leg per game** (highest-ask eligible leg; tie → side=no then ticker). Tickets are k distinct-game legs on the same slate. Where a slate has C(G,k) ≤ 100 eligible combinations all are evaluated, else 100 deterministic random subsets.
- **P(zero misses):** empirical share of simulated tickets whose k legs all hit (`outcome_hit == 1`). Implied zero-miss probability = product of leg asks. Edge = empirical P0 − implied P0. ROI = mean(all_hit × payout − 1) at ask prices. **Payout** = product(1/ask), a multiplicative decimal payout (stake included, gross); Kalshi combo fees/slippage/liquidity are not modeled. This is not a maker ROI claim; no maker fill simulation is needed since all prices are taker asks.
- **Inference / folds:** cluster-robust t test over slate dates on the pooled ticket edge (Liang–Zeger sandwich for weighted mean, df = dates−1); date-cluster bootstrap 95% CI (B=500) reported in JSON/CSV. Folds: F1 2026-08-27..10-17, F2 2026-10-20..11-07, F3 2026-11-10..11-28 (same as prior lanes). Fold stability = folds (with ≥20 tickets) whose edge sign matches discovery. LODO = leave-one-date-out min edge.
- **Formal multiplicity families:** A = primary floor×k grid (m_eval=135 of 143); B = filtered-pool floor×k grid (m_eval=477 of 640); C = 20 per-leg filter rules (all evaluable). Global BH/Bonferroni over all **632** evaluable formal variants. Evaluable = n_tickets ≥ 100 and dates ≥ 10; small cells stay in the ledger but are skipped, not counted. BH q=0.10 and Bonferroni α=0.05.
- **Holdout handling:** main Kalshi NCAAF extract has 0 rows ≥ 2026-12-28, so discovery = all rows. The frozen rule (selected from discovery only: max P0 with median payout ≥ 2.0x, n≥100, dates≥10) is `Spread+60m+width≤1c|floor=0.85|k=10`; it is scored once on the supplemental export after selection. Supplemental UTC timestamps were converted to America/New_York ET slate dates before the holdout filter.

## Per-leg calibration — 80–95% band (reference slices, descriptive)

| Slice | n | Hit | Ask | Mid | Hit−Ask | Hit−Mid | Folds same sign |
|---|---:|---:|---:|---:|---:|---:|---|
| `ask_band=0.85-0.87` | 1,772 | 83.86% | 85.53c | 83.59c | -1.67pp | +0.27pp | 3/3 |
| `ask_band=0.87-0.89` | 2,149 | 84.88% | 87.53c | 85.24c | -2.66pp | -0.37pp | 3/3 |
| `ask_band=0.89-0.91` | 1,868 | 85.33% | 89.50c | 87.33c | -4.16pp | -2.00pp | 3/3 |
| `ask_band=0.91-0.93` | 2,101 | 88.67% | 91.53c | 88.93c | -2.86pp | -0.26pp | 3/3 |
| `ask_band=0.93-0.94` | 995 | 91.66% | 93.00c | 90.42c | -1.34pp | +1.24pp | 2/3 |
| `ask_band=0.94-0.95` | 1,931 | 91.92% | 94.47c | 90.37c | -2.55pp | +1.55pp | 3/3 |

| Slice | n | Hit | Ask | Mid | Hit−Ask | Hit−Mid | Folds same sign |
|---|---:|---:|---:|---:|---:|---:|---|
| `all_85_95` | 10,816 | 87.41% | 90.06c | 87.44c | -2.65pp | -0.03pp | 3/3 |
| `side=no` | 8,058 | 88.02% | 90.06c | 87.60c | -2.04pp | +0.42pp | 3/3 |
| `side=yes` | 2,758 | 85.61% | 90.06c | 86.97c | -4.46pp | -1.36pp | 3/3 |
| `Spread` | 6,030 | 88.14% | 90.05c | 87.86c | -1.91pp | +0.29pp | 3/3 |
| `ML` | 433 | 88.91% | 89.96c | 89.42c | -1.05pp | -0.51pp | 2/3 |
| `Total` | 4,353 | 86.24% | 90.09c | 86.67c | -3.85pp | -0.43pp | 3/3 |
| `width<=1c` | 5,574 | 88.98% | 89.77c | 89.27c | -0.78pp | -0.28pp | 3/3 |
| `width>5c` | 2,617 | 83.76% | 90.77c | 82.33c | -7.01pp | +1.43pp | 3/3 |
| `quote=60m` | 6,798 | 87.72% | 90.04c | 86.95c | -2.33pp | +0.77pp | 2/3 |
| `quote=30m` | 3,127 | 86.63% | 89.94c | 88.67c | -3.31pp | -2.03pp | 3/3 |
| `Spread+60m+width<=1c` | 1,702 | 92.01% | 89.59c | 89.09c | +2.42pp | +2.92pp | 3/3 |
| `non-Total+60m+width<=1c` | 2,002 | 92.06% | 89.66c | 89.16c | +2.40pp | +2.90pp | 3/3 |
| `ML+side=yes+60m` | 160 | 93.12% | 90.11c | 89.57c | +3.02pp | +3.55pp | 3/3 |

## Primary frontier map — all NCAAF legs (floor × leg count)

Representative rows; the complete 143-cell grid is in `frontier_primary_NCAAF.csv`. `sel per-leg hit/ask` is the pool of highest-ask eligible legs per game used to build tickets.

| Floor | k | Sel per-leg hit / ask | Tickets n (slates) | P(zero misses) | Implied P0 | Edge | Median payout | ROI | Folds |
|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| 0.85 | 1 | 92.11% / 93.4c | 1266 (58) | 91.9% | 93.4% | -1.46pp | 1.06x | -1.6pp | 3/3 |
| 0.85 | 2 | 92.11% / 93.4c | 1700 (51) | 84.2% | 86.6% | -2.45pp | 1.13x | -2.9pp | 2/3 |
| 0.85 | 3 | 92.11% / 93.4c | 1798 (41) | 77.6% | 80.7% | -3.11pp | 1.20x | -4.0pp | 2/3 |
| 0.85 | 5 | 92.11% / 93.4c | 1696 (22) | 66.2% | 69.7% | -3.58pp | 1.36x | -5.6pp | 2/3 |
| 0.85 | 8 | 92.11% / 93.4c | 1601 (17) | 52.1% | 56.8% | -4.68pp | 1.62x | -8.9pp | 2/3 |
| 0.85 | 10 | 92.11% / 93.4c | 1511 (16) | 42.7% | 49.0% | -6.33pp | 1.84x | -14.2pp | 2/3 |
| 0.85 | 12 | 92.11% / 93.4c | 1326 (15) | 36.3% | 42.9% | -6.62pp | 2.06x | -12.2pp | 3/3 |
| 0.85 | 14 | 92.11% / 93.4c | 1300 (13) | 26.9% | 37.6% | -10.64pp | 2.33x | -24.9pp | 3/3 |
| 0.85 | 20 | 92.11% / 93.4c | 1221 (13) | 16.9% | 25.8% | -8.88pp | 3.27x | -27.7pp | 3/3 |
| 0.90 | 1 | 92.63% / 94.0c | 1155 (57) | 92.4% | 94.0% | -1.58pp | 1.06x | -1.7pp | 3/3 |
| 0.90 | 2 | 92.63% / 94.0c | 1635 (50) | 86.1% | 87.8% | -1.71pp | 1.13x | -2.0pp | 2/3 |
| 0.90 | 3 | 92.63% / 94.0c | 1735 (40) | 79.8% | 82.2% | -2.35pp | 1.20x | -3.0pp | 2/3 |
| 0.90 | 5 | 92.63% / 94.0c | 1636 (22) | 67.7% | 72.0% | -4.29pp | 1.36x | -6.6pp | 2/3 |
| 0.90 | 8 | 92.63% / 94.0c | 1545 (16) | 55.5% | 59.3% | -3.87pp | 1.62x | -7.2pp | 2/3 |
| 0.90 | 10 | 92.63% / 94.0c | 1412 (16) | 47.0% | 52.3% | -5.38pp | 1.82x | -10.5pp | 2/3 |
| 0.90 | 12 | 92.63% / 94.0c | 1313 (14) | 34.4% | 45.7% | -11.27pp | 2.06x | -24.4pp | 3/3 |
| 0.90 | 14 | 92.63% / 94.0c | 1300 (13) | 29.5% | 40.2% | -10.71pp | 2.31x | -26.7pp | 3/3 |
| 0.90 | 20 | 92.63% / 94.0c | 1200 (12) | 17.6% | 28.1% | -10.48pp | 3.24x | -36.9pp | 3/3 |
| 0.93 | 1 | 93.61% / 94.5c | 998 (57) | 93.4% | 94.5% | -1.07pp | 1.05x | -1.1pp | 3/3 |
| 0.93 | 2 | 93.61% / 94.5c | 1456 (48) | 89.8% | 89.0% | +0.82pp | 1.12x | +0.9pp | 2/3 |
| 0.93 | 3 | 93.61% / 94.5c | 1528 (36) | 85.1% | 84.0% | +1.10pp | 1.19x | +1.3pp | 2/3 |
| 0.93 | 5 | 93.61% / 94.5c | 1440 (19) | 75.8% | 74.8% | +0.99pp | 1.33x | +1.4pp | 1/3 |
| 0.93 | 8 | 93.61% / 94.5c | 1345 (14) | 62.2% | 62.8% | -0.61pp | 1.57x | -0.9pp | 2/3 |
| 0.93 | 10 | 93.61% / 94.5c | 1267 (14) | 49.9% | 55.9% | -6.05pp | 1.76x | -10.9pp | 2/3 |
| 0.93 | 12 | 93.61% / 94.5c | 1201 (13) | 42.1% | 49.7% | -7.59pp | 1.99x | -15.0pp | 3/3 |
| 0.93 | 14 | 93.61% / 94.5c | 1200 (12) | 33.8% | 44.3% | -10.42pp | 2.23x | -23.3pp | 3/3 |
| 0.93 | 20 | 93.61% / 94.5c | 1101 (12) | 19.3% | 31.5% | -12.29pp | 3.13x | -39.1pp | 3/3 |
| 0.95 | 1 | 94.36% / 95.0c | 603 (43) | 94.4% | 95.0% | -0.64pp | 1.05x | -0.7pp | 2/3 |
| 0.95 | 2 | 94.36% / 95.0c | 997 (31) | 89.2% | 90.2% | -1.08pp | 1.11x | -1.2pp | 2/3 |
| 0.95 | 3 | 94.36% / 95.0c | 1033 (21) | 84.7% | 85.7% | -1.03pp | 1.17x | -1.2pp | 2/3 |
| 0.95 | 5 | 94.36% / 95.0c | 955 (14) | 69.5% | 77.4% | -7.85pp | 1.29x | -10.1pp | 2/3 |
| 0.95 | 8 | 94.36% / 95.0c | 900 (9) | 56.3% | 66.3% | -10.01pp | 1.51x | -15.1pp | 2/3 |
| 0.95 | 10 | 94.36% / 95.0c | 900 (9) | 52.3% | 59.9% | -7.54pp | 1.67x | -12.6pp | 2/3 |
| 0.95 | 12 | 94.36% / 95.0c | 813 (9) | 46.0% | 54.0% | -8.03pp | 1.85x | -14.9pp | 2/3 |
| 0.95 | 14 | 94.36% / 95.0c | 800 (8) | 42.0% | 48.8% | -6.77pp | 2.05x | -13.9pp | 2/3 |
| 0.95 | 20 | 94.36% / 95.0c | 800 (8) | 24.6% | 35.8% | -11.22pp | 2.79x | -31.3pp | 3/3 |

**Reading:** higher floor raises per-leg accuracy but the ask rises faster; longer k multiplies the per-leg negative edge. Unfiltered, P(zero misses) at ≥2x payout is ~31–44% at a ~2.0–2.3x payout. Best unfiltered at ≥1.5x: `floor=0.92, k=7` P0 68.2% at 1.51x (implied 65.4%, edge +2.8pp, ROI +4.6%, p=0.29, folds 2/3) — NOT CONFIRMED.

## Best ticket shapes at meaningful payout thresholds (frozen selection rule: max P0 with median payout ≥ threshold, n≥100, slates≥10)

| Payout ≥ | Scope | Shape (highest-ask leg/game, same slate) | Tickets n (slates) | P(zero misses) | Implied P0 | Edge | Median payout | ROI | Cluster p | Folds | LODO min edge | Verdict |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|
| 1.5x | Filtered | `side=no+quote=60m+width<=1c|floor=0.93|k=8` | 810 (10) | 77.0% | 61.9% | +15.16pp | 1.62x | +24.7pp | 0.091 | 3/3 | +11.8pp | **NOT CONFIRMED** (BH False, Bonf False) |
| 1.5x | Unfiltered | `all|floor=0.92|k=7` | 1410 (17) | 68.2% | 65.4% | +2.78pp | 1.51x | +4.6pp | 0.290 | 2/3 | +0.3pp | **NOT CONFIRMED** |
| 2.0x | Filtered | `Spread+60m+width<=1c|floor=0.85|k=10` | 966 (10) | 68.6% | 45.9% | +22.77pp | 2.14x | +52.4pp | 0.014 | 3/3 | +18.2pp | **NOT CONFIRMED** (BH False, Bonf False) |
| 2.0x | Unfiltered | `all|floor=0.92|k=12` | 1213 (13) | 44.4% | 48.3% | -3.93pp | 2.01x | -7.3pp | 0.811 | 2/3 | -6.5pp | **NOT CONFIRMED** |
| 3.0x | Filtered | `non-Total+side=no+60m+width<=1c|floor=0.85|k=14` | 901 (10) | 47.1% | 30.9% | +16.20pp | 3.21x | +58.7pp | 0.091 | 3/3 | +8.8pp | **NOT CONFIRMED** (BH False, Bonf False) |
| 3.0x | Unfiltered | `all|floor=0.92|k=20` | 1200 (12) | 24.4% | 29.8% | -5.35pp | 3.20x | -14.5pp | 0.904 | 3/3 | -7.8pp | **NOT CONFIRMED** |

## Candidate filters

Holdout n/hit/price is `0 / — / —` for every rule (no NCAAF holdout tickets). Price is the market-implied zero-miss probability product(ask) for ticket shapes, and mean real ask for per-leg rules. Gaps are probability points (not ROI); ROI is gross taker ask pricing.

### Ticket-shape candidates (ticket rules; n = simulated tickets)

| Sport | Rule | Discovery n | Discovery hit (P0) | Discovery price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---|---|---|---|
| NCAAF | **Spread+60m+width≤1c**, floor 0.85, k=10 — best P0 at ≥2.0x payout; 10 big slates | 966 | 68.6% | 45.9% implied; per-leg ask 92.5c; payout 2.14x | 3/3 (F1 +25.3pp, F2 +17.2pp, F3 +25.2pp) | 0 / — / — | **NOT CONFIRMED (p=0.014; fails BH/Bonf; 6/10 slates +)** |
| NCAAF | **side=no+60m+width≤1c**, floor 0.93, k=8 — best P0 at ≥1.5x payout | 810 | 77.0% | 61.9% implied; per-leg ask 94.2c; payout 1.62x | 3/3 (F1 +19.6pp, F2 +16.3pp, F3 +6.5pp) | 0 / — / — | **NOT CONFIRMED (p=0.091; fails BH/Bonf; 6/10 slates +)** |
| NCAAF | **non-Total+side=no+60m+width≤1c**, floor 0.85, k=14 — best P0 at ≥3.0x payout | 901 | 47.1% | 30.9% implied; per-leg ask 92.1c; payout 3.21x | 3/3 (F1 +7.7pp, F2 +29.9pp, F3 +12.7pp) | 0 / — / — | **NOT CONFIRMED (p=0.091; fails BH/Bonf; 4/10 slates +)** |
| NCAAF | **all** (unfiltered), floor 0.92, k=12 — best unfiltered P0 at ≥2.0x payout | 1213 | 44.4% | 48.3% implied; per-leg ask 94.3c; payout 2.01x | 2/3 (F1 +0.7pp, F2 -13.9pp, F3 -5.2pp) | 0 / — / — | **NOT CONFIRMED (edge −3.9pp; p=0.81; folds 2/3)** |
| NCAAF | **non-Total+60m+width≤1c**, floor 0.93, k=2 — smallest p in filtered grid (payout only 1.13x) | 1010 | 95.5% | 88.5% implied; per-leg ask 94.1c; payout 1.13x | 3/3 (F1 +5.6pp, F2 +10.0pp, F3 +6.2pp) | 0 / — / — | **NOT CONFIRMED (p=0.00063; fails BH (m=477 threshold 0.00021); payout 1.13x)** |
| NCAAF | **Spread+60m+width≤1c**, floor 0.85, k=8 — highest P0 at 1.87x payout | 1019 | 75.1% | 53.1% implied; per-leg ask 92.5c; payout 1.87x | 3/3 (F1 +24.0pp, F2 +17.9pp, F3 +22.8pp) | 0 / — / — | **NOT CONFIRMED (p=0.0047; fails BH; 9/13 slates +)** |
| NCAAF | **Spread+60m+width≤1c**, floor 0.95, k=10 — degenerate cell (2 tickets, 2 slates) | 2 | 100.0% | 59.9% implied; per-leg ask 95.0c; payout 1.67x | 0/0 (F1 +40.1pp, F2 +40.1pp, F3 —) | 0 / — / — | **NOT CONFIRMED (n<100: skipped from formal family)** |

### Per-leg candidate filters (n = legs; threshold-free 85–95 pool)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---|---|---|---|
| NCAAF | `non-Total+60m+width<=1c` | 2002 | 92.06% | 89.66c ask (89.16c mid) | 3/3 | 0 / — / — | **INCONCLUSIVE (family BH+Bonf pass; fails global BH/Bonf (m=632); no holdout)** |
| NCAAF | `Spread+60m+width<=1c` | 1702 | 92.01% | 89.59c ask (89.09c mid) | 3/3 | 0 / — / — | **NOT CONFIRMED (family BH pass; Bonf fail; fails global; no holdout)** |
| NCAAF | `non-Total+side=no+60m+width<=1c` | 1718 | 91.68% | 89.67c ask (89.17c mid) | 3/3 | 0 / — / — | **NOT CONFIRMED (p=0.017; fails multiplicity)** |
| NCAAF | `ML+side=yes+60m` | 160 | 93.12% | 90.11c ask (89.57c mid) | 3/3 | 0 / — / — | **NOT CONFIRMED (p=0.075; fails multiplicity)** |
| NCAAF | `width<=1c+60m` | 2964 | 90.65% | 89.70c ask (89.20c mid) | 2/3 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | `side=no+quote=60m+width<=1c` | 2224 | 90.65% | 89.70c ask (89.20c mid) | 2/3 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | `Spread+side=no+60m` | 3347 | 89.60% | 90.12c ask (87.53c mid) | 2/3 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | `ML` | 433 | 88.91% | 89.96c ask (89.42c mid) | 2/3 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | `side=no+non-Total+width<=1c` | 3241 | 88.89% | 89.78c ask (89.28c mid) | 2/3 | 0 / — / — | **NOT CONFIRMED** |
| NCAAF | `side=no+width<=1c` | 4222 | 88.92% | 89.79c ask (89.29c mid) | 2/3 | 0 / — / — | **NOT CONFIRMED** |

## Holdout detail

- **Official holdout (slate date ≥ 2026-12-28):** Kalshi 85–95 NCAAF extract max date 2026-11-28 → **n=0**; `real_distinct_legs.parquet` cfb max placed_date 2026-12-26, `is_holdout` all 0 → **n=0**.
- **Supplemental export (not used for selection):** `research/claude_handoff/real_ticket_legs_export.csv` converted UTC→America/New_York ET: 24 NCAAF rows on/after 2026-12-28 ET (11 unfinalized on 2026-12-30), **13 settled all from one game on 2026-12-29 ET (HOU-ORE), 13/13 hit, mean fill price 0.8823**. The frozen rule needs k=10 distinct games on one slate; the holdout slate has 1 distinct game → **holdout ticket n=0**. Per-leg holdout is one game and cannot confirm or reject any rule; verdict **NOT CONFIRMED**.
- Frozen rule selected from discovery only (max P0 at ≥2.0x median payout, n≥100, dates≥10): `Spread+60m+width<=1c|floor=0.85|k=10`. It is not favourable under multiplicity (BH/Bonf fail), so the frozen score cannot promote it; the holdout has no ticket rows.

## Variant count, multiplicity, and artifacts

- **Formal variants tested: 803** = 143 primary frontier cells (A) + 640 filtered frontier cells (B) + 20 per-leg filters (C). Evaluable (n≥100 and dates≥10): 135 + 477 + 20 = **632**; skipped small cells: 8 + 163 + 0. Descriptive reference slices (not counted): 19.
- **Multiplicity results (BH q=0.10 / Bonferroni α=0.05 within family and globally across 632):** A: 0 BH / 0 Bonf / 0 discovery pass (folds ok 42); B: 0 BH / 0 Bonf / 0 discovery pass (folds ok 201); C: 2 BH / 1 Bonf / 1 discovery pass; **global: 0 BH, 0 Bonferroni pass**.
- The one discovery passer is the per-leg filter `non-Total+60m+width≤1c`: family-wise BH+Bonferroni pass + 3/3 folds, but it is one of 632 evaluable variants globally (fails global BH/Bonf) and has no holdout rows → **INCONCLUSIVE**, not usable as a confirmed edge. It replicates the prior GB200-033 `Spread+60m+width≤1c` / non-Total family.
- **Files** (all under `research/freebuff_runs/00_FBQ-GB200-035_ncaaf_C_frontier_fb_work/`): `gb200_035_c_frontier_fb.py` (analysis), `build_report_035.py` (report), `ledger_035_frontier.csv` (all variants + reference slices), `frontier_primary_NCAAF.csv` (143-cell primary grid), `frontier_035_all.csv` (A+B), `per_leg_slices_035.csv`, `per_leg_filters_035.csv`, `summary_035.json`, `frozen_rule_035.json`, `run.log`.
- **Guardrails / limitations:** real Kalshi asks only (no `translated_main_fair`/synthetic-fair ROI claim; no maker claim, so no maker adverse-selection simulation needed); taker asks are gross of Kalshi combo fees/liquidity; single NCAAF season (2026), 58 slates heavily concentrated in ~10 big Saturday slates (median 3 games/slate, max 115); filtered frontier cells with large k exist only on big slates (10 dates) and depend on the highest-ask-leg-per-game selection rule; simulated ticket draws within a slate share games (cluster inference is by slate date); no NCAAF holdout tickets exist. No databases opened or modified, no running processes touched, no bets, no git commit/push. No raw prediction dumps created (compact CSVs/JSONs only).
