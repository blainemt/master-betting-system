# Head coach: round 137 found a path but did not get to the price

Round 137's native listing was a useful correction to recycled sale stories, but the official schedule failures left it with no eligible candidate, bid or economic comparison. Drill the actual gate: lock the sample first, independently map starts, and demand real priced depth. This round got beyond the schedule blocker and collected prices; the selected combo books were empty. That is a sample-visibility finding, not an edge.

**Verdict: NEEDS_FORWARD_DATA for sell versus hold; NOT_GO for an exit threshold or model promotion.** The [two-sided preregistration](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed as `141c653ea` before this round's listing or test. The listing frame was committed as `432416354` and the mapped roster as `9bd91ca84`, both before the orderbooks were read. Of **2** planned economic tests, **0 ran**: zero eligible survivor decisions, no settlement, no sell-minus-hold estimate, confidence interval, p-value, BH/BY q-value, calibration or fee-adjusted ROI. These quantities are unknown, not zero. The price-ceiling screen is descriptive only, and no tested `k` exists.

## Evidence from native markets

A bounded public listing returned **1,037 rows**, 37 from one exhausted series and 1,000 from a second series stopped at ten pages. Its deterministic structural filters found **198 NBA** and **2 NFL** candidates, selecting the first **5 NBA** and **2 NFL** in ticker order. The capped second series makes this a mutable convenience frame, not a representative market population. No replacements were made.

The [NBA's November 30 injury report](https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-11-30_03_15PM.pdf) includes its December 1 game schedule, and the [NFL's published weekly schedule](https://media.nfl.com/content/dam/communications/football-communications/2026/news/05%2014%2026%20-%202026%20NFL%20Schedule%20-%20By%20Week.pdf) lists the two December 6 games. Saved source bytes and [game-to-leg mappings](forward_roster.json) place every selected start after the roster commit and the pregame reads. Dates and times can change; this is not a continuing schedule check.

| Prefixed cohort | Fixed combos | Public GETs | Whole-set skew | Combo books with displayed YES bids | Eligible price-ceiling comparisons |
|---|---:|---:|---:|---:|---:|
| NBA Dec 1 | 5 | 52 / 52 HTTP 200 | 14.166 s, exceeds 10 s | 0 / 5 | 0 |
| NFL Dec 6 | 2 | 12 / 12 HTTP 200 | 2.934 s | 0 / 2 | 0 |

All seven combo orderbooks had empty YES and NO arrays at the captured instants. Their constituent books were requested too, but a missing combo bid prevents a priced comparison regardless of constituent prices. Empty arrays do **not** prove no private or future liquidity, a zero economic value, an unavailable sale on a different venue mechanism, or universal absence of exits. The NBA observations additionally fail the preregistered whole-set skew limit and cannot qualify even if a price appeared. No bid/ask difference, fees, stress sensitivity, fill or tradeable arbitrage can be computed; combo versus leg settlement and refund compatibility is not verified. The local-commit and machine-clock sequence is useful custody evidence, not an independently authenticated witness.

[Listing verification](verification.json) passed **18/18** checks for saved response hashes, candidate ordering and row counts. The [capture audit](capture_audit.json) independently checked all **64** response hashes, expected endpoints, pregame completion, empty combo books and skew; this verifies internal consistency, not source authenticity, displayed depth units, execution, settlement or clock integrity. The [public-GET observer](collector.py) rejects early slot calls and records late misses. Six scripts compiled; a pre-slot NBA invocation was refused before any network call.

## Forward path and constraints

The two survivor slots are still in the future and are **not scheduled**; the user systemd manager reports offline, and neither `at` nor `crontab` is available. [Instructions and limitations](README.md) describe the observer. The NBA baseline exposes a design problem: 52 sequential-per-two-worker reads exceeded the 10-second whole-set budget. Both selected NFL combos use the same two simultaneously scheduled 10 AM PT games, while the fixed slot is 4:30 PM PT, so a partially settled survivor is unlikely. Do not rewrite this frozen protocol or cherry-pick a later slot. A new preregistration should first choose independently scheduled staggered games and a bounded fixed roster that can be read within 10 seconds, test actual displayed sell bids after verified exchange finality, and secure a separately timestamped conditional joint forecast and documented settlement/void rules. Score both signs at the fixed time and final settlement, with connected-game and date clustering, fees, price stress and full family correction.

## Scoreboard

| Sport / market type | Model vs market log loss / calibration | Paper ROI at observed ask, after fees / +1¢ |
|---|---|---|
| NBA combo exit and NBA game/prop constituents | Unknown / unknown | Unknown / unknown; no priced combo entry or sale |
| NFL combo exit and NFL spread/total constituents | Unknown / unknown | Unknown / unknown; no priced combo entry or sale |
| Other sports / market types | Not newly assessed | Not newly assessed |

New independent graded 75–<85% / 85–<95% legs: **0 / 0**. This round's ≥750x paper constructs / priced maker quotes / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; full-day ticket counts, maker payout, conditional joint probabilities and fill haircut are unknown. Gross 750x and 1000x need probabilities above **0.133333%** and **0.100000%**, respectively, before fees; the actual edge gap is unknown. The exposed Nov 13–15 mixed-sport reference is n=473, hit/model/ask 89.6%/79.8%/90.6%, model/ask log loss .375/.313; it is not a new forward result. No evidence supports promoting a model change.

**[OURS, OPEN]** A fast, precommitted single-combo observation frame may find more usable public exit bids per unit of observation time than a large mixed-sport frame, because sequential requests increase timing failures; its directional effect on actual bid availability remains unmeasured. Falsifier: independently preregister matched single- versus multi-combo sampling with the same clocks and game mix, and show no improvement or a decrease in valid sized-bid coverage; treat settlement, clustering, multiplicity and fees as specified before evaluation. The explicit lane-only restriction prevents writes to the shared feature universe and playbook. No sealed holdouts, bets, orders, RFQs, tickets, account requests, protected services or pushes were touched.
