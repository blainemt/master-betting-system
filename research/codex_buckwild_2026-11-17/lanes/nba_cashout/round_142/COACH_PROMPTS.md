# Coach as Blaine — round 142

Round 141's clock fixture found a plausible timing risk, but it did not solve the bigger problem: no validated scorer exists for the already-frozen survivor test. R140's saved frame has no bids, and R138–R140 all have future, unscheduled decision slots. Do not open another economic cohort while those are unscored. Drill a strict, offline scorer with invented data, then report the open protocols honestly.

1. If the sell bid is rich, does selling win after fees? If poor, does holding win?
2. Is a YES bid really sized, or are we mistaking an empty book for zero?
3. Is a selected NO ask the complement of a sized YES bid, with the same size?
4. Are fee signs correct on both sale and purchase?
5. Does a cent against both sides erase an apparent spread?
6. Is entry a sunk cost in sell-minus-hold but necessary for ROI?
7. Is an unresolved leg truly unresolved when it is just missing?
8. Is the selected side YES when the underlying settled NO and selection was NO?
9. Is a push, scalar, void or ambiguous exchange status mistakenly treated as a win?
10. Is a final lost leg incorrectly counted as an eligible survivor?
11. Could settlement happen between two frame reads?
12. What if metadata is stale despite a local receipt timestamp?
13. Could a displayed size disappear before any order reaches it?
14. Are fractional sizes sufficient for the full paper contract?
15. Does a positive discrepancy survive actual distinct contract settlement rules?
16. Does a game recur in multiple tickets, shrinking effective sample size?
17. Do transitive overlaps merge otherwise separate-looking game clusters?
18. Could a single date dominate the confidence interval?
19. Are we silently fitting k after seeing outcomes?
20. Does a missing window become a fake zero or a fabricated losing sale?
21. Does an unscheduled collector actually run at its appointed slot?
22. Are the end states known only after the predeclared full-finality gate?
23. Can rounding make a small proxy profit turn negative?
24. Does a correlation estimate use information available before the decision?
25. Will a one-game or one-cluster observation be incorrectly presented as a CI?
26. Could surviving combo selection cause conditional selection bias?
27. Can we score both signs without claiming either is a proven edge?
28. Can model vs ask calibration be computed without a frozen model forecast?
29. Does a 750x payout require 0.133333% joint success before fees?
30. Does every exclusion report its reason instead of changing the cohort?

Five additional candidate blind spots, novelty relative to the entire repository unverified: asynchronous finality across a single frame; sub-contract depth rounded up; complement conversion carrying the wrong level size; transitive overlap collapsing apparent independent games; and use of an entry price as a cost in a paired exit comparison. Their economic directions are untested.

Three-level drill: Why prepare a scorer? Future sale and hold must be compared on identical contracts. Why could arithmetic alone fail? Ambiguous side/finality/size can create fake eligible survivors. What falsifies this concern? A deterministic synthetic suite correctly rejects each defective record and reproduces hand-computed valid cases; this tests implementation, not actual exchange semantics or a betting edge. Additional drill: Why cluster by games? Repeated games link ticket outcomes. Why direct pairwise grouping is inadequate? Overlap can be transitive. What would make this wrong? A fixture A–B–C with shared games should form one component even though A and C share no game. Round 141's timing prompt yielded a useful fixture but no economic test; this round avoids calling another synthetic pass evidence of profitable cash-out.
