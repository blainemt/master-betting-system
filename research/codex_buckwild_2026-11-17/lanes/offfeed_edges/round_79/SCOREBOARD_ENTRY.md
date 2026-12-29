
### Off-feed edges round 79 — NHL rink blocks

| Sport / market | Model vs market log loss and calibration | Paper ROI at saved ask / +1¢ |
|---|---|---|
| NHL synthetic visitor blocks 10+ / 20+ | No paired market ask. Exposed 2025–26, n=1,074: corrected baseline / positive rink LL .45621/.45677 and .40281/.40096; actual/baseline/positive 83.71%/90.78%/90.88% and 14.53%/11.45%/11.86%. | Unknown. |
| NBA S1L / S1P | S1L 2,611 rungs, 25 games: adjusted/mid LL .460480/.460415; hit/model/mid 42.05%/41.82%/41.94%; mid is not ask. | S1P 10/23, −10.70% [−38.67%,+25.30%] / −12.57%. Saved ask/depth not independently verified. |
| CFB windy totals W1m | 212 rungs, 13 games: model/mid LL .53475/.54555; hit/model/mid 54.25%/52.84%/47.73%. | +9.29% [−25.00%,+44.06%] / +7.08%; dependent rungs, saved asks not verified fills. |
| NFL windy totals W1m | 32 rungs, 2 games: model/mid LL .49823/.59368; hit/model/mid 84.38%/57.51%/51.75%. | +58.82% / +55.85%; only two games. |

No promotion: the first prior was badly miscalibrated and the adaptive correction did not reliably improve exposed 2025–26 predictions. Wind, scorekeeper and news tests remain NEEDS_FORWARD_DATA under their frozen gates and eligibility checks. New independent 75–85% / 85–95% outcomes: 0/0. Round 750x+ paper builds/priced/settled: 0/0/0; day-wide counts, joint chance and fill haircut unknown. Gross 750x/1000x break-even .133333%/.100000%; gap unknown. [Report](lanes/offfeed_edges/round_79/REPORT.md); prereg `673e26c07`, adaptive correction `bbbb74295`.
