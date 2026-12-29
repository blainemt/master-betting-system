# Round 27872 — half-time goal and full-match margin joint probability

## Head-coach review

R27871's scoring-environment conditioned joint forecast failed to improve its pooled comparator. It used exposed, unpriced matches and did not show a betting edge. The long run has repeatedly treated status reports, reused samples, weak comparisons and unpriced historical results as progress. Individual substantive critiques of every earlier round remain unfinished. The [preregistration](PREREG.md) lists five possible drills and selects the idea bank's first-half total/full-match spread joint equation.

## Aborted before scoring

The registered analysis **aborted on source integrity**. The 2024–25 Spanish archive listed 380 matches, but ten final-round matches had no final score. The precommitted protocol requires every final to be valid and explicitly disallows changing the source or relaxing the gate. The error was `KeyError: 'ft'`. No predictions, Brier score, log loss, confidence interval, Holm p-value or outcome-based conclusion was produced. The one attempt is recorded as **ABORTED_UNSCORED**, not a scored look or a negative model result. The archive was partially read during validation; the sample is exposed and should not be described as untouched in future work. Do not rerun this protocol or substitute the missing results.

The three earlier season files passed the 380-match and halftime-coverage checks; all 380 had usable or logically inferred half scores after 43, 26 and 31 zero-zero halftime inferences, respectively. The fourth failed before a complete season validation. Exact SHA-256 hashes and the abort are in the [ledger record](../../codex_manager/look_ledger/SOCCER_R27872_HALF_MARGIN_ABORT.jsonl); the retrieved source files are retained alongside this report. An archive may contain provider revisions, and this aborted study cannot establish source accuracy or that any market was priced correctly.

## Custody and verification

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/SOCCER_R27872_HALF_MARGIN_LOOK.jsonl) were committed as `6a45fe018` before fetching the historical sources. The [scorer](study.py) and [tests](test_study.py) were committed as `1488362bd` before the single attempt. Three synthetic tests passed: same-date isolation, score arithmetic, and incomplete-archive rejection. These do not certify the source.

The as-of coefficient study remains unfit and unscored under its existing gates; this round neither checked nor waived them. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code or protected process was accessed, and no bet or order was placed. This round did not regrade all settled legs. The request to individually critique all prior rounds is not complete.

## Scoreboard and parlay readiness

No model score, market score, calibration, paper ROI, priced 750x+ ticket, joint ticket probability or paper hit resulted. Fair gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x, but this aborted analysis provides no evidence about either. The shared scoreboard has unrelated working changes; this round's [entry](SCOREBOARD_ENTRY.md) is preserved separately. Free disk was below the 25 GiB threshold; this round created no bulky derived file to compress. Source archives total under half a megabyte and are retained for custody; nothing was deleted.
