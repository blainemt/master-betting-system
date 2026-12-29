# Coach as Blaine — round 77

Round 76 correctly rejected two recent-shot adjustments, but it still depended on sampled appearances and hindsight about who played. It did not test a real ask or establish that a quote could be filled. Its most useful improvement was exposing that weakness; another minor tweak to sampled recent shots will not fix it.

1. Who actually plays, and when was that roster known?
2. Are our players' recent games complete, or merely sampled?
3. Does the opponent suppress shots, or is that already in the player's historical rate?
4. What if the opponent effect runs in the opposite direction?
5. Can old team names or relocations make a fake opponent effect?
6. Are shots allowed inflated by the rink's scorer rather than the opponent?
7. Is a prior based on both home and away games more stable than just home games?
8. Does the team's goaltender affect saves but not shots attempted?
9. What happens when the expected goalie is replaced late?
10. Can the first public confirmation time be authenticated separately from our scrape?
11. Is the ask timestamp simultaneous with the decision?
12. Was there enough displayed size on the exact side?
13. Did the market move before the news was public?
14. Do same-game shots move together because of pace or game script?
15. Could venue shot classification and opponent defensive style interact?
16. Does a trailing team increase shot volume while limiting the other team?
17. Do line changes or matchups alter a player's role?
18. Do back-to-back games influence defensive shot suppression?
19. Is travel delay a confounder for the estimated opponent effect?
20. Does a rink's missed-shot versus saved-shot coding change the prop distribution?
21. What does the +1 cent price stress do after fees?
22. Which thresholds and directions were tested, and what is the full test count?
23. Does one game contain many correlated players and props?
24. Can this be evaluated with a roster and probability fixed before the game?
25. Is a 750x offer actually fillable at 750x, and what is its true joint chance?

Five additional blind spots for the lane, to be verified, not asserted: delayed correction of a goalie's credited save after a shot is reclassified; timekeeper clock adjustments during a penalty; arena-specific handling of shots deflected out of play; neutral-site scorer assignment; late backup-goalie illness announcements that are reported by a team before a scraped lineup page updates.

## Question ladder and decision

- Why does recent sampled shot volume fail? Because an individual player's shot count is noisy and misses matchup context. Why might opponent context help? Some teams allow fewer shots per game. What makes this wrong? Sampled opponent histories, a team's changing roster, arena labeling, player selection and score effects can make the relationship spurious. Test the fixed opponent-rate adjustment in both directions, using only earlier dates, against the same player-only forecast.
- Why is a goalie feed not enough? A scrape receipt is not necessarily the first public report. Why does that matter? A quote after earlier public news is not a pre-news price. What would falsify a proposed lead? An independently timestamped earlier announcement or unavailable exact contract/depth. Keep this as a prospective collection requirement, not a claimed CLV.
- Why does the scoring index not establish a bet? Rink tendencies may reflect styles and the market may already know them. What else? Futures and same-game observations are dependent, and paper asks may be stale. What would make it credible? A frozen pregame roster and forecast, independently time-matched native depth, settled outcomes and a fresh prospective gate.
