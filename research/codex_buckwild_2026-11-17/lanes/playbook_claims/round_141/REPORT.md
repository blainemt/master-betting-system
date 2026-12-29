# Head coach: stop mistaking more quotes for more games

Round 140 correctly kept outcomes sealed and explained the middle payoff, but it did not quantify the overlap among the three frozen cohorts or establish an economic result. This round shows that **all three cohorts cover the same 47 recorded game IDs**. Drill the original grading gates, then measure settlement against the actual saved asks; do not treat reselected rungs from the same games as independent evidence.

**Verdict: NEEDS_FORWARD_DATA; no promotion.** This is a preregistered quote-only custody audit, not a settled economic test. The earlier coaching board and [plan](PREREG.md) were committed as `28e960135` before the audit. Confidence is high in the exact-identifier counts, independently spot-checked below; it is unknown whether those identifiers all map to the intended physical games or compatible official rules. No outcome, calibrated probability, new economic effect size or confidence interval was obtained.

## What overlaps

The [audit script](overlap.py) extracts only game, event and ticker identifiers and pair membership from the existing quote-only frozen cohorts; [results](overlap.json) include SHA-256 hashes. A separate short calculation independently reproduced the per-cohort game counts, maximum entries per game, three-way game overlap and 40 shared R138/V3 tickers. It did not independently verify every event or ticker intersection.

| Frozen cohort | Entries | Unique recorded games | Unique events | Unique tickers |
|---|---:|---:|---:|---:|
| R137 spread/total | 94 contracts | 47 | 94 | 94 |
| R138 spread/total | 92 contracts | 47 | 92 | 92 |
| R139 V3 totals | 94 pairs | 47 | 47 | 188 |

| Cohort pair | Shared game IDs | Shared event IDs | Shared ticker IDs |
|---|---:|---:|---:|
| R137 / R138 | 47 | 92 | 1 |
| R137 / R139 V3 | 47 | 47 | 0 |
| R138 / R139 V3 | 47 | 45 | 40 |

Every R139 V3 game appears twice: 94 pairs across 47 recorded games, maximum two pairs per game. Combining the cohorts would not create 47 new game dates per cohort. Cluster by independently authenticated physical game when scoring; multiple snapshots, paired contracts and shared tickers cannot be treated as independent games. One calendar date remains one date even when the ticker count grows. Event/ticker intersections reflect exact recorded IDs, not proof of identity, simultaneous fills, or settlement compatibility. R138 has two failed book batches and a selection tie-break defect and is permanently excluded from inference under its own protocol.

## Existing registrations formally reported

| Registration | Original status and next gate |
|---|---|
| [R137 CBB width](../round_137/REPORT.md) | 94 contracts, four economic slots unscored. No outcomes before **Dec 2 04:00 PT**, all terminal, and independent event/official-rule verification keyed to the cohort. One date cannot satisfy the original 10-date inference gate. |
| [R138 CBB balanced width](../round_138/REPORT.md) | 92 contracts, four economic slots unscored. Same embargo and verification conditions; any eventual score is descriptive only because its own inference gate failed. |
| [R139 V3 nested totals](../round_139/REPORT.md) | 94 pairs, two settlement slots unscored. Same embargo, all-terminal condition and independent official-rule/identity review keyed to its cohort hash. This is an exposed date, not independent validation. |
| [R139 V1 and V2](../round_139/REPORT.md) | V1's literal-rule filter selected zero pairs; V2 requested zero target books. Neither has enrolled contracts to settle, and zero selection does not prove efficiency. |

**Accounting:** zero new economic preregistrations, zero new frozen cohorts, zero settlement tests scored, and three existing unscored registrations formally reported. This document and the precommitted audit plan do not count as a scored economic test. Ten planned slots across R137, R138 and R139 V3 remain unscored; p=1 placeholders in earlier protocols are not observed p-values. R137/R138 and R139 V3 retain their original separate multiplicity families and both-direction procedures. The scoring-required economic test could not run without breaking the embargo or changing a frozen protocol.

## Scoreboard and parlay readiness

| Sport / market | Newly settled independent legs | Model / ask log loss and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| CBB spreads and totals | 0 | Unknown; no independent frozen model forecasts or permitted settlement | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

Previous mixed-sport selected Nov 13–15 reference: 473 legs; model/ask log loss **0.375 / 0.313**, observed/model/ask **89.6% / 79.8% / 90.6%**. It is not this cohort or an independent round-141 score. There were **0** new 75–<85% and **0** new 85–<95% graded forecast legs. This round built **0** 750x+ paper constructs, observed **0** authenticated combo fill prices, and settled **0** such tickets for **0** hits; whole-day totals are unknown. Gross payout-implied chance is **0.133333% at 750x** and **0.100000% at 1000x**; calibrated joint chance, actual fill haircut and EV gap are unknown. A scoreboard entry is provided [locally](SCOREBOARD_ENTRY.md).

## Next drill

After the original embargo, authenticate the game mappings, full official settlement terms, nonbinary/fair-price cases and terminal status without exposing partial outcomes; only then grade under each original protocol. If those checks cannot establish all-terminal status without exposing results, keep the cohort sealed. R138 is descriptive only. Build independent dates and independently frozen forecasts before proposing a separately registered validation; don't pool these three as independent samples. An [OURS] crowding-versus-middle-return idea and falsifier are in the plan as an **unregistered sketch**, not a new test or established claim. C1.8 stays OPEN / SPEC; no model feature is justified.

The explicit round-only boundary precludes shared playbook, registry, integration, feature-universe, class-outline and engine edits; [handoff](PLAYBOOK_HANDOFF.md) records the pending reconciliation. Background files and the main-report archive were accessed, but the full archive was not substantively reviewed and novelty was not established. This audit did not access the named protected raw pools or selected outcomes. No bets, orders, RFQs, venue tickets, deletions, protected-service changes or pushes occurred.
