# Round 27841 — WNBA total-distribution test: invalid cohort

## Head-coach review

R27840 tested a narrow long-snapper share threshold on exposed, appearance-conditioned data without market prices. That was not evidence of a betting edge. This round tried a more relevant game-total distribution equation, but made a source-eligibility mistake. The drill is to verify provider event classifications before any future registration and never repair this test after seeing its score. The long sequence of historical replays and gate reports has not shown a profitable price edge. Individual substantive critiques of every prior round remain unfinished. The [preregistration](PREREG.md) considered six directions and selected the idea-bank empirical-residual versus normal-tail equation, adapted from football to WNBA totals.

## Result: cohort invalid

The one-shot prequential study compared an empirical distribution of earlier total-score residuals with a normal distribution fitted to the same residuals, predicting a synthetic total of 161 or more. Its selected test data contained **461 games**, 208 in 2024 and 253 in 2025. After scoring, a source-category audit found that ESPN's `season.type = 2` includes **one All-Star game and one Commissioner's Cup game in each of 2022, 2023, 2024 and 2025**, alongside 216, 240, 240 and 286 standard games respectively. The code filtered on `season.type` but did not check `competition.type`. All-Star teams lacked prior histories and were not scoreable as target games; Commissioner's Cup games could enter training histories and the scored population. This does not meet the preregistration's intended regular-season cohort. **The study is invalid for that cohort; do not interpret the arithmetic below as evidence for or against the equation, or rerun it with a changed filter.** The source check and synthetic tests did not catch this real-provider classification error.

For audit only, the once-scored invalid selection produced the following paired arithmetic; lower loss is better. The 5,000-draw intervals resample games, and Holm adjusts only the two prespecified tests. They do not repair the eligibility failure or account for repeated teams, dates, source revision or wider adaptive selection.

| Loss | Normal baseline | Empirical candidate | Difference | 95% game-bootstrap interval | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.238678 | 0.238952 | +0.000274 | [−0.000987, +0.001567] | 1.000 |
| Log loss | 0.669874 | 0.670449 | +0.000575 | [−0.002058, +0.003315] | 1.000 |

On the invalid selection, the candidate averaged 56.63% versus 56.62% observed; its 70–90% band contained 86 games averaging 75.83% versus 74.42% observed. These descriptive numbers have the same cohort limitation. There are no matched Kalshi asks, settlement mappings, fees, depth or fills, so market log loss, paper ROI and execution edge are unavailable. No promotion or live wiring.

## Custody and verification

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/WNBA_R27841_TOTAL_RESIDUAL_LOOK.jsonl) were committed in `a5c71b772` before historical target outcomes were downloaded; the [implementation](study.py) and [three synthetic tests](test_study.py) in `055d11428`; and the four compressed original source responses in `7856c2e50` before scoring. The tests passed for parsing and duplicate conflicts, date leakage and score arithmetic, but did not exercise provider competition types. [Results and source hashes](results.json) preserve the original arithmetic. The [scored ledger record](../../codex_manager/look_ledger/WNBA_R27841_TOTAL_RESIDUAL_SCORED.jsonl) marks the cohort invalid and consumes one look; no filtered rescore was performed. The source-category counts above are a post-score integrity audit, not a new outcome comparison. A future study would need separately justified data and eligibility and must respect the family and sample caps.

The as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its existing 30-slate and coverage requirements. The earlier clock, NHL v3 and player-line curve studies are recorded in R27761, R27760 and alt-line R74. No fwd_dec3 gate was checked; no sealed outcomes, live databases, real-bet files, placement code or protected processes were accessed. No bets or orders were placed.

The [separate scoreboard entry](SCOREBOARD_ENTRY.md) records the invalid study; the shared scoreboard has unrelated pre-existing edits and was not staged. No priced 750x+ ticket, verified fill, joint EV or new paper hit was produced. Gross pre-fee fair break-even is 0.1333% at 750x and 0.1000% at 1000x. This one-item round did not regrade all legs. Disk was below 25 GiB; the newly collected source files are compressed, and no files were deleted or other processes' artifacts altered.
