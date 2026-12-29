The strongest counterargument is that these are previously examined, selected player-prop sides from just seven games. Prior team kicking near field-goal range is confounded by game situation, coach and roster changes, and it is only an indirect proxy for Scout #77's kicker-points and team-total claim. **Verdict: both fixed sensitivities were worse than the recorded Kalshi ask on both scores; promote nothing. Confidence: high in the independently checked arithmetic, unknown for the original hypothesis.**

The [preregistration](PREREG.md) was committed as `57d555475` before calculating the new feature or scores. Of 94 previously examined NFL player-prop sides, **51** met its history rule, across **7 games and 2 game dates**, with **48 hits**. The remaining **43** lacked five qualifying prior decisions for at least one team. These are **51 reused exposed real-Kalshi model-versus-ask comparisons**, not new held-out results. There were **0 new held-out OOS comparisons** and **0 timed live-ask comparisons**. The prices are recorded ticket-leg asks; individual quote times, available size and fills are unverified. No November 29 live-ticket settlements were opened.

We counted prior regular-season fourth-down field goals, punts, runs and passes at the opponent's 34–36-yard line, then subtracted the opponent's smoothed kicking fraction from the player's team fraction. The feature is a neighborhood decision proxy, not the 34-versus-35 discontinuity or a causal coaching effect. All **51** included sides had nonzero feature values, from **−0.21368 to +0.21368**; included team histories had **5–11** decisions and opponent histories **5–9**. The two archives contain **205** qualifying decisions across all archive dates; each target uses only earlier dates. Historical data receipt, revisions, coach continuity, availability and complete play coverage are unverified.

We added and subtracted `0.05 × feature` to the recorded YES probability, reversing the sign for NO sides. These arbitrary fixed sensitivities are not fitted estimates. Lower scores are better:

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.78746 | 0.09479 | 0.37412 |
| Recorded Kalshi ask | 0.91392 | 0.04126 | 0.15940 |
| Positive sensitivity | 0.78758 | 0.09455 | 0.37276 |
| Negative sensitivity | 0.78734 | 0.09514 | 0.37580 |

Positive sensitivity minus model was **−0.00025 Brier** and **−0.00136 log loss**; negative minus model was **+0.00035** and **+0.00168**. Positive sensitivity minus ask was **+0.05328 Brier** and **+0.21336 log loss**; negative minus ask was **+0.05388** and **+0.21640**. Model minus ask was **+0.05353** and **+0.21472**. The preregistration required at least ten games for game-cluster intervals, so none are reported. The two dates, selected and dependent legs, repeated use of the cohort, arbitrary sensitivity and unverified quote timing further limit inference.

[Analysis](analyze.py), [historical decisions](history.json), [side-level rows](rows.jsonl) and [results with source hashes](results.json) preserve the calculation. [Independent verification](verify.py) reconstructed **205** decisions from the parquet archives, checked the **94** source sides and all **51** included joins and features, recalculated the scores and **5** paired comparisons, and verified **4** source hashes; [its output](verification.json) records the checks. It does not authenticate the archives, underlying settlement mapping, quote timing or execution.

CURRENT 6 remains OPEN / WAITING: its grade-file SHA-256 `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1` matches round 192. CURRENT 9 remains OPEN / WAITING: the specified filename search did not find the unioned historical-tier ledger. CURRENT 4 remains BLOCKED under the later queue instruction. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) and [frozen live-clock paper test](../round_125/REPORT.md) were already completed; the clock replay lacked synchronized asks and later audits found limitations. They were not rerun. P1 was not reopened.

Next, test the original scout claim only on appropriate kicker or team-total outcomes with verified decision definitions and prequote inputs, independently frozen model probabilities, native sized asks and settlement after the freeze. No models or policies were promoted; no production changes, bets, orders, RFQs, spending, Firecrawl calls or live-database writes were made.

VERDICT_SUMMARY: DONE with 51 reused exposed real-Kalshi model-versus-ask comparisons across 7 games and 2 dates, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
