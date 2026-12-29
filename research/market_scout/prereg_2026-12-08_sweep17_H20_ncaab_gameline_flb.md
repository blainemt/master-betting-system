# Prereg — Sweep 17 / H20: fee-adjusted favorite-longshot bias on Kalshi NCAAB game lines (alt spreads, totals, moneylines)

**Frozen:** Tuesday, December 8, 2026, ~9:55 PM PT (America/Los_Angeles), before any NCAAB game-line settlement in this sample was viewed by Market Scout.
The author has not opened research/forward_tracker/results.jsonl NCAAB rows or any grader report section for NCAAB.
Agenda item 1 (FLB by sport and bucket) so far covers NBA/NHL props only (sweeps 8, 8b, 14). NCAAB game lines are the main leg type in the floor-test grid, and none of the earlier sweeps scored them by price bucket.

## Data
- Legs: research/forward_tracker/log.jsonl, sport = ncaab, market in {spread, total, moneyline}, both sides. The ask is the logger's side-specific ask (the NO ask is the real NO ask).
- Snapshot: for each ticker:side, the **last row logged before tip** (logged_at < tip) with 0 < ask < 1. Rows logged at or after tip are dropped.
- **In-sample window:** tip date (PT) Dec 3 – Dec 8, 2026. **Forward OOS window:** tip date Dec 9 – Dec 22, 2026. First OOS score on or after Wednesday, Dec 23, 2026 PT.
- Settlement: research/forward_tracker/results.jsonl if present. Otherwise use the public Kalshi GET /trade-api/v2/markets (batched tickers), cached to research/market_scout/sweep17_settlements.jsonl. Only yes/no results are scored; unsettled or scalar results are excluded and counted.
- Fee: exact Kalshi taker fee for 1 contract, 0.07·p·(1−p) rounded up to $0.0001. ROI per contract = (payoff − ask − fee) / (ask + fee).
- CI: game-clustered bootstrap (game = event ticker), 2,000 reps, seed 20261208.

## Tests
- **Primary H20a:** pooled NCAAB game-line legs with **ask ≥ 0.90** (the "safe leg" zone the grid uses). Report the ROI after fee with its CI, plus hit − ask.
- **H20b (FLB shape):** ROI after fee and hit − ask in ask buckets [0.01,0.25), [0.25,0.50), [0.50,0.75), [0.75,0.90), [0.90,0.95), [0.95,0.99]. Prediction: hit − ask increases with price (longshots overpriced, favorites underpriced or fair).
- Descriptive only (no claims): the same buckets split by market (spread, total, moneyline) and side.

## Bar
- **high** = CI excludes 0, ≥ 50 games, and both date halves (Dec 3–5 vs Dec 6–8) have the same sign.
- **medium** = CI excludes 0.
- **low** = anything else.
In-sample results are only a candidate. Any +EV cell must replicate in the forward OOS window before it goes to Bet Placer as an edge.
Caveat, frozen now: the last pre-tip logger ask may be stale and was not verified as fillable.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.

## Addendum 1 — POST-HOC, dated Tuesday, December 8, 2026, ~10:10 PM PT (after viewing the Dec 3–8 in-sample results)
Forward-only confirmatory tests on the OOS window (tips Dec 9–22 PT), with the same data rules, fee, bootstrap and bar as above:
- **H20c-1:** total YES (overs) at ask ≥ 0.75 has ROI after fee < 0 (CI upper < 0).
- **H20c-2:** total NO (unders) at ask 0.75–0.90 has ROI after fee > 0 (CI lower > 0).
- H20a is re-scored on the OOS window as a replication.
- Reporting rule: if H20c-1 and H20c-2 have mirror-image signs, the report must check mean actual total minus mean posted line per slate. A slate-level scoring shift is the default explanation until that check rules it out.

