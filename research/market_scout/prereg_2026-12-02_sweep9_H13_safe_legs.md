# Prereg — H13: are the legs logged for Blaine's safe-leg combos priced above their hit rate? (settled data)

**Frozen:** Wednesday, December 2, 2026, ~4:10 PM PT (America/Los_Angeles), before any settlement for these tickets was fetched or viewed. Prompted by the 3:30 PM coaching rule (research rounds must score something on settled data while H10b/H12 wait for forward data).

## Data
- `research/bankroll_scaling/safe_leg_requote_log.jsonl` as of 3:57 PM PT Dec 2 (346 lines). Extractor: `sweep9_H13_legs.py`. Every leg with a ticker and a numeric ask for its side (`ask_at_place` > `live_ask` > `ask`, or the `asks` map); side lower-cased; model prob = `cal_use` > `cal_p` > `cons_p` > `model_p` (may be missing).
- One row per (ticker, side): the **first** logged appearance (its ask). 985 distinct leg-sides at freeze (NBA/NFL props dominate; 356 with ask ≥ 0.90, 334 in [0.75, 0.90)).
- Settlement: public Kalshi `GET /trade-api/v2/markets?tickers=…` (no auth, no orders). Only status settled/finalized with result yes/no scored; scalar/void and unsettled excluded and counted.
- Overlap note: some of these legs may also appear in sweep 2 (real combos) or sweep 8/8b (all props); this set is specifically what the combo builder selected or considered, with its model prob.

## Rules
- Single-leg buy at the logged ask of that side; fee(P) = ceil_to_cent(0.07·P·(1−P)) at C = 1 (also C = 100 unrounded). ROI = (win − ask − fee)/(ask + fee).
- **H13 primary:** pooled ROI after fee of all settled leg-sides with ask ≥ 0.75 (the "safe leg" zone) < 0, i.e. safe legs are overpriced at the ask. Event-clustered bootstrap (event = ticker prefix through the game segment), 2,000 reps, seed 20261202.
- **H13b (model value):** among leg-sides with a model prob, ROI of those with p − (ask + fee) ≥ 0.02 minus ROI of those with p − (ask + fee) < 0.02, same bootstrap (paired by resampled events). Positive = the model's flagged value is real.
- Secondary (descriptive only): buckets [0.75,0.90), [0.90,0.95), [0.95,1.0); YES vs NO; NBA vs NFL; hit rate minus mean ask; model calibration (mean p vs hit rate) in ≥ 0.90.
- **high** = ≥ 200 sides and ≥ 40 events, 95% CI excludes 0, same sign in both chronological halves (by log time); **medium** = ≥ 100 sides / ≥ 20 events and CI excludes 0; else **low**. A positive edge is claimed only at medium/high.

## Known limits
Asks were logged at quote time (not necessarily near tip); one session (Nov 29) dominates; legs within a game are correlated (hence event clustering); a log ask is not a fill.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.
