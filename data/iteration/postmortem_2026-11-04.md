# Miss post-mortem — 2026-11-04 PT

Counterfactual calibrator trained only before 2026-11-04; Model is archived raw probability. Book is explicit captured market_nv only; saved book_nb is derived and separate. Live p/q are separate, excluded from pregame calibration.

Confirmed retained receipts only. All delivered Dabble slips are real bets per Blaine; see dabble_2026-11-05/dabble_slips_summary.json. Missing stakes/adjusted payouts remain unknown.

No distribution/selector change promoted. Earlier-slate forensics cutoff repaired; R14 and revised-player-prior candidates fail OOS/price gates. Repeated-leg rates are descriptive, not independent trials.

## Kalshi receipt and near-miss forensics

| Ticket | Live | Legs | W / L / other | Official | Stake | Return |
|---|---|---:|---|---|---:|---:|
| kalshi_nfl_n1000_2026-11-01_receipt | False | 39 | 28 / 11 / 0 | no | $1.8667 | 0.0 |
| kalshi_nfl_n250_2026-11-01_receipt | False | 31 | 21 / 10 / 0 | no | $1.9423 | 0.0 |
| kalshi_nfl_n500_2026-11-01_receipt | False | 37 | 27 / 10 / 0 | no | $1.8966 | 0.0 |

## pregame leg-type bust rates

Ticket instances: 0, {}; distinct contracts: 0. Repeated exposures are dependent.

| Sport / market / side | N | Busts | Actual bust % | Model expected bust % |
|---|---:|---:|---:|---:|

## live leg-type bust rates

Ticket instances: 0, {}; distinct contracts: 0. Repeated exposures are dependent.

| Sport / market / side | N | Busts | Actual bust % | Model expected bust % |
|---|---:|---:|---:|---:|

## confident_pregame_80plus

{"n": 64, "results": {"win": 52, "null": 4, "loss": 8}, "miss_causes": {"noise": 5, "minutes/TOI": 3}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Anfernee Simons / PROP:player_points_rebounds_assists / over 11.5 | 88.9% | 73.9% | — | 1.0 | noise | One outcome does not prove a systematic cause. |
| Brice Sensabaugh / PROP:player_points / over 7.5 | 83.7% | 51.8% | 52.2% | 6.0 | minutes/TOI | Observed 12.0 versus strictly earlier-slate mean 15.3; association only. |
| Derrick White / PROP:player_points / under 17.5 | 80.8% | 62.8% | 50.7% | 24.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 29.0; association only. |
| Ausar Thompson / PROP:player_rebounds / under 10.5 | 91.6% | 87.2% | 89.5% | 17.0 | noise | One outcome does not prove a systematic cause. |
| Joel Embiid / PROP:player_rebounds / under 11.5 | 82.8% | 83.1% | 86.5% | 15.0 | noise | One outcome does not prove a systematic cause. |
| Onyeka Okongwu / PROP:player_rebounds / under 11.5 | 90.2% | 81.5% | 80.9% | 16.0 | noise | One outcome does not prove a systematic cause. |
| Michael Porter Jr. / PROP:player_rebounds / under 8.5 | 80.3% | 77.5% | 78.4% | 10.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.4; association only. |
| Jaden McDaniels / PROP:player_rebounds / under 7.5 | 83.2% | 80.0% | 81.5% | 8.0 | noise | One outcome does not prove a systematic cause. |

## confident_frozen_v1_80plus

{"n": 1, "results": {"win": 1}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## best20

{"n": 20, "results": {"loss": 8, "win": 12}, "miss_causes": {"noise": 6, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Onyeka Okongwu / PROP:player_assists / under 3.5 | 75.9% | 72.4% | 71.1% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Anfernee Simons / PROP:player_threes / over 1.5 | 73.5% | 58.5% | 59.2% | 0.0 | noise | One outcome does not prove a systematic cause. |
| Keyonte George / PROP:player_assists / under 6.5 | 77.0% | 65.9% | 58.5% | 9.0 | minutes/TOI | Observed 44.0 versus strictly earlier-slate mean 30.7; association only. |
| Isaiah Hartenstein / PROP:player_assists / under 3.5 | 67.9% | 62.4% | 55.8% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Dyson Daniels / PROP:player_assists / under 5.5 | 70.6% | 64.7% | 59.0% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Onyeka Okongwu / PROP:player_rebounds / under 9.5 | 79.6% | 69.9% | 64.8% | 16.0 | noise | One outcome does not prove a systematic cause. |
| Meleek Thomas / PROP:player_threes / under 2.5 | 69.6% | 65.1% | 60.1% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Michael Porter Jr. / PROP:player_points_rebounds_assists / under 29.5 | 59.5% | 58.2% | 51.1% | 36.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.4; association only. |

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## all_frozen_less_contracts

{"n": 220, "results": {"loss": 95, "win": 115, "null": 7, "void": 3}, "miss_causes": {"noise": 55, "minutes/TOI": 40}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Onyeka Okongwu / PROP:player_assists / under 3.5 | 75.9% | 72.4% | 71.1% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Onyeka Okongwu / PROP:player_rebounds / under 9.5 | 79.6% | 69.9% | 64.8% | 16.0 | noise | One outcome does not prove a systematic cause. |
| Aaron Nesmith / PROP:player_points_rebounds_assists / under 18.5 | 66.4% | 66.7% | — | 20.0 | minutes/TOI | Observed 30.0 versus strictly earlier-slate mean 23.0; association only. |
| Shai Gilgeous-Alexander / PROP:player_threes / under 2.5 | 70.0% | 66.2% | 62.0% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Keyonte George / PROP:player_assists / under 6.5 | 77.0% | 65.9% | 58.5% | 9.0 | minutes/TOI | Observed 44.0 versus strictly earlier-slate mean 30.7; association only. |
| Kenrich Williams / PROP:player_points_rebounds_assists / under 15.5 | 63.0% | 65.2% | — | 19.0 | minutes/TOI | Observed 29.0 versus strictly earlier-slate mean 17.7; association only. |
| Meleek Thomas / PROP:player_threes / under 2.5 | 69.6% | 65.1% | 60.1% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Kenrich Williams / PROP:player_threes / under 1.5 | 68.1% | 64.8% | 60.1% | 3.0 | minutes/TOI | Observed 29.0 versus strictly earlier-slate mean 17.7; association only. |
| Dyson Daniels / PROP:player_assists / under 5.5 | 70.6% | 64.7% | 59.0% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Kyshawn George / PROP:player_assists / under 4.5 | 61.5% | 64.4% | 61.8% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiah Fears / PROP:player_rebounds / under 4.5 | 52.6% | 63.9% | 63.8% | 6.0 | minutes/TOI | Observed 34.0 versus strictly earlier-slate mean 27.1; association only. |
| Isaiah Hartenstein / PROP:player_assists / under 3.5 | 67.9% | 62.4% | 55.8% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Dyson Daniels / PROP:player_rebounds / under 6.5 | 60.6% | 62.3% | 58.3% | 16.0 | noise | One outcome does not prove a systematic cause. |
| Mario Hezonja / PROP:player_points_rebounds_assists / under 15.5 | 55.0% | 61.8% | — | 21.0 | minutes/TOI | Observed 23.0 versus strictly earlier-slate mean 19.3; association only. |
| Mario Hezonja / PROP:player_threes / under 1.5 | 64.0% | 61.7% | 56.0% | 2.0 | minutes/TOI | Observed 23.0 versus strictly earlier-slate mean 19.3; association only. |
| Jaylen Brown / PROP:player_threes / under 1.5 | 49.0% | 61.2% | 60.1% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Duncan Robinson / PROP:player_threes / under 3.5 | 52.8% | 60.9% | 58.3% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Lauri Markkanen / PROP:player_threes / under 2.5 | 63.3% | 60.7% | 54.5% | 5.0 | minutes/TOI | Observed 39.0 versus strictly earlier-slate mean 29.0; association only. |
| Alex Sarr / PROP:player_rebounds / under 6.5 | 53.1% | 60.7% | 58.0% | 9.0 | noise | One outcome does not prove a systematic cause. |
| Donovan Mitchell / PROP:player_threes / under 2.5 | 61.9% | 60.5% | 54.5% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Michael Porter Jr. / PROP:player_rebounds / under 6.5 | 60.7% | 60.2% | 54.4% | 10.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.4; association only. |
| Michael Porter Jr. / PROP:player_points / under 21.5 | 62.5% | 60.1% | 53.5% | 26.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.4; association only. |
| Onyeka Okongwu / PROP:player_threes / under 1.5 | 59.6% | 60.0% | 54.5% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Pascal Siakam / PROP:player_threes / under 1.5 | 63.2% | 59.5% | 52.2% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Ajay Mitchell / PROP:player_points / under 18.5 | 66.2% | 59.5% | 51.1% | 23.0 | minutes/TOI | Observed 32.0 versus strictly earlier-slate mean 27.5; association only. |
| Ausar Thompson / PROP:player_rebounds / under 6.5 | 62.2% | 59.5% | 52.5% | 17.0 | noise | One outcome does not prove a systematic cause. |
| Naz Reid / PROP:player_rebounds / under 7.5 | 62.4% | 59.2% | 52.0% | 9.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 28.9; association only. |
| Cade Cunningham / PROP:player_rebounds / under 5.5 | 60.6% | 59.2% | 52.6% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Naz Reid / PROP:player_points / under 15.5 | 64.2% | 59.2% | 51.3% | 28.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 28.9; association only. |
| LeBron James / PROP:player_assists / under 6.5 | 46.1% | 59.0% | 57.1% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Zion Williamson / PROP:player_points / under 21.5 | 56.9% | 58.9% | 53.4% | 23.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.3; association only. |
| Tyrese Maxey / PROP:player_threes / under 2.5 | 60.0% | 58.9% | 52.2% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Nolan Traore / PROP:player_threes / under 1.5 | 49.1% | 58.9% | 56.0% | 2.0 | minutes/TOI | Observed 27.0 versus strictly earlier-slate mean 21.4; association only. |
| Ausar Thompson / PROP:player_points / under 10.5 | 56.5% | 58.2% | 52.2% | 11.0 | noise | One outcome does not prove a systematic cause. |
| Alexandre Sarr / PROP:player_rebounds / under 6.5 | 53.1% | 58.2% | 53.4% | 9.0 | noise | One outcome does not prove a systematic cause. |
| Michael Porter Jr. / PROP:player_points_rebounds_assists / under 29.5 | 59.5% | 58.2% | 51.1% | 36.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.4; association only. |
| AJ Dybantsa / PROP:player_rebounds / under 5.5 | 52.9% | 58.1% | 53.3% | 6.0 | noise | One outcome does not prove a systematic cause. |
| Nickeil Alexander-Walker / PROP:player_points / under 21.5 | 60.2% | 58.1% | 50.7% | 26.0 | noise | One outcome does not prove a systematic cause. |
| Cedric Coward / PROP:player_points / under 13.5 | 53.8% | 58.0% | 52.8% | 23.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 28.7; association only. |
| James Harden / PROP:player_threes / under 2.5 | 51.9% | 57.9% | 53.4% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Shai Gilgeous-Alexander / PROP:player_points_rebounds_assists / under 42.5 | 57.8% | 57.8% | 51.1% | 54.0 | noise | One outcome does not prove a systematic cause. |
| Noah Clowney / PROP:player_points / under 6.5 | 46.4% | 57.7% | 54.7% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Kenrich Williams / PROP:player_points / under 7.5 | 57.6% | 57.6% | 50.8% | 13.0 | minutes/TOI | Observed 29.0 versus strictly earlier-slate mean 17.7; association only. |
| Donovan Mitchell / PROP:player_points / under 22.5 | 55.0% | 57.4% | 51.4% | 27.0 | noise | One outcome does not prove a systematic cause. |
| Cedric Coward / PROP:player_points_rebounds_assists / under 23.5 | 48.9% | 57.4% | 53.4% | 36.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 28.7; association only. |
| Cade Cunningham / PROP:player_assists / under 8.5 | 44.7% | 57.2% | 54.5% | 11.0 | noise | One outcome does not prove a systematic cause. |
| Nolan Traore / PROP:player_points_rebounds_assists / under 17.5 | 53.7% | 57.0% | 51.1% | 22.0 | minutes/TOI | Observed 27.0 versus strictly earlier-slate mean 21.4; association only. |
| Aaron Nesmith / PROP:player_points / under 12.5 | 49.7% | 56.4% | 51.4% | 16.0 | minutes/TOI | Observed 30.0 versus strictly earlier-slate mean 23.0; association only. |
| Mario Hezonja / PROP:player_rebounds / under 4.5 | 44.8% | 55.9% | 52.1% | 8.0 | minutes/TOI | Observed 23.0 versus strictly earlier-slate mean 19.3; association only. |
| Jeremiah Fears / PROP:player_points_rebounds_assists / under 22.5 | 47.3% | 55.8% | 51.1% | 27.0 | minutes/TOI | Observed 34.0 versus strictly earlier-slate mean 27.1; association only. |
| Jerami Grant / PROP:player_threes / under 1.5 | 42.8% | 55.6% | 52.2% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Tyrese Maxey / PROP:player_assists / under 4.5 | 41.7% | 55.5% | 52.5% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Saddiq Bey / PROP:player_threes / under 1.5 | 40.7% | 55.2% | 52.2% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Joel Embiid / PROP:player_points / under 19.5 | 35.2% | 54.9% | 53.7% | 26.0 | noise | One outcome does not prove a systematic cause. |
| Ace Bailey / PROP:player_points / under 13.5 | 40.3% | 54.6% | 51.5% | 15.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 30.0; association only. |
| Jaylen Brown / PROP:player_points / under 19.5 | 36.7% | 53.2% | 50.2% | 30.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiah Fears / PROP:player_points / under 14.5 | 32.0% | 52.7% | 51.1% | 19.0 | minutes/TOI | Observed 34.0 versus strictly earlier-slate mean 27.1; association only. |
| LeBron James / PROP:player_points_rebounds_assists / under 28.5 | 26.8% | 52.1% | 52.2% | 31.0 | noise | One outcome does not prove a systematic cause. |
| Jaylen Brown / PROP:player_points_rebounds_assists / under 29.5 | 28.8% | 52.0% | 51.1% | 38.0 | noise | One outcome does not prove a systematic cause. |
| Herbert Jones / PROP:player_rebounds / under 3.5 | 56.8% | 64.7% | 63.8% | 5.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 22.1; association only. |
| Brook Lopez / PROP:player_points_rebounds_assists / under 17.5 | 72.2% | 69.3% | — | 29.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 22.0; association only. |
| Rui Hachimura / PROP:player_points_rebounds_assists / under 22.5 | 68.1% | 67.4% | — | 37.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 30.0; association only. |
| Keaton Wagler / PROP:player_threes / under 1.5 | 62.4% | 64.9% | — | 3.0 | noise | One outcome does not prove a systematic cause. |
| Brook Lopez / PROP:player_rebounds / under 5.5 | 62.5% | 63.6% | 60.1% | 8.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 22.0; association only. |
| Jaden McDaniels / PROP:player_rebounds / under 5.5 | 63.1% | 62.7% | 58.1% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Giannis Antetokounmpo / PROP:player_rebounds / under 12.5 | 61.5% | 62.5% | 58.3% | 14.0 | minutes/TOI | Observed 41.0 versus strictly earlier-slate mean 31.9; association only. |
| Derrick Jones Jr. / PROP:player_threes / under 1.5 | 61.3% | 62.5% | 58.3% | 2.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 28.8; association only. |
| Jonathan Kuminga / PROP:player_threes / under 1.5 | 58.3% | 62.4% | 59.2% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Derrick Jones Jr. / PROP:player_points_rebounds_assists / under 17.5 | 55.8% | 62.1% | — | 21.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 28.8; association only. |
| Rui Hachimura / PROP:player_points / under 15.5 | 70.7% | 61.8% | 53.7% | 21.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 30.0; association only. |
| Miles Bridges / PROP:player_rebounds / under 6.5 | 60.1% | 61.2% | 56.4% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Fred VanVleet / PROP:player_threes / under 2.5 | 60.0% | 60.9% | 56.0% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Bam Adebayo / PROP:player_rebounds / under 9.5 | 61.9% | 59.9% | 53.5% | 10.0 | minutes/TOI | Observed 41.0 versus strictly earlier-slate mean 31.4; association only. |
| Jonathan Kuminga / PROP:player_rebounds / under 5.5 | 55.3% | 59.7% | 55.5% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Dillon Brooks / PROP:player_points_rebounds_assists / under 22.5 | 64.1% | 59.7% | 52.2% | 23.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 29.8; association only. |
| Ayo Dosunmu / PROP:player_assists / under 4.5 | 60.0% | 59.6% | 53.6% | 6.0 | noise | One outcome does not prove a systematic cause. |
| Donovan Clingan / PROP:player_points / under 11.5 | 56.6% | 59.4% | 54.5% | 24.0 | minutes/TOI | Observed 29.0 versus strictly earlier-slate mean 24.0; association only. |
| Amen Thompson / PROP:player_rebounds / under 6.5 | 61.4% | 59.1% | 52.1% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Damian Lillard / PROP:player_points / under 21.5 | 63.4% | 58.9% | 51.1% | 25.0 | noise | One outcome does not prove a systematic cause. |
| Jonathan Kuminga / PROP:player_points / under 14.5 | 62.8% | 58.9% | 51.3% | 16.0 | noise | One outcome does not prove a systematic cause. |
| Fred VanVleet / PROP:player_points / under 12.5 | 56.9% | 58.8% | 53.1% | 18.0 | noise | One outcome does not prove a systematic cause. |
| Nikola Jokic / PROP:player_points / under 25.5 | 62.1% | 58.5% | 50.9% | 32.0 | noise | One outcome does not prove a systematic cause. |
| Trevon Brazile / PROP:player_rebounds / under 4.5 | 44.4% | 58.5% | 56.9% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Derrick Jones Jr. / PROP:player_points / under 10.5 | 58.8% | 58.5% | 51.9% | 12.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 28.8; association only. |
| Jrue Holiday / PROP:player_points / under 13.5 | 53.8% | 58.5% | 53.6% | 15.0 | noise | One outcome does not prove a systematic cause. |
| Pelle Larsson / PROP:player_assists / under 3.5 | 58.6% | 58.4% | 51.8% | 4.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 29.7; association only. |
| Damian Lillard / PROP:player_points_rebounds_assists / under 30.5 | 53.6% | 57.6% | 52.2% | 33.0 | noise | One outcome does not prove a systematic cause. |
| Damian Lillard / PROP:player_assists / under 4.5 | 51.9% | 57.4% | 52.3% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Jamal Murray / PROP:player_rebounds / under 4.5 | 53.2% | 57.3% | 51.8% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Bam Adebayo / PROP:player_points / under 18.5 | 52.7% | 56.8% | 51.0% | 35.0 | minutes/TOI | Observed 41.0 versus strictly earlier-slate mean 31.4; association only. |
| Rudy Gobert / PROP:player_rebounds / under 10.5 | 53.3% | 56.4% | 50.1% | 11.0 | noise | One outcome does not prove a systematic cause. |
| Nikola Jokic / PROP:player_assists / under 9.5 | 41.0% | 55.8% | 53.3% | 11.0 | noise | One outcome does not prove a systematic cause. |
| Devin Booker / PROP:player_points / under 24.5 | 46.8% | 55.7% | 51.1% | 33.0 | noise | One outcome does not prove a systematic cause. |
| Klay Thompson / PROP:player_threes / under 2.5 | 34.4% | 54.5% | 53.4% | 8.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 21.7; association only. |
| Trevon Brazile / PROP:player_points / under 5.5 | 33.3% | 53.8% | 52.7% | 6.0 | noise | One outcome does not prove a systematic cause. |

## carryover_real_ticket:234

{"n": 39, "results": {"loss": 11, "win": 28}, "miss_causes": {"noise": 11}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 71.6% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 73.3% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 72.4% | — | None | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 73.3% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 71.6% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 75.4% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 72.9% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 72.4% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 71.6% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 72.0% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 73.3% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## carryover_real_ticket:235

{"n": 31, "results": {"loss": 10, "win": 21}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 71.6% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 76.7% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 72.4% | — | None | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 71.6% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 75.4% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 72.9% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 72.4% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 71.6% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 72.0% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 73.3% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## carryover_real_ticket:236

{"n": 37, "results": {"loss": 10, "win": 27}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 71.6% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 76.7% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 72.4% | — | None | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 71.6% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 75.4% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 72.9% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 72.4% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 71.6% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 72.0% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 73.3% | — | 13.0 | noise | One outcome does not prove a systematic cause. |
