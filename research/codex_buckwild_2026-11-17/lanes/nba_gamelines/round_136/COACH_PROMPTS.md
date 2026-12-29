# Coach as Blaine — round 136

Round 135 proved two boxes pass today's strict checks. It did not prove the missing history existed before the forecasts, fix a model, or test a priced edge. The 32 questions below are coaching prompts, not assertions of fact. Earlier prompts led to useful timestamp and identity checks, but not independent validation or a working full-universe watch; drill the identity bottleneck and refuse to relax ambiguous player rows.

1. Can a provider's abbreviation stop a correct game mapping? Or can normalizing it merge two teams? Require exact two-team and home/away matching.
2. Could a matchup be on the wrong local date? UTC is not arena time; use the saved venue zone.
3. Does final status in one response agree with the other? Reject conflicts.
4. Is the same event returned twice? Reject nonunique identity.
5. Can GS and GSW mean the same franchise here? Check only the fixed alias, not fuzzy names.
6. Is a SAN/SAS alias safe across the fixed NBA games? Require exact opposing team too.
7. Can an apparently absent box be a naming error? Recovery now is not historical recovery.
8. Can a minutes dash be a DNP? Don't guess when the explicit DNP flag is absent.
9. Could a DNP have nonzero stats? Reject it.
10. Could rounding explain a one-minute team difference? Retain the fixed tolerance, do not widen it after results.
11. Do the points add up? Require both source team scores and both player sums.
12. Does overtime affect a 240-minute check? Require 25 extra team minutes per period.
13. Can a score conflict be a correction? Record agreements without selecting a winner by convenience.
14. Is a current answer evidence of a pregame source? No; look for immutable dated snapshots.
15. Could two sources share the same upstream feed? Treat lineage as unknown.
16. Does fixing a source automatically improve log loss? No, forward predictive evaluation is required.
17. Why does one bad historical game contaminate many later games? Rolling opponent histories reuse it.
18. Could aggressive gap removal bias the sample toward normal schedules? Measure coverage separately.
19. Should a YES forecast imply a NO probability? Only under identical binary settlement rules.
20. Can a mid price be traded? No, native side-specific ask and size are needed.
21. Are displayed asks guaranteed fills? No; time, depth, latency and queue are uncertain.
22. Does a forecast file committed after a quote count as prequote? No; custody must precede quote capture.
23. Can git timestamps prove trusted external time? No; they are locally editable.
24. Can 99% vs 50% be claimed from today's box consistency? No, it needs executable forward evidence.
25. Can 750x-1000x be valued by multiplying correlated legs? Not without a validated joint model and maker price.
26. Is a short data set enough to demonstrate a rare parlay hit rate? No; uncertainty dominates.
27. Can positive gross return survive fees and one cent of slippage? Both must be measured.
28. Are low-sized ask observations usefully sized for a paper stake? Require volume matched to the hypothetical size.
29. Does a non-null settle status guarantee correct contract rules? No; verify the exact contract and version.
30. Does inspecting an exposed validation season create a fresh test? No; label it development.
31. Can the sealed season be used to tune mapping? No; leave it unopened and use a separate future cohort.
32. What does a null prove? It can bound only the registered, eligible source slice, not every possible model.

## Three-level question ladders and selected drills

**Identity:** Why did round 135 fail mapping? Strict aliases may miss a provider abbreviation. What else? Exact date, home/away, final status or provider absence may fail too. What would make this wrong? A normalized alias could match a different event or duplicate; require unique full identity and preserve rejection. Test only the predeclared GS/GSW alias on the fixed nine old origins, without rewriting sources or changing the ambiguous-minute rule.

**Repair:** Why recover more boxes? They might reduce propagation of missing histories. What else? Recovery today may reflect later revisions or shared upstream errors. What would make this wrong? No immutable preforecast bytes; then no historical repair or promotion even if all boxes pass.

**Economics:** Why care about model versus asks? A fair model alone cannot pay the spread and fees. What else? Same-game dependence and maker haircut dominate long tickets. What would make this wrong? Missing independent forecast custody, depth, exact settlement or actual maker price; report the economic test unrun and the EV gap unknown.

## Five new lane-local blind spots, hypotheses only

- Provider team-code aliases may change by season while roster IDs remain stable; exact game identity may still fail despite a correct final box.
- A displayed dash might represent unavailable player statistics rather than a zero-minute DNP; changing the parser can create false complete boxes.
- A team's points may reconcile despite offsetting player-stat errors, so matching the total cannot establish possession inputs.
- An arena-local event date can change under a postponed game without a new ticker identity; date matching may either reject a correct update or join the wrong contest.
- A continuous fee formula may understate actual fee rounding for small hypothetical sizes; it cannot establish real execution or fill economics.
