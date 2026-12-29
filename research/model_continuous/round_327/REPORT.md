The strongest counterargument is that all sides were already studied, the elapsed time to a shot or turnover is not outlet timing, and the opponent's rapid-turnover proxy does not measure defensive pressure. Both interaction intervals cross zero. **Verdict: this does not establish a betting edge or justify a model change; confidence is high in the checked calculation and unknown about the original outlet-and-pressure hypothesis.**

The [preregistration](PREREG.md) was committed as `1104ce527` before the new feature extraction and scoring. On earlier games it measures the fraction of defensive rebounds whose first recorded relevant endpoint was the rebounding team's shot or turnover 9–24 game-clock seconds later. Rebounds ending first in a foul, another rebound, a timeout or an opposing endpoint are excluded from that denominator. The opponent factor is the previously extracted frequency of forcing a rapid turnover after the other team rebounds. Neither feature establishes a continuous possession or prequote availability. The additive and opposite-signed interaction probabilities use arbitrary fixed coefficients; neither sign was fitted or selected.

All **84 of 84** previously studied ticket-associated NBA player-points sides qualified: **39 ticker-identified games**, **11 dates**, **70 hits**, **57 YES** and **27 NO**. All **84** interactions were nonzero. The delay fraction ranged from **0.37214 to 0.56881**, with **408–622** qualifying endpoint opportunities per side; the opponent proxy ranged from **0.04246 to 0.11551**, with **534–734** opportunities. These are newly calculated exposed comparisons on reused sides, not independent observations or held-out OOS. A recorded ticket-leg ask is not a verified individual fill.

| Forecast on the same sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded Kalshi ask | 0.80179 | 0.12366 | 0.40345 |
| Additive control | 0.83491 | 0.12917 | 0.41074 |
| Positive interaction | 0.83555 | 0.12941 | 0.41126 |
| Negative interaction | 0.83424 | 0.12895 | 0.41025 |

Lower scores are better. Model minus ask was **+0.003602 Brier [−0.012682, +0.024041]** and **+0.002969 log loss [−0.041145, +0.054188]**. Positive interaction minus control was **+0.000237 Brier [−0.000076, +0.000540]** and **+0.000520 log loss [−0.000396, +0.001453]**. Negative interaction minus control was **−0.000229 Brier [−0.000533, +0.000087]** and **−0.000489 log loss [−0.001423, +0.000427]**. These paired 95% percentile intervals use **5,000** whole-game bootstrap draws with fixed predictions; they omit date dependence, repeated research, measurement and execution uncertainty.

The [analysis](analyze.py), [side evidence](rows.jsonl), [results and input hashes](results.json), and independently written [verifier](verify.py) preserve the work. The [verification](verification.json) reconstructed **84** rows over **667** unique game-team histories, checked **469** input hashes and reproduced predictions, metrics and intervals. It did not independently authenticate the upstream opponent-proxy extraction, original outcomes, historical receipt times, asks or fills.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d until new synchronized state and timed asks exist: **0 newly scored timed live-ask comparisons**. The November 29 holdout remains blocked under later queue direction and was not reopened: **0 newly scored qualifying November 29 held-out OOS comparisons**. CURRENT 6 waits during protected-source offload; CURRENT 9 waits for its separately owned union ledger. CURRENT 13 was not polled before its next permitted time of **5:06:02 AM Pacific December 2**. There were **0 newly sourced sides** and **0 newly scored prospective comparisons**. No November 29 live-ticket settlements were opened to fit or select a rule.

The new crash-commitment hypothesis is appended to the queue and shared backlog. The backlog already contained unrelated uncommitted edits, so its append is left uncommitted to avoid capturing another job’s changes.

Next, do not repeat this proxy on the same sides. The original claim requires authenticated outlet and pressure events, player and coaching continuity, independently timed prequote data, and a separately frozen future cohort scored against sized exact-side asks after costs. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred.

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
