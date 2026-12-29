# Miss post-mortem — 2026-11-19 PT

Counterfactual walk-forward fit using only slates before 2026-11-19; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 29, "results": {"win": 23, "loss": 4, "null": 2}, "miss_causes": {"model bias": 2, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Anthony Gould / PROP:player_reception_yds / under 23.5 | 87.5% | 58.7% | 55.1% | 100.0 | 48.0 | model bias | Model exceeds captured books by 32.4 points; association, not a causal diagnosis. |
| Charles Bassey / PROP:player_rebounds / under 8.5 | 85.5% | 71.6% | 67.8% | 100.0 | 13.0 | minutes/TOI | Observed 25.0 minutes versus prior-only mean 16.6. |
| Anthony Gould / PROP:player_reception_yds / under 21.5 | 85.5% | 58.3% | 53.0% | 102.0 | 48.0 | model bias | Model exceeds captured books by 32.5 points; association, not a causal diagnosis. |
| Kel'el Ware / PROP:player_threes / under 1.5 | 80.6% | 74.1% | — | -182.0 | 2.0 | minutes/TOI | Observed 26.0 minutes versus prior-only mean 17.8. |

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
