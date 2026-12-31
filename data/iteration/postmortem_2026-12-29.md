# Miss post-mortem — 2026-12-29 PT

Counterfactual walk-forward fit using only slates before 2026-12-29; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 54, "results": {"loss": 8, "null": 30, "win": 16}, "miss_causes": {"market qualification": 1, "injury/lineup": 7}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Cole Caufield / PROP:player_shots_on_goal / under 3.5 | 84.8% | 67.9% | 65.2% | -135.0 | 7.0 | market qualification | Model exceeds captured books by 19.6 points; association, not a causal diagnosis. |
| Nikola Vucevic / PROP:player_threes / under 1.5 | 82.7% | 67.2% | 64.8% | -196.0 | 2.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Dyson Daniels / PROP:player_rebounds / under 14.5 | 94.3% | 93.9% | 94.6% | -136.0 | 15.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Aaron Gordon / PROP:player_rebounds / under 8.5 | 86.3% | 83.6% | 84.1% | -107.0 | 10.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Matas Buzelis / PROP:player_rebounds / under 7.5 | 85.1% | 81.3% | 81.5% | -136.0 | 10.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Nic Claxton / PROP:player_rebounds / under 9.5 | 80.7% | 77.1% | 77.2% | -137.0 | 10.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Keaton Wagler / PROP:player_threes / under 2.5 | 84.3% | 73.2% | 71.8% | None | 4.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Aaron Gordon / PROP:player_rebounds / under 9.5 | 91.0% | 89.5% | 90.2% | -115.0 | 10.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |

## confident_frozen_v1_80plus

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|

## best20

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
