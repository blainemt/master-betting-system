# Miss post-mortem — 2026-11-20 PT

Counterfactual walk-forward fit using only slates before 2026-11-20; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 45, "results": {"win": 29, "loss": 3, "null": 13}, "miss_causes": {"model bias": 1, "noise": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brandon Miller / PROP:player_points_rebounds_assists / under 29.5 | 81.6% | 62.2% | 57.0% | -143.0 | 30.0 | model bias | Model exceeds captured books by 24.6 points; association, not a causal diagnosis. |
| Brandon Miller / PROP:player_rebounds / under 7.5 | 90.7% | 90.0% | 89.7% | -114.0 | 8.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Day'Ron Sharpe / PROP:player_rebounds / under 10.5 | 83.7% | 82.5% | 81.8% | 106.0 | 11.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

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
