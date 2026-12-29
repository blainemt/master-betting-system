# Coach as Blaine — round 148

Round 147 closed a missed capture calendar but did not score the actual cash-out question. Its best contribution was distinguishing absent receipts from empty books; its weakness was leaving the next evidence just as easy to misclassify. Drill a fail-closed receipt gate for the existing timed studies, without opening yet another cohort. The earlier prompts produced a bounded audit, not an economic improvement.

1. What did the exchange actually display, and when?
2. Could the combo YES bid be missing rather than zero?
3. Is every constituent quoted on the selected side?
4. Does a NO-side ask come from the YES bid at matching size?
5. Is displayed depth at least one contract?
6. Could the bid disappear before an order reaches it?
7. What does local clock evidence prove, and what doesn't it prove?
8. Were all expected request identities captured exactly once?
9. Does a body hash mismatch invalidate the whole comparison?
10. Does a missing response or non-200 status count as absence, rather than an empty book?
11. Can a response that ended before it began be trusted?
12. Did the initial dispatch start in the original ten-second window?
13. Does each candidate frame itself fit the original time budget?
14. Did a leg actually settle on its selected side before the decision?
15. Was at least one selected leg still unresolved?
16. Did any losing, voided, or ambiguous leg invalidate the survivor?
17. Is the combo itself still open and unresolved at the decision?
18. Do the instruments settle compatibly after voids and refunds?
19. Are the later combo outcome and decision-time snapshot independent evidence?
20. What do game-connected clusters do to uncertainty?
21. Do fees and a one-cent worse sale change the answer?
22. Does the same entry cost cancel in a sell-versus-hold comparison?
23. Did we preissue a conditional joint before quoting a threshold?
24. Did we count all planned tests when applying BH/BY?
25. Where is the independent, post-discovery validation?
26. Does a missed slot remain missing rather than get backfilled?
27. Can a wide or skewed sample differ systematically by market type?
28. Can a schedule change turn a presumed survivor into an ineligible frame?

Five blind spots: fractional depth units, response interval order, duplicate identity hidden by a dictionary, process start versus first request start, and different finality semantics between constituent and combo. These are hypotheses about failure modes, not measured market effects.

Question ladder: Why might a quoted premium look actionable? Because a candidate bid appears above the held contract's fair value. Why might that comparison be false? The selected-side, timestamp, size, or result may be mismatched. What would falsify its evidentiary basis? A single missing, duplicated, corrupt, late, or contradictory receipt; test those cases before any economic calculation. Why still no sell recommendation after clean receipts? A bid is not a fill and a conditional joint must be independently forecast and checked against terminal settlement.

Chosen drill: implement and test a fail-closed *receipt-integrity* screen against synthetic fixtures, then formally report existing R138–140 statuses. This is preparation for their original future measurements, not a new cohort, estimate, model, or economic score.
