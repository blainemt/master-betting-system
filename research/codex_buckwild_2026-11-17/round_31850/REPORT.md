# Round 31850 — Dec 8 queue closeout

## Head-coach review

R31849 correctly stopped after it found four queue items already closed and the coefficient lane still gated. Its useful finding was that the as-of coefficient work was not ready; its weak point was that the round largely restated prior results. R31850 checked the latest commit and the existing queue reports, and did not rerun the capture or forward-settlement gates. The as-of collector has newer capture artifacts, but those alone do not establish that the preregistered sample and coverage requirements are met.

## Queue disposition

| Item | Status | Existing evidence and limit |
|---|---|---|
| Clock-aware live-game model | **Complete for the authorized test** | R31842 evaluated 156 chronological NBA games / 1,248 states against its no-clock baseline. Candidate-minus-baseline log-loss delta was −0.00815 (95% game-clustered CI [−0.01301, −0.00368]); Brier delta was −0.00284 ([−0.00453, −0.00125]); Holm-adjusted p=0.0014 for both. The last-event team is only a possession proxy; the test does not establish an executable market edge. |
| Alt-line coaching, fatigue, hot-streak and matchup coefficients | **Blocked by existing preregistered gates** | R31849 records that the as-of analysis had not met its 30-slate, input-coverage and eligible-observation requirements. The separate prospective factor protocol also had not met its settled-sample gates at the last report. No effect estimate or confidence interval is justified until those gates are met and the look is registered. This round did not recount slates or inspect outcomes. |
| Quant equation test | **Complete; no promotion** | R31844 tested the preregistered NCAAB shared-score covariance equation, fit on 2024 and evaluated on held-out 2025–26. Candidate-minus-independence Brier was +0.00118 (95% game-bootstrap CI [−0.00013, +0.00245]) and log loss +0.00263 ([−0.00046, +0.00564]); Holm-adjusted p=0.143 for both. Point estimates favored independence, and the inputs were sportsbook closes rather than Kalshi prices. |
| 70–90% player-line reliability | **Complete; research only** | The existing study covered 1,694 graded observations grouped by sport, market and side. Mean forecast was 78.2% versus 69.5% observed. Its frozen walk-forward correction changed pooled log loss from 0.6240 to 0.6195 and Brier from 0.2150 to 0.2134, while 80–90% subgroup ECE worsened. Keep the proposed haircut unwired; no live change follows from this exposed research. |
| Price-free NHL game model | **Complete for available frozen/history work** | The frozen v1/v2 forecasts were graded. R27760 tested a workload-based v3 feature and R31841 tested a 5-on-5 attempt-share feature on historical walk-forward data; neither produced a Holm-significant improvement over v2. No original frozen forecast remains ungraded. Newer prospective cohorts remain subject to their own settlement and sample gates and were not opened. |

## Decision

All five items are either complete for their authorized samples or blocked by preregistered gates. No new look was registered or scored, no sealed or forward outcomes were opened, and no model or production behavior changed. The active research limit remains coefficient estimation: wait for its frozen input and settlement gates to clear before fitting or reporting effects. No Kalshi-price edge, paper ROI, or 750x+ ticket evidence is established by this queue.
