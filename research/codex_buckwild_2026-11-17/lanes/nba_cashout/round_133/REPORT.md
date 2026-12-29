# Head coach: a signature is not a cash-out edge

Round 132 counted missing slots, but its accepted records still relied on a Boolean claiming that someone had witnessed them. The roster gate never saw first tip, and it admitted arbitrarily stale source data. Those are weak foundations for a sale comparison. This round attacks those exact gaps; next round should stop building more synthetic variations and review a documented read-only venue source and an actually independent timestamp witness before trying a prospective roster.

**Verdict: NOT_GO for a sell rule or model promotion; NEEDS_FORWARD_DATA for cash-out economics.** Confidence is high for the four specified synthetic challenges and 21 fixture outcomes; confidence is unknown for any NBA or NFL sale advantage. The [preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `38d8c5356` before the tests. No orders, RFQs, tickets, live source calls or account actions were made.

## What broke, and what the new drill checks

Against round 132's synthetic function, the old gate **accepted 3 of 4 constructed attacks**: a roster witnessed after the declared first tip but before the first decision, an arbitrarily old source timestamp, and a forged Boolean witness with recomputed hashes. The fourth, a list-valued identity, raised `TypeError`. The prior API never accepted first-tip evidence, so that result shows a missing requirement rather than an incorrect comparison with a supplied tip. These are four intentionally adversarial examples, not a measured real-world incident rate. See [results](results.json).

The separate offline [drill](drill.py) uses Ed25519 signatures over domain-separated roster and event fields, including asserted witness times, identity, slot, receipt, source time and content hash. It requires the asserted roster witness before the asserted first tip, rejects source data older than 60 seconds at the decision, reconciles every fixed roster-slot pair, and refuses duplicates. It passed **21/21 prespecified synthetic cases**, including exact 60-second and tip boundaries, malformed identity, equivalent timezones, modified messages and wrong-domain signatures. An independent RFC 8032 known-answer signature verification and committed-preregistration byte comparison passed; [verification](verification.json) records these checks. The fixed 60-second freshness bound is an engineering test parameter, not a demonstrated market threshold.

**Critical limitation:** the test private key is embedded in the fixture code. Anyone can sign these examples; the code does not supply production security. Even a pinned real key could authenticate only an assertion, not verify that its owner is independent, that the clock is trusted, that the declared tip is correct or that a quote was executable. The gate does not implement venue response parsing, bid-side mapping, native depth, official settlement, correlated valuation, fee rounding, an independent witness or protection against a dishonest witness. This is fixture code and must not be used to authorize a forward study without separate review.

## Economic evidence and next drill

NBA and NFL eligible sale comparisons: **0 / 0**. Of the two planned economic tests, **0 ran**. Sale-minus-hold effect sizes, game-cluster confidence intervals, adjusted p-values, expected return and the sell threshold `k` are **unknown**. No historical entry haircut was treated as a sale quote. Both favorable and unfavorable effects remain possible. Before any economic analysis, establish a prospectively committed before-tip roster, independent signing and time evidence, native sale-side depth and price semantics, official selected-side finality, and custodied joint conditional forecasts; account for missing scheduled slots. Test NBA and NFL separately, with game-connected clusters, date sensitivity, BH/BY correction across all tests actually run, fee proxy and verified rounding, −1¢ exit / +1¢ entry stress, and independent validation. Keep the named holdouts sealed.

Next round should select a documented, saved *read-only response specimen* with proven capture provenance and implement a schema adapter that rejects missing or ambiguous bid-side and depth information; separately specify who witnesses data and how trusted time is established. If no such independent source exists, report that fact and move to a distinct testable research idea instead of presenting more fixture passes as progress on profitability. Do not launch a forward collector until those provenance issues are solved.

## Scoreboard

| Sport / market | Independent model vs native ask log loss / calibration | Paper ROI at actual ask / +1¢ |
|---|---|---|
| NBA survivor combos | Unknown: no eligible cohort | Unknown / unknown |
| NFL survivor combos | Unknown: no eligible cohort | Unknown / unknown |
| Other sports / markets | Not newly assessed | Not newly assessed |

New independently graded 75–<85% / 85–<95% legs **0 / 0**. Round-built 750x+ paper constructs / authenticated maker prices / proven positive EV / settled / hits **0 / 0 / 0 / 0 / 0**; day-wide counts, actual payout and calibrated joint chance are unknown. Gross 750x / 1000x break-even is **0.133333% / 0.100000%** before costs. Previously exposed selected mixed-sport Nov 13–15 context, not fresh OOS: n=473, model/ask log loss .375/.313, hit/model/ask 89.6%/79.8%/90.6%. [Scoreboard entry](SCOREBOARD_ENTRY.md).

**[OURS, OPEN]** A validly signed but stale order-book snapshot can make observed cash-out coverage appear more complete while increasing error in either direction. Falsifier: a prospectively witnessed fixed-roster study with independently verified source and decision clocks shows no association between data age and bid error or coverage under a preregistered clustered analysis. No real-world observation was made here.

The [inventory](prior_reports_manifest.json) records complete programmatic byte reads and hashes of 669 top-level prior reports and four requested context files; it does not constitute individual substantive analysis of every report. The named sealed datasets were not opened. No protected service, existing preregistration, real-bet data or holdout was modified. No push.
