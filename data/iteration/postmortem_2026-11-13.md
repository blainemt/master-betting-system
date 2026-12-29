# Miss post-mortem — 2026-11-13 PT

Counterfactual walk-forward fit using only slates before 2026-11-13; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 62, "results": {"win": 52, "loss": 9, "null": 1}, "miss_causes": {"noise": 2, "minutes/TOI": 7}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Ivica Zubac / PROP:player_rebounds / under 12.5 | 85.4% | 77.2% | 74.2% | -136.0 | 13.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Saddiq Bey / PROP:player_rebounds / under 7.5 | 91.2% | 86.4% | 85.3% | -103.0 | 10.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 27.6. |
| Jalen Smith / PROP:player_rebounds / under 10.5 | 88.8% | 78.2% | 74.3% | -125.0 | 12.0 | minutes/TOI | Observed 32.0 minutes versus prior-only mean 23.9. |
| Isaiah Hartenstein / PROP:player_rebounds / under 14.5 | 85.2% | 86.6% | 87.2% | -114.0 | 16.0 | minutes/TOI | Observed 30.0 minutes versus prior-only mean 26.0. |
| Myles Turner / PROP:player_rebounds / under 7.5 | 81.0% | 82.0% | 82.0% | -143.0 | 11.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 26.6. |
| Saddiq Bey / PROP:player_rebounds / under 6.5 | 85.6% | 78.8% | 76.4% | 106.0 | 10.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 27.6. |
| Ryan Rollins / PROP:player_rebounds / under 7.5 | 90.7% | 82.3% | — | None | 10.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 22.3. |
| Ryan Conwell / PROP:player_rebounds / under 3.5 | 82.0% | 72.3% | 68.3% | -145.0 | 5.0 | minutes/TOI | Observed 33.0 minutes versus prior-only mean 12.4. |
| Bam Adebayo / PROP:player_rebounds / under 12.5 | 84.1% | 80.4% | 79.1% | -113.0 | 14.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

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
