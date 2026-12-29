# Miss post-mortem — 2026-11-26 PT

Counterfactual walk-forward fit using only slates before 2026-11-26; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 1, "results": {"win": 1}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|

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

## real:kalshi_combo:kalshi_nov26_T1_20261126:normalized

{"n": 4, "results": {"win": 1, "loss": 3}, "miss_causes": {"noise": 3}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| DJ Moore / PROP:player_reception_yds / over 19.5 | — | — | — | 0.82 | 15.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Xavier Worthy / PROP:player_reception_yds / over 9.5 | — | — | — | 0.72 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Keon Coleman / PROP:player_reception_yds / over 9.5 | — | — | — | 0.72 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
