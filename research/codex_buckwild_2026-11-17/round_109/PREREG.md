# R109-P4-CHRONO — registered before implementation and testing

Registered 2026-11-23 UTC. Paper only. The P4 study remains sealed and unchanged; no outcome or settlement access.

## Coach's hypotheses
1. Late database insertion of a pregame quote may change the selected P4 ticker/price after its post-kickoff freeze, invalidating the presumed last-observation chronology. Finish R107's unfinished independent drill; this is highest priority because it protects the active P4 forward edge test.
2. A frozen selected quote may not appear in any timely pregame receipt, weakening execution evidence even if timestamps look valid.
3. A recorder scheduling hole may omit an NFL game altogether; compare the frozen independent schedule to frozen capture availability.
4. Injury/scratch news can leave low player rungs stale; this requires timestamped independent news and actual native depth, absent in the current sealed study.
5. Player-floor NOs may benefit from inactive settlement; the existing P1 forward cohort is sealed and cannot be mined.
6. Opposite player and game-total ladders may imply inconsistent scoring scripts; settle only under matched rules with simultaneous native depth.
7. Defenders' snap share and opponent passing rate might improve sack probabilities, but historical estimates have not established a priced forward edge.

## Fixed protocol
Complete R107's explicitly preregistered diagnostic. Use the independent R106 schedule snapshot, without opening P4 outcomes. For each scheduled game, wait until at least 24 hours after the listed kickoff. Validate the frozen R101 capture's protocol, game, start and capture clock, and re-run the unchanged R101 `select()` against only recorder quote fields from the same game, in read-only mode, with fetched_at before kickoff. Compare full canonical tuple (ticker, event, market, player, line, start, fetched_at, no_ask, size, game); classify added, removed, changed; hashes and bounded examples only. Check for each frozen tuple in at least one R101 pregame receipt whose own capture clock is strictly before kickoff and at or after that quote's fetched_at, with matching game and kickoff. Distinguish invalid/missing capture, invalid receipts, DB failure and missing pregame evidence from a clean result. Schedule shifts, retained database rows, receipt-selector limitations and displayed depth vs execution remain explicit limitations. Never request settlement, read outcome columns or protected forward pools.

One append-only exclusive JSON receipt per listed game; a standalone hourly best-effort worker stops at last kickoff +72 h. It neither restarts nor modifies any existing service, model, selector, original capture, schedule, prereg or held-out data. A frozen schedule is only a starting inventory; refresh independent schedule at final review. A post-kickoff current selection disagreement is a qualification, not automatically a strategy failure or profit estimate. R101's unchanged Dec 22 full-window and all-final gates control P4 grading and GO.

## Verification / verdict
Before using real inputs, use synthetic fixtures to test (1) changed late-inserted pregame quote, (2) last out-of-band quote, (3) exact pregame proof and missing proof, (4) post-kickoff/future-dated receipt rejection, (5) invalid/missing captures and (6) 24-hour guard; do not access real target games until due. Run one current one-shot after synthetic checks. Pending P4 outcomes are not zero wins or zero ROI. No model promotion. Record prereg commit before tests; report a worker only if verifiably alive.
