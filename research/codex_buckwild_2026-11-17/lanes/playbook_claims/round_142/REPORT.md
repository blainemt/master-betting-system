# Head coach: counting overlap did not make the grader safe

Round 141 correctly showed that three CBB cohorts reuse the same 47 recorded game IDs, but it left the required no-partial-outcome gate unverified. This round tested the R137 grader using invented contracts and found that it decodes results before checking whether all selected markets are terminal. Drill the independent all-terminal, identity and rule review before any actual settlement request. R138 has a stronger certificate field, but the same post-request decoding pattern; a checked box is only as good as its independent evidence.

**Verdict: NEEDS_FORWARD_DATA; no model promotion.** Five synthetic checks passed their stated assertions, including demonstration of the partial-read hazard; no real market outcomes were requested or read. Zero settlement tests were scored, zero new economic preregs or frozen cohorts were opened, and three existing cohorts are formally reported below. Confidence is **high** in the observed local code behavior and quote-side counts; **unknown** in actual official settlement, executability and returns.

## What was tested

The [committed plan](PREREG.md) and [coach's prompts](COACH_PROMPTS.md) preceded the checks in commit `73cb8c6be`. The [harness](check_grader.py) imports the unchanged R137 grader, supplies only invented rows and mocked HTTP responses, and uses a separate synthetic directory. Two runs produced identical [results](synthetic_results.json). The repeat does not independently validate the test's assumptions.

| Synthetic scenario | Requests / decoded result objects | Observation |
|---|---:|---|
| Before embargo | 0 / 0 | Refused before any request. |
| Missing certificate | 0 / 0 | Refused before any request. |
| Wrong cohort hash | 0 / 0 | Refused before any request. |
| One open among three synthetic markets | 3 / 3 | Refused to write a score, **after decoding** the terminal markets' result fields. |
| All terminal, including one synthetic void | 3 / 3 | Produced output; excluded the void; four side ROIs and +1¢ stresses matched independently computed formulas on the two binary rows. |

The mixed-status fixture establishes a **possible internal partial-result exposure**, not that any real protected result was exposed or that a partial output file was written. R137's certificate checks identity, thresholds and terms, but has no independent all-terminal field. R138 additionally requires `all_terminal_checked_without_outcome_access`, yet both scripts fetch and decode result-bearing objects before their own completeness check. The reviewed behavior is deterministic for the fixture; a real source or separate terminal-status audit was not tested. Do not invoke either grader on the real cohort until the original embargo has elapsed **and** all contracts have been independently certified terminal without exposing individual results, identities and official settlement rules have been checked against the frozen cohort hash, and the execution/fee limitations below are resolved. If terminality cannot be established without exposing outcomes, keep the cohort sealed. The existing grader files and preregs were not changed. The first harness import inadvertently created an untracked Python bytecode cache in R137, outside the round-only directory; it was left in place under the no-deletion rule. The harness now disables bytecode creation.

## Price stress and fees

Counting quote-side prices only, without reading outcomes, produces:

| Cohort / market | YES observations / +1¢ above 99¢ | NO observations / +1¢ above 99¢ |
|---|---:|---:|
| R137 spreads | 47 / 3 | 47 / 2 |
| R137 totals | 47 / 4 | 47 / 0 |
| R138 spreads | 47 / 1 | 47 / 0 |
| R138 totals | 45 / 2 | 45 / 2 |

These are side observations, not independent games; 14 in total become 100¢ under the fixed +1¢ shock. The grader includes them in its stress calculation. Kalshi's [limit-order help](https://alpha.kalshi.com/pro/help/default-order-behaviors) describes limits clamped between 1¢ and 99¢, so a 100¢ stressed price should not be described as an executable quote without market-specific verification. The original protocol did not specify an exclusion: preserve its calculation and separately label a feasible-price sensitivity and its denominator rather than silently changing it. No profitability is inferred from the count.

R137/R138 also preregistered an **unrounded fee proxy**. The general [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) specifies rounding and notes product-specific terms; its formula and example table warrant checking against the actual dated contract and order granularity before treating a proxy ROI as realized executable ROI. Do not retroactively substitute a different fee rule for the frozen primary analysis. Report an explicitly labeled sensitivity once the applicable fee is authenticated.

## Existing registrations formally reported

| Registration | Status and next gate |
|---|---|
| [R137 CBB width](../round_137/REPORT.md) | 94 contracts, four planned economic slots unscored; 47 games on one date. Not before Dec 2 04:00 PT, all terminal, independent identity/rules; one date is descriptive only. |
| [R138 CBB balanced width](../round_138/REPORT.md) | 92 contracts, four slots unscored; failed book batches and tie break permanently preclude inference under its protocol. Same embargo and independent checks; any future score descriptive only. |
| [R139 V3 CBB totals](../round_139/REPORT.md) | 94 pairs, two settlement slots unscored across 47 games on the same exposed date. Same embargo plus independently authenticated identity and official rules keyed to cohort hash. No new replication. |
| [R139 V1/V2](../round_139/REPORT.md) | No enrolled pairs or target books respectively; no settlements to score. This says nothing conclusive about market efficiency. |

The ten R137/R138/R139 V3 settlement slots remain unscored. This round runs **m=0 economic hypothesis tests**; BH/BY is not applicable to its procedural checks. Existing p=1 placeholders represent missing tests, not observed probabilities. C1.8 remains OPEN / SPEC: the CBB adaptations do not change its frozen NBA/NFL/NHL test. No economic CI or model advantage exists for this round.

## Scoreboard and next drill

| Sport / market | Newly settled independent contracts | Model / ask log loss and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| CBB spreads and totals | 0 | Unknown; no independent frozen model forecast or permitted settlement | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

The previous selected Nov 13–15 mixed-sport reference is 473 legs, model/ask log loss **0.375 / 0.313**, observed/model/ask **89.6% / 79.8% / 90.6%**; it is not this cohort. This round built **0** 750x+ paper tickets, authenticated **0** combo payouts, and settled **0** with **0** hits; day-wide counts are unknown. Gross payout-implied chance is **0.133333% at 750x** and **0.100000% at 1000x**; calibrated joint and actual fill-price EV are unknown.

After Dec 2 04:00 PT, obtain a separately evidenced all-terminal certification that does not expose outcomes, verify identity, exact rules and relevant fee/price terms, and only then score each cohort under its original protocol plus clearly labeled sensitivities. If those prerequisites cannot be satisfied, keep it sealed. Do not create another frozen cohort while these remain unscored. The [playbook handoff](PLAYBOOK_HANDOFF.md) records the candidate new idea; no shared playbook, registry, feature universe or model files were edited because the round-only scope excludes them. The shared scoreboard was appended but has unrelated concurrent changes and is not included in this round's commits. The full main-report archive and all current literature/lane reports were not exhaustively reviewed; no novelty claim is made. No bet, order, RFQ, venue ticket, deletion, protected-service change or push occurred.
