# Edge Lab R2 results

158 frozen registered tests; global BH q=.10; 0 survivors.

R-RINK: zero feature-eligible rows. Later compact boxes lack arena/duration and the cached schedules do not supply a matched arena panel; no arena proxy or replacement test was used.

44 rejected; 114 underpowered.

Actual lower observed median same-strike prices, vig retained; best-price returns secondary. 9,999 game-cluster draws, seed 21021; p=1 for fewer than 30 games or constant profits. Season-start 2025+ is previously examined historical evidence, not a fresh blind holdout. Features use whole UTC earlier days; fitted quantities use strictly earlier seasons. Reconstructed boxes are not vintage-verified archives. R-JOINT prices are synthetic products, not executable SGP offers. Missing/DNP/ambiguous joins abstain; detailed exclusions, per-season results, pushes, concentration, fold counts and descriptive scores are in results_r2.json.

| Family | Best raw-p row | N/games | Median ROI [95% CI] | 2025+ N/games ROI [CI] | p / global q | Survivors |
|---|---|---:|---|---|---|---:|
| R-NBA | nba player_rebounds e05 | 148/116 | 9.82% [-5.06%, 24.28%] | 148/116 9.82% [-5.06%, 24.28%] | 0.0908/1 | 0 |
| R-NHL | nhl player_shots_on_goal e03 | 864/180 | 1.12% [-4.79%, 7.17%] | 864/180 1.12% [-4.79%, 7.17%] | 0.3607/1 | 0 |
| R-NFL | nfl player_reception_yds e05 | 990/352 | 1.90% [-3.94%, 7.66%] | 353/163 7.38% [-2.29%, 17.22%] | 0.2598/1 | 0 |
| R-DVP | nba player_threes e03 | 185/109 | 7.05% [-7.60%, 21.22%] | 185/109 7.05% [-7.60%, 21.22%] | 0.166/1 | 0 |
| R-PACE | nba player_threes e03 | 330/78 | 4.58% [-5.23%, 14.03%] | 330/78 4.58% [-5.23%, 14.03%] | 0.1692/1 | 0 |
| R-VOL | nhl player_shots_on_goal cv25 | 113/94 | 3.65% [-14.39%, 22.00%] | 90/73 3.54% [-16.38%, 23.80%] | 0.3493/1 | 0 |
| R-DIST | nfl player_rush_yds e03 | 290/225 | 3.80% [-6.33%, 13.99%] | 139/112 9.70% [-5.26%, 24.58%] | 0.2352/1 | 0 |
| R-BLOW | nba player_assists e05 | 83/52 | -6.20% [-26.85%, 15.13%] | 0/0 — [—, —] | 0.7198/1 | 0 |
| R-STALE | nba player_assists e05 | 207/165 | 2.01% [-10.64%, 14.36%] | 207/165 2.01% [-10.64%, 14.36%] | 0.3666/1 | 0 |
| R-ROLE | nba player_threes e03 | 1001/600 | 1.89% [-4.63%, 8.36%] | 450/294 5.41% [-4.10%, 14.71%] | 0.2845/1 | 0 |
| R-RINK | nhl player_points e03 | 0/0 | — [—, —] | 0/0 — [—, —] | 1/1 | 0 |
| R-LADDER | nfl player_reception_yds e03 | 92/81 | 12.73% [-6.74%, 31.62%] | 30/27 0.56% [-34.97%, 35.20%] | 0.0987/1 | 0 |
| R-JOINT | nhl player_points j05 | 39/36 | -0.46% [-52.33%, 60.55%] | 39/36 -0.46% [-52.33%, 60.55%] | 0.5012/1 | 0 |

| ID | Variant | Market | Side | N/games (pushes) | Hit − implied | Median ROI [95% CI] | Best ROI | 2025+ N/games median ROI [CI] | p | Global q | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R-NBA:nba:player_points:e03 | e03 | nba:player_points | both | 421/189 (0) | -2.72% | -11.35% [-19.85%, -2.85%] | -9.04% | 421/189 -11.35% [-19.85%, -2.85%] | 0.995 | 1 | rejected |
| R-NBA:nba:player_points:e05 | e05 | nba:player_points | both | 14/9 (0) | 28.89% | 47.10% [11.83%, 85.85%] | 53.60% | 14/9 47.10% [11.83%, 85.85%] | 1 | 1 | underpowered |
| R-NBA:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 709/340 (0) | 4.47% | 2.43% [-4.40%, 9.32%] | 5.54% | 709/340 2.43% [-4.40%, 9.32%] | 0.2367 | 1 | rejected |
| R-NBA:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 148/116 (0) | 8.54% | 9.82% [-5.06%, 24.28%] | 14.01% | 148/116 9.82% [-5.06%, 24.28%] | 0.0908 | 1 | underpowered |
| R-NBA:nba:player_assists:e03 | e03 | nba:player_assists | both | 1392/397 (0) | 2.10% | -3.45% [-8.59%, 1.83%] | -1.14% | 1392/397 -3.45% [-8.59%, 1.83%] | 0.9047 | 1 | rejected |
| R-NBA:nba:player_assists:e05 | e05 | nba:player_assists | both | 601/254 (0) | 3.67% | -1.19% [-9.65%, 7.55%] | 1.23% | 601/254 -1.19% [-9.65%, 7.55%] | 0.6094 | 1 | rejected |
| R-NBA:nba:player_threes:e03 | e03 | nba:player_threes | both | 550/209 (0) | 5.62% | 5.01% [-2.50%, 13.04%] | 8.09% | 550/209 5.01% [-2.50%, 13.04%] | 0.1118 | 1 | rejected |
| R-NBA:nba:player_threes:e05 | e05 | nba:player_threes | both | 107/58 (0) | -1.66% | -10.71% [-26.78%, 6.30%] | -7.62% | 107/58 -10.71% [-26.78%, 6.30%] | 0.9013 | 1 | underpowered |
| R-NHL:nhl:player_points:e03 | e03 | nhl:player_points | both | 1762/188 (0) | -0.33% | -8.50% [-14.50%, -2.24%] | -6.87% | 1762/188 -8.50% [-14.50%, -2.24%] | 0.9968 | 1 | rejected |
| R-NHL:nhl:player_points:e05 | e05 | nhl:player_points | both | 1106/186 (0) | 1.01% | -5.62% [-12.96%, 1.65%] | -3.90% | 1106/186 -5.62% [-12.96%, 1.65%] | 0.932 | 1 | rejected |
| R-NHL:nhl:player_shots_on_goal:e03 | e03 | nhl:player_shots_on_goal | both | 864/180 (0) | 3.79% | 1.12% [-4.79%, 7.17%] | 3.92% | 864/180 1.12% [-4.79%, 7.17%] | 0.3607 | 1 | rejected |
| R-NHL:nhl:player_shots_on_goal:e05 | e05 | nhl:player_shots_on_goal | both | 473/149 (0) | 3.18% | 0.12% [-8.29%, 8.68%] | 3.21% | 473/149 0.12% [-8.29%, 8.68%] | 0.4954 | 1 | rejected |
| R-NFL:nfl:player_reception_yds:e03 | e03 | nfl:player_reception_yds | both | 1765/383 (0) | 3.73% | 0.58% [-3.66%, 4.92%] | 2.57% | 749/190 2.16% [-4.60%, 8.63%] | 0.391 | 1 | rejected |
| R-NFL:nfl:player_reception_yds:e05 | e05 | nfl:player_reception_yds | both | 990/352 (0) | 4.48% | 1.90% [-3.94%, 7.66%] | 4.08% | 353/163 7.38% [-2.29%, 17.22%] | 0.2598 | 1 | rejected |
| R-NFL:nfl:player_receptions:e03 | e03 | nfl:player_receptions | both | 1740/384 (0) | 2.27% | -2.83% [-7.19%, 1.54%] | 0.65% | 671/192 1.81% [-5.18%, 8.85%] | 0.897 | 1 | rejected |
| R-NFL:nfl:player_receptions:e05 | e05 | nfl:player_receptions | both | 1032/344 (0) | 3.47% | -0.64% [-6.56%, 5.36%] | 3.06% | 302/154 7.53% [-3.62%, 18.34%] | 0.5743 | 1 | rejected |
| R-NFL:nfl:player_rush_yds:e03 | e03 | nfl:player_rush_yds | both | 790/354 (0) | 0.57% | -6.09% [-12.85%, 0.45%] | -4.47% | 411/174 -4.75% [-13.94%, 4.82%] | 0.9612 | 1 | rejected |
| R-NFL:nfl:player_rush_yds:e05 | e05 | nfl:player_rush_yds | both | 384/272 (0) | 0.56% | -5.94% [-15.96%, 4.31%] | -4.32% | 202/142 -4.63% [-18.89%, 9.16%] | 0.8725 | 1 | rejected |
| R-DVP:nba:player_points:e03 | e03 | nba:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DVP:nba:player_points:e05 | e05 | nba:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DVP:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 6/4 (0) | 17.08% | 29.49% [-8.01%, 104.50%] | 33.01% | 6/4 29.49% [-8.01%, 104.50%] | 1 | 1 | underpowered |
| R-DVP:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DVP:nba:player_assists:e03 | e03 | nba:player_assists | both | 1/1 (0) | -46.05% | -100.00% [-100.00%, -100.00%] | -100.00% | 1/1 -100.00% [-100.00%, -100.00%] | 1 | 1 | underpowered |
| R-DVP:nba:player_assists:e05 | e05 | nba:player_assists | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DVP:nba:player_threes:e03 | e03 | nba:player_threes | both | 185/109 (0) | 5.93% | 7.05% [-7.60%, 21.22%] | 9.99% | 185/109 7.05% [-7.60%, 21.22%] | 0.166 | 1 | underpowered |
| R-DVP:nba:player_threes:e05 | e05 | nba:player_threes | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DVP:nfl:player_reception_yds:e03 | e03 | nfl:player_reception_yds | both | 593/167 (0) | -1.06% | -8.59% [-16.57%, -0.85%] | -6.63% | 8/5 -52.68% [-100.00%, 8.16%] | 0.983 | 1 | rejected |
| R-DVP:nfl:player_reception_yds:e05 | e05 | nfl:player_reception_yds | both | 300/100 (0) | -2.10% | -10.62% [-20.91%, -0.37%] | -8.46% | 0/0 — [—, —] | 0.9794 | 1 | underpowered |
| R-DVP:nfl:player_receptions:e03 | e03 | nfl:player_receptions | both | 506/182 (0) | 3.42% | 0.38% [-8.44%, 9.43%] | 4.00% | 87/37 -0.81% [-18.29%, 16.90%] | 0.4637 | 1 | rejected |
| R-DVP:nfl:player_receptions:e05 | e05 | nfl:player_receptions | both | 196/72 (0) | 2.50% | -2.92% [-15.45%, 9.39%] | 0.96% | 9/4 23.21% [-4.99%, 63.50%] | 0.674 | 1 | underpowered |
| R-DVP:nfl:player_rush_yds:e03 | e03 | nfl:player_rush_yds | both | 551/264 (0) | 2.47% | -1.67% [-9.18%, 5.80%] | 0.00% | 344/149 -2.88% [-12.70%, 6.48%] | 0.6711 | 1 | rejected |
| R-DVP:nfl:player_rush_yds:e05 | e05 | nfl:player_rush_yds | both | 196/111 (0) | 6.18% | 5.18% [-8.11%, 17.95%] | 7.21% | 126/69 4.17% [-11.63%, 20.15%] | 0.2276 | 1 | underpowered |
| R-DVP:nhl:player_points:e03 | e03 | nhl:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DVP:nhl:player_points:e05 | e05 | nhl:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DVP:nhl:player_shots_on_goal:e03 | e03 | nhl:player_shots_on_goal | both | 177/61 (0) | 3.48% | 1.44% [-12.86%, 16.19%] | 4.20% | 177/61 1.44% [-12.86%, 16.19%] | 0.4226 | 1 | underpowered |
| R-DVP:nhl:player_shots_on_goal:e05 | e05 | nhl:player_shots_on_goal | both | 10/4 (0) | 1.93% | 0.61% [-35.17%, 60.83%] | 4.52% | 10/4 0.61% [-35.17%, 60.83%] | 1 | 1 | underpowered |
| R-PACE:nba:player_points:e03 | e03 | nba:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-PACE:nba:player_points:e05 | e05 | nba:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-PACE:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 81/22 (0) | 1.07% | -4.89% [-30.03%, 16.90%] | -1.78% | 81/22 -4.89% [-30.03%, 16.90%] | 1 | 1 | underpowered |
| R-PACE:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 10/7 (0) | -1.03% | -6.59% [-62.22%, 37.73%] | -3.14% | 10/7 -6.59% [-62.22%, 37.73%] | 1 | 1 | underpowered |
| R-PACE:nba:player_assists:e03 | e03 | nba:player_assists | both | 123/83 (0) | 1.88% | -3.63% [-20.77%, 13.36%] | -0.92% | 123/83 -3.63% [-20.77%, 13.36%] | 0.661 | 1 | underpowered |
| R-PACE:nba:player_assists:e05 | e05 | nba:player_assists | both | 5/5 (0) | 47.27% | 78.43% [68.11%, 88.75%] | 81.92% | 5/5 78.43% [68.11%, 88.75%] | 1 | 1 | underpowered |
| R-PACE:nba:player_threes:e03 | e03 | nba:player_threes | both | 330/78 (0) | 5.94% | 4.58% [-5.23%, 14.03%] | 7.27% | 330/78 4.58% [-5.23%, 14.03%] | 0.1692 | 1 | rejected |
| R-PACE:nba:player_threes:e05 | e05 | nba:player_threes | both | 54/15 (0) | 3.62% | -0.76% [-19.54%, 23.16%] | 2.05% | 54/15 -0.76% [-19.54%, 23.16%] | 1 | 1 | underpowered |
| R-VOL:nba:player_points:cv25 | cv25 | nba:player_points | under | 23/23 (0) | -1.48% | -7.96% [-49.21%, 33.64%] | -6.39% | 23/23 -7.96% [-49.21%, 33.64%] | 1 | 1 | underpowered |
| R-VOL:nba:player_points:cv40 | cv40 | nba:player_points | under | 23/23 (0) | -1.48% | -7.96% [-49.21%, 33.64%] | -6.39% | 23/23 -7.96% [-49.21%, 33.64%] | 1 | 1 | underpowered |
| R-VOL:nba:player_rebounds:cv25 | cv25 | nba:player_rebounds | under | 940/493 (0) | 2.27% | -2.64% [-8.96%, 3.64%] | -0.31% | 186/140 -7.91% [-22.14%, 6.55%] | 0.7921 | 1 | rejected |
| R-VOL:nba:player_rebounds:cv40 | cv40 | nba:player_rebounds | under | 467/343 (0) | 3.90% | 0.22% [-8.82%, 8.94%] | 2.50% | 186/140 -7.91% [-22.14%, 6.55%] | 0.4787 | 1 | rejected |
| R-VOL:nba:player_assists:cv25 | cv25 | nba:player_assists | under | 387/289 (0) | 3.87% | 0.93% [-9.08%, 11.14%] | 2.52% | 279/196 -2.91% [-14.26%, 8.68%] | 0.4296 | 1 | rejected |
| R-VOL:nba:player_assists:cv40 | cv40 | nba:player_assists | under | 366/277 (0) | 3.99% | 1.17% [-9.35%, 11.26%] | 2.81% | 258/184 -2.87% [-14.83%, 9.18%] | 0.412 | 1 | rejected |
| R-VOL:nba:player_threes:cv25 | cv25 | nba:player_threes | under | 297/209 (0) | -1.33% | -8.46% [-20.34%, 3.46%] | -6.92% | 19/19 30.66% [-15.65%, 74.89%] | 0.918 | 1 | underpowered |
| R-VOL:nba:player_threes:cv40 | cv40 | nba:player_threes | under | 217/160 (0) | -4.64% | -15.69% [-29.70%, -1.55%] | -14.36% | 18/18 37.92% [-9.51%, 81.47%] | 0.9872 | 1 | underpowered |
| R-VOL:nfl:player_reception_yds:cv25 | cv25 | nfl:player_reception_yds | under | 17/14 (0) | -2.91% | -11.99% [-55.90%, 39.38%] | -10.87% | 17/14 -11.99% [-55.90%, 39.38%] | 1 | 1 | underpowered |
| R-VOL:nfl:player_reception_yds:cv40 | cv40 | nfl:player_reception_yds | under | 17/14 (0) | -2.91% | -11.99% [-55.90%, 39.38%] | -10.87% | 17/14 -11.99% [-55.90%, 39.38%] | 1 | 1 | underpowered |
| R-VOL:nfl:player_receptions:cv25 | cv25 | nfl:player_receptions | under | 11/10 (0) | -21.20% | -49.26% [-100.00%, 10.10%] | -47.61% | 11/10 -49.26% [-100.00%, 10.10%] | 1 | 1 | underpowered |
| R-VOL:nfl:player_receptions:cv40 | cv40 | nfl:player_receptions | under | 11/10 (0) | -21.20% | -49.26% [-100.00%, 10.10%] | -47.61% | 11/10 -49.26% [-100.00%, 10.10%] | 1 | 1 | underpowered |
| R-VOL:nfl:player_rush_yds:cv25 | cv25 | nfl:player_rush_yds | under | 357/184 (0) | 0.43% | -5.78% [-15.95%, 4.39%] | -4.40% | 337/164 -6.31% [-16.92%, 4.12%] | 0.866 | 1 | rejected |
| R-VOL:nfl:player_rush_yds:cv40 | cv40 | nfl:player_rush_yds | under | 245/150 (0) | 1.15% | -4.42% [-16.84%, 7.85%] | -2.99% | 226/131 -4.69% [-17.74%, 8.41%] | 0.7607 | 1 | underpowered |
| R-VOL:nhl:player_points:cv25 | cv25 | nhl:player_points | under | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-VOL:nhl:player_points:cv40 | cv40 | nhl:player_points | under | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-VOL:nhl:player_shots_on_goal:cv25 | cv25 | nhl:player_shots_on_goal | under | 113/94 (0) | 5.33% | 3.65% [-14.39%, 22.00%] | 6.61% | 90/73 3.54% [-16.38%, 23.80%] | 0.3493 | 1 | underpowered |
| R-VOL:nhl:player_shots_on_goal:cv40 | cv40 | nhl:player_shots_on_goal | under | 2/2 (0) | -52.67% | -100.00% [-100.00%, -100.00%] | -100.00% | 2/2 -100.00% [-100.00%, -100.00%] | 1 | 1 | underpowered |
| R-DIST:nba:player_points:e03 | e03 | nba:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DIST:nba:player_points:e05 | e05 | nba:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DIST:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 3/3 (0) | -13.98% | -36.36% [-100.00%, 90.91%] | -33.33% | 3/3 -36.36% [-100.00%, 90.91%] | 1 | 1 | underpowered |
| R-DIST:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DIST:nba:player_assists:e03 | e03 | nba:player_assists | both | 306/209 (0) | 3.39% | 0.56% [-10.74%, 11.51%] | 3.17% | 306/209 0.56% [-10.74%, 11.51%] | 0.4599 | 1 | rejected |
| R-DIST:nba:player_assists:e05 | e05 | nba:player_assists | both | 25/25 (0) | 3.54% | 1.53% [-34.27%, 35.91%] | 3.53% | 25/25 1.53% [-34.27%, 35.91%] | 1 | 1 | underpowered |
| R-DIST:nba:player_threes:e03 | e03 | nba:player_threes | both | 593/305 (0) | 2.87% | -0.41% [-8.61%, 8.10%] | 2.35% | 593/305 -0.41% [-8.61%, 8.10%] | 0.5385 | 1 | rejected |
| R-DIST:nba:player_threes:e05 | e05 | nba:player_threes | both | 60/46 (0) | -1.08% | -10.19% [-28.95%, 8.08%] | -7.63% | 60/46 -10.19% [-28.95%, 8.08%] | 0.8502 | 1 | underpowered |
| R-DIST:nfl:player_reception_yds:e03 | e03 | nfl:player_reception_yds | both | 548/248 (0) | -1.65% | -9.42% [-17.18%, -1.91%] | -7.96% | 106/79 11.25% [-5.36%, 27.63%] | 0.9919 | 1 | rejected |
| R-DIST:nfl:player_reception_yds:e05 | e05 | nfl:player_reception_yds | both | 185/111 (0) | -1.27% | -9.04% [-23.59%, 4.70%] | -6.99% | 8/8 19.51% [-52.27%, 89.02%] | 0.8887 | 1 | underpowered |
| R-DIST:nfl:player_receptions:e03 | e03 | nfl:player_receptions | both | 755/206 (0) | -1.57% | -9.91% [-16.09%, -3.68%] | -6.52% | 16/16 16.23% [-41.65%, 75.51%] | 0.9995 | 1 | rejected |
| R-DIST:nfl:player_receptions:e05 | e05 | nfl:player_receptions | both | 408/170 (0) | -2.52% | -12.27% [-20.84%, -3.56%] | -8.87% | 1/1 -100.00% [-100.00%, -100.00%] | 0.9977 | 1 | rejected |
| R-DIST:nfl:player_rush_yds:e03 | e03 | nfl:player_rush_yds | both | 290/225 (0) | 5.27% | 3.80% [-6.33%, 13.99%] | 5.04% | 139/112 9.70% [-5.26%, 24.58%] | 0.2352 | 1 | underpowered |
| R-DIST:nfl:player_rush_yds:e05 | e05 | nfl:player_rush_yds | both | 11/11 (0) | -22.33% | -49.68% [-100.00%, 0.65%] | -48.45% | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-DIST:nhl:player_points:e03 | e03 | nhl:player_points | both | 116/69 (0) | -3.02% | -14.00% [-34.42%, 6.47%] | -11.48% | 116/69 -14.00% [-34.42%, 6.47%] | 0.9043 | 1 | underpowered |
| R-DIST:nhl:player_points:e05 | e05 | nhl:player_points | both | 1/1 (0) | 37.22% | 48.08% [48.08%, 48.08%] | 50.00% | 1/1 48.08% [48.08%, 48.08%] | 1 | 1 | underpowered |
| R-DIST:nhl:player_shots_on_goal:e03 | e03 | nhl:player_shots_on_goal | both | 307/140 (0) | 1.85% | -2.00% [-13.83%, 9.91%] | 0.28% | 307/140 -2.00% [-13.83%, 9.91%] | 0.626 | 1 | rejected |
| R-DIST:nhl:player_shots_on_goal:e05 | e05 | nhl:player_shots_on_goal | both | 10/10 (0) | 10.62% | 13.28% [-45.44%, 71.32%] | 17.25% | 10/10 13.28% [-45.44%, 71.32%] | 1 | 1 | underpowered |
| R-BLOW:nba:player_points:e03 | e03 | nba:player_points | both | 845/283 (0) | 1.66% | -2.99% [-8.75%, 2.54%] | -0.45% | 192/87 -16.65% [-29.32%, -4.38%] | 0.849 | 1 | rejected |
| R-BLOW:nba:player_points:e05 | e05 | nba:player_points | both | 61/28 (0) | 9.33% | 10.26% [-11.46%, 31.49%] | 13.96% | 2/2 88.93% [86.96%, 90.91%] | 1 | 1 | underpowered |
| R-BLOW:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 4079/625 (0) | 0.65% | -5.27% [-8.00%, -2.55%] | -2.50% | 275/189 -3.11% [-14.74%, 8.09%] | 1 | 1 | rejected |
| R-BLOW:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 107/44 (0) | -4.41% | -15.73% [-35.73%, 2.36%] | -13.12% | 1/1 85.47% [85.47%, 85.47%] | 0.9366 | 1 | underpowered |
| R-BLOW:nba:player_assists:e03 | e03 | nba:player_assists | both | 490/180 (0) | -1.79% | -10.46% [-19.62%, -1.30%] | -8.61% | 20/13 -0.41% [-45.48%, 36.64%] | 0.9869 | 1 | rejected |
| R-BLOW:nba:player_assists:e05 | e05 | nba:player_assists | both | 83/52 (0) | 1.13% | -6.20% [-26.85%, 15.13%] | -4.52% | 0/0 — [—, —] | 0.7198 | 1 | underpowered |
| R-BLOW:nba:player_threes:e03 | e03 | nba:player_threes | both | 787/216 (0) | -2.52% | -11.48% [-18.87%, -3.80%] | -9.23% | 34/27 2.74% [-32.31%, 40.31%] | 0.9984 | 1 | rejected |
| R-BLOW:nba:player_threes:e05 | e05 | nba:player_threes | both | 117/51 (0) | -4.38% | -16.49% [-31.53%, -2.04%] | -13.66% | 0/0 — [—, —] | 0.9824 | 1 | underpowered |
| R-STALE:nba:player_points:e03 | e03 | nba:player_points | both | 289/201 (0) | 1.98% | -2.81% [-13.25%, 7.21%] | -0.30% | 289/201 -2.81% [-13.25%, 7.21%] | 0.7102 | 1 | underpowered |
| R-STALE:nba:player_points:e05 | e05 | nba:player_points | both | 69/64 (0) | -5.16% | -16.73% [-38.18%, 5.01%] | -14.62% | 69/64 -16.73% [-38.18%, 5.01%] | 0.9385 | 1 | underpowered |
| R-STALE:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 155/130 (0) | -3.12% | -11.56% [-26.06%, 2.76%] | -8.93% | 155/130 -11.56% [-26.06%, 2.76%] | 0.945 | 1 | underpowered |
| R-STALE:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 37/33 (0) | 4.36% | 3.26% [-26.18%, 33.89%] | 6.87% | 37/33 3.26% [-26.18%, 33.89%] | 0.4206 | 1 | underpowered |
| R-STALE:nba:player_assists:e03 | e03 | nba:player_assists | both | 479/288 (0) | 4.06% | 0.64% [-7.91%, 8.75%] | 2.96% | 479/288 0.64% [-7.91%, 8.75%] | 0.4398 | 1 | rejected |
| R-STALE:nba:player_assists:e05 | e05 | nba:player_assists | both | 207/165 (0) | 4.69% | 2.01% [-10.64%, 14.36%] | 4.52% | 207/165 2.01% [-10.64%, 14.36%] | 0.3666 | 1 | underpowered |
| R-STALE:nba:player_threes:e03 | e03 | nba:player_threes | both | 471/282 (0) | 1.22% | -4.34% [-12.84%, 4.12%] | -0.81% | 471/282 -4.34% [-12.84%, 4.12%] | 0.8382 | 1 | rejected |
| R-STALE:nba:player_threes:e05 | e05 | nba:player_threes | both | 109/96 (0) | 1.43% | -3.42% [-20.79%, 14.32%] | 0.65% | 109/96 -3.42% [-20.79%, 14.32%] | 0.6347 | 1 | underpowered |
| R-STALE:nfl:player_reception_yds:e03 | e03 | nfl:player_reception_yds | both | 11/8 (0) | 13.85% | 20.25% [-26.95%, 68.26%] | 21.51% | 11/8 20.25% [-26.95%, 68.26%] | 1 | 1 | underpowered |
| R-STALE:nfl:player_reception_yds:e05 | e05 | nfl:player_reception_yds | both | 4/4 (0) | 50.39% | 89.11% [87.54%, 90.50%] | 91.79% | 4/4 89.11% [87.54%, 90.50%] | 1 | 1 | underpowered |
| R-STALE:nfl:player_receptions:e03 | e03 | nfl:player_receptions | both | 46/42 (0) | 3.28% | 1.64% [-27.87%, 32.68%] | 4.45% | 46/42 1.64% [-27.87%, 32.68%] | 0.4583 | 1 | underpowered |
| R-STALE:nfl:player_receptions:e05 | e05 | nfl:player_receptions | both | 14/14 (0) | 0.99% | 3.04% [-52.00%, 58.85%] | 6.19% | 14/14 3.04% [-52.00%, 58.85%] | 1 | 1 | underpowered |
| R-STALE:nfl:player_rush_yds:e03 | e03 | nfl:player_rush_yds | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-STALE:nfl:player_rush_yds:e05 | e05 | nfl:player_rush_yds | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-STALE:nhl:player_points:e03 | e03 | nhl:player_points | both | 93/37 (0) | 5.47% | 3.46% [-18.71%, 25.46%] | 5.67% | 93/37 3.46% [-18.71%, 25.46%] | 0.3878 | 1 | underpowered |
| R-STALE:nhl:player_points:e05 | e05 | nhl:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-STALE:nhl:player_shots_on_goal:e03 | e03 | nhl:player_shots_on_goal | both | 11/9 (0) | -5.36% | -14.22% [-60.10%, 38.21%] | -13.42% | 11/9 -14.22% [-60.10%, 38.21%] | 1 | 1 | underpowered |
| R-STALE:nhl:player_shots_on_goal:e05 | e05 | nhl:player_shots_on_goal | both | 6/5 (0) | -9.91% | -21.04% [-72.58%, 30.49%] | -20.48% | 6/5 -21.04% [-72.58%, 30.49%] | 1 | 1 | underpowered |
| R-ROLE:nba:player_points:e03 | e03 | nba:player_points | both | 966/567 (0) | 0.48% | -5.45% [-11.13%, 0.29%] | -2.80% | 287/206 -10.51% [-21.56%, 0.10%] | 0.9694 | 1 | rejected |
| R-ROLE:nba:player_points:e05 | e05 | nba:player_points | both | 143/119 (0) | 1.89% | -2.87% [-16.82%, 11.26%] | 0.44% | 6/6 -6.48% [-69.78%, 58.30%] | 0.6621 | 1 | underpowered |
| R-ROLE:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 2490/611 (0) | 2.09% | -2.07% [-5.62%, 1.52%] | 0.54% | 246/178 12.94% [0.29%, 25.58%] | 0.8688 | 1 | rejected |
| R-ROLE:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 7/6 (0) | -6.19% | -23.37% [-100.00%, 40.71%] | -22.41% | 7/6 -23.37% [-100.00%, 40.71%] | 1 | 1 | underpowered |
| R-ROLE:nba:player_assists:e03 | e03 | nba:player_assists | both | 155/132 (0) | 0.43% | -4.53% [-20.55%, 11.09%] | -2.78% | 147/125 -5.20% [-21.67%, 10.93%] | 0.7087 | 1 | underpowered |
| R-ROLE:nba:player_assists:e05 | e05 | nba:player_assists | both | 5/5 (0) | -46.27% | -100.00% [-100.00%, -100.00%] | -100.00% | 5/5 -100.00% [-100.00%, -100.00%] | 1 | 1 | underpowered |
| R-ROLE:nba:player_threes:e03 | e03 | nba:player_threes | both | 1001/600 (0) | 3.94% | 1.89% [-4.63%, 8.36%] | 4.39% | 450/294 5.41% [-4.10%, 14.71%] | 0.2845 | 1 | rejected |
| R-ROLE:nba:player_threes:e05 | e05 | nba:player_threes | both | 21/20 (0) | -11.74% | -32.68% [-67.04%, 4.02%] | -30.44% | 7/7 -21.76% [-78.20%, 48.09%] | 1 | 1 | underpowered |
| R-ROLE:nfl:player_reception_yds:e03 | e03 | nfl:player_reception_yds | both | 313/169 (0) | -0.55% | -7.64% [-17.71%, 2.53%] | -5.78% | 14/14 18.77% [-32.83%, 60.54%] | 0.9327 | 1 | rejected |
| R-ROLE:nfl:player_reception_yds:e05 | e05 | nfl:player_reception_yds | both | 60/53 (0) | 6.36% | 4.94% [-19.99%, 29.80%] | 7.81% | 2/2 74.63% [64.52%, 84.75%] | 0.3565 | 1 | underpowered |
| R-ROLE:nfl:player_receptions:e03 | e03 | nfl:player_receptions | both | 229/148 (0) | -0.70% | -7.72% [-20.50%, 5.10%] | -4.64% | 42/32 -1.06% [-35.41%, 33.84%] | 0.8796 | 1 | underpowered |
| R-ROLE:nfl:player_receptions:e05 | e05 | nfl:player_receptions | both | 54/52 (0) | -3.76% | -16.01% [-41.92%, 10.11%] | -13.53% | 10/10 -29.27% [-81.53%, 25.01%] | 0.8875 | 1 | underpowered |
| R-ROLE:nfl:player_rush_yds:e03 | e03 | nfl:player_rush_yds | both | 240/161 (0) | -0.25% | -6.55% [-17.87%, 4.75%] | -5.43% | 202/127 -6.70% [-18.98%, 5.84%] | 0.8746 | 1 | underpowered |
| R-ROLE:nfl:player_rush_yds:e05 | e05 | nfl:player_rush_yds | both | 4/4 (0) | -0.40% | -7.24% [-100.00%, 85.53%] | -4.74% | 2/2 -6.14% [-100.00%, 87.72%] | 1 | 1 | underpowered |
| R-ROLE:nhl:player_points:e03 | e03 | nhl:player_points | both | 930/214 (0) | 0.83% | -4.79% [-11.42%, 2.11%] | -3.08% | 435/119 -2.63% [-11.78%, 6.62%] | 0.9214 | 1 | rejected |
| R-ROLE:nhl:player_points:e05 | e05 | nhl:player_points | both | 347/150 (0) | 3.08% | 0.79% [-9.80%, 11.54%] | 2.68% | 124/64 5.31% [-10.68%, 21.50%] | 0.4377 | 1 | rejected |
| R-ROLE:nhl:player_shots_on_goal:e03 | e03 | nhl:player_shots_on_goal | both | 383/183 (0) | 2.88% | -0.93% [-10.23%, 8.35%] | 1.39% | 138/94 2.87% [-13.60%, 19.63%] | 0.576 | 1 | rejected |
| R-ROLE:nhl:player_shots_on_goal:e05 | e05 | nhl:player_shots_on_goal | both | 66/50 (0) | -1.14% | -8.29% [-29.99%, 13.17%] | -5.96% | 0/0 — [—, —] | 0.7821 | 1 | underpowered |
| R-RINK:nhl:player_points:e03 | e03 | nhl:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-RINK:nhl:player_points:e05 | e05 | nhl:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-RINK:nhl:player_shots_on_goal:e03 | e03 | nhl:player_shots_on_goal | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-RINK:nhl:player_shots_on_goal:e05 | e05 | nhl:player_shots_on_goal | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nba:player_points:e03 | e03 | nba:player_points | both | 994/506 (0) | 3.84% | 0.91% [-4.59%, 6.48%] | 3.62% | 781/348 0.21% [-6.01%, 6.17%] | 0.3717 | 1 | rejected |
| R-LADDER:nba:player_points:e05 | e05 | nba:player_points | both | 250/191 (0) | 6.22% | 5.25% [-6.62%, 16.58%] | 8.55% | 173/129 9.03% [-4.94%, 23.01%] | 0.18 | 1 | underpowered |
| R-LADDER:nba:player_rebounds:e03 | e03 | nba:player_rebounds | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nba:player_rebounds:e05 | e05 | nba:player_rebounds | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nba:player_assists:e03 | e03 | nba:player_assists | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nba:player_assists:e05 | e05 | nba:player_assists | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nba:player_threes:e03 | e03 | nba:player_threes | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nba:player_threes:e05 | e05 | nba:player_threes | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nfl:player_reception_yds:e03 | e03 | nfl:player_reception_yds | both | 92/81 (0) | 9.90% | 12.73% [-6.74%, 31.62%] | 14.67% | 30/27 0.56% [-34.97%, 35.20%] | 0.0987 | 1 | underpowered |
| R-LADDER:nfl:player_reception_yds:e05 | e05 | nfl:player_reception_yds | both | 9/9 (0) | 16.75% | 25.79% [-37.24%, 87.61%] | 27.37% | 1/1 86.96% [86.96%, 86.96%] | 1 | 1 | underpowered |
| R-LADDER:nfl:player_receptions:e03 | e03 | nfl:player_receptions | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nfl:player_receptions:e05 | e05 | nfl:player_receptions | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nfl:player_rush_yds:e03 | e03 | nfl:player_rush_yds | both | 225/147 (0) | -1.09% | -8.37% [-19.85%, 3.15%] | -6.18% | 225/147 -8.37% [-19.85%, 3.15%] | 0.9248 | 1 | underpowered |
| R-LADDER:nfl:player_rush_yds:e05 | e05 | nfl:player_rush_yds | both | 94/84 (0) | -4.77% | -15.26% [-33.80%, 3.68%] | -12.75% | 94/84 -15.26% [-33.80%, 3.68%] | 0.9463 | 1 | underpowered |
| R-LADDER:nhl:player_points:e03 | e03 | nhl:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nhl:player_points:e05 | e05 | nhl:player_points | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nhl:player_shots_on_goal:e03 | e03 | nhl:player_shots_on_goal | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-LADDER:nhl:player_shots_on_goal:e05 | e05 | nhl:player_shots_on_goal | both | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_points:j02 | j02 | nba:player_points | over | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_points:j05 | j05 | nba:player_points | over | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_rebounds:j02 | j02 | nba:player_rebounds | over | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_rebounds:j05 | j05 | nba:player_rebounds | over | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_assists:j02 | j02 | nba:player_assists | over | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_assists:j05 | j05 | nba:player_assists | over | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_threes:j02 | j02 | nba:player_threes | over | 6/3 (0) | 15.03% | 73.25% [-100.00%, 453.50%] | 79.13% | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nba:player_threes:j05 | j05 | nba:player_threes | over | 0/0 (0) | — | — [—, —] | — | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nhl:player_points:j02 | j02 | nhl:player_points | over | 197/126 (0) | -1.79% | -25.92% [-48.07%, -1.40%] | -23.09% | 174/106 -19.98% [-45.15%, 7.24%] | 0.9896 | 1 | underpowered |
| R-JOINT:nhl:player_points:j05 | j05 | nhl:player_points | over | 39/36 (0) | 2.90% | -0.46% [-52.33%, 60.55%] | 2.53% | 39/36 -0.46% [-52.33%, 60.55%] | 0.5012 | 1 | underpowered |
| R-JOINT:nhl:player_shots_on_goal:j02 | j02 | nhl:player_shots_on_goal | over | 2/2 (0) | -26.75% | -100.00% [-100.00%, -100.00%] | -100.00% | 0/0 — [—, —] | 1 | 1 | underpowered |
| R-JOINT:nhl:player_shots_on_goal:j05 | j05 | nhl:player_shots_on_goal | over | 2/2 (0) | -26.75% | -100.00% [-100.00%, -100.00%] | -100.00% | 0/0 — [—, —] | 1 | 1 | underpowered |

Descriptive proper scores use all nonpush OOS predictions, before edge/EV filtering; lower log loss is better. Threshold variants share predictions.

| Model / market | N | Model log loss | Consensus log loss | Model Brier | Consensus Brier | Distribution CRPS |
|---|---:|---:|---:|---:|---:|---:|
| R-NBA nba player_points | 6498 | 0.692626 | 0.692138 | 0.249734 | 0.249493 | 3.738221 |
| R-NBA nba player_rebounds | 6352 | 0.684938 | 0.686012 | 0.245917 | 0.246452 | 1.485021 |
| R-NBA nba player_assists | 5828 | 0.682974 | 0.682353 | 0.244936 | 0.244630 | 1.116738 |
| R-NBA nba player_threes | 5649 | 0.673333 | 0.673998 | 0.240276 | 0.240601 | 0.752861 |
| R-NHL nhl player_points | 3611 | 0.658384 | 0.653797 | 0.233174 | 0.231101 | 0.379404 |
| R-NHL nhl player_shots_on_goal | 2977 | 0.685052 | 0.685503 | 0.245972 | 0.246209 | 0.838022 |
| R-NFL nfl player_reception_yds | 4302 | 0.691486 | 0.692442 | 0.249168 | 0.249656 | 15.129532 |
| R-NFL nfl player_receptions | 4112 | 0.681092 | 0.680293 | 0.244001 | 0.243629 | 1.136822 |
| R-NFL nfl player_rush_yds | 2036 | 0.686572 | 0.685254 | 0.246997 | 0.246396 | 15.037514 |
| R-DVP nba player_points | 6498 | 0.692074 | 0.692138 | 0.249460 | 0.249493 | 3.738221 |
| R-DVP nba player_rebounds | 6352 | 0.685587 | 0.686012 | 0.246242 | 0.246452 | 1.485021 |
| R-DVP nba player_assists | 5828 | 0.681984 | 0.682353 | 0.244446 | 0.244630 | 1.116738 |
| R-DVP nba player_threes | 5649 | 0.672675 | 0.673998 | 0.239964 | 0.240601 | 0.752861 |
| R-DVP nfl player_reception_yds | 4200 | 0.694547 | 0.692384 | 0.250703 | 0.249627 | 15.129532 |
| R-DVP nfl player_receptions | 4016 | 0.681164 | 0.680560 | 0.244065 | 0.243760 | 1.136736 |
| R-DVP nfl player_rush_yds | 1974 | 0.683784 | 0.684922 | 0.245691 | 0.246240 | 15.033590 |
| R-DVP nhl player_points | 3611 | 0.653370 | 0.653797 | 0.230939 | 0.231101 | 0.379404 |
| R-DVP nhl player_shots_on_goal | 2977 | 0.685405 | 0.685503 | 0.246164 | 0.246209 | 0.838022 |
| R-PACE nba player_points | 6498 | 0.691895 | 0.692138 | 0.249371 | 0.249493 | 3.738221 |
| R-PACE nba player_rebounds | 6352 | 0.685450 | 0.686012 | 0.246174 | 0.246452 | 1.485021 |
| R-PACE nba player_assists | 5828 | 0.682011 | 0.682353 | 0.244460 | 0.244630 | 1.116738 |
| R-PACE nba player_threes | 5649 | 0.673243 | 0.673998 | 0.240234 | 0.240601 | 0.752861 |
| R-VOL nba player_points | 13176 | 0.691449 | 0.691703 | 0.249152 | 0.249277 | 3.749675 |
| R-VOL nba player_rebounds | 12929 | 0.686068 | 0.685837 | 0.246481 | 0.246364 | 1.489351 |
| R-VOL nba player_assists | 12235 | 0.682004 | 0.682579 | 0.244467 | 0.244755 | 1.094170 |
| R-VOL nba player_threes | 11664 | 0.670371 | 0.671021 | 0.238949 | 0.239247 | 0.751913 |
| R-VOL nfl player_reception_yds | 4200 | 0.693165 | 0.692384 | 0.250017 | 0.249627 | 15.129532 |
| R-VOL nfl player_receptions | 4015 | 0.681125 | 0.680483 | 0.244035 | 0.243722 | 1.136822 |
| R-VOL nfl player_rush_yds | 1973 | 0.684577 | 0.684917 | 0.246098 | 0.246239 | 15.037514 |
| R-VOL nhl player_points | 5099 | 0.660572 | 0.660895 | 0.234301 | 0.234489 | 0.393669 |
| R-VOL nhl player_shots_on_goal | 4357 | 0.685307 | 0.685718 | 0.246101 | 0.246308 | 0.848325 |
| R-DIST nba player_points | 6498 | 0.691989 | 0.692138 | 0.249418 | 0.249493 | 3.738221 |
| R-DIST nba player_rebounds | 6352 | 0.685562 | 0.686012 | 0.246230 | 0.246452 | 1.485021 |
| R-DIST nba player_assists | 5828 | 0.682054 | 0.682353 | 0.244484 | 0.244630 | 1.116738 |
| R-DIST nba player_threes | 5649 | 0.673854 | 0.673998 | 0.240537 | 0.240601 | 0.752861 |
| R-DIST nfl player_reception_yds | 4200 | 0.692604 | 0.692384 | 0.249734 | 0.249627 | 15.129532 |
| R-DIST nfl player_receptions | 4016 | 0.682452 | 0.680560 | 0.244681 | 0.243760 | 1.136736 |
| R-DIST nfl player_rush_yds | 1974 | 0.683697 | 0.684922 | 0.245656 | 0.246240 | 15.033590 |
| R-DIST nhl player_points | 3611 | 0.653726 | 0.653797 | 0.231086 | 0.231101 | 0.379404 |
| R-DIST nhl player_shots_on_goal | 2977 | 0.685023 | 0.685503 | 0.245975 | 0.246209 | 0.838022 |
| R-BLOW nba player_points | 12982 | 0.691549 | 0.691628 | 0.249202 | 0.249241 | 3.752719 |
| R-BLOW nba player_rebounds | 12755 | 0.686461 | 0.685713 | 0.246676 | 0.246303 | 1.488970 |
| R-BLOW nba player_assists | 12057 | 0.682692 | 0.682657 | 0.244799 | 0.244793 | 1.095293 |
| R-BLOW nba player_threes | 11500 | 0.670519 | 0.670989 | 0.239021 | 0.239231 | 0.751748 |
| R-STALE nba player_points | 4592 | 0.691989 | 0.691760 | 0.249424 | 0.249310 | 3.855040 |
| R-STALE nba player_rebounds | 4527 | 0.684436 | 0.684824 | 0.245670 | 0.245859 | 1.487131 |
| R-STALE nba player_assists | 4139 | 0.679885 | 0.680251 | 0.243401 | 0.243597 | 1.138609 |
| R-STALE nba player_threes | 4039 | 0.673973 | 0.673921 | 0.240630 | 0.240586 | 0.775452 |
| R-STALE nfl player_reception_yds | 967 | 0.691485 | 0.692459 | 0.249173 | 0.249662 | 15.102502 |
| R-STALE nfl player_receptions | 884 | 0.682571 | 0.683003 | 0.244721 | 0.244927 | 1.105690 |
| R-STALE nfl player_rush_yds | 0 | — | — | — | — | — |
| R-STALE nhl player_points | 137 | 0.644771 | 0.657728 | 0.226193 | 0.232536 | 0.374709 |
| R-STALE nhl player_shots_on_goal | 142 | 0.658916 | 0.659450 | 0.233041 | 0.233320 | 0.732835 |
| R-ROLE nba player_points | 13176 | 0.691745 | 0.691703 | 0.249298 | 0.249277 | 3.749675 |
| R-ROLE nba player_rebounds | 12929 | 0.685848 | 0.685837 | 0.246373 | 0.246364 | 1.489351 |
| R-ROLE nba player_assists | 12235 | 0.682193 | 0.682579 | 0.244561 | 0.244755 | 1.094170 |
| R-ROLE nba player_threes | 11664 | 0.670043 | 0.671021 | 0.238787 | 0.239247 | 0.751913 |
| R-ROLE nfl player_reception_yds | 4200 | 0.692886 | 0.692384 | 0.249877 | 0.249627 | 15.129532 |
| R-ROLE nfl player_receptions | 4015 | 0.680778 | 0.680483 | 0.243861 | 0.243722 | 1.136822 |
| R-ROLE nfl player_rush_yds | 1973 | 0.683843 | 0.684917 | 0.245724 | 0.246239 | 15.037514 |
| R-ROLE nhl player_points | 5099 | 0.660736 | 0.660895 | 0.234441 | 0.234489 | 0.393669 |
| R-ROLE nhl player_shots_on_goal | 4357 | 0.685759 | 0.685718 | 0.246325 | 0.246308 | 0.848325 |
| R-RINK nhl player_points | 0 | — | — | — | — | — |
| R-RINK nhl player_shots_on_goal | 0 | — | — | — | — | — |
| R-LADDER nba player_points | 2938 | 0.689259 | 0.691267 | 0.248058 | 0.249061 | 4.143192 |
| R-LADDER nba player_rebounds | 0 | — | — | — | — | — |
| R-LADDER nba player_assists | 0 | — | — | — | — | — |
| R-LADDER nba player_threes | 0 | — | — | — | — | — |
| R-LADDER nfl player_reception_yds | 2113 | 0.693333 | 0.692699 | 0.250093 | 0.249776 | 16.968588 |
| R-LADDER nfl player_receptions | 0 | — | — | — | — | — |
| R-LADDER nfl player_rush_yds | 604 | 0.698640 | 0.692802 | 0.252722 | 0.249827 | 18.102614 |
| R-LADDER nhl player_points | 0 | — | — | — | — | — |
| R-LADDER nhl player_shots_on_goal | 0 | — | — | — | — | — |
| R-JOINT nba player_points | 6002 | 0.530475 | 0.532009 | 0.173220 | 0.173774 | — |
| R-JOINT nba player_rebounds | 5924 | 0.530470 | 0.529990 | 0.173517 | 0.173339 | — |
| R-JOINT nba player_assists | 5578 | 0.523791 | 0.524801 | 0.171036 | 0.171339 | — |
| R-JOINT nba player_threes | 5243 | 0.497595 | 0.499279 | 0.159901 | 0.160466 | — |
| R-JOINT nhl player_points | 1978 | 0.526708 | 0.524688 | 0.173169 | 0.172455 | — |
| R-JOINT nhl player_shots_on_goal | 1874 | 0.536096 | 0.536275 | 0.176099 | 0.176135 | — |
