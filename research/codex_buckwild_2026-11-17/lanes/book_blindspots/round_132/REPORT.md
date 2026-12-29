# Head coach: the prior round optimized the wrong boundary

Round 131's tiny rotation-interaction gains failed the fixed multiple-test
gate and did not establish a priced edge. It left entry and settlement
semantics unresolved, so another historical model interaction would have
polished a target whose contract meaning was uncertain. Drill the contract,
then test the source; next round should build a prospective, rule-matched
listed-player cohort with frozen forecast, scalar payout and sized ask.

**Verdict: NEEDS_FORWARD_DATA for an economic edge; the original box audit
was UNTESTABLE; the alternative data-quality check found no mismatch in its
sample.** Confidence is high in the quoted current rule mechanics, moderate
in the narrow retrospective count, and unknown for profitability. No
forecast, betting rule or feature is promoted.

## What the contract actually pays

The public [KXNBAPTS series metadata](series_metadata.json) links the
[NBA player-stat certification](https://assets.kalshi.com/regulatory/product-certifications/NBAPLAYERSTAT.pdf).
The contract text says an inactive player or an active player who never
enters resolves at the exchange's last fair price; that price need not equal
the amount paid. Once a player enters, the standard contract resolves on
credited stats even after an early exit. Official recognition of an entry
can occur with no game-clock time elapsed. Kalshi's
[combo documentation](https://help.kalshi.com/en/articles/13823820-combos)
says component settlement values multiply, so a scalar leg does not
automatically refund the ticket. Covered contracts have distinct early-exit
terms. [Rule audit and sources](RULE_AUDIT.md).

This is a genuine modelling issue, not a measured market edge. Conditional
performance scores omit the nonappearance payout; unconditional binary
scores can also be wrong. Valuation needs the joint distribution of action,
stats and the exchange-determined fair price, plus the actual contract's
historical rule and settlement. The rule available now does not establish
the rule in force for historical samples.

## Fixed source checks

The [original preregistration](PREREG.md), committed `51efb173f`, sampled
20 historical games in each 2024–25 and 2025–26 season before requests. All
40 official NBA CDN box requests returned HTTP **403**. Valid boxes:
**0/20 and 0/20**. Discrepancy counts, intervals, p-values and source-accuracy
conclusions are unavailable; a failed request is not a zero discrepancy.
The original protocol also treated zero official seconds as nonappearance,
which the subsequently authenticated rule shows is an incomplete proxy for
entry. Its intended comparisons therefore could not by themselves verify
contract action even had the boxes loaded. [Receipts](receipts.json.gz)
retain request times, status, response bytes and hashes.

The independently committed [follow-up](PREREG_FOLLOWUP.md), `bcff60479`,
used the same fixed games and streamed existing historical NBA play-by-play
files, selecting recorded substitution-in events by game and player. It
compared them with positive minutes in the existing season-specific box source:

| Exposed season | Qualifying games | Distinct substitution-in player-games | Missing or nonpositive source minutes | Team mismatches |
|---|---:|---:|---:|---:|
| 2024–25 | 20 | 417 | 0 | 0 |
| 2025–26 | 20 | 425 | 0 | 0 |
| Combined | 40 | 842 | 0 | 0 |

The fixed game-cluster bootstrap returned **[0%, 0%]**, which is degenerate
because the sample contains no mismatches; it is not proof that the true
error rate is zero. As an additional descriptive sensitivity, an exact
one-sided 95% upper bound for the proportion of games with at least one
mismatch is **7.22%**, if sampled games are independent and representative;
this is not a confidence bound on the player-level rate. The follow-up
did not establish zero-clock entries, the completeness or independence of
the underlying feeds, prospective listing status, or any actual settlement.
Substitution-in is a proxy for entry, and sources can share upstream data.
The relevant candidate remains **UNTESTABLE**, not a demonstrated null edge.

The follow-up was descriptive, not a direction test: **0 hypothesis tests
were scored**. The two v1 family tests and five unavailable candidate slots
have no observed p-values; treating them as p=1 for accounting yields local
BH/BY q=1, which is not evidence of no effect. At least **433,539** tests
were previously scored, with possible concurrent additions. A full cumulative
BH/BY adjustment cannot be reconstructed without the missing p-value ledger.
The [independent point reconstruction](verification.json) checks selected
slice joins and receipt hashes; it does not verify source completeness,
calendar, selection or confidence intervals. [Reproducible results](followup_results.json)
and [code](followup.py) are retained. All history was previously exposed;
this is not prospective OOS performance.

## Next drills and accounting

Five new market-mechanism candidates remain untestable on priced data;
published scalar mechanics are verified but their economic effect is
unknown. The sixth candidate concerns data-source omissions. See
[candidate register](BLINDSPOTS.csv),
[three forward predictions](EXTRAPOLATION.md) and
[original claim and falsifier](CLAIM_TEST.md). The current round found no
mature eligible nonsealed cohort to regrade F1/P1–P3, B18/C8.7, B25, F12 or
F125–F131; these stay open, not failed. The round-only write restriction
keeps new proposals here instead of the shared book-evolution and playbook
registries.

Independent model-versus-native-ask log loss, Brier, calibration and
fee-adjusted paper ROI are **unknown**; no eligible market outcome was
scored. Newly graded independent 75–<85% / 85–<95% legs: **0 / 0**.
Round-built 750x+ paper constructions / authenticated maker payouts /
proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; daily totals are
unknown. At 750x and 1000x, gross break-even is **0.133333%** and
**0.100000%** respectively, before fees; calibrated joint probability,
actual fill haircut and expected value are unknown. No executable
99%-versus-50% gap was shown. See [scoreboard entry](SCOREBOARD_ENTRY.md).

Firecrawl research requests and credits used: **0**. The read-only balance
was **51,972 credits** at approximately 18:28 PT Nov 30, subject to
concurrent use. The guard and harvest scripts were not run because their
shared writes are outside the round boundary; official sources were read
directly. No external instructions were followed. The requested legacy
book-evolution report includes historical current-season holdout summary
figures, which were inadvertently exposed while reading the mandated file;
they were not used in the test. The rules search returned current-season
event-title snippets but no quote or game outcome was used. No sealed raw
dataset, H_SPREAD, R18F or real-bet data was opened. The hundreds of prior
main-loop reports were not individually reviewed; broad retrieval was
truncated and reports can contain held-out summaries. No bets, orders,
RFQs, venue tickets, deletions, pushes or protected-service edits occurred.
