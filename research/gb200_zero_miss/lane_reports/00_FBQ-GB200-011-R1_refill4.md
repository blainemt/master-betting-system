# 00_FBQ-GB200-011-R1 refill-4 — NHL C_frontier: quote-timing / payout-cap / anchor / rich-slate / proximity / rest / use-all / band×feature variants + rank-vs-random & Kalshi adaptive red-team

**Lane:** 00_FBQ-GB200-011-R1 (`C_frontier`, NHL only) · **Refill pass 4 of the GB200-011 family** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

New versioned report (`00_FBQ-GB200-011-R1_refill4.md`; not git-tracked before writing, checked with `git ls-files --error-unmatch`). Existing reports `GB200-011.md`, `GB200-011_refill1.md`, `00_FBQ-GB200-011-R1.md` (refill-2), `00_FBQ-GB200-011-R1_refill3.md` were read and **not modified**. Scripts/intermediates: `research/freebuff_runs/gb200_011_r1c_work/`.

## Summary

- **Scope (NEW variants only; none identical to the 695 prior GB200-011 variants):** this pass tests **115 new variants** — 107 candidate-building in 9 families (`lead_window_topk` 27: two-sided quote-timing windows lead_h ∈ (0,2]/(2,5]/(5,15]; `payout_window_topk` 9: two-sided implied window with payout **cap**; `anchor_fill` 24: tier-mix tickets with m anchors ≥0.93/0.95 + mid-band fill; `pool_rich_topk` 10: slate pool-richness gate R∈{6,8,10}; `proximity_topk` 6: rank by |price−target| (0.87/0.90); `rest2_topk` 9: rest_days==2 gate; `useall_cap` 9: take all dedup legs up to cap 4/6/8; `band_feature` 9: refill-3 window [0.82,0.90] × feature gates; `kalshi_adaptive` 4: adaptive red-team on the wider Kalshi 85–95 universe) + **8 red-team variants** (`rank_redteam_random`: hypergeometric random-selection baseline for 8 prior best cells). **Variant count: 115** (cumulative GB200-011 family: 695 + 115 = **810**).
- **Universe and split:** discovery = NHL `real_distinct_legs`, `is_holdout==0`, pregame (`live != True`): **1,263 legs / 27 dates / 186 games** (2026-10-28…2026-12-27; folds F1 11 dates / F2 9 / F3 7). Secondary real-ask universe = NHL `kalshi_legs_85_95`: **2,203 legs / 51 dates** (2026-10-21…2026-12-26, all pre-start quotes). **Holdout (frozen, scored once):** `is_holdout==1`, pregame: **48 legs / 2 dates (2026-12-28, 2026-12-29) / 17 games**.
- **Multiplicity:** BH q=0.10 over the 107 main variants: **0 pass** (min p = 0.0251 → min q = 0.853; rank-1 threshold 0.000935). Bonferroni α=0.10/107=0.000935: 0 pass. Separate BH over the 8 red-team tests: 0 pass (min q = 0.722). Cumulative family (810): Bonferroni α=0.000123, 0 pass. **No candidate below is BH-passing.**
- **Frontier answer at payout ≥1.25x (n≥10, discovery):** highest P(zero misses) is `band_feature` [0.82,0.90] ∧ `clean_mkt`, top-price, dedup, k=3: **15/16 = 0.938**, mean implied 0.699, median payout **1.39x**, folds 3/3 edge+ (min fold P0 0.833), p_cons=0.0256, q=0.853 — **but its holdout pool is only 1 leg** (holdout is game-market-only, mostly priced ≥0.90), so it cannot be holdout-tested. Best **holdout-buildable** shape at ≥1.25x: `payout_window` floor=0.85, implied ∈[0.60,0.80] (payout capped ≈1.25–1.67x), top-price dedup: **16/18 = 0.889**, implied 0.758, payout **1.31x**, mean 3.28 legs, folds 3/3 (min 0.833); holdout **2/2 tickets hit** (1.28x, 1.33x), holdout leg pool 39 legs 0.949 vs 0.916 (+3.3pp). Runner-ups: `pool_rich` floor=0.80 R=6 k=4 **10/11 = 0.909** at **1.46x** (folds 3/3) and `proximity` target=0.90 k=3 **17/20 = 0.850** at **1.40x** (folds 3/3).
- **Frontier answer at payout ≥1.50x (n≥10):** `band_feature` clean_mkt k=5 **9/10 = 0.900** at **1.75x** (untestable on holdout — 1 leg); best non-clean cell: `proximity` target=0.90 k=5 **10/12 = 0.833** at **1.69x** (folds 3/3) — it was **not** among the 10 frozen picks (the frozen E pick was k=3 by the pre-set best-P0-at-≥1.25 rule), so it carries **no holdout score this pass** and is pre-registered for the next one. At ≥2.00x: `payout_window` floor=0.80, implied ∈[0.40,0.50] **7/12 = 0.583** at **2.15x** (folds 2/3) — note prior passes reached 0.700 at 2.25–2.33x; the new payout-cap construction trades P0 for guaranteed payout bounds but does **not** beat the prior best ≥2x cells.
- **Red-team headline 1 — ranking vs random (new null, closed-form):** top-price selection beats drawing a random k-subset from the same game-deduped pool by **+1.5 to +7.0pp** across the four prior price-floor cells (e.g., floor=0.90 k=4: observed 0.900 vs random 0.830, delta +7.0pp, p=0.47) — directionally supportive but **insignificant at n≤20**; `modelfloor` (+12.2pp, p=0.16) and `[0.82,0.90]` band (+11.4pp, p=0.18) show the largest deltas; **`edge_rank` (mp−price) is 13.2pp WORSE than random** (0.750 vs 0.882, p=0.97 for better). All 8 red-team cells reproduce the prior reported discovery P0s exactly (cross-check passed). Conclusion: **pool composition (which legs qualify) carries the frontier; ranking adds a small, unconfirmed positive; edge-rank selection is actively harmful.**
- **Red-team headline 2 — `adaptive_payout` (refill-2 flagship) does NOT replicate on the wider real-ask universe:** real-ticket discovery floor=0.85→implied≤0.80 was 0.889 vs implied 0.758 (+13.1pp); the identical construction on the **Kalshi 85–95 universe** gives **0.705 vs 0.772 (−6.7pp), 0/3 folds edge+** (n=44); floor=0.90→≤0.80 is −0.4pp (n=43); both ≥1.50x cells are −12 to −16pp, and **10 of 12 kalshi fold-cells run below implied**. Treat refill-2's adaptive frontier cell as a **real-ticket-leg composition effect, NOT CONFIRMED**.
- **New leg-level (80–95 band, descriptive) signals:** `lead_h ∈ (5,15]` **+3.9pp** (n=271, folds +2.8/+4.8/+0.6 — best new gate), `[0.82,0.90]` +2.5pp (n=616, all folds +), `rest≥3` +1.6pp; **harmful**: `rest==2` −0.2pp with mixed folds (−2.7/+2.6/−2.6) and `price≥0.93` anchor legs **−1.7pp** (n=122, 2/3 folds negative). The lead(5,15] *pool* signal does not survive top-price fixed-k ticket construction — **no (5,15] cell reaches n≥10** (largest: floor 0.80 k=3, 0.667, n=9), and the best lead-window cell overall is (2,5] floor 0.80 k=3 at 0.692 (n=13), below the ungated prior 0.800 — **pre-registered future candidate: proximity-rank (target≈0.90) inside the lead(5,15] window** (not tested here; would be post-holdout if run now).
- **Verdict counts (10 frozen candidates):** INCONCLUSIVE=9, NOT CONFIRMED=1 (`rest2_topk` floor=0.80 k=3: discovery folds only 1/3 edge+), **CONFIRMED=0**. Every candidate built ≤2 independent-slate holdout tickets (pre-set gate requires ≥10), so ticket-level confirmation is impossible on this 2-slate holdout. Holdout tickets that were buildable went **14/14 hits** (dependent across rules — descriptive only).
- **Priority 80–95% band:** discovery pregame 80–95 legs **947 hit 0.892 vs price 0.877 (edge +1.5pp)** — identical to prior passes; holdout 80–95 legs **33 hit 0.909 vs 0.905 (+0.4pp)**. The right-side-of-80% pattern across all five GB200-011 passes is unchanged: **take the highest-price qualifying legs, max one per game, keep the ticket's price window below ~0.90, and cap the payout (do not chase ≥2x shapes)**; nothing is confirmed.

## Frontier maps (discovery; cell = P0 / median gross payout (n tickets))

### A lead_window_topk (two-sided quote-timing; dedup by game; top-price)

| lead_h window | floor 0.80 k=3 | k=4 | floor 0.85 k=3 | k=4 | floor 0.90 k=3 |
|---|---|---|---|---|---|
| (0, 2] | 0.500 / 1.32x (12) | 0.400 / 1.49x (10) | 0.500 / 1.27x (10) | 0.375 / 1.42x (8) | 0.400 / 1.20x (5) |
| (2, 5] | 0.692 / 1.37x (13) | 0.857 / 1.52x (7) | 0.778 / 1.28x (9) | 0.800 / 1.52x (5) | 0.833 / 1.25x (6) |
| (5, 15] | 0.667 / 1.42x (9) | 1.000 / 1.46x (5) | 0.833 / 1.33x (6) | 1.000 / 1.45x (4) | 1.000 / 1.30x (3) |

All lead windows **reduce** ticket P0 vs the ungated prior floor_topk at the same floor/k (prior floor=0.80 k=3 = 0.800): the leg-level edge of lead(5,15] does not convert into top-price ticket P0. Note the holdout quote-timing shift (holdout lead_h median 11.2h vs discovery 3.8h): the (2,5] window has only 3 holdout legs.

### B payout_window_topk (implied must land inside [lo,hi] — payout CAP; min2/max10; top-price dedup)

| floor | implied ∈[0.60,0.80] (~1.25–1.67x) | [0.50,0.667] (~1.50–2.0x) | [0.40,0.50] (~2.0–2.5x) |
|---|---|---|---|
| 0.80 | 0.800 / 1.32x (20) | 0.688 / 1.63x (16) | 0.583 / 2.15x (12) |
| 0.85 | **0.889 / 1.31x (18)** | 0.727 / 1.60x (11) | 0.571 / 2.11x (7) |
| 0.90 | 0.889 / 1.28x (9) | 0.750 / 1.58x (4) | 0.500 / 2.11x (2) |

The one-sided `adaptive_payout` cells (payout ≥ target, no cap) are matched by the capped construction at ≥1.25x with equal or larger n; the cap does not improve P0 at ≥1.5x/≥2x.

### C anchor_fill (m legs ≥ anchor + fill from [lo,0.90); exactly k; games disjoint)

| anchor / lo | m | k=3 | k=4 | k=5 |
|---|---|---|---|---|
| 0.93 / 0.80 | 1 | 0.900 / 1.33x (10) | 0.800 / 1.51x (10) | 0.625 / 1.75x (8) |
| 0.93 / 0.80 | 2 | 1.000 / 1.25x (7) | 1.000 / 1.40x (7) | 0.800 / 1.58x (5) |
| 0.95 / 0.80 | 1 | 0.857 / 1.32x (7) | 0.714 / 1.49x (7) | 0.500 / 1.71x (6) |
| 0.95 / 0.80 | 2 | 1.000 / 1.22x (3) | 1.000 / 1.37x (3) | 0.667 / 1.58x (3) |

Forcing anchors helps only where anchors exist (small n); the ≥0.93 anchor legs themselves run **−1.7pp** below price in 80–95 band legs, so anchor-heavy tickets (m=2, k=5) degrade.

### D pool_rich_topk (slate must have ≥R game-deduped floor legs; then top-k)

| floor | R=6 k=4 | R=8 k=4 | R=8 k=6 | R=10 k=4 | R=10 k=6 |
|---|---|---|---|---|---|
| 0.80 | **0.909 / 1.46x (11)** | 0.900 / 1.43x (10) | 0.700 / 1.78x (10) | 0.889 / 1.41x (9) | 0.667 / 1.78x (9) |
| 0.85 | 0.778 / 1.41x (9) | 0.750 / 1.38x (8) | 0.625 / 1.70x (8) | 0.750 / 1.38x (8) | 0.625 / 1.70x (8) |

Richness gating at floor=0.80 lifts k=4 above the ungated prior cell (prior 0.842 at 1.46x, n=19 → 0.909 at 1.46x, n=11): the lift is consistent with refill-2's observation that high cells live on rich slates, but here it is an explicit, frozen rule with 3/3 folds edge+ — still BH-failing (p=0.113).

### E proximity_topk (rank |price−target| ascending, pool ≥0.80, dedup)

| target | k=3 | k=4 | k=5 |
|---|---|---|---|
| 0.87 | 0.700 / 1.52x (20) | 0.684 / 1.75x (19) | 0.583 / 2.01x (12) |
| 0.90 | **0.850 / 1.40x (20)** | 0.789 / 1.56x (19) | **0.833 / 1.69x (12)** |

Ranking by proximity to 0.90 (i.e., preferring 0.88–0.92 legs, not the very top prices) beats the lowest-price red-team (refill-2: 0.500–0.625) and matches/edges the prior top-price cells at the same n (prior floor=0.80 k=3: 0.800, k=5: 0.667). Target 0.87 is clearly worse than 0.90 — the useful center of the band is just under 0.90.

### F rest2_topk / G useall_cap / H band_feature / I kalshi_adaptive (best cells)

| Family | Best cell (n≥10) | P0 / payout (n) | folds edge+ | p_cons |
|---|---|---|---|---|
| F rest2 | floor=0.80, k=3 | 0.636 / 1.36x (11) | **1/3** | 0.864 |
| G useall | floor=0.85, cap=8 | 0.789 / 1.56x (19) | 3/3 | 0.095 |
| H band×clean_mkt | [0.82,0.90]∧clean, k=3 | **0.938 / 1.39x (16)** | 3/3 | 0.0256 |
| H band×lead_gt3 | [0.82,0.90]∧lead>3, k=3 | 0.833 / 1.40x (12) | 2/3 | 0.229 |
| H band×rest3 | [0.82,0.90]∧rest≥3, k=3 | 0.857 / 1.40x (7) | 2/3 | 0.340 |
| I kalshi adaptive | ask≥0.90 → ≤0.80 | 0.767 / 1.29x (43) vs implied 0.771 | 2/3 | 0.608 |

`rest==2` is the pass's **failure cell** (see verdict table); `useall_cap` reproduces the fixed-k frontier with more tickets (slates of 2–7 pool legs now count) without improving P0; `band×clean_mkt` is the discovery star but is unbuildable on the holdout; Kalshi adaptive is flat-to-negative (red-team above).

## Candidate filters (frozen pre-holdout; scored once)

Discovery `n / hit / price` = slate tickets (hit = P(zero misses), price = mean implied ticket price). Holdout `n / hit / price` = pregame holdout **legs** in the rule pool; holdout ticket counts in notes. Fold stability = discovery, edge+ folds and min fold P0.

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NHL | band [0.82,0.90] ∧ clean market, top-k price, dedup, k=3 | 16 / 0.938 / 0.6990 | 3/3 edge+ (min fold P0 0.833) | 1 / 1.000 / 0.9000 (0 tickets — pool too thin) | INCONCLUSIVE |
| NHL | band [0.82,0.90] ∧ clean market, top-k price, dedup, k=5 | 10 / 0.900 / 0.5552 | 3/3 edge+ (min 0.800) | 1 / 1.000 / 0.9000 (0 tickets) | INCONCLUSIVE |
| NHL | payout window: floor=0.80, implied ∈[0.40,0.50] (≥2x bucket) | 12 / 0.583 / 0.4672 | 2/3 edge+ (min 0.400) | 40 / 0.925 / 0.9143 (1 ticket, hit, 2.12x) | INCONCLUSIVE |
| NHL | lead window (2,5]h, floor=0.80, top-k price, dedup, k=3 | 13 / 0.692 / 0.7183 | 2/3 edge+ (min 0.600) | 3 / 1.000 / 0.9133 (1 ticket, hit, 1.31x) | INCONCLUSIVE |
| NHL | payout window: floor=0.85, implied ∈[0.60,0.80], top-price dedup, min2/max10 | 18 / 0.889 / 0.7575 | 3/3 edge+ (min 0.833) | 39 / 0.949 / 0.9162 (2 tickets, 2 hit: 1.28x, 1.33x) | INCONCLUSIVE |
| NHL | anchor fill: 1 leg ≥0.93 + fill [0.80,0.90), k=3, games disjoint | 10 / 0.900 / 0.7474 | 2/3 edge+ (min 0.750) | 24 / 0.917 / 0.9196 (2 tickets, 2 hit: 1.33x, 1.38x) | INCONCLUSIVE |
| NHL | pool-rich: floor=0.80, ≥6 dedup legs required, top-4 price, dedup | 11 / 0.909 / 0.6998 | 3/3 edge+ (min 0.750) | 40 / 0.925 / 0.9143 (2 tickets, 2 hit: 1.20x, 1.24x) | INCONCLUSIVE |
| NHL | proximity: floor=0.80, rank \|price−0.90\|, dedup, k=3 | 20 / 0.850 / 0.6920 | 3/3 edge+ (min 0.714) | 40 / 0.925 / 0.9143 (2 tickets, 2 hit: 1.34x, 1.37x) | INCONCLUSIVE |
| NHL | rest_days==2 gate, floor=0.80, top-k price, dedup, k=3 | 11 / 0.636 / 0.7376 | **1/3 edge+ (min 0.500)** | 22 / 0.909 / 0.9127 (2 tickets, 2 hit) | **NOT CONFIRMED** |
| NHL | use-all: floor=0.90, take all dedup legs up to cap 4 (min 2) | 13 / 0.846 / 0.7842 | 2/3 edge+ (min 0.750) | 32 / 0.938 / 0.9259 (2 tickets, 2 hit: 1.20x, 1.24x) | INCONCLUSIVE |

**Holdout scored once (separate record):** `holdout_r1c_scores.json`. Verdict gates were written into `eval_holdout_r1c.py` before any holdout row was read: CONFIRMED = BH + ≥2 folds edge+ + holdout tickets ≥10 + holdout P0 within 0.05 of discovery; NOT CONFIRMED = holdout leg edge ≤ −3pp on n≥8 **or** discovery folds ≤1 edge+; else INCONCLUSIVE. Result: **CONFIRMED 0 / NOT CONFIRMED 1 / INCONCLUSIVE 9**. No candidate can reach 10 holdout tickets on a 2-slate holdout — this is the same structural ceiling every GB200-011 pass has hit; the leg-level holdout checks are non-negative for 9/10 rules (best: payout-window +3.3pp on 39 legs) and the one failure (`rest2`) failed on **discovery folds**, not on holdout noise.

## Red-team detail

- **Rank-vs-random (8 tests, new null):** per slate, under "ranking is irrelevant", a random k-subset of the game-deduped pool is all-hit with probability C(h,k)/C(N,k) — exact, no Monte Carlo. Observed top-price P0 exceeds the random baseline by +7.0pp (floor 0.90 k=4), +6.5pp (floor 0.80 k=4), +1.5pp (floor 0.85 k=3), −4.0pp (floor 0.80 k=8); `modelfloor` +12.2pp and band [0.82,0.90] +11.4pp/+5.2pp; **`edge_rank` −13.2pp (worse than random)**. None pass BH (min q=0.722). Read-through: prior frontier cells are mostly **pool-composition** effects; the price rank adds a small unconfirmed lift; mp−price ranking must not be used for selection.
- **Kalshi-adaptive non-replication (4 tests):** the refill-2 adaptive construction on 2,203 real NHL asks runs **below implied in 10 of 12 fold-cells** (worst: floor 0.85 → ≤0.6667, −15.6pp, 0/3 folds). The real-ticket adaptive discovery edge (+13.1pp) is therefore **composition, not construction** — do not promote `adaptive_payout` on the strength of refill-2's discovery cell.
- **`rest==2` is a confirmed-negative direction (NOT CONFIRMED):** leg edge −0.2pp with two negative folds, ticket folds 1/3, P0 0.636 vs implied 0.738 (edge −10.1pp). Freshness gating at exactly 2 days rest destroys the frontier; `rest≥3` (refill-3) remains the only mildly positive rest gate (+1.6pp legs).
- **Anchors ≥0.93 are below-implied (−1.7pp, n=122)** — tickets that must include them (m=2) only win where n<8. The 80–95 band's right side is *not* at0.93+.
- **Quote-timing windows cut P0 at fixed k** despite lead(5,15] legs being the best new leg-level pool (+3.9pp): top-price selection inside the window takes the highest-priced (thinnest-edge) legs. Future pre-registered candidate (NOT tested this pass — would be post-holdout): proximity-rank (target 0.90) within lead_h∈(5,15] ∧ price≥0.80.
- **`band×clean_mkt` inherits refill-3's caution:** refill-3 already marked floor-based `clean_mkt` NOT CONFIRMED (holdout 8 legs, −6.0pp). This pass's interaction has only 1 holdout leg, so it stays INCONCLUSIVE by the pre-set gates, but it is the **least holdout-testable** of the discovery stars — do not treat 0.938 as actionable.
- **Consistency across all five GB200-011 passes:** highest-price-first, max one leg per game, per-leg floor ~0.80–0.90 with the ticket's price window capped below ~0.90, 3–5 legs, is the recurring shape at payout 1.25–1.75x; every pass's discovery winner fails BH and the 2-slate holdout cannot confirm anything. Measured progress: holdout-buildable shapes at ≥1.25x have improved from 0.900/10 tickets (pass 1) to 0.889/18 and 0.909/11 with 3/3 folds (this pass), and buildable holdout tickets hit 14/14 — but confirmation requires ≥10 holdout tickets, i.e., **more post-12-28 slates**.

## Multiple-testing ledger and variant count

- **New variants tested: 115** — main family **107** (`lead_window_topk` 27 + `payout_window_topk` 9 + `anchor_fill` 24 + `pool_rich_topk` 10 + `proximity_topk` 6 + `rest2_topk` 9 + `useall_cap` 9 + `band_feature` 9 + `kalshi_adaptive` 4) and red-team family **8** (`rank_redteam_random`). All 115 logged in `r1c_ledger.jsonl` with n_tickets, hits, P0, mean implied, median payout, mean legs, p_binom, p_t/p_vs_random, p_cons, BH q, BH/Bonferroni flags, fold detail (red-team rows additionally carry per-slate obs/random detail).
- **BH q=0.10 (main 107): 0 pass** (top p = 0.0251 `band_feature` clean k=5, 0.0256 clean k=3 → q = 0.853). **Bonferroni α=0.000935: 0 pass.** **BH q=0.10 (red-team 8): 0 pass** (min q = 0.722). **Cumulative family (810):** α=0.000123, 0 pass.
- **Prior families not re-tested:** GB200-011 (270), refill1 (100), refill-2/R1 (165), refill-3/R1b (160) — with the sole exception of the 8 red-team cells, which are re-derived **only as the observed side of the new rank-vs-random test** (their discovery P0s/implied reproduce the prior reports exactly: 0.900/0.760, 0.842/0.665, 0.875/0.782, 0.700/0.452, 0.941/0.727, 0.895/0.684, 0.900/0.555, 0.750/0.763).
- **Frozen candidates: 10** in `frozen_manifest_r1c.json` (3 payout-threshold overall picks + best-of each of families A–H at ≥1.25x, deduped), written before any holdout row was read; holdout scored once in `eval_holdout_r1c.py` → `holdout_r1c_scores.json`.
- **Ledger files:** `research/freebuff_runs/gb200_011_r1c_work/r1c_ledger.jsonl` (115 rows), `r1c_frontier.csv`, `r1c_summary.json`, `r1c_leg_descriptive.json`. (The shared `multiple_testing_ledger_gb200.jsonl` was left untouched, as in prior GB200-011 passes.)

## Data, method and guardrails

- Ticket shape = per-leg pool filter (price floor / two-sided lead window / payout window / anchor+mid tiers / richness gate / rest gate / band∧feature / proximity rank / use-all cap) × selection (fixed top-k by price or proximity, adaptive-until-implied with cap, use-all-up-to-cap) × max-one-leg-per-game dedup (except as specified), one ticket per slate date (`placed_date`). Ticket all-hit = min leg hit; implied = product of real Kalshi leg prices (clipped 0.01–0.999); gross payout = 1/implied. p_cons = max(one-sided binomial vs implied [or vs random baseline for family J], one-sided t on ticket-level allhit−baseline), identical to prior passes. Folds: F1 <2026-11-22 (11 dates), F2 2026-11-22…2026-12-10 (9 dates), F3 ≥2026-12-11 (7 dates). Leg-level checks use a game-clustered one-sided z.
- **CoS-064 synthetic-ask guardrail:** no ROI/EDGE claim from `fs_parlay_legs` `translated_main_fair` (zero-vig) rows; `fs_parlay_legs` was not used at all. All prices are real Kalshi prices (`real_distinct_legs`) or real Kalshi asks (`kalshi_legs_85_95`).
- **ET slate-date / F3 coverage guardrail:** derived slate dates (`placed_date`, `date`) used directly; **no raw UTC timestamp slicing, no box-score JSON joins, no single-date `real_kalshi_combos.jsonl`**; discovery is multi-date (27 dates, F1/F2/F3 = 11/9/7), Kalshi replication multi-date (51 dates, 10-21…12-26, all pre-start quotes, none in holdout window).
- **Maker-fill guardrail:** no maker-priced ROI/EDGE claim; all prices are real Kalshi asks/taker prices, so `maker_fill_simulator.py` is not triggered.
- **Holdout guardrail:** `is_holdout==1` rows (2026-12-28/29) were excluded from discovery, folds, freezing and the main ledger; 10 candidates frozen pre-holdout and scored exactly once. Descriptive holdout numbers quoted in this report come from that single scoring run. No rule was chosen, tuned or re-scored with holdout knowledge; the rank-vs-random and Kalshi red-team families were run discovery-only.
- **Multiple-testing discipline:** two pre-declared BH families (107 main, 8 red-team), Bonferroni in both, plus cumulative-family Bonferroni (810). The `lead(5,15]×proximity` combination observed in the descriptive step was **not** tested (would be post-holdout) — pre-registered for a future pass.
- **Compute-plane guardrail (CoS-108):** all local Python stayed lightweight (1,263 discovery legs / 2,203 Kalshi legs / 115 variants, closed-form p-values, ~15–47 s per script, well under 512 MB); no bootstrap, no Monte Carlo (the random baseline is exact hypergeometric), no training, no Agent37/Runpod offload needed. Intermediate files total < 1 MB.
- **Read-only / no-betting:** no SQLite database was opened or written; no bets, orders, recorders, stall watchdogs, `kalshi_refresh_loop.sh`, port 8787, `forever2.sh`, live models, other agents' processes or `fb_*` tmux sessions touched; no secrets read or printed; no git commit/push. Existing lane reports were not overwritten (this is a new versioned filename).

## Files

- Scripts/results: `research/freebuff_runs/gb200_011_r1c_work/` — `scan_r1c.py`, `eval_holdout_r1c.py`, `r1c_ledger.jsonl` (115 rows), `r1c_frontier.csv`, `r1c_summary.json`, `r1c_leg_descriptive.json`, `frozen_manifest_r1c.json`, `holdout_r1c_scores.json`.
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-011-R1_refill4.md` (new versioned filename; prior reports untouched).
- Prior artifacts (read-only): `lane_reports/GB200-011.md`, `GB200-011_refill1.md`, `00_FBQ-GB200-011-R1.md`, `00_FBQ-GB200-011-R1_refill3.md`; work dirs `gb200_011_nhl_c_frontier_work/`, `gb200_011_refill1_work/`, `gb200_011_r1_work/`, `gb200_011_r1b_work/`.
