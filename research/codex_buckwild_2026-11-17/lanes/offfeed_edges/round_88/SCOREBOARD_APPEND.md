
### Off-feed edges round 88 — live quote discovery failed

| Sport / market | Model vs market log loss and calibration | Paper ROI after fee / +1¢ |
|---|---|---|
| NFL late windy totals, saved quotes | Under 2/2, mean ask 49.50%, ask LL .7057; no model forecast. | +95.16% / +91.42%, fee-inclusive cost; 2 games, unverified execution. |
| CFB late windy totals, saved quotes | Under 9/13, mean ask 50.38%, ask LL .6954; no model forecast. | +32.80% [−12.88%, +78.12%] / +30.30%, fee-inclusive cost, 13 games; unverified execution. |
| NBA scorekeeper props | S1L 2,611 rungs/25 games: model/mid LL .460480/.460415, actual/model/mid 42.05%/41.82%/41.94%; S1P model/ask LL .61848/.60004 on 23 picks. Eligibility unresolved; midpoint is not ask. | S1P −10.70% [−38.67%, +25.30%] / −12.57%, older ask-only cost denominator, unverified execution. |
| NHL goalie and scorer props | No independently custodied forecast, ask and settlement. | Unknown. |

All these are old exposed reconciliations, not new OOS results. Live public NHL discovery returned HTTP 403; no quote was captured. Forward verdict NEEDS_FORWARD_DATA, no promotion; round >=750x paper built/priced/verified +EV/settled/hits 0/0/0/0/0, full-day totals and model joint unknown. Gross 750x/1000x break-even .133333%/.100000%. [Report](lanes/offfeed_edges/round_88/REPORT.md); prereg `6da2c8600`.
