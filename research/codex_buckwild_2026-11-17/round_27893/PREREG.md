# Round 27893 — synthetic live-state adapter

This is an engineering boundary, not a registration of a new statistical look. No historical outcomes will be read, fitted, scored or inspected. The close-as-many-as-you-open rule remains in force; this document does not retire any open study or authorize another look. Only fabricated rows will be used for tests.

## Coach review and candidate ideas

R27892 correctly refused to waive the as-of gates or reopen reported studies, but did not resolve the clock model's possession gap. Prior work has repeatedly confused exposed historical improvements against weak baselines with a price edge. Five untested directions to reconcile against prior art before any future study: possession-by-clock effects, field-position-by-clock interactions, timeout asymmetry, pregame-spread decay over the game, and late-game intentional foul or hurry-up regimes. This round implements only the first direction's input boundary; it tests no hypothesis on real outcomes.

## Fixed engineering work

Implement a pure adapter from explicitly supplied pre-snap states to home score margin, seconds remaining, home-possession indicator, period and home-oriented pregame spread. A state is selected at the first supplied down-bearing snap at or after each requested elapsed-time boundary, with features taken from the same snap's **pre-play** fields. This does not claim to reconstruct a state exactly at the boundary. Overtime is excluded; fourth-down punts and field goals are retained because filtering on a play's eventual type would leak its outcome. Source-specific preprocessing must establish that each supplied row represents a legitimate pre-snap state without consulting post-snap information. Reject invalid periods, contradictory clocks, ambiguous possessions, nonfinite spread and invalid scores. Never accept result/final score fields as inputs. Reject spread values unless the caller explicitly declares their sign normalization and pregame custody.

Synthetic tests must cover pre-play versus post-play values, strict possession identity, period/clock consistency, ties at boundaries, no cross-game joins, absent or unauthenticated spread and no qualifying snap. Input metadata only has been inspected: the archived 2025 NFL parquet has the necessary named fields, but neither their semantic correctness nor actual spread timing has been authenticated. Adapter availability is not proof the archive is eligible, non-overlapping, or suitable for a score.

A later study requires an eligible closure, a separate preregistration and ledger registration, source/embargo reconciliation, immutable input custody, date-separated walk-forward fitting, a matched no-clock comparator, game-clustered intervals and Holm correction. This round does not change a model, the scoreboard, a frozen artifact or any live process.
