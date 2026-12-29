# Head coach: an advisory without an atomic handoff is not a capture fix

Round 145 correctly caught invalid kickoff flags but left the first-manifest race unresolved. This round demonstrated that exclusive creation does not itself preserve first *response completion* order. Next drill: coordinate every prospective writer under a common lock spanning inventory, verified schedules, listing and durable manifest publication; independently review crash recovery and timing before any live use. Do not run an uncoordinated old collector or change R139's frozen protocol.

**Verdict: NEEDS_FORWARD_DATA.** Confidence **high** in the controlled shared-path exclusive-create counterexample, **unknown** about whether any real R139 game was affected, and **unknown** about a betting edge. New economic preregs **0**, prior preregs formally reported **3**, economic tests scored **0**, promotions **0**. The [execution plan](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed as `e515f67ac` before the test. Formal reporting does not close or retire the studies.

## What failed and what a lock can and cannot establish

R139 makes the first completed matching listing authoritative, including an empty selection. In the [controlled fixture](challenge.py), A completed before B but paused before writing; B wrote the same manifest path first using `O_CREAT|O_EXCL`. Exactly one create succeeded, and **the later response B won**. In the aligned fixture, A completed and claimed first and won. Thus **1/1** constructed inverted-order example violated response ordering and **1/1** aligned example did not; these are deterministic counterexamples, not empirical event rates. The [results](results.json) and two small synthetic files are retained.

The other two predefined cases are explicit **in-memory schedule illustrations**, not integration tests of OS locking: one cooperative request-to-claim lock serializes both writers; an uncooperative writer can still win. Four fixture comparisons passed their expected assertions. The original [capture code](../round_139/capture.py) writes exclusive manifests after listing; the [continuation adapter](../round_143/continue_capture.py) inventories separate round directories before requesting and directs new manifests to a separate output directory. Consequently, a single shared-path exclusivity test does not verify cross-directory uniqueness, and independent adapters can evade a lock that they do not honor. The frozen collector was not run or edited, and no concurrency, duplicate, or out-of-order event is claimed to have occurred in any real cohort.

A production-quality prospective guard would require a lock shared and honored by **all** writers, held from a fresh complete cross-directory inventory through completed listing, receipt custody and first-manifest publication. It would need crash-safe recovery, durable writes, identity and clock verification, independent schedule authentication, and a decision on outstanding concurrent requests. This round built no production guard; a lock cannot retroactively prove past custody and cannot protect against an old writer that ignores it. The timing guard's caller attestations remain unverified. No schedule, price, receipt payload, player selection or outcome was examined here.

## Existing studies: formally reported, not scored

| Study | Previously reported frozen discovery sample | Status and original release |
|---|---:|---|
| [R137](../round_137/PREREG.md) | 9 players / 1 game | Sealed through Dec 9 noon PT and compatible finality; 30 games / 100 players needed for discovery inference. |
| [R138](../round_138/PREREG.md) | 8 players / 1 game | Sealed through Dec 30 noon PT and compatible finality; validation has its original separate gates. |
| [R139](../round_139/PREREG.md) | 9 players / 1 game | Discovery sealed through Dec 30 noon PT and full compatible finality; validation until discovery completion, Feb 17 2027 noon PT and compatible finality; the 2027 holdout remains untouched. |

Counts are prior reports, not newly verified settlement. Each original protocol governs its own scoring, including bidirectional tests, game-clustered CIs, multiple-testing corrections, fees `0.07*p*(1-p)` and +1¢ price stress. No outcomes were read; no new effect size, CI, calibration, log loss, Brier or paper ROI is available. P4/R101 and P5/R119 remain sealed at least until Dec 22 8 AM PT and original completion/finality gates. R119 also requires a real independent schedule audit; none was invented. Earlier metadata coverage limitations are documented in [R145](../round_145/REPORT.md).

## Scoreboard and parlay readiness

| Sport / market | New settled independent observations | Model / Kalshi ask log loss, calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| NFL receptions, R137–R139 | 0 | Unknown; outcomes sealed | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

No new 75–<85% or 85–<95% bucket results exist. Prior exposed selected Nov 13–15 mixed-sport real-leg reference: **n=473**, model/ask log loss **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; this is context, not a new OOS score. Round-built ≥750x paper candidates / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide totals, calibrated joint chance, actual payout-implied chance and fill haircut are unknown. Gross pre-fee break-even is **0.133333% at 750x** and **0.100000% at 1000x**; distance from a calibrated joint is unknown. No bets, orders, RFQs or venue tickets were placed.

The shared scoreboard was appended in the workspace. It contains other lanes' uncommitted edits, so this round's separate [scoreboard entry](SCOREBOARD_ENTRY.md) is committed without including those unrelated changes. Fixture output was independently checked against the retained synthetic files. Local commits only.
