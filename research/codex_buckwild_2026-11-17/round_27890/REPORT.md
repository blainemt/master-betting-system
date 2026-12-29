# Round 27890 — halftime leader scoring

## Head-coach review

R27889's joint-probability candidate improved Brier but worsened log loss on previously exposed, unpriced data; that does not establish an edge, especially with retrospective participation and uncertain marginals. The long sequence of unpriced replays and thin baselines is not evidence of winning tickets. The next drill is to validate any promising equation against timestamped, executable asks and authentic settlement, not to mistake a small historical gain for profit. Individual substantive reviews of all prior rounds remain unfinished. The [preregistration](PREREG.md) lists five candidate ideas and fixes this one before the source outcomes were fetched.

## Result

In Dutch top-division matches with a halftime leader, predict whether that team scores at least once in the second half. The baseline uses the earlier-date league rate; the candidate also uses whether the lead is one goal or at least two, with fixed shrinkage toward that league rate. Warm up on 2021–23 and evaluate 2023–25 with expanding earlier dates. All matches on the same date are forecast before any of that date's outcomes update the history. This is an adaptation of game-script and first-half/remaining-game pace ideas; it is a prediction test, not a causal estimate.

| Metric | Pooled baseline | Lead-size candidate | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.227197 | 0.226537 | −0.000660 | [−0.003410, +0.002043] | 1.000 |
| Log loss | 0.647067 | 0.645615 | −0.001453 | [−0.007313, +0.004309] | 1.000 |

Lower is better. Neither improvement meets the preregistered Holm threshold. There were **378 matches** over 177 dates: 190 in 2023–24 and 188 in 2024–25. Leaders scored in 252/378 (**66.67%**); mean candidate probability was **60.75%**, versus 60.61% for the baseline. One-goal leaders scored in 166/257 matches; leaders of two or more scored in 86/121. Those groups are descriptive, not separate significance tests. No candidate forecasts fell in the 70–90% band.

The four source seasons each passed the complete 306-fixture schedule and score checks. The full-time 0–0 result allows a missing halftime score to be inferred as 0–0; tied halftime games are outside the target. The source is retrospective, with no certified actual information receipt times. Evaluation predictions are out of fit by date, but the seasons are not certified untouched or prospectively frozen. The 5,000-draw bootstrap resamples whole matches and its intervals are unadjusted; it does not separately account for repeated teams or dates, uncertainty in the expanding histories, source revisions, or the wider adaptive search. The comparator is a simple league rate, not a live market or a strong team-specific model.

## Custody and practical limits

The protocol and [planned ledger entry](../../codex_manager/look_ledger/SOCCER_R27890_LEAD_GOAL_LOOK.jsonl) were committed as `0ffd473b9` before acquiring source scores; the [scorer](study.py) and four passing synthetic tests were committed as `d89454bf2` before its single run. Source SHA-256 hashes, coverage and exact metrics are in [results.json](results.json); the four source archives are retained alongside it. The [scored ledger entry](../../codex_manager/look_ledger/SOCCER_R27890_LEAD_GOAL_SCORED.jsonl) records this as the first identified look on this family and sample. Older unindexed work cannot be ruled out. Do not rerun this look or use a new window to evade the family cap.

No authenticated Kalshi asks, contract mapping, fees, size or fills were available: market log loss, paper ROI and executable edge cannot be calculated. No 750x+ paper ticket was built or graded, so its joint probability, fill-adjusted EV and realized hits are unavailable. Fair gross breakeven is 0.1333% at 750x and 0.1000% at 1000x before costs. Nothing is promoted or wired live. The as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its original 30-slate and coverage gates; this round did not waive or retire it. The previously completed live-clock, NHL v3 and player reliability work is in R27761, R27760 and alt-line R74. No fwd_dec3 gate, sealed outcomes, live database, real-bet files, protected processes, placement code, bets or orders were accessed. Broad regrading was not performed in this one-item round.

Free disk fluctuated during the round and was approximately 5 GiB at the final check, below the 25 GB trigger. The four retained input archives total roughly 360 KiB; no bulky derived files were created by this round to compress, and no other files were altered or deleted. The shared scoreboard already contained unrelated edits, so this round's entry is also preserved in [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md) without committing those edits.
