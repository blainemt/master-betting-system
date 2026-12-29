# Round 27761 — college live clock research

## Coach review

R27760 did useful work: it closed the frozen NHL grade and its new workload feature failed to improve the incumbent. The long run of status-only rounds before it was not progress. Prior rounds repeatedly confused exposed replays, thin or unverified quotes, recycled slices and window hopping with independent evidence. The drill is a single registered, chronologically fit comparison, then demand a real prospective market test before promotion.

Six future ideas are in the prereg: clock interactions, possession, intentional fouling, pregame spread decay, scoring runs and bonus states. This round tests one family: whether a clock-dependent score-and-spread model improves on the same inputs without time. It does not test the other five ideas.

## Walk-forward result

For men's college basketball, historical second-half play states at 16, 12, 8 and 4 minutes remaining are aligned to the most recent earlier-or-equal play clock. The baseline uses score margin and a historical provider's home closing spread; the candidate adds remaining-time, period and time interactions. Date-by-date fits use only earlier UTC dates; each game has equal weight in fitting and scoring. Each snapshot is an observation, not an independent game. The period indicator is constant in this second-half-only sample, and possession could not be established from the available play attribution. The spread was collected retrospectively and is **not authenticated as a pretip capture**. The play-by-play is also retrospective and not independently timestamp-certified.

Input: 1,006 scheduled pre-November-25 games with a unique historical explicit close and available join; 1,000 complete final-score-consistent games, 3,999 states. Six summaries failed final-score agreement. The walk-forward test covers **718 games, 2,871 states, November 8–24, 2026 UTC**. It excludes the later sealed college cohort and the closed NBA game-winner family. This archive is previously exposed historical data, not an untouched prospective cohort.

| Metric | No-clock baseline | Clock model | Clock − baseline | 95% game-cluster bootstrap CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.085242 | 0.084802 | −0.000439 | [−0.000632, −0.000251] | 0.000800 |
| Log loss | 0.267788 | 0.266543 | −0.001245 | [−0.001693, −0.000827] | 0.000800 |

Both prespecified comparisons survive the two-test Holm correction. The small improvement is evidence that elapsed time adds predictive information against this particular weak no-clock baseline, not that the model beats a live market or that its inputs were actually available at the time. The 5,000-draw bootstrap resamples entire games; dependence between games on the same date or team is not separately clustered. No sensitivity runs or subgroup inference were performed. Game-clock reconstruction lacks independent receipt timestamps, and gaps in play-by-play can leave stale states. Only second-half states were tested, so this is not evidence for first-half or overtime performance. Neither the candidate nor any coefficient is promoted or wired live.

## Scoreboard and economics

NCAAB live home winner, exposed history: candidate log loss **0.266543**, Brier **0.084802**, versus no-clock **0.267788 / 0.085242**. No contemporaneous Kalshi asks or reliable execution size were joined, so market log loss, calibration by price bucket and paper ROI are unavailable. No new priced 750x+ paper tickets or paper hits; joint probability and fill-adjusted EV are unavailable. Gross fair break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x, before costs; this study does not establish those economics. Existing sport/market results retain their prior scope.

## Integrity and reproduction

The prereg and planned look were committed before opening selected outcomes or running the study. The forward gate was not checked. No live databases, protected processes, sealed outcomes, placement code or real-bet data were touched. `OPENBLAS_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27761/study.py` reproduces the registered analysis against the current source files; four synthetic unit tests cover clock selection, period isolation, features and date separation. The source files can change, so this is not an immutable snapshot. Disk fell from approximately 21 GB to 4.5 GB free during this round, below the 25 GB trigger; this round produced no bulky derived files of its own to compress, and no other process's files were altered or deleted.
