# Round 27871 — scoring-environment conditioned spread/total joint

## Head-coach review

R27870's direct joint estimate failed to beat its independence product, and its exposed history and lack of prices supplied no evidence of a betting edge. Across prior rounds, repetitive status checks, recycled samples, weak comparators and missing execution data have limited progress. Individual substantive critiques of every previous round remain unfinished. The [preregistration](PREREG.md) considers five drills and selects the scoring-environment equation.

## Result

Conditioning the spread/total joint forecast on recent team scoring environment **did not improve** the pooled joint-rate forecast. The event is home win by at least two goals **and** at least three total goals, as recorded in regulation. This is an unpriced synthetic event, not a verified Kalshi contract.

The chronological evaluation used **592 matches**: 296 in each of 2023–24 and 2024–25; 20 evaluation matches lacked the required team history. Two earlier seasons initialized the histories, and earlier evaluation dates updated later forecasts. Same-date outcomes never entered one another's forecasts. The source is exposed retrospective data, not a blind prospective holdout. Of the evaluated matches, 391 were in the high-scoring-environment group. The outcome occurred **113/592 = 19.09%** of the time; the pooled forecast averaged **21.59%**, and the conditioned forecast **21.70%**.

| Metric | Pooled baseline | Conditioned | Difference | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.155199 | 0.155450 | +0.000251 | [−0.000989, +0.001509] | 1.000 |
| Log loss | 0.489676 | 0.490489 | +0.000814 | [−0.002962, +0.004727] | 1.000 |

Lower is better; neither metric met the prespecified improvement rule. There were zero candidate forecasts in the 70–90% band. This is a fixed binary scoring-environment split, not evidence against every form of conditioning. The pooled baseline uses only prior matches with sufficient team history, so its sample and history differ from R27870. Whole-match bootstrap intervals do not separately account for shared teams or dates, estimated histories, source revisions, or the wider adaptive search; Holm adjustment covers only this round's two comparisons.

There are no authenticated timestamp-matched Kalshi asks, fees, depth, fills or settlement terms. Market log loss, ask-based ROI and execution value are unavailable. Nothing is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/SOCCER_R27871_ENVIRONMENT_LOOK.jsonl) were committed as `7666f1141` before accessing the source outcomes; the [scorer](study.py) and three passing synthetic tests were committed as `f9b54e4f2` before the one analysis. Tests cover same-date isolation, minimum history and scoring arithmetic. [Results and source hashes](results.json) and the [scored record](../../codex_manager/look_ledger/SOCCER_R27871_ENVIRONMENT_SCORED.jsonl) preserve the outcome. This is the second identified spread/total joint family look after R27870 and the **third and final overlapping Bundesliga 2023–25 sample look** after R27869 and R27870. The sample is closed. Older unindexed work cannot be ruled out.

The as-of A1/A3/A4 coefficient protocol remains formally unfit and unscored under its existing 30-slate and coverage gates; this study does not check, waive or retire those gates. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code or protected process was accessed; no bets or orders were placed.

## Scoreboard and parlay readiness

The [scoreboard entry](SCOREBOARD_ENTRY.md) preserves this model-only result. No priced 750x+ ticket, verified fill, paper hit, joint ticket probability or paper ROI was produced. Before costs, gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x; this test establishes no ticket economics. This single-item round did not regrade all settled legs. The shared scoreboard has unrelated working-tree edits; this round's entry is appended there without staging those edits and is committed separately for custody.

Free disk was below 25 GiB. This round created no bulky derived files to compress; no files were deleted or taken from another process.
