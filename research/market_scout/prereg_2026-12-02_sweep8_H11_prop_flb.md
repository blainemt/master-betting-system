# Prereg — Sweep 8: H11 fee-adjusted favorite-longshot bias on Kalshi NBA/NHL player props

**Frozen:** Wednesday, December 2, 2026, ~4:00 AM PT (America/Los_Angeles), before any prop settlement outside sweep 7's Out-player set has been fetched or looked at. Fills the sweep-1 gap ("no prop prices in pm.db").

## Data
- Copy `/workspace/scratch/market_scout_2026-12-02/nw.db` of `data/edge_watch/news_watch.db` (Kalshi quotes Nov 14 – Dec 2 2026 UTC, rows only when a quote changes, ~17-min polls of ~1,100 markets). Settlements from the public Kalshi API (no auth, no orders).
- Series: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNBAPRA, KXNHLGOAL, KXNHLPTS.

## Snapshot (pre-tip proxy; no tip times in this DB)
- Game date = date in the event ticker. Snapshot = last quote with fetched_at ≤ game date 16:00 UTC (11 AM ET). Markets with no quote by then are dropped (counted).
- Sides scored separately, never summed: YES at yes_ask, NO at no_ask. A side needs an ask in (0.01, 0.99).
- Settled yes/no only for the primary stat. `scalar` (DNP) settlements are excluded and counted (sweep 7 showed they settle near mid).

## Fee and metric
Kalshi taker fee ceil(0.07·C·P·(1−P)) to the cent, ROI = (payout − ask − fee)/(ask + fee) at C = 1 (worst case); C = 100 also reported.

## Buckets (side ask): L1 < 0.10, L2 0.10–0.25, M 0.25–0.75, F2 0.75–0.90, F3 0.90–0.95, F4 ≥ 0.95. By sport, by side (YES/NO), by series.
- **Primary stat:** per bucket × side × sport, ROI after fee, 95% CI by game-clustered bootstrap (2,000 reps, seed 20261202), plus hit rate − mean ask.
- **Confirmed edge:** CI lower bound > 0 with n ≥ 200 sides / ≥ 40 games and the same sign in both chronological halves (high); CI > 0 with n ≥ 100 / ≥ 25 games (medium); else low. With ~6×2×2 cells plus series, expect ~1 false positive at 95%; any single-cell pass is labeled as such and needs forward confirmation.
- **Known limits:** ladders of one player are strongly correlated (clustered by game, not player); the 11 AM ET snapshot can be stale vs the close; capture covers only polled markets.

No changes after outcomes are viewed except as dated addenda labeled post-hoc.
