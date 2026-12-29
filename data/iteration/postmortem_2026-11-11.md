# Miss post-mortem — 2026-11-11 PT

Counterfactual walk-forward fit using only slates before 2026-11-11; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 70, "results": {"null": 2, "win": 62, "loss": 6}, "miss_causes": {"minutes/TOI": 2, "noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Ivica Zubac / PROP:player_points_rebounds_assists / under 25.5 | 82.6% | 60.1% | 51.1% | -104.0 | 33.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 23.3. |
| Cedric Coward / PROP:player_rebounds / under 9.5 | 84.4% | 81.9% | 81.3% | -109.0 | 11.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Sidy Cissoko / PROP:player_threes / under 1.5 | 82.8% | 76.0% | — | -137.0 | 4.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 22.3. |
| Jake LaRavia / PROP:player_assists / under 5.5 | 97.7% | 90.6% | — | None | 6.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Stephon Castle / PROP:player_rebounds / over 1.5 | 97.8% | 97.7% | 94.8% | 0.89 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Yaxel Lendeborg / PROP:player_rebounds / under 9.5 | 83.9% | 83.5% | 83.6% | 114.0 | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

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
