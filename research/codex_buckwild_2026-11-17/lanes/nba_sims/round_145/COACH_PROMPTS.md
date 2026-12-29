# Coach as Blaine — round 145

R144 asked whether payout fields could disagree and exposed a synthetic parsing weakness. That was a useful guard drill, not an NBA edge, a real venue defect, or a scored cohort. Its weakest point: checking the payout classifier still leaves the score calculations themselves unchallenged. Drill exactly what the R140 grader calls its blend; keep all three pending cohorts sealed.

1. Is each reported blend actually blending the intended forecast, or the baseline?
2. Can a copied baseline forecast make an improvement look like a failure, or a failure look like improvement?
3. Does the grader use the same probability key for both midpoint and ask blends?
4. Is a validation-fitted weight descriptive rather than an OOS result?
5. Can a one-game fitted weight be driven by all players sharing a game?
6. How does a one-cent price stress change both fee and selection economics?
7. Are screening decisions fixed before settlement rather than reselected afterward?
8. Can a NO payout be represented correctly by the YES settlement complement?
9. Could a nonbinary payout be falsely treated as a binary loss or win?
10. Are venue payout fields both present, finite, and mutually consistent?
11. Does the physical game identifier match the stored player contract?
12. Can a completed event be canceled, postponed, or abandoned?
13. Did we retrieve all candidate books required by the selection rule?
14. Could listing and book timestamps disagree about displayed size?
15. How much of a model-market gap is stale projected minutes versus signal?
16. Could an absent teammate raise usage or cause a rotation that lowers it?
17. Does an asymmetric minutes shock improve or worsen calibration?
18. Can a floor miss through foul trouble, an early blowout, or a late scratch?
19. Could opponent scheme reverse the impact of a starter's return?
20. Is the 100,000-draw sampling error small relative to model misspecification?
21. Can the shared pace factor miss negative same-team usage competition?
22. Are alternate rungs consistent with exact contract settlement conditions?
23. Are game-cluster intervals actually estimable with one or three games?
24. Can both planned Brier directions be tested without peeking at a sealed slate?
25. Is the market's YES ask a price rather than a calibrated probability?
26. Are displayed sizes executable at decision time after any latency?
27. Could a maker haircut erase every apparent edge on a 750x construction?
28. Can a 750x probability estimate survive correlated misses and invalid legs?
29. Are the 137/138/140 examples overlapping rather than independent observations?
30. Does the lane have capacity to open a new economic preregistration today?
31. What result would disprove an apparent scorer defect?
32. How can a future scorer retain original receipts and exact frozen cohorts?

Drill A: Why inspect blend keys? A mislabeled diagnostic can attribute the baseline's result to the downside model. What else? Both ask and midpoint comparisons may share the mistake, and whichever model is favored can change by outcome. What falsifies it? Extract the actual expressions and run synthetic examples in which both models are identical and deliberately different, against an independent reference. No actual settlement is needed or allowed.

Drill B: Why not just run the original graders? They access target results and write into frozen directories. What else? Clock, normal finality, exact terms, payout ambiguity and completeness each require separate gates. What would permit scoring? Dec 2 at 10 AM PT or later, every game and market final, and authenticated independent identity, rules and settlement evidence.

Drill C: Why not start another candidate? Three frozen unscored cohorts exceed the two-cohort lane cap. What else? Formally reporting WAITING is not a grade or retirement. What changes the answer? An existing cohort is scored or explicitly retired under the manager's rule, and the remaining count is below the cap.

Five speculative blind spots, not claimed novel across the archive: baseline probability accidentally reported as treatment; a treatment-vs-ask weight mislabeled when the comparison is fitted against midpoint; same-grid optimizer tie selection concealing multiple equally good weights; top-coded probability clipping changing an extreme-tail optimum; and diagnostic sample filtering differing across comparator scores. These are scorer design hypotheses, not observed venue or market outcomes.
