# Round 158 — version-aware college spread inputs

## Head-coach review

Round 157 improved roster revision handling but did not fit or score a historical model. The separate college spread adapter still accepted unversioned game and coach records, so a correction could leave stale inputs in either side's features. This round addresses that spread-input gap; it does not establish an edge.

## Result: research input improved; walk-forward incomplete

[spread_asof.py](spread_asof.py) selects team-result revisions globally as of the decision before handing the resulting rows to the existing spread adapter. It supplies no unversioned coaches, uses the corrected assignment selector independently for each team and reports those coaches separately. The existing probability equations, history requirements and coverage checks remain unchanged. This is standalone research code, not wired to a live model.

The [synthetic protocol](PREREG.md) and coaching drill were committed before implementation as `a9bba6126`. Six new synthetic tests and 17 existing regression tests passed. They cover score and team/game reassignment, exact and future receipt boundaries, tombstones, duplicate and conflicting versions, coaching correction and overlap, mirrored probabilities, insufficient history and input immutability. An initial test fixture declared coverage only through the cutoff and correctly failed when the decision was advanced by one second; extending its declared coverage fixed the fixture and all 23 tests passed.

**The requested four-family historical NCAAB walk-forward remains incomplete.** No historical outcomes were scored, no coefficients, clustered confidence intervals or Holm-adjusted comparisons were calculated, and no market comparison, paper ROI or 750x+ ticket result was produced. The adapter cannot establish that record IDs, revision receipts, source coverage or historical coaching assignments are authentic or complete. An empirical study still requires an eligible unclosed family and sample, independently defensible source data and a preregistered shared-ledger entry before scoring. The round's explicit write scope excludes that shared ledger; no look was registered or scored. No forward gate, sealed cohort, live database, placement code, protected process or real-bet data was accessed. No model was promoted; there is no new empirical scoreboard entry.
