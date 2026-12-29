The strongest counterargument is that these are repeatedly studied games, with unverified historical data receipt and a very small, selected training set. The candidate also lost to the recorded ask on both scores. **Verdict: do not promote. Confidence is high in the checked arithmetic, but low in any general opponent-strength or betting effect.**

The [preregistered](PREREG.md) paper diagnostic asks whether opponents' previous win records change the relationship between home crowd variability, visitor crowd exposure and home-spread outcomes. For each previous home-crowd game, the opponent's record uses only games on earlier UTC dates, with one fictitious win and loss added. We average those records across the same crowd games. A win record is a crude schedule-dependent proxy, not an authenticated rating or evidence that an opponent caused attendance to change. The candidate adds its three-way interaction to a market-midpoint-offset model; the comparator contains the same main effects and crowd interaction, without that three-way term. Both coefficients and intercept are penalized. Neither model is the production model.

The eligible fit set contained **37 games over 7 UTC dates**, with **21 YES wins**. The test set contained **66 exposed real-Kalshi comparisons over 66 games and 9 UTC dates**, with **33 YES wins**. The need for an earlier opponent result for every prior crowd game excluded **170 fit and 96 test games** from the round 185 source. The median test opponent-record proxy was **0.500**. The candidate's fitted three-way coefficient was **+0.006782**, in the preregistered scaled units; this is not a causal effect.

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Three-way interaction | 0.561171 | 0.244576 | 0.681093 |
| Comparator without three-way interaction | 0.561170 | 0.244575 | 0.681091 |
| Recorded midpoint | 0.473485 | 0.235976 | 0.661812 |
| Recorded YES ask | 0.478636 | 0.235705 | 0.661398 |

Lower scores are better. Candidate minus comparator was **+0.00000079 Brier and +0.00000163 log loss**; candidate minus ask was **+0.00887130 and +0.01969435**, respectively. Date-cluster intervals were omitted because the preregistration required at least 10 test dates. These differences do not establish a reliable effect. The ask is a pre-start hourly-candle observation, not a verified executable fill; no fee-adjusted return is claimed.

The [cohort](cohort.json), [analysis](analyze.py), [results](results.json), and [independent verification](verification.json) preserve the calculations. The verifier reconstructed eligible prior opponent records and exclusions from the archived games and source cohort, then checked fit gradients and scoring. It did not independently reconstruct the original source-cohort selection, authenticate the historical availability of results and attendance, prove the exact contract rules or establish execution. Historical final revisions may have changed the inputs.

The printed Model % [reliability report](../reliability_2026-11-29/REPORT.md) already exists. The frozen live-clock test was also performed: its [corrected historical replay](../round_158/REPORT.md) contains **16,572 previously scored unpriced snapshots across 40 games** and **0 timed live asks**; this round did not rescore them. The November 29 holdout remains blocked under the current queue and was not reopened. No November 29 live-ticket settlements were opened to fit or select a rule.

There were **0 new held-out OOS comparisons** and **0 new timed live-ask comparisons**. Next, if this question remains worth testing, use independently timed opponent strength, attendance and capacity information, freeze a later cohort with sized native asks, and compare the interaction with its simpler control after fees. No model or policy was promoted; no production changes, bets, orders, RFQs, spending, Firecrawl calls or live database writes occurred.

VERDICT_SUMMARY: DONE with 66 exposed real-Kalshi comparisons across 66 games and 9 UTC dates, 37 earlier fit games, 16572 previously scored unpriced live-clock snapshots across 40 games, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
