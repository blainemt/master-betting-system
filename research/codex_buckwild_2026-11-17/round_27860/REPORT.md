# Round 27860 — fitted soccer joint-scoring dependence

## Head-coach review

R27859 improved a basic snap-share baseline on exposed history, but it had no verified market prices, availability or prospective evidence. A run of similar historical comparisons does not establish a betting edge. This round closes one previously aborted equation test with a source-completeness gate; the next useful step is a genuinely independent, price-matched prospective test. Individual substantive critiques of every previous round remain incomplete. Five candidate drills and the one selected are in [PREREG.md](PREREG.md).

## Result

For the event that **both French Ligue 1 teams score at least twice**, a fitted Farlie–Gumbel–Morgenstern correction was compared with the product of the same team-specific historical marginals. The evaluation includes **582 matches**: 276 in 2023–24 and 306 in 2024–25. Each team needed five earlier games; a two-UTC-day lag separates history from the target. The 2021–22 and 2022–23 seasons initialize the procedure; earlier evaluation matches update later team histories and the next season's coefficient. Coefficients fitted to earlier seasons were **−0.0484** and **−0.0798**, respectively. These are regularized predictive parameters, not identified causal dependence.

| Metric | Product baseline | Fitted candidate | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.125797 | 0.125418 | −0.000379 | [−0.000568, −0.000183] | 0.00040 |
| Log loss | 0.422922 | 0.422326 | −0.000597 | [−0.001366, +0.000179] | 0.12537 |

Lower is better. Brier meets the registered improvement rule; log loss does not. The baseline averaged **18.27%**, candidate **17.96%**, versus **13.06%** observed, so both materially overpredicted the joint event. The adjustment can compensate for marginal model errors and does not establish that the inferred dependence is real. There were **zero** candidate predictions in the 70–90% band.

The percentile intervals resample whole matches; Holm adjusts the two comparisons. They do not separately account for recurring teams, shared dates, uncertainty in fitting coefficients, source revisions, or the broader adaptive search. These historical seasons were publicly exposed, not an independently blind prospective test. The two-day rule does not authenticate when source data were originally received. The baseline ignores opposition, home advantage, injuries and lineups; neither model was compared with authenticated Kalshi asks, fees, fills or contract settlement. Market log loss, paper ROI and executable edge are unavailable; nothing is promoted or wired live.

## Custody and verification

The prior attempt R27856 obtained no data and scored zero looks after its source failed. This separate [registration](../../codex_manager/look_ledger/SOCCER_R27860_FGM_LOOK.jsonl) and protocol were committed as `4f8c6d0bd` before downloading outcomes; the [scorer](study.py) and synthetic tests were committed as `0b8682942`. All four openfootball source files passed the fixed season counts and complete ordered home-and-away opponent checks. Exact archived bytes and SHA-256 hashes accompany [results.json](results.json). Three synthetic tests passed for coverage and scores, time-gap isolation, and bounded coefficient fitting. They do not establish provider accuracy or correct betting settlement. This is conservatively the **third and final broad soccer opposing-score-dependence look**, after R27846 and R27852; the [scored ledger record](../../codex_manager/look_ledger/SOCCER_R27860_FGM_SCORED.jsonl) closes that family across windows and leagues. No additional variant or window is authorized by this result.

The previously open as-of A1/A3/A4 coefficient study remains formally unfit and unscored under its original 30-slate and data-coverage gates; this round neither amends nor retires it. The earlier clock, NHL v2/v3 and 70–90% player-line work is documented in R27761, R27760 and alt-line R74. No forward gate was checked and no sealed outcomes, live database, real-bet file, placement code or protected process was accessed. No bets or orders were placed.

## Scoreboard and parlay readiness

Soccer joint-scoring candidate: n=582, log loss **0.422326**, Brier **0.125418**, mean probability **17.96%**, hit rate **13.06%**; matched market loss and paper ROI unavailable. No priced 750x+ paper ticket, verified fill, joint ticket probability or new paper hit was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; these results do not establish those economics. The shared scoreboard contains unrelated working-tree edits, so this round's portable [scoreboard entry](SCOREBOARD_ENTRY.md) is kept separately rather than staging those edits. Broad regrading was not performed in this single-item round.

Free disk fell from approximately 23 GiB to 19 GiB during the round, below the requested 25 GB threshold. This round produced no bulky derived files eligible for compression; other processes' files were not altered or deleted.
