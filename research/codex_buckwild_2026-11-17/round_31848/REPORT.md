# Round 31848 — post-gate queue review

## Head-coach review

R31847 closed the Dec 8 queue using the prior R31846 capture count. Its weakness was carrying that inventory forward without a fresh count after the Dec 9 gate. This round rechecked the capture filenames and ledger, without opening outcomes. The count remains 15 distinct league-date slates, so the as-of coefficient work is still below its preregistered minimum; reporting it as ready would be premature.

## Queue disposition

| Item | Status | Evidence and limit |
|---|---|---|
| Clock-aware live-game model | Complete | R31842 tested 156 chronological NBA games / 1,248 states against the no-clock baseline. Candidate-minus-baseline log loss was −0.00815 (95% game-clustered CI [−0.01301, −0.00368]); Brier was −0.00284 ([−0.00453, −0.00125]); Holm-adjusted p=0.0014 for both. The event-team field remains only a possession proxy; no promotion. |
| As-of alt-line coefficients | Blocked by preregistered gates | Current inventory: 15 distinct league-date bootstrap slates (8 men's college, 7 NBA), below the 30-slate minimum in `PREREG_NOTE.md`. Required input coverage and 150 eligible settled observations are also not certified. The model-continuous ledger has no registered `fwd_altcoef_ext` look. No coefficients were fitted and no outcomes were opened. |
| Quant equation | Complete; no promotion | R31844's preregistered NCAAB shared-score covariance equation had candidate-minus-independence Brier +0.00118 (95% game-bootstrap CI [−0.00013, +0.00245]) and log loss +0.00263 ([−0.00046, +0.00564]); Holm-adjusted p=0.143 for both. |
| 70–90% player-line reliability | Complete; research only | Existing study covered 1,694 observations: mean forecast 78.2% versus 69.5% observed. Its frozen walk-forward correction moved pooled log loss 0.6240 → 0.6195 and Brier 0.2150 → 0.2134, while 80–90% subgroup ECE worsened. Keep the proposed haircut unwired pending untouched validation. |
| Price-free NHL model | Complete for available frozen/history work | Existing reports graded the frozen v1/v2 forecasts and tested v3's 5-on-5 attempt-share feature walk-forward. R31841 found v3-minus-v2 log loss −0.000683 (95% game-bootstrap CI [−0.002722, +0.001348]) and Brier −0.000319 ([−0.001289, +0.000661]); neither survived Holm. A separate forward assessment still needs its registered settlement and seal gates. |

## Decision

No listed item is eligible for a new score this round: four are complete for the available data, and the only unfinished item remains blocked by its capture and observation gates. This report adds a post-Dec 9 filename-only inventory check; it does not repeat the coefficient gate's outcome or coverage analysis. No new look was registered, no sealed or forward outcomes were opened, and no model or production behavior changed. There is no new market ROI or 750x+ ticket evidence.

Resume the coefficient work only after the capture minimum and input-coverage requirements are met, then verify the eligible settled-observation count, register the look, and freeze its procedure before scoring.
