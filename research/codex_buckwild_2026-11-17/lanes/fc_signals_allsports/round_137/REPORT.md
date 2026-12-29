# Head coach — stop accepting a public split with no pregame receipt

Round 136 correctly refused to score NHL totals without verified final settlement and actual start times. But it produced no scored price test. This round rotated to CBB under the head coach's real-Kalshi-price priority and preregistered a two-direction public-split economic test. It also did **not** produce a scored price test: the selected Firecrawl records fail the receipt gate before a quote can be paired. Next drill: find a genuinely first-received CBB team signal and a native sized ask on permitted dates; do not re-run these same backfilled close rows or substitute a sportsbook price. If no such signal exists, run a distinct preregistered priced hypothesis rather than another historical box-score replay. Keep all sealed forward pools closed.

**Verdict: NEEDS_FORWARD_DATA for both follow and fade.** Confidence is high in the bounded database counts and the absence of eligible stored receipt timestamps in this selection; the economic effect, forecast quality and eventual tradeability have unknown confidence. No model change is promoted. The [coaching](COACH_PROMPTS.md), [blind spots](FEATURE_UNIVERSE.md), and [preregistration](PREREG.md) were committed as `99d148a27` before this round's target signal read. The Oct 21–Nov 23 windows have been explored before and cannot independently validate an edge.

## CBB moneyline F3 custody funnel

The study joined stored CBB schedules to moneyline consensus on exact stored sport and game key, restricted by PT game date in SQL. It grouped each source/game/scrape and required exactly one home and one away record and exactly one side with at least 70% of tickets. This is a source-record check, not independently verified event identity. Every returned group was `actionnetwork_close`.

| Sequential filter | Discovery Oct 21–Nov 15 | Validation Nov 16–23 |
|---|---:|---:|
| Source/game/scrape groups | 592 | 311 |
| Exactly one home and one away | 558 | 310 |
| Exactly one ticket-heavy side | 527 | 289 |
| Parseable, matching schedule and consensus time | 527 | 289 |
| Both marked scraped before tip | **0** | **0** |
| Eligible signal + exact sized native asks + verified final settlement | **0** | **0** |

An independently written SQL check also found **527/527** discovery and **289/289** validation timed heavy-side pairs had stored scrape times later than scheduled tip. A stored scrape can reflect a later refresh, so this does **not** prove the information was unavailable earlier; it means these retained records do not prove earlier possession. Matching `scraped_before_tip=0` independently blocks them under the preregistered rules. The close-only restriction additionally requires a quote within five minutes before tip; with no qualifying stored receipt, no quote can pass both conditions. Source coverage gaps, incorrect schedules, earlier captures elsewhere, and provider revisions remain unresolved. These records do not prove the absence of a market opportunity.

The [study](study.py), [results](results.json), and independent [verification](verification.json) use bounded read-only queries and do not load outcome rows. The verifier checks pairing and the time gate, not provider source vintage, game identity, order-book depth or settlement. Because no signal passed, the study made **no Kalshi quote or settlement query**. It did not test actual executable asks or reconstruct native settlement; the round therefore missed the requested scored economic test. No Firecrawl credits were spent.

Four directional/split economic tests were planned; **0 of 4 were estimable**. With no graded observations, effect sizes, ROI, stress ROI, CIs and p-values are unavailable; assigning unavailable slots p=1 for bookkeeping yields no inference and does not make the tests zero-effect results. There is no model forecast to compare against an ask. Prior provider-price results in round 9 are exposed, lack native Kalshi asks and cannot fill this gap.

## Scoreboard and parlay readiness

| Sport / market | Independently forecast, native-priced, settled legs | Model / ask log loss, Brier and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| CBB moneyline, public-split follow and fade | 0 | Unknown | Unknown / unknown |
| NFL, NHL, CFB, NBA, MLB and other markets | Not newly assessed | Unknown | Unknown |

The previously exposed Nov 13–15 selected mixed-sport reference is n=473, model/ask LL **.375/.313**, hit/model/ask **89.6%/79.8%/90.6%**; it is not a CBB-specific result and is not fresh OOS evidence. Independent graded model legs in 75–<85% / 85–<95% buckets: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket counts, actual maker payout, fill haircut and joint probability are unknown. Gross 750x / 1000x break-even is **0.133333% / 0.100000%** before fees; the gap to a validated joint forecast is unknown. No 99%-versus-50% executable gap was demonstrated.

**Original claim [OURS, OPEN]:** CBB public-split observations retained only after tip may disproportionately miss the decisions where pregame signal and displayed depth actually coexisted; the bias in measured returns could point either way. Falsify in a separately preregistered cohort of immutable first-receipt records and contemporaneous exact-side native sized asks, comparing retained versus missing/refreshed cases without conditioning on outcomes. Specify discovery, validation and a new sealed period, game/date clustering, both signs, BY across all endpoints, fee `0.07*P*(1-P)`, +1¢ stress and venue-compatible terminal settlement. This is a proposal, not an established result; novelty across other lanes is unverified. Shared playbook and global feature-universe files are outside this round's authorized write scope.

Paper only. No bets, orders, RFQs, venue tickets, protected-process changes, forward holdout reads, data deletions or pushes.
