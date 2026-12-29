# Round 27802 — kickoff-return opportunity distribution

## Head-coach review

R27801's joint-return comparison was inconclusive and had no market prices. Prior rounds repeatedly recycled data and substituted status checks or weak controls for evidence of an edge. An individual substantive review of every previous round remains unfinished. The [preregistration](PREREG.md) considered six ideas and selected the idea bank's kickoff-return opportunity concept, operationalized narrowly as a fixed count distribution. It does not test blowouts or game script.

## Registered historical comparison

The protocol and planned look were committed as `992dfa850` before the selected data were read for this round. For 1,171 recorded returner appearances in 532 games, 91 players, from the 2022–23 regular seasons, both models use the preceding eight valid appearances' kickoff-return mean, minimum five. The evaluation population is exactly R27801's punt-returner sample; the prior mean punt returns must be at least 0.5. Baseline counts follow Poisson; the candidate follows a negative binomial with the same mean and fixed variance `mu + mu²/2`. Earlier evaluation-season games can inform later predictions. The season archives and outcomes were already exposed: these are chronological out-of-fit predictions, not a blind or independent holdout. This was the sample's **third and final look**; do not reopen it or shift windows to bypass its cap.

| Kickoff returns | Metric | Poisson | Negative binomial | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.162251 | 0.153163 | −0.009087 | [−0.012545, −0.005803] | 0.000800 |
| 1+ | Log loss | 0.534518 | 0.508293 | −0.026224 | [−0.035971, −0.016891] | 0.000800 |
| 2+ | Brier | 0.111742 | 0.107286 | −0.004456 | [−0.006431, −0.002518] | 0.000800 |
| 2+ | Log loss | 0.352081 | 0.340637 | −0.011443 | [−0.015968, −0.007016] | 0.000800 |

All four differences favor the candidate and meet the preregistered Holm criterion. CIs are unadjusted percentile intervals from 5,000 whole-game bootstrap draws; adjusted p-values use centered bootstrap tests with plus-one correction. Game resampling does not separately address repeated players, common weeks or the broader adaptive research search. This compares two fixed distributions sharing a retrospective rolling mean, not the best available forecast.

For 1+, mean predicted probability was 30.09%, observed 28.52%; the candidate's 70–90% band averaged **75.55%** and hit **60.40%** (101 appearances). For 2+, mean predicted was 14.72%, observed 14.43%; only two predictions entered that band. These band results are descriptive and correlated; the 1+ shortfall argues against treating the overall loss improvement as calibrated high-confidence probabilities.

Source data contain 74,045 rows; 3,427 failed validity or scope, none were duplicates, and 69,447 valid rows were history or outside evaluation. Missing counts were excluded, not imputed. Recorded participation and returner designation are retrospective; pregame availability, source receipt times, stat corrections, contractual settlement and void rules are not verified. NFL kickoff rules and opportunity rates change. There are no matched timestamped Kalshi asks, fees, depth or fills; market loss, ask-based paper ROI and ticket EV are unavailable. **No model promotion or live wiring.**

## Custody and scoreboard

[Study code](study.py) verifies the committed registration, source hashes, and R27801's exact eligibility procedure and counts, then prevents a repeat score; [results](results.json) and the scored-look ledger preserve the outcome. Three synthetic tests passed for strictly prior mean construction, duplicate exclusion, zero means and probability bounds. This study finishes one registered look; the original as-of A1/A3/A4 preregistration remains formally unfit and unscored under its existing 30-slate and coverage gates. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code or protected process was accessed.

No priced 750x+ paper ticket was built or settled, so actual joint probability, maker payout and fill-adjusted EV remain unknown. Before costs, fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x. The shared scoreboard has extensive pre-existing edits; this round adds a scoped entry without staging unrelated changes. Free disk fell from about 20 GiB to 3 GiB during the round, well below the 25 GiB threshold. This round produced no bulky derived files of its own to compress; no files were deleted, and other processes' files were not altered. The broad regrade and individual prior-round review were not performed in this single-item round.
