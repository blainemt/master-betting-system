# Miss post-mortem — 2026-11-21 PT

Counterfactual walk-forward fit using only slates before 2026-11-21; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 40, "results": {"win": 34, "loss": 6}, "miss_causes": {"noise": 2, "injury/lineup": 3, "minutes/TOI": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Joel Embiid / PROP:player_rebounds / under 12.5 | 86.4% | 87.2% | 86.7% | -108.0 | 17.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Domantas Sabonis / PROP:player_rebounds / under 16.5 | 89.3% | 89.5% | 89.0% | -108.0 | 17.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Donovan Clingan / PROP:player_threes / under 1.5 | 84.9% | 74.3% | 71.1% | None | 3.0 | injury/lineup | Observed 31.0 minutes versus prior-only mean 26.3; teammates out: ja morant. |
| Andre Drummond / PROP:player_rebounds / under 12.5 | 93.8% | 60.4% | 50.6% | 107.0 | 13.0 | minutes/TOI | Observed 23.0 minutes versus prior-only mean 12.8. |
| Sam Hauser / PROP:player_points_rebounds_assists / under 17.5 | 81.9% | 75.3% | — | -108.0 | 22.0 | injury/lineup | Observed 31.0 minutes versus prior-only mean 20.1; teammates out: derrick white. |
| Payton Pritchard / PROP:player_assists / under 6.5 | 87.6% | 61.3% | 54.4% | -120.0 | 8.0 | injury/lineup | Observed 34.0 minutes versus prior-only mean 26.9; teammates out: derrick white. |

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

## real:kalshi_combo:kalshi_nov21_T3_20261121:normalized

{"n": 28, "results": {"win": 24, "loss": 4}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Adam Fantilli / PROP:player_points / under 1.5 | — | — | — | 0.8 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Matthew Knies / PROP:player_points / under 1.5 | — | — | — | 0.81 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Kaapo Kakko / PROP:player_points / under 1.5 | — | — | — | 0.89 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tomas Hertl / PROP:player_points / under 1.5 | — | — | — | 0.85 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov21_T9_20261121:normalized

{"n": 25, "results": {"win": 21, "loss": 4}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brock Boeser / PROP:player_points / under 1.5 | — | — | — | 0.82 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Kaapo Kakko / PROP:player_points / under 1.5 | — | — | — | 0.9 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Dmitry Orlov / PROP:player_points / under 1.5 | — | — | — | 0.9 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Ivar Stenberg / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_nov21_T10_20261121:normalized

{"n": 25, "results": {"win": 20, "loss": 5}, "miss_causes": {"noise": 5}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Domantas Sabonis / PROP:player_rebounds / under 15.5 | — | — | — | 0.84 | 17.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Brock Boeser / PROP:player_points / under 1.5 | — | — | — | 0.82 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Kaapo Kakko / PROP:player_points / under 1.5 | — | — | — | 0.9 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Dmitry Orlov / PROP:player_points / under 1.5 | — | — | — | 0.9 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Ivar Stenberg / PROP:player_points / under 1.5 | — | — | — | 0.84 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
