# Round 27797 — college playing-time distribution

## Head-coach review

R27796 repaired a known sack-probability failure on exposed history but still lacked market prices and independent validation. Earlier rounds burned effort on repeated waiting, weak controls and recycled samples. This round tested one fixed distribution and reports the mixed result rather than treating a lower loss as a betting edge. A substantive individual critique of every preceding round remains incomplete; the [preregistration](PREREG.md) lists six candidate ideas and fixes the selected equation.

## Registered historical comparison

The backlog's B-FORM-05 asks for playing-time distributions. The selected adaptation models transformed minutes with a normal distribution, yielding a bounded logit-normal candidate; the comparator is normal on the original minute scale. Both use the previous ten recorded appearances, at least seven, strictly before the target date. No same-day or future appearance enters a forecast. The exact transformation, floors, selection and thresholds were committed as `45c3fb152` before this study loaded the historical outcome data.

The 2023–24 encoded seasons supply history; evaluation is on 2025–26 encoded seasons, with earlier evaluation games allowed as history for later ones. The test comprises **216,161 player-games, 12,587 games and 6,735 players**; 108,548 observations are in 2025 and 107,613 in 2026. Of 799,664 source rows, 296,929 did not meet the combined validity and participation filters, 42 belonged to duplicate player-date groups, and 286,532 were history or lacked sufficient history. The archive and these seasons were previously exposed in other studies. This is a chronological, out-of-fit comparison, not an independently blinded evaluation. Eligibility conditions on a recorded appearance and excludes values over 60 minutes, so it does not forecast lineup availability or exceptionally long games. Receipt and correction timing were not independently verified.

| Minimum minutes | Metric | Normal | Logit-normal | Candidate − normal | Game-clustered 95% CI | Holm p |
|---:|---|---:|---:|---:|---|---:|
| 20 | Brier | 0.142539 | 0.144105 | +0.001566 | [+0.001464, +0.001668] | 0.000800 |
| 20 | Log loss | 0.467425 | 0.463795 | −0.003631 | [−0.004454, −0.002814] | 0.000800 |
| 30 | Brier | 0.126678 | 0.126797 | +0.000119 | [+0.000061, +0.000178] | 0.000800 |
| 30 | Log loss | 0.400374 | 0.397569 | −0.002806 | [−0.003457, −0.002141] | 0.000800 |

Lower is better. Both log-loss improvements survive the four-comparison Holm adjustment; both Brier comparisons move in the wrong direction. The intervals are unadjusted percentile intervals from 5,000 game-cluster bootstrap draws, and Holm p-values are from the specified centered-bootstrap procedure. They preserve dependence within a game but do not separately account for repeated players, dates or uncertainty in estimating each player's recent distribution. Multiplicity outside these four comparisons and the adaptively selected research program is not addressed.

At 20 minutes the candidate averaged 53.10% versus 56.96% observed; its inclusive 70–90% band contained 31,480 appearances, averaging 80.79% predicted versus 81.64% observed. At 30 minutes it averaged 22.68% versus 26.09% observed; its 12,315 band appearances averaged 79.41% predicted versus 76.14% observed. These selected bands are descriptive and correlated, not independently validated calibration or a proposed haircut.

## Economics and custody

There are no timestamp-matched Kalshi prices, fees, verified settlement rules or fills in this comparison. Market log loss, paper ROI and executable edge are unavailable. No priced 750x+ paper ticket, joint forecast or hit was produced; before costs, fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x. **No promotion or live wiring.**

The [study](study.py) checks the committed preregistration and planned look before reading its historical inputs, records the four input hashes and refuses a repeated score. Two synthetic tests passed for chronological history, duplicate-date exclusion, probability arithmetic and Holm adjustment. The [results](results.json) and scored ledger entry preserve the outcome; this is the first identified look on this college minutes family and sample, not an assertion that the source was untouched. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the shared scoreboard; pre-existing unrelated scoreboard changes were not staged.

The existing as-of A1/A3/A4 coefficient preregistration is formally reported unfit and unscored with its original 30-slate and coverage gates. The earlier clock, player-line reliability and NHL work are documented in R27761, alt-line lane R74 and R27760. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, protected process or placement code was accessed. The broad regrade of all settled legs and individual review of every previous report remain unfinished. Free disk was approximately 3.6 GiB, below the requested 25 GB threshold; this round created no bulky derived files to compress and did not delete or archive anyone else's files.
