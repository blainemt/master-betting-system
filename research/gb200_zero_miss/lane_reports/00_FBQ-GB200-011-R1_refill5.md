# 00_FBQ-GB200-011-R1 refill-5 — NHL C_frontier: pre-registered lead×proximity, adaptive-closest/strict, dispersion cap, agreement-magnitude, away/home gates + tie-break, late-half & Kalshi red-team

**Lane:** 00_FBQ-GB200-011-R1 (`C_frontier`, NHL only) · **Refill pass 5 of the GB200-011 family** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

New versioned report (`00_FBQ-GB200-011-R1_refill5.md`; checked with `git ls-files --error-unmatch`: not git-tracked, did not exist on disk). Existing reports `GB200-011.md`, `GB200-011_refill1.md`, `00_FBQ-GB200-011-R1.md` (refill-2), `00_FBQ-GB200-011-R1_refill3.md`, `00_FBQ-GB200-011-R1_refill4.md` were read and **not modified**. Scripts/intermediates: `research/freebuff_runs/gb200_011_r1d_work/`.

## Summary

- **Scope (NEW variants only; none identical to the 810 prior GB200-011 variants):** this pass tests **67 new main variants** in 7 families — `lead_proximity` 9 (the **pre-registered** refill-4 candidate: lead_h window × proximity-rank |price−0.90|); `proximity_floor` 7 (proximity at floor 0.85 and targets 0.88/0.92); `adaptive_new` 10 (**new** constructions: pick k minimizing |implied−target|, and strict "skip slate if target unreachable"); `dispersion_cap` 12 (**new** ticket-level max−min price spread ≤ w); `agreement_mag` 6 (**new** rank |mp−price| ascending, mp-observed legs only); `away_gate` 18 (**new** home/away gate); `band_away` 5 (**new** band × away). Plus **27 red-team variants**: R1 late-half replication of 10 prior star cells (10), R2 Kalshi-ask replication of new constructions (7), R3 **tie-break robustness** re-test of the same 10 prior stars (10). **Variant count: 94** (cumulative GB200-011 main family: 810 + 67 = **877**; including red-team: **914**).
- **Universe and split:** discovery = NHL `real_distinct_legs`, `is_holdout==0`, pregame (`live != True`): **1,263 legs / 27 dates / 186 games** (2026-10-28…2026-12-27; folds F1 11 dates / F2 9 / F3 7). Secondary real-ask universe = NHL `kalshi_legs_85_95`: **2,203 legs / 51 dates** (2026-10-21…2026-12-26, all pre-start quotes). **Holdout (frozen, scored once):** `is_holdout==1`, pregame: **48 legs / 2 dates (2026-12-28, 2026-12-29) / 17 games** (team_total 26, spread 14, total 8; mp present 5/48).
- **Multiplicity:** BH q=0.10 over the 67 main variants: **0 pass** (min p = 0.09497 → min q = 0.946; rank-1 threshold 0.00149). Bonferroni α=0.10/67=0.001493: **0 pass**. Red-team families separately: R1 **0/10**, R2 **0/7**, R3 **4/10** (q=0.0844 — **only the tie-invariant two-sided-band cells**: band [0.82,0.90] k=3/k=5 and band∧clean_mkt k=3/k=5; this is a re-test of prior cells within a 10-test family, not a new edge claim). Cumulative main family (877): Bonferroni α=0.000114, 0 pass. **No new main-family candidate is BH-passing.**
- **Frontier answer at payout ≥1.25x (n≥10, discovery):** best new cell is `proximity_floor` floor=0.85, rank |price−0.90|, top-price tie-break, dedup, k=3: **14/16 = 0.875**, implied 0.715, median payout **1.37x**, folds **3/3** edge+ (min fold P0 0.833), p_cons=0.123, q=0.946. This is **below** the prior discovery stars (`band∧clean_mkt` k=3 0.938 at 1.39x, untestable on holdout; pool_rich 0.909 at 1.46x; payout_window 0.889 at 1.31x, now shown tie-fragile — see R3). Holdout: leg pool **39 legs 0.949 vs 0.916 (+3.3pp)**, **2/2 tickets hit** (1.28x, 1.33x) — but n=2 < 10 gate → INCONCLUSIVE.
- **Frontier answer at payout ≥1.50x (n≥10):** `proximity_floor` floor=0.85, target 0.90, k=5: **8/10 = 0.800**, implied 0.589, median payout **1.69x**, folds 2/3 (F3 edge −9.7pp), p_cons=0.150; holdout 2/2 tickets hit. At ≥2.00x: **no new variant reaches median payout ≥2.00x at n≥10** (closest: adaptive closest target 0.50 floor 0.80, 12/21=0.571 at 1.97x); the prior best ≥2x cells were not re-tested.
- **Pre-registered `lead(5,15] × proximity(0.90)` did NOT clear the bar:** `(5,15]` floor 0.80 k=3: **6/9 = 0.667** (folds 1/3); k=4 n=5 (1.000), k=5 n=3 (1.000), k=6 n=3 (1.000) — `n<10`; floor 0.85 k=3: **5/6 = 0.833** (folds 3/3, n=6); k=4 n=4. The `(2,5]` window k=3: **9/13 = 0.692** (folds 2/3). So the refill-4 leg-level edge of lead(5,15] (+4.7pp, 3/3 folds) still does **not** convert into an n≥10 top ticket shape; the pre-registered hypothesis is **not supported at adequate n** (INCONCLUSIVE; high P0 only at n=3–6).
- **New constructions all fail to beat the prior frontier:** `adaptive_closest`/`adaptive_strict` at n=16–21: P0 0.55–0.68, folds 1/3 (closest floor 0.85 target 0.80: 13/19=0.684 at 1.26x, folds 1/3); `dispersion_cap` best floor 0.80 w=0.05 k=3: **11/15 = 0.733** at 1.28x, folds 2/3; `agreement_mag` |mp−price| floor 0.85 k=3: **9/12 = 0.750** at 1.40x, folds 1/3 (only 90% of legs have mp); `away_gate` floor 0.85 k=3: **9/12 = 0.750** at 1.26x, folds 1/3 (home gate identical 0.750); `band_away` [0.82,0.90]∧away k=3: **10/12 = 0.833** at 1.37x, folds 2/3, holdout 7 legs −1.7pp edge, 1/1 ticket hit.
- **Red-team headline 1 — tie-order fragility (R3, new):** five of ten prior star cells swing **8.3–22.2pp** purely on how equal-price legs are ordered: `payout_window_f085_[0.60,0.80]` 0.889 (prior sort) → 0.778 (stable order) → 0.667 (market-ticker tie-break, 22.2pp); `orig_f090_k4` 0.900 → 0.700 (20.0pp); `modelfloor_mp080_k3` 0.941 → 0.882 → 0.824 (11.8pp); `pool_rich_R6_k4` 0.909 → 0.818 (9.1pp); `proximity_t090_k5` 0.833 → 0.750 (8.3pp). The **two-sided band [0.82,0.90] / band∧clean_mkt** cells and `proximity_t090_k3` are **tie-invariant (0.0pp)**. This pass uses deterministic `market_ticker` tie-breaks on all new variants. Read-through: the refill-2/4 flagship payout-window cell, the refill-1 modelfloor star, and the pooled-richness cell are **not robust to an arbitrary tie rule**; only the band cells survive.
- **Red-team headline 2 — late-half replication (R1):** with the prior sort convention (cross-check reproduces all prior full-discovery numbers exactly), 8 of 10 prior star cells hit **every** late-half (date ≥ 2026-12-01) ticket: band k3 9/9, band k5 4/4, band_clean k3 9/9, band_clean k5 4/4, pool_rich 4/4, proximity k5 5/5, orig f090 k4 5/5, modelfloor 9/9; payout_window 8/9, proximity k3 8/10. Raw p_cons is 0.040–0.042 for the two band k=3 cells, 0.056 for proximity k5, 0.071 modelfloor; BH over the 10 tests: **0 pass** (min q=0.155). Leave-one-date-out min P0 is 0.818–0.9375 (best-effort date always 2026-10-29; no single-date dependence).
- **Red-team headline 3 — Kalshi real-ask replication (R2):** none of the new constructions transfers to the wider 2,203-leg real-ask universe: proximity t0.90 k=3 **0.609 vs 0.730 (−12.2pp, 1/3 folds)**; adaptive_closest target 0.80 **0.760 vs 0.804 (−4.4pp)**; dispersion w=0.05 k=3 **0.848 vs 0.830 (+1.8pp)** but k=4 **0.675 vs 0.779 (−10.4pp, 0/3 folds)**; all 7 BH q ≥ 0.987. The discovery-side P0s of these shapes are a **real-ticket-leg composition effect**, not a transferable construction.
- **Verdict counts (8 frozen candidates):** INCONCLUSIVE 5, NOT CONFIRMED 3 (`adaptive_new`, `agreement_mag`, `away_gate` — all fail on discovery folds 1/3), **CONFIRMED 0**. Every holdout ticket that was buildable hit (**8/8 tickets across 8 rules**, dependent across rules — descriptive only); holdout leg pools are non-negative for 6/8 rules (best +3.3pp on 39 legs; band_away −1.7pp on 7 legs; family A +8.7pp on 3 legs).
- **Priority 80–95% band:** discovery pregame 80–95 band legs **947 hit 0.8923 vs price 0.8771 (+1.5pp)** — unchanged from prior passes; holdout 80–95 legs **33 hit 0.9091 vs 0.9048 (+0.4pp)**. New discovery leg-level descriptives: `away` +2.5pp (n=430; F1 −1.2 / F2 +4.9 / F3 +0.3), `home` +0.1pp (n=439); `lead(5,15]` +4.7pp (261 legs, 3/3 folds +); `band_clean` +3.2pp (567 legs, 3/3 folds +); `band_082_090` +2.5pp (616 legs, 3/3 folds +). The right-side-of-80% pattern is unchanged: take the highest-price qualifying legs, max one per game, keep the ticket's price window below ~0.90, cap the payout; nothing is confirmed.

## Frontier maps (discovery; cell = P0 / median gross payout (n tickets))

### A lead_proximity (pre-registered from refill-4; rank |price−0.90|, dedup game, deterministic tie-break)

| lead_h window | floor | k=3 | k=4 | k=5 | k=6 |
|---|---|---|---|---|---|
| (5,15] | 0.80 | 0.667 / 1.42x (9) | 1.000 / 1.52x (5) | 1.000 / 1.69x (3) | 1.000 / 1.88x (3) |
| (2,5] | 0.80 | 0.692 / 1.40x (13) | 0.857 / 1.59x (7) | 0.833 / 1.76x (6) | — |
| (5,15] | 0.85 | 0.833 / 1.37x (6) | 1.000 / 1.52x (4) | — | — |

High P0 cells exist only at n=3–6; at n≥10 the two cells (0.667 and 0.692) are below the ungated proximity cell (refill-4: floor 0.80 target 0.90 k=3 = 0.850 n=20). **Pre-registered hypothesis not supported at adequate n.**

### B proximity_floor (rank |price−target|, dedup, deterministic tie-break)

| floor | target | k=3 | k=4 | k=5 |
|---|---|---|---|---|
| 0.85 | 0.90 | **0.875 / 1.37x (16)** | 0.692 / 1.52x (13) | 0.800 / 1.69x (10) |
| 0.80 | 0.88 | 0.650 / 1.47x (20) | 0.684 / 1.67x (19) | — |
| 0.80 | 0.92 | 0.700 / 1.34x (20) | 0.737 / 1.49x (19) | — |

The useful center stays 0.90 on floor 0.85; targets 0.88 and 0.92 are clearly worse.

### C adaptive_new (min2/max10, top-price dedup, deterministic tie-break)

| floor | target | closest P0 / payout (n, mean legs) | strict P0 / payout (n) |
|---|---|---|---|
| 0.80 | 0.80 | 0.667 / 1.28x (21, 2.76) | 0.650 / 1.32x (20) |
| 0.80 | 0.6667 | 0.619 / 1.46x (21, 3.95) | 0.625 / 1.63x (16) |
| 0.80 | 0.50 | 0.571 / 1.97x (21, 5.48) | — |
| 0.85 | 0.80 | **0.684 / 1.26x (19, 2.84)** | 0.667 / 1.31x (18) |
| 0.85 | 0.6667 | 0.632 / 1.45x (19, 4.00) | 0.545 / 1.60x (11) |
| 0.85 | 0.50 | 0.579 / 1.63x (19, 5.26) | — |

All cells 1/3 folds edge+ (target 0.6667 strict 2/3 at n=11–16 but 0.55–0.63 P0). The "closest to target" rule does not fix the one-sided adaptive fragility.

### D dispersion_cap (ticket max−min price ≤ w, top-price dedup, k)

| floor | w | k=3 | k=4 | k=5 |
|---|---|---|---|---|
| 0.85 | 0.03 | 0.727 / 1.20x (11) | 0.556 / 1.35x (9) | 0.667 / 1.53x (6) |
| 0.85 | 0.05 | 0.727 / 1.20x (11) | 0.636 / 1.31x (11) | 0.571 / 1.47x (7) |
| 0.85 | 0.08 | 0.667 / 1.28x (15) | 0.615 / 1.35x (13) | 0.500 / 1.53x (10) |
| 0.80 | 0.05 | **0.733 / 1.28x (15)** | 0.615 / 1.35x (13) | 0.500 / 1.53x (8) |

Price coherence does not lift P0 above the plain floor cells (folds 0–2/3).

### E agreement_mag / F away_home_gate / G band_away (best and notable cells)

| Family | Cell | P0 / payout (n) | folds edge+ | p_cons | q |
|---|---|---|---|---|---|
| E agreement_mag | floor 0.85, |mp−price| asc, k=3 | 0.750 / 1.40x (12) | 1/3 | 0.537 | 0.946 |
| E agreement_mag | floor 0.85, k=4 | 0.636 / 1.48x (11) | 2/3 | 0.666 | 0.946 |
| F away_gate | away, floor 0.85, k=3 | 0.750 / 1.26x (12) | 1/3 | 0.784 | 0.946 |
| F away_gate | home, floor 0.85, k=3 | 0.750 / 1.25x (12) | 2/3 | 0.783 | 0.946 |
| F away_gate | away, floor 0.80, k=3 | 0.714 / 1.29x (14) | 1/3 | 0.795 | 0.946 |
| G band_away | [0.82,0.90]∧away, k=3 | **0.833 / 1.37x (12)** | 2/3 | 0.289 | 0.946 |
| G band_away | [0.82,0.90]∧away, k=4 | 0.727 / 1.54x (11) | 3/3 | 0.371 | 0.946 |
| G band_away | [0.85,0.90]∧away, k=3 | 0.818 / 1.37x (11) | 2/3 | 0.367 | 0.946 |

The away leg-level edge (+2.5pp) does not survive ticket-level folds (1/3); adding the band lifts it to 0.833 but n=12 and holdout pool is only 7 legs (edge −1.7pp).

## Candidate filters (frozen pre-holdout; scored once)

Discovery `n / hit / price` = slate tickets (hit = P(zero misses), price = mean implied ticket price). Holdout `n / hit / price` = pregame holdout **legs** in the rule pool; holdout ticket counts in notes. Fold stability = discovery, edge+ folds and min fold P0.

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NHL | proximity: floor 0.85, rank \|price−0.90\|, dedup, k=3 | 16 / 0.875 / 0.7150 | 3/3 edge+ (min fold P0 0.833) | 39 / 0.949 / 0.9162 (2 tickets, 2 hit: 1.28x, 1.33x) | INCONCLUSIVE |
| NHL | proximity: floor 0.85, rank \|price−0.90\|, dedup, k=5 | 10 / 0.800 / 0.5891 | 2/3 edge+ (min 0.500; F3 −9.7pp) | 39 / 0.949 / 0.9162 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | lead window (2,5]h, floor 0.80, proximity 0.90, k=3 | 13 / 0.692 / 0.6847 | 2/3 edge+ (min 0.600) | 3 / 1.000 / 0.9133 (1 ticket, hit) | INCONCLUSIVE |
| NHL | adaptive closest-to-target: floor 0.85, target 0.80 | 19 / 0.684 / 0.7991 | **1/3 edge+ (min 0.500)** | 39 / 0.949 / 0.9162 (2 tickets, 2 hit) | **NOT CONFIRMED** |
| NHL | dispersion cap w=0.05: floor 0.80, top-price, dedup, k=3 | 15 / 0.733 / 0.7548 | 2/3 edge+ (min 0.600) | 40 / 0.925 / 0.9143 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | agreement magnitude \|mp−price\| asc: floor 0.85, k=3 | 12 / 0.750 / 0.7144 | **1/3 edge+ (min 0.667)** | 5 / 1.000 / 0.9000 (1 ticket, hit) | **NOT CONFIRMED** |
| NHL | away gate: floor 0.85, top-price, dedup, k=3 | 12 / 0.750 / 0.7960 | **1/3 edge+ (min 0.667)** | 17 / 0.941 / 0.9171 (2 tickets, 2 hit) | **NOT CONFIRMED** |
| NHL | band [0.82,0.90] ∧ away, top-price, dedup, k=3 | 12 / 0.833 / 0.7145 | 2/3 edge+ (min 0.667) | 7 / 0.857 / 0.8743 (1 ticket, hit) | INCONCLUSIVE |

**Holdout scored once (separate record):** `holdout_r1d_scores.json`. Verdict gates were written into `eval_holdout_r1d.py` before any holdout row was read: CONFIRMED = BH + ≥2 folds edge+ + holdout tickets ≥10 + holdout P0 within 0.05 of discovery; NOT CONFIRMED = holdout leg edge ≤ −3pp on n≥8 **or** discovery folds ≤1 edge+; else INCONCLUSIVE. Result: **CONFIRMED 0 / NOT CONFIRMED 3 / INCONCLUSIVE 5**. As in every prior GB200-011 pass, the 2-slate holdout cannot yield 10 independent tickets for any rule; the three failures are discovery-fold failures, not holdout failures.

## Red-team detail

### R3 — tie-break robustness of 10 prior star cells (deterministic market_ticker tie-break vs prior code vs stable original order)

| Prior star cell | n | prior-code P0 | stable-order P0 | ticker tie-break P0 | spread | implied | p_cons (tie-robust) | BH q (R3 family) |
|---|---|---|---|---|---|---|---|---|
| band [0.82,0.90] k=3 | 19 | 0.895 | 0.895 | 0.895 | 0.0pp | 0.684 | 0.0338 | 0.084 (pass) |
| band [0.82,0.90] k=5 | 10 | 0.900 | 0.900 | 0.900 | 0.0pp | 0.555 | 0.0251 | 0.084 (pass) |
| band [0.82,0.90]∧clean k=3 | 16 | 0.938 | 0.938 | 0.938 | 0.0pp | 0.699 | 0.0256 | 0.084 (pass) |
| band [0.82,0.90]∧clean k=5 | 10 | 0.900 | 0.900 | 0.900 | 0.0pp | 0.555 | 0.0251 | 0.084 (pass) |
| payout_window f0.85 [0.60,0.80] | 18 | 0.889 | 0.778 | 0.667 | **22.2pp** | 0.758 | 0.878 | 0.878 |
| pool_rich f0.80 R6 k4 | 11 | 0.909 | 0.818 | 0.818 | **9.1pp** | 0.700 | 0.312 | 0.390 |
| proximity t0.90 k3 | 20 | 0.850 | 0.850 | 0.850 | 0.0pp | 0.692 | 0.094 | 0.188 |
| proximity t0.90 k5 | 12 | 0.833 | 0.833 | 0.750 | **8.3pp** | 0.564 | 0.156 | 0.260 |
| orig floor 0.90 k4 | 10 | 0.900 | 0.900 | 0.700 | **20.0pp** | 0.760 | 0.799 | 0.878 |
| modelfloor mp≥0.80 k3 | 17 | 0.941 | 0.882 | 0.824 | **11.8pp** | 0.727 | 0.276 | 0.390 |

All prior full-discovery P0s reproduce exactly under the prior sort convention (cross-check passed). The band cells are tie-invariant because their ticket is filled up to the band ceiling; floor-only / target-implied constructions pick among many equal-price legs, and the arbitrary order determines which games enter the ticket.

### R1 — late-half (date ≥ 2026-12-01) replication of prior stars (prior sort convention)

| Cell | full hits/n (P0) | late hits/n (P0) | late implied | p_cons | BH q | leave-one-date-out min P0 | early-half P0 |
|---|---|---|---|---|---|---|---|
| band [0.82,0.90] k=3 | 17/19 (0.895) | 9/9 (1.000) | 0.704 | 0.0424 | 0.155 | 0.889 | 0.800 |
| band [0.82,0.90] k=5 | 9/10 (0.900) | 4/4 (1.000) | 0.553 | 0.0932 | 0.155 | 0.889 | 0.833 |
| band∧clean k=3 | 15/16 (0.938) | 9/9 (1.000) | 0.700 | 0.0403 | 0.155 | 0.933 | 0.857 |
| band∧clean k=5 | 9/10 (0.900) | 4/4 (1.000) | 0.553 | 0.0932 | 0.155 | 0.889 | 0.833 |
| payout_window f0.85 [0.60,0.80] | 16/18 (0.889) | 8/9 (0.889) | 0.754 | 0.310 | 0.345 | 0.882 | 0.889 |
| pool_rich f0.80 R6 k4 | 10/11 (0.909) | 4/4 (1.000) | 0.673 | 0.206 | 0.294 | 0.900 | 0.857 |
| proximity t0.90 k3 | 17/20 (0.850) | 8/10 (0.800) | 0.703 | 0.391 | 0.391 | 0.842 | 0.900 |
| proximity t0.90 k5 | 10/12 (0.833) | 5/5 (1.000) | 0.563 | 0.0564 | 0.155 | 0.818 | 0.714 |
| orig floor 0.90 k4 | 9/10 (0.900) | 5/5 (1.000) | 0.754 | 0.243 | 0.304 | 0.889 | 0.800 |
| modelfloor mp≥0.80 k3 | 16/17 (0.941) | 9/9 (1.000) | 0.745 | 0.0705 | 0.155 | 0.938 | 0.875 |

No single test passes BH in the 10-test family; the two band k=3 cells are the strongest (raw p≈0.04) and are also the tie-invariant ones.

### R2 — Kalshi 85–95 real-ask universe replication (ask floor 0.85, deterministic tie-break)

| Construction | n | P0 | implied | payout | edge | folds edge+ | p_cons | BH q |
|---|---|---|---|---|---|---|---|---|
| proximity t0.90 k=3 | 46 | 0.609 | 0.730 | 1.37x | −12.2pp | 1/3 | 0.975 | 0.987 |
| proximity t0.90 k=4 | 40 | 0.500 | 0.658 | 1.52x | −15.8pp | 1/3 | 0.987 | 0.987 |
| proximity t0.90 k=5 | 31 | 0.484 | 0.594 | 1.69x | −11.0pp | 1/3 | 0.922 | 0.987 |
| adaptive_closest target 0.80 | 50 | 0.760 | 0.804 | 1.24x | −4.4pp | 1/3 | 0.833 | 0.987 |
| adaptive_closest target 0.6667 | 50 | 0.660 | 0.719 | 1.46x | −5.9pp | 1/3 | 0.859 | 0.987 |
| dispersion w=0.05 k=3 | 46 | 0.848 | 0.830 | 1.19x | +1.8pp | 1/3 | 0.466 | 0.987 |
| dispersion w=0.05 k=4 | 40 | 0.675 | 0.779 | 1.27x | −10.4pp | 0/3 | 0.957 | 0.987 |

## Multiple-testing ledger and variant count

- **New variants tested: 94** — main family **67** (`lead_proximity` 9 + `proximity_floor` 7 + `adaptive_new` 10 + `dispersion_cap` 12 + `agreement_mag` 6 + `away_gate` 18 + `band_away` 5) and red-team families **27** (`star_latehalf` 10 + `kalshi_new` 7 + `star_tiebreak` 10). All 94 logged in `r1d_ledger.jsonl` with n_tickets, hits, P0, wilson_lo, mean implied, median payout, mean legs, p_binom, p_t, p_cons, BH q, BH/Bonferroni flags, fold detail (R1/R3 rows carry per-cell cross-check and robustness fields).
- **BH q=0.10 (main 67): 0 pass** (min p = 0.09497 `agreement_mag`/target cells, min q = 0.946). **Bonferroni α=0.001493: 0 pass.** **BH q=0.10 (R1 10): 0 pass** (min q = 0.155). **BH q=0.10 (R2 7): 0 pass** (min q = 0.987). **BH q=0.10 (R3 10): 4 pass** (only the four two-sided-band cells, q = 0.0844; a re-test of prior stars, not new edges). **Cumulative main family (877):** α = 0.000114, 0 pass.
- **Prior families not re-tested:** GB200-011 (270), refill1 (100), refill-2/R1 (165), refill-3/R1b (160), refill-4/R1c (115) — with the sole exception of the 10 prior star cells reused as the observed side of the new R1/R3 red-team tests (their full-discovery P0s/implied reproduce the prior reports exactly: 0.895/0.684, 0.900/0.555, 0.938/0.699, 0.900/0.555, 0.889/0.758, 0.909/0.700, 0.850/0.692, 0.833/0.564, 0.900/0.760, 0.941/0.727).
- **Frozen candidates: 8** in `frozen_manifest_r1d.json` (3 payout-threshold overall picks + best-of each main family at ≥1.25x, deduped), written before any holdout row was read; holdout scored once in `eval_holdout_r1d.py` → `holdout_r1d_scores.json`.
- **Ledger files:** `research/freebuff_runs/gb200_011_r1d_work/r1d_ledger.jsonl` (94 rows), `r1d_frontier.csv`, `r1d_summary.json`, `r1d_leg_descriptive.json`. (The shared `multiple_testing_ledger_gb200.jsonl` was left untouched, as in prior GB200-011 passes.)

## Data, method and guardrails

- Ticket shape = per-leg pool filter (price floor / two-sided lead window / two-sided band / home-away gate / band∧gate / mp-observed) × selection (fixed top-k by price, proximity-rank \|price−target\|, agreement-magnitude rank \|mp−price\|, closest-to-target k, strict-until-target k, dispersion-capped top-k) × max-one-leg-per-game dedup (deterministic `market_ticker` tie-break on all new variants), one ticket per slate date (`placed_date`). Ticket all-hit = min leg hit; implied = product of real Kalshi leg prices (clipped 0.01–0.999); gross payout = 1/implied. p_cons = max(one-sided binomial vs implied, one-sided t on ticket-level allhit−prodp), identical to prior passes. Folds: F1 <2026-11-22 (11 dates), F2 2026-11-22…2026-12-10 (9 dates), F3 ≥2026-12-11 (7 dates). Holdout leg-level uses a game-clustered one-sided z.
- **CoS-064 synthetic-ask guardrail:** no ROI/EDGE claim from `fs_parlay_legs` `translated_main_fair` (zero-vig) rows; `fs_parlay_legs` was not used at all. All prices are real Kalshi prices (`real_distinct_legs`) or real Kalshi asks (`kalshi_legs_85_95`).
- **ET slate-date / F3 coverage guardrail:** derived slate dates (`placed_date`, `date`) used directly; **no raw UTC timestamp slicing, no box-score JSON joins, no single-date `real_kalshi_combos.jsonl`**; discovery is multi-date (27 dates, F1/F2/F3 = 11/9/7), Kalshi replication multi-date (51 dates, 10-21…12-26, all pre-start quotes, none in holdout window).
- **Maker-fill guardrail:** no maker-priced ROI/EDGE claim; all prices are real Kalshi asks/taker prices, so `maker_fill_simulator.py` is not triggered.
- **Holdout guardrail:** `is_holdout==1` rows (2026-12-28/29) were excluded from discovery, folds, freezing and the main ledger; 8 candidates frozen pre-holdout and scored exactly once. Descriptive holdout numbers quoted in this report come from that single scoring run. No rule was chosen, tuned or re-scored with holdout knowledge; the R1/R2/R3 red-team families were run discovery-only.
- **Compute-plane guardrail (CoS-108):** all local Python stayed lightweight (1,263 discovery legs / 2,203 Kalshi legs / 94 variants, closed-form p-values, ~31–66 s per script, well under 512 MB); no bootstrap, no Monte Carlo, no training, no Agent37/Runpod offload needed. Intermediate files total < 1 MB; no raw prediction dumps were written (disk hygiene satisfied).
- **Read-only / no-betting:** no SQLite database was opened or written; no bets, orders, recorders, stall watchdogs, `kalshi_refresh_loop.sh`, port 8787, `forever2.sh`, live models, other agents' processes or `fb_*` tmux sessions touched; no secrets read or printed; no git commit/push. Existing lane reports were not overwritten (this is a new versioned filename).

## Files

- Scripts/results: `research/freebuff_runs/gb200_011_r1d_work/` — `scan_r1d.py`, `eval_holdout_r1d.py`, `r1d_ledger.jsonl` (94 rows), `r1d_frontier.csv`, `r1d_summary.json`, `r1d_leg_descriptive.json`, `frozen_manifest_r1d.json`, `holdout_r1d_scores.json`, `scan_r1d.log`, `eval_holdout_r1d.log`.
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-011-R1_refill5.md` (new versioned filename; prior reports untouched).
- Prior artifacts (read-only): `lane_reports/GB200-011.md`, `GB200-011_refill1.md`, `00_FBQ-GB200-011-R1.md`, `00_FBQ-GB200-011-R1_refill3.md`, `00_FBQ-GB200-011-R1_refill4.md`; work dirs `gb200_011_nhl_c_frontier_work/`, `gb200_011_refill1_work/`, `gb200_011_r1_work/`, `gb200_011_r1b_work/`, `gb200_011_r1c_work/`.
