# Exp 221 addendum — IDEA-290 forward freeze on the Exp 220 ledger. PAPER ONLY. Written after the IDEA-290 retro (exp221_idea290_results.json) and before any forward outcome exists.

## Frozen cell (only one passed the retro cell rule)
- Feature F3 `f3_picked_in_game` (number of unique picked legs in leg_grades sharing the game; counts the leg itself if picked), HIGH tercile: value > 9.0 (retro q67 = 9.0, q33 = 4.0).
- Retro numbers for the cell: matched LIFT -1.91pp [-11.04, +16.25], 215 matched picked legs, 3 dates; against the all-legs R12 LIFT of -4.49pp [-9.38, +2.15]. It clears the -2.2pp bar by 0.3pp with a CI 27pp wide. Holm-adjusted contrast p for F3 (High minus Low) = 1.0 (raw 0.44). Descriptive only.
- Forking-paths warning, binding: 5 features x 3 terciles = 15 cells examined; one passed. With per-cell standard errors of roughly 5-8pp (normal approximation, not simulated), each cell has roughly a 30-40% chance of clearing -2.2pp even if the true lift is -4.49pp, so about 5 of 15 passers would be expected by chance; one passer is not evidence. F3 is also mechanically tied to the day (Dec 3 had 389 of the picked legs and most of the many-legs-per-game tickets) and to how many tickets Bet Placer built, not to a leg property. Treat the cell as a null-expected test.
- No other feature is frozen. F2 was untestable on non-CBB-line legs (1056 of 1679 eligible legs had a value). F1 High was the worst cell (-8.58pp [-18.8, +0.89]).

## Forward test (exp221_forward.py idea290; log exp221_idea290_forward_log.jsonl)
- Set: Exp 220 forward set (legdate >= 2026-12-09, same exp220 prep/lift code), restricted to legs with f3_picked_in_game > 9.0 at scoring time. Pool = tracker log.jsonl rows plus research/strategy_lab/pools/pool_*.jsonl snapshots; outcomes from tracker results.jsonl, else public Kalshi market GET (finalized yes/no), cached in pools/results_public_cache.jsonl.
- PASS = cell LIFT >= +2pp AND CI95 lower > 0 AND >= 300 matched picked legs AND >= 10 dates. KILL = CI95 upper < 0 at the same n. Else INCONCLUSIVE. One look (exp221_idea290_LOOK_f3H.json); the script refuses a second look. One frozen cell, so Holm is the identity.
- A pool is needed. Until Results & Grading (or anyone) runs the tracker logger again, the pool for Dec 9+ is the pools/ snapshot, whose CBB model inputs stopped at 9:52 PM PT Dec 8 (see exp221_D_pool_source_note.md).

## Hashes
Recorded in exp221_SHA256.txt (exp221_forward.py hashed before its first run).
