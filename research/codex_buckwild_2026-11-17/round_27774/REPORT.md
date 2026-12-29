# Round 27774 — team sacks and interceptions joint forecast

## Head-coach review

R27773's lineman-pair model overpredicted both individual marginals and the joint event, making its dependence conclusion hard to interpret; it also lacked prices. Prior rounds repeatedly substituted exposed replays or status checks for independent economic evidence. This round tests a fixed joint equation on a different team-level target and reports marginal calibration, while treating the absence of actual market prices as a fundamental limit. Six ideas are listed in the [preregistration](PREREG.md); only the first is tested. A substantive individual critique of every prior round remains unfinished.

## Registered historical comparison

The [preregistration](PREREG.md) and shared planned look were committed as `ecdcf8dfb` before the study read outcomes. The selected idea is the IDEAS_BANK.md proposed relationship between NFL sacks and interceptions. Pressure was unavailable, so this is not a pressure-conditioned test. It compares a fixed Gaussian copula with correlation +0.15 against independent joint probabilities, using the same two marginal forecasts in both. Each defending team's marginal forecasts use only its previous 16 recorded team-games, at least eight, with a beta(1,1) smoothing prior. The event is that the opposing offense records at least three sacks suffered **and** at least one passing interception in the same game.

There were **1,088 team-games from 544 games**, 544 team-games in each of 2024 and 2025. These seasons are out of fit for the fixed dependence parameter, and all forecast inputs are from earlier weeks; the archive was already exposed, so these are not independently blinded holdouts. Input hashes and exclusions are in [results.json](results.json). Both teams from each game remain together in resampling.

| Metric | Independence | Positive copula | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.178361 | 0.178955 | +0.000594 | [−0.000508, +0.001656] | 0.5675 |
| Log loss | 0.544552 | 0.544134 | −0.000419 | [−0.003846, +0.002784] | 0.8116 |

Lower is better; difference is candidate minus baseline. Neither comparison survives the two-test Holm correction. Unadjusted intervals use 5,000 whole-game bootstrap draws; games involving the same team and week-level effects are not separately clustered. The joint event happened **242/1,088 times (22.24%)**; independence predicted **22.34%**, the candidate **24.50%**. Marginal sacks were predicted **44.19%** versus **41.64%** observed, and interceptions **49.87%** versus **49.54%**. Those marginal discrepancies and the assumed correlation limit what this comparison says about actual dependence; it does not prove the true correlation is zero or negative.

Sacks and interceptions are aggregated from recorded opposing-offense weekly player statistics, with missing stat fields interpreted as zero recorded statistics. The source is not certified complete play-by-play or an independently reconciled official team-defense feed, and corrections and overtime settlement rules were not verified. No contemporaneous Kalshi quotes, contract identities, size, fees or fills were joined. Market log loss, ask-based ROI, executable edge and parlay value are unknown. This is paper research only; **no model or coefficient is promoted or wired live**.

## Custody and scoreboard

[Study code](study.py), [results](results.json), and planned and scored shared-ledger entries preserve the comparison. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is appended to the shared scoreboard; it already contains substantial unrelated working-tree changes and those changes were not staged. No priced 750x+ ticket or paper hit was produced. Before costs the gross fair probabilities are 0.1333% at 750x and 0.1000% at 1000x.

The previously open as-of coefficient preregistration is formally reported: no fit or score was performed, and its original 30-slate and coverage requirements remain in force. The fwd_dec3 gate was not checked and no sealed outcome was opened. Reproduce against the current, hash-recorded inputs with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27774/study.py`. Two synthetic tests passed for the copula equation, prior-only forecasts and duplicate removal. No live database, real-bet data, placement code or protected process was touched. Disk was under the 25 GB trigger at checks; this round produced no bulky completed derived files to compress, and no files were deleted.
