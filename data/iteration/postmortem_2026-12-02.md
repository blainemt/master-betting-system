# Miss post-mortem — 2026-12-02 PT

Counterfactual walk-forward fit using only slates before 2026-12-02; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 67, "results": {"win": 46, "null": 5, "loss": 16}, "miss_causes": {"injury/lineup": 5, "minutes/TOI": 3, "market qualification": 1, "noise": 7}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Allen Graves / PROP:player_rebounds / under 6.5 | 82.0% | 69.3% | 67.2% | 109.0 | 8.0 | injury/lineup | Observed 37.0 minutes versus prior-only mean 30.0; teammates out: scottie barnes. |
| Daniel Gafford / PROP:player_rebounds / under 7.5 | 80.7% | 72.9% | 71.9% | -112.0 | 8.0 | minutes/TOI | Observed 33.0 minutes versus prior-only mean 24.8. |
| Kel'el Ware / PROP:player_rebounds / under 11.5 | 84.6% | 68.8% | 66.0% | -115.0 | 13.0 | minutes/TOI | Observed 30.0 minutes versus prior-only mean 23.8. |
| Mason McTavish / PROP:player_shots_on_goal / under 2.5 | 80.3% | 61.9% | 59.6% | -152.0 | 3.0 | market qualification | Model exceeds captured books by 20.7 points; association, not a causal diagnosis. |
| Jaden McDaniels / PROP:player_rebounds / under 8.5 | 80.4% | 83.3% | 84.2% | 108.0 | 12.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jonathan Kuminga / PROP:player_rebounds / under 8.5 | 85.2% | 81.2% | 81.1% | -107.0 | 9.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Adem Bona / PROP:player_rebounds / under 7.5 | 86.5% | 69.9% | 66.9% | None | 15.0 | injury/lineup | Observed 27.0 minutes versus prior-only mean 13.8; teammates out: dominick barlow. |
| Anthony Black / PROP:player_rebounds / under 7.5 | 90.1% | 93.1% | 94.0% | -112.0 | 8.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Christian Anderson / PROP:player_rebounds / under 3.5 | 81.2% | 74.1% | — | None | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jamal Shead / PROP:player_points_rebounds_assists / under 22.5 | 85.0% | 77.0% | — | 103.0 | 33.0 | injury/lineup | Observed 37.0 minutes versus prior-only mean 20.3; teammates out: scottie barnes. |
| Jamal Shead / PROP:player_points / under 13.5 | 86.5% | 61.1% | 56.0% | -104.0 | 23.0 | injury/lineup | Observed 37.0 minutes versus prior-only mean 20.3; teammates out: scottie barnes. |
| Kyle Kuzma / PROP:player_rebounds / under 7.5 | 82.4% | 86.5% | 87.5% | -132.0 | 8.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Allen Graves / PROP:player_rebounds / under 7.5 | 88.7% | 79.3% | 78.0% | -105.0 | 8.0 | injury/lineup | Observed 37.0 minutes versus prior-only mean 30.0; teammates out: scottie barnes. |
| OG Anunoby / PROP:player_rebounds / under 8.5 | 86.0% | 81.4% | 81.2% | -143.0 | 12.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jaden McDaniels / PROP:player_rebounds / under 9.5 | 86.8% | 87.2% | 87.9% | -141.0 | 12.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Keaton Wagler / PROP:player_points / under 24.5 | 98.4% | 92.7% | — | None | 29.0 | minutes/TOI | Observed 29.0 minutes versus prior-only mean 17.4. |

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
