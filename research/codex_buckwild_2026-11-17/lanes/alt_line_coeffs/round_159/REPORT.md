# Round 159 — revision-aware college fatigue schedule

## Head-coach review

Round 158 hardened the college spread adapter against revisions to scores and coach assignments, but its fatigue inputs still came from the result history. A schedule correction, postponement or retracted event can change whether a team actually played on the previous local day. An adapter improvement is not a scored model result: the objective remains a defensible historical walk-forward, with a priced forward test before economic use.

## Delivered: research-only schedule input

[schedule_asof.py](schedule_asof.py) selects the latest schedule revision known by the decision **globally**, then filters by team. It ignores scheduled, cancelled and postponed events, honors tombstones, checks final status against start, end and receipt times, and counts completed games by league-local date. It requires a caller assertion of six-day schedule coverage through the decision, rejects ambiguous same-team same-day games and replaces the score-derived fatigue fields in round 158's spread output. Other features and both base probabilities remain unchanged. This code is not wired to a live model.

The [protocol](PREREG.md) was committed as `9ad5e526a` before implementation and tests. Six new synthetic tests passed alongside six round-158, six round-102 and six round-149 regression tests. They exercise revision boundaries and reassignment, UTC/local midnight, target exclusion, status and retraction, final timing, duplicates and conflicts, coverage, team swap, input immutability and unchanged base probabilities. The initial new test run failed three assertions because its inherited fixture used UTC while its examples expected Pacific local dates; explicitly setting the fixture timezone to Los Angeles resolved the mismatch. Tests cannot establish that a historical schedule source actually supplied its revisions at those times.

## Remaining empirical work

**NEEDS_FORWARD_DATA for economic use; the requested four-family historical walk-forward is incomplete.** No real observations were scored, no coefficient or game-clustered confidence interval was estimated, and no Holm-adjusted comparison, market log loss, ROI or ticket result was produced. A source must establish event identity, authentic receipt times, game status and coverage; an asserted `through_at` is not proof. Team/player availability, actual offered thresholds and fees also remain unresolved. The empirical study requires a separate committed protocol and shared-ledger registration before scoring, after checking family and sample caps. The round's write scope specifies this directory and the named shared logs but does not include that ledger, so this round did not register or score a look. No forward gate, sealed cohort, live DB, placement code, protected process or real-bet data was accessed. No model was promoted.
