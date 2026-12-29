# Head coach review — round 140

Round 140 checked the arithmetic and honestly reported the open cohorts, but it delivered no settled priced result and no model improvement. Repeating a price screen cannot make it an edge. The next drill is to score a genuinely released, prospectively frozen cohort; until one is available, preserve the holdouts and stop adding frozen cohorts. **NEEDS_FORWARD_DATA; NOT_GO for promotion.** Confidence is high in the narrow recomputation and unknown for profitability.

## Existing CBB price screen: verified, not a win

The [review plan](PREREG.md) was committed as `4bf016f53` before this round's calculation. The [independent script](verify_existing.py) recomputed each side's asks from the selected lower and higher strike quote fields and recalculated fees and stress. It reproduced **611** R139 selected pairs with a maximum difference of **4.44 × 10⁻¹⁶ dollars** from saved values, attributable to floating-point arithmetic. [Machine-readable results](verification.json).

| Dec 1 CBB, price-only | Pairs / games | Positive conditional lower bounds | Best bound | Best after +1¢ per leg |
|---|---:|---:|---:|---:|
| Spread | 258 / 43 | 0 | −4.40¢ | −6.39¢ |
| Total | 353 / 43 | 0 | −6.47¢ | −8.46¢ |

These are costs at displayed indicative asks with the requested smooth fee proxy, 0.07 × P × (1 − P). A bound requires consistent binary settlement, and the reverse pairing has a payout **at most**, not at least, $1. Actual venue quote times, simultaneous depth, fee rounding, fills, legal settlement equivalence and outcomes are not independently established. The selected pair file omits size; this check did not revalidate the sizes reported from the prior receipts or reconstruct selection completeness. The same observations were already analyzed in R139 and R140, so this is verification, not a new OOS test.

For existing **F138-1**, the 75 wide-gap spread pairs cost 0.538¢ more on average than 57 narrow-gap pairs in the reverse construction. This is a descriptive direction from one selected snapshot; the 28 and 24 game groups overlap, rung weighting differs and strike placement changes payout probability. **OPEN**, with no valid CI or economic edge. F138-2/3 and F139-1/2/3 likewise remain open; no eligible new data were established.

## Open registrations and next work

- **R136 CBB winner:** OPEN / UNGRADED. Its own preregistration seals 2026–27 outcomes and requires a separately registered 2027–28 prospective evaluation.
- **R139 CBB ladders:** OPEN / UNGRADED for the independent multi-date outcome evaluation. Its one-date price screen is reported above; its own protocol also calls for a separately registered 2027–28 outcome cohort. Neither is retired to evade the cohort cap.
- **K2:** OPEN / UNGRADED here. Its forward window is Nov 25–Dec 21; it is not complete as of Dec 1. F1/P1–P3, B18/C8.7, B25 and F12 received no newly established, mature, eligible priced outcome evidence this round; status unchanged. No claim is confirmed or refuted.

The [five candidates](BLINDSPOTS.csv) are **UNTESTABLE** with the data actually used. The [three extrapolations](EXTRAPOLATION.md) and [original claim](CLAIM_PROPOSAL.md) are proposals, **not preregistered tests**: the two-open-cohort rule prevents opening them now. They need separately frozen prospective windows, both sides, matched actual asks and settlements, game clustering, fee and +1¢ stress, and multiplicity control. Shared book-evolution and playbook files are outside this round's permitted write scope.

Two existing cohort registrations were formally reported; **zero new cohorts and zero new inferential or settled economic tests**. Therefore new effect CIs, p-values and BH/BY q-values do not exist. The latest prior count-only lower bound was **433,547**, excluding unknown concurrent activity; the full cumulative BH/BY adjustment is unavailable without the complete p-value ledger. This round did **not** achieve the requested settled OOS score or produce a new evidence-based model. A price screen cannot be relabeled as a score to satisfy that requirement.

## Scoreboard and operating limits

The [round entry](SCOREBOARD_ENTRY.md) records zero new settled model-versus-ask legs; sport/market-specific log loss, calibration and fee-adjusted ROI remain unknown. It was appended to the shared scoreboard, but that file already had other lanes' uncommitted changes, so only the local entry is included in this commit. Round-built 750x+ paper constructions / authenticated maker payouts / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide totals, calibrated joint probability and actual fill haircut are unknown. At 750x / 1000x, gross break-even is **0.133333% / 0.100000%**, before costs; no positive-EV candidate or 99%-versus-50% opportunity was established.

Firecrawl credits used: **0**. A read-only account request returned **50,936 remaining** at 3:52 AM PT on Dec 1, with a 15,000 floor; concurrent use can change it. The requested guard and shared harvest were not run because they write outside the authorized round folder. No external page was ingested or hidden instruction encountered.

A mechanical read indexed 732 main-loop report files (4,023,793 bytes; manifest SHA-256 `4869ba02547170eb5ec43c7ba6003834372ae7e530cd05a2e18586fecc16edcc`); this was not an individual critical review. Required legacy book-evolution reports contain summary figures from the current season, visible during the mandatory read; none was used for analysis. No raw held-out outcome, protected pool, real-bet data, bet, order, RFQ, venue ticket, push, deletion, frozen-file edit or protected-service change occurred.
