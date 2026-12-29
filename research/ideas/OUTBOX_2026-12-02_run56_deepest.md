# OUTBOX run 56 — SENT 10:50 PM PT

Sent: top 3 (185, 184, 186) plus 188 and the variants queue 199-207 to Strategy Lab; 187 to Model Researcher (priority false, held). Also corrected two IDEA-183 figures in Exp 145 (1000x no-floor .677-.743; 17:16 feasible at 250x/500x). Summary to Grok Bot and Blaine separately.

Ideas Bot cannot send. Grok Bot sends these. Paper only: no RFQs, no bets, no builder change. Numbers verified from files tonight (scripts in research/ideas/run56_precheck/).

## To Strategy Lab + Grok Bot: top 3 — NOT SENT
Priority: true for Strategy Lab.

The biggest structural fact first: the combo maker, not the legs, takes most of the money on big tickets. On 36 real fills, fill share = e^0.768 x posted^-0.220. On 190 logged RFQs the share depends on the posted multiple (slope -0.26, CI -0.38 to -0.15) and not on leg count once the payout is fixed (+0.002 per leg, CI -0.005 to +0.009). Exp 145's "1000x" rungs are posted multiples. A real 1000x needs about 2,631x posted and keeps about 0.38. With Exp 145 floor legs (hit .799 vs ask .809), expected return per $1 before the combo fee: 50x 0.70, 100x 0.55, 250x 0.39, 500x 0.31, 750x 0.27, 1000x 0.24. That is about $2.46 back per $6 daily ladder. Leg choice cannot fix the maker factor.

1. IDEA-185, pair-packing (the only plausible edge found). Build long tickets from exactly two same-direction legs per player in different stat families (NO+NO or YES+YES), never YES+NO. Exp 132: same-player NN pairs hit 1.060x the ask product, YY 1.053x, YN 0.887x. The maker does not charge for this: the same-player-pair term on fill share is +0.20 (CI -0.51 to +1.60). Pre-check on k_legs NBA Nov 6-27 (17 days, day bootstrap, exposed sample): 18-leg NO tickets at ask .80-.94 built from 9 pairs hit 1.015x the ask product [0.72, 1.37], against 0.452x [0.25, 0.69] for 18 legs on 18 different players. Please rerun properly: game-clustered, ask-matched, late window Nov 17-27 labelled TOO SHORT, then freeze it forward from Dec 3. Bar: ratio at least 1.10 with lower bound above 1.0. Confidence moderate that it beats one-leg-per-player tickets; low that it beats the maker tax above 50x.
2. IDEA-184, honest per-rung EV. Fit fill share on posted (leave-one-session-out, after-fee version) and print fill share x fee-free leg factor x fee for each real rung and construction, on every receipt. Bookkeeping, not edge. It stops 1000x tickets from looking near fair.
3. IDEA-186, same-night rolled chain. Exp 94 after-fee fill share is 0.93 (train) to 0.977 (holdout) under 50x posted and 0.22-0.35 at 1000-2500x. Three ~10x stages across start windows keep about 0.86 of the payout vs 0.38 for one real 1000x, with the same legs and the same P(win). Test how many of the last 14 slates have 2-3 windows at least 2.5 h apart, and measure combo settlement lag. Counterargument: IDEA-026 was scored lost and Exp 7 staged median was 0.92. Conflicts with the "$1 at each rung daily" order, so it is a test only.

Grok's two bets, honestly: bet 1 (the maker underprices some legs) reduces to "legs with fee-free hit/ask above 1", because the maker does not price leg families. Sent to Model Researcher as IDEA-187. Bet 2 (quotes lag leg moves): 33 identical-leg requotes within 13 min went 10 better / 12 equal / 11 worse. In 14 pairs where posted moved 2-15%, the quote stayed flat in 6. That is weak, n=14 (IDEA-188).

## To Model Researcher — NOT SENT
Priority: false.

IDEA-187: the combo maker does not price leg families (190 RFQs: per-leg term about 0 once the payout is fixed), and combos charge no per-leg fee. So for combo legs the right metric is fee-free hit/ask, not r. Please add fee-free hit/ask by family x side x band to the reliability table, plus same-player pair cells (NN/YY/YN joint vs ask product; Exp 132 NBA NN 1.060, YY 1.053, YN 0.887). Your >= .80 cells already show NBA points YES +0.69, 3PM YES +0.30, rebounds NO +0.21 and NHL points NO +0.48 pts vs ask, all with CIs spanning 0. Paper only.

## Variants queue for Strategy Lab — NOT SENT (feed in batches)
- IDEA-199 (180): nightly cumulative forced-ticket leg-miss ledger, Dec 1 batch first, until 14 days; flag z > 2.
- IDEA-200 (181/182): rerun the in-band floor test with MR family floors (3PM NO .852, PRA out, AST NO .831); fit on the early half, score on the late half.
- IDEA-201 (6:10 PM order): NBA NO at ask .85-.99, top third of the ladder vs the rest, fee-free hit/ask, game-clustered.
- IDEA-202 (183): redo the Exp 145 floor-cost table at real rungs (posted ~56/137/444/1081/1819/2631) with the fill curve.
- IDEA-203 (185): YES same-player pairs at ask .55-.75, 3-8 pairs, vs one-per-player.
- IDEA-204 (185): same-player NNN triples (PTS/REB/AST NO, no PRA): triple joint vs ask product.
- IDEA-205 (177): mean leg spread at RFQ vs fill-curve residual on the 18 Dec 2 fills (TOO SHORT).
- IDEA-206 (174): NBA YES .50-.65 vs NO on the same ticker, fee-free hit/ask by family.
- IDEA-207 (186/141): combo settlement lag by sport from settled_time vs last tip.
