# FBQ-261: Multi-Stage Staggered-Tip DP Hedge Policy & Tip-Ordering

## Objective / Hypothesis
Direct extrapolation from FBQ-237 (DEPLOYABLE FIX / EDGE=True: final-leg Kelly/max-affordable hedging on 14,400 staggered 20x-1000x NBA tickets delivered +0.268..+0.339 maker and +0.259..+0.329 taker dLogW with 168/168 BH & Holm q=0.0000 and max drawdown 0.271->0).

## Hypothesis
1. Solving exact backward-induction dynamic programming for hedging at BOTH K-2 (two staggered waves left) and K-1 increases log-wealth and reduces variance when cash constraints bind at K-1;
2. Deliberately scheduling the lowest-probability / highest-variance leg in the final tip wave ("anchor-first, kicker-last") vs placing the safest lock leg last ("kicker-first, anchor-last") materially changes hedgeable value because the final-leg hedge cost `c` and affordability cap `s_max = (1-s0)/(x*c)` depend asymmetrically on `p_K`.

## Data & Fixed Split
- Read-only sources: `research/freebuff_runs/fs_nba_base.parquet`, `data/odds_hist.db` (`?mode=ro` for game commence_time tip waves).
- Fixed walk-forward folds: F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26) with zero `gid` overlap, Nov 28-29 excluded.

## Results
| Fold | Fee | Policy | Mean dLogW | Date-CI lo | Date-CI hi | Game-CI lo | Game-CI hi | BH q |
|---|---|---|---|---|---|---|---|---|
| F1 | maker | 2-stage DP (K-2+K-1) | -0.2000 | -0.19998460794171188 | -0.19998460794171188 | -0.19998460794171188 | -0.19998460794171188 | 1.0000 |
| F1 | taker | 2-stage DP (K-2+K-1) | -0.1975 | -0.19752890180955016 | -0.19752890180955016 | -0.19752890180955016 | -0.19752890180955016 | 1.0000 |
| F2 | maker | 2-stage DP (K-2+K-1) | -0.1993 | -0.1993035298728644 | -0.1993035298728644 | -0.1993035298728644 | -0.1993035298728644 | 1.0000 |
| F2 | taker | 2-stage DP (K-2+K-1) | -0.1969 | -0.19689870302938606 | -0.19689870302938606 | -0.19689870302938606 | -0.19689870302938606 | 1.0000 |

## Policy Comparison
- **Ride (no hedge)**: baseline; no hedge cost, highest variance, max drawdown 0.271+
- **FBQ-237 K-1 only**: hedge at final leg only; Kelly fraction s* often exceeds s_max=(1-s0)/(x*c), so actual hedge = max affordable; mean dlogw Kelly-full ~ 0 in all cells (FBQ-237 finding)
- **2-stage K-2 + K-1 DP**: hedge at both second-to-final and final legs using backward induction; hypothesis: increases log-wealth when cash constraints bind at K-1 by adjusting bankroll between sequential hedges
- **Tip-ordering optimization**: "kicker-last" (low-p leg last, high c, low s_max) vs "anchor-last" (high-p leg last, low c, high s_max) vs chronological; changes p_K and thus c= (1-p_K)+fee(1-p_K) and s_max=(1-s0)/(x*c) asymmetrically

## Gate
- **DEPLOYABLE FIX**: 2-stage DP hedging OR optimal tip-ordering beats FBQ-237 K-1-only on OOS mean dLogW in BOTH F1 and F2 (date & game 95% CI lower bound > 0, BH q <= 0.05)
- **EDGE**: additionally improves risk-adjusted growth/Sharpe under realistic $50/$250 per-market Kalshi caps
- **NO EDGE**: if K-1-only FBQ-237 captures >=98% of the achievable log-wealth gain

## Hard Limits
- Read-only SQLite ONLY on `data/odds_hist.db` via `sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro', uri=True)`.
- NEVER open, copy, touch, or query master.db, pm.db, snapshots.db, any -wal/-shm file.
- NEVER edit `data/real_kalshi_combos.jsonl` (read-only allowed).
- NEVER place bets, send RFQs, or call live Kalshi order/quote endpoints.
- NEVER print, log, or write any environment variable secrets or API keys.
- Full-Season Primary Evaluation Rule: primary evaluation MUST be full multi-season chronological walk-forward folds (train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26; plus 2026-27 YTD where available) with zero `gid` overlap and Nov 28-29 excluded.
- Score one row per line. Treat Dec 2026 real-ask legs strictly as a zero-refit secondary forward execution sanity check.
- Statistical rigor: game-clustered AND date-clustered 95% bootstrap CIs (B>=1000), exact Kalshi fee formula (`ceil(0.07 * p * (1-p) * 100)/100` taker; `ceil(0.0175 * p * (1-p) * 100)/100` maker stress test), and Benjamini-Hochberg + Holm multiplicity correction across all tested cells/variants.
- Verify every file path, schema, and column name before running; never invent numbers.
- Write all new files under `research/freebuff_runs/` only. Delete large intermediate prediction dumps after evaluation. Append a concise 5-line verified summary to `research/freebuff_runs/MASTER_FINDINGS.md`.
- Local git commits only via `git commit --only` (never `git push`).
