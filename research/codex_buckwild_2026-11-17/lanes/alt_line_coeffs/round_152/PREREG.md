# Preregistered synthetic test — versioned college player appearances

## Purpose and status

EXPLORATORY software test, not an empirical look: extend the round 151 research-only college player-points integration so a historical decision uses only the latest appearance version known by that decision. The existing round 103 adapter explicitly cannot reconstruct corrected source history. No historical outcomes, priced or unpriced scores, forecasts, model fits or market comparisons will be read or computed in this round. The shared exploratory-look ledger is required before any subsequent empirical score and is not written by this synthetic test.

## Contract frozen before implementation

Caller supplies globally stable appearance IDs and complete, historically timestamped source versions. Select versions by `(appearance_id, known_at)` globally before filtering player or target game; highest known_at at or before decision wins. Matching duplicate versions are harmless; conflicting same-time versions fail closed. A selected tombstone removes that appearance. The downstream round 151/103 logic must still enforce prior dates, end/receipt times, duplicate player-games, coverage, minimum history and target exclusion. Return no source row known after decision, do not mutate inputs, and retain exact complementary probabilities. Reject naive timestamps and invalid IDs. Version history and coverage remain unauthenticated caller assertions.

## Hypotheses and tests

Both directions: the selector can either prevent future revisions from changing earlier features or fail to do so; the synthetic tests exercise both valid selection and invalid/ambiguous failure paths. Test: value correction before/at/after the decision; correction moves player/game identity; tombstone; exact duplicates and same-time conflicts; row ordering and input nonmutation; target and future outcomes ignored; timestamp and chronology checks; integration with existing coach handling and YES/NO complements. Run this round's suite and the existing round 103, 149 and 151 suites, with no bytecode writes.

No discovery/validation/holdout outcomes are accessed. No statistical tests, multiple-testing correction, confidence interval, fee, +1c price stress, ROI or promotion claim is applicable to synthetic behavioral checks. For a later empirical experiment, freeze a dated split and all metrics before accessing eligible outcomes, register in the shared ledger, apply game-clustered inference and Holm across all declared comparisons, and preserve all seals and family caps.
