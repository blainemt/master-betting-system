# Round 27879 — league congestion and soccer totals

## Head-coach review

R27878 failed to improve its historical pooled benchmark and had no executable prices. The wider program has repeatedly reused exposed samples and offered weak comparators instead of price-custodied tests; no large-parlay edge has been established. Individual substantive critiques of every prior round remain unfinished. Five possible drills and the selected equation are in [PREREG.md](PREREG.md).

## Result: protocol deviation; no supported improvement

The league-only congestion equation produced higher losses than its pooled-rate baseline on **748 Spanish league matches** in 2023–24 and 2024–25. It did not satisfy either improvement criterion. **The run is not a valid execution of the preregistered cohort**: the code required a team's previous recorded league game in any supplied season, but the prereg required it in the current or immediately preceding season. An independent metadata-only audit found three evaluation matches improperly included: two in 2023–24 and one in 2024–25. Those results also entered later expanding counts, so the deviation can affect subsequent predictions. The values below are the originally scored, invalid-protocol run, included for audit only. The fixed study is not rerun and the look counts against the cap.

| Metric | Pooled baseline | Congestion equation | Difference | 95% match-bootstrap CI | Holm p |
|---|---:|---:|---:|---:|---:|
| Brier | 0.249639 | 0.249959 | +0.000319 | [−0.000585, +0.001270] | 0.9966 |
| Log loss | 0.692428 | 0.693069 | +0.000641 | [−0.001175, +0.002547] | 0.9966 |

Lower is better. Both intervals are unadjusted percentiles from 5,000 whole-match bootstrap resamples; the two p-values are Holm-adjusted. The resampling does not independently account for shared teams, dates, model-history uncertainty, source revisions, or the broad adaptive search. The source and outcomes were previously exposed, so the chronological assessment was never an untouched holdout.

The run predicted a mean **46.13%**, against **355/748 = 47.46%** observed; the baseline averaged **46.46%**. The flagged group contained 53 matches, 25 with three or more goals, and the other group contained 695 matches, 330 with three or more goals. These are descriptive, not independent subgroup tests. No candidate forecasts fell in the 70–90% band. The proxy considers only recorded league matches; cup games, European competition, national-team duty, actual rest, travel and lineups are absent. Ten missing 2024–25 finals were excluded and can affect histories. The result cannot isolate fatigue, and an imprecisely measured null cannot exclude an effect.

## Custody, economics and next drill

The [protocol](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/SOCCER_R27879_CONGESTION_LOOK.jsonl) were committed as `78d79dc54` before loading outcomes. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `d4261fd3f` before the one run; the three tests passed, but failed to cover promoted teams whose previous game was more than one season earlier. The [result](results.json), [original scored entry](../../codex_manager/look_ledger/SOCCER_R27879_CONGESTION_SCORED.jsonl), and [correction](../../codex_manager/look_ledger/SOCCER_R27879_CONGESTION_CORRECTION.jsonl) preserve the erroneous execution and close the Spanish 2023–25 sample after its third look. No corrected rescore or window hop is authorized. Future unrelated studies need tests that explicitly verify historical eligibility for returning teams before running.

There are no matched Kalshi asks, authenticated settlement rules, fees, size or fills: market log loss, fee-adjusted ROI and executable ticket EV are unavailable. No 750x+ paper ticket was built or graded; fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. No model is promoted or wired. The as-of A1/A3/A4 coefficient study remains formally unfit and unscored under its existing gates; this round neither checks, waives nor retires them. No fwd_dec3 gate, sealed outcome, live database, real-bet file, placement code, protected process, bet or order was accessed. This single-item round did not perform broad regrading.

The shared scoreboard already has unrelated working-tree edits; this round appends the invalid-protocol disposition there and provides the same [portable entry](SCOREBOARD_ENTRY.md), without committing the shared file. Free disk is below 25 GB. This round made no bulky derived files eligible for compression; nothing was deleted.
