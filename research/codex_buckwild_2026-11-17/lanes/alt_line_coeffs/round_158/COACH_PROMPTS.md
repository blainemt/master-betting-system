# Coaching drill — round 158

Round 157 corrected player roster revision selection, but still produced no empirical coefficient. Its improvement does not protect the separate spread adapter. We need inputs that reflect what was knowable before tip, with corrections applied to both teams.

1. Can a corrected team score inflate the spread estimate? Why? Which version existed at decision? What would disprove the leak?
2. Can a row reassigned to another team leave its old value behind? Why? When was the reassignment received? Does filtering happen before version selection?
3. Can a tombstone remove a prior game? Why? When did it arrive? Does removal preserve the history requirement?
4. Can a future correction change an earlier forecast? Why? Is receipt time normalized? Does an exact cutoff work?
5. Can a coach correction move an assignment between opponents? Why? Is the assignment globally identified? Are both teams checked?
6. Could equal-time conflicting revisions choose a row arbitrarily? Why? Does order change the result? Does the code fail closed?
7. Can two active coaches overlap? Why? Are effective intervals half-open? Does ambiguity fail closed?
8. Could stale coverage look current? Why? Who asserts completeness? Is provenance independently authenticated?
9. Can a same-day game be counted as pregame history? Why? Is its end known? Are target and subsequent dates excluded?
10. Can the model include a target game's own score? Why? Are game IDs stable? Is the target excluded after versioning?
11. Does a missing opponent history silently manufacture confidence? Why? How many prior games are required? Does the wrapper preserve that check?
12. Can an unversioned coach override corrected data? Why? Is the old field retained? Does the wrapper reject or ignore it?
13. Does changing sides reverse the predicted event? Why? Is the line sign inverted? Do complementary probabilities agree?
14. Can a future player roster correction leak? Why? Is this a team spread? Is that feature relevant here?
15. Does an alternative threshold change the underlying features? Why? Is the event definition signed? Are impossible lines rejected?
16. Can timezone offsets shift a revision across the cutoff? Why? Are instants normalized? What happens at equality?
17. Can a duplicate feed change a forecast? Why? Are exact duplicate versions harmless? Are conflicts rejected?
18. Can a game ID correction move a result across the target boundary? Why? Is the latest row selected globally? Is exclusion applied afterward?
19. Does rejecting all untrusted data prove the source is complete? Why? Are missing records visible? What independent archive is needed?
20. Do fitted coefficients beat a real ask? Why? Are these historical probabilities priced? What independent prospective sample could decide?
21. Does a model improvement mean a profitable parlay? Why? Are fills and dependencies known? How would a paper test measure them?
22. Which result would change the model? Why? Is this engineering test empirical? What gate and ledger registration precede a scored look?

Selected drill: finish the separate NCAAB spread-input path using version-aware results and coach assignments, with synthetic cutoff and correction tests. Five candidate blind spots (novelty unverified): correction reassigning game ID across target boundary; tombstone causing history to fall below minimum; two-sided coach assignment reassignment; equivalent timezone cutoff values; a correct timestamp attached to an incomplete feed. No claim of priced edge.
