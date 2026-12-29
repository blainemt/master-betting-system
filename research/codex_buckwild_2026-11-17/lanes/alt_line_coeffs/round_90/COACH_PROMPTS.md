# Coach review and questions — round 90

Round 89 documented the queue but delivered no new research capability. Drill: build a reusable college feature extractor that cannot see the target game, and do not mistake synthetic tests for evidence of profitability.

1. Do both YES and NO get evaluated? Yes, in the eventual registered score.
2. Are game totals and spreads separate targets? Yes.
3. Can same-day boxes leak? Exclude the entire target calendar date.
4. Is the prior box available before the decision? Require an explicit known-at timestamp.
5. Can late corrections leak? Require the version's own known-at timestamp.
6. Does a coach record predate tip? Enforce its observation timestamp.
7. Are missing coaches invented? No; return missing.
8. Is a neutral site misclassified? No home advantage is fabricated.
9. Can a duplicate game contaminate form? Reject conflicting duplicate team-game records.
10. Does fatigue count games or snapshots? Unique completed games only.
11. Are future games included in rolling history? Strict earlier dates only.
12. Does an opponent's defense include today's outcome? No.
13. Does an opponent have enough history? Return missing until five prior games.
14. Is a team streak comparable across teams? Express short minus longer prior average.
15. Does a streak average hide abrupt changes? Also provide a prior-only EWM3 feature.
16. Do unavailable facts become zero? No, preserve missing values.
17. Are prices known? No; this is feature engineering, not evidence of an edge.
18. Are the settled appearances a blind holdout? No; avoid closed samples.
19. Are a game's correlated rows independent? Future score must cluster by game.
20. Are multiple factors selected after results? No; Holm across prespecified factors and metrics.
21. Could coach-change reporting lag introduce leakage? Yes; use observation times, not inferred start dates.
22. Could same-day tournament games overlap? Yes; exclude same-day information entirely.
23. Could overtime inflate scoring streaks? Yes; record as a future blind spot.
24. Could non-Division-I opponents distort allowance? Yes; record as a future blind spot.
25. Could neutral-site travel change fatigue? Yes; record as a future blind spot.
26. Could roster turnover confound the coach proxy? Yes; record as a future blind spot.
27. Could stat corrections arrive after a purported historical timestamp? Yes; record as a future blind spot.

Question ladder: Why would fatigue matter? Less recovery may change scoring. What else? Schedule strength and rotation changes may explain it. What makes it wrong? A lagged feature that fails in a future fold, with game-cluster uncertainty and multiplicity correction. Why build coach sources? Rotation choices may matter. What else? Unobserved roster changes. What makes it wrong? Missing or post-tip coach observations, which must not be backfilled. Why examine opponent allowance? Defense may affect totals. What else? Pace and opponent quality confound it. What makes it wrong? No improvement in an independently registered walk-forward test.
