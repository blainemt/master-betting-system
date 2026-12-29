# Coach's board: protect the first quote and earn the right to score

Round 146 exposed a real ordering counterexample but only simulated the lock; it did not verify OS locks, crash recovery, or an economic advantage. R145's timing advisory is not integrated. R143's empty recapture did not add a game. R137–139 remain sealed; stop opening cohorts and complete the hard drill.

1. Can an exclusive create choose the second completed response? Yes; R146 demonstrated that.
2. Can a lock serialize two real processes? Test with controlled concurrent workers.
3. Does the second worker inventory the first manifest while holding the same lock? Test the exact order.
4. Does an empty first listing remain authoritative? Test a zero-selection manifest.
5. What happens if a writer exits after request completion but before publication? Test a durable in-flight marker and fail closed.
6. What if the writer exits before the response completes? The marker cannot distinguish that case; quarantine instead of backfill.
7. Can a stale marker be silently discarded? Never; force manual review, not an automated retry.
8. Do separate output directories undermine exclusive create? Inventory both known fixture directories under the same lock.
9. What if a writer ignores the lock? Locks are advisory; demonstrate this limitation without touching real captures.
10. What if the lock file is replaced? Identity can split; require an immutable shared path and explicitly do not prove this operationally.
11. What if a process crashes midway through the manifest write? Use exclusive creation and sync; quarantine any partial or corrupt entry.
12. Can a synced file still vanish after power loss? Directory durability matters; demonstrate fsync calls, do not claim hardware proof.
13. What if listings complete while a different process owns the lock? Such a caller is uncooperative; first-completion cannot be restored retrospectively.
14. What if a game matches in multiple inventory roots? Reject duplicates, even if identical.
15. What if team or event identifiers collide? Identity verification precedes capture; no inferred matching.
16. What if schedule changes? The old protocol invalidates the game; never recapture.
17. What if an ESPN kickoff is a placeholder? Reject invalid flags and require verified independent timing.
18. What if source independence is merely asserted? An advisory cannot authenticate an assertion.
19. What if a quote was displayed but no liquidity actually filled? Keep price and execution claims separate.
20. Can fees and an extra cent erase apparent edge? Score both only after original release.
21. Does positive correlation improve ticket EV? Only a calibrated joint and actual maker price answer that.
22. Can one 1000x win prove the model? No; require many games, calibrated probabilities and prospective prices.
23. Do short rest and matchup change reception tails either way? Test later with pregame features and priced prospective observations.
24. Can lineups or DNP terms change settlement? Verify full rules and finality before scoring.
25. Are P4/P5 captures complete? Filenames are only coverage warnings; do not open protected payloads.
26. What would falsify the lock hypothesis? A cooperative second process listing before the first claim or a retry after an unresolved in-flight marker.

## Three-level drill
Why do first quotes matter? Later quotes can be selected with outcome information. What else can corrupt custody? Multiple roots and interrupted writes. What would make the proposed fix wrong? A cooperative OS process bypasses inventory, a crash permits retry, or an uncooperative process writes outside the lock. Run the controlled counterexamples and state precisely which hazards remain.

Five candidate blind spots (not proven novel across the whole repository): lock-file inode replacement; directory-entry durability; crash between response receipt and manifest; duplicate identities spread across roots; stale in-flight markers that hide whether a request actually completed. These belong to this local board because the task restricts writes to this round.
