# Coach as Blaine — round 144

Round 143 spotted a duplicate-date custody hole and tested a name scanner, but it collected no new prices and scored no outcomes. That is useful defense, not an edge. R140 cannot be continued on Dec 2 until that PT date, and its first slate cannot be graded until 4 a.m. PT Dec 2 and all selected contracts are terminal. Drill whether the existing saved prices and full candidate universe actually match the pregame receipts, so a future grader does not build on a corrupted cohort.

1. Could a compressed response hash pass while its saved cohort price is wrong?
2. Could the eligible-universe count omit a match without the arithmetic verifier noticing?
3. What if schedule aliases map two NBA teams to one event?
4. What if two distinct games share a team-set on the same date?
5. Could duplicate tickers be silently overwritten?
6. Could first and second listing prices come from different contracts?
7. Could a listing page be missing without a visible error?
8. Does schedule tip precede the local completion time after an update?
9. Can zero or fractional visible depth pass a valid-book check?
10. Can the reported complement be inconsistent with the YES bid?
11. Does a width tie conceal a movement between samples?
12. Could injury news change depth while price stays constant, in either direction?
13. Does the source timestamp lag local capture enough to erase a purported gap?
14. Could a stale opposite-side book masquerade as an informed tightening?
15. Could late coach rotation news move the favorite or underdog first?
16. Could time-zone travel increase or decrease repricing speed?
17. Could an early tip change liquidity relative to an evening game?
18. Do Cup incentives change expected minutes in either direction?
19. Does +1 cent destroy a selected signal after both fee proxies are recomputed?
20. Are all same-game sides clustered rather than called independent?
21. Can a +2pp scenario be mistaken for a calibrated probability?
22. What happens if a game postpones or one opposing market voids?
23. How could official rules invalidate an apparently equivalent pair?
24. Can a future duplicated date overweight a single slate?
25. Does the maker's actual combo payout erase any apparent leg edge?
26. Where are 750x and 1000x joint probabilities and real maker fills? Unknown until independently measured.
27. How many existing cohorts have been scored before opening the next one?
28. What observations would disprove a positive and a negative width effect?

Five candidate blind spots: a cohort row pointing to a different source market despite valid response hashes; duplicate tickers inside a single event; schedule team-set collisions; inconsistent snapshot request ordering; and stale contract status at arrival. These are ideas, not asserted new features or validated effects. The explicit lane-only write boundary excludes modifying the shared feature universe.

Three-level drill: Why might a grader look correct but score the wrong prices? The arithmetic verifier trusts the already-derived cohort fields. Why does that matter? A saved response can hash correctly while cohort extraction matches the wrong ticker or drops an eligible game. What would falsify this concern for this one receipt? Independently enumerate the priced pre-tip universe from both original raw event-list responses and schedule, check ticker identities, source fields, eligibility and clock envelopes, then compare exact retained records to the frozen cohort; report any mismatch and limits without reading outcomes. This only checks extraction, not whether the prices were live or the model wins.
