The strongest counterargument is that these selected sides have been studied repeatedly, and neither an offense's next-play run rate after a sack nor a defense's generic run-stop rate measures protection assignments or blitz persistence. The arbitrary interaction is not a fitted model. **Verdict: no demonstrated edge, no production change; confidence is high in the independently reproduced calculations and low in any claim about the original coaching mechanism.**

The initial [free-throw preregistration](PREREG.md), committed as `69b482340` before feature extraction, required a same-clock, same-shooter pair with no intervening terminal event and at least 10 such defensive opportunities. Across **491** unique named historical NBA game files, the parser recognized **22,391** numbered free-throw attempts, **2,487** missed finals and just **6** eligible first-miss/second-attempt pairs; **643** free-throw records were unparseable by that rule. Of **84** reused NBA points sides screened, **0** passed: defensive support ranged from **0 to 1** pairs per side; **84** had at least 10 missed finals for the other feature. Thus this screen produced **0 scored comparisons**. The event feed may omit or represent rebounds and stoppages differently, so these counts do not establish the frequency of the real mechanism. The [independent reconstruction](verification.json) checked all **493** input hashes and reproduced the counts and exclusions. Do not repeat this sparse proxy or relax its rule after the result.

A separately frozen [second preregistration](PREREG_SECOND.md), committed as `84bfe3562` before extracting its features and rescoring, tested an indirect NFL proxy. It compared prior run choice on the snap following a sack with the opponent's prior fraction of runs gaining at most two yards. The two fixed interaction signs and additive control are sensitivity probes, not fitted or selected coefficients. Filtered play adjacency can bridge non-scrimmage events; it does not prove possession continuity. A recorded ask is not a verified fill.

All **94** reused real-Kalshi prop sides qualified, across **15** games and **5** dates: **88** hits, **81 NO** and **13 YES**. Prior after-sack opportunities ranged **20–60** and defensive run opportunities **554–792** per side; the interaction was nonzero for all **94**. These are **94 newly calculated exposed comparisons on reused sides**, **0 newly sourced sides**, and **0 held-out OOS comparisons**. They are not 94 independent games.

| Forecast on the same 94 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.79536 | 0.09004 | 0.35091 |
| Recorded ask | 0.91628 | 0.04923 | 0.19157 |
| Additive control | 0.80386 | 0.08596 | 0.33838 |
| Positive interaction | 0.80278 | 0.08646 | 0.33996 |
| Negative interaction | 0.80492 | 0.08546 | 0.33682 |

Lower scores are better. Paired differences with 95% whole-game bootstrap intervals:

| Comparison | Brier difference | Log-loss difference |
|---|---:|---:|
| Model minus ask | +0.040803 [+0.024992, +0.058396] | +0.159338 [+0.084671, +0.230477] |
| Control minus ask | +0.036724 [+0.022022, +0.053652] | +0.146815 [+0.075859, +0.213318] |
| Positive minus ask | +0.037229 [+0.022358, +0.054253] | +0.148388 [+0.077044, +0.215423] |
| Negative minus ask | +0.036227 [+0.021685, +0.053079] | +0.145256 [+0.074935, +0.211463] |
| Positive minus control | +0.000504 [+0.000276, +0.000667] | +0.001573 [+0.000655, +0.002379] |
| Negative minus control | −0.000498 [−0.000660, −0.000271] | −0.001559 [−0.002365, −0.000644] |

Both arbitrary interaction signs remain worse than the ask on both scores. The **5,000** game-cluster draws omit dependence by date, repeated research, sample selection, source completeness, fees and execution uncertainty; apparent interaction differences cannot establish a prospective advantage. The [second analysis](second_analyze.py), [side evidence](second_rows.jsonl), [results and source hashes](second_results.json), and [independent verifier](second_verify.py) preserve and reproduce the calculations. The [verification](second_verification.json) reconstructed all **94** features and scores and checked the input hashes; it did not independently authenticate original settlements, quote execution or prequote data custody.

The December 2 [reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The frozen live-clock test remains stopped under CURRENT 10d pending new timed asks: **0 newly scored timed live-ask comparisons**. CURRENT 4 was already blocked by the later queue instruction and was not reopened; there were **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 6 waits during protected-source offload and CURRENT 9 for the separately owned union ledger. CURRENT 13 was not polled before its next permitted time of **6:24:15 AM Pacific December 2**; this round scored **0 prospective comparisons**.

Next, the original protection/blitz hypothesis needs authenticated player assignments and sequenced plays, coach continuity and prequote custody, followed by a separately frozen future cohort against timed, sized exact-side asks after fees. The [coaching note](COACH_AS_BLAINE.md) and queue contain a separate untested lead. The shared backlog addition is left uncommitted because that file already contained unrelated changes; the concurrently locked playbook was not edited. No bets, orders, RFQs, spending, Firecrawl calls, live-database writes or production changes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 94 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 15 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
