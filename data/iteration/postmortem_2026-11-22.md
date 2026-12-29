# Miss post-mortem — 2026-11-22 PT

Counterfactual walk-forward fit using only slates before 2026-11-22; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 114, "results": {"win": 74, "loss": 35, "null": 5}, "miss_causes": {"model bias": 25, "noise": 2, "injury/lineup": 2, "minutes/TOI": 6}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| T.J. Hockenson / PROP:player_receptions / under 5.5 | 95.0% | 64.8% | 60.3% | -118.0 | 6.0 | model bias | Model exceeds captured books by 34.8 points; association, not a causal diagnosis. |
| Evan Engram / PROP:player_receptions / under 2.5 | 92.8% | 63.3% | 56.8% | 104.0 | 6.0 | model bias | Model exceeds captured books by 36.0 points; association, not a causal diagnosis. |
| Ladd McConkey / PROP:player_receptions / under 3.5 | 95.3% | 68.0% | — | 115.0 | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Rome Odunze / PROP:player_receptions / under 3.5 | 86.8% | 59.8% | 60.7% | -120.0 | 4.0 | model bias | Model exceeds captured books by 26.0 points; association, not a causal diagnosis. |
| Jalen Coker / PROP:player_receptions / under 3.5 | 84.1% | 59.7% | 50.4% | 102.0 | 4.0 | model bias | Model exceeds captured books by 33.6 points; association, not a causal diagnosis. |
| Cam Ward / PROP:player_pass_yds / under 240.5 | 82.5% | 59.1% | 51.0% | 100.0 | 248.0 | model bias | Model exceeds captured books by 31.5 points; association, not a causal diagnosis. |
| Derrick Henry / PROP:player_rush_yds / under 68.5 | 84.5% | 59.3% | 56.0% | -120.0 | 94.0 | model bias | Model exceeds captured books by 28.5 points; association, not a causal diagnosis. |
| Darren Waller / PROP:player_receptions / under 2.5 | 81.9% | 58.9% | 51.0% | -104.0 | 3.0 | model bias | Model exceeds captured books by 30.9 points; association, not a causal diagnosis. |
| Chimere Dike / PROP:player_receptions / under 2.5 | 83.8% | 59.2% | 54.7% | -120.0 | 6.0 | model bias | Model exceeds captured books by 29.1 points; association, not a causal diagnosis. |
| Germie Bernard / PROP:player_receptions / under 3.5 | 83.2% | 59.0% | 54.6% | -120.0 | 6.0 | model bias | Model exceeds captured books by 28.6 points; association, not a causal diagnosis. |
| Noah Gray / PROP:player_receptions / under 1.5 | 82.6% | 59.1% | 51.8% | -109.0 | 3.0 | model bias | Model exceeds captured books by 30.7 points; association, not a causal diagnosis. |
| Darnell Washington / PROP:player_receptions / under 2.5 | 88.0% | 59.1% | 72.0% | -250.0 | 3.0 | model bias | Model exceeds captured books by 16.0 points; association, not a causal diagnosis. |
| CeeDee Lamb / PROP:player_receptions / under 7.5 | 93.7% | 64.4% | 52.5% | -133.0 | 11.0 | model bias | Model exceeds captured books by 41.2 points; association, not a causal diagnosis. |
| George Pickens / PROP:player_receptions / under 5.5 | 80.0% | 58.1% | 53.5% | -135.0 | 7.0 | model bias | Model exceeds captured books by 26.5 points; association, not a causal diagnosis. |
| Noah Fant / PROP:player_receptions / under 1.5 | 80.2% | 56.7% | 68.1% | None | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Kenyon Sadiq / PROP:player_receptions / under 2.5 | 86.4% | 60.0% | 56.7% | None | 3.0 | model bias | Model exceeds captured books by 29.7 points; association, not a causal diagnosis. |
| Dyson Daniels / PROP:player_rebounds / under 12.5 | 85.7% | 92.8% | 93.5% | 112.0 | 14.0 | injury/lineup | Observed 39.0 minutes versus prior-only mean 33.8; teammates out: jock landale. |
| Luguentz Dort / PROP:player_rebounds / under 5.5 | 82.5% | 75.6% | — | None | 7.0 | injury/lineup | Observed 31.0 minutes versus prior-only mean 23.0; teammates out: jock landale. |
| Jakobi Meyers / PROP:player_receptions / under 3.5 | 89.6% | 61.2% | 59.4% | -120.0 | 4.0 | model bias | Model exceeds captured books by 30.3 points; association, not a causal diagnosis. |
| Jonah Coleman / PROP:player_rush_yds / under 71.5 | 88.5% | 61.5% | 50.2% | 100.0 | 111.0 | model bias | Model exceeds captured books by 38.3 points; association, not a causal diagnosis. |
| Parker Washington / PROP:player_receptions / under 4.5 | 83.1% | 59.0% | 54.2% | -120.0 | 8.0 | model bias | Model exceeds captured books by 28.9 points; association, not a causal diagnosis. |
| Dak Prescott / PROP:player_pass_yds / under 286.5 | 81.5% | 58.6% | 52.5% | 102.0 | 325.0 | model bias | Model exceeds captured books by 29.0 points; association, not a causal diagnosis. |
| Zay Flowers / PROP:player_receptions / under 6.5 | 96.1% | 66.3% | 56.0% | -120.0 | 8.0 | model bias | Model exceeds captured books by 40.1 points; association, not a causal diagnosis. |
| Emmett Johnson / PROP:player_rush_yds / under 87.5 | 95.5% | 66.2% | 50.2% | 100.0 | 105.0 | model bias | Model exceeds captured books by 45.3 points; association, not a causal diagnosis. |
| Dak Prescott / PROP:player_pass_yds / under 285.5 | 81.5% | 58.7% | 51.5% | 100.0 | 325.0 | model bias | Model exceeds captured books by 30.0 points; association, not a causal diagnosis. |
| Trey McBride / PROP:player_receptions / under 6.5 | 89.0% | 61.2% | 56.6% | None | 9.0 | model bias | Model exceeds captured books by 32.4 points; association, not a causal diagnosis. |
| Bobby Portis / PROP:player_rebounds / under 7.5 | 84.2% | 76.8% | — | None | 8.0 | minutes/TOI | Observed 21.0 minutes versus prior-only mean 18.0. |
| Bam Adebayo / PROP:player_rebounds / under 12.5 | 91.1% | 84.0% | 82.1% | -127.0 | 15.0 | minutes/TOI | Observed 37.0 minutes versus prior-only mean 31.4. |
| Zaccharie Risacher / PROP:player_points / under 14.5 | 88.5% | 80.2% | — | None | 15.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 22.6. |
| Zaccharie Risacher / PROP:player_rebounds / under 7.5 | 90.2% | 81.8% | — | None | 8.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 22.6. |
| Josh Hart / PROP:player_rebounds / under 8.5 | 86.5% | 59.6% | 52.6% | 100.0 | 11.0 | minutes/TOI | Observed 39.0 minutes versus prior-only mean 28.2. |
| Omarion Hampton / PROP:player_rush_yds / under 64.5 | 80.5% | 58.5% | 51.1% | -101.0 | 89.0 | model bias | Model exceeds captured books by 29.4 points; association, not a causal diagnosis. |
| Myles Price / PROP:player_receptions / under 1.5 | 84.7% | 58.4% | 66.8% | None | 2.0 | model bias | Model exceeds captured books by 17.9 points; association, not a causal diagnosis. |
| Jauan Jennings / PROP:player_receptions / under 2.5 | 96.9% | 67.4% | 55.8% | None | 3.0 | model bias | Model exceeds captured books by 41.2 points; association, not a causal diagnosis. |
| Neemias Queta / PROP:player_assists / under 3.5 | 81.8% | 75.1% | — | None | 4.0 | minutes/TOI | Observed 30.0 minutes versus prior-only mean 25.0. |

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

## real:kalshi_combo:kalshi_nov22_T1_20261122:normalized

{"n": 21, "results": {"win": 20, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Kyle Monangai / PROP:player_rush_yds / over 19.5 | — | — | — | 0.86 | 18.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov22_T2_20261122:normalized

{"n": 22, "results": {"win": 22}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|

## real:kalshi_combo:kalshi_nov22_T3_20261122:normalized

{"n": 22, "results": {"win": 20, "null": 2}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
