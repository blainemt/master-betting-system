# Sweep 8 findings — H11 fee-adjusted favorite-longshot bias on Kalshi NBA/NHL player props

**Written:** Wednesday, December 2, 2026, ~4:15 AM PT. Prereg: `prereg_2026-12-02_sweep8_H11_prop_flb.md` (frozen ~4:00 AM PT). Script: `sweep8_H11_prop_flb.py`; cells: `sweep8_H11_results.json`. No orders.

## Coverage problem first
Only **2,602 of 46,385** prop markets in the capture had a quote by the frozen 11 AM ET snapshot (props are mostly listed or first quoted later in the day). That leaves **16 NBA games and 0 NHL games**. Settlements: 1,141 yes, 1,420 no, 41 scalar (DNP, excluded). 5,002 scored sides.

## Result — no bucket passes; every NBA cell is negative after fees. Confidence: LOW (16 games).
| Side | L1 <.10 | L2 .10–.25 | M .25–.75 | F2 .75–.90 | F3 .90–.95 | F4 ≥.95 |
|---|---|---|---|---|---|---|
| YES ROI after fee (n) | −50.8% (208) | −27.3% (515) | −11.0% (1,180) | −6.9% (436) | −4.0% (130) | −4.2% (77) |
| NO ROI after fee (n) | — | −31.3% (257) | −18.9% (1,258) | −7.6% (554) | −4.3% (216) | −6.3% (154) |
- Hit rate minus ask is −3 to −8 pp in every cell, on both sides. This is no favorite-longshot *tilt* where one side is cheap. It is the spread: both sides lose about the same per contract, and the dollar loss is biggest on longshots.
- **Structural fact (all quotes in the capture, not just snapshots):** NBA prop yes_ask + no_ask − 1 in the 25–75¢ band has a median of **4¢** (n=316,505 quote rows), vs **2¢** for NBA spreads/totals (n=98,921). Props cost about twice as much to cross as game lines.
- The 90%+ cells (F3/F4, the "safe leg" zone) still lose 4–6% after fees as singles. That fits sweep 6: chalk prop NOs are among the most expensive legs to add.

## Net edge after fees
None found. Least-bad region: F3 (90–95¢), at about −4%, both sides, with the CI upper bound just above 0. Not an edge.

## Next
- A pre-tip snapshot needs tip times. Join the game_lines.db / master.db schedule (read-only copies) and re-run at tip − 30 min as a dated addendum, to get roughly 15× the games. Flagged for Codex Manager if it needs heavy joins.
- Leg-choice rule kept: prefer main spreads/totals (2¢ overround) over props (4¢) as combo filler.
