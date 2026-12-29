# Coach as Blaine — round 131

Round 130's prompts led to a correctly falsified venue model, not a market edge; the source and season caveats were honest. Weakness: four more synthetic predictions did not fix native quote, settlement and execution custody. Drill the path from source to a fair, reproducible test before scaling combinations.

1. Where is the actual side-specific native ask and size?
2. Did we have every raw book payload before the decision?
3. What if the gap means the player was injured?
4. Could it reverse for unders as well as overs?
5. Do identities, periods, overtime, void and push rules actually match?
6. Is the opening line an opening observation or a late backfill?
7. Can the same game appear in more than one split?
8. What if the clock is wrong by more than the apparent gap?
9. Does the ladder threshold have an off-by-one error?
10. Is an ask stale because its size disappeared?
11. Does a quote imply a fill? No: how can that be verified?
12. How does one cent and fee rounding change the result?
13. Are our consensus books operationally independent?
14. Does adding correlated legs improve the joint or just concentrate failure?
15. Is the joint calibrated at one in a thousand?
16. Does the maker haircut erase apparent value?
17. Are there valid historical native markets outside the sealed season?
18. Are historical prices event-time snapshots or late-arriving candles?
19. Can game-line alternatives beat the market in either tail?
20. Does travel, lineup availability or blowout alter either direction?
21. Is the test family counted before filtering by outcome?
22. Does a bootstrap resample physical games rather than individual legs?
23. Are all earlier historical validations already exposed?
24. What would falsify the source-provenance claim itself?
25. Can raw captured depth be tied to an independently timestamped body hash?
26. Does the final settlement correspond to precisely the observed rule version?

Selected drill: quantify available older archive event/market metadata without reading protected rows, and implement a deterministic source receipt and matching gate before scanning. Both positive and negative ROI remain hypotheses, not findings. The unfinished historical exercise is explicitly not a market comparison.

Question ladder: Why might a 10-point book gap appear? A different event, stale quote, or true lag. Why might the purported lag be fake? Provider event time may precede actual ingestion. What else? Clock uncertainty or a dependency body from a later fetch. What would make the mechanism wrong? A receipt-verified same-event, same-rule side with positive depth and independently observed timely books shows no repeatable fee-adjusted ROI in either direction. Test a frozen as-of admission gate, then only after it passes run a separately frozen discovery/validation and prospective holdout.

Five additional proposed factors, not claimed novel: source clock uncertainty, dependency receipt spread, price-depth change asymmetry, lineup-report revision age, and venue-rule version divergence. All are speculative until timestamped sources establish them.
