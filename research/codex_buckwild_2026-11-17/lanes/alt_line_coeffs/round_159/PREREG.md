# Round 159 protocol — version-aware college fatigue schedule

## Purpose and scope

Advance item (b)'s NCAAB as-of feature extractor with a separate, version-aware completed-game schedule. Round 158's spread adapter derives b2b and six-day game counts from score history; schedule and results can have distinct coverage or corrections. This is research-only engineering on fabricated inputs. No fit, scoring, price, sealed cohort, forward gate or live data access is authorized in this protocol. It is not an empirical look and is not a substitute for the requested walk-forward.

## Fixed rules

Each schedule revision has globally stable `event_id`, `known_at`, boolean `deleted`, participants, `status`, `start_at`, and `end_at` for a final. Select latest receipt no later than decision globally before filtering by team. Normalize aware timestamps to UTC; reject conflicts at equal receipt, accept exact duplicates, honor tombstones. A final is eligible only when its end is no later than decision and no earlier than start and receipt is no earlier than end. A scheduled, postponed or cancelled event does not count. Compare league-local start dates: only dates before target date in the prior six calendar days count; b2b is whether one was played the preceding local day. Exclude target event ID. Reject duplicate participating teams, invalid identities, invalid interval or ambiguous same-team same-day completed games. Require explicit per-team coverage starting no later than target date minus six days and ending at or after decision. Coverage is caller-asserted and not authenticated. No schedule observation or source is assumed to have historical availability without evidence.

Wrap round 158's unchanged score and coaching input adapter. Replace its score-derived `b2b` and `games_last_6_days` features for both teams with schedule-derived values; preserve its other features and its complementary base probabilities. No model formulas change. Fail closed on malformed eligible revisions and missing/insufficient coverage. Future revisions cannot alter an earlier output.

## Prespecified synthetic checks

Test correction of team and event date before/equal/after receipt; target-event exclusion; postponed, cancelled, scheduled and tombstoned events; end, receipt and decision boundaries; source coverage; missing/naive timestamps; duplicate and conflicting versions; duplicate team/date final; local midnight; score independence; swap symmetry, baseline preservation and immutable inputs. Run the existing round 158 tests as regression. Tests and implementation will be committed after this protocol. No BH/BY/Holm, CIs, fees or +1c stress apply to deterministic synthetic fixtures. An empirical walk-forward requires a separate preregistration and shared-ledger registration before scoring, within open family and sample caps; market, ROI and ticket economics are unavailable here.
