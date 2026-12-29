# Round 27867 — half-time and full-match joint equation

## Head-coach review

R27866 improved against a naive independence comparator, but still predicted the joint event at 5.57% when it occurred 2.43% of the time. It used exposed data and had no matched prices. Many prior rounds recycled observations, used weak comparators, or reported gate status as progress; none of that proves an executable parlay edge. This round selected one period-to-match equation from the idea bank. Five possible drills and the selection are in the [preregistration](PREREG.md); individual substantive critiques of every earlier round remain unfinished.

## Result: aborted before scoring

The fixed test would compare the product of first-half and full-match probabilities with a Poisson-increment joint that accounts for the first half being part of the full match. The precommitted cohort was German Bundesliga matches from 2023–24 and 2024–25, using prior-only team histories from four seasons, two proper scores, game-clustered confidence intervals and Holm adjustment. The independence comparator is deliberately naive: improvement would not establish that the Poisson increments or market prices are correct.

The first request to the registered `football-data.co.uk` historical source redirected and then failed with `SSL: UNEXPECTED_EOF_WHILE_READING`. **No source body, match outcome, prediction or metric was obtained.** The fixed protocol requires aborting on a source failure, so the analysis stopped without a replacement source or second scoring attempt. There is no Brier score, log loss, confidence interval, Holm result, market comparison or paper ROI to report. The [aborted ledger entry](../../codex_manager/look_ledger/SOCCER_R27867_HALF_FULL_ABORT.jsonl) closes this planned attempt as unscored; it is not represented as a scored look. A future attempt needs its own prior source availability and eligibility checks and registration, and must respect existing family and sample caps.

## Verification and custody

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/SOCCER_R27867_HALF_FULL_LOOK.jsonl) were committed as `947dd9015` before the request; the [implementation](study.py) and [four passing synthetic tests](test_study.py) were committed as `4c6f83048` before attempting to obtain outcomes. Tests cover the joint formula by enumeration, same-date isolation, malformed-source rejection, and score/adjustment arithmetic. They validate implementation components, not predictive or economic performance.

The earlier work items were checked before selection: R27761 completed the college live-clock walk-forward test, R27760 completed the NHL frozen grade and workload v3, and alt-line R74 produced the 70–90% reliability table and a frozen, unvalidated research-only haircut. The as-of A1/A3/A4 coefficient preregistration remains unfit under its own 30-slate and coverage gates; this round does not waive, check or retire those gates. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code, or protected process was accessed, and no bet or order was placed.

No priced 750x+ paper ticket, fill, joint-ticket probability or paper hit was produced. The shared scoreboard has unrelated ongoing changes, so no shared content was staged; no new score exists to append. Available disk was below 25 GiB; this round generated no bulky derived data to compress. No files were deleted or taken from another process. This single-item round did not regrade settled legs.
