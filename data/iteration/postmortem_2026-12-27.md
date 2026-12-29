# Miss post-mortem — 2026-12-27 PT

Counterfactual walk-forward fit using only slates before 2026-12-27; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 85, "results": {"win": 66, "loss": 17, "null": 2}, "miss_causes": {"injury/lineup": 10, "noise": 3, "minutes/TOI": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Sean Tucker / PROP:player_rush_yds / under 76.5 | 95.5% | 66.1% | 51.3% | 101.0 | 125.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Nikola Topic / PROP:player_points_rebounds_assists / under 19.5 | 87.6% | 64.5% | 60.1% | 100.0 | 24.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Nikola Topic / PROP:player_points / under 10.5 | 87.8% | 61.9% | 56.8% | 100.0 | 20.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Micah Peavy / PROP:player_points_rebounds_assists / under 12.5 | 92.7% | 84.3% | — | -108.0 | 17.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Bennett Stirtz / PROP:player_assists / under 3.5 | 83.6% | 62.9% | 59.2% | -141.0 | 8.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Sean Tucker / PROP:player_rush_yds / under 77.5 | 96.5% | 67.6% | 53.6% | -102.0 | 125.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Alperen Sengun / PROP:player_rebounds / under 15.5 | 94.7% | 93.9% | 94.4% | 104.0 | 18.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Amen Thompson / PROP:player_rebounds / under 9.5 | 86.9% | 80.0% | 79.5% | 109.0 | 10.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| De'Andre Hunter / PROP:player_rebounds / under 6.5 | 80.1% | 79.9% | 80.5% | -136.0 | 7.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| De'Andre Hunter / PROP:player_assists / under 3.5 | 81.7% | 74.6% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Micah Peavy / PROP:player_points_rebounds_assists / under 11.5 | 90.4% | 81.8% | — | 106.0 | 17.0 | injury/lineup | Missing participation evidence; requires source review, not an inferred injury. |
| Stephen Curry / PROP:player_rebounds / under 7.5 | 89.4% | 92.1% | 93.1% | 110.0 | 8.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Ausar Thompson / PROP:player_rebounds / under 12.5 | 90.0% | 88.8% | 89.4% | 108.0 | 15.0 | minutes/TOI | Observed 37.0 minutes versus prior-only mean 29.3. |
| Zuby Ejiofor / PROP:player_rebounds / under 7.5 | 89.1% | 80.6% | — | None | 10.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 19.1. |
| Paul Reed / PROP:player_rebounds / under 8.5 | 82.8% | 64.5% | 61.2% | -192.0 | 11.0 | minutes/TOI | Observed 26.0 minutes versus prior-only mean 21.2. |
| Quentin Grimes / PROP:player_assists / under 4.5 | 82.5% | 60.7% | 56.7% | -141.0 | 5.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 30.6. |
| Aaron Gordon / PROP:player_points_rebounds_assists / under 23.5 | 80.8% | 58.6% | 54.5% | 100.0 | 27.0 | injury/lineup | Observed 30.0 minutes versus prior-only mean 25.9; teammates out: baba miller. |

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
