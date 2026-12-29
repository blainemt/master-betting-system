# Coach as Blaine — round 128

Round 127 tested 28 useful questions about penalty, chronology, eligibility and economics. It established a penalty-robust appearance lead, but did not isolate its causal mechanism or show it can price a settleable prop. The points and minutes block did not survive both penalties. We need a sharper drill: does modeling availability separately help a performance forecast at all? Do not confuse a zero in a box score with a venue loss.

1. Why is appearance the robust signal while points are not?
2. Can a two-stage appearance × conditional-performance model help?
3. Could its errors compound and make it worse?
4. Does it work for points and minutes separately?
5. Does the same sign persist in each evaluated season?
6. Is the direct model equally regularized on the same inputs?
7. Did training include only information known before the game?
8. What if players were traded after their prior box?
9. Are nonappearances actually voids, fair-price settlements, or losses?
10. Would conditioning on market listing create selection bias?
11. Can different threshold contracts have different eligibility rules?
12. Does the baseline already encode availability history?
13. Is a tiny loss gain meaningful against ask plus fees?
14. Can calibration improve while log loss worsens?
15. Would recurring teams and players undermine date-cluster uncertainty?
16. What happens under a one-cent adverse ask?
17. Are asks simultaneous, sized, and pregame?
18. Do the true 2026–27 and sealed pools remain unopened?
19. How many prior tests have already searched these seasons?
20. Can we honestly compute cumulative BH without all prior p values?
21. Does a model probability refer to a settlement event or a box-stat event?
22. Could a DNP cause correlated voids in a combo?
23. Where is the actual maker payout, and can it be reproduced?
24. Could fill haircut erase an apparently profitable 1000x paper ticket?
25. What do books have incentive to learn rapidly?
26. Where do settlement rules and thin depth constrain automation?
27. Have earlier F predictions acquired eligible nonsealed data?
28. What single fresh forward observation would help distinguish these explanations?

Ladder 1: Why split appearance and performance? They are distinct events. Why might this improve a forecast? Their feature-response relationships may differ. What would make that false? The product model worsens or has uncertain held-back log-loss gain compared with an equally specified direct forecast. Test fixed 30+ minute and 20+ point endpoints on already-exposed earlier seasons, with separate 2024–25 and 2025–26 reporting.

Ladder 2: Why care about DNP? Some markets void or use scalar settlement. Why does it matter? Unconditional zero-stat chance can differ from conditional-on-action win probability. What falsifies a market claim? No authenticated rules, listed universe, prequote forecast, sized ask and final settlement; then report economic value unknown.

Ladder 3: Why measure both signs? Multiplicative errors may offset or compound. Why does the comparison need correction? Two correlated endpoints are selected in a heavily searched history. What falsifies a development lead? A negative seasonal gain, nonpositive date-cluster lower bound, or failure of the fixed BY family gate. A lead still cannot justify promotion.

Five local proposals: conditioning-bias due to listing suppression; appearance-performance decomposition; partial-void same-game covariance; active-but-no-play settlement mismatch; roster-trade timing versus market withdrawal. Novelty against the full archive is not asserted.
