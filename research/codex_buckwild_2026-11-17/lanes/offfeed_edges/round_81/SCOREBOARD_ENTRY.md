
### Off-feed edges round 81 — NHL shot classification

| Sport / market | Model vs market log loss and calibration | Paper ROI at saved ask / +1¢ |
|---|---|---|
| NHL conditional shot classification | Exposed 2025–26 n=1,074 games / 45,373 attempts: baseline/adjusted LL .652978/.652867, observed/baseline/adjusted 65.12%/70.18%/69.91%; conditional postgame diagnostic, no player or market ask. | Unknown. |
| NBA S1L / S1P | Reused S1L 2,611 rungs / 25 games: model/mid LL .460480/.460415; actual/model/mid 42.05%/41.82%/41.94%; mid is not ask. Prior S1P model/ask LL .61848/.60004. | S1P 10/23; −10.70% [−38.67%,+25.30%] / −12.57%. Saved asks are not verified fills. |
| CFB windy totals W1m | Reused 212 rungs / 13 games: model/mid LL .53475/.54555; actual/model/mid 54.25%/52.84%/47.73%. | +9.29% [−25.00%,+44.06%] / +7.08%; dependent rungs. |
| NFL windy totals W1m | Reused 32 rungs / 2 games: model/mid LL .49823/.59368; actual/model/mid 84.38%/57.51%/51.75%. | +58.82% / +55.85%; only two games. |

Diagnostic NOT_GO; forward wind, scorekeeper and news NEEDS_FORWARD_DATA. No promotion. New independent 75–85% / 85–95% grades 0/0. Round 750x+ builds / maker-priced / settled hits 0/0/0; day-wide counts, joint chance and fill haircut unknown. Gross 750x/1000x break-even .133333%/.100000%; gap unknown. [Report](lanes/offfeed_edges/round_81/REPORT.md); prereg `0f37f8669`.
