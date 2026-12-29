# Head coach: round 133 found a tiny signal but skipped the question that kills parlays

Round 133's rotation-concentration gain is a replay on already-exposed data, with an imperfect roster label and no contract price. It did not prove that a high model probability belongs on a real leg. This round drilled calibration in the two parlay-relevant probability buckets. Next drill: build independently timestamped listed-player forecasts and join official action, rule-specific settlements, and sized native asks; test whether the apparent historical calibration survives the actual contract.

**Verdict: NEEDS_FORWARD_DATA for economic value and promotion.** Both prespecified calibration comparisons are **NULL** under the local gate. This does not establish that either bucket is calibrated: the intervals include consequential errors, and the tests measure a prior-team roster proxy, not Kalshi settlements. Confidence: moderate for the narrow replay point estimates; low for applying them to actual quoted contracts. No model change is promoted.

## What the replay found

The concentration-only appearance model and its 2022–24 fitted parameters were frozen in round 133. This round's [preregistration](PREREG.md) was committed as `207c9481b` before calculating bucket outcomes. We scored previously exposed 2024–25 and 2025–26 rows without refitting. A row is a player present in the previous valid team box; positive minutes in the next prior-team box count as appearance. Trades, new signings and zero-clock entries make this an imperfect representation of actual availability or a settled contract. Probability buckets are based on the model's own forecasts.

| Bucket and season | Player-games / games / dates | Observed / model | Observed minus model, pp [95% date CI] | Model log loss / Brier |
|---|---:|---:|---:|---:|
| 75–<85%, 2024–25 | 1,691 / 880 / 150 | 79.89% / 80.86% | −0.96 [−2.87, +0.99] | .50229 / .16076 |
| 75–<85%, 2025–26 | 2,006 / 965 / 152 | 80.51% / 80.82% | −0.31 [−2.03, +1.35] | .48877 / .15547 |
| 75–<85%, pooled | 3,697 / 1,845 / 302 | 80.23% / 80.84% | −0.61 [−1.91, +0.67] | .49496 / .15789 |
| 85–<95%, 2024–25 | 9,995 / 1,135 / 151 | 91.61% / 91.60% | +0.01 [−0.80, +0.76] | .28605 / .07656 |
| 85–<95%, 2025–26 | 10,661 / 1,145 / 153 | 90.90% / 91.50% | −0.60 [−1.45, +0.18] | .30237 / .08227 |
| 85–<95%, pooled | 20,656 / 2,280 / 304 | 91.24% / 91.55% | −0.31 [−0.91, +0.25] | .29447 / .07951 |

The 85–<95% seasonal residuals have opposite signs. Two two-sided date-cluster sign-flip tests gave p=.3521 and .2911; seven-slot BH and BY q=1 for both, including five unavailable candidate slots as p=1. At least **433,543** tests have been scored cumulatively, subject to concurrent work. Count-only Bonferroni sensitivity is 1.0 for both; a cumulative BH/BY adjustment is not computable without the complete historical p-value ledger. Date clusters retain all games and players within a date, but do not address repeated players across dates or model-fit uncertainty; sign-flip inference assumes symmetry under its null. These are historical comparisons after extensive data reuse, not independent prospective OOS tests.

The [study](study.py) verifies that the source hash matches round 133. A separately written scalar reconstruction checked all six row counts, observed rates, mean probabilities and residuals; it did not independently validate the fitted coefficients, bootstraps, p-values, source provenance or forecast timing. See [results](results.json) and [verification](verification.json).

## Blind spots and next work

Five new priced-data candidates are **UNTESTABLE** without synchronized, nonsealed status events, depth, rule versions and settlements; two calibration candidates are NULL. The [candidate register](BLINDSPOTS.csv) and [three forward predictions](EXTRAPOLATION.md) specify both directions. F1/P1–P3, B18/C8.7, B25, F12 and F125–F133 remain OPEN: this round did not establish a mature eligible nonsealed cohort to regrade them. There is no new basis to confirm or refute a C8 claim. An [original claim and falsifier](CLAIM_TEST.md) remain OPEN. The user limited writes to this round and optional shared logs, so shared book-evolution/playbook registries and the shared feature universe were not edited; local proposals require later integration.

No new independently graded model-versus-ask legs, sized asks or maker fill prices were obtained. Model-versus-market log loss, Brier, calibration and paper ROI at ask and +1¢ are **unknown** across all sport/market cells in this round. New independent 75–<85% / 85–<95% legs: **0 / 0**. Round-built ≥750x paper constructions / authenticated maker prices / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide totals, model joint probability and actual fill haircut remain unknown. Gross payout-implied chance is **0.133333% at 750x** and **0.100000% at 1000x** before fees. No 99%-versus-50% executable opportunity was established. The [scoreboard entry](SCOREBOARD_ENTRY.md) was appended to the shared scoreboard; that shared file already had other lanes' staged and unstaged edits, so it is excluded from this commit.

Firecrawl research credits used: **0**. A read-only account request showed **51,833 credits remaining at 8:07 PM PT**, with a 15,000-credit floor, subject to concurrent usage. `fc_guard.py` caches to a shared file and `harvest.py` writes shared collector data, so neither was run under the round-only write restriction. No external page was ingested.

Required legacy book-evolution reports contain historical current-season holdout summaries, which were visible during the mandatory read; they were not used for this analysis. The attempt to read all 677 main-loop reports exceeded tool output limits, so they were not all individually reviewed. No sealed raw holdout, H_SPREAD pool, PREREG_R18F_NFL_QBREC or real-bet data was opened. No bets, orders, RFQs, venue tickets, deletions, pushes, or protected-service edits occurred.
