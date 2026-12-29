The strongest counterargument is that these games and prices were already studied, and the player-continuity candidate was worse than the recorded Kalshi ask on both scores. Its small improvement over a simpler meeting indicator has no estimated uncertainty here and does not establish a betting edge. **Verdict: do not promote. Confidence is high in the independently checked arithmetic; the general effect and market value remain unknown.**

The [preregistered](PREREG.md) paper diagnostic asks whether the balance of returning players from a previous head-to-head meeting helps predict home-spread outcomes. For each team, it calculates the fraction of minutes in its most recent earlier game played by athletes who also appeared in the latest prior meeting. The feature is the home fraction minus the away fraction; it is zero when there was no earlier meeting. The comparison model includes only an intercept and a prior-meeting indicator; the candidate adds this difference. Both use the recorded Kalshi midpoint as an offset and were fitted on earlier games in the same already-exposed season. Neither is the production model. Prior game participation does not prove the target game's expected lineup, injury status, coaching continuity or familiarity.

The fit had **207 games across 13 UTC dates**, including **96 YES wins** and **71 games with an earlier meeting**. The test had **162 exposed real-Kalshi home-spread YES comparisons across 162 games and 9 UTC dates**, including **77 YES wins** and **60 games with an earlier meeting**. No source rows were excluded by the preregistered identity or participation checks. The median home-minus-away continuity difference among earlier-meeting games was **0.030** in training and **0.000** in test. The penalized candidate coefficient for this difference was **−0.125164**; this is not a causal effect.

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Continuity candidate | 0.467077 | 0.250523 | 0.694892 |
| Meeting-indicator comparator | 0.466763 | 0.250736 | 0.695296 |
| Recorded midpoint | 0.473673 | 0.246971 | 0.687165 |
| Recorded YES ask | 0.479012 | 0.246980 | 0.687111 |

Lower scores are better. Candidate minus comparator was **−0.00021334 Brier and −0.00040407 log loss**. Candidate minus ask was **+0.00354234 Brier and +0.00778066 log loss**. The preregistration required at least 10 test dates for date-cluster intervals, so no intervals were calculated. The ask is a pre-start hourly-candle observation, not a verified executable fill; no fee-adjusted return is claimed.

The [cohort](cohort.json), [analysis](analyze.py), [results and source hashes](results.json), frozen [game](games_snapshot.parquet) and [participation](participation_snapshot.parquet) archives, and [independent verifier](verify.py) preserve the calculations. The verifier reconstructed all eligible participant joins and strictly earlier game dates, checked both fitting gradients and independently recomputed the scores. It did not reconstruct the original price cohort selection, establish archive completeness or historical receipt times, verify exact contract rules, or prove execution. Earlier data may have been revised.

The printed Model % [reliability report](../reliability_2026-11-29/REPORT.md) and the frozen [live-clock paper test](../round_158/REPORT.md) were already completed; neither was rerun. The November 29 holdout is blocked in the current queue and was not reopened. No November 29 live-ticket settlement was opened to fit or choose a rule.

There were **0 new held-out OOS comparisons** and **0 new timed live-ask comparisons**. A meaningful follow-up would require authenticated pregame availability, coaching and matchup histories, a newly frozen cohort, sized native asks and fees, and clustered uncertainty. No model or policy was promoted; no production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes occurred.

VERDICT_SUMMARY: DONE with 162 exposed real-Kalshi comparisons across 162 games and 9 UTC dates, 207 earlier fit games, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
