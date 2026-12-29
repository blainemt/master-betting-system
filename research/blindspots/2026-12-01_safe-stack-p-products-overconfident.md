# Stored model p-products on scored "safe" stacks went 0 vs 2.72 expected

**Date:** 2026-12-01, 3:00 AM PT (America/Los_Angeles)
**Rank:** 2
**Confidence:** High on the 0-vs-2.72 count; moderate on calling this a single "current model" failure
**Responsible bot:** Model Researcher (segment calibration); Strategy Lab (joint vs product, same-game); Bet Placer (what gets placed)

## Claim

Where a joint probability is stored on a small "safe" stack and the ticket was held to expiry, the model p-product summed to **2.72 expected wins** and **0 actually won**. That is overconfident. Fill-implied probabilities (1 / all-in multiple) still sum to **2.34** with 0 wins. The miss is not just "the copula would have saved us."

## Evidence (re-derived)

Eight settled `small_safe_stacks` tickets in `typed_tickets.json` have a stored `model_joint`. Sum = **2.7177** (Risk's 2.72). Actual wins = 0. Stake **$11.56**, P&L **−$11.56**.

If those eight joints were true and the tickets were independent, P(0 wins) ≈ **0.016**. They are **not** independent (Nov 21 T6 and T7 share SEA@SJ / BOS@SAC / MIN@VAN legs; Oct 29 C4 and C5 share the same four games). So 0.016 is too small — but 0-for-8 is still a bad miss, especially on the three highest-p tickets:

| Ticket | Legs | Games | Stored joint | Fill-implied 1/mult | Honest/cons. joint if stored | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A14 (Nov 30) | 14 | 3 (OKC@BKN 5, WAS@CHA 5, LAL@HOU 4) | **0.4415** (product verified on the leg file) | 0.358 | none | Lost: Sengun 4+ REB (model 0.9705, ask 0.96). 13/14 hit. `ALL LEGS UNCALIBRATED / NOT 90/90`. EV 1.23, exp_miss 0.79. |
| HAK3LIMOW (Nov 28/29) | 7 | 7 (one per game) | 0.7761 | 0.548 | conservative 0.7167 | Lost: Rice @ Arkansas St under 189.5 (CBB total 233). Uncertified CBB model. |
| nov26 T1 | 4 | **1** (all KC@BUF receiving-yard YES floors) | 0.6893 (product verified) | 0.357 | none | Lost. This is a textbook same-game product. |
| nov21 T7 | 17 | 3 (8+5+4, many NHL "Less 1.5 points") | 0.1050 | 0.155 | none | Lost. Model joint **below** the fill-implied p. |
| nov21 T6 | 16 | 3 (10 legs SEA@SJ) | 0.1256 | 0.210 | none | Lost. Same. Maker already charged for same-game correlation. |
| B_5x (Oct 30) | 8 | 8 (one per game) | 0.2324 | 0.233 | none | Lost. |
| C5_live (Oct 29) | 15 | 4 live games | 0.2362 | 0.307 | honest 0.171 | Lost. Live exception. |
| C4_hit (Oct 29) | 21 | 4 | 0.1116 | 0.168 | honest 0.109 | Lost. NHL no-goal NO legs in the mix. |

Using honest/conservative joints when they exist lowers the sum only to **2.59**. The three highest-p tickets alone are **0 vs 1.91** model (0 vs 1.26 fill-implied).

Why, not a single cause:

1. **Uncalibrated marginals.** A14's own placement file says every leg is uncalibrated. Sengun 4+ REB was priced as 97% and missed. HAK3LIMOW used an uncertified CBB total. T6/T7 are loaded with NHL player-points unders — the same uncalibrated tail that killed 11 tickets on Nov 28.
2. **Same-game products.** nov26 T1 multiplies four same-game WR floors. A14 is 14 legs in only three games. T6 puts 10 legs on one NHL game. A product of YES (or same-direction under) legs in one game is not a joint probability.
3. **Selection.** The three historical safe-stack *winners* (Oct 21 4-leg +$22.14, Oct 29 A2 +$3.02, Nov 14 1.54× +$0.75) have **no stored joint**, so they cannot offset the 0-vs-2.72 sample. Calibration is being reported on the tickets the model scored, which are not a random sample of "safe" tickets.

Independence vs a copula does **not** explain 0-vs-2.72 in the usual direction. For same-direction YES/under legs, positive correlation **raises** P(all hit) relative to the product. If the stored product were already too low for that reason, expected wins would be even higher than 2.72, and 0 wins would be worse. The overconfidence is in the **legs** (and in treating an uncalibrated product as a hit chance), not in failing to add a copula uplift.

All 20 small safe stacks, including the three unscored winners: 3/20, **−$18.71** on **$56.00**. Fill-implied expected wins on all 20: **5.48**. So the bucket as a whole is also below its fill prices, not only below the model's joints.

## Reproduction

Recompute the eight-ticket sum from `typed_tickets.json` (`type == small_safe_stacks` and `model_joint` not null). Verify A14/T1/HAK3 products against `data/real_bets/kalshi_nov30_safe90stack_14leg_2AGXALVUO.json`, `kalshi_nov26_T1_legs.json`, and `kalshi_nov29_GL_7leg_HAK3LIMOW_legs.json`. Fill-implied p = 1/`allin_mult`.

## Money at stake

High relative to a **$7** bankroll. These are the tickets meant to build the account. A14 alone was a $2.50 stake (~1.7× full Kelly at the then-cash <redacted> using the ticket's own 44% / 2.80× numbers). If Bet Placer keeps placing "safe" uncalibrated same-game prop stacks, this loss repeats.

## Concrete test

1. Model Researcher: a 7-day (and all-time) realized hit rate vs model p vs Kalshi ask, split **player-prop vs game-line**, and a second split **calibrated vs "UNCALIBRATED / NOT 90/90"**, from real ticket legs joined to settlements. This is still owed (coaching, Dec 1 12:30 AM PT).
2. Strategy Lab: recompute each of the eight joints with (a) independence, (b) the Exp 47 one-factor copula on same-game bundles, (c) honest/conservative p when stored. Report expected wins under each. Do not stop at the stored product.
3. Bet Placer: do not call a ticket "safe" if any leg is tagged uncalibrated, if it uses uncertified CBB, or if more than one (or a hard cap of two) legs come from the same game, until test 1 is on file. A14's checklist EV 1.23 did not make it a forecast.

## Status

Count confirmed. Cause is mixed; do not flatten it to "the product formula is wrong" or "the copula is the fix."
