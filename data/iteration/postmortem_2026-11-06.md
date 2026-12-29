# Miss post-mortem — 2026-11-06 PT

Counterfactual walk-forward fit using only slates before 2026-11-06; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 85, "results": {"win": 70, "null": 4, "loss": 11}, "miss_causes": {"noise": 1, "minutes/TOI": 9, "model bias": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Anfernee Simons / PROP:player_points_rebounds_assists / over 11.5 | 81.4% | 68.0% | — | 106.0 | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jakob Poeltl / PROP:player_rebounds / under 8.5 | 81.7% | 82.8% | 84.5% | -117.0 | 11.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 20.1. |
| Quentin Grimes / PROP:player_points_rebounds_assists / over 11.5 | 81.3% | 67.9% | — | -110.0 | 2.0 | minutes/TOI | Observed 20.0 minutes versus prior-only mean 26.3. |
| Jakob Poeltl / PROP:player_rebounds / under 9.5 | 87.7% | 88.4% | 90.5% | 0.83 | 11.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 20.1. |
| Nickeil Alexander-Walker / PROP:player_points_rebounds_assists / under 29.5 | 81.5% | 65.3% | 57.0% | 100.0 | 32.0 | model bias | Model exceeds captured books by 24.5 points; association, not a causal diagnosis. |
| Jamal Shead / PROP:player_points_rebounds_assists / under 20.5 | 80.6% | 74.1% | — | -103.0 | 29.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 21.9. |
| Trey Lyles / PROP:player_rebounds / under 7.5 | 90.5% | 80.8% | — | None | 13.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 17.0. |
| Jamal Shead / PROP:player_points_rebounds_assists / under 21.5 | 83.5% | 75.9% | — | 107.0 | 29.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 21.9. |
| Collin Murray-Boyles / PROP:player_points_rebounds_assists / under 22.5 | 81.4% | 61.7% | 51.1% | 104.0 | 28.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 20.1. |
| Jamal Shead / PROP:player_assists / under 8.5 | 85.3% | 84.0% | 85.3% | -127.0 | 16.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 21.9. |
| Jamal Shead / PROP:player_assists / under 9.5 | 90.6% | 89.5% | 91.2% | 0.84 | 16.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 21.9. |

## confident_frozen_v1_80plus

{"n": 46, "results": {"win": 40, "loss": 5, "null": 1}, "miss_causes": {"noise": 2, "minutes/TOI": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Grayson Allen / PROP:player_threes / over 0.5 | 86.8% | 72.4% | — | 0.9 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Cam Spencer / PROP:player_assists / over 1.5 | 86.5% | 72.1% | — | 0.93 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Kel'el Ware / PROP:player_rebounds / over 3.5 | 85.3% | 71.0% | — | 0.95 | 3.0 | minutes/TOI | Observed 13.0 minutes versus prior-only mean 20.2. |
| Neemias Queta / PROP:player_rebounds / over 3.5 | 84.1% | 70.1% | — | 0.92 | 3.0 | minutes/TOI | Observed 15.0 minutes versus prior-only mean 21.7. |
| Daniel Gafford / PROP:player_rebounds / over 3.5 | 82.8% | 69.1% | — | 0.92 | 1.0 | minutes/TOI | Observed 18.0 minutes versus prior-only mean 22.6. |

## best20

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
