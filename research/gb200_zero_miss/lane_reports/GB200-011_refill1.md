# GB200-011-refill1 — NHL C_frontier red-team: nodedup / modelfloor / wide-band / extended-k variants

**Lane:** 00_FBQ-GB200-011 (`C_frontier`, NHL only) · **Refill pass 1** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

This is a new versioned report (`GB200-011_refill1.md`); the existing `GB200-011.md` and other lane reports were not modified.

## Summary
- **Refill pass scope:** new ticket-shape variants not tested in prior GB200-011 (270 variants): `floor_topk_nodedup` (32: floors 0.80/0.85/0.88/0.90 x k in {2,3,4,5,6,8,12,16}), `floor_topk_modelfloor` (32: model floor mp>=f x same k grid), `band_topk_wide` (24: bands [0.80,0.85), [0.85,0.90), [0.90,0.95) x k in {2,3,4,5,6,8,12,16}), `floor_topk` extended k (12: floors 0.80/0.85/0.88/0.90 x k in {12,16}), plus kalshi-universe red-test (4: floors 0.85/0.90 x k in {12,16}). **Variant count: 100** (prior family: 270, not re-tested).
- **Universe and split:** discovery = NHL `real_distinct_legs`, `is_holdout==0`, pregame (`live != True`): **1,263 legs / 27 dates / 186 games**; secondary real-ask universe = NHL `kalshi_legs_85_95` (2,203 legs / 51 dates). Baseline leg level: real pregame hit 0.8535 vs price 0.8439; kalshi universe hit 0.8924 vs ask 0.8962.
- **Multiplicity:** all 100 variants logged in `refill_ledger.jsonl` with p_cons = max(one-sided binomial p0-vs-implied, one-sided t on ticket-level (allhit - implied)); BH q=0.10: **0/100 pass**; Bonferroni (alpha=0.001): **0/100 pass**.
- **Frontier answer at payout >= 1.25x (red-team selection rules, same as prior):** highest discovery P(zero misses) = `floor_topk_modelfloor` floor=0.80, k=3: **0.941** (16/17), median payout **1.34x** (vs prior winner floor=0.90, k=4: 0.900, 1.30x). The modelfloor family wins because its pool is pre-filtered to legs with model probability >= floor; treat as a selection effect, not a replicated edge (its fold P0s are 1.000/0.857/1.000, min 0.857).
- **Holdout (scored once, after freeze):** 2 ET dates (2026-12-28, 2026-12-29), 48 pregame legs / 62 total NHL holdout rows. **All 8 frozen candidates INCONCLUSIVE** (holdout independent-slate ticket counts < 10 for every candidate).

## Frontier map (new variants: P0 / median gross payout; one row per non-empty variant)

| Rule (floor/band) | k | P0 | Median payout |
|---|---|---|---|
| floor_topk_nodedup floor=0.80 | 2 | 0.864 / 1.17x |
| floor_topk_nodedup floor=0.80 | 3 | 0.773 / 1.27x |
| floor_topk_nodedup floor=0.80 | 4 | 0.762 / 1.41x |
| floor_topk_nodedup floor=0.80 | 5 | 0.650 / 1.55x |
| floor_topk_nodedup floor=0.80 | 6 | 0.611 / 1.64x |
| floor_topk_nodedup floor=0.80 | 8 | 0.500 / 2.02x |
| floor_topk_nodedup floor=0.80 | 12 | 0.312 / 2.59x |
| floor_topk_nodedup floor=0.80 | 16 | 0.333 / 3.57x |
| floor_topk_nodedup floor=0.85 | 2 | 0.900 / 1.16x |
| floor_topk_nodedup floor=0.85 | 3 | 0.833 / 1.25x |
| floor_topk_nodedup floor=0.85 | 4 | 0.750 / 1.32x |
| floor_topk_nodedup floor=0.85 | 5 | 0.733 / 1.36x |
| floor_topk_nodedup floor=0.85 | 6 | 0.667 / 1.45x |
| floor_topk_nodedup floor=0.85 | 8 | 0.533 / 1.70x |
| floor_topk_nodedup floor=0.85 | 12 | 0.357 / 2.39x |
| floor_topk_nodedup floor=0.85 | 16 | 0.308 / 3.49x |
| floor_topk_nodedup floor=0.88 | 2 | 0.765 / 1.13x |
| floor_topk_nodedup floor=0.88 | 3 | 0.733 / 1.20x |
| floor_topk_nodedup floor=0.88 | 4 | 0.667 / 1.28x |
| floor_topk_nodedup floor=0.88 | 5 | 0.533 / 1.36x |
| floor_topk_nodedup floor=0.88 | 6 | 0.533 / 1.45x |
| floor_topk_nodedup floor=0.88 | 8 | 0.500 / 1.69x |
| floor_topk_nodedup floor=0.88 | 12 | 0.455 / 2.10x |
| floor_topk_nodedup floor=0.88 | 16 | 0.400 / 3.18x |
| floor_topk_nodedup floor=0.90 | 2 | 0.933 / 1.13x |
| floor_topk_nodedup floor=0.90 | 3 | 0.929 / 1.19x |
| floor_topk_nodedup floor=0.90 | 4 | 0.769 / 1.25x |
| floor_topk_nodedup floor=0.90 | 5 | 0.750 / 1.34x |
| floor_topk_nodedup floor=0.90 | 6 | 0.750 / 1.44x |
| floor_topk_nodedup floor=0.90 | 8 | 0.500 / 1.58x |
| floor_topk_nodedup floor=0.90 | 12 | 0.500 / 2.07x |
| floor_topk_nodedup floor=0.90 | 16 | 0.375 / 2.81x |
| floor_topk_modelfloor floor=0.80 | 2 | 0.944 / 1.21x |
| floor_topk_modelfloor floor=0.80 | 3 | 0.941 / 1.34x |
| floor_topk_modelfloor floor=0.80 | 4 | 0.941 / 1.49x |
| floor_topk_modelfloor floor=0.80 | 5 | 0.727 / 1.68x |
| floor_topk_modelfloor floor=0.80 | 6 | 0.500 / 1.92x |
| floor_topk_modelfloor floor=0.80 | 8 | 0.625 / 2.30x |
| floor_topk_modelfloor floor=0.80 | 12 | 0.750 / 3.88x |
| floor_topk_modelfloor floor=0.85 | 2 | 0.923 / 1.16x |
| floor_topk_modelfloor floor=0.85 | 3 | 0.917 / 1.29x |
| floor_topk_modelfloor floor=0.85 | 4 | 0.917 / 1.42x |
| floor_topk_modelfloor floor=0.85 | 5 | 0.667 / 1.60x |
| floor_topk_modelfloor floor=0.85 | 6 | 0.571 / 1.78x |
| floor_topk_modelfloor floor=0.85 | 8 | 0.667 / 2.14x |
| floor_topk_modelfloor floor=0.85 | 12 | 0.333 / 4.05x |
| floor_topk_modelfloor floor=0.88 | 2 | 1.000 / 1.13x |
| floor_topk_modelfloor floor=0.88 | 3 | 0.875 / 1.20x |
| floor_topk_modelfloor floor=0.88 | 4 | 0.750 / 1.30x |
| floor_topk_modelfloor floor=0.88 | 5 | 0.500 / 1.46x |
| floor_topk_modelfloor floor=0.88 | 6 | 0.600 / 1.67x |
| floor_topk_modelfloor floor=0.88 | 8 | 0.600 / 2.06x |
| floor_topk_modelfloor floor=0.88 | 12 | 0.667 / 4.10x |
| floor_topk_modelfloor floor=0.90 | 2 | 1.000 / 1.13x |
| floor_topk_modelfloor floor=0.90 | 3 | 1.000 / 1.20x |
| floor_topk_modelfloor floor=0.90 | 4 | 1.000 / 1.30x |
| floor_topk_modelfloor floor=0.90 | 5 | 0.833 / 1.46x |
| floor_topk_modelfloor floor=0.90 | 6 | 0.600 / 1.67x |
| floor_topk_modelfloor floor=0.90 | 8 | 0.600 / 2.06x |
| floor_topk_modelfloor floor=0.90 | 12 | 1.000 / 2.13x |
| band_topk_wide band=[0.80,0.85) | 2 | 0.647 / 1.43x |
| band_topk_wide band=[0.80,0.85) | 3 | 0.462 / 1.69x |
| band_topk_wide band=[0.80,0.85) | 4 | 0.462 / 2.03x |
| band_topk_wide band=[0.80,0.85) | 5 | 0.444 / 2.42x |
| band_topk_wide band=[0.80,0.85) | 6 | 0.500 / 2.92x |
| band_topk_wide band=[0.80,0.85) | 8 | 0.429 / 4.34x |
| band_topk_wide band=[0.80,0.85) | 12 | 0.000 / 9.03x |
| band_topk_wide band=[0.85,0.90) | 2 | 0.941 / 1.26x |
| band_topk_wide band=[0.85,0.90) | 3 | 0.786 / 1.42x |
| band_topk_wide band=[0.85,0.90) | 4 | 0.667 / 1.59x |
| band_topk_wide band=[0.85,0.90) | 5 | 0.556 / 1.79x |
| band_topk_wide band=[0.85,0.90) | 6 | 0.556 / 2.04x |
| band_topk_wide band=[0.85,0.90) | 8 | 0.250 / 2.74x |
| band_topk_wide band=[0.85,0.90) | 12 | 0.000 / 4.22x |
| band_topk_wide band=[0.90,0.95) | 2 | 0.846 / 1.16x |
| band_topk_wide band=[0.90,0.95) | 3 | 0.800 / 1.24x |
| band_topk_wide band=[0.90,0.95) | 4 | 0.778 / 1.34x |
| band_topk_wide band=[0.90,0.95) | 5 | 0.600 / 1.42x |
| band_topk_wide band=[0.90,0.95) | 6 | 0.750 / 1.59x |
| band_topk_wide band=[0.90,0.95) | 8 | 0.667 / 1.89x |
| band_topk_wide band=[0.90,0.95) | 12 | 0.500 / 2.71x |
| floor_topk floor=0.80 | 12 | 0.500 / 3.86x |
| floor_topk floor=0.80 | 16 | 0.000 / 5.19x |
| floor_topk floor=0.85 | 12 | 0.400 / 3.71x |
| floor_topk floor=0.85 | 16 | 0.000 / 5.19x |
| floor_topk floor=0.88 | 12 | 0.500 / 2.56x |
| floor_topk floor=0.90 | 12 | 0.500 / 2.56x |
| kalshi_85_95_universe floor_topk floor=0.85 | 12 | 0.300 / 2.38x |
| kalshi_85_95_universe floor_topk floor=0.90 | 12 | 0.200 / 2.38x |

## Candidate filters (required table: sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

Column notes: discovery `n` = slate tickets, `hit` = P(zero misses), `price` = mean implied ticket price (payout = 1/price); holdout `n` = legs in the rule pool, `hit` = leg hit fraction, `price` = mean real Kalshi leg price.

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NHL | model floor (mp >= f), top-k by price rank, dedup by game (floor=0.80), k=3 | 17 / 0.941 / 0.7267 | F1 1.000 / F2 0.857 / F3 1.000 (min 0.857) | 5 / 1.000 / 0.9000 | INCONCLUSIVE |
| NHL | model floor (mp >= f), top-k by price rank, dedup by game (floor=0.80), k=5 | 11 / 0.727 / 0.5929 | F1 0.667 / F2 0.600 / F3 1.000 (min 0.600) | 5 / 1.000 / 0.9000 | INCONCLUSIVE |
| NHL | price floor, top-k by price rank, no game dedup (floor=0.80), k=8, dedup=off | 18 / 0.500 / 0.5104 | F1 0.400 / F2 0.429 / F3 0.667 (min 0.400) | 40 / 0.925 / 0.9143 | INCONCLUSIVE |
| NHL | model floor (mp >= f), top-k by price rank, dedup by game (floor=0.85), k=3 | 12 / 0.917 / 0.7753 | F1 1.000 / F2 0.833 / F3 1.000 (min 0.833) | 5 / 1.000 / 0.9000 | INCONCLUSIVE |
| NHL | price floor, top-k by price rank, no game dedup (floor=0.88), k=4, dedup=off | 15 / 0.667 / 0.7681 | F1 0.750 / F2 0.714 / F3 0.500 (min 0.500) | 35 / 0.943 / 0.9220 | INCONCLUSIVE |
| NHL | price floor, top-k by price rank, no game dedup (floor=0.90), k=4, dedup=off | 13 / 0.769 / 0.7836 | F1 0.500 / F2 0.800 / F3 1.000 (min 0.500) | 32 / 0.938 / 0.9259 | INCONCLUSIVE |
| NHL | wide price band, top-k by price rank, dedup by game (band=[0.80,0.85)), k=3 | 13 / 0.462 / 0.5810 | F1 0.333 / F2 0.571 / F3 0.333 (min 0.333) | 1 / 0.000 / 0.8400 | INCONCLUSIVE |
| NHL | wide price band, top-k by price rank, dedup by game (band=[0.85,0.90)), k=4 | 12 / 0.667 / 0.6187 | F1 0.667 / F2 0.500 / F3 1.000 (min 0.500) | 7 / 1.000 / 0.8714 | INCONCLUSIVE |

## Red-team detail
- **nodedup family (`floor_topk_nodedup`)** removes the max-one-leg-per-game dedup. At k=2 the nodedup P0 is marginally higher (0.864 vs 0.857, within noise), but at k>=4 it falls below the deduped original (floor=0.80: k=4 0.762 vs 0.842; k=8 0.500 vs 0.700). The dedup constraint was load-bearing; no nodedup shape reaches the original frontier, so multi-leg-per-game tickets do not rescue the zero-miss rate.
- **modelfloor family (`floor_topk_modelfloor`)** pre-filters the pool to legs with model probability >= floor (mp = cal_p.fillna(model_p)) while still selecting top-k by price rank. This inflates apparent P0 (e.g., floor=0.80, k=3: 16/17 = 0.941 vs 0.900 for the prior best at payout >= 1.25x). Under the red-team selection rules the best payout>=1.25x shape becomes `floor_topk_modelfloor` floor=0.80, k=3 (0.941, payout 1.34x). This is a selection effect, not a replicated edge; its p_cons = 0.0325 (not significant).
- **wide bands (`band_topk_wide`)** underperform the original narrow bands (best payout>=1.50x band candidate: [0.85,0.90) k=4, P0 0.667, payout 1.59x; original best band at payout>=1.50 was 0.667 at 1.52x).
- **extended k (k=12,16) on price floors** give very low P0 (0.0-0.5) with high payouts (2.07x-5.19x); e.g., floor=0.80 k=12: 0.312 / 2.59x, k=16: 0.333 / 3.57x.
- **kalshi-universe red-test** (floors 0.85/0.90, k=12) has 10 tickets per variant with P0 0.2-0.3 and median payout 2.38x; k=16 yields 0 tickets; no replication of the real-ticket-leg frontier.
- **Holdout:** every frozen candidate has holdout independent-slate ticket count < 10 (max 2), so no candidate can be CONFIRMED on this holdout; the band [0.80,0.85) candidate has holdout leg-level edge -0.840 with n_legs=1 (descriptive only).
- **No variant passes BH q=0.10 or Bonferroni** (0/100), so no CONFIRMED verdict is possible under the pre-set gates.

## Multiple-testing ledger and variant count
- **New variants:** 100 (32 nodedup + 32 modelfloor + 24 band_topk_wide + 12 floor_topk extended-k red-test + 4 kalshi red-test).
- **Ledger:** `refill_ledger.jsonl` (100 rows) with n_tickets, hits, p_zero_miss, mean_implied, median_payout, p_binom, p_t, p_cons, BH q, BH pass, Bonferroni flag; frontier map `refill_frontier_map.csv`.
- **Prior GB200-011 family:** 270 variants (9 floors x 2 ranks x 8 ks = 144; 8 non-empty bands x 6 ks = 48; kalshi floors x ks = 48+30) - not re-tested here.
- **BH q=0.10:** 0/100 pass (best q = 1.0); **Bonferroni alpha = 0.001:** 0/100 pass.

## Data, method and guardrails
- Ticket shape = per-leg floor (price >= f) or band ([lo,hi)) or model floor (mp >= f) x leg count k; per slate date, top-k by price rank, with or without the max-one-leg-per-game dedup (red-team axes). Ticket all-hit = min leg hit; implied price = product of leg prices; gross payout multiple = 1 / implied price.
- p-value: one-sided binomial (H0: p0 <= implied) plus one-sided t on ticket-level (allhit - implied) differences (with one ticket per slate date, the deterministic stand-in for the date bootstrap); p_cons = max. No Monte Carlo/bootstrap (CoS-108); local compute stayed lightweight (1,263 discovery legs / 2,203 kalshi-universe legs / 100 variants, closed-form p-values only, no offload required.
- **CoS-064 synthetic-ask guardrail:** no ROI/EDGE claim from `fs_parlay_legs` `translated_main_fair` (zero-vig) rows; all prices are real Kalshi prices from `real_distinct_legs` / `kalshi_legs_85_95`.
- **ET slate-date / F3 coverage guardrail:** derived slate dates (`placed_date`) used; no raw UTC timestamp slicing; no box-score JSON joins; the joined universe is multi-date (NHL kalshi universe: 2,203 legs / 51 dates).
- **Maker-fill guardrail:** no maker-priced ROI/EDGE claim; the maker adverse-selection simulator is not triggered.
- **Holdout guardrail:** holdout rows (placed >= 2026-12-28) were excluded from all discovery, fold, candidate selection and ledger decisions; the 8 candidates were frozen pre-holdout and holdout was scored once.
- **Read-only / no-betting:** no SQLite database was opened or written; no bets, orders, recorders, live-model files, or running processes touched; no git commit/push.

## Files
- Scripts and outputs: `research/freebuff_runs/gb200_011_refill1_work/` (`refill_scan.py`, `make_report.py`, `refill_ledger.jsonl`, `refill_frontier.csv`, `refill_frontier_map.csv`, `refill_candidates.json`, `holdout_scores.json`, `refill_summary.json`).
- Prior artifacts (read-only): `research/freebuff_runs/gb200_011_nhl_c_frontier_work/` (original GB200-011 scan, frozen candidates, holdout eval).
