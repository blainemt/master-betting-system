# Head coach: round 146 preserved a launcher, not a cash-out result

Round 146 left three overlapping survivor studies without a scheduled observation, an independently issued conditional joint forecast, or a sale-versus-hold score. Its launcher is useful only if an authorized short-job runner actually starts it on time; two same-slot studies run sequentially and the second can miss. This round checked a genuinely expired older cash-out calendar instead of opening another cohort. It found missing evidence, not an edge. Next drill the original fixed December slots and their eventual settlements; do not pretend a launcher is an observation.

**Verdict: NEEDS_FORWARD_DATA for NBA and NFL sell versus hold; NOT_GO for a sell threshold or model promotion.** Confidence is high that the 11 named receipt paths were absent in each of the two documented roots at the local audit time, conditional on the filesystem and clock. It is unknown whether a copy exists elsewhere under another name, whether a bid existed, whether a trade could fill, or whether selling beats holding.

## Old discovery calendar: opportunity passed, no economic score

The original [R6 preregistration](../round_6/PREREG.md) fixed eleven Nov 25, 2026 discovery slots and a two-sided sale-minus-hold question. Its [R9 handoff](../round_9/README.md) documented a second, byte-identical observer root. Our [review plan](PREREG.md) and [coach questions](COACH_PROMPTS.md) were committed as `a36c7500a` before the audit. No new economic cohort or preregistration was opened.

At **6:11 AM PT Dec 1**, the [presence-only audit](slot_audit.json) found all **11/11** scheduled slots elapsed, with **0/11 named receipts** in each of the R6 and R9 roots. Both manifests matched the previously recorded manifest SHA-256 and all four listed source/plan files matched their respective manifest hashes; the two plans named identical slots. A lane-wide scan of direct `round_*/slot_*.json.gz` paths found no additional candidate paths; nested directories, renamed or external copies were not searched. [Audit code](audit_slots.py) reads the fixed plan and sources, checks file existence and names, and does not open receipt contents or game outcomes. Local hashes and a local clock do not prove source authenticity or prove nothing was captured elsewhere.

The **Nov 25 R6 discovery capture is closed and unscorable on the audited evidence**: 11 scheduled opportunities, 11 without a receipt in both documented locations, **0 observed and 0 settled eligible sales**. This is missing capture, not 11 empty books, 11 losing or winning sales, or 11 independent contracts. The R9 observer is a copy of the same study, not an independent cohort. R6's separately conditioned validation plan was not enrolled or tested here. No outcome was read and no retroactive capture was made. Economic tests actually run: **0** of the original two-sided family **m=1**; there is no measured effect, confidence interval, p, BH/BY q, fair joint, realized or paper ROI, or validated `k`. The fee formula, 1¢ sale/entry stress and original game-connected bootstrap remain defined in the prereg, but cannot be computed without eligible observations.

## Existing forward studies — formal status

| Study | Original fixed observation, PT | Status at audit |
|---|---|---|
| [R138](../round_138/PREREG.md), NBA | Dec 1, 7:00 PM | Future; no eligible sale or settlement scored this round |
| [R138](../round_138/PREREG.md), NFL | Dec 6, 4:30 PM | Future; no eligible sale or settlement scored this round |
| [R139](../round_139/PREREG.md), NBA | Dec 1, 7:30 PM | Future; no eligible sale or settlement scored this round |
| [R140](../round_140/PREREG.md), NBA | Dec 1, 7:30 PM | Future; no eligible sale or settlement scored this round |

R139 is nested in R140; these are not independent replications. [R146's handoff](../round_146/README.md) reports no scheduler and warns against running the R144 and R146 dispatcher copies together. This round did not recheck every possible runner and did not launch one. Preserve every failed/missed slot; require native depth, timing, selected-side finality, consistent settlement, and original gates. Score only when the fixed windows and complete finality permit. A contemporaneous public orderbook is not an execution; the original one-contract fee expression is a proxy, not independently verified rounded fees. An independently custodied calibrated joint forecast remains necessary to test `sell_bid > k × fair_remaining`.

## Scoreboard and long-ticket readiness

| Sport / market | Newly graded independent observations | Model vs ask log loss and calibration | Paper ROI at actual ask + fees / +1¢ stress |
|---|---:|---|---|
| NBA combo exits and constituent props/game lines | 0 | Unknown; no conditional model forecast | Unknown / unknown |
| NFL combo exits and constituent props/game lines | 0 | Unknown | Unknown / unknown |
| Other sports and market types | Not assessed | Unknown | Unknown |

The previously exposed selected Nov 13–15 mixed-sport reference is **473 legs / 48 games**, hit/model/ask **89.6% / 79.8% / 90.6%**, model/ask log loss **0.375 / 0.313**. It is not fresh OOS and cannot support a new sport-specific estimate here. New forward graded legs in model 75–<85% / 85–<95% buckets: **0 / 0**; hit rate and fee-adjusted ROI with CI unknown. Round-built ≥750x paper constructs / authenticated maker prices / verified positive-EV tickets / newly settled priced tickets / hits: **0 / 0 / 0 / 0 / 0**. Full-day counts, calibrated joint probability, fill haircut and payout-implied chance for an actual new quote are unknown. Before costs, 750x / 1000x require **0.133333% / 0.100000%** success. No 99%-versus-50% executable gap was established.

**[OURS, OPEN]** Duplicating a fixed-slot observer across directories can make a complete-looking local coverage ledger omit a valid receipt stored in the other root; a predeclared multi-root, identity-matched audit with blinded outcome reads could falsify this by finding no differing classifications across a separately prospectively recorded series. No empirical claim of such a discrepancy is made here. The explicit round-only write restriction keeps playbook and global feature-universe edits outside scope.

Paper only; no bets, orders, RFQs, tickets, venue requests, account calls, protected-service changes, frozen-list or prereg edits, real-bet edits, held-out-set reads, deletions, or push. Zero economic tests were scored: the real-price test remains unfinished.
