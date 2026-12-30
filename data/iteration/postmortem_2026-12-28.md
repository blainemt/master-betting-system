# Miss post-mortem — 2026-12-28 PT

Counterfactual walk-forward fit using only slates before 2026-12-28; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 22, "results": {"win": 16, "loss": 6}, "miss_causes": {"noise": 4, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Jakob Poeltl / PROP:player_assists / under 3.5 | 88.8% | 80.2% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jarrett Allen / PROP:player_assists / under 3.5 | 80.6% | 73.7% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Collin Murray-Boyles / PROP:player_rebounds / under 9.5 | 82.7% | 77.1% | 76.7% | 105.0 | 13.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Charles Bassey / PROP:player_rebounds / under 11.5 | 90.4% | 76.0% | 73.6% | -125.0 | 12.0 | minutes/TOI | Observed 30.0 minutes versus prior-only mean 18.9. |
| Ayo Dosunmu / PROP:player_rebounds / under 8.5 | 94.4% | 94.4% | 95.0% | -115.0 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Charles Bassey / PROP:player_rebounds / under 10.5 | 86.0% | 69.8% | 67.1% | 109.0 | 12.0 | minutes/TOI | Observed 30.0 minutes versus prior-only mean 18.9. |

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
