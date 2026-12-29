# Miss post-mortem — 2026-11-12 PT

Counterfactual walk-forward fit using only slates before 2026-11-12; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 33, "results": {"win": 24, "loss": 8, "null": 1}, "miss_causes": {"noise": 2, "model bias": 5, "minutes/TOI": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| RJ Barrett / PROP:player_rebounds / under 9.5 | 90.2% | 89.2% | 88.6% | 112.0 | 14.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| J.J. McCarthy / PROP:player_pass_yds / under 210.5 | 81.5% | 56.5% | 50.6% | 100.0 | 293.0 | model bias | Model exceeds captured books by 30.9 points; association, not a causal diagnosis. |
| Stefon Diggs / PROP:player_receptions / under 4.5 | 86.4% | 56.1% | 57.9% | -145.0 | 6.0 | model bias | Model exceeds captured books by 28.5 points; association, not a causal diagnosis. |
| Malachi Fields / PROP:player_receptions / under 2.5 | 82.4% | 55.3% | 60.1% | None | 3.0 | model bias | Model exceeds captured books by 22.4 points; association, not a causal diagnosis. |
| Jaden McDaniels / PROP:player_rebounds / under 8.5 | 85.7% | 87.1% | 86.9% | 102.0 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Christian Anderson / PROP:player_threes / under 1.5 | 80.6% | 75.0% | — | -141.0 | 3.0 | minutes/TOI | Observed 18.0 minutes versus prior-only mean 12.4. |
| Isaiah Likely / PROP:player_receptions / under 4.5 | 81.6% | 56.3% | 52.3% | -119.0 | 9.0 | model bias | Model exceeds captured books by 29.3 points; association, not a causal diagnosis. |
| Coby White / PROP:player_points_rebounds_assists / under 21.5 | 81.7% | 60.2% | 51.1% | 103.0 | 27.0 | model bias | Model exceeds captured books by 30.6 points; association, not a causal diagnosis. |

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
