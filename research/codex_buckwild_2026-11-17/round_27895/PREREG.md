# Round 27895 — synthetic final-availability boundary for the clock model

## Head-coach review and choices

R27894 built a paired, game-weighted clock harness, but its earlier-date rule alone does not establish that training outcomes were known when a forecast was issued. A late-finishing prior-date game can leak into an early next-date prediction. The historical possession-aware walk-forward test remains undone. Unpriced and exposed historical fits have not established a betting edge.

Five possible future research directions, none tested here: possession by time remaining; pregame-spread decay through the game; field position by time; asymmetric timeouts; and game-state changes around intentional fouling or hurry-up offense. This round addresses only the data-availability boundary needed for the clock direction. None of these is a new empirical hypothesis registration.

## Fixed engineering work

Build a wrapper for the existing R27894 in-memory logistic comparison. It receives fabricated rows with explicit timezone-aware UTC kickoff, observation and final-available timestamps, plus the fields required by that harness. All states of a game must share the same kickoff, date, outcome and final-available timestamp. Require kickoff date to match the declared UTC game date, kickoff <= observation < final availability, and unambiguous timestamps. The caller remains responsible for proving that source timestamps and observations were available as claimed; fabricated declarations do not establish historical provenance.

For each declared UTC game date, determine the earliest test observation, and fit only on entire earlier-date games whose finals were available strictly before that instant. Fit both R27894 models on the same eligible training rows, with the existing feature definitions and game weights, then predict all states for the test date. This conservative per-date cutoff also prevents same-date games from entering training. Keep paired game-cluster comparison delegated to the unchanged existing harness. Reject inconsistent or malformed timing before any fit. The model and cutoff are illustrative engineering choices, not a prospective empirical protocol.

Synthetic unit tests must cover a late final across midnight, equality at the cutoff, same-date isolation, inconsistent game metadata, invalid time ordering and timezone ambiguity, and demonstrate that changing an ineligible training outcome does not change predictions. Test coverage also exercises the existing paired scorer. No actual archive data, outcome, seal, gate, real-bet file, live DB or placement code is accessed. There is no statistical look, promotion, or retirement of an existing registration. Any real-data test still needs eligible closure of an already-open preregistration, a new fixed empirical protocol and ledger entry, source and family reconciliation, and independently established timing and spread custody.
