# RFQ ticket sizing for cross-game parlays

Build cross-game tickets with 2, 3, 5, 8 and 12 legs, using at most one leg per game and per player. Select legs using training data only. Compare payout scenarios equal to 0.862, 0.629 and 0.40 times 1/product(asks), previously recorded as approximate RFQ ratios; use actual RFQ quotes only if already present locally and label the distinction. Compare dollar stakes of $1, $2.50 and $3.50, and fractional Kelly capped at $3.50. Report dollar profit, hit rate, maximum drawdown, loss streaks, break-even RFQ ratio, and daily exposure caps of $10 and $20.

max_date <= 2026-12-26. Research only.
