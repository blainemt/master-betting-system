# Miss post-mortem — 2026-11-30 PT

Counterfactual walk-forward fit using only slates before 2026-11-30; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 21, "results": {"win": 18, "loss": 2, "null": 1}, "miss_causes": {"minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Kel'el Ware / PROP:player_threes / under 1.5 | 83.9% | 68.3% | 65.4% | -185.0 | 2.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 22.6. |
| Trevon Brazile / PROP:player_rebounds / under 7.5 | 95.1% | 87.0% | — | None | 11.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 12.6. |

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
