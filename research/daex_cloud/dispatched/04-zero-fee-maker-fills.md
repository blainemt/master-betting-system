# Zero-fee maker fills and adverse selection

Compare taker entry at ask with hypothetical zero-fee maker orders at bid, bid+1 cent (only if below ask), and midpoint rounded down to a cent. The supplied data are snapshots, not fill records. Simulate fill probabilities of 25%, 50%, 75% and 100%, and adverse-selection scenarios where losing legs fill 1.5x as often as winning legs. Report profit per posted order and per filled order, break-even fill conditions, and sensitivity by spread width. Label all maker results as simulations.

max_date <= 2026-12-26. Research only.
