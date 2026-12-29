# Round 31847 — Dec 8 queue closeout

## Head-coach review

R31846 correctly resisted reopening completed studies and recorded that the as-of capture had not cleared its 30-slate gate. Its queue summary was useful once; repeating the filename count would add no evidence. I reviewed the existing reports and ledger entries and found no newly eligible item to score.

## Queue disposition

| Item | Status | Existing evidence and limit |
|---|---|---|
| Clock-aware live-game model | **Complete** | R31842 tested 156 chronological NBA games / 1,248 states against a no-clock baseline. Candidate-minus-baseline log loss was −0.00815 (95% game-clustered CI [−0.01301, −0.00368]); Brier was −0.00284 ([−0.00453, −0.00125]); Holm-adjusted p=0.0014 for both. Inputs included score, time, period and pregame spread. The event-team field is only a possession proxy; the archive has no verified possession field or matched Kalshi prices. No promotion. |
| As-of alt-line coefficients | **Blocked by preregistered gates** | The last recorded inventory in R31846 was 15 distinct league-date slates versus the required 30; it also noted unresolved feature-coverage, eligible-observation and family-history gates. No coefficient fit or outcome inspection is authorized before those gates and registration. Effect sizes and CIs are unavailable. |
| Quant equation | **Complete; no promotion** | R31844 preregistered a NCAAB shared-score covariance equation, fit on 2024 and evaluated on held-out 2025–26 seasons. Candidate-minus-independence Brier was +0.00118 (95% game-bootstrap CI [−0.00013, +0.00245]) and log loss +0.00263 ([−0.00046, +0.00564]); Holm-adjusted p=0.143 for both. The candidate overpredicted and was not promoted. |
| 70–90% player-line reliability | **Complete; research only** | The existing study reports 1,694 observations across sport/market/side reliability groups: mean forecast 78.2% versus 69.5% observed. Its frozen walk-forward correction changed pooled log loss from 0.6240 to 0.6195 and Brier from 0.2150 to 0.2134; 80–90% subgroup ECE worsened. Keep the proposed haircut unwired pending untouched validation. |
| Price-free NHL model | **Complete for available frozen/history work; new forward assessment gated** | Existing reports grade the frozen v1/v2 forecasts and test v3's 5-on-5 attempt-share feature walk-forward. R31841 found v3-minus-v2 log loss −0.000683 (95% game-bootstrap CI [−0.002722, +0.001348]) and Brier −0.000319 ([−0.001289, +0.000661]); neither survived Holm. Timestamped goalie, shot-quality and lineup inputs were proposed for future work. No original frozen forecast remains ungraded; a separate forward assessment still needs its registered settlement and seal gates. |

## Decision

All five Dec 8 items are completed for available data or blocked by their preregistered gates. This round ran no scorer, opened no forward or sealed outcomes, registered no look, and changed no model or production behavior. This report relies on R31842, R31844, R31846 and the cited existing lane reports; it does not repeat the capture gate check. There is no market ROI or 750x+ ticket evidence to add.

The as-of coefficient analysis is the next eligible work only after its capture, coverage, sample and registration gates are met. No files outside this round were changed.
