# Preregistration — NCAAB roster assignments as of decision

## Question and scope

The round 155 player integration accepts a single caller-provided roster assignment; it cannot resolve a later-known correction that changes the player or team. Build and test a research-only version-aware assignment selector, integrated with the existing versioned appearance, team-result and coaching code. This is a component of the unfinished NCAAB input work, not an empirical look or a model result. No historical outcomes, sealed or forward samples are inspected or scored.

## Frozen procedure

At a timezone-aware decision instant, resolve the latest known version for each globally stable assignment ID across all players and teams before filtering by player. Reject conflicting same-receipt versions, including superseded conflicts; accept identical duplicates and equivalent timezone spellings. Honor boolean tombstones and ignore versions known after the decision. For active assignments use `effective_from <= decision < effective_until`, with a missing end denoting open-ended. Reject invalid intervals and multiple active assignments for the requested player even when they agree on team. Require exactly one active assignment and require its team to equal the target team. Pass it to the unchanged round 155 player integration; reject separately supplied unversioned player_assignment. Do not infer eligibility or authenticate coverage.

## Tests and interpretation

Synthetic fixtures only: cover player/team corrections before, at and after receipt, changed effective boundaries, moved identity, tombstones, conflicts even when superseded, duplicates, order and timezone normalization, invalid intervals, overlapping assignments, missing/expired assignments, immutability, and integration into the round 155 player feature output. Run prior round 155 tests as regression. No statistical hypotheses, historical loss, Holm/BH/BY, game-clustered confidence intervals, fee 0.07*p*(1-p), +1c price stress, or ROI apply to these software tests. No look registration is appropriate for synthetic tests. An empirical walk-forward requires its own eligible family, source custody, committed preregistration and shared ledger registration before scoring. No production wiring, trades, live database, protected processes, forward gate or sealed data.
