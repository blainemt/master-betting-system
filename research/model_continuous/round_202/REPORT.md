The strongest counterargument is decisive: these are selected, previously studied player props, and team field-goal history is neither current-kicker accuracy nor a team-total outcome. The interaction was practically inert and scored worse than the recorded Kalshi ask. **Verdict: do not promote; confidence high in the independently checked arithmetic, unknown in the underlying effect.**

The [preregistered protocol](PREREG.md) was committed as `d8c8b4f29` before feature extraction and scoring. It tests an indirect extension of the queued fourth-down-choice × kicker-accuracy idea, not the original kicker-specific or team-total hypothesis. For each target game, we used earlier team decisions on fourth down at the opponent's 34 or 35 and earlier team field goals from the opponent's 35–50, with fixed smoothing. These measures can include multiple kickers, varied kick distances and different coaches. They do not prove what was known when the ticket ask was recorded.

The diagnostic reused **94 exposed real-Kalshi model-versus-recorded-ask-versus-settlement comparisons** from round 199 across **15 games and 5 game dates**: **70 receiving-yard, 21 rushing-yard and 3 reception sides**, with **88 hits**. All 94 met the feature screen; there were **0 conflicting play keys** and **0 failed game folds**. Teams had **1–9** prior qualifying decisions and **1–15** prior qualifying kicks; smoothed tendency ranged **0.125–0.625**, smoothed success **0.45455–0.92857**. These are repeated comparisons, not new independent evidence. Recorded asks lack independently verified individual quote times, sizes and fills.

The additive and interaction models were fitted with the fixed regularized specification and leave-one-game-out folds; each fold can train on games later than its target. Lower scores are better:

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.79536 | 0.09004 | 0.35091 |
| Recorded Kalshi ask | 0.91628 | 0.04923 | 0.19157 |
| Additive fit | 0.93441 | 0.06206205 | 0.25995661 |
| Fit with interaction | 0.93441 | 0.06206210 | 0.25995708 |

Interaction minus additive was **+0.0000000460 Brier** and **+0.0000004696 log loss**; game-clustered 95% intervals were **[−0.0000002823, +0.0000004905]** and **[−0.0000022049, +0.0000040698]**. Interaction minus ask was **+0.01283 Brier** and **+0.06839 log loss**, with intervals **[−0.00246, +0.04371]** and **[−0.01321, +0.22936]**. The interaction coefficient across game folds ranged from **−0.00589 to −0.00031**. These descriptive intervals resample games with fitted predictions fixed; they omit refitting, date dependence, selection and multiple-testing uncertainty. The small effect and intervals do not establish the direction or absence of a real effect.

[Results](results.json), [side-level rows](rows.jsonl), and [analysis](analyze.py) retain inputs, hashes, features and forecasts. Independent [verification](verify.py) recomputed prior play keys, joins, folds, losses and bootstrap intervals; [verification output](verification.json) records its checks. It does not independently authenticate the original market receipts or historical team data.

CURRENT 6 remains OPEN / WAITING: its **4,080-row** grade file has SHA-256 `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`, unchanged since round 192, so it was not rescored. CURRENT 9 remains OPEN / WAITING: the checked local filename patterns found no owned unioned historical-tier ledger or pass-test deliverable. CURRENT 4 remains BLOCKED under the newer queue instruction. The earlier printed reliability and frozen clock-paper reports already exist and were not repeated. No November 29 live-ticket settlements were opened. No Firecrawl calls, bets, orders, RFQs, spending, live-database writes, production edits or changes to promotion gates were made.

Next, the actual kicker-accuracy and team-total claim needs authenticated prequote kicker and coach identity, a fixed interaction trained on earlier games, and a separately frozen future cohort with timed, sized same-side asks, settlement, fees and dependence-aware uncertainty. This study supplies no such evidence.

VERDICT_SUMMARY: DONE with 94 reused exposed real-Kalshi model-versus-ask comparisons across 15 games and 5 game dates, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
