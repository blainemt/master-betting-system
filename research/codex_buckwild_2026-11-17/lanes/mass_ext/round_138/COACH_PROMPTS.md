# Coach yourself: stop making empty cohorts

Round 137 had a sound freeze but selected no games because spreads were not listed. Its prompts improved custody, not predictive accuracy or economics. Drill the listed game-winner market now; do not treat a market consistency signal as a calibrated model.

1. Why can two descriptions of the same winner differ in price? Could one side have weak liquidity? What proves the contracts settle identically?
2. Why could the YES ask be cheaper than the opponent's NO ask? Could taxes or rounding erase it? Is displayed size actually executable?
3. Why could the opposite direction hold? Could selection create an apparent edge? Are both directions fixed before capture?
4. Why might an opponent midpoint predict a side? Could its spread make the midpoint poor? Can it beat the actual ask on forward log loss?
5. Why use native asks? Could a sportsbook line be stale or differently settled? Does a midpoint prove a fill? No.
6. Why require a pregame clock? Could a delayed start misclassify a game? What if the ESPN match is ambiguous? Exclude it.
7. Why require a unique team match? Could team aliases collide? Could neutral-site abbreviations collide? Exclude ambiguous cases.
8. Why capture size? Could it vanish before a fill? What if venue update time is missing? Flag unverified freshness.
9. Why calculate fees twice? Could one-contract rounding matter? What happens with +1 cent stress?
10. Why not call two equivalent markets arbitrage? Could void or settlement rules differ? Where is contract-level evidence?
11. Why separate discovery and validation? Could earlier researchers have seen these prices? Can any date be called globally blind?
12. Why a game cluster? Could two team sides share the same outcome? What happens with one day's macro shock?
13. Why control BY as well as BH? Could correlated overlapping cells inflate discoveries? What is the full eligible count?
14. Why count only actual tests? Does a frozen future hypothesis create a p-value? How should the inherited 11,400 be interpreted?
15. Why require a later prospective test? Could a winner just be random? Could selection among many rounds inflate it?
16. Why measure log loss? Could ROI improve by chance while the probabilities worsen? What about Brier and calibration?
17. Why evaluate both signs? Could a favorite premium reverse? What if the underdog is the overpriced contract?
18. Why fix a time-to-tip cutoff? Could official start be wrong? How can a reschedule void an observation?
19. Why track maximum ask? Could a high price hide a thin fee margin? How does a cent alter the economics?
20. Why not assume a 99% edge? Could a binary team's identity be wrong? Could the book be old? What is the actual forward sample?
21. Why not extrapolate a single-leg edge to 1000x? Could correlated legs dominate? Could the maker haircut destroy it?
22. Why not claim execution from depth? Could the order book change within milliseconds? Is this a real fill receipt? No.
23. Why check stale age? Is the field a trade time or quote update? Can age be independently authenticated?
24. Why include both teams? Are the rows dependent? Can we avoid duplicate team/event mapping?
25. Why look at neutral-site travel? Could home labels be wrong? Does it help if data are not timestamped? Defer.
26. Why might lower-liquidity college sides diverge? Could minimum tick sizes alone explain it? Is the difference larger than fees and a cent?

**Three-level drill:** if opposing winner contracts disagree, first identify the exact contracts and timing; second verify their complementary resolution and exact-side depth; third grade the cheaper side against native settlement and compare costs with the opposite direction, using game clusters. Countercase: the pricing difference reflects rules, stale size, or noise. Capture only, no execution or edge claim.

Five proposed blind spots, novelty against the archive unverified: opponent-NO vs team-YES identity and settlement mismatch; college neutral-site alias ambiguity; crossed game-winner pairs during listing waves; venue update-time semantics versus response-time; and size concentration on the cheaper of two equivalent winner descriptions. These are untested, not a claim of novelty or profit. The requested round-only scope excludes edits to the shared feature universe/playbook.
