# Miss post-mortem — 2026-12-25 PT

Counterfactual walk-forward fit using only slates before 2026-12-25; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 38, "results": {"win": 30, "loss": 8}, "miss_causes": {"noise": 2, "model bias": 3, "minutes/TOI": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Devin Vassell / PROP:player_rebounds / under 6.5 | 89.6% | 89.0% | 89.7% | -130.0 | 7.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Quentin Grimes / PROP:player_assists / under 4.5 | 84.6% | 63.8% | 60.0% | -116.0 | 5.0 | model bias | Model exceeds captured books by 24.6 points; association, not a causal diagnosis. |
| Collin Sexton / PROP:player_points_rebounds_assists / under 19.5 | 84.9% | 58.6% | 53.4% | 100.0 | 23.0 | minutes/TOI | Observed 20.0 minutes versus prior-only mean 14.7. |
| Walker Kessler / PROP:player_rebounds / under 14.5 | 83.6% | 75.1% | 74.3% | -130.0 | 15.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Collin Sexton / PROP:player_points_rebounds_assists / under 18.5 | 81.9% | 56.1% | 51.1% | 100.0 | 23.0 | minutes/TOI | Observed 20.0 minutes versus prior-only mean 14.7. |
| Collin Sexton / PROP:player_points / under 13.5 | 80.1% | 55.7% | 51.0% | 100.0 | 14.0 | minutes/TOI | Observed 20.0 minutes versus prior-only mean 14.7. |
| Quentin Grimes / PROP:player_points / under 17.5 | 83.5% | 56.3% | 50.9% | 100.0 | 18.0 | model bias | Model exceeds captured books by 32.6 points; association, not a causal diagnosis. |
| Donte DiVincenzo / PROP:player_points / under 8.5 | 88.5% | 60.9% | 55.1% | -115.0 | 13.0 | model bias | Model exceeds captured books by 33.5 points; association, not a causal diagnosis. |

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
