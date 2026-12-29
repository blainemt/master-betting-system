# Round 27850 — recent-form shrinkage in EPL scoring

## Head-coach review

R27849 did not score its equation because the frozen source-coverage gate failed. That was the correct stop, but it delivered no predictive or economic result. The wider run of unpriced, exposed historical tests has not demonstrated a betting edge; weak comparators and repeated adaptive searches require more restraint, not stronger claims. Individual substantive critiques of every earlier round remain unfinished. Six candidate drills and the selected equation are in the [preregistration](PREREG.md).

## Result: improvement did not clear the registered gate

For home teams scoring at least two goals, a fixed five-pseudo-game shrink of recent team goals toward the earlier league scoring rate improved both scores versus the unshrunk ten-game mean. **Neither improvement reached the preregistered Holm-adjusted 0.05 threshold** (both adjusted p = 0.05039). This is not a pass, even though both unadjusted 95% intervals exclude zero. The test used 745 matches, 371 in 2019–20 and 374 in 2020–21; 2018–19 initializes the history. Earlier evaluation games update later forecasts, subject to the fixed two-UTC-date lag. The historical seasons were already exposed; this is a chronological out-of-fit comparison, not a blind prospective holdout.

| Metric | Unshrunk baseline | Shrinkage candidate | Candidate − baseline | 95% match-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.231829 | 0.228018 | −0.003810 | [−0.007468, −0.000227] | 0.05039 |
| Log loss | 0.660719 | 0.647964 | −0.012755 | [−0.024195, −0.001963] | 0.05039 |

The baseline averaged 37.81% and the candidate 38.97%, versus a 40.81% observed hit rate. The candidate's descriptive 70–90% band contains only six matches, averaging 73.73% forecast and 50.00% hits; it cannot establish a general haircut. Whole-match bootstrap intervals do not independently account for repeated teams or shared dates, training-history uncertainty, provider revisions, or the wide adaptive research program. The fixed five-game prior was not tuned here. Both models use a Poisson assumption and ignore the opponent and lineup, so the comparison does not show that the candidate beats a realistic market model.

## Custody, limits and scoreboard

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/EPL_R27850_LOOK.jsonl) were committed as `71623c6b1` before scoring; the [scorer and synthetic tests](study.py) were committed as `02ab52778`. Three synthetic checks passed for Poisson arithmetic, previous-date and same-date isolation, and score/Holm arithmetic. The source hashes and complete 380-match season checks passed. [Results](results.json) and the [scored record](../../codex_manager/look_ledger/EPL_R27850_SCORED.jsonl) preserve this look. This is conservatively the **third and final look on the overlapping sample** and the second identified look on the broader recent-form family; the sample is closed, including its subsets. Older unindexed overlap cannot be excluded. Do not rerun the look or shift its window to reset a cap.

No authenticated, matched Kalshi asks, fees, depth, settlement terms or fills were available. Model-versus-market log loss, ask-based ROI, executable edge and parlay EV are unavailable; no change is promoted or wired live. No 750x+ paper ticket or paper hit was produced. Gross fair pre-fee break-even is 0.1333% at 750x and 0.1000% at 1000x, not an estimated edge.

The existing as-of coefficient study remains formally unfit and unscored under its unchanged 30-slate and coverage gates. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet files, placement code, protected processes, bets or orders were accessed. The [scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the pre-existing modified shared scoreboard; unrelated edits were not staged. Disk was under 25 GB free; this round made no bulky derived files eligible for compression. No files were deleted.
