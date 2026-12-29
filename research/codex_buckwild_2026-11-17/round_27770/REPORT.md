# Round 27770 — long field-goal count dispersion

## Head-coach review

R27769's shared-opportunity joint model worsened Brier, and its underpredicted marginals limited the interpretation. Earlier rounds too often repeated the same exposed data, used weak comparators, or reported gate status as progress. This round tested one fixed equation, recorded every comparison and treated the result as historical evidence only. The preregistration lists six ideas; only the long field-goal count equation was tested.

## Result

The [preregistration](PREREG.md) and planned ledger entry were committed as `fc5dbf299` before this study read outcomes. For a kicker with at least five recorded prior appearances, both forecasts use the mean 40+-yard field goals made over the preceding eight recorded appearances. A negative binomial with variance `mu + 0.15*mu²` is compared with Poisson at the identical mean. This tests the idea bank's count-dispersion idea on the long-field-goal target; it does not measure weather, defense, kick opportunities or roster availability.

The exposed 2024–25 archive supplies **1,013 kicker appearances across 539 games**: 509 in 2024 and 504 in 2025. No duplicate player/game or player/week rows were removed. Target seasons were not used to select this fixed equation; historical player means use only earlier weeks. The archive itself has already been examined, so this is not an independently blinded holdout. It overlaps R27768–R27769 and is conservatively the **third and final look on that kicker sample**. No new variants or windows on this sample.

| Threshold | Score | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ long makes | Brier | 0.267826 | 0.267048 | −0.000778 | [−0.002054, +0.000525] | 0.235753 |
| 1+ | Log loss | 0.739673 | 0.737220 | −0.002454 | [−0.005437, +0.000601] | 0.219956 |
| 2+ long makes | Brier | 0.163199 | 0.162090 | −0.001109 | [−0.001514, −0.000712] | 0.000800 |
| 2+ | Log loss | 0.525618 | 0.521282 | −0.004336 | [−0.005597, −0.002996] | 0.000800 |

Difference is candidate minus baseline, so negative favors the candidate. The two 2+ comparisons pass the four-test Holm correction; neither 1+ comparison does. The Poisson baseline is simple. Game-bootstrap intervals use 5,000 draws and are unadjusted; repeated kickers and shared week effects are not separately clustered. Finite bootstrap resolution limits the smallest reported p-value.

For 1+ long makes, the candidate averaged **50.20%** versus **55.18%** observed. Within its 70–90% band it averaged **75.04% versus 55.56%** observed, over just 72 kicker appearances. For 2+, overall prediction was **19.28% versus 18.85%** observed; its 70–90% band was empty. These are descriptive summaries, not additional significance tests. The sample conditions on a recorded appearance, and historical source receipt times and listed contract settlement/void rules were not verified.

No contemporaneous Kalshi asks, depth, fees or fills were joined, so market log loss, paper ROI and executable edge are unavailable. Neither result is promoted or wired live. The as-of coefficient study remains under its original 30-slate preregistration; no forward gate or sealed outcome was checked.

## Scoreboard, checks and custody

NFL kicker 40+ makes: candidate log loss **0.737220 / 0.521282** for 1+ / 2+, versus Poisson **0.739673 / 0.525618**; calibration is above. Ask-based performance is unavailable. This round built no priced 750x+ paper tickets and recorded no paper hits; joint ticket chance and fill remain unknown. Gross fair break-even at 750x / 1000x is 0.1333% / 0.1000% before costs. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the shared scoreboard, which has substantial unrelated uncommitted work and is not staged here.

`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27770/study.py` reproduces the analysis using the hashed inputs recorded in [results.json](results.json). Two synthetic unit tests passed, covering chronological isolation, duplicate exclusion, probability boundaries and Holm adjustment. No bets, RFQs, live DBs, protected processes, sealed outcomes, real-bet data or placement code were touched. Available disk was approximately 4.1 GiB (<25 GB). This round created no bulky finished derived files to compress; other workers' files and the active log were left alone, and nothing was deleted.

A substantive individual critique of every prior round and a complete regrade of all settled real/paper legs remain unfinished; the old reports include embargo-sensitive material. No claim is made that those broad tasks were completed.
