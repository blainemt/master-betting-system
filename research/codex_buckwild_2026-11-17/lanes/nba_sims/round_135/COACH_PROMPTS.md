# Coach yourself: round 135

Round 134 tested a small rank adjustment on nine exposed validation games. It did not improve reconstruction and cannot say anything about a betting edge. Its useful lesson is to stop fitting minor clock corrections on 18 selected games and attack a basketball mechanism with a larger pregame-only historical replay, while retaining the clock caveat.

1. What usage is vacated by a teammate who disappeared from the previous box? Estimate before the next game.
2. Could a missing box reflect an injury, trade, rest, or collection failure? Yes; call it a proxy and do not infer an injury.
3. Why might the focal player benefit? Shots might be redistributed to him.
4. What else can happen? Replacement players or strategy absorb shots instead.
5. What would make that story wrong? No improvement in future-game log loss across both seasons.
6. Can the focal player himself be absent? Yes; model synthetic appearance separately.
7. Can elevated workload increase injury or rest? Yes, the effect can go either way.
8. Is the last game a reliable availability report? No; no timestamped inactive status is authenticated.
9. Could the player have returned before tip? Yes; this proxy may be stale.
10. Can bench changes masquerade as star scratches? Yes; use shot-weighted rather than player-count proxy.
11. Is the clock encoded the same in every season? No; floor early minutes and parse later minute.seconds.
12. What if a truncated box omits low-minute teammates? Then the feature may measure feed loss, not redistribution.
13. Are all historical dates already seen? Yes; chronological replay is development, not independent certification.
14. Are current-season games sealed? Yes; never inspect them.
15. Should missing focal boxes be treated as real contract losses? No; synthetic outcomes only.
16. Does a game selection filter see the future? Completed-box quality filtering is postgame and limits applicability.
17. Do players and teams repeat? Yes; cluster by game and also show date sensitivity; neither covers every dependence.
18. Can a fitted interaction look good by chance? Yes; control the fixed test family and demand both years improve.
19. Are Kalshi prices authenticated for these events? Not in this historical replay; no economic inference.
20. Does a model-to-model improvement prove positive ROI? No; prospective exact-side sized asks and fees are necessary.
21. Can we simulate after fitting? Only if the simulation actually adds useful evidence; analytic probabilities suffice here.
22. How does +1 cent alter a true trade? Recompute the fee on the stressed ask, when authenticated prices exist.
23. What does 1000x require? Greater than 0.1% joint win probability before fees at the actual payout.
24. Can a guessed dependence prove a long-ticket edge? No; test real joint outcomes and maker payout separately.
25. Can we claim 99% versus 50% from a missing box? Absolutely not.
26. What should the next coach drill? Timestamped lineup news, complete rosters, and prospectively frozen forecasts.

Question ladder: Why would a prior-box disappearance matter? Its previous shot attempts are an opportunity proxy. What else drives the same proxy? Feed gaps, trades and returnees. What would falsify the model idea? A fixed shot-weight feature that fails two-sided historical future-date log-loss gates in both seasons. Even success cannot authenticate lineup status or economic edge.

Selected: a shot-weighted absent-teammate proxy for conditional player 20+ scoring and synthetic appearance; compare it to a fixed pregame baseline. Five additional blind spots: post-injury minutes caps, same-position replacement overlap, team shot-clock violations, scorer-table assists changes, and roster travel-day signing timing. They are untested, not observed effects.
