# Round 344 — offensive-rebound turnover sequence

The strongest counterargument is that this diagnostic does not establish a clock reset, defensive pressure, possession continuity or a team-scoring effect. Its player-point sides and outcomes were already studied repeatedly. **Verdict: no demonstrated betting edge and no model change. Confidence: high in the independently reproduced arithmetic, unknown for the original hypothesis.**

The [preregistration](PREREG.md) was written before feature extraction and scoring; it was not separately committed before scoring. It specified the next recorded event within six game-clock seconds of a known-team offensive rebound: a turnover attributed to that same team counts. The two features are the player team's historical turnover-per-offensive-rebound rate and the corresponding rate for the opponent's past opponents. This is a feed-adjacency measure; it is not an authenticated shot-clock reset or pressure assignment. The fixed arbitrary additive control and both signed interaction sensitivities were not fit or selected. The recorded ticket asks are real Kalshi asks but are not verified fills; historical feed and forecast custody are not authenticated.

All **84** previously studied player-points sides qualified, across **39 games** and **11 dates**, with **70 hits**: **57 YES** and **27 NO**. There were **0 newly sourced sides**. Each side's player-team history had **8–29** immediate turnovers over **273–436** offensive rebounds; opponent histories had **11–38** over **292–432** opposing offensive rebounds. All **84** sides had nonzero rates on both features; the overlapping histories are not independent. These are **84 newly calculated exposed comparisons on reused real-Kalshi sides**, not fresh games or held-out OOS.

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded ask | 0.80179 | 0.12366 | 0.40345 |
| Additive control | 0.83566 | 0.12959 | 0.41179 |
| Positive sensitivity | 0.83646 | 0.13001 | 0.41283 |
| Negative sensitivity | 0.83485 | 0.12917 | 0.41078 |

Lower scores are better. Differences use **5,000** whole-game bootstrap draws; negative favors the first forecast. These intervals do not account for date dependence, repeated selection, timing, fees or execution.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.003602 [−0.012443, +0.023297] | +0.002969 [−0.040219, +0.053553] |
| Control minus ask | +0.005927 [−0.010878, +0.026633] | +0.008334 [−0.038268, +0.062975] |
| Positive minus ask | +0.006352 [−0.010542, +0.027161] | +0.009381 [−0.037840, +0.064734] |
| Negative minus ask | +0.005513 [−0.011124, +0.026001] | +0.007325 [−0.038670, +0.061338] |
| Positive minus control | +0.000425 [+0.000048, +0.000885] | +0.001047 [+0.000028, +0.002320] |
| Negative minus control | −0.000414 [−0.000876, −0.000035] | −0.001010 [−0.002276, +0.000006] |

The directional effect relative to the arbitrary control does not establish an edge: both sensitivity point estimates remain worse than the ask, and both ask-relative intervals include zero. [Analysis](analyze.py), [rows](rows.jsonl) and [results with source hashes](results.json) retain the calculations. The independent [verification](verification.json) reconstructs **84** rows, **491** historical files and **493** input hashes. It verifies computation, not source authenticity or execution. The [segment scoreboard](../SEGMENT_SCOREBOARD.md) remains OPEN.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/REPORT.md) was run previously; CURRENT 10d stops repeated checks until new timed asks exist. This round scored **0 timed live-ask comparisons**. The November 29 holdout and P1 are locked BLOCKED under the queue; they were not re-audited. CURRENT 6's grade fingerprint is unchanged from round 310. The sealed December 1 cohort's next poll is no earlier than 7:38:02 AM Pacific on December 2, per round 343; this round did not poll it. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, authenticate reset and possession timing, defensive assignments and historical prequote custody before testing the original claim on a separately frozen multi-date priced cohort. The distinct untested rebound-foul lead is recorded in the [coaching note](COACH_AS_BLAINE.md), queue, shared backlog and [playbook claim](../../playbook/model_continuous_round_344.md). The backlog contained unrelated uncommitted changes before this round, so its append remains uncommitted rather than bundling another job's changes. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
