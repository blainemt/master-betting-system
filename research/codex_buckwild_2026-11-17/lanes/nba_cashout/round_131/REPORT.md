# Head coach: a clean-looking survivor price is useless if the evidence is not synchronized

Round 130 could not turn a synthetic pair forecast into a sale decision; it lacked a real bid, a simultaneous clock and proof that a leg had officially won. Repeating the same historical pair calculation would not fix that. This round drills the measurement gate: expose which synthetic plans the existing capture-only collector accepts, and exercise a separate offline sale-depth evaluator. Next drill must connect a reviewed adapter to independently witnessed source records and a scheduled, fixed roster; synthetic success is not a trading signal.

**Verdict: NOT_GO for a sell rule or model promotion; NEEDS_FORWARD_DATA for NBA and NFL sale economics. Confidence high in these limited fixture results, unknown in any cash-out advantage.** [Preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `bde399385` before the tests. No live calls or trades were made.

## The collector audit

The existing [round 59 collector](../round_59/collector.py) is expressly a capture-only recorder, and its specification already warns that its plan checks are not a complete research contract. In **9 constructed plans**, it matched our study contract on five, and accepted four plans that the stricter contract rejects:

- The declared first tip was one hour before the earliest listed leg. This is a structural mismatch, not proof of a late enrollment or an unsafe actual plan.
- A constituent was duplicated, which could distort the intended ticket identity.
- The combo ticker was also a constituent, an impossible self-reference for this study.
- Boolean `true` was accepted as the numeric maximum skew. Python treats booleans as integers.

It correctly rejected the four other invalid fixtures—an earlier-than-declared leg, duplicate combo, invalid selected side and zero quantity—and accepted the valid control. These are **four fixture failures, not an estimate of failure frequency in historical or real-world plans**. The collector was neither edited nor used for a real capture. Only `validate_plan` was audited; no conclusions follow about its other paths.

## Offline sale-evidence evaluator

The new [audit.py](audit.py) implements a narrow offline evaluator for normalized assertions. Of **24 hand-built positive and negative fixtures**, all matched their expected accept/reject result; **7/7** independent fixed arithmetic checks passed. They cover survivor and pending status, side consistency, duplicate identities, stale and future observations, selected-side finality, sufficient depth, forecast issue ordering, claimed external custody, settlement timing, fee proxy and adverse price stress. For the purely synthetic two-contract control, bid levels of 60¢ and 50¢ produce $1.10 gross, $0.03430 fee proxy, $1.06570 net, and $1.045574 after reducing both prices by 1¢. This is an arithmetic example, **not an observed offer or gain**. [Results](results.json) include every case; [verification](verification.json) reconciles arithmetic, fixture counts and prereg bytes, but is not an independent review of source semantics or the evaluator implementation.

The evaluator's assertions **cannot authenticate** official finality, forecast witnessing, timestamp accuracy, native side mapping, orderbook depth, settlement rules or whether a displayed price could actually fill. It has no real venue adapter, immutable roster, independent clock witness or scheduled-slot denominator. No prospective data were read. Its positive control is not sufficient evidence of correctness; adapt and independently review it before any future collection. The example's proxy fee is `0.07 × P × (1−P)` at each price level, without verified venue rounding. A displayed bid remains an observation, not a fill.

## Economic result and next drill

No eligible NBA or NFL cash-out observations were collected: **n=0 / 0**. Sale-minus-hold effects, confidence intervals, calibration, executable fee-adjusted ROI and the threshold `sell_bid > k × fair_remaining` are unknown. We ran **0 of the 2 preregistered economic tests**; BH/BY adjusted p-values and clustered confidence intervals cannot be calculated from the fixtures. No probability, positive expected value or sale threshold is being promoted.

Next round should specify and independently test real-response adapters and event/source-time provenance, reconstruct the fixed universe and missing scheduled slots, verify selected-side official finality and full-size bid depth, and obtain externally witnessed conditional joint forecasts before use. Preserve the future-season guard and the round 59 discovery/validation/sealed splits. Test NBA and NFL separately in both directions with game-connected/date clustering, actual venue rules and fee rounding, and −1¢ exit / +1¢ entry stress. Fit any k on discovery only; use later independent, preregistered validation for promotion. Entry RFQ haircuts are not observed sale bids.

## Scoreboard

| Sport / market | Model vs native ask log loss and calibration | Paper ROI at actual ask / +1¢ |
|---|---|---|
| NBA and NFL survivor combos | Unknown: no eligible bid and custodied forecast | Unknown |
| Other sports / markets | Not newly measured | Not newly measured |

New independent 75–<85% / 85–<95% graded legs: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker prices / proven +EV / settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide counts, joint chance, payout-implied chance and haircut are unknown. Gross 750x / 1000x break-even is **0.133333% / 0.100000%** before costs; the actual joint-to-fill gap is unknown. Selected mixed-sport Nov 13–15 context, not fresh OOS: n=473, model/ask log loss .375/.313, observed/model/ask 89.6%/79.8%/90.6%. [Scoreboard entry](SCOREBOARD_ENTRY.md).

**[OURS, OPEN]** The probability of excluding a sampled survivor observation for incomplete depth or timing may itself vary with the live game state; complete-case sale results could then misstate the return across all scheduled decision slots. Falsify with a future preregistered, timestamped fixed-roster sample that compares coverage across predecision states in both directions and reports all missed slots; this round measured no real-world exclusions.

The [inventory](prior_reports_manifest.json) records programmatic full-text reads and hashes for 662 top-level previous reports and five requested context files; this is an inventory, not individual substantive analysis of each report. The initial Python import accidentally created `round_59/__pycache__/collector.cpython-313.pyc` outside this round. It is left in place under the no-deletion rule; the audit now disables bytecode writes. No protected service, real-bet data, sealed pool, frozen list or preregistration was modified. No push.
