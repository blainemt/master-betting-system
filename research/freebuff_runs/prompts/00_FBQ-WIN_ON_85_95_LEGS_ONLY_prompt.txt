# 00_FBQ-WIN_ON_85_95_LEGS_ONLY: Find Profitable 85%+ and 90%+ Hit-Rate Kalshi Legs & Winning Ticket Structure

## Mandate (Blaine Direct Order, Dec 27 2026 5:28 AM PT)
Stop wasting cycles on low-impact diagnostics. Focus 100% on ONE goal: **how to actually win money on 85%+ and 90%+ Kalshi legs** (pregame, core sports: NBA, NFL, NHL).

## What to Discover & Backtest (Walk-Forward, Strictly Pregame, max_date <= 2026-12-26)
Using real historical Kalshi pregame asks in the **0.80–0.96** band (focusing on **0.85–0.90** and **0.90–0.96**):
1. **Find pockets where Realized Hit Rate > Kalshi Ask + Fees** across:
   - **Dominant-side alt spreads & MLs** (backing the favored/stronger matchup side on a safe alt line vs underdog alt cushions).
   - **Stat-type & role-locked player floors** (compare PTS vs REB vs AST vs 3PT vs PRA vs NFL rush/rec/pass floors vs NHL SOG/points/totals; filter by guaranteed minutes/usage/snaps, floor-to-line cushion, close-spread games so stars don't sit Q4, confirmed pregame starters/goalies).
   - **Extreme alt totals** (e.g. NHL NO Over 8.5/9.5 filtered by goalie/xG, NBA/NFL extreme alt totals).
   - **Sharp-book consensus vs Kalshi ask** (where Pinnacle/sharp devigged prob is >= 0.88–0.95 AND strictly higher than Kalshi's pregame ask by >= 2–5¢).
2. **Exact Ticket Construction That Actually Makes Money:**
   - Take ONLY the top walk-forward 85%+ and 90%+ filters found above.
   - Simulate **realized P&L and hit rate** across **singles, 2-leg, 3-leg, 5-leg, 8-leg, 12-leg, and 16-leg** pregame tickets (strictly 1 leg per player, cross-game independent, priced with **real Kalshi fees + empirical RFQ multiplier haircut**).
   - Output the **exact concrete selection rules** (sport, market type, ask band, min sharp edge, matchup/spread filter, leg count) ranked by forward out-of-sample ROI and cluster-robust t-stat.

## Strict Guardrails
- NEVER touch `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, or live production models.
- Read-only `data/odds_hist.db` (`?mode=ro`, `PRAGMA query_only = ON`) + existing research datasets / public Kalshi historical API only.
- Hard date cutoff: `max_date <= 2026-12-26`. Never open Dec 27+ or Dec 28–Feb 25 holdout.
- Log all variants in the multiple-testing ledger. Save crisp actionable report to `/workspace/master-betting/research/freebuff_runs/outputs/win_on_85_95_legs.md`.
