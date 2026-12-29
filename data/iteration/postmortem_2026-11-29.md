# Miss post-mortem — 2026-11-29 PT

Counterfactual walk-forward fit using only slates before 2026-11-29; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 29, "results": {"loss": 9, "win": 19, "null": 1}, "miss_causes": {"model bias": 4, "noise": 1, "minutes/TOI": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Woody Marks / PROP:player_rush_yds / over 28.5 | 83.5% | 57.3% | 50.3% | 100.0 | 13.0 | model bias | Model exceeds captured books by 33.2 points; association, not a causal diagnosis. |
| Josh Cameron / PROP:player_receptions / under 3.5 | 87.9% | 59.9% | 54.5% | -120.0 | 5.0 | model bias | Model exceeds captured books by 33.4 points; association, not a causal diagnosis. |
| Chimere Dike / PROP:player_receptions / under 5.5 | 85.8% | 58.7% | 89.0% | 0.82 | 6.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Quentin Grimes / PROP:player_points_rebounds_assists / over 13.5 | 86.5% | 55.9% | 54.5% | -106.0 | 8.0 | minutes/TOI | Observed 24.0 minutes versus prior-only mean 34.2. |
| Tommy DeVito / PROP:player_pass_yds / under 172.5 | 80.5% | 57.9% | 51.2% | 100.0 | 188.0 | model bias | Model exceeds captured books by 29.3 points; association, not a causal diagnosis. |
| Jusuf Nurkic / PROP:player_assists / under 5.5 | 85.5% | 70.9% | 67.7% | None | 13.0 | minutes/TOI | Observed 21.0 minutes versus prior-only mean 18.0. |
| Ayo Dosunmu / PROP:player_points_rebounds_assists / under 30.5 | 80.1% | 56.8% | 51.1% | 100.0 | 46.0 | minutes/TOI | Observed 38.0 minutes versus prior-only mean 33.0. |
| Jusuf Nurkic / PROP:player_assists / under 6.5 | 92.2% | 75.0% | 70.7% | None | 13.0 | minutes/TOI | Observed 21.0 minutes versus prior-only mean 18.0. |
| Jaden McDaniels / PROP:player_points / over 9.5 | 95.3% | 47.1% | 45.0% | 0.91 | 6.0 | model bias | Model exceeds captured books by 50.3 points; association, not a causal diagnosis. |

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
