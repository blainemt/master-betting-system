# Miss post-mortem — 2026-11-07 PT

Counterfactual walk-forward fit using only slates before 2026-11-07; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 2, "results": {"win": 2}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|

## confident_frozen_v1_80plus

{"n": 17, "results": {"win": 13, "loss": 3, "null": 1}, "miss_causes": {"noise": 1, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Donovan Clingan / PROP:player_rebounds / over 5.5 | 90.1% | 74.7% | — | 0.94 | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Toumani Camara / PROP:player_threes / over 0.5 | 88.3% | 72.9% | — | 0.92 | 0.0 | minutes/TOI | Observed 21.0 minutes versus prior-only mean 29.1. |
| Victor Wembanyama / PROP:player_rebounds / over 7.5 | 88.1% | 72.7% | — | 0.85 | 7.0 | minutes/TOI | Observed 24.0 minutes versus prior-only mean 30.5. |

## best20

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
