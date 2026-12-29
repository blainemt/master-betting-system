# Miss post-mortem — 2026-11-05 PT

Counterfactual walk-forward fit using only slates before 2026-11-05; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 29, "results": {"loss": 7, "win": 22}, "miss_causes": {"market qualification": 3, "noise": 3, "model bias": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Jack Eichel / PROP:player_shots_on_goal / under 2.5 | 81.7% | 49.9% | 51.1% | -102.0 | 5.0 | market qualification | Model exceeds captured books by 30.6 points; association, not a causal diagnosis. |
| Nick Suzuki / PROP:player_shots_on_goal / under 2.5 | 87.3% | 70.1% | — | -143.0 | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Evan Bouchard / PROP:player_points / under 1.5 | 82.1% | 60.3% | 63.1% | -192.0 | 2.0 | market qualification | Model exceeds captured books by 19.0 points; association, not a causal diagnosis. |
| Thomas Harley / PROP:player_shots_on_goal / under 2.5 | 81.1% | 67.1% | — | None | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Colton Parayko / PROP:player_shots_on_goal / under 2.5 | 86.5% | 57.6% | 61.2% | None | 3.0 | market qualification | Model exceeds captured books by 25.4 points; association, not a causal diagnosis. |
| Jakobi Meyers / PROP:player_receptions / under 3.5 | 81.7% | 52.7% | 57.1% | None | 4.0 | model bias | Model exceeds captured books by 24.7 points; association, not a causal diagnosis. |
| Andrew Wiggins / PROP:player_assists / under 3.5 | 86.7% | 77.9% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## confident_frozen_v1_80plus

{"n": 20, "results": {"win": 18, "loss": 2}, "miss_causes": {"noise": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Dillon Brooks / PROP:player_rebounds / over 1.5 | 89.1% | 73.7% | — | 0.89 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Devin Booker / PROP:player_rebounds / over 1.5 | 82.7% | 68.3% | — | 0.91 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## best20

{"n": 20, "results": {"loss": 8, "win": 12}, "miss_causes": {"market qualification": 1, "noise": 7}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Leon Draisaitl / PROP:player_shots_on_goal / under 3.5 | 79.8% | 55.2% | 56.8% | -115.0 | None | market qualification | Model exceeds captured books by 23.0 points; association, not a causal diagnosis. |
| Jack Hughes / PROP:player_points / under 1.5 | 75.7% | 61.6% | 63.4% | -159.0 | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Luke Evangelista / PROP:player_shots_on_goal / under 2.5 | 69.3% | 62.2% | 63.1% | -167.0 | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| David Pastrnak / PROP:player_points / under 1.5 | 71.9% | 64.7% | 66.3% | -204.0 | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Alex DeBrincat / PROP:player_shots_on_goal / under 3.5 | 67.9% | 59.7% | 60.0% | -135.0 | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Mason McTavish / PROP:player_shots_on_goal / under 2.5 | 75.7% | 59.6% | 61.1% | -130.0 | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Nick Schmaltz / PROP:player_shots_on_goal / under 2.5 | 66.7% | 59.5% | 59.6% | -137.0 | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Erik Karlsson / PROP:player_points / over 0.5 | 49.7% | 59.7% | 60.8% | -128.0 | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
