# Head-coach review: round 131 measured the hole but did not find its source

Round 131 showed that the strict opponent-history rule excluded 567 validation games, but its schedule-compression comparison could not tell us why. This drill traces the actual code paths. **Verdict: NOT_GO for model promotion; NEEDS_FORWARD_DATA for native-price economics.** Confidence is high in this replay's attribution conditional on its source data and code; confidence that it describes the complete historical record is low.

## P17: where the opponent adjustment disappeared

The [preregistration](PREREG.md) was committed as `54d48ec5e` before this replay. An adjustment is flagged warm-up if its opponent had fewer than five prior entries; it is flagged gap if any of the last up to ten prior entries was an invalid or missing-source marker. A game can carry both flags. This attributes the replay's missing values; it does not establish that any particular missing source record can be fixed or that a source was available at the time.

| Season | Comparator games | Retained | Warm-up only | Gap only | Both | First eligible, days from first valid game | Excluded before day 45 / day 45 onward |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2022–23 discovery | 918 | 277 | 14 | 575 | 52 | 31 | 126 / 515 |
| 2023–24 discovery | 820 | 158 | 19 | 595 | 48 | 29 | 108 / 554 |
| 2024–25 exposed validation | 952 | 551 | 25 | 325 | 51 | 29 | 104 / 297 |
| 2025–26 exposed validation | 1,058 | 892 | 39 | 100 | 27 | 29 | 124 / 42 |
| Validation pooled | 2,010 | 1,443 | 64 | 425 | 78 | — | 228 / 339 |

In pooled validation, the warm-up-flag share minus the gap-flag share was **−17.96 percentage points**, 95% date-cluster CI **[−22.35, −13.79]**, game-cluster CI **[−19.95, −15.97]**. The corresponding estimates were −31.51 pp [−38.81, −24.46] in 2024–25 and −5.77 pp [−10.21, −1.51] in 2025–26, using date clusters. Across the three preregistered slots, the local BH q is .000150 and BY q .000275 for the pooled diagnostic; the two unavailable economic tests have p=1. One diagnostic and zero economic tests actually ran. The sign-flip inference assumes exchangeability of date-cluster signs under its null; adaptive reuse of these seasons and source uncertainty are not covered by these intervals or local multiplicity adjustment.

The 2025–26 improvement and the many later-season exclusions in 2024–25 show why opening warm-up alone is an inadequate explanation in these feeds. This does **not** prove a model improvement, repairability, executable mispricing, or that missing records could safely be bridged. The seasons were repeatedly exposed, the underlying union may omit games, and revisions and release times are unverified. The 2026–27 season and other sealed holdouts remained unopened.

The [study](study.py) reproduces round 131's exact game identities, retained flags, compression values, and five source hashes; the [small attribution slice](attribution.csv.gz), [results](results.json), and [independent aggregation check](verification.json) are included. The check validates counts, flags, differences, day bins and committed preregistration, but does not independently reconstruct the inputs or validate resampling or provenance.

## Market scoreboard and parlay readiness

| Sport / market | Independently custodied, priced and settled forecasts | Model vs native mid / ask log loss, Brier, calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---:|---|---|
| NBA full-game total YES / NO | 0 | Unknown | Unknown / unknown |
| NBA moneyline, spread, team total and other sports | Not evaluated | Unknown | Unknown |

New graded model 75–<85% / 85–<95% legs: **0 / 0**; hit rates and ROI intervals are unknown. Round-built ≥750x paper constructs / authenticated maker prices / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Daily totals, modeled joint chance, payout-implied chance for actual fills, and fill haircut are unknown. Gross 750x / 1000x break-even is **0.133333% / 0.100000%**, before fees. The previously exposed selected mixed-sport Nov 13–15 reference is 473 legs, model / ask log loss .375 / .313 and observed / model / ask 89.6% / 79.8% / 90.6%; it is not an independent NBA result.

Round 125's reconciliation component is not a complete autonomous all-rung watch: independent forecast custody, complete venue inventory, verified side-specific depth and settlement mapping are still needed. A Nov 25 freeze cannot be backdated. This round did not test an executable Kalshi quote or place any RFQ, order, bet or venue ticket.

## Next drill

Independently audit which gap markers are missing period records versus identity or scoring conflicts, and find timestamped source versions before proposing any repair. Then freeze a pregame full-universe forecast and collect observed side-specific native prices and settlements prospectively. Test the resulting model only on a separately preregistered forward cohort; keep the synthetic historical findings out of betting decisions.
