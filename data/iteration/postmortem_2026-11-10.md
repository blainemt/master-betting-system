# Miss post-mortem — 2026-11-10 PT

Counterfactual walk-forward fit using only slates before 2026-11-10; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 61, "results": {"win": 56, "loss": 3, "null": 2}, "miss_causes": {"noise": 1, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Neal Pionk / PROP:player_shots_on_goal / under 3.5 | 83.5% | 70.1% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Isaiah Collier / PROP:player_points_rebounds_assists / under 18.5 | 90.3% | 80.9% | — | 110.0 | 27.0 | minutes/TOI | Observed 24.0 minutes versus prior-only mean 15.6. |
| Isaiah Collier / PROP:player_points_rebounds_assists / under 20.5 | 93.5% | 65.1% | 53.4% | 101.0 | 27.0 | minutes/TOI | Observed 24.0 minutes versus prior-only mean 15.6. |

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
