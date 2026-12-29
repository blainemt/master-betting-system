# Miss post-mortem — 2026-11-24 PT

Counterfactual walk-forward fit using only slates before 2026-11-24; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 20, "results": {"win": 14, "loss": 4, "void": 2}, "miss_causes": {"noise": 1, "stale line": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Kyshawn George / PROP:player_rebounds / under 8.5 | 91.4% | 94.9% | 95.8% | -139.0 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Daniss Jenkins / PROP:player_assists / under 6.5 | 80.9% | 79.6% | 79.6% | 110.0 | 10.0 | stale line | Captured entry/close deterioration >=5 points; close may use different shrink, provisional. |
| Daniss Jenkins / PROP:player_assists / under 6.5 | 80.9% | 79.6% | 79.6% | 100.0 | 10.0 | stale line | Captured entry/close deterioration >=5 points; close may use different shrink, provisional. |
| Daniss Jenkins / PROP:player_assists / under 7.5 | 88.3% | 87.7% | 88.1% | 0.68 | 10.0 | stale line | Captured entry/close deterioration >=5 points; close may use different shrink, provisional. |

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
