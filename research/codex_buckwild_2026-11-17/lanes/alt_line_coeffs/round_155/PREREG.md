# Round 155 preregistration — NCAAB team-result versions

## Question and scope

Round 152 versions player appearances but still passes unversioned team results to both player and team features. Build a research-only as-of adapter for caller-supplied team-result revision histories, an unfinished part of the NCAAB no-lookahead feature-extractor item. No real results or sealed data will be accessed or scored. This engineering protocol is not an empirical look; do not register or imply a model result.

## Frozen procedure

For each stable globally unique team-result row ID, select the last version whose timezone-aware known_at is at or before the decision, globally before selecting team/game, and honor boolean tombstones. Conflicting equal-time versions fail closed even if subsequently superseded. Normalize equivalent timezone spellings and accept identical duplicate versions. Then feed selected rows into the existing round 101 team-total adapter and round 152 versioned player/coaching integration without changing their underlying features or probability equations. Reject unversioned games in the wrapper. Input IDs, coverage, result receipts and complete history remain caller assertions; a code guard cannot authenticate them.

## Tests and outcomes

Synthetic fixtures only: prove correction receipt boundary, future-version exclusion, team/game moves, tombstones, equal-time conflicts and duplicate consistency, ordering, immutability, downstream duplicate/chronology checks and probability complements through both integrations. Run current tests for rounds 101, 103, 149, 151 and 152 as regression checks. No hypothesis is selected or judged on an empirical sample; BH/BY/Holm, game-clustered confidence intervals, +1c stress, fee calculation, OOS log-loss and ROI are not applicable to synthetic invariance tests. No promotion, live wiring, betting, forward gate check, or closed-sample score. An empirical NCAAB walk-forward requires its own preregistration, source and ledger registration before scoring.
