# Round 341 — defensive-three-seconds sequence screen

The strongest counterargument is that these are repeatedly studied sides and the offense-side feature is constant, so this is not a meaningful test of the proposed interaction or of technical shooter selection. The recorded event order does not prove a lineup change, shooter choice, possession, quote timing or executable fill. **Verdict: no demonstrated edge and no model change. Confidence: high in the independently reproduced arithmetic; unknown for the original hypothesis.**

The [preregistration](PREREG.md) was committed as `93259fb95` before extracting the feature or rescoring. In earlier archived games, the screen counts feed-labeled defensive-three-seconds whistles, same-clock substitutions attributed to the recorded defending team and same-clock free-throw attempts attributed to its opponent. Team ownership and the free throw's relationship to the violation are feed interpretations, not independently authenticated. The fixed control and both sensitivity signs use arbitrary coefficients; none was fitted or selected. Earlier game dates do not establish historical data receipt before the quote.

Of **84** previously studied ticket-associated NBA player-points sides, **61** met the preregistered opportunity thresholds across **35 ticker-identified games** and **11 dates**, with **50 hits**; **23** failed the opportunity rule. These are **61 newly calculated exposed comparisons on reused real-Kalshi sides**, **0 newly sourced sides**, and **0 newly scored held-out OOS comparisons**. They use recorded side-level leg asks, not verified fills. There were **36 YES** and **25 NO** sides. Across all 84 screened sides, **74** had at least one opponent-defense whistle in their named history and **71** had at least one player-team offensive whistle; the overlap is the 61 qualifying sides. The parser counted **114** matching feed events across **491** unique earlier game files; these are feed-label occurrences, not independently verified violations. On each qualifying side, opponent-defense opportunities ranged **1–6**, with **0–2** same-clock defense substitutions. Player-team offensive opportunities ranged **1–6**, and every one had a same-clock offensive free throw: the resulting offensive rate was **1.0 for all 61 sides**. Consequently the specified interaction reduces to a rescaled defense proxy and cannot separate the two mechanisms.

| Forecast on the same 61 sides | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.82763 | 0.14449 | 0.45179 |
| Recorded Kalshi ask | 0.80492 | 0.13325 | 0.42855 |
| Additive control | 0.83137 | 0.14763 | 0.46045 |
| Positive sensitivity | 0.83290 | 0.14874 | 0.46388 |
| Negative sensitivity | 0.82967 | 0.14655 | 0.45732 |

Lower scores are better. Paired differences and 95% intervals use **5,000** whole-game bootstrap draws; negative favors the first forecast. They omit same-date dependence, repeated selection, source and timing uncertainty, fees and execution.

| Comparison | Brier difference [95% interval] | Log-loss difference [95% interval] |
|---|---:|---:|
| Model minus ask | +0.01125 [−0.00894, +0.03568] | +0.02324 [−0.02749, +0.08118] |
| Control minus ask | +0.01438 [−0.00721, +0.04031] | +0.03190 [−0.02305, +0.09551] |
| Positive minus ask | +0.01549 [−0.00649, +0.04140] | +0.03533 [−0.02138, +0.10045] |
| Negative minus ask | +0.01330 [−0.00810, +0.03909] | +0.02878 [−0.02461, +0.09064] |
| Positive minus control | +0.00111 [−0.00016, +0.00250] | +0.00343 [−0.00082, +0.00836] |
| Negative minus control | −0.00108 [−0.00251, +0.00022] | −0.00312 [−0.00793, +0.00101] |

All intervals cross zero. The [analysis](analyze.py), [support](support.jsonl), [side evidence](rows.jsonl), [results and hashes](results.json), and separately written [verifier](verify.py) retain the calculation. The [verification](verification.json) reconstructs all **84** source sides, **61** scored sides, features and intervals, and checks **493** input hashes. It does not independently authenticate source settlements, original asks, fills, feed completeness or historical custody. The segment [scoreboard](../SEGMENT_SCOREBOARD.md) remains OPEN.

The December 2 [printed reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already exists. The [frozen live-clock paper test](../live_clock_2026-11-29/REPORT.md) was previously run, and CURRENT 10d stops repeating it until new timed asks exist: **0 newly scored timed live-ask comparisons**. The November 29 holdout was already BLOCKED under the later queue instruction and was not re-audited: **0 newly scored qualifying November 29 held-out OOS comparisons**. No November 29 live-ticket settlements were opened to fit or select a rule. CURRENT 6's grade hash matches its last scored increment; CURRENT 9 awaits its separately owned union ledger. CURRENT 13 was not polled before its next permitted time, 6:54:27 AM Pacific December 2; this round scored **0 new prospective comparisons**.

Do not repeat this proxy. The original hypothesis needs authenticated whistle ownership, lineup changes, technical shooter selection, prequote custody and a separately frozen multi-date cohort against timed, sized exact-side asks after fees. A distinct untested idea is recorded in the [coaching note](COACH_AS_BLAINE.md), queue, shared backlog and [playbook claim](../../playbook/model_continuous_round_341.md). The backlog already had unrelated uncommitted changes, so its appended lead is left uncommitted to avoid including another job's work. No bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred. **0 models or policies were promoted.**

VERDICT_SUMMARY: DONE with 61 newly scored exposed sensitivity comparisons on reused real-Kalshi sides across 35 games, 0 newly sourced sides, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
