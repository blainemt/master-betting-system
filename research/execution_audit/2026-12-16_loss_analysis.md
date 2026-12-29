# Dec 16 2026 slate: leg grades and loss analysis

Written Dec 17 2026 ~2:00 AM PT by Kalshi Market Scout. Source: legs in data/real_kalshi_combos.jsonl (20 Dec 16 tickets that have leg lists), results from the public Kalshi markets API (read-only), script research/execution_audit/grade_legs.py, output 2026-12-16_leg_grades.json. The 2 untracked tickets (U16_VIVKZAHDM, U16_B2N3SQQSM) have no leg list and are not graded here.

## Result
- 894 ticket-legs, 464 unique markets, 889 graded (5 not settled/void in API). 19 of 20 tickets lost; only D16_LIVE_HI2 (9 legs, 0 misses) won. Slate P&L USD -52.38 (from the earlier audit).
- Pregame, unique markets (each ticker+side once): hit 91.6% vs side_ask 90.5% (n=382). +1.1pp is under 1 standard error (~1.5pp). **The legs were priced about right; the pregame picks did not lose money leg by leg.**
- Pregame, ticket-weighted: 89.5% vs 90.2% (n=755). Legs reused across many tickets did worse than single-use legs: Obi Toppin NO 3+ threes (ask 0.85) missed on 6 tickets; Sam Merrill NO 4+ threes, Trey Lyles NO 4+ threes, Kelly Oubre NO 4+ threes and Austin Reaves NO 5+ threes each missed on 4.
- Live in-game legs (D16_LIVE_*): hit 74.6% vs ask 80.5% (n=134), -5.8pp, about 1.7 SE before game clustering, so weak evidence. These tickets also filled at only 6-24% of fair. Live 25-37 leg combos lost on both price and legs.
- Same-game clustering: LAL@MIN produced 39 of 133 ticket-leg misses (Reaves NO 5+ threes, NO 8+ rebounds, NO 35+ points; Lyles NO 4+ threes; Dosunmu NO 8+ rebounds), then GSW@IND 15 and CLE@ORL 11. This is the H24 pattern (one hot game sinks many tickets).
- By stat (ticket-weighted): assists 78.8% vs 90.5% ask (n=33, matches open prereg H25); threes 88.3% vs 89.9% (n=300); points/rebounds at ask; NHL 79.5% vs 84.4% (n=117, mostly live).
- Model gate (descriptive only, NOT the H23 score, which is due Dec 25): pregame unique legs with model_p >= ask hit 87.8% vs 89.2% ask (n=131); model_p < ask hit 93.9% vs 91.4% (n=181). On Dec 16 the model gate picked worse legs, the reverse of H23's premise. Difference is within noise.

## Why Dec 16 lost
1. Price, not picks: median fill/fair 0.628 on 20 tickets of 9-70 legs. With legs hitting at about ask, the expected value of a ticket is roughly its fill/fair ratio, so most tickets started about 35% down.
2. Leg count: with ~90% legs, a 60-leg ticket wins about 0.2% of the time even when every leg is fair; one cold game (LAL@MIN) kills every ticket that touches it.
3. Live legs underperformed ask and the live tickets filled at 6-24% of fair.

## Rules that would have avoided it (to test out of sample)
- No live in-game combos with 20+ legs (fill/fair 0.06-0.24 on all four). Prereg H27 tests whether live legs hit below ask.
- Cap reuse of a single leg across tickets on one slate (Toppin on 6 of the losing tickets) and cap misses-at-risk per game (H24, scoring on or after Jan 1 2027).
- Keep the 0.85 fill/fair requote floor as a hard gate; only R1/R2 and D16_LIVE_HI2 (9-20 legs) cleared or came close.
