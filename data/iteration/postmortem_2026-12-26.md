# Miss post-mortem — 2026-12-26 PT

Counterfactual walk-forward fit using only slates before 2026-12-26; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 51, "results": {"win": 43, "loss": 7, "null": 1}, "miss_causes": {"injury/lineup": 3, "minutes/TOI": 3, "market qualification": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brice Sensabaugh / PROP:player_assists / under 2.5 | 80.0% | 63.9% | 61.2% | -161.0 | 3.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Ace Bailey / PROP:player_rebounds / under 6.5 | 83.5% | 76.5% | 75.8% | 102.0 | 9.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Alex Sarr / PROP:player_points / under 19.5 | 91.9% | 91.5% | 92.0% | 0.86 | 24.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Nikola Vucevic / PROP:player_rebounds / under 10.5 | 90.1% | 82.3% | 81.4% | -117.0 | 12.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 18.4. |
| Nic Claxton / PROP:player_rebounds / under 8.5 | 83.7% | 79.7% | 79.6% | -115.0 | 15.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 22.0. |
| Wendell Carter Jr. / PROP:player_rebounds / under 10.5 | 80.7% | 77.2% | 77.1% | -124.0 | 12.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 30.5. |
| MacKenzie Weegar / PROP:player_shots_on_goal / under 2.5 | 80.9% | 64.6% | 62.3% | None | 3.0 | market qualification | Model exceeds captured books by 18.6 points; association, not a causal diagnosis. |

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
