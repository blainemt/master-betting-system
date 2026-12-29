# Round 27891 — second-half goal by the trailing team

## Head-coach review

R27890's lead-size model did not convincingly beat its baseline, and a small historical improvement with no prices would still not prove a tradable edge. Repeated unpriced historical studies cannot establish that a 750x ticket has positive value. The next drill is independently timestamped game-state forecasts and executable asks. Individual substantive reviews of all prior rounds remain unfinished. Five ideas and the fixed selection are in [PREREG.md](PREREG.md).

## Result

For Dutch league matches with a halftime leader, predict whether the trailing team scores in the second half. A fixed equation shrinks separate one-goal and multi-goal deficit rates toward the earlier-date league rate. The comparator uses that earlier-date league rate alone. Warm up on 2021–23 and forecast 2023–25 by date, updating only after all games on the date are forecast. This targets a goal by the trailing team, not a comeback or the goal by the leader tested in R27890; it is predictive, not causal.

| Metric | Baseline | Candidate | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.250882 | 0.248849 | −0.002032 | [−0.005253, +0.001154] | 0.4247 |
| Log loss | 0.694913 | 0.690847 | −0.004066 | [−0.010552, +0.002346] | 0.4247 |

Lower is better. Neither comparison met the fixed Holm-adjusted threshold. Of **378 matches** over 177 dates, trailing teams scored in **189 (50.0%)**; mean candidate probability was 48.36% versus baseline 48.23%. They scored in 139/257 matches with a one-goal deficit and 50/121 with larger deficits; those are descriptive groups, not separate hypothesis tests. No candidate probabilities were in the 70–90% band.

These matches were already examined in R27890. Each prediction is chronologically out of fit, but the sample is exposed, not an independently untouched holdout. This is the second recorded look on the match sample; the 3-look limit applies across windows. The match bootstrap intervals are unadjusted and condition on fitted histories; they do not separately address shared teams or dates, archive revisions, or the broad adaptive search. Retrospective scores do not certify actual information receipt at halftime. The comparator is a simple league rate, not a live market or a strong team-specific model.

## Custody and economics

The [protocol](PREREG.md), input hashes, and [planned look](../../codex_manager/look_ledger/SOCCER_R27891_TRAIL_GOAL_LOOK.jsonl) were committed as `ec87b1eb1` before this test opened the outcomes. The [implementation](study.py) and three passing synthetic tests were committed as `74fd9dd37` before the one scoring run. The [scored look](../../codex_manager/look_ledger/SOCCER_R27891_TRAIL_GOAL_SCORED.jsonl) and [results](results.json) record the count, hashes, sample coverage and exact scores. No further run was made. Four archived seasons passed the fixed 306-fixture and complete score checks. R27890 had already exposed the archived matches, so the commit is not a claim of blind custody.

There were no authenticated Kalshi asks, fees, depth, fills or mapped settlement rules, so market log loss, ROI and executable edge are unavailable. No priced 750x+ paper ticket was built or graded; the joint probability, fill-adjusted EV and paper hits are unavailable. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. No candidate was promoted or wired live. A1/A3/A4 as-of coefficients remain formally unfit and unscored under their existing capture and coverage gates; no gate was waived and no new forward cohort was opened.

The shared scoreboard has unrelated pre-existing edits; this round's scoped update is in [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md), without including those edits in the commit. No sealed outcomes, fwd_dec3 gate, live database, real-bet file, placement code, bet, order or protected process was accessed. Available disk was about 5 GiB, below the 25 GB trigger; this round produced no bulky derived files to compress and did not delete or alter anyone else's files.
