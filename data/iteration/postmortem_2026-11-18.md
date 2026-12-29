# Miss post-mortem — 2026-11-18 PT

Counterfactual walk-forward fit using only slates before 2026-11-18; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 59, "results": {"win": 53, "loss": 5, "null": 1}, "miss_causes": {"market qualification": 1, "minutes/TOI": 3, "injury/lineup": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Kaiden Guhle / PROP:player_shots_on_goal / under 2.5 | 90.0% | 61.4% | 61.2% | None | 3.0 | market qualification | Model exceeds captured books by 28.8 points; association, not a causal diagnosis. |
| Saddiq Bey / PROP:player_rebounds / under 7.5 | 85.6% | 80.4% | 79.5% | 102.0 | 8.0 | minutes/TOI | Observed 42.0 minutes versus prior-only mean 31.0. |
| Daniss Jenkins / PROP:player_assists / under 7.5 | 83.3% | 80.6% | 80.2% | 0.56 | 9.0 | injury/lineup | Observed 36.0 minutes versus prior-only mean 29.9; teammates out: cade cunningham. |
| Mo Bamba / PROP:player_rebounds / under 9.5 | 85.9% | 63.2% | 56.8% | None | 16.0 | minutes/TOI | Observed 23.0 minutes versus prior-only mean 19.9. |
| Quentin Grimes / PROP:player_points / under 16.5 | 82.9% | 62.6% | 57.0% | 100.0 | 20.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 28.8. |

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
