# Round 27799 — punt propensity and inside-20 proxy

## Head-coach review

R27798 improved college playing-time scores on exposed, unpriced appearances; it did not establish a betting edge. Many earlier rounds recycled data, compared weak baselines or substituted status updates for progress. A substantive individual critique of every prior report remains unfinished. This round tested one fixed equation, registered in commit `6673d232e` before loading the selected outcomes, and reports the uncertainty without promoting it.

The [preregistration](PREREG.md) considered five alternatives and selected the idea bank's punt-propensity and opponent-field-position idea. Its operationalization is narrow: whether at least one punt is recorded inside the 20, using prior punt volume and a player's prior inside-20 rate. This is a proxy for field position, not the opponent's actual next starting position, a causal effect, a wind model or a validated betting market. The teammate-rebound alternative was already studied in `playbook_claims/round_95` in Git commit `756a9f5d4`; it was not rerun.

## Registered historical comparison

For each punter appearance, use the previous eight valid recorded appearances, at least five. Both models set the mean of a Poisson count to prior mean attempts times a rate. The baseline rate is the assumed constant 0.35; the candidate uses `(prior inside-20 punts + 3.5)/(prior attempts + 10)`. Both convert that mean to the probability of at least one inside-20 punt. The prior and constant are fixed assumptions; they were not fitted from the evaluated outcomes.

Evaluation covers **1,025 player-games, 539 games and 42 players** in the encoded 2024 and 2025 regular seasons. Prior weeks, including earlier weeks of those seasons, feed later forecasts. Historical results were previously exposed, so these are chronological forecasts, not an independent blind holdout. This is the **third and final look** on the overlapping punter sample after R27790 and R27791; the sample is closed. No new windows or variants should be scored on it.

| Metric | Constant-rate baseline | Player-rate candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.171643 | 0.170812 | −0.000831 | [−0.004269, +0.002514] | 1.000 |
| Log loss | 0.527830 | 0.525556 | −0.002275 | [−0.012056, +0.007312] | 1.000 |

Neither comparison survives the prespecified Holm criterion. The intervals are unadjusted percentiles of 5,000 game bootstrap draws, and do not separately account for repeated punters, shared weeks or the wider adaptive research search. They do not show that the two approaches are equivalent. Overall the candidate averaged **75.56%** versus **79.41%** observed, while the baseline averaged **72.74%**. In the candidate's selected 70–90% band, 710 rows averaged **78.64%** versus **78.45%** hits; this is descriptive and not a fresh calibration validation.

The archive records appearances retrospectively and may omit zero-punt appearances; pregame participation, source receipt time, contract definitions, void handling and actual opponent field position are unverified. The assumed constant baseline is not a fitted league average. No timestamped Kalshi asks, fees or fills were matched: market log loss and fee-adjusted ROI are unavailable. **No model promotion, live wiring or betting claim.**

## Custody and scoreboard

The [study](study.py) verifies the committed preregistration and planned ledger record before reading the selected data, refuses a second score, records source hashes and writes [results](results.json). Three synthetic unit tests passed for prior-only inputs, duplicate and invalid rows, scoring, clustering and adjusted p-value bounds. The scored look is recorded in the manager ledger.

The existing as-of A1/A3/A4 preregistration remains unfit and unscored under its original 30-distinct-slate and input-coverage conditions. The fwd_dec3 gate was not checked. No sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed. The broad regrade and complete prior-round review were not performed in this single-item round.

No priced 750x+ paper ticket was built or settled here; actual joint probability, maker payout and fill-adjusted EV remain unknown. Before fees, fair gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x. Free space was about 20 GiB at the start, below the 25 GiB threshold. This round created no bulky derived file to compress; no other process's files were deleted or archived.
