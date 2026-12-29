# Miss post-mortem — 2026-11-23 PT

Counterfactual walk-forward fit using only slates before 2026-11-23; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 82, "results": {"win": 68, "loss": 12, "void": 1, "null": 1}, "miss_causes": {"minutes/TOI": 7, "model bias": 2, "noise": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Anfernee Simons / PROP:player_points_rebounds_assists / over 12.5 | 84.0% | 59.3% | 58.3% | 100.0 | 3.0 | minutes/TOI | Observed 18.0 minutes versus prior-only mean 24.3. |
| Antonio Williams / PROP:player_receptions / under 3.5 | 91.8% | 61.5% | 55.0% | -120.0 | 9.0 | model bias | Model exceeds captured books by 36.7 points; association, not a causal diagnosis. |
| Mike Gesicki / PROP:player_receptions / under 2.5 | 93.5% | 62.6% | 54.4% | -120.0 | 5.0 | model bias | Model exceeds captured books by 39.1 points; association, not a causal diagnosis. |
| Jaden McDaniels / PROP:player_rebounds / under 8.5 | 83.1% | 86.6% | 87.0% | 112.0 | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Trey Murphy III / PROP:player_rebounds / under 7.5 | 87.3% | 87.8% | 87.8% | -125.0 | 9.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 29.0. |
| Brayden Burries / PROP:player_rebounds / under 8.5 | 86.6% | 88.2% | 88.4% | -136.0 | 10.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 25.1. |
| Collin Murray-Boyles / PROP:player_rebounds / under 8.5 | 91.8% | 80.4% | 77.2% | -112.0 | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Kevin Durant / PROP:player_rebounds / under 8.5 | 89.0% | 89.7% | 89.9% | 118.0 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Miles Bridges / PROP:player_rebounds / under 9.5 | 84.2% | 85.7% | 85.8% | -136.0 | 11.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 25.0. |
| Stephon Castle / PROP:player_points_rebounds_assists / under 37.5 | 86.3% | 73.6% | 70.1% | 100.0 | 47.0 | minutes/TOI | Observed 37.0 minutes versus prior-only mean 30.3. |
| Luke Kornet / PROP:player_points_rebounds_assists / under 16.5 | 87.6% | 79.5% | — | 113.0 | 32.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 13.7. |
| Luke Kornet / PROP:player_rebounds / under 6.5 | 83.2% | 58.2% | 51.3% | 126.0 | 11.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 13.7. |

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
