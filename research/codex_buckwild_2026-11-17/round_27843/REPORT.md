# Round 27843 — EPL form-decay test aborted

## Head-coach review

R27842's dispersion candidate lost to a basic Poisson model, and it lacked actual market prices. The larger pattern of testing exposed historical ideas has not established an executable parlay edge. This round attempted one explicit backlog equation with the data checks frozen first; it failed the source check before any scoring. Individual substantive critiques of every previous round remain unfinished. Six candidate directions and the chosen idea are in the [preregistration](PREREG.md).

## Result: no score

The fixed comparison would have tested a two-match-half-life exponential weighting against an equal-weight mean of the previous ten recorded matches for the home team's two-or-more-goals probability, with Poisson probabilities and same-day isolation. The historical evaluation was 2019–20 and 2020–21; 2018–19 was only to initialize history. Both held-out seasons were already public historical data, not a blinded or prospective sample.

The runner stopped **before prediction or scoring** at the explicitly registered season-slug integrity check. The initialization season uses the provider slug `20182019-english-premier-league`, whereas the frozen protocol required `2018-19-english-premier-league`. Metadata-only inspection confirms that the two evaluation seasons use their expected hyphenated slugs; their calendar-archive event counts are not proof of complete, valid match schedules. The frozen protocol requires an abort on this mismatch, so no filter was changed and the analysis was not rerun. No Brier, log loss, confidence interval, Holm p-value, calibration, price or ROI is available. The [abort ledger record](../../codex_manager/look_ledger/EPL_R27843_ABORT.jsonl) explicitly counts zero scored looks and closes this attempt; it is not evidence for or against the equation. A later independently registered study would first need a source-appropriate initialization contract and a careful family/sample review; this round does not authorize a rerun.

## Integrity and next work

The [protocol](PREREG.md) and [planned entry](../../codex_manager/look_ledger/EPL_R27843_LOOK.jsonl) were committed as `a1bcc68a5` before the four historical archive downloads. The compressed archives, their SHA-256 hashes and implementation were committed as `a67745078` before the attempted run; all hashes verified afterward. Three synthetic tests passed for Poisson probabilities and weighting, same-date isolation, and schedule failure. An initial pytest invocation searched the large workspace and was interrupted; the scoped invocation passed. The runner refuses a repeat after the abort record exists.

The prior live-clock, NHL v2/v3 and player-line reliability work is reported in R27761, R27760 and alt-line R74. The existing as-of A1/A3/A4 coefficient preregistration remains formally unfit and unscored under its original 30-slate and coverage gates; no waiver or retirement is implied. This round did not check the fwd_dec3 gate, inspect sealed outcomes, use a live database or real-bet files, change placement code or protected processes, or place bets or orders.

The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) records the abort; no priced 750x+ ticket, fill-adjusted joint value or paper hit was produced. Fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The shared scoreboard had unrelated uncommitted changes; this round's entry is appended without staging those changes. Broad regrading was not performed in this single-item round. Approximately 23 GB were free, under the 25 GB trigger. This round's source archives were compressed on creation; no bulky round-owned output was eligible for further compression and nothing was deleted.
