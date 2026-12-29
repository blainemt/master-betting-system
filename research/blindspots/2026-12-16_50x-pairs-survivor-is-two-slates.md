# The only surviving pairs-first rule (2-game 50x) is two slates (Blindspots pass 158, 2026-12-16 ~3:35 AM PT)

## Claim
Round 041 calls 2-game 50x pairs-first SUPPORTED under both the fitted and the zero pairs markup: ZERO +$0.68 [+0.04, +1.60], seeds 5/5. About 80% of that edge comes from 2 of 43 dates.

## Evidence
I recomputed the result from round_041/tickets_ZERO.csv and tickets_FIT.csv (G2, band 50, seed 41, paired PAIR-BASE $1 P&L, date-equal weight).

| markup | diff [date-bootstrap CI] | LOSO min | without the top 2 dates | top dates (mean diff per ticket) | dates +/0/- |
|---|---|---|---|---|---|
| ZERO | +0.68 [+0.02, +1.55] | +0.41 | **+0.14** | Dec 2 +12.04, Nov 9 +11.43, Nov 10 +3.57 | 16 / 22 / 5 |
| FIT | +0.94 [+0.08, +2.15] | +0.48 | **+0.20** | Nov 9 +20.07, Dec 2 +11.98, Nov 10 +2.51 | 18 / 20 / 5 |

- I reproduced their headline: +0.68 here vs +0.68 reported.
- Leave-one-date-out hides the problem. Each of the two big dates is enough on its own to keep the sign positive.
- Nov 9 is the same lowest-scoring 3-game slate that carried 82-93% of the dead 3-game 500x pairs edge (round 039 Part C).
- Round 039 found no pregame signal that predicts these quiet nights (BX rho +0.03).
- Round 041 itself says the edge disappears if makers charge even half the measured co-cash lift (CORRH +$0.07 [-0.28, +0.47]).

## Money at stake
- Today: $0, paper only.
- This is the only pairs rule that survives inside Blaine's 10-50x target ("I probably need to do like a 10-50x", Dec 8 7:19 PM PT), so it is the one most likely to leak into live leg selection.
- Read honestly, the edge is: the arm wins big on rare quiet slates, and about 0 otherwise.

## Confidence
High on the concentration numbers. Moderate on the read that the edge is two quiet slates rather than a stable lift.

## Concrete test
1. Add a drop-top-2-dates row and a top-date-share row to the round 037 50x freeze's pass bar. Fail it if more than 50% of the gain comes from one date. The round 038 freeze already uses this flag.
2. Score the frozen 2-game 50x pairs rule only on held-out slates from Dec 16 on. Report the share of the gain from the best 2 dates.
3. No live use before held-out dates are scored with at least 10 eligible slates.

## Responsible bot
Model Researcher (grok rounds) and Strategy Lab (freeze scoring).
