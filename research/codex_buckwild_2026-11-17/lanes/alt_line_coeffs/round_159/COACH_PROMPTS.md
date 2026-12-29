# Coaching drill — round 159

Round 158 hardened score and coaching revision handling, but it still inferred fatigue from result rows and produced no empirical comparison. A postponement or late correction can make that proxy wrong. Drill a separate as-of completed-schedule input; do not mistake the fixture for a winning bet.

1. Could a game be postponed rather than played?
2. What if a correction changes the game date?
3. What if it reassigns a team?
4. What if a correction arrives after the forecast?
5. What if the feed retracts the game?
6. What if two revisions have the same receipt time?
7. What if two identical revisions are replayed?
8. Could a scheduled game still be unfinished at the decision?
9. Is a final known before its actual end?
10. Do league-local dates differ from UTC dates?
11. What happens at the exact receipt timestamp?
12. Could a target game leak into its own history?
13. What if another team played but this team did not?
14. Could an absent game mean missing coverage rather than rest?
15. Does the requested history window begin before source coverage?
16. Is a source's coverage claim current at the decision?
17. Can a malformed timestamp become an assumed local time?
18. Are duplicate dates possible and how are they handled?
19. Does swapping teams swap the features?
20. Are input records mutated?
21. What does an authenticated source actually establish?
22. Are both the YES and NO spread forecasts unchanged by this plumbing?
23. Can a zero-game schedule be distinguished from an unavailable schedule?
24. Is the next empirical look allowed by both family and sample caps?

Question ladder: Why can fatigue be wrong? The results history is not the schedule. What else? Corrections and postponements have receipt times and can change identity or status. What falsifies the fix? A correction received after decision changes the output, or one received before decision fails to replace the old version. Test both boundaries and integrate the selected schedule into the existing spread adapter.

Five candidate blind spots, not claims of novelty: delayed final-status transmission; correction of both participants under a stable event ID; a league-local midnight crossing; source-coverage revisions; final status known but game end still in the future. These fixtures alone do not establish historical data provenance or a predictive edge.
