# Miss post-mortem — 2026-12-23 PT

Counterfactual walk-forward fit using only slates before 2026-12-23; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 86, "results": {"win": 73, "loss": 13}, "miss_causes": {"minutes/TOI": 6, "noise": 5, "model bias": 1, "injury/lineup": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Nikola Vucevic / PROP:player_threes / under 1.5 | 84.6% | 69.5% | 66.9% | -167.0 | 3.0 | minutes/TOI | Observed 25.0 minutes versus prior-only mean 17.8. |
| Ryan Kalkbrenner / PROP:player_assists / under 3.5 | 94.7% | 86.7% | — | None | 6.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 17.9. |
| Julius Randle / PROP:player_rebounds / under 9.5 | 85.1% | 84.9% | 85.8% | 105.0 | 14.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Trey Murphy III / PROP:player_rebounds / under 6.5 | 80.1% | 78.9% | 79.5% | 112.0 | 7.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Nic Claxton / PROP:player_rebounds / under 8.5 | 83.1% | 74.4% | 73.5% | 100.0 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Nic Claxton / PROP:player_assists / under 2.5 | 80.5% | 62.6% | 59.2% | -161.0 | 3.0 | model bias | Model exceeds captured books by 21.2 points; association, not a causal diagnosis. |
| Rudy Gobert / PROP:player_rebounds / under 13.5 | 84.2% | 74.2% | 72.9% | -114.0 | 18.0 | minutes/TOI | Observed 40.0 minutes versus prior-only mean 32.3. |
| Max Strus / PROP:player_rebounds / under 7.5 | 92.1% | 88.7% | 89.0% | -145.0 | 12.0 | minutes/TOI | Observed 37.0 minutes versus prior-only mean 25.4. |
| Zaccharie Risacher / PROP:player_rebounds / under 6.5 | 80.7% | 74.0% | 73.4% | -137.0 | 7.0 | injury/lineup | Observed 35.0 minutes versus prior-only mean 25.4; teammates out: naji marshall. |
| Julius Randle / PROP:player_rebounds / under 10.5 | 89.9% | 90.2% | 91.1% | -132.0 | 14.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Adem Bona / PROP:player_points_rebounds_assists / under 12.5 | 80.5% | 57.9% | 53.4% | 100.0 | 13.0 | minutes/TOI | Observed 19.0 minutes versus prior-only mean 15.5. |
| Max Strus / PROP:player_rebounds / under 6.5 | 86.9% | 84.2% | 84.7% | 108.0 | 12.0 | minutes/TOI | Observed 37.0 minutes versus prior-only mean 25.4. |
| Kris Dunn / PROP:player_points / under 9.5 | 81.7% | 74.6% | — | None | 11.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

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
