# Prereg — Sweep 18 / H21: Kalshi NCAAB alt spreads and totals vs the devigged DraftKings close (agenda item 2)

**Frozen:** Tuesday/Wednesday, December 8–9, 2026, ~12:05 AM PT (America/Los_Angeles), before any book-implied probability was computed for a Kalshi leg.
Already viewed: the sweep 17 / H20 aggregates (ROI by ask bucket, market and side, Dec 3–8) on the same legs. **Not** viewed: any leg-level comparison with a sportsbook price. Sweep 17 is the reason total sides are split out below.

## Data
- Kalshi legs are the H20 sample: research/forward_tracker/log.jsonl, NCAAB spread and total only, last ask before tip, results from sweep17_settlements.jsonl plus forward_tracker results.jsonl. In-sample window: tips Dec 3–8 PT. Forward OOS: tips Dec 9–22 PT, scored on or after Dec 23 PT.
- Market metadata (subtitle, floor_strike/cap_strike, rules_primary) comes from the public Kalshi GET /trade-api/v2/markets in batches. Game mapping and contract parsing reuse research/cbb/score_kalshi.py (resolve_game, contract_probability) unchanged. Unmapped or unparseable legs are counted and dropped.
- Book: data/cbb/closing_all_books.parquet, season 2027, book == "DraftKings" (not "Live Odds"), main spread, total and prices, retrieved after the fact as an explicit close (not a contemporaneous quote).
- Devig: multiplicative over the two sides of the main line.
- Alt conversion: margin and total are treated as normal. σ_total and σ_margin are the SDs of (actual − DK closing line) over the 2025 and 2026 seasons (data/cbb/games.parquet finals joined with closing_all_books DraftKings), computed before any Kalshi comparison. μ is set so that the probability over the main line equals the devigged probability.
- Leg book probability: p_book = contract_probability(market, game) with mean_total/sd_total/mean_margin/sd_margin set as above. NO side = 1 − p_book(YES).
- gap = p_book − ask − fee(ask), where fee is the exact 1-contract taker fee.

## Tests
- **Primary H21a:** legs with **gap ≥ +0.03** (book says Kalshi is cheap by 3¢ after fee). ROI after fee at the ask, with a game-clustered bootstrap CI (2,000 reps, seed 20261209).
- **H21b (calibration of the benchmark):** across all legs, is the book-implied p closer to the hit rate than the Kalshi ask is? Compare the Brier score of p_book vs the ask. Paired game-cluster bootstrap of the Brier difference.
- **H21c:** mean (ask − p_book) by market × side × ask bucket (descriptive). Do Kalshi high-priced overs (sweep 17) sit above the book?
- Descriptive: legs with gap ≤ −0.03.

## Bar
Same as H20: **high** = CI excludes 0, ≥ 50 games, and both date halves have the same sign; **medium** = CI excludes 0; **low** = anything else. In-sample only gives a candidate; OOS (Dec 9–22) must replicate before Bet Placer treats it as an edge.
Caveats, frozen now: DK close is at tip while the Kalshi ask is the last logger snapshot before tip, so timing differs. The normal alt conversion is a model; it is a check on the benchmark (H21b), not an assumed truth.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.
