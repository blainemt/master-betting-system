# Round 152 — versioned college player appearances

## Head-coach review

Round 151 fixed coach-assignment corrections, but it still passed unversioned player box scores into the feature adapter. A later correction could therefore replace the version available at an earlier decision. A correct coaching feature alone does not make the historical player input point-in-time safe. This round fixed that specific input gap; software tests do not measure a betting edge.

## Result: research-only input improvement; empirical study unfinished

[versioned_appearances.py](versioned_appearances.py) reconstructs player appearances as of each decision using the latest caller-supplied receipt for each stable appearance ID. It resolves revisions **before** filtering by player or game, so a correction that moves a row to another player or game cannot leave its old version in the selected player's history. A selected tombstone removes the row; conflicting versions at the same receipt time fail closed. The existing round 151 integration then applies its coaching selector and the round 103 guards for chronology, coverage, target exclusion, duplicate games and player history. The new wrapper is not wired into any existing pipeline.

The [synthetic protocol](PREREG.md) and [coaching drill](COACH_PROMPTS.md) were committed before implementation as `e62fc847a`. All **8 new tests** passed, as did **6 round 103**, **6 round 149** and **5 round 151** tests: **25 total**. The new tests cover correction-time boundaries, moved players and games, tombstones, duplicate and conflicting revisions, target/future exclusions, input ordering, timestamp/chronology checks, immutability and complementary probabilities.

The key limitation is source provenance: the caller must provide complete revision history, stable global IDs and authentic receipt times; the code cannot verify these assertions or recover missing versions. Team game results, roster assignments and source coverage also need independently validated historical evidence. A bad or backdated feed can still leak information.

No historical or forward outcomes were accessed or scored. Thus there is **no fitted coefficient, walk-forward score, confidence interval, Holm-adjusted result, market comparison, paper ROI, ticket or promotion** from this round. This is an unfinished part of the requested NCAAB item, not completion of its four-family walk-forward. A real study still needs eligible unclosed families and samples, defensible timestamped source histories, a frozen study protocol and registration in `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl` before scoring. The round-specific write scope does not include that shared ledger, so no empirical look was opened. The as-of fit, forward gate and sealed cohorts were not accessed.
