# Miss post-mortem — 2026-10-28 PT

Counterfactual walk-forward fit using only slates before Oct 28; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Cohorts overlap. Root causes are evidence-based hypotheses. Kalshi asks are separate from sportsbook probabilities; absent models are not reconstructed. Cached prior audit supplies the 16-leg Dabble slip; payout remains unverified.

Systematic fixes: reject Kalshi records in Dabble importer; normalize newer Kalshi schemas by ticker/date/team pair; retain original malformed rows and mark their ticket settlement superseded; exclude market-blended probabilities from model-only reliability. Prior NBA history/market qualification fixes were already implemented; no distribution change justified by these misses.

## confident_pregame_80plus

{"n": 95, "results": {"null": 32, "win": 52, "loss": 11}, "miss_causes": {"minutes/TOI": 4, "market qualification": 4, "noise": 2, "model bias": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Jordan Poole / PROP:player_points_rebounds_assists / over 11.5 | 83.9% | 58.8% | — | 101.0 | 3.0 | minutes/TOI | Observed 7.0 minutes versus prior-only mean 19.7. |
| Bobby McMann / PROP:player_shots_on_goal / under 3.5 | 87.5% | 86.2% | 71.2% | -147.0 | 4.0 | market qualification | Model exceeds captured books by 16.3 points; association, not a causal diagnosis. |
| Larry Nance Jr. / PROP:player_rebounds / under 4.5 | 80.1% | 67.7% | — | -122.0 | 5.0 | minutes/TOI | Observed 23.0 minutes versus prior-only mean 14.2. |
| Evan Bouchard / PROP:player_shots_on_goal / under 3.5 | 84.5% | 81.9% | 61.6% | -133.0 | 4.0 | market qualification | Model exceeds captured books by 22.9 points; association, not a causal diagnosis. |
| Ryan Strome / PROP:player_shots_on_goal / under 2.5 | 88.0% | 86.2% | — | None | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Cooper Flagg / PROP:player_points_rebounds_assists / under 37.5 | 87.8% | 64.1% | 51.1% | 108.0 | 39.0 | model bias | Model exceeds captured books by 36.7 points; association, not a causal diagnosis. |
| Ajay Mitchell / PROP:player_points / under 18.5 | 80.2% | 62.0% | 50.8% | -106.0 | 29.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 23.9. |
| Jake LaRavia / PROP:player_rebounds / under 7.5 | 91.7% | 73.3% | — | None | 10.0 | minutes/TOI | Observed 35.0 minutes versus prior-only mean 26.6. |
| Auston Matthews / PROP:player_shots_on_goal / under 3.5 | 80.7% | 76.7% | 51.8% | 116.0 | 4.0 | market qualification | Model exceeds captured books by 28.9 points; association, not a causal diagnosis. |
| Auston Matthews / PROP:player_points / under 1.5 | 84.6% | 82.3% | 63.0% | -185.0 | 3.0 | market qualification | Model exceeds captured books by 21.6 points; association, not a causal diagnosis. |
| Austin Reaves / PROP:player_assists / over 1.5 | 80.7% | 57.9% | — | 0.99 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## confident_frozen_v1_80plus

{"n": 67, "results": {"win": 61, "loss": 5, "null": 1}, "miss_causes": {"noise": 3, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Anthony Davis / PROP:player_rebounds / over 5.5 | 88.9% | 60.6% | — | 0.91 | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Christian Braun / PROP:player_rebounds / over 1.5 | 87.4% | 60.0% | — | 0.96 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Trey Murphy III / PROP:player_rebounds / over 1.5 | 86.4% | 59.6% | — | 0.96 | 1.0 | minutes/TOI | Observed 30.0 minutes versus prior-only mean 35.3. |
| Jamal Murray / PROP:player_rebounds / over 1.5 | 85.1% | 59.2% | — | 0.97 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tyler Herro / PROP:player_assists / over 1.5 | 80.2% | 57.7% | — | 0.95 | 0.0 | minutes/TOI | Observed 27.0 minutes versus prior-only mean 32.5. |

## less_board

{"n": 81, "results": {"win": 53, "loss": 28}, "miss_causes": {"noise": 22, "minutes/TOI": 4, "model bias": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Wendell Carter Jr. / PROP:player_assists / under 2.5 | 77.4% | 69.6% | 64.8% | -120.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tristan da Silva / PROP:player_threes / under 2.5 | 74.7% | 64.6% | 57.0% | -120.0 | 4.0 | minutes/TOI | Observed 31.0 minutes versus prior-only mean 25.2. |
| Ajay Mitchell / PROP:player_threes / under 1.5 | 74.4% | 68.5% | 63.8% | -164.0 | 2.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 23.9. |
| LeBron James / PROP:player_threes / under 1.5 | 73.5% | 69.0% | 64.8% | -192.0 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Cooper Flagg / PROP:player_assists / under 6.5 | 72.8% | 64.0% | 56.6% | -119.0 | 8.0 | model bias | Model exceeds captured books by 16.2 points; association, not a causal diagnosis. |
| LaMelo Ball / PROP:player_assists / under 7.5 | 72.2% | 62.7% | 54.6% | -120.0 | 8.0 | model bias | Model exceeds captured books by 17.6 points; association, not a causal diagnosis. |
| Karl-Anthony Towns / PROP:player_threes / under 1.5 | 70.0% | 63.8% | 57.0% | -135.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Cooper Flagg / PROP:player_threes / under 1.5 | 66.3% | 64.0% | 58.3% | -125.0 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Christian Braun / PROP:player_threes / under 1.5 | 65.5% | 66.6% | 62.8% | -137.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Desmond Bane / PROP:player_assists / under 3.5 | 64.9% | 61.7% | 54.8% | -118.0 | 4.0 | minutes/TOI | Observed 34.0 minutes versus prior-only mean 28.9. |
| Derrick Jones Jr. / PROP:player_threes / under 1.5 | 63.7% | 64.7% | 60.1% | -156.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| RJ Barrett / PROP:player_assists / under 3.5 | 62.4% | 62.7% | 57.1% | -120.0 | 6.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Immanuel Quickley / PROP:player_threes / under 2.5 | 61.7% | 60.4% | 53.4% | -120.0 | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jabari Smith Jr. / PROP:player_threes / under 2.5 | 60.8% | 67.1% | 64.8% | -147.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Andrew Nembhard / PROP:player_assists / under 8.5 | 60.4% | 62.6% | 57.4% | -118.0 | 14.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tyrese Maxey / PROP:player_threes / under 2.5 | 59.6% | 61.6% | 56.0% | -123.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Ja'Kobe Walter / PROP:player_threes / under 2.5 | 58.2% | 65.5% | 62.8% | -143.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Caleb Wilson / PROP:player_threes / under 1.5 | 58.1% | 61.1% | — | -127.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Sion James / PROP:player_assists / under 2.5 | 57.9% | 61.0% | — | 120.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Matisse Thybulle / PROP:player_threes / under 1.5 | 54.5% | 60.1% | — | -122.0 | 4.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 23.2. |
| Pelle Larsson / PROP:player_assists / under 3.5 | 53.7% | 59.9% | — | -108.0 | 8.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Keaton Wagler / PROP:player_threes / under 1.5 | 52.4% | 59.6% | — | 156.0 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Quenton Jackson / PROP:player_assists / under 3.5 | 50.3% | 59.0% | — | -122.0 | 6.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Ryan Rollins / PROP:player_assists / under 4.5 | 47.5% | 59.8% | 55.7% | -120.0 | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Aaron Gordon / PROP:player_assists / under 2.5 | 47.2% | 56.2% | 50.1% | None | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Yaxel Lendeborg / PROP:player_threes / under 1.5 | 46.6% | 56.8% | 51.1% | 117.0 | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jalen Brunson / PROP:player_assists / under 6.5 | 45.9% | 58.2% | 53.6% | -127.0 | 7.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| LeBron James / PROP:player_assists / under 6.5 | 45.6% | 56.6% | 51.1% | -120.0 | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## dabble_oct28_slip

{"n": 16, "results": {"loss": 6, "win": 10}, "miss_causes": {"minutes/TOI": 2, "market qualification": 4}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Ajay Mitchell / PROP:player_threes / under 1.5 | 74.4% | 69.5% | 65.4% | -130.0 | 2.0 | minutes/TOI | Observed 28.0 minutes versus prior-only mean 23.9. |
| Evan Bouchard / PROP:player_shots_on_goal / under 3.5 | 84.5% | 81.9% | 61.6% | -133.0 | 4.0 | market qualification | Model exceeds captured books by 22.9 points; association, not a causal diagnosis. |
| Matt Coronato / PROP:player_shots_on_goal / under 2.5 | 76.1% | 74.1% | 60.4% | -127.0 | 3.0 | market qualification | Model exceeds captured books by 15.7 points; association, not a causal diagnosis. |
| Nico Hischier / PROP:player_shots_on_goal / under 2.5 | 77.3% | 75.1% | 60.2% | -154.0 | 3.0 | market qualification | Model exceeds captured books by 17.1 points; association, not a causal diagnosis. |
| Kobe Sanders / PROP:player_rebounds / under 3.5 | 80.0% | 68.2% | 61.5% | -141.0 | 4.0 | minutes/TOI | Observed 27.0 minutes versus prior-only mean 17.4. |
| Auston Matthews / PROP:player_points / under 1.5 | 84.6% | 82.3% | 63.0% | -185.0 | 3.0 | market qualification | Model exceeds captured books by 21.6 points; association, not a causal diagnosis. |

## real:kalshi_combo:kalshi_longshot_833_20261028_173347:normalized

{"n": 2, "results": {"loss": 2}, "miss_causes": {"noise": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Leon Draisaitl / PROP:player_goals / over 2.5 | — | — | — | 0.04 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Auston Matthews / PROP:player_goals / over 2.5 | — | — | — | 0.03 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_longshot_833_20261028_173357:normalized

{"n": 2, "results": {"loss": 2}, "miss_causes": {"noise": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Leon Draisaitl / PROP:player_goals / over 2.5 | — | — | — | 0.04 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Auston Matthews / PROP:player_goals / over 2.5 | — | — | — | 0.03 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_soft_pg_20261028_180657:normalized

{"n": 42, "results": {"loss": 13, "win": 29}, "miss_causes": {"minutes/TOI": 2, "noise": 11}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brook Lopez / PROP:player_threes / over 0.5 | — | — | — | 0.73 | 0.0 | minutes/TOI | Observed 22.0 minutes versus prior-only mean 26.3. |
| Jake LaRavia / PROP:player_threes / over 0.5 | — | — | — | 0.7 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Quentin Grimes / PROP:player_threes / over 0.5 | — | — | — | 0.79 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Sandro Mamukelashvili / PROP:player_threes / over 0.5 | — | — | — | 0.77 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Julian Champagnie / PROP:player_assists / over 1.5 | — | — | — | 0.82 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Ace Bailey / PROP:player_assists / over 1.5 | — | — | — | 0.69 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Keyonte George / PROP:player_assists / over 3.5 | — | — | — | 0.86 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Darius Garland / PROP:player_rebounds / over 1.5 | — | — | — | 0.75 | 1.0 | minutes/TOI | Observed 26.0 minutes versus prior-only mean 31.8. |
| Aday Mara / PROP:player_rebounds / over 3.5 | — | — | — | 0.8 | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Cale Makar / PROP:player_points / over 0.5 | — | — | — | 0.62 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Martin Necas / PROP:player_points / over 0.5 | — | — | — | 0.65 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jack Hughes / PROP:player_points / over 0.5 | — | — | — | 0.62 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| William Nylander / PROP:player_points / over 0.5 | — | — | — | 0.66 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi:kalshi_soft_stack_20261028_174339:normalized

{"n": 42, "results": {"win": 41, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Austin Reaves / PROP:player_assists / over 1.5 | 80.7% | 57.9% | — | 0.99 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## real:kalshi_combo:kalshi_live_soft_20261028_175647:normalized

{"n": 20, "results": {"win": 15, "loss": 5}, "miss_causes": {"noise": 3, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Ask | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---:|---|---|
| Brandin Podziemski / PROP:player_threes / over 0.5 | — | — | — | 0.76 | 0.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tyler Herro / PROP:player_assists / over 1.5 | — | — | — | 0.77 | 0.0 | minutes/TOI | Observed 27.0 minutes versus prior-only mean 32.5. |
| Anthony Black / PROP:player_assists / over 1.5 | — | — | — | 0.87 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Trey Murphy III / PROP:player_rebounds / over 1.5 | — | — | — | 0.9 | 1.0 | minutes/TOI | Observed 30.0 minutes versus prior-only mean 35.3. |
| Jamal Murray / PROP:player_rebounds / over 1.5 | — | — | — | 0.93 | 1.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
