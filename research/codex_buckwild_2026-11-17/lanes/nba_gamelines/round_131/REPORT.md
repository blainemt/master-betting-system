# Head-coach review: round 130 needed a coverage drill, not another price-free model

Round 130 checked its opponent-adjusted pace arithmetic, but it evaluated only 1,443 validation games and never faced an executable price. This round shows that the stricter feature requirement itself eliminated 567 more games that had clean ten-game team histories. That is a real sample-selection problem, not proof of an edge or proof of how much a corrected archive would recover. **Verdict: NOT_GO for promoting the feature; NEEDS_FORWARD_DATA for economics and the full paper watch.**

## P17: where eligibility disappears

The [preregistration](PREREG.md) was committed as `74fec9b6d` before the replay. The study replayed exactly the prior round's four historical feeds, strict score and identity checks, season-local rolling histories and prior-day updates. The comparator requires clean, complete prior-ten histories for both teams. The strict rule also requires each of those 20 historical observations to have a usable opponent adjustment. Because the strict rule nests inside the comparator, a coverage decrease is structurally expected; the useful result is its size, not a claim that the requirement can increase coverage.

| Season | Comparator games | Strict retained | Additional exclusions | Coverage change, percentage points [95% date-cluster CI] | Retained minus excluded schedule compression [95% date-cluster CI] |
|---|---:|---:|---:|---:|---:|
| 2022–23 discovery | 918 | 277 | 641 | −69.83 [−74.86, −64.51] | +0.034 [−0.066, +0.137] |
| 2023–24 discovery | 820 | 158 | 662 | −80.73 [−85.34, −75.83] | −0.086 [−0.204, +0.041] |
| 2024–25 exposed validation | 952 | 551 | 401 | −42.12 [−49.23, −34.98] | −0.137 [−0.255, −0.019] |
| 2025–26 exposed validation | 1,058 | 892 | 166 | −15.69 [−20.86, −10.89] | +0.066 [−0.097, +0.226] |
| Validation pooled | 2,010 | 1,443 | 567 | **−28.21 [−32.77, −23.72]** | **−0.051 [−0.146, +0.041]** |

Compression ranges from 0 to 2: the count of teams with two or more prior games in the three preceding calendar days. The pooled retained and excluded means are 0.523 and 0.573. The exposed validation seasons point in opposite directions, so the pooled composition comparison is inconclusive; the apparent 2024–25 difference alone is not a replicated finding. Pooled game-cluster intervals were [−30.20, −26.27] percentage points for coverage and [−0.116, +0.014] for compression. No bootstrap replicate lost a group. This diagnostic cannot distinguish missing-source propagation from early-season opponent-history warm-up, or establish that corrected records would restore the excluded sample.

Two diagnostic tests ran; two planned native-priced sides were unavailable and assigned p=1. Across all four slots, pooled coverage and composition BH q were 0.00020 and 0.575; BY q were 0.00042 and 1.000. The coverage sign-flip p-value reflects the deterministic nested definition, so it must not be presented as evidence for an independent market phenomenon. These local corrections do not account for the much larger adaptive search. Both validation years were previously exposed, source revisions and actual historical release times are unverified, and bootstrap intervals omit those uncertainties. The 2026–27 season and all other sealed holdouts remain untouched.

The exact strict season counts and hashes of the five historical source files reproduce round 130. The [independent CSV aggregation check](verification.json) verifies sample counts, group averages and preregistration bytes; it does not independently reconstruct histories, verify source provenance, or validate resampling. [Code](study.py), [compressed eligible-game slice](coverage.csv.gz), and [results](results.json) are included for reproducibility.

## Market scoreboard and long-ticket readiness

| Sport / market | Model vs native mid / ask log loss and calibration | Fee-adjusted paper ROI at ask / +1¢ |
|---|---|---|
| NBA full-game total YES / NO | Unknown; 0 newly scored independently custodied, priced, settled forecasts | Unknown / unknown; n=0 |
| NBA moneyline, spread, team total and other sports | Not tested this round | Not tested this round |

New graded model 75–<85% / 85–<95% legs: **0 / 0**, so bucket hit rates and ROI intervals are unknown. Round-built ≥750x paper constructs, authenticated maker payouts, positive-EV proofs, settled tickets and hits: **0 / 0 / 0 / 0 / 0**; daily totals and actual fill haircut remain unknown. Joint-probability-to-payout gaps are unknown. At gross 750x / 1000x, break-even is **0.133333% / 0.100000%**, before fees. The older selected mixed-sport Nov 13–15 reference is n=473, model / ask log loss .375 / .313 and observed / model / ask 89.6% / 79.8% / 90.6%; it is not an independent NBA result.

Round 125's standalone watch remains an offline reconciliation component, not the requested all-rung autonomous forward watch: complete venue inventory, independent forecast custody, verified positive depth and settlement mapping remain missing. A Nov 25 forecast freeze cannot be backdated. No native-priced test or actual fill was inferred from this diagnostic.

## Next drill

Reconstruct when each excluded game first becomes eligible, separating season-start warm-up from propagation of individual missing or mismatched source games. Find independently dated archive versions and revisions before claiming any recovery, then prospectively freeze full-universe forecasts before collecting authenticated side-specific prices. Only a separately preregistered genuinely prospective OOS test against fee-adjusted native asks can promote a feature. For long tickets, obtain a lawfully observed maker payout and calibrated correlation-aware joint probability without creating an RFQ or order.

Paper only. No model was promoted; no bets, orders, RFQs or venue tickets were placed. Commits are local. No protected services, sealed holdouts, frozen lists, prior preregs, or real-bet data were changed.
