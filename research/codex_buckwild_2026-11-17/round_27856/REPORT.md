# Round 27856 — joint soccer scoring study aborted before source data

## Head-coach review

R27855's rest adjustment did not pass its improvement rule, and its unpriced, exposed historical sample cannot establish a betting edge. Earlier rounds have too often recycled outcomes or used weak baselines; the next useful result needs credible source custody and an eventual price-matched prospective test. An individual substantive critique of every previous round remains unfinished. The [preregistration](PREREG.md) considers five directions and selects one dependence equation.

## Result: no score

The registered historical test asked whether a dependence coefficient, fitted only on earlier French Ligue 1 seasons, improves prediction that both teams score at least twice. It would compare the fitted FGM joint equation with the product of the same team probabilities, using Brier and log loss with Holm adjustment. The 2023–24 and 2024–25 evaluation seasons would be chronological out-of-fit but publicly exposed, not a blind prospective holdout.

**No data, coefficients, predictions or scores were obtained.** The first requested CSV redirected to an HTTPS connection that failed with `SSL: UNEXPECTED_EOF_WHILE_READING`; the study recorded an [abort](../../codex_manager/look_ledger/SOCCER_R27856_FGM_ABORT.jsonl) and did not attempt the remaining seasons. This is a source-access failure, not evidence for or against the equation. The abort counts **zero** scored looks. The broad soccer opposing-score-dependence family remains at the two earlier indexed looks, R27846 and R27852; the three-look cap still applies across windows and leagues. No retry of this preregistered one-shot was performed. A later separately registered study would need to establish an accessible, complete source before making a score and account for the prior family looks.

The first preflight stopped without requesting data because it failed to recognize R27852's `SCORED_EXPLORATORY` ledger status. The code was corrected to count that status, committed, and the one source attempt then failed as above. The protocol and [planned look](../../codex_manager/look_ledger/SOCCER_R27856_FGM_LOOK.jsonl) were committed in `07e4d6704` before any outcome request; the [implementation](study.py) and correction were committed in `581278584` and `ae6e0474f`. Three synthetic tests passed for date separation, round-robin integrity and coefficient fitting. They do not demonstrate that the actual provider files meet the contract or that the model works.

## Scoreboard and custody

There is no new model or market log loss, calibration, paper ROI, 750x+ ticket, fill-adjusted joint probability or paper hit. The [scoreboard entry](SCOREBOARD_ENTRY.md) records the no-score disposition; the shared scoreboard has unrelated working-tree changes and was not staged. Gross fair break-even before costs remains 0.1333% at 750x and 0.1000% at 1000x. No model is promoted or wired live.

The as-of coefficient A1/A3/A4 preregistration remains formally unfit and unscored under its existing 30-slate and coverage gates; this does not amend or retire it. The earlier clock, NHL v2/v3 and player-line curve work is reported in R27761, R27760, the December 9 clock build and alt-line R74. No fwd_dec3 gate check, sealed outcome, live database, real-bet file, placement code or protected process was accessed; no bet or order was placed. Free disk was about 23 GiB, below the 25 GB trigger; this round made no bulky derived files eligible for compression, and deleted nothing. Broad regrading was not performed in this single-item round.
