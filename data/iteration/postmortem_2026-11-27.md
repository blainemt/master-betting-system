# Miss post-mortem — 2026-11-27 PT

Counterfactual walk-forward fit using only slates before 2026-11-27; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 47, "results": {"win": 39, "loss": 8}, "miss_causes": {"model bias": 2, "noise": 1, "minutes/TOI": 5}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Germie Bernard / PROP:player_receptions / over 2.5 | 80.6% | 63.9% | 58.4% | None | 1.0 | model bias | Model exceeds captured books by 22.2 points; association, not a causal diagnosis. |
| Giannis Antetokounmpo / PROP:player_rebounds / under 17.5 | 88.1% | 88.1% | 88.9% | -112.0 | 23.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jaime Jaquez Jr. / PROP:player_rebounds / under 7.5 | 86.7% | 87.2% | 88.1% | -130.0 | 11.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 27.0. |
| Neemias Queta / PROP:player_rebounds / under 10.5 | 80.8% | 76.3% | 75.7% | -130.0 | 22.0 | minutes/TOI | Observed 33.0 minutes versus prior-only mean 25.7. |
| Isaiah Joe / PROP:player_points_rebounds_assists / under 22.5 | 90.8% | 63.4% | 54.5% | -104.0 | 26.0 | minutes/TOI | Observed 27.0 minutes versus prior-only mean 22.5. |
| Ayo Dosunmu / PROP:player_assists / under 5.5 | 81.8% | 69.1% | 66.1% | -133.0 | 8.0 | model bias | Model exceeds captured books by 15.7 points; association, not a causal diagnosis. |
| Quentin Grimes / PROP:player_points_rebounds_assists / over 15.5 | 84.4% | 51.3% | 50.0% | 100.0 | 10.0 | minutes/TOI | Observed 26.0 minutes versus prior-only mean 35.8. |
| Bones Hyland / PROP:player_points_rebounds_assists / under 19.5 | 80.5% | 60.0% | 54.5% | 100.0 | 24.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 17.2. |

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

## real:kalshi_combo:kalshi_nov27_T250_20261127:normalized

{"n": 30, "results": {"loss": 6, "win": 23, "void, check venue rule": 1}, "miss_causes": {"noise": 6}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Evan Engram / PROP:player_reception_yds / over 9.5 | — | — | — | 0.76 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Mikael Granlund / PROP:player_points / under 1.5 | — | — | — | 0.77 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Gabriel Vilardi / PROP:player_points / under 1.5 | — | — | — | 0.81 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Rasmus Dahlin / PROP:player_points / under 1.5 | — | — | — | 0.76 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Evgeni Malkin / PROP:player_points / under 1.5 | — | — | — | 0.78 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Matty Beniers / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov27_T100_20261127:normalized

{"n": 24, "results": {"win": 18, "void, check venue rule": 1, "loss": 5}, "miss_causes": {"noise": 5}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Mikael Granlund / PROP:player_points / under 1.5 | — | — | — | 0.77 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Gabriel Vilardi / PROP:player_points / under 1.5 | — | — | — | 0.8 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Rasmus Dahlin / PROP:player_points / under 1.5 | — | — | — | 0.76 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Evgeni Malkin / PROP:player_points / under 1.5 | — | — | — | 0.77 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Matty Beniers / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov27_T400_20261127:normalized

{"n": 68, "results": {"win": 58, "void, check venue rule": 1, "loss": 9}, "miss_causes": {"noise": 9}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Matty Beniers / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Rasmus Dahlin / PROP:player_points / under 1.5 | — | — | — | 0.77 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Evgeni Malkin / PROP:player_points / under 1.5 | — | — | — | 0.78 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Gabriel Vilardi / PROP:player_points / under 1.5 | — | — | — | 0.8 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Mikael Granlund / PROP:player_points / under 1.5 | — | — | — | 0.77 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Evan Engram / PROP:player_reception_yds / over 9.5 | — | — | — | 0.75 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Artturi Lehkonen / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tyson Foerster / PROP:player_points / under 1.5 | — | — | — | 0.85 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Oliver Moore / PROP:player_points / under 1.5 | — | — | — | 0.93 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov27_T800_20261127:normalized

{"n": 96, "results": {"win": 83, "void, check venue rule": 2, "loss": 11}, "miss_causes": {"noise": 11}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Matty Beniers / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Rasmus Dahlin / PROP:player_points / under 1.5 | — | — | — | 0.77 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Evgeni Malkin / PROP:player_points / under 1.5 | — | — | — | 0.78 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Gabriel Vilardi / PROP:player_points / under 1.5 | — | — | — | 0.8 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Mikael Granlund / PROP:player_points / under 1.5 | — | — | — | 0.77 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Artturi Lehkonen / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tyson Foerster / PROP:player_points / under 1.5 | — | — | — | 0.87 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Cole Hutson / PROP:player_points / under 1.5 | — | — | — | 0.88 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Blake Coleman / PROP:player_points / under 1.5 | — | — | — | 0.92 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Oliver Moore / PROP:player_points / under 1.5 | — | — | — | 0.94 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Evan Engram / PROP:player_reception_yds / over 9.5 | — | — | — | 0.75 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
