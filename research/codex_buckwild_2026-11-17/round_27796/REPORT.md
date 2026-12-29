# Round 27796 — defensive-lineman sack calibration

## Head-coach review

R27795's recency model worsened both scores on exposed defensive-back appearances and did not establish market value. Earlier rounds too often treated repeated status checks, window hopping, or replays against weak controls as independent progress. The drill here is to fix an observed probability failure under a frozen, chronological comparison and be clear about what it cannot prove. A substantive individual critique of all previous rounds remains unfinished. The [preregistration](PREREG.md) lists six candidate ideas and selects one.

## Walk-forward historical result

The R27773 selected lineman marginal probabilities were grossly overconfident. This round tests the idea bank's Platt calibration layer on that same gamma-Poisson marginal, refitting an intercept and log-odds coefficient with only earlier season/weeks. The 2022–23 appearances provide initial training, and 2024–25 are sequential evaluation weeks. Predictions use the same top two eligible recorded defensive linemen per team-game and the same earlier eight-appearance sack-credit mean as R27773. There are 36 test folds: the first fit has 2,170 training rows, the last 4,276. The logged fold coefficients are in [results.json](results.json).

The test covers **2,170 player-games, 227 players, 1,085 team-game pairs and 544 games**; there were 1,088 and 1,082 player-games in 2024 and 2025. The protocol and planned look were committed as `26f6e0790` before this round read historical outcome rows. Input hashes and every selected game/team/player identity match R27773. **This is the second conservative look on that overlapping sample**: R27773 had already reported the marginal calibration error. Although each forecast's fit is chronological, the seasons and outcome sample are exposed, and the choice of repair used that earlier result. They are not independently blinded held-out seasons.

| Metric | Original marginal | Platt candidate | Candidate − original | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.250793 | 0.200093 | −0.050700 | [−0.059024, −0.042335] | 0.000400 |
| Log loss | 0.708330 | 0.589475 | −0.118855 | [−0.139048, −0.100021] | 0.000400 |

Both losses improve under the two-comparison Holm correction. The 5,000-resample percentile intervals are unadjusted and cluster games, preserving players in the same game; they do not separately cluster repeated players or common weeks, or account for refitting uncertainty. The p-values address only the two prespecified comparisons and not the larger adaptive research program.

The original mean predicted **48.82%**, the candidate **30.87%**, and the recorded hit rate was **28.80%** (625/2,170). The candidate had no forecasts in the inclusive 70–90% band. The broad improvement is a repair of a known misspecified baseline, not evidence that the calibrated numbers are accurate for every player, that the dependence model is fixed, or that a market is mispriced. Pair selection conditions on a recorded appearance; it is not a verified pregame roster or availability rule. Source receipt time, official settlement and void treatment were not verified.

No timestamp-matched Kalshi prices, depth, fees or fills were available, so market log loss, paper ROI and executable edge remain unknown. No priced 750x+ ticket, joint forecast or paper hit resulted. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. **No promotion or live wiring.** A separate prospective, price-matched test would be necessary.

## Custody and limits

The [study](study.py) verifies the committed registration, six source hashes, all overlapping player identities and counts, and refuses a repeated score. Two synthetic checks passed for prior-week isolation and prior-only pair selection. The two-comparison result and sample look are recorded in the shared ledger. The scoped [scoreboard entry](SCOREBOARD_ENTRY.md) preserves the result without staging unrelated existing changes to the shared scoreboard. The original as-of A1/A3/A4 coefficient preregistration is formally reported unfit and unscored; its 30-slate and coverage conditions remain unchanged. Earlier work completed the requested NHL grade/v3 study, clock comparison and player-line reliability curve. No fwd_dec3 gate, sealed outcomes, live database, real-bet file, placement code or protected process was accessed. The broader requested consolidation was outside this single-item round. Disk was below 25 GB free; this round created no bulky derived files to compress, and deleted nothing.
