# Round 345 — rebound-foul sequence sensitivity

The strongest counterargument is that these player-point sides have been studied repeatedly, and the feed sequences do not authenticate rebound contests, complete possessions or data available before the quote. The fixed probability changes are arbitrary; neither a difference from their arbitrary control nor these scores prove a betting edge. **Verdict: no demonstrated edge and no model change. Confidence: high in the independently reproduced calculation, unknown for the original team-scoring hypothesis.**

The [preregistration](PREREG.md) was written before this round extracted the historical event features or rescored results; it was not separately committed beforehand. For each player's team as defense, the first feature is the share of its opponents' recognized offensive rebounds immediately followed by a same-clock loose-ball foul attributed to that defense. For the opponent as offense, the second is the share of its own recognized offensive rebounds followed within 12 game-clock seconds by a recognized made field goal, before a recorded rebound or turnover. Rebounds with no qualifying shot remain in the denominator. These are feed-order proxies; no causal effect or executable fill is asserted. Historical data receipt times are not authenticated. Recorded asks are real Kalshi ticket asks, not verified fills.

All **84** pre-November-29 sides qualified, across **39 games** and **11 dates**, with **70 hits**: **57 YES** and **27 NO**. There were **0 newly sourced sides**. Player-team defensive histories had **6–24** immediately following fouls over **288–434** opponent offensive rebounds; opponent offensive histories had **88–142** recognized quick made shots over **279–436** offensive rebounds. Every side had a nonzero value for each feature; shared histories overlap. The support rule passed. These are **84 newly calculated exposed comparisons on reused real-Kalshi sides**, not new independent observations or held-out OOS.

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded ask | 0.80179 | 0.12366 | 0.40345 |
| Fixed additive control | 0.84144 | 0.13520 | 0.42641 |
| Positive interaction | 0.84213 | 0.13718 | 0.43161 |
| Negative interaction | 0.84042 | 0.13342 | 0.42179 |

Lower is better. The intervals below resample whole games **5,000** times; a negative difference favors the first forecast. They do not correct for date dependence, repeated research, fees, execution or provenance.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.003602 [−0.012546, +0.023326] | +0.002969 [−0.041230, +0.053892] |
| Control minus ask | +0.011541 [−0.008165, +0.036018] | +0.022961 [−0.033131, +0.090189] |
| Positive minus ask | +0.013515 [−0.007107, +0.038998] | +0.028162 [−0.030882, +0.098392] |
| Negative minus ask | +0.009762 [−0.009211, +0.033230] | +0.018333 [−0.035392, +0.082874] |
| Positive minus control | +0.001975 [+0.000684, +0.003336] | +0.005201 [+0.001590, +0.009247] |
| Negative minus control | −0.001779 [−0.003109, −0.000510] | −0.004628 [−0.008593, −0.001086] |

The negative setting improves on the deliberately arbitrary additive control, but its point estimates remain worse than the ask and both ask-relative intervals cross zero. It does not establish an edge. The [analysis](analyze.py), [rows](rows.jsonl), and [results](results.json) retain the calculations and input hashes. The independent [verification](verification.json) reconstructed **84** rows, **491** historical game files and **493** input hashes. This checks arithmetic and feed extraction, not the original source custody, market execution or the underlying mechanism. The [segment scoreboard](../SEGMENT_SCOREBOARD.md) remains OPEN.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) exists. The frozen [clock paper test](../live_clock_2026-11-29/REPORT.md) has already been run; CURRENT 10d says not to repeat it until new timed asks exist. This round scored **0 timed live-ask comparisons**. The November 29 holdout and P1 remain locked BLOCKED and were not re-audited. CURRENT 6's grade fingerprint still matches round 310, and the next CURRENT 13 poll is no earlier than **7:38:02 AM Pacific on December 2**, per round 343; this round did not poll it. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, authenticate contested rebounds, foul ownership, possession, bonus and historical prequote custody before testing the original claim on a separately frozen multi-date priced cohort. A distinct untested lane-violation idea is recorded in the [coaching note](COACH_AS_BLAINE.md), queue, shared backlog and [playbook claim](../../playbook/model_continuous_round_345.md). The shared backlog already contained unrelated uncommitted changes, so its append is left uncommitted to avoid bundling another job's work. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
