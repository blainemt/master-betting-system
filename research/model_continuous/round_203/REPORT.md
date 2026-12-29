The strongest counterargument is decisive: these are selected, already-exposed player props, while prior team kicks may belong to several kickers and do not measure the current kicker or team-total outcomes. The interaction was practically inert and worse than the recorded ask on both scores. **Verdict: do not promote; confidence high in the independently checked arithmetic, unknown in the underlying effect.**

The [protocol](PREREG.md) was committed as `6ee820c75` before this round extracted features or scored the data. This tests an indirect team-level proxy for the queued kicker-success × distance-concentration claim, not the original kicker-specific team-total hypothesis. Earlier team field-goal attempts from 35–60 yards supplied the fraction from 50–60 yards, and earlier attempts from 45–60 yards supplied success; both measures were smoothed as preregistered. Prior seasons and dates precede each target game, but historical receipt times, prequote availability and coach or kicker continuity are unverified.

The diagnostic reused **94 exposed model-versus-recorded-Kalshi-ask-versus-settlement comparisons**, across **15 games and 5 game dates**: **70 receiving-yard, 21 rushing-yard and 3 reception** sides; **88 hit**. The screened 2025–2026 play-by-play contained **1,191** eligible kicks across its full period and **0 conflicting play keys**; only earlier kicks entered each target's features. All 94 sides had qualifying prior kicks and received fitted forecasts, with **0 failed game folds**. Teams had **24–43** prior 35–60-yard attempts, including **9–31** at 45–60 yards; smoothed success ranged **0.58333–0.92000** and concentration **0.17241–0.50000**. The data and results overlap earlier reports; these are not new independent comparisons. Ticket-leg asks lack independently verified individual quote times, sizes and fills.

The fixed additive and interaction models were fitted using leave-one-game-out folds. Training can include games later than the target, so the evaluation is not chronological OOS. Lower scores are better:

| Forecast | Mean probability | Brier | Log loss |
|---|---:|---:|---:|
| Recorded model | 0.79536 | 0.09004 | 0.35091 |
| Recorded Kalshi ask | 0.91628 | 0.04923 | 0.19157 |
| Additive fit | 0.93446 | 0.06203151 | 0.25966556 |
| Fit with interaction | 0.93446 | 0.06203166 | 0.25966699 |

Interaction minus additive was **+0.0000001488 Brier** and **+0.0000014338 log loss**; game-clustered 95% intervals were **[−0.0000002110, +0.0000008952]** and **[−0.0000017421, +0.0000080395]**. Interaction minus ask was **+0.01280 Brier** and **+0.06810 log loss**, with intervals **[−0.00271, +0.04366]** and **[−0.01465, +0.22896]**. The largest individual probability change was **0.00001590**. The intervals resample games with fitted predictions fixed; they omit refitting, date dependence, selection and multiple-testing uncertainty. The small change and intervals do not establish the direction or absence of a real effect.

[Results](results.json), [side-level rows](rows.jsonl), and [analysis](analyze.py) retain inputs, hashes, features and forecasts. Independent [verification](verify.py) recomputed prior play keys, joins, folds, losses and bootstrap intervals; its [output](verification.json) records the checks. It does not independently authenticate the original market receipts or historical team data.

CURRENT 6 remains OPEN / WAITING: its grade file SHA-256 is `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`, unchanged since round 192, so it was not rescored. CURRENT 9 remains OPEN / WAITING: the checked local filename patterns did not reveal the owned unioned historical-tier ledger; no portfolio API was called. CURRENT 4 remains BLOCKED under the newer queue directive. The assigned reliability and frozen clock-paper reports already exist and were not repeated. No November 29 live-ticket settlements were opened. No Firecrawl calls, bets, orders, RFQs, spending, live-database writes, production changes or promotion-gate changes occurred.

Next, do not repeat this 94-side proxy. The actual kicker-accuracy and team-total claim needs authenticated prequote kicker and coach identity, fixed features trained on earlier games, and a separately frozen future cohort with timed, sized same-side asks, settlement, fees and dependence-aware uncertainty. No such cohort was enrolled here.

VERDICT_SUMMARY: DONE with 94 reused exposed real-Kalshi model-versus-ask comparisons across 15 games and 5 game dates, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
