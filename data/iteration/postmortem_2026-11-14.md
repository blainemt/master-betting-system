# Miss post-mortem — 2026-11-14 PT

Counterfactual walk-forward fit using only slates before 2026-11-14; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 54, "results": {"win": 34, "void": 1, "null": 3, "loss": 16}, "miss_causes": {"minutes/TOI": 1, "noise": 2, "injury/lineup": 13}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Isaac Okoro / PROP:player_assists / under 3.5 | 93.2% | 85.1% | — | None | 4.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 21.4. |
| Rudy Gobert / PROP:player_assists / under 3.5 | 90.8% | 82.6% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jaylon Tyson / PROP:player_points / under 14.5 | 82.1% | 74.9% | 72.2% | 0.64 | 18.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 23.0; teammates out: jarrett allen, peyton watson. |
| Cedric Coward / PROP:player_rebounds / under 10.5 | 87.7% | 86.3% | 85.9% | -132.0 | 12.0 | injury/lineup | Observed 33.0 minutes versus prior-only mean 28.5; teammates out: zach edey. |
| Matas Buzelis / PROP:player_rebounds / under 7.5 | 81.7% | 80.0% | 79.1% | -114.0 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Meleek Thomas / PROP:player_points / under 19.5 | 87.7% | 91.4% | 92.3% | 0.78 | 20.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 22.4; teammates out: jarrett allen, peyton watson. |
| Cam Spencer / PROP:player_points_rebounds_assists / under 24.5 | 85.9% | 60.5% | 51.1% | -101.0 | 26.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 20.5; teammates out: zach edey. |
| Jaylon Tyson / PROP:player_assists / under 3.5 | 80.7% | 81.8% | 81.6% | -120.0 | 4.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 23.0; teammates out: jarrett allen, peyton watson. |
| Thomas Bryant / PROP:player_rebounds / under 6.5 | 84.7% | 77.7% | — | 127.0 | 11.0 | injury/lineup | Observed 27.0 minutes versus prior-only mean 15.6; teammates out: jarrett allen, peyton watson. |
| Jaylon Tyson / PROP:player_threes / under 2.5 | 80.7% | 74.8% | 72.5% | -128.0 | 3.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 23.0; teammates out: jarrett allen, peyton watson. |
| Mario Hezonja / PROP:player_points_rebounds_assists / under 24.5 | 89.9% | 81.8% | — | 105.0 | 33.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 18.3; teammates out: jarrett allen, peyton watson. |
| Thomas Bryant / PROP:player_points_rebounds_assists / under 23.5 | 95.9% | 88.4% | — | -103.0 | 33.0 | injury/lineup | Observed 27.0 minutes versus prior-only mean 15.6; teammates out: jarrett allen, peyton watson. |
| Thomas Bryant / PROP:player_points / under 14.5 | 89.7% | 61.2% | 50.1% | 102.0 | 19.0 | injury/lineup | Observed 27.0 minutes versus prior-only mean 15.6; teammates out: jarrett allen, peyton watson. |
| Jaylon Tyson / PROP:player_points / under 16.5 | 88.4% | 61.1% | 50.7% | -120.0 | 18.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 23.0; teammates out: jarrett allen, peyton watson. |
| Meleek Thomas / PROP:player_points / under 18.5 | 85.0% | 89.2% | 90.1% | 109.0 | 20.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 22.4; teammates out: jarrett allen, peyton watson. |
| Meleek Thomas / PROP:player_points / under 17.5 | 81.9% | 86.6% | 87.4% | -120.0 | 20.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 22.4; teammates out: jarrett allen, peyton watson. |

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
