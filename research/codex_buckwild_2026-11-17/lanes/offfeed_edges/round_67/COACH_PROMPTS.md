# Coach's questions — round 67

Round 66's direct free-throw drill was a proper step away from points, but its estimates were tiny and its 2025–26 data had already been exposed. Neither an executable quote nor an independent crew timestamp was established. Round 58's NHL baseline overpredicted while its source showed a large multi-year shot decline. We cannot build a dependable scorer feature on possibly incomplete event counts. Drill the input before the model.

1. Why did away shots decline? What else could mimic it? Would official box scores disagree?
2. Does the apparent decline reflect a true league change, sampling, or a source bug? Which games disagree?
3. Are missed-event errors directional or random? Could missing shootouts explain them? Which periods are counted?
4. Are the original game IDs correct? Does the official season and team identity match? Reject mismatches.
5. Does the bug differ by season? Could an archive format change explain that? Test the newest completed season too.
6. Can NHL records be checked independently? Which endpoint reports final team shots? Retain receipt hashes.
7. Are we sampling evenly over the calendar? Could opening-week-only games bias the diagnosis? Freeze the algorithm.
8. What if the official endpoint fails? Are failures correlated with game date? Show missing games without replacements.
9. Does a precise game time precede the outcome? Is the reference official final? Reject non-final responses.
10. Is a zero difference proof of correctness? What could small samples miss? Report confidence intervals and limitations.
11. Are player shots the real goal? Could team totals conceal player attribution errors? Plan player-level checks separately.
12. Does a scorer bias persist at a physical rink? Could a franchise relocate? Verify actual venue before future fitting.
13. Can lineup and playing time be known pregame? What about scratches? Demand prospective roster custody.
14. Are shadow forecasts frozen before prices? Could model or ask be revised? Preserve timestamps and hashes.
15. Is a quote actually executable? Is its displayed side and size present? Do not infer fills from a midpoint.
16. Do fees wipe out a small edge? What happens at one cent worse? Calculate only when valid prices exist.
17. Are repeated ladder rungs independent? Why not? Cluster by game and avoid multiplying apparent sample size.
18. Are results already exposed? Can this be called blind? No; explicitly label the replay developmental.
19. How many tests were run? Did we select the best outcome? Correct the full prespecified family.
20. Can news lag help? Was the goalie confirmation first public? Require independent publication and quote timing.
21. Can officials affect FT opportunities in both directions? Is the prior effect smaller than role error? Do not retune exposed results.
22. Are weather forecasts truly pregame? Could roof or stadium bowl negate the station wind? Keep original frozen gates.
23. Can a 750x ticket have positive EV after haircut and dependence? Where are the actual fill and joint calibration? Unknown until captured.
24. What new factors might conventional feeds miss? Check official scorer corrections, feed-latency changes, scorer staffing shifts, arena renovations, and empty-net shot attribution.
25. How can the next coach reproduce the result? Save exact selection, immutable hashes, exclusions, code and missing coverage.

**Selected drill and ladder:** source shots appear to fall → the rink model may learn a data artifact → compare archived away counts against final official NHL game records in a fixed date-spread sample → test signed errors both ways per season and quantify failures. A clean audit still does not establish an edge; its purpose is to decide whether those historical counts deserve further modeling. No historical 2026–27 games are opened. New factors and claim are handed off locally because shared catalog/playbook writes are outside this round's allowed scope.
