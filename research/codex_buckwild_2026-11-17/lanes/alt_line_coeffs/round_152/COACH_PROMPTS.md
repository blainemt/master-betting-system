# Coaching drill — round 152

Round 151 fixed coach corrections, but its player inputs still cannot reconstruct an earlier version of a corrected box score. Synthetic integration is useful only if it removes a real source of lookahead; it is not evidence of better predictions.

1. Can an amended box score overwrite what was known before a game?
2. Can a correction move an appearance to another player?
3. Can a correction move it to another game or team?
4. Can a removed record reappear from an older version?
5. Is a correction known exactly at decision time included?
6. Is a later correction excluded without inspecting its values?
7. What if two incompatible records have the same version time?
8. What if identical duplicate receipts arrive?
9. What if two distinct identities describe one player-game?
10. Can a current game's outcome reach the rolling input?
11. Does a supposedly known prior appearance actually end before decision?
12. Can a correction timestamp predate the appearance's end?
13. Are team corrections applied before filtering by player?
14. What if a deletion has no points payload?
15. Are timestamps timezone-aware?
16. Can input order change the result?
17. Can our function mutate the source data?
18. Are the YES and NO probabilities complementary?
19. Does source coverage prove that every revision was received?
20. Is a synthetic pass being mistaken for a real coefficient?
21. Where is the actual Kalshi ask and settlement proof?
22. Does the three-look cap allow this sample, across all windows?

## Drill chosen and question ladder

Prior-result versioning: why? The current adapter receives a single row per appearance and cannot reconstruct what was known at an earlier decision. What else? A correction may change player or game identity or delete an appearance, so version selection must occur globally before filtering. What would make this wrong? Missing or falsely dated source receipts would still fabricate history; the implementation explicitly requires complete, independently authenticated revision history and tests only synthetic records.

New candidate blind spots for future evidence, not claims: delayed official score corrections; source replay backfills with original event timestamps; provider-specific player-ID merges; deleted appearances surviving in cached extracts; game-ID reassignment after schedule corrections. These are source-history integrity risks, not measured model effects.
