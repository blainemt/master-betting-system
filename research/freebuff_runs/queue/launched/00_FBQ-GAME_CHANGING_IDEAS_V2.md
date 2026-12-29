# 00_FBQ-GAME_CHANGING_IDEAS_V2: Six High-Leverage Architectural Experiments

## Goal
Design and run isolated historical backtests / prototypes (zero Grok usage; strictly read-only `data/odds_hist.db` with `max_date <= 2026-12-26`; NEVER touch protected DBs or live code) for six game-changing model upgrades:

1. **RFQ Correlation-Haircut Arbitrage:** Measure `True_Joint_Prob * Kalshi_RFQ_Payout` across same-game positive-correlation pairs (NFL QB+WR, NBA pace/assist+scorer floors, NHL goalie+Under, MLB pitcher+Under) vs. independent-leg baselines.
2. **Blowout & Garbage-Time Minute-Tail Engine:** Quantify how much of 85–95% NBA/NFL floor misses come from Q4 blowout benching (large spread / favorite leading big) and test a spread-adjusted minute-tail filter + trailing-star preference.
3. **1Q / 1H "Guaranteed Script" Engine (Dabble + Kalshi):** Test whether 1Q/1H lines are mispriced relative to full-game splits (NBA Q1 starter-minute locks, NFL opening scripted drives, MLB 1st-time-through-order pitcher dominance, NHL 1st-period unders).
4. **Live Fair Cash-Out Value Simulator (Research Prototype):** Build an offline Monte Carlo simulator comparing live hold EV vs. typical Kalshi early cash-out bids across partial-leg completion states (e.g., 14/16 legs hit, 2 live) to establish optimal manual cash-out reference bands (keep live auto-cash-out strictly OFF).
5. **Sharp-Book Velocity / Stale-Leg Sniper:** Backtest sharp-book line-movement velocity (rapid consensus jumps > 3–5% implied prob) to measure true win-rate lift when capturing lagging/stale Kalshi lines.
6. **Joint 5-Ticket Ladder Portfolio Optimizer:** Simulate a 5-ticket daily ladder ($5 each at 50x, 100x, 250x, 500x, 1000x) comparing shared-anchor overlap vs. portfolio-diversified leg allocation on hit-rate, max drawdown, and bankroll growth.

## Execution Rules
- **Devon** builds clean isolated prototypes; **Maya** red-teams every result for exact Kalshi fee math, leakage, and multiple-testing penalty (`research/dreamer/hypothesis_families.jsonl`).
- Stage only forward `t >= 3.0` real-fee winners into `research/dreamer/PAPER_TEST_READY.md` for Blaine's review.
