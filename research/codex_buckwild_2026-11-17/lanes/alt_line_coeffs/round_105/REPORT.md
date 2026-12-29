# Round 105 — integrate college player and coaching inputs

## Head-coach review

Round 104 made coaching tenure version-aware but left it disconnected from the player-points adapter and produced no historical coefficient. Repeated synthetic components alone will not establish a model edge. This round joins the inputs and tests information-time boundaries; the requested walk-forward remains unfinished.

## Work and verification

[integrated_features.py](integrated_features.py) wraps round 103's player-points input adapter and round 104's versioned coaching-tenure extractor using the same decision time and team. It discards the earlier adapter's unversioned coach observation: a last-known name is not proof that the coach was still assigned. The coach feature is missing when there is no active covered assignment, and conflicting simultaneous versions or active assignments fail closed. The output retains prior-only player/team features and complementary YES/NO baseline probabilities. Input timestamps, player assignment and coverage are caller assertions, not authenticated evidence.

The [synthetic contract](PREREG.md) and coaching drill were committed as `a99915cd4` before implementation and testing. Six new synthetic tests passed, along with all six round 103 tests and seven round 104 tests. They exercise future coach corrections, stale unversioned identities, missing coverage, ambiguous assignments, future and target player outcomes, late prior results and side-probability complements. No empirical model result follows from these tests.

## Remaining empirical work

**The requested four-family NCAAB walk-forward is not complete.** The NBA player-appearance sample was conservatively closed in R27786 after R27783 and R27784; the college player-appearance sample was closed in R27789 after R27787 and R27788. The overlapping college team-score sample and its subsets were closed in R27833 after R27831 and R27832. Moving the date window does not reopen a closed sample or family. The sources inspected in round 90 did not establish authenticated historical receipt times or a versioned coaching history. A future real study still needs an eligible unclosed sample and families, defensible provenance and coverage, a complete prespecified design and shared-ledger registration before scoring. This integration does not establish eligibility or certify source assertions.

No historical outcomes were read or scored in this round, and no scored look was registered. No real coefficient, effect, confidence interval, Holm-adjusted result, market comparison, paper ROI, ticket or promotion was produced. The scoreboard has no new empirical value. The fwd_dec3 gate, as-of forward fit, sealed cohorts, live databases, placement code and protected processes were not touched.
