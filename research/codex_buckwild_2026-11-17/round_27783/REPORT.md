# Round 27783 — NBA playing-time distribution

## Head-coach review

R27782 improved some reception log-loss scores, but on exposed appearances with no market-price comparison; that is not proof of an edge. Previous rounds repeatedly recycled observations, used weak comparisons or reported gate checks as progress. This round tests one fixed component of a player forecast and reports its failures plainly. An individual critique of every previous round remains unfinished. The [preregistration](PREREG.md) considered six ideas and selected playing-time distributions from backlog B-FORM-05.

## Historical comparison

The preregistration and planned look were committed as `7f25915c8` before the study loaded the historical outcomes. Both models use the player's mean and sample standard deviation of the previous ten recorded appearances, at least seven, with standard deviation floored at four minutes. The candidate is a Student t distribution with four degrees of freedom, scaled to have the same variance as the normal baseline. The target is playing at least 20 or 30 minutes, conditional on appearing. This fixed equation is our adaptation of the backlog idea, not a previously specified backlog coefficient.

Evaluation covers **51,244 player appearances across 2,462 games**, comprising 25,418 in season 2024 and 25,826 in season 2025; 2023 supplies initial history, and earlier games in an evaluation season inform later forecasts. Forty-one invalid or other-season rows were excluded, and no duplicate player-game or player-date rows were found. Both evaluation seasons and the archive were previously exposed: forecasts use earlier appearances, but this is not an independently blinded holdout. Source hash and full counts are in [results.json](results.json).

| Minutes | Metric | Normal | Student t | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 20+ | Brier | 0.132356 | 0.134347 | +0.001991 | [+0.001748, +0.002243] | 0.0008 |
| 20+ | Log loss | 0.434231 | 0.435060 | +0.000830 | [−0.000338, +0.001997] | 0.1672 |
| 30+ | Brier | 0.129220 | 0.130931 | +0.001711 | [+0.001470, +0.001950] | 0.0008 |
| 30+ | Log loss | 0.419487 | 0.421638 | +0.002151 | [+0.000930, +0.003298] | 0.0008 |

Difference is candidate minus baseline, so positive is worse. **No comparison met the preregistered improvement criterion.** Both Brier comparisons and the 30+ log-loss comparison show significantly worse candidate scores after Holm correction over four tests. Intervals are unadjusted percentile intervals from 5,000 resamples of whole games. They do not separately handle repeated players, teams or date-wide shocks.

For 20+ minutes, candidate mean was **62.23%** against **64.10%** observed. Within its 70–90% band, the mean was **81.74%** against **77.91%** observed (7,421 player-games). For 30+, candidate mean was **27.38%** against **30.40%** observed; in its 70–90% band the mean was **81.01%** against **76.48%** observed (5,246 player-games). These selected-band statistics are descriptive and share players and games. Playing-time values come from retrospective recorded appearances: this does not model DNPs, verified pregame status, overtime, injury or contract settlement, and source receipt times are not authenticated.

No contemporaneous Kalshi asks, fees, contract terms or fills were joined. Market log loss, paper ROI and executable edge are unknown. No feature or coefficient is promoted or wired live. This is one registered look on the distinct NBA minutes-distribution target; it shares underlying historical games with prior NBA research and does not reopen the closed NBA game-winner family.

## Custody and scoreboard

[Study code](study.py), [results](results.json), the planned and scored ledger records, and the [scoped scoreboard entry](SCOREBOARD_ENTRY.md) preserve the analysis. Three synthetic tests passed for prior-only features and duplicate dates, equal variance and Holm adjustment, and bootstrap output. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27783/study.py`; its input is not immutable, so compare the source hash.

No priced 750x+ paper ticket, joint probability, fill or paper hit was produced. Fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The shared scoreboard was appended but is already modified by other work and is not included in this round's commit. The as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its existing 30-slate and coverage gates. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, placement code or protected process was accessed. Disk had about 3.9 GB free, below the 25 GB trigger; this round made no bulky derived files to compress and deleted nothing.
