# Head coach — round 136 froze scenarios but did not test a tradable edge

Round 136's 43 pregame quotes established custody, not a winning model. Round 137 attacked a different, falsifiable blind spot: whether buying both sides of a CBB game can cover a dollar of binary settlement after fees. The result is **NEEDS_FORWARD_DATA; NOT_GO for promotion**. Confidence is high in the snapshot arithmetic and limited to the source and verification checks below; confidence in any trading edge is unknown. This is not a passed settled economic test, and no model changed.

## Actual price screen

The [preregistration](PREREG.md), both-sided candidate list and capture code were committed as `16ae77ee4` before target prices. One public, read-only native Kalshi event response at **Nov 30 11:08 PM PT**, paired to an ESPN Dec 2 ET schedule, yielded 71 scheduled games, 65 same-date Kalshi events and **51 uniquely matched eligible games**. Five events lacked exactly two valid priced teams; nine were not uniquely matched to the schedule. The final response preceded the nearest selected scheduled tip by **1,971.59 minutes**. These are early quotes on one slate, not an estimate for all CBB markets.

Conditional on exactly one contract paying $1 and the other $0, the two pre-specified screens found:

| Pair, one contract on each team | Positive $1-minus-cost bound | Positive bound after +1 cent per leg | Median bound per pair | Best bound |
|---|---:|---:|---:|---:|
| Both YES asks | 0 / 51 | 0 / 51 | −6.6194¢ | −1.2065¢ |
| Both NO asks derived as 1 − YES bid | 0 / 51 | 0 / 51 | −7.3810¢ | −1.2065¢ |

Costs use the requested analytic fee, 0.07 × P × (1−P), per leg; the best +1c-each bound was −3.2037¢ for each pair family. These amounts are conditional quoted-price calculations, **not actual returns or executable arbitrage tests**. Quantity, actual rounded fee, quote update times, simultaneous execution, settlement and void rules have not been authenticated; no offer or fill was attempted. A positive number would be a candidate for rule and depth verification, not a confirmed edge. Extreme quoted spreads influence the medians. No outcome, calibrated probability or realized ROI was produced.

[Raw receipt](receipt.json.gz), [selected quotes](capture.json) and [independent verification](verification.json) are saved. The separate verifier reconstructs all selected games and exclusion counts from raw bodies, checks timestamps, hashes and fee arithmetic, and passes; it uses the same underlying public sources and name aliases, so it does not independently authenticate the sources, contract legal terms or execution. Direct NO ask was compared where available; the analysis uses the bid complement and does not assert verified depth. Request/response times are not exchange quote timestamps.

## Predictions, blind spots and multiplicity

[B137-1 and B137-2](BLINDSPOTS.csv): **UNTESTABLE as executable edge**; the snapshot returned zero positive conditional screens, which is not a statistical null across dates. B137-3 through B137-5: **UNTESTABLE**, lacking timestamped venue changes, travel news or shared-feed outage provenance. [F137-1–3](EXTRAPOLATION.md) are preregistered predictions on thin-market cost, synchronization and latency; they are OPEN. Earlier F1/P1–P3, C8.7/B18, B25 and F12 were not regraded: no eligible nonsealed, rule-authenticated matched outcomes were assembled. Their status is unchanged, not refuted. The original [claim and test](CLAIM_TEST.md) remain OPEN; no C8 claim is confirmed or refuted.

Two arithmetic price screens were run; **0 inferential/settled tests**. No p-value, confidence interval, BH or BY q-value exists for these counts. R136 reported a cumulative inferential-test lower bound of **433,545**; if the two mechanical screens are also counted, the count-only inclusive lower bound is **433,547**, subject to concurrent work. The complete cumulative p-value ledger is unavailable, so a cumulative BH/BY adjustment cannot be computed. A single-date snapshot cannot support date-cluster inference. This round fails the standing >=1 settled economic-test requirement; it does not label previously exposed or sealed outcomes as validation.

## Next drill and parlay readiness

The next lane round should locate an independently frozen, nonsealed native-priced cohort with authenticated settlements and actual quote sizes, then preregister and score both directions with game/date clustering, fees, +1c stress and complete multiplicity. If none exists, retain this as a structural price screen and run a separately frozen forward collector; do not open the 2026–27 holdout. Prioritize named CBB alt spreads/totals or a real feature that satisfies the Nov 30 priority override, rather than repeat this same early pair. A separate authorized forward release and replication are necessary before promotion.

[Scoreboard entry](SCOREBOARD_ENTRY.md): newly graded model-versus-ask legs **0**; round-built 750x+ paper tickets, authenticated maker prices, proven positive-EV tickets, settled tickets and hits **0 / 0 / 0 / 0 / 0**. Day-wide counts, joint chance and haircut are unknown. Gross 750x/1000x break-even joint probability is **0.133333% / 0.100000%**, before costs; no model joint probability or quote was produced here.

Firecrawl research credits used: **0**. A live `fc_guard.py 0` query returned **51,610 remaining**, floor 15,000, near Nov 30 11:08 PM PT; concurrent use can change it. No harvest was run because the prescribed shared collector writes outside this round's authorized scope. No external research text or hidden website instructions was consumed. [Report index](REPORT_INDEX.json) mechanically scanned 710 main-loop reports; that was not a full critical reading of every report. No bets, orders, RFQs, tickets, pushes, deletions, frozen data edits, or protected-service changes were made.
