# Head-coach review: round 132 stopped at the middle of the chain

Round 132 showed that source-gap contamination, not only opening warm-up, excluded games, but it did not identify the source failures. This round follows those markers to their origins. **Verdict: NOT_GO for model promotion; NEEDS_FORWARD_DATA for executable economics.** Confidence is moderate in this replay's code-path attribution and low in the completeness or real-time provenance of its underlying feeds.

## P17: score conflicts and missing boxes have different footprints

The [protocol](PREREG.md) was committed as `0a18656a5` before the replay. Among comparator games with clean own-team histories, the table counts those inheriting a score conflict (S), missing period or box record (A), or another invalidity (O) through the opponent-adjustment path. Categories could overlap; none did here. These counts describe this replay's exclusions, not proof that a source was wrong or could have been repaired in real time.

| Season | Comparator games | S targets | A targets | O targets | S minus A, percentage points | 95% date-cluster CI |
|---|---:|---:|---:|---:|---:|---|
| 2022–23 discovery | 918 | 627 | 0 | 0 | +68.30 | [+63.09, +73.33] |
| 2023–24 discovery | 820 | 643 | 0 | 0 | +78.41 | [+73.54, +83.02] |
| 2024–25 exposed validation | 952 | 79 | 297 | 0 | −22.90 | [−31.66, −14.04] |
| 2025–26 exposed validation | 1,058 | 127 | 0 | 0 | +12.00 | [+8.20, +16.18] |
| Validation pooled | 2,010 | 206 | 297 | 0 | −4.53 | [−9.60, +0.40] |

The pooled game-bootstrap CI was [−6.67, −2.39] points, but games affected by the same originating error are dependent; even the date bootstrap and sign-flip do not capture all dependence created by a shared source error. The pooled two-sided date sign-flip p=.0813; local BH q=.244 and BY q=.447 across three preregistered slots, of which one diagnostic and zero economic tests ran. This is not a robust pooled distinction. Seasons were repeatedly exposed; adaptive search and source uncertainty are not captured by the intervals or local correction.

Across the pooled validation comparator, **nine originating game IDs** contributed to the inherited flags: one score-conflict game and seven absent-box games in 2024–25, and one score-conflict game in 2025–26. The 18 originating team records each propagated to a median of 49 target games (range 3–93); target counts overlap across origins and cannot be summed as independent observations. One 2025–26 source game's two team records reached 127 distinct targets. This amplification explains why a seemingly small number of questionable historical records can remove a large share of observations under the nested window. It does not show that any source is repairable or that the missing records were available before the historical predictions.

The [study](study.py) reproduces all round 132 comparator IDs, flags and five source hashes; the compact [attribution data](attribution.csv.gz) and [results](results.json) include origin identities. An [independent check](verification.json) confirmed score and source-absence labels for all 68 originating team records across four seasons, plus comparator flags and aggregate counts. It did not independently reconstruct the propagation, resampling, unseen games or timestamps. No timestamped source version was established, and no gap was filled.

## Market scoreboard and parlay readiness

| Sport / market | Independently custodied, priced and settled forecasts | Model vs native mid / ask log loss, Brier and calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA full-game total YES / NO | 0 | Unknown | Unknown / unknown |
| NBA moneyline, spread, team total and other sports | Not evaluated | Unknown | Unknown |

New graded 75–<85% / 85–<95% model legs: **0 / 0**; hit rates and ROI intervals unknown. Round-built ≥750x paper constructs / authenticated maker prices / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, model joint vs payout-implied chance at an actual fill, and fill haircut are unknown. Gross 750x / 1000x break-even is **0.133333% / 0.100000%**, before fees. The earlier selected mixed-sport Nov 13–15 reference is n=473, model / ask log loss .375 / .313, observed / model / ask 89.6% / 79.8% / 90.6%; it is not a new independent NBA result.

The round 125 reconciliation component still lacks independent forecast custody, complete venue inventory, verified side-specific depth and settlement mapping. It is not an autonomous all-rung watch, and a Nov 25 freeze cannot be backdated. This round did not test executable Kalshi quotes or create an RFQ, order, bet or venue ticket.

## Next drill

Prioritize the seven 2024–25 absent-box games and the two validation score-conflict games for an independently dated source/version audit. Establish source release and revision times before proposing a gap repair, then separately preregister a chronological predictive comparison and a genuine prospectively custodied, native-price test. Do not interpret a diagnostic-only coverage gain as an edge.
