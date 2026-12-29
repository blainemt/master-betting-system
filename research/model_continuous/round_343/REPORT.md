# Round 343 — shot-clock turnover sensitivity

The strongest counterargument is that this test does not measure the proposed late-clock shot-quality mechanism: the feed's exact `shot clock turnover` label does not establish violation ownership, who forced it, possessions, shot-clock timing or shot quality. The selected player-point sides were already studied repeatedly, and are not team-total outcomes. **Verdict: no demonstrated edge and no basis to change the model. Confidence: high in the independently reproduced arithmetic, unknown for the original hypothesis.**

The [preregistration](PREREG.md) was committed as `2bc7d7c7f` before this feature was extracted or scored. It specified two earlier-game rates: the player team's labeled shot-clock turnovers per game and the opponent's opposing-team labeled turnovers per game, with zeros included. The second is only an indirect proxy for violations forced. Fixed arbitrary coefficients produced an additive control and opposite-signed interactions; no coefficient or sign was fit or selected. Historical receipt times, feed attribution and forecast issuance are not authenticated, and the recorded side-level Kalshi ticket asks are not verified fills. This does not test a deployable trading policy.

All **84** previously studied selected NBA player-points sides qualified, across **39 games** and **11 dates**, with **70 hits**: **57 YES** and **27 NO**. There were **0 newly sourced sides** and **0 held-out OOS comparisons**. The player-team histories had **6–24** labeled violations over **17–20 games** per side; the opponent histories had **6–24** opposing-team labeled violations over **20 games** per side. All **84** sides had at least one event in each history and **80** had a nonzero interaction. Histories overlap. These are **84 newly calculated exposed comparisons on reused real-Kalshi sides**, not new independent games.

| Forecast on the same 84 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded Kalshi ask | 0.80179 | 0.12366 | 0.40345 |
| Additive control | 0.83043 | 0.12765 | 0.40734 |
| Positive sensitivity | 0.83069 | 0.12769 | 0.40736 |
| Negative sensitivity | 0.83016 | 0.12762 | 0.40733 |

Lower scores are better. Paired differences use **5,000** whole-game bootstrap draws; negative favors the first forecast. Intervals do not address same-date dependence, repeated research selection, timing, fees or execution.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.003602 [−0.012882, +0.024108] | +0.002969 [−0.041604, +0.054945] |
| Control minus ask | +0.003993 [−0.012106, +0.024215] | +0.003884 [−0.040331, +0.056595] |
| Positive minus ask | +0.004030 [−0.012061, +0.024177] | +0.003908 [−0.040143, +0.056714] |
| Negative minus ask | +0.003962 [−0.012228, +0.024297] | +0.003875 [−0.040499, +0.056848] |
| Positive minus control | +0.000037 [−0.000177, +0.000395] | +0.000024 [−0.000536, +0.000823] |
| Negative minus control | −0.000031 [−0.000385, +0.000182] | −0.000009 [−0.000801, +0.000547] |

All intervals cross zero. The [analysis](analyze.py), [side evidence](rows.jsonl), [support](support.jsonl), [results and input hashes](results.json), and independently written [verifier](verify.py) retain the calculation. The [verification](verification.json) reconstructs all **84** rows, **491** historical files, **493** input hashes and the intervals. It reproduces the frozen rule; it does not independently authenticate settlements, asks, feed completeness or custody. The [segment scoreboard](../SEGMENT_SCOREBOARD.md) stays OPEN.

The December 1 sealed-cohort [poll](poll.json) began at **7:08:01 AM Pacific on December 2**. It found **0 newly eligible priced games** and **0 newly eligible unpriced games**; **3 away** and **2 home** identities failed the existing grader. The cumulative score was not rewritten. The next poll is no earlier than **7:38:02 AM Pacific**, subject to the new-final gate. There were **0 newly scored prospective comparisons**.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/REPORT.md) was run previously; CURRENT 10d stops repeat checks until new timed asks exist. This round scored **0 timed live-ask comparisons**. The November 29 holdout is BLOCKED under the later queue instruction and was not re-audited; this round scored **0 qualifying November 29 held-out OOS comparisons**. CURRENT 6's grade fingerprint matches round 310. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, authenticate the underlying possessions, shot-clock timing and shot quality before testing the original claim on a separately frozen multi-date team-scoring cohort with timed, sized exact-side asks after fees. The distinct untested reset-and-pressure lead is in the [coaching note](COACH_AS_BLAINE.md), queue, shared backlog and [playbook claim](../../playbook/model_continuous_round_343.md). The backlog contained unrelated uncommitted changes before this round; its appended lead is left uncommitted to avoid committing another job's work. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
