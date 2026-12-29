# Round 155 — version-aware NCAAB team results

## Head-coach review

Round 154's recent-form and opponent-volume terms improved exploratory scores against an unpriced Poisson baseline. That is not an executable edge: the historical lines were manufactured, historical availability is unauthenticated, and no selected sides or asks were observed. The college pipeline still passed unversioned team results into its player and team features, so a later correction could contaminate an earlier prediction. Fix that before a further college walk-forward.

## Result: research input improved; empirical study remains unfinished

[versioned_team_results.py](versioned_team_results.py) selects the latest caller-supplied team-result revision known by the decision time, before any filtering by team or game. It honors tombstones and rejects equal-time conflicts, then passes the selected rows to the existing team-total adapter or the versioned player/coaching integration. This makes later corrections invisible to earlier decisions and prevents a team or game reassignment from leaving the old version behind. The wrapper is standalone and research-only; existing models and integrations were not modified.

Five [new synthetic tests](test_versioned_team_results.py) passed, covering corrections at and after the decision, moved teams and games, deletions, conflicts, duplicates, ordering, timezone normalization, probability complements, chronology, immutability, and propagation through player features. The existing round 101, 103, 149, 151 and 152 suites passed **32 additional tests**, for **37 total**. One initial test was corrected to put the invalid chronology on the selected version; a superseded version is not used by the downstream adapter. The [engineering preregistration](PREREG.md) was committed as `dbf7c4f34` before implementation and testing.

This is **one component of item (b), not the requested completed NCAAB walk-forward**. Stable global IDs, complete revision histories, coverage, receipt times, roster assignments and historical provenance remain assertions that must be authenticated independently. No historical outcomes were read or scored; no empirical look was opened, so there is no ledger registration, fitted coefficient, Holm result, market log loss, ROI, paper ticket or promotion. The next empirical test needs an eligible unclosed family and sample, authenticated as-of sources, a preregistration and shared-ledger entry before scoring. As a conservative sample-level interpretation, the 2002–03 NBA games used in rounds 150, 153 and 154 have three looks despite different target labels, so this round did not reopen those games.

No forward gate, sealed cohort, live database, real-bet data, placement code or protected process was accessed.
