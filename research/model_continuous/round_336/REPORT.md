The strongest counterargument is that these selected sides were studied repeatedly, and a feed-labeled kicked-ball event does not establish the inbound, continuous possession, defensive assignments or coaching intent. The historical opportunities are sparse. **Verdict: no demonstrated edge and no basis for a model change. Confidence is high in the independently reproduced calculation and low in what the proxy says about the original coaching hypothesis.**

The [preregistration](PREREG.md) was committed as `714102341` before feature extraction and scoring. In earlier games it counts recorded defense-team substitutions at the same clock after a kicked-ball event, and separately whether the first recognized post-kick field-goal attempt by the other team was made. Treating the team on the violation as the defense is an unverified feed interpretation; the event sequence does not establish an inbound or continuous possession. The additive control and opposite-signed interactions use arbitrary fixed coefficients, not fitted or selected coefficients. Historical dates alone do not establish prequote custody. Recorded asks are not verified fills.

All **84** reused ticket-associated NBA player-points sides qualified, across **39 ticker-identified games** and **11 dates**: **70 hits**, **57 YES** and **27 NO**. These are **84 newly calculated exposed comparisons** on reused real-Kalshi sides, **0 newly sourced sides**, and **0 held-out OOS comparisons**. They are not 84 independent games. Earlier recorded defensive kick opportunities ranged from **3 to 19** per side, with **0 to 5** same-clock substitutions; earlier qualifying offensive shots ranged from **2 to 11** per side, with **0 to 7** makes. The interaction was nonzero on **80** sides. No side failed the fixed eligibility rule.

| Forecast on the same 84 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.83016 | 0.12726 | 0.40642 |
| Recorded Kalshi ask | 0.80179 | 0.12366 | 0.40345 |
| Additive control | 0.82647 | 0.12717 | 0.40674 |
| Positive interaction | 0.82612 | 0.12697 | 0.40628 |
| Negative interaction | 0.82681 | 0.12738 | 0.40722 |

Lower is better. Paired differences use 95% whole-game bootstrap intervals:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | +0.003602 [−0.012849, +0.024509] | +0.002969 [−0.040769, +0.055750] |
| Control minus ask | +0.003509 [−0.012528, +0.023937] | +0.003283 [−0.040113, +0.055192] |
| Positive minus ask | +0.003314 [−0.012647, +0.023584] | +0.002833 [−0.040303, +0.054299] |
| Negative minus ask | +0.003717 [−0.012441, +0.024362] | +0.003767 [−0.039576, +0.055911] |
| Positive minus control | −0.000195 [−0.000606, +0.000123] | −0.000451 [−0.001530, +0.000444] |
| Negative minus control | +0.000208 [−0.000106, +0.000617] | +0.000483 [−0.000405, +0.001570] |

All intervals cross zero. The **5,000** paired game-cluster draws omit same-date dependence, repeated research, source completeness, fees and execution uncertainty. The parser recognized **352** kick-labeled records across **491** unique named historical game files and encountered **17** unparseable shot descriptions during those sequences. These counts are feed events, not authenticated possessions or a census of actual kicks.

The [analysis](analyze.py), [side evidence](rows.jsonl), [all-side support](support.jsonl), [results and source hashes](results.json), and separately written [verifier](verify.py) preserve the calculation. The [verification](verification.json) independently reconstructed all **84** scored sides and their features, checked **493** input hashes, and reproduced probabilities, scores and intervals. It did not independently authenticate the original settlement, ask, fill, feed completeness or historical receipt times.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen [live-clock test](../live_clock_2026-11-29/PREREG.md) remains stopped under CURRENT 10d pending new synchronized player states and timed asks: **0 newly scored timed live-ask comparisons**. CURRENT 4 was already blocked under the later queue instruction and was not reopened: **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or select a rule. CURRENT 6 waits during protected-source offload and CURRENT 9 waits for the separately owned union ledger. CURRENT 13 was not polled before its next permitted time of **6:24:15 AM Pacific December 2**; this round scored **0 prospective comparisons**.

Do not repeat this proxy as proof of the original claim. A useful test needs authenticated inbounds, possession, lineups, substitution ownership and coaching continuity, plus prequote custody and a separately frozen future cohort against timed, sized exact-side asks after costs. A new untested hypothesis appears in the [coaching note](COACH_AS_BLAINE.md), queue, shared backlog and playbook. The backlog and playbook already contained unrelated uncommitted changes; their additions are left uncommitted to avoid including another job's work. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 84 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 39 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
