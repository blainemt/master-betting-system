# Round 27780 — opposing running-back and receiver under joint

## Head-coach review

R27779 improved one goalie-save score but remained miscalibrated, exposed and unpriced; that sample is closed. Past rounds have too often recycled historical outcomes, used weak comparators, or reported gate checks as progress. This round tests one registered parlay-relevant equation and reports where its inputs fail. A substantive individual critique of every prior report remains unfinished. The preregistration lists six hypotheses; only the opposing-player joint was tested.

## Historical comparison

The [preregistration](PREREG.md) and planned ledger record were committed as `f1b58e1be` before this study read outcomes. The idea bank proposes an opposing running-back rush NO × receiver NO pair. We compare independent Poisson marginal forecasts with the same marginals joined by a fixed +0.15 Gaussian copula. The event is the selected running back recording at most 14 carries and the opposing selected receiver at most two receptions. Each player's mean uses their preceding eight recorded appearances (minimum five); the RB and receiver are selected by prior carries and targets respectively. This is a count-based adaptation, not a test of rushing yards or a particular listed contract.

The study has **1,088 directional pairs across 544 games**, half in each of 2024 and 2025. No duplicate eligible player-game or player-week records or inconsistent team mappings were removed. Input hashes and exclusions are in [results.json](results.json). The fixed parameter uses no evaluation outcomes and inputs are prior-only, but the archive has been exposed; the test seasons are not independently blinded. Selection requires the players to appear in the retrospective data, so it is not a deployable pregame selection or an availability forecast.

| Metric | Independent | Copula | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.092726 | 0.092438 | −0.000288 | [−0.000680, +0.000095] | 0.1412 |
| Log loss | 0.334976 | 0.330022 | −0.004954 | [−0.008126, −0.002048] | 0.0040 |

Difference is copula minus independent; lower is better. Only log loss meets the preregistered two-test Holm criterion. Unadjusted intervals use 5,000 whole-game bootstrap resamples; repeated players and shared weeks are not separately clustered. The event occurred **117/1,088 (10.75%)** versus **8.28%** under independence and **9.11%** under the copula. The running-back marginal averaged **55.03% predicted versus 55.42% observed**, while the receiver marginal averaged **14.85% predicted versus 18.11% observed**. The latter miscalibration can itself explain part of the copula's improvement, so this does not establish positive dependence between well-calibrated marginals. The candidate's 70–90% band contains just one pair, insufficient for a calibration conclusion.

No historical source receipt times, pregame availability, contract definitions, void rules, simultaneous Kalshi asks, size, fees or fills were established. Market log loss, ask-based ROI and executable joint edge are unknown. **No promotion or live wiring.** This registered pair sample and family have one scored look; the player appearances overlap other prop studies and are exposed.

## Custody and scoreboard

[Study code](study.py), [results](results.json), the planned and scored ledger records, and the [scoped scoreboard entry](SCOREBOARD_ENTRY.md) preserve this comparison. Two synthetic tests passed for chronological feature inputs, reciprocal opponents, and copula bounds. The shared scoreboard already contains unrelated working-tree changes; this round's entry was appended without staging those changes. No priced 750x+ paper tickets or paper hits were produced; gross fair break-even is 0.1333% at 750x or 0.1000% at 1000x before costs.

The existing as-of coefficient preregistration remains unfit and unscored under its original 30-slate and coverage conditions. No fwd_dec3 gate check, sealed outcomes, live database, real-bet data, placement code or protected process was accessed. The filesystem had approximately 20 GB free, below the 25 GB threshold; this round made no bulky derived files to archive. Nothing was deleted or compressed from another process.

Reproduce with `OPENBLAS_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27780/study.py`; source files can change, so their recorded hashes matter. The unit tests run with `OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27780 -p 'test_study.py' -v`.
