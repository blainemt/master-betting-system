# Coach as Blaine — round 133

Round 132 traced the missing adjustment to a contaminated opponent window, but stopped one step short: it didn't identify which source failures propagated to targets. That's a coverage diagnosis, not an accuracy gain. Drill attribution before attempting any repair; do not confuse an exclusion with a profitable signal.

1. Which raw source failures actually reach the target? Carry their identities through the opponent window.
2. Are gaps missing period records, missing boxes, scoring conflicts, identity conflicts, or something else? Classify the originating marker, allowing overlap.
3. Could the ordering or date of a bad marker be wrong? Yes; reproduce the prior replay and state the limits.
4. How many target games inherit each category? Count targets once per category, allowing multi-cause overlap.
5. Can scoring gaps dominate, or can absence dominate? Test both directions.
6. Are 2024–25 and 2025–26 different? Show both and the pooled comparison.
7. Can one bad game contaminate many later games? Show the source-to-target amplification distribution without claiming independence.
8. Does date clustering matter? Cluster the uncertainty by game date and check a game bootstrap too.
9. Can the union miss an entire game? Yes; coverage is conditional on the available feeds.
10. Does final-score mismatch prove which feed is wrong? No, an independent time-stamped source is needed.
11. Can a source be correct today but unavailable pregame historically? Yes; timestamps and revisions must be established.
12. Is a backfilled box valid for a historical forecast? Only with evidence that version existed by the forecast time.
13. What if a mismatch is overtime-related? Preserve the exact previous overtime gate.
14. Could missingness select extreme totals? Either direction; do not claim this without a new preregistered test.
15. Could travel amplify pace changes? Either sign; separately preregister real travel features.
16. Could lineup shocks change either team total? Yes; timestamp before forecast.
17. Can market alt-rung prices reveal an edge? Only with native, side-specific asks, depth and settlements.
18. Can YES price establish executable NO price? No.
19. Does a displayed quote guarantee a fill? No.
20. Is the model forecast truly pre-quote? Require independent custody, not reconstruction.
21. Can sportsbook consensus be used as the economic target? No; native Kalshi prices are needed.
22. Does a lower log loss establish after-fee ROI? No; measure both.
23. Does a correlated parlay have the product of leg probabilities? Not necessarily.
24. Does one 1000x hit prove edge? No; require many calibrated, priced prospective tickets.
25. Can a 99% claim survive a 50-cent ask without proof? No; treat it as a hypothesis.
26. Can a sealed season be used to debug a gap? No; keep it closed.
27. Do multiplicity corrections erase previous adaptive research? No; disclose local versus global uncertainty.
28. Can this drill fix the model? It can identify a repair priority; it cannot justify promotion.
29. Is old round 132 coaching useful? It isolated contamination but did not prove root cause or improve a forecast.
30. What falsifies the claim that scoring mismatches are the main propagated cause? An equal or larger target share inherited from absent-source markers.

## Three-level question ladder and selected test
Why is adjusted coverage low? A prior opponent window contains a gap. Why is there a gap? A source record is absent, fails identity/score checks, or fails another gate. Why does that matter? One marker can exclude many later targets through nested windows. What could make that wrong? Revisions, omitted games, or inaccurate date/team mapping. Replay the exact history, track raw marker causes, compare paired target shares in exposed validation, and leave all repair decisions unpromoted.
