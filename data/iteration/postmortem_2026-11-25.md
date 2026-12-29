# Miss post-mortem — 2026-11-25 PT

Counterfactual walk-forward fit using only slates before 2026-11-25; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 56, "results": {"loss": 11, "win": 45}, "miss_causes": {"minutes/TOI": 5, "noise": 3, "injury/lineup": 1, "model bias": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Anfernee Simons / PROP:player_points_rebounds_assists / over 12.5 | 81.4% | 68.3% | — | -109.0 | 8.0 | minutes/TOI | Observed 15.0 minutes versus prior-only mean 23.4. |
| Tyrese Proctor / PROP:player_points_rebounds_assists / over 11.5 | 82.2% | 68.9% | — | -120.0 | 6.0 | minutes/TOI | Observed 16.0 minutes versus prior-only mean 26.3. |
| Jaden McDaniels / PROP:player_rebounds / under 8.5 | 80.4% | 81.3% | 82.1% | 108.0 | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Isaiah Hartenstein / PROP:player_rebounds / under 15.5 | 88.1% | 87.5% | 88.2% | -132.0 | 16.0 | injury/lineup | Observed 31.0 minutes versus prior-only mean 26.8; teammates out: aday mara. |
| Konata Mumpfield / PROP:player_receptions / under 3.5 | 82.8% | 58.1% | 59.0% | -152.0 | 4.0 | model bias | Model exceeds captured books by 23.8 points; association, not a causal diagnosis. |
| Brandon Miller / PROP:player_points_rebounds_assists / under 30.5 | 82.7% | 60.8% | 54.5% | 100.0 | 39.0 | model bias | Model exceeds captured books by 28.3 points; association, not a causal diagnosis. |
| Day'Ron Sharpe / PROP:player_rebounds / under 12.5 | 89.7% | 87.3% | 87.5% | -125.0 | 14.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 24.3. |
| Michael Porter Jr. / PROP:player_rebounds / under 8.5 | 80.2% | 73.9% | 72.7% | 108.0 | 11.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Kevin Durant / PROP:player_rebounds / under 8.5 | 86.9% | 87.6% | 88.5% | 108.0 | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Amen Thompson / PROP:player_rebounds / under 9.5 | 83.5% | 82.5% | 82.9% | -112.0 | 10.0 | minutes/TOI | Observed 36.0 minutes versus prior-only mean 30.7. |
| Anfernee Simons / PROP:player_points_rebounds_assists / over 11.5 | 85.0% | 71.2% | — | 100.0 | 8.0 | minutes/TOI | Observed 15.0 minutes versus prior-only mean 23.4. |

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

## real:kalshi_combo:kalshi_nov25_T1_20261125:normalized

{"n": 29, "results": {"win": 23, "loss": 4, "null": 2}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brock Nelson / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Blake Corum / PROP:player_rush_yds / under 89.5 | — | — | — | 0.83 | 184.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Joel Farabee / PROP:player_points / under 1.5 | — | — | — | 0.83 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Devon Toews / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov25_T2_20261125:normalized

{"n": 30, "results": {"win": 24, "loss": 4, "null": 2}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brock Nelson / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Blake Corum / PROP:player_rush_yds / under 89.5 | — | — | — | 0.83 | 184.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Joel Farabee / PROP:player_points / under 1.5 | — | — | — | 0.83 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Devon Toews / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov25_T3_20261125:normalized

{"n": 30, "results": {"win": 24, "loss": 4, "null": 2}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brock Nelson / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Blake Corum / PROP:player_rush_yds / under 89.5 | — | — | — | 0.83 | 184.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Joel Farabee / PROP:player_points / under 1.5 | — | — | — | 0.83 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Devon Toews / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov25_T4_20261125:normalized

{"n": 39, "results": {"win": 32, "loss": 5, "null": 2}, "miss_causes": {"noise": 5}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brock Nelson / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Blake Corum / PROP:player_rush_yds / under 89.5 | — | — | — | 0.83 | 184.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Joel Farabee / PROP:player_points / under 1.5 | — | — | — | 0.83 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Devon Toews / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jake Sanderson / PROP:player_points / under 1.5 | — | — | — | 0.88 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
