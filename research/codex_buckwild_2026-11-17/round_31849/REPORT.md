# Round 31849 — queue disposition

## Head-coach review

R31848 closed the queue with a useful file-and-ledger review, but repeated the 15-of-30 capture count without producing a model score. Repeating that inventory again would not improve the work. The live clock, quant equation, reliability, and NHL items already have completed reports; the alt-line coefficient item remains behind preregistered data gates.

## Five-item queue

| Item | Status | Evidence and limit |
|---|---|---|
| Clock-aware live-game model | **Complete** | R31842 preregistered a chronological NBA test on 156 games / 1,248 states. Versus the no-clock baseline, log-loss delta was −0.00815 (95% game-clustered CI [−0.01301, −0.00368]) and Brier delta was −0.00284 ([−0.00453, −0.00125]); Holm p=0.0014 for both. The last-event team is an unverified possession proxy; the archive does not certify live availability or provide matched market prices. No promotion. The related Dec 9 NCAAB test is separately documented and closed; it has the same possession and price-custody limitations.
| Alt-line coaching, fatigue, hot-streak, matchup coefficients | **Blocked by preregistered gates** | The as-of cohort had 15 distinct captured league-date slates at the last audited count, versus the 30-slate minimum, with input coverage still uncertified. The later prospective A1–A4 protocol also requires at least 150 settled eligible legs, 30 games and 3 tip dates before registering/scoring a factor; its Dec 10 report had zero eligible prospective settled legs. A1 coaching and A4 matchup have no timestamped feature source or frozen candidate. No coefficient fit, effect estimate, CI or survivor flag is justified yet. No gate was rerun here and no forward outcome was opened.
| Quant equation test | **Complete; no promotion** | R31844 preregistered the NCAAB shared-score covariance equation, fit on 2024 and evaluated on held-out 2025–26. Candidate-minus-independence Brier was +0.00118 (95% game-bootstrap CI [−0.00013, +0.00245]) and log loss +0.00263 ([−0.00046, +0.00564]); Holm p=0.143 for both. Both point estimates favored independence. The inputs were sportsbook closes, not Kalshi prices; no economic edge was tested.
| 70–90% player-line reliability | **Complete; research only** | The existing reliability study reports 1,694 graded observations grouped by sport/market/side, mean forecast 78.2% versus 69.5% observed. Its frozen walk-forward correction improved pooled log loss 0.6240→0.6195 and Brier 0.2150→0.2134, while 80–90% subgroup ECE worsened. The proposed haircut remains exposed and unwired; prospective 70–90% look is still below its separate slate/settlement gate.
| Price-free NHL game model | **Complete for available frozen/history work** | Frozen v1/v2 forecasts have been graded. R27760 tested a workload-based v3 feature on 4,383 historical games; its log-loss delta versus v2 was +0.000142 (95% game-bootstrap CI [−0.000832, +0.001093]) and Brier delta +0.000046 ([−0.000424, +0.000495]); neither survived Holm. R31841 tested a separate 5v5 attempt-share feature; neither metric survived Holm. No original frozen forecast remains ungraded. The newer forward cohort has its own settlement and sample gates, so it was not opened here.

## Decision

Every item is complete for the available authorized sample or blocked by its frozen gates. No new look was registered or scored, and no sealed or prospective outcome was inspected. The next eligible coefficient work is after the as-of capture reaches 30 distinct slates with adequate feature coverage and a factor's registered settled-sample gates are met. This round changed no model, placement behavior, live database, collector, or protected process.
