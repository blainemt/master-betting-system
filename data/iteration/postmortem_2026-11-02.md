# Miss post-mortem — 2026-11-02 PT

Counterfactual calibrator trained only before 2026-11-02; Model is archived raw probability. Book is explicit captured market_nv only; saved book_nb is derived and separate. Live p/q are separate, excluded from pregame calibration.

Confirmed retained receipts only. No Nov 1/2 Dabble submission receipt exists in real_entries.jsonl; saved Dabble lists/slips are unverified proposals. Actual historical Dabble payout inputs remain unavailable.

No distribution/selector change promoted. Earlier-slate forensics cutoff repaired; R14 and revised-player-prior candidates fail OOS/price gates. Repeated-leg rates are descriptive, not independent trials.

## Kalshi receipt and near-miss forensics

| Ticket | Live | Legs | W / L / other | Official | Stake | Return |
|---|---|---:|---|---|---:|---:|
| kalshi_nfl_n1000_2026-11-01_receipt | False | 39 | 28 / 11 / 0 | no | $1.8667 | 0.0 |
| kalshi_nfl_n250_2026-11-01_receipt | False | 31 | 21 / 10 / 0 | no | $1.9423 | 0.0 |
| kalshi_nfl_n500_2026-11-01_receipt | False | 37 | 27 / 10 / 0 | no | $1.8966 | 0.0 |
| kalshi_nov2_a_2026-11-02_receipt | False | 38 | 37 / 1 / 0 | no | $1.3899 | 0.0 |
| kalshi_nov2_b_2026-11-02_receipt | False | 37 | 36 / 1 / 0 | no | $1.3893 | 0.0 |
| kalshi_nov2_big1_2026-11-02_receipt | False | 41 | 37 / 4 / 0 | no | $1.3385 | 0.0 |
| kalshi_nov2_big2_2026-11-02_receipt | False | 49 | 45 / 4 / 0 | no | $1.3220 | 0.0 |
| kalshi_nov2_c_2026-11-02_receipt | False | 33 | 32 / 1 / 0 | no | $1.3880 | 0.0 |
| kalshi_nov2_live1_2026-11-02_receipt | True | 16 | 14 / 2 / 0 | no | $1.3825 | 0.0 |
| kalshi_nov2_live4m_2026-11-02_receipt | True | 21 | 18 / 3 / 0 | no | $1.3843 | 0.0 |
| kalshi_nov2_safe25_2026-11-02_receipt | False | 44 | 40 / 4 / 0 | no | $2.2965 | 0.0 |
| LIVE2B | True | 15 | 13 / 2 / 0 | no | $2.6100 | 0.0 |
| LIVE3A | True | 14 | 12 / 2 / 0 | no | $1.3100 | 0.0 |

## pregame leg-type bust rates

Ticket instances: 242, {'win': 227, 'loss': 15}; distinct contracts: 99. Repeated exposures are dependent.

| Sport / market / side | N | Busts | Actual bust % | Model expected bust % |
|---|---:|---:|---:|---:|
| nba / PROP:player_assists / over | 65 | 3 | 4.6% | 13.0% |
| nba / PROP:player_rebounds / over | 177 | 12 | 6.8% | 11.6% |

## live leg-type bust rates

Ticket instances: 66, {'win': 57, 'loss': 9}; distinct contracts: 48. Repeated exposures are dependent.

| Sport / market / side | N | Busts | Actual bust % | Model expected bust % |
|---|---:|---:|---:|---:|
| nba / ML / home | 2 | 2 | 100.0% | 5.9% |
| nba / PROP:player_assists / over | 6 | 1 | 16.7% | 7.8% |
| nba / PROP:player_points / over | 33 | 1 | 3.0% | 6.5% |
| nba / PROP:player_rebounds / over | 17 | 3 | 17.6% | 9.3% |
| nba / SPREAD / home | 2 | 0 | 0.0% | 1.0% |
| nba / TOTAL / over | 6 | 2 | 33.3% | 2.4% |

## confident_pregame_80plus

{"n": 193, "results": {"loss": 27, "win": 153, "void": 5, "null": 8}, "miss_causes": {"noise": 12, "minutes/TOI": 13, "market qualification": 2}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 72.3% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Quenton Jackson / PROP:player_points_rebounds_assists / under 28.5 | 93.9% | 83.1% | — | 30.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 22.3; association only. |
| Quenton Jackson / PROP:player_points / under 15.5 | 84.0% | 64.2% | 51.4% | 20.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 22.3; association only. |
| Quenton Jackson / PROP:player_rebounds / under 4.5 | 82.0% | 74.3% | — | 7.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 22.3; association only. |
| Ja'Kobe Walter / PROP:player_assists / under 3.5 | 80.1% | 73.2% | — | 5.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 27.6; association only. |
| Quenton Jackson / PROP:player_points_rebounds_assists / under 24.5 | 85.2% | 76.2% | — | 30.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 22.3; association only. |
| Jay Huff / PROP:player_points_rebounds_assists / under 20.5 | 80.5% | 73.4% | — | 32.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 20.0; association only. |
| Julius Randle / PROP:player_rebounds / under 10.5 | 89.8% | 88.6% | 90.9% | 11.0 | noise | One outcome does not prove a systematic cause. |
| Scottie Barnes / PROP:player_rebounds / under 13.5 | 97.0% | 94.3% | 95.9% | 15.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 31.8; association only. |
| Jaime Jaquez Jr. / PROP:player_rebounds / under 7.5 | 81.4% | 81.7% | 83.3% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Jaylen Brown / PROP:player_rebounds / under 10.5 | 88.8% | 88.4% | 90.9% | 11.0 | noise | One outcome does not prove a systematic cause. |
| Isaiah Hartenstein / PROP:player_rebounds / under 13.5 | 84.0% | 81.7% | 82.5% | 14.0 | minutes/TOI | Observed 28.0 versus strictly earlier-slate mean 21.3; association only. |
| Jonathan Kuminga / PROP:player_rebounds / under 8.5 | 86.5% | 82.4% | 82.7% | 10.0 | noise | One outcome does not prove a systematic cause. |
| Onyeka Okongwu / PROP:player_rebounds / under 9.5 | 81.7% | 72.3% | 67.3% | 10.0 | noise | One outcome does not prove a systematic cause. |
| Colston Loveland / PROP:player_receptions / under 4.5 | 82.4% | 54.4% | 56.1% | 7.0 | market qualification | Model exceeds captured same-contract books by 26.4pp; no one-night adjustment. |
| Jay Huff / PROP:player_points_rebounds_assists / under 25.5 | 91.7% | 80.9% | — | 32.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 20.0; association only. |
| Jay Huff / PROP:player_points / under 14.5 | 83.0% | 65.0% | 53.4% | 22.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 20.0; association only. |
| Quenton Jackson / PROP:player_points / under 18.5 | 91.0% | 66.6% | 50.7% | 20.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 22.3; association only. |
| Nickeil Alexander-Walker / PROP:player_points_rebounds_assists / under 29.5 | 82.7% | 63.6% | 51.1% | 42.0 | market qualification | Model exceeds captured same-contract books by 31.6pp; no one-night adjustment. |
| Zion Williamson / PROP:player_rebounds / under 8.5 | 85.5% | 83.9% | 85.4% | 11.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 30.2; association only. |
| Brandon Miller / PROP:player_rebounds / over 1.5 | 95.4% | 76.8% | — | 1.0 | noise | One outcome does not prove a systematic cause. |
| Dennis Schroder / PROP:player_assists / over 1.5 | 93.6% | 74.4% | — | 1.0 | minutes/TOI | Observed 23.0 versus strictly earlier-slate mean 28.7; association only. |
| VJ Edgecombe / PROP:player_rebounds / over 3.5 | 83.8% | 66.0% | — | 3.0 | noise | One outcome does not prove a systematic cause. |
| Domantas Sabonis / PROP:player_rebounds / over 9.5 | 84.8% | 66.7% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Andrew Wiggins / PROP:player_rebounds / over 1.5 | 82.5% | 65.2% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Kris Dunn / PROP:player_assists / over 1.5 | 87.3% | 68.4% | — | 1.0 | noise | One outcome does not prove a systematic cause. |
| Deni Avdija / PROP:player_rebounds / over 3.5 | 82.4% | 65.2% | — | 3.0 | noise | One outcome does not prove a systematic cause. |

## confident_frozen_v1_80plus

{"n": 90, "results": {"loss": 7, "win": 83}, "miss_causes": {"noise": 5, "minutes/TOI": 2}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 72.3% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Brandon Miller / PROP:player_rebounds / over 1.5 | 90.1% | 70.7% | — | 1.0 | noise | One outcome does not prove a systematic cause. |
| GG Jackson / PROP:player_rebounds / over 1.5 | 84.0% | 66.1% | — | 0.0 | minutes/TOI | Observed 16.0 versus strictly earlier-slate mean 19.2; association only. |
| Dennis Schröder / PROP:player_assists / over 1.5 | 82.7% | 65.3% | — | 1.0 | minutes/TOI | Observed 23.0 versus strictly earlier-slate mean 28.7; association only. |
| Ja'Kobe Walter / PROP:player_threes / over 0.5 | 81.1% | 64.4% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Payton Pritchard / PROP:player_threes / over 0.5 | 80.8% | 64.2% | — | 0.0 | noise | One outcome does not prove a systematic cause. |

## best20

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## less_board

{"n": 0, "results": {}, "miss_causes": {}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|

## all_frozen_less_contracts

{"n": 248, "results": {"loss": 102, "win": 133, "null": 13}, "miss_causes": {"noise": 48, "minutes/TOI": 53, "market qualification": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Karl-Anthony Towns / PROP:player_assists / under 4.5 | 71.8% | 70.4% | 67.7% | 5.0 | noise | One outcome does not prove a systematic cause. |
| CJ McCollum / PROP:player_rebounds / under 3.5 | 68.9% | 68.9% | 66.0% | 9.0 | minutes/TOI | Observed 32.0 versus strictly earlier-slate mean 27.3; association only. |
| Cade Cunningham / PROP:player_threes / under 2.5 | 68.6% | 68.1% | 64.8% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Marcus Smart / PROP:player_threes / under 1.5 | 51.6% | 68.0% | 69.5% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Josh Giddey / PROP:player_threes / under 1.5 | 59.5% | 67.7% | 66.9% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Jalen Brunson / PROP:player_threes / under 2.5 | 63.6% | 66.0% | 62.8% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jrue Holiday / PROP:player_threes / under 2.5 | 61.6% | 65.6% | 62.8% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Toumani Camara / PROP:player_rebounds / under 4.5 | 70.8% | 65.4% | 59.4% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Trey Murphy III / PROP:player_assists / under 3.5 | 63.3% | 64.2% | 59.8% | 5.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 33.6; association only. |
| Cameron Boozer / PROP:player_points_rebounds_assists / under 30.5 | 59.8% | 64.0% | — | 32.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 31.0; association only. |
| Giannis Antetokounmpo / PROP:player_assists / under 6.5 | 65.0% | 63.7% | 58.5% | 7.0 | noise | One outcome does not prove a systematic cause. |
| LaMelo Ball / PROP:player_rebounds / under 4.5 | 62.6% | 63.4% | 58.7% | 6.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 27.6; association only. |
| Fred VanVleet / PROP:player_assists / under 5.5 | 66.0% | 63.0% | 57.0% | 9.0 | noise | One outcome does not prove a systematic cause. |
| Luguentz Dort / PROP:player_points_rebounds_assists / under 13.5 | 56.5% | 62.7% | — | 16.0 | minutes/TOI | Observed 31.0 versus strictly earlier-slate mean 22.6; association only. |
| Lauri Markkanen / PROP:player_threes / under 2.5 | 66.1% | 62.5% | 56.0% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Myles Turner / PROP:player_threes / under 1.5 | 65.2% | 62.3% | 56.0% | 3.0 | minutes/TOI | Observed 31.0 versus strictly earlier-slate mean 25.1; association only. |
| Ty Jerome / PROP:player_rebounds / under 3.5 | 56.9% | 62.0% | 58.2% | 5.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 27.4; association only. |
| Jaylen Wells / PROP:player_points_rebounds_assists / under 17.5 | 55.0% | 62.1% | — | 22.0 | minutes/TOI | Observed 34.0 versus strictly earlier-slate mean 25.3; association only. |
| OG Anunoby / PROP:player_threes / under 2.5 | 58.6% | 61.7% | 57.0% | 3.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.1; association only. |
| Cade Cunningham / PROP:player_points / under 24.5 | 74.7% | 61.4% | 51.0% | 33.0 | market qualification | Model exceeds captured same-contract books by 23.7pp; no one-night adjustment. |
| Donovan Clingan / PROP:player_rebounds / under 10.5 | 61.8% | 61.3% | 55.4% | 18.0 | minutes/TOI | Observed 32.0 versus strictly earlier-slate mean 24.4; association only. |
| Julian Champagnie / PROP:player_rebounds / under 4.5 | 53.3% | 61.2% | 57.7% | 6.0 | noise | One outcome does not prove a systematic cause. |
| Caleb Wilson / PROP:player_points_rebounds_assists / under 28.5 | 52.4% | 61.0% | — | 35.0 | noise | One outcome does not prove a systematic cause. |
| Davion Mitchell / PROP:player_threes / under 1.5 | 51.7% | 60.7% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Zion Williamson / PROP:player_rebounds / under 5.5 | 56.0% | 60.6% | 55.9% | 11.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 30.2; association only. |
| Donovan Clingan / PROP:player_points_rebounds_assists / under 23.5 | 68.6% | 60.2% | 51.1% | 38.0 | minutes/TOI | Observed 32.0 versus strictly earlier-slate mean 24.4; association only. |
| Saddiq Bey / PROP:player_points_rebounds_assists / under 19.5 | 57.4% | 60.0% | 54.5% | 24.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 28.1; association only. |
| LaMelo Ball / PROP:player_points_rebounds_assists / under 32.5 | 67.3% | 59.9% | 51.1% | 43.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 27.6; association only. |
| Donovan Clingan / PROP:player_points / under 11.5 | 62.2% | 59.7% | 52.4% | 17.0 | minutes/TOI | Observed 32.0 versus strictly earlier-slate mean 24.4; association only. |
| Trey Murphy III / PROP:player_threes / under 2.5 | 50.4% | 59.6% | 56.0% | 3.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 33.6; association only. |
| Donovan Mitchell / PROP:player_threes / under 2.5 | 65.2% | 59.5% | 51.1% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Bam Adebayo / PROP:player_assists / under 3.5 | 58.8% | 59.5% | 53.2% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jalen Green / PROP:player_points_rebounds_assists / under 22.5 | 64.8% | 59.4% | 51.1% | 27.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 25.7; association only. |
| Josh Hart / PROP:player_threes / under 1.5 | 54.0% | 59.3% | 54.5% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Aaron Gordon / PROP:player_rebounds / under 5.5 | 57.7% | 59.1% | 53.0% | 6.0 | noise | One outcome does not prove a systematic cause. |
| Daniel Gafford / PROP:player_points / under 10.5 | 47.6% | 59.1% | 56.0% | 20.0 | minutes/TOI | Observed 26.0 versus strictly earlier-slate mean 21.7; association only. |
| Jaden McDaniels / PROP:player_rebounds / under 5.5 | 60.2% | 59.0% | 51.9% | 6.0 | noise | One outcome does not prove a systematic cause. |
| AJ Dybantsa / PROP:player_points / under 16.5 | 59.0% | 58.9% | 52.2% | 21.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 28.5; association only. |
| Jaylen Brown / PROP:player_rebounds / under 6.5 | 55.3% | 58.9% | 53.3% | 11.0 | noise | One outcome does not prove a systematic cause. |
| Jamal Murray / PROP:player_rebounds / under 4.5 | 57.4% | 58.8% | 52.5% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Onyeka Okongwu / PROP:player_threes / under 1.5 | 61.1% | 58.7% | 51.1% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Caleb Wilson / PROP:player_points / under 19.5 | 56.4% | 58.6% | 52.5% | 24.0 | noise | One outcome does not prove a systematic cause. |
| Jaylen Wells / PROP:player_points / under 11.5 | 46.2% | 58.5% | 55.5% | 16.0 | minutes/TOI | Observed 34.0 versus strictly earlier-slate mean 25.3; association only. |
| Cedric Coward / PROP:player_rebounds / under 6.5 | 57.0% | 58.5% | 52.1% | 9.0 | minutes/TOI | Observed 31.0 versus strictly earlier-slate mean 26.0; association only. |
| Nickeil Alexander-Walker / PROP:player_points / under 20.5 | 58.2% | 58.4% | 51.6% | 34.0 | noise | One outcome does not prove a systematic cause. |
| Giannis Antetokounmpo / PROP:player_rebounds / under 11.5 | 56.9% | 58.2% | 51.7% | 12.0 | noise | One outcome does not prove a systematic cause. |
| Anthony Davis / PROP:player_points / under 22.5 | 61.0% | 58.1% | 50.2% | 27.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Herro / PROP:player_rebounds / under 4.5 | 54.8% | 58.1% | 52.2% | 6.0 | noise | One outcome does not prove a systematic cause. |
| AJ Dybantsa / PROP:player_points_rebounds_assists / under 23.5 | 58.0% | 58.1% | 51.1% | 28.0 | minutes/TOI | Observed 33.0 versus strictly earlier-slate mean 28.5; association only. |
| Keyonte George / PROP:player_rebounds / under 3.5 | 57.1% | 58.1% | 51.3% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Trey Murphy III / PROP:player_points_rebounds_assists / under 25.5 | 50.4% | 58.0% | 53.4% | 28.0 | minutes/TOI | Observed 40.0 versus strictly earlier-slate mean 33.6; association only. |
| Darryn Peterson / PROP:player_points / under 13.5 | 53.4% | 58.0% | 52.4% | 14.0 | noise | One outcome does not prove a systematic cause. |
| Saddiq Bey / PROP:player_threes / under 1.5 | 45.9% | 57.9% | 54.5% | 2.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 28.1; association only. |
| Shai Gilgeous-Alexander / PROP:player_assists / under 5.5 | 56.1% | 57.7% | 51.1% | 8.0 | minutes/TOI | Observed 39.0 versus strictly earlier-slate mean 30.8; association only. |
| Zion Williamson / PROP:player_points / under 20.5 | 58.0% | 57.7% | 50.4% | 25.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 30.2; association only. |
| Dillon Brooks / PROP:player_points / under 15.5 | 50.3% | 57.6% | 52.7% | 18.0 | minutes/TOI | Observed 34.0 versus strictly earlier-slate mean 28.6; association only. |
| Zion Williamson / PROP:player_assists / under 2.5 | 49.6% | 57.4% | 52.6% | 4.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 30.2; association only. |
| Deni Avdija / PROP:player_points / under 22.5 | 56.1% | 57.4% | 50.5% | 28.0 | noise | One outcome does not prove a systematic cause. |
| Darius Acuff Jr. / PROP:player_points / under 24.5 | 54.0% | 57.2% | 51.0% | 25.0 | noise | One outcome does not prove a systematic cause. |
| Jalen Smith / PROP:player_points / under 11.5 | 54.8% | 57.2% | 50.6% | 13.0 | minutes/TOI | Observed 28.0 versus strictly earlier-slate mean 22.0; association only. |
| Tyler Herro / PROP:player_threes / under 2.5 | 52.0% | 57.0% | 51.1% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Zach LaVine / PROP:player_points_rebounds_assists / under 27.5 | 47.7% | 56.9% | 52.2% | 28.0 | noise | One outcome does not prove a systematic cause. |
| Stephon Castle / PROP:player_threes / under 1.5 | 50.9% | 56.8% | 51.1% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Ty Jerome / PROP:player_threes / under 2.5 | 50.5% | 56.7% | 51.1% | 5.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 27.4; association only. |
| Jaylen Brown / PROP:player_threes / under 1.5 | 46.4% | 56.6% | 52.2% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Kyshawn George / PROP:player_assists / under 3.5 | 50.3% | 56.5% | 50.9% | 5.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 26.6; association only. |
| Jrue Holiday / PROP:player_points / under 12.5 | 45.5% | 56.4% | 52.2% | 17.0 | noise | One outcome does not prove a systematic cause. |
| Cameron Boozer / PROP:player_points / under 16.5 | 51.0% | 56.4% | 50.5% | 18.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 31.0; association only. |
| Jeremiah Fears / PROP:player_assists / under 4.5 | 51.9% | 56.3% | 50.1% | 7.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 31.2; association only. |
| Anthony Davis / PROP:player_points_rebounds_assists / under 36.5 | 47.8% | 56.2% | 51.1% | 37.0 | noise | One outcome does not prove a systematic cause. |
| Darius Acuff Jr. / PROP:player_rebounds / under 3.5 | 42.7% | 56.0% | 52.4% | 5.0 | noise | One outcome does not prove a systematic cause. |
| LeBron James / PROP:player_rebounds / under 6.5 | 49.6% | 55.9% | 50.1% | 7.0 | noise | One outcome does not prove a systematic cause. |
| Ayo Dosunmu / PROP:player_rebounds / under 4.5 | 45.8% | 55.6% | 50.7% | 12.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 29.8; association only. |
| Toumani Camara / PROP:player_threes / under 2.5 | 43.9% | 55.5% | 51.1% | 3.0 | noise | One outcome does not prove a systematic cause. |
| Devin Booker / PROP:player_threes / under 1.5 | 43.6% | 55.4% | 51.1% | 2.0 | noise | One outcome does not prove a systematic cause. |
| Marcus Smart / PROP:player_points / under 7.5 | 37.6% | 55.3% | 52.8% | 8.0 | noise | One outcome does not prove a systematic cause. |
| Jaylen Brown / PROP:player_points_rebounds_assists / under 33.5 | 38.6% | 54.5% | 51.1% | 41.0 | noise | One outcome does not prove a systematic cause. |
| Myles Turner / PROP:player_points_rebounds_assists / under 16.5 | 37.8% | 54.3% | 51.1% | 20.0 | minutes/TOI | Observed 31.0 versus strictly earlier-slate mean 25.1; association only. |
| Jarrett Allen / PROP:player_points / under 12.5 | 36.2% | 53.8% | 50.8% | 14.0 | noise | One outcome does not prove a systematic cause. |
| Nickeil Alexander-Walker / PROP:player_rebounds / under 3.5 | 61.6% | 61.4% | 55.5% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Saddiq Bey / PROP:player_points / under 13.5 | 40.6% | 55.0% | 51.4% | 18.0 | minutes/TOI | Observed 36.0 versus strictly earlier-slate mean 28.1; association only. |
| Kenrich Williams / PROP:player_threes / under 1.5 | 73.7% | 67.1% | 61.2% | 2.0 | minutes/TOI | Observed 31.0 versus strictly earlier-slate mean 16.3; association only. |
| Herbert Jones / PROP:player_points_rebounds_assists / under 14.5 | 65.4% | 66.4% | — | 16.0 | minutes/TOI | Observed 28.0 versus strictly earlier-slate mean 20.5; association only. |
| Kenrich Williams / PROP:player_points_rebounds_assists / under 14.5 | 76.3% | 63.8% | 54.5% | 16.0 | minutes/TOI | Observed 31.0 versus strictly earlier-slate mean 16.3; association only. |
| Jeremiah Fears / PROP:player_assists / under 5.5 | 66.0% | 63.6% | 57.9% | 7.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 31.2; association only. |
| Daniel Gafford / PROP:player_points_rebounds_assists / under 20.5 | 53.4% | 61.4% | — | 27.0 | minutes/TOI | Observed 26.0 versus strictly earlier-slate mean 21.7; association only. |
| Jaylen Wells / PROP:player_points_rebounds_assists / under 16.5 | 50.3% | 60.1% | — | 22.0 | minutes/TOI | Observed 34.0 versus strictly earlier-slate mean 25.3; association only. |
| Zach LaVine / PROP:player_points / under 21.5 | 65.8% | 60.0% | 51.7% | 23.0 | noise | One outcome does not prove a systematic cause. |
| Ty Jerome / PROP:player_points_rebounds_assists / under 31.5 | 60.3% | 59.2% | 52.2% | 50.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 27.4; association only. |
| Evan Mobley / PROP:player_assists / under 3.5 | 64.9% | 59.1% | 50.6% | 4.0 | noise | One outcome does not prove a systematic cause. |
| Ausar Thompson / PROP:player_points_rebounds_assists / under 21.5 | 63.0% | 59.0% | 51.1% | 24.0 | noise | One outcome does not prove a systematic cause. |
| Zach LaVine / PROP:player_threes / under 2.5 | 61.1% | 58.7% | 51.1% | 5.0 | noise | One outcome does not prove a systematic cause. |
| Ajay Mitchell / PROP:player_rebounds / under 3.5 | 57.8% | 58.0% | 51.0% | 5.0 | minutes/TOI | Observed 35.0 versus strictly earlier-slate mean 23.3; association only. |
| Herbert Jones / PROP:player_points / under 8.5 | 52.0% | 57.1% | 51.4% | 9.0 | minutes/TOI | Observed 28.0 versus strictly earlier-slate mean 20.5; association only. |
| Duncan Robinson / PROP:player_points_rebounds_assists / under 18.5 | 48.7% | 56.4% | 51.1% | 29.0 | minutes/TOI | Observed 32.0 versus strictly earlier-slate mean 27.4; association only. |
| Ty Jerome / PROP:player_points / under 21.5 | 46.5% | 55.3% | 50.1% | 40.0 | minutes/TOI | Observed 37.0 versus strictly earlier-slate mean 27.4; association only. |
| Mario Hezonja / PROP:player_threes / under 1.5 | 72.4% | 69.5% | — | 3.0 | minutes/TOI | Observed 27.0 versus strictly earlier-slate mean 18.0; association only. |
| Deandre Ayton / PROP:player_rebounds / under 5.5 | 58.3% | 63.4% | — | 6.0 | minutes/TOI | Observed 24.0 versus strictly earlier-slate mean 19.6; association only. |
| Mario Hezonja / PROP:player_points_rebounds_assists / under 14.5 | 56.3% | 62.6% | — | 23.0 | minutes/TOI | Observed 27.0 versus strictly earlier-slate mean 18.0; association only. |
| Herbert Jones / PROP:player_rebounds / under 3.5 | 60.2% | 61.0% | 55.3% | 4.0 | minutes/TOI | Observed 28.0 versus strictly earlier-slate mean 20.5; association only. |
| Meleek Thomas / PROP:player_threes / under 1.5 | 52.4% | 61.0% | — | 3.0 | minutes/TOI | Observed 26.0 versus strictly earlier-slate mean 20.7; association only. |
| Alperen Sengun / PROP:player_points_rebounds_assists / under 32.5 | 40.2% | 54.8% | 51.1% | 43.0 | minutes/TOI | Observed 38.0 versus strictly earlier-slate mean 32.4; association only. |

## carryover_real_ticket:234

{"n": 39, "results": {"loss": 11, "win": 28}, "miss_causes": {"noise": 11}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 72.3% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 19.5 | 85.5% | 74.3% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 73.3% | — | None | noise | One outcome does not prove a systematic cause. |
| Matthew Stafford / PROP:player_pass_yds / over 174.5 | 85.5% | 74.3% | — | 157.0 | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 72.3% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 76.6% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 73.8% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 73.3% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 72.3% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 72.8% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 74.3% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## carryover_real_ticket:235

{"n": 31, "results": {"loss": 10, "win": 21}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 72.3% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 78.0% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 73.3% | — | None | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 72.3% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 76.6% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 73.8% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 73.3% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 72.3% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 72.8% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 74.3% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## carryover_real_ticket:236

{"n": 37, "results": {"loss": 10, "win": 27}, "miss_causes": {"noise": 10}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Cooper Kupp / PROP:player_reception_yds / over 9.5 | 81.5% | 72.3% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Tre Tucker / PROP:player_reception_yds / over 14.5 | 91.5% | 78.0% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Omar Cooper Jr. / PROP:player_reception_yds / over 14.5 | 83.5% | 73.3% | — | None | noise | One outcome does not prove a systematic cause. |
| Tyler Warren / PROP:player_reception_yds / over 19.5 | 81.5% | 72.3% | — | 18.0 | noise | One outcome does not prove a systematic cause. |
| Parker Washington / PROP:player_reception_yds / over 29.5 | 89.5% | 76.6% | — | 16.0 | noise | One outcome does not prove a systematic cause. |
| Keon Coleman / PROP:player_reception_yds / over 14.5 | 84.5% | 73.8% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| Jeremiyah Love / PROP:player_rush_yds / over 24.5 | 83.5% | 73.3% | — | 23.0 | noise | One outcome does not prove a systematic cause. |
| Bam Knight / PROP:player_rush_yds / over 9.5 | 81.5% | 72.3% | — | 8.0 | noise | One outcome does not prove a systematic cause. |
| DK Metcalf / PROP:player_reception_yds / over 19.5 | 82.5% | 72.8% | — | 4.0 | noise | One outcome does not prove a systematic cause. |
| J.K. Dobbins / PROP:player_rush_yds / over 14.5 | 85.5% | 74.3% | — | 13.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:243

{"n": 38, "results": {"win": 37, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Brandon Miller / PROP:player_rebounds / over 1.5 | 95.4% | 76.8% | — | 1.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:244

{"n": 37, "results": {"win": 36, "loss": 1}, "miss_causes": {"minutes/TOI": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Dennis Schroder / PROP:player_assists / over 1.5 | 93.6% | 74.4% | — | 1.0 | minutes/TOI | Observed 23.0 versus strictly earlier-slate mean 28.7; association only. |

## pregame_real_ticket:245

{"n": 41, "results": {"win": 37, "loss": 4}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Franz Wagner / PROP:player_rebounds / over 3.5 | 78.6% | 63.0% | — | 3.0 | noise | One outcome does not prove a systematic cause. |
| VJ Edgecombe / PROP:player_rebounds / over 3.5 | 83.8% | 66.0% | — | 3.0 | noise | One outcome does not prove a systematic cause. |
| Domantas Sabonis / PROP:player_rebounds / over 9.5 | 84.8% | 66.7% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Andrew Wiggins / PROP:player_rebounds / over 1.5 | 82.5% | 65.2% | — | 0.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:246

{"n": 49, "results": {"win": 45, "loss": 4}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Kris Dunn / PROP:player_assists / over 1.5 | 87.3% | 68.4% | — | 1.0 | noise | One outcome does not prove a systematic cause. |
| Franz Wagner / PROP:player_rebounds / over 3.5 | 78.6% | 63.0% | — | 3.0 | noise | One outcome does not prove a systematic cause. |
| Domantas Sabonis / PROP:player_rebounds / over 9.5 | 84.8% | 66.7% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Andrew Wiggins / PROP:player_rebounds / over 1.5 | 82.5% | 65.2% | — | 0.0 | noise | One outcome does not prove a systematic cause. |

## pregame_real_ticket:247

{"n": 33, "results": {"win": 32, "loss": 1}, "miss_causes": {"noise": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Brandon Miller / PROP:player_rebounds / over 1.5 | 95.4% | 76.8% | — | 1.0 | noise | One outcome does not prove a systematic cause. |

## live_real_ticket:248

{"n": 16, "results": {"win": 14, "loss": 2}, "miss_causes": {"minutes/TOI": 1, "market qualification": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Jordan Goodwin / PROP:player_points / over 9.5 | 83.6% | — | — | 4.0 | minutes/TOI | Observed 10.0 versus strictly earlier-slate mean 21.5; association only. |
| Nikola Jokic / PROP:player_assists / over 9.5 | 96.6% | — | 51.5% | 8.0 | market qualification | Model exceeds captured same-contract books by 45.1pp; no one-night adjustment. |

## live_real_ticket:251

{"n": 21, "results": {"win": 18, "loss": 3}, "miss_causes": {"model bias": 2, "market qualification": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Miami Heat @ Los Angeles Lakers / TOTAL / over 261.5 | 95.7% | 73.3% | — | 255.0 | model bias | Live-state prediction missed; blowout/pace or minutes hypothesis requires forward validation. |
| Toronto Raptors @ LA Clippers / ML / home None | 90.7% | 81.4% | 37.5% | -7.0 | market qualification | Model exceeds captured same-contract books by 53.2pp; no one-night adjustment. |
| Pelle Larsson / PROP:player_rebounds / over 3.5 | 71.6% | 68.7% | — | 3.0 | model bias | Live-state prediction missed; blowout/pace or minutes hypothesis requires forward validation. |

## pregame_real_ticket:252

{"n": 44, "results": {"loss": 4, "win": 40}, "miss_causes": {"noise": 4}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Kris Dunn / PROP:player_assists / over 1.5 | 87.3% | 68.4% | — | 1.0 | noise | One outcome does not prove a systematic cause. |
| Domantas Sabonis / PROP:player_rebounds / over 9.5 | 84.8% | 66.7% | — | 7.0 | noise | One outcome does not prove a systematic cause. |
| Andrew Wiggins / PROP:player_rebounds / over 1.5 | 82.5% | 65.2% | — | 0.0 | noise | One outcome does not prove a systematic cause. |
| Deni Avdija / PROP:player_rebounds / over 3.5 | 82.4% | 65.2% | — | 3.0 | noise | One outcome does not prove a systematic cause. |

## live_real_ticket:253

{"n": 15, "results": {"win": 13, "loss": 2}, "miss_causes": {"model bias": 2}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Bam Adebayo / PROP:player_rebounds / over 9.5 | 75.7% | — | — | 9.0 | model bias | Live-state prediction missed; blowout/pace or minutes hypothesis requires forward validation. |
| Pelle Larsson / PROP:player_rebounds / over 3.5 | 78.8% | — | — | 3.0 | model bias | Live-state prediction missed; blowout/pace or minutes hypothesis requires forward validation. |

## live_real_ticket:254

{"n": 14, "results": {"win": 12, "loss": 2}, "miss_causes": {"model bias": 1, "market qualification": 1}}

| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |
|---|---:|---:|---:|---:|---|---|
| Miami Heat @ Los Angeles Lakers / TOTAL / over 255.5 | 99.2% | 86.6% | — | 255.0 | model bias | Live-state prediction missed; blowout/pace or minutes hypothesis requires forward validation. |
| Toronto Raptors @ LA Clippers / ML / home None | 97.5% | 90.3% | 37.5% | -7.0 | market qualification | Model exceeds captured same-contract books by 60.0pp; no one-night adjustment. |

## Receipt reconciliation

- Retained pregame fills total 242 legs, 227 won; coaching note says 249/238. A and C share Brandon Miller 2+ REB as their bust; B missed Dennis Schroder 2+ AST.
- Live retained fills total 66 legs, 57 won; coaching note says 55 won. Exact ticker settlements and retained receipt legs govern this report.

## Additional exact-contract resolutions

Book actuals remain unknown; venue binary results come from uniquely matched retained pregame tickers.

| Player / market | Model | Calibrated | Book | Result | Actual |
|---|---:|---:|---:|---|---|
| Emanuel Wilson / PROP:player_rush_yds 19.5 | 89.5% | 76.6% | — | loss | unknown |
