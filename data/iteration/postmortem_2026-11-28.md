# Miss post-mortem — 2026-11-28 PT

Counterfactual walk-forward fit using only slates before 2026-11-28; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 63, "results": {"win": 38, "loss": 18, "null": 6, "void": 1}, "miss_causes": {"noise": 7, "minutes/TOI": 11}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Wendell Carter Jr. / PROP:player_assists / under 3.5 | 88.6% | 80.7% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Bilal Coulibaly / PROP:player_points / under 14.5 | 89.9% | 81.8% | — | None | 15.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jalen Suggs / PROP:player_rebounds / under 7.5 | 90.8% | 82.7% | — | None | 8.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jalen Suggs / PROP:player_assists / under 5.5 | 82.8% | 75.9% | — | None | 11.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Day'Ron Sharpe / PROP:player_rebounds / under 11.5 | 84.3% | 85.8% | 86.5% | -125.0 | 12.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 24.6. |
| Tre Jones / PROP:player_assists / under 7.5 | 81.0% | 85.4% | 86.6% | 0.79 | 8.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 21.1. |
| Tre Jones / PROP:player_points_rebounds_assists / under 23.5 | 86.6% | 74.8% | 72.0% | 100.0 | 29.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 21.1. |
| Marcus Smart / PROP:player_assists / under 5.5 | 94.6% | 87.0% | — | None | 6.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Ryan Rollins / PROP:player_points_rebounds_assists / under 29.5 | 91.1% | 88.1% | 87.9% | 100.0 | 38.0 | minutes/TOI | Observed 38.0 minutes versus prior-only mean 24.6. |
| Ryan Rollins / PROP:player_points / under 16.5 | 89.6% | 83.2% | 82.1% | 109.0 | 28.0 | minutes/TOI | Observed 38.0 minutes versus prior-only mean 24.6. |
| Ryan Rollins / PROP:player_points_rebounds_assists / under 27.5 | 87.8% | 83.9% | 83.5% | 100.0 | 38.0 | minutes/TOI | Observed 38.0 minutes versus prior-only mean 24.6. |
| Kel'el Ware / PROP:player_threes / under 1.5 | 86.6% | 68.0% | 62.8% | -135.0 | 2.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 21.2. |
| Kel'el Ware / PROP:player_points / under 14.5 | 83.4% | 62.1% | 56.3% | -120.0 | 30.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 21.2. |
| Tari Eason / PROP:player_assists / under 3.5 | 90.7% | 82.6% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Reed Sheppard / PROP:player_assists / under 5.5 | 95.5% | 88.1% | — | None | 6.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tre Jones / PROP:player_points_rebounds_assists / under 26.5 | 92.0% | 71.9% | 65.6% | 100.0 | 29.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 21.1. |
| Ryan Rollins / PROP:player_assists / under 5.5 | 86.4% | 59.7% | 52.0% | 120.0 | 6.0 | minutes/TOI | Observed 38.0 minutes versus prior-only mean 24.6. |
| Ryan Rollins / PROP:player_points / under 15.5 | 86.9% | 58.4% | 50.0% | 100.0 | 28.0 | minutes/TOI | Observed 38.0 minutes versus prior-only mean 24.6. |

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

## real:kalshi_combo:kalshi_nov28_NHL_pts_NO_33leg_A_20261128:normalized

{"n": 33, "results": {"null": 3, "win": 28, "loss": 2}, "miss_causes": {"noise": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Logan Cooley / PROP:player_points / under 1.5 | — | — | — | 0.78 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Alex Laferriere / PROP:player_points / under 1.5 | — | — | — | 0.79 | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov28_NHL_pts_NO_42leg_C3_20261128:normalized

{"n": 42, "results": {"null": 4, "win": 34, "void, check venue rule": 1, "loss": 3}, "miss_causes": {"noise": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| T.J. Hughes / PROP:player_points / under 1.5 | — | — | — | 0.82 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jason Robertson / PROP:player_points / under 2.5 | — | — | — | 0.89 | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Darren Raddysh / PROP:player_points / under 1.5 | — | — | — | 0.85 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov28_NHL_pts_NO_32leg_E_20261128:normalized

{"n": 32, "results": {"null": 3, "void, check venue rule": 1, "win": 25, "loss": 3}, "miss_causes": {"noise": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Mikael Granlund / PROP:player_points / under 1.5 | — | — | — | 0.78 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Miro Heiskanen / PROP:player_points / under 1.5 | — | — | — | 0.82 | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Darren Raddysh / PROP:player_points / under 1.5 | — | — | — | 0.85 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov28_NHL_pts_NO_25leg_T2_20261128:normalized

{"n": 25, "results": {"win": 21, "null": 2, "loss": 1, "void, check venue rule": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Artturi Lehkonen / PROP:player_points / under 1.5 | — | — | — | 0.74 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
