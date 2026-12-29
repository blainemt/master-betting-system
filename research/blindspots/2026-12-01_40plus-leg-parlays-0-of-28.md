# 40+ leg alt parlays went 0 of 28: construction, not a failed independence test

**Date:** 2026-12-01, 3:00 AM PT (America/Los_Angeles)
**Rank:** 3
**Confidence:** High
**Responsible bot:** Strategy Lab; Bet Placer; Risk & Bankroll

## Claim

Every 40+ leg alt parlay in the live Sep 23–Nov 30 window lost: **28 tickets, $60.58 staked, $0 returned**. That wipeout is real. It does **not** test whether the product-of-probabilities assumption is false. At the fills, these tickets were already priced as rare events. The flaw is stacking too many legs (expected misses well above 1; at least one ticket placed with model EV 0.83), plus bad or uncalibrated legs, not a statistical surprise under independence.

## Evidence (re-derived)

From `typed_tickets.json`, `type == 40plus_leg_alt_parlays`:

- n = 28, realized 28, wins 0, stake **$60.5817**, P&L **−$60.5817**. Matches Risk.
- Fill-implied expected wins, sum of 1/`allin_mult` over all 28: **0.105**. If tickets were independent, P(0 wins) ≈ **0.90**. Going 0-for-28 is what the prices said.
- 15 of 28 have a stored `model_joint`. Sum of those joints = **0.0827**. P(0 wins | joints true, independent) ≈ **0.92**. Same conclusion. Do **not** treat 0.083 as a clean calibration sample: several older joints are internally inconsistent with the payout (nov22 T4/T5/T6 stored joints 5e-8 to 4e-7 imply model EV ≈ 0.00 at 500–600× fills; Risk already flagged this class of bug on nov22 T2/T3). The batch-level fill-implied number (0.105) does not depend on those stored joints.

BIG44 (Nov 30), independently checked against `data/real_bets/kalshi_nov30_big44_44leg_5BYATTPC2.json`:

- 44 legs, **3 games only** (LAL@HOU 15, WAS@CHA 15, OKC@BKN 14).
- Product of model_p = **0.0048115**, exp_miss **4.955**, model EV at fill **0.83**. Matches the ledger. Checklist violation of "big ticket EV ≥ 1.0" and of "expected misses under 1."
- `ALL LEGS UNCALIBRATED / NOT 90/90`.
- First miss: Eason 5+ PTS; also Reaves 2+ REB and Sengun 4+ REB — all three in **LAL@HOU**. Same-game clustering happened; Exp 47's copula (joint ×1.51 vs independence on this ticket) is consistent with that pattern but does not turn a 0.4%-class ticket into a bankroll builder, and n=2 tickets is not a test.

Other large Nov 28 names in the 28: B-style 47-leg and 63-leg tickets at **$5.42–$5.49** each (that's why the bucket is −$60, not −$28). Several include the NHL points-NO tail already known to be uncalibrated.

A copula adjustment can matter at k ≥ 8 in one game (Exp 47). It does not explain 0/28, and it is not a reason to keep placing 40–96 leg uncalibrated stacks.

## Reproduction

Filter `typed_tickets.json` to `type == "40plus_leg_alt_parlays"`. Sum `stake`, `pnl`, `won`, and `1/allin_mult`. Confirm BIG44 product/exp_miss from the real_bets file.

## Money at stake

**$60.58** already, including several $5+ tickets when the account was larger. At today's ~$7 bankroll, another 40+ ticket is a large fraction of cash for a ~0.4% average shot (0.105/28). Standing orders still ask for 40+ "safe" legs and 750× — those two constraints fight each other once expected misses are computed honestly.

## Concrete test

Strategy Lab / Bet Placer: freeze and score this rule on the 28 historical tickets and on any new RFQ, paper-only for the replay: **place a 40+ ticket only if model EV at the fill ≥ 1.0 and expected misses < 1**. Report how many of the 28 would have passed (expected: none or nearly none). If no ticket can meet both, say so and do not place the structure until the legs themselves are calibrated. Do not use stored joints that imply EV ≈ 0 at a 500× fill as evidence of anything.

## Status

0/28 and the implied 0.105 expected wins are confirmed. Interpretation: construction/selection, not a rejected independence hypothesis.
