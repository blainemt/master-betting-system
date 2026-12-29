# Head-coach review: access is not a repair

Round 134 found nine origins whose bad or absent historical records contaminated downstream game histories, but its official NBA requests all returned 403. It did not establish which feed was right. This round challenged that gap with a fixed alternate-provider audit. **Verdict: NOT_GO for model repair or promotion; NEEDS_FORWARD_DATA for executable-price economics.** Confidence is high in the retained-response arithmetic and the registered matching outcome; historical availability and source independence remain unknown.

## P17: two complete current boxes, five unresolved missing origins

The [preregistration](PREREG.md) was committed as `af7c2b2ff` before the ESPN requests. We queried the nine already-selected historical dates, requiring exact venue-local game date, home/away identity, final status and the preregistered team aliases. ESPN returned exactly one matching event and summary for **3 of 9** origins. Among seven absent-box origins, **2 passed** the complete-box validator, **1 failed**, and **4 did not map**. Both prior score-conflict origins did not map and remain unresolved.

| Fixed 2024–25 missing-box cohort | Result |
|---|---:|
| Complete current ESPN box meeting all registered checks | 2 / 7 (28.6%) |
| Mapped, summary retrieved, validator rejected | 1 / 7 |
| No unique match under registered rules | 4 / 7 |
| Exact 95% binomial interval for 2/7 present-day recovery | 3.7%–71.0% |

The two-sided exact binomial test against 50% gives **p=.4531**. One diagnostic test ran; two prospective YES/NO economics slots did not. BH and BY adjusted q=1 across the three fixed slots (unrun slots set to 1). The interval and test assume independent common-probability game outcomes; shared provider and mapping failures, the selected sample and extensive previous research make those assumptions weak. This is not evidence that the five unresolved player boxes do not exist. One of the rejected rows has ESPN minute `--` even though the player is not labeled DNP; treating that as zero after seeing it would relax the registered check, so it remains rejected. At least one unmatched game used ESPN's `GS` instead of prior-feed `GSW`; the preregistration allowed only SAS/SAN normalization, so no extra alias was introduced after the result.

The two valid boxes' player-point sums match ESPN and the existing period-feed finals, and rounded player minutes total 239–240 per team. This is a present-day consistency check, not proof of independent source lineage, historically available data or corrected forecasts. The existing historical source manifests do not establish preforecast immutable versions, and ESPN's retrieval timestamps, HTTP metadata and hashes do not establish when these exact bytes existed. No source record was replaced.

[Fetch and fixed-mapping code](fetch.py), [analysis and synthetic fixtures](analyze.py), [results](results.json), [compressed raw responses](receipts.json.gz) and [independent receipt verification](verification.json) are retained. The verification reproduces the strict nine-event mappings, response hashes, and points/minutes in the two passed boxes; it does not independently reproduce every player-stat validation or prove the provider's historical accuracy. Five synthetic checks cover valid regulation/overtime, incomplete boxes, nonzero DNP and period disagreement. The first saved response records completion time but not a start timestamp; the remaining requests record both, so first-request duration is unknown. The locally saved responses may include other games on each same-date scoreboard but no other game was analyzed; no sealed-season data was requested.

## Scoreboard and paper readiness

| Sport / market | Independent priced and settled forecasts | Model vs native mid / ask log loss, Brier and calibration | Fee-adjusted ROI at ask / +1¢ |
|---|---:|---|---|
| NBA total, spread, moneyline and team total; YES / NO | 0 | Unknown | Unknown / unknown |
| Other sports / market types | Not evaluated | Unknown | Unknown |

New independent graded model-probability 75–<85% / 85–<95% legs: **0 / 0**; hit rates and ROI intervals are unknown. The earlier selected mixed-sport Nov 13–15 cohort, n=473, had model/ask log loss **.375/.313** and observed/model/ask **89.6%/79.8%/90.6%**; it is not a new independent NBA measurement. Round-built 750x+ paper constructs / authenticated maker prices / demonstrated positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day ticket count, calibrated model joint chance, actual payout-implied chance and fill haircut are unknown. Gross break-even at 750x / 1000x is **0.133333% / 0.100000%** before fees; the actual EV gap is unknown.

The prior standalone reconciliation component is still not an autonomous all-rung watch. Independent prequote model custody, complete inventory, actual side-specific sized pregame prices, and valid settlement mapping are not established. The requested Nov 25 start cannot be backdated. No new authenticated historical market-price or OOS prediction test ran; no model or rule was promoted.

## Next drill

Preregister explicit provider aliases and a strict representation for zero-minute `--` rows before using the captured results for a follow-up; establish aliases independently and test fixtures for ambiguous player states. Treat the fixed nine as exposed development only. Seek genuinely immutable preforecast versions, or build a new prospective custody chain; don't substitute today's response for a historical forecast input. A new separately blinded future cohort is needed because a previous accidental search preview exposed 2026–27 rows. Named H_SPREAD and PREREG_R18F_NFL_QBREC sets were not opened. No bet, order, RFQ or venue ticket was placed; no protected program or data was modified. Commits are local only.
