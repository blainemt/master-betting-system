# Round 27868 — first-half and full-match joint probability

## Head-coach review

R27867 aborted before scoring because its source failed TLS. That was the correct stop, but it delivered no model evidence. The long history of repeated status rounds, sample reuse and comparisons against weak baselines has not established a market edge. This round uses the previously archived source and a precommitted coverage gate to score one equation; five candidate drills and the selection are in [PREREG.md](PREREG.md). Individual substantive critiques of every previous round remain unfinished.

## Result

For the joint event **at least one first-half goal and at least three full-match goals**, a Poisson-increment equation accounts for first-half goals also being part of the full match. It improved on multiplying the same two marginal forecasts as though the events were independent. The chronological test includes **581 matches**, 276 in 2023–24 and 305 in 2024–25. Team histories use at most 10 earlier matches and require five; same-date matches cannot update one another. The 2021–23 seasons initialize the history, and earlier evaluation-season matches can update later forecasts. This archive was previously exposed; the split is out-of-fit in time, not an independent blind holdout.

| Metric | Independent product | Overlap equation | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.269907 | 0.256804 | −0.013102 | [−0.020264, −0.005865] | 0.000400 |
| Log loss | 0.740306 | 0.708406 | −0.031901 | [−0.047958, −0.016033] | 0.000400 |

Lower is better. The candidate met both prespecified local improvement rules. The product forecast averaged **37.81%**, the overlap forecast **46.73%**, and the event occurred **49.23%** of the time. First-half ≥1 averaged 70.71% forecast versus 71.43% observed; full-match ≥3 averaged 52.75% versus 53.87%. The candidate's 70–90% band had only **two** matches, mean 72.98% forecast and 100% observed; that is not a useful calibration estimate.

The product is a deliberately naive comparison: the events overlap by construction, so beating independence is not a market edge or validation of the Poisson increments. The bootstrap resamples whole matches, but does not separately account for shared teams and dates, fitted-history uncertainty, source revisions or the broader adaptive search. There are no authenticated, timestamp-matched Kalshi asks, settlement terms, fees, depth or fills. Market log loss, ask-based paper ROI, executable value and joint-ticket EV are unavailable. Nothing is promoted or wired live.

## Coverage and custody

All four archived seasons met the registered 95% halftime-coverage and complete schedule gates. Scores were available or logically inferable for **380/380, 380/380, 306/306 and 305/306** games respectively. The only imputation was halftime 0–0 when the final was 0–0: **24, 26, 27 and 14** matches by season. One 2024–25 game without an inferable halftime score was excluded from history and evaluation. The source was retrospective, not independently certified as received before match start; its completeness checks do not establish accuracy.

The [protocol](PREREG.md), [source hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/SOCCER_R27868_HALF_FULL_LOOK.jsonl) were committed as `adefdc7c7`; the [scorer](study.py) and four passing synthetic tests were committed as `f1673d903` before the single run. Tests cover event arithmetic, malformed half scores, missingness and date isolation. The [results](results.json) and [scored ledger record](../../codex_manager/look_ledger/SOCCER_R27868_HALF_FULL_SCORED.jsonl) record the outcome. This is the **third and final identified look on the French 2023–25 match sample**, after R27860 and R27862; that sample is now closed. R27867's separate source-failed protocol remains aborted and unscored. Older unindexed work cannot be ruled out.

The as-of A1/A3/A4 coefficient protocol remains formally unfit and unscored under its original 30-slate and coverage gates; this report neither checks nor waives those gates. Earlier queue work is documented in R27761 (live clock), R27760 (NHL) and alt-line R74 (70–90% curve and unvalidated haircut). No fwd_dec3 gate, sealed outcomes, live database, real-bet file, placement code or protected process was accessed, and no bet or order was placed.

## Scoreboard and parlay readiness

Soccer first-half/full-match joint, exposed history: candidate log loss **0.708406**, Brier **0.256804**, forecast **46.73%**, hit rate **49.23%**, n=581. Market log loss and paper ROI are unavailable. No priced 750x+ ticket, verified fill, joint ticket probability or paper hit was produced. Fair gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this test does not establish those economics. The shared scoreboard already has unrelated working-tree edits; a [portable entry](SCOREBOARD_ENTRY.md) preserves this result without staging those changes. This single-item round did not regrade all settled legs.

Disk availability was below 25 GiB. This round produced no bulky derived data eligible for compression, and no files were deleted or taken from another process.
