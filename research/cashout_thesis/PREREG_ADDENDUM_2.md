# GB-218 preregistration addendum 2 — new shadow default H9

Written Dec 30, 2026, 9:54 PM PT, before changing the shadow default and before rerunning the backfills.
Supersedes the previous default (H5 80/85 band plus H6 EV/thesis). Old candidates H1-H8 remain logged for comparison only.
Live auto-cash-out stays OFF.

## Why
The old default cashed out tickets because the product of several still-live legs was low, without any single leg being
dead. Old default delta vs holding: -$195.28 on the Dec 30 timeline (20 tickets) and, for H6, -$511.64 at past sale moments.
Among near-max thresholds, 90% (H4) lost the least: -$16.45 on the timeline and -$14.36 at sale moments.

## New default H9 (frozen)
Recommend CASH_OUT only with a positive cash-out offer net of fees, and only if one of these holds:

1. Near-max: cash-out net >= 90% of max payout, unless our live ticket probability >= cash-out ratio + 0.05
   (thesis veto -> HOLD). The 80-90% band no longer triggers by itself.
2. Single dead leg: one specific unsettled player-prop leg has our live probability <= 0.25 AND a concrete thesis reason
   that hurts that side of the leg, AND cash-out net > stake (locks a profit after fees).
   - YES (over): player out/injured/ejected, foul trouble, starter benched in a blowout, bench player losing minutes to a
     close-game rotation, or a player who has not entered in the second half.
   - NO (under): bench player getting extra blowout minutes.
   - Being on the bench at this moment, or a low probability alone, is not a sufficient reason.
   - The near-max thesis veto also applies if the same offer is in the near-max zone.
The previous EV trigger (cash-out >= 1.10 x our hold EV) is removed from the default. A low combined ticket probability
never triggers a cash-out by itself. No bid -> log and HOLD.

## Threshold justification (from the existing backfills)
Among distinct open legs in both backfills, the minimum observed live probability was <= 0.35 for five legs. Four of those
five lost; the one that recovered was a game line (NYK first-half spread NO, 0.154), which is why a player-specific thesis
reason is required. No ticket that went on to win had any single leg below 0.46.
A 15% cutoff (or 20%) would never have fired on a profitable observed offer, missing both of Blaine's Shamet cash-outs
(Shamet at 0.352 and 0.204). At 25%, the single leg must be at least 3-to-1 against, tighter than the old 35%, and the
later Shamet sale (0.204, foul trouble and close-game rotation) still qualifies. 25% is fixed here; other thresholds are
not an additional forward family.

## Evaluation
Rerun the sale-moment backfill and the RFQ timeline backfill with H9. Delta = cash-out net at the first H9 recommendation
minus what holding paid. These historical data were already seen when choosing H9, so the reruns are diagnostic only.
The go-live decision uses forward shadow recommendations made under H9.
Go-live bar unchanged: >= 30 graded recommended tickets, mean delta > 0, one-sided bootstrap p < 0.05, total delta > 0,
big-upside guardrail clean, dry-run sell tests pass. Correct across the expanded family H1-H9 (BH q = 0.10).
