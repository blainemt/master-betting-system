# Round 158 preregistration — versioned NCAAB spread inputs

## Purpose

Complete an unfinished part of the NCAAB as-of feature-extractor item. Round 102's standalone spread adapter accepts unversioned team results and coaches; rounds 149 and 155 supply globally version-aware selectors but do not connect both to the spread adapter. Build a standalone, research-only spread wrapper around those existing components. This is a synthetic engineering protocol, not an empirical look or a model test. No real outcomes, sealed cohorts, forward gates, prices, or databases will be accessed.

## Frozen procedure

Select each team-result ID's latest revision known at or before decision globally using round 155's selector, including conflict and tombstone handling, before passing rows to round 102. Supply no unversioned coaches to round 102. Resolve coach assignments separately for both teams at the decision using round 149's selector; attach separate coaching outputs and remove any old unversioned coach fields. Preserve spread probability equations, prior requirements, timing and coverage checks. Disallow unversioned games and coaches as inputs. Input provenance, completeness, team IDs, event and revision timestamps remain caller assertions.

## Synthetic tests

Test pre/equal/post receipt boundaries for a score revision; target-game ID and team reassignment before filtering; future revisions and tombstones; same-time conflicts and exact duplicates; both teams' corrected coach assignment and overlapping coaches; swapped teams and lines with complementary probabilities; histories below the minimum; input immutability. Run the existing round 102, 149 and 155 tests as regression checks. Freeze these tests before running them. BH/BY/Holm, clustered CIs, fees and +1c price stress do not apply to deterministic software fixtures; no fit, price, ROI, paper ticket, or promotion is claimed. An actual walk-forward requires its own prospective empirical preregistration, eligible unclosed family and sample, defensible source provenance, and a shared-ledger registration before outcome access.
