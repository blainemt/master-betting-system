# Head coach — better custody is not a market win

Round 140's guarded grader was the right handoff, but it accepted a selected cohort without independently reconstructing game identities or rung selection. The drill this round checked those facts against the preserved pregame responses; all four selected CBB total books pass the documented checks. This reduces a concrete selection-risk gap, but it is **not a scored economic test** and cannot validate the scenarios. The next drill is to score the frozen four-game pilot only after its time gate and exact venue finality checks, then run a genuinely independent, multi-date price test when the lane's cohort limit permits.

**Verdict: NEEDS_FORWARD_DATA.** No promotion, no new research hypothesis, no new cohort, and zero inferential or economic outcomes scored. The [coaching prompts](COACH_PROMPTS.md) and [implementation protocol](PREREG.md) were committed as `f1b2f7403` before these checks. The Dec 1 close-as-many order prevents opening a new cohort while R135/R136 and R139 remain unresolved. This cycle closes one previously registered, empty cohort and opens zero.

## Prior-cohort status

- **R138 CBB short rest: formally retired unscored.** Its one-shot capture had zero eligible priced observations. It has no contract to settle and no further enrollment under its original protocol. Its Dec 5 outcome restriction and separately sealed replication remain intact; neither was inspected. Retirement is an empty-cohort closure, not evidence for or against fatigue.
- **R135/R136 NHL totals: WAITING / source-blocked.** Nine exposed discovery contracts lack the prescribed final venue and independently explicit actual-start evidence. Do not weaken those guards or rerun the same blocked retrieval unchanged.
- **R139 CBB early-tip totals: WAITING.** Four unique pilot games and their pregame native books are frozen. The games had not begun at this round's review. The pilot settlement gate is noon PT Dec 2, all exact markets must be terminal, and the original rules and source requirements still apply. The Dec 2–24 discovery/validation/holdout data were not accessed. The pilot is not independent confirmation.

## Pregame-only reconstruction

The [audit](audit_pregame.py) reads the seven retained compressed R139 response bodies and checks their saved SHA-256 hashes and lengths. Listing responses have empty continuation cursors. Independently matched two native winner-team names to one pregame ESPN event using location, short name or abbreviation, then matched the native winner and total event suffixes. For each of the four selected contracts, it independently checked the closest eligible listing YES ask to 50¢ with the original ticker tie-break, the saved rule text and subtitle, exact order-book URL, response receipt time, bid-derived asks and visible sizes. All **48 per-game checks passed**; [results](audit_results.json) give each check. The check concerns saved bytes, not provider completeness, authenticated capture provenance, actual start, execution or final settlement. The event linkage is supported by names, date and event suffix but is not an independent venue settlement audit.

| ESPN game | Eligible listing rungs | Scheduled time after book receipt |
|---|---:|---:|
| Boston College–Georgia | 21 | 755.240 minutes |
| UNC Greensboro–VMI | 14 | 815.231 minutes |
| Southern Indiana–West Georgia | 14 | 395.224 minutes |
| Vassar–Bryant | 13 | 815.215 minutes |

The minimum preregistered buffer was 95 minutes. Source metadata are assertions stored alongside the response bytes; hashes detect subsequent byte changes, but do not prove that a response came from the declared server or that the book remained available. The audit does not establish ESPN schedule completeness or discover later rescheduling. A source count of 164 winner and 56 total events is not a completeness guarantee. R140's grader checks a generic completed flag; independent review must also rule out cancellation, fair-price settlement and revised starts, and authenticate venue contract results before scoring. Do not derive a venue result from the ESPN score.

## Scoreboard and parlay readiness

| Sport / market | New settled independent forecasts | Model vs ask log loss / calibration | Paper ROI at sized ask plus fee / +1¢ |
|---|---:|---|---|
| CBB full-game totals, R139 pilot | 0 | Unknown; two fixed market-derived scenarios, no outcomes | Unknown / unknown; no settlement |
| CBB full-game totals, R138 | 0 | Unknown; empty cohort retired | Unknown / unknown |
| NHL totals, R135/R136 | 0 | Unknown; missing qualifying evidence | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

R139 has four preplanned family slots and **0/4 scored**. With one pilot date, its planned 30-game/10-date inference gate cannot be met: effect sizes, 95% CIs, p-values and BH/BY q-values remain unavailable; bookkeeping p=1 for non-estimable slots is not a result. Fee proxy is `0.07 × ask × (1−ask)`; stress adds 1¢ and recomputes it, and venue rounding is not authenticated. R139's opposite YES/NO screens are incompatible hypothetical scenarios on the same game, and neither survives its +1¢ screen. No trained probability, incremental model-vs-market score, 75–85% or 85–95% calibration bucket, or 99%-versus-50% claim is available.

The previously exposed selected mixed-sport reference remains **473 legs, model/ask log loss 0.375/0.313, hit/model/ask 89.6%/79.8%/90.6%**; this is not an independent CBB pilot result and its ROI is not inferred here. Round-built ≥750x paper constructs, authenticated maker quotes, demonstrated positive EV, settled tickets and hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, calibrated joint chance, actual fill price and haircut remain unknown. Gross 750x and 1000x break-even chances are **0.133333%** and **0.100000%** before further costs.

**Proposed original claim [OURS, OPEN; untested]:** an early Eastern-clock total's mispricing might depend on whether both teams' local body clocks and prior travel align, with either higher or lower totals possible. A later separately preregistered study must use prospectively received travel and schedule data, compare both directions against timestamped sized native asks, preserve independent date splits, game/date clusters, full-family BY, venue fees and +1¢ stress, then validate on sealed forward data. Novelty across all lanes has not been established. The claim is a proposal, not a new preregistered cohort; the shared playbook is outside this round's allowed write scope.

No network requests, Firecrawl credits, bets, orders, RFQs, tickets, model changes, protected-service modifications, frozen-list edits, sealed-outcome reads, or pushes. Shared scoreboard changes from other lanes were not staged or committed.
