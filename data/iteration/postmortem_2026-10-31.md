# Miss post-mortem — 2026-10-31 PT

Counterfactual walk-forward fit using only slates before 2026-10-31; not the original displayed calibrated probability. Missing Model/book inputs stay null.

Confirmed receipt imports only. No Oct31 Dabble receipt in data/real_entries.jsonl; saved suggestions do not establish placement.

Cause labels are hypotheses. Missing probabilities/stats stay null. No distribution fix justified by one slate. Existing production forecasts were preserved.

## confident_pregame_80plus

{"n": 67, "results": {"win": 46, "loss": 21}, "miss_causes": {"market qualification": 12, "noise": 8, "minutes/TOI": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Kyle Palmieri / PROP:player_shots_on_goal / under 2.5 | 82.1% | 61.5% | 61.9% | 4.0 | market qualification | Model exceeds captured books by 20.2 points; association, not a causal diagnosis. |
| Dylan Cozens / PROP:player_shots_on_goal / under 2.5 | 81.0% | 50.9% | 51.7% | 5.0 | market qualification | Model exceeds captured books by 29.4 points; association, not a causal diagnosis. |
| Stephen Halliday / PROP:player_shots_on_goal / under 1.5 | 81.0% | 66.3% | — | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Colton Dach / PROP:player_shots_on_goal / under 1.5 | 84.1% | 68.1% | — | 2.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Drake Batherson / PROP:player_shots_on_goal / under 2.5 | 80.8% | 57.5% | 58.0% | 4.0 | market qualification | Model exceeds captured books by 22.8 points; association, not a causal diagnosis. |
| Trevor Moore / PROP:player_shots_on_goal / under 2.5 | 83.8% | 67.6% | 67.6% | 3.0 | market qualification | Model exceeds captured books by 16.2 points; association, not a causal diagnosis. |
| Ross Colton / PROP:player_shots_on_goal / under 1.5 | 81.4% | 54.4% | 55.0% | 2.0 | market qualification | Model exceeds captured books by 26.4 points; association, not a causal diagnosis. |
| Steven Stamkos / PROP:player_shots_on_goal / under 2.5 | 81.1% | 59.2% | 59.7% | 6.0 | market qualification | Model exceeds captured books by 21.4 points; association, not a causal diagnosis. |
| Morgan Geekie / PROP:player_shots_on_goal / under 2.5 | 86.5% | 63.8% | 64.0% | 3.0 | market qualification | Model exceeds captured books by 22.5 points; association, not a causal diagnosis. |
| JJ Peterka / PROP:player_shots_on_goal / under 2.5 | 82.2% | 60.5% | 60.8% | 4.0 | market qualification | Model exceeds captured books by 21.4 points; association, not a causal diagnosis. |
| Nikita Kucherov / PROP:player_points / under 1.5 | 81.9% | 58.8% | 59.2% | 3.0 | market qualification | Model exceeds captured books by 22.7 points; association, not a causal diagnosis. |
| Tim Stützle / PROP:player_shots_on_goal / under 2.5 | 82.3% | 56.8% | 57.3% | 7.0 | market qualification | Model exceeds captured books by 25.0 points; association, not a causal diagnosis. |
| Sam Malinski / PROP:player_shots_on_goal / under 2.5 | 87.8% | 69.5% | 69.5% | 3.0 | market qualification | Model exceeds captured books by 18.3 points; association, not a causal diagnosis. |
| Onyeka Okongwu / PROP:player_rebounds / under 9.5 | 80.1% | 75.3% | 75.2% | 10.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jarrett Allen / PROP:player_assists / under 3.5 | 92.1% | 80.2% | — | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Peyton Watson / PROP:player_assists / under 5.5 | 92.1% | 80.3% | — | 6.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Mario Hezonja / PROP:player_assists / under 3.5 | 92.6% | 80.7% | — | 4.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Sam Malinski / PROP:player_shots_on_goal / under 2.5 | 87.8% | 69.5% | 69.5% | 3.0 | market qualification | Model exceeds captured books by 18.3 points; association, not a causal diagnosis. |
| Kenrich Williams / PROP:player_threes / under 1.5 | 80.0% | 70.3% | 66.9% | 3.0 | minutes/TOI | Observed 21.0 minutes versus prior-only mean 15.0. |
| Jabari Smith Jr. / PROP:player_assists / under 3.5 | 83.2% | 73.9% | — | 5.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Yegor Sharangovich / PROP:player_shots_on_goal / under 2.5 | 82.6% | 67.2% | — | 3.0 | noise | A single miss does not establish systematic error; no stronger cached evidence. |

## confident_frozen_v1_80plus

{"n": 3, "results": {"win": 2, "loss": 1}, "miss_causes": {"market qualification": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Trevor Moore / PROP:player_shots_on_goal / under 2.5 | 83.8% | 67.6% | 67.6% | 3.0 | market qualification | Model exceeds captured books by 16.2 points; association, not a causal diagnosis. |

## best20

{"n": 20, "results": {"loss": 7, "win": 13}, "miss_causes": {"minutes/TOI": 1, "noise": 3, "market qualification": 3}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Dennis Schroder / PROP:player_assists / under 6.5 | 69.7% | 62.5% | 57.4% | None | minutes/TOI | Observed 35.0 minutes versus prior-only mean 27.2. |
| Brandon Miller / PROP:player_assists / under 3.5 | 71.2% | 66.4% | 63.4% | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Tage Thompson / PROP:player_shots_on_goal / under 3.5 | 79.1% | 57.3% | 57.8% | None | market qualification | Model exceeds captured books by 21.2 points; association, not a causal diagnosis. |
| Trevor Moore / PROP:player_shots_on_goal / under 2.5 | 83.8% | 67.6% | 67.6% | None | market qualification | Model exceeds captured books by 16.2 points; association, not a causal diagnosis. |
| Erik Karlsson / PROP:player_shots_on_goal / under 2.5 | 69.4% | 61.2% | 61.6% | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| William Nylander / PROP:player_shots_on_goal / over 2.5 | 56.4% | 48.5% | 54.3% | None | noise | A single miss does not establish systematic error; no stronger cached evidence. |
| Jacob Trouba / PROP:player_shots_on_goal / under 1.5 | 76.9% | 52.9% | 53.6% | None | market qualification | Model exceeds captured books by 23.2 points; association, not a causal diagnosis. |

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## all_frozen_less_contracts

{"n": 30, "results": {"win": 21, "loss": 7, "null": 2}, "miss_causes": {"noise": 7}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Darryn Peterson / PROP:player_threes / under 1.5 | 53.5% | 60.5% | — | 3.0 | noise | Single miss; no demonstrated systematic cause. |
| Toumani Camara / PROP:player_threes / under 2.5 | 45.4% | 58.1% | 57.0% | 4.0 | noise | Single miss; no demonstrated systematic cause. |
| Kingston Flemings / PROP:player_assists / under 3.5 | 50.5% | 62.5% | 62.8% | 6.0 | noise | Single miss; no demonstrated systematic cause. |
| Jeremiah Fears / PROP:player_assists / under 3.5 | 42.9% | 57.6% | 56.8% | 7.0 | noise | Single miss; no demonstrated systematic cause. |
| Domantas Sabonis / PROP:player_assists / under 6.5 | 65.6% | 60.3% | 54.9% | 8.0 | noise | Single miss; no demonstrated systematic cause. |
| Darius Acuff Jr. / PROP:player_threes / under 2.5 | 62.3% | 58.0% | 52.2% | 9.0 | noise | Single miss; no demonstrated systematic cause. |
| Ajay Mitchell / PROP:player_assists / under 4.5 | 70.5% | 64.0% | 59.6% | 5.0 | noise | Single miss; no demonstrated systematic cause. |

## real_ticket:229

{"n": 19, "results": {"win": 18, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Precious Achiuwa / PROP:player_points / over 9.5 | 72.0% | 59.4% | — | 6.0 | noise | Single miss; no demonstrated systematic cause. |

## real_ticket:230

{"n": 21, "results": {"win": 20, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Precious Achiuwa / PROP:player_points / over 9.5 | 72.0% | 59.4% | — | 6.0 | noise | Single miss; no demonstrated systematic cause. |

## real_ticket:231

{"n": 35, "results": {"win": 29, "loss": 6}, "miss_causes": {"noise": 6}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Ace Bailey / PROP:player_points / over 9.5 | 83.2% | 64.9% | — | 9.0 | noise | Single miss; no demonstrated systematic cause. |
| Jaylen Wells / PROP:player_threes / over 0.5 | 81.3% | 63.9% | — | 0.0 | noise | Single miss; no demonstrated systematic cause. |
| Ryan Rollins / PROP:player_points / over 9.5 | 79.2% | 62.8% | — | 9.0 | noise | Single miss; no demonstrated systematic cause. |
| Onyeka Okongwu / PROP:player_threes / over 0.5 | 76.2% | 61.3% | — | 0.0 | noise | Single miss; no demonstrated systematic cause. |
| Amen Thompson / PROP:player_points / over 9.5 | 86.9% | 67.3% | — | 8.0 | noise | Single miss; no demonstrated systematic cause. |
| Shai Gilgeous-Alexander / PROP:player_assists / over 3.5 | 78.8% | 62.5% | — | 3.0 | noise | Single miss; no demonstrated systematic cause. |

## real_ticket:232

{"n": 40, "results": {"win": 33, "loss": 7}, "miss_causes": {"noise": 7}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Ace Bailey / PROP:player_points / over 9.5 | 83.2% | 64.9% | — | 9.0 | noise | Single miss; no demonstrated systematic cause. |
| Jaylen Wells / PROP:player_threes / over 0.5 | 81.3% | 63.9% | — | 0.0 | noise | Single miss; no demonstrated systematic cause. |
| Zach LaVine / PROP:player_rebounds / over 1.5 | 76.5% | 61.5% | — | 0.0 | noise | Single miss; no demonstrated systematic cause. |
| Ryan Rollins / PROP:player_points / over 9.5 | 79.2% | 62.8% | — | 9.0 | noise | Single miss; no demonstrated systematic cause. |
| Onyeka Okongwu / PROP:player_threes / over 0.5 | 76.2% | 61.3% | — | 0.0 | noise | Single miss; no demonstrated systematic cause. |
| Amen Thompson / PROP:player_points / over 9.5 | 86.9% | 67.3% | — | 8.0 | noise | Single miss; no demonstrated systematic cause. |
| Shai Gilgeous-Alexander / PROP:player_assists / over 3.5 | 78.8% | 62.5% | — | 3.0 | noise | Single miss; no demonstrated systematic cause. |

## real_ticket:233

{"n": 12, "results": {"win": 11, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Amen Thompson / PROP:player_points / over 9.5 | 86.9% | 67.3% | — | 8.0 | noise | Single miss; no demonstrated systematic cause. |

## real_ticket:234

{"n": 39, "results": {"null": 39}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## real_ticket:235

{"n": 31, "results": {"null": 31}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## real_ticket:236

{"n": 37, "results": {"null": 37}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
