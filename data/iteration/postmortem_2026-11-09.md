# Miss post-mortem — 2026-11-09 PT

Counterfactual walk-forward fit using only slates before 2026-11-09; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 60, "results": {"null": 5, "loss": 10, "win": 45}, "miss_causes": {"minutes/TOI": 7, "noise": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Ryan Kalkbrenner / PROP:player_rebounds / under 7.5 | 91.0% | 70.9% | 62.0% | None | 15.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 17.2. |
| Grayson Allen / PROP:player_points_rebounds_assists / under 24.5 | 84.5% | 62.9% | 53.4% | -103.0 | 37.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 26.0. |
| Kevin Durant / PROP:player_rebounds / under 9.5 | 89.9% | 90.7% | 92.1% | -127.0 | 12.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Naz Reid / PROP:player_rebounds / under 11.5 | 90.3% | 81.6% | 79.2% | -130.0 | 13.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Saddiq Bey / PROP:player_points / over 9.5 | 83.3% | 93.5% | 89.8% | 0.83 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Grayson Allen / PROP:player_assists / under 4.5 | 83.2% | 71.5% | 66.9% | -133.0 | 6.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 26.0. |
| Jamal Shead / PROP:player_points_rebounds_assists / under 23.5 | 84.0% | 76.4% | — | -106.0 | 33.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 22.6. |
| Jamal Shead / PROP:player_points / under 12.5 | 84.4% | 63.9% | 54.8% | -111.0 | 20.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 22.6. |
| Jamal Shead / PROP:player_assists / under 9.5 | 80.6% | 62.0% | 53.6% | -120.0 | 11.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 22.6. |
| Jamison Battle / PROP:player_points / under 10.5 | 81.0% | 61.6% | 52.9% | None | 18.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 15.8. |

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
