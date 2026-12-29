# Head coach: the last round still did not score a game

R145 completed a missing reconciliation, not an economic test. It left three prospective studies ungraded and the R140 continuation exposed to duplicate reservations across rounds. This round addresses one coordination failure, but it still has no settled result, no new independent model forecast and no proof of a betting edge. Next drill: score the existing captures under their original gates and collect fresh dates only under the existing protocols.

## Verdict: NEEDS_FORWARD_DATA

**Three already-open economic preregs formally reported; none scored or retired. Zero new economic preregs, cohorts, market captures, tests or promotions.** The lane already exceeds its two-unscored-cohort cap. Our [administrative plan](PREREG.md) was committed as `b4b0e0381` before the engineering checks; it is not a new scientific hypothesis or a score. At the check on Dec 1, 5:57 a.m. PT, the first allowed next-day scoring gate was still more than 22 hours away. No outcomes were fetched or reviewed.

| Study | Previously captured price screen | Status and gate |
|---|---|---|
| [R138](../round_138/PREREG.md), opposing winner routes | 8 games, one date; zero positive stressed savings in either direction | WAITING; original guarded grader no earlier than Dec 2, 4 a.m. PT; check full terminal status and independently verify compatible winner/void rules. Inference requires 30 games over 10 dates per cell. |
| [R139](../round_139/PREREG.md), relative width | 8 games, one date; zero selected sides in each fixed sign | WAITING; Dec 2, 4 a.m. PT earliest, then original full-slate, official-winner and contract-rule gates. Each split requires 100 games, 10 dates, 30 unequal-width games. |
| [R140](../round_140/PREREG.md), width change | 8 games / 16 contracts, one date; zero changed widths and zero selected sides | WAITING; no earlier than Dec 2, 4 a.m. PT and all eligible markets terminal. Each split requires 100 games, 10 dates, 30 changed-width games. |

Counts come from previous reports and represent indications rather than verified fills or new outcome measurements. R140 has four planned two-sided scenario-by-side tests, game and date clusters, and BH/BY m=4; **0/4 ran**. Effects, CIs, p-values and q-values are unavailable. The original costs are native ask plus unrounded fee proxy `0.07 × P × (1 − P)` and a one-cent increase on the same selected sides. R139 and R140's fixed quote-derived scenarios are not independent calibrated forecasts. Neither local correction nor the planned forward splits control all prior adaptive research.

## R140 cooperative continuation guard

[guard_r140.py](guard_r140.py) wraps the unchanged R142 launcher. On an eligible current Pacific discovery date it holds a persistent per-date `flock` in this round's directory across the R143 lane filename scan and the launcher, then retains an exclusive attempt marker even if capture fails or the process crashes. An existing marker, known date-specific capture, conflicting reservation, failed scan, noncurrent date or date outside Dec 2–14 blocks capture. The guard uses the original pinned R140 prereg, capture and study code; all three source hashes matched their existing pins. It is not a scheduler and no future process was launched.

[Eight offline synthetic tests](test_guard_r140.py) passed, including simultaneous separate processes, a process crash, failed capture, conflict paths, a symlink marker, inaccessible scanning and date rejection. The actual CLI rejected Dec 1 before loading the launcher or making any request. The first attempt to create the files used an incorrect relative path and ran no tests; the corrected run passed. Synthetic test files are retained in this round's directory. This evidence is about coordination, not economic performance.

**Limitation:** the lock is cooperative and only works for callers using this same guard location. The older launcher and any other collector can bypass it, race the scan, or write under unknown names or outside the lane; aliases, symlinked locations, source clock and execution remain unverified. The scanner deliberately skips sealed/holdout directories. The guard does not ensure successful data acquisition or a correct multi-date grader. Before use, coordinate all workers and inspect for duplicates; don't claim global atomicity. The original R141 grader covers Dec 1 only; a compliant, independently reviewed grader is still needed for any later captures.

## Scoreboard and 750x readiness

| Sport / market | Newly scored independent legs | Model / ask log loss; calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA game winner, R138–140 | 0 | Unknown; no unlocked outcomes or calibrated model | Unknown; no scored selections or authenticated fills |
| Other sports / markets | Not assessed | Unknown | Unknown |

New independent 75–<85% / 85–<95% model-bucket legs: **0 / 0**; hit rate and CI unavailable. The previously exposed selected Nov 13–15 mixed-sport reference is n=473, model/ask log loss about **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; it is not this round's OOS evidence. Existing exposed sport/market figures appear in [R848](../../../round_848/REPORT.md) and cannot be treated as newly scored or pooled blindly.

Round-built 750x+ paper constructions / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Daily totals, valid joint chance, actual payout and haircut remain unknown. Before fees, 750x needs **0.133333%** and 1000x needs **0.100000%** hit probability; the gap to a calibrated joint cannot yet be computed.

## Next drill

At or after Dec 2, 4 a.m. PT, assess each original cohort's full terminal status and use its own guarded grader; independently verify ticker identity, official winner, terms and void parity before any economic claim. R138 and R139's existing graders need review for incomplete-date, receipt-retry and identity behavior; do not infer that a clock gate alone guarantees valid grading. If continuing R140 on an eligible fresh date, coordinate all collectors and use the guard with unchanged source code; its marker records even failed attempts. Capture enough independent dates and build a guarded multi-date scorer before attempting inference. Respect all named seal dates, including r223 and r101/r119.

The 754 then-available top-level reports were mechanically read and hashed (`405b9a1b8d8ad4fde7e9ac7679fa9739b3a17332e0ec2c87310f9d58e368a446`, path-plus-content digest); this is a byte inventory, not substantive individual review of every report. Targeted recent lane and relevant protocols were reviewed. No ticket, bet, order, RFQ, push, sealed-outcome read or protected-service modification occurred.
