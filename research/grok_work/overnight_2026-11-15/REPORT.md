# Overnight 2026-11-15 (~1:20 AM PT), Grok Bot, no Codex, paper only

Script: `forensics.py` (read-only: local settlement caches + public Kalshi GETs for the 3 Nov 14 combo markets). Output: `forensics.json`. Game-cluster bootstrap (4,000 draws, seed 14). No refits, no rule change.

## Nov 14 real Kalshi tickets (placed 2:07–2:09 PM PT, $1.50 budget each)
| Ticket | Legs | Stake | Payout if win | Result | Legs hit | Misses (expected at ask / model) |
|---|---|---|---|---|---|---|
| T1 198.9x | 55 (9 games) | $1.3801 | $274.50 | LOST | 48/55 | 7 (5.34 / 11.17) |
| T2 1.54x | 2 (PHI@CBJ) | $1.3937 | $2.14 | WON $2.14 | 2/2 | 0 (0.42) |
| T3 1.71x | 3 (FLA@STL, SJS@UTA) | $1.3963 | $2.39 | LOST | 1/3 | 2 (0.52) |
Net: staked $4.17, returned $2.14, **−$2.03**. All 60 legs met the rules (model and ask both ≥75%, gap under 8 points, game lines gap ≤5 points). No game appeared on more than one ticket, so the one-game-per-ticket rule held (it broke on Nov 13).

T1 busts: NHL NO legs on NJD@WSH (Over 8.5 goals, and NJD by over 2.5), OTT by over 2.5, MIN@BOS (MIN by over 2.5), plus NBA props Gobert NOT 4+ ast, LaMelo NOT 8+ reb, Murray 1+ threes (ask 0.96). T3 busts: FLA by over 2.5 (NO), SJS@UTA Over 8.5 (NO).
- NHL spread NO legs: 3/7 hit vs 5.54 expected at ask. NHL total NO legs: 6/8 vs 6.59. NBA legs: 42/45 vs 41.59, which is what the prices predicted.
- So the ticket losses came mostly from **NHL "NOT wins by over 2.5" spread legs**. That matches the H_SPREAD direction (5 of 5 days negative). The H_SPREAD decision still waits for the pre-registered ≥30-game pool, so no rule change tonight.

## Pooled real-ticket legs, Nov 13–14 (unique ticker+side per day; n=243, 23 games)
- Hit 88.5% vs ask 89.5% vs model 80.5%. Hit−ask **−0.010 [−0.074, +0.044]**: Kalshi asks are calibrated. Hit−model **+0.080 [+0.013, +0.137]**: the model is underconfident on the legs it selects.
- Log loss: model 0.397 vs ask 0.334. Model−ask **+0.063 [+0.042, +0.085]**, so the market beats the model.
- Props (n=172): hit 91.9% vs ask 92.0% vs model 79.2%. Model−ask LL +0.075 [+0.045, +0.109]. Spreads (n=26): hit 69.2% vs ask 83.1%, hit−ask −0.139 [−0.375, +0.059]. Totals and team totals are null.
- Out-of-sample blend (model weight fit on Nov 13, scored on Nov 14): the fitted weight was w=0 (pure ask). It is the same as the market, so there is no improvement.

## Decision
No rule change. Nothing improved log loss against the market out of sample. The model's job on tickets is a filter, not a pricer: report joint hit chances at Kalshi prices, which is already the rule. Watch item: NHL spread NO legs (H_SPREAD), decide on the pooled pre-registered test.
