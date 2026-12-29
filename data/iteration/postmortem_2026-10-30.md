# Miss post-mortem — 2026-10-30 PT

Counterfactual walk-forward fit using only slates before 2026-10-30; not the original displayed calibrated probability. Missing Model/book inputs stay null.

decisions and parlay_legs have zero rows. Oct30 real_entries.jsonl contains no Dabble/DK/PrizePicks entries. Saved DFS files are proposals, not confirmed wagers; payout remains unverified.

No distribution change justified. Fixed real combo grading to use exact finalized Kalshi settlement, including scalar values times recorded contracts; unknown/nonfinal settlement still abstains. Existing model/market qualification gates retained.

Causes are hypotheses. Missing participation alone does not prove injury. Missing or incomparable entry/close prices do not prove a stale line. Proposals and overlapping cohorts are not independent wagers.

## confident_pregame_80plus

{"n": 86, "results": {"win": 70, "loss": 12, "null": 3, "void": 1}, "miss_causes": {"market qualification": 5, "noise": 5, "minutes/TOI": 2}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Luke Evangelista / PROP:player_shots_on_goal / under 2.5 | 81.0% | 60.8% | — | 61.0% | 3.0 | market qualification / Model exceeds captured books by 19.9 points; association, not a causal diagnosis. |
| Matvei Gridin / PROP:player_shots_on_goal / under 2.5 | 82.1% | 59.0% | — | 59.1% | 5.0 | market qualification / Model exceeds captured books by 22.9 points; association, not a causal diagnosis. |
| Brady Tkachuk / PROP:player_shots_on_goal / under 3.5 | 83.8% | 55.2% | — | 55.1% | 6.0 | market qualification / Model exceeds captured books by 28.7 points; association, not a causal diagnosis. |
| Anton Lundell / PROP:player_shots_on_goal / under 2.5 | 80.7% | 61.6% | — | 61.9% | 8.0 | market qualification / Model exceeds captured books by 18.8 points; association, not a causal diagnosis. |
| Naz Reid / PROP:player_rebounds / under 9.5 | 83.2% | 72.4% | — | 72.2% | 11.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Franz Wagner / PROP:player_assists / under 6.5 | 87.1% | 62.2% | — | 50.5% | 11.0 | minutes/TOI / Observed 39.0 minutes versus prior-only mean 26.1. |
| Giannis Antetokounmpo / PROP:player_rebounds / under 17.5 | 91.4% | 86.9% | — | 92.1% | 18.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Miles Bridges / PROP:player_rebounds / under 8.5 | 84.3% | 78.2% | — | 81.9% | 10.0 | minutes/TOI / Observed 37.0 minutes versus prior-only mean 28.4. |
| Elias Salomonsson / PROP:player_shots_on_goal / under 1.5 | 83.2% | 68.7% | — | — | 2.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Jack Hughes / PROP:player_points / under 1.5 | 87.7% | 75.7% | — | 75.7% | 2.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Arseny Gritsyuk / PROP:player_shots_on_goal / under 2.5 | 84.5% | 63.0% | — | 63.1% | 8.0 | market qualification / Model exceeds captured books by 21.4 points; association, not a causal diagnosis. |
| Naz Reid / PROP:player_rebounds / under 10.5 | 88.5% | 78.2% | — | 80.5% | 11.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
## confident_frozen_v1_80plus

{"n": 13, "results": {"win": 12, "loss": 1}, "miss_causes": {"minutes/TOI": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Yaxel Lendeborg / PROP:player_rebounds / over 3.5 | 87.2% | 68.6% | — | — | 1.0 | minutes/TOI / Observed 24.0 minutes versus prior-only mean 33.6. |
## best20

{"n": 10, "results": {"loss": 5, "win": 5}, "miss_causes": {"noise": 1, "minutes/TOI": 1, "market qualification": 3}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Deandre Ayton / PROP:player_rebounds / over 3.5 | 71.8% | 60.9% | — | 63.8% | None | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Sion James / PROP:player_assists / under 3.5 | 69.3% | 61.0% | — | 55.5% | None | minutes/TOI / Observed 29.0 minutes versus prior-only mean 23.1. |
| Jack Hughes / PROP:player_shots_on_goal / under 3.5 | 79.7% | 54.2% | — | 54.5% | None | market qualification / Model exceeds captured books by 25.2 points; association, not a causal diagnosis. |
| Carter Verhaeghe / PROP:player_shots_on_goal / under 2.5 | 78.1% | 52.5% | — | 52.8% | None | market qualification / Model exceeds captured books by 25.3 points; association, not a causal diagnosis. |
| Sam Reinhart / PROP:player_shots_on_goal / under 2.5 | 69.8% | 50.8% | — | 51.5% | None | market qualification / Model exceeds captured books by 18.3 points; association, not a causal diagnosis. |
## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
## real:kalshi_combo:kalshi_A_big_20261030:normalized

{"n": 13, "results": {"win": 10, "loss": 3}, "miss_causes": {"noise": 3}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Julius Randle / PROP:player_threes / under 1.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Fred VanVleet / PROP:player_threes / under 2.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Jabari Smith Jr. / PROP:player_threes / under 2.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
## real:kalshi_combo:kalshi_B_5x_20261030:normalized

{"n": 8, "results": {"win": 6, "loss": 2}, "miss_causes": {"noise": 2}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Julius Randle / PROP:player_threes / under 2.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Fred VanVleet / PROP:player_threes / under 2.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
## real:kalshi_combo:kalshi_C_200x_20261030:normalized

{"n": 14, "results": {"win": 13, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Fred VanVleet / PROP:player_threes / under 2.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
## real:kalshi_combo:kalshi_C_500x_20261030:normalized

{"n": 14, "results": {"win": 10, "loss": 4}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Mikal Bridges / PROP:player_threes / under 1.5 | — | — | — | — | 2.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Fred VanVleet / PROP:player_threes / under 2.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Jabari Smith Jr. / PROP:player_threes / under 2.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Christian Braun / PROP:player_rebounds / over 3.5 | — | — | — | — | 3.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
## real:kalshi_combo:kalshi_K250_20261030:normalized

{"n": 10, "results": {"loss": 3, "win": 7}, "miss_causes": {"noise": 2, "minutes/TOI": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Draymond Green / PROP:player_threes / over 0.5 | — | — | — | — | 0.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Stephen Curry / PROP:player_threes / under 3.5 | — | — | — | — | 8.0 | noise / A single miss does not establish systematic error; no stronger cached evidence. |
| Miles Bridges / PROP:player_rebounds / under 5.5 | — | — | — | — | 10.0 | minutes/TOI / Observed 37.0 minutes versus prior-only mean 28.4. |
## saved_proposal:slip1

{"n": 20, "results": {"win": 10, "loss": 9, "null": 1}, "miss_causes": {"noise": 9}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Aydar Suniev / PROP:player_points / under 0.5 | 80.8% | 67.2% | 67.2% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| LeBron James / PROP:player_threes / under 1.5 | 71.0% | 65.7% | 65.7% | 64.0% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Lars Eller / PROP:player_points / under 0.5 | 78.1% | 65.6% | 65.6% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| Jalen Brunson / PROP:player_threes / under 2.5 | 67.3% | 64.8% | 64.8% | 63.3% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Josh Giddey / PROP:player_threes / under 1.5 | 60.7% | 64.2% | 64.2% | 64.0% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Jamal Murray / PROP:player_threes / under 3.5 | 53.6% | 64.0% | 64.0% | 65.3% | 7.0 | noise / One outcome; no demonstrated systematic cause. |
| Neemias Queta / PROP:player_points_rebounds_assists / under 16.5 | 64.8% | 63.5% | 63.5% | — | 19.0 | noise / One outcome; no demonstrated systematic cause. |
| Jarace Walker / PROP:player_points_rebounds_assists / under 17.5 | 64.4% | 63.4% | 63.4% | — | 24.0 | noise / One outcome; no demonstrated systematic cause. |
| Derrick Jones Jr. / PROP:player_threes / under 1.5 | 62.6% | 63.2% | 63.2% | 61.6% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
## saved_proposal:slip2

{"n": 20, "results": {"win": 8, "loss": 11, "null": 1}, "miss_causes": {"noise": 10, "minutes/TOI": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Dawson Mercer / PROP:player_points / under 0.5 | 77.3% | 65.2% | 65.2% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| Anthony Mantha / PROP:player_points / under 0.5 | 75.4% | 64.1% | 64.1% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| Neemias Queta / PROP:player_points_rebounds_assists / under 16.5 | 64.8% | 63.5% | 63.5% | — | 19.0 | noise / One outcome; no demonstrated systematic cause. |
| Keon Ellis / PROP:player_threes / under 1.5 | 64.4% | 63.5% | 63.4% | 61.6% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Jarace Walker / PROP:player_points_rebounds_assists / under 17.5 | 64.4% | 63.4% | 63.4% | — | 24.0 | noise / One outcome; no demonstrated systematic cause. |
| Derrick Jones Jr. / PROP:player_threes / under 1.5 | 62.6% | 63.2% | 63.2% | 61.6% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Christian Braun / PROP:player_threes / under 1.5 | 62.7% | 62.4% | 62.4% | 60.2% | 7.0 | noise / One outcome; no demonstrated systematic cause. |
| Mikal Bridges / PROP:player_threes / under 1.5 | 62.6% | 62.4% | 62.4% | 60.2% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| De'Anthony Melton / PROP:player_threes / under 1.5 | 55.1% | 62.1% | 62.1% | 61.6% | 4.0 | noise / One outcome; no demonstrated systematic cause. |
| Eetu Luostarinen / PROP:player_points / under 0.5 | 75.8% | 61.7% | 61.7% | 62.3% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Collin Gillespie / PROP:player_threes / under 2.5 | 65.7% | 61.5% | 61.5% | 57.5% | 4.0 | minutes/TOI / Observed 33.0 vs prior expected 26.1; association only. |
## saved_proposal:prizepicks_flex

{"n": 6, "results": {"win": 5, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Aydar Suniev / PROP:player_points / under 0.5 | 80.8% | 67.2% | 67.2% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
## saved_proposal:dk_alt

{"n": 2, "results": {"win": 2}, "miss_causes": {}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
## saved_proposal:dk_regular

{"n": 2, "results": {"loss": 1, "win": 1}, "miss_causes": {"minutes/TOI": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Miles Bridges / PROP:player_points / under 14.5 | 57.0% | 53.2% | 53.2% | 44.6% | 24.0 | minutes/TOI / Observed 37.0 vs prior expected 28.4; association only. |
## all_frozen_less_contracts

{"n": 71, "results": {"win": 34, "loss": 33, "null": 4}, "miss_causes": {"minutes/TOI": 9, "noise": 24}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Kyshawn George / PROP:player_threes / under 1.5 | 51.6% | 56.0% | — | 51.1% | 4.0 | minutes/TOI / Observed 32.0 vs prior expected 25.3; association only. |
| LeBron James / PROP:player_threes / under 1.5 | 71.0% | 66.5% | — | 65.4% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Jalen Brunson / PROP:player_threes / under 2.5 | 67.3% | 65.1% | — | 63.8% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Franz Wagner / PROP:player_assists / under 6.5 | 87.1% | 64.3% | — | 54.7% | 11.0 | minutes/TOI / Observed 39.0 vs prior expected 26.1; association only. |
| Jay Huff / PROP:player_threes / under 1.5 | 69.7% | 64.1% | — | 61.2% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Derrick Jones Jr. / PROP:player_threes / under 1.5 | 62.6% | 63.8% | — | 62.8% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Mikal Bridges / PROP:player_threes / under 1.5 | 62.6% | 63.0% | — | 61.2% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Franz Wagner / PROP:player_threes / under 1.5 | 62.6% | 62.4% | — | 60.1% | 2.0 | minutes/TOI / Observed 39.0 vs prior expected 26.1; association only. |
| Karl-Anthony Towns / PROP:player_threes / under 1.5 | 70.0% | 61.9% | — | 57.0% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Julius Randle / PROP:player_threes / under 1.5 | 65.1% | 61.8% | — | 58.3% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Jabari Smith Jr. / PROP:player_threes / under 2.5 | 61.9% | 61.8% | — | 59.2% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Fred VanVleet / PROP:player_threes / under 2.5 | 59.5% | 61.5% | — | 59.2% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Giannis Antetokounmpo / PROP:player_assists / under 6.5 | 66.2% | 61.1% | — | 56.7% | 10.0 | noise / One outcome; no demonstrated systematic cause. |
| Jarace Walker / PROP:player_threes / under 1.5 | 55.2% | 60.2% | — | — | 3.0 | minutes/TOI / Observed 28.0 vs prior expected 22.7; association only. |
| Immanuel Quickley / PROP:player_threes / under 2.5 | 58.4% | 60.1% | — | 57.0% | 4.0 | minutes/TOI / Observed 37.0 vs prior expected 25.8; association only. |
| Klay Thompson / PROP:player_threes / under 2.5 | 43.1% | 59.6% | — | 60.1% | 7.0 | minutes/TOI / Observed 26.0 vs prior expected 19.7; association only. |
| Ja'Kobe Walter / PROP:player_threes / under 2.5 | 55.5% | 59.1% | — | 56.0% | 3.0 | minutes/TOI / Observed 32.0 vs prior expected 27.1; association only. |
| Josh Hart / PROP:player_threes / under 1.5 | 55.0% | 59.1% | — | 56.0% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Tyrese Maxey / PROP:player_threes / under 2.5 | 58.7% | 58.2% | — | 53.4% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Kris Dunn / PROP:player_assists / under 4.5 | 65.9% | 58.1% | — | 51.0% | 7.0 | noise / One outcome; no demonstrated systematic cause. |
| Cooper Flagg / PROP:player_assists / under 5.5 | 58.5% | 58.0% | — | 53.0% | 6.0 | minutes/TOI / Observed 39.0 vs prior expected 30.4; association only. |
| Ayo Dosunmu / PROP:player_threes / under 1.5 | 56.7% | 57.3% | — | 52.2% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Davion Mitchell / PROP:player_threes / under 1.5 | 51.9% | 57.2% | — | 53.4% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Anthony Black / PROP:player_threes / under 1.5 | 58.6% | 57.0% | — | 51.1% | 3.0 | minutes/TOI / Observed 31.0 vs prior expected 19.6; association only. |
| RJ Barrett / PROP:player_assists / under 3.5 | 56.5% | 56.9% | — | 51.5% | 5.0 | noise / One outcome; no demonstrated systematic cause. |
| LeBron James / PROP:player_assists / under 6.5 | 47.3% | 55.0% | — | 50.4% | 8.0 | noise / One outcome; no demonstrated systematic cause. |
| Jamal Murray / PROP:player_threes / under 3.5 | 53.7% | 64.9% | — | 66.9% | 7.0 | noise / One outcome; no demonstrated systematic cause. |
| Christian Braun / PROP:player_threes / under 1.5 | 62.7% | 63.0% | — | 61.2% | 7.0 | noise / One outcome; no demonstrated systematic cause. |
| De'Anthony Melton / PROP:player_threes / under 1.5 | 55.2% | 62.8% | — | 62.8% | 4.0 | noise / One outcome; no demonstrated systematic cause. |
| Luka Doncic / PROP:player_threes / under 4.5 | 53.3% | 61.0% | — | 60.1% | 6.0 | noise / One outcome; no demonstrated systematic cause. |
| Brandin Podziemski / PROP:player_assists / under 3.5 | 52.3% | 58.1% | — | 54.8% | 6.0 | noise / One outcome; no demonstrated systematic cause. |
| Nikola Jokic / PROP:player_assists / under 9.5 | 45.1% | 54.5% | — | 50.1% | 10.0 | noise / One outcome; no demonstrated systematic cause. |
| Aaron Gordon / PROP:player_threes / under 1.5 | 58.3% | 58.2% | — | 53.4% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
## real_receipt:kalshi_A_big_20261030

{"n": 13, "results": {"win": 10, "loss": 3}, "miss_causes": {"noise": 3}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Julius Randle / PROP:player_threes / under 1.5 | 63.0% | 62.9% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Fred VanVleet / PROP:player_threes / under 2.5 | 64.1% | 63.3% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Jabari Smith Jr. / PROP:player_threes / under 2.5 | 60.3% | 62.0% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
## real_receipt:kalshi_B_5x_20261030

{"n": 8, "results": {"win": 6, "loss": 2}, "miss_causes": {"noise": 2}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Julius Randle / PROP:player_threes / under 2.5 | 83.0% | 70.9% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Fred VanVleet / PROP:player_threes / under 2.5 | 64.1% | 63.3% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
## real_receipt:kalshi_C_200x_20261030

{"n": 14, "results": {"win": 13, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Fred VanVleet / PROP:player_threes / under 2.5 | 64.1% | 63.3% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
## real_receipt:kalshi_C_500x_20261030

{"n": 14, "results": {"win": 10, "loss": 4}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Mikal Bridges / PROP:player_threes / under 1.5 | 61.9% | 62.5% | — | — | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Fred VanVleet / PROP:player_threes / under 2.5 | 64.1% | 63.3% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Jabari Smith Jr. / PROP:player_threes / under 2.5 | 60.3% | 62.0% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Christian Braun / PROP:player_rebounds / over 3.5 | 67.5% | 58.5% | — | — | 3.0 | noise / One outcome; no demonstrated systematic cause. |
## real_receipt:kalshi_K250_20261030

{"n": 10, "results": {"loss": 3, "win": 7}, "miss_causes": {"noise": 2, "minutes/TOI": 1}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Draymond Green / PROP:player_threes / over 0.5 | 65.5% | 57.7% | — | — | 0.0 | noise / One outcome; no demonstrated systematic cause. |
| Stephen Curry / PROP:player_threes / under 3.5 | 54.7% | 60.1% | — | — | 8.0 | noise / One outcome; no demonstrated systematic cause. |
| Miles Bridges / PROP:player_rebounds / under 5.5 | 52.3% | 59.3% | — | — | 10.0 | minutes/TOI / Observed 37.0 vs prior expected 28.4; association only. |
## saved_proposal:slip1_intended_top16

{"n": 16, "results": {"win": 9, "loss": 6, "null": 1}, "miss_causes": {"noise": 6}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Aydar Suniev / PROP:player_points / under 0.5 | 80.8% | 67.2% | 67.2% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| LeBron James / PROP:player_threes / under 1.5 | 71.0% | 65.7% | 65.7% | 64.0% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Lars Eller / PROP:player_points / under 0.5 | 78.1% | 65.6% | 65.6% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| Jalen Brunson / PROP:player_threes / under 2.5 | 67.3% | 64.8% | 64.8% | 63.3% | 3.0 | noise / One outcome; no demonstrated systematic cause. |
| Josh Giddey / PROP:player_threes / under 1.5 | 60.7% | 64.2% | 64.2% | 64.0% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Jamal Murray / PROP:player_threes / under 3.5 | 53.6% | 64.0% | 64.0% | 65.3% | 7.0 | noise / One outcome; no demonstrated systematic cause. |
## saved_proposal:slip2_intended_top16

{"n": 16, "results": {"win": 6, "loss": 9, "null": 1}, "miss_causes": {"noise": 9}}

| Player / market / side / line | Model | Prior calibrated | Saved calibrated | Book | Actual | Cause / evidence |
|---|---:|---:|---:|---:|---:|---|
| Dawson Mercer / PROP:player_points / under 0.5 | 77.3% | 65.2% | 65.2% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| Anthony Mantha / PROP:player_points / under 0.5 | 75.4% | 64.1% | 64.1% | — | 1.0 | noise / One outcome; no demonstrated systematic cause. |
| Neemias Queta / PROP:player_points_rebounds_assists / under 16.5 | 64.8% | 63.5% | 63.5% | — | 19.0 | noise / One outcome; no demonstrated systematic cause. |
| Keon Ellis / PROP:player_threes / under 1.5 | 64.4% | 63.5% | 63.4% | 61.6% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Jarace Walker / PROP:player_points_rebounds_assists / under 17.5 | 64.4% | 63.4% | 63.4% | — | 24.0 | noise / One outcome; no demonstrated systematic cause. |
| Derrick Jones Jr. / PROP:player_threes / under 1.5 | 62.6% | 63.2% | 63.2% | 61.6% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| Christian Braun / PROP:player_threes / under 1.5 | 62.7% | 62.4% | 62.4% | 60.2% | 7.0 | noise / One outcome; no demonstrated systematic cause. |
| Mikal Bridges / PROP:player_threes / under 1.5 | 62.6% | 62.4% | 62.4% | 60.2% | 2.0 | noise / One outcome; no demonstrated systematic cause. |
| De'Anthony Melton / PROP:player_threes / under 1.5 | 55.1% | 62.1% | 62.1% | 61.6% | 4.0 | noise / One outcome; no demonstrated systematic cause. |

## Official Kalshi combo results

| Combo | Box status | Official result | Confirmed payout |
|---|---|---|---:|
| kalshi_C1_alt_500x_20261029 | lost | no | 0.0 |
| kalshi_C2_nhl_nogoal_20261029 | lost | no | 0.0 |
| kalshi_C3_massive_20261029 | lost | no | 0.0 |
| kalshi_A1_strong_large_20261029 | lost | no | 0.0 |
| kalshi_A2_strong_soft_20261029 | settled_scalar | scalar | 4.419 |
| kalshi_B1_large_700_1000x_20261029 | lost | no | 0.0 |
| kalshi_B2_alt_700_1000x_20261029 | lost | no | 0.0 |
| kalshi_C4_hit_20261029 | lost | no | 0.0 |
| kalshi_C5_live_20261029 | lost | no | 0.0 |
| kalshi_A_big_20261030 | lost | no | 0.0 |
| kalshi_B_5x_20261030 | lost | no | 0.0 |
| kalshi_C_200x_20261030 | lost | no | 0.0 |
| kalshi_C_500x_20261030 | lost | no | 0.0 |
| kalshi_K250_20261030 | lost | no | 0.0 |
