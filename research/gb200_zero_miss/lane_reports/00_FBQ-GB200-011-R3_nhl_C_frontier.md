# 00_FBQ-GB200-011-R3 — NHL C_frontier refill pass 3: slate-size/side/b2b gates, band×lead-rank, adaptive-band, slate-quality gate + random-selection null & late-half/LOSO red-team

**Lane:** 00_FBQ-GB200-011-R3 (`C_frontier`, NHL only) · **Refill pass 3** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

New versioned report (`00_FBQ-GB200-011-R3_nhl_C_frontier.md`; `git ls-files --error-unmatch` showed no tracked file and the path did not exist before writing). Existing reports `GB200-011.md`, `GB200-011_refill1.md`, `00_FBQ-GB200-011-R1.md`, `00_FBQ-GB200-011-R1_refill3.md`, `00_FBQ-GB200-011-R1_refill4.md`, `00_FBQ-GB200-011-R1_refill5.md`, `00_FBQ-GB200-011-R2.md` were read and **not modified**. Scripts and outputs: `research/freebuff_runs/gb200_011_r3_work/`.

## Summary

- **Prior family not re-tested:** 1,018 GB200-011 variants (270 + 100 + 165 + 160 + 115 + 94 + 114). **This pass tests 76 NEW variants:** **63 main** — `slate_size_gate` 12, `side_gate` 12, `b2b_combo` 12, `band_lead_rank` 12, `adaptive_band` 6, `slate_quality_gate` 6, `band_b2b` 3 — and **13 red-team** — `kalshi_band_window` 3, `random_selection_null` 4, `latehalf_loso` 6. **Variant count: 76 new; cumulative GB200-011 family: 1,094.**
- **Universe and split:** discovery = NHL `real_distinct_legs`, `is_holdout==0`, pregame (`live != True`): **1,263 legs / 27 dates / 186 games** (2026-10-28…2026-12-27). Secondary real-ask universe = NHL `kalshi_legs_85_95`: **2,203 pregame legs / 51 dates**. **Holdout (frozen, scored once):** `is_holdout==1`, pregame: **48 legs / 2 dates (2026-12-28: 25; 2026-12-29: 23) / 17 games**; composition is game-market only (`team_total` 26, `spread` 14, `total` 8; `clean_mkt` 8 legs; `model_p`/`cal_p` present on only 5 legs).
- **Multiplicity:** all 63 main variants logged in `r3_main_ledger.jsonl`; BH q=0.10 over the main family: **0/63 pass** (min p=0.1345 → min q=0.969). Bonferroni α=0.10/63=0.001587: **0/63 pass**. Red-team: R3 late-half/LOSO family (6): BH q=0.10 **0/6 pass** (min q=0.203); R1 and R2 are diagnostic replications (no edge claim). Cumulative-family Bonferroni (1,094): 0 pass. **No candidate is BH/Bonferroni-passing.**
- **Frontier answer at payout ≥1.25x (n≥10 discovery tickets):** `adaptive_band` band `[0.82,0.90)` (add top-price legs, min 2 / max 10, until implied ≤ 0.80): **17/19 = 0.895**, mean implied 0.772, median payout **1.26x**, folds 2/3 edge+ (min fold P0 0.714), p_cons=0.158, q=0.969. Holdout leg pool 8 legs hit 0.875 vs price 0.868 (+0.8pp); **2 tickets, both hit** (P0 1.000) — 2 tickets is far below the n≥10 gate. **INCONCLUSIVE.** `slate_size_gate` floor 0.80, min 5 games/slate, k=3: **10/12 = 0.833** at 1.29x (folds 2/3, min fold P0 0.750); holdout leg pool 40 legs +1.1pp, 2/2 tickets hit. **INCONCLUSIVE.**
- **Frontier answer at payout ≥1.50x (n≥10):** `band_lead_rank` `[0.80,0.91)`, rank by latest quote (`lead_h` ascending), k=3: **14/19 = 0.737**, mean implied 0.621, median payout **1.57x**, folds **3/3 edge+** (min fold P0 0.667), p_cons=0.212. Holdout leg pool **16 legs 0.938 vs 0.884 (+5.4pp)**, **2 tickets, both hit** (P0 1.000). **INCONCLUSIVE** (holdout n<10; does not beat prior payout-window cells).
- **Frontier answer at payout ≥2.00x (n≥10):** `adaptive_band` band `[0.82,0.90)`, target implied ≤ 0.50: **7/10 = 0.700**, mean implied 0.475, median payout **2.07x**, folds **3/3 edge+** (min fold P0 0.600), p_cons=0.135. Holdout leg pool 8 legs +0.8pp; **0 holdout tickets** (target unreachable on 2 built slates). **INCONCLUSIVE.** This beats prior ≥2x cells (0.700 at 2.25–2.33x) on payout only marginally and is not confirmed.
- **New families that fail:** `side_gate` floor 0.85 side='no' k=3: 11/14 = 0.786 at 1.27x, folds **1/3** → **NOT CONFIRMED**; `side='yes'` pool is 113 legs and never reaches n≥10 tickets. `slate_quality_gate` floor 0.80, kth-highest leg ≥ 0.90, k=3: 8/10 = 0.800 at 1.20x, folds **1/3** → **NOT CONFIRMED**. `b2b_combo` (b2b∧opp_b2b / b2b∨opp_b2b) and `band_b2b` never reach n≥10 tickets (max n=3 and n=2: too few b2b legs per slate after 1 leg/game), under-powered → no candidate frozen.
- **Red-team headline 1 — top-price ranking is not significant vs uniform random selection from the same pool (exact analytic null, no Monte Carlo):** on identical slates, observed all-hit count vs the exact Poisson-binomial null (random k distinct games per slate, one random leg per game):
  - band `[0.82,0.90)` k=3: observed 15/19 = 0.789 vs null expected **0.740**, p_null=0.410;
  - band `[0.82,0.90)` k=5: observed 7/10 = 0.700 vs null expected **0.607**, p_null=0.388;
  - floor 0.80 k=3: observed 14/20 = 0.700 vs null expected **0.664**, p_null=0.460;
  - floor 0.85 k=3: observed 11/16 = 0.688 vs null expected **0.752**, p_null=0.851.
  Top-price selection beats random only directionally and not beyond chance; the pool's hit rate (not the ranking) carries most of the P0.
- **Red-team headline 2 — Kalshi real-ask band replication fails:** `kalshi_band_window` band `[0.82,0.90)` top-price: k=3 **0.689 vs implied 0.697 (−0.8pp, n=45)**; k=4 **0.615 vs 0.617 (−0.2pp, n=39)**; k=5 **0.607 vs 0.547 (+6.0pp, n=28)** but not significant and k=3/k=4 are flat. The discovery band cells do **not** replicate on the wider 2,203-leg real-ask universe.
- **Red-team headline 3 — late-half / leave-one-date-out re-check (deterministic `market_ticker` tie-break):** `price_window_080_091_k3` 17/19 = 0.895 (late-half 8/9 = 0.889, LOSO min 0.889, p_cons=0.034, q=0.203); `lead_rank_f090_k3_latest` 9/10 = 0.900 (late-half 5/5, LOSO min 0.889, p_cons=0.317); band `[0.82,0.90)` k=3 15/19 = 0.789 (late-half 7/9 = 0.778, LOSO min 0.778), band k=5 7/10 = 0.700 (late-half 3/4, LOSO min 0.667), band∧clean k=3 12/15 = 0.800 (late-half 6/8 = 0.750, LOSO min 0.786), payout_window_clean f085 [0.60,0.80] 12/15 = 0.800 (late-half 6/8 = 0.750, LOSO min 0.786). No single-date dependence; none passes BH in the R3 family.
- **Priority 80–95% per-leg band (descriptive, unchanged base):** discovery pregame 80–95 legs **947 hit 0.8923 vs mean price 0.8771 (+1.5pp)**: [0.80,0.85) +1.1pp (n=215), [0.85,0.90) +1.9pp (n=392), [0.90,0.95) +1.4pp (n=340). Holdout 80–95: **33 legs hit 0.9091 vs price 0.9048 (+0.4pp)** (2 dates; 10 spread, 17 team_total, 6 total). New descriptive leg gates in the 80–95 band: `b2b` +4.5pp (n=194; F2 +5.4pp, F3 +0.3pp; F1 n=2), `opp_b2b` +5.3pp (n=198; F2 +6.5pp, F3 +1.5pp), `either b2b` +4.9pp (n=270; F2 +5.6pp, F3 +3.1pp), `both b2b` +4.9pp (n=122; F3 n=2), `clean_mkt` +2.5pp (n=841; 2/3 folds+), `away` +2.5pp (n=430), `side=yes` +2.6pp (n=47, folds mixed), `rest_days=1` +4.5pp (n=194, same as b2b), `rest_days=2` −0.2pp (n=442), `mtype total` +3.7pp (n=78), `mtype spread` −9.7pp (n=42), `mtype team_total` −21.3pp (n=6). Holdout feature gates are sparse (`b2b` n=6, `opp_b2b` n=6, `clean_mkt` n=8). These are descriptive leg-level signals, not confirmed rules.
- **Verdict counts (6 frozen NEW candidates):** **CONFIRMED 0, NOT CONFIRMED 2, INCONCLUSIVE 4.** No frontier shape is CONFIRMED.

## Candidate filters (frozen pre-holdout; scored once)

Discovery `n / hit / price` = slate tickets (hit = P(zero misses), price = mean implied ticket price). Holdout `n / hit / price` = pregame holdout legs in the rule pool (hit = leg hit fraction, price = mean real Kalshi leg price; holdout ticket counts in parentheses). Fold stability is discovery ticket-level (edge = hit − implied; folds edge+/tested, min fold P0).

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---:|---:|---|
| NHL | `adaptive_band` `[0.82,0.90)`, add top-price legs (2–10) until implied ≤ 0.80 | 19 / 0.895 / 0.7723 (payout 1.26x) | 2/3 edge+ (min fold P0 0.714) | 8 / 0.875 / 0.8675 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | `band_lead_rank` `[0.80,0.91)`, rank latest quote (`lead_h` asc), k=3, dedup game | 19 / 0.737 / 0.6207 (payout 1.57x) | 3/3 edge+ (min fold P0 0.667) | 16 / 0.938 / 0.8838 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | `adaptive_band` `[0.82,0.90)`, add legs (2–10) until implied ≤ 0.50 | 10 / 0.700 / 0.4754 (payout 2.07x) | 3/3 edge+ (min fold P0 0.600) | 8 / 0.875 / 0.8675 (0 tickets) | INCONCLUSIVE |
| NHL | `slate_size_gate` floor 0.80, slate ≥5 games, top-price k=3, dedup | 12 / 0.833 / 0.7830 (payout 1.29x) | 2/3 edge+ (min fold P0 0.750) | 40 / 0.925 / 0.9143 (2 tickets, 2 hit) | INCONCLUSIVE |
| NHL | `side_gate` side='no', floor 0.85, top-price k=3, dedup | 14 / 0.786 / 0.7882 (payout 1.27x) | 1/3 edge+ (min fold P0 0.667) | 31 / 0.935 / 0.9200 (2 tickets, 2 hit) | NOT CONFIRMED |
| NHL | `slate_quality_gate` floor 0.80, kth-highest leg ≥ 0.90, top-price k=3 | 10 / 0.800 / 0.8219 (payout 1.20x) | 1/3 edge+ (min fold P0 0.667) | 40 / 0.925 / 0.9143 (2 tickets, 2 hit) | NOT CONFIRMED |

## New-family frontier cells (discovery, n≥10; P0 / median payout (n))

### D `band_lead_rank` (rank by `lead_h`)

| Window | Direction | k=3 | k=4 | k=5 |
|---|---|---|---|---|
| [0.80,0.91) | latest_first | **0.737 / 1.57x (19)** | 0.632 / 1.73x (19) | 0.600 / 1.89x (10) |
| [0.80,0.91) | earliest_first | 0.632 / 1.54x (19) | — | — |
| [0.82,0.90) | latest_first | 0.526 / 1.53x (19) | 0.526 / 1.69x (17) | — |
| [0.82,0.90) | earliest_first | 0.579 / 1.51x (19) | 0.474 / 1.67x (17) | — |

Latest-quote ranking inside `[0.80,0.91)` is the best new ≥1.50x cell; inside the narrow band both directions are weak (n=19, P0 0.53–0.58).

### E `adaptive_band` (band [0.82,0.90), add top-price legs until implied ≤ target)

| Gate | Target ≤0.80 | Target ≤0.6667 | Target ≤0.50 |
|---|---|---|---|
| all | **0.895 / 1.26x (19)** | 0.737 / 1.51x (19) | **0.700 / 2.07x (10)** |
| clean_mkt | — (n<10) | — | — |

The clean-market variant does not reach n≥10 at any target (max n=8): too few clean legs in the band.

### A `slate_size_gate` (floor, min games/slate, top-price k)

| Floor | min games | k=3 | k=4 |
|---|---|---|---|
| 0.80 | 3 | 0.650 / 1.33x (20) | — |
| 0.80 | 4 | 0.700 / 1.32x (20) | — |
| 0.80 | 5 | **0.833 / 1.29x (12)** | — |
| 0.85 | 3 | 0.688 / 1.29x (16) | — |
| 0.85 | 4 | 0.688 / 1.29x (16) | — |
| 0.85 | 5 | 0.600 / 1.28x (10) | — |

Skipping thin slates (≥5 games) lifts the floor-0.80 cell from 0.650 to 0.833 at n=12, but folds are 2/3 and the holdout leg pool is only +1.1pp.

### B `side_gate` / F `slate_quality_gate` / G `band_b2b` (best cells)

- `side_gate` side='no': floor 0.80 k=3 0.650 (20), floor 0.85 k=3 0.786 (14); side='no' k=4/5 and all side='yes' cells n<10.
- `slate_quality_gate` floor 0.80 k=3: q=0.85 0.750 (12), q=0.88 0.750 (12), q=0.90 0.800 (10); k=4 cells n<10.
- `b2b_combo`: max n=3 (both) / max n=3 (either) after 1 leg/game; `band_b2b`: max n=2. Under-powered; not frozen.

## Multiple-testing ledger and variant count

- **New variants tested: 76** — main **63** (`slate_size_gate` 12 + `side_gate` 12 + `b2b_combo` 12 + `band_lead_rank` 12 + `adaptive_band` 6 + `slate_quality_gate` 6 + `band_b2b` 3) and red-team **13** (`kalshi_band_window` 3 + `random_selection_null` 4 + `latehalf_loso` 6).
- **Ledgers:** `r3_main_ledger.jsonl` (63 rows: n_tickets, hits, P0, Wilson lower bound, mean implied, median payout, edge, p_binom, p_t, p_cons, BH q, BH/Bonferroni flags, fold detail); `r3_redteam_ledger.jsonl` (13 rows: Kalshi replication, exact null expectations + p_null, late-half/LOSO stats); flat tables `r3_frontier.csv`, `r3_summary.json`, `frozen_manifest_r3.json`, `holdout_r3_scores.json`, `scan_r3.log`.
- **BH q=0.10:** main **0/63** pass (min q=0.969); R3 late-half/LOSO family **0/6** pass (min q=0.203). **Bonferroni:** 0/63 main (α=0.001587), 0/6 R3 (α=0.01667), cumulative family 1,094 α=0.0000914, 0 pass.
- **Prior GB200-011 family:** 1,018 variants — not re-tested. **Cumulative GB200-011 family: 1,094.**

## Data, method and guardrails

- Ticket shape = per-leg price floor / two-sided band / slate-size gate / side gate / b2b gate / slate-quality gate / band adaptive payout. k = fixed leg count; per slate date (ticket order deterministic: price descending with `market_ticker` ascending tie-break, max one leg per game). Ticket all-hit = min leg hit; implied price = product of leg prices; gross payout multiple = 1 / implied price.
- p-value = max(one-sided binomial H0: p0 ≤ implied, one-sided t on ticket-level (allhit − implied)); folds F1 <2026-11-22, F2 2026-11-22..2026-12-10, F3 ≥2026-12-11. **Exact analytic random-selection null** (R2): per slate, qualifying legs grouped by game, a_g = hit fraction of game g; under uniform random choice of k distinct games and one random leg per game, P(all-hit) = e_k(a)/C(G,k); total-hits distribution is an exact Poisson-binomial via DP convolution (no Monte Carlo/bootstrap). No offload required: local compute stayed lightweight (1,263 discovery legs, 2,203 Kalshi legs, 76 variants, closed-form p-values; scan runtime ~10 s).
- **CoS-064 synthetic-ask guardrail:** no ROI/EDGE claim from `fs_parlay_legs` `translated_main_fair` zero-vig rows; all prices are real Kalshi prices from `real_distinct_legs` / `kalshi_legs_85_95`. `fs_parlay_legs` was not used for candidate selection.
- **ET slate-date / F3 coverage guardrail:** derived `placed_date` slate dates used; no raw UTC timestamp slicing; no box-score JSON joins; the joined universe is multi-date (1,263 discovery real legs / 27 dates; Kalshi 2,203 legs / 51 dates).
- **Maker-fill guardrail:** no maker-priced ROI/EDGE claim; the maker adverse-selection simulator is not triggered.
- **Holdout guardrail:** `is_holdout==1` rows (placed ≥ 2026-12-28) were excluded from all discovery, fold, candidate selection and ledger decisions; the 6 new candidates were frozen in `frozen_manifest_r3.json` before the holdout was read, and holdout was scored once in `eval_holdout_r3.py`.
- **Verdict gates (pre-set in manifest):** CONFIRMED = BH q≤0.10 in own family AND folds edge+ ≥2 (folds tested ≥2) AND holdout n_tickets ≥10 AND holdout P0 ≥ discovery P0 − 0.05. NOT CONFIRMED = (holdout leg-pool edge ≤ −0.03 with n_legs ≥8) OR (folds edge+ ≤1 with folds tested ≥2). INCONCLUSIVE = otherwise.
- **Read-only / no-betting:** no SQLite database was opened or written; no bets, orders, recorders, live-model files, or running processes touched; no git commit/push.

## Files

- Scripts and outputs: `research/freebuff_runs/gb200_011_r3_work/` (`r3_scan.py`, `eval_holdout_r3.py`, `r3_main_ledger.jsonl`, `r3_redteam_ledger.jsonl`, `r3_frontier.csv`, `r3_summary.json`, `frozen_manifest_r3.json`, `holdout_r3_scores.json`, `scan_r3.log`).
- Prior artifacts (read-only): `research/freebuff_runs/gb200_011_nhl_c_frontier_work/`, `gb200_011_refill1_work/`, `gb200_011_r1_work/`, `gb200_011_r1b_work/`, `gb200_011_r1c_work/`, `gb200_011_r1d_work/`, `gb200_011_r2_work/`; reports `GB200-011.md`, `GB200-011_refill1.md`, `00_FBQ-GB200-011-R1.md`, `00_FBQ-GB200-011-R1_refill3.md`, `00_FBQ-GB200-011-R1_refill4.md`, `00_FBQ-GB200-011-R1_refill5.md`, `00_FBQ-GB200-011-R2.md`.
