The strongest counterargument is that these are previously examined, ticket-selected player-prop sides, not the kicker or team-total outcomes in the original hypothesis. The retrospectively fitted interaction barely changed the forecasts and did not beat the recorded ask on either score. **Verdict: promote nothing. Confidence: high in the independently checked arithmetic; unknown for the original kicker and team-total hypothesis.**

The [preregistration](PREREG.md) was committed as `28d9b7aa3` before factor construction or scoring. Of 94 previously examined NFL receiving, rushing and reception sides, **82** met the history requirements across **14 games and 5 dates**, with **78 hits**. The other **12** lacked at least three prior short-yardage fourth-down decisions for the player's team. These are **82 reused exposed real-Kalshi model-versus-recorded-ask comparisons**, not held-out results. There were **0 new held-out OOS comparisons** and **0 timed live-ask comparisons**. Ticket-leg asks have no independently verified individual observation time, available size or fill.

For each player side, the first feature was the team's smoothed prior fraction of field goals on fourth-and-1 to fourth-and-3 at the opposing 30–40; the second was the opponent's prior smoothed first-down allowance on third- or fourth-and-1 to -3 anywhere on the field. Each uses only dates before the target game. The **82** included sides had **3–10** prior team decisions and **89–142** opposing defensive plays; **77** had nonzero interactions. The prior archives contain **210** qualifying offensive decisions and **4,158** defensive plays across all archive dates, not independent target-game observations. Historical data receipt, corrections, player availability, coach continuity and first-down feed semantics are not independently authenticated. Game context and play-selection biases remain.

We compared an additive model with the same regularized logistic model plus the interaction, leaving one whole game out each time. Other training games could be later than the held-out game, so the folds are retrospective and exposed, not chronological OOS. All **14** folds fit. Lower scores are better:

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.79420 | 0.08350 | 0.33890 |
| Recorded Kalshi ask | 0.91732 | 0.03696 | 0.14942 |
| Additive comparator | 0.94840 | 0.04949 | 0.24785 |
| Interaction candidate | 0.94840 | 0.04949 | 0.24786 |

Candidate minus additive was **+0.00000031 Brier** and **+0.00000650 log loss**; game-clustered 95% intervals were **[−0.00000031, +0.00000160]** and **[−0.00000254, +0.00002411]**. Maximum change to any individual probability was **0.00003050**. Candidate minus ask was **+0.01253 Brier** and **+0.09844 log loss**, with intervals **[−0.00620, +0.05366]** and **[−0.02958, +0.39675]**. Model minus ask was **+0.04654 Brier** and **+0.18949 log loss**, with intervals **[+0.03381, +0.06636]** and **[+0.13764, +0.26182]**. These descriptive intervals hold fitted predictions fixed and omit refitting, date dependence, leg selection, repeated study and feature uncertainty. They do not establish an effect or executable value.

[Analysis](analyze.py), [side-level records](rows.jsonl), and [results and source hashes](results.json) preserve the work. [Independent verification](verify.py) reconstructed prior plays and joins, refit the folds, recomputed scores and bootstrap intervals, and checked four hashes; [verification output](verification.json) records the checks. It does not authenticate the original ticket, settlement or archived data custody.

CURRENT 6 remains OPEN / WAITING: the grade-file SHA-256 `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1` matches round 192. CURRENT 9 remains OPEN / WAITING: the specified filename search found no unioned historical-tier ledger. CURRENT 4 remains BLOCKED under the later queue instruction. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) and [frozen live-clock paper test](../round_125/REPORT.md) were already completed and not rerun. No November 29 live-ticket settlements were opened.

Next, test the original interaction only on suitable kicker or team-total outcomes, with verified prior decision definitions and prequote inputs, an independently frozen model, native sized asks and later settlement. No models or policies were promoted; no production changes, bets, orders, RFQs, spending, Firecrawl calls or live-database writes were made.

VERDICT_SUMMARY: DONE with 82 reused exposed real-Kalshi model-versus-ask comparisons across 14 games and 5 dates, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
