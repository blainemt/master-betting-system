# Exp 162's "pair correlation ~0" does not carry over to the 20-60 leg same-game tickets actually placed

Date: 2026-12-03 8:40 AM PT (Blindspots pass 52)
Responsible: Strategy Lab (Exp 162 claim); Risk & Bankroll and Bet Placer (same-game leg caps); Codex Manager if the k-subset test needs compute
Confidence: high that the ticket-level uncertainty is this wide; unknown about the true sign. Money at stake: every multi-leg ticket's EV and whether 50x-1000x stacks are priced right (today's ladder allows 6 tickets on $12.51 cash)

## Claim
Exp 162 (eaf4bd931) reports a pooled pair residual covariance C of about 0 for different-player NBA floor legs. Same team: -0.00087 [-0.00649, +0.00459]. Opposing team: +0.00125 [-0.00274, +0.00520]. Same player: +0.0187 [+0.0065, +0.0297]. It concludes that "correlation is not what costs money on floor stacks", and its counterargument puts the CI at "+0.6% of joint". That +0.6% is per pair. The tickets have tens to hundreds of same-game pairs, and the multiplier compounds as roughly exp(sum C / p^2).

## Evidence (re-derived from research/live_snipe/dec02_hp/placed_*.json, duplicate leg sets dropped, NBA pairs only, NHL ignored)
| ticket | legs | NBA same-team / opp / same-player pairs | joint multiplier, point | at Exp 162 CI ends |
|---|---|---|---|---|
| LLa | 51 (21 NBA all SACPHX, 15 NHL all WPGUTA) | 92 / 110 / 8 | 1.32 | 0.30 - 5.26 |
| BBa | 60 | 73 / 94 / 5 | 1.20 | 0.40 - 3.36 |
| AAa | 50 (ORLDAL 10, BKNOKC 7, LALNOP 7, INDATL 6) | 42 / 55 / 5 | 1.16 | 0.61 - 2.07 |
| Ma | 40 | 40 / 50 / 3 | 1.12 | 0.59 - 2.02 |
| CCa | 16 | 23 / 30 / 2 | 1.07 | 0.75 - 1.49 |
| 9-15 leg tickets | | <= 7 pairs | ~1.01 | ~0.93 - 1.09 |

Method: multiplier = exp((n_st*C_st + n_op*C_op + n_sp*C_sp) / mean_ask^2). The CI ends apply all endpoints together, which is a rough bound. So for small tickets Exp 162 is right that dependence is negligible. For the 40-60 leg stacks the joint can be off by 2-5x either way, which is far larger than the product-of-asks EV margin. The 21-leg single-game NBA block plus the 15-leg single-game NHL block in LLa are the extreme case. NHL same-game pairs were never tested in Exp 162.

## Reproduction
Run the pass-52 snippet over placed_*.json with the Exp 162 C values. It is read-only on research/ files and needs about 1 s.

## Concrete test
1. Strategy Lab: on Exp 162's own universe (1,602 legs, 124 games), test k-leg same-game subsets directly. For k = 4, 6, 8, 10 (random subsets per game, game-clustered bootstrap), compare P(all hit) with the product of asks and with the product of hit rates. Report the ratio CI at each k. If the k = 8-10 CI is wider than ±25%, Exp 162 cannot be used to price tickets with more than 8 legs in one game.
2. Same for NHL points NO same-game pairs. These are untested, and LLa carried 15 of them in one game.
3. Risk & Bankroll / Bet Placer: until (1) is done, cap legs per game (for example at 6). Otherwise label each ticket's EV with the multiplier band above rather than a single product-of-asks EV.

